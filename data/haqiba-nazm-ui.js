/* ==========================================================================
 * الحقل السابع: حقيبة النظم الصغير من مختصر التحرير
 * إعداد: د. عامر بن محمد فداء بهجت | ومعه: فيض الخبير للشيخ محمد الملحم
 * واجهة الأقسام الفرعية الثمانية ومنصة الخدمات الإلكترونية التفاعلية
 * ========================================================================== */
(function () {
  'use strict';

  const MEMO_STORAGE_KEY = 'hanbali_haqiba_memorized_verses_v1';

  const haqibaState = {
    activeSection: 'nazm', // 'nazm' | 'tafqir' | 'sharh_mazji' | 'hashiya' | 'tashjir' | 'theoretical_qs' | 'applied_qs' | 'fayd_alkhabir'
    nazmSubView: 'matn',   // 'matn' | 'intro_poem' | 'ijazah_male' | 'ijazah_female'
    memoHideMode: 'none',  // 'none' | 'ajuz' | 'sadr' | 'both'
    revealedVerses: {},
    memorizedVerses: {},
    ijazahRecipientName: '',
    lessonFilter: 'all',   // 'all' | 1..26
    axisFilter: 'all',     // 'all' | 'المقدمة' | 'الأحكام' | 'الأدلة' | 'الدلالة' | 'الحكام'
    showRoadmap: true,     // true = خريطة أبواب النظم الصغير افتراضياً عند فتح القسم أو اختيار «الكل»
    query: '',
    introOpen: false,
    introTab: 'prose',     // 'prose' | 'poem'
    servicesOpen: true,
    studioTab: 'units',    // 'units' | 'quiz' | 'files'
    selectedUnitNum: 1,
    activeVideoKind: 'basic', // 'basic' | 'extended' | 'hashiya' | 'recitation'
    activeHashiyaEpIdx: 0,
    playerMounted: false,
    // Section-specific states
    hashiyaIntroOpen: false,
    collapsedTreeNodes: {},
    q6SourceFilter: 'all',
    q6ShowAllAnswers: false,
    q6RevealedAnswers: {},
    q6SelectedChoice: {},
    q7SourceFilter: 'all',
    q7ShowAllAnswers: false,
    q7RevealedAnswers: {},
    faydIntroOpen: false,
    faydShowFootnotes: true,
    faydUnitFilter: 'all', // 'all' | unit.id
    faydLimit: 12,
    sectionLimit: 40,
    // Interactive instant quiz state
    quizStarted: false,
    quizModeCount: 10,
    quizItems: [],
    quizAnswers: {},
    quizSubmitted: false,
    // Verse cross-inspector modal/drawer
    inspectedVerseNum: null,
    // Memorization backup/restore panel toggle
    memoBackupOpen: false
  };

  let __haqibaCache = null;
  let __haqibaEventsBound = false;

  function esc(str) {
    if (typeof window.escapeHtml === 'function') return window.escapeHtml(String(str ?? ''));
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normAr(str) {
    if (typeof window.normalizeArabicForSearch === 'function') {
      return window.normalizeArabicForSearch(String(str ?? ''));
    }
    return String(str ?? '')
      .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\uFEFF]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  function toAscii(str) {
    if (typeof window.toAsciiDigits === 'function') return window.toAsciiDigits(String(str ?? ''));
    return String(str ?? '').replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
  }

  function hi(text, q) {
    if (q && typeof window.highlight === 'function') {
      return window.highlight(String(text ?? ''), q);
    }
    return esc(text);
  }

  function notify(msg) {
    if (typeof window.showToast === 'function') window.showToast(msg);
  }

  function toArabicIndic(num) {
    return String(num).replace(/\d/g, d => '٠١٢٣٤٥٦٧٨٩'[Number(d)]);
  }

  function loadMemorized() {
    try {
      const raw = localStorage.getItem(MEMO_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : {};
      haqibaState.memorizedVerses = (parsed && typeof parsed === 'object') ? parsed : {};
    } catch (e) {
      haqibaState.memorizedVerses = {};
    }
  }

  function saveMemorized() {
    try {
      localStorage.setItem(MEMO_STORAGE_KEY, JSON.stringify(haqibaState.memorizedVerses));
    } catch (e) {
      // Ignore quota issues
    }
  }

  function getMemorizedListSorted() {
    return Object.keys(haqibaState.memorizedVerses)
      .filter(k => haqibaState.memorizedVerses[k])
      .map(k => parseInt(k, 10))
      .filter(n => !isNaN(n) && n >= 1 && n <= 90)
      .sort((a, b) => a - b);
  }

  function encodeHaqibaProgressCode() {
    const bytes = new Uint8Array(12); // 96 bits for 90 verses
    getMemorizedListSorted().forEach(num => {
      const idx = num - 1;
      bytes[Math.floor(idx / 8)] |= (1 << (idx % 8));
    });
    let bin = '';
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    const b64 = btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    return `HNS1-${b64}`;
  }

  function decodeHaqibaProgressInput(rawInput) {
    const txt = String(rawInput || '').trim();
    if (!txt) return null;

    // Format 1: Compact bitmask code HNS1-...
    if (/^HNS1-[A-Za-z0-9_-]{8,32}$/.test(txt)) {
      try {
        let b64 = txt.slice(5).replace(/-/g, '+').replace(/_/g, '/');
        while (b64.length % 4 !== 0) b64 += '=';
        const bin = atob(b64);
        if (bin.length < 12) return null;
        const result = {};
        for (let num = 1; num <= 90; num++) {
          const idx = num - 1;
          const byteVal = bin.charCodeAt(Math.floor(idx / 8));
          if ((byteVal & (1 << (idx % 8))) !== 0) {
            result[num] = true;
          }
        }
        return result;
      } catch (e) {
        return null;
      }
    }

    // Format 2: JSON backup object or verse array
    try {
      const parsed = JSON.parse(txt);
      const result = {};
      if (Array.isArray(parsed)) {
        parsed.forEach(n => {
          const num = parseInt(n, 10);
          if (!isNaN(num) && num >= 1 && num <= 90) result[num] = true;
        });
        return result;
      }
      if (parsed && typeof parsed === 'object') {
        const src = parsed.memorizedVerses || parsed.verses;
        if (Array.isArray(src)) {
          src.forEach(n => {
            const num = parseInt(n, 10);
            if (!isNaN(num) && num >= 1 && num <= 90) result[num] = true;
          });
          return result;
        }
        if (src && typeof src === 'object') {
          Object.keys(src).forEach(k => {
            const num = parseInt(k, 10);
            if (src[k] && !isNaN(num) && num >= 1 && num <= 90) result[num] = true;
          });
          return result;
        }
        if (typeof parsed.code === 'string') {
          return decodeHaqibaProgressInput(parsed.code);
        }
      }
    } catch (e) {
      return null;
    }
    return null;
  }

  function canonicalAxisCategory(axisText) {
    const t = String(axisText || '');
    if (!t) return 'other';
    if (t.includes('المقدمة')) return 'المقدمة';
    if (t.includes('الأحكام') || t.includes('أقسام علم الأصول')) return 'الأحكام';
    if (t.includes('الأدلة') || t.includes('القياس') || t.includes('النسخ') || t.includes('الإجماع') || t.includes('السنة') || t.includes('الكتاب')) return 'الأدلة';
    if (t.includes('الدلالة') || t.includes('الدلالات') || t.includes('الأمر') || t.includes('النهي') || t.includes('العام') || t.includes('المطلق') || t.includes('المنطوق') || t.includes('المفهوم')) return 'الدلالة';
    if (t.includes('الحكام') || t.includes('المجتهد') || t.includes('الاجتهاد') || t.includes('التعارض') || t.includes('الترجيح') || t.includes('الخاتمة')) return 'الحكام';
    return 'other';
  }

  const HAQIBA_ROADMAP_AXES = [
    {
      key: 'المقدمة',
      num: 'المقدمة',
      shortLabel: 'المقدمة',
      title: 'مقدمة النظم الصغير وخطبته ومنهجه',
      note: 'استهلال النظم وعلاقته بمختصر التحرير ومنهجه'
    },
    {
      key: 'الأحكام',
      num: 'المحور الأول',
      shortLabel: 'الأحكام',
      title: 'الأحكام (الأحكام التكليفية والأحكام الوضعية)',
      note: 'محاور علم الأصول، الأحكام التكليفية الخمسة، والأحكام الوضعية'
    },
    {
      key: 'الأدلة',
      num: 'المحور الثاني',
      shortLabel: 'الأدلة والقياس',
      title: 'الأدلة الشرعية (المتفق عليها والمختلف فيها والقياس)',
      note: 'الكتاب، السنة، النسخ، الإجماع، القياس والعلة، والأدلة المختلف فيها'
    },
    {
      key: 'الدلالة',
      num: 'المحور الثالث',
      shortLabel: 'دلالات الألفاظ',
      title: 'دلالات الألفاظ (الأمر والنهي والعام والمنطوق والمفهوم)',
      note: 'تقسيم الدلالات، الأمر والنهي، العام والتخصيص، المطلق، المنطوق والمفهوم'
    },
    {
      key: 'الحكام',
      num: 'المحور الرابع',
      shortLabel: 'الاجتهاد والترجيح',
      title: 'الاجتهاد والتقليد والتعارض والترجيح والخاتمة',
      note: 'شروط المجتهد وتجزؤ الاجتهاد، التعارض ومسالك دفعه، المرجحات، والخاتمة'
    }
  ];

  function getHaqibaData() {
    const raw = window.HAQIBA_NAZM_DATA;
    if (!raw || !raw.sections) return { ready: false };
    if (__haqibaCache && __haqibaCache.ready) return __haqibaCache;

    const verseToLesson = new Map();
    (raw.lessonsIndex || []).forEach(l => {
      (l.verseNums || []).forEach(v => {
        if (!verseToLesson.has(v)) verseToLesson.set(v, l.lessonNum);
      });
    });

    const lessonByNum = new Map();
    (raw.lessonsIndex || []).forEach(l => lessonByNum.set(l.lessonNum, l));

    const verseByNum = new Map();
    (raw.sections.nazm.verses || []).forEach(v => verseByNum.set(v.num, v));

    const unitByVerse = new Map();
    const unitByLesson = new Map();
    const unitsByLesson = new Map();
    ((raw.electronicServices && raw.electronicServices.interactiveUnits) || []).forEach(u => {
      (u.verseNums || []).forEach(v => {
        if (!unitByVerse.has(v)) unitByVerse.set(v, u.unitNum);
      });
      (u.lessonNums || []).forEach(ln => {
        if (!unitByLesson.has(ln)) unitByLesson.set(ln, u.unitNum);
        if (!unitsByLesson.has(ln)) unitsByLesson.set(ln, []);
        if (!unitsByLesson.get(ln).includes(u.unitNum)) unitsByLesson.get(ln).push(u.unitNum);
      });
    });
    unitsByLesson.forEach(arr => arr.sort((a, b) => a - b));

    // Build suggestion picker items across all 8 sections
    const suggestionTargets = [];
    (raw.sections.nazm.verses || []).forEach(v => {
      suggestionTargets.push({
        value: `البيت ${v.num} من النظم الصغير: ${v.sadr} ...`,
        label: `[١. نص النظم] البيت ${v.num} (ص ${v.bookPage}): ${v.sadr} ۞ ${v.ajuz}`
      });
    });
    (raw.lessonsIndex || []).forEach(l => {
      suggestionTargets.push({
        value: `${l.lessonTitle}: ${l.topicTitle} (ص ${l.bookPageStart}–${l.bookPageEnd})`,
        label: `[٣–٧. دروس الحقيبة] ${l.lessonTitle} — ${l.topicTitle} (الأبيات ${l.verseNums[0]}–${l.verseNums[l.verseNums.length - 1]})`
      });
    });
    (raw.sections.fayd_alkhabir.units || []).forEach(u => {
      suggestionTargets.push({
        value: `فيض الخبير — مبحث #${u.id}: ${u.title} (ص ${u.bookPageStart})`,
        label: `[٨. فيض الخبير] #${u.id} — ${u.title} (ص ${u.bookPageStart}–${u.bookPageEnd})`
      });
    });

    __haqibaCache = {
      ready: true,
      raw,
      verseToLesson,
      lessonByNum,
      verseByNum,
      unitByVerse,
      unitByLesson,
      unitsByLesson,
      suggestionTargets
    };
    return __haqibaCache;
  }

  function getHaqibaAxisMeta(axisKey) {
    return HAQIBA_ROADMAP_AXES.find(a => a.key === axisKey) || null;
  }

  function getHaqibaLessonsForAxis(axisKey) {
    const d = getHaqibaData();
    if (!d.ready) return [];
    const all = d.raw.lessonsIndex || [];
    if (!axisKey || axisKey === 'all') return all;
    return all.filter(l => canonicalAxisCategory(l.axis) === axisKey);
  }

  function formatHaqibaCountArabic(n, singular, dual, plural) {
    if (n === 1) return `${toArabicIndic(1)} ${singular}`;
    if (n === 2) return dual;
    return `${toArabicIndic(n)} ${plural}`;
  }

  function formatHaqibaUnitsLabel(unitNums) {
    if (!Array.isArray(unitNums) || !unitNums.length) return '';
    if (unitNums.length === 1) return `الوحدة ${toArabicIndic(unitNums[0])}`;
    if (unitNums.length === 2) return `الوحدتان ${toArabicIndic(unitNums[0])}–${toArabicIndic(unitNums[1])}`;
    return `الوحدات ${toArabicIndic(unitNums[0])}–${toArabicIndic(unitNums[unitNums.length - 1])}`;
  }

  function formatHaqibaVerseRangeText(vStart, vEnd) {
    if (vStart === vEnd) return `البيت ${toArabicIndic(vStart)}`;
    return `من البيت ${toArabicIndic(vStart)} إلى البيت ${toArabicIndic(vEnd)}`;
  }

  function syncHaqibaAxisButtons() {
    document.querySelectorAll('.haqiba-axis-btn').forEach(btn => {
      const active = btn.dataset.axis === haqibaState.axisFilter;
      btn.classList.toggle('active-tab', active);
      btn.classList.toggle('inactive-tab', !active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  function isHaqibaRoadmapVisible() {
    return Boolean(
      haqibaState.showRoadmap &&
      haqibaState.axisFilter === 'all' &&
      haqibaState.lessonFilter === 'all' &&
      !String(haqibaState.query || '').trim()
    );
  }
  window.isHaqibaRoadmapVisible = isHaqibaRoadmapVisible;

  function renderHaqibaRoadmap(force) {
    const d = getHaqibaData();
    const grid = document.getElementById('haqibaRoadmapGrid');
    if (!grid || !d.ready) return;
    if (!force && grid.dataset.renderedHaqiba === 'true' && grid.children.length > 0) return;

    grid.innerHTML = HAQIBA_ROADMAP_AXES.map(ax => {
      const axisLessons = getHaqibaLessonsForAxis(ax.key);
      if (!axisLessons.length) return '';
      const firstLesson = axisLessons[0];
      const lastLesson = axisLessons[axisLessons.length - 1];
      const vStart = firstLesson.verseNums[0];
      const vEnd = lastLesson.verseNums[lastLesson.verseNums.length - 1];
      const vCount = vEnd - vStart + 1;

      const unitSet = new Set();
      axisLessons.forEach(l => {
        (d.unitsByLesson.get(l.lessonNum) || []).forEach(u => unitSet.add(u));
      });
      const axisUnits = Array.from(unitSet).sort((a, b) => a - b);
      const lessonsCountBadge = formatHaqibaCountArabic(axisLessons.length, 'درس', 'درسان', 'دروس');
      const axisUnitsLabel = formatHaqibaUnitsLabel(axisUnits);

      const lessonsListHtml = axisLessons.map(l => {
        const lvStart = l.verseNums[0];
        const lvEnd = l.verseNums[l.verseNums.length - 1];
        const lUnits = d.unitsByLesson.get(l.lessonNum) || [];
        const lUnitsTxt = formatHaqibaUnitsLabel(lUnits);
        return `
          <button
            type="button"
            onclick="openHaqibaLessonFromMap(${l.lessonNum})"
            class="w-full text-right px-2.5 py-2 rounded-lg bg-[var(--content)] hover:bg-[var(--primary)]/10 border border-transparent hover:border-[var(--primary)]/40 text-xs transition flex items-start gap-2 cursor-pointer"
          >
            <span class="px-1.5 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] text-[10px] font-bold shrink-0 mt-0.5">د ${toArabicIndic(l.lessonNum)}</span>
            <span class="leading-snug text-[var(--foreground)] flex-1 min-w-0 space-y-0.5">
              <span class="block font-semibold">${esc(l.topicTitle)}</span>
              <span class="flex items-center gap-1.5 flex-wrap text-[10px] text-[var(--muted-foreground)]">
                <span>${formatHaqibaVerseRangeText(lvStart, lvEnd)}</span>
                ${lUnitsTxt ? `<span aria-hidden="true">•</span><span class="text-[var(--primary)] font-semibold">${lUnitsTxt}</span>` : ''}
              </span>
            </span>
          </button>
        `;
      }).join('');

      return `
        <details class="roadmap-bab-card rounded-xl bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)]/45 transition overflow-hidden">
          <summary class="p-4 flex items-start justify-between gap-2.5">
            <div class="space-y-1.5 min-w-0 flex-1">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="text-xs font-bold text-[var(--primary)]">${esc(ax.num)}</span>
                <span class="px-2 py-0.5 rounded-full bg-[var(--card)] border border-[var(--card-border)] text-[11px] font-bold text-[var(--muted-foreground)]">${lessonsCountBadge}</span>
                <span class="px-2 py-0.5 rounded-full tint-primary border text-[11px] font-semibold text-[var(--primary)]">الأبيات ${toArabicIndic(vStart)}–${toArabicIndic(vEnd)}</span>
              </div>
              <div class="text-xs sm:text-sm font-bold leading-snug text-[var(--foreground)]">${esc(ax.title)}</div>
            </div>
            <span class="roadmap-chevron inline-flex items-center justify-center w-7 h-7 rounded-lg bg-[var(--card)] border border-[var(--border)] text-[var(--muted-foreground)] text-xs shrink-0 mt-0.5" aria-hidden="true">▾</span>
          </summary>
          <div class="px-4 pb-4 pt-3 border-t border-[var(--card-border)] bg-[var(--card)]/70 space-y-2.5">
            <div class="flex items-center justify-between gap-2 flex-wrap text-xs">
              <span class="text-[var(--muted-foreground)]">${formatHaqibaVerseRangeText(vStart, vEnd)} (${toArabicIndic(vCount)} ${vCount <= 10 ? 'أبيات' : 'بيتاً'}) • ${axisUnitsLabel}</span>
              <button
                type="button"
                onclick="openHaqibaAxisFromMap('${esc(ax.key)}')"
                class="px-3 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition shrink-0 cursor-pointer"
              >تصفح المحور كاملاً ←</button>
            </div>
            <div class="space-y-1 max-h-72 overflow-y-auto pl-1 pt-1 border-t border-[var(--card-border)]">
              <div class="text-[11px] font-bold text-[var(--muted-foreground)] pb-1">أبواب ودروس هذا المحور (${toArabicIndic(axisLessons.length)}):</div>
              ${lessonsListHtml}
            </div>
          </div>
        </details>
      `;
    }).join('');

    grid.dataset.renderedHaqiba = 'true';
  }

  function renderHaqibaLessonSidebar() {
    const d = getHaqibaData();
    const listEl = document.getElementById('haqibaLessonList');
    const countEl = document.getElementById('haqibaFilteredLessonCount');
    if (!listEl || !d.ready) return;

    const axisLessons = getHaqibaLessonsForAxis(haqibaState.axisFilter);
    const qNorm = normAr(toAscii(haqibaState.query.trim()));
    let sidebarLessons = axisLessons;
    if (qNorm) {
      const matched = axisLessons.filter(l => {
        const vBlob = (l.verseNums || []).map(vn => {
          const v = d.verseByNum.get(vn);
          return v ? `${v.num} ${v.sadr} ${v.ajuz}` : '';
        }).join(' ');
        return normAr(`${l.lessonNum} ${l.lessonTitle} ${l.topicTitle} ${l.axis} ${vBlob}`).includes(qNorm);
      });
      if (matched.length > 0) sidebarLessons = matched;
    }

    if (countEl) countEl.textContent = toArabicIndic(sidebarLessons.length);

    const axMeta = getHaqibaAxisMeta(haqibaState.axisFilter);
    let topAllBtnHtml = '';
    if (haqibaState.axisFilter !== 'all' && axisLessons.length > 1) {
      const vStart = axisLessons[0].verseNums[0];
      const vEnd = axisLessons[axisLessons.length - 1].verseNums[axisLessons[axisLessons.length - 1].verseNums.length - 1];
      const isAllAxis = haqibaState.lessonFilter === 'all';
      topAllBtnHtml = `
        <button
          type="button"
          onclick="selectHaqibaAxisAllLessons()"
          class="w-full text-right px-2.5 py-2 rounded-lg border text-xs transition flex items-center justify-between gap-2 cursor-pointer ${
            isAllAxis
              ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] font-bold'
              : 'bg-[var(--content)] border-[var(--card-border)] text-[var(--foreground)] hover:border-[var(--primary)] font-semibold'
          }"
        >
          <span>عرض محور «${esc(axMeta ? axMeta.shortLabel : haqibaState.axisFilter)}» كاملاً</span>
          <span class="text-[10px] opacity-85 shrink-0">الأبيات ${toArabicIndic(vStart)}–${toArabicIndic(vEnd)}</span>
        </button>
      `;
    } else if (haqibaState.axisFilter === 'all' && haqibaState.lessonFilter !== 'all') {
      topAllBtnHtml = `
        <button
          type="button"
          onclick="selectHaqibaAxisAllLessons()"
          class="w-full text-right px-2.5 py-2 rounded-lg border bg-[var(--content)] border-[var(--card-border)] text-xs font-semibold text-[var(--foreground)] hover:border-[var(--primary)] transition cursor-pointer"
        >عرض جميع الدروس (${toArabicIndic(axisLessons.length)})</button>
      `;
    }

    listEl.innerHTML = topAllBtnHtml + sidebarLessons.map(l => {
      const active = String(haqibaState.lessonFilter) === String(l.lessonNum);
      const lvStart = l.verseNums[0];
      const lvEnd = l.verseNums[l.verseNums.length - 1];
      const lUnits = d.unitsByLesson.get(l.lessonNum) || [];
      const uBadge = lUnits.length
        ? `<span class="px-1.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-[10px] font-bold">${formatHaqibaUnitsLabel(lUnits)}</span>`
        : '';
      return `
        <button
          type="button"
          data-haqiba-lesson-item="${l.lessonNum}"
          ${active ? 'data-active-lesson="true"' : ''}
          onclick="selectHaqibaLessonFromSidebar(${l.lessonNum})"
          class="w-full text-right p-2.5 rounded-lg border transition cursor-pointer ${
            active
              ? 'tint-primary border text-[var(--foreground)] font-bold'
              : 'bg-[var(--content)] border-[var(--card-border)] hover:border-[var(--primary)]'
          }"
        >
          <div class="flex items-center justify-between gap-1.5 flex-wrap mb-1">
            <span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${active ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'bg-[var(--secondary)] text-[var(--secondary-foreground)]'}">الدرس ${toArabicIndic(l.lessonNum)}</span>
            <div class="flex items-center gap-1 flex-wrap">
              ${uBadge}
              <span class="text-[10px] text-[var(--muted-foreground)]">الأبيات ${toArabicIndic(lvStart)}–${toArabicIndic(lvEnd)}</span>
            </div>
          </div>
          <div class="text-xs leading-snug text-[var(--foreground)]">${esc(l.topicTitle)}</div>
        </button>
      `;
    }).join('');

    const panel = document.getElementById('haqibaLessonListPanel');
    const activeBtn = listEl.querySelector('[data-active-lesson="true"]');
    if (panel && activeBtn) {
      const btnTop = activeBtn.offsetTop;
      const btnBottom = btnTop + activeBtn.offsetHeight;
      if (btnTop < panel.scrollTop + 48 || btnBottom > panel.scrollTop + panel.clientHeight - 16) {
        panel.scrollTop = Math.max(0, btnTop - Math.floor(panel.clientHeight / 3));
      }
    }
  }

  function renderHaqibaContextBar() {
    const d = getHaqibaData();
    const bar = document.getElementById('haqibaContextBar');
    if (!bar || !d.ready) return;

    const allLessons = d.raw.lessonsIndex || [];
    const activeLessonNum = haqibaState.lessonFilter !== 'all' ? Number(haqibaState.lessonFilter) : null;
    const activeLesson = activeLessonNum ? d.lessonByNum.get(activeLessonNum) : null;
    const axMeta = getHaqibaAxisMeta(haqibaState.axisFilter);
    const curIdx = activeLesson ? allLessons.findIndex(x => x.lessonNum === activeLesson.lessonNum) : -1;
    const prevLesson = curIdx > 0 ? allLessons[curIdx - 1] : null;
    const nextLesson = curIdx >= 0 && curIdx < allLessons.length - 1 ? allLessons[curIdx + 1] : null;

    let statusPillHtml = '';
    if (activeLesson) {
      const lvStart = activeLesson.verseNums[0];
      const lvEnd = activeLesson.verseNums[activeLesson.verseNums.length - 1];
      const uTxt = formatHaqibaUnitsLabel(d.unitsByLesson.get(activeLesson.lessonNum) || []);
      statusPillHtml = `
        <span class="px-2.5 py-1 rounded-lg tint-primary border text-[var(--primary)] font-bold">
          ${esc(activeLesson.lessonTitle)}: ${esc(activeLesson.topicTitle)}
        </span>
        <span class="px-2 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)] font-semibold">
          الأبيات ${toArabicIndic(lvStart)}–${toArabicIndic(lvEnd)}${uTxt ? ` • ${uTxt}` : ''}
        </span>
      `;
    } else if (axMeta) {
      const axLessons = getHaqibaLessonsForAxis(axMeta.key);
      const vStart = axLessons.length ? axLessons[0].verseNums[0] : 1;
      const vEnd = axLessons.length ? axLessons[axLessons.length - 1].verseNums[axLessons[axLessons.length - 1].verseNums.length - 1] : 90;
      statusPillHtml = `
        <span class="px-2.5 py-1 rounded-lg tint-primary border text-[var(--primary)] font-bold">
          ${esc(axMeta.num)}: ${esc(axMeta.shortLabel)}
        </span>
        <span class="px-2 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)] font-semibold">
          ${formatHaqibaCountArabic(axLessons.length, 'درس', 'درسان', 'دروس')} • الأبيات ${toArabicIndic(vStart)}–${toArabicIndic(vEnd)}
        </span>
      `;
    } else if (haqibaState.query.trim()) {
      statusPillHtml = `
        <span class="px-2.5 py-1 rounded-lg tint-primary border text-[var(--primary)] font-bold">
          نتائج البحث في الحقيبة عن: «${esc(haqibaState.query.trim())}»
        </span>
      `;
    }

    bar.classList.remove('hidden');
    bar.innerHTML = `
      <div class="flex items-center gap-1.5 flex-wrap min-w-0">
        <button
          type="button"
          onclick="showHaqibaRoadmapView()"
          class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] text-[var(--foreground)] font-bold transition cursor-pointer shrink-0"
        >
          <span aria-hidden="true">↩</span>
          <span>الكل / خريطة الأبواب</span>
        </button>
        ${statusPillHtml}
      </div>
      ${activeLesson ? `
        <div class="inline-flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            ${prevLesson ? `onclick="selectHaqibaLessonFromSidebar(${prevLesson.lessonNum})"` : 'disabled'}
            class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--border)] font-bold transition ${prevLesson ? 'hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer' : 'opacity-40 cursor-not-allowed text-[var(--muted-foreground)]'}"
            title="${prevLesson ? `${esc(prevLesson.lessonTitle)}: ${esc(prevLesson.topicTitle)}` : 'أول درس'}"
          >→ الدرس السابق</button>
          <button
            type="button"
            ${nextLesson ? `onclick="selectHaqibaLessonFromSidebar(${nextLesson.lessonNum})"` : 'disabled'}
            class="px-2.5 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-bold transition ${nextLesson ? 'hover:opacity-90 cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
            title="${nextLesson ? `${esc(nextLesson.lessonTitle)}: ${esc(nextLesson.topicTitle)}` : 'آخر درس'}"
          >الدرس التالي ←</button>
        </div>
      ` : ''}
    `;
  }

  function renderHaqibaLessonFooterNav() {
    const d = getHaqibaData();
    const footer = document.getElementById('haqibaLessonFooterNav');
    if (!footer || !d.ready) return;

    const allLessons = d.raw.lessonsIndex || [];
    const activeLessonNum = haqibaState.lessonFilter !== 'all' ? Number(haqibaState.lessonFilter) : null;
    if (!activeLessonNum) {
      footer.classList.add('hidden');
      footer.innerHTML = '';
      return;
    }

    const curIdx = allLessons.findIndex(x => x.lessonNum === activeLessonNum);
    const prevLesson = curIdx > 0 ? allLessons[curIdx - 1] : null;
    const nextLesson = curIdx >= 0 && curIdx < allLessons.length - 1 ? allLessons[curIdx + 1] : null;

    footer.classList.remove('hidden');
    footer.innerHTML = `
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-stretch">
        ${prevLesson ? `
          <button
            type="button"
            onclick="selectHaqibaLessonFromSidebar(${prevLesson.lessonNum}, { scrollToTop: true })"
            class="text-right p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)] transition cursor-pointer"
          >
            <span class="block text-[11px] text-[var(--muted-foreground)] font-semibold">→ الدرس السابق (${esc(prevLesson.lessonTitle)})</span>
            <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate mt-0.5">${esc(prevLesson.topicTitle)}</span>
          </button>
        ` : '<div></div>'}
        <button
          type="button"
          onclick="showHaqibaRoadmapView()"
          class="p-3 rounded-xl tint-primary border text-[var(--primary)] hover:opacity-90 transition text-xs sm:text-sm font-bold flex items-center justify-center gap-1.5 cursor-pointer"
        >
          <span aria-hidden="true">↩</span>
          <span>العودة إلى خريطة الأبواب</span>
        </button>
        ${nextLesson ? `
          <button
            type="button"
            onclick="selectHaqibaLessonFromSidebar(${nextLesson.lessonNum}, { scrollToTop: true })"
            class="text-left p-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 transition cursor-pointer"
          >
            <span class="block text-[11px] opacity-90 font-semibold">الدرس التالي (${esc(nextLesson.lessonTitle)}) ←</span>
            <span class="block text-xs sm:text-sm font-bold truncate mt-0.5">${esc(nextLesson.topicTitle)}</span>
          </button>
        ` : '<div></div>'}
      </div>
    `;
  }

  window.showHaqibaRoadmapView = function (opts) {
    const options = opts || {};
    haqibaState.axisFilter = 'all';
    haqibaState.lessonFilter = 'all';
    haqibaState.showRoadmap = true;
    haqibaState.query = '';
    haqibaState.faydUnitFilter = 'all';

    const searchEl = document.getElementById('haqibaSearchInput');
    const lessonEl = document.getElementById('haqibaLessonSelect');
    const jumpEl = document.getElementById('haqibaVerseJumpInput');
    if (searchEl) searchEl.value = '';
    if (lessonEl) lessonEl.value = 'all';
    if (jumpEl) jumpEl.value = '';
    if (window.state && window.state.activeTab === 'haqiba') {
      const gSearch = document.getElementById('globalSearch');
      const cBtn = document.getElementById('clearSearchBtn');
      if (gSearch) gSearch.value = '';
      if (cBtn) cBtn.classList.add('hidden');
    }
    if (typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }
    if (!options.skipRender) {
      window.renderHaqibaTab();
      if (typeof window.updateUrlHash === 'function' && !options.skipHash) {
        window.updateUrlHash('haqiba');
      }
    }
  };

  window.openHaqibaAxisFromMap = function (axisKey, opts) {
    const options = opts || {};
    const key = axisKey || 'all';
    if (key === 'all') {
      window.showHaqibaRoadmapView(options);
      return;
    }
    const d = getHaqibaData();
    if (!d.ready) return;

    haqibaState.axisFilter = key;
    haqibaState.showRoadmap = false;
    haqibaState.faydUnitFilter = 'all';

    const axisLessons = getHaqibaLessonsForAxis(key);
    const currentNum = haqibaState.lessonFilter !== 'all' ? Number(haqibaState.lessonFilter) : null;
    const keepCurrent = Boolean(currentNum && axisLessons.some(l => l.lessonNum === currentNum));
    if (!keepCurrent) {
      if (axisLessons.length > 0) {
        const firstLesson = axisLessons[0];
        haqibaState.lessonFilter = String(firstLesson.lessonNum);
        const uNum = d.unitByLesson.get(firstLesson.lessonNum);
        if (uNum) haqibaState.selectedUnitNum = uNum;
      } else {
        haqibaState.lessonFilter = 'all';
      }
    }

    const lessonEl = document.getElementById('haqibaLessonSelect');
    if (lessonEl) lessonEl.value = haqibaState.lessonFilter;

    window.renderHaqibaTab();
    if (typeof window.updateUrlHash === 'function' && !options.skipHash) {
      window.updateUrlHash(
        haqibaState.lessonFilter !== 'all'
          ? `haqiba/lesson/${haqibaState.lessonFilter}`
          : `haqiba/${haqibaState.activeSection}`
      );
    }
    if (!options.skipScroll) {
      const ws = document.getElementById('haqibaUnifiedWorkspace');
      if (ws) ws.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  window.openHaqibaLessonFromMap = function (lessonNum, unitNum) {
    const d = getHaqibaData();
    if (!d.ready) return;
    const num = Number(lessonNum);
    const lesson = d.lessonByNum.get(num);
    if (!lesson) return;

    haqibaState.showRoadmap = false;
    haqibaState.axisFilter = canonicalAxisCategory(lesson.axis);
    haqibaState.lessonFilter = String(num);
    haqibaState.query = '';
    haqibaState.faydUnitFilter = 'all';
    const targetUnit = unitNum ? Number(unitNum) : (d.unitByLesson.get(num) || 1);
    haqibaState.selectedUnitNum = targetUnit;

    const searchEl = document.getElementById('haqibaSearchInput');
    const lessonEl = document.getElementById('haqibaLessonSelect');
    if (searchEl) searchEl.value = '';
    if (lessonEl) lessonEl.value = String(num);

    window.renderHaqibaTab();
    if (typeof window.trackEncyclopediaEvent === 'function') {
      window.trackEncyclopediaEvent('haqiba_lesson_open', {
        section: 'haqiba_nazm',
        lesson_num: String(num),
        unit_num: String(targetUnit),
        axis: haqibaState.axisFilter,
        source: 'haqiba_roadmap'
      });
    }
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`haqiba/lesson/${num}`);
    }
    const ws = document.getElementById('haqibaUnifiedWorkspace');
    if (ws) ws.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  window.selectHaqibaLessonFromSidebar = function (lessonNum, opts) {
    const options = opts || {};
    const d = getHaqibaData();
    if (!d.ready) return;
    const num = Number(lessonNum);
    const lesson = d.lessonByNum.get(num);
    if (!lesson) return;

    haqibaState.showRoadmap = false;
    haqibaState.lessonFilter = String(num);
    haqibaState.axisFilter = canonicalAxisCategory(lesson.axis);
    haqibaState.faydUnitFilter = 'all';
    const uNum = d.unitByLesson.get(num);
    if (uNum) haqibaState.selectedUnitNum = uNum;

    const lessonEl = document.getElementById('haqibaLessonSelect');
    if (lessonEl) lessonEl.value = String(num);

    window.renderHaqibaTab();
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`haqiba/lesson/${num}`);
    }
    if (options.scrollToTop || window.innerWidth < 768) {
      const ws = document.getElementById('haqibaUnifiedWorkspace');
      if (ws) ws.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  window.selectHaqibaAxisAllLessons = function () {
    haqibaState.showRoadmap = false;
    haqibaState.lessonFilter = 'all';
    haqibaState.faydUnitFilter = 'all';
    const lessonEl = document.getElementById('haqibaLessonSelect');
    if (lessonEl) lessonEl.value = 'all';
    const d = getHaqibaData();
    if (d.ready && haqibaState.axisFilter !== 'all') {
      const axLessons = getHaqibaLessonsForAxis(haqibaState.axisFilter);
      if (axLessons.length) {
        const uNum = d.unitByLesson.get(axLessons[0].lessonNum);
        if (uNum) haqibaState.selectedUnitNum = uNum;
      }
    }
    window.renderHaqibaTab();
  };

  window.getHaqibaSuggestionTargets = function () {
    const d = getHaqibaData();
    return d.ready ? d.suggestionTargets : [];
  };

  window.openSuggestionForHaqiba = function (targetValue, displayBanner) {
    if (typeof window.switchTab === 'function' && typeof window.setSuggestionContext === 'function') {
      window.switchTab('suggestions');
      window.setSuggestionContext(
        'حقيبة النظم الصغير من مختصر التحرير',
        targetValue || '',
        displayBanner || targetValue || 'حقيبة النظم الصغير من مختصر التحرير'
      );
      setTimeout(() => {
        const msgEl = document.getElementById('sugMessage');
        if (msgEl) msgEl.focus();
      }, 120);
    }
  };

  function matchesLessonAndAxis(verseNums, lessonNum, axisText) {
    const d = getHaqibaData();
    if (haqibaState.lessonFilter !== 'all') {
      const targetLesson = Number(haqibaState.lessonFilter);
      if (lessonNum) {
        if (Number(lessonNum) !== targetLesson) return false;
      } else if (Array.isArray(verseNums) && verseNums.length > 0) {
        const lObj = d.lessonByNum.get(targetLesson);
        const lSet = new Set((lObj && lObj.verseNums) || []);
        if (!verseNums.some(v => lSet.has(v))) return false;
      } else {
        return false;
      }
    }
    if (haqibaState.axisFilter !== 'all') {
      let ax = canonicalAxisCategory(axisText);
      if (ax === 'other' && lessonNum && d.lessonByNum.has(Number(lessonNum))) {
        ax = canonicalAxisCategory(d.lessonByNum.get(Number(lessonNum)).axis);
      }
      if (ax === 'other' && Array.isArray(verseNums) && verseNums.length > 0) {
        const vObj = d.verseByNum.get(verseNums[0]);
        if (vObj) ax = canonicalAxisCategory(vObj.axis);
      }
      if (ax !== haqibaState.axisFilter) return false;
    }
    return true;
  }

  function formatMixedSharhHtml(text, q) {
    // Highlight parenthesized Nazm expressions in mixed sharh with distinctive matn styling
    const raw = String(text || '');
    if (!raw) return '';
    const parts = raw.split(/(\([^()]{1,140}\))/g);
    return parts.map(part => {
      if (part.startsWith('(') && part.endsWith(')')) {
        return `<span class="haqiba-matn-inline">${hi(part, q)}</span>`;
      }
      return hi(part, q);
    }).join('');
  }

  // ==================== HEADER & INTRO ====================
  function renderHaqibaIntroPanel() {
    const d = getHaqibaData();
    if (!d.ready) return;
    const panel = document.getElementById('haqibaIntroPanel');
    const btn = document.getElementById('haqibaIntroToggleBtn');
    const bodyEl = document.getElementById('haqibaIntroBody');
    if (!panel || !bodyEl) return;

    panel.classList.toggle('hidden', !haqibaState.introOpen);
    if (btn) {
      btn.setAttribute('aria-expanded', haqibaState.introOpen ? 'true' : 'false');
      btn.textContent = haqibaState.introOpen
        ? 'إخفاء مقدمة المؤلف ومنظومتها'
        : 'قراءة مقدمة المؤلف ومنظومتها (٢١ بيتاً)';
    }
    if (!haqibaState.introOpen) return;

    const proseParas = String(d.raw.meta.introProse || '').split(/\n+/).map(s => s.trim()).filter(Boolean);
    const introPoem = d.raw.sections.nazm.introPoem;

    bodyEl.innerHTML = `
      <div class="flex items-center gap-2 flex-wrap pb-3 border-b border-[var(--card-border)]">
        <button type="button" onclick="setHaqibaIntroTab('prose')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.introTab === 'prose' ? 'active-tab' : 'inactive-tab'}">
          المقدمة النثرية للمؤلف (ص ٧–٨)
        </button>
        <button type="button" onclick="setHaqibaIntroTab('poem')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.introTab === 'poem' ? 'active-tab' : 'inactive-tab'}">
          منظومة مقدمة الحقيبة (${toArabicIndic(introPoem.verses.length)} بيتاً • ص ٩–١٠)
        </button>
      </div>
      ${haqibaState.introTab === 'prose' ? `
        <div class="space-y-2.5 pt-2 prose-ar text-xs sm:text-sm text-[var(--foreground)]">
          ${proseParas.map(p => `<p class="m-0 leading-relaxed">${esc(p)}</p>`).join('')}
        </div>
      ` : `
        <div class="space-y-2 pt-2">
          <div class="flex items-center justify-between text-xs text-[var(--muted-foreground)] pb-1">
            <span>نظم فضيلة الشيخ <strong class="text-[var(--foreground)]">د. عامر بن محمد فداء بهجت</strong></span>
            <span>${esc(introPoem.location)} — ${esc(introPoem.date)}</span>
          </div>
          <div class="space-y-2">
            ${introPoem.verses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, '', { compact: true, page: v.bookPage })).join('')}
          </div>
        </div>
      `}
    `;
  }

  window.toggleHaqibaIntro = function (force) {
    haqibaState.introOpen = typeof force === 'boolean' ? force : !haqibaState.introOpen;
    renderHaqibaIntroPanel();
  };

  window.setHaqibaIntroTab = function (tab) {
    haqibaState.introTab = tab === 'poem' ? 'poem' : 'prose';
    renderHaqibaIntroPanel();
  };

  // ==================== STREAMLINED ELECTRONIC SERVICES & 30-UNIT DROPDOWN BAR ====================
  function renderElectronicServicesHub() {
    const d = getHaqibaData();
    const bodyEl = document.getElementById('haqibaServicesBody');
    if (!bodyEl || !d.ready) return;

    const es = d.raw.electronicServices || {};
    const units = es.interactiveUnits || [];
    const currentUnit = units.find(u => u.unitNum === haqibaState.selectedUnitNum) || units[0];
    if (!currentUnit) return;

    const curIdx = units.findIndex(u => u.unitNum === currentUnit.unitNum);
    const prevUnit = curIdx > 0 ? units[curIdx - 1] : null;
    const nextUnit = curIdx < units.length - 1 ? units[curIdx + 1] : null;
    const vRange = currentUnit.verseStart === currentUnit.verseEnd
      ? `البيت ${toArabicIndic(currentUnit.verseStart)}`
      : `الأبيات ${toArabicIndic(currentUnit.verseStart)}–${toArabicIndic(currentUnit.verseEnd)}`;
    const lessonsTxt = (currentUnit.lessonNums || []).map(toArabicIndic).join('، ');

    bodyEl.innerHTML = `
      <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5">
        <!-- Smart 30-Unit Dropdown + Prev / Next Quick Nav -->
        <div class="flex items-center gap-1.5 flex-wrap sm:flex-nowrap flex-1 min-w-0">
          <span class="text-xs font-bold text-[var(--primary)] shrink-0">الوحدة التفاعلية:</span>
          <select
            id="haqibaUnitSelect"
            aria-label="فهرس الوحدات التفاعلية (٣٠ وحدة)"
            onchange="selectHaqibaInteractiveUnit(this.value, { syncLesson: true })"
            class="flex-1 min-w-[12rem] px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
          >
            ${units.map(u => {
              const r = u.verseStart === u.verseEnd
                ? `بيت ${toArabicIndic(u.verseStart)}`
                : `الأبيات ${toArabicIndic(u.verseStart)}–${toArabicIndic(u.verseEnd)}`;
              return `<option value="${u.unitNum}" ${u.unitNum === currentUnit.unitNum ? 'selected' : ''}>${toArabicIndic(u.unitNum)}/٣٠: ${esc(u.title)} (${r})</option>`;
            }).join('')}
          </select>
          <div class="inline-flex items-center gap-1 shrink-0">
            <button
              type="button"
              ${prevUnit ? `onclick="selectHaqibaInteractiveUnit(${prevUnit.unitNum}, { syncLesson: true })"` : 'disabled'}
              class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold transition ${prevUnit ? 'hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer' : 'opacity-40 cursor-not-allowed text-[var(--muted-foreground)]'}"
              title="${prevUnit ? `الوحدة السابقة (${toArabicIndic(prevUnit.unitNum)}): ${esc(prevUnit.title)}` : 'أول وحدة'}"
            >→ السابقة</button>
            <button
              type="button"
              ${nextUnit ? `onclick="selectHaqibaInteractiveUnit(${nextUnit.unitNum}, { syncLesson: true })"` : 'disabled'}
              class="px-2.5 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold transition ${nextUnit ? 'hover:opacity-90 cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
              title="${nextUnit ? `الوحدة التالية (${toArabicIndic(nextUnit.unitNum)}): ${esc(nextUnit.title)}` : 'آخر وحدة'}"
            >التالية ←</button>
          </div>
        </div>

        <!-- Streamlined Direct Electronic Service Triggers (No QR Codes) -->
        <div class="flex items-center gap-1.5 flex-wrap shrink-0">
          <button
            type="button"
            onclick="playHaqibaRecitationInStudio()"
            class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-semibold text-[var(--foreground)] transition"
            title="تشغيل القراءة الصوتية والمرئية الكاملة للنظم الصغير"
          >▶ قراءة النظم</button>
          <button
            type="button"
            onclick="openHaqibaStudio('quiz')"
            class="px-2.5 py-1.5 rounded-lg tint-success border text-[var(--success)] text-xs font-bold hover:opacity-90 transition"
            title="المختبر التفاعلي الذاتي الفوري"
          >المختبر الذاتي</button>
          <button
            type="button"
            onclick="openHaqibaStudio('files')"
            class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-semibold text-[var(--foreground)] transition"
            title="الملفات المساندة و٢٠ اختباراً إلكترونياً ومنظومة الإجازة"
          >المرفقات (٢٠ اختباراً)</button>
          <button
            type="button"
            onclick="copyCurrentHaqibaSectionMarkdown()"
            class="card-action-icon"
            title="نسخ القسم المعروض (Markdown)"
            aria-label="نسخ المعروض"
          >📋</button>
        </div>
      </div>

      <div class="flex items-center justify-between gap-2 flex-wrap text-[11px] text-[var(--muted-foreground)] pt-1 border-t border-[var(--card-border)]">
        <div class="flex items-center gap-1.5 flex-wrap">
          <span class="font-bold text-[var(--foreground)]">${esc(currentUnit.title)}</span>
          <span class="sec-stats-dot">•</span>
          <span>${vRange}</span>
          ${lessonsTxt ? `<span class="sec-stats-dot">•</span><span>الدرس ${lessonsTxt}</span>` : ''}
          ${currentUnit.audioTrackLabel ? `<span class="sec-stats-dot">•</span><span>${esc(currentUnit.audioTrackLabel)}</span>` : ''}
        </div>
        ${haqibaState.lessonFilter !== 'all' && haqibaState.axisFilter !== 'all' ? `
          <button
            type="button"
            onclick="selectHaqibaAxisAllLessons()"
            class="text-[11px] font-bold text-[var(--primary)] hover:underline cursor-pointer"
          >عرض جميع دروس المحور</button>
        ` : ''}
      </div>
    `;
  }

  function renderMultimediaUnitsStudio(unit, units, es) {
    if (!unit) return '';
    const d = getHaqibaData();
    const hasExtended = Boolean(unit.extendedYoutubeId);
    const hashiyaVids = unit.hashiyaVideos || [];
    const hasHashiya = hashiyaVids.length > 0;

    let activeYtId = '';
    let activeYtTitle = '';
    let activeExternalUrl = '';

    if (haqibaState.activeVideoKind === 'recitation') {
      activeYtId = 'ErLwm_hffGY';
      activeYtTitle = 'قراءة النظم الصغير كاملاً (٩٠ بيتاً) — بصوت القارئ محمد بلال غنام الميداني';
      activeExternalUrl = 'https://www.youtube.com/watch?v=ErLwm_hffGY';
    } else if (haqibaState.activeVideoKind === 'extended' && hasExtended) {
      activeYtId = unit.extendedYoutubeId;
      activeYtTitle = unit.extendedVideoTitle || `الشرح الموسّع — الوحدة ${unit.unitNum}`;
      activeExternalUrl = unit.extendedVideoUrl;
    } else if (haqibaState.activeVideoKind === 'hashiya' && hasHashiya) {
      const ep = hashiyaVids[Math.min(haqibaState.activeHashiyaEpIdx, hashiyaVids.length - 1)] || hashiyaVids[0];
      activeYtId = ep.youtubeId;
      activeYtTitle = ep.title;
      activeExternalUrl = ep.canonicalWatchUrl || ep.url;
    } else {
      activeYtId = unit.basicYoutubeId;
      activeYtTitle = unit.basicVideoTitle || `الشرح المختصر الأساسي — الوحدة ${unit.unitNum}`;
      activeExternalUrl = unit.basicVideoUrl;
    }

    const unitVerses = (unit.verseNums || []).map(vn => d.verseByNum.get(vn)).filter(Boolean);
    const quizUrl = unit.quizFormResolvedUrl || unit.coveredByQuizFormUrl || '';

    return `
      <div class="space-y-3.5 min-w-0">
        <!-- Video Stream Mode Switcher -->
        <div class="flex items-center gap-1.5 flex-wrap">
          <button type="button" onclick="switchHaqibaVideoKind('basic')" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.activeVideoKind === 'basic' ? 'active-tab' : 'inactive-tab'}">
            الشرح المختصر الأساسي
          </button>
          ${hasExtended ? `
            <button type="button" onclick="switchHaqibaVideoKind('extended')" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.activeVideoKind === 'extended' ? 'active-tab' : 'inactive-tab'}">
              الشرح الموسّع
            </button>
          ` : ''}
          ${hasHashiya ? hashiyaVids.map((hv, hIdx) => `
            <button type="button" onclick="switchHaqibaVideoKind('hashiya', ${hIdx})" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition ${(haqibaState.activeVideoKind === 'hashiya' && haqibaState.activeHashiyaEpIdx === hIdx) ? 'active-tab' : 'inactive-tab'}">
              ★ مجلس الحاشية ${hashiyaVids.length > 1 ? `(${toArabicIndic(hIdx + 1)})` : ''}
            </button>
          `).join('') : ''}
          <button type="button" onclick="switchHaqibaVideoKind('recitation')" class="px-2.5 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.activeVideoKind === 'recitation' ? 'active-tab' : 'inactive-tab'}">
            قراءة النظم كاملاً
          </button>
        </div>

        <!-- Embedded Video Stage (Click-to-Mount or Live iframe) -->
        <div class="rounded-xl overflow-hidden border border-[var(--border)] bg-[var(--card)]">
          ${haqibaState.playerMounted && activeYtId ? `
            <div class="aspect-video w-full">
              <iframe
                class="w-full h-full border-0"
                src="https://www.youtube-nocookie.com/embed/${esc(activeYtId)}?rel=0"
                title="${esc(activeYtTitle)}"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowfullscreen
              ></iframe>
            </div>
          ` : `
            <div class="aspect-video w-full relative flex flex-col items-center justify-center p-5 text-center text-[var(--foreground)]" style="background: radial-gradient(ellipse 80% 70% at 50% 15%, color-mix(in srgb, var(--brand-turquoise-soft, #66C2BA) 16%, transparent), transparent 72%), linear-gradient(160deg, var(--card) 0%, var(--background) 58%, var(--content) 100%);">
              <div class="w-12 h-12 rounded-xl overflow-hidden border border-[#D4A347]/70 bg-[#FAF6EE] shadow-sm mb-2.5">
                <img src="${typeof window.withBuildVersion === 'function' ? window.withBuildVersion('./assets/logo-emblem.webp') : './assets/logo-emblem.webp'}" alt="" aria-hidden="true" class="w-full h-full object-cover" loading="lazy" decoding="async" />
              </div>
              <div class="text-xs font-bold text-[var(--primary)] mb-1">المشغّل المرئي المدمج — الوحدة ${toArabicIndic(unit.unitNum)} من ٣٠</div>
              <div class="text-sm sm:text-base font-extrabold max-w-lg mb-4 leading-relaxed text-[var(--foreground)]">${esc(activeYtTitle)}</div>
              <div class="flex items-center gap-2.5 flex-wrap justify-center">
                <button
                  type="button"
                  onclick="mountHaqibaVideoPlayer()"
                  class="px-5 py-2.5 rounded-xl bg-[var(--primary)] hover:opacity-95 text-[var(--primary-foreground)] text-xs sm:text-sm font-bold shadow-md transition inline-flex items-center gap-2 cursor-pointer"
                >
                  <span>▶ تشغيل المقطع داخل الصفحة</span>
                </button>
                <a
                  href="${esc(activeExternalUrl)}"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white border border-white/20 text-xs sm:text-sm font-semibold transition"
                >
                  فتح في يوتيوب ↗
                </a>
              </div>
            </div>
          `}
        </div>

        <!-- Segmented Memorization MP3 + Official Unit Quiz Row -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div class="p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="text-xs font-bold text-[var(--primary)]">مقطع الحفظ الصوتي (${esc(unit.audioTrackLabel)})</div>
              <div class="text-[11px] text-[var(--muted-foreground)]">أبيات الوحدة ${toArabicIndic(unit.unitNum)} للتكرار والحفظ (${esc(unit.audioFileSize)})</div>
            </div>
            <a
              href="${esc(unit.audioMp3DirectViewUrl || unit.audioMp3Url)}"
              target="_blank"
              rel="noopener noreferrer"
              class="px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold shrink-0 hover:opacity-90 transition"
            >
              MP3 ↗
            </a>
          </div>

          <div class="p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="text-xs font-bold text-[var(--success)]">اختبار الوحدة الإلكتروني</div>
              <div class="text-[11px] text-[var(--muted-foreground)] truncate">${esc(unit.quizFormTitle || `تمارين الوحدة ${toArabicIndic(unit.unitNum)}`)}</div>
            </div>
            ${quizUrl ? `
              <a
                href="${esc(quizUrl)}"
                target="_blank"
                rel="noopener noreferrer"
                class="px-3 py-1.5 rounded-lg tint-success border text-[var(--success)] text-xs font-bold shrink-0 hover:opacity-90 transition"
              >
                فتح الاختبار ↗
              </a>
            ` : ''}
          </div>
        </div>

        <!-- Unit's Verses Preview -->
        <div class="p-3 rounded-xl tint-primary border space-y-1.5">
          <div class="text-[11px] font-bold text-[var(--primary)]">أبيات الوحدة ${toArabicIndic(unit.unitNum)}:</div>
          <div class="space-y-1.5">
            ${unitVerses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, '', { compact: true })).join('')}
          </div>
        </div>
      </div>
    `;
  }

  function renderInstantInteractiveQuiz() {
    const d = getHaqibaData();
    const allMcqs = (d.raw.sections.theoretical_qs.questions || []).filter(q => Array.isArray(q.choices) && q.choices.length > 0);

    if (!haqibaState.quizStarted || haqibaState.quizItems.length === 0) {
      return `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-5 sm:p-6 text-center space-y-4">
          <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full tint-success border text-xs font-bold text-[var(--success)]">
            اختبار ذاتي فوري داخل الموسوعة — بدون تسجيل دخول
          </div>
          <h5 class="text-base sm:text-lg font-bold text-[var(--foreground)] m-0">
            اختبر ضبطك لمسائل «النظم الصغير من مختصر التحرير»
          </h5>
          <p class="max-w-xl mx-auto text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0">
            اختر عدد الأسئلة لبدء اختبار تفاعلي فوري من أسئلة الاختيار من متعدد المحقّقة في الحقيبة (${toArabicIndic(allMcqs.length)} سؤالاً)، مع التصحيح الآلي وبيان التعليل الأصولي من الشرح.
          </p>
          <div class="flex items-center justify-center gap-2.5 flex-wrap pt-1">
            <button type="button" onclick="startHaqibaInstantQuiz(5)" class="px-4 py-2 rounded-lg tint-primary border text-[var(--primary)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
              اختبار سريع (٥ أسئلة)
            </button>
            <button type="button" onclick="startHaqibaInstantQuiz(10)" class="px-5 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
              اختبار متوسط (١٠ أسئلة)
            </button>
            <button type="button" onclick="startHaqibaInstantQuiz(${allMcqs.length})" class="px-4 py-2 rounded-lg tint-chart1 border text-[var(--chart-1)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
              الاختبار الشامل (${toArabicIndic(allMcqs.length)} سؤالاً)
            </button>
          </div>
        </div>
      `;
    }

    const total = haqibaState.quizItems.length;
    const answeredCount = Object.keys(haqibaState.quizAnswers).length;
    let correctCount = 0;
    haqibaState.quizItems.forEach((q, idx) => {
      if (haqibaState.quizAnswers[idx] === q.correctChoiceIndex) correctCount++;
    });

    return `
      <div class="space-y-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5">
          <div class="text-xs sm:text-sm font-bold">
            ${haqibaState.quizSubmitted
              ? `<span class="text-[var(--success)]">النتيجة النهائية: ${toArabicIndic(correctCount)} من ${toArabicIndic(total)} (${toArabicIndic(Math.round((correctCount / total) * 100))}٪)</span>`
              : `تمت الإجابة عن <strong class="text-[var(--primary)]">${toArabicIndic(answeredCount)}</strong> من أصل <strong>${toArabicIndic(total)}</strong> أسئلة`}
          </div>
          <div class="flex items-center gap-2 flex-wrap">
            ${!haqibaState.quizSubmitted ? `
              <button type="button" onclick="submitHaqibaInstantQuiz()" class="px-4 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition">
                اعتماد الإجابات وإظهار النتيجة
              </button>
            ` : ''}
            <button type="button" onclick="startHaqibaInstantQuiz(${total})" class="px-3 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold hover:border-[var(--primary)] transition">
              إعادة بجولة جديدة
            </button>
            <button type="button" onclick="resetHaqibaInstantQuiz()" class="px-3 py-1.5 rounded-lg text-xs font-semibold text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
              تغيير عدد الأسئلة
            </button>
          </div>
        </div>

        <div class="space-y-3">
          ${haqibaState.quizItems.map((q, idx) => {
            const chosen = haqibaState.quizAnswers[idx];
            const showResult = haqibaState.quizSubmitted;
            return `
              <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2.5">
                <div class="flex items-center justify-between gap-2 text-xs text-[var(--muted-foreground)]">
                  <span class="font-bold text-[var(--primary)]">السؤال ${toArabicIndic(idx + 1)} • ${esc(q.lessonTitle)}</span>
                  <span>الأبيات: ${(q.verseNums || []).map(toArabicIndic).join('، ')}</span>
                </div>
                <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">${esc(q.question)}</div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
                  ${q.choices.map((ch, cIdx) => {
                    let cls = 'bg-[var(--content)] border-[var(--border)] hover:border-[var(--primary)]';
                    if (showResult) {
                      if (cIdx === q.correctChoiceIndex) {
                        cls = 'tint-success border-[var(--success)] text-[var(--success)] font-bold';
                      } else if (chosen === cIdx) {
                        cls = 'tint-error border-[var(--error)] text-[var(--error)]';
                      }
                    } else if (chosen === cIdx) {
                      cls = 'nizam-toc-active font-bold';
                    }
                    return `
                      <button
                        type="button"
                        onclick="answerHaqibaInstantQuiz(${idx}, ${cIdx})"
                        ${showResult ? 'disabled' : ''}
                        class="text-right px-3 py-2 rounded-lg border text-xs sm:text-sm transition ${cls}"
                      >
                        ${esc(ch)}
                      </button>
                    `;
                  }).join('')}
                </div>
                ${showResult ? `
                  <div class="p-3 rounded-lg tint-primary border text-xs prose-ar text-[var(--foreground)] mt-2">
                    <strong class="text-[var(--primary)]">التعليل والإجابة النموذجية:</strong> ${esc(q.modelAnswer)}
                  </div>
                ` : ''}
              </div>
            `;
          }).join('')}
        </div>
      </div>
    `;
  }

  function renderDigitalFilesAndIjazahHub(es) {
    const files = es.helperFiles || [];
    const quizzes = es.quizzesIndex || [];
    return `
      <div class="space-y-4">
        <!-- 5 Companion Files -->
        <div class="space-y-2">
          <div class="flex items-center justify-between flex-wrap gap-2">
            <h5 class="text-xs sm:text-sm font-bold text-[var(--primary)] m-0">أولاً: الملفات الرقمية المساندة للحقيبة (٥ ملفات ومجلدات رسمية)</h5>
            <button type="button" onclick="openIjazahCertificateView()" class="px-3 py-1 rounded-lg tint-warning border text-[var(--warning)] text-xs font-bold hover:opacity-90 transition">
              معاينة وطباعة منظومة الإجازة باسمك ←
            </button>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
            ${files.map(f => {
              const href = f.localPath || f.url;
              const isLocal = Boolean(f.localPath);
              const metaParts = [
                f.code ? `ملف (${f.code})` : '',
                f.bookPageCount ? `${toArabicIndic(f.bookPageCount)} ص` : (f.pageCount ? `${toArabicIndic(f.pageCount)} ص` : ''),
                f.tracksCount ? `${toArabicIndic(f.tracksCount)} مقطعاً صوتياً` : '',
                f.fileSize || ''
              ].filter(Boolean).join(' • ');
              return `
                <div class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)] flex flex-col justify-between gap-2.5">
                  <div>
                    <div class="text-[11px] font-bold text-[var(--primary)]">${esc(metaParts)}</div>
                    <div class="text-xs sm:text-sm font-bold text-[var(--foreground)] mt-0.5 leading-snug">${esc(f.title)}</div>
                  </div>
                  <div class="flex items-center gap-2 pt-1.5 border-t border-[var(--card-border)]">
                    <a
                      href="${esc(href)}"
                      ${isLocal ? 'download' : 'target="_blank" rel="noopener noreferrer"'}
                      class="px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 transition"
                    >
                      ${isLocal ? 'تحميل PDF المباشر' : 'فتح عبر قوقل درايف ↗'}
                    </a>
                    ${isLocal && f.url ? `
                      <a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer" class="text-xs font-semibold text-[var(--link)] hover:underline">
                        نسخة Drive ↗
                      </a>
                    ` : ''}
                  </div>
                </div>
              `;
            }).join('')}
          </div>
        </div>

        <!-- 20 Official Google Forms Self-Assessment Quizzes -->
        <div class="space-y-2 pt-2 border-t border-[var(--card-border)]">
          <h5 class="text-xs sm:text-sm font-bold text-[var(--success)] m-0">ثانياً: فهرس نماذج التمارين الإلكترونية الذاتية (٢٠ اختباراً رسمياً تغطي جميع الوحدات الـ ٣٠)</h5>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
            ${quizzes.map(qz => `
              <a
                href="${esc(qz.quizFormResolvedUrl || qz.quizFormUrl)}"
                target="_blank"
                rel="noopener noreferrer"
                class="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--success)] transition flex items-center justify-between gap-2 text-xs"
              >
                <div class="min-w-0">
                  <div class="font-bold text-[var(--foreground)] truncate">${toArabicIndic(qz.quizNum)}. ${esc(qz.title)}</div>
                  <div class="text-[10px] text-[var(--muted-foreground)]">الأبيات: ${toArabicIndic(qz.coveredVerseNums[0])}–${toArabicIndic(qz.coveredVerseNums[qz.coveredVerseNums.length - 1])}</div>
                </div>
                <span class="text-[var(--success)] font-bold shrink-0">↗</span>
              </a>
            `).join('')}
          </div>
        </div>
      </div>
    `;
  }

  window.toggleHaqibaServices = function (force) {
    haqibaState.servicesOpen = typeof force === 'boolean' ? force : !haqibaState.servicesOpen;
    renderElectronicServicesHub();
  };

  window.setHaqibaStudioTab = function (tab) {
    haqibaState.studioTab = tab;
    if (tab === 'units') {
      haqibaState.activeSection = 'media';
    } else if (tab === 'quiz') {
      haqibaState.activeSection = 'instant_quiz';
    } else if (tab === 'files') {
      haqibaState.activeSection = 'files';
    }
    renderEightSectionsNav();
    renderActiveHaqibaSection();
  };

  window.openHaqibaStudio = function (tab, unitNum, videoKind) {
    haqibaState.showRoadmap = false;
    haqibaState.servicesOpen = true;
    haqibaState.studioTab = tab || 'units';
    if (unitNum) haqibaState.selectedUnitNum = Number(unitNum);
    if (videoKind) {
      haqibaState.activeVideoKind = videoKind;
      haqibaState.activeHashiyaEpIdx = 0;
    }
    haqibaState.playerMounted = Boolean(videoKind);
    if (tab === 'quiz') {
      haqibaState.activeSection = 'instant_quiz';
    } else if (tab === 'files') {
      haqibaState.activeSection = 'files';
    } else {
      haqibaState.activeSection = 'media';
    }
    window.renderHaqibaTab();
    const box = document.getElementById('haqibaUnifiedWorkspace');
    if (box) box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  window.playHaqibaRecitationInStudio = function () {
    window.openHaqibaStudio('units', haqibaState.selectedUnitNum || 1, 'recitation');
  };

  window.selectHaqibaInteractiveUnit = function (unitNum, opts) {
    haqibaState.showRoadmap = false;
    haqibaState.selectedUnitNum = Number(unitNum) || 1;
    const d = getHaqibaData();
    const units = (d.raw.electronicServices && d.raw.electronicServices.interactiveUnits) || [];
    const u = units.find(x => x.unitNum === haqibaState.selectedUnitNum);
    if (haqibaState.activeVideoKind === 'hashiya' && (!u || !u.hashiyaVideos || !u.hashiyaVideos.length)) {
      haqibaState.activeVideoKind = 'basic';
    }
    if (haqibaState.activeVideoKind === 'extended' && (!u || !u.extendedYoutubeId)) {
      haqibaState.activeVideoKind = 'basic';
    }
    haqibaState.activeHashiyaEpIdx = 0;

    if (opts && opts.syncLesson && u && Array.isArray(u.lessonNums) && u.lessonNums.length) {
      const targetLessonNum = u.lessonNums[0];
      haqibaState.lessonFilter = String(targetLessonNum);
      const lObj = d.lessonByNum.get(Number(targetLessonNum));
      if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
      const sel = document.getElementById('haqibaLessonSelect');
      if (sel) sel.value = haqibaState.lessonFilter;
    }
    window.renderHaqibaTab();
  };

  window.switchHaqibaVideoKind = function (kind, epIdx) {
    haqibaState.showRoadmap = false;
    haqibaState.activeVideoKind = kind;
    haqibaState.activeHashiyaEpIdx = Number(epIdx || 0);
    haqibaState.playerMounted = true;
    haqibaState.activeSection = 'media';
    renderEightSectionsNav();
    renderActiveHaqibaSection();
  };

  window.mountHaqibaVideoPlayer = function () {
    haqibaState.playerMounted = true;
    renderActiveHaqibaSection();
  };

  window.startHaqibaInstantQuiz = function (count) {
    const d = getHaqibaData();
    const allMcqs = [...((d.raw.sections.theoretical_qs.questions || []).filter(q => Array.isArray(q.choices) && q.choices.length > 0))];
    for (let i = allMcqs.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [allMcqs[i], allMcqs[j]] = [allMcqs[j], allMcqs[i]];
    }
    const n = Math.min(Number(count) || 10, allMcqs.length);
    haqibaState.showRoadmap = false;
    haqibaState.quizStarted = true;
    haqibaState.quizModeCount = n;
    haqibaState.quizItems = allMcqs.slice(0, n);
    haqibaState.quizAnswers = {};
    haqibaState.quizSubmitted = false;
    haqibaState.activeSection = 'instant_quiz';
    renderEightSectionsNav();
    renderActiveHaqibaSection();
  };

  window.answerHaqibaInstantQuiz = function (qIdx, cIdx) {
    if (haqibaState.quizSubmitted) return;
    haqibaState.quizAnswers[qIdx] = cIdx;
    renderActiveHaqibaSection();
  };

  window.submitHaqibaInstantQuiz = function () {
    haqibaState.quizSubmitted = true;
    renderActiveHaqibaSection();
  };

  window.resetHaqibaInstantQuiz = function () {
    haqibaState.quizStarted = false;
    haqibaState.quizItems = [];
    haqibaState.quizAnswers = {};
    haqibaState.quizSubmitted = false;
    renderActiveHaqibaSection();
  };

  window.openIjazahCertificateView = function () {
    haqibaState.showRoadmap = false;
    haqibaState.activeSection = 'nazm';
    haqibaState.nazmSubView = 'ijazah_male';
    window.renderHaqibaTab();
    const secBox = document.getElementById('haqibaActiveSectionWrap');
    if (secBox) secBox.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  window.openLessonInEightSections = function (lessonNum) {
    const d = getHaqibaData();
    haqibaState.showRoadmap = false;
    haqibaState.lessonFilter = String(lessonNum);
    const lObj = d.ready ? d.lessonByNum.get(Number(lessonNum)) : null;
    if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
    const uNum = d.ready ? d.unitByLesson.get(Number(lessonNum)) : null;
    if (uNum) haqibaState.selectedUnitNum = uNum;
    const sel = document.getElementById('haqibaLessonSelect');
    if (sel) sel.value = String(lessonNum);
    if (haqibaState.activeSection === 'nazm' || haqibaState.activeSection === 'media') {
      haqibaState.activeSection = 'sharh_mazji';
    }
    window.renderHaqibaTab();
    const secBox = document.getElementById('haqibaActiveSectionWrap');
    if (secBox) secBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  // ==================== UNIFIED SINGLE-ROW LESSON TABS ====================
  const UNIFIED_TABS = [
    { key: 'nazm', label: 'الأبيات (٩٠)', match: ['nazm'] },
    { key: 'tafqir', label: 'التفقير', match: ['tafqir'] },
    { key: 'sharh_mazji', label: 'الشرح المختصر', match: ['sharh_mazji'] },
    { key: 'media', label: 'الفيديو والصوت', match: ['media'] },
    { key: 'hashiya', label: 'الحاشية', match: ['hashiya'] },
    { key: 'tashjir', label: 'التشجير التفاعلي', match: ['tashjir'] },
    { key: 'theoretical_qs', label: 'الاختبارات', match: ['theoretical_qs', 'applied_qs', 'instant_quiz', 'files'] },
    { key: 'fayd_alkhabir', label: 'فيض الخبير', match: ['fayd_alkhabir'] }
  ];

  function renderEightSectionsNav() {
    const d = getHaqibaData();
    const tablist = document.getElementById('haqibaEightSectionsGrid');
    const panel = document.getElementById('haqibaActiveSectionWrap');
    if (!tablist || !d.ready) return;

    let activeTabId = '';
    tablist.innerHTML = UNIFIED_TABS.map(tab => {
      const active = tab.match.includes(haqibaState.activeSection);
      const tabId = `haqiba-tab-${tab.key}`;
      if (active) activeTabId = tabId;
      return `
        <button
          type="button"
          id="${tabId}"
          role="tab"
          tabindex="${active ? '0' : '-1'}"
          aria-selected="${active ? 'true' : 'false'}"
          data-haqiba-tab="${esc(tab.key)}"
          onclick="selectHaqibaSection('${esc(tab.key)}', { skipScroll: true })"
          class="haqiba-unified-tab"
        >${tab.label}</button>
      `;
    }).join('');

    if (panel && activeTabId) {
      panel.setAttribute('aria-labelledby', activeTabId);
    }

    const activeBtn = tablist.querySelector('[aria-selected="true"]');
    if (activeBtn && typeof activeBtn.scrollIntoView === 'function') {
      try {
        activeBtn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      } catch (e) {}
    }
  }

  window.selectHaqibaSection = function (sectionKey, opts) {
    haqibaState.showRoadmap = false;
    haqibaState.activeSection = sectionKey || 'nazm';
    haqibaState.sectionLimit = 45;
    window.renderHaqibaTab();
    const hashable = ['nazm', 'tafqir', 'sharh_mazji', 'hashiya', 'tashjir', 'theoretical_qs', 'applied_qs', 'fayd_alkhabir'];
    if (typeof window.updateUrlHash === 'function' && (!opts || !opts.skipHash) && hashable.includes(haqibaState.activeSection)) {
      window.updateUrlHash(`haqiba/${haqibaState.activeSection}`);
    }
    if (typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }
    if (!opts || !opts.skipScroll) {
      const wrap = document.getElementById('haqibaActiveSectionWrap');
      if (wrap) wrap.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  // ==================== SHARED BAYT (VERSE) RENDERER ====================
  function renderBaytRowHtml(num, sadr, ajuz, q, options) {
    const opts = options || {};
    const hideMode = opts.allowMemoHide ? haqibaState.memoHideMode : 'none';
    const isRevealed = Boolean(haqibaState.revealedVerses[num]);
    const hideSadr = !isRevealed && (hideMode === 'sadr' || hideMode === 'both');
    const hideAjuz = !isRevealed && (hideMode === 'ajuz' || hideMode === 'both');
    const isMemo = Boolean(haqibaState.memorizedVerses[num]);

    return `
      <div id="${opts.idPrefix || 'haqiba-bayt'}-${num}" class="haqiba-bayt-row rounded-xl ${opts.compact ? 'p-2.5' : 'p-3 sm:p-3.5'} bg-[var(--content)] border border-[var(--card-border)] transition">
        <div class="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] items-center gap-2 text-center">
          <div class="matn-text ${opts.compact ? 'text-sm sm:text-base' : 'text-base sm:text-lg'} font-bold text-[var(--foreground)] md:text-left ${hideSadr ? 'blur-sm select-none cursor-pointer' : ''}" ${hideSadr ? `onclick="toggleRevealHaqibaVerse(${num})" title="اضغط لإظهار الشطر"` : ''}>
            ${hi(sadr, q)}
          </div>
          <div class="flex items-center justify-center gap-1.5">
            <span class="inline-flex items-center justify-center min-w-[2rem] h-7 px-2 rounded-md border-2 border-[var(--primary)] text-[var(--primary)] text-xs font-extrabold bg-[var(--card)]">
              ${toArabicIndic(num)}
            </span>
          </div>
          <div class="matn-text ${opts.compact ? 'text-sm sm:text-base' : 'text-base sm:text-lg'} font-bold text-[var(--foreground)] md:text-right ${hideAjuz ? 'blur-sm select-none cursor-pointer' : ''}" ${hideAjuz ? `onclick="toggleRevealHaqibaVerse(${num})" title="اضغط لإظهار الشطر"` : ''}>
            ${hi(ajuz, q)}
          </div>
        </div>
        ${opts.withActions ? `
          <div class="mt-2.5 pt-2 border-t border-[var(--card-border)] flex items-center justify-between gap-2 flex-wrap text-[11px]">
            <div class="flex items-center gap-1.5 flex-wrap text-[var(--muted-foreground)]">
              ${opts.page ? `<span class="px-1.5 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)]">ص ${toArabicIndic(opts.page)}</span>` : ''}
              ${opts.lessonNum ? `<button type="button" onclick="openVerseInSection(${num}, 'sharh_mazji')" class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-semibold hover:opacity-90">الدرس ${toArabicIndic(opts.lessonNum)}</button>` : ''}
              <button type="button" onclick="openVerseInSection(${num}, 'tafqir')" class="px-2 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)]">التفقير</button>
              <button type="button" onclick="openVerseInSection(${num}, 'tashjir')" class="px-2 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)]">التشجير</button>
              <button type="button" onclick="openVerseInSection(${num}, 'fayd_alkhabir')" class="px-2 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)]">فيض الخبير</button>
              <button type="button" onclick="playVerseMultimediaUnit(${num})" class="px-2 py-0.5 rounded tint-chart1 border text-[var(--chart-1)] font-semibold hover:opacity-90">صوت وفيديو البيت ▶</button>
            </div>
            <div class="flex items-center gap-1.5 flex-wrap">
              <button type="button" onclick="copyDeepLink('haqiba/nazm/${num}', 'البيت ${toArabicIndic(num)}')" class="card-action-icon !w-7 !h-7 text-xs" title="نسخ رابط مباشر لهذا البيت" aria-label="نسخ رابط البيت">🔗</button>
              ${hideMode !== 'none' ? `
                <button type="button" onclick="toggleRevealHaqibaVerse(${num})" class="px-2 py-0.5 rounded bg-[var(--card)] border border-[var(--border)] font-semibold">
                  ${isRevealed ? 'إخفاء للتسميع' : 'إظهار البيت'}
                </button>
              ` : ''}
              <button
                type="button"
                onclick="toggleMemorizedHaqibaVerse(${num})"
                class="px-2.5 py-0.5 rounded border font-bold transition ${isMemo ? 'tint-success text-[var(--success)]' : 'bg-[var(--card)] border-[var(--card-border)] text-[var(--muted-foreground)] hover:border-[var(--success)]'}"
              >
                ${isMemo ? '✓ محفوظ' : 'حفظتُه'}
              </button>
            </div>
          </div>
        ` : ''}
      </div>
    `;
  }

  window.toggleRevealHaqibaVerse = function (num) {
    haqibaState.revealedVerses[num] = !haqibaState.revealedVerses[num];
    renderActiveHaqibaSection();
  };

  window.toggleMemorizedHaqibaVerse = function (num) {
    if (haqibaState.memorizedVerses[num]) {
      delete haqibaState.memorizedVerses[num];
    } else {
      haqibaState.memorizedVerses[num] = true;
    }
    saveMemorized();
    renderActiveHaqibaSection();
  };

  window.setHaqibaMemoHideMode = function (mode) {
    haqibaState.memoHideMode = mode || 'none';
    haqibaState.revealedVerses = {};
    renderActiveHaqibaSection();
  };

  window.toggleHaqibaMemoBackupPanel = function (forceOpen) {
    haqibaState.memoBackupOpen = typeof forceOpen === 'boolean' ? forceOpen : !haqibaState.memoBackupOpen;
    renderActiveHaqibaSection();
  };

  window.copyHaqibaProgressCode = function () {
    const code = encodeHaqibaProgressCode();
    const cnt = getMemorizedListSorted().length;
    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(code, `تم نسخ كود التقدّم (${toArabicIndic(cnt)} بيتاً محفوظاً)`);
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(() => notify(`تم نسخ كود التقدّم (${toArabicIndic(cnt)} بيتاً)`));
    }
  };

  window.downloadHaqibaProgressJson = function () {
    const list = getMemorizedListSorted();
    const payload = {
      version: 1,
      app: 'hanbali-haqiba-nazm-progress',
      savedAt: new Date().toISOString(),
      memorizedCount: list.length,
      code: encodeHaqibaProgressCode(),
      memorizedVerses: list
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `تقدم_حفظ_النظم_الصغير_${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    notify(`تم تنزيل نسخة احتياطية JSON (${toArabicIndic(list.length)} بيتاً محفوظاً)`);
  };

  window.restoreHaqibaProgressFromCode = function () {
    const inp = document.getElementById('haqibaRestoreCodeInput');
    const val = inp ? inp.value.trim() : '';
    const decoded = decodeHaqibaProgressInput(val);
    if (!decoded) {
      notify('الكود غير صالح؛ يرجى لصق كود يبدأ بـ HNS1- أو نص JSON صحيح');
      if (inp) inp.focus();
      return;
    }
    haqibaState.memorizedVerses = decoded;
    saveMemorized();
    const cnt = getMemorizedListSorted().length;
    renderActiveHaqibaSection();
    notify(`تمت استعادة تقدّمك بنجاح: ${toArabicIndic(cnt)} بيتاً محفوظاً`);
  };

  window.restoreHaqibaProgressFromFile = function (inputEl) {
    const file = inputEl && inputEl.files && inputEl.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function (ev) {
      const decoded = decodeHaqibaProgressInput(String(ev.target.result || ''));
      if (!decoded) {
        notify('تعذّرت قراءة ملف النسخة الاحتياطية؛ تأكد أنه ملف JSON صحيح للحقيبة');
        return;
      }
      haqibaState.memorizedVerses = decoded;
      saveMemorized();
      const cnt = getMemorizedListSorted().length;
      renderActiveHaqibaSection();
      notify(`تمت استعادة تقدّمك من الملف بنجاح: ${toArabicIndic(cnt)} بيتاً محفوظاً`);
    };
    reader.readAsText(file, 'UTF-8');
    inputEl.value = '';
  };

  window.openVerseInSection = function (verseNum, sectionKey) {
    const d = getHaqibaData();
    const lNum = d.verseToLesson.get(Number(verseNum));
    const uNum = d.unitByVerse.get(Number(verseNum));
    haqibaState.showRoadmap = false;
    haqibaState.activeSection = sectionKey;
    if (uNum) haqibaState.selectedUnitNum = uNum;
    if (sectionKey !== 'fayd_alkhabir' && sectionKey !== 'tafqir' && lNum) {
      haqibaState.lessonFilter = String(lNum);
      const lObj = d.lessonByNum.get(Number(lNum));
      if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
      const sel = document.getElementById('haqibaLessonSelect');
      if (sel) sel.value = String(lNum);
    } else {
      haqibaState.lessonFilter = 'all';
      if (lNum) {
        const lObj = d.lessonByNum.get(Number(lNum));
        if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
      } else {
        haqibaState.axisFilter = 'all';
      }
      const sel = document.getElementById('haqibaLessonSelect');
      if (sel) sel.value = 'all';
    }
    haqibaState.faydUnitFilter = 'all';
    haqibaState.faydLimit = 80;
    haqibaState.sectionLimit = 250;
    window.renderHaqibaTab();
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`haqiba/${sectionKey}/${verseNum}`);
    }

    requestAnimationFrame(() => {
      let targetEl = null;
      if (sectionKey === 'tafqir') {
        targetEl = document.querySelector(`[data-verses~="${verseNum}"]`);
      } else if (sectionKey === 'fayd_alkhabir') {
        targetEl = document.querySelector(`[data-fayd-verses~="${verseNum}"]`);
      }
      const fallback = document.getElementById('haqibaActiveSectionWrap');
      const el = targetEl || fallback;
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        if (targetEl) {
          targetEl.classList.add('nizam-jump-highlight');
          setTimeout(() => targetEl.classList.remove('nizam-jump-highlight'), 2400);
        }
      }
    });
  };

  window.playVerseMultimediaUnit = function (verseNum) {
    const d = getHaqibaData();
    const uNum = d.unitByVerse.get(Number(verseNum)) || 1;
    window.openHaqibaStudio('units', uNum, 'basic');
  };

  // ==================== SECTION 1: NAZM TEXT ====================
  function renderSection1Nazm(q, qNorm) {
    const d = getHaqibaData();
    const nazm = d.raw.sections.nazm;
    const memoCount = getMemorizedListSorted().length;
    const pct = Math.round((memoCount / 90) * 100);
    const backupCode = encodeHaqibaProgressCode();

    let subBodyHtml = '';

    if (haqibaState.nazmSubView === 'matn') {
      const filteredVerses = nazm.verses.filter(v => {
        const lNum = d.verseToLesson.get(v.num);
        if (!matchesLessonAndAxis([v.num], lNum, v.axis)) return false;
        if (!qNorm) return true;
        return normAr(`${v.num} ${v.sadr} ${v.ajuz} ${v.axis}`).includes(qNorm);
      });

      // Group consecutive verses by axis
      const groups = [];
      filteredVerses.forEach(v => {
        if (!groups.length || groups[groups.length - 1].axis !== v.axis) {
          groups.push({ axis: v.axis, items: [v] });
        } else {
          groups[groups.length - 1].items.push(v);
        }
      });

      subBodyHtml = `
        <!-- Memorization & Self-Testing Bar + Backup/Restore Progress -->
        <div class="p-3.5 rounded-xl tint-primary border space-y-3">
          <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div class="space-y-1">
              <div class="text-xs sm:text-sm font-bold text-[var(--primary)]">
                مدرّب الحفظ والتسميع الذاتي للنظم الصغير: محفوظاتك <strong class="text-[var(--foreground)]">${toArabicIndic(memoCount)} / ٩٠</strong> بيتاً (${toArabicIndic(pct)}٪)
              </div>
              <div class="w-full sm:w-72 h-2 rounded-full bg-[var(--card)] overflow-hidden border border-[var(--card-border)]">
                <div class="h-full bg-[var(--success)] transition-all" style="width:${pct}%"></div>
              </div>
            </div>
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <span class="font-semibold text-[var(--muted-foreground)]">وضع التسميع:</span>
              <button type="button" onclick="setHaqibaMemoHideMode('none')" class="px-2.5 py-1 rounded-lg border font-bold ${haqibaState.memoHideMode === 'none' ? 'active-tab' : 'inactive-tab'}">إظهار الكل</button>
              <button type="button" onclick="setHaqibaMemoHideMode('ajuz')" class="px-2.5 py-1 rounded-lg border font-bold ${haqibaState.memoHideMode === 'ajuz' ? 'active-tab' : 'inactive-tab'}">إخفاء العجز</button>
              <button type="button" onclick="setHaqibaMemoHideMode('sadr')" class="px-2.5 py-1 rounded-lg border font-bold ${haqibaState.memoHideMode === 'sadr' ? 'active-tab' : 'inactive-tab'}">إخفاء الصدر</button>
              <button type="button" onclick="setHaqibaMemoHideMode('both')" class="px-2.5 py-1 rounded-lg border font-bold ${haqibaState.memoHideMode === 'both' ? 'active-tab' : 'inactive-tab'}">إخفاء البيت كاملاً</button>
              <button
                id="haqibaMemoBackupToggleBtn"
                type="button"
                onclick="toggleHaqibaMemoBackupPanel()"
                aria-expanded="${haqibaState.memoBackupOpen ? 'true' : 'false'}"
                class="px-2.5 py-1 rounded-lg border font-bold transition ${haqibaState.memoBackupOpen ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]' : 'bg-[var(--card)] border-[var(--border)] text-[var(--foreground)] hover:border-[var(--primary)]'}"
                title="حفظ نسخة احتياطية من تقدّم الحفظ أو استعادتها على جهاز آخر"
              >💾 حفظ / استعادة تقدّمي</button>
            </div>
          </div>

          ${haqibaState.memoBackupOpen ? `
            <div id="haqibaMemoBackupPanel" class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-3 text-xs">
              <div class="flex items-center justify-between gap-2 pb-2 border-b border-[var(--card-border)]">
                <div class="font-bold text-[var(--primary)]">حفظ نسخة احتياطية من تقدّمي / استعادة تقدّمي</div>
                <button type="button" onclick="toggleHaqibaMemoBackupPanel(false)" class="text-[var(--muted-foreground)] hover:text-[var(--foreground)] font-bold">إغلاق ✕</button>
              </div>
              <p class="text-[var(--muted-foreground)] m-0 leading-relaxed">
                احتفظ بكود التقدّم القصير أو نزّل ملف JSON صغيراً حتى لا يضيع حفظك عند تغيير الجهاز أو مسح بيانات المتصفح.
              </p>

              <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                <!-- Export / Backup -->
                <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-2">
                  <div class="font-bold text-[var(--foreground)]">1. حفظ نسخة احتياطية (تصدير):</div>
                  <div class="flex items-center gap-1.5">
                    <input
                      id="haqibaBackupCodeOutput"
                      type="text"
                      readonly
                      dir="ltr"
                      value="${esc(backupCode)}"
                      class="flex-1 min-w-0 px-2.5 py-1.5 rounded-md bg-[var(--card)] border border-[var(--border)] font-mono text-xs text-[var(--foreground)]"
                    />
                    <button type="button" onclick="copyHaqibaProgressCode()" class="px-2.5 py-1.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-bold hover:opacity-90 shrink-0 transition">
                      نسخ الكود
                    </button>
                  </div>
                  <button type="button" onclick="downloadHaqibaProgressJson()" class="w-full px-3 py-1.5 rounded-md bg-[var(--card)] border border-[var(--border)] font-semibold hover:border-[var(--primary)] transition">
                    ⬇ تنزيل نسخة احتياطية (ملف JSON صغير)
                  </button>
                </div>

                <!-- Import / Restore -->
                <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-2">
                  <div class="font-bold text-[var(--foreground)]">2. استعادة تقدّمي (استيراد):</div>
                  <div class="flex items-center gap-1.5">
                    <input
                      id="haqibaRestoreCodeInput"
                      type="text"
                      dir="ltr"
                      placeholder="الصق كود HNS1-... هنا"
                      class="flex-1 min-w-0 px-2.5 py-1.5 rounded-md bg-[var(--card)] border border-[var(--border)] font-mono text-xs text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
                    />
                    <button type="button" onclick="restoreHaqibaProgressFromCode()" class="px-2.5 py-1.5 rounded-md tint-success border text-[var(--success)] font-bold hover:opacity-90 shrink-0 transition">
                      استعادة
                    </button>
                  </div>
                  <label class="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md bg-[var(--card)] border border-[var(--border)] font-semibold hover:border-[var(--primary)] cursor-pointer transition">
                    <span>⬆ استعادة من ملف JSON</span>
                    <input type="file" accept=".json,application/json" onchange="restoreHaqibaProgressFromFile(this)" class="hidden" />
                  </label>
                </div>
              </div>
            </div>
          ` : ''}
        </div>

        ${groups.length === 0 ? renderEmptyFilteredState() : groups.map(g => `
          <div class="space-y-2.5">
            <div class="flex items-center justify-between gap-2 px-3 py-1.5 rounded-lg bg-[var(--secondary)] text-[var(--secondary-foreground)] text-xs font-bold">
              <span>${esc(g.axis)}</span>
              <span>الأبيات ${toArabicIndic(g.items[0].num)}–${toArabicIndic(g.items[g.items.length - 1].num)}</span>
            </div>
            <div class="space-y-2">
              ${g.items.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, q, {
                allowMemoHide: true,
                withActions: true,
                page: v.bookPage,
                lessonNum: d.verseToLesson.get(v.num),
                idPrefix: 'haqiba-verse-card'
              })).join('')}
            </div>
          </div>
        `).join('')}
      `;
    } else if (haqibaState.nazmSubView === 'intro_poem') {
      const ip = nazm.introPoem;
      subBodyHtml = `
        <div class="p-4 rounded-xl bg-[var(--content)] border border-[var(--card-border)] space-y-3">
          <div class="flex items-center justify-between flex-wrap gap-2 pb-2 border-b border-[var(--card-border)]">
            <h4 class="text-sm sm:text-base font-bold text-[var(--primary)] m-0">${esc(ip.title)} (${toArabicIndic(ip.verses.length)} بيتاً)</h4>
            <span class="text-xs text-[var(--muted-foreground)]">ص ${toArabicIndic(ip.bookPageStart)}–${toArabicIndic(ip.bookPageEnd)} • ${esc(ip.location)} (${esc(ip.date)})</span>
          </div>
          <div class="space-y-2">
            ${ip.verses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, q, { page: v.bookPage, idPrefix: 'haqiba-intro-v' })).join('')}
          </div>
        </div>
      `;
    } else {
      const isFemale = haqibaState.nazmSubView === 'ijazah_female';
      const ij = isFemale ? nazm.ijazah.female : nazm.ijazah.male;
      const recipientPlaceholder = isFemale ? 'فلانة بنت فلان الحنبلية' : 'فلان بن فلان الحنبلي';
      subBodyHtml = `
        <div class="space-y-4">
          <!-- Interactive Recipient Customizer & Print Bar -->
          <div class="p-3.5 rounded-xl tint-warning border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div class="flex items-center gap-2 flex-1">
              <label for="haqibaIjazahNameInput" class="text-xs font-bold text-[var(--warning)] whitespace-nowrap">
                ${isFemale ? 'اسم المُجازَة:' : 'اسم المُجاز:'}
              </label>
              <input
                id="haqibaIjazahNameInput"
                type="text"
                value="${esc(haqibaState.ijazahRecipientName)}"
                oninput="updateHaqibaIjazahName(this.value)"
                placeholder="اكتب الاسم هنا لمعاينة رقّ الإجازة (${recipientPlaceholder})..."
                class="w-full sm:max-w-xs px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs sm:text-sm text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              />
            </div>
            <button
              type="button"
              onclick="printHaqibaIjazahSheet()"
              class="px-4 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition self-start sm:self-auto"
            >
              طباعة رقّ منظومة الإجازة 🖨
            </button>
          </div>

          <!-- Ornamental Ijazah Sheet -->
          <div id="haqibaPrintableIjazah" class="rounded-2xl bg-[var(--card)] border-2 border-[var(--primary)] p-5 sm:p-8 space-y-5 shadow-sm">
            <div class="text-center space-y-2 pb-4 border-b border-[var(--card-border)]">
              <div class="matn-text text-lg sm:text-xl text-[var(--primary)] font-bold">بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ</div>
              <h4 class="matn-text text-xl sm:text-2xl font-extrabold text-[var(--foreground)] m-0">
                إِجَازَةُ النَّظْمِ الصَّغِيرِ مِنْ مُخْتَصَرِ التَّحْرِيرِ
              </h4>
              <div class="text-xs text-[var(--muted-foreground)]">
                (${isFemale ? 'صيغة إجازة الطالبات — ص ٤٣٣–٤٣٥ من الحقيبة' : 'صيغة إجازة الطلاب — ص ٤٣٠–٤٣٢ من الحقيبة'})
              </div>
              <div class="pt-2 inline-flex items-center gap-2 px-5 py-2 rounded-xl tint-primary border text-sm sm:text-base">
                <span class="font-bold text-[var(--muted-foreground)]">${isFemale ? 'اسْمُ المُجَازَة:' : 'اسْمُ المُجَاز:'}</span>
                <strong id="haqibaIjazahNamePreview" class="matn-text text-lg text-[var(--primary)]">
                  ${esc(haqibaState.ijazahRecipientName.trim() || '....................................................')}
                </strong>
              </div>
            </div>

            <div class="space-y-2">
              ${ij.verses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, q, { compact: true, idPrefix: 'haqiba-ijazah-v' })).join('')}
            </div>

            <div class="pt-4 border-t border-[var(--card-border)] flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-[var(--muted-foreground)]">
              <div>نظم وإجازة: <strong class="text-[var(--foreground)]">د. عامر بن محمد فداء بهجت</strong> (بشرطها المذكور في الأبيات ١٠–١٤ عند شيوخ العلم المهرة)</div>
              <div>${esc(ij.location)} — ${esc(ij.date)}</div>
            </div>
          </div>
        </div>
      `;
    }

    return `
      <div class="space-y-4">
        <!-- Sub-view Switcher inside Section 1 -->
        <div class="flex items-center justify-between flex-wrap gap-2 pb-2 border-b border-[var(--card-border)]">
          <div class="flex items-center gap-1.5 flex-wrap">
            <button type="button" onclick="setHaqibaNazmSubView('matn')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.nazmSubView === 'matn' ? 'active-tab' : 'inactive-tab'}">
              متن النظم الصغير (٩٠ بيتاً • ص ١٣–١٨)
            </button>
            <button type="button" onclick="setHaqibaNazmSubView('intro_poem')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.nazmSubView === 'intro_poem' ? 'active-tab' : 'inactive-tab'}">
              منظومة مقدمة الحقيبة (٢١ بيتاً • ص ٩–١٠)
            </button>
            <button type="button" onclick="setHaqibaNazmSubView('ijazah_male')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.nazmSubView === 'ijazah_male' ? 'active-tab' : 'inactive-tab'}">
              منظومة إجازة المُجاز (٢٧ بيتاً • ص ٤٣٠–٤٣٢)
            </button>
            <button type="button" onclick="setHaqibaNazmSubView('ijazah_female')" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${haqibaState.nazmSubView === 'ijazah_female' ? 'active-tab' : 'inactive-tab'}">
              منظومة إجازة المُجازة (٢٧ بيتاً • ص ٤٣٣–٤٣٥)
            </button>
          </div>
        </div>
        ${subBodyHtml}
      </div>
    `;
  }

  window.setHaqibaNazmSubView = function (view) {
    haqibaState.nazmSubView = view || 'matn';
    renderActiveHaqibaSection();
  };

  window.updateHaqibaIjazahName = function (val) {
    haqibaState.ijazahRecipientName = String(val || '');
    const el = document.getElementById('haqibaIjazahNamePreview');
    if (el) {
      el.textContent = haqibaState.ijazahRecipientName.trim() || '....................................................';
    }
  };

  window.printHaqibaIjazahSheet = function () {
    const sheet = document.getElementById('haqibaPrintableIjazah');
    if (!sheet) return;
    const win = window.open('', '_blank', 'width=900,height=950');
    if (!win) {
      window.print();
      return;
    }
    win.document.write(`<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8"/><title>إجازة النظم الصغير من مختصر التحرير</title>
      <link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Noto+Naskh+Arabic:wght@400;700&display=swap" rel="stylesheet"/>
      <style>
        body{font-family:"Amiri",serif;padding:24px;color:#2B231A;background:#FAF6EE;direction:rtl;}
        .box{border:3px double #D4A347;background:#FAF6EE;border-radius:16px;padding:28px;max-width:780px;margin:0 auto;}
        h1,h2,h4{margin:6px 0;text-align:center;color:#347E78;}
        .haqiba-bayt-row{padding:5px 0;border-bottom:1px dashed #E5D1A8;display:flex;justify-content:space-between;gap:16px;font-size:18px;font-weight:700;}
        @media print{body{padding:0;background:#fff;}}
      </style></head><body><div class="box">${sheet.innerHTML}</div><script>setTimeout(()=>window.print(),450);<\/script></body></html>`);
    win.document.close();
  };

  // ==================== SECTION 2: TAFQIR ====================
  function renderSection2Tafqir(q, qNorm) {
    const d = getHaqibaData();
    const blocks = (d.raw.sections.tafqir.blocks || []).filter(b => {
      if (!matchesLessonAndAxis(b.verseNums, null, b.axis)) return false;
      if (!qNorm) return true;
      const itemsTxt = (b.items || []).map(it => `${it.text} ${(it.subItems || []).map(s => s.text).join(' ')}`).join(' ');
      return normAr(`${b.id} ${b.headText} ${itemsTxt} ${b.axis}`).includes(qNorm);
    });

    if (!blocks.length) return renderEmptyFilteredState();

    return `
      <div class="space-y-3">
        <div class="p-3 rounded-xl tint-primary border text-xs prose-ar text-[var(--foreground)]">
          <strong class="text-[var(--primary)]">منهج التفقير الذاتي:</strong> فكّك المؤلف أبيات النظم الصغير الـ ٩٠ إلى <strong>٧٦ فقرة مترابطة</strong> دون زيادة لفظٍ خارجيٍّ واحدٍ على كلمات النظم، بحيث يشرح النظمُ نفسَه بنفسِه عبر التقسيم والترقيم البصري.
        </div>
        <div class="grid grid-cols-1 gap-3">
          ${blocks.map(b => {
            const vTag = (b.verseNums || []).join(' ');
            const vLabel = b.verseNums && b.verseNums.length
              ? (b.verseNums.length === 1 ? `البيت ${toArabicIndic(b.verseNums[0])}` : `الأبيات ${toArabicIndic(b.verseNums[0])}–${toArabicIndic(b.verseNums[b.verseNums.length - 1])}`)
              : '';
            return `
              <article data-verses="${esc(vTag)}" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2.5 hover:border-[var(--primary)] transition">
                <div class="flex items-center justify-between gap-2 flex-wrap pb-2 border-b border-[var(--card-border)] text-xs">
                  <div class="flex items-center gap-1.5 flex-wrap">
                    <span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-extrabold">[${esc(b.marker || toArabicIndic(b.id))}]</span>
                    ${vLabel ? `<button type="button" onclick="jumpToHaqibaVerse(${b.verseNums[0]}, 'nazm')" class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-bold hover:opacity-90">${vLabel}</button>` : ''}
                    <span class="text-[var(--muted-foreground)]">${esc(b.axis || '')}</span>
                  </div>
                  <div class="flex items-center gap-1.5">
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[11px] text-[var(--muted-foreground)]">ص ${toArabicIndic(b.bookPage)}</span>
                    ${b.verseNums && b.verseNums[0] ? `<button type="button" onclick="openVerseInSection(${b.verseNums[0]}, 'sharh_mazji')" class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-semibold hover:border-[var(--primary)]">الشرح المزجي ←</button>` : ''}
                  </div>
                </div>

                ${b.headText ? `<div class="matn-text text-base sm:text-lg font-bold text-[var(--foreground)]">${hi(b.headText, q)}</div>` : ''}

                ${Array.isArray(b.items) && b.items.length > 0 ? `
                  <ul class="m-0 pr-4 sm:pr-6 space-y-1.5 list-none border-r-2 border-[var(--primary)]/35">
                    ${b.items.map(it => `
                      <li class="space-y-1">
                        <div class="matn-text text-sm sm:text-base font-semibold text-[var(--foreground)] flex items-baseline gap-2">
                          ${it.marker ? `<span class="text-xs font-extrabold text-[var(--primary)] shrink-0">${esc(it.marker)}</span>` : ''}
                          <span>${hi(it.text || '', q)}</span>
                        </div>
                        ${Array.isArray(it.subItems) && it.subItems.length > 0 ? `
                          <ul class="m-0 pr-5 space-y-1 list-none border-r border-[var(--border)]">
                            ${it.subItems.map(sub => `
                              <li class="matn-text text-sm text-[var(--foreground)] flex items-baseline gap-2">
                                ${sub.marker ? `<span class="text-[11px] font-bold text-[var(--chart-2)] shrink-0">${esc(sub.marker)}</span>` : ''}
                                <span>${hi(sub.text || '', q)}</span>
                              </li>
                            `).join('')}
                          </ul>
                        ` : ''}
                      </li>
                    `).join('')}
                  </ul>
                ` : ''}
              </article>
            `;
          }).join('')}
        </div>
      </div>
    `;
  }

  // ==================== SECTION 3: SHARH MAZJI (26 LESSONS) ====================
  function renderSection3SharhMazji(q, qNorm) {
    const d = getHaqibaData();
    const lessons = (d.raw.sections.sharh_mazji.lessons || []).filter(l => {
      if (!matchesLessonAndAxis(l.verseNums, l.lessonNum, l.axis)) return false;
      if (!qNorm) return true;
      const segBlob = (l.segments || []).map(s => `${s.sideHeading || ''} ${s.text}`).join(' ');
      return normAr(`${l.lessonTitle} ${l.topicTitle} ${l.axis} ${segBlob} ${l.colophon || ''}`).includes(qNorm);
    });

    if (!lessons.length) return renderEmptyFilteredState();

    return `
      <div class="space-y-4">
        <div class="p-3 rounded-xl tint-chart2 border text-xs prose-ar text-[var(--foreground)]">
          <strong class="text-[var(--chart-2)]">تمييز بصري للمتن الممزوج:</strong> مُيِّزت ألفاظ النظم المحصورة بين القوسين <span class="haqiba-matn-inline">(هكذا)</span> بلونٍ وخطٍّ بارزٍ داخل عبارة الشرح المزجي المختصر، مع إثبات العناوين الجانبية كما في هامش الحقيبة المطبوعة عبر الدروس الـ ٢٦.
        </div>

        ${lessons.map(l => {
          const lVerses = (l.verseNums || []).map(vn => d.verseByNum.get(vn)).filter(Boolean);
          const uNum = d.unitByLesson.get(l.lessonNum) || 1;
          return `
            <article id="haqiba-lesson-${l.lessonNum}" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-4">
              <!-- Lesson Header -->
              <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5 pb-3 border-b border-[var(--card-border)]">
                <div class="space-y-1">
                  <div class="flex items-center gap-1.5 flex-wrap text-xs">
                    <span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">${esc(l.lessonTitle)}</span>
                    <span class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-semibold">${esc(l.axis)}</span>
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">الأبيات ${toArabicIndic(l.verseNums[0])}–${toArabicIndic(l.verseNums[l.verseNums.length - 1])}</span>
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(l.bookPageStart)}–${toArabicIndic(l.bookPageEnd)}</span>
                  </div>
                  <h4 class="text-sm sm:text-base font-bold text-[var(--foreground)] m-0">${hi(l.topicTitle, q)}</h4>
                </div>
                <div class="flex items-center gap-1.5 flex-wrap text-xs">
                  <button type="button" onclick="jumpLessonToSection(${l.lessonNum}, 'tashjir')" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] font-semibold hover:border-[var(--primary)]">التشجير</button>
                  <button type="button" onclick="jumpLessonToSection(${l.lessonNum}, 'hashiya')" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] font-semibold hover:border-[var(--primary)]">الحاشية التطبيقية</button>
                  <button type="button" onclick="jumpLessonToSection(${l.lessonNum}, 'theoretical_qs')" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] font-semibold hover:border-[var(--primary)]">الأسئلة النظرية</button>
                  <button type="button" onclick="jumpLessonToSection(${l.lessonNum}, 'applied_qs')" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] font-semibold hover:border-[var(--primary)]">الأسئلة التطبيقية</button>
                  <button type="button" onclick="openHaqibaStudio('units', ${uNum}, 'basic')" class="px-2.5 py-1 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90">فيديو وصوت الدرس ▶</button>
                  <button type="button" onclick="openSuggestionForHaqiba('${esc(l.lessonTitle + ': ' + l.topicTitle)}', 'حقيبة النظم الصغير — ${esc(l.lessonTitle)}: ${esc(l.topicTitle)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذا الدرس" aria-label="إرسال ملاحظة">💬</button>
                </div>
              </div>

              <!-- Lesson Verses Box -->
              ${lVerses.length ? `
                <div class="p-3 rounded-xl tint-primary border space-y-1.5">
                  <div class="text-[11px] font-bold text-[var(--primary)]">أبيات ${esc(l.lessonTitle)}:</div>
                  ${lVerses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, q, { compact: true })).join('')}
                </div>
              ` : ''}

              <!-- Mixed Sharh Segments with Marginal Headings -->
              <div class="space-y-3">
                ${(l.segments || []).map(seg => `
                  <div class="grid grid-cols-1 md:grid-cols-[165px_1fr] gap-2.5 items-start p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)]">
                    <div class="flex md:flex-col items-center md:items-start justify-between gap-1.5">
                      ${seg.sideHeading ? `
                        <span class="px-2.5 py-1 rounded-lg tint-primary border text-xs font-bold text-[var(--primary)] leading-snug">
                          ${hi(seg.sideHeading, q)}
                        </span>
                      ` : `<span class="text-[11px] font-semibold text-[var(--muted-foreground)]">تتمة الشرح</span>`}
                      <span class="text-[10px] text-[var(--muted-foreground)]">ص ${toArabicIndic(seg.bookPage)}</span>
                    </div>
                    <p class="nizam-sharh-text text-sm sm:text-[0.98rem] m-0 leading-loose">
                      ${formatMixedSharhHtml(seg.text, q)}
                    </p>
                  </div>
                `).join('')}
              </div>

              ${l.colophon ? `
                <div class="p-3.5 rounded-xl tint-success border text-xs sm:text-sm prose-ar text-center font-semibold text-[var(--foreground)]">
                  ${hi(l.colophon, q)}
                </div>
              ` : ''}
            </article>
          `;
        }).join('')}
      </div>
    `;
  }

  window.jumpLessonToSection = function (lessonNum, sectionKey) {
    const d = getHaqibaData();
    haqibaState.showRoadmap = false;
    haqibaState.lessonFilter = String(lessonNum);
    const lObj = d.ready ? d.lessonByNum.get(Number(lessonNum)) : null;
    if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
    const uNum = d.ready ? d.unitByLesson.get(Number(lessonNum)) : null;
    if (uNum) haqibaState.selectedUnitNum = uNum;
    const sel = document.getElementById('haqibaLessonSelect');
    if (sel) sel.value = String(lessonNum);
    window.selectHaqibaSection(sectionKey);
  };

  // ==================== SECTION 4: HASHIYA TATBIQIYYA ====================
  function renderSection4Hashiya(q, qNorm) {
    const d = getHaqibaData();
    const hash = d.raw.sections.hashiya;
    const intro = hash.methodologyIntro;

    const entries = (hash.entries || []).filter(e => {
      if (!matchesLessonAndAxis(e.verseNums, e.lessonNum, null)) return false;
      if (!qNorm) return true;
      return normAr(`${e.lessonTitle} ${e.targetPhrase} ${e.usulTopic} ${e.fiqhExample || ''} ${e.text}`).includes(qNorm);
    });

    const visible = entries.slice(0, haqibaState.sectionLimit);
    const remaining = entries.length - visible.length;

    return `
      <div class="space-y-4">
        <!-- Methodological Introduction of the Hashiya (Lesson 1, pp. 41-43) -->
        <div class="rounded-xl tint-chart3 border p-4 space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <div class="text-xs font-bold text-[var(--chart-3)]">المدخل التأسيسي للحاشية التطبيقية (الدرس الأول • ص ٤١–٤٣)</div>
              <h4 class="text-sm sm:text-base font-bold text-[var(--foreground)] m-0 mt-0.5">${esc(intro.title)}</h4>
            </div>
            <button
              type="button"
              onclick="toggleHaqibaHashiyaIntro()"
              class="px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold hover:border-[var(--primary)] self-start sm:self-auto transition"
            >
              ${haqibaState.hashiyaIntroOpen ? 'إخفاء نص مقدمة الحاشية' : 'قراءة مقدمة الحاشية كاملةً'}
            </button>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div class="p-3 rounded-lg bg-[var(--card)] border border-[var(--card-border)] space-y-1.5">
              <div class="font-bold text-[var(--primary)]">الأسباب الثلاثة لاختيار فقه المرأة مجالاً للتمثيل:</div>
              <ol class="m-0 pr-4 space-y-1 prose-ar text-[var(--muted-foreground)]">
                ${(intro.threeReasons || []).map(r => `<li>${esc(typeof r === 'string' ? r : (r.summary || r.title || r.text || JSON.stringify(r)))}</li>`).join('')}
              </ol>
            </div>
            <div class="p-3 rounded-lg bg-[var(--card)] border border-[var(--card-border)] space-y-1.5">
              <div class="font-bold text-[var(--chart-1)]">المقدمات الثلاث لبناء الاجتهاد الفقهي على الأصول:</div>
              <ol class="m-0 pr-4 space-y-1 prose-ar text-[var(--muted-foreground)]">
                ${(intro.threePremises || []).map(p => `<li>${esc(typeof p === 'string' ? p : (p.summary || p.title || p.text || JSON.stringify(p)))}</li>`).join('')}
              </ol>
            </div>
          </div>

          ${haqibaState.hashiyaIntroOpen ? `
            <div class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--card-border)] space-y-2 text-xs sm:text-sm prose-ar text-[var(--foreground)]">
              ${String(intro.fullText || '').split(/\n+/).filter(Boolean).map(p => `<p class="m-0 leading-relaxed">${esc(p)}</p>`).join('')}
            </div>
          ` : ''}
        </div>

        <div class="text-xs text-[var(--muted-foreground)] px-1">
          يعرض <strong class="text-[var(--foreground)]">${toArabicIndic(visible.length)}</strong> من أصل <strong class="text-[var(--primary)]">${toArabicIndic(entries.length)}</strong> حاشية تطبيقية مطابقة (الإجمالي مع المقدمة: ١٩٩ حاشية)
        </div>

        ${visible.length === 0 ? renderEmptyFilteredState() : `
          <div class="space-y-3">
            ${visible.map(e => `
              <article class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-3 hover:border-[var(--primary)] transition">
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-2.5 border-b border-[var(--card-border)] text-xs">
                  <div class="flex items-center gap-1.5 flex-wrap">
                    <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-bold">#${toArabicIndic(e.id)}</span>
                    <span class="px-2.5 py-0.5 rounded-full tint-chart3 border text-[var(--chart-3)] font-bold">${esc(e.lessonTitle)} • حاشية (${esc(e.footnoteNumInPage)})</span>
                    ${e.verseNums && e.verseNums.length ? `<span class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-semibold">الأبيات: ${e.verseNums.map(toArabicIndic).join('، ')}</span>` : ''}
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(e.bookPage)}</span>
                  </div>
                  <button type="button" onclick="jumpLessonToSection(${e.lessonNum}, 'sharh_mazji')" class="text-xs font-semibold text-[var(--link)] hover:underline self-start sm:self-auto">
                    العودة لشرح الدرس ←
                  </button>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                  <div class="p-2.5 rounded-lg bg-[var(--content)] border border-[var(--card-border)]">
                    <span class="font-bold text-[var(--primary)]">الموضع في الشرح:</span>
                    <span class="font-semibold text-[var(--foreground)]"> ${hi(e.targetPhrase || '', q)}</span>
                  </div>
                  <div class="p-2.5 rounded-lg tint-primary border">
                    <span class="font-bold text-[var(--primary)]">القاعدة الأصولية:</span>
                    <span class="font-semibold text-[var(--foreground)]"> ${hi(e.usulTopic || '', q)}</span>
                  </div>
                </div>

                ${e.fiqhExample ? `
                  <div class="text-xs font-semibold text-[var(--success)] px-1">
                    الفرع التطبيقي: ${hi(e.fiqhExample, q)}
                  </div>
                ` : ''}

                <div class="space-y-2 nizam-sharh-text text-sm sm:text-[0.96rem]">
                  ${String(e.text || '').split(/\n+/).filter(Boolean).map(p => `<p class="m-0 leading-loose">${hi(p, q)}</p>`).join('')}
                </div>

                ${e.table && Array.isArray(e.table.rows) ? `
                  <div class="overflow-x-auto pt-1">
                    <table class="w-full text-xs sm:text-sm border-collapse border border-[var(--border)] rounded-lg overflow-hidden">
                      ${Array.isArray(e.table.headers) ? `
                        <thead>
                          <tr class="bg-[var(--content)] border-b border-[var(--border)]">
                            ${e.table.headers.map(h => `<th class="p-2.5 text-right font-bold text-[var(--primary)] border-l border-[var(--card-border)]">${esc(h)}</th>`).join('')}
                          </tr>
                        </thead>
                      ` : ''}
                      <tbody class="divide-y divide-[var(--card-border)]">
                        ${e.table.rows.map(row => `
                          <tr>
                            ${row.map((cell, ci) => `<td class="p-2.5 ${ci === 0 ? 'font-bold bg-[var(--content)]/50 w-28' : ''} border-l border-[var(--card-border)]">${hi(cell, q)}</td>`).join('')}
                          </tr>
                        `).join('')}
                      </tbody>
                    </table>
                  </div>
                ` : ''}
              </article>
            `).join('')}
          </div>
        `}

        ${renderLoadMoreBar(remaining, entries.length)}
      </div>
    `;
  }

  window.toggleHaqibaHashiyaIntro = function () {
    haqibaState.hashiyaIntroOpen = !haqibaState.hashiyaIntroOpen;
    renderActiveHaqibaSection();
  };

  // ==================== SECTION 5: TASHJIR (INTERACTIVE CONCEPT TREES) ====================
  function renderTreeNodeRecursive(node, pathKey, depth, q) {
    const kids = Array.isArray(node.children) ? node.children : [];
    const hasKids = kids.length > 0;
    const isCollapsed = Boolean(haqibaState.collapsedTreeNodes[pathKey]);

    const depthColors = [
      'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] font-extrabold shadow-sm',
      'tint-primary border text-[var(--foreground)] font-bold',
      'tint-chart2 border text-[var(--foreground)] font-semibold',
      'bg-[var(--card)] border-[var(--border)] text-[var(--foreground)] font-medium'
    ];
    const boxCls = depthColors[Math.min(depth, depthColors.length - 1)];

    return `
      <div class="haqiba-tree-branch">
        <div class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs sm:text-sm ${boxCls}">
          <span>${hi(node.label || '', q)}</span>
          ${hasKids ? `
            <button
              type="button"
              onclick="toggleHaqibaTreeNode('${esc(pathKey)}')"
              class="w-5 h-5 rounded-md bg-black/10 hover:bg-black/20 inline-flex items-center justify-center text-[11px] font-bold shrink-0 transition"
              title="${isCollapsed ? 'فتح التفرعات' : 'طي التفرعات'}"
            >${isCollapsed ? '+' : '−'}</button>
          ` : ''}
        </div>
        ${hasKids && !isCollapsed ? `
          <div class="haqiba-tree-children mr-4 sm:mr-6 mt-2 pr-3.5 sm:pr-4 border-r-2 border-[var(--primary)]/40 space-y-2">
            ${kids.map((child, idx) => renderTreeNodeRecursive(child, `${pathKey}-${idx}`, depth + 1, q)).join('')}
          </div>
        ` : ''}
      </div>
    `;
  }

  function flattenTreeText(node) {
    if (!node) return '';
    return `${node.label || ''} ${(node.children || []).map(flattenTreeText).join(' ')}`;
  }

  function renderSection5Tashjir(q, qNorm) {
    const d = getHaqibaData();
    const trees = (d.raw.sections.tashjir.trees || []).filter(t => {
      if (!matchesLessonAndAxis(t.verseNums, t.lessonNum, t.axis)) return false;
      if (!qNorm) return true;
      const nodesBlob = (t.roots || []).map(flattenTreeText).join(' ');
      return normAr(`${t.lessonTitle} ${t.title} ${t.axis} ${nodesBlob}`).includes(qNorm);
    });

    if (!trees.length) return renderEmptyFilteredState();

    return `
      <div class="space-y-4">
        <div class="p-3 rounded-xl tint-primary border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs">
          <span class="prose-ar text-[var(--foreground)]">
            <strong class="text-[var(--primary)]">الخرائط الشجرية التفاعلية (٢٨ لوحة • ٣٣٤ عقدة):</strong> محوّلة بالكامل من رسوم الحقيبة المطبوعة إلى مشجّرات تفاعلية قابلة للطي والفتح والبحث الفوري.
          </span>
          <div class="flex items-center gap-1.5 shrink-0">
            <button type="button" onclick="expandAllHaqibaTrees()" class="px-2.5 py-1 rounded-lg bg-[var(--card)] border border-[var(--border)] font-bold hover:border-[var(--primary)]">فتح جميع الفروع</button>
          </div>
        </div>

        <div class="grid grid-cols-1 gap-4">
          ${trees.map(t => `
            <article class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-3.5 hover:border-[var(--primary)] transition">
              <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-2.5 border-b border-[var(--card-border)]">
                <div class="space-y-0.5">
                  <div class="flex items-center gap-1.5 flex-wrap text-xs">
                    <span class="px-2.5 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">${esc(t.lessonTitle)}</span>
                    ${t.kind === 'footnote_tree' ? `<span class="px-2 py-0.5 rounded tint-chart3 border text-[var(--chart-3)] font-semibold">تشجير منهجي في الحاشية</span>` : `<span class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-semibold">${esc(t.axis)}</span>`}
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">الأبيات: ${(t.verseNums || []).map(toArabicIndic).join('، ')}</span>
                    <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(t.bookPage)}</span>
                  </div>
                  <h4 class="text-sm sm:text-base font-bold text-[var(--foreground)] m-0 pt-1">${hi(t.title, q)}</h4>
                </div>
                <button type="button" onclick="jumpLessonToSection(${t.lessonNum}, 'sharh_mazji')" class="px-3 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] text-xs font-semibold hover:border-[var(--primary)] self-start sm:self-auto">
                  فتح شرح الدرس ←
                </button>
              </div>

              <div class="p-3.5 sm:p-4 rounded-xl bg-[var(--content)] border border-[var(--card-border)] space-y-4 overflow-x-auto">
                ${(t.roots || []).map((root, rIdx) => renderTreeNodeRecursive(root, `t${t.id}-r${rIdx}`, 0, q)).join('<hr class="border-[var(--card-border)]"/>')}
              </div>
            </article>
          `).join('')}
        </div>
      </div>
    `;
  }

  window.toggleHaqibaTreeNode = function (key) {
    haqibaState.collapsedTreeNodes[key] = !haqibaState.collapsedTreeNodes[key];
    renderActiveHaqibaSection();
  };

  window.expandAllHaqibaTrees = function () {
    haqibaState.collapsedTreeNodes = {};
    renderActiveHaqibaSection();
  };

  // ==================== SECTION 6: THEORETICAL QUESTIONS ====================
  function renderSection6TheoreticalQs(q, qNorm) {
    const d = getHaqibaData();
    const sec6 = d.raw.sections.theoretical_qs;
    const allQs = sec6.questions || [];

    const filtered = allQs.filter(item => {
      if (haqibaState.q6SourceFilter === 'printed' && item.source !== 'الحقيبة المطبوعة') return false;
      if (haqibaState.q6SourceFilter === 'muthar' && item.source !== 'مذكرة مثار التفكير') return false;
      if (haqibaState.q6SourceFilter === 'essay_appendix' && !String(item.source).includes('الشرح القصير')) return false;
      if (haqibaState.q6SourceFilter === 'mcq' && !item.choices) return false;
      if (!matchesLessonAndAxis(item.verseNums, item.lessonNum, item.axis)) return false;
      if (!qNorm) return true;
      return normAr(`${item.lessonTitle} ${item.question} ${(item.choices || []).join(' ')} ${item.modelAnswer}`).includes(qNorm);
    });

    const visible = filtered.slice(0, haqibaState.sectionLimit);
    const remaining = filtered.length - visible.length;

    return `
      <div class="space-y-4">
        <!-- Source & Answer Reveal Bar -->
        <div class="p-3.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5">
          <div class="flex items-center gap-1.5 flex-wrap text-xs">
            <button type="button" onclick="setHaqibaQ6Filter('all')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q6SourceFilter === 'all' ? 'active-tab' : 'inactive-tab'}">الكل (${toArabicIndic(allQs.length)})</button>
            <button type="button" onclick="setHaqibaQ6Filter('printed')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q6SourceFilter === 'printed' ? 'active-tab' : 'inactive-tab'}">أسئلة الحقيبة المطبوعة (${toArabicIndic(sec6.printedCount)})</button>
            <button type="button" onclick="setHaqibaQ6Filter('mcq')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q6SourceFilter === 'mcq' ? 'active-tab' : 'inactive-tab'}">اختيار من متعدد (${toArabicIndic(sec6.mcqCount)})</button>
            <button type="button" onclick="setHaqibaQ6Filter('muthar')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q6SourceFilter === 'muthar' ? 'active-tab' : 'inactive-tab'}">مذكرة مثار التفكير</button>
            <button type="button" onclick="setHaqibaQ6Filter('essay_appendix')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q6SourceFilter === 'essay_appendix' ? 'active-tab' : 'inactive-tab'}">الأسئلة المقالية الشاملة</button>
          </div>
          <button
            type="button"
            onclick="toggleAllHaqibaQ6Answers()"
            class="px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 self-start lg:self-auto shrink-0"
          >
            ${haqibaState.q6ShowAllAnswers ? 'إخفاء جميع الإجابات النموذجية' : 'إظهار جميع الإجابات النموذجية'}
          </button>
        </div>

        ${visible.length === 0 ? renderEmptyFilteredState() : `
          <div class="space-y-3">
            ${visible.map(item => {
              const chosen = haqibaState.q6SelectedChoice[item.id];
              const showAns = haqibaState.q6ShowAllAnswers || Boolean(haqibaState.q6RevealedAnswers[item.id]) || chosen !== undefined;
              return `
                <article class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3 hover:border-[var(--primary)] transition">
                  <div class="flex items-center justify-between gap-2 flex-wrap text-xs pb-2 border-b border-[var(--card-border)]">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-bold">س ${toArabicIndic(item.id)}</span>
                      <span class="px-2.5 py-0.5 rounded tint-primary border text-[var(--primary)] font-bold">${esc(item.lessonTitle)}</span>
                      <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${esc(item.source)}</span>
                      ${item.bookPage ? `<span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(item.bookPage)}</span>` : ''}
                    </div>
                    <span class="text-[11px] text-[var(--muted-foreground)]">الأبيات: ${(item.verseNums || []).map(toArabicIndic).join('، ')}</span>
                  </div>

                  <div class="text-sm sm:text-base font-bold text-[var(--foreground)] leading-relaxed">
                    ${hi(item.question, q)}
                  </div>

                  ${Array.isArray(item.choices) && item.choices.length > 0 ? `
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                      ${item.choices.map((ch, cIdx) => {
                        let cls = 'bg-[var(--content)] border-[var(--border)] hover:border-[var(--primary)]';
                        if (chosen !== undefined) {
                          if (cIdx === item.correctChoiceIndex) cls = 'tint-success border-[var(--success)] text-[var(--success)] font-bold';
                          else if (chosen === cIdx) cls = 'tint-error border-[var(--error)] text-[var(--error)]';
                        }
                        return `
                          <button
                            type="button"
                            onclick="selectHaqibaQ6Choice(${item.id}, ${cIdx})"
                            class="text-right px-3 py-2 rounded-lg border text-xs sm:text-sm transition ${cls}"
                          >
                            ◀ ${hi(ch, q)}
                          </button>
                        `;
                      }).join('')}
                    </div>
                  ` : ''}

                  <div class="flex items-center justify-between gap-2 pt-1">
                    <button
                      type="button"
                      onclick="toggleHaqibaQ6Answer(${item.id})"
                      class="px-3 py-1 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold text-[var(--primary)] hover:border-[var(--primary)] transition"
                    >
                      ${showAns ? 'إخفاء الإجابة النموذجية' : 'إظهار الإجابة النموذجية ✓'}
                    </button>
                    <button type="button" onclick="jumpLessonToSection(${item.lessonNum}, 'sharh_mazji')" class="text-xs font-semibold text-[var(--link)] hover:underline">
                      مراجعة شرح الدرس ←
                    </button>
                  </div>

                  ${showAns ? `
                    <div class="p-3.5 rounded-xl tint-success border text-xs sm:text-sm prose-ar text-[var(--foreground)]">
                      <strong class="text-[var(--success)]">الإجابة العلمية النموذجية:</strong> ${hi(item.modelAnswer, q)}
                    </div>
                  ` : ''}
                </article>
              `;
            }).join('')}
          </div>
        `}

        ${renderLoadMoreBar(remaining, filtered.length)}
      </div>
    `;
  }

  window.setHaqibaQ6Filter = function (f) {
    haqibaState.q6SourceFilter = f || 'all';
    haqibaState.sectionLimit = 45;
    renderActiveHaqibaSection();
  };

  window.toggleAllHaqibaQ6Answers = function () {
    haqibaState.q6ShowAllAnswers = !haqibaState.q6ShowAllAnswers;
    renderActiveHaqibaSection();
  };

  window.toggleHaqibaQ6Answer = function (id) {
    haqibaState.q6RevealedAnswers[id] = !haqibaState.q6RevealedAnswers[id];
    renderActiveHaqibaSection();
  };

  window.selectHaqibaQ6Choice = function (id, cIdx) {
    haqibaState.q6SelectedChoice[id] = cIdx;
    haqibaState.q6RevealedAnswers[id] = true;
    renderActiveHaqibaSection();
  };

  // ==================== SECTION 7: APPLIED QUESTIONS ====================
  function renderSection7AppliedQs(q, qNorm) {
    const d = getHaqibaData();
    const sec7 = d.raw.sections.applied_qs;
    const allQs = sec7.questions || [];

    const filtered = allQs.filter(item => {
      if (haqibaState.q7SourceFilter === 'printed' && item.source !== 'الحقيبة المطبوعة') return false;
      if (haqibaState.q7SourceFilter === 'muthar' && item.source === 'الحقيبة المطبوعة') return false;
      if (!matchesLessonAndAxis(item.verseNums, item.lessonNum, item.axis)) return false;
      if (!qNorm) return true;
      return normAr(`${item.lessonTitle} ${item.usulRule} ${item.question} ${(item.subCases || []).join(' ')} ${item.modelAnswer}`).includes(qNorm);
    });

    const visible = filtered.slice(0, haqibaState.sectionLimit);
    const remaining = filtered.length - visible.length;

    return `
      <div class="space-y-4">
        <div class="p-3.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5">
          <div class="flex items-center gap-1.5 flex-wrap text-xs">
            <button type="button" onclick="setHaqibaQ7Filter('all')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q7SourceFilter === 'all' ? 'active-tab' : 'inactive-tab'}">جميع التمارين (${toArabicIndic(allQs.length)} تمريناً • ${toArabicIndic(sec7.totalSubCases)} فرعاً)</button>
            <button type="button" onclick="setHaqibaQ7Filter('printed')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q7SourceFilter === 'printed' ? 'active-tab' : 'inactive-tab'}">تطبيقات الحقيبة المطبوعة (${toArabicIndic(sec7.printedCount)})</button>
            <button type="button" onclick="setHaqibaQ7Filter('muthar')" class="px-2.5 py-1.5 rounded-lg border font-bold ${haqibaState.q7SourceFilter === 'muthar' ? 'active-tab' : 'inactive-tab'}">تطبيقات مذكرة مثار التفكير (${toArabicIndic(allQs.length - sec7.printedCount)})</button>
          </div>
          <button
            type="button"
            onclick="toggleAllHaqibaQ7Answers()"
            class="px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 self-start lg:self-auto shrink-0"
          >
            ${haqibaState.q7ShowAllAnswers ? 'إخفاء الحلول التطبيقية' : 'إظهار جميع الحلول التطبيقية'}
          </button>
        </div>

        ${visible.length === 0 ? renderEmptyFilteredState() : `
          <div class="space-y-3.5">
            ${visible.map(item => {
              const showAns = haqibaState.q7ShowAllAnswers || Boolean(haqibaState.q7RevealedAnswers[item.id]);
              return `
                <article class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-3 hover:border-[var(--primary)] transition">
                  <div class="flex items-center justify-between gap-2 flex-wrap text-xs pb-2 border-b border-[var(--card-border)]">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-bold">تطبيق #${toArabicIndic(item.id)}</span>
                      <span class="px-2.5 py-0.5 rounded tint-chart2 border text-[var(--chart-2)] font-bold">${esc(item.lessonTitle)}</span>
                      <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${esc(item.source)}</span>
                      ${item.bookPage ? `<span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(item.bookPage)}</span>` : ''}
                    </div>
                    <span class="text-[11px] text-[var(--muted-foreground)]">الأبيات: ${(item.verseNums || []).map(toArabicIndic).join('، ')}</span>
                  </div>

                  ${item.usulRule ? `
                    <div class="p-2.5 rounded-lg tint-primary border text-xs">
                      <strong class="text-[var(--primary)]">القاعدة الأصولية المرتبطة:</strong>
                      <span class="text-[var(--foreground)]"> ${hi(item.usulRule, q)}</span>
                    </div>
                  ` : ''}

                  <div class="text-sm sm:text-base font-bold text-[var(--foreground)] leading-relaxed">
                    ${hi(item.question, q)}
                  </div>

                  ${Array.isArray(item.subCases) && item.subCases.length > 0 ? `
                    <ul class="m-0 p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] space-y-1.5 list-none text-xs sm:text-sm">
                      ${item.subCases.map((sc, idx) => `
                        <li class="flex items-start gap-2 leading-relaxed">
                          <span class="px-1.5 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)] text-[11px] font-bold text-[var(--primary)] shrink-0">${toArabicIndic(idx + 1)}</span>
                          <span>${hi(sc, q)}</span>
                        </li>
                      `).join('')}
                    </ul>
                  ` : ''}

                  <div class="flex items-center justify-between gap-2 pt-1">
                    <button
                      type="button"
                      onclick="toggleHaqibaQ7Answer(${item.id})"
                      class="px-3.5 py-1.5 rounded-lg tint-success border text-xs font-bold text-[var(--success)] hover:opacity-90 transition"
                    >
                      ${showAns ? 'إخفاء التخريج والحل التطبيقي' : 'إظهار الحل التطبيقي والتخريج الأصولي ✓'}
                    </button>
                    <button type="button" onclick="jumpLessonToSection(${item.lessonNum}, 'hashiya')" class="text-xs font-semibold text-[var(--link)] hover:underline">
                      حاشية الدرس التطبيقية ←
                    </button>
                  </div>

                  ${showAns ? `
                    <div class="p-3.5 rounded-xl tint-success border text-xs sm:text-sm prose-ar text-[var(--foreground)] space-y-1.5">
                      <div class="font-bold text-[var(--success)]">الحل التطبيقي والتخريج الأصولي النموذجي:</div>
                      ${String(item.modelAnswer || '').split(/\n+/).filter(Boolean).map(p => `<p class="m-0 leading-loose">${hi(p, q)}</p>`).join('')}
                    </div>
                  ` : ''}
                </article>
              `;
            }).join('')}
          </div>
        `}

        ${renderLoadMoreBar(remaining, filtered.length)}
      </div>
    `;
  }

  window.setHaqibaQ7Filter = function (f) {
    haqibaState.q7SourceFilter = f || 'all';
    haqibaState.sectionLimit = 45;
    renderActiveHaqibaSection();
  };

  window.toggleAllHaqibaQ7Answers = function () {
    haqibaState.q7ShowAllAnswers = !haqibaState.q7ShowAllAnswers;
    renderActiveHaqibaSection();
  };

  window.toggleHaqibaQ7Answer = function (id) {
    haqibaState.q7RevealedAnswers[id] = !haqibaState.q7RevealedAnswers[id];
    renderActiveHaqibaSection();
  };

  // ==================== SECTION 8: FAYD AL-KHABIR (MUHAMMAD AL-MULHIM) ====================
  function renderFaydParagraphsWithPopupFootnotes(paragraphs, footnotes, q) {
    const fns = Array.isArray(footnotes) ? footnotes : [];
    const fnEngine = window.EncyclopediaFootnotes;
    const toAsc = s => String(s ?? '').replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
    const sourceTitle = 'حاشية «فيض الخبير على النظم الصغير»';
    const hasExplicitTokens = (paragraphs || []).some(p => String(p ?? '').includes('{{FN:'));

    if (hasExplicitTokens && fnEngine && typeof fnEngine.renderInlineTokens === 'function') {
      const enrichedFns = fns.map(f => ({
        num: String(f.num || ''),
        text: String(f.text || ''),
        html: q ? hi(String(f.text || ''), q) : '',
        page: f.page || (f.bookPage ? String(f.bookPage) : '')
      }));
      return (paragraphs || []).map(para => {
        const p = String(para ?? '');
        const rendered = fnEngine.renderInlineTokens(hi(p, q), enrichedFns, 'haqiba', sourceTitle);
        return `<p class="m-0 leading-loose whitespace-pre-line prose-ar">${rendered}</p>`;
      }).join('');
    }

    let fnCursor = 0;
    const renderLine = (para) => {
      const p = String(para ?? '');
      if (!fns.length || !fnEngine) {
        return `<p class="m-0 leading-loose whitespace-pre-line prose-ar">${hi(p, q)}</p>`;
      }

      const re = /\(([0-9٠-٩]{1,2})\)/g;
      let out = '';
      let lastIdx = 0;
      let m;

      while ((m = re.exec(p)) !== null) {
        const idx = m.index;
        if (idx === 0) continue;
        const prev = p[idx - 1];
        if (/[\s(]/.test(prev)) continue;
        const before3 = p.slice(Math.max(0, idx - 3), idx);
        if (/(?:^|\s)و?["«]$/.test(before3)) continue;
        if (/(?:^|\s)و$/.test(before3)) continue;

        const numVal = Number(toAsc(m[1]));
        if (fnCursor < fns.length && Number(toAsc(fns[fnCursor].num)) === numVal) {
          const fn = fns[fnCursor++];
          const fnId = fnEngine.register('haqiba', {
            num: fn.num,
            text: fn.text,
            html: q ? hi(String(fn.text || ''), q) : '',
            page: fn.page || fn.bookPage,
            source: sourceTitle
          });
          out += hi(p.slice(lastIdx, idx), q);
          out += fnEngine.renderButton(fnId, fn.num);
          lastIdx = idx + m[0].length;
        }
      }

      out += hi(p.slice(lastIdx), q);
      return `<p class="m-0 leading-loose whitespace-pre-line prose-ar">${out}</p>`;
    };

    return (paragraphs || []).map(renderLine).join('');
  }

  function renderSection8Fayd(q, qNorm) {
    const d = getHaqibaData();
    const fayd = d.raw.sections.fayd_alkhabir;
    const allUnits = fayd.units || [];

    if (window.EncyclopediaFootnotes) {
      window.EncyclopediaFootnotes.clearScope('haqiba');
    }

    const filtered = allUnits.filter(u => {
      if (haqibaState.faydUnitFilter !== 'all' && u.id !== Number(haqibaState.faydUnitFilter)) return false;
      if (!matchesLessonAndAxis(u.verseNums, null, null)) return false;
      if (!qNorm) return true;
      const fnBlob = (u.footnotes || []).map(f => f.text).join(' ');
      return normAr(`${u.title} ${(u.paragraphs || []).join(' ')} ${fnBlob}`).includes(qNorm);
    });

    const visible = filtered.slice(0, haqibaState.faydLimit);
    const remaining = filtered.length - visible.length;

    return `
      <div class="space-y-4">
        <!-- Commentator Banner & Controls -->
        <div class="rounded-xl tint-chart1 border p-4 space-y-3">
          <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div class="space-y-1">
              <div class="inline-flex items-center gap-2 px-3 py-0.5 rounded-full bg-[var(--card)] border border-[var(--card-border)] text-xs font-bold text-[var(--chart-1)]">
                الشرح المبسوط الكامل في الحقيبة (ص ١٩٥–٤٢٩ • ٢٣٥ صفحة كاملة دون اختصار)
              </div>
              <h4 class="text-base sm:text-lg font-bold text-[var(--foreground)] m-0">
                فيض الخبير على النظم الصغير — للشيخ الفاضل محمد بن عبد الله بن أحمد الملحم
              </h4>
              <p class="text-xs text-[var(--muted-foreground)] prose-ar m-0">
                شرحٌ أصوليٌّ حنبليٌّ محرَّرٌ مبسوطٌ يعتني بتحرير المعتمد في مذهب الحنابلة من «شرح الكوكب المنير» و«التحبير»، وتفصيل القيود والأمثلة والأدلة، مع <strong>${toArabicIndic(fayd.totalFootnotes)}</strong> حاشية تحقيقية منبثقة داخل المتن (مشمولة في البحث).
              </p>
            </div>
            <div class="flex items-center gap-2 flex-wrap shrink-0">
              <button
                type="button"
                onclick="toggleHaqibaFaydIntro()"
                class="px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold hover:border-[var(--primary)] transition"
              >
                ${haqibaState.faydIntroOpen ? 'إخفاء مقدمة الشارح' : 'قراءة مقدمة الشارح ومنهجه (ص ١٩٧–١٩٩)'}
              </button>
              <span class="px-3 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold">
                الهوامش تفاعلية (${toArabicIndic(fayd.totalFootnotes)}): اضغط رقم الهامش لعرضه
              </span>
            </div>
          </div>

          <!-- Unit Quick Picker -->
          <div class="flex flex-col sm:flex-row sm:items-center gap-2 pt-2 border-t border-[var(--card-border)]">
            <label for="haqibaFaydUnitSelect" class="text-xs font-bold text-[var(--foreground)] whitespace-nowrap">الانتقال المباشر لمبحث في فيض الخبير:</label>
            <select
              id="haqibaFaydUnitSelect"
              onchange="selectHaqibaFaydUnit(this.value)"
              class="w-full sm:flex-1 px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs text-[var(--foreground)]"
            >
              <option value="all">جميع مباحث فيض الخبير (${toArabicIndic(allUnits.length)} مبحثاً متسلسلاً)</option>
              ${allUnits.map(u => `
                <option value="${u.id}" ${Number(haqibaState.faydUnitFilter) === u.id ? 'selected' : ''}>
                  ${toArabicIndic(u.id)}. ${esc(u.title)} (ص ${toArabicIndic(u.bookPageStart)}–${toArabicIndic(u.bookPageEnd)})
                </option>
              `).join('')}
            </select>
          </div>

          ${haqibaState.faydIntroOpen && fayd.sharhIntro ? `
            <div class="p-4 rounded-xl bg-[var(--card)] border border-[var(--card-border)] space-y-2.5 text-xs sm:text-sm prose-ar text-[var(--foreground)]">
              <div class="font-bold text-[var(--chart-1)] pb-1.5 border-b border-[var(--card-border)]">
                مقدمة الشيخ محمد الملحم وطريقته الثمانية في الشرح (ص ١٩٧–١٩٩)
              </div>
              ${(fayd.sharhIntro.paragraphs || []).map(p => `<p class="m-0 leading-loose prose-ar">${esc(p)}</p>`).join('')}
            </div>
          ` : ''}
        </div>

        <div class="text-xs text-[var(--muted-foreground)] px-1">
          يعرض الآن <strong class="text-[var(--foreground)]">${toArabicIndic(visible.length)}</strong> من أصل <strong class="text-[var(--primary)]">${toArabicIndic(filtered.length)}</strong> مبحثاً مطابقاً من «فيض الخبير»
        </div>

        ${visible.length === 0 ? renderEmptyFilteredState() : `
          <div class="space-y-4">
            ${visible.map(u => {
              const uVerses = (u.verseNums || []).map(vn => d.verseByNum.get(vn)).filter(Boolean);
              const vTag = (u.verseNums || []).join(' ');
              const matchedFns = qNorm
                ? (u.footnotes || []).filter(fn => normAr(fn.text || '').includes(qNorm))
                : [];
              const fnMatchBannerHtml = matchedFns.length ? `
                <div class="p-3 rounded-xl tint-warning border space-y-1.5 text-xs">
                  <div class="font-bold text-[var(--warning)]">مطابقات البحث في هوامش هذا المبحث (${toArabicIndic(matchedFns.length)}):</div>
                  <div class="space-y-1.5">
                    ${matchedFns.slice(0, 5).map(fn => {
                      const fnEngine = window.EncyclopediaFootnotes;
                      const fnId = fnEngine ? fnEngine.register('haqiba', {
                        num: fn.num,
                        text: fn.text,
                        html: hi(fn.text || '', q),
                        page: fn.page || fn.bookPage,
                        source: 'حاشية «فيض الخبير على النظم الصغير»'
                      }) : '';
                      return `
                        <div class="p-2 rounded-lg bg-[var(--card)] border border-[var(--card-border)] flex items-start gap-2 prose-ar">
                          ${fnId ? fnEngine.renderButton(fnId, fn.num) : `<span class="font-bold text-[var(--primary)]">(${toArabicIndic(fn.num)})</span>`}
                          <span class="flex-1 text-[var(--foreground)]">${hi(fn.text || '', q)}${fn.bookPage ? ` <span class="text-[11px] text-[var(--muted-foreground)]">[ص ${toArabicIndic(fn.bookPage)}]</span>` : ''}</span>
                        </div>
                      `;
                    }).join('')}
                  </div>
                </div>
              ` : '';
              return `
                <article id="haqiba-fayd-unit-${u.id}" data-fayd-verses="${esc(vTag)}" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 space-y-3.5 hover:border-[var(--primary)] transition">
                  <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-2.5 border-b border-[var(--card-border)]">
                    <div class="space-y-1">
                      <div class="flex items-center gap-1.5 flex-wrap text-xs">
                        <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">مبحث #${toArabicIndic(u.id)}</span>
                        ${u.verseNums && u.verseNums.length ? `<span class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-semibold">الأبيات: ${u.verseNums.map(toArabicIndic).join('، ')}</span>` : ''}
                        <span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">ص ${toArabicIndic(u.bookPageStart)}–${toArabicIndic(u.bookPageEnd)}</span>
                        ${Array.isArray(u.footnotes) && u.footnotes.length ? `<span class="px-2 py-0.5 rounded tint-chart1 border text-[var(--chart-1)] font-semibold">${toArabicIndic(u.footnotes.length)} ${u.footnotes.length === 1 ? 'هامش منبثق' : (u.footnotes.length === 2 ? 'هامشَان منبثقان' : 'هوامش منبثقة')}</span>` : ''}
                      </div>
                      <h5 class="text-sm sm:text-base font-bold text-[var(--foreground)] m-0 pt-0.5">${hi(u.title, q)}</h5>
                    </div>
                    <div class="card-actions-group self-start sm:self-auto">
                      <button
                        type="button"
                        onclick="openSuggestionForHaqiba('فيض الخبير — مبحث #${u.id}: ${esc(u.title)}', 'فيض الخبير بشرح النظم الصغير — ${esc(u.title)} (ص ${u.bookPageStart})')"
                        class="card-action-icon card-action-icon--note"
                        title="إرسال ملاحظة على هذا المبحث"
                        aria-label="إرسال ملاحظة"
                      >💬</button>
                    </div>
                  </div>

                  ${uVerses.length ? `
                    <div class="p-3 rounded-xl tint-primary border space-y-1.5">
                      ${uVerses.map(v => renderBaytRowHtml(v.num, v.sadr, v.ajuz, q, { compact: true })).join('')}
                    </div>
                  ` : ''}

                  ${fnMatchBannerHtml}

                  <div class="space-y-2.5 nizam-sharh-text text-sm sm:text-[0.98rem]">
                    ${renderFaydParagraphsWithPopupFootnotes(u.paragraphs, u.footnotes, q)}
                  </div>
                </article>
              `;
            }).join('')}
          </div>
        `}

        ${remaining > 0 ? `
          <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button type="button" onclick="loadMoreHaqibaFayd(15)" class="px-5 py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
              عرض ١٥ مبحثاً إضافياً (متبقي ${toArabicIndic(remaining)})
            </button>
            <button type="button" onclick="loadMoreHaqibaFayd(200)" class="px-4 py-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs sm:text-sm font-semibold hover:border-[var(--primary)] transition">
              عرض جميع المباحث الكاملة (${toArabicIndic(filtered.length)})
            </button>
          </div>
        ` : (fayd.colophon && haqibaState.faydUnitFilter === 'all' && !qNorm && haqibaState.lessonFilter === 'all' ? `
          <div class="p-4 rounded-xl tint-success border text-center space-y-1.5 text-xs sm:text-sm prose-ar">
            <div class="font-bold text-[var(--success)]">خاتمة «فيض الخبير على النظم الصغير» (ص ${toArabicIndic(fayd.colophon.bookPage)})</div>
            <p class="m-0">${esc(fayd.colophon.fullText)}</p>
          </div>
        ` : '')}
      </div>
    `;
  }

  window.toggleHaqibaFaydIntro = function () {
    haqibaState.faydIntroOpen = !haqibaState.faydIntroOpen;
    renderActiveHaqibaSection();
  };

  window.toggleHaqibaFaydFootnotes = function () {
    haqibaState.faydShowFootnotes = !haqibaState.faydShowFootnotes;
    renderActiveHaqibaSection();
  };

  window.selectHaqibaFaydUnit = function (val) {
    haqibaState.faydUnitFilter = val || 'all';
    haqibaState.faydLimit = 20;
    renderActiveHaqibaSection();
  };

  window.jumpToHaqibaFaydUnit = function (unitId, queryToKeep) {
    haqibaState.showRoadmap = false;
    haqibaState.activeSection = 'fayd_alkhabir';
    haqibaState.lessonFilter = 'all';
    haqibaState.axisFilter = 'all';
    haqibaState.faydUnitFilter = String(unitId);
    haqibaState.faydLimit = 20;
    const lessonEl = document.getElementById('haqibaLessonSelect');
    if (lessonEl) lessonEl.value = 'all';
    if (typeof queryToKeep === 'string') {
      haqibaState.query = queryToKeep;
      const inp = document.getElementById('haqibaSearchInput');
      if (inp) inp.value = queryToKeep;
    }
    if (typeof window.renderHaqibaTab === 'function') window.renderHaqibaTab();
    setTimeout(() => {
      const el = document.getElementById(`haqiba-fayd-unit-${unitId}`);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 90);
  };

  window.loadMoreHaqibaFayd = function (step) {
    haqibaState.faydLimit += Number(step) || 15;
    renderActiveHaqibaSection();
  };

  // ==================== HELPERS: EMPTY & PAGINATION ====================
  function renderEmptyFilteredState() {
    return `
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-8 text-center space-y-3">
        <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">لا توجد عناصر مطابقة للتصفية الحالية في هذا القسم الفرعي</div>
        <p class="text-xs text-[var(--muted-foreground)] m-0">جرّب مسح كلمة البحث، أو اختيار «جميع الدروس»، أو الانتقال إلى قسم فرعي آخر من الأقسام الثمانية أعلاه.</p>
        <div>
          <button type="button" onclick="resetHaqibaFilters()" class="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition">
            إعادة ضبط فلاتر الحقيبة
          </button>
        </div>
      </div>
    `;
  }

  function renderLoadMoreBar(remaining, total) {
    if (remaining <= 0) return '';
    return `
      <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
        <button type="button" onclick="loadMoreHaqibaSection(50)" class="px-5 py-2.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
          عرض المزيد (متبقي ${toArabicIndic(remaining)})
        </button>
        <button type="button" onclick="loadMoreHaqibaSection(${total + 10})" class="px-4 py-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs sm:text-sm font-semibold hover:border-[var(--primary)] transition">
          عرض الكل دفعةً واحدة (${toArabicIndic(total)})
        </button>
      </div>
    `;
  }

  window.loadMoreHaqibaSection = function (step) {
    haqibaState.sectionLimit += Number(step) || 50;
    renderActiveHaqibaSection();
  };

  // ==================== ACTIVE SECTION DISPATCHER ====================
  function renderActiveHaqibaSection() {
    const d = getHaqibaData();
    const container = document.getElementById('haqibaActiveSectionContent');
    const titleBanner = document.getElementById('haqibaActiveSectionBanner');
    const resetBtn = document.getElementById('haqibaResetFiltersBtn');
    if (!container || !d.ready) return;

    const hasFilters = haqibaState.query.trim().length > 0 || haqibaState.lessonFilter !== 'all' || haqibaState.axisFilter !== 'all' || !isHaqibaRoadmapVisible();
    if (resetBtn) resetBtn.classList.toggle('hidden', !hasFilters);

    const es = d.raw.electronicServices || {};
    const units = es.interactiveUnits || [];
    const currentUnit = units.find(u => u.unitNum === haqibaState.selectedUnitNum) || units[0];
    const secKey = haqibaState.activeSection;
    const isQuizGroup = ['theoretical_qs', 'applied_qs', 'instant_quiz', 'files'].includes(secKey);

    const secMeta = (d.raw.eightSectionsMeta || []).find(s => s.key === secKey);
    if (titleBanner) {
      if (secKey === 'media' && currentUnit) {
        titleBanner.innerHTML = `
          <div class="space-y-0.5 min-w-0">
            <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">الفيديو والصوت — الوحدة ${toArabicIndic(currentUnit.unitNum)}: ${esc(currentUnit.title)}</div>
            <div class="text-xs text-[var(--muted-foreground)]">${esc(currentUnit.topic || '')}</div>
          </div>
          <div class="flex items-center gap-2 flex-wrap text-xs shrink-0">
            <span class="px-2.5 py-0.5 rounded-md tint-primary border font-bold text-[var(--primary)]">الأبيات ${toArabicIndic(currentUnit.verseStart)}–${toArabicIndic(currentUnit.verseEnd)}</span>
            <button type="button" onclick="copyDeepLink('haqiba/nazm/${currentUnit.verseStart}', 'الوحدة ${toArabicIndic(currentUnit.unitNum)}')" class="card-action-icon" title="نسخ رابط الموضع" aria-label="نسخ رابط الموضع">🔗</button>
          </div>
        `;
      } else if (secKey === 'instant_quiz') {
        titleBanner.innerHTML = `
          <div class="space-y-0.5">
            <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">المختبر التفاعلي الذاتي الفوري</div>
            <div class="text-xs text-[var(--muted-foreground)]">اختبار تلقائي من أسئلة الاختيار من متعدد المحقّقة مع التصحيح الفوري والتعليل الأصولي.</div>
          </div>
          <span class="px-2.5 py-0.5 rounded-md tint-success border font-bold text-[var(--success)] text-xs shrink-0">تصحيح آلي فوري</span>
        `;
      } else if (secKey === 'files') {
        titleBanner.innerHTML = `
          <div class="space-y-0.5">
            <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">الملفات المساندة وفهرس الاختبارات الإلكترونية (٢٠ اختباراً)</div>
            <div class="text-xs text-[var(--muted-foreground)]">الملفات الرسمية المرافقة للحقيبة ونماذج التمارين الذاتية ومنظومة الإجازة.</div>
          </div>
          <span class="px-2.5 py-0.5 rounded-md tint-primary border font-bold text-[var(--primary)] text-xs shrink-0">٥ ملفات • ٢٠ اختباراً</span>
        `;
      } else if (secMeta) {
        titleBanner.innerHTML = `
          <div class="space-y-0.5 min-w-0">
            <div class="text-sm sm:text-base font-bold text-[var(--foreground)]">${esc(secMeta.title)}</div>
            <div class="text-xs text-[var(--muted-foreground)] prose-ar">وصف المؤلف: «${esc(secMeta.authorQuote)}»</div>
          </div>
          <div class="flex items-center gap-2 flex-wrap text-xs shrink-0">
            <span class="px-2.5 py-0.5 rounded-md tint-primary border font-bold text-[var(--primary)]">${esc(secMeta.badge)}</span>
            <span class="px-2.5 py-0.5 rounded-md bg-[var(--card)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${esc(secMeta.pagesLabel)}</span>
            <div class="card-actions-group">
              <button
                type="button"
                onclick="copyDeepLink('haqiba/${esc(secMeta.key)}', '${esc(secMeta.shortTitle)}')"
                class="card-action-icon"
                title="نسخ رابط مباشر لهذا القسم في حقيبة النظم"
                aria-label="نسخ رابط الموضع"
              >🔗</button>
            </div>
          </div>
        `;
      }
    }

    syncHaqibaAxisButtons();

    const q = haqibaState.query.trim();
    const qNorm = q ? normAr(toAscii(q)) : '';

    const quizSubBar = isQuizGroup ? `
      <div class="flex items-center gap-1.5 flex-wrap pb-3 mb-3 border-b border-[var(--card-border)]">
        <button type="button" onclick="selectHaqibaSection('theoretical_qs', { skipScroll: true })" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${secKey === 'theoretical_qs' ? 'active-tab' : 'inactive-tab'}">الأسئلة النظرية</button>
        <button type="button" onclick="selectHaqibaSection('applied_qs', { skipScroll: true })" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${secKey === 'applied_qs' ? 'active-tab' : 'inactive-tab'}">الأسئلة التطبيقية</button>
        <button type="button" onclick="selectHaqibaSection('instant_quiz', { skipScroll: true, skipHash: true })" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${secKey === 'instant_quiz' ? 'active-tab' : 'inactive-tab'}">المختبر الذاتي الفوري</button>
        <button type="button" onclick="selectHaqibaSection('files', { skipScroll: true, skipHash: true })" class="px-3 py-1.5 rounded-lg border text-xs font-bold transition ${secKey === 'files' ? 'active-tab' : 'inactive-tab'}">الاختبارات الـ ٢٠ والمرفقات</button>
      </div>
    ` : '';

    let html = '';
    switch (secKey) {
      case 'nazm':
        html = renderSection1Nazm(q, qNorm);
        break;
      case 'tafqir':
        html = renderSection2Tafqir(q, qNorm);
        break;
      case 'sharh_mazji':
        html = renderSection3SharhMazji(q, qNorm);
        break;
      case 'media':
        html = renderMultimediaUnitsStudio(currentUnit, units, es);
        break;
      case 'hashiya':
        html = renderSection4Hashiya(q, qNorm);
        break;
      case 'tashjir':
        html = renderSection5Tashjir(q, qNorm);
        break;
      case 'theoretical_qs':
        html = quizSubBar + renderSection6TheoreticalQs(q, qNorm);
        break;
      case 'applied_qs':
        html = quizSubBar + renderSection7AppliedQs(q, qNorm);
        break;
      case 'instant_quiz':
        html = quizSubBar + renderInstantInteractiveQuiz();
        break;
      case 'files':
        html = quizSubBar + renderDigitalFilesAndIjazahHub(es);
        break;
      case 'fayd_alkhabir':
        html = renderSection8Fayd(q, qNorm);
        break;
      default:
        html = renderSection1Nazm(q, qNorm);
    }
    container.innerHTML = html;
  }

  // ==================== JUMP TO VERSE, DEEP LINKING & MOBILE DRAWER ====================
  window.jumpToHaqibaVerse = function (explicitNum, forceSection, opts) {
    const options = opts || {};
    const d = getHaqibaData();
    if (!d.ready) return;
    const inputEl = document.getElementById('haqibaVerseJumpInput');
    const rawVal = explicitNum !== undefined ? String(explicitNum) : toAscii(inputEl ? inputEl.value.trim() : '');
    const num = parseInt(rawVal, 10);

    if (!rawVal || isNaN(num) || num < 1 || num > 90) {
      if (!options.silent) notify('يرجى إدخال رقم بيت صحيح بين ١ و ٩٠');
      if (inputEl && !options.silent) inputEl.focus();
      return;
    }

    const lNum = d.verseToLesson.get(num);
    const lObj = lNum ? d.lessonByNum.get(lNum) : null;
    const uNum = d.unitByVerse.get(num);

    haqibaState.showRoadmap = false;
    if (forceSection) haqibaState.activeSection = forceSection;
    haqibaState.query = '';
    if (uNum) haqibaState.selectedUnitNum = uNum;

    const searchEl = document.getElementById('haqibaSearchInput');
    if (searchEl) searchEl.value = '';
    if (inputEl) inputEl.value = String(num);

    if (haqibaState.activeSection === 'nazm') {
      haqibaState.nazmSubView = 'matn';
      haqibaState.axisFilter = lObj ? canonicalAxisCategory(lObj.axis) : 'all';
      haqibaState.lessonFilter = lNum ? String(lNum) : 'all';
      const sel = document.getElementById('haqibaLessonSelect');
      if (sel) sel.value = haqibaState.lessonFilter;
      window.renderHaqibaTab();
      if (typeof window.updateUrlHash === 'function' && !options.skipHash) {
        window.updateUrlHash(`haqiba/nazm/${num}`);
      }
      requestAnimationFrame(() => {
        const card = document.getElementById(`haqiba-verse-card-${num}`);
        if (card) {
          card.scrollIntoView({ behavior: 'smooth', block: 'center' });
          card.classList.add('nizam-jump-highlight', 'deeplink-highlight');
          setTimeout(() => card.classList.remove('nizam-jump-highlight', 'deeplink-highlight'), 2400);
        }
      });
      if (!options.silent) notify(`تم الانتقال إلى البيت (${toArabicIndic(num)}) من النظم الصغير`);
    } else {
      window.openVerseInSection(num, haqibaState.activeSection);
      if (!options.silent) notify(`تم عرض ما يتعلق بالبيت (${toArabicIndic(num)}) في القسم الحالي`);
    }
  };

  window.openHaqibaFromHash = function (arg1, arg2) {
    const d = getHaqibaData();
    if (!d.ready) return;
    const validSections = (d.raw.eightSectionsMeta || []).map(s => s.key);
    const a1 = toAscii(String(arg1 || '').trim());
    const a2 = toAscii(String(arg2 || '').trim());

    if (!a1) {
      window.showHaqibaRoadmapView({ skipHash: true });
      return;
    }
    if (a1 === 'lesson' && /^\d+$/.test(a2)) {
      const num = parseInt(a2, 10);
      if (d.lessonByNum.has(num)) {
        const lesson = d.lessonByNum.get(num);
        haqibaState.showRoadmap = false;
        haqibaState.axisFilter = canonicalAxisCategory(lesson.axis);
        haqibaState.lessonFilter = String(num);
        const uNum = d.unitByLesson.get(num);
        if (uNum) haqibaState.selectedUnitNum = uNum;
        const lessonEl = document.getElementById('haqibaLessonSelect');
        if (lessonEl) lessonEl.value = String(num);
        window.renderHaqibaTab();
        return;
      }
    }
    if (a1 === 'axis' && a2) {
      const decodedAxis = decodeURIComponent(a2);
      if (getHaqibaAxisMeta(decodedAxis)) {
        window.openHaqibaAxisFromMap(decodedAxis, { skipHash: true, skipScroll: true });
        return;
      }
    }
    if (/^\d+$/.test(a1)) {
      window.jumpToHaqibaVerse(parseInt(a1, 10), 'nazm', { skipHash: true, silent: true });
      return;
    }
    if (a1 === 'verse' && /^\d+$/.test(a2)) {
      window.jumpToHaqibaVerse(parseInt(a2, 10), 'nazm', { skipHash: true, silent: true });
      return;
    }
    if (validSections.includes(a1)) {
      if (a2 && /^\d+$/.test(a2)) {
        window.jumpToHaqibaVerse(parseInt(a2, 10), a1, { skipHash: true, silent: true });
      } else {
        window.selectHaqibaSection(a1, { skipHash: true });
      }
      return;
    }
    window.renderHaqibaTab();
  };

  window.renderHaqibaMobileDrawer = function () {
    const body = document.getElementById('haqibaMobileDrawerBody');
    const d = getHaqibaData();
    if (!body) return;
    if (!d.ready) {
      body.innerHTML = '<div class="p-3 text-center text-[var(--muted-foreground)]">جارٍ تحميل فهرس الحقيبة...</div>';
      return;
    }
    const secHtml = (d.raw.eightSectionsMeta || []).map(sec => {
      const active = haqibaState.activeSection === sec.key;
      return `
        <button
          type="button"
          onclick="selectHaqibaSection('${esc(sec.key)}')"
          class="w-full text-right px-2.5 py-2 rounded-lg border transition flex items-center justify-between gap-2 ${active ? 'nizam-toc-active font-bold' : 'bg-[var(--content)] border-[var(--card-border)] hover:border-[var(--primary)]'}"
        >
          <span>${toArabicIndic(sec.id)}. ${esc(sec.shortTitle)}</span>
          <span class="nizam-toc-meta text-[10px] opacity-80">${esc(sec.pagesLabel)}</span>
        </button>
      `;
    }).join('');

    const lessonsHtml = (d.raw.lessonsIndex || []).map(l => {
      const active = String(haqibaState.lessonFilter) === String(l.lessonNum);
      const uTxt = formatHaqibaUnitsLabel(d.unitsByLesson.get(l.lessonNum) || []);
      return `
        <button
          type="button"
          onclick="selectHaqibaLessonFromDrawer(${l.lessonNum})"
          class="w-full text-right px-2.5 py-1.5 rounded-lg border transition ${active ? 'active-tab font-bold' : 'bg-[var(--card)] border-[var(--card-border)] hover:border-[var(--primary)]'}"
        >
          <div class="font-bold leading-snug">${esc(l.lessonTitle)}: ${esc(l.topicTitle)}</div>
          <div class="text-[10px] opacity-80">الأبيات ${toArabicIndic(l.verseNums[0])}–${toArabicIndic(l.verseNums[l.verseNums.length - 1])}${uTxt ? ` • ${uTxt}` : ''}</div>
        </button>
      `;
    }).join('');

    body.innerHTML = `
      <div class="pb-2 border-b border-[var(--card-border)]">
        <button
          type="button"
          onclick="showHaqibaRoadmapView()"
          class="w-full px-3 py-2 rounded-lg tint-primary border text-[var(--primary)] font-bold text-xs flex items-center justify-center gap-1.5 hover:opacity-90 transition cursor-pointer"
        >
          <span aria-hidden="true">↩</span>
          <span>العودة إلى خريطة أبواب النظم الصغير</span>
        </button>
      </div>
      <div class="space-y-1.5">
        <div class="font-bold text-[var(--primary)]">الأقسام الفرعية الثمانية:</div>
        <div class="space-y-1">${secHtml}</div>
      </div>
      <div class="space-y-1.5 pt-2 border-t border-[var(--card-border)]">
        <div class="flex items-center justify-between">
          <span class="font-bold text-[var(--primary)]">دروس الحقيبة (٢٦ درساً):</span>
          ${haqibaState.lessonFilter !== 'all' ? `<button type="button" onclick="selectHaqibaLessonFromDrawer('all')" class="text-[11px] font-bold text-[var(--warning)]">عرض الكل</button>` : ''}
        </div>
        <div class="space-y-1">${lessonsHtml}</div>
      </div>
    `;
  };

  window.selectHaqibaLessonFromDrawer = function (lessonNum) {
    const d = getHaqibaData();
    haqibaState.showRoadmap = false;
    if (lessonNum === 'all') {
      haqibaState.lessonFilter = 'all';
    } else {
      const num = Number(lessonNum);
      haqibaState.lessonFilter = String(num);
      const lObj = d.ready ? d.lessonByNum.get(num) : null;
      if (lObj) haqibaState.axisFilter = canonicalAxisCategory(lObj.axis);
      const uNum = d.ready ? d.unitByLesson.get(num) : null;
      if (uNum) haqibaState.selectedUnitNum = uNum;
    }
    const sel = document.getElementById('haqibaLessonSelect');
    if (sel) sel.value = haqibaState.lessonFilter;
    if (typeof window.closeMobileIndexDrawer === 'function') window.closeMobileIndexDrawer();
    window.renderHaqibaTab();
    const wrap = document.getElementById('haqibaUnifiedWorkspace');
    if (wrap) wrap.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  window.resetHaqibaFilters = function () {
    haqibaState.sectionLimit = 45;
    haqibaState.faydLimit = 12;
    window.showHaqibaRoadmapView();
  };

  window.setHaqibaQueryFromGlobal = function (val) {
    haqibaState.query = String(val || '');
    const searchEl = document.getElementById('haqibaSearchInput');
    if (searchEl && searchEl.value !== haqibaState.query) {
      searchEl.value = haqibaState.query;
    }
    haqibaState.sectionLimit = 60;
    haqibaState.faydLimit = 25;
    window.renderHaqibaTab();
  };

  window.copyCurrentHaqibaSectionMarkdown = function () {
    const d = getHaqibaData();
    if (!d.ready) return;
    const secMeta = (d.raw.eightSectionsMeta || []).find(s => s.key === haqibaState.activeSection);
    let md = `# حقيبة النظم الصغير من مختصر التحرير — د. عامر بن محمد فداء بهجت\n## ${secMeta ? secMeta.title : ''}\n\n`;

    if (haqibaState.activeSection === 'nazm') {
      md += d.raw.sections.nazm.verses.map(v => `${v.num}. ${v.sadr} ۞ ${v.ajuz}`).join('\n');
    } else if (haqibaState.activeSection === 'sharh_mazji') {
      md += d.raw.sections.sharh_mazji.lessons
        .filter(l => haqibaState.lessonFilter === 'all' || l.lessonNum === Number(haqibaState.lessonFilter))
        .map(l => `### ${l.lessonTitle}: ${l.topicTitle}\n` + l.segments.map(s => `${s.sideHeading ? `**${s.sideHeading}:** ` : ''}${s.text}`).join('\n\n'))
        .join('\n\n---\n\n');
    } else {
      const el = document.getElementById('haqibaActiveSectionContent');
      md += el ? el.innerText.slice(0, 25000) : '';
    }

    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(md, 'تم نسخ محتوى القسم المعروض بصيغة Markdown');
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(md).then(() => notify('تم نسخ محتوى القسم المعروض بصيغة Markdown'));
    } else {
      notify('تعذّر النسخ التلقائي في هذا المتصفح');
    }
  };

  // ==================== PUBLIC ENTRYPOINTS ====================
  window.renderHaqibaTab = function () {
    const d = getHaqibaData();
    if (!d.ready) return;

    syncHaqibaAxisButtons();
    renderHaqibaIntroPanel();

    const showRoadmap = isHaqibaRoadmapVisible();
    const roadmapPanel = document.getElementById('haqibaRoadmapPanel');
    const masterDetailGrid = document.getElementById('haqibaMasterDetailGrid');
    if (roadmapPanel) roadmapPanel.classList.toggle('hidden', !showRoadmap);
    if (masterDetailGrid) masterDetailGrid.classList.toggle('hidden', showRoadmap);

    const resetBtn = document.getElementById('haqibaResetFiltersBtn');
    const hasFilters = !showRoadmap || haqibaState.query.trim().length > 0 || haqibaState.lessonFilter !== 'all' || haqibaState.axisFilter !== 'all';
    if (resetBtn) resetBtn.classList.toggle('hidden', !hasFilters);

    if (showRoadmap) {
      renderHaqibaRoadmap();
      if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
      return;
    }

    renderHaqibaLessonSidebar();
    renderHaqibaContextBar();
    renderElectronicServicesHub();
    renderEightSectionsNav();
    renderActiveHaqibaSection();
    renderHaqibaLessonFooterNav();
    if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
  };

  window.initHaqibaTab = function () {
    loadMemorized();
    const d = getHaqibaData();
    if (!d.ready) return;

    // Populate lesson filter dropdown (26 lessons)
    const lessonSel = document.getElementById('haqibaLessonSelect');
    if (lessonSel && lessonSel.options.length <= 1) {
      (d.raw.lessonsIndex || []).forEach(l => {
        const opt = document.createElement('option');
        opt.value = String(l.lessonNum);
        opt.textContent = `${l.lessonTitle} (الأبيات ${toArabicIndic(l.verseNums[0])}–${toArabicIndic(l.verseNums[l.verseNums.length - 1])}): ${l.topicTitle}`;
        lessonSel.appendChild(opt);
      });
    }

    if (!__haqibaEventsBound) {
      __haqibaEventsBound = true;
      if (lessonSel) {
        lessonSel.addEventListener('change', e => {
          const val = e.target.value || 'all';
          if (val === 'all') {
            haqibaState.lessonFilter = 'all';
            if (haqibaState.axisFilter === 'all' && !haqibaState.query.trim()) {
              haqibaState.showRoadmap = true;
            } else {
              haqibaState.showRoadmap = false;
            }
            window.renderHaqibaTab();
          } else {
            window.openHaqibaLessonFromMap(Number(val));
          }
        });
      }

      const searchEl = document.getElementById('haqibaSearchInput');
      if (searchEl) {
        searchEl.addEventListener('input', e => {
          haqibaState.query = e.target.value;
          haqibaState.sectionLimit = 60;
          haqibaState.faydLimit = 25;
          window.renderHaqibaTab();
        });
      }

      const jumpInput = document.getElementById('haqibaVerseJumpInput');
      if (jumpInput) {
        jumpInput.addEventListener('keydown', e => {
          if (e.key === 'Enter') {
            e.preventDefault();
            window.jumpToHaqibaVerse();
          }
        });
      }

      document.querySelectorAll('.haqiba-axis-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          const axis = btn.dataset.axis || 'all';
          if (axis === 'all') {
            window.showHaqibaRoadmapView();
          } else {
            window.openHaqibaAxisFromMap(axis);
          }
        });
      });

      const tablist = document.getElementById('haqibaEightSectionsGrid');
      if (tablist) {
        tablist.addEventListener('keydown', e => {
          const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
          if (!tabs.length) return;
          const idx = tabs.indexOf(document.activeElement);
          if (idx === -1) return;
          const isRtl = getComputedStyle(tablist).direction === 'rtl';
          let nextIdx = -1;
          if (e.key === 'ArrowRight') nextIdx = (idx + (isRtl ? -1 : 1) + tabs.length) % tabs.length;
          else if (e.key === 'ArrowLeft') nextIdx = (idx + (isRtl ? 1 : -1) + tabs.length) % tabs.length;
          else if (e.key === 'Home') nextIdx = 0;
          else if (e.key === 'End') nextIdx = tabs.length - 1;
          if (nextIdx !== -1) {
            e.preventDefault();
            const target = tabs[nextIdx];
            const key = target.dataset.haqibaTab;
            if (key) {
              window.selectHaqibaSection(key, { skipScroll: true });
              const refreshed = tablist.querySelector(`[data-haqiba-tab="${key}"]`);
              if (refreshed) refreshed.focus();
            }
          }
        });
      }
    }

    window.renderHaqibaTab();
  };
})();
