/* سادساً: تطور المسائل الأصولية عند الحنابلة — على التسلسل الصافي لمختصر التحرير [1]–[810] والتبويب الحرفي لابن النجار (12 باباً و105 فصول) */
(function () {
  'use strict';
  const V = '?v=' + encodeURIComponent(window.APP_BUILD_VERSION || '20261228.0705');
  const bookCache = {};
  const bookLoading = {};

  const AR_DIGITS = '٠١٢٣٤٥٦٧٨٩';
  const toArDigits = s => String(s == null ? '' : s).replace(/[0-9]/g, d => AR_DIGITS[Number(d)]);
  const fmtArInt = n => toArDigits(Number(n || 0).toLocaleString('en-US')).replace(/,/g, '٬');
  const fmtArDec = n => toArDigits(Number(n || 0).toFixed(2)).replace(/\./g, '٫');
  const fmtVolCountAr = n => {
    const num = Number(n || 0);
    return `${fmtArInt(num)} ${num >= 11 ? 'مجلداً' : 'مجلدات'}`;
  };

  const SVG_BOOKS_ICON = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20"/><path d="M8 7h8"/><path d="M8 11h6"/></svg>';
  const SVG_VOL_ICON = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20"/></svg>';
  const SVG_PDF_ICON = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>';
  const SVG_DL_ICON = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>';
  const SVG_INTRO_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>';

  const INDEX_VOL_SECTIONS = [
    { num: '١', title: 'كشّاف الآيات القرآنية الكريمة', desc: 'مرتَّب على ترتيب سور المصحف الشريف وآياته مع الإحالة الدقيقة لمواضع الاستشهاد في المجلدات.' },
    { num: '٢', title: 'كشّاف الأحاديث والآثار', desc: 'جامع للأحاديث النبوية وآثار الصحابة والتابعين وروايات الإمام أحمد المستدل بها في مسائل الكتاب.' },
    { num: '٣', title: 'كشّاف الأعلام والفرق والمذاهب', desc: 'يشمل أئمة الحنابلة وسائر الأصوليين والفرق المذكورة عبر الأطوار الثلاثة للمذهب.' },
    { num: '٤', title: 'كشّاف الكتب والمصنفات', desc: 'مسرد لمصادر الكتاب الأربعة والعشرين والمؤلفات الأصولية والفقهية المحال إليها.' },
    { num: '٥', title: 'كشّاف القواعد والضوابط الأصولية والفقهية', desc: 'مفتاح سريع للقواعد والضوابط الكلية والتفريعات الفقهية المبنية عليها.' },
    { num: '٦', title: 'الفهرس التفصيلي والثبت العام [١]–[٨١٠]', desc: 'فهرس هجائي وموضوعي شامل لمسائل «مختصر التحرير» [١]–[٨١٠] ومقدمة المتن وخاتمته عبر المجلدات.' }
  ];

  const st = {
    bookFilter: 'all',     // 'all' | 1..12 (Ibn al-Najjar's literal books)
    coverageFilter: 'all', // 'all' | 'covered' | 'pending'
    vol: -1,               // -1 = all printed volumes; 1..N = active printed volume
    showcaseVol: 1,
    modalShowcaseVol: 1,
    inlineCardsOpen: false,
    indexVolView: false,
    q: '',
    selKey: 'intro',       // 'intro' | '1'..'810' | 'outro'
    subTab: 'texts',       // 'texts' | 'analysis' | 'all'
    viewMode: 'by_axis',   // 'by_axis' (default: chronological inside each axis) | 'timeline' (unified chronological)
    axisFilter: 'all',     // 'all' | 1..N
    pendingAxisScroll: null
  };

  window.TATAWWUR_810_DATA = window.TATAWWUR_810_DATA || {};
  window.TATAWWUR_810_REGISTER = function (bookIdx, arr) {
    bookCache[Number(bookIdx)] = arr;
    if (Array.isArray(arr)) {
      arr.forEach(it => {
        if (it && it.key) window.TATAWWUR_810_DATA[String(it.key)] = it;
      });
    }
  };

  let __indexCache = null;

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
  const fmtQuranHtml = s => esc(s).replace(/﴿([^﴾]+)﴾/g, '<span class="tw-quran-ayah">﴿$1﴾</span>');
  const toAscii = s => String(s || '')
    .replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
    .replace(/[۰-۹]/g, d => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)));
  const norm = s => toAscii(String(s || ''))
    .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/ى/g, 'ي')
    .replace(/ة/g, 'ه')
    .replace(/ؤ/g, 'و')
    .replace(/ئ/g, 'ي')
    .toLowerCase();
  const root = () => document.getElementById('tatawwurRoot');

  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = res;
      s.onerror = rej;
      document.head.appendChild(s);
    });
  }

  let __manifestPromise = null;
  function ensureManifest() {
    if (window.TATAWWUR_810_MANIFEST) return Promise.resolve();
    if (!__manifestPromise) {
      __manifestPromise = loadScript('./data/tatawwur_810/manifest.js' + V).catch(err => {
        __manifestPromise = null;
        throw err;
      });
    }
    return __manifestPromise;
  }

  function bundleNumForBook(bookIdx) {
    const b = Number(bookIdx);
    if (!Number.isFinite(b) || b <= 0) return 1;
    const M = window.TATAWWUR_810_MANIFEST;
    if (M && Array.isArray(M.books)) {
      const hit = M.books.find(x => Number(x.book_index) === b);
      if (hit && hit.file) {
        const m = /book_(\d+)\.js/i.exec(String(hit.file));
        if (m) return parseInt(m[1], 10);
      }
    }
    return Math.min(12, Math.max(1, b));
  }

  function ensureBook(bookIdx) {
    const b = bundleNumForBook(bookIdx);
    if (bookCache[b]) return Promise.resolve();
    if (!bookLoading[b]) {
      const pad = String(b).padStart(2, '0');
      bookLoading[b] = loadScript(`./data/tatawwur_810/book_${pad}.js` + V).catch(err => {
        delete bookLoading[b];
        throw err;
      });
    }
    return bookLoading[b];
  }

  function formatPagesLabel(pp) {
    if (!Array.isArray(pp) || !pp.length) return '';
    return pp.length === 1 ? `ص ${pp[0]}` : `ص ${pp[0]}–${pp[pp.length - 1]}`;
  }

  function formatKeyBadge(item) {
    if (!item) return '';
    if (item.kind === 'intro') return 'مقدمة المتن';
    if (item.kind === 'outro') return 'خاتمة الكتاب';
    if (item.rng || item.display_range) return String(item.rng || item.display_range);
    return `[${item.num || item.issue_number || item.k || item.key}]`;
  }

  function resolveTatawwurKey(rawKey) {
    const k = String(rawKey == null ? '' : rawKey).trim();
    if (window.ISSUE_GROUPS_MAP && typeof window.ISSUE_GROUPS_MAP.resolveKey === 'function') {
      const r = window.ISSUE_GROUPS_MAP.resolveKey(k);
      if (r && r.isGrouped) {
        return { key: r.key, axisIndex: r.axisIndex, isSecondary: r.isSecondary, group: r.group };
      }
    }
    const idx = __indexCache && __indexCache.ready ? __indexCache : null;
    if (idx) {
      const hit = idx.byKey.get(k);
      if (hit && hit.merged_into) {
        return { key: String(hit.merged_into), axisIndex: hit.axis_index || null, isSecondary: true, group: null };
      }
    }
    return { key: k, axisIndex: null, isSecondary: false, group: null };
  }

  function formatCoversLabel(nums) {
    if (!Array.isArray(nums) || nums.length <= 1) return '';
    const s = nums.slice().sort((a, b) => a - b);
    if (s[s.length - 1] - s[0] + 1 === s.length) {
      return `يشمل المسائل [${s[0]}]–[${s[s.length - 1]}]`;
    }
    return 'يشمل المسائل ' + s.map(n => `[${n}]`).join('، ');
  }

  function getMasterIndex() {
    if (__indexCache && __indexCache.ready) return __indexCache;
    const M = window.TATAWWUR_810_MANIFEST;
    if (!M || !Array.isArray(M.items)) {
      return {
        ready: false,
        books: [],
        bookByIdx: new Map(),
        items: [],
        visibleItems: [],
        byKey: new Map(),
        stats: { total_issues: 810, covered_issues: 640, pending_issues: 170, primary_entries_total: 0, total_sources: 24 }
      };
    }
    const bookByIdx = new Map();
    (M.books || []).forEach(b => bookByIdx.set(Number(b.book_index), b));
    const byKey = new Map();
    const items = M.items.map(raw => {
      const bObj = bookByIdx.get(Number(raw.b));
      const axesStr = Array.isArray(raw.axes) ? raw.axes.map(a => `${a.title || ''} ${a.range_label || ''}`).join(' ') : '';
      const mrgStr = Array.isArray(raw.mrg) ? raw.mrg.join(' ') : '';
      const it = {
        k: String(raw.k),
        kind: raw.kind || 'issue',
        num: raw.num != null ? Number(raw.num) : null,
        b: Number(raw.b),
        bT: bObj ? bObj.title : '',
        ch: Number(raw.ch || 0),
        chT: raw.chT || '',
        t: raw.t || '',
        mg: raw.mg || '',
        pp: Array.isArray(raw.pp) ? raw.pp : [],
        st: raw.st || 'pending',
        n: Number(raw.n || 0),
        lnk: Number(raw.lnk || 0),
        hasAn: Boolean(raw.hasAn),
        mn: raw.mn || '',
        grp: raw.grp || null,
        rng: raw.rng || null,
        mrg: Array.isArray(raw.mrg) ? raw.mrg : null,
        merged_into: raw.merged_into ? String(raw.merged_into) : null,
        axis_index: raw.axis_index ? Number(raw.axis_index) : null,
        axes: Array.isArray(raw.axes) ? raw.axes : null,
        searchBlob: norm(`${raw.k} ${raw.rng || ''} ${mrgStr} ${raw.t || ''} ${raw.mg || ''} ${raw.chT || ''} ${bObj ? bObj.title : ''} ${axesStr} ${raw.mn || ''}`)
      };
      byKey.set(it.k, it);
      return it;
    });

    // Fold secondary merged items' titles into their primary item's searchBlob for complete searchability
    items.forEach(it => {
      if (it.merged_into) {
        const host = byKey.get(it.merged_into);
        if (host) {
          host.searchBlob += ' ' + norm(`${it.k} ${it.t} ${it.mg}`);
        }
      }
    });

    const visibleItems = items.filter(it => !it.merged_into);

    __indexCache = {
      ready: true,
      manifest: M,
      books: M.books || [],
      bookByIdx,
      items,
      visibleItems,
      byKey,
      stats: M.stats || {}
    };
    return __indexCache;
  }

  function getPrintedLibrary() {
    if (Array.isArray(window.TATAWWUR_810_PRINTED_LIBRARY) && window.TATAWWUR_810_PRINTED_LIBRARY.length) {
      return window.TATAWWUR_810_PRINTED_LIBRARY;
    }
    return [];
  }

  function itemMatchesPrintedVol(item, printedVolNum) {
    if (printedVolNum < 0) return true;
    const lib = getPrintedLibrary();
    const pv = lib.find(v => Number(v.vol) === Number(printedVolNum));
    if (!pv || pv.isIndexVolume) return true;
    if (item.kind === 'intro') return Number(pv.vol) === 1;
    if (item.kind === 'outro') return Number(pv.vol) === lib.filter(x => !x.isIndexVolume).length;
    if (typeof pv.issueStart === 'number' && typeof pv.issueEnd === 'number' && item.num != null) {
      return item.num >= pv.issueStart && item.num <= pv.issueEnd;
    }
    return true;
  }

  function getPrintedVolForKey(key) {
    const lib = getPrintedLibrary();
    if (!lib.length) return null;
    const k = String(key || '');
    if (k === 'intro') return 1;
    const contentVols = lib.filter(v => !v.isIndexVolume);
    if (k === 'outro') return contentVols.length ? Number(contentVols[contentVols.length - 1].vol) : 1;
    const num = parseInt(k, 10);
    if (!isNaN(num)) {
      const hit = contentVols.find(v => typeof v.issueStart === 'number' && typeof v.issueEnd === 'number' && num >= v.issueStart && num <= v.issueEnd);
      if (hit) return Number(hit.vol);
    }
    return 1;
  }

  function getFilteredItems() {
    const idx = getMasterIndex();
    if (!idx.ready) return [];
    const qRaw = st.q.trim();
    const qAscii = toAscii(qRaw).replace(/^[\[#\s]+|[\]\s]+$/g, '');
    const qNorm = norm(qRaw);

    if (/^\d{1,3}$/.test(qAscii)) {
      const resolved = resolveTatawwurKey(String(parseInt(qAscii, 10)));
      const exact = idx.byKey.get(resolved.key);
      if (exact) {
        const matchesFilters =
          (st.bookFilter === 'all' || exact.b === Number(st.bookFilter)) &&
          (st.coverageFilter === 'all' || exact.st === st.coverageFilter) &&
          itemMatchesPrintedVol(exact, st.vol);
        if (matchesFilters) return [exact];
      }
    }

    return idx.visibleItems.filter(it => {
      if (st.bookFilter !== 'all') {
        if (it.kind === 'intro' || it.kind === 'outro') {
          if (st.bookFilter !== it.kind) return false;
        } else if (it.b !== Number(st.bookFilter)) {
          return false;
        }
      }
      if (st.coverageFilter !== 'all' && it.kind === 'issue' && it.st !== st.coverageFilter) return false;
      if (st.coverageFilter === 'pending' && it.kind !== 'issue') return false;
      if (!itemMatchesPrintedVol(it, st.vol)) return false;
      if (qNorm && !it.searchBlob.includes(qNorm)) return false;
      return true;
    });
  }

  function prevNextFor(key, filtered) {
    const hasNarrowFilter = Boolean(st.q.trim() || st.coverageFilter !== 'all' || st.vol >= 0);
    const list = (hasNarrowFilter && filtered && filtered.length) ? filtered : getMasterIndex().visibleItems;
    const i = list.findIndex(it => it.k === String(key));
    if (i < 0) return { prev: null, next: null };
    return {
      prev: i > 0 ? list[i - 1] : null,
      next: i < list.length - 1 ? list[i + 1] : null
    };
  }

  /* -------------------- Accordion State Persistence -------------------- */

  const TEXTS_MODE_KEY = 'hanbali_tatawwur_texts_mode_v3';
  const AXES_MODE_KEY = 'hanbali_tatawwur_axes_mode_v2';

  function getAccMode(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      if (v === 'all' || v === 'collapsed' || v === 'default') return v;
    } catch (e) {}
    return fallback || 'collapsed';
  }
  function setAccMode(key, mode) {
    try { localStorage.setItem(key, mode); } catch (e) {}
  }
  function shouldTextStartOpen() {
    return getAccMode(TEXTS_MODE_KEY, 'collapsed') === 'all';
  }
  function shouldAxisStartOpen(idx) {
    const mode = getAccMode(AXES_MODE_KEY, 'default');
    if (mode === 'all') return true;
    if (mode === 'collapsed') return false;
    return idx === 0;
  }
  function syncGroupToggleBtn(container) {
    if (!container) return;
    const btn = container.querySelector('.tw-acc-toggle-all');
    if (!btn) return;
    const items = Array.from(container.querySelectorAll('details.sharh-pillar-accordion'));
    if (!items.length) return;
    const allOpen = items.every(d => d.open);
    const collapseLabel = btn.dataset.collapseLabel || 'عرض موجز للكل';
    const expandLabel = btn.dataset.expandLabel || 'عرض مفصل للكل';
    btn.setAttribute('aria-expanded', allOpen ? 'true' : 'false');
    btn.innerHTML = allOpen
      ? `<span aria-hidden="true">▴</span><span>${esc(collapseLabel)}</span>`
      : `<span aria-hidden="true">▾</span><span>${esc(expandLabel)}</span>`;
  }

  /* -------------------- Clipboard & Suggestions Helpers -------------------- */

  function copyPlainText(payload, btn, toastMsg) {
    const orig = btn ? btn.textContent : '';
    const flash = () => {
      if (btn) {
        btn.textContent = '✓';
        setTimeout(() => { btn.textContent = orig; }, 1500);
      }
    };
    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(payload, toastMsg || 'تم النسخ بنجاح');
      flash();
      return;
    }
    const ok = () => {
      if (typeof window.showToast === 'function') window.showToast(toastMsg || 'تم النسخ بنجاح');
      flash();
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(payload).then(ok).catch(() => {});
    } else {
      const ta = document.createElement('textarea');
      ta.value = payload;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); ok(); } catch (e) {}
      document.body.removeChild(ta);
    }
  }

  function copyIssueText(x, btn) {
    const lines = [
      `${formatKeyBadge(x)} ${x.title}`,
      x.mukhtasar_location || '',
      '',
      'نص الفتوحي: ' + (x.futuhi_matn || '')
    ];
    if (x.mahall_niza) lines.push('تحرير محل النزاع: ' + x.mahall_niza);
    const entries = Array.isArray(x.entries) ? x.entries.slice().sort((a, b) => (a.order || 99) - (b.order || 99)) : [];
    if (entries.length) {
      lines.push('', '--- الشواهد الحنبلية مرتبة زمنياً ---');
      entries.forEach((e, k) => {
        lines.push(`\n${k + 1}. ${e.book} — ${e.author} (${e.citation || ''}):\n${e.verbatim_text}`);
      });
    }
    const a = x.analysis || {};
    if (a.tahrir_evolution || a.aqwal_evolution || a.influences || a.madhhab_stability) {
      lines.push('\n--- دراسة التطور ---');
      if (a.tahrir_evolution) lines.push('\n1. تطور الصياغة والتحرير: ' + a.tahrir_evolution);
      if (a.aqwal_evolution) lines.push('\n2. تطور الأقوال والروايات والتقاسيم: ' + a.aqwal_evolution);
      if (a.influences) lines.push('\n3. الأثر والتأثير والمؤثرات: ' + a.influences);
      if (a.madhhab_stability) lines.push('\n4. خلاصة استقرار المذهب: ' + a.madhhab_stability);
    }
    copyPlainText(lines.join('\n'), btn, 'تم نسخ المسألة ودراسة التطور بنجاح');
  }

  function openSuggestionForTatawwur(x) {
    if (typeof window.switchTab === 'function') window.switchTab('suggestions');
    if (typeof window.setSuggestionContext === 'function') {
      window.setSuggestionContext(
        'تطور المسائل الأصولية',
        `تطور المسألة ${formatKeyBadge(x)}: ${x.title}`,
        `${x.book_title || ''} — ${x.chapter_title || ''}`
      );
    }
    setTimeout(() => {
      const msgEl = document.getElementById('sugMessage');
      if (msgEl) msgEl.focus();
    }, 120);
  }

  /* -------------------- Filter Pills, Sidebar & Quick Nav -------------------- */

  function renderBookAndCoveragePills() {
    const bookWrap = document.getElementById('twBookFilters');
    const covWrap = document.getElementById('twCoverageFilters');
    const idx = getMasterIndex();
    if (bookWrap && idx.ready) {
      const allBtn = `<button type="button" data-tw-book="all" class="tw-cat-btn ${st.bookFilter === 'all' ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold transition cursor-pointer">الكل (${(idx.stats && idx.stats.total_issues) || 810})</button>`;
      const introBtn = `<button type="button" data-tw-book="intro" class="tw-cat-btn ${st.bookFilter === 'intro' ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold transition cursor-pointer">مقدمة المتن</button>`;
      const bookBtns = idx.books.map(b => {
        const active = st.bookFilter !== 'all' && Number(st.bookFilter) === Number(b.book_index);
        return `<button type="button" data-tw-book="${b.book_index}" class="tw-cat-btn ${active ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold transition cursor-pointer" title="${esc(b.title)} ([${b.issue_start}]–[${b.issue_end}])">${esc(b.title)} (${b.total_issues})</button>`;
      }).join('');
      const outroBtn = `<button type="button" data-tw-book="outro" class="tw-cat-btn ${st.bookFilter === 'outro' ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold transition cursor-pointer">خاتمة الكتاب</button>`;
      bookWrap.innerHTML = allBtn + introBtn + bookBtns + outroBtn;
    }
    if (covWrap && idx.ready) {
      const s = idx.stats;
      const pills = [
        { k: 'all', lbl: `الكل (${s.total_issues || 810})` },
        { k: 'covered', lbl: `مشمولة بالشواهد (${s.covered_issues || 640})` },
        { k: 'pending', lbl: `بانتظار الاستكمال (${s.pending_issues || 170})` }
      ];
      covWrap.innerHTML = pills.map(p => {
        const active = st.coverageFilter === p.k;
        return `<button type="button" data-tw-cov="${p.k}" class="${active ? 'active-tab' : 'inactive-tab'} px-2.5 py-1 rounded-lg border text-xs font-semibold transition cursor-pointer">${p.lbl}</button>`;
      }).join('');
    }
    renderSectionSubNav();
  }

  function renderSectionSubNav() {
    const container = document.getElementById('twSubNav');
    const subNavApi = window.EncyclopediaSectionSubNav;
    const idx = getMasterIndex();
    if (!container || !subNavApi) return;

    const bookNum = Number(st.bookFilter);
    if (!idx.ready || st.indexVolView || !Number.isFinite(bookNum) || bookNum < 1) {
      subNavApi.hide(container);
      return;
    }

    const book = idx.bookByIdx.get(bookNum);
    if (!book) {
      subNavApi.hide(container);
      return;
    }

    const itemsByChapter = new Map();
    idx.visibleItems.forEach(it => {
      if (it.kind !== 'issue' || Number(it.b) !== bookNum) return;
      const chNum = Number(it.ch);
      if (!itemsByChapter.has(chNum)) itemsByChapter.set(chNum, []);
      itemsByChapter.get(chNum).push({
        key: it.k,
        num: it.num,
        displayRange: it.rng || `[${it.num}]`,
        title: it.t,
        badgeTone: it.st === 'pending' ? 'warning' : (it.n > 0 ? 'success' : 'primary'),
        badgeText: it.st === 'pending' ? '' : (it.n > 0 ? String(it.n) : (it.lnk > 0 ? 'إحالة' : ''))
      });
    });

    const chapters = (book.chapters || []).map((ch, cIdx) => {
      const chNum = Number(ch.chapter_index || (cIdx + 1));
      const issues = itemsByChapter.get(chNum) || [];
      const rawCount = (ch.issue_start != null && ch.issue_end != null)
        ? Math.max(1, Number(ch.issue_end) - Number(ch.issue_start) + 1)
        : issues.length;
      return {
        chapterIndex: chNum,
        title: ch.chapter_title,
        startIssue: ch.issue_start,
        endIssue: ch.issue_end,
        rawIssueCount: rawCount,
        issues
      };
    }).filter(ch => ch.issues.length > 0);

    subNavApi.render(container, {
      tabId: 'tatawwur',
      bookIndex: Number(book.book_index),
      bookTitle: book.title,
      bookStartIssue: book.issue_start,
      bookEndIssue: book.issue_end,
      bookTotalIssues: book.total_issues,
      selectedKey: st.selKey,
      chapters,
      onSelectIssue: (key, evInfo) => {
        const meta = idx.byKey.get(String(key));
        if (st.q.trim()) st.q = '';
        if (st.vol >= 0 && meta && !itemMatchesPrintedVol(meta, st.vol)) st.vol = -1;
        if (st.coverageFilter !== 'all' && meta && meta.kind === 'issue' && meta.st !== st.coverageFilter) {
          st.coverageFilter = 'all';
        }
        st.indexVolView = false;
        syncFilterInputs();
        selectIssueKey(key, false, false);
        if (evInfo && evInfo.source !== 'chapter') {
          subNavApi.smartScrollToDetail(document.getElementById('twDetail'));
        }
      }
    });
  }

  function renderSidebarTree(filtered) {
    const listEl = document.getElementById('twList');
    const countEl = document.getElementById('twFilteredCount');
    if (countEl) countEl.textContent = String(filtered.length);
    if (!listEl) return;

    if (!filtered.length) {
      listEl.innerHTML = '<p class="text-xs text-[var(--muted-foreground)] py-4 text-center">لا توجد مسائل مطابقة لعبارة البحث أو التصفية.</p>';
      return;
    }

    let html = '';
    let lastChapKey = '';
    filtered.forEach(it => {
      const chapKey = `${it.b}:${it.ch}`;
      if (it.kind === 'issue' && chapKey !== lastChapKey) {
        lastChapKey = chapKey;
        html += `<div class="px-2 pt-2.5 pb-1 text-[11px] font-extrabold text-[var(--primary)] border-b border-[var(--card-border)]/70 truncate" title="${esc(it.bT)} — ${esc(it.chT)}">${esc(it.chT)}</div>`;
      }
      const active = it.k === st.selKey && !st.indexVolView;
      const badgeText = formatKeyBadge(it);
      let statusBadge = '';
      if (it.st === 'pending') {
        statusBadge = '<span class="px-1.5 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/35 text-amber-800 dark:text-amber-200 text-[10px] font-semibold shrink-0">قيد الاستكمال</span>';
      } else if (it.n > 0) {
        statusBadge = `<span class="px-1.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-[10px] font-bold shrink-0" title="${it.n} شاهداً نصياً">${it.n}</span>`;
      } else if (it.lnk > 0) {
        statusBadge = '<span class="px-1.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[10px] font-semibold shrink-0" title="مُحال إلى شواهد المسألة الرئيسة">إحالة</span>';
      }
      const specialBadge = it.kind === 'intro' ? 'المقدمة' : (it.kind === 'outro' ? 'الخاتمة' : '');

      html += `
        <button
          type="button"
          data-tw-key="${esc(it.k)}"
          class="w-full text-right p-2 rounded-lg border transition cursor-pointer ${
            active
              ? 'tint-primary border text-[var(--foreground)] font-bold'
              : 'bg-[var(--content)] border-transparent hover:border-[var(--border)] text-[var(--foreground)]'
          }"
        >
          <div class="flex items-center justify-between gap-1.5 text-[11px]">
            <div class="flex items-center gap-1.5 min-w-0">
              ${specialBadge ? `<span class="px-1.5 py-0.5 rounded ${active ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'bg-[var(--secondary)] text-[var(--secondary-foreground)]'} font-bold shrink-0">${esc(specialBadge)}</span>` : ''}
            </div>
            ${statusBadge}
          </div>
          <div class="text-xs mt-1 leading-snug line-clamp-2">${esc(it.t)}</div>
        </button>
      `;
    });
    listEl.innerHTML = html;
  }

  function renderQuickNavBar(filtered) {
    const bar = document.getElementById('twQuickNavBar');
    if (!bar) return;
    const { prev, next } = prevNextFor(st.selKey, filtered);

    const optionsHtml = filtered.length
      ? filtered.map(it => {
          const stLbl = it.st === 'pending' ? ' (قيد الاستكمال)' : (it.n ? ` (${it.n} نصاً)` : ' (إحالة)');
          return `<option value="${esc(it.k)}" ${it.k === st.selKey ? 'selected' : ''}>${esc(it.t)}${stLbl}</option>`;
        }).join('')
      : '<option value="">لا توجد مسائل مطابقة</option>';

    bar.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center gap-2">
        <div class="flex items-center gap-1.5 flex-1 min-w-0">
          <label for="twIssueSelect" class="text-xs font-bold text-[var(--primary)] shrink-0">المسألة (${filtered.length}):</label>
          <select
            id="twIssueSelect"
            aria-label="اختيار المسألة"
            class="flex-1 min-w-0 px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
          >${optionsHtml}</select>
        </div>
        <div class="inline-flex items-center gap-1.5 shrink-0 self-end sm:self-auto">
          <button
            type="button"
            id="twTopPrevBtn"
            ${prev ? `data-tw-nav-key="${esc(prev.k)}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition ${prev ? 'hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer' : 'opacity-40 cursor-not-allowed text-[var(--muted-foreground)]'}"
          >→ السابقة</button>
          <button
            type="button"
            id="twTopNextBtn"
            ${next ? `data-tw-nav-key="${esc(next.k)}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold transition ${next ? 'hover:opacity-90 cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
          >التالية ←</button>
        </div>
      </div>
    `;

    const sel = document.getElementById('twIssueSelect');
    if (sel) {
      sel.addEventListener('change', () => {
        if (sel.value) selectIssueKey(sel.value, false, false);
      });
    }
    bar.querySelectorAll('[data-tw-nav-key]').forEach(btn => {
      btn.addEventListener('click', () => {
        const k = btn.getAttribute('data-tw-nav-key');
        if (k) selectIssueKey(k, false, false);
      });
    });
  }

  function syncResetBtn() {
    const btn = document.getElementById('twResetBtn');
    if (!btn) return;
    const active = st.bookFilter !== 'all' || st.coverageFilter !== 'all' || st.vol >= 0 || st.q.trim().length > 0;
    btn.classList.toggle('hidden', !active);
  }

  /* -------------------- Issue Detail Rendering (Covered & Pending) -------------------- */

  function navFooterHtml(prev, next) {
    return `
      <nav aria-label="التنقل المتسلسل بين المسائل" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-4 mt-2 border-t border-[var(--card-border)]">
        ${prev ? `
          <button type="button" data-tw-nav-key="${esc(prev.k)}" class="w-full text-right px-4 py-3 rounded-xl bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] transition flex items-center gap-2.5 cursor-pointer">
            <span class="text-base text-[var(--primary)] font-bold shrink-0" aria-hidden="true">→</span>
            <span class="min-w-0 flex-1">
              <span class="block text-[11px] font-semibold text-[var(--muted-foreground)]">السابقة</span>
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate">${esc(prev.t)}</span>
            </span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}
        ${next ? `
          <button type="button" data-tw-nav-key="${esc(next.k)}" class="w-full text-left px-4 py-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-95 shadow-sm transition flex items-center justify-end gap-2.5 cursor-pointer">
            <span class="min-w-0 flex-1 text-left">
              <span class="block text-[11px] font-semibold opacity-85">التالية</span>
              <span class="block text-xs sm:text-sm font-bold truncate">${esc(next.t)}</span>
            </span>
            <span class="text-base font-bold shrink-0" aria-hidden="true">←</span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}
      </nav>
    `;
  }

  function detailHtml(x, filtered) {
    const key = String(x.key);
    const specialBadge = x.kind === 'intro' ? 'المقدمة' : (x.kind === 'outro' ? 'خاتمة الكتاب' : '');
    const { prev, next } = prevNextFor(key, filtered);
    const printedVol = getPrintedVolForKey(key);

    const headerHtml = `
      <div class="border-b border-[var(--card-border)] pb-4 space-y-2">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5">
          <div class="space-y-1.5 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              ${specialBadge ? `<span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">${esc(specialBadge)}</span>` : ''}
              ${x.book_title ? `<span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-semibold">${esc(x.book_title)}</span>` : ''}
              ${x.chapter_title && x.kind === 'issue' ? `<span class="text-[11px] text-[var(--muted-foreground)]">${esc(x.chapter_title)}</span>` : ''}
            </div>
            <h3 class="text-base sm:text-lg font-extrabold leading-snug text-[var(--foreground)] m-0">${esc(x.title)}</h3>
            ${x.mutairi_marginal_title && x.mutairi_marginal_title !== x.title ? `<div class="text-xs text-[var(--muted-foreground)]"><strong class="text-[var(--foreground)]">العنوان الجانبي:</strong> ${esc(x.mutairi_marginal_title)}</div>` : ''}
          </div>
          <div class="flex items-center gap-1.5 flex-wrap shrink-0 self-end sm:self-start text-xs">
            <a href="#sharh/${esc(key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${esc(key)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition whitespace-nowrap">الشرح الكبير ←</a>
            <a href="#shuruh/${esc(key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('shuruh/${esc(key)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition whitespace-nowrap">الشروح التسعة ←</a>
          </div>
        </div>
        <div class="flex items-center justify-between gap-2 flex-wrap pt-1">
          <div class="text-xs text-[var(--muted-foreground)]">
            ${x.status === 'pending'
              ? '<span class="px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/35 text-amber-800 dark:text-amber-200 font-bold">بانتظار استكمال شواهد التطور والتحليل</span>'
              : `<span><strong class="text-[var(--foreground)]">${(x.entries || []).length}</strong> شاهداً نصياً مباشراً${(x.linked_witness_refs || []).length ? ` • <strong class="text-[var(--primary)]">${x.linked_witness_refs.reduce((s, r) => s + Number(r.count || 0), 0)}</strong> شاهداً متصلاً بالإحالة` : ''}</span>`
            }
          </div>
          <div class="card-actions-group flex-wrap">
            ${printedVol !== null && getPrintedLibrary().length ? `<button type="button" id="twSubVolLibBtn" class="tw-lib-sub-btn" data-vol="${printedVol}" title="فتح المكتبة المطبوعة على مجلد هذه المسألة">${SVG_VOL_ICON}<span>تحميل مجلد المسألة</span></button>` : ''}
            <button type="button" onclick="window.copyDeepLink && window.copyDeepLink('tatawwur/${esc(key)}', 'تطور المسألة: ${esc(x.title)}')" class="card-action-icon" title="نسخ رابط الموضع" aria-label="نسخ رابط الموضع">🔗</button>
            <button type="button" id="twCopyBtn" class="card-action-icon" title="نسخ المسألة" aria-label="نسخ المسألة">📋</button>
            <button type="button" id="twSuggestBtn" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذه المسألة" aria-label="إرسال ملاحظة">💬</button>
          </div>
        </div>
      </div>
    `;

    const matnHtml = x.futuhi_matn ? `
      <blockquote class="rounded-xl tint-primary border p-3.5 sm:p-4 space-y-1.5 m-0">
        <div class="text-xs font-bold text-[var(--primary)]">نص عبارة ابن النجار الفتوحي (ت 972 هـ) في «مختصر التحرير»</div>
        <div class="matn-text text-sm sm:text-lg leading-relaxed font-semibold text-[var(--foreground)]">${fmtQuranHtml(x.futuhi_matn)}</div>
      </blockquote>
    ` : '';

    // Pending issue (170 issues)
    if (x.status === 'pending') {
      return `
        <div class="space-y-4">
          ${headerHtml}
          ${matnHtml}
          <div class="rounded-xl border border-amber-500/35 bg-amber-500/10 p-4 sm:p-5 space-y-3">
            <div class="text-sm font-bold text-[var(--foreground)]">بانتظار استكمال شواهد التطور والتحليل الرباعي لهذه المسألة</div>
            <p class="text-xs sm:text-sm prose-ar text-[var(--muted-foreground)] m-0 leading-relaxed">
              أُدرجت هذه المسألة في موضعها الدقيق بنصها المشكول وعنوانها الجانبي، تمهيداً لإفراد شواهدها التاريخية من المصادر الحنبلية الـ ٢٤ وتحليلها الرباعي المستقل دون دمجها مع غيرها.
            </p>
            <div class="flex items-center gap-2 flex-wrap pt-1 text-xs">
              <a href="#sharh/${esc(key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${esc(key)}');return false;}" class="px-3 py-2 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition">عرض المسألة في الشرح الكبير على مختصر التحرير</a>
              <a href="#shuruh/${esc(key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('shuruh/${esc(key)}');return false;}" class="px-3 py-2 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition">عرض المسألة في الشروح التسعة</a>
            </div>
          </div>
          ${navFooterHtml(prev, next)}
        </div>
      `;
    }

    // Covered issue
    const rawEntries = Array.isArray(x.entries) ? x.entries : [];
    const sorted = rawEntries.slice().sort((a, b) => (a.order || 99) - (b.order || 99) || (a.axis_index || 0) - (b.axis_index || 0));
    const textsAllOpen = shouldTextStartOpen();
    const axesAllOpen = getAccMode(AXES_MODE_KEY, 'default') === 'all';
    const linkedRefs = Array.isArray(x.linked_witness_refs) ? x.linked_witness_refs : [];
    const hasTopicAxes = Array.isArray(x.axes) && x.axes.length > 0;

    const AXIS_BADGE_STYLES = [
      'tint-primary border text-[var(--primary)]',
      'tint-success border text-[var(--success)]',
      'tint-chart1 border text-[var(--chart-1)]',
      'tint-warning border text-[var(--warning)]'
    ];
    const axisBadgeCls = (axIdx) => AXIS_BADGE_STYLES[(Math.max(1, Number(axIdx) || 1) - 1) % AXIS_BADGE_STYLES.length];

    const renderEntryCard = (e, displayNum, showAxisBadge) => {
      const copyIdx = rawEntries.indexOf(e);
      return `
      <details class="sharh-pillar-accordion tw-text-accordion" ${textsAllOpen ? 'open' : ''}>
        <summary>
          <span class="flex items-start gap-2.5 min-w-0 flex-1">
            <span class="inline-flex items-center justify-center w-6 h-6 sm:w-7 sm:h-7 rounded-lg tint-primary border text-[var(--primary)] text-xs font-extrabold shrink-0 mt-0.5">${displayNum}</span>
            <span class="min-w-0 flex-1 space-y-0.5 text-right">
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] leading-snug">${esc(e.book)}</span>
              <span class="flex items-center gap-1.5 flex-wrap">
                <span class="text-xs font-semibold text-[var(--primary)] leading-snug">${esc(e.author)}</span>
                ${e.citation ? `<span class="inline-flex items-center px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--card-border)] text-[11px] font-semibold text-[var(--muted-foreground)]">${esc(e.citation)}</span>` : ''}
                ${showAxisBadge && e.axis_index ? `<span class="inline-flex items-center px-1.5 py-0.5 rounded-md ${axisBadgeCls(e.axis_index)} text-[10px] font-bold">المحور ${esc(e.axis_index)} ${esc(e.axis_range || '')}: ${esc(e.axis_title || '')}</span>` : ''}
                ${e.origin_issue ? `<span class="inline-flex items-center px-1.5 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[10px] font-mono font-bold text-[var(--muted-foreground)]" title="المسألة الأصلية في المتن">[${esc(e.origin_issue)}]</span>` : ''}
                ${!hasTopicAxes && Array.isArray(e.covers_issues) && e.covers_issues.length > 1 ? `<span class="inline-flex items-center px-1.5 py-0.5 rounded-md tint-primary border text-[10px] font-bold text-[var(--primary)]">${esc(formatCoversLabel(e.covers_issues))}</span>` : ''}
              </span>
            </span>
          </span>
          <span class="pillar-chevron" aria-hidden="true">▾</span>
        </summary>
        <div class="pillar-accordion-body space-y-2">
          <div class="flex items-center justify-between gap-2 pb-1.5 border-b border-[var(--card-border)] text-xs">
            <span class="text-[var(--muted-foreground)] font-semibold">${esc(e.book)}${e.citation ? ` — ${esc(e.citation)}` : ''}${e.origin_issue ? ` • أصل المسألة [${esc(e.origin_issue)}]` : ''}</span>
            <button type="button" data-tw-copy-entry="${copyIdx}" class="card-action-icon !w-7 !h-7 text-xs" title="نسخ هذا النص مع العزو" aria-label="نسخ هذا النص">📋</button>
          </div>
          <div class="text-sm prose-ar leading-loose text-[var(--foreground)]" style="white-space:pre-wrap">${fmtQuranHtml(e.verbatim_text)}</div>
        </div>
      </details>
    `;
    };

    let entriesBodyHtml = '';
    let axisControlsHtml = '';
    if (hasTopicAxes) {
      const curMode = st.viewMode === 'timeline' ? 'timeline' : 'by_axis';
      const curAxis = st.axisFilter === 'all' ? 'all' : Number(st.axisFilter);

      axisControlsHtml = `
        <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/60 p-3 space-y-2.5">
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <span class="text-xs font-extrabold text-[var(--primary)]">طريقة عرض الشواهد (${sorted.length} نصاً عبر ${x.axes.length} محاور):</span>
            <div class="inline-flex items-center gap-1.5 flex-wrap" role="group" aria-label="التبديل بين العرض المحوري والخط الزمني الجامع">
              <button type="button" data-tw-viewmode="by_axis" aria-pressed="${curMode === 'by_axis' ? 'true' : 'false'}" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition cursor-pointer ${curMode === 'by_axis' ? 'active-tab' : 'inactive-tab'}">حسب المحاور (زمنياً داخل كل محور)</button>
              <button type="button" data-tw-viewmode="timeline" aria-pressed="${curMode === 'timeline' ? 'true' : 'false'}" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition cursor-pointer ${curMode === 'timeline' ? 'active-tab' : 'inactive-tab'}">خط زمني جامع (${sorted.length} نصاً)</button>
            </div>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap" role="group" aria-label="تصفية الشواهد حسب المحور">
            <button type="button" data-tw-axis-filter="all" class="px-2.5 py-1 rounded-lg border text-[11px] font-bold transition cursor-pointer ${curAxis === 'all' ? 'active-tab' : 'inactive-tab'}">الكل (${sorted.length})</button>
            ${x.axes.map(ax => `
              <button type="button" data-tw-axis-filter="${ax.axis_index}" class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition cursor-pointer ${curAxis === Number(ax.axis_index) ? 'active-tab' : 'inactive-tab'}">
                المحور ${ax.axis_index}: ${esc(ax.title)} ${esc(ax.range_label)} (${ax.entries_count})
              </button>
            `).join('')}
          </div>
        </div>
      `;

      if (curMode === 'by_axis') {
        const visibleAxes = curAxis === 'all'
          ? x.axes
          : x.axes.filter(ax => Number(ax.axis_index) === curAxis);
        entriesBodyHtml = visibleAxes.map(ax => {
          const axEntries = rawEntries
            .filter(e => Number(e.axis_index) === Number(ax.axis_index))
            .slice()
            .sort((a, b) => (a.order || 99) - (b.order || 99) || (a.origin_issue || 0) - (b.origin_issue || 0));
          return `
            <div id="tw-axis-${ax.axis_index}" data-tw-axis-section="${ax.axis_index}" class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/30 p-3 sm:p-4 space-y-2.5 scroll-mt-24">
              <div class="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--card-border)] pb-2">
                <div class="flex items-center gap-2 flex-wrap min-w-0">
                  <span class="px-2 py-0.5 rounded-md ${axisBadgeCls(ax.axis_index)} text-xs font-extrabold shrink-0">المحور ${ax.axis_index} • ${esc(ax.range_label)}</span>
                  <h4 class="text-xs sm:text-sm font-extrabold text-[var(--foreground)] m-0">${esc(ax.title)}</h4>
                </div>
                <span class="text-[11px] font-bold text-[var(--primary)] shrink-0">${axEntries.length ? `${axEntries.length} نصاً مرتباً زمنياً` : 'شواهده مدمجة في سياق المحور السابق'}</span>
              </div>
              ${ax.matn ? `<div class="rounded-lg bg-[var(--card)] border border-[var(--card-border)] px-3 py-2 text-xs sm:text-sm matn-text font-semibold text-[var(--foreground)] leading-relaxed" style="white-space:pre-wrap">${fmtQuranHtml(ax.matn)}</div>` : ''}
              ${axEntries.length
                ? `<div class="space-y-2">${axEntries.map((e, idxInAx) => renderEntryCard(e, idxInAx + 1, false)).join('')}</div>`
                : `<div class="rounded-lg bg-[var(--card)]/70 border border-dashed border-[var(--card-border)] px-3 py-2.5 text-xs text-[var(--muted-foreground)] prose-ar">شواهد هذا المحور التراثية واردةٌ متصلةً في سياق المحاور السابقة أعلاه (دون بترٍ لكلام الأئمة)، ويمكن مطالعة شرحه المفصّل في قسمَي «الشرح الكبير على مختصر التحرير» و«الشروح التسعة».</div>`}
            </div>
          `;
        }).join('');
      } else {
        const filteredTimeline = curAxis === 'all'
          ? sorted
          : sorted.filter(e => Number(e.axis_index) === curAxis);
        entriesBodyHtml = `<div class="space-y-2">${filteredTimeline.map((e, k) => renderEntryCard(e, k + 1, true)).join('')}</div>`;
      }
    } else {
      entriesBodyHtml = `<div class="space-y-2">${sorted.map((e, k) => renderEntryCard(e, k + 1, false)).join('')}</div>`;
    }

    const linkedRefsHtml = linkedRefs.length ? `
      <div class="rounded-xl tint-primary border p-3.5 sm:p-4 space-y-2.5">
        <div class="text-xs sm:text-sm font-extrabold text-[var(--primary)]">إحالة مرجعية إلى الشواهد التراثية المتصلة (دون بتر لكلام المصنفين)</div>
        ${linkedRefs.map(lr => `
          <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs bg-[var(--card)] border border-[var(--card-border)] rounded-lg p-3">
            <div class="space-y-1 min-w-0 flex-1 prose-ar">
              <div class="font-bold text-[var(--foreground)]">المسألة [${esc(lr.primary_issue_number)}]: ${esc(lr.primary_title || '')}</div>
              <div class="text-[var(--muted-foreground)]">تضم <strong class="text-[var(--foreground)]">${lr.count}</strong> شاهداً تراثياً متصلاً يشمل هذه المسألة${Array.isArray(lr.books) && lr.books.length ? ` (منها: ${esc(lr.books.slice(0, 5).join('، '))}${lr.books.length > 5 ? '…' : ''})` : ''}.</div>
            </div>
            <button type="button" data-tw-jump-ref="${esc(lr.primary_key)}" data-tw-ref-tab="texts" ${lr.primary_axis_index ? `data-tw-ref-axis="${esc(lr.primary_axis_index)}"` : ''} class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-bold hover:opacity-90 transition shrink-0 cursor-pointer">فتح المسألة [${esc(lr.primary_issue_number)}]${lr.primary_axis_index ? ` — المحور ${esc(lr.primary_axis_index)}` : ''} ←</button>
          </div>
        `).join('')}
      </div>
    ` : '';

    const a = x.analysis || null;
    const axisDefs = a ? [
      { idx: 0, num: 1, title: 'تطور الصياغة والتحرير', body: a.tahrir_evolution, badgeBg: 'bg-[var(--primary)]' },
      { idx: 1, num: 2, title: 'تطور الأقوال والروايات والتقاسيم', body: a.aqwal_evolution, badgeBg: 'bg-[var(--success)]' },
      { idx: 2, num: 3, title: 'الأثر والتأثير والمؤثرات', body: a.influences, badgeBg: 'bg-[var(--chart-1)]' },
      { idx: 3, num: 4, title: 'خلاصة استقرار المذهب', body: a.madhhab_stability, badgeBg: 'bg-[var(--warning)]' }
    ].filter(p => p.body && String(p.body).trim()) : [];

    const axHtml = axisDefs.length
      ? axisDefs.map(p => `
        <details class="sharh-pillar-accordion tw-axis-accordion" ${shouldAxisStartOpen(p.idx) ? 'open' : ''}>
          <summary>
            <span class="flex items-center gap-2.5 min-w-0">
              <span class="inline-flex items-center justify-center w-6 h-6 sm:w-7 sm:h-7 rounded-full ${p.badgeBg} text-[var(--primary-foreground)] text-xs sm:text-sm font-bold shrink-0">${p.num}</span>
              <span class="unified-sharh-pillar-title">${p.title}</span>
            </span>
            <span class="pillar-chevron" aria-hidden="true">▾</span>
          </summary>
          <div class="pillar-accordion-body">
            <div class="text-sm prose-ar leading-relaxed text-[var(--foreground)]" style="white-space:pre-wrap">${fmtQuranHtml(p.body)}</div>
          </div>
        </details>
      `).join('')
      : (x.shared_analysis_ref ? `
        <div class="rounded-xl tint-primary border p-4 space-y-2.5">
          <div class="text-sm font-bold text-[var(--primary)]">دراسة التطور المقارنة (المحاور الأربعة)</div>
          <p class="text-xs sm:text-sm prose-ar text-[var(--foreground)] m-0 leading-relaxed">
            حُرِّرَت الدراسة التحليلية الرباعية وتحرير محل النزاع لهذا المبحث بتمامها في المسألة الرئيسة
            <strong>[${esc(x.shared_analysis_ref.primary_issue_number)}]: ${esc(x.shared_analysis_ref.primary_title || '')}</strong>
            صوناً لوحدة السياق ومنعاً للتكرار.
          </p>
          <button type="button" data-tw-jump-ref="${esc(x.shared_analysis_ref.primary_key)}" data-tw-ref-tab="analysis" class="px-3.5 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">
            الانتقال لدراسة التطور في المسألة [${esc(x.shared_analysis_ref.primary_issue_number)}] ←
          </button>
        </div>
      ` : '<p class="text-xs text-[var(--muted-foreground)]">لا تتوفر دراسة تحليلية مفردة لهذا الموضع بعد.</p>');

    const textsSectionHtml = `
      <section class="tw-acc-group space-y-3" data-acc-key="${TEXTS_MODE_KEY}">
        ${sorted.length ? `
          <div class="flex items-center justify-between gap-2 flex-wrap px-0.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="text-sm font-bold text-[var(--primary)]">النصوص الحنبلية المرتبة زمنياً</span>
              <span class="text-xs font-semibold text-[var(--muted-foreground)]">(${sorted.length} نصاً حرفياً موثقاً)</span>
            </div>
            <button
              type="button"
              data-collapse-label="عرض موجز للكل"
              data-expand-label="عرض مفصل للكل"
              aria-expanded="${textsAllOpen ? 'true' : 'false'}"
              class="tw-acc-toggle-all inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
            >
              ${textsAllOpen ? '<span aria-hidden="true">▴</span><span>عرض موجز للكل</span>' : '<span aria-hidden="true">▾</span><span>عرض مفصل للكل</span>'}
            </button>
          </div>
          ${axisControlsHtml}
          <div class="space-y-3">${entriesBodyHtml}</div>
        ` : ''}
        ${linkedRefsHtml}
      </section>
    `;

    const analysisSectionHtml = `
      <section class="tw-acc-group space-y-2.5" data-acc-key="${AXES_MODE_KEY}">
        ${axisDefs.length ? `
          <div class="flex items-center justify-between gap-2 flex-wrap px-0.5">
            <span class="text-sm font-bold text-[var(--primary)]">دراسة تطور المسألة (المحاور الأربعة)</span>
            <button
              type="button"
              data-collapse-label="عرض موجز للكل"
              data-expand-label="عرض مفصل للكل"
              aria-expanded="${axesAllOpen ? 'true' : 'false'}"
              class="tw-acc-toggle-all inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
            >
              ${axesAllOpen ? '<span aria-hidden="true">▴</span><span>عرض موجز للكل</span>' : '<span aria-hidden="true">▾</span><span>عرض مفصل للكل</span>'}
            </button>
          </div>
        ` : ''}
        <div class="space-y-2.5">${axHtml}</div>
      </section>
    `;

    const subTabContentHtml = st.subTab === 'analysis'
      ? analysisSectionHtml
      : (st.subTab === 'all'
        ? `<div class="space-y-5">${textsSectionHtml}${analysisSectionHtml}</div>`
        : textsSectionHtml);

    const totalWitnessDisplay = sorted.length + linkedRefs.reduce((s, r) => s + Number(r.count || 0), 0);

    return `
      <div class="space-y-4">
        ${headerHtml}
        ${matnHtml}
        ${x.mahall_niza ? `
          <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/45 p-3.5 text-sm prose-ar leading-relaxed" style="white-space:pre-wrap">
            <strong class="text-[var(--primary)]">تحرير محل النزاع:</strong> ${fmtQuranHtml(x.mahall_niza)}
          </div>
        ` : ''}

        <div class="space-y-3.5">
          <div class="haqiba-unified-tablist" role="tablist" aria-label="تبويبات عرض مسألة التطور">
            <button type="button" role="tab" data-tw-subtab="texts" aria-selected="${st.subTab === 'texts' ? 'true' : 'false'}" class="haqiba-unified-tab">الشواهد الحنبلية (${totalWitnessDisplay})</button>
            <button type="button" role="tab" data-tw-subtab="analysis" aria-selected="${st.subTab === 'analysis' ? 'true' : 'false'}" class="haqiba-unified-tab">دراسة التطور (٤ محاور)</button>
            <button type="button" role="tab" data-tw-subtab="all" aria-selected="${st.subTab === 'all' ? 'true' : 'false'}" class="haqiba-unified-tab">عرض الكل</button>
          </div>
          <div id="twSubTabPanel" role="tabpanel">${subTabContentHtml}</div>
        </div>

        ${navFooterHtml(prev, next)}
      </div>
    `;
  }

  /* -------------------- Detail Event Binding & Navigation -------------------- */

  function scrollToTatawwurAxisIfPending(d) {
    if (!st.pendingAxisScroll) return;
    const axNum = st.pendingAxisScroll;
    st.pendingAxisScroll = null;
    requestAnimationFrame(() => {
      const target = d.querySelector(`#tw-axis-${axNum}`);
      if (target) {
        target.scrollIntoView({ block: 'start', behavior: 'smooth' });
        target.classList.add('ring-2', 'ring-[var(--primary)]');
        setTimeout(() => target.classList.remove('ring-2', 'ring-[var(--primary)]'), 2200);
      }
    });
  }

  function bindDetailEvents(d, x, filtered) {
    d.querySelectorAll('[data-tw-nav-key]').forEach(btn => {
      btn.addEventListener('click', () => {
        const k = btn.getAttribute('data-tw-nav-key');
        if (k) selectIssueKey(k, false, true);
      });
    });

    d.querySelectorAll('[data-tw-jump-ref]').forEach(btn => {
      btn.addEventListener('click', () => {
        const k = btn.getAttribute('data-tw-jump-ref');
        const tab = btn.getAttribute('data-tw-ref-tab');
        const refAxis = btn.getAttribute('data-tw-ref-axis');
        if (tab === 'analysis' || tab === 'texts' || tab === 'all') st.subTab = tab;
        if (k) {
          st.bookFilter = 'all';
          st.coverageFilter = 'all';
          st.vol = -1;
          st.q = '';
          syncFilterInputs();
          selectIssueKey(k, false, true, refAxis ? { axisIndex: Number(refAxis) } : null);
        }
      });
    });

    if (!x) return;

    const rawEntries = Array.isArray(x.entries) ? x.entries : [];
    const subVolBtn = document.getElementById('twSubVolLibBtn');
    if (subVolBtn) {
      subVolBtn.addEventListener('click', () => {
        const v = Number(subVolBtn.getAttribute('data-vol'));
        openPrintedLibrary(isNaN(v) ? undefined : v);
      });
    }
    const copyBtn = document.getElementById('twCopyBtn');
    if (copyBtn) copyBtn.addEventListener('click', () => copyIssueText(x, copyBtn));
    const sugBtn = document.getElementById('twSuggestBtn');
    if (sugBtn) sugBtn.addEventListener('click', () => openSuggestionForTatawwur(x));

    d.querySelectorAll('[data-tw-subtab]').forEach(tabBtn => {
      tabBtn.addEventListener('click', () => {
        const nextTab = tabBtn.getAttribute('data-tw-subtab') || 'texts';
        if (nextTab === st.subTab) return;
        st.subTab = nextTab;
        d.innerHTML = detailHtml(x, filtered);
        bindDetailEvents(d, x, filtered);
      });
    });

    d.querySelectorAll('[data-tw-viewmode]').forEach(modeBtn => {
      modeBtn.addEventListener('click', () => {
        const nextMode = modeBtn.getAttribute('data-tw-viewmode') === 'timeline' ? 'timeline' : 'by_axis';
        if (nextMode === st.viewMode) return;
        st.viewMode = nextMode;
        d.innerHTML = detailHtml(x, filtered);
        bindDetailEvents(d, x, filtered);
      });
    });

    d.querySelectorAll('[data-tw-axis-filter]').forEach(axBtn => {
      axBtn.addEventListener('click', () => {
        const rawVal = axBtn.getAttribute('data-tw-axis-filter') || 'all';
        const nextAxis = rawVal === 'all' ? 'all' : Number(rawVal);
        if (nextAxis === st.axisFilter) return;
        st.axisFilter = nextAxis;
        d.innerHTML = detailHtml(x, filtered);
        bindDetailEvents(d, x, filtered);
      });
    });

    d.querySelectorAll('[data-tw-copy-entry]').forEach(btn => {
      btn.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const k = Number(btn.getAttribute('data-tw-copy-entry'));
        const e = rawEntries[k];
        if (!e) return;
        copyPlainText(`${e.book} — ${e.author} (${e.citation || ''}):\n${e.verbatim_text}`, btn, `تم نسخ نص «${e.book}» مع العزو`);
      });
    });

    d.querySelectorAll('.tw-acc-group').forEach(group => {
      const storageKey = group.getAttribute('data-acc-key');
      const toggleBtn = group.querySelector('.tw-acc-toggle-all');
      if (toggleBtn) {
        toggleBtn.addEventListener('click', () => {
          const items = Array.from(group.querySelectorAll('details.sharh-pillar-accordion'));
          if (!items.length) return;
          const nextOpen = !items.every(el => el.open);
          items.forEach(el => { el.open = nextOpen; });
          if (storageKey) setAccMode(storageKey, nextOpen ? 'all' : 'collapsed');
          syncGroupToggleBtn(group);
        });
      }
      group.addEventListener('toggle', (ev) => {
        if (ev.target && ev.target.matches && ev.target.matches('details.sharh-pillar-accordion')) {
          syncGroupToggleBtn(group);
        }
      }, true);
      syncGroupToggleBtn(group);
    });

    scrollToTatawwurAxisIfPending(d);
  }

  function selectIssueKey(key, noHash, doScroll, opts) {
    const idx = getMasterIndex();
    if (!idx.ready) return;
    const resolved = resolveTatawwurKey(key);
    const meta = idx.byKey.get(resolved.key) || idx.visibleItems[0];
    if (!meta) return;

    const targetAxis = (opts && opts.axisIndex) ? Number(opts.axisIndex) : (resolved.isSecondary ? resolved.axisIndex : null);
    if (st.selKey !== meta.k) {
      st.axisFilter = 'all';
    }
    if (targetAxis) {
      st.viewMode = 'by_axis';
      st.axisFilter = 'all';
      st.pendingAxisScroll = targetAxis;
    }

    st.indexVolView = false;
    st.selKey = meta.k;
    if (meta.kind === 'intro' || meta.kind === 'outro') {
      if (st.bookFilter !== 'all' && st.bookFilter !== meta.kind) {
        st.bookFilter = 'all';
      }
    } else if (st.bookFilter !== 'all' && Number(st.bookFilter) !== Number(meta.b)) {
      st.bookFilter = Number(meta.b);
    }
    const activeVol = getPrintedVolForKey(meta.k);
    if (activeVol !== null) st.showcaseVol = activeVol;

    const filtered = getFilteredItems();
    renderBookAndCoveragePills();
    renderSidebarTree(filtered);
    renderQuickNavBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(st.showcaseVol);

    if (typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }

    const d = document.getElementById('twDetail');
    if (!d) return;

    const expectedKey = meta.k;
    const cachedRec = window.TATAWWUR_810_DATA[expectedKey];
    if (cachedRec) {
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
      d.innerHTML = detailHtml(cachedRec, filtered);
      bindDetailEvents(d, cachedRec, filtered);
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + expectedKey);
      if (doScroll && !targetAxis) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
      return;
    }

    d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0 min-h-[12rem] text-sm text-[var(--muted-foreground)]';
    d.textContent = 'جارٍ تحميل بيانات المسألة…';

    ensureBook(meta.b).then(() => {
      if (st.selKey !== expectedKey || st.indexVolView) return;
      const x = window.TATAWWUR_810_DATA[expectedKey];
      if (!x) {
        d.textContent = 'لم يُعثر على بيانات هذه المسألة.';
        return;
      }
      const curFiltered = getFilteredItems();
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
      d.innerHTML = detailHtml(x, curFiltered);
      bindDetailEvents(d, x, curFiltered);
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + expectedKey);
      if (doScroll && !targetAxis) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }).catch(() => {
      d.textContent = 'تعذّر تحميل بيانات هذا الباب.';
    });
  }

  function syncFilterInputs() {
    const qEl = document.getElementById('twQ');
    const vEl = document.getElementById('twVol');
    if (qEl && qEl.value !== st.q) qEl.value = st.q;
    if (vEl && Number(vEl.value) !== st.vol) vEl.value = String(st.vol);
  }

  function onFiltersUpdated(autoSelectFirstIfOutOfView) {
    const filtered = getFilteredItems();
    renderBookAndCoveragePills();
    renderSidebarTree(filtered);
    renderQuickNavBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(st.showcaseVol);

    if (autoSelectFirstIfOutOfView && filtered.length && !filtered.some(it => it.k === st.selKey)) {
      selectIssueKey(filtered[0].k, false, false);
    }
  }

  function jumpToTatawwurIssue(rawInput) {
    const inp = document.getElementById('twJumpInput');
    const val = toAscii(String(rawInput !== undefined ? rawInput : (inp ? inp.value : '')).trim())
      .replace(/^[\[#\s]+|[\]\s]+$/g, '')
      .toLowerCase();
    if (!val) {
      if (typeof window.showToast === 'function') window.showToast('يرجى إدخال رقم مسألة من 1 إلى 810');
      if (inp) inp.focus();
      return;
    }
    const idx = getMasterIndex();
    const rawKey = (val === 'intro' || val === 'outro') ? val : (/^\d{1,3}$/.test(val) ? String(parseInt(val, 10)) : '');
    const resolved = rawKey ? resolveTatawwurKey(rawKey) : { key: '' };
    if (resolved.key && idx.byKey.has(resolved.key)) {
      st.bookFilter = 'all';
      st.coverageFilter = 'all';
      st.vol = -1;
      st.q = '';
      st.indexVolView = false;
      syncFilterInputs();
      selectIssueKey(rawKey, false, true);
      const targetMeta = idx.byKey.get(resolved.key);
      const axNote = resolved.isSecondary && resolved.axisIndex ? ` (المحور ${resolved.axisIndex})` : '';
      if (typeof window.showToast === 'function') window.showToast(`تم الانتقال إلى ${formatKeyBadge(targetMeta)}${axNote}`);
      return;
    }
    if (typeof window.showToast === 'function') window.showToast(`لم يُعثر على مسألة برقم «${val}» ضمن التسلسل [1]–[810]`);
    if (inp) inp.focus();
  }

  /* -------------------- Printed Library & Interactive 3D Showcase -------------------- */

  function getCurrentActiveVol() {
    const lib = getPrintedLibrary();
    const idxVolObj = lib.find(v => v.isIndexVolume);
    if (st.indexVolView && idxVolObj) return Number(idxVolObj.vol);
    if (st.vol >= 1) return st.vol;
    const pv = getPrintedVolForKey(st.selKey);
    return pv !== null ? pv : (st.showcaseVol || 1);
  }

  function getVolRangeBadge(v) {
    if (!v) return '';
    if (v.isIndexVolume) return `${v.badge} • ٦ كشافات + الفهرس التفصيلي [١]–[٨١٠]`;
    if (typeof v.issueStart === 'number' && typeof v.issueEnd === 'number') {
      return `${v.badge} • المسائل [${toArDigits(v.issueStart)}]–[${toArDigits(v.issueEnd)}]`;
    }
    return v.badge || '';
  }

  function getVolFeaturedStatsHtml(v) {
    if (!v) return '';
    if (v.isIndexVolume) {
      return `<span><strong>${fmtArInt(v.pages)}</strong> صفحة</span><span>•</span><span><strong>٦</strong> كشافات + الثبت العام</span><span>•</span><span>PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></span>`;
    }
    return `<span><strong>${fmtArInt(v.pages)}</strong> صفحة</span><span>•</span><span><strong>${fmtArInt(v.issueCount)}</strong> مسألة</span><span>•</span><span><strong>${fmtArInt(v.entriesCount)}</strong> نصاً موثقاً</span><span>•</span><span>PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></span>`;
  }

  function downloadAllTatawwurVolumes() {
    const lib = getPrintedLibrary();
    const files = lib.filter(v => v.pdf);
    files.forEach((v, idx) => {
      const path = v.pdf;
      setTimeout(() => {
        const a = document.createElement('a');
        a.href = './' + encodeURI(path);
        a.download = path.split('/').pop();
        a.style.display = 'none';
        document.body.appendChild(a);
        a.click();
        a.remove();
      }, idx * 450);
    });
    if (typeof window.showToast === 'function') {
      window.showToast(`جارٍ تحميل المجموعة الكاملة لتطور المسائل الأصولية (${fmtVolCountAr(files.length)} PDF)...`);
    }
  }

  function buildDownloadAllBarHtml(lib, scopePrefix) {
    const totalPages = lib.reduce((s, v) => s + Number(v.pages || 0), 0);
    const totalPdfMB = lib.reduce((s, v) => s + Number(v.pdfSizeMB || 0), 0);
    return `
      <div class="tw-lib-all-bar">
        <div class="flex items-center gap-3 min-w-0">
          <img src="./assets/logo-emblem.webp${V}" alt="" width="38" height="38" class="rounded-lg shrink-0 border border-[#C59B27]/60" />
          <div class="min-w-0">
            <div class="text-sm font-extrabold text-[var(--foreground)]">المجموعة الكاملة — تطور المسائل الأصولية عند الحنابلة (${fmtVolCountAr(lib.length)} PDF)</div>
            <div class="text-xs text-[var(--muted-foreground)]">طبعة تراثية على التسلسل الصافي [١]–[٨١٠] بأغلفة مذهّبة وكشافات جامعة • الإجمالي: <strong>${fmtArInt(totalPages)} صفحة</strong> (${fmtArDec(totalPdfMB)} م.ب)</div>
          </div>
        </div>
        <button type="button" data-tw-dl-all="pdf" id="${scopePrefix}DownloadAllPdfBtn" class="tw-dl-all-btn shrink-0">
          ${SVG_DL_ICON}
          <span>تحميل المجموعة الكاملة (${fmtVolCountAr(lib.length)} PDF)</span>
        </button>
      </div>
    `;
  }

  function buildVolumeCardsHtml(lib, activeVolNum, mode) {
    const contentVolCount = lib.filter(v => !v.isIndexVolume).length;
    const isModal = mode === 'modal';
    return lib.map(v => {
      const isActive = activeVolNum !== null && activeVolNum !== undefined && Number(v.vol) === Number(activeVolNum);
      const pdfHref = v.pdf ? './' + encodeURI(v.pdf) : '';
      const webpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
      const pngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';
      const metaRows = v.isIndexVolume
        ? `
          <div>المحتوى: <strong>٦ كشافات + الفهرس التفصيلي [١]–[٨١٠]</strong></div>
          <div>الصفحات: <strong>${fmtArInt(v.pages)} صفحة</strong></div>
          <div>الحجم: PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></div>
        `
        : `
          <div>النطاق: <strong>[${toArDigits(v.issueStart)}]–[${toArDigits(v.issueEnd)}]</strong> (${fmtArInt(v.issueCount)} مسألة • ${fmtArInt(v.entriesCount)} نصاً)</div>
          <div>الصفحات: <strong>${fmtArInt(v.pages)} صفحة</strong></div>
          <div>الحجم: PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></div>
        `;

      const browseBtnHtml = !v.isIndexVolume
        ? `<button type="button" class="tw-lib-browse-btn" data-tw-browse-vol="${v.vol}">تصفّح مسائل المجلد تفاعلياً ←</button>`
        : `<button type="button" class="tw-lib-browse-btn" data-tw-browse-vol="${v.vol}" data-tw-lib-browse-index="1">عرض الكشافات الستة تفاعلياً ←</button>`;

      return `
        <article class="tw-lib-card${isActive ? ' tw-lib-card--active' : ''}${v.isIndexVolume ? ' tw-lib-card--index' : ''}" data-lib-vol="${v.vol}" data-tw-card-scope="${isModal ? 'modal' : 'inline'}">
          ${isActive ? '<span class="tw-lib-active-pill">المجلد المحدد</span>' : ''}
          <a class="tw-lib-cover-link" href="${pdfHref}" target="_blank" rel="noopener" title="معاينة ${esc(v.title)} بصيغة PDF">
            <picture>
              ${webpHref ? `<source srcset="${webpHref}" type="image/webp">` : ''}
              <img class="tw-lib-cover-img" src="${pngHref}" alt="غلاف ${esc(v.title)}" width="480" height="678" loading="lazy" decoding="async" />
            </picture>
            <div class="tw-lib-cover-fallback" aria-hidden="true">
              <div style="font-size:0.68rem;color:#F2D88B;font-weight:700;">موسوعة الأصول الحنبلية</div>
              <div style="font-size:0.95rem;font-weight:800;line-height:1.5;color:#FFF4D2;">تطور المسائل الأصولية<br>عند الحنابلة</div>
              <div style="padding:0.25rem 0.55rem;border:1px solid #C59B27;border-radius:0.4rem;font-size:0.72rem;font-weight:800;color:#F5DF98;">${esc(v.badge)}</div>
              <div style="font-size:0.66rem;color:#FAF6EE;">إعداد: عبدالله أحمد الحريتي</div>
            </div>
            <span class="tw-lib-cover-hint">معاينة PDF ↗</span>
          </a>
          <div class="tw-lib-card-info">
            <div class="tw-lib-vol-badge">${esc(v.badge)}</div>
            <h3 class="tw-lib-vol-subject">${esc(v.subject)}</h3>
            <div class="tw-lib-meta-rows">${metaRows}</div>
          </div>
          <div class="tw-lib-actions">
            ${pdfHref ? `
              <div class="tw-lib-pdf-group">
                <a class="tw-lib-btn-pdf" href="${pdfHref}" target="_blank" rel="noopener" title="معاينة ملف PDF في تبويب جديد">${SVG_PDF_ICON}<span>تصفح / معاينة PDF</span></a>
                <a class="tw-lib-btn-pdf-dl" href="${pdfHref}" download title="تحميل ملف PDF مباشرةً" aria-label="تحميل PDF ${esc(v.badge)}">${SVG_DL_ICON}<span> تحميل</span></a>
              </div>
            ` : ''}
            ${browseBtnHtml}
            ${v.isIndexVolume ? `<div class="tw-lib-index-note">مرجع كشافي شامل لمجلدات المتن الـ ${fmtArInt(contentVolCount)}</div>` : ''}
          </div>
        </article>
      `;
    }).join('');
  }

  function buildShowcaseStageHtml(lib, activeVol, options) {
    const mode = (options && options.mode) || 'inline';
    const prefix = mode === 'modal' ? 'twModal' : 'twInline';
    const spineAttr = mode === 'modal' ? 'data-tw-modal-spine' : 'data-tw-inline-spine';
    const v = activeVol || lib[0];
    if (!v) return '';

    const activePdfHref = v.pdf ? './' + encodeURI(v.pdf) : '#';
    const activeWebpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
    const activePngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';
    const numAr = toArDigits(v.vol);
    const totalCountAr = fmtVolCountAr(lib.length);

    const spinesHtml = lib.map(item => {
      const isSel = Number(item.vol) === Number(v.vol);
      const itemNumAr = toArDigits(item.vol);
      return `
        <button type="button" class="sharh-spine${isSel ? ' is-selected' : ''}" ${spineAttr}="${item.vol}" aria-pressed="${isSel ? 'true' : 'false'}" title="${esc(item.badge)}: ${esc(item.subject)}">
          <span class="sharh-spine-top">تطور<br>المسائل</span>
          <span class="sharh-spine-shamsa" aria-label="${esc(item.badge)}">${itemNumAr}</span>
          <span class="sharh-spine-scope">${esc(item.spineShort || item.subject)}</span>
          <span class="sharh-spine-author">الحريتي</span>
        </button>`;
    }).join('');

    const browseLabel = v.isIndexVolume ? 'عرض الكشافات تفاعلياً ←' : 'تصفّح مسائل المجلد تفاعلياً ←';

    const captionRightHtml = mode === 'inline'
      ? `
        <span>رفُّ المجلدات (${totalCountAr}) — اضغط على أي كعب للتصفح التفاعلي</span>
        <div class="tw-showcase-caption-actions">
          <button type="button" id="twInlineAllVolsPill" class="tw-showcase-pill-btn${st.vol < 0 && !st.indexVolView ? ' is-active' : ''}" aria-pressed="${st.vol < 0 && !st.indexVolView ? 'true' : 'false'}">كل المجلدات [١–٨١٠]</button>
          <button type="button" id="twInlineToggleCardsBtn" class="tw-showcase-pill-btn${st.inlineCardsOpen ? ' is-active' : ''}" aria-expanded="${st.inlineCardsOpen ? 'true' : 'false'}">بطاقات الأغلفة (PDF) ${st.inlineCardsOpen ? '▴' : '▾'}</button>
        </div>`
      : `
        <span>رفُّ المجلدات (${totalCountAr})</span>
        <span>اضغط على أي كعب لمعاينة غلافه ومسائله</span>`;

    return `
      <section class="sharh-showcase-stage tw-showcase-stage" id="${prefix}ShowcaseStage" aria-label="العرض ثلاثي الأبعاد لأغلفة وكعوب مجلدات تطور المسائل الأصولية">
        <div class="sharh-showcase-grid">
          <div class="sharh-featured-col">
            <div class="sharh-3d-scene">
              <a id="${prefix}FeaturedBookLink" class="sharh-3d-book" href="${activePdfHref}" target="_blank" rel="noopener" title="معاينة ${esc(v.title)} بصيغة PDF">
                <div class="sharh-3d-book-front">
                  <picture>
                    <source id="${prefix}FeaturedCoverWebp" srcset="${activeWebpHref}" type="image/webp">
                    <img id="${prefix}FeaturedCoverImg" src="${activePngHref}" alt="غلاف ${esc(v.title)}" width="480" height="678" decoding="async" />
                  </picture>
                </div>
                <div class="sharh-3d-book-spine" aria-hidden="true">
                  <span class="sharh-3d-book-spine-title">تطور المسائل</span>
                  <span id="${prefix}FeaturedSpineNum" class="sharh-3d-book-spine-num">${numAr}</span>
                  <span class="sharh-3d-book-spine-title">الحريتي</span>
                </div>
                <div class="sharh-3d-book-pages" aria-hidden="true"></div>
              </a>
              <div class="sharh-3d-shadow" aria-hidden="true"></div>
            </div>
            <div class="sharh-featured-info">
              <span id="${prefix}FeaturedBadge" class="sharh-featured-eyebrow">${esc(getVolRangeBadge(v))}</span>
              <h3 id="${prefix}FeaturedTitle" class="sharh-featured-title">تطور المسائل الأصولية — ${esc(v.badge)}</h3>
              <p id="${prefix}FeaturedScope" class="sharh-featured-scope">${esc(v.subject)}</p>
              <div id="${prefix}FeaturedStats" class="sharh-featured-stats">${getVolFeaturedStatsHtml(v)}</div>
              <div class="sharh-featured-actions">
                <button type="button" id="${prefix}FeaturedBrowseBtn" class="sharh-feat-btn-primary" data-tw-featured-browse="${v.vol}" data-tw-browse-mode="${mode}">${SVG_VOL_ICON}<span>${browseLabel}</span></button>
                <a id="${prefix}FeaturedPreviewBtn" class="sharh-feat-btn-secondary" href="${activePdfHref}" target="_blank" rel="noopener">${SVG_PDF_ICON}<span>معاينة PDF</span></a>
                <a id="${prefix}FeaturedDlPdfBtn" class="sharh-feat-btn-secondary" href="${activePdfHref}" download="${esc(v.pdf ? v.pdf.split('/').pop() : '')}">${SVG_DL_ICON}<span>تحميل PDF</span></a>
              </div>
            </div>
          </div>

          <div class="sharh-spines-col">
            <div class="sharh-spines-caption">${captionRightHtml}</div>
            <div class="sharh-spines-shelf-wrap">
              <div class="sharh-spines-row" role="group" aria-label="كعوب المجلدات">${spinesHtml}</div>
              <div class="sharh-shelf-ledge" aria-hidden="true"></div>
            </div>
          </div>
        </div>
        ${mode === 'inline' ? `<div id="twInlineCardsContainer" class="tw-inline-cards-wrap${st.inlineCardsOpen ? '' : ' hidden'}"></div>` : ''}
      </section>
    `;
  }

  function updateShowcaseContainerDom(container, prefix, volNum, spineAttr) {
    if (!container) return;
    const lib = getPrintedLibrary();
    const v = lib.find(item => Number(item.vol) === Number(volNum)) || lib[0];
    if (!v) return;

    const pdfHref = v.pdf ? './' + encodeURI(v.pdf) : '#';
    const webpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
    const pngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';

    const bookLink = container.querySelector(`#${prefix}FeaturedBookLink`);
    if (bookLink) { bookLink.href = pdfHref; bookLink.title = `معاينة ${v.title} بصيغة PDF`; }
    const srcWebp = container.querySelector(`#${prefix}FeaturedCoverWebp`);
    if (srcWebp) srcWebp.setAttribute('srcset', webpHref);
    const imgCover = container.querySelector(`#${prefix}FeaturedCoverImg`);
    if (imgCover) { imgCover.src = pngHref; imgCover.alt = `غلاف ${v.title}`; }
    const spineNum = container.querySelector(`#${prefix}FeaturedSpineNum`);
    if (spineNum) spineNum.textContent = toArDigits(v.vol);

    const badgeEl = container.querySelector(`#${prefix}FeaturedBadge`);
    if (badgeEl) badgeEl.textContent = getVolRangeBadge(v);
    const titleEl = container.querySelector(`#${prefix}FeaturedTitle`);
    if (titleEl) titleEl.textContent = `تطور المسائل الأصولية — ${v.badge}`;
    const scopeEl = container.querySelector(`#${prefix}FeaturedScope`);
    if (scopeEl) scopeEl.textContent = v.subject;
    const statsEl = container.querySelector(`#${prefix}FeaturedStats`);
    if (statsEl) statsEl.innerHTML = getVolFeaturedStatsHtml(v);

    const browseBtn = container.querySelector(`#${prefix}FeaturedBrowseBtn`);
    if (browseBtn) {
      browseBtn.setAttribute('data-tw-featured-browse', String(v.vol));
      const span = browseBtn.querySelector('span');
      if (span) span.textContent = v.isIndexVolume ? 'عرض الكشافات تفاعلياً ←' : 'تصفّح مسائل المجلد تفاعلياً ←';
    }
    const previewBtn = container.querySelector(`#${prefix}FeaturedPreviewBtn`);
    if (previewBtn) previewBtn.href = pdfHref;
    const dlPdfBtn = container.querySelector(`#${prefix}FeaturedDlPdfBtn`);
    if (dlPdfBtn) {
      dlPdfBtn.href = pdfHref;
      if (v.pdf) dlPdfBtn.setAttribute('download', v.pdf.split('/').pop());
    }

    container.querySelectorAll(`[${spineAttr}]`).forEach(btn => {
      const isSel = Number(btn.getAttribute(spineAttr)) === Number(v.vol);
      btn.classList.toggle('is-selected', isSel);
      btn.setAttribute('aria-pressed', isSel ? 'true' : 'false');
    });

    container.querySelectorAll('[data-lib-vol]').forEach(card => {
      const isSel = Number(card.getAttribute('data-lib-vol')) === Number(v.vol);
      card.classList.toggle('tw-lib-card--active', isSel);
      let pill = card.querySelector('.tw-lib-active-pill');
      if (isSel && !pill) {
        pill = document.createElement('span');
        pill.className = 'tw-lib-active-pill';
        pill.textContent = 'المجلد المحدد';
        card.prepend(pill);
      } else if (!isSel && pill) {
        pill.remove();
      }
    });
  }

  function syncInlineShowcaseDom(volNum) {
    const host = document.getElementById('twInlineShowcaseHost');
    if (!host) return;
    const targetVol = Number(volNum || st.showcaseVol || 1);
    updateShowcaseContainerDom(host, 'twInline', targetVol, 'data-tw-inline-spine');

    const allPill = host.querySelector('#twInlineAllVolsPill');
    if (allPill) {
      const isAll = st.vol < 0 && !st.indexVolView;
      allPill.classList.toggle('is-active', isAll);
      allPill.setAttribute('aria-pressed', isAll ? 'true' : 'false');
    }
    const toggleBtn = host.querySelector('#twInlineToggleCardsBtn');
    if (toggleBtn) {
      toggleBtn.classList.toggle('is-active', st.inlineCardsOpen);
      toggleBtn.setAttribute('aria-expanded', st.inlineCardsOpen ? 'true' : 'false');
      toggleBtn.textContent = `بطاقات الأغلفة (PDF) ${st.inlineCardsOpen ? '▴' : '▾'}`;
    }
  }

  function renderInlineCardsGrid() {
    const wrap = document.getElementById('twInlineCardsContainer');
    if (!wrap) return;
    wrap.classList.toggle('hidden', !st.inlineCardsOpen);
    if (!st.inlineCardsOpen) return;
    const lib = getPrintedLibrary();
    wrap.innerHTML = `
      ${buildDownloadAllBarHtml(lib, 'twInline')}
      <div class="tw-lib-grid">${buildVolumeCardsHtml(lib, st.showcaseVol, 'inline')}</div>
    `;
  }

  function renderIndexVolumeDetail(doScroll) {
    const lib = getPrintedLibrary();
    const volIdx = lib.find(v => v.isIndexVolume);
    if (!volIdx) return;
    const contentCount = lib.filter(v => !v.isIndexVolume).length;

    st.vol = Number(volIdx.vol);
    st.showcaseVol = Number(volIdx.vol);
    st.indexVolView = true;
    st.bookFilter = 'all';
    st.coverageFilter = 'all';
    st.q = '';
    syncFilterInputs();

    const filtered = getFilteredItems();
    renderBookAndCoveragePills();
    renderSidebarTree(filtered);
    renderQuickNavBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(volIdx.vol);

    const d = document.getElementById('twDetail');
    if (!d) return;
    const pdfHref = volIdx.pdf ? './' + encodeURI(volIdx.pdf) : '#';

    d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
    d.innerHTML = `
      <div class="space-y-4">
        <div class="border-b border-[var(--card-border)] pb-4 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
          <div class="space-y-1.5 min-w-0 flex-1">
            <div class="flex items-center gap-2 flex-wrap text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">${esc(volIdx.badge)}</span>
              <span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] font-semibold">${fmtArInt(volIdx.pages)} صفحة</span>
              <span class="text-[var(--muted-foreground)]">مرجع كشافي شامل لمجلدات المتن الـ ${fmtArInt(contentCount)} (مسائل «مختصر التحرير» [١]–[٨١٠])</span>
            </div>
            <h3 class="text-base sm:text-lg font-extrabold text-[var(--foreground)] m-0">${esc(volIdx.title)}</h3>
            <p class="text-xs sm:text-sm text-[var(--muted-foreground)] m-0 leading-relaxed">يجمع هذا المجلد ستة كشافات علمية محققة مع الثبت العام للمصادر الـ ٢٤، لتمكين الباحث من الوصول المباشر إلى أي آية أو حديث أو علم أو كتاب أو قاعدة أصولية أو مسألة من [١] إلى [٨١٠] بأرقام الصفحات الفعلية.</p>
          </div>
          <div class="tw-lib-pdf-group shrink-0">
            <a href="${pdfHref}" target="_blank" rel="noopener" class="tw-lib-btn-pdf px-3 py-2 text-xs">${SVG_PDF_ICON}<span>معاينة PDF (${fmtArDec(volIdx.pdfSizeMB)} م.ب)</span></a>
            <a href="${pdfHref}" download class="tw-lib-btn-pdf-dl px-3 py-2 text-xs" title="تحميل ملف PDF مباشرةً" aria-label="تحميل PDF ${esc(volIdx.badge)}">${SVG_DL_ICON}<span> تحميل</span></a>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          ${INDEX_VOL_SECTIONS.map(sec => `
            <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/50 p-3.5 space-y-1.5">
              <div class="flex items-center gap-2">
                <span class="inline-flex items-center justify-center w-6 h-6 rounded-full bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold shrink-0">${sec.num}</span>
                <h4 class="text-xs sm:text-sm font-bold text-[var(--foreground)] m-0">${esc(sec.title)}</h4>
              </div>
              <p class="text-xs text-[var(--muted-foreground)] leading-relaxed m-0">${esc(sec.desc)}</p>
            </div>
          `).join('')}
        </div>

        <div class="pt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--card-border)]">
          <span class="text-xs text-[var(--muted-foreground)]">اختر أي مسألة من الفهرس الجانبي أو انقر على أي كعب مجلد للعودة إلى التصفح التفاعلي للنصوص ودراسة التطور.</span>
          <button type="button" id="twIndexBackToAllBtn" class="px-3.5 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">العودة لتصفح جميع المسائل [١–٨١٠] ←</button>
        </div>
      </div>
    `;

    const backBtn = document.getElementById('twIndexBackToAllBtn');
    if (backBtn) {
      backBtn.addEventListener('click', () => {
        st.vol = -1;
        st.indexVolView = false;
        syncFilterInputs();
        selectIssueKey(st.selKey || '1', false, false);
      });
    }
    if (doScroll) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  function browsePrintedVolume(volNum, options) {
    const opts = options || {};
    const lib = getPrintedLibrary();
    const v = lib.find(item => Number(item.vol) === Number(volNum));
    if (!v) return;

    st.showcaseVol = Number(v.vol);
    if (v.isIndexVolume) {
      renderIndexVolumeDetail(Boolean(opts.scrollToDetail));
      return;
    }

    st.vol = Number(v.vol);
    st.bookFilter = 'all';
    st.coverageFilter = 'all';
    st.q = '';
    st.indexVolView = false;
    syncFilterInputs();

    const filtered = getFilteredItems();
    const currentInVol = !opts.forceFirst && filtered.some(it => it.k === st.selKey);
    const target = currentInVol ? filtered.find(it => it.k === st.selKey) : filtered[0];
    if (target) {
      selectIssueKey(target.k, false, Boolean(opts.scrollToDetail));
    } else {
      onFiltersUpdated(false);
    }
  }

  function handleSpinesRowKeydown(ev, spineAttr, onSelectVol) {
    const btn = ev.target.closest(`[${spineAttr}]`);
    if (!btn) return;
    const row = btn.closest('.sharh-spines-row');
    if (!row) return;
    const spines = Array.from(row.querySelectorAll(`[${spineAttr}]`));
    const idx = spines.indexOf(btn);
    if (idx < 0) return;

    let nextIdx = -1;
    if (ev.key === 'ArrowLeft') nextIdx = Math.min(spines.length - 1, idx + 1);
    else if (ev.key === 'ArrowRight') nextIdx = Math.max(0, idx - 1);
    else if (ev.key === 'Home') nextIdx = 0;
    else if (ev.key === 'End') nextIdx = spines.length - 1;

    if (nextIdx >= 0 && nextIdx !== idx) {
      ev.preventDefault();
      const target = spines[nextIdx];
      target.focus();
      const vNum = Number(target.getAttribute(spineAttr));
      if (!isNaN(vNum)) onSelectVol(vNum);
    }
  }

  function selectModalShowcaseVolume(volNum) {
    const dlg = document.getElementById('twPrintedLibDialog');
    if (!dlg) return;
    st.modalShowcaseVol = Number(volNum) || 1;
    updateShowcaseContainerDom(dlg, 'twModal', st.modalShowcaseVol, 'data-tw-modal-spine');
  }

  function ensurePrintedLibraryDialog() {
    let dlg = document.getElementById('twPrintedLibDialog');
    if (dlg) return dlg;
    dlg = document.createElement('dialog');
    dlg.id = 'twPrintedLibDialog';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'twPrintedLibTitle');

    if (!('closedBy' in HTMLDialogElement.prototype)) {
      let downOutside = false;
      const isOutside = (ev) => {
        const r = dlg.getBoundingClientRect();
        return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
      };
      dlg.addEventListener('pointerdown', (ev) => { downOutside = ev.target === dlg && isOutside(ev); });
      dlg.addEventListener('pointerup', (ev) => {
        if (downOutside && ev.target === dlg && isOutside(ev)) dlg.close('dismiss');
        downOutside = false;
      });
    }

    dlg.addEventListener('close', () => { dlg.returnValue = ''; });
    dlg.addEventListener('keydown', (ev) => {
      handleSpinesRowKeydown(ev, 'data-tw-modal-spine', (vNum) => selectModalShowcaseVolume(vNum));
    });
    dlg.addEventListener('click', (ev) => {
      if (ev.target.closest('#twPrintedLibClose')) { dlg.close('close'); return; }
      const dlAllBtn = ev.target.closest('[data-tw-dl-all]');
      if (dlAllBtn) { downloadAllTatawwurVolumes(); return; }
      const spineBtn = ev.target.closest('[data-tw-modal-spine]');
      if (spineBtn) { selectModalShowcaseVolume(Number(spineBtn.getAttribute('data-tw-modal-spine'))); return; }
      const featBrowseBtn = ev.target.closest('[data-tw-featured-browse]');
      if (featBrowseBtn) {
        const vNum = Number(featBrowseBtn.getAttribute('data-tw-featured-browse'));
        dlg.close('browse');
        if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: true, scrollToDetail: true });
        return;
      }
      const browseBtn = ev.target.closest('[data-tw-browse-vol]');
      if (browseBtn) {
        const vNum = Number(browseBtn.getAttribute('data-tw-browse-vol'));
        dlg.close('browse');
        if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: true, scrollToDetail: true });
        return;
      }
      const card = ev.target.closest('.tw-lib-card[data-lib-vol]');
      if (card && !ev.target.closest('a, button')) {
        const vNum = Number(card.getAttribute('data-lib-vol'));
        if (!isNaN(vNum)) selectModalShowcaseVolume(vNum);
      }
    });
    dlg.addEventListener('error', (ev) => {
      const t = ev.target;
      if (t && t.tagName === 'IMG' && t.classList.contains('tw-lib-cover-img')) {
        const link = t.closest('.tw-lib-cover-link');
        if (link) link.classList.add('is-fallback');
      }
    }, true);

    document.body.appendChild(dlg);
    return dlg;
  }

  function renderPrintedLibraryModal(highlightVol) {
    const dlg = ensurePrintedLibraryDialog();
    const lib = getPrintedLibrary();
    const idx = getMasterIndex();
    const totalEntries = idx.stats.primary_entries_total || 8038;
    const totalPages = lib.reduce((s, v) => s + Number(v.pages || 0), 0);
    const activeVol = lib.find(item => Number(item.vol) === Number(highlightVol)) || lib[0];
    st.modalShowcaseVol = activeVol ? Number(activeVol.vol) : 1;

    dlg.innerHTML = `
      <header class="tw-lib-header">
        <div class="min-w-0 flex-1">
          <h1 id="twPrintedLibTitle" class="tw-lib-title">تطور المسائل الأصولية عند الحنابلة — المكتبة المطبوعة (٢١ × ٢٩٫٧ سم — A4)</h1>
          <div class="tw-lib-stats">
            <span><strong>${fmtVolCountAr(lib.length)}</strong> (PDF)</span>
            <span aria-hidden="true">•</span>
            <span>مسائل «مختصر التحرير» <strong>[١]–[٨١٠]</strong></span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalEntries)}</strong> شاهداً نصياً</span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalPages)}</strong> صفحة</span>
            <span aria-hidden="true">•</span>
            <span>إعداد: <strong>عبدالله أحمد الحريتي</strong></span>
          </div>
        </div>
        <button type="button" id="twPrintedLibClose" class="tw-lib-close" title="إغلاق النافذة (Esc)" aria-label="إغلاق نافذة المكتبة المطبوعة" autofocus>✕</button>
      </header>
      <div class="tw-lib-body">
        ${buildShowcaseStageHtml(lib, activeVol, { mode: 'modal' })}
        ${buildDownloadAllBarHtml(lib, 'twModal')}
        <div id="twPdfVolumesGrid" class="tw-lib-grid">${buildVolumeCardsHtml(lib, st.modalShowcaseVol, 'modal')}</div>
      </div>
    `;
    return dlg;
  }

  function openPrintedLibrary(volIndex) {
    return ensureManifest().then(() => {
      __indexCache = null;
      const hasExplicit = volIndex !== undefined && volIndex !== null && !isNaN(Number(volIndex));
      const targetVol = hasExplicit ? Number(volIndex) : getCurrentActiveVol();
      const dlg = renderPrintedLibraryModal(targetVol);
      if (!dlg.open) dlg.showModal();
    }).catch(() => {
      if (typeof window.showToast === 'function') window.showToast('تعذّر تحميل بيانات المكتبة المطبوعة.');
    });
  }

  /* -------------------- Project Introduction Modal -------------------- */

  function ensureProjectIntroDialog() {
    let dlg = document.getElementById('twProjectIntroDialog');
    if (dlg) return dlg;
    dlg = document.createElement('dialog');
    dlg.id = 'twProjectIntroDialog';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'twProjectIntroTitle');

    if (!('closedBy' in HTMLDialogElement.prototype)) {
      let downOutside = false;
      const isOutside = (ev) => {
        const r = dlg.getBoundingClientRect();
        return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
      };
      dlg.addEventListener('pointerdown', (ev) => { downOutside = ev.target === dlg && isOutside(ev); });
      dlg.addEventListener('pointerup', (ev) => {
        if (downOutside && ev.target === dlg && isOutside(ev)) dlg.close('dismiss');
        downOutside = false;
      });
    }
    dlg.addEventListener('close', () => { dlg.returnValue = ''; });
    dlg.addEventListener('click', (ev) => {
      if (ev.target.closest('#twProjectIntroClose')) dlg.close('close');
    });
    document.body.appendChild(dlg);
    return dlg;
  }

  function renderProjectIntroModal() {
    const dlg = ensureProjectIntroDialog();
    const intro = window.TATAWWUR_810_PROJECT_INTRO;
    if (!intro) return dlg;
    const renderP = (txt) => `<p class="tw-intro-p">${fmtQuranHtml(txt)}</p>`;
    dlg.innerHTML = `
      <header class="tw-lib-header">
        <div class="min-w-0 flex-1">
          <h1 id="twProjectIntroTitle" class="tw-lib-title">${esc(intro.title || 'مقدمة الكتاب ومنهج العمل')}</h1>
          <div class="tw-lib-stats">
            <span>تطور المسائل الأصولية عند الحنابلة</span>
            <span aria-hidden="true">•</span>
            <span>من الإمام أحمد (ت ٢٤١ هـ) إلى ابن النجار الفتوحي (ت ٩٧٢ هـ)</span>
          </div>
        </div>
        <button type="button" id="twProjectIntroClose" class="tw-lib-close" title="إغلاق النافذة (Esc)" aria-label="إغلاق نافذة مقدمة الكتاب">✕</button>
      </header>
      <div class="tw-intro-body">
        <article class="tw-intro-article">
          ${intro.basmala ? `<div class="tw-intro-basmala">${esc(intro.basmala)}</div>` : ''}
          ${(intro.opening_paragraphs || []).map(renderP).join('')}
          ${(intro.sections || []).map(sec => `
            <section class="tw-intro-sec">
              <h2 class="tw-intro-subhead">${esc(sec.heading || '')}</h2>
              ${(sec.paragraphs || []).map(renderP).join('')}
            </section>
          `).join('')}
          ${(intro.closing_paragraphs || []).map(renderP).join('')}
          <footer class="tw-intro-sig">
            <div class="tw-intro-sig-role">${esc(intro.signature_role || 'إعداد')}</div>
            <div class="tw-intro-sig-name">${esc(intro.signature_name || 'عبدالله أحمد الحريتي')}</div>
          </footer>
        </article>
      </div>
    `;
    return dlg;
  }

  function openProjectIntro() {
    return ensureManifest().then(() => {
      if (!window.TATAWWUR_810_PROJECT_INTRO) {
        if (typeof window.showToast === 'function') window.showToast('مقدمة الكتاب غير متاحة حالياً.');
        return;
      }
      const dlg = renderProjectIntroModal();
      if (!dlg.open) dlg.showModal();
      const body = dlg.querySelector('.tw-intro-body');
      if (body) body.scrollTop = 0;
    }).catch(() => {
      if (typeof window.showToast === 'function') window.showToast('تعذّر تحميل مقدمة الكتاب.');
    });
  }

  /* -------------------- Main Frame Layout -------------------- */

  function frame() {
    const idx = getMasterIndex();
    const s = idx.stats || {};
    const printedLib = getPrintedLibrary();
    const totalPrintableVols = printedLib.length;
    const totalPages = printedLib.reduce((sum, v) => sum + Number(v.pages || 0), 0);
    const initialShowcaseVol = printedLib.find(v => Number(v.vol) === Number(st.showcaseVol)) || printedLib[0];
    const inlineShowcaseHtml = printedLib.length
      ? buildShowcaseStageHtml(printedLib, initialShowcaseVol, { mode: 'inline' })
      : '';

    const volOptionsHtml = printedLib.map(v => {
      const countHint = v.isIndexVolume ? '٦ كشافات' : `[${v.issueStart}]–[${v.issueEnd}]`;
      return `<option value="${v.vol}" ${st.vol === Number(v.vol) ? 'selected' : ''}>${esc(v.title)} (${countHint})</option>`;
    }).join('');

    root().innerHTML = `
      <!-- 1. Compact Header + Book Intro Modal + Printed Library Trigger + Stats Strip -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base sm:text-lg font-bold flex flex-wrap items-center gap-2 m-0">
            <span>سادساً: تطور المسائل الأصولية عند الحنابلة</span>
            <span class="text-[11px] font-semibold px-2 py-0.5 rounded-full tint-success border text-[var(--success)]">مسائل «مختصر التحرير»</span>
          </h2>
          <div class="flex flex-wrap items-center gap-2">
            <button type="button" id="twOpenIntroBtn" class="tw-intro-trigger-btn">
              ${SVG_INTRO_ICON}
              <span>مقدمة الكتاب ومنهجه</span>
            </button>
            ${totalPrintableVols ? `
              <button type="button" id="twOpenLibBtn" class="tw-lib-trigger-btn">
                ${SVG_BOOKS_ICON}
                <span>المكتبة المطبوعة (${fmtVolCountAr(totalPrintableVols)})</span>
              </button>
            ` : ''}
          </div>
        </div>

        <div class="sec-stats-strip">
          <span><strong>${s.total_issues || 810}</strong> مسألة</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${s.covered_issues || 640}</strong> مشمولة بالشواهد</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${s.pending_issues || 170}</strong> قيد الاستكمال</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${Number(s.primary_entries_total || 8038).toLocaleString('en-US')}</strong> شاهداً نصياً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${s.total_sources || 24}</strong> مصدراً حنبلياً</span>
          ${totalPrintableVols ? `<span class="sec-stats-dot">•</span><span><strong>${totalPrintableVols}</strong> ${totalPrintableVols >= 11 ? 'مجلداً' : 'مجلدات'} (PDF)</span>` : ''}
          ${totalPages ? `<span class="sec-stats-dot">•</span><span><strong>${totalPages.toLocaleString('en-US')}</strong> صفحة</span>` : ''}
        </div>
      </div>

      <!-- 2. Interactive 3D Hero Book & Standing Book Spines Shelf -->
      <div id="twInlineShowcaseHost">${inlineShowcaseHtml}</div>

      <!-- 3. Ibn al-Najjar's 12 Books + Coverage Filter + Search & Direct Jump -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 sm:p-4 space-y-3">
        <div class="flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0 whitespace-nowrap lg:flex-wrap lg:whitespace-normal" id="twBookFilters"></div>
        <nav id="twSubNav" class="enc-subnav hidden" aria-label="الأبواب والمسائل الفرعية للقسم المختار في تطور المسائل"></nav>
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <div class="flex items-center gap-1.5 flex-wrap" id="twCoverageFilters"></div>
        </div>

        <div class="flex flex-col xl:flex-row xl:items-center gap-2">
          <div class="relative flex-1 min-w-0">
            <input
              id="twQ"
              type="search"
              aria-label="بحث في مسائل تطور المسائل الأصولية"
              placeholder="ابحث في عناوين المسائل ومحل النزاع..."
              class="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs sm:text-sm text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              value="${esc(st.q)}"
            />
          </div>
          <div class="flex items-center gap-2 flex-wrap min-w-0 max-w-full">
            ${totalPrintableVols ? `
              <select
                id="twVol"
                aria-label="تصفية حسب المجلد المطبوع"
                class="max-w-full min-w-0 px-2.5 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs font-semibold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              >
                <option value="-1" ${st.vol < 0 ? 'selected' : ''}>كل المجلدات</option>
                ${volOptionsHtml}
              </select>
            ` : ''}

            <div class="flex items-center gap-1.5 bg-[var(--content)] border border-[var(--border)] rounded-lg px-2 py-1">
              <label for="twJumpInput" class="text-xs font-semibold text-[var(--muted-foreground)] whitespace-nowrap">مسألة رقم:</label>
              <input
                id="twJumpInput"
                type="text"
                inputmode="numeric"
                placeholder="1–810"
                class="w-20 text-xs text-center rounded-md px-2 py-1 bg-[var(--card)] border border-[var(--border)] text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              />
              <button id="twJumpBtn" type="button" class="px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">انتقال</button>
            </div>

            <button id="twResetBtn" type="button" class="hidden px-2.5 py-1.5 rounded-lg tint-warning border text-[var(--warning)] text-xs font-bold hover:opacity-90 transition cursor-pointer">إعادة ضبط</button>
          </div>
        </div>
      </div>

      <!-- 4. Master-Detail Grid -->
      <div class="grid grid-cols-1 md:grid-cols-[310px_1fr] gap-4 items-start">
        <aside id="twIssueListPanel" class="hidden md:block mobile-drawer-panel bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 space-y-2 md:sticky md:top-32 max-h-[75vh] overflow-y-auto">
          <div class="flex items-center justify-between px-1 pb-2 border-b border-[var(--card-border)] shrink-0">
            <span class="text-xs font-bold text-[var(--muted-foreground)]">فهرس المسائل (<span id="twFilteredCount">${idx.items.length}</span>)</span>
            <button id="twCloseMobileList" type="button" onclick="window.closeMobileIndexDrawer && window.closeMobileIndexDrawer()" class="md:hidden px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)]">إغلاق ✕</button>
          </div>
          <div id="twList" class="space-y-1.5"></div>
        </aside>

        <div class="min-w-0 space-y-3">
          <div id="twQuickNavBar" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3"></div>
          <article id="twDetail" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0 min-h-[12rem] text-sm text-[var(--muted-foreground)]">جارٍ تحميل المسألة…</article>
        </div>
      </div>
    `;

    const openIntroBtn = document.getElementById('twOpenIntroBtn');
    if (openIntroBtn) openIntroBtn.addEventListener('click', () => openProjectIntro());
    const openLibBtn = document.getElementById('twOpenLibBtn');
    if (openLibBtn) openLibBtn.addEventListener('click', () => openPrintedLibrary());

    const showcaseHost = document.getElementById('twInlineShowcaseHost');
    if (showcaseHost) {
      showcaseHost.addEventListener('keydown', (ev) => {
        handleSpinesRowKeydown(ev, 'data-tw-inline-spine', (vNum) => {
          browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: false });
        });
      });
      showcaseHost.addEventListener('click', (ev) => {
        if (ev.target.closest('[data-tw-dl-all]')) { downloadAllTatawwurVolumes(); return; }
        if (ev.target.closest('#twInlineAllVolsPill')) {
          st.vol = -1; st.bookFilter = 'all'; st.coverageFilter = 'all'; st.q = ''; st.indexVolView = false;
          syncFilterInputs();
          selectIssueKey(st.selKey || 'intro', false, false);
          return;
        }
        if (ev.target.closest('#twInlineToggleCardsBtn')) {
          st.inlineCardsOpen = !st.inlineCardsOpen;
          renderInlineCardsGrid();
          syncInlineShowcaseDom(st.showcaseVol);
          return;
        }
        const spineBtn = ev.target.closest('[data-tw-inline-spine]');
        if (spineBtn) {
          const vNum = Number(spineBtn.getAttribute('data-tw-inline-spine'));
          if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: false });
          return;
        }
        const featBrowseBtn = ev.target.closest('[data-tw-featured-browse]');
        if (featBrowseBtn) {
          const vNum = Number(featBrowseBtn.getAttribute('data-tw-featured-browse'));
          if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: true });
          return;
        }
        const cardBrowseBtn = ev.target.closest('[data-tw-browse-vol]');
        if (cardBrowseBtn) {
          const vNum = Number(cardBrowseBtn.getAttribute('data-tw-browse-vol'));
          if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: true, scrollToDetail: true });
          return;
        }
        const card = ev.target.closest('.tw-lib-card[data-lib-vol]');
        if (card && !ev.target.closest('a, button')) {
          const vNum = Number(card.getAttribute('data-lib-vol'));
          if (!isNaN(vNum)) browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: false });
        }
      });
      showcaseHost.addEventListener('error', (ev) => {
        const t = ev.target;
        if (t && t.tagName === 'IMG' && t.classList.contains('tw-lib-cover-img')) {
          const link = t.closest('.tw-lib-cover-link');
          if (link) link.classList.add('is-fallback');
        }
      }, true);
      if (st.inlineCardsOpen) renderInlineCardsGrid();
    }

    const bookWrap = document.getElementById('twBookFilters');
    if (bookWrap) {
      bookWrap.addEventListener('click', e => {
        const b = e.target.closest('[data-tw-book]');
        if (!b) return;
        const val = b.getAttribute('data-tw-book');
        if (val === 'intro' || val === 'outro') {
          st.bookFilter = 'all';
          st.vol = -1;
          st.indexVolView = false;
          syncFilterInputs();
          selectIssueKey(val, false, false);
          return;
        }
        st.bookFilter = val === 'all' ? 'all' : Number(val);
        st.vol = -1;
        st.indexVolView = false;
        syncFilterInputs();
        onFiltersUpdated(true);
      });
    }

    const covWrap = document.getElementById('twCoverageFilters');
    if (covWrap) {
      covWrap.addEventListener('click', e => {
        const b = e.target.closest('[data-tw-cov]');
        if (!b) return;
        st.coverageFilter = b.getAttribute('data-tw-cov') || 'all';
        st.indexVolView = false;
        onFiltersUpdated(true);
      });
    }

    const qEl = document.getElementById('twQ');
    if (qEl) {
      qEl.addEventListener('input', () => {
        st.q = qEl.value;
        st.indexVolView = false;
        onFiltersUpdated(false);
      });
    }

    const volEl = document.getElementById('twVol');
    if (volEl) {
      volEl.addEventListener('change', () => {
        const vNum = Number(volEl.value);
        if (isNaN(vNum) || vNum < 0) {
          st.vol = -1;
          st.indexVolView = false;
          onFiltersUpdated(false);
          selectIssueKey(st.selKey || 'intro', false, false);
          return;
        }
        browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: false });
      });
    }

    const jumpBtn = document.getElementById('twJumpBtn');
    const jumpInp = document.getElementById('twJumpInput');
    if (jumpBtn) jumpBtn.addEventListener('click', () => jumpToTatawwurIssue());
    if (jumpInp) {
      jumpInp.addEventListener('keydown', e => {
        if (e.key === 'Enter') { e.preventDefault(); jumpToTatawwurIssue(); }
      });
    }

    const resetBtn = document.getElementById('twResetBtn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        st.bookFilter = 'all';
        st.coverageFilter = 'all';
        st.vol = -1;
        st.q = '';
        st.indexVolView = false;
        syncFilterInputs();
        if (jumpInp) jumpInp.value = '';
        selectIssueKey(st.selKey || 'intro', false, false);
      });
    }

    const listEl = document.getElementById('twList');
    if (listEl) {
      listEl.addEventListener('click', e => {
        const btn = e.target.closest('[data-tw-key]');
        if (btn) {
          const k = btn.getAttribute('data-tw-key');
          if (k) selectIssueKey(k, false, true);
        }
      });
    }

    const initKey = idx.byKey.has(st.selKey) ? st.selKey : 'intro';
    selectIssueKey(initKey, true, false);
  }

  /* -------------------- Global Search Integration API -------------------- */

  const AXIS_LABELS = [
    ['tahrir_evolution', 'تطور الصياغة والتحرير'],
    ['aqwal_evolution', 'تطور الأقوال والروايات'],
    ['influences', 'الأثر والتأثير'],
    ['madhhab_stability', 'خلاصة استقرار المذهب']
  ];

  function makeSnippet(rawText, qNorm) {
    const s = String(rawText || '').replace(/\s+/g, ' ').trim();
    if (!s) return '';
    const idx = norm(s).indexOf(qNorm);
    if (idx < 0) return s.slice(0, 120) + (s.length > 120 ? '...' : '');
    const start = Math.max(0, idx - 35);
    const end = Math.min(s.length, idx + 95);
    return (start > 0 ? '...' : '') + s.slice(start, end) + (end < s.length ? '...' : '');
  }

  let __allBooksLoading = null;
  function ensureAllVolumesForSearch() {
    if (__allBooksLoading) return __allBooksLoading;
    __allBooksLoading = ensureManifest().then(() => {
      const books = (window.TATAWWUR_810_MANIFEST && window.TATAWWUR_810_MANIFEST.books) || [];
      return Promise.all(books.map(b => ensureBook(b.book_index).catch(() => {})));
    }).then(() => {
      if (typeof window.refreshActiveGlobalSearch === 'function') {
        window.refreshActiveGlobalSearch();
      }
    });
    return __allBooksLoading;
  }

  function searchForGlobal(qNormRaw, limit) {
    const maxItems = limit || 6;
    const qNorm = norm(qNormRaw);
    const qNumOnly = toAscii(String(qNormRaw || '')).replace(/^[\[#\s]+|[\]\s]+$/g, '');
    const isNumQuery = /^\d{1,3}$/.test(qNumOnly);
    if (qNorm.length < 2 && !isNumQuery) {
      return { ready: Boolean(window.TATAWWUR_810_MANIFEST), allVolsLoaded: false, loadedVols: 0, totalVols: 12, items: [] };
    }
    if (!window.TATAWWUR_810_MANIFEST) {
      ensureManifest().then(() => {
        __indexCache = null;
        if (typeof window.refreshActiveGlobalSearch === 'function') window.refreshActiveGlobalSearch();
      }).catch(() => {});
      return { ready: false, allVolsLoaded: false, loadedVols: 0, totalVols: 12, items: [] };
    }

    const idx = getMasterIndex();
    const uniqBundles = Array.from(new Set(idx.books.map(b => bundleNumForBook(b.book_index))));
    const totalBooks = uniqBundles.length || 12;
    const loadedBooks = uniqBundles.filter(bn => Array.isArray(bookCache[bn]));
    const allVolsLoaded = loadedBooks.length === totalBooks;
    const items = [];
    const seen = new Set();

    // Exact numeric issue match first
    if (isNumQuery) {
      const rawK = String(parseInt(qNumOnly, 10));
      const resolved = resolveTatawwurKey(rawK);
      const it = idx.byKey.get(resolved.key);
      if (it) {
        seen.add(it.k);
        items.push({
          key: rawK,
          keyLabel: formatKeyBadge(it),
          title: it.t,
          category: `${it.bT} — ${it.chT}${resolved.isSecondary && resolved.axisIndex ? ` • المحور ${resolved.axisIndex}` : ''}`,
          entriesCount: it.n,
          matchField: resolved.isSecondary ? `المسألة [${rawK}] ضمن ${formatKeyBadge(it)}` : 'رقم المسألة',
          snippet: it.mn || '',
          openSubTab: 'texts'
        });
      }
    }

    // 1. Search loaded full bundles (mahall_niza, futuhi_matn, 4 analysis axes)
    for (let bi = 0; bi < loadedBooks.length && items.length < maxItems; bi++) {
      const arr = bookCache[loadedBooks[bi]] || [];
      for (let i = 0; i < arr.length && items.length < maxItems; i++) {
        const x = arr[i];
        if (!x || x.merged_into || seen.has(x.key)) continue;
        let matchField = '';
        let snippet = '';
        let openSubTab = 'texts';
        if (norm(`${x.title || ''} ${x.mutairi_marginal_title || ''}`).includes(qNorm)) {
          matchField = 'عنوان المسألة';
          snippet = String(x.mahall_niza || x.futuhi_matn || '').slice(0, 120);
        } else if (norm(x.mahall_niza || '').includes(qNorm)) {
          matchField = 'تحرير محل النزاع';
          snippet = makeSnippet(x.mahall_niza, qNorm);
        } else if (norm(x.futuhi_matn || '').includes(qNorm)) {
          matchField = 'نص المتن';
          snippet = makeSnippet(x.futuhi_matn, qNorm);
        } else if (x.analysis) {
          for (let ai = 0; ai < AXIS_LABELS.length; ai++) {
            const [ak, alabel] = AXIS_LABELS[ai];
            const aval = x.analysis[ak] || '';
            if (aval && norm(aval).includes(qNorm)) {
              matchField = alabel;
              snippet = makeSnippet(aval, qNorm);
              openSubTab = 'analysis';
              break;
            }
          }
        }
        if (matchField) {
          seen.add(x.key);
          items.push({
            key: x.key,
            keyLabel: formatKeyBadge(x),
            title: x.title,
            category: `${x.book_title || ''} — ${x.chapter_title || ''}`,
            entriesCount: Array.isArray(x.entries) ? x.entries.length : 0,
            matchField,
            snippet,
            openSubTab
          });
        }
      }
    }

    // 2. Search manifest index across all visible records
    for (let i = 0; i < idx.visibleItems.length && items.length < maxItems; i++) {
      const it = idx.visibleItems[i];
      if (seen.has(it.k)) continue;
      if (it.searchBlob.includes(qNorm)) {
        seen.add(it.k);
        items.push({
          key: it.k,
          keyLabel: formatKeyBadge(it),
          title: it.t,
          category: `${it.bT} — ${it.chT}`,
          entriesCount: it.n,
          matchField: 'فهرس المسائل',
          snippet: it.mn || '',
          openSubTab: 'texts'
        });
      }
    }

    return {
      ready: true,
      allVolsLoaded,
      loadedVols: loadedBooks.length,
      totalVols: totalBooks,
      loadingAll: Boolean(__allBooksLoading && !allVolsLoaded),
      items
    };
  }

  function openIssueFromGlobal(key, preferredSubTab) {
    const clean = toAscii(String(key || '').trim()).toLowerCase();
    if (!clean) return;
    if (preferredSubTab === 'analysis' || preferredSubTab === 'texts' || preferredSubTab === 'all') {
      st.subTab = preferredSubTab;
    }
    st.bookFilter = 'all';
    st.coverageFilter = 'all';
    st.vol = -1;
    st.q = '';
    st.indexVolView = false;
    const rawKey = (clean === 'intro' || clean === 'outro') ? clean : (/^\d{1,3}$/.test(clean) ? String(Math.max(1, Math.min(810, parseInt(clean, 10)))) : '1');
    const resolved = resolveTatawwurKey(rawKey);
    st.selKey = resolved.key;
    if (resolved.isSecondary && resolved.axisIndex) {
      st.viewMode = 'by_axis';
      st.axisFilter = 'all';
      st.pendingAxisScroll = resolved.axisIndex;
    }

    if (typeof window.switchTab === 'function') {
      window.switchTab('tatawwur', { skipScroll: true });
    }
    const r = root();
    if (!r) return;
    if (r.dataset.ready && window.TATAWWUR_810_MANIFEST) {
      syncFilterInputs();
      selectIssueKey(rawKey, false, true);
      return;
    }
    window.renderTatawwurTab();
  }

  window.jumpToTatawwurIssue = jumpToTatawwurIssue;
  window.TATAWWUR_UI = {
    ensureManifest,
    ensureBook,
    ensureAllVolumesForSearch,
    searchForGlobal,
    openIssue: openIssueFromGlobal,
    openSubIssue: openIssueFromGlobal,
    browsePrintedVolume,
    downloadAllVolumes: downloadAllTatawwurVolumes,
    openPrintedLibrary,
    openProjectIntro
  };

  window.renderTatawwurTab = function () {
    const r = root();
    if (!r) return;
    if (r.dataset.ready) return;
    r.textContent = 'جارٍ تحميل الفهرس…';
    ensureManifest().then(() => {
      __indexCache = null;
      r.dataset.ready = '1';
      frame();
    }).catch(() => {
      r.textContent = 'تعذّر تحميل الفهرس.';
    });
  };

  window.openTatawwurFromHash = function (id) {
    const clean = toAscii(String(id || '').trim()).toLowerCase();
    let rawKey = 'intro';
    if (clean === 'intro' || clean === 'outro') {
      rawKey = clean;
    } else if (/^\d{1,3}$/.test(clean)) {
      rawKey = String(Math.max(1, Math.min(810, parseInt(clean, 10))));
    }
    const resolved = resolveTatawwurKey(rawKey);
    st.selKey = resolved.key;
    if (resolved.isSecondary && resolved.axisIndex) {
      st.viewMode = 'by_axis';
      st.axisFilter = 'all';
      st.pendingAxisScroll = resolved.axisIndex;
    }
    const r = root();
    if (!r) return;
    if (r.dataset.ready && window.TATAWWUR_810_MANIFEST) {
      selectIssueKey(rawKey, true, false);
      return;
    }
    window.renderTatawwurTab();
  };
})();
