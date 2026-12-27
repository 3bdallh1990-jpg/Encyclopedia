/* الحقل الحادي عشر: تطور المسائل الأصولية عند الحنابلة — منظّم على المسائل الأم الـ 150 والتصنيفات الـ 12 */
(function () {
  'use strict';
  const V = '?v=' + encodeURIComponent(window.APP_BUILD_VERSION || '20261227.1826');
  const cache = {};
  const loading = {};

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

  const CATEGORIES = [
    { key: 'all', label: 'الكل' },
    { key: 'muqaddimat', label: 'المقدمات' },
    { key: 'lughawiyat', label: 'المباحث اللغوية' },
    { key: 'pre_ahkam', label: 'مقدمات الأحكام' },
    { key: 'taklifi', label: 'الأحكام التكليفية' },
    { key: 'wadai', label: 'الوضع والتكليف' },
    { key: 'adillah', label: 'الكتاب والسنة والإجماع' },
    { key: 'amr_nahy', label: 'الأمر والنهي' },
    { key: 'amm_takhsis', label: 'العام والتخصيص' },
    { key: 'dalalat_naskh', label: 'الدلالات والنسخ' },
    { key: 'qiyas', label: 'القياس والجدل' },
    { key: 'istidlal_ijtihad', label: 'الاستدلال والاجتهاد والتعارض' }
  ];

  const SPINE_SHORT_SCOPES = {
    1: 'المقدمات واللغة',
    2: 'الأحكام والكتاب',
    3: 'السنة والإجماع',
    4: 'تتمة الأدلة والأمر',
    5: 'الأمر والنهي والعام',
    6: 'العام والتخصيص',
    7: 'التخصيص والدلالات',
    8: 'الدلالات والنسخ',
    9: 'القياس ومسالك العلة',
    10: 'قوادح العلة والجدل',
    11: 'الاستدلال والاجتهاد',
    12: 'الكشافات الجامعة'
  };

  const INDEX_VOL_SECTIONS = [
    { num: '١', title: 'كشّاف الآيات القرآنية الكريمة', desc: 'مرتَّب على ترتيب سور المصحف الشريف وآياته مع الإحالة الدقيقة لمواضع الاستشهاد في المجلدات.' },
    { num: '٢', title: 'كشّاف الأحاديث والآثار', desc: 'جامع للأحاديث النبوية وآثار الصحابة والتابعين المستدل بها في مسائل الكتاب.' },
    { num: '٣', title: 'كشّاف الأعلام والفرق والمذاهب', desc: 'يشمل أئمة الحنابلة وسائر الأصوليين والفرق المذكورة عبر الأطوار الثلاثة للمذهب.' },
    { num: '٤', title: 'كشّاف الكتب والمصنفات', desc: 'مسرد لمصادر الكتاب الأربعة والعشرين والمؤلفات الأصولية والفقهية المحال إليها.' },
    { num: '٥', title: 'كشّاف القواعد والضوابط الأصولية والفقهية', desc: 'مفتاح سريع للقواعد والضوابط الكلية والتفريعات الفقهية المبنية عليها.' },
    { num: '٦', title: 'الفهرس التفصيلي والثبت العام', desc: 'فهرس جامع لمسائل الموسوعة الأم الـ ١٥٠ وجزئياتها الـ ٥٧٦ موزعةً على المجلدات الـ ١١.' }
  ];

  const st = {
    category: 'all',
    vol: -1,             // -1 = all printed volumes; 1..12 = active printed volume
    showcaseVol: 1,      // active volume highlighted in inline 3D book & 12-spine shelf
    modalShowcaseVol: 1, // active volume highlighted in Printed Library modal showcase
    inlineCardsOpen: false,
    indexVolView: false, // true when viewing Volume 12 interactive indexes overview
    q: '',
    parentId: 0,         // resolved dynamically to first covered parent issue (or hash target)
    sel: '',             // active sub-issue ID within parentId
    subTab: 'texts'      // 'texts' | 'analysis' | 'all'
  };

  window.TATAWWUR_REGISTER = function (n, arr) { cache[n] = arr; };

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
  function ensureManifest() {
    if (window.TATAWWUR_MANIFEST) return Promise.resolve();
    return loadScript('./data/tatawwur/manifest.js' + V);
  }
  function ensureVol(n) {
    if (cache[n]) return Promise.resolve();
    if (!loading[n]) loading[n] = loadScript('./data/tatawwur/vol_' + n + '.js' + V);
    return loading[n];
  }

  function cleanTitle(t) {
    return String(t || '').replace(/^المسألة \([^)]*\):\s*/, '');
  }

  function issueMatchesCategory(item, cat) {
    if (!cat || cat === 'all') return true;
    if (cat === 'amm_takhsis') {
      return ['amm_takhsis', 'aam_khass', 'takhsis_taqyid'].includes(item.category);
    }
    return item.category === cat;
  }

  function getMasterIndex() {
    if (__indexCache && __indexCache.ready) return __indexCache;
    const M = window.TATAWWUR_MANIFEST || [];
    const issues = Array.isArray(window.ISSUES) ? window.ISSUES : [];
    const subsByParent = new Map();
    const subById = new Map();
    const orderedSubs = [];

    M.forEach(v => {
      (v.items || []).forEach(raw => {
        const pid = Number(raw.p || String(raw.id).split('.')[0]);
        const item = {
          id: String(raw.id),
          p: pid,
          c: raw.c || '',
          t: raw.t || '',
          n: Number(raw.n || 0),
          vol: v.vol,
          volLabel: v.label || ''
        };
        if (!subsByParent.has(pid)) subsByParent.set(pid, []);
        subsByParent.get(pid).push(item);
        subById.set(item.id, item);
        orderedSubs.push(item);
      });
    });

    const parentList = issues.length
      ? issues
          .map(it => {
            const subs = subsByParent.get(it.id) || [];
            const vols = Array.from(new Set(subs.map(s => s.vol)));
            const covered = subs.length > 0;
            return {
              id: it.id,
              title: it.title || `المسألة (${it.id})`,
              shortTitle: it.shortTitle || cleanTitle(it.title),
              category: it.category || '',
              categoryLabel: it.categoryLabel || '',
              matn: it.matn || '',
              subs,
              vols,
              covered,
              totalTexts: subs.reduce((acc, s) => acc + s.n, 0),
              searchBlob: norm(
                `${it.id} ${it.title || ''} ${it.shortTitle || ''} ${it.categoryLabel || ''} ${it.matn || ''} ` +
                subs.map(s => `${s.id} ${s.t} ${s.c}`).join(' ')
              )
            };
          })
      : Array.from(subsByParent.entries())
          .sort((a, b) => a[0] - b[0])
          .map(([pid, subs]) => ({
            id: pid,
            title: subs[0].pt || `المسألة (${pid})`,
            shortTitle: subs[0].pt || cleanTitle(subs[0].t),
            category: '',
            categoryLabel: subs[0].c || '',
            matn: '',
            subs,
            vols: Array.from(new Set(subs.map(s => s.vol))),
            covered: true,
            totalTexts: subs.reduce((acc, s) => acc + s.n, 0),
            searchBlob: norm(`${pid} ` + subs.map(s => `${s.id} ${s.t} ${s.c}`).join(' '))
          }));

    const parentById = new Map();
    parentList.forEach(p => parentById.set(p.id, p));
    const coveredParents = parentList.filter(p => p.covered);
    const firstCoveredParent = coveredParents[0] || null;
    const lastCoveredParent = coveredParents[coveredParents.length - 1] || null;

    __indexCache = {
      ready: M.length > 0,
      manifest: M,
      parentList,
      parentById,
      subsByParent,
      subById,
      orderedSubs,
      coveredParentCount: coveredParents.length,
      firstCoveredParentId: firstCoveredParent ? firstCoveredParent.id : 1,
      firstCoveredSubId: firstCoveredParent && firstCoveredParent.subs[0] ? firstCoveredParent.subs[0].id : '1.1',
      lastCoveredParentId: lastCoveredParent ? lastCoveredParent.id : 150,
      totalSubIssues: orderedSubs.length,
      totalEntries: orderedSubs.reduce((acc, s) => acc + s.n, 0)
    };
    return __indexCache;
  }

  function parentMatchesPrintedVol(parent, printedVolNum) {
    if (printedVolNum < 0) return true;
    const lib = getPrintedLibrary();
    const pv = lib.find(v => Number(v.vol) === Number(printedVolNum));
    if (!pv) return true;
    if (pv.isIndexVolume) return true;
    if (typeof pv.parentStart === 'number' && typeof pv.parentEnd === 'number') {
      return parent.id >= pv.parentStart && parent.id <= pv.parentEnd;
    }
    return parent.vols.includes(printedVolNum);
  }

  function getFilteredParents() {
    const idx = getMasterIndex();
    const qRaw = st.q.trim();
    const qAscii = toAscii(qRaw);
    const qNorm = norm(qAscii);

    const exactSub = /^\d+\.\d+$/.exec(qAscii);
    if (exactSub && idx.subById.has(exactSub[0])) {
      const sub = idx.subById.get(exactSub[0]);
      const parent = idx.parentById.get(sub.p);
      if (parent && issueMatchesCategory(parent, st.category) && parentMatchesPrintedVol(parent, st.vol)) {
        return [parent];
      }
    }

    const exactParentNum = /^\d+$/.exec(qAscii) ? parseInt(qAscii, 10) : null;
    if (exactParentNum && idx.parentById.has(exactParentNum)) {
      const parent = idx.parentById.get(exactParentNum);
      if (issueMatchesCategory(parent, st.category) && parentMatchesPrintedVol(parent, st.vol)) {
        return [parent];
      }
    }

    return idx.parentList.filter(p => {
      if (!issueMatchesCategory(p, st.category)) return false;
      if (!parentMatchesPrintedVol(p, st.vol)) return false;
      if (qNorm && !p.searchBlob.includes(qNorm)) return false;
      return true;
    });
  }

  function prevNextParentFor(parentId, filtered) {
    const list = filtered && filtered.length ? filtered : getMasterIndex().parentList;
    const i = list.findIndex(p => p.id === parentId);
    if (i < 0) return { prev: null, next: null };
    return {
      prev: i > 0 ? list[i - 1] : null,
      next: i < list.length - 1 ? list[i + 1] : null
    };
  }

  function prevNextSubFor(subId, filteredParents) {
    const subs = [];
    const parents = filteredParents && filteredParents.length ? filteredParents : getMasterIndex().parentList;
    parents.forEach(p => {
      p.subs.forEach(s => {
        subs.push(s);
      });
    });
    const list = subs.length ? subs : getMasterIndex().orderedSubs;
    const i = list.findIndex(s => s.id === subId);
    if (i < 0) return { prev: null, next: null };
    return {
      prev: i > 0 ? list[i - 1] : null,
      next: i < list.length - 1 ? list[i + 1] : null
    };
  }

  /* -------------------- Accordion State Persistence -------------------- */

  const TEXTS_MODE_KEY = 'hanbali_tatawwur_texts_mode_v2';
  const AXES_MODE_KEY = 'hanbali_tatawwur_axes_mode_v1';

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
      x.title,
      x.mukhtasar_location,
      '',
      'نص الفتوحي: ' + x.futuhi_matn,
      'تحرير محل النزاع: ' + x.mahall_niza,
      '',
      '--- النصوص الحرفية مرتبة زمنياً ---'
    ];
    x.entries.slice().sort((a, b) => a.order - b.order).forEach((e, k) => {
      lines.push(`\n${k + 1}. ${e.book} — ${e.author} (${e.citation}):\n${e.verbatim_text}`);
    });
    const a = x.analysis || {};
    lines.push('\n--- دراسة التطور ---');
    if (a.tahrir_evolution) lines.push('\n1. تطور الصياغة والتحرير: ' + a.tahrir_evolution);
    if (a.aqwal_evolution) lines.push('\n2. تطور الأقوال والروايات والتقاسيم: ' + a.aqwal_evolution);
    if (a.influences) lines.push('\n3. الأثر والتأثير والمؤثرات: ' + a.influences);
    if (a.madhhab_stability) lines.push('\n4. خلاصة استقرار المذهب: ' + a.madhhab_stability);

    copyPlainText(lines.join('\n'), btn, 'تم نسخ المسألة ودراسة التطور بنجاح');
  }

  function openSuggestionForTatawwur(x) {
    if (typeof window.switchTab === 'function') window.switchTab('suggestions');
    if (typeof window.setSuggestionContext === 'function') {
      window.setSuggestionContext(
        'تطور المسائل الأصولية',
        `تطور المسألة (${x.sub_id}): ${x.title}`,
        `${x.title} — ${x.category_label || ''}`
      );
    }
    setTimeout(() => {
      const msgEl = document.getElementById('sugMessage');
      if (msgEl) msgEl.focus();
    }, 120);
  }

  /* -------------------- Sidebar Tree & Quick Parent Selector Bar -------------------- */

  function renderCategoryPills() {
    const wrap = document.getElementById('twCategoryFilters');
    if (!wrap) return;
    const idx = getMasterIndex();
    wrap.innerHTML = CATEGORIES.map(c => {
      const count = c.key === 'all'
        ? idx.parentList.length
        : idx.parentList.filter(p => issueMatchesCategory(p, c.key)).length;
      if (c.key !== 'all' && count === 0) return '';
      const active = st.category === c.key;
      return `<button type="button" data-tw-cat="${esc(c.key)}" class="tw-cat-btn ${active ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold transition cursor-pointer">${esc(c.label)} (${count})</button>`;
    }).join('');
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

    listEl.innerHTML = filtered.map(p => {
      const active = p.id === st.parentId;
      const badge = p.covered
        ? `<span class="px-1.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-[10px] font-bold">${p.subs.length} ${p.subs.length <= 10 && p.subs.length >= 3 ? 'جزئيات' : 'جزئية'}</span>`
        : '<span class="px-1.5 py-0.5 rounded-full bg-[var(--card)] border border-[var(--card-border)] text-[var(--muted-foreground)] text-[10px] font-semibold">قريباً</span>';

      const subTreeHtml = (active && p.subs.length) ? `
        <div class="mt-1.5 mr-2 pr-2 border-r-2 border-[var(--primary)] space-y-1">
          ${p.subs.map(s => {
            const isSubActive = s.id === st.sel;
            return `
              <button
                type="button"
                data-tw-sub-id="${esc(s.id)}"
                data-tw-parent-id="${p.id}"
                class="w-full text-right px-2 py-1.5 rounded-md text-[11px] leading-snug transition flex items-start justify-between gap-1.5 cursor-pointer ${
                  isSubActive
                    ? 'bg-[var(--primary)] text-[var(--primary-foreground)] font-bold shadow-sm'
                    : 'bg-[var(--card)] hover:bg-[var(--content)] text-[var(--foreground)] border border-[var(--card-border)]'
                }"
              >
                <span class="flex items-start gap-1.5 min-w-0">
                  <span class="shrink-0 font-bold font-mono opacity-90">${esc(s.id)}</span>
                  <span class="min-w-0">${esc(cleanTitle(s.t))}</span>
                </span>
                <span class="shrink-0 px-1.5 py-0.5 rounded text-[10px] font-bold ${isSubActive ? 'bg-white/20 text-white' : 'bg-[var(--content)] text-[var(--muted-foreground)]'}" title="${s.n} نصاً موثقاً">${s.n}</span>
              </button>
            `;
          }).join('')}
        </div>
      ` : '';

      return `
        <div>
          <button
            type="button"
            data-tw-select-parent="${p.id}"
            class="w-full text-right p-2.5 rounded-lg border transition cursor-pointer ${
              active
                ? 'tint-primary border text-[var(--foreground)] font-bold'
                : 'bg-[var(--content)] border-transparent hover:border-[var(--border)] text-[var(--foreground)]'
            }"
          >
            <div class="flex items-center justify-between gap-1.5 text-xs flex-wrap">
              <div class="flex items-center gap-1.5">
                <span class="px-1.5 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-semibold">${p.id}</span>
                ${badge}
              </div>
              <span class="text-[var(--muted-foreground)] text-[11px] truncate max-w-[135px]">${esc(p.categoryLabel)}</span>
            </div>
            <div class="text-xs sm:text-sm mt-1 leading-snug">${esc(p.shortTitle)}</div>
          </button>
          ${subTreeHtml}
        </div>
      `;
    }).join('');
  }

  function renderQuickParentBar(filtered) {
    const bar = document.getElementById('twQuickNavBar');
    if (!bar) return;
    const { prev, next } = prevNextParentFor(st.parentId, filtered);

    const optionsHtml = filtered.length
      ? filtered.map(p => {
          const suffix = p.covered ? ` (${p.subs.length} جزئية)` : ' (خارج نطاق التطور التجريبي)';
          return `<option value="${p.id}" ${p.id === st.parentId ? 'selected' : ''}>${p.id} — ${esc(p.shortTitle)}${suffix}</option>`;
        }).join('')
      : '<option value="">لا توجد مسائل مطابقة</option>';

    bar.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center gap-2">
        <div class="flex items-center gap-1.5 flex-1 min-w-0">
          <label for="twParentSelect" class="text-xs font-bold text-[var(--primary)] shrink-0">المسألة الأم (${filtered.length}):</label>
          <select
            id="twParentSelect"
            aria-label="اختيار المسألة الأم من المسائل الـ 150"
            class="flex-1 min-w-0 px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
          >${optionsHtml}</select>
        </div>
        <div class="inline-flex items-center gap-1.5 shrink-0 self-end sm:self-auto">
          <button
            type="button"
            id="twTopPrevBtn"
            ${prev ? `data-tw-parent-nav="${prev.id}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition ${prev ? 'hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer' : 'opacity-40 cursor-not-allowed text-[var(--muted-foreground)]'}"
            title="${prev ? `المسألة السابقة (${prev.id}): ${esc(prev.shortTitle)}` : 'أول مسألة'}"
          >→ السابقة</button>
          <button
            type="button"
            id="twTopNextBtn"
            ${next ? `data-tw-parent-nav="${next.id}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold transition ${next ? 'hover:opacity-90 cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
            title="${next ? `المسألة التالية (${next.id}): ${esc(next.shortTitle)}` : 'آخر مسألة'}"
          >التالية ←</button>
        </div>
      </div>
    `;

    const sel = document.getElementById('twParentSelect');
    if (sel) {
      sel.addEventListener('change', () => {
        const pid = parseInt(sel.value, 10);
        if (!isNaN(pid)) selectParentIssue(pid, null, false, false);
      });
    }
    bar.querySelectorAll('[data-tw-parent-nav]').forEach(btn => {
      btn.addEventListener('click', () => {
        const pid = parseInt(btn.getAttribute('data-tw-parent-nav'), 10);
        if (!isNaN(pid)) selectParentIssue(pid, null, false, false);
      });
    });
  }

  function syncResetBtn() {
    const btn = document.getElementById('twResetBtn');
    if (!btn) return;
    const active = st.category !== 'all' || st.vol >= 0 || st.q.trim().length > 0;
    btn.classList.toggle('hidden', !active);
  }

  /* -------------------- Parent Header + Sub-Issue Grid + Detail View -------------------- */

  function parentBannerHtml(parent, activeSubId) {
    const targetRef = activeSubId || String(parent.id);
    const volLabels = parent.covered
      ? Array.from(new Set(parent.subs.map(s => s.volLabel).filter(Boolean))).join(' • ')
      : '';

    const subGridHtml = parent.covered ? `
      <div class="pt-2 space-y-2">
        <div class="flex items-center justify-between gap-2 text-xs">
          <span class="font-bold text-[var(--primary)]">التنقل المباشر بين المسائل الجزئية (${parent.subs.length})</span>
          <span class="text-[11px] text-[var(--muted-foreground)]">${parent.totalTexts} نصاً موثقاً</span>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          ${parent.subs.map(s => {
            const isCur = s.id === activeSubId;
            return `
              <button
                type="button"
                data-tw-sub-pill="${esc(s.id)}"
                class="h-full w-full text-right px-3 py-2.5 rounded-xl border text-xs transition flex items-start gap-2 cursor-pointer ${
                  isCur
                    ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] font-bold shadow-sm'
                    : 'bg-[var(--content)] border-[var(--border)] hover:border-[var(--primary)] text-[var(--foreground)]'
                }"
              >
                <span class="px-1.5 py-0.5 rounded text-[11px] font-bold font-mono shrink-0 mt-0.5 ${isCur ? 'bg-white/20' : 'bg-[var(--secondary)] text-[var(--secondary-foreground)]'}">${esc(s.id)}</span>
                <span class="leading-snug flex-1 min-w-0">${esc(cleanTitle(s.t))}</span>
              </button>
            `;
          }).join('')}
        </div>
      </div>
    ` : '';

    return `
      <div class="border-b border-[var(--card-border)] pb-4 space-y-2.5">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5">
          <div class="space-y-1 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-bold">المسألة ${parent.id}</span>
              ${parent.categoryLabel ? `<span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-semibold">${esc(parent.categoryLabel)}</span>` : ''}
              ${volLabels ? `<span class="text-[11px] text-[var(--muted-foreground)]">${esc(volLabels)}</span>` : ''}
            </div>
            <h3 class="text-base sm:text-lg font-extrabold leading-snug text-[var(--foreground)] m-0">${esc(parent.title)}</h3>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap shrink-0 self-end sm:self-start text-xs">
            <a href="#sharh/${esc(targetRef)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${esc(targetRef)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition whitespace-nowrap">الشرح الموحّد ←</a>
            <a href="#shuruh/${esc(targetRef)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('shuruh/${esc(targetRef)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition whitespace-nowrap">الشروح التسعة ←</a>
          </div>
        </div>
        ${subGridHtml}
      </div>
    `;
  }

  function uncoveredParentHtml(parent, filtered) {
    const idx = getMasterIndex();
    const { prev, next } = prevNextParentFor(parent.id, filtered);
    return `
      <div class="space-y-4">
        ${parentBannerHtml(parent, null)}

        ${parent.matn ? `
          <blockquote class="rounded-xl tint-primary border p-3.5 sm:p-4 space-y-1.5 m-0">
            <div class="text-xs font-bold text-[var(--primary)]">موضع المسألة في «مختصر التحرير» لابن النجار الفتوحي (ت 972 هـ)</div>
            <div class="matn-text text-sm sm:text-base leading-relaxed font-semibold text-[var(--foreground)]">${esc(parent.matn)}</div>
          </blockquote>
        ` : ''}

        <div class="rounded-xl border border-amber-500/35 bg-amber-500/10 p-4 sm:p-5 space-y-3">
          <div class="text-sm font-bold text-[var(--foreground)]">هذه المسألة (${parent.id}: ${esc(parent.categoryLabel)}) غير مدرجة بعدُ في النسخة التجريبية لتطور المسائل</div>
          <p class="text-xs sm:text-sm prose-ar text-[var(--muted-foreground)] m-0 leading-relaxed">
            تغطّي المصفوفة الاستقرائية التاريخية حالياً المسائل من <strong class="text-[var(--foreground)]">المسألة رقم ${idx.firstCoveredParentId}</strong> حتى <strong class="text-[var(--foreground)]">المسألة رقم ${idx.lastCoveredParentId}</strong> بواقع <strong class="text-[var(--foreground)]">${idx.coveredParentCount} مسألة أم (${idx.totalSubIssues} جزئية)</strong>؛ بينما سائر المسائل (ومنها المقدمات والمباحث اللغوية) متوفرة كاملةً في الشرح الموحّد وشروح مختصر التحرير التسعة وجارٍ استكمال إدراجها في هذا الحقل.
          </p>
          <div class="flex items-center gap-2 flex-wrap pt-1 text-xs">
            <button type="button" data-tw-jump-first="${idx.firstCoveredParentId}" class="px-3 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-bold hover:opacity-90 transition cursor-pointer">الانتقال لأول مسألة مشمولة بالتطور (${esc(idx.firstCoveredSubId)}) ←</button>
            <a href="#sharh/${parent.id}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${parent.id}');return false;}" class="px-3 py-2 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition">فتح المسألة (${parent.id}) في الشرح الموحّد</a>
            <a href="#shuruh/${parent.id}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('shuruh/${parent.id}');return false;}" class="px-3 py-2 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition">فتح المسألة (${parent.id}) في الشروح التسعة</a>
          </div>
        </div>

        <nav aria-label="التنقل بين المسائل الأم" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-3 border-t border-[var(--card-border)]">
          ${prev ? `
            <button type="button" data-tw-parent-nav="${prev.id}" class="w-full text-right px-4 py-3 rounded-xl bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] transition flex items-center gap-2.5 cursor-pointer">
              <span class="text-base text-[var(--primary)] font-bold shrink-0" aria-hidden="true">→</span>
              <span class="min-w-0 flex-1">
                <span class="block text-[11px] font-semibold text-[var(--muted-foreground)]">المسألة السابقة (${prev.id})</span>
                <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate">${esc(prev.shortTitle)}</span>
              </span>
            </button>
          ` : '<div class="hidden sm:block"></div>'}
          ${next ? `
            <button type="button" data-tw-parent-nav="${next.id}" class="w-full text-left px-4 py-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-95 shadow-sm transition flex items-center justify-end gap-2.5 cursor-pointer">
              <span class="min-w-0 flex-1 text-left">
                <span class="block text-[11px] font-semibold opacity-85">المسألة التالية (${next.id})</span>
                <span class="block text-xs sm:text-sm font-bold truncate">${esc(next.shortTitle)}</span>
              </span>
              <span class="text-base font-bold shrink-0" aria-hidden="true">←</span>
            </button>
          ` : '<div class="hidden sm:block"></div>'}
        </nav>
      </div>
    `;
  }

  function detailHtml(parent, x, filtered) {
    const sorted = x.entries.slice().sort((a, b) => a.order - b.order);
    const textsAllOpen = shouldTextStartOpen();
    const axesAllOpen = getAccMode(AXES_MODE_KEY, 'default') === 'all';
    const { prev, next } = prevNextSubFor(x.sub_id, filtered);

    const sourceCards = sorted.map((e, k) => `
      <details class="sharh-pillar-accordion tw-text-accordion" ${textsAllOpen ? 'open' : ''}>
        <summary>
          <span class="flex items-start gap-2.5 min-w-0 flex-1">
            <span class="inline-flex items-center justify-center w-6 h-6 sm:w-7 sm:h-7 rounded-lg tint-primary border text-[var(--primary)] text-xs font-extrabold shrink-0 mt-0.5">${k + 1}</span>
            <span class="min-w-0 flex-1 space-y-0.5 text-right">
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] leading-snug">${esc(e.book)}</span>
              <span class="flex items-center gap-1.5 flex-wrap">
                <span class="text-xs font-semibold text-[var(--primary)] leading-snug">${esc(e.author)}</span>
                ${e.citation ? `<span class="inline-flex items-center px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--card-border)] text-[11px] font-semibold text-[var(--muted-foreground)]">${esc(e.citation)}</span>` : ''}
              </span>
            </span>
          </span>
          <span class="pillar-chevron" aria-hidden="true">▾</span>
        </summary>
        <div class="pillar-accordion-body space-y-2">
          <div class="flex items-center justify-between gap-2 pb-1.5 border-b border-[var(--card-border)] text-xs">
            <span class="text-[var(--muted-foreground)] font-semibold">${esc(e.book)}${e.citation ? ` — ${esc(e.citation)}` : ''}</span>
            <button
              type="button"
              data-tw-copy-entry="${k}"
              class="card-action-icon !w-7 !h-7 text-xs"
              title="نسخ هذا النص مع العزو"
              aria-label="نسخ هذا النص"
            >📋</button>
          </div>
          <div class="text-sm prose-ar leading-loose text-[var(--foreground)]" style="white-space:pre-wrap">${fmtQuranHtml(e.verbatim_text)}</div>
        </div>
      </details>
    `).join('');

    const a = x.analysis || {};
    const axisDefs = [
      { idx: 0, num: 1, title: 'تطور الصياغة والتحرير', body: a.tahrir_evolution, badgeBg: 'bg-[var(--primary)]' },
      { idx: 1, num: 2, title: 'تطور الأقوال والروايات والتقاسيم', body: a.aqwal_evolution, badgeBg: 'bg-[var(--success)]' },
      { idx: 2, num: 3, title: 'الأثر والتأثير والمؤثرات', body: a.influences, badgeBg: 'bg-[var(--chart-1)]' },
      { idx: 3, num: 4, title: 'خلاصة استقرار المذهب', body: a.madhhab_stability, badgeBg: 'bg-[var(--warning)]' }
    ];
    const axHtml = axisDefs.map(p => `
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
    `).join('');

    const textsSectionHtml = `
      <section class="tw-acc-group space-y-2.5" data-acc-key="${TEXTS_MODE_KEY}">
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
        <div class="space-y-2">${sourceCards}</div>
      </section>
    `;

    const analysisSectionHtml = `
      <section class="tw-acc-group space-y-2.5" data-acc-key="${AXES_MODE_KEY}">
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
        <div class="space-y-2.5">${axHtml}</div>
      </section>
    `;

    const subTabContentHtml = st.subTab === 'analysis'
      ? analysisSectionHtml
      : (st.subTab === 'all'
        ? `<div class="space-y-5">${textsSectionHtml}${analysisSectionHtml}</div>`
        : textsSectionHtml);

    const subPrintedVol = getPrintedVolForSub(x.sub_id, x.parent_id);

    return `<div class="space-y-4">
      <!-- Parent Issue Header + Direct Sub-Issue CSS Grid -->
      ${parentBannerHtml(parent, x.sub_id)}

      <!-- Selected Sub-Issue Header & Actions -->
      <div class="space-y-1.5">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2">
          <div class="space-y-1 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold font-mono">الجزئية ${esc(x.sub_id)}</span>
              <span class="text-[var(--muted-foreground)]"><strong class="text-[var(--foreground)]">${sorted.length}</strong> نصاً حرفياً موثقاً</span>
            </div>
            <h4 class="text-sm sm:text-base font-bold leading-snug text-[var(--foreground)] m-0">${esc(x.title)}</h4>
          </div>
          <div class="card-actions-group flex-wrap shrink-0 self-end sm:self-start">
            ${subPrintedVol !== null ? `<button type="button" id="twSubVolLibBtn" class="tw-lib-sub-btn" data-vol="${subPrintedVol}" title="فتح المكتبة المطبوعة مع تسليط الضوء على مجلد هذه المسألة">${SVG_VOL_ICON}<span>تحميل مجلد المسألة</span></button>` : ''}
            <button type="button" onclick="window.copyDeepLink && window.copyDeepLink('tatawwur/${esc(x.sub_id)}', 'تطور المسألة ${esc(x.sub_id)}')" class="card-action-icon" title="نسخ رابط الموضع" aria-label="نسخ رابط الموضع">🔗</button>
            <button type="button" id="twCopyBtn" class="card-action-icon" title="نسخ نص المسألة كاملاً" aria-label="نسخ نص المسألة">📋</button>
            <button type="button" id="twSuggestBtn" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذه المسألة" aria-label="إرسال ملاحظة">💬</button>
          </div>
        </div>
        <div class="text-xs leading-relaxed text-[var(--muted-foreground)]"><strong class="text-[var(--foreground)]">موضعها:</strong> ${esc(x.mukhtasar_location)}</div>
      </div>

      <!-- Matn Box -->
      <blockquote class="rounded-xl tint-primary border p-3.5 sm:p-4 space-y-1.5 m-0">
        <div class="text-xs font-bold text-[var(--primary)]">نص عبارة ابن النجار الفتوحي (ت 972 هـ) في «مختصر التحرير»</div>
        <div class="matn-text text-sm sm:text-lg leading-relaxed font-semibold text-[var(--foreground)]">${fmtQuranHtml(x.futuhi_matn)}</div>
      </blockquote>

      <!-- Mahall al-Niza -->
      <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/45 p-3.5 text-sm prose-ar leading-relaxed">
        <strong class="text-[var(--primary)]">تحرير محل النزاع:</strong> ${fmtQuranHtml(x.mahall_niza)}
      </div>

      <!-- Unified Single-Row Scrollable Tabs for the Selected Sub-Issue -->
      <div class="space-y-3.5">
        <div class="haqiba-unified-tablist" role="tablist" aria-label="تبويبات عرض مسألة التطور">
          <button type="button" role="tab" data-tw-subtab="texts" aria-selected="${st.subTab === 'texts' ? 'true' : 'false'}" class="haqiba-unified-tab">النصوص الحرفية (${sorted.length})</button>
          <button type="button" role="tab" data-tw-subtab="analysis" aria-selected="${st.subTab === 'analysis' ? 'true' : 'false'}" class="haqiba-unified-tab">دراسة التطور (٤ محاور)</button>
          <button type="button" role="tab" data-tw-subtab="all" aria-selected="${st.subTab === 'all' ? 'true' : 'false'}" class="haqiba-unified-tab">عرض الكل</button>
        </div>

        <div id="twSubTabPanel" role="tabpanel">
          ${subTabContentHtml}
        </div>
      </div>

      <!-- Bottom Sequential Navigation across Sub-Issues -->
      <nav aria-label="التنقل بين جزئيات التطور" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-4 mt-2 border-t border-[var(--card-border)]">
        ${prev ? `
          <button
            type="button"
            data-tw-sub-nav="${esc(prev.id)}"
            class="w-full text-right px-4 py-3 rounded-xl bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] transition flex items-center gap-2.5 cursor-pointer"
          >
            <span class="text-base text-[var(--primary)] font-bold shrink-0" aria-hidden="true">→</span>
            <span class="min-w-0 flex-1">
              <span class="block text-[11px] font-semibold text-[var(--muted-foreground)]">الجزئية السابقة (${esc(prev.id)})</span>
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate">${esc(cleanTitle(prev.t))}</span>
            </span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}

        ${next ? `
          <button
            type="button"
            data-tw-sub-nav="${esc(next.id)}"
            class="w-full text-left px-4 py-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-95 shadow-sm transition flex items-center justify-end gap-2.5 cursor-pointer"
          >
            <span class="min-w-0 flex-1 text-left">
              <span class="block text-[11px] font-semibold opacity-85">الجزئية التالية (${esc(next.id)})</span>
              <span class="block text-xs sm:text-sm font-bold truncate">${esc(cleanTitle(next.t))}</span>
            </span>
            <span class="text-base font-bold shrink-0" aria-hidden="true">←</span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}
      </nav>
    </div>`;
  }

  /* -------------------- Binding & Navigation Logic -------------------- */

  function bindDetailEvents(d, parent, x, filtered) {
    d.querySelectorAll('[data-tw-sub-pill]').forEach(btn => {
      btn.addEventListener('click', () => {
        const sid = btn.getAttribute('data-tw-sub-pill');
        if (sid) selectParentIssue(parent.id, sid, false, false);
      });
    });

    d.querySelectorAll('[data-tw-parent-nav]').forEach(btn => {
      btn.addEventListener('click', () => {
        const pid = parseInt(btn.getAttribute('data-tw-parent-nav'), 10);
        if (!isNaN(pid)) selectParentIssue(pid, null, false, true);
      });
    });

    d.querySelectorAll('[data-tw-jump-first]').forEach(btn => {
      btn.addEventListener('click', () => {
        const pid = parseInt(btn.getAttribute('data-tw-jump-first'), 10) || getMasterIndex().firstCoveredParentId || 1;
        st.category = 'all';
        st.vol = -1;
        st.q = '';
        syncFilterInputs();
        selectParentIssue(pid, null, false, true);
      });
    });

    if (!x) return;

    const sorted = x.entries.slice().sort((a, b) => a.order - b.order);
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
        d.innerHTML = detailHtml(parent, x, filtered);
        bindDetailEvents(d, parent, x, filtered);
        const activeTab = d.querySelector('[data-tw-subtab][aria-selected="true"]');
        if (activeTab && typeof activeTab.scrollIntoView === 'function') {
          try { activeTab.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (e) {}
        }
      });
    });

    d.querySelectorAll('[data-tw-copy-entry]').forEach(btn => {
      btn.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const k = Number(btn.getAttribute('data-tw-copy-entry'));
        const e = sorted[k];
        if (!e) return;
        const txt = `${e.book} — ${e.author} (${e.citation}):\n${e.verbatim_text}`;
        copyPlainText(txt, btn, `تم نسخ نص «${e.book}» مع العزو`);
      });
    });

    d.querySelectorAll('.tw-acc-group').forEach(group => {
      const storageKey = group.getAttribute('data-acc-key');
      const toggleBtn = group.querySelector('.tw-acc-toggle-all');
      if (toggleBtn) {
        toggleBtn.addEventListener('click', () => {
          const items = Array.from(group.querySelectorAll('details.sharh-pillar-accordion'));
          if (!items.length) return;
          const allOpen = items.every(el => el.open);
          const nextOpen = !allOpen;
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

    d.querySelectorAll('[data-tw-sub-nav]').forEach(btn => {
      btn.addEventListener('click', () => {
        const sid = btn.getAttribute('data-tw-sub-nav');
        const sub = getMasterIndex().subById.get(sid);
        if (sub) selectParentIssue(sub.p, sub.id, false, true);
      });
    });
  }

  function selectParentIssue(parentId, subId, noHash, doScroll) {
    const idx = getMasterIndex();
    const parent = idx.parentById.get(Number(parentId));
    if (!parent) return;

    st.indexVolView = false;
    st.parentId = parent.id;
    let targetSub = null;
    if (parent.covered) {
      if (subId && parent.subs.some(s => s.id === String(subId))) {
        targetSub = parent.subs.find(s => s.id === String(subId));
      } else {
        targetSub = parent.subs[0];
      }
      st.sel = targetSub.id;
    } else {
      st.sel = '';
    }

    const activePrintedVol = getPrintedVolForSub(st.sel, st.parentId);
    if (activePrintedVol !== null) {
      st.showcaseVol = activePrintedVol;
    }

    const filtered = getFilteredParents();
    renderCategoryPills();
    renderSidebarTree(filtered);
    renderQuickParentBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(st.showcaseVol);

    if (typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }

    const d = document.getElementById('twDetail');
    if (!d) return;

    if (!parent.covered || !targetSub) {
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
      d.innerHTML = uncoveredParentHtml(parent, filtered);
      bindDetailEvents(d, parent, null, filtered);
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + parent.id);
      if (doScroll) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
      return;
    }

    const expectedSubId = targetSub.id;
    d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0 min-h-[12rem] text-sm text-[var(--muted-foreground)]';
    d.textContent = 'جارٍ تحميل بيانات المسألة…';

    ensureVol(targetSub.vol).then(() => {
      if (st.sel !== expectedSubId || st.indexVolView) return;
      const x = (cache[targetSub.vol] || []).find(i => i.sub_id === expectedSubId);
      if (!x) {
        d.textContent = 'لم يُعثر على بيانات هذه الجزئية.';
        return;
      }
      const curFiltered = getFilteredParents();
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
      d.innerHTML = detailHtml(parent, x, curFiltered);
      bindDetailEvents(d, parent, x, curFiltered);
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + expectedSubId);
      if (doScroll) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }).catch(() => {
      d.textContent = 'تعذّر تحميل بيانات هذا المجلد.';
    });
  }

  function syncFilterInputs() {
    const qEl = document.getElementById('twQ');
    const vEl = document.getElementById('twVol');
    if (qEl && qEl.value !== st.q) qEl.value = st.q;
    if (vEl && Number(vEl.value) !== st.vol) vEl.value = String(st.vol);
  }

  function onFiltersUpdated(autoSelectFirstIfOutOfView) {
    const filtered = getFilteredParents();
    renderCategoryPills();
    renderSidebarTree(filtered);
    renderQuickParentBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(st.showcaseVol);

    if (autoSelectFirstIfOutOfView && filtered.length && !filtered.some(p => p.id === st.parentId)) {
      const firstCovered = filtered.find(p => p.covered) || filtered[0];
      selectParentIssue(firstCovered.id, null, false, false);
    }
  }

  function jumpToTatawwurIssue(rawInput) {
    const inp = document.getElementById('twJumpInput');
    const val = toAscii(String(rawInput !== undefined ? rawInput : (inp ? inp.value : '')).trim());
    if (!val) {
      if (typeof window.showToast === 'function') window.showToast('يرجى إدخال رقم مسألة (1–150) أو جزئية مثل 29.1');
      if (inp) inp.focus();
      return;
    }
    const idx = getMasterIndex();
    // Exact sub-issue ID (e.g. 29.2)
    if (idx.subById.has(val)) {
      const sub = idx.subById.get(val);
      st.category = 'all';
      st.vol = -1;
      st.q = '';
      st.indexVolView = false;
      syncFilterInputs();
      selectParentIssue(sub.p, sub.id, false, true);
      if (typeof window.showToast === 'function') window.showToast(`تم الانتقال إلى الجزئية (${sub.id})`);
      return;
    }
    // Parent issue ID (1..150)
    if (/^\d+$/.test(val)) {
      const pid = parseInt(val, 10);
      if (idx.parentById.has(pid)) {
        st.category = 'all';
        st.vol = -1;
        st.q = '';
        st.indexVolView = false;
        syncFilterInputs();
        selectParentIssue(pid, null, false, true);
        if (typeof window.showToast === 'function') window.showToast(`تم الانتقال إلى المسألة (${pid})`);
        return;
      }
    }
    if (typeof window.showToast === 'function') window.showToast(`لم يُعثر على مسألة برقم «${val}» ضمن مسائل الموسوعة (1–150)`);
    if (inp) inp.focus();
  }

  /* -------------------- Printed Library & Interactive 12-Spine 3D Showcase -------------------- */

  function getPrintedLibrary() {
    if (Array.isArray(window.TATAWWUR_PRINTED_LIBRARY) && window.TATAWWUR_PRINTED_LIBRARY.length) {
      return window.TATAWWUR_PRINTED_LIBRARY;
    }
    const M = Array.isArray(window.TATAWWUR_MANIFEST) ? window.TATAWWUR_MANIFEST : [];
    const list = M.filter(v => v.pdf || v.docx).map(v => {
      const items = Array.isArray(v.items) ? v.items : [];
      const firstId = items.length ? String(items[0].id) : '';
      const lastId = items.length ? String(items[items.length - 1].id) : '';
      const entriesSum = items.reduce((s, it) => s + Number(it.n || 0), 0);
      const parts = String(v.label || '').split(':');
      return {
        vol: v.vol,
        badge: parts[0] ? parts[0].trim() : `المجلد ${v.vol}`,
        title: v.label || '',
        subject: parts[1] ? parts[1].trim() : (v.label || ''),
        issueRange: firstId && lastId ? `${firstId}–${lastId}` : '',
        subCount: items.length,
        entriesCount: entriesSum,
        pages: Number(v.pages || 0),
        pdf: v.pdf || '',
        pdfSizeMB: Number(v.pdfSizeMB || 0),
        docx: v.docx || '',
        docxSizeMB: Number(v.docxSizeMB || 0),
        coverWebp: `assets/covers/tatawwur/vol_${v.vol}.webp`,
        coverPng: `assets/covers/tatawwur/vol_${v.vol}.png`,
        firstSubId: firstId,
        isIndexVolume: false
      };
    });
    if (window.TATAWWUR_INDEX_VOL && (window.TATAWWUR_INDEX_VOL.pdf || window.TATAWWUR_INDEX_VOL.docx)) {
      const iv = window.TATAWWUR_INDEX_VOL;
      list.push({
        vol: 12,
        badge: 'المجلد الثاني عشر',
        title: iv.label || 'المجلد الثاني عشر: الكشافات العلمية الجامعة',
        subject: 'الكشافات العلمية الجامعة',
        issueRange: iv.subtitle || '٦ كشافات + الثبت العام',
        subCount: 0,
        entriesCount: 0,
        pages: Number(iv.pages || 180),
        pdf: iv.pdf || '',
        pdfSizeMB: Number(iv.pdfSizeMB || 0),
        docx: iv.docx || '',
        docxSizeMB: Number(iv.docxSizeMB || 0),
        coverWebp: 'assets/covers/tatawwur/vol_12.webp',
        coverPng: 'assets/covers/tatawwur/vol_12.png',
        firstSubId: '',
        isIndexVolume: true
      });
    }
    return list;
  }

  function getPrintedVolForSub(subId, parentId) {
    const lib = getPrintedLibrary();
    let pid = Number(parentId);
    if (!pid && subId) {
      pid = parseInt(String(subId).split('.')[0], 10);
    }
    if (pid && lib.length) {
      const hit = lib.find(v => !v.isIndexVolume && typeof v.parentStart === 'number' && typeof v.parentEnd === 'number' && pid >= v.parentStart && pid <= v.parentEnd);
      if (hit) return Number(hit.vol);
    }
    if (subId) {
      const sub = getMasterIndex().subById.get(String(subId));
      if (sub && typeof sub.vol === 'number') return sub.vol;
    }
    return null;
  }

  function getCurrentActiveVol() {
    if (st.indexVolView) return 12;
    if (st.vol >= 1) return st.vol;
    if (st.sel) {
      const pv = getPrintedVolForSub(st.sel, st.parentId);
      if (pv !== null) return pv;
    }
    if (st.parentId) {
      const pv = getPrintedVolForSub('', st.parentId);
      if (pv !== null) return pv;
    }
    return st.showcaseVol || 1;
  }

  function getSpineScopeLabel(v) {
    if (!v) return '';
    return SPINE_SHORT_SCOPES[Number(v.vol)] || v.subject || v.badge || '';
  }

  function getVolRangeBadge(v) {
    if (!v) return '';
    if (v.isIndexVolume) return `${v.badge} • ${v.issueRange || '٦ كشافات + الثبت العام'}`;
    if (typeof v.parentStart === 'number' && typeof v.parentEnd === 'number') {
      return `${v.badge} • المسائل (${toArDigits(v.parentStart)}–${toArDigits(v.parentEnd)})`;
    }
    return `${v.badge}${v.issueRange ? ' • ' + toArDigits(v.issueRange) : ''}`;
  }

  function getVolFeaturedStatsHtml(v) {
    if (!v) return '';
    if (v.isIndexVolume) {
      return `<span><strong>${fmtArInt(v.pages)}</strong> صفحة</span><span>•</span><span><strong>٦</strong> كشافات + الثبت العام</span><span>•</span><span>PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></span><span>•</span><span>Word <strong>${fmtArDec(v.docxSizeMB)} م.ب</strong></span>`;
    }
    return `<span><strong>${fmtArInt(v.pages)}</strong> صفحة</span><span>•</span><span><strong>${fmtArInt(v.subCount)}</strong> جزئية</span><span>•</span><span><strong>${fmtArInt(v.entriesCount)}</strong> نصاً موثقاً</span><span>•</span><span>PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong></span><span>•</span><span>Word <strong>${fmtArDec(v.docxSizeMB)} م.ب</strong></span>`;
  }

  function downloadAllTatawwurVolumes(format) {
    const lib = getPrintedLibrary();
    const isWord = format === 'docx';
    const files = lib.filter(v => isWord ? v.docx : v.pdf);
    files.forEach((v, idx) => {
      const path = isWord ? v.docx : v.pdf;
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
      const label = isWord ? 'Word (DOCX)' : 'PDF';
      window.showToast(`جارٍ تحميل المجموعة الكاملة لتطور المسائل الأصولية (${fmtVolCountAr(files.length)} — ${label})...`);
    }
  }

  function buildDownloadAllBarHtml(lib, scopePrefix) {
    const totalPages = lib.reduce((s, v) => s + Number(v.pages || 0), 0);
    const totalPdfMB = lib.reduce((s, v) => s + Number(v.pdfSizeMB || 0), 0);
    const totalDocxMB = lib.reduce((s, v) => s + Number(v.docxSizeMB || 0), 0);
    return `
      <div class="tw-lib-all-bar">
        <div class="flex items-center gap-3 min-w-0">
          <img src="./assets/logo-emblem.webp${V}" alt="" width="38" height="38" class="rounded-lg shrink-0 border border-[#C59B27]/60" />
          <div class="min-w-0">
            <div class="text-sm font-extrabold text-[var(--foreground)]">المجموعة الكاملة — تطور المسائل الأصولية عند الحنابلة (${fmtVolCountAr(lib.length)} — PDF / Word)</div>
            <div class="text-xs text-[var(--muted-foreground)]">طبعة تراثية محققة بأغلفة مذهّبة وكشافات جامعة • الإجمالي: <strong>${fmtArInt(totalPages)} صفحة</strong> (PDF ${fmtArDec(totalPdfMB)} م.ب • Word ${fmtArDec(totalDocxMB)} م.ب)</div>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <button type="button" data-tw-dl-all="pdf" id="${scopePrefix}DownloadAllPdfBtn" class="tw-dl-all-btn">
            ${SVG_DL_ICON}
            <span>تحميل الكل PDF (${fmtVolCountAr(lib.length)})</span>
          </button>
          <button type="button" data-tw-dl-all="docx" id="${scopePrefix}DownloadAllDocxBtn" class="tw-dl-all-btn tw-dl-all-btn--word">
            ${SVG_DL_ICON}
            <span>تحميل الكل Word</span>
          </button>
        </div>
      </div>
    `;
  }

  function buildVolumeCardsHtml(lib, activeVolNum, mode) {
    const contentVolCount = lib.filter(v => !v.isIndexVolume).length || 11;
    const isModal = mode === 'modal';
    return lib.map(v => {
      const isActive = activeVolNum !== null && activeVolNum !== undefined && Number(v.vol) === Number(activeVolNum);
      const pdfHref = v.pdf ? './' + encodeURI(v.pdf) : '';
      const docxHref = v.docx ? './' + encodeURI(v.docx) : '';
      const webpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
      const pngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';
      const metaRows = v.isIndexVolume
        ? `
          <div>المحتوى: <strong>${esc(v.issueRange || '٦ كشافات + الثبت العام')}</strong></div>
          <div>الصفحات: <strong>${fmtArInt(v.pages)} صفحة</strong></div>
          <div>الحجم: PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong> • Word <strong>${fmtArDec(v.docxSizeMB)} م.ب</strong></div>
        `
        : `
          <div>النطاق: <strong>${esc(toArDigits(v.issueRange))}</strong> (${fmtArInt(v.subCount)} جزئية • ${fmtArInt(v.entriesCount)} نصاً)</div>
          <div>الصفحات: <strong>${fmtArInt(v.pages)} صفحة</strong></div>
          <div>الحجم: PDF <strong>${fmtArDec(v.pdfSizeMB)} م.ب</strong> • Word <strong>${fmtArDec(v.docxSizeMB)} م.ب</strong></div>
        `;

      const browseBtnHtml = !v.isIndexVolume && v.firstSubId
        ? `<button type="button" class="tw-lib-browse-btn" data-tw-browse-vol="${v.vol}" data-tw-lib-browse="${esc(v.firstSubId)}">تصفّح مسائل المجلد تفاعلياً ←</button>`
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
            <div class="tw-lib-btn-row">
              ${pdfHref ? `
                <div class="tw-lib-pdf-group">
                  <a class="tw-lib-btn-pdf" href="${pdfHref}" target="_blank" rel="noopener" title="معاينة ملف PDF في تبويب جديد">${SVG_PDF_ICON}<span>PDF</span></a>
                  <a class="tw-lib-btn-pdf-dl" href="${pdfHref}" download title="تحميل ملف PDF مباشرةً" aria-label="تحميل PDF ${esc(v.badge)}">${SVG_DL_ICON}</a>
                </div>
              ` : ''}
              ${docxHref ? `
                <a class="tw-lib-btn-word" href="${docxHref}" download title="تحميل ملف Word (DOCX)">${SVG_DL_ICON}<span>Word</span></a>
              ` : ''}
            </div>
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
    const activeDocxHref = v.docx ? './' + encodeURI(v.docx) : '#';
    const activeWebpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
    const activePngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';
    const numAr = toArDigits(v.vol);

    const spinesHtml = lib.map(item => {
      const isSel = Number(item.vol) === Number(v.vol);
      const itemNumAr = toArDigits(item.vol);
      return `
        <button type="button" class="sharh-spine${isSel ? ' is-selected' : ''}" ${spineAttr}="${item.vol}" aria-pressed="${isSel ? 'true' : 'false'}" title="${esc(item.badge)}: ${esc(item.subject)}">
          <span class="sharh-spine-top">تطور<br>المسائل</span>
          <span class="sharh-spine-shamsa" aria-label="${esc(item.badge)}">${itemNumAr}</span>
          <span class="sharh-spine-scope">${esc(getSpineScopeLabel(item))}</span>
          <span class="sharh-spine-author">الحريتي</span>
        </button>`;
    }).join('');

    const browseLabel = v.isIndexVolume ? 'عرض الكشافات تفاعلياً ←' : 'تصفّح مسائل المجلد تفاعلياً ←';

    const captionRightHtml = mode === 'inline'
      ? `
        <span>رفُّ المجلدات الاثني عشر <span class="whitespace-nowrap">(١–١٢)</span> — اضغط على أي كعب للتصفح التفاعلي</span>
        <div class="tw-showcase-caption-actions">
          <button type="button" id="twInlineAllVolsPill" class="tw-showcase-pill-btn${st.vol < 0 && !st.indexVolView ? ' is-active' : ''}" aria-pressed="${st.vol < 0 && !st.indexVolView ? 'true' : 'false'}">كل المجلدات (١–١٥٠)</button>
          <button type="button" id="twInlineToggleCardsBtn" class="tw-showcase-pill-btn${st.inlineCardsOpen ? ' is-active' : ''}" aria-expanded="${st.inlineCardsOpen ? 'true' : 'false'}">بطاقات الأغلفة الـ ١٢ (PDF / Word) ${st.inlineCardsOpen ? '▴' : '▾'}</button>
        </div>`
      : `
        <span>رفُّ المجلدات الاثني عشر <span class="whitespace-nowrap">(١–١٢)</span></span>
        <span>اضغط على أي كعب لمعاينة غلافه ومسائله</span>`;

    const featuredHeading = `تطور المسائل الأصولية — ${v.badge}`;

    return `
      <section class="sharh-showcase-stage tw-showcase-stage" id="${prefix}ShowcaseStage" aria-label="العرض ثلاثي الأبعاد لأغلفة وكعوب المجلدات الاثني عشر لتطور المسائل الأصولية">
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
              <h3 id="${prefix}FeaturedTitle" class="sharh-featured-title">${esc(featuredHeading)}</h3>
              <p id="${prefix}FeaturedScope" class="sharh-featured-scope">${esc(v.subject)}</p>
              <div id="${prefix}FeaturedStats" class="sharh-featured-stats">${getVolFeaturedStatsHtml(v)}</div>
              <div class="sharh-featured-actions">
                <button type="button" id="${prefix}FeaturedBrowseBtn" class="sharh-feat-btn-primary" data-tw-featured-browse="${v.vol}" data-tw-browse-mode="${mode}">${SVG_VOL_ICON}<span>${browseLabel}</span></button>
                <a id="${prefix}FeaturedPreviewBtn" class="sharh-feat-btn-secondary" href="${activePdfHref}" target="_blank" rel="noopener">${SVG_PDF_ICON}<span>معاينة PDF</span></a>
                <a id="${prefix}FeaturedDlPdfBtn" class="sharh-feat-btn-secondary" href="${activePdfHref}" download="${esc(v.pdf ? v.pdf.split('/').pop() : '')}">${SVG_DL_ICON}<span>تحميل PDF</span></a>
                <a id="${prefix}FeaturedDlWordBtn" class="sharh-feat-btn-secondary" href="${activeDocxHref}" download="${esc(v.docx ? v.docx.split('/').pop() : '')}">${SVG_DL_ICON}<span>Word</span></a>
              </div>
            </div>
          </div>

          <div class="sharh-spines-col">
            <div class="sharh-spines-caption">
              ${captionRightHtml}
            </div>
            <div class="sharh-spines-shelf-wrap">
              <div class="sharh-spines-row" role="group" aria-label="كعوب المجلدات الاثني عشر">${spinesHtml}</div>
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
    const docxHref = v.docx ? './' + encodeURI(v.docx) : '#';
    const webpHref = v.coverWebp ? './' + encodeURI(v.coverWebp) + V : '';
    const pngHref = v.coverPng ? './' + encodeURI(v.coverPng) + V : '';
    const numAr = toArDigits(v.vol);

    const bookLink = container.querySelector(`#${prefix}FeaturedBookLink`);
    if (bookLink) {
      bookLink.href = pdfHref;
      bookLink.title = `معاينة ${v.title} بصيغة PDF`;
    }
    const srcWebp = container.querySelector(`#${prefix}FeaturedCoverWebp`);
    if (srcWebp) srcWebp.setAttribute('srcset', webpHref);
    const imgCover = container.querySelector(`#${prefix}FeaturedCoverImg`);
    if (imgCover) {
      imgCover.src = pngHref;
      imgCover.alt = `غلاف ${v.title}`;
    }
    const spineNum = container.querySelector(`#${prefix}FeaturedSpineNum`);
    if (spineNum) spineNum.textContent = numAr;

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
    const dlWordBtn = container.querySelector(`#${prefix}FeaturedDlWordBtn`);
    if (dlWordBtn) {
      dlWordBtn.href = docxHref;
      if (v.docx) dlWordBtn.setAttribute('download', v.docx.split('/').pop());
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
      toggleBtn.textContent = `بطاقات الأغلفة الـ ١٢ (PDF / Word) ${st.inlineCardsOpen ? '▴' : '▾'}`;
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
    const vol12 = lib.find(v => v.isIndexVolume || Number(v.vol) === 12);
    if (!vol12) return;

    st.vol = 12;
    st.showcaseVol = 12;
    st.indexVolView = true;
    st.category = 'all';
    st.q = '';
    syncFilterInputs();

    const filtered = getFilteredParents();
    renderCategoryPills();
    renderSidebarTree(filtered);
    renderQuickParentBar(filtered);
    syncResetBtn();
    syncInlineShowcaseDom(12);

    const d = document.getElementById('twDetail');
    if (!d) return;
    const pdfHref = vol12.pdf ? './' + encodeURI(vol12.pdf) : '#';
    const docxHref = vol12.docx ? './' + encodeURI(vol12.docx) : '#';

    d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 min-w-0';
    d.innerHTML = `
      <div class="space-y-4">
        <div class="border-b border-[var(--card-border)] pb-4 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
          <div class="space-y-1.5 min-w-0 flex-1">
            <div class="flex items-center gap-2 flex-wrap text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">${esc(vol12.badge)}</span>
              <span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] font-semibold">${fmtArInt(vol12.pages)} صفحة</span>
              <span class="text-[var(--muted-foreground)]">مرجع كشافي شامل للمجلدات الـ ١١ (١٥٠ مسألة أم • ٥٧٦ جزئية)</span>
            </div>
            <h3 class="text-base sm:text-lg font-extrabold text-[var(--foreground)] m-0">${esc(vol12.title)}</h3>
            <p class="text-xs sm:text-sm text-[var(--muted-foreground)] m-0 leading-relaxed">يجمع هذا المجلد ستة كشافات علمية مفصّلة مع الثبت العام للمسائل والأصول والمصادر، لتمكين الباحث من الوصول المباشر إلى أي آية أو حديث أو علم أو كتاب أو قاعدة أصولية في مجلدات السلسلة الاثني عشر.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2 shrink-0">
            <a href="${pdfHref}" target="_blank" rel="noopener" class="tw-lib-btn-pdf px-3 py-2 rounded-lg text-xs">${SVG_PDF_ICON}<span>معاينة PDF (${fmtArDec(vol12.pdfSizeMB)} م.ب)</span></a>
            <a href="${docxHref}" download class="tw-lib-btn-word px-3 py-2 rounded-lg text-xs">${SVG_DL_ICON}<span>تحميل Word (${fmtArDec(vol12.docxSizeMB)} م.ب)</span></a>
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
          <span class="text-xs text-[var(--muted-foreground)]">اختر أي مسألة من الفهرس الجانبي أو انقر على أي كعب مجلد (١–١١) للعودة إلى التصفح التفاعلي للنصوص ودراسة التطور.</span>
          <button type="button" id="twIndexBackToAllBtn" class="px-3.5 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">العودة لتصفح جميع المسائل (١–١٥٠) ←</button>
        </div>
      </div>
    `;

    const backBtn = document.getElementById('twIndexBackToAllBtn');
    if (backBtn) {
      backBtn.addEventListener('click', () => {
        st.vol = -1;
        st.indexVolView = false;
        syncFilterInputs();
        selectParentIssue(st.parentId || getMasterIndex().firstCoveredParentId || 1, st.sel || null, false, false);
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
    st.category = 'all';
    st.q = '';
    st.indexVolView = false;
    syncFilterInputs();

    const filtered = getFilteredParents();
    const currentInVol = !opts.forceFirst && filtered.some(p => p.id === st.parentId);
    const targetParent = currentInVol
      ? filtered.find(p => p.id === st.parentId)
      : (filtered.find(p => p.covered) || filtered[0]);

    if (targetParent) {
      const targetSubId = (!currentInVol && v.firstSubId) ? v.firstSubId : (currentInVol ? st.sel : null);
      selectParentIssue(targetParent.id, targetSubId, false, Boolean(opts.scrollToDetail));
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
    // RTL visual order: ArrowLeft advances to next volume, ArrowRight moves to previous volume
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

    // Safari / non-closedby fallback: light-dismiss only when both pointerdown & pointerup occur outside dialog box
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      let downOutside = false;
      const isOutside = (ev) => {
        const r = dlg.getBoundingClientRect();
        return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
      };
      dlg.addEventListener('pointerdown', (ev) => {
        downOutside = ev.target === dlg && isOutside(ev);
      });
      dlg.addEventListener('pointerup', (ev) => {
        if (downOutside && ev.target === dlg && isOutside(ev)) {
          dlg.close('dismiss');
        }
        downOutside = false;
      });
    }

    dlg.addEventListener('close', () => {
      dlg.returnValue = '';
    });

    dlg.addEventListener('keydown', (ev) => {
      handleSpinesRowKeydown(ev, 'data-tw-modal-spine', (vNum) => selectModalShowcaseVolume(vNum));
    });

    dlg.addEventListener('click', (ev) => {
      if (ev.target.closest('#twPrintedLibClose')) {
        dlg.close('close');
        return;
      }
      const dlAllBtn = ev.target.closest('[data-tw-dl-all]');
      if (dlAllBtn) {
        downloadAllTatawwurVolumes(dlAllBtn.getAttribute('data-tw-dl-all'));
        return;
      }
      const spineBtn = ev.target.closest('[data-tw-modal-spine]');
      if (spineBtn) {
        selectModalShowcaseVolume(Number(spineBtn.getAttribute('data-tw-modal-spine')));
        return;
      }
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

    // Automatic burgundy-gold cover fallback if an image fails to load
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
    const totalParents = idx.parentList.length || 150;
    const totalSubs = idx.totalSubIssues || 576;
    const totalEntries = idx.totalEntries || 7611;
    const totalPages = lib.reduce((s, v) => s + Number(v.pages || 0), 0);

    const activeVol = lib.find(item => Number(item.vol) === Number(highlightVol)) || lib[0];
    st.modalShowcaseVol = activeVol ? Number(activeVol.vol) : 1;

    const showcaseHtml = buildShowcaseStageHtml(lib, activeVol, { mode: 'modal' });
    const downloadAllHtml = buildDownloadAllBarHtml(lib, 'twModal');
    const cardsHtml = buildVolumeCardsHtml(lib, st.modalShowcaseVol, 'modal');

    dlg.innerHTML = `
      <header class="tw-lib-header">
        <div class="min-w-0 flex-1">
          <h1 id="twPrintedLibTitle" class="tw-lib-title">تطور المسائل الأصولية عند الحنابلة — المكتبة المطبوعة (٢١ × ٢٩٫٧ سم — A4)</h1>
          <div class="tw-lib-stats">
            <span><strong>${fmtArInt(lib.length)}</strong> ${lib.length >= 11 ? 'مجلداً' : 'مجلدات'} (PDF / Word)</span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalParents)}</strong> مسألة أم</span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalSubs)}</strong> مسألة جزئية</span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalEntries)}</strong> نصاً موثقاً</span>
            <span aria-hidden="true">•</span>
            <span><strong>${fmtArInt(totalPages)}</strong> صفحة</span>
            <span aria-hidden="true">•</span>
            <span>إعداد: <strong>عبدالله أحمد الحريتي</strong></span>
          </div>
        </div>
        <button type="button" id="twPrintedLibClose" class="tw-lib-close" title="إغلاق النافذة (Esc)" aria-label="إغلاق نافذة المكتبة المطبوعة" autofocus>✕</button>
      </header>
      <div class="tw-lib-body">
        ${showcaseHtml}
        ${downloadAllHtml}
        <div id="twPdfVolumesGrid" class="tw-lib-grid">${cardsHtml}</div>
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
      if (!dlg.open) {
        dlg.showModal();
      }
      if (hasExplicit) {
        const activeCard = dlg.querySelector(`[data-lib-vol="${targetVol}"]`);
        if (activeCard && typeof activeCard.scrollIntoView === 'function') {
          requestAnimationFrame(() => {
            try { activeCard.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {}
          });
        }
      }
    }).catch(() => {
      if (typeof window.showToast === 'function') {
        window.showToast('تعذّر تحميل بيانات المكتبة المطبوعة.');
      }
    });
  }

  /* -------------------- Project Introduction & Methodology Modal -------------------- */

  const SVG_INTRO_ICON = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>`;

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
      dlg.addEventListener('pointerdown', (ev) => {
        downOutside = ev.target === dlg && isOutside(ev);
      });
      dlg.addEventListener('pointerup', (ev) => {
        if (downOutside && ev.target === dlg && isOutside(ev)) {
          dlg.close('dismiss');
        }
        downOutside = false;
      });
    }

    dlg.addEventListener('close', () => {
      dlg.returnValue = '';
    });

    dlg.addEventListener('click', (ev) => {
      if (ev.target.closest('#twProjectIntroClose')) {
        dlg.close('close');
      }
    });

    document.body.appendChild(dlg);
    return dlg;
  }

  function renderProjectIntroModal() {
    const dlg = ensureProjectIntroDialog();
    const intro = window.TATAWWUR_PROJECT_INTRO;
    if (!intro) return dlg;

    const renderP = (txt) => `<p class="tw-intro-p">${fmtQuranHtml(txt)}</p>`;
    const openingHtml = (intro.opening_paragraphs || []).map(renderP).join('');
    const sectionsHtml = (intro.sections || []).map(sec => `
      <section class="tw-intro-sec">
        <h2 class="tw-intro-subhead">${esc(sec.heading || '')}</h2>
        ${(sec.paragraphs || []).map(renderP).join('')}
      </section>
    `).join('');
    const closingHtml = (intro.closing_paragraphs || []).map(renderP).join('');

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
          ${openingHtml}
          ${sectionsHtml}
          ${closingHtml}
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
      if (!window.TATAWWUR_PROJECT_INTRO) {
        if (typeof window.showToast === 'function') {
          window.showToast('مقدمة الكتاب غير متاحة حالياً.');
        }
        return;
      }
      const dlg = renderProjectIntroModal();
      if (!dlg.open) {
        dlg.showModal();
      }
      const body = dlg.querySelector('.tw-intro-body');
      if (body) body.scrollTop = 0;
    }).catch(() => {
      if (typeof window.showToast === 'function') {
        window.showToast('تعذّر تحميل مقدمة الكتاب.');
      }
    });
  }

  /* -------------------- Main Frame Layout (Twin of Tab 3 Sharh & Tab 9 Shuruh) -------------------- */

  function frame() {
    const idx = getMasterIndex();
    const M = idx.manifest;
    const printedLib = getPrintedLibrary();
    const totalPrintableVols = printedLib.length || (M.filter(v => v.pdf || v.docx).length + (window.TATAWWUR_INDEX_VOL ? 1 : 0));
    const totalPages = printedLib.reduce((s, v) => s + Number(v.pages || 0), 0);
    const allCovered = idx.coveredParentCount >= idx.parentList.length;
    const parentStatLabel = allCovered
      ? `<strong>${idx.parentList.length}</strong> مسألة أم (1–${idx.parentList.length})`
      : `<strong>${idx.coveredParentCount}</strong> / ${idx.parentList.length} مسألة أم`;

    const statusBadgeHtml = allCovered
      ? `<span class="text-[11px] font-semibold px-2 py-0.5 rounded-full tint-success border text-[var(--success)]">تغطية كاملة (${idx.totalSubIssues} جزئية)</span>`
      : `<span class="text-[11px] font-semibold px-2 py-0.5 rounded-full border border-amber-500/40 bg-amber-500/15 text-amber-800 dark:text-amber-200">نسخة تجريبية</span>`;

    const initialShowcaseVol = printedLib.find(v => Number(v.vol) === Number(st.showcaseVol)) || printedLib[0];
    const inlineShowcaseHtml = printedLib.length
      ? buildShowcaseStageHtml(printedLib, initialShowcaseVol, { mode: 'inline' })
      : '';

    const volOptionsHtml = printedLib.length
      ? printedLib.map(v => {
          const countHint = v.isIndexVolume ? '٦ كشافات' : `${v.subCount} جزئية`;
          return `<option value="${v.vol}" ${st.vol === Number(v.vol) ? 'selected' : ''}>${esc(v.title)} (${countHint})</option>`;
        }).join('')
      : M.map(v => `<option value="${v.vol}" ${st.vol === v.vol ? 'selected' : ''}>${esc(v.label)} (${v.items.length})</option>`).join('');

    root().innerHTML = `
      <!-- 1. Compact Header + Book Intro Modal + Printed Library Trigger + Stats Strip -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base sm:text-lg font-bold flex flex-wrap items-center gap-2 m-0">
            <span>سادساً: تطور المسائل الأصولية عند الحنابلة</span>
            ${statusBadgeHtml}
          </h2>
          <div class="flex flex-wrap items-center gap-2">
            <button type="button" id="twOpenIntroBtn" class="tw-intro-trigger-btn">
              ${SVG_INTRO_ICON}
              <span>مقدمة الكتاب ومنهجه</span>
            </button>

            <button type="button" id="twOpenLibBtn" class="tw-lib-trigger-btn">
              ${SVG_BOOKS_ICON}
              <span>المكتبة المطبوعة (${fmtVolCountAr(totalPrintableVols)})</span>
            </button>
          </div>
        </div>

        <div class="sec-stats-strip">
          <span>${parentStatLabel}</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${idx.totalSubIssues}</strong> جزئية</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${idx.totalEntries.toLocaleString('en-US')}</strong> نصاً موثقاً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>24</strong> مصدراً حنبلياً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${totalPrintableVols}</strong> ${totalPrintableVols >= 11 ? 'مجلداً' : 'مجلدات'} (PDF / Word)</span>
          ${totalPages ? `<span class="sec-stats-dot">•</span><span><strong>${totalPages.toLocaleString('en-US')}</strong> صفحة</span>` : ''}
        </div>
      </div>

      <!-- 2. Interactive 3D Hero Book & 12 Standing Book Spines Shelf (Unified with Sharh Muwahhad) -->
      <div id="twInlineShowcaseHost">${inlineShowcaseHtml}</div>

      <!-- 3. Covered Category Pills + Search & Direct Jump -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 sm:p-4 space-y-3">
        <div class="flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0 whitespace-nowrap lg:flex-wrap lg:whitespace-normal" id="twCategoryFilters"></div>

        <div class="flex flex-col xl:flex-row xl:items-center gap-2">
          <div class="relative flex-1 min-w-0">
            <input
              id="twQ"
              type="search"
              aria-label="بحث في مسائل التطور وجزئياتها"
              placeholder="ابحث برقم المسألة (مثل 1.1 أو 29.1) أو في عناوين المسائل وجزئياتها..."
              class="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs sm:text-sm text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              value="${esc(st.q)}"
            />
          </div>
          <div class="flex items-center gap-2 flex-wrap">
            <select
              id="twVol"
              aria-label="تصفية حسب المجلد المطبوع"
              class="px-2.5 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs font-semibold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
            >
              <option value="-1" ${st.vol < 0 ? 'selected' : ''}>كل المجلدات (${idx.totalSubIssues} جزئية)</option>
              ${volOptionsHtml}
            </select>

            <div class="flex items-center gap-1.5 bg-[var(--content)] border border-[var(--border)] rounded-lg px-2 py-1">
              <label for="twJumpInput" class="text-xs font-semibold text-[var(--muted-foreground)] whitespace-nowrap">مسألة رقم:</label>
              <input
                id="twJumpInput"
                type="text"
                inputmode="decimal"
                placeholder="1.1 أو 29"
                class="w-20 text-xs text-center rounded-md px-2 py-1 bg-[var(--card)] border border-[var(--border)] text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              />
              <button
                id="twJumpBtn"
                type="button"
                class="px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
              >انتقال</button>
            </div>

            <button
              id="twResetBtn"
              type="button"
              class="hidden px-2.5 py-1.5 rounded-lg tint-warning border text-[var(--warning)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
            >إعادة ضبط</button>
          </div>
        </div>
      </div>

      <!-- 4. Master-Detail Grid (Matches Tab 3 Unified Sharh & Tab 9 Shuruh 100%) -->
      <div class="grid grid-cols-1 md:grid-cols-[300px_1fr] gap-4 items-start">
        <!-- Sidebar Parent Issues (1..150) Expanding into Sub-Issues (Desktop Sidebar / Mobile Slide-over Drawer) -->
        <aside id="twIssueListPanel" class="hidden md:block mobile-drawer-panel bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 space-y-2 md:sticky md:top-32 max-h-[75vh] overflow-y-auto">
          <div class="flex items-center justify-between px-1 pb-2 border-b border-[var(--card-border)] shrink-0">
            <span class="text-xs font-bold text-[var(--muted-foreground)]">فهرس المسائل (<span id="twFilteredCount">${idx.parentList.length}</span>)</span>
            <button id="twCloseMobileList" type="button" onclick="window.closeMobileIndexDrawer && window.closeMobileIndexDrawer()" class="md:hidden px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)]">إغلاق ✕</button>
          </div>
          <div id="twList" class="space-y-1.5"></div>
        </aside>

        <!-- Main Detail Column -->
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
        const dlAllBtn = ev.target.closest('[data-tw-dl-all]');
        if (dlAllBtn) {
          downloadAllTatawwurVolumes(dlAllBtn.getAttribute('data-tw-dl-all'));
          return;
        }
        const allVolsBtn = ev.target.closest('#twInlineAllVolsPill');
        if (allVolsBtn) {
          st.vol = -1;
          st.category = 'all';
          st.q = '';
          st.indexVolView = false;
          syncFilterInputs();
          selectParentIssue(st.parentId || idx.firstCoveredParentId || 1, st.sel || null, false, false);
          return;
        }
        const toggleCardsBtn = ev.target.closest('#twInlineToggleCardsBtn');
        if (toggleCardsBtn) {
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

    const catWrap = document.getElementById('twCategoryFilters');
    const qEl = document.getElementById('twQ');
    const volEl = document.getElementById('twVol');
    const jumpInp = document.getElementById('twJumpInput');
    const jumpBtn = document.getElementById('twJumpBtn');
    const resetBtn = document.getElementById('twResetBtn');
    const listEl = document.getElementById('twList');

    if (catWrap) {
      catWrap.addEventListener('click', e => {
        const b = e.target.closest('[data-tw-cat]');
        if (!b) return;
        st.category = b.getAttribute('data-tw-cat') || 'all';
        st.vol = -1;
        st.indexVolView = false;
        syncFilterInputs();
        onFiltersUpdated(true);
      });
    }

    if (qEl) {
      qEl.addEventListener('input', () => {
        st.q = qEl.value;
        st.indexVolView = false;
        onFiltersUpdated(false);
      });
    }

    if (volEl) {
      volEl.addEventListener('change', () => {
        const vNum = Number(volEl.value);
        if (isNaN(vNum) || vNum < 0) {
          st.vol = -1;
          st.indexVolView = false;
          onFiltersUpdated(false);
          if (!document.querySelector('#twDetail .tw-acc-group')) {
            selectParentIssue(st.parentId || idx.firstCoveredParentId || 1, st.sel || null, false, false);
          }
          return;
        }
        browsePrintedVolume(vNum, { forceFirst: false, scrollToDetail: false });
      });
    }

    if (jumpBtn) jumpBtn.addEventListener('click', () => jumpToTatawwurIssue());
    if (jumpInp) {
      jumpInp.addEventListener('keydown', e => {
        if (e.key === 'Enter') {
          e.preventDefault();
          jumpToTatawwurIssue();
        }
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        st.category = 'all';
        st.vol = -1;
        st.q = '';
        st.indexVolView = false;
        syncFilterInputs();
        if (jumpInp) jumpInp.value = '';
        selectParentIssue(st.parentId || idx.firstCoveredParentId || 1, st.sel || null, false, false);
      });
    }

    if (listEl) {
      listEl.addEventListener('click', e => {
        const subBtn = e.target.closest('[data-tw-sub-id]');
        if (subBtn) {
          const sid = subBtn.getAttribute('data-tw-sub-id');
          const pid = parseInt(subBtn.getAttribute('data-tw-parent-id'), 10);
          if (!isNaN(pid) && sid) selectParentIssue(pid, sid, false, true);
          return;
        }
        const pBtn = e.target.closest('[data-tw-select-parent]');
        if (pBtn) {
          const pid = parseInt(pBtn.getAttribute('data-tw-select-parent'), 10);
          if (!isNaN(pid)) selectParentIssue(pid, null, false, true);
        }
      });
    }

    // Open initial target (from hash or default Issue 1.1)
    if (st.sel && idx.subById.has(st.sel)) {
      const sub = idx.subById.get(st.sel);
      selectParentIssue(sub.p, sub.id, true, false);
    } else if (st.parentId && idx.parentById.has(st.parentId)) {
      selectParentIssue(st.parentId, null, true, false);
    } else {
      const firstCovered = idx.parentList.find(p => p.covered) || idx.parentList[0];
      if (firstCovered) selectParentIssue(firstCovered.id, null, true, false);
    }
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

  let __allVolsLoading = null;
  function ensureAllVolumesForSearch() {
    if (__allVolsLoading) return __allVolsLoading;
    __allVolsLoading = ensureManifest().then(() => {
      const M = window.TATAWWUR_MANIFEST || [];
      return Promise.all(M.map(v => ensureVol(v.vol).catch(() => {})));
    }).then(() => {
      if (typeof window.refreshActiveGlobalSearch === 'function') {
        window.refreshActiveGlobalSearch();
      }
    });
    return __allVolsLoading;
  }

  function searchForGlobal(qNormRaw, limit) {
    const maxItems = limit || 6;
    const qNorm = norm(qNormRaw);
    if (qNorm.length < 2) {
      return { ready: Boolean(window.TATAWWUR_MANIFEST), allVolsLoaded: false, loadedVols: 0, totalVols: 7, items: [] };
    }
    if (!window.TATAWWUR_MANIFEST) {
      ensureManifest().then(() => {
        __indexCache = null;
        if (typeof window.refreshActiveGlobalSearch === 'function') {
          window.refreshActiveGlobalSearch();
        }
      }).catch(() => {});
      return { ready: false, allVolsLoaded: false, loadedVols: 0, totalVols: 7, items: [] };
    }

    const idx = getMasterIndex();
    const M = idx.manifest || [];
    const loadedVolNums = M.filter(v => Array.isArray(cache[v.vol])).map(v => v.vol);
    const allVolsLoaded = M.length > 0 && loadedVolNums.length === M.length;
    const items = [];
    const seen = new Set();

    // 1. Search loaded full volume records first (title, mahall_niza, futuhi_matn, 4 analysis axes)
    for (let vi = 0; vi < loadedVolNums.length && items.length < maxItems; vi++) {
      const vNum = loadedVolNums[vi];
      const arr = cache[vNum] || [];
      for (let i = 0; i < arr.length && items.length < maxItems; i++) {
        const x = arr[i];
        if (!x || seen.has(x.sub_id)) continue;
        let matchField = '';
        let snippet = '';
        let openSubTab = 'texts';

        if (norm(`${x.sub_id} ${x.title || ''} ${x.parent_title || ''} ${x.category_label || ''}`).includes(qNorm)) {
          matchField = 'عنوان المسألة';
          snippet = String(x.mahall_niza || '').slice(0, 120) + (String(x.mahall_niza || '').length > 120 ? '...' : '');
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
          seen.add(x.sub_id);
          items.push({
            subId: x.sub_id,
            parentId: Number(x.parent_id || String(x.sub_id).split('.')[0]),
            title: cleanTitle(x.title),
            category: x.category_label || '',
            entriesCount: Array.isArray(x.entries) ? x.entries.length : 0,
            matchField,
            snippet,
            openSubTab
          });
        }
      }
    }

    // 2. Search manifest index across all 576 sub-issues (titles, IDs, categories)
    for (let i = 0; i < idx.orderedSubs.length && items.length < maxItems; i++) {
      const s = idx.orderedSubs[i];
      if (seen.has(s.id)) continue;
      const parent = idx.parentById.get(s.p);
      const blob = norm(`${s.id} ${s.t} ${s.c} ${parent ? parent.title : ''}`);
      if (blob.includes(qNorm)) {
        seen.add(s.id);
        items.push({
          subId: s.id,
          parentId: s.p,
          title: cleanTitle(s.t),
          category: s.c || (parent ? parent.categoryLabel : ''),
          entriesCount: s.n,
          matchField: 'عنوان الجزئية',
          snippet: '',
          openSubTab: 'texts'
        });
      }
    }

    return {
      ready: true,
      allVolsLoaded,
      loadedVols: loadedVolNums.length,
      totalVols: M.length || 7,
      loadingAll: Boolean(__allVolsLoading && !allVolsLoaded),
      items
    };
  }

  function openSubIssueFromGlobal(subId, preferredSubTab) {
    const clean = toAscii(String(subId || '').trim());
    if (!clean) return;
    if (preferredSubTab === 'analysis' || preferredSubTab === 'texts' || preferredSubTab === 'all') {
      st.subTab = preferredSubTab;
    }
    st.category = 'all';
    st.vol = -1;
    st.q = '';
    st.indexVolView = false;
    if (clean.includes('.')) {
      st.sel = clean;
      st.parentId = parseInt(clean.split('.')[0], 10) || 1;
    } else if (/^\d+$/.test(clean)) {
      st.parentId = parseInt(clean, 10) || 1;
      st.sel = '';
    }
    if (typeof window.switchTab === 'function') {
      window.switchTab('tatawwur', { skipScroll: true });
    }
    const r = root();
    if (!r) return;
    if (r.dataset.ready && window.TATAWWUR_MANIFEST) {
      syncFilterInputs();
      const idx = getMasterIndex();
      const sub = idx.subById.get(clean);
      if (sub) {
        selectParentIssue(sub.p, sub.id, false, true);
      } else {
        selectParentIssue(st.parentId, st.sel || null, false, true);
      }
      return;
    }
    window.renderTatawwurTab();
  }

  window.jumpToTatawwurIssue = jumpToTatawwurIssue;
  window.selectTatawwurParent = (pid, sid) => selectParentIssue(pid, sid || null, false, true);
  window.TATAWWUR_UI = {
    ensureManifest,
    ensureVol,
    ensureAllVolumesForSearch,
    searchForGlobal,
    openSubIssue: openSubIssueFromGlobal,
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
    const clean = toAscii(String(id || '').trim());
    if (clean.includes('.')) {
      st.sel = clean;
      st.parentId = parseInt(clean.split('.')[0], 10) || 1;
    } else if (/^\d+$/.test(clean)) {
      st.parentId = parseInt(clean, 10) || 1;
      st.sel = '';
    }
    const r = root();
    if (!r) return;
    if (r.dataset.ready && window.TATAWWUR_MANIFEST) {
      const idx = getMasterIndex();
      const targetPid = idx.parentById.has(st.parentId) ? st.parentId : (idx.firstCoveredParentId || 1);
      selectParentIssue(targetPid, st.sel || null, true, false);
      return;
    }
    window.renderTatawwurTab();
  };
})();
