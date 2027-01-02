/* ============================================================================
 * الشرح الكبير على مختصر التحرير — التسلسل الصافي [1]–[810] + مقدمة المتن وخاتمة الكتاب
 * مبنية حصراً على data/mutairi_810/bundles/manifest.js وحزم الكتب الـ 12
 * ============================================================================ */
(function () {
  'use strict';

  const BUNDLE_CACHE = new Map();
  const BOOK_LOAD_PROMISES = new Map();

  const uiState = {
    initialized: false,
    bookFilter: 'all',       // 'all' | 1..12
    statusFilter: 'all',     // 'all' | 'complete' | 'partial_branches' | 'pending_sharh'
    searchQuery: '',
    showRoadmap: true,
    selectedKey: '1',        // 'intro' | '1'..'810' | 'outro'
    axisFilter: 'all',       // 'all' | 1..N (for grouped multi-axis issues)
    pendingAxisScroll: null,
    navOrder: [],            // ['intro', '1', ..., '810', 'outro']
    flatItems: [],           // metadata index for fast filtering/search
    byKey: new Map(),
    aliasToPrimary: new Map(),
  };

  function resolveSharhKey(rawKey) {
    const k = String(rawKey == null ? '' : rawKey).trim();
    const alias = uiState.aliasToPrimary.get(k);
    if (alias) return alias;
    if (window.ISSUE_GROUPS_MAP && typeof window.ISSUE_GROUPS_MAP.resolveKey === 'function') {
      const r = window.ISSUE_GROUPS_MAP.resolveKey(k);
      if (r && r.isGrouped) {
        return { primaryKey: r.key, axisIndex: r.axisIndex, isSecondary: r.isSecondary, memberNum: r.memberNum, group: r.group };
      }
    }
    return { primaryKey: k, axisIndex: null, isSecondary: false, memberNum: /^\d+$/.test(k) ? Number(k) : null, group: null };
  }

  function getBuildV() {
    return (typeof window.APP_BUILD_VERSION === 'string' && window.APP_BUILD_VERSION)
      ? `?v=${encodeURIComponent(window.APP_BUILD_VERSION)}`
      : '?v=20261228.0620';
  }

  function escHtml(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normAr(s) {
    if (typeof window.normalizeArabicForSearch === 'function') {
      return window.normalizeArabicForSearch(s || '');
    }
    return String(s || '')
      .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  function formatPagesChip(pages) {
    if (!Array.isArray(pages) || !pages.length) return '';
    if (pages.length === 1) return `ص ${pages[0]}`;
    return `ص ${Math.min(...pages)}–${Math.max(...pages)}`;
  }

  function parseIssueNumQuery(raw) {
    const s = String(raw || '').trim()
      .replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
    const m = /^(?:مسألة\s*)?(?:#|\[)?(\d{1,3})(?:\])?(?:\.(\d+))?$/.exec(s);
    if (!m) return null;
    const num = parseInt(m[1], 10);
    if (num < 1 || num > 810) return null;
    return { num, branch: m[2] || null, explicit: /[#\[\]]|مسألة/.test(s) };
  }

  function statusBadgeHtml(status, compact) {
    if (status === 'pending_sharh') {
      return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border tint-warning text-[var(--warning)] whitespace-nowrap">${compact ? 'بانتظار الشرح' : 'بانتظار استكمال الشرح'}</span>`;
    }
    if (status === 'partial_branches') {
      return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border tint-chart1 text-[var(--chart-1)] whitespace-nowrap">${compact ? 'مشروح جزئياً' : 'مشروح جزئياً (فروع قيد الاستكمال)'}</span>`;
    }
    return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border tint-success text-[var(--success)] whitespace-nowrap">${compact ? 'مشروح' : 'مشروح بالكامل'}</span>`;
  }

  function statusDotColor(status) {
    if (status === 'pending_sharh') return 'bg-[var(--warning)]';
    if (status === 'partial_branches') return 'bg-[var(--chart-1)]';
    return 'bg-[var(--success)]';
  }

  function ensureIndexBuilt() {
    if (uiState.flatItems.length > 0) return true;
    const mf = window.MUTAIRI_810_MANIFEST;
    if (!mf || !Array.isArray(mf.books)) return false;

    const G = window.ISSUE_GROUPS_MAP || null;

    uiState.flatItems = [];
    uiState.navOrder = [];
    uiState.byKey.clear();
    uiState.aliasToPrimary.clear();

    const introEntry = {
      key: 'intro',
      kind: 'intro',
      issue_number: 0,
      book_index: 1,
      book_or_bab: 'مقدمة المتن',
      chapter_or_fasl: 'مقدمة المتن',
      bundle_file: 'book_01.js',
      title: mf.intro ? mf.intro.title : 'مقدمة المتن',
      mutairi_marginal_title: 'مقدمة المتن / مادة المتن / اصطلاح الماتن',
      printed_pages: (mf.intro && mf.intro.printed_pages) || [20],
      sharh_status: 'complete',
      sharh_status_label: 'مشروح بالكامل',
      sub_items_count: 4,
    };
    introEntry._search = normAr(`${introEntry.title} ${introEntry.mutairi_marginal_title} مقدمه الخطبه البسمله الحمدله`);
    uiState.flatItems.push(introEntry);
    uiState.navOrder.push('intro');
    uiState.byKey.set('intro', introEntry);

    for (const book of mf.books) {
      const bookIntro = book.section_intro || null;
      for (const ch of book.chapters) {
        const chIntro = ch.section_intro || null;
        for (const it of ch.issues) {
          const key = String(it.issue_number);
          const groupInfo = G && typeof G.resolveKey === 'function' ? G.resolveKey(key) : null;

          if (groupInfo && groupInfo.isGrouped && groupInfo.isSecondary) {
            uiState.aliasToPrimary.set(key, {
              primaryKey: groupInfo.key,
              axisIndex: groupInfo.axisIndex,
              isSecondary: true,
              memberNum: it.issue_number,
              group: groupInfo.group,
            });
            const host = uiState.byKey.get(groupInfo.key);
            if (host) {
              host._search += ' ' + normAr(`[${it.issue_number}] ${it.issue_number} ${it.title} ${it.mutairi_marginal_title || ''}`);
            }
            continue;
          }

          const isPrimaryGroup = Boolean(groupInfo && groupInfo.isGrouped && !groupInfo.isSecondary && groupInfo.group);
          const grp = isPrimaryGroup ? groupInfo.group : null;
          const axesSearch = grp ? (grp.axes || []).map(a => `${a.title} ${a.range_label}`).join(' ') : '';
          const entry = {
            key,
            kind: 'issue',
            issue_number: it.issue_number,
            book_index: book.book_index,
            book_or_bab: book.book_or_bab,
            book_start_issue: book.start_issue,
            book_end_issue: book.end_issue,
            book_intro: bookIntro,
            chapter_key: ch.chapter_key || '',
            chapter_or_fasl: ch.chapter_or_fasl,
            chapter_start_issue: ch.start_issue,
            chapter_end_issue: ch.end_issue,
            chapter_intro: chIntro,
            is_first_in_book: it.issue_number === book.start_issue,
            is_first_in_chapter: it.issue_number === ch.start_issue,
            bundle_file: book.bundle_file,
            is_group: isPrimaryGroup,
            group: grp,
            display_range: grp ? grp.display_range : `[${it.issue_number}]`,
            member_keys: grp ? grp.issue_numbers.map(String) : [key],
            title: grp ? grp.title : it.title,
            mutairi_marginal_title: grp ? (grp.mutairi_marginal_title || '') : (it.mutairi_marginal_title || ''),
            printed_pages: grp ? (grp.printed_pages || it.printed_pages || []) : (it.printed_pages || []),
            sharh_status: it.sharh_status,
            sharh_status_label: it.sharh_status_label,
            sub_items_count: it.sub_items_count || 0,
            issue_classification: it.issue_classification || null,
            merged_with_issue: it.merged_with_issue || null,
            merged_with_title: it.merged_with_title || null,
            merged_direction: it.merged_direction || null,
          };
          entry._search = normAr(`${entry.display_range} ${entry.member_keys.join(' ')} ${entry.title} ${entry.mutairi_marginal_title} ${axesSearch} ${ch.chapter_or_fasl} ${book.book_or_bab}`);
          uiState.flatItems.push(entry);
          uiState.navOrder.push(key);
          uiState.byKey.set(key, entry);
        }
      }
    }

    const outroEntry = {
      key: 'outro',
      kind: 'outro',
      issue_number: 811,
      book_index: 13,
      book_or_bab: 'خاتمة الكتاب',
      chapter_or_fasl: 'خاتمة الكتاب',
      bundle_file: 'book_12.js',
      title: mf.outro ? mf.outro.title : 'خاتمة الكتاب',
      mutairi_marginal_title: 'خاتمة الكتاب',
      printed_pages: (mf.outro && mf.outro.printed_pages) || [291],
      sharh_status: 'complete',
      sharh_status_label: 'مشروح بالكامل',
      sub_items_count: 0,
    };
    outroEntry._search = normAr(`${outroEntry.title} خاتمه الكتاب اخر المختصر`);
    uiState.flatItems.push(outroEntry);
    uiState.navOrder.push('outro');
    uiState.byKey.set('outro', outroEntry);

    return true;
  }

  function resolveBundleFile(bookIndexOrFile) {
    if (typeof bookIndexOrFile === 'string' && /\.js$/i.test(bookIndexOrFile.trim())) {
      return bookIndexOrFile.trim();
    }
    const bi = Number(bookIndexOrFile) || 1;
    const mf = window.MUTAIRI_810_MANIFEST;
    if (mf && Array.isArray(mf.books)) {
      const hit = mf.books.find(b => Number(b.book_index) === bi);
      if (hit && hit.bundle_file) return hit.bundle_file;
    }
    return `book_${String(Math.min(12, Math.max(1, bi))).padStart(2, '0')}.js`;
  }

  function loadBookBundle(bookIndexOrFile) {
    const bundleFile = resolveBundleFile(bookIndexOrFile);
    if (BUNDLE_CACHE.get(bundleFile)) return Promise.resolve(true);
    if (BOOK_LOAD_PROMISES.has(bundleFile)) return BOOK_LOAD_PROMISES.get(bundleFile);

    const p = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = `./data/mutairi_810/bundles/${bundleFile}${getBuildV()}`;
      s.async = true;
      s.onload = () => {
        BUNDLE_CACHE.set(bundleFile, true);
        resolve(true);
      };
      s.onerror = () => {
        BOOK_LOAD_PROMISES.delete(bundleFile);
        reject(new Error(`تعذر تحميل الحزمة ${bundleFile}`));
      };
      document.head.appendChild(s);
    });
    BOOK_LOAD_PROMISES.set(bundleFile, p);
    return p;
  }

  function getFilteredItems() {
    ensureIndexBuilt();
    const qRaw = uiState.searchQuery.trim();
    const parsedNum = parseIssueNumQuery(qRaw);
    const qNorm = normAr(qRaw);
    const resolvedTargetKey = parsedNum ? resolveSharhKey(String(parsedNum.num)).primaryKey : null;

    return uiState.flatItems.filter(it => {
      // Status filter applies cleanly to the 810 numbered issues; keep intro/outro when status=all or complete
      if (uiState.statusFilter !== 'all') {
        if (it.kind !== 'issue') {
          if (uiState.statusFilter !== 'complete') return false;
        } else if (it.sharh_status !== uiState.statusFilter) {
          return false;
        }
      }
      if (uiState.bookFilter !== 'all') {
        if (it.kind === 'intro' || it.kind === 'outro') {
          if (uiState.bookFilter !== it.kind) return false;
        } else if (Number(it.book_index) !== Number(uiState.bookFilter)) {
          return false;
        }
      }
      if (parsedNum) {
        return it.kind === 'issue' && (it.key === resolvedTargetKey || it.issue_number === parsedNum.num);
      }
      if (qNorm.length >= 2) {
        if (it._search.includes(qNorm)) return true;
        // Also search loaded full record (matn_text + fakk_al_ibarah) across all member keys if loaded
        const keysToCheck = Array.isArray(it.member_keys) ? it.member_keys : [it.key];
        for (const mk of keysToCheck) {
          const full = window.MUTAIRI_810_DATA && window.MUTAIRI_810_DATA[mk];
          if (full) {
            const blob = normAr(`${full.matn_text || ''} ${(full.elements && full.elements.fakk_wa_surah && full.elements.fakk_wa_surah.fakk_al_ibarah) || ''}`);
            if (blob.includes(qNorm)) return true;
          }
        }
        return false;
      }
      return true;
    });
  }

  function renderBookFilterPills() {
    const wrap = document.getElementById('categoryFilters');
    const mf = window.MUTAIRI_810_MANIFEST;
    if (!wrap || !mf) return;

    const pills = [
      { id: 'all', label: `الكل - خريطة الأبواب (${mf.total_issues})` },
      { id: 'intro', label: 'مقدمة المتن' },
      ...mf.books.map(b => ({
        id: String(b.book_index),
        label: `${b.book_or_bab} (${b.issue_count})`,
      })),
      { id: 'outro', label: 'خاتمة الكتاب' },
    ];

    wrap.innerHTML = pills.map(p => {
      const active = String(uiState.bookFilter) === p.id && (p.id !== 'all' || uiState.showRoadmap);
      return `<button type="button" data-book-filter="${escHtml(p.id)}" class="cat-btn ${active ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer transition">${escHtml(p.label)}</button>`;
    }).join('');

    wrap.querySelectorAll('button[data-book-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        const val = btn.getAttribute('data-book-filter');
        if (val === 'intro') {
          openKey('intro');
          return;
        }
        if (val === 'outro') {
          openKey('outro');
          return;
        }
        if (val === 'all') {
          uiState.bookFilter = 'all';
          uiState.showRoadmap = (uiState.statusFilter === 'all' && !uiState.searchQuery.trim());
          renderTab();
          return;
        }
        const nextBook = Number(val);
        const switchingBook = Number(uiState.bookFilter) !== nextBook;
        uiState.bookFilter = nextBook;
        uiState.showRoadmap = false;
        const list = getFilteredItems();
        if (list.length && (switchingBook || !list.some(x => x.key === uiState.selectedKey))) {
          uiState.selectedKey = list[0].key;
        }
        renderTab();
      });
    });
  }

  function renderSectionSubNav() {
    const container = document.getElementById('sharhSubNav');
    const subNavApi = window.EncyclopediaSectionSubNav;
    const mf = window.MUTAIRI_810_MANIFEST;
    if (!container || !subNavApi) return;

    const bookNum = Number(uiState.bookFilter);
    if (!mf || uiState.showRoadmap || !Number.isFinite(bookNum) || bookNum < 1) {
      subNavApi.hide(container);
      return;
    }

    const book = (mf.books || []).find(b => Number(b.book_index) === bookNum);
    if (!book) {
      subNavApi.hide(container);
      return;
    }

    const chapters = (book.chapters || []).map((ch, idx) => {
      const issues = [];
      (ch.issues || []).forEach(rawIt => {
        const entry = uiState.byKey.get(String(rawIt.issue_number));
        if (!entry) return;
        issues.push({
          key: entry.key,
          num: entry.issue_number,
          displayRange: entry.display_range || `[${entry.issue_number}]`,
          title: entry.title,
          badgeTone: entry.sharh_status === 'pending_sharh'
            ? 'warning'
            : (entry.sharh_status === 'partial_branches' ? 'primary' : 'success'),
          badgeText: (entry.is_group && entry.group && Array.isArray(entry.group.axes))
            ? `${entry.group.axes.length} محاور`
            : ''
        });
      });
      return {
        chapterIndex: idx + 1,
        title: ch.chapter_or_fasl,
        startIssue: ch.start_issue,
        endIssue: ch.end_issue,
        rawIssueCount: Array.isArray(ch.issues) ? ch.issues.length : issues.length,
        issues
      };
    }).filter(ch => ch.issues.length > 0);

    subNavApi.render(container, {
      tabId: 'sharh',
      bookIndex: book.book_index,
      bookTitle: book.book_or_bab,
      bookStartIssue: book.start_issue,
      bookEndIssue: book.end_issue,
      bookTotalIssues: book.issue_count,
      selectedKey: uiState.selectedKey,
      chapters,
      onSelectIssue: (key, evInfo) => {
        if (uiState.searchQuery.trim()) {
          uiState.searchQuery = '';
          const inp = document.getElementById('sharhLocalSearch');
          const clr = document.getElementById('sharhLocalSearchClear');
          if (inp) inp.value = '';
          if (clr) clr.classList.add('hidden');
        }
        openKey(key, { skipScroll: true });
        if (evInfo && evInfo.source !== 'chapter') {
          subNavApi.smartScrollToDetail(document.getElementById('issueDetail'));
        }
      }
    });
  }

  function syncStatusFilterButtons() {
    document.querySelectorAll('#sharhStatusFilters button[data-sharh-status]').forEach(btn => {
      const st = btn.getAttribute('data-sharh-status');
      const active = uiState.statusFilter === st;
      btn.classList.toggle('active-tab', active);
      btn.classList.toggle('inactive-tab', !active);
    });
  }

  const BOOK_ORDINALS_AR = [
    '', 'القسم الأول', 'القسم الثاني', 'القسم الثالث', 'القسم الرابع',
    'القسم الخامس', 'القسم السادس', 'القسم السابع', 'القسم الثامن',
    'القسم التاسع', 'القسم العاشر', 'القسم الحادي عشر', 'القسم الثاني عشر',
    'القسم الثالث عشر'
  ];

  function formatIssueCountAr(n) {
    const c = Number(n) || 0;
    if (c === 1) return 'مسألة واحدة';
    if (c === 2) return 'مسألتان';
    if (c >= 3 && c <= 10) return `${c} مسائل`;
    return `${c} مسألة`;
  }

  function renderRoadmapView() {
    const grid = document.getElementById('sharhRoadmapGrid');
    const mf = window.MUTAIRI_810_MANIFEST;
    if (!grid || !mf) return;

    const introCard = `
      <div class="roadmap-book-card rounded-xl border border-[var(--card-border)] bg-[var(--content)] p-3.5 flex flex-col justify-between gap-2.5 min-w-0">
        <div class="space-y-2 min-w-0">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[10px] font-extrabold">المقدمة</span>
          </div>
          <h4 class="text-sm font-extrabold text-[var(--foreground)] m-0 leading-snug">مقدمة المتن (الخطبة ومنهج المصنف واصطلاحه)</h4>
          <details class="roadmap-intro-details">
            <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">تمهيد مقدمة المتن</summary>
            <div class="roadmap-book-intro mt-1.5 space-y-1.5 text-xs leading-relaxed text-[var(--foreground)] prose-ar">
              <p class="m-0">يستهلّ ابن النجار مختصره بالبسملة والحمدلة والصلاة والسلام على النبي ﷺ وآله وصحبه، ثم يبيّن أصله «تحرير المنقول» للمرداوي، ويضبط اصطلاحه في الترجيح وحكاية الخلاف بين «في وجه» و«في قول» أو «على قول».</p>
            </div>
          </details>
        </div>
        <button type="button" onclick="window.openMutairi810Issue('intro')" class="w-full px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">فتح شرح مقدمة المتن ←</button>
      </div>`;

    const bookCards = mf.books.map(book => {
      const sc = book.status_counts || {};
      const comp = sc.complete || 0;
      const part = sc.partial_branches || 0;
      const pend = sc.pending_sharh || 0;
      const bookOrdLabel = BOOK_ORDINALS_AR[book.book_index] || `القسم ${book.book_index}`;

      const chRows = book.chapters.map(ch => {
        const chIntroPara = (ch.section_intro && Array.isArray(ch.section_intro.paragraphs) && ch.section_intro.paragraphs[0])
          ? ch.section_intro.paragraphs[0]
          : '';
        return `
          <button type="button" onclick="window.openMutairi810Issue('${ch.start_issue}')" class="w-full text-right px-2.5 py-2 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition block cursor-pointer space-y-1">
            <div class="flex items-center justify-between gap-2 text-xs">
              <span class="font-bold text-[var(--foreground)] leading-snug">${escHtml(ch.chapter_or_fasl)}</span>
            </div>
            ${chIntroPara ? `<p class="text-[11px] leading-relaxed text-[var(--muted-foreground)] m-0 line-clamp-2 prose-ar">${escHtml(chIntroPara)}</p>` : ''}
          </button>`;
      }).join('');

      const bookIntroHtml = (book.section_intro && Array.isArray(book.section_intro.paragraphs) && book.section_intro.paragraphs.length)
        ? `<details class="roadmap-intro-details">
             <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">تمهيد القسم</summary>
             <div class="roadmap-book-intro mt-1.5 space-y-1.5 text-xs leading-relaxed text-[var(--foreground)] prose-ar">
               ${book.section_intro.paragraphs.map(p => `<p class="m-0">${escHtml(p)}</p>`).join('')}
             </div>
           </details>`
        : '';

      return `
        <div class="roadmap-book-card rounded-xl border border-[var(--card-border)] bg-[var(--content)] p-3.5 space-y-2.5 min-w-0">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[10px] font-extrabold">${escHtml(bookOrdLabel)}</span>
          </div>
          <h4 class="text-sm font-extrabold text-[var(--foreground)] m-0 leading-snug">${escHtml(book.book_or_bab)}</h4>
          <div class="flex flex-wrap gap-1.5 text-[10px] font-bold">
            <span class="px-2 py-0.5 rounded-full tint-success border text-[var(--success)]">${(!part && !pend && comp === book.issue_count) ? '✓ مشروح بالكامل' : `شروح متاحة: ${comp}`}</span>
            ${part ? `<span class="px-2 py-0.5 rounded-full tint-chart1 border text-[var(--chart-1)]">جزئي: ${part}</span>` : ''}
            ${pend ? `<span class="px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)]">بانتظار الاستكمال: ${pend}</span>` : ''}
          </div>
          ${bookIntroHtml}
          <details class="roadmap-chapters-details">
            <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">الأبواب والفصول وتمهيداتها (${book.chapters_count})</summary>
            <div class="mt-2 space-y-1.5 max-h-72 overflow-y-auto pl-1">${chRows}</div>
          </details>
          <div class="pt-1 border-t border-[var(--card-border)] flex items-center justify-between gap-2">
            <button type="button" onclick="window.openMutairi810Book(${book.book_index})" class="flex-1 px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-bold text-[var(--foreground)] hover:text-[var(--primary)] transition cursor-pointer">تصفّح مسائل القسم ←</button>
          </div>
        </div>`;
    }).join('');

    const outroCard = `
      <div class="roadmap-book-card rounded-xl border border-[var(--card-border)] bg-[var(--content)] p-3.5 flex flex-col justify-between gap-2.5 min-w-0">
        <div class="space-y-1">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[10px] font-extrabold">الخاتمة</span>
          </div>
          <h4 class="text-sm font-extrabold text-[var(--foreground)] m-0">خاتمة كتاب «مختصر التحرير»</h4>
          <p class="text-[11px] text-[var(--muted-foreground)] m-0">بيان تمام المختصر وجمعه وحمده ودعاؤه في ختام الكتاب.</p>
        </div>
        <button type="button" onclick="window.openMutairi810Issue('outro')" class="w-full px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">فتح شرح خاتمة الكتاب ←</button>
      </div>`;

    grid.innerHTML = introCard + bookCards + outroCard;
  }

  function chapterSectionLabel(title) {
    const t = String(title || '').trim();
    if (t.includes('— فصل') || t.startsWith('فصل')) return 'تمهيد الفصل';
    if (t.startsWith('باب')) return 'تمهيد الباب';
    if (t.startsWith('مقدمة')) return 'المقدمة';
    if (t.startsWith('خاتمة')) return 'تمهيد الخاتمة';
    if (t.startsWith('تنبيه')) return 'تمهيد التنبيه';
    if (t.startsWith('مسالك')) return 'تمهيد المسلك';
    if (t.startsWith('فائدة') || t.startsWith('فوائد')) return 'تمهيد الفائدة';
    return 'تمهيد المبحث';
  }

  function renderSectionIntrosHtml(meta) {
    if (!meta) return '';

    if (meta.kind === 'intro') {
      return `
        <div class="space-y-3">
          <section class="sharh-book-intro-card space-y-3" aria-label="أقسام شرح مقدمة المتن الثلاثة">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="px-2 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-extrabold">المقدمة</span>
              <h4 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">أقسام شرح مقدمة المتن الثلاثة</h4>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
              <button type="button" onclick="const el=document.getElementById('intro-sec-1');if(el)el.scrollIntoView({behavior:'smooth',block:'start'});" class="text-right p-2.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
                <div class="font-extrabold text-[var(--primary)]">١. البسملة والحمدلة ↓</div>
                <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">الاستفتاح بالبسملة والدعاء، والحمد والشكر، والصلاة والسلام على النبي ﷺ وآله وصحبه، وأما بعد.</p>
              </button>
              <button type="button" onclick="const el=document.getElementById('intro-sec-2');if(el)el.scrollIntoView({behavior:'smooth',block:'start'});" class="text-right p-2.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
                <div class="font-extrabold text-[var(--primary)]">٢. مختصر التحرير ومصطلحاته ↓</div>
                <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">التعريف بأصل المختصر ومنهج الانتقاء، وضبط اصطلاح «في وجه» و«في/على قول»، ومقصد الاختصار والدعاء.</p>
              </button>
              <button type="button" onclick="window.openMutairi810Issue('1')" class="text-right p-2.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
                <div class="font-extrabold text-[var(--primary)]">٣. مقدمة وتعريف أصول الفقه ←</div>
                <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">موضوع العلم، وتعريف «الأصل» و«الفقه» و«أصول الفقه» لقباً و«الأصولي»، وغايته وحكم تعلّمه واستمداده.</p>
              </button>
            </div>
          </section>
        </div>`;
    }

    if (meta.kind !== 'issue') return '';
    const blocks = [];
    const bookIntro = meta.book_intro;
    const chIntro = meta.chapter_intro;
    const chLabel = chapterSectionLabel(meta.chapter_or_fasl);
    const isLogicalFirst = meta.chapter_key === '2.01' && meta.is_first_in_chapter;
    const isChapter101First = meta.chapter_key === '1.01' && meta.is_first_in_chapter;

    if (meta.is_first_in_book && !isLogicalFirst && !isChapter101First && bookIntro && Array.isArray(bookIntro.paragraphs) && bookIntro.paragraphs.length) {
      blocks.push(`
        <details class="sharh-book-intro-card sharh-chapter-intro-disclosure space-y-2.5" aria-label="تمهيد القسم">
          <summary class="flex items-center gap-2 flex-wrap cursor-pointer select-none">
            <span class="px-2 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-extrabold">تمهيد القسم</span>
            <span class="text-sm sm:text-base font-extrabold text-[var(--foreground)]">${escHtml(meta.book_or_bab)}</span>
          </summary>
          <div class="mt-2.5 space-y-2 prose-ar">
            ${bookIntro.paragraphs.map(p => `<p class="sharh-intro-para">${escHtml(p)}</p>`).join('')}
          </div>
        </details>`);
    }

    if (chIntro && Array.isArray(chIntro.paragraphs) && chIntro.paragraphs.length) {
      if (meta.is_first_in_chapter) {
        const td = chIntro.term_definition;
        const termDefParaHtml = (td && td.text)
          ? `<p class="sharh-intro-para" data-term-def="${escHtml(td.term || '')}"><strong class="text-[var(--primary)]">${escHtml(td.title || `معنى «${td.term}» لغةً واصطلاحاً`)}:</strong> ${escHtml(td.text)}</p>`
          : '';
        const mergedParas = isLogicalFirst
          ? [
              'بعد الفراغ من مقدمة المتن ومبادئ تعريف علم أصول الفقه، يشرع المصنّف رحمه الله في المقدمة المنطقية التي تضم ستة فصولٍ تأسيسيةٍ مترابطة (الدليل والنظر، والعلم وأقسامه، وأحوال المعلوم والنسب بين الحقائق، ومراتب الإدراك الحكمي وما يقابلها، والعقل، والحدّ) لضبط الآلة المعرفية التي يُبنى عليها سائر أبواب الكتاب.',
              'ويستهلّها بهذا الفصل في بيان حقيقة «الدليل» وما يتصل به من مصطلحات الاستدلال؛ فيعرّف الدالّ والدليل لغةً وشرعاً، ويحرّر وقت حصول المطلوب بالنظر، ويبيّن معنى المستدلّ وقواعد الإسلام الأربع وإطلاقات المستدَلّ، ثم يختم الفصل بتعريف النظر والفكر وتقسيم الإدراك إلى تصوّر وتصديق تمهيداً للانتقال إلى فصل العلم.'
            ]
          : chIntro.paragraphs;
        const summaryTitleHtml = isChapter101First
          ? `<span class="text-sm sm:text-base font-extrabold text-[var(--foreground)]">تعريف أصول الفقه</span>`
          : `<span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[11px] font-extrabold">${escHtml(isLogicalFirst ? 'تمهيد' : chLabel)}</span>
              <span class="text-sm sm:text-base font-extrabold text-[var(--foreground)]">${escHtml(meta.chapter_or_fasl)}</span>`;
        blocks.push(`
          <details class="sharh-chapter-intro-card sharh-chapter-intro-disclosure space-y-3" aria-label="${escHtml(isChapter101First ? 'تعريف أصول الفقه' : chLabel)}" open>
            <summary class="flex items-center gap-2 flex-wrap cursor-pointer select-none">
              ${summaryTitleHtml}
            </summary>
            <div class="mt-2.5 space-y-2 prose-ar">
              ${termDefParaHtml}
              ${mergedParas.map(p => `<p class="sharh-intro-para">${escHtml(p)}</p>`).join('')}
            </div>
          </details>`);
      } else {
        blocks.push(`
          <details class="sharh-chapter-intro-disclosure">
            <summary class="text-xs sm:text-sm">${escHtml(chLabel)}: ${escHtml(meta.chapter_or_fasl)}</summary>
            <div class="mt-2.5 space-y-2 prose-ar">
              ${chIntro.paragraphs.map(p => `<p class="sharh-intro-para text-sm">${escHtml(p)}</p>`).join('')}
            </div>
          </details>`);
      }
    }

    return blocks.length ? `<div class="space-y-3">${blocks.join('')}</div>` : '';
  }

  function renderSubItemsTree(subItems) {
    if (!Array.isArray(subItems) || !subItems.length) return '';
    const renderList = (items, depth) => `
      <ul class="space-y-1.5 ${depth > 0 ? 'mr-4 border-r border-[var(--card-border)] pr-3 mt-1.5' : 'm-0 p-0 list-none'}">
        ${items.map(si => `
          <li class="text-xs sm:text-sm leading-relaxed">
            <span class="inline-block px-1.5 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--primary)] font-bold text-[11px] ml-1.5">${escHtml(si.code)}</span>
            <span class="text-[var(--foreground)]">${escHtml(si.text || '')}</span>
            ${(si.children && si.children.length) ? renderList(si.children, depth + 1) : ''}
          </li>
        `).join('')}
      </ul>`;
    return `
      <details class="rounded-xl bg-[var(--content)] border border-[var(--card-border)] p-3">
        <summary class="text-xs font-bold text-[var(--primary)] cursor-pointer select-none">تفريع ألفاظ المسألة في المتن (${subItems.length})</summary>
        <div class="mt-2.5">${renderList(subItems, 0)}</div>
      </details>`;
  }

  function renderSidebarList(filtered) {
    const listEl = document.getElementById('issueList');
    const countEl = document.getElementById('filteredCount');
    if (countEl) countEl.textContent = String(filtered.length);
    if (!listEl) return;

    if (!filtered.length) {
      listEl.innerHTML = `<div class="p-4 text-center text-xs text-[var(--muted-foreground)]">لا توجد مسائل مطابقة للتصفية أو البحث الحالي.</div>`;
      return;
    }

    let lastChapter = '';
    const htmlParts = [];
    for (const it of filtered) {
      const chKey = `${it.book_or_bab} — ${it.chapter_or_fasl}`;
      if (chKey !== lastChapter) {
        lastChapter = chKey;
        const chTarget = it.kind === 'issue' && it.chapter_start_issue ? String(it.chapter_start_issue) : it.key;
        htmlParts.push(`
          <button
            type="button"
            onclick="window.openMutairi810Issue('${escHtml(chTarget)}')"
            title="الانتقال إلى تمهيد هذا الموضع وأول مسائله"
            class="w-full text-right px-2 pt-2.5 pb-1 text-[10px] font-extrabold text-[var(--primary)] hover:underline border-b border-[var(--card-border)]/70 bg-transparent border-x-0 border-t-0 cursor-pointer flex items-center justify-between gap-2"
          ><span class="truncate">${escHtml(it.chapter_or_fasl)}</span><span class="text-[9px] font-bold opacity-80 shrink-0">التمهيد ←</span></button>`);
      }
      const isSelected = it.key === uiState.selectedKey;
      const specialChip = it.kind === 'intro' ? 'المقدمة' : (it.kind === 'outro' ? 'الخاتمة' : '');
      const groupAxesNote = it.is_group && it.group && Array.isArray(it.group.axes) ? `${it.group.axes.length} محاور` : '';
      htmlParts.push(`
        <button
          type="button"
          data-issue-key="${escHtml(it.key)}"
          onclick="window.openMutairi810Issue('${escHtml(it.key)}')"
          class="w-full text-right p-2.5 rounded-lg border transition cursor-pointer ${isSelected ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] shadow-sm' : 'bg-[var(--content)] hover:border-[var(--primary)] text-[var(--foreground)] border-[var(--card-border)]'}"
        >
          <div class="flex items-center justify-between gap-1.5 mb-1">
            <span class="inline-flex items-center gap-1.5 min-w-0">
              <span class="w-2 h-2 rounded-full ${isSelected ? 'bg-white' : statusDotColor(it.sharh_status)} shrink-0"></span>
              ${specialChip ? `<span class="text-[11px] font-extrabold">${escHtml(specialChip)}</span>` : `<span class="text-[10px] ${isSelected ? 'text-white/85' : 'text-[var(--muted-foreground)]'} font-semibold truncate">${escHtml(it.sharh_status_label)}</span>`}
              ${groupAxesNote ? `<span class="px-1.5 py-0.5 rounded-full text-[9px] font-bold ${isSelected ? 'bg-white/20 text-white' : 'tint-primary text-[var(--primary)]'}">${escHtml(groupAxesNote)}</span>` : ''}
            </span>
          </div>
          <div class="text-xs font-bold leading-snug line-clamp-2">${escHtml(it.title)}</div>
        </button>`);
    }
    listEl.innerHTML = htmlParts.join('');
  }

  function renderDetailView(filtered) {
    const detailEl = document.getElementById('issueDetail');
    if (!detailEl) return;

    const meta = uiState.byKey.get(uiState.selectedKey) || (filtered.length ? filtered[0] : uiState.flatItems[0]);
    if (!meta) return;
    uiState.selectedKey = meta.key;

    const loaded = window.MUTAIRI_810_DATA && window.MUTAIRI_810_DATA[meta.key];
    if (!loaded) {
      detailEl.innerHTML = `
        <div class="p-8 text-center space-y-2">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-[var(--primary)] border-t-transparent animate-spin"></div>
          <div class="text-xs font-bold text-[var(--primary)]">جارٍ تحميل بيانات المسألة...</div>
        </div>`;
      loadBookBundle(meta.bundle_file || meta.book_index).then(() => {
        renderDetailView(filtered);
        // Prefetch adjacent book silently for instant prev/next
        const nextFile = resolveBundleFile(Number(meta.book_index) + 1);
        if (nextFile && nextFile !== (meta.bundle_file || resolveBundleFile(meta.book_index))) {
          loadBookBundle(nextFile).catch(() => {});
        }
      }).catch(err => {
        detailEl.innerHTML = `<div class="p-6 text-center text-xs text-red-600 font-bold">${escHtml(err.message)}</div>`;
      });
      return;
    }

    const q = uiState.searchQuery.trim();
    const navIdx = uiState.navOrder.indexOf(meta.key);
    const prevKey = navIdx > 0 ? uiState.navOrder[navIdx - 1] : null;
    const nextKey = navIdx >= 0 && navIdx < uiState.navOrder.length - 1 ? uiState.navOrder[navIdx + 1] : null;
    const prevMeta = prevKey ? uiState.byKey.get(prevKey) : null;
    const nextMeta = nextKey ? uiState.byKey.get(nextKey) : null;

    const specialBadge = meta.kind === 'intro' ? 'المقدمة' : (meta.kind === 'outro' ? 'خاتمة الكتاب' : '');
    const headingTitle = meta.is_group ? meta.title : loaded.title;
    const shortNavTitle = (m) => {
      if (!m) return '';
      const t = String(m.title || '').trim();
      return t.length > 32 ? t.slice(0, 31) + '…' : t;
    };

    let bodyHtml = '';
    if (meta.is_group && meta.group && Array.isArray(meta.group.axes)) {
      const grp = meta.group;
      const curAx = uiState.axisFilter === 'all' ? 'all' : Number(uiState.axisFilter);
      const axisFilterBar = `
        <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/65 p-3 space-y-2">
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <span class="text-xs font-extrabold text-[var(--primary)]">مسألة موحّدة مقسّمة إلى ${grp.axes.length} محاور مترابطة</span>
            <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">جميع نصوص المسائل محفوظة حرفياً دون اختصار</span>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap" role="group" aria-label="تصفية محاور الشرح الكبير على مختصر التحرير">
            <button type="button" data-sharh-axis-filter="all" class="px-2.5 py-1 rounded-lg border text-[11px] font-bold transition cursor-pointer ${curAx === 'all' ? 'active-tab' : 'inactive-tab'}">جميع المحاور (${grp.axes.length})</button>
            ${grp.axes.map(ax => `
              <button type="button" data-sharh-axis-filter="${ax.axis_index}" class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition cursor-pointer ${curAx === Number(ax.axis_index) ? 'active-tab' : 'inactive-tab'}">
                المحور ${ax.axis_index}: ${escHtml(ax.title)}
              </button>
            `).join('')}
          </div>
        </div>
      `;

      const grpIssueSet = new Set((grp.issue_numbers || []).map(Number));
      const visibleAxes = curAx === 'all' ? grp.axes : grp.axes.filter(ax => Number(ax.axis_index) === curAx);
      const axesHtml = visibleAxes.map(ax => {
        const axIssueNums = (ax.issues || []).filter(num => {
          const mRec = window.MUTAIRI_810_DATA && window.MUTAIRI_810_DATA[String(num)];
          return Boolean(mRec && !mRec.merged_inline_into_parent);
        });
        const membersHtml = axIssueNums.map(num => {
          const mRec = window.MUTAIRI_810_DATA && window.MUTAIRI_810_DATA[String(num)];
          if (!mRec) return '';
          const mergedTargetNum = Number(mRec.merged_with_issue || 0);
          const isSameGroupSibling = mergedTargetNum > 0 && grpIssueSet.has(mergedTargetNum);
          const inlineMergedChildren = (ax.issues || [])
            .map(cid => window.MUTAIRI_810_DATA && window.MUTAIRI_810_DATA[String(cid)])
            .filter(cRec => cRec && cRec.merged_inline_into_parent && Number(cRec.merged_with_issue) === Number(num));
          const baseMatn = mRec.matn_text || mRec.text || (mRec.elements && mRec.elements.fakk_wa_surah && mRec.elements.fakk_wa_surah.matn) || '';
          const combinedMatn = [baseMatn].concat(inlineMergedChildren.map(c => c.matn_text || '')).map(s => String(s || '').trim()).filter(Boolean).join('\n');
          const unitForRenderer = {
            id: `[${num}]`,
            issue_number: num,
            section_kind: 'issue',
            issue_classification: mRec.issue_classification || null,
            merged_with_issue: isSameGroupSibling ? null : (mRec.merged_with_issue || null),
            merged_with_title: isSameGroupSibling ? null : (mRec.merged_with_title || null),
            merged_direction: isSameGroupSibling ? null : (mRec.merged_direction || null),
            matn: combinedMatn,
            elements: mRec.elements || {},
            documentation: mRec.documentation || { citations: [] },
            footnotes: mRec.footnotes || [],
          };
          const pillarsHtml = (typeof window.renderSixPillarsUnifiedBody === 'function')
            ? window.renderSixPillarsUnifiedBody(unitForRenderer, q, false)
            : `<div class="p-4 text-xs">جارٍ تهيئة عارض الشرح...</div>`;
          return `
            <article id="sharh-member-${num}" class="rounded-xl border border-[var(--card-border)] bg-[var(--card)] p-3.5 sm:p-4 space-y-3">
              <div class="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--card-border)] pb-2">
                <div class="flex items-center gap-2 flex-wrap">
                  <h5 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">${escHtml(mRec.title)}</h5>
                </div>
                ${mRec.mutairi_marginal_title && mRec.mutairi_marginal_title !== mRec.title ? `<span class="text-[11px] text-[var(--muted-foreground)]">${escHtml(mRec.mutairi_marginal_title)}</span>` : ''}
              </div>
              ${renderSubItemsTree(mRec.sub_items)}
              ${pillarsHtml}
            </article>
          `;
        }).join('');

        return `
          <section id="sharh-axis-${ax.axis_index}" class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/35 p-3 sm:p-4 space-y-3.5 scroll-mt-24">
            <div class="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--card-border)] pb-2">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-xs font-extrabold">المحور ${ax.axis_index}</span>
                <h4 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">${escHtml(ax.title)}</h4>
              </div>
              <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">${(ax.issues || []).length} مسائل مدمجة في هذا المحور</span>
            </div>
            <div class="space-y-4">${membersHtml}</div>
          </section>
        `;
      }).join('');

      bodyHtml = axisFilterBar + axesHtml;
    } else if (meta.kind === 'intro') {
      const partsList = Array.isArray(loaded.parts) ? loaded.parts : [];
      const elAll = loaded.elements || {};
      const fwsAll = elAll.fakk_wa_surah || {};
      const fakkParas = String(fwsAll.fakk_al_ibarah || '').split(/\n{2,}/).map(s => s.trim()).filter(Boolean);
      let splitIdx = fakkParas.findIndex(p => p.includes('«فَهَذَا»') || p.includes('«فهذا»'));
      if (splitIdx < 0) splitIdx = Math.min(15, fakkParas.length);
      const matnSec1 = (partsList[0] && partsList[0].text) ? String(partsList[0].text).trim() : '';
      const matnSec2 = partsList.slice(1).map(p => String(p.text || '').trim()).filter(Boolean).join('\n');
      const allQuyud = Array.isArray(elAll.quyud_wa_shurut) ? elAll.quyud_wa_shurut : [];
      const quyudSec1 = allQuyud.filter(x => x && x.section !== 2);
      const quyudSec2 = allQuyud.filter(x => x && x.section === 2);

      const unitSec1 = {
        id: 'مقدمة المتن — القسم الأول',
        issue_number: null,
        section_kind: 'intro',
        issue_classification: 'dispute_branched',
        matn: matnSec1,
        elements: {
          fakk_wa_surah: { matn: matnSec1, fakk_al_ibarah: fakkParas.slice(0, splitIdx).join('\n\n'), tahrir_mahall_al_niza: '', amthilah: [] },
          branches: Array.isArray(elAll.branches) ? elAll.branches : [],
          aqwal_al_ulama: { muatamad: '', aqwal: [] },
          adillah_wa_munaqashah: [],
          sabab_al_khilaf: { found_in_sources: false, summary: '', reasons: [] },
          thamarat_al_khilaf: { summary: '', fruits: [] },
          quyud_wa_shurut: quyudSec1
        },
        documentation: loaded.documentation || { citations: [] },
        footnotes: loaded.footnotes || []
      };
      const unitSec2 = {
        id: 'مقدمة المتن — القسم الثاني',
        issue_number: null,
        section_kind: 'intro',
        issue_classification: 'fakk_only',
        matn: matnSec2,
        elements: {
          fakk_wa_surah: { matn: matnSec2, fakk_al_ibarah: fakkParas.slice(splitIdx).join('\n\n'), tahrir_mahall_al_niza: '', amthilah: [] },
          aqwal_al_ulama: { muatamad: '', aqwal: [] },
          adillah_wa_munaqashah: [],
          sabab_al_khilaf: { found_in_sources: false, summary: '', reasons: [] },
          thamarat_al_khilaf: { summary: '', fruits: [] },
          quyud_wa_shurut: quyudSec2
        },
        documentation: { citations: [] },
        footnotes: loaded.footnotes || []
      };

      const renderBody = (u) => (typeof window.renderSixPillarsUnifiedBody === 'function')
        ? window.renderSixPillarsUnifiedBody(u, q, false)
        : `<div class="p-4 text-xs">جارٍ تهيئة عارض الشرح...</div>`;

      bodyHtml = `
        <section id="intro-sec-1" class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/35 p-3.5 sm:p-5 space-y-4 scroll-mt-24">
          <div class="flex items-center gap-2 flex-wrap border-b border-[var(--card-border)] pb-2.5">
            <span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold">القسم الأول</span>
            <h4 class="text-sm sm:text-lg font-extrabold text-[var(--foreground)] m-0">البسملة والحمدلة وما يتعلق بهما</h4>
          </div>
          ${renderBody(unitSec1)}
        </section>

        <section id="intro-sec-2" class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/35 p-3.5 sm:p-5 space-y-4 scroll-mt-24">
          <div class="flex items-center gap-2 flex-wrap border-b border-[var(--card-border)] pb-2.5">
            <span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold">القسم الثاني</span>
            <h4 class="text-sm sm:text-lg font-extrabold text-[var(--foreground)] m-0">مختصر التحرير ومصطلحاته</h4>
          </div>
          ${renderBody(unitSec2)}
        </section>

        <section id="intro-sec-3" class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/35 p-3.5 sm:p-5 space-y-3.5 scroll-mt-24">
          <div class="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--card-border)] pb-2.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold">القسم الثالث</span>
              <h4 class="text-sm sm:text-lg font-extrabold text-[var(--foreground)] m-0">مقدمة وتعريف أصول الفقه</h4>
            </div>
            <button type="button" onclick="window.openMutairi810Book(1)" class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">فتح القسم كاملاً ←</button>
          </div>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0 leading-relaxed">
            يتناول هذا القسم المبادئ التأسيسية لعلم أصول الفقه (١٢ مسألة مستقلة مرتّبة في ثلاث وحدات متكاملة): موضوع العلم، وتعريف «الأصل» و«الفقه» و«أصول الفقه» لقباً و«الأصولي»، ثم غاية العلم وحكم تعلّمه واستمداده.
          </p>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
            <button type="button" onclick="window.openMutairi810Issue('1')" class="text-right p-3 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
              <div class="font-extrabold text-[var(--primary)]">١. موضوع العلم وتعريف أصول الفقه والأصولي ←</div>
              <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">موضوع كل علم وموضوع الأصول، وتعريف الأصل والفقه والفقيه وأصول الفقه لقباً والأصولي.</p>
            </button>
            <button type="button" onclick="window.openMutairi810Issue('10')" class="text-right p-3 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
              <div class="font-extrabold text-[var(--primary)]">٢. غاية أصول الفقه وحكم تعلّمه ←</div>
              <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">معرفة أحكام الله والعمل بها، وحكم تعلّمه فرض كفاية، وأولوية تقديمه على الفقه.</p>
            </button>
            <button type="button" onclick="window.openMutairi810Issue('12')" class="text-right p-3 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer space-y-1">
              <div class="font-extrabold text-[var(--primary)]">٣. استمداد علم أصول الفقه ←</div>
              <p class="m-0 text-[var(--muted-foreground)] leading-relaxed">استمداده من أصول الدين، واللغة العربية، وتصوّر الأحكام الشرعية.</p>
            </button>
          </div>
        </section>`;
    } else if (loaded.sharh_status === 'pending_sharh') {
      const matn = String(loaded.matn_text || '').trim();
      const formattedPendingMatn = (typeof window.renderFormattedMatnHtml === 'function')
        ? window.renderFormattedMatnHtml(matn, q, loaded.footnotes)
        : `<p class="sharh-matn-para">${escHtml(matn)}</p>`;
      bodyHtml = `
        <div class="p-4 sm:p-5 rounded-xl tint-primary border space-y-2.5">
          <div class="flex items-center justify-between flex-wrap gap-2">
            <span class="text-xs sm:text-sm font-bold text-[var(--primary)]">متن «مختصر التحرير» (لابن النجار الفتوحي)</span>
          </div>
          <blockquote class="matn-text sharh-matn-box-text text-base sm:text-xl font-bold m-0">${formattedPendingMatn}</blockquote>
        </div>
        ${renderSubItemsTree(loaded.sub_items)}
        <div class="p-5 rounded-xl tint-warning border space-y-2">
          <div class="flex items-center gap-2 flex-wrap">
            ${statusBadgeHtml('pending_sharh', false)}
            ${loaded.mutairi_marginal_title ? `<span class="text-xs font-bold text-[var(--foreground)]">العنوان الجانبي: «${escHtml(loaded.mutairi_marginal_title)}»</span>` : ''}
          </div>
          <p class="text-xs sm:text-sm text-[var(--foreground)] prose-ar m-0 leading-relaxed">
            أُفردت هذه المسألة في موضعها الصحيح من الكتاب بنصها المشكول وفروعها دون دمجها مع جارتها، وهي <strong>بانتظار استكمال الشرح</strong> بالمنهجية السداسية الموحّدة.
          </p>
        </div>`;
    } else {
      const unitForRenderer = {
        id: meta.kind === 'issue' ? `[${meta.issue_number}]` : meta.title,
        issue_number: meta.kind === 'issue' ? meta.issue_number : null,
        section_kind: meta.kind,
        issue_classification: loaded.issue_classification || meta.issue_classification || null,
        merged_with_issue: loaded.merged_with_issue || meta.merged_with_issue || null,
        merged_with_title: loaded.merged_with_title || meta.merged_with_title || null,
        merged_direction: loaded.merged_direction || meta.merged_direction || null,
        matn: loaded.matn_text || loaded.text || (loaded.elements && loaded.elements.fakk_wa_surah && loaded.elements.fakk_wa_surah.matn) || '',
        elements: loaded.elements || {},
        documentation: loaded.documentation || { citations: [] },
        footnotes: loaded.footnotes || [],
      };
      const pillarsHtml = (typeof window.renderSixPillarsUnifiedBody === 'function')
        ? window.renderSixPillarsUnifiedBody(unitForRenderer, q, false)
        : `<div class="p-4 text-xs">جارٍ تهيئة عارض الشرح...</div>`;

      const partialNotice = (loaded.sharh_status === 'partial_branches' && Array.isArray(loaded.pending_sub_items) && loaded.pending_sub_items.length)
        ? `<div class="p-3.5 rounded-xl tint-chart1 border text-xs sm:text-sm space-y-1">
             <div class="font-bold text-[var(--chart-1)]">تنبيه استكمال الفروع</div>
             <p class="m-0 text-[var(--foreground)]">الفروع الآتية من هذه المسألة بانتظار استكمال شرحها المستقل: <strong>${escHtml(loaded.pending_sub_items.join('، '))}</strong>.</p>
           </div>`
        : '';

      bodyHtml = renderSubItemsTree(loaded.sub_items) + pillarsHtml + partialNotice;
    }

    const navButtons = (compactTop) => `
      <div class="flex items-center justify-between gap-2 flex-wrap ${compactTop ? 'pb-3 border-b border-[var(--card-border)]' : 'pt-4 border-t border-[var(--card-border)]'}">
        <button
          type="button"
          ${prevMeta ? `onclick="window.openMutairi810Issue('${escHtml(prevMeta.key)}')"` : 'disabled'}
          title="${prevMeta ? escHtml(prevMeta.title) : ''}"
          class="px-3 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition max-w-[44%] truncate ${prevMeta ? 'hover:border-[var(--primary)] hover:text-[var(--primary)] cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
        >→ السابق${prevMeta ? `: ${escHtml(shortNavTitle(prevMeta))}` : ''}</button>
        <div class="flex items-center gap-1.5">
          <button type="button" onclick="window.showMutairi810Roadmap()" class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-semibold cursor-pointer">خريطة الأبواب</button>
          <input
            type="number"
            min="1"
            max="810"
            placeholder="انتقال برقم المسألة"
            class="w-32 px-2 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs text-center"
            onkeydown="if(event.key==='Enter'){const v=parseInt(this.value,10);if(v>=1&&v<=810){window.openMutairi810Issue(String(v));this.value='';}}"
          />
        </div>
        <button
          type="button"
          ${nextMeta ? `onclick="window.openMutairi810Issue('${escHtml(nextMeta.key)}')"` : 'disabled'}
          title="${nextMeta ? escHtml(nextMeta.title) : ''}"
          class="px-3 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition max-w-[44%] truncate ${nextMeta ? 'hover:border-[var(--primary)] hover:text-[var(--primary)] cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
        >التالي${nextMeta ? `: ${escHtml(shortNavTitle(nextMeta))}` : ''} ←</button>
      </div>`;

    const sectionIntrosHtml = renderSectionIntrosHtml(meta);

    detailEl.innerHTML = `
      ${navButtons(true)}
      ${sectionIntrosHtml}
      <header class="border-b border-[var(--card-border)] pb-4 space-y-2.5" data-issue-key="${escHtml(meta.key)}" data-issue-number="${meta.kind === 'issue' ? meta.issue_number : ''}">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5">
          <div class="space-y-1.5 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-[11px] font-semibold text-[var(--muted-foreground)]">
              <span>${escHtml(meta.book_or_bab)}</span>
              ${meta.chapter_or_fasl && meta.chapter_or_fasl !== meta.book_or_bab ? `<span>←</span><span>${escHtml(meta.chapter_or_fasl)}</span>` : ''}
            </div>
            <div class="flex flex-wrap items-center gap-2">
              ${specialBadge ? `<span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold">${escHtml(specialBadge)}</span>` : ''}
              ${statusBadgeHtml(loaded.sharh_status, false)}
              ${(meta.is_group && meta.mutairi_marginal_title)
                ? `<span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] text-[var(--muted-foreground)]">${escHtml(meta.mutairi_marginal_title)}</span>`
                : ((loaded.mutairi_marginal_title && loaded.mutairi_marginal_title !== loaded.title && meta.kind === 'issue')
                  ? `<span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] text-[var(--muted-foreground)]">${escHtml(loaded.mutairi_marginal_title)}</span>`
                  : '')}
            </div>
            <h3 class="text-base sm:text-xl font-extrabold text-[var(--foreground)] m-0 leading-snug">${escHtml(headingTitle)}</h3>
          </div>
          <div class="flex flex-col items-end gap-2 shrink-0 self-end sm:self-start">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <a href="#shuruh/${escHtml(meta.key)}" onclick="if(typeof window.openShuruhIssue810==='function'){window.openShuruhIssue810('${escHtml(meta.key)}', null, { resetFilters: true });return false;}" class="px-2.5 py-1.5 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition whitespace-nowrap">الشروح التسعة ←</a>
              <a href="#tatawwur/${escHtml(meta.key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('tatawwur/${escHtml(meta.key)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition whitespace-nowrap">تطور المسألة ←</a>
            </div>
            <div class="card-actions-group" aria-label="إجراءات المسألة">
              <button type="button" onclick="window.copyMutairi810Link('${escHtml(meta.key)}')" class="card-action-icon" title="رابط المسألة" aria-label="نسخ رابط المسألة">🔗</button>
              <button type="button" onclick="window.copyMutairi810Issue('${escHtml(meta.key)}')" class="card-action-icon" title="نسخ المسألة" aria-label="نسخ المسألة">📋</button>
              <button type="button" onclick="window.openSuggestionForIssue && window.openSuggestionForIssue('${escHtml(meta.key)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذه المسألة" aria-label="إرسال ملاحظة">💬</button>
            </div>
          </div>
        </div>
      </header>
      <div class="space-y-4">${bodyHtml}</div>
      ${navButtons(false)}
    `;

    detailEl.querySelectorAll('[data-sharh-axis-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        const rawVal = btn.getAttribute('data-sharh-axis-filter') || 'all';
        uiState.axisFilter = rawVal === 'all' ? 'all' : Number(rawVal);
        renderDetailView(filtered);
      });
    });

    if (uiState.pendingAxisScroll) {
      const targetAx = uiState.pendingAxisScroll;
      uiState.pendingAxisScroll = null;
      requestAnimationFrame(() => {
        const el = detailEl.querySelector(`#sharh-axis-${targetAx}`);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' });
          el.classList.add('ring-2', 'ring-[var(--primary)]');
          setTimeout(() => el.classList.remove('ring-2', 'ring-[var(--primary)]'), 2200);
        }
      });
    }
  }

  function renderTab() {
    if (!ensureIndexBuilt()) return;
    renderBookFilterPills();
    syncStatusFilterButtons();

    const roadmapPanel = document.getElementById('sharhRoadmapPanel');
    const masterGrid = document.getElementById('sharhMasterDetailGrid');
    const filtered = getFilteredItems();

    if (uiState.showRoadmap && uiState.bookFilter === 'all' && uiState.statusFilter === 'all' && !uiState.searchQuery.trim()) {
      if (roadmapPanel) roadmapPanel.classList.remove('hidden');
      if (masterGrid) masterGrid.classList.add('hidden');
      renderSectionSubNav();
      renderRoadmapView();
      if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
      return;
    }

    if (roadmapPanel) roadmapPanel.classList.add('hidden');
    if (masterGrid) masterGrid.classList.remove('hidden');
    if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();

    if (filtered.length && !filtered.some(x => x.key === uiState.selectedKey)) {
      uiState.selectedKey = filtered[0].key;
    }
    renderSectionSubNav();
    renderSidebarList(filtered);
    renderDetailView(filtered);
  }

  function openKey(key, opts) {
    ensureIndexBuilt();
    const rawK = String(key || '1');
    const resolved = resolveSharhKey(rawK);
    const meta = uiState.byKey.get(resolved.primaryKey) || uiState.byKey.get('1');
    if (!meta) return;

    if (uiState.selectedKey !== meta.key) {
      uiState.axisFilter = 'all';
    }
    if (resolved.isSecondary && resolved.axisIndex) {
      uiState.axisFilter = 'all';
      uiState.pendingAxisScroll = resolved.axisIndex;
    }

    uiState.selectedKey = meta.key;
    uiState.showRoadmap = false;
    if (opts && opts.resetFilters) {
      uiState.bookFilter = 'all';
      uiState.statusFilter = 'all';
      uiState.searchQuery = '';
      const inp = document.getElementById('sharhLocalSearch');
      if (inp) inp.value = '';
    } else if (meta.kind === 'intro' || meta.kind === 'outro') {
      if (uiState.bookFilter !== 'all' && uiState.bookFilter !== meta.kind) {
        uiState.bookFilter = 'all';
      }
    } else if (uiState.bookFilter !== 'all' && Number(uiState.bookFilter) !== Number(meta.book_index)) {
      uiState.bookFilter = Number(meta.book_index);
    }
    if (uiState.statusFilter !== 'all' && meta.sharh_status !== uiState.statusFilter) {
      uiState.statusFilter = 'all';
    }

    if (window.state && window.state.activeTab !== 'sharh' && typeof window.switchTab === 'function') {
      window.switchTab('sharh', { skipHash: true, skipScroll: true });
    }

    renderTab();
    if (typeof window.updateUrlHash === 'function' && !(opts && opts.skipHash)) {
      window.updateUrlHash(`sharh/${meta.key}`);
    }
    if (window.innerWidth < 768 && typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }
    const detailEl = document.getElementById('issueDetail');
    if (detailEl && !(opts && opts.skipScroll) && !resolved.isSecondary) {
      detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function searchForGlobal(rawQuery, qNorm) {
    if (!ensureIndexBuilt()) return [];
    const parsedNum = parseIssueNumQuery(rawQuery);
    if (parsedNum) {
      const resolved = resolveSharhKey(String(parsedNum.num));
      const it = uiState.byKey.get(resolved.primaryKey);
      if (!it) return [];
      const axNote = resolved.isSecondary && resolved.axisIndex ? ` • المحور ${resolved.axisIndex}` : '';
      return [{
        key: String(parsedNum.num),
        title: it.title,
        meta: `${it.book_or_bab}${axNote} • ${it.sharh_status_label}`,
        status: it.sharh_status,
      }];
    }
    if (!qNorm || qNorm.length < 2) return [];
    const hits = [];
    for (const it of uiState.flatItems) {
      if (it._search.includes(qNorm)) {
        hits.push({
          key: it.key,
          title: it.title,
          meta: `${it.book_or_bab} • ${it.sharh_status_label}`,
          status: it.sharh_status,
        });
        if (hits.length >= 8) break;
      }
    }
    return hits;
  }

  function initControls() {
    if (uiState.initialized) return;
    uiState.initialized = true;

    document.querySelectorAll('#sharhStatusFilters button[data-sharh-status]').forEach(btn => {
      btn.addEventListener('click', () => {
        const st = btn.getAttribute('data-sharh-status') || 'all';
        uiState.statusFilter = st;
        uiState.showRoadmap = (st === 'all' && uiState.bookFilter === 'all' && !uiState.searchQuery.trim());
        renderTab();
      });
    });

    const searchInput = document.getElementById('sharhLocalSearch');
    const clearBtn = document.getElementById('sharhLocalSearchClear');
    if (searchInput) {
      searchInput.addEventListener('input', () => {
        uiState.searchQuery = searchInput.value || '';
        if (clearBtn) clearBtn.classList.toggle('hidden', !uiState.searchQuery.trim());
        if (uiState.searchQuery.trim()) {
          uiState.showRoadmap = false;
        }
        renderTab();
      });
      searchInput.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') {
          const p = parseIssueNumQuery(searchInput.value);
          if (p) openKey(String(p.num), { resetFilters: false });
        }
      });
    }
    if (clearBtn && searchInput) {
      clearBtn.addEventListener('click', () => {
        searchInput.value = '';
        uiState.searchQuery = '';
        clearBtn.classList.add('hidden');
        renderTab();
      });
    }

    const pillarSel = document.getElementById('pillarFocus');
    if (pillarSel) {
      pillarSel.addEventListener('change', () => {
        if (window.state) window.state.pillarFocus = pillarSel.value;
        if (!uiState.showRoadmap) renderTab();
      });
    }
  }

  // Public API
  window.MUTAIRI_810_UI = {
    renderTab: function () {
      initControls();
      renderTab();
    },
    openKey,
    openBook: function (bookIndex) {
      initControls();
      ensureIndexBuilt();
      uiState.bookFilter = Number(bookIndex);
      uiState.showRoadmap = false;
      const list = getFilteredItems();
      if (list.length) uiState.selectedKey = list[0].key;
      renderTab();
    },
    setQuery: function (q) {
      initControls();
      const val = String(q || '');
      uiState.searchQuery = val;
      const inp = document.getElementById('sharhLocalSearch');
      const clr = document.getElementById('sharhLocalSearchClear');
      if (inp && inp.value !== val) inp.value = val;
      if (clr) clr.classList.toggle('hidden', !val.trim());
      if (val.trim()) uiState.showRoadmap = false;
      renderTab();
    },
    showRoadmap: function () {
      initControls();
      uiState.bookFilter = 'all';
      uiState.statusFilter = 'all';
      uiState.searchQuery = '';
      uiState.showRoadmap = true;
      const inp = document.getElementById('sharhLocalSearch');
      if (inp) inp.value = '';
      renderTab();
      if (typeof window.updateUrlHash === 'function') window.updateUrlHash('sharh');
    },
    searchForGlobal,
    isRoadmapVisible: function () {
      return uiState.showRoadmap;
    },
    getSelectedKey: function () {
      return uiState.selectedKey;
    },
  };

  window.openMutairi810Issue = function (key, opts) {
    initControls();
    openKey(key, opts);
  };
  window.openMutairi810Book = function (bookIndex) {
    window.MUTAIRI_810_UI.openBook(bookIndex);
  };
  window.showMutairi810Roadmap = function () {
    window.MUTAIRI_810_UI.showRoadmap();
  };

  window.copyMutairi810Link = function (key) {
    ensureIndexBuilt();
    const resolved = resolveSharhKey(key || uiState.selectedKey || '1');
    const meta = uiState.byKey.get(resolved.primaryKey) || uiState.byKey.get(String(key || '1'));
    const k = meta ? meta.key : String(key || '1');
    const label = meta ? meta.title : `المسألة ${k}`;
    if (typeof window.copyDeepLink === 'function') {
      window.copyDeepLink(`sharh/${k}`, label);
    }
  };

  window.copyMutairi810Issue = function (key) {
    ensureIndexBuilt();
    const resolved = resolveSharhKey(key || uiState.selectedKey || '1');
    const meta = uiState.byKey.get(resolved.primaryKey) || uiState.byKey.get(String(key || '1'));
    if (!meta) return;
    const store = window.MUTAIRI_810_DATA || {};
    const fmtUnit = typeof window.formatUnitMarkdown === 'function' ? window.formatUnitMarkdown : null;

    const formatRec = (rec, fallbackTitle) => {
      if (!rec) return '';
      const matn = rec.matn_text || rec.text || (rec.elements && rec.elements.fakk_wa_surah && rec.elements.fakk_wa_surah.matn) || '';
      if (fmtUnit && rec.elements) {
        return fmtUnit({
          title: rec.title || fallbackTitle || meta.title,
          matn,
          elements: rec.elements,
          documentation: rec.documentation || { citations: [] },
        });
      }
      return `## ${rec.title || fallbackTitle || meta.title}\n\n${matn ? `### متن مختصر التحرير\n> ${matn}` : ''}`.trim();
    };

    let md = '';
    if (meta.is_group && meta.group && Array.isArray(meta.group.axes)) {
      const grp = meta.group;
      const curAx = uiState.axisFilter === 'all' ? 'all' : Number(uiState.axisFilter);
      const visibleAxes = curAx === 'all' ? grp.axes : grp.axes.filter(ax => Number(ax.axis_index) === curAx);
      const parts = [`# ${meta.title}`];
      visibleAxes.forEach(ax => {
        parts.push(`\n## المحور ${ax.axis_index}: ${ax.title}`);
        (ax.issues || []).forEach(num => {
          const rec = store[String(num)];
          if (rec) parts.push(formatRec(rec, rec.title));
        });
      });
      md = parts.filter(Boolean).join('\n\n');
    } else {
      const loaded = store[meta.key];
      if (!loaded) {
        if (typeof window.showToast === 'function') window.showToast('يرجى الانتظار حتى يكتمل تحميل نص المسألة');
        return;
      }
      md = formatRec(loaded, meta.title);
    }

    if (md && typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(md, 'تم نسخ المسألة بنجاح');
    }
  };

  // If user landed directly on #sharh or #sharh/<key> before this deferred script executed, render immediately
  if (window.state && window.state.activeTab === 'sharh') {
    const h = String(window.location.hash || '').replace(/^#\/?/, '');
    const m = /^sharh\/(intro|outro|\d{1,3})$/i.exec(h);
    if (m) {
      initControls();
      openKey(m[1].toLowerCase(), { skipHash: true, skipScroll: true });
    } else {
      window.MUTAIRI_810_UI.renderTab();
    }
  }
})();
