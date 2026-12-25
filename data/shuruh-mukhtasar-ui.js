/* ==========================================================================
 * الحقل الثامن: شروح مختصر التحرير (7 شروح أصيلة + خانتا «لمن أراد الاستزادة» × 576 جزئية)
 * تحميل ديناميكي رشيق للحزم (data/shuruh/chunk_01..15.js) متوافق مع https:// و file://
 * ========================================================================== */
(function () {
  'use strict';

  const PREFS_STORAGE_KEY = 'hanbali_shuruh_mukhtasar_prefs_v1';
  const FONT_SIZES_REM = [0.92, 1.0, 1.12, 1.24, 1.36];

  const shuruhState = {
    category: 'all',
    showRoadmap: true,
    selectedIssueId: 1,
    selectedSubIssueId: '1.1',
    query: '',
    multiOpen: true,        // true = فتح عدة شروح معاً للمقارنة | false = فتح شرح واحد فقط
    openBooks: {},          // { kawkab: true, dhukhr: true, ... }
    openUnavailableInfo: {},// { saadi: true } عند النقر على شرح غير متاح لمعرفة نطاق شرح المؤلف
    fontStep: 1,            // index in FONT_SIZES_REM (default 1.0rem)
    showInlinePages: true,  // إظهار أو إخفاء شارات وفواصل الصفحات داخل السياق
    wideLineSpacing: false, // التباعد بين السطور: false = مريح | true = واسع
    booksDirectoryOpen: false,
    loadingChunkFile: null,
    chunkError: null,
    // Full-corpus search across all 15 chunks
    deepSearchActive: false,
    deepSearchRunning: false,
    deepSearchLoadedCount: 0,
    deepSearchTotalChunks: 15,
    deepSearchBookFilter: 'all',
    deepSearchResults: [],
    deepSearchQueryExecuted: ''
  };

  let __indexCache = null;
  const __chunkPromises = {};
  const __normTextCache = new Map();

  /* -------------------- Basic Escaping & Arabic Normalization -------------------- */

  function esc(str) {
    if (typeof window.escapeHtml === 'function') return window.escapeHtml(String(str ?? ''));
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function toAscii(str) {
    if (typeof window.toAsciiDigits === 'function') return window.toAsciiDigits(String(str ?? ''));
    return String(str ?? '')
      .replace(/[\u0660-\u0669]/g, ch => String(ch.charCodeAt(0) - 0x0660))
      .replace(/[\u06F0-\u06F9]/g, ch => String(ch.charCodeAt(0) - 0x06F0));
  }

  function normAr(str) {
    if (typeof window.normalizeArabicForSearch === 'function') {
      return window.normalizeArabicForSearch(toAscii(String(str ?? '')));
    }
    return toAscii(String(str ?? ''))
      .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\uFEFF]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  function notify(msg) {
    if (typeof window.showToast === 'function') window.showToast(msg);
  }

  function buildHighlightRegex(query) {
    if (!query || query.trim().length < 2) return null;
    const cleanQ = toAscii(query.trim()).replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, '');
    if (!cleanQ) return null;
    const diac = '[\\u064B-\\u065F\\u0670\\u06D6-\\u06ED\\u0640]*';
    const pattern = Array.from(cleanQ).map(ch => {
      if ('أإآٱا'.includes(ch)) return `[أإآٱا]${diac}`;
      if ('ةه'.includes(ch)) return `[ةه]${diac}`;
      if ('ىي'.includes(ch)) return `[ىي]${diac}`;
      if (ch === ' ') return '\\s+';
      return ch.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + (/[\u0621-\u064A]/.test(ch) ? diac : '');
    }).join('');
    try {
      return new RegExp(`(${pattern})`, 'gi');
    } catch (e) {
      return null;
    }
  }

  function hiWithRegex(text, rx) {
    const safe = esc(text);
    if (!rx) return safe;
    return safe.replace(rx, '<mark class="hl">$1</mark>');
  }

  function countMatchesWithRegex(text, rx) {
    if (!rx || !text) return 0;
    const m = String(text).match(rx);
    return m ? m.length : 0;
  }

  /* -------------------- Preferences Persistence -------------------- */

  function loadPrefs() {
    try {
      const raw = localStorage.getItem(PREFS_STORAGE_KEY);
      if (raw) {
        const p = JSON.parse(raw);
        if (p && typeof p === 'object') {
          if (typeof p.multiOpen === 'boolean') shuruhState.multiOpen = p.multiOpen;
          if (typeof p.fontStep === 'number' && p.fontStep >= 0 && p.fontStep < FONT_SIZES_REM.length) {
            shuruhState.fontStep = p.fontStep;
          }
          if (typeof p.showInlinePages === 'boolean') shuruhState.showInlinePages = p.showInlinePages;
          if (typeof p.wideLineSpacing === 'boolean') shuruhState.wideLineSpacing = p.wideLineSpacing;
        }
      }
      // Integrate smoothly with global reading font scale if present
      const globalScale = parseFloat(localStorage.getItem('hanbali_usul_font_scale_v1'));
      if (!isNaN(globalScale)) {
        let bestIdx = shuruhState.fontStep;
        let bestDiff = Infinity;
        FONT_SIZES_REM.forEach((v, i) => {
          const diff = Math.abs(v - globalScale);
          if (diff < bestDiff) { bestDiff = diff; bestIdx = i; }
        });
        shuruhState.fontStep = bestIdx;
      }
    } catch (e) {
      // Ignore storage errors
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify({
        multiOpen: shuruhState.multiOpen,
        fontStep: shuruhState.fontStep,
        showInlinePages: shuruhState.showInlinePages,
        wideLineSpacing: shuruhState.wideLineSpacing
      }));
    } catch (e) {
      // Ignore storage errors
    }
  }

  function syncStickyHeaderOffset() {
    if (typeof document === 'undefined') return;
    const nav = document.querySelector('.sticky-nav-bar');
    if (nav && nav.offsetHeight > 0) {
      document.documentElement.style.setProperty('--shuruh-sticky-top', `${nav.offsetHeight}px`);
    }
  }

  /* -------------------- Manifest & Master Sub-Issues Index -------------------- */

  function getManifest() {
    return window.SHURUH_MUKHTASAR_MANIFEST || null;
  }

  function getIssuesList() {
    return Array.isArray(window.ISSUES) ? window.ISSUES : [];
  }

  function getSubsForParent(issueId) {
    if (typeof window.getSubIssuesForParent === 'function') {
      return window.getSubIssuesForParent(issueId);
    }
    const store = window.SUB_ISSUES_BY_PARENT || {};
    const list = store[String(issueId)] || store[issueId];
    return Array.isArray(list) && list.length > 0 ? list : null;
  }

  function getShuruhIndex() {
    const issues = getIssuesList();
    const manifest = getManifest();
    const subStore = window.SUB_ISSUES_BY_PARENT || {};
    if (!issues.length || !manifest || Object.keys(subStore).length === 0) return { ready: false };
    if (__indexCache && __indexCache.ready) return __indexCache;

    const issueById = new Map();
    const subById = new Map();
    const orderedSubs = [];
    const issueMetaBlob = new Map();
    const subMetaBlob = new Map();
    const suggestionTargets = [];

    issues.forEach(iss => {
      issueById.set(iss.id, iss);
      issueMetaBlob.set(
        iss.id,
        normAr(`${iss.id} مسألة ${iss.id} ${iss.title || ''} ${iss.shortTitle || ''} ${iss.bab || ''} ${iss.categoryLabel || ''}`)
      );
      const subs = getSubsForParent(iss.id) || [];
      subs.forEach((s, idx) => {
        const entry = {
          sub: s,
          parent: iss,
          indexInParent: idx,
          totalInParent: subs.length,
          globalIndex: orderedSubs.length
        };
        orderedSubs.push(entry);
        subById.set(String(s.id), entry);
        subMetaBlob.set(
          String(s.id),
          normAr(`${s.id} جزئية ${s.id} ${s.title || ''} ${s.shortTitle || ''} ${s.matn || ''} ${s.matnUnlock || ''}`)
        );
        suggestionTargets.push({
          value: `جزئية ${s.id}: ${s.shortTitle || s.title}`,
          label: `جزئية ${s.id} (مسألة ${iss.id} — ${iss.categoryLabel}): ${s.shortTitle || s.title}`
        });
      });
    });

    const books = [...(manifest.books || [])].sort((a, b) => (a.order || a.id) - (b.order || b.id));
    const primaryBooks = books.filter(b => b.group !== 'enrichment');
    const enrichmentBooks = books.filter(b => b.group === 'enrichment');
    const bookByKey = new Map();
    books.forEach(b => bookByKey.set(b.key, b));

    __indexCache = {
      ready: true,
      manifest,
      books,
      primaryBooks,
      enrichmentBooks,
      bookByKey,
      issues,
      issueById,
      subById,
      orderedSubs,
      issueMetaBlob,
      subMetaBlob,
      suggestionTargets
    };
    return __indexCache;
  }

  window.onSubIssuesDataReady = function () {
    __indexCache = null;
  };

  /* -------------------- Dynamic <script> Chunk Loader (CORS-free on file:// & https://) -------------------- */

  function isChunkLoadedForIssue(issueId) {
    const idx = getShuruhIndex();
    if (!idx.ready) return false;
    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const subs = getSubsForParent(issueId);
    if (!subs || !subs.length) return false;
    return Boolean(store[String(subs[0].id)]);
  }

  function loadChunkFile(chunkFile) {
    if (!chunkFile) return Promise.reject(new Error('Missing chunk filename'));
    if (__chunkPromises[chunkFile]) return __chunkPromises[chunkFile];

    const rawUrl = `./data/shuruh/${chunkFile}`;
    const versionedUrl = typeof window.withBuildVersion === 'function' ? window.withBuildVersion(rawUrl) : rawUrl;

    __chunkPromises[chunkFile] = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = versionedUrl;
      script.async = true;
      script.onload = () => {
        resolve(chunkFile);
      };
      script.onerror = () => {
        delete __chunkPromises[chunkFile];
        if (script.parentNode) script.parentNode.removeChild(script);
        reject(new Error(`تعذّر تحميل حزمة البيانات: data/shuruh/${chunkFile}`));
      };
      document.head.appendChild(script);
    });

    return __chunkPromises[chunkFile];
  }

  function ensureChunkForIssue(issueId) {
    const idx = getShuruhIndex();
    if (!idx.ready) return Promise.resolve();
    if (isChunkLoadedForIssue(issueId)) return Promise.resolve();
    const chunkFile = idx.manifest.issueToChunk[String(issueId)];
    if (!chunkFile) return Promise.reject(new Error(`لا توجد حزمة مسجّلة للمسألة ${issueId}`));
    return loadChunkFile(chunkFile);
  }

  function getNormalizedCommentaryBlob(sid) {
    const store = window.SHURUH_MUKHTASAR_DATA;
    if (!store || !store[sid]) return '';
    if (__normTextCache.has(sid)) return __normTextCache.get(sid);
    const cellMap = store[sid];
    const parts = [];
    Object.keys(cellMap).forEach(k => {
      const c = cellMap[k];
      if (c && c.available && c.text) {
        parts.push(c.pageCitation || '', c.text);
        if (Array.isArray(c.footnotes) && c.footnotes.length) {
          for (const fn of c.footnotes) {
            if (fn && fn.text) parts.push(fn.text);
          }
        }
      }
    });
    const norm = normAr(parts.join(' '));
    __normTextCache.set(sid, norm);
    return norm;
  }

  /* -------------------- Category & Query Filtering -------------------- */

  function issueMatchesCategory(item, cat) {
    if (!cat || cat === 'all') return true;
    if (cat === 'amm_takhsis') {
      return ['amm_takhsis', 'aam_khass', 'takhsis_taqyid'].includes(item.category);
    }
    return item.category === cat;
  }

  function subMatchesQuery(sid, qNorm, idx) {
    if (!qNorm) return true;
    const meta = idx.subMetaBlob.get(String(sid)) || '';
    if (meta.includes(qNorm)) return true;
    // Also match inside already-loaded commentary chunks (including the active sub-issue!)
    const loadedComm = getNormalizedCommentaryBlob(String(sid));
    if (loadedComm && loadedComm.includes(qNorm)) return true;
    return false;
  }

  function getFilteredIssues() {
    const idx = getShuruhIndex();
    if (!idx.ready) return [];
    const qRaw = shuruhState.query.trim();
    const qAscii = toAscii(qRaw);
    const qNorm = normAr(qAscii);

    // Direct exact sub-issue ID pattern like "14.2"
    const exactSidMatch = /^\d+\.\d+$/.exec(qAscii);
    if (exactSidMatch && idx.subById.has(exactSidMatch[0])) {
      const entry = idx.subById.get(exactSidMatch[0]);
      if (issueMatchesCategory(entry.parent, shuruhState.category)) {
        return [entry.parent];
      }
    }

    return idx.issues.filter(item => {
      if (!issueMatchesCategory(item, shuruhState.category)) return false;
      if (!qNorm) return true;
      const pBlob = idx.issueMetaBlob.get(item.id) || '';
      if (pBlob.includes(qNorm)) return true;
      const subs = getSubsForParent(item.id) || [];
      return subs.some(s => subMatchesQuery(s.id, qNorm, idx));
    });
  }

  /* -------------------- Scholarly Commentary Text Formatter (100% Verbatim) -------------------- */

  const _DIAC_OPT = '[\\u064B-\\u065F\\u0670\\u0640]*';
  const _BIDI_OPT = '[\\u200E\\u200F\\u202A-\\u202E]*';

  function stripDiacritics(str) {
    return String(str ?? '')
      .replace(/[\u064B-\u065F\u0670\u0640\u200E\u200F\u202A-\u202E]/g, '')
      .replace(/[أإآ]/g, 'ا');
  }

  function arPat(phrase) {
    let out = '';
    for (const ch of phrase) {
      if (ch === ' ') {
        out += '\\s+';
      } else if ('أإآا'.includes(ch)) {
        out += '[أإآا]' + _DIAC_OPT;
      } else if (ch === 'ى') {
        out += '[ىي]' + _DIAC_OPT;
      } else if (/[\u0621-\u064A]/.test(ch)) {
        out += ch + _DIAC_OPT;
      } else {
        out += ch.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      }
    }
    return out;
  }

  function arAlt(phrases) {
    return '(?:' + phrases.map(arPat).join('|') + ')';
  }

  const PAGE_TAG_INNER = '\\[(?:(?:ج|مج|مجلد|الدرس)\\s*[0-9٠-٩]+\\s*\\/\\s*)?ص\\s*:?\\s*[0-9٠-٩]+(?:\\s*[-–]\\s*[0-9٠-٩]+)?\\]';
  const STANDALONE_PAGE_RE = new RegExp('^' + _BIDI_OPT + PAGE_TAG_INNER + _BIDI_OPT + '$');
  const INLINE_PAGE_GLOBAL_RE = new RegExp('(' + PAGE_TAG_INNER + ')', 'g');

  // Footnote line: [حاشية: ...] or [حاشية ١: ...]
  const FOOTNOTE_BRACKET_RE = new RegExp(
    '^' + _BIDI_OPT + '\\[' + arPat('حاشية') + '(?:\\s*([^\\]:]{1,24}))?\\s*:\\s*([\\s\\S]+)\\]' + _BIDI_OPT + '$'
  );

  // Surah citation right after an ayah: [البقرة: 275] or [النساء: 31-32]
  const LEADING_AYAH_REF_BRACKET_RE = /^(\s*)(\[(?!\s*(?:ج|مج|مجلد|الدرس|ص|حاشية|حاشيه)(?=$|[\s:/0-9٠-٩\-–\]]))[^\[\]:\n]{2,38}:\s*[0-9٠-٩]+(?:\s*[-–،,]\s*[0-9٠-٩]+)*\])/;
  const PAREN_AYAH_REF_RE = /^\((?:سورة\s+)?(?!ص\s*:?)[أإآابتثجحخدذرزسشصضطظعغفقكلمنهويىئءؤة\u064B-\u065F\u0670\s]{2,30}:\s*[0-9٠-٩]+(?:\s*[-–،,]\s*[0-9٠-٩]+)*\)$/;

  // Non-Matn parenthetical exclusions: prayers/honorifics, numbers, citations like (رواه مسلم), single letter
  const _AR_END = '(?=$|[\\s:،,.\\-–/0-9٠-٩])';
  const NON_MATN_PAREN_PLAIN_RE = new RegExp(
    '^(?:' +
      'صلى\\s+الله\\s+عليه[^)]*' +
      '|عليه\\s+(?:الصلا[ةه]\\s+والسلام|السلام)' +
      '|عليهم\\s+السلام|عليها\\s+السلام' +
      '|رضي\\s+الله\\s+عن[^)]*' +
      '|رحمه\\s+الله[^)]*|رحمهم\\s+الله[^)]*|رحمها\\s+الله[^)]*' +
      '|حفظه\\s+الله[^)]*|غفر\\s+الله[^)]*|تغمده\\s+الله[^)]*|عفا\\s+الله[^)]*|قدس\\s+الله[^)]*' +
      '|عز\\s+وجل|جل\\s+وعلا|جل\\s+ذكره|جل\\s+جلاله|سبحانه(?:\\s+وتعالى)?|تعالى|تبارك\\s+وتعالى' +
      '|(?:رواه|اخرجه|اخرجاه|متفق\\s+عليه|انظر|ينظر|راجع|تقدم|سياتي|حاشي[ةه]|بتصرف|باختصار|اه|انتهى|صحيح\\s+البخاري|صحيح\\s+مسلم|البخاري|مسلم|ابو\\s+داود|الترمذي|النسائي|ابن\\s+ماجه|احمد|الدارقطني|البيهقي|الحاكم)' + _AR_END + '[^)]*' +
      '|(?:ص|ج|مج|صفح[ةه]|رقم|ط|حديث\\s+رقم)' + _AR_END + '[^)]*' +
      '|المتن|الشرح|فصل|باب|تنبيه|فائد[ةه]' +
    ')$'
  );

  // Quranic context cues (after stripping scholar honorifics like "رحمه الله تعالى")
  const SCHOLAR_HONORIFIC_TAALA_RE = /(?:رحمه|رحمهم|رحمها|حفظه|وفقه|تغمده|اثابه|غفر)\s+الله(?:\s+له)?\s+تعالى/g;
  const QURAN_BEFORE_CUE_RE = /(?:تعالى|سبحانه|عز\s+وجل|جل\s+ذكره|جل\s+وعلا|ربنا\s+وعز|التنزيل|اي[ةه]|الاي[ةه]|الايات|سور[ةه]|القران|المصحف|كتابه|كقوله\s*:)/;

  // Explicit Matn / Sharh Structural Headers
  const EXPLICIT_MATN_HEADER_RE = new RegExp('^' + _BIDI_OPT + '(?:\\(' + arPat('المتن') + '\\)|\\[' + arPat('المتن') + '\\]|' + arPat('المتن') + '\\s*:)' + '\\s*:?\\s*$');
  const QALA_MUSANNIF_STANDALONE_RE = new RegExp(
    '^' + _BIDI_OPT + '(' + arPat('قال المصنف') + '(?:\\s+' + arPat('رحمه الله') + '(?:\\s+' + arPat('تعالى') + ')?)?\\s*:)' + '\\s*(.*)$'
  );
  const EXPLICIT_SHARH_HEADER_RE = new RegExp(
    '^' + _BIDI_OPT + '(' + '\\(' + arPat('الشرح') + '\\)\\s*:?|\\[' + arPat('الشرح') + '\\]\\s*:?|' + arPat('الشرح') + '\\s*:' + ')\\s*(.*)$'
  );

  // Sub-headings: [خطبة الكتاب], (فَصْلٌ), فصل في ..., (الدرس الرابع), الدرس (5) من شرح ...
  const SUB_HEADING_PLAIN_RE = /^(?:\(?\s*(?:فصل|باب|مقدمه|مقدمة|تمهيد|خاتمه|خاتمة)\s*\)?(?:\s*[:\-–]?\s*في\s+[^.؟]{2,60})?|\(?\s*(?:الدرس|المجلس)\s+(?:\(?[0-9٠-٩]+\)?|الاول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي\s+عشر|الثاني\s+عشر|الثالث\s+عشر|الرابع\s+عشر|الخامس\s+عشر)[^.؟]{0,85}\)?)$/;

  // List & Division Markers at start of paragraph
  const _ORDINAL_ADVERBS = [
    'أولا', 'ثانيا', 'ثالثا', 'رابعا', 'خامسا', 'سادسا', 'سابعا', 'ثامنا', 'تاسعا', 'عاشرا',
    'حادي عشر', 'ثاني عشر', 'الحادي عشر', 'الثاني عشر'
  ];
  const _ORDINALS_DEF = [
    'الأول', 'الثاني', 'الثالث', 'الرابع', 'الخامس', 'السادس', 'السابع', 'الثامن', 'التاسع', 'العاشر',
    'الأولى', 'الثانية', 'الثالثة', 'الرابعة', 'الخامسة', 'السادسة', 'السابعة', 'الثامنة', 'التاسعة', 'العاشرة'
  ];
  const _ORDINALS_PRON = [
    'أحدها', 'أحدهما', 'إحداها', 'إحداهما', 'ثانيها', 'ثانيهما', 'ثالثها', 'ثالثهما', 'رابعها', 'خامسها', 'سادسها'
  ];
  const _DIVISION_NOUNS = [
    'الوجه', 'الأمر', 'القسم', 'الشرط', 'الركن', 'النوع', 'المرتبة', 'المسألة', 'المقام', 'البحث', 'المبحث',
    'الفرع', 'الضابط', 'الأصل', 'المعنى', 'القول', 'المذهب', 'الدليل', 'المثال', 'الصورة', 'الحال', 'الحالة', 'التقسيم'
  ];

  const LIST_MARKER_RE = new RegExp(
    '^' + _BIDI_OPT + '(' +
      '\\(\\([0-9٠-٩]{1,2}\\)\\)\\s*[-–:]?' +
      '|\\([0-9٠-٩]{1,2}\\)\\s*[-–:]?' +
      '|[0-9٠-٩]{1,2}\\s*[-–.)](?=\\s)' +
      '|\\([أبجدهوزحطيك]\\)\\s*[-–:]' +
      '|(?:[•●▪◆]\\s+)?' + arAlt(_DIVISION_NOUNS) + '\\s+' + arAlt(_ORDINALS_DEF) + '\\s*:' +
      '|[•●▪◆](?=\\s)' +
      '|' + arAlt(_ORDINAL_ADVERBS) + '\\s*[:\\-–]' +
      '|' + arAlt([..._ORDINALS_DEF, ..._ORDINALS_PRON]) + '\\s*:' +
    ')\\s+([\\s\\S]+)$'
  );

  // Lead Labels at start of paragraph: Expository vs Pivot/Dialectical
  const _PIVOT_LEAD_PHRASES = [
    'فإن قيل', 'إن قيل', 'فإن قلت', 'إن قلت', 'ويرد عليه', 'وقد يرد عليه', 'واعترض', 'فإن اعترض',
    'قلنا', 'فقلنا', 'قلت', 'فقلت', 'والجواب', 'فالجواب', 'يجاب', 'ويجاب', 'وأجيب',
    'تنبيه هام', 'تنبيهان', 'تنبيه', 'فائدتان', 'فوائد', 'فائدة', 'قاعدة', 'ضابط', 'لطيفة', 'تتمة', 'فرع',
    'والحاصل', 'وحاصله', 'والخلاصة', 'وخلاصة ذلك', 'والصحيح', 'والصواب', 'والراجح', 'والمختار', 'والتحقيق', 'والأظهر', 'والأقرب'
  ];

  const _EXPOSITORY_LEAD_PHRASES = [
    'يعني', 'أي', 'المعنى', 'ومعناه', 'معناه', 'والمراد', 'المراد', 'والمقصود', 'المقصود', 'ومراده',
    'بيان ذلك', 'توضيح ذلك', 'ووجه ذلك', 'ودليل الحصر', 'ودليل ذلك', 'ودليله', 'الدليل',
    'مثاله', 'ومثاله', 'مثال ذلك', 'ومثال ذلك', 'الشاهد', 'ومحل الشاهد', 'محل الشاهد', 'ووجه الدلالة', 'وجه الدلالة'
  ];

  const _QALA_VERB = '(?:' + arPat('ثم') + '\\s+)?(?:' + arAlt(['و', 'ف']) + ')?' + arAlt(['قال', 'قوله', 'يقول']);
  const _QALA_ACTOR = arAlt(['المصنف', 'المؤلف', 'الشارح', 'الناظم', 'الشيخ', 'ابن النجار', 'المرداوي']);
  const _QALA_RAH = arPat('رحمه الله') + '(?:\\s+' + arPat('تعالى') + ')?';

  const PIVOT_LEAD_RE = new RegExp(
    '^' + _BIDI_OPT + '(' + arAlt(_PIVOT_LEAD_PHRASES) + '\\s*:)'
  );

  const EXPOSITORY_LEAD_RE = new RegExp(
    '^' + _BIDI_OPT + '(' +
      _QALA_VERB + '\\s+' + _QALA_ACTOR + '(?:\\s+' + _QALA_RAH + ')?\\s*:?' +
      '|' + _QALA_VERB + '\\s+' + _QALA_RAH + '\\s*:?' +
      '|' + _QALA_VERB + '\\s*:' +
      '|(?:' + arAlt(['وقوله', 'قوله', 'فإن قوله']) + ')(?=\\s*[«"(])' +
      '|' + arAlt(_EXPOSITORY_LEAD_PHRASES) + '\\s*:' +
    ')'
  );

  // Mid-paragraph Discourse Keys (only after start-of-post-quote segment or punctuation/whitespace boundary)
  const _INLINE_PIVOT_KEYS = [
    'فإن قيل', 'إن قيل', 'فإن قلت', 'إن قلت', 'قلنا', 'فقلنا', 'قلت',
    'والجواب', 'فالجواب', 'وأجيب', 'ويجاب', 'تنبيه', 'فائدة',
    'والحاصل', 'والخلاصة', 'والصحيح', 'والصواب', 'والراجح', 'والتحقيق'
  ];
  const _INLINE_EXPOSITORY_KEYS = [
    'يعني', 'أي', 'والمراد', 'المراد', 'والمقصود', 'ومعناه',
    'الشاهد', 'ومحل الشاهد', 'ووجه الدلالة', 'مثاله', 'ومثاله', 'مثال ذلك', 'وقوله', 'قوله'
  ];

  const INLINE_DISCOURSE_RE = new RegExp(
    '(^|[\\s.،,؛:؟!ـ])(?:(' + arAlt(_INLINE_PIVOT_KEYS) + '\\s*:)|(' + arAlt(_INLINE_EXPOSITORY_KEYS) + '\\s*:))',
    'g'
  );

  // Combined non-overlapping inline tokenizer preserving every character
  const INLINE_TOKEN_SPLIT_RE = new RegExp(
    '(' +
      '\\{\\{FN:[0-9٠-٩]+\\}\\}' +
      '|' + PAGE_TAG_INNER +
      '|﴿[^﴾]{1,900}﴾' +
      '|\\{[^\\{\\}]{2,900}\\}' +
      '|\\(\\([^()]{2,650}\\)\\)' +
      '|«[^»]{1,480}»' +
      '|"[^"]{1,480}"' +
      '|\\([^()]{1,480}\\)' +
    ')',
    'g'
  );

  function parseFootnoteLine(trimmed) {
    const m = FOOTNOTE_BRACKET_RE.exec(trimmed);
    if (!m) return null;
    const numPart = (m[1] || '').trim();
    const bodyPart = (m[2] || '').trim();
    return numPart ? `(${numPart}) ${bodyPart}` : bodyPart;
  }

  function isSubHeadingLine(trimmed) {
    if (!trimmed || trimmed.length > 95) return false;
    if (STANDALONE_PAGE_RE.test(trimmed)) return false;
    if (FOOTNOTE_BRACKET_RE.test(trimmed)) return false;
    // Bracketed section heading like [خطبة الكتاب] or [(فَصْلٌ)]
    if (/^\[[^\[\]]{2,80}\]$/.test(trimmed) && !trimmed.includes(':')) {
      return true;
    }
    const plain = stripDiacritics(trimmed).trim();
    if (/[.؟!]/.test(plain)) return false;
    return SUB_HEADING_PLAIN_RE.test(plain);
  }

  function matchLeadLabel(text) {
    const pm = PIVOT_LEAD_RE.exec(text);
    if (pm) {
      return { label: pm[1], rest: text.slice(pm[0].length), isPivot: true };
    }
    const em = EXPOSITORY_LEAD_RE.exec(text);
    if (em) {
      return { label: em[1], rest: text.slice(em[0].length), isPivot: false };
    }
    return null;
  }

  function isQuranicBraceToken(token, bookKey, beforeCtx, afterCtx, prevWasAyah) {
    if (!/[\u0621-\u064A]/.test(token)) return false;
    // Shamela texts (Kawkab & Dhukhr) exclusively encode Quranic verses in {...}
    if (bookKey === 'kawkab' || bookKey === 'dhukhr') return true;
    // Uthmani script markers inside {...}
    if (/[ٱ۞۩\u06DF-\u06ED]/.test(token)) return true;
    // Immediately followed by [سورة: رقم] or "الآية"
    if (LEADING_AYAH_REF_BRACKET_RE.test(afterCtx)) return true;
    const afterPlain = stripDiacritics(afterCtx).trim();
    if (/^الاي[ةه](?=$|[\s.،,؛:؟!()\[\]])/.test(afterPlain)) return true;
    // Chained directly after another Quranic verse
    if (prevWasAyah && /^[\s0-9٠-٩()،,و]*$/.test(beforeCtx.slice(-14))) return true;
    // Check 55 chars before (ignoring inline page tags and scholar honorifics like "رحمه الله تعالى")
    const cleanedBefore = stripDiacritics(
      beforeCtx.replace(INLINE_PAGE_GLOBAL_RE, ' ')
    ).replace(SCHOLAR_HONORIFIC_TAALA_RE, ' ');
    return QURAN_BEFORE_CUE_RE.test(cleanedBefore.slice(-55));
  }

  function isQuranicDoubleParenToken(token, beforeCtx, afterCtx) {
    if (!/[\u0621-\u064A]{2,}/.test(token)) return false;
    if (LEADING_AYAH_REF_BRACKET_RE.test(afterCtx)) return true;
    const cleanedBefore = stripDiacritics(
      beforeCtx.replace(INLINE_PAGE_GLOBAL_RE, ' ')
    ).replace(SCHOLAR_HONORIFIC_TAALA_RE, ' ');
    return QURAN_BEFORE_CUE_RE.test(cleanedBefore.slice(-50));
  }

  function isMatnParenToken(token, bookKey) {
    if (bookKey === 'kawkab') return false;
    const inner = token.slice(1, -1).trim();
    if (!inner) return false;
    const plain = stripDiacritics(inner).replace(/\s+/g, ' ').trim();
    // Exclude numbers/punctuation-only or single Arabic base letter like (أ), (ب), (و)
    const arabicLettersOnly = plain.replace(/[^أإآابتثجحخدذرزسشصضطظعغفقكلمنهويىئءؤة]/g, '');
    if (arabicLettersOnly.length < 2) return false;
    if (PAREN_AYAH_REF_RE.test(token.trim())) return false;
    if (NON_MATN_PAREN_PLAIN_RE.test(plain)) return false;
    return true;
  }

  const INLINE_PAGE_OR_FN_RE = new RegExp('(\\{\\{FN:[0-9٠-٩]+\\}\\}|' + PAGE_TAG_INNER + ')', 'g');

  function renderSingleFnToken(fnNumRaw, fnCtx) {
    if (fnCtx && fnCtx.map && window.EncyclopediaFootnotes) {
      const entry = fnCtx.map.get(fnNumRaw) || fnCtx.map.get(toAscii(fnNumRaw));
      if (entry) {
        entry.used = true;
        const fnId = window.EncyclopediaFootnotes.register('shuruh', {
          num: entry.num,
          text: entry.text,
          html: fnCtx.rx ? hiWithRegex(entry.text, fnCtx.rx) : '',
          page: entry.page || '',
          source: fnCtx.sourceTitle || 'حاشية الشرح'
        });
        return window.EncyclopediaFootnotes.renderButton(fnId, entry.num);
      }
    }
    return '';
  }

  function renderTextWithInlinePages(textSlice, rx, fnCtx) {
    const parts = String(textSlice ?? '').split(INLINE_PAGE_OR_FN_RE);
    return parts.map(part => {
      if (!part) return '';
      if (part.startsWith('{{FN:') && part.endsWith('}}')) {
        return renderSingleFnToken(part.slice(5, -2).trim(), fnCtx);
      }
      if (STANDALONE_PAGE_RE.test(part)) {
        const cleanLabel = part.trim().slice(1, -1).trim();
        return `<span class="shuruh-page-badge shuruh-page-badge-inline" title="انتقال صفحة في المطبوع">${hiWithRegex(cleanLabel, rx)}</span>`;
      }
      return hiWithRegex(part, rx);
    }).join('');
  }

  function renderProseWithDiscourseKeys(plainSeg, rx, allowLeadingDiscourse) {
    if (!plainSeg) return '';
    let out = '';
    let lastIdx = 0;
    INLINE_DISCOURSE_RE.lastIndex = 0;
    let m;
    while ((m = INLINE_DISCOURSE_RE.exec(plainSeg)) !== null) {
      const boundary = m[1] || '';
      const pivotKey = m[2] || '';
      const expoKey = m[3] || '';
      const keyTxt = pivotKey || expoKey;
      // Only allow match at index 0 with empty boundary if preceded by a quote/token
      if (m.index === 0 && !boundary && !allowLeadingDiscourse) {
        continue;
      }
      const matchStart = m.index;
      if (matchStart > lastIdx) {
        out += hiWithRegex(plainSeg.slice(lastIdx, matchStart), rx);
      }
      if (boundary) {
        out += hiWithRegex(boundary, rx);
      }
      const cls = pivotKey ? 'shuruh-discourse-key--pivot' : 'shuruh-discourse-key';
      out += `<span class="${cls}">${hiWithRegex(keyTxt, rx)}</span>`;
      lastIdx = matchStart + m[0].length;
    }
    if (lastIdx < plainSeg.length) {
      out += hiWithRegex(plainSeg.slice(lastIdx), rx);
    }
    return out;
  }

  function formatParagraphInline(line, bookKey, rx, opts) {
    const options = opts || {};
    let rest = line;
    let prefixHtml = '';

    if (options.allowLeadLabel !== false) {
      const lead = matchLeadLabel(rest);
      if (lead) {
        const cls = lead.isPivot
          ? 'shuruh-lead-label shuruh-lead-label--pivot'
          : 'shuruh-lead-label';
        prefixHtml = `<span class="${cls}">${hiWithRegex(lead.label, rx)}</span>`;
        rest = lead.rest;
      }
    }

    const segments = rest.split(INLINE_TOKEN_SPLIT_RE);
    let prevWasAyah = false;
    let seenToken = false;

    const bodyHtml = segments.map((seg, idx) => {
      if (!seg) return '';

      // Even indices in String.prototype.split(capturingRegex) are plain prose segments
      if (idx % 2 === 0) {
        let prose = seg;
        let refPrefixHtml = '';
        if (prevWasAyah) {
          const refMatch = LEADING_AYAH_REF_BRACKET_RE.exec(prose);
          if (refMatch) {
            refPrefixHtml = hiWithRegex(refMatch[1], rx) +
              `<span class="shuruh-ayah-ref">${hiWithRegex(refMatch[2], rx)}</span>`;
            prose = prose.slice(refMatch[0].length);
          }
          // Keep prevWasAyah alive across tiny footnote numbers/spaces/commas like " ٣ " or " (١)، "
          if (!/^[\s0-9٠-٩()،,و]*$/.test(prose)) {
            prevWasAyah = false;
          }
        }
        return refPrefixHtml + renderProseWithDiscourseKeys(prose, rx, seenToken);
      }

      seenToken = true;
      const beforeCtx = segments.slice(Math.max(0, idx - 3), idx).join('');
      const afterCtx = segments.slice(idx + 1, Math.min(segments.length, idx + 4)).join('');

      // 0. Interactive Inline Footnote Anchor {{FN:n}}
      if (seg.startsWith('{{FN:') && seg.endsWith('}}')) {
        return renderSingleFnToken(seg.slice(5, -2).trim(), options.fnCtx);
      }

      // 1. Inline Page Badge
      if (STANDALONE_PAGE_RE.test(seg)) {
        const cleanLabel = seg.trim().slice(1, -1).trim();
        return `<span class="shuruh-page-badge shuruh-page-badge-inline" title="انتقال صفحة في المطبوع">${hiWithRegex(cleanLabel, rx)}</span>`;
      }

      // 2. Uthmani Quranic Verse ﴿...﴾
      if (seg.startsWith('﴿') && seg.endsWith('﴾')) {
        prevWasAyah = true;
        return `<span class="shuruh-ayah-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
      }

      // 3. Curly Braces {...}: distinguish Quranic verse vs Editorial/Commentary brace (e.g. Hazimi)
      if (seg.startsWith('{') && seg.endsWith('}')) {
        // Special Hazimi nested pattern: { ... قال تعالى: ((آية)) } [سورة: رقم]
        if (/\(\([^()]{2,550}\)\)/.test(seg) && (LEADING_AYAH_REF_BRACKET_RE.test(afterCtx) || QURAN_BEFORE_CUE_RE.test(stripDiacritics(seg)))) {
          prevWasAyah = LEADING_AYAH_REF_BRACKET_RE.test(afterCtx);
          const innerParts = seg.split(/(\(\([^()]{2,550}\)\))/g).map((p, pIdx) => {
            if (pIdx % 2 === 1) {
              return `<span class="shuruh-ayah-inline">${renderTextWithInlinePages(p, rx, options.fnCtx)}</span>`;
            }
            return renderTextWithInlinePages(p, rx, options.fnCtx);
          }).join('');
          return `<span class="shuruh-editorial-brace">${innerParts}</span>`;
        }
        if (isQuranicBraceToken(seg, bookKey, beforeCtx, afterCtx, prevWasAyah)) {
          prevWasAyah = true;
          return `<span class="shuruh-ayah-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
        }
        prevWasAyah = false;
        return `<span class="shuruh-editorial-brace">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
      }

      // 4. Double Parentheses ((...)): Quranic verse when accompanied by Quranic cue or [Surah:Ayah]
      if (seg.startsWith('((') && seg.endsWith('))')) {
        if (isQuranicDoubleParenToken(seg, beforeCtx, afterCtx)) {
          prevWasAyah = true;
          return `<span class="shuruh-ayah-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
        }
        prevWasAyah = false;
        return renderTextWithInlinePages(seg, rx, options.fnCtx);
      }

      // 5. Guillemets «...»
      if (seg.startsWith('«') && seg.endsWith('»') && /[\u0621-\u064A]/.test(seg)) {
        prevWasAyah = false;
        return `<span class="shuruh-matn-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
      }

      // 6. Double Quotes "..."
      if (seg.startsWith('"') && seg.endsWith('"') && /[\u0621-\u064A]/.test(seg)) {
        prevWasAyah = false;
        return `<span class="shuruh-matn-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
      }

      // 7. Single Parentheses (...)
      if (seg.startsWith('(') && seg.endsWith(')')) {
        if (prevWasAyah && PAREN_AYAH_REF_RE.test(seg.trim())) {
          prevWasAyah = false;
          return `<span class="shuruh-ayah-ref">${hiWithRegex(seg, rx)}</span>`;
        }
        if (isMatnParenToken(seg, bookKey)) {
          prevWasAyah = false;
          return `<span class="shuruh-matn-inline">${renderTextWithInlinePages(seg, rx, options.fnCtx)}</span>`;
        }
        if (!/^[\s0-9٠-٩()]+$/.test(seg)) {
          prevWasAyah = false;
        }
        return renderTextWithInlinePages(seg, rx, options.fnCtx);
      }

      prevWasAyah = false;
      return renderTextWithInlinePages(seg, rx, options.fnCtx);
    }).join('');

    return prefixHtml + bodyHtml;
  }

  /* ---- Smart Line Reflow & Block Structure Parser (Preserves 100% Verbatim Text) ---- */

  function hasVerifiedOpenDelimiter(accText, rawLines, fromIdx) {
    const pairs = [
      ['{', '}'],
      ['﴿', '﴾'],
      ['«', '»'],
      ['((', '))']
    ];
    for (const [openTok, closeTok] of pairs) {
      const lastOpen = accText.lastIndexOf(openTok);
      if (lastOpen === -1) continue;
      const lastClose = accText.lastIndexOf(closeTok);
      if (lastOpen > lastClose) {
        // Verify matching closeTok actually exists within the next 4 non-empty lines before another openTok
        let scanned = 0;
        for (let k = fromIdx; k < rawLines.length && scanned < 5; k++) {
          const t = rawLines[k].trim();
          if (!t) continue;
          if (EXPLICIT_MATN_HEADER_RE.test(t) || EXPLICIT_SHARH_HEADER_RE.test(t)) break;
          scanned++;
          const cPos = t.indexOf(closeTok);
          const oPos = t.indexOf(openTok);
          if (cPos !== -1 && (oPos === -1 || cPos < oPos)) {
            return true;
          }
          if (oPos !== -1) break;
        }
      }
    }
    return false;
  }

  function hasSharhHeaderAhead(entries, startIdx, maxLookahead) {
    let checked = 0;
    for (let k = startIdx; k < entries.length && checked < maxLookahead; k++) {
      const t = entries[k].text;
      if (EXPLICIT_MATN_HEADER_RE.test(t)) return false;
      if (EXPLICIT_SHARH_HEADER_RE.test(t)) return true;
      checked++;
    }
    return false;
  }

  function isStructuralLineBoundary(trimmed, entries, entryIdx) {
    if (!trimmed) return true;
    if (STANDALONE_PAGE_RE.test(trimmed)) return true;
    if (FOOTNOTE_BRACKET_RE.test(trimmed)) return true;
    if (EXPLICIT_MATN_HEADER_RE.test(trimmed)) return true;
    if (EXPLICIT_SHARH_HEADER_RE.test(trimmed)) return true;
    const qm = QALA_MUSANNIF_STANDALONE_RE.exec(trimmed);
    if (qm && (!qm[2].trim() || (entries && hasSharhHeaderAhead(entries, entryIdx + 1, 7)))) return true;
    if (isSubHeadingLine(trimmed)) return true;
    if (LIST_MARKER_RE.test(trimmed)) return true;
    if (matchLeadLabel(trimmed)) return true;
    return false;
  }

  function endsWithTerminalPunct(str) {
    // Ends with . ؟ ! : … even if followed by closing quotes/parens/footnote digits
    const cleaned = str.replace(/[\s»"')\][0-9٠-٩\u200E\u200F]+$/g, '');
    return /[.؟!:…]$/.test(cleaned);
  }

  function reflowSegmentLines(rawLines) {
    // Step 1: Collect non-empty lines with flag indicating whether a blank line preceded them
    const entries = [];
    let sawBlank = false;
    for (let i = 0; i < rawLines.length; i++) {
      const tr = rawLines[i].trim();
      if (!tr) {
        sawBlank = true;
        continue;
      }
      entries.push({ text: tr, afterBlank: sawBlank });
      sawBlank = false;
    }

    // Step 2: Merge PDF-wrapped visual lines while strictly preserving real paragraph & structural boundaries
    const rawTexts = entries.map(e => e.text);
    const merged = [];
    let i = 0;

    while (i < entries.length) {
      let cur = entries[i].text;

      // Special merge for split Hazimi lesson cover titles ("الدَّرْسُ (5) مِنْ" / "شَرْح مُخْتَصَرِ..." / "لِلشَّيْخِ" / ...)
      if (/^الدرس\s*\(?[0-9٠-٩]+\)?\s*من$/i.test(stripDiacritics(cur))) {
        let j = i + 1;
        while (j < entries.length && j <= i + 4) {
          const np = stripDiacritics(entries[j].text);
          if (/^(?:شرح\s+مختصر|للشيخ|احمد\s+بن\s+عمر|حفظه\s+الله)/.test(np)) {
            cur += ' ' + entries[j].text;
            j++;
          } else {
            break;
          }
        }
        merged.push(cur);
        i = j;
        continue;
      }

      // Do not merge onto standalone structural headers, footnotes, or standalone page dividers
      if (
        STANDALONE_PAGE_RE.test(cur) ||
        FOOTNOTE_BRACKET_RE.test(cur) ||
        EXPLICIT_MATN_HEADER_RE.test(cur) ||
        EXPLICIT_SHARH_HEADER_RE.test(cur) ||
        isSubHeadingLine(cur)
      ) {
        merged.push(cur);
        i++;
        continue;
      }

      const qmStart = QALA_MUSANNIF_STANDALONE_RE.exec(cur);
      if (qmStart && (!qmStart[2].trim() || hasSharhHeaderAhead(entries, i + 1, 7))) {
        merged.push(cur);
        i++;
        continue;
      }

      // Accumulate wrapped continuation lines belonging to the same paragraph
      let j = i + 1;
      while (j < entries.length) {
        const nextEntry = entries[j];
        const nextTxt = nextEntry.text;
        const openDelim = hasVerifiedOpenDelimiter(cur, rawTexts, j);

        // If an unclosed { / ﴿ / « / (( spans across a standalone [ص X] marker, absorb [ص X] inline so the verse/quote is unbroken!
        if (STANDALONE_PAGE_RE.test(nextTxt)) {
          if (
            openDelim ||
            (!endsWithTerminalPunct(cur) &&
              !/[،؛]$/.test(cur) &&
              cur.length >= 38 &&
              j + 1 < entries.length &&
              !isStructuralLineBoundary(entries[j + 1].text, entries, j + 1))
          ) {
            cur += ' ' + nextTxt;
            j++;
            continue;
          }
          break;
        }

        if (nextEntry.afterBlank && !openDelim) break;
        if (!openDelim && isStructuralLineBoundary(nextTxt, entries, j)) break;
        if (!openDelim && endsWithTerminalPunct(cur)) break;
        // Gentle breathing break for long transcribed audio lectures at clause-ending comma/semicolon
        if (!openDelim && cur.length >= 420 && /[،؛]$/.test(cur)) break;

        cur += ' ' + nextTxt;
        j++;
      }

      merged.push(cur);
      i = j;
    }

    return merged;
  }

  function renderSingleParagraphBlock(paraText, bookKey, rx, fnCtx) {
    const listMatch = LIST_MARKER_RE.exec(paraText);
    if (listMatch) {
      const markerTxt = listMatch[1].trim();
      const restTxt = listMatch[2].trim();
      return (
        `<div class="shuruh-list-item">` +
          `<span class="shuruh-list-marker">${hiWithRegex(markerTxt, rx)}</span>` +
          `<div class="shuruh-list-content">${formatParagraphInline(restTxt, bookKey, rx, { allowLeadLabel: true, fnCtx })}</div>` +
        `</div>`
      );
    }
    return `<p class="m-0 shuruh-para">${formatParagraphInline(paraText, bookKey, rx, { allowLeadLabel: true, fnCtx })}</p>`;
  }

  function appendFootnoteButtonsToLastBlock(htmlBlocks, btnsHtml) {
    if (!btnsHtml) return;
    for (let idx = htmlBlocks.length - 1; idx >= 0; idx--) {
      if (/<\/p>$/.test(htmlBlocks[idx])) {
        htmlBlocks[idx] = htmlBlocks[idx].replace(/<\/p>$/, btnsHtml + '</p>');
        return;
      }
      if (/<\/div><\/div>$/.test(htmlBlocks[idx]) && htmlBlocks[idx].includes('shuruh-list-item')) {
        htmlBlocks[idx] = htmlBlocks[idx].replace(/<\/div><\/div>$/, btnsHtml + '</div></div>');
        return;
      }
    }
    htmlBlocks.push(`<p class="m-0 shuruh-para">${btnsHtml}</p>`);
  }

  function formatCommentaryBodyHtml(rawText, bookKey, rx, cellFootnotes, bookTitle) {
    const text = String(rawText ?? '');
    if (!text.trim()) {
      return '<p class="text-xs text-[var(--muted-foreground)] m-0">لا يوجد نص متاح.</p>';
    }

    const fnList = Array.isArray(cellFootnotes)
      ? cellFootnotes.map((f, idx) => ({
          num: String(f.num || (idx + 1)),
          text: String(f.text || '').trim(),
          page: f.page ? String(f.page) : '',
          used: false
        })).filter(f => f.text)
      : [];
    const fnMap = new Map();
    for (const entry of fnList) {
      fnMap.set(entry.num, entry);
      fnMap.set(toAscii(entry.num), entry);
    }
    const fnCtx = {
      map: fnMap,
      rx: rx || null,
      sourceTitle: bookTitle ? `حاشية «${bookTitle}»` : 'حاشية الشرح'
    };

    const blocks = reflowSegmentLines(text.split('\n'));
    const htmlBlocks = [];
    let i = 0;
    let fallbackSeq = fnList.length;

    while (i < blocks.length) {
      const trimmed = blocks[i];

      // 1. Legacy [حاشية: ...] lines: never dump at bottom; hide & anchor as interactive popup button on preceding paragraph
      if (FOOTNOTE_BRACKET_RE.test(trimmed)) {
        let legacyBtns = '';
        while (i < blocks.length && FOOTNOTE_BRACKET_RE.test(blocks[i])) {
          const parsedFn = parseFootnoteLine(blocks[i]);
          if (parsedFn && window.EncyclopediaFootnotes) {
            const numMatch = /^\(([0-9٠-٩]{1,3})\)\s*([\s\S]+)$/.exec(parsedFn);
            const fnNum = numMatch ? numMatch[1] : String(++fallbackSeq);
            const fnBody = numMatch ? numMatch[2].trim() : parsedFn;
            const fnId = window.EncyclopediaFootnotes.register('shuruh', {
              num: fnNum,
              text: fnBody,
              source: fnCtx.sourceTitle
            });
            legacyBtns += window.EncyclopediaFootnotes.renderButton(fnId, fnNum);
          }
          i++;
        }
        appendFootnoteButtonsToLastBlock(htmlBlocks, legacyBtns);
        continue;
      }

      // 2. Quoted Matn Section: (المتن) or قال المصنف رحمه الله تعالى: followed by (الشرح) / الشرح:
      const isExplicitMatn = EXPLICIT_MATN_HEADER_RE.test(trimmed);
      const qalaMatnMatch = !isExplicitMatn ? QALA_MUSANNIF_STANDALONE_RE.exec(trimmed) : null;
      let startsMatnBox = false;
      let matnOriginLabel = '';
      let firstMatnLine = '';

      if (isExplicitMatn) {
        startsMatnBox = true;
        matnOriginLabel = trimmed;
      } else if (qalaMatnMatch) {
        // Check if (الشرح) / الشرح: appears ahead before another Matn header, or if in Ruhayli at end of short Matn-only cell
        let sharhIdx = -1;
        for (let k = i + 1; k < Math.min(blocks.length, i + 16); k++) {
          if (EXPLICIT_MATN_HEADER_RE.test(blocks[k]) || QALA_MUSANNIF_STANDALONE_RE.test(blocks[k])) break;
          if (EXPLICIT_SHARH_HEADER_RE.test(blocks[k])) {
            sharhIdx = k;
            break;
          }
        }
        if (sharhIdx !== -1 || (bookKey === 'ruhayli' && !qalaMatnMatch[2].trim() && blocks.length - i <= 5)) {
          startsMatnBox = true;
          matnOriginLabel = qalaMatnMatch[1].trim();
          firstMatnLine = (qalaMatnMatch[2] || '').trim();
        }
      } else if (i === 0 && bookKey === 'ruhayli' && !EXPLICIT_SHARH_HEADER_RE.test(trimmed)) {
        let sharhIdx = -1;
        for (let k = 1; k < Math.min(blocks.length, 7); k++) {
          if (EXPLICIT_MATN_HEADER_RE.test(blocks[k]) || QALA_MUSANNIF_STANDALONE_RE.test(blocks[k])) break;
          if (EXPLICIT_SHARH_HEADER_RE.test(blocks[k])) {
            sharhIdx = k;
            break;
          }
        }
        if (sharhIdx !== -1) {
          startsMatnBox = true;
          matnOriginLabel = 'متن المختصر';
          firstMatnLine = trimmed;
        }
      }

      if (startsMatnBox) {
        const matnBodyLines = [];
        if (firstMatnLine) matnBodyLines.push(firstMatnLine);
        let k = i + 1;
        while (k < blocks.length) {
          if (EXPLICIT_SHARH_HEADER_RE.test(blocks[k]) || EXPLICIT_MATN_HEADER_RE.test(blocks[k])) break;
          // Guard if (المتن) had no explicit (الشرح): stop after 12 blocks
          if (k - i > 12) break;
          matnBodyLines.push(blocks[k]);
          k++;
        }
        if (matnBodyLines.length > 0) {
          const matnJoinedHtml = reflowSegmentLines(matnBodyLines).map(mLine => {
            if (STANDALONE_PAGE_RE.test(mLine)) {
              const pLbl = mLine.slice(1, -1).trim();
              return `<span class="shuruh-page-badge shuruh-page-badge-inline">${hiWithRegex(pLbl, rx)}</span>`;
            }
            return `<p class="m-0 shuruh-para">${formatParagraphInline(mLine, bookKey, rx, { allowLeadLabel: false, fnCtx })}</p>`;
          }).join('');

          htmlBlocks.push(
            `<div class="shuruh-quoted-matn-box">` +
              `<div class="shuruh-quoted-matn-head">` +
                `<span class="shuruh-quoted-matn-badge">نص المتن المشروح</span>` +
                `<span class="shuruh-quoted-matn-origin">${hiWithRegex(matnOriginLabel, rx)}</span>` +
              `</div>` +
              `<div class="shuruh-quoted-matn-body">${matnJoinedHtml}</div>` +
            `</div>`
          );
          i = k;
          continue;
        }
      }

      // 3. Explicit Sharh Section Divider: (الشرح) or الشرح:
      const sharhMatch = EXPLICIT_SHARH_HEADER_RE.exec(trimmed);
      if (sharhMatch) {
        const originLbl = sharhMatch[1].trim();
        const trailingSharh = (sharhMatch[2] || '').trim();
        htmlBlocks.push(
          `<div class="shuruh-section-divider" role="separator">` +
            `<span class="shuruh-section-chip">الشرح والتفصيل</span>` +
            `<span class="shuruh-section-origin">${hiWithRegex(originLbl, rx)}</span>` +
          `</div>`
        );
        if (trailingSharh) {
          htmlBlocks.push(renderSingleParagraphBlock(trailingSharh, bookKey, rx, fnCtx));
        }
        i++;
        continue;
      }

      // 4. Standalone Page Divider
      if (STANDALONE_PAGE_RE.test(trimmed)) {
        const label = trimmed.slice(1, -1).trim();
        htmlBlocks.push(
          `<div class="shuruh-page-divider" role="separator" aria-label="${esc(label)}">` +
            `<span class="shuruh-page-badge shuruh-page-badge-inline">${hiWithRegex(label, rx)}</span>` +
          `</div>`
        );
        i++;
        continue;
      }

      // 5. Sub-headings like [خطبة الكتاب], (فَصْلٌ), (الدرس الرابع)
      if (isSubHeadingLine(trimmed)) {
        htmlBlocks.push(
          `<div class="shuruh-sub-heading">${renderTextWithInlinePages(trimmed, rx, fnCtx)}</div>`
        );
        i++;
        continue;
      }

      // 6. Standard Paragraph or Numbered/Divided List Item
      htmlBlocks.push(renderSingleParagraphBlock(trimmed, bookKey, rx, fnCtx));
      i++;
    }

    // Attach any structured cell.footnotes that had no inline {{FN:n}} anchor cleanly to the end of the last paragraph
    if (window.EncyclopediaFootnotes) {
      let leftoverBtns = '';
      for (const entry of fnList) {
        if (!entry.used) {
          entry.used = true;
          const fnId = window.EncyclopediaFootnotes.register('shuruh', {
            num: entry.num,
            text: entry.text,
            page: entry.page || '',
            source: fnCtx.sourceTitle
          });
          leftoverBtns += window.EncyclopediaFootnotes.renderButton(fnId, entry.num);
        }
      }
      appendFootnoteButtonsToLastBlock(htmlBlocks, leftoverBtns);
    }

    let outHtml = htmlBlocks.join('');
    if (
      bookKey === 'tahbir' &&
      window.TAHBIR_AALAM_MASADIR_UI &&
      typeof window.TAHBIR_AALAM_MASADIR_UI.linkifyHtml === 'function'
    ) {
      outHtml = window.TAHBIR_AALAM_MASADIR_UI.linkifyHtml(outHtml);
    }
    return outHtml;
  }

  /* -------------------- Top 9-Books Directory Shelf (7 Primary + 2 Enrichment) -------------------- */

  function renderBooksDirectory() {
    const panel = document.getElementById('shuruhBooksDirectoryPanel');
    const grid = document.getElementById('shuruhBooksDirectoryGrid');
    const btn = document.getElementById('shuruhBooksDirToggleBtn');
    if (!panel || !grid) return;

    panel.classList.toggle('hidden', !shuruhState.booksDirectoryOpen);
    if (btn) {
      btn.setAttribute('aria-expanded', shuruhState.booksDirectoryOpen ? 'true' : 'false');
      btn.textContent = shuruhState.booksDirectoryOpen
        ? 'إخفاء بطاقات التعريف بالشروح التسعة ✕'
        : 'بطاقات التعريف بالشروح التسعة ومصوراتها (7 + 2)';
    }

    if (!shuruhState.booksDirectoryOpen) return;
    const idx = getShuruhIndex();
    if (!idx.ready) return;

    const renderDirCard = (b, isEnrich) => {
      const covCls = b.isPartial
        ? 'tint-warning text-[var(--warning)]'
        : 'tint-success text-[var(--success)]';
      const covTxt = b.isPartial
        ? (isEnrich ? `مربوط على ${b.availableSubIssues} من 576 جزئية` : `شرح قطعة (${b.availableSubIssues} من 576 جزئية)`)
        : (isEnrich ? 'مربوط على كامل الـ 576 جزئية' : 'شرح كامل (576 من 576 جزئية)');
      const badgeCls = isEnrich
        ? 'bg-[var(--chart-1)] text-white'
        : 'bg-[var(--primary)] text-[var(--primary-foreground)]';
      const dispNum = b.groupOrder || b.order;

      return `
        <div class="p-3.5 rounded-xl bg-[var(--content)] border ${isEnrich ? 'border-[var(--chart-1)]/40' : 'border-[var(--card-border)]'} flex flex-col justify-between gap-2.5">
          <div class="space-y-1.5">
            <div class="flex items-center justify-between gap-2 flex-wrap">
              <span class="inline-flex items-center justify-center w-6 h-6 rounded-lg ${badgeCls} text-xs font-bold">${dispNum}</span>
              <span class="px-2 py-0.5 rounded-full border text-[11px] font-bold ${covCls}">${esc(covTxt)}</span>
            </div>
            <div class="text-xs sm:text-sm font-bold text-[var(--foreground)] leading-snug">${esc(b.title)}</div>
            <div class="text-xs font-semibold ${isEnrich ? 'text-[var(--chart-1)]' : 'text-[var(--primary)]'} leading-snug">${esc(b.author)}</div>
            <div class="text-[11px] text-[var(--muted-foreground)]">${esc(b.edition || '')}</div>
            ${b.coverageNote ? `<p class="text-[11px] prose-ar text-[var(--muted-foreground)] m-0 pt-1 border-t border-[var(--card-border)]">${esc(b.coverageNote)}</p>` : ''}
          </div>
          ${b.driveUrl ? `
            <div class="pt-2 border-t border-[var(--card-border)] flex items-center justify-end">
              <a
                href="${esc(b.driveUrl)}"
                target="_blank"
                rel="noopener noreferrer"
                class="px-2.5 py-1 rounded-lg bg-[var(--card)] border border-[var(--border)] text-[11px] font-bold text-[var(--link)] hover:border-[var(--primary)] transition"
              >فتح المصورة في قوقل درايف ↗</a>
            </div>
          ` : ''}
        </div>
      `;
    };

    const primaryHtml = idx.primaryBooks.map(b => renderDirCard(b, false)).join('');
    const enrichmentHtml = idx.enrichmentBooks.map(b => renderDirCard(b, true)).join('');

    grid.className = 'space-y-4';
    grid.innerHTML = `
      <div class="space-y-2">
        <div class="text-xs font-bold text-[var(--primary)]">أولاً: شروح «مختصر التحرير» السبعة بترتيبها الزمني (1–7):</div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">${primaryHtml}</div>
      </div>
      ${idx.enrichmentBooks.length ? `
        <div class="space-y-2 pt-3 border-t border-[var(--card-border)]">
          <div class="text-xs font-bold text-[var(--chart-1)]">ثانياً: لمن أراد الاستزادة (شَرحان مرجعيّان بنصّهما الحرفي الكامل — 1–2):</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">${enrichmentHtml}</div>
        </div>
      ` : ''}
    `;
  }

  /* -------------------- Sidebar & Main Detail Rendering -------------------- */

  function renderCategoryButtons() {
    document.querySelectorAll('.shuruh-cat-btn').forEach(btn => {
      const active = btn.dataset.shuruhCat === shuruhState.category;
      btn.classList.toggle('active-tab', active);
      btn.classList.toggle('inactive-tab', !active);
    });
  }

  function isShuruhRoadmapVisible() {
    return Boolean(
      shuruhState.showRoadmap &&
      shuruhState.category === 'all' &&
      !shuruhState.query.trim() &&
      !shuruhState.deepSearchActive
    );
  }
  window.isShuruhRoadmapVisible = isShuruhRoadmapVisible;

  function renderShuruhTab(opts) {
    const options = opts || {};
    syncStickyHeaderOffset();
    renderCategoryButtons();
    renderBooksDirectory();

    const showRoadmap = isShuruhRoadmapVisible();
    const roadmapPanel = document.getElementById('shuruhRoadmapPanel');
    const masterDetailGrid = document.getElementById('shuruhMasterDetailGrid');
    if (roadmapPanel) roadmapPanel.classList.toggle('hidden', !showRoadmap);
    if (masterDetailGrid) masterDetailGrid.classList.toggle('hidden', showRoadmap);

    const resetBtn = document.getElementById('shuruhResetFiltersBtn');
    const hasFilters = shuruhState.category !== 'all' || shuruhState.query.trim().length > 0;
    if (resetBtn) resetBtn.classList.toggle('hidden', !hasFilters);

    const deepBtn = document.getElementById('shuruhDeepSearchBtn');
    if (deepBtn) {
      deepBtn.classList.toggle('tint-primary', shuruhState.query.trim().length >= 2);
    }

    if (showRoadmap) {
      if (typeof window.renderRoadmapInto === 'function') {
        window.renderRoadmapInto('shuruhRoadmapGrid', 'shuruh');
      }
      const countEl = document.getElementById('shuruhFilteredCount');
      if (countEl) countEl.textContent = getIssuesList().length || 150;
      if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
      return;
    }

    if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();

    const idx = getShuruhIndex();
    if (!idx.ready) return;

    const filtered = getFilteredIssues();
    const countEl = document.getElementById('shuruhFilteredCount');
    if (countEl) countEl.textContent = filtered.length;

    const listEl = document.getElementById('shuruhIssueList');
    const detailEl = document.getElementById('shuruhDetail');
    if (!listEl || !detailEl) return;

    if (filtered.length === 0) {
      listEl.innerHTML = `<div class="p-4 text-center text-xs text-[var(--muted-foreground)]">لا توجد مسائل مطابقة في الفهرس.</div>`;
      detailEl.innerHTML = `
        <div class="p-8 text-center space-y-3">
          <div class="text-base font-bold">لا توجد مسائل مطابقة في عناوين الفهرس أو المتن</div>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0">
            إذا كنت تبحث عن عبارة دقيقة أو علمٍ أو فرعٍ فقهيٍّ داخل بطون الشروح التسعة كلها (الشروح السبعة وخانتَي الاستزادة)، اضغط الزر أدناه لفحص جميع حزم الشروح:
          </p>
          <div class="flex items-center justify-center gap-2.5 flex-wrap pt-1">
            ${shuruhState.query.trim().length >= 2 ? `
              <button type="button" onclick="runShuruhDeepSearch()" class="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
                البحث الشامل في نصوص الشروح التسعة عن «${esc(shuruhState.query.trim())}»
              </button>
            ` : ''}
            <button type="button" onclick="resetShuruhFilters()" class="px-4 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold hover:border-[var(--primary)] transition">
              إعادة ضبط الفلاتر
            </button>
          </div>
        </div>
      `;
      return;
    }

    // Ensure selectedIssueId is within filtered
    if (!filtered.some(i => i.id === shuruhState.selectedIssueId)) {
      shuruhState.selectedIssueId = filtered[0].id;
      shuruhState.selectedSubIssueId = null;
    }

    const selectedIssue = filtered.find(i => i.id === shuruhState.selectedIssueId) || filtered[0];
    const activeSubs = getSubsForParent(selectedIssue.id) || [];
    const qRaw = shuruhState.query.trim();
    const qAscii = toAscii(qRaw);
    const qNorm = normAr(qAscii);
    const rx = buildHighlightRegex(qRaw);

    if (activeSubs.length > 0) {
      const exactSid = /^\d+\.\d+$/.test(qAscii) ? qAscii : null;
      if (exactSid && activeSubs.some(s => String(s.id) === exactSid)) {
        shuruhState.selectedSubIssueId = exactSid;
      } else {
        const currentValid = activeSubs.some(s => String(s.id) === String(shuruhState.selectedSubIssueId));
        if (!currentValid) {
          const matchedSub = qNorm ? activeSubs.find(s => subMatchesQuery(s.id, qNorm, idx)) : null;
          shuruhState.selectedSubIssueId = String((matchedSub || activeSubs[0]).id);
        }
      }
    }

    const availMap = idx.manifest.availCounts || {};

    // Render Sidebar (150 issues expanding into sub-issues, matching Tab 2)
    listEl.innerHTML = filtered.map(item => {
      const active = item.id === selectedIssue.id;
      const subs = getSubsForParent(item.id) || [];
      const subBadge = subs.length
        ? `<span class="px-1.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-[10px] font-bold">${subs.length} جزئية</span>`
        : '';

      const subTreeHtml = (active && subs.length) ? `
        <div class="mt-1.5 mr-2 pr-2 border-r-2 border-[var(--primary)] space-y-1">
          ${subs.map(s => {
            const sidStr = String(s.id);
            const isSubActive = sidStr === String(shuruhState.selectedSubIssueId);
            const avCnt = availMap[sidStr] || 8;
            return `
              <button
                type="button"
                onclick="selectShuruhSubIssue(${item.id}, '${esc(sidStr)}')"
                class="w-full text-right px-2 py-1.5 rounded-md text-[11px] leading-snug transition flex items-start justify-between gap-1.5 ${
                  isSubActive
                    ? 'bg-[var(--primary)] text-[var(--primary-foreground)] font-bold shadow-sm'
                    : 'bg-[var(--card)] hover:bg-[var(--content)] text-[var(--foreground)] border border-[var(--card-border)]'
                }"
              >
                <span class="flex items-start gap-1.5 min-w-0">
                  <span class="shrink-0 font-bold opacity-90">${esc(sidStr)}</span>
                  <span class="min-w-0">${hiWithRegex(s.shortTitle || s.title, rx)}</span>
                </span>
                <span class="shrink-0 px-1.5 py-0.5 rounded text-[10px] font-bold ${isSubActive ? 'bg-white/20 text-white' : 'bg-[var(--content)] text-[var(--muted-foreground)]'}" title="${avCnt} شروح متاحة">${avCnt}/8</span>
              </button>
            `;
          }).join('')}
        </div>
      ` : '';

      return `
        <div>
          <button
            type="button"
            onclick="selectShuruhIssue(${item.id})"
            class="w-full text-right p-2.5 rounded-lg border transition ${
              active
                ? 'tint-primary border text-[var(--foreground)] font-bold'
                : 'bg-[var(--content)] border-transparent hover:border-[var(--border)] text-[var(--foreground)]'
            }"
          >
            <div class="flex items-center justify-between gap-1.5 text-xs flex-wrap">
              <div class="flex items-center gap-1.5">
                <span class="px-1.5 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-semibold">${item.id}</span>
                ${subBadge}
              </div>
              <span class="text-[var(--muted-foreground)] text-[11px] truncate max-w-[140px]">${esc(item.categoryLabel)}</span>
            </div>
            <div class="text-xs sm:text-sm mt-1 leading-snug">${hiWithRegex(item.shortTitle, rx)}</div>
          </button>
          ${subTreeHtml}
        </div>
      `;
    }).join('');

    // Ensure chunk for selectedIssue.id is loaded, then render detail
    if (!isChunkLoadedForIssue(selectedIssue.id)) {
      const targetChunk = idx.manifest.issueToChunk[String(selectedIssue.id)];
      shuruhState.loadingChunkFile = targetChunk;
      shuruhState.chunkError = null;
      renderShuruhDetail(selectedIssue, activeSubs, filtered, rx);

      ensureChunkForIssue(selectedIssue.id)
        .then(() => {
          shuruhState.loadingChunkFile = null;
          shuruhState.chunkError = null;
          if (shuruhState.selectedIssueId === selectedIssue.id) {
            const curFiltered = getFilteredIssues();
            const curSubs = getSubsForParent(selectedIssue.id) || [];
            renderShuruhDetail(selectedIssue, curSubs, curFiltered, buildHighlightRegex(shuruhState.query.trim()));
            if (options.scrollToBookKey) {
              scrollToBookCard(options.scrollToBookKey);
            }
          }
        })
        .catch(err => {
          shuruhState.loadingChunkFile = null;
          shuruhState.chunkError = err && err.message ? err.message : 'تعذّر تحميل حزمة الشروح';
          if (shuruhState.selectedIssueId === selectedIssue.id) {
            renderShuruhDetail(selectedIssue, activeSubs, filtered, rx);
          }
        });
    } else {
      shuruhState.loadingChunkFile = null;
      shuruhState.chunkError = null;
      renderShuruhDetail(selectedIssue, activeSubs, filtered, rx);
      if (options.scrollToBookKey) {
        scrollToBookCard(options.scrollToBookKey);
      }
    }
  }

  function computePrevNextSubIssue(selectedIssue, activeSubIdx, activeSubs, filteredIssues) {
    let prevTarget = null;
    let nextTarget = null;

    if (activeSubIdx > 0) {
      const ps = activeSubs[activeSubIdx - 1];
      prevTarget = { parentId: selectedIssue.id, subId: String(ps.id), label: `الجزئية السابقة (${ps.id}): ${ps.shortTitle}` };
    } else {
      const pIdx = filteredIssues.findIndex(i => i.id === selectedIssue.id);
      if (pIdx > 0) {
        const prevIssue = filteredIssues[pIdx - 1];
        const prevIssueSubs = getSubsForParent(prevIssue.id) || [];
        if (prevIssueSubs.length > 0) {
          const lastSub = prevIssueSubs[prevIssueSubs.length - 1];
          prevTarget = { parentId: prevIssue.id, subId: String(lastSub.id), label: `الجزئية السابقة (${lastSub.id}): ${lastSub.shortTitle}` };
        }
      }
    }

    if (activeSubIdx < activeSubs.length - 1) {
      const ns = activeSubs[activeSubIdx + 1];
      nextTarget = { parentId: selectedIssue.id, subId: String(ns.id), label: `الجزئية التالية (${ns.id}): ${ns.shortTitle}` };
    } else {
      const pIdx = filteredIssues.findIndex(i => i.id === selectedIssue.id);
      if (pIdx >= 0 && pIdx < filteredIssues.length - 1) {
        const nextIssue = filteredIssues[pIdx + 1];
        const nextIssueSubs = getSubsForParent(nextIssue.id) || [];
        if (nextIssueSubs.length > 0) {
          const firstSub = nextIssueSubs[0];
          nextTarget = { parentId: nextIssue.id, subId: String(firstSub.id), label: `الجزئية التالية (${firstSub.id}): ${firstSub.shortTitle}` };
        }
      }
    }

    return { prevTarget, nextTarget };
  }

  function renderShuruhDetail(selectedIssue, activeSubs, filteredIssues, rx) {
    const detailEl = document.getElementById('shuruhDetail');
    const idx = getShuruhIndex();
    if (!detailEl || !idx.ready || !activeSubs.length) return;

    if (window.EncyclopediaFootnotes) {
      window.EncyclopediaFootnotes.clearScope('shuruh');
    }

    let activeSubIdx = activeSubs.findIndex(s => String(s.id) === String(shuruhState.selectedSubIssueId));
    if (activeSubIdx < 0) {
      activeSubIdx = 0;
      shuruhState.selectedSubIssueId = String(activeSubs[0].id);
    }
    const activeSub = activeSubs[activeSubIdx];
    const sid = String(activeSub.id);
    const { prevTarget, nextTarget } = computePrevNextSubIssue(selectedIssue, activeSubIdx, activeSubs, filteredIssues);

    // Sub-issue pills bar (Uniform CSS Grid)
    const subPillsHtml = activeSubs.map(s => {
      const sIdStr = String(s.id);
      const isCur = sIdStr === sid;
      return `
        <button
          type="button"
          onclick="selectShuruhSubIssue(${selectedIssue.id}, '${esc(sIdStr)}')"
          class="h-full w-full text-right px-3 py-2.5 rounded-xl border text-xs transition flex items-start gap-2 ${
            isCur
              ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] font-bold shadow-sm'
              : 'bg-[var(--content)] border-[var(--border)] hover:border-[var(--primary)] text-[var(--foreground)]'
          }"
        >
          <span class="px-1.5 py-0.5 rounded text-[11px] font-bold shrink-0 mt-0.5 ${isCur ? 'bg-white/20' : 'bg-[var(--secondary)] text-[var(--secondary-foreground)]'}">${esc(sIdStr)}</span>
          <span class="leading-snug flex-1 min-w-0">${hiWithRegex(s.shortTitle || s.title, rx)}</span>
        </button>
      `;
    }).join('');

    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const subShuruhData = store[sid] || null;
    const primaryAvailCount = (idx.manifest.primaryAvailCounts && idx.manifest.primaryAvailCounts[sid] != null)
      ? idx.manifest.primaryAvailCounts[sid]
      : (subShuruhData ? idx.primaryBooks.filter(b => subShuruhData[b.key] && subShuruhData[b.key].available).length : 0);
    const enrichmentAvailCount = (idx.manifest.enrichmentAvailCounts && idx.manifest.enrichmentAvailCounts[sid] != null)
      ? idx.manifest.enrichmentAvailCounts[sid]
      : (subShuruhData ? idx.enrichmentBooks.filter(b => subShuruhData[b.key] && subShuruhData[b.key].available).length : 0);
    const availCount = primaryAvailCount + enrichmentAvailCount;

    const fontRem = FONT_SIZES_REM[shuruhState.fontStep] || 1.0;

    // Helper to render one commentary card (primary 1..7 or enrichment 1..2)
    const renderBookCard = (book, isEnrich) => {
      const cell = subShuruhData[book.key] || { available: false, pageCitation: '', text: '' };
      const isAvail = Boolean(cell.available);
      const isOpen = isAvail
        ? Boolean(shuruhState.openBooks[book.key])
        : Boolean(shuruhState.openUnavailableInfo[book.key]);

      const textMatchCount = (isAvail && rx) ? countMatchesWithRegex(cell.text, rx) : 0;
      const matchedCellFootnotes = (isAvail && rx && Array.isArray(cell.footnotes) && cell.footnotes.length)
        ? cell.footnotes.filter(fn => {
            if (!fn || !fn.text) return false;
            rx.lastIndex = 0;
            return rx.test(fn.text);
          })
        : [];
      const fnMatchCount = (isAvail && rx && matchedCellFootnotes.length)
        ? matchedCellFootnotes.reduce((acc, fn) => acc + countMatchesWithRegex(fn.text, rx), 0)
        : 0;
      const matchCount = textMatchCount + fnMatchCount;
      const bookDriveUrl = cell.driveUrl || book.driveUrl || '';
      const dispNum = book.groupOrder || book.order;

      const pdfRangeLabel = (cell.pdfPageStart && cell.pdfPageEnd)
        ? (cell.pdfPageStart === cell.pdfPageEnd ? `PDF ص ${cell.pdfPageStart}` : `PDF ص ${cell.pdfPageStart}–${cell.pdfPageEnd}`)
        : (cell.pdfPageStart ? `PDF ص ${cell.pdfPageStart}` : '');

      const fnCount = Array.isArray(cell.footnotes) ? cell.footnotes.length : 0;
      const fnShortLabel = fnCount > 0
        ? (fnCount === 1 ? 'هامش واحد' : (fnCount === 2 ? 'هامشَان' : (fnCount <= 10 ? `${fnCount} هوامش` : `${fnCount} هامشاً`)))
        : '';
      const inlineMetaParts = [];
      if (isAvail) {
        if (cell.pageCitation) inlineMetaParts.push(cell.pageCitation);
        if (fnShortLabel) inlineMetaParts.push(fnShortLabel);
      } else {
        inlineMetaParts.push(isEnrich ? 'غير مفرد بمبحث مقابل' : 'غير مشروح في هذه القطعة');
      }
      const inlineMetaHtml = inlineMetaParts.length
        ? `<span class="inline-flex items-center px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-semibold text-[var(--muted-foreground)]" title="${isAvail ? 'العزو وعدد الهوامش المنبثقة' : 'بيان النطاق'}">${esc(inlineMetaParts.join(' • '))}</span>`
        : '';

      const sharedList = Array.isArray(cell.sharedWith) ? cell.sharedWith : [];
      const sharedHtml = (isAvail && isOpen && sharedList.length > 0) ? `
        <div class="px-3.5 py-2.5 rounded-lg tint-chart1 border text-xs flex flex-wrap items-center gap-1.5">
          <span class="font-bold text-[var(--chart-1)]">تنبيه منهجي:</span>
          <span class="text-[var(--foreground)]">دمج الشارح الكلام على هذه الجزئية في موضعٍ متصلٍ مع:</span>
          ${sharedList.map(partnerSid => {
            const pEntry = idx.subById.get(String(partnerSid));
            const pParentId = pEntry ? pEntry.parent.id : parseInt(String(partnerSid).split('.')[0], 10);
            const pTitle = pEntry ? pEntry.sub.shortTitle : '';
            return `
              <button
                type="button"
                onclick="selectShuruhSubIssue(${pParentId}, '${esc(partnerSid)}', '${esc(book.key)}')"
                class="px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--border)] font-bold text-[var(--link)] hover:border-[var(--primary)] transition"
                title="${esc(pTitle)}"
              >الجزئية ${esc(partnerSid)} ←</button>
            `;
          }).join('')}
        </div>
      ` : '';

      const fnSearchMatchesHtml = (isAvail && isOpen && matchedCellFootnotes.length > 0 && window.EncyclopediaFootnotes) ? `
        <div class="px-3.5 py-2.5 rounded-xl tint-warning border space-y-1.5 text-xs">
          <div class="font-bold text-[var(--warning)]">
            مطابقات البحث داخل حواشي هذا الشرح (${matchedCellFootnotes.length} ${matchedCellFootnotes.length === 1 ? 'حاشية' : 'حواشٍ'}):
          </div>
          <div class="space-y-1.5">
            ${matchedCellFootnotes.slice(0, 6).map(fn => {
              const fnId = window.EncyclopediaFootnotes.register('shuruh', {
                num: fn.num,
                text: fn.text,
                html: hiWithRegex(fn.text, rx),
                page: fn.page || '',
                source: `حاشية «${book.title}»`
              });
              return `
                <div class="p-2 rounded-lg bg-[var(--card)] border border-[var(--card-border)] flex items-start gap-2 prose-ar">
                  ${window.EncyclopediaFootnotes.renderButton(fnId, fn.num)}
                  <span class="flex-1 text-[var(--foreground)]">${hiWithRegex(fn.text, rx)}${fn.page ? ` <span class="text-[11px] text-[var(--muted-foreground)]">[${esc(fn.page)}]</span>` : ''}</span>
                </div>
              `;
            }).join('')}
            ${matchedCellFootnotes.length > 6 ? `<div class="text-[11px] text-[var(--muted-foreground)]">وهناك ${matchedCellFootnotes.length - 6} حواشٍ مطابقة أخرى داخل النص (تظهر مميّزة عند فتح رقم الهامش).</div>` : ''}
          </div>
        </div>
      ` : '';

      let expandedPanelHtml = '';
      if (isOpen && isAvail) {
        expandedPanelHtml = `
          <div class="px-3.5 sm:px-5 pb-4 sm:pb-5 pt-3 border-t border-[var(--card-border)] space-y-3.5 bg-[var(--card)] rounded-b-xl">
            <!-- Documentation & Actions Toolbar -->
            <div class="p-2.5 sm:p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs">
              <div class="flex flex-wrap items-center gap-1.5 min-w-0">
                <span class="px-2 py-0.5 rounded-md ${isEnrich ? 'tint-chart1 text-[var(--chart-1)]' : 'tint-primary text-[var(--primary)]'} border font-bold">
                  العزو: ${esc(cell.pageCitation || 'موثّق')}
                </span>
                ${pdfRangeLabel ? `
                  <span class="px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--card-border)] font-semibold text-[var(--muted-foreground)]">
                    ${esc(pdfRangeLabel)}
                  </span>
                ` : ''}
                ${book.edition ? `
                  <span class="text-[11px] text-[var(--muted-foreground)]">${esc(book.edition)}</span>
                ` : ''}
              </div>

              <div class="flex items-center gap-2 shrink-0 self-end sm:self-center">
                ${bookDriveUrl ? `
                  <a
                    href="${esc(bookDriveUrl)}"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="px-2.5 py-1 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition shrink-0"
                    title="فتح النسخة المصورة PDF في قوقل درايف (${esc(pdfRangeLabel)})"
                  >المصورة PDF ↗</a>
                ` : ''}
                <div class="card-actions-group">
                  <button
                    type="button"
                    onclick="copyDeepLink('shuruh/${esc(sid)}/${esc(book.key)}', '${esc(book.title)} — ${esc(sid)}')"
                    class="card-action-icon"
                    title="نسخ رابط مباشر لهذا الشرح في هذه الجزئية"
                    aria-label="نسخ رابط الموضع"
                  >🔗</button>
                  <button
                    type="button"
                    onclick="copySingleSharhWithCitation('${esc(sid)}', '${esc(book.key)}')"
                    class="card-action-icon"
                    title="نسخ الشرح الكامل مع العزو"
                    aria-label="نسخ الشرح مع العزو"
                  >📋</button>
                  <button
                    type="button"
                    onclick="openSuggestionForShuruh('${esc(sid)}', '${esc(book.key)}')"
                    class="card-action-icon card-action-icon--note"
                    title="إرسال ملاحظة على هذا الشرح"
                    aria-label="إرسال ملاحظة"
                  >💬</button>
                </div>
              </div>
            </div>

            ${sharedHtml}
            ${fnSearchMatchesHtml}
            ${book.key === 'tahbir' && window.TAHBIR_AALAM_MASADIR_UI && typeof window.TAHBIR_AALAM_MASADIR_UI.renderTahbirLinkerBar === 'function'
              ? window.TAHBIR_AALAM_MASADIR_UI.renderTahbirLinkerBar()
              : ''}

            <!-- Full Unabridged Formatted Commentary Text -->
            <div
              class="prose-ar shuruh-reading-surface${shuruhState.wideLineSpacing ? ' shuruh-spacing-wide' : ''}${!shuruhState.showInlinePages ? ' shuruh-hide-inline-pages' : ''}"
              style="font-size: ${fontRem}rem;"
              dir="rtl"
            >
              ${formatCommentaryBodyHtml(cell.text, book.key, rx, cell.footnotes, book.title)}
            </div>
          </div>
        `;
      } else if (isOpen && !isAvail) {
        expandedPanelHtml = `
          <div class="px-4 py-3.5 border-t border-[var(--card-border)] bg-[var(--content)]/60 rounded-b-xl space-y-2 text-xs">
            <div class="font-bold text-[var(--warning)]">بيان نطاق الشرح في هذا المصدر:</div>
            <p class="prose-ar text-[var(--muted-foreground)] m-0">
              ${esc(book.coverageNote || 'هذا الموضع غير مشمول في القطعة المشروحة من هذا الكتاب.')}
            </p>
            ${bookDriveUrl ? `
              <div class="pt-1">
                <a
                  href="${esc(bookDriveUrl)}"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1 text-[var(--link)] font-bold hover:underline"
                >الاطلاع على مصورة الكتاب في قوقل درايف ↗</a>
              </div>
            ` : ''}
          </div>
        `;
      }

      const cardBorderCls = isOpen && isAvail
        ? 'shuruh-card-open bg-[var(--card)]'
        : (isAvail
          ? (isEnrich
            ? 'bg-[var(--card)] border-[var(--chart-1)]/35 hover:border-[var(--chart-1)]'
            : 'bg-[var(--card)] border-[var(--border)] hover:border-[var(--primary)]')
          : 'bg-[var(--content)]/65 border-[var(--card-border)] opacity-80 hover:opacity-100');

      const orderBadgeCls = isAvail
        ? (isOpen
          ? (isEnrich ? 'bg-[var(--chart-1)] text-white' : 'bg-[var(--primary)] text-[var(--primary-foreground)]')
          : (isEnrich ? 'tint-chart1 border text-[var(--chart-1)]' : 'tint-primary border text-[var(--primary)]'))
        : 'bg-[var(--secondary)] text-[var(--muted-foreground)]';

      const stickyHeaderCls = isOpen && isAvail ? 'shuruh-open-sticky-header' : '';

      return `
        <div id="shuruh-book-card-${esc(book.key)}" class="rounded-xl border transition ${cardBorderCls}">
          <div
            onclick="if(!event.target.closest('button,a')){toggleShuruhBook('${esc(book.key)}', ${isAvail});}"
            class="${stickyHeaderCls} p-3 sm:p-3.5 flex items-center justify-between gap-2.5 cursor-pointer"
          >
            <!-- Right Side: Order + Exact Title + Author & Quiet Inline Page/Footnotes Badge -->
            <button
              type="button"
              onclick="toggleShuruhBook('${esc(book.key)}', ${isAvail})"
              aria-expanded="${isOpen ? 'true' : 'false'}"
              class="flex-1 text-right flex items-start gap-2.5 sm:gap-3 min-w-0 bg-transparent border-0 p-0 cursor-pointer"
            >
              <span class="inline-flex items-center justify-center w-7 h-7 sm:w-8 sm:h-8 rounded-lg text-xs sm:text-sm font-extrabold shrink-0 mt-0.5 ${orderBadgeCls}">
                ${dispNum}
              </span>
              <div class="min-w-0 space-y-1 flex-1">
                <div class="text-xs sm:text-base font-bold text-[var(--foreground)] leading-snug">
                  ${esc(book.title)}
                </div>
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="text-xs sm:text-[0.82rem] font-semibold ${isAvail ? (isEnrich ? 'text-[var(--chart-1)]' : 'text-[var(--primary)]') : 'text-[var(--muted-foreground)]'} leading-snug">
                    ${esc(book.author)}
                  </span>
                  ${inlineMetaHtml}
                  ${matchCount > 0 ? `
                    <span class="px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)] text-[11px] font-bold">
                      ${matchCount} ${matchCount === 1 ? 'مطابقة' : (matchCount === 2 ? 'مطابقتان' : 'مطابقات')}
                    </span>
                  ` : ''}
                </div>
              </div>
            </button>

            <!-- Left Side: Compact Quick Copy (when open) + Collapse/Expand Toggle -->
            <div class="flex items-center gap-1.5 shrink-0">
              ${isOpen && isAvail ? `
                <button
                  type="button"
                  onclick="copySingleSharhWithCitation('${esc(sid)}', '${esc(book.key)}')"
                  class="card-action-icon"
                  title="نسخ نص الشرح الكامل مع العزو"
                  aria-label="نسخ الشرح"
                >📋</button>
              ` : ''}

              <button
                type="button"
                onclick="toggleShuruhBook('${esc(book.key)}', ${isAvail})"
                aria-expanded="${isOpen ? 'true' : 'false'}"
                class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-bold cursor-pointer transition shrink-0 ${
                  isOpen
                    ? (isEnrich ? 'bg-[var(--chart-1)] text-white hover:opacity-90' : 'bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90')
                    : 'bg-[var(--content)] border border-[var(--card-border)] text-[var(--foreground)] hover:border-[var(--primary)]'
                }"
              >
                <span>${isOpen ? 'طيّ' : (isAvail ? 'عرض' : 'النطاق')}</span>
                <span aria-hidden="true">${isOpen ? '▴' : '◂'}</span>
              </button>
            </div>
          </div>

          ${expandedPanelHtml}
        </div>
      `;
    };

    // Build 7 primary commentaries + «لمن أراد الاستزادة» (2 enrichment works) HTML
    let commentariesHtml = '';
    if (shuruhState.loadingChunkFile && !subShuruhData) {
      commentariesHtml = `
        <div class="p-8 rounded-xl bg-[var(--content)] border border-[var(--card-border)] text-center space-y-2.5">
          <div class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full tint-primary border text-xs font-bold text-[var(--primary)]">
            <span>جارٍ تحميل حزمة الشروح لهذه المسألة (${esc(shuruhState.loadingChunkFile)})...</span>
          </div>
          <p class="text-xs text-[var(--muted-foreground)] m-0">تُحمّل الحزمة عند الطلب في جزء من الثانية لحفظ خفّة وسرعة الموسوعة.</p>
        </div>
      `;
    } else if (shuruhState.chunkError && !subShuruhData) {
      commentariesHtml = `
        <div class="p-6 rounded-xl tint-error border text-center space-y-3">
          <div class="text-sm font-bold text-[var(--error)]">${esc(shuruhState.chunkError)}</div>
          <button type="button" onclick="retryLoadCurrentShuruhChunk()" class="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold">
            إعادة المحاولة
          </button>
        </div>
      `;
    } else if (subShuruhData) {
      const primaryCardsHtml = idx.primaryBooks.map(book => renderBookCard(book, false)).join('');
      const enrichmentCardsHtml = idx.enrichmentBooks.map(book => renderBookCard(book, true)).join('');

      commentariesHtml = `
        <div class="space-y-2.5">
          ${primaryCardsHtml}
        </div>
        ${idx.enrichmentBooks.length ? `
          <section class="mt-5 rounded-2xl border border-[var(--chart-1)]/35 bg-[var(--content)]/45 p-3.5 sm:p-4 space-y-3">
            <div class="flex items-center justify-between gap-2 flex-wrap pb-2.5 border-b border-[var(--card-border)]">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="px-2.5 py-0.5 rounded-full bg-[var(--chart-1)] text-white text-[11px] font-bold">قسم الاستزادة المرجعية</span>
                <h4 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">لمن أراد الاستزادة</h4>
              </div>
              <span class="px-2.5 py-0.5 rounded-full bg-[var(--card)] border border-[var(--border)] text-[var(--chart-1)] text-xs font-bold shrink-0">
                ${enrichmentAvailCount} من ${idx.enrichmentBooks.length} متاح
              </span>
            </div>
            <div class="space-y-2.5">
              ${enrichmentCardsHtml}
            </div>
          </section>
        ` : ''}
      `;
    }

    const openAvailCount = subShuruhData
      ? idx.books.filter(b => subShuruhData[b.key] && subShuruhData[b.key].available && shuruhState.openBooks[b.key]).length
      : 0;

    detailEl.innerHTML = `
      <!-- 1. Parent Issue Header -->
      <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 border-b border-[var(--card-border)] pb-3.5">
        <div class="space-y-1.5 min-w-0">
          <div class="flex items-center gap-2 flex-wrap text-xs">
            <span class="px-2.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] font-semibold">${esc(selectedIssue.categoryLabel)}</span>
            <span class="text-[var(--muted-foreground)]">مسألة ${selectedIssue.id} من ${idx.issues.length} • ${activeSubs.length} جزئيات</span>
          </div>
          <h2 class="text-base sm:text-xl font-bold leading-snug m-0">${hiWithRegex(selectedIssue.title, rx)}</h2>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          ${prevTarget ? `
            <button
              type="button"
              onclick="selectShuruhSubIssue(${prevTarget.parentId}, '${esc(prevTarget.subId)}')"
              class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold hover:border-[var(--primary)] transition"
              title="${esc(prevTarget.label)}"
            >→ السابقة (${esc(prevTarget.subId)})</button>
          ` : ''}
          ${nextTarget ? `
            <button
              type="button"
              onclick="selectShuruhSubIssue(${nextTarget.parentId}, '${esc(nextTarget.subId)}')"
              class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold hover:border-[var(--primary)] transition"
              title="${esc(nextTarget.label)}"
            >التالية (${esc(nextTarget.subId)}) ←</button>
          ` : ''}
        </div>
      </div>

      <!-- 2. Direct Sub-Issues Navigation Strip (Uniform CSS Grid) -->
      <div class="p-3.5 rounded-xl bg-[var(--content)]/60 border border-[var(--card-border)] space-y-2.5">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs font-bold text-[var(--foreground)]">المسائل الجزئية لمتن «مختصر التحرير» (${activeSubIdx + 1} من ${activeSubs.length}):</span>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 items-stretch">
          ${subPillsHtml}
        </div>
      </div>

      <!-- 3. FIRST (ALWAYS AT TOP): Prominent Sub-Issue Matn Card -->
      <div class="p-4 sm:p-5 rounded-xl tint-primary border space-y-3 shadow-sm">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 pb-2.5 border-b border-[var(--card-border)]">
          <div class="space-y-1 min-w-0 flex-1">
            <div class="flex items-center gap-2 flex-wrap text-xs">
              <span class="px-2.5 py-0.5 rounded-full bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">
                المسألة الجزئية ${esc(sid)}
              </span>
              <span class="font-bold text-[var(--primary)]">متن «مختصر التحرير»</span>
            </div>
            <h3 class="text-sm sm:text-lg font-bold text-[var(--foreground)] leading-snug m-0">
              ${hiWithRegex(activeSub.title, rx)}
            </h3>
          </div>

          <div class="flex items-center gap-2 shrink-0 self-end sm:self-center">
            <button
              type="button"
              onclick="openUnifiedSharhFromShuruh(${selectedIssue.id}, '${esc(sid)}')"
              class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition shadow-sm shrink-0"
            >
              الشرح الموحّد ←
            </button>
            <div class="card-actions-group">
              <button
                type="button"
                onclick="copyDeepLink('shuruh/${esc(sid)}', 'شروح الجزئية ${esc(sid)}')"
                class="card-action-icon"
                title="نسخ رابط مباشر لهذه الجزئية في حقل شروح مختصر التحرير"
                aria-label="نسخ رابط الموضع"
              >🔗</button>
              <button
                type="button"
                onclick="copyShuruhMatnOnly(${selectedIssue.id}, '${esc(sid)}')"
                class="card-action-icon"
                title="نسخ متن الجزئية"
                aria-label="نسخ متن الجزئية"
              >📋</button>
              <button
                type="button"
                onclick="openSuggestionForIssue(${selectedIssue.id})"
                class="card-action-icon card-action-icon--note"
                title="إرسال ملاحظة على هذه الجزئية"
                aria-label="إرسال ملاحظة"
              >💬</button>
            </div>
          </div>
        </div>

        <blockquote class="matn-text text-base sm:text-xl font-bold text-[var(--foreground)] m-0 leading-[2.15]">
          ${window.EncyclopediaFootnotes ? window.EncyclopediaFootnotes.renderInlineTokens(hiWithRegex(activeSub.matn, rx), activeSub.footnotes, 'shuruh', 'حاشية متن مختصر التحرير') : hiWithRegex(activeSub.matn, rx)}
        </blockquote>
      </div>

      <!-- 4. SECOND (DIRECTLY BELOW MATN): 7 Primary Commentaries + «لمن أراد الاستزادة» (2) -->
      <div class="space-y-3">
        <!-- Controls Bar above the Commentaries -->
        <div class="p-3 sm:p-3.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-xs sm:text-sm font-bold text-[var(--foreground)]">
              الشروح على الجزئية (${esc(sid)}):
            </span>
            <span class="text-xs font-semibold text-[var(--muted-foreground)]">
              ${primaryAvailCount}/${idx.primaryBooks.length} شروح${idx.enrichmentBooks.length ? ` • +${enrichmentAvailCount} للاستزادة` : ''}${openAvailCount > 0 ? ` • ${openAvailCount} مفتوح` : ''}
            </span>
          </div>

          <div class="flex items-center gap-1.5 flex-wrap text-xs shrink-0">
            <button
              type="button"
              onclick="expandAllAvailableShuruh('${esc(sid)}')"
              class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-bold hover:opacity-90 transition"
            >فتح المتاح (${availCount})</button>

            <button
              type="button"
              onclick="collapseAllShuruh()"
              class="px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] font-semibold hover:border-[var(--primary)] transition"
            >طيّ الكل</button>
          </div>
        </div>

        <!-- The 9 Ordered Commentary Fields (7 primary + 2 enrichment) -->
        <div class="space-y-2.5">
          ${commentariesHtml}
        </div>
      </div>

      <!-- 5. Bottom Sequential Navigation -->
      <nav aria-label="التنقل بين الجزئيات" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-4 mt-2 border-t border-[var(--card-border)]">
        ${prevTarget ? `
          <button
            type="button"
            onclick="selectShuruhSubIssue(${prevTarget.parentId}, '${esc(prevTarget.subId)}')"
            class="w-full text-right px-4 py-3 rounded-xl bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] transition flex items-center gap-2.5 cursor-pointer"
          >
            <span class="text-base text-[var(--primary)] font-bold shrink-0" aria-hidden="true">→</span>
            <span class="min-w-0 flex-1">
              <span class="block text-[11px] font-semibold text-[var(--muted-foreground)]">الجزئية السابقة (${esc(prevTarget.subId)})</span>
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate">${esc(prevTarget.label.replace(/^الجزئية السابقة\s*\([^)]*\):\s*/, ''))}</span>
            </span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}

        ${nextTarget ? `
          <button
            type="button"
            onclick="selectShuruhSubIssue(${nextTarget.parentId}, '${esc(nextTarget.subId)}')"
            class="w-full text-left px-4 py-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-95 shadow-sm transition flex items-center justify-end gap-2.5 cursor-pointer"
          >
            <span class="min-w-0 flex-1 text-left">
              <span class="block text-[11px] font-semibold opacity-85">الجزئية التالية (${esc(nextTarget.subId)})</span>
              <span class="block text-xs sm:text-sm font-bold truncate">${esc(nextTarget.label.replace(/^الجزئية التالية\s*\([^)]*\):\s*/, ''))}</span>
            </span>
            <span class="text-base font-bold shrink-0" aria-hidden="true">←</span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}
      </nav>
    `;
  }

  function scrollToBookCard(bookKey) {
    setTimeout(() => {
      const el = document.getElementById(`shuruh-book-card-${bookKey}`);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 80);
  }

  /* -------------------- Full-Corpus Deep Search Across All 15 Chunks -------------------- */

  async function runShuruhDeepSearch() {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const qRaw = shuruhState.query.trim();
    if (qRaw.length < 2) {
      notify('يرجى كتابة كلمتين أو حرفين على الأقل للبحث الشامل في الشروح');
      const inp = document.getElementById('shuruhSearchInput');
      if (inp) inp.focus();
      return;
    }

    const panel = document.getElementById('shuruhDeepSearchPanel');
    if (panel) panel.classList.remove('hidden');

    shuruhState.deepSearchActive = true;
    shuruhState.deepSearchRunning = true;
    shuruhState.deepSearchResults = [];
    shuruhState.deepSearchQueryExecuted = qRaw;

    const chunks = idx.manifest.chunks || [];
    shuruhState.deepSearchTotalChunks = chunks.length;
    shuruhState.deepSearchLoadedCount = 0;
    renderDeepSearchPanel();

    try {
      for (let i = 0; i < chunks.length; i++) {
        await loadChunkFile(chunks[i].file);
        shuruhState.deepSearchLoadedCount = i + 1;
        renderDeepSearchPanel();
      }
    } catch (err) {
      shuruhState.deepSearchRunning = false;
      notify('تعذّر تحميل بعض حزم الشروح أثناء البحث الشامل');
      renderDeepSearchPanel();
      return;
    }

    const rx = buildHighlightRegex(qRaw);
    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const results = [];

    for (const entry of idx.orderedSubs) {
      const sid = String(entry.sub.id);
      const cellMap = store[sid];
      if (!cellMap) continue;

      for (const book of idx.books) {
        if (shuruhState.deepSearchBookFilter !== 'all' && shuruhState.deepSearchBookFilter !== book.key) {
          continue;
        }
        const cell = cellMap[book.key];
        if (!cell || !cell.available || !cell.text) continue;
        if (!rx) continue;

        rx.lastIndex = 0;
        const firstMatch = rx.exec(cell.text);
        const textCount = firstMatch ? countMatchesWithRegex(cell.text, rx) : 0;

        let fnCount = 0;
        let firstFnMatch = null;
        if (Array.isArray(cell.footnotes) && cell.footnotes.length) {
          for (const fn of cell.footnotes) {
            if (!fn || !fn.text) continue;
            rx.lastIndex = 0;
            const fm = rx.exec(fn.text);
            if (fm) {
              fnCount += countMatchesWithRegex(fn.text, rx);
              if (!firstFnMatch) {
                const fPos = fm.index;
                const fStart = Math.max(0, fPos - 75);
                const fEnd = Math.min(fn.text.length, fPos + fm[0].length + 105);
                firstFnMatch = {
                  num: String(fn.num || ''),
                  page: fn.page ? String(fn.page) : '',
                  snippet: (fStart > 0 ? '... ' : '') +
                    fn.text.slice(fStart, fEnd).replace(/\s+/g, ' ').trim() +
                    (fEnd < fn.text.length ? ' ...' : '')
                };
              }
            }
          }
        }

        if (textCount > 0 || fnCount > 0) {
          let snippet = '';
          if (firstMatch) {
            const pos = firstMatch.index;
            const start = Math.max(0, pos - 85);
            const end = Math.min(cell.text.length, pos + firstMatch[0].length + 115);
            snippet = (start > 0 ? '... ' : '') +
              cell.text.slice(start, end).replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '').replace(/\s+/g, ' ').trim() +
              (end < cell.text.length ? ' ...' : '');
          } else if (firstFnMatch) {
            snippet = firstFnMatch.snippet;
          }

          const matchScope = (textCount > 0 && fnCount > 0)
            ? 'both'
            : (fnCount > 0 ? 'footnotes' : 'text');

          results.push({
            parentId: entry.parent.id,
            subId: sid,
            subTitle: entry.sub.shortTitle || entry.sub.title,
            categoryLabel: entry.parent.categoryLabel,
            bookOrder: book.order,
            bookKey: book.key,
            bookTitle: book.title,
            bookAuthor: book.author,
            pageCitation: cell.pageCitation,
            matchCount: textCount + fnCount,
            textMatchCount: textCount,
            fnMatchCount: fnCount,
            matchScope,
            firstFnMatch,
            snippet
          });
        }
      }
    }

    shuruhState.deepSearchRunning = false;
    shuruhState.deepSearchResults = results;
    if (typeof window.trackEncyclopediaEvent === 'function') {
      window.trackEncyclopediaEvent('search_query', {
        search_term: qRaw,
        search_scope: 'shuruh_deep',
        book_filter: shuruhState.deepSearchBookFilter || 'all',
        results_count: results.length
      });
    }
    renderDeepSearchPanel();
    // Refresh sidebar too since all chunks are now in memory!
    renderShuruhTab();
  }

  function renderDeepSearchPanel() {
    const panel = document.getElementById('shuruhDeepSearchPanel');
    if (!panel) return;
    if (!shuruhState.deepSearchActive) {
      panel.classList.add('hidden');
      return;
    }
    panel.classList.remove('hidden');

    const idx = getShuruhIndex();
    if (!idx.ready) return;

    if (shuruhState.deepSearchRunning) {
      const pct = Math.round((shuruhState.deepSearchLoadedCount / Math.max(1, shuruhState.deepSearchTotalChunks)) * 100);
      panel.innerHTML = `
        <div class="p-4 sm:p-5 space-y-2.5 text-center">
          <div class="text-xs sm:text-sm font-bold text-[var(--primary)]">
            جارٍ فحص نصوص الشروح التسعة وحواشيها كاملةً (${shuruhState.deepSearchLoadedCount} من ${shuruhState.deepSearchTotalChunks} حزمة — ${pct}%)...
          </div>
          <div class="w-full max-w-md mx-auto h-2 rounded-full bg-[var(--content)] overflow-hidden border border-[var(--card-border)]">
            <div class="h-full bg-[var(--primary)] transition-all" style="width: ${pct}%"></div>
          </div>
        </div>
      `;
      return;
    }

    const q = shuruhState.deepSearchQueryExecuted;
    const rx = buildHighlightRegex(q);
    const list = shuruhState.deepSearchResults;
    const shown = list.slice(0, 80);

    const bookOptionsHtml = [
      `<option value="all" ${shuruhState.deepSearchBookFilter === 'all' ? 'selected' : ''}>جميع الشروح التسعة (7 للمختصر + 2 للاستزادة)</option>`,
      `<optgroup label="شروح مختصر التحرير السبعة (1–7)">`,
      ...idx.primaryBooks.map(b =>
        `<option value="${esc(b.key)}" ${shuruhState.deepSearchBookFilter === b.key ? 'selected' : ''}>${b.groupOrder || b.order}. ${esc(b.title)} — ${esc(b.author.split('(')[0].trim())}</option>`
      ),
      `</optgroup>`,
      ...(idx.enrichmentBooks.length ? [
        `<optgroup label="لمن أراد الاستزادة (1–2)">`,
        ...idx.enrichmentBooks.map(b =>
          `<option value="${esc(b.key)}" ${shuruhState.deepSearchBookFilter === b.key ? 'selected' : ''}>${b.groupOrder || b.order}. ${esc(b.title)} — ${esc(b.author.split('(')[0].trim())}</option>`
        ),
        `</optgroup>`
      ] : [])
    ].join('');

    panel.innerHTML = `
      <div class="p-4 sm:p-5 space-y-3.5">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 pb-3 border-b border-[var(--card-border)]">
          <div class="space-y-0.5">
            <div class="text-xs sm:text-sm font-bold text-[var(--foreground)]">
              نتائج البحث الشامل في نصوص الشروح التسعة وحواشيها عن «<span class="text-[var(--primary)]">${esc(q)}</span>»:
              <span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-xs mr-1">${list.length} موضع</span>
            </div>
            ${list.length > 80 ? `<div class="text-[11px] text-[var(--muted-foreground)]">يُعرض أول 80 موضعاً مطابقاً؛ يمكنك تضييق البحث باختيار شرح محدّد.</div>` : ''}
          </div>

          <div class="flex items-center gap-2 flex-wrap">
            <select
              onchange="filterDeepSearchByBook(this.value)"
              class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs text-[var(--foreground)] max-w-xs"
            >${bookOptionsHtml}</select>
            <button
              type="button"
              onclick="closeShuruhDeepSearch()"
              class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold hover:border-[var(--primary)]"
            >إغلاق النتائج ✕</button>
          </div>
        </div>

        ${shown.length === 0 ? `
          <div class="p-4 text-center text-xs text-[var(--muted-foreground)]">
            لم يُعثر على مطابقات لعبارة «${esc(q)}» في المتون أو الحواشي ضمن النطاق المحدد.
          </div>
        ` : `
          <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-96 overflow-y-auto pr-1">
            ${shown.map(r => {
              const scopeBadge = r.matchScope === 'footnotes'
                ? `<span class="px-2 py-0.5 rounded tint-warning border text-[var(--warning)] font-bold">في الهامش (${esc(r.firstFnMatch ? r.firstFnMatch.num : '')})${r.firstFnMatch && r.firstFnMatch.page ? ` • ${esc(r.firstFnMatch.page)}` : ''}</span>`
                : (r.matchScope === 'both'
                  ? `<span class="px-2 py-0.5 rounded tint-chart1 border text-[var(--chart-1)] font-bold">في المتن (${r.textMatchCount}) والهوامش (${r.fnMatchCount})</span>`
                  : `<span class="px-2 py-0.5 rounded bg-[var(--card)] border border-[var(--card-border)] text-[var(--muted-foreground)] font-semibold">في المتن</span>`);
              return `
              <button
                type="button"
                onclick="openDeepSearchResult(${r.parentId}, '${esc(r.subId)}', '${esc(r.bookKey)}')"
                class="text-right p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)] transition space-y-1.5"
              >
                <div class="flex items-center justify-between gap-2 flex-wrap text-[11px]">
                  <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">جزئية ${esc(r.subId)}</span>
                  ${scopeBadge}
                  <span class="font-bold text-[var(--success)]">${esc(r.pageCitation)}</span>
                  <span class="text-[var(--warning)] font-bold">${r.matchCount} مطابقة</span>
                </div>
                <div class="text-xs font-bold text-[var(--foreground)]">${r.bookOrder}. ${esc(r.bookTitle)} — <span class="text-[var(--primary)]">${esc(r.bookAuthor.split('(')[0].trim())}</span></div>
                <div class="text-[11px] text-[var(--muted-foreground)]">${esc(r.subTitle)}</div>
                <p class="text-xs prose-ar text-[var(--foreground)] m-0 pt-1 border-t border-[var(--card-border)]">${hiWithRegex(r.snippet, rx)}</p>
                ${(r.matchScope === 'both' && r.firstFnMatch) ? `
                  <p class="text-[11px] prose-ar text-[var(--muted-foreground)] m-0 pt-1 border-t border-dashed border-[var(--card-border)]">
                    <strong class="text-[var(--warning)]">حاشية (${esc(r.firstFnMatch.num)}):</strong> ${hiWithRegex(r.firstFnMatch.snippet, rx)}
                  </p>
                ` : ''}
              </button>
              `;
            }).join('')}
          </div>
        `}
      </div>
    `;
  }

  /* -------------------- Public Interactive Handlers (Window Exports) -------------------- */

  window.toggleShuruhBooksDirectory = function (forceState) {
    shuruhState.booksDirectoryOpen = typeof forceState === 'boolean'
      ? forceState
      : !shuruhState.booksDirectoryOpen;
    renderBooksDirectory();
  };

  window.showShuruhRoadmapView = function (opts) {
    const options = opts || {};
    shuruhState.category = 'all';
    shuruhState.showRoadmap = true;
    shuruhState.query = '';
    shuruhState.deepSearchActive = false;
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';
    renderDeepSearchPanel();
    if (!options.skipRender) {
      renderShuruhTab();
      if (typeof window.updateUrlHash === 'function') {
        window.updateUrlHash('shuruh');
      }
    }
  };

  window.openShuruhCategoryFromMap = function (cat) {
    shuruhState.category = cat || 'all';
    shuruhState.showRoadmap = shuruhState.category === 'all';
    renderShuruhTab();
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(
        isShuruhRoadmapVisible() ? 'shuruh' : `shuruh/${shuruhState.selectedSubIssueId || shuruhState.selectedIssueId}`
      );
    }
  };

  window.openShuruhIssueFromMap = function (issueId) {
    const numId = Number(issueId);
    const issues = getIssuesList();
    const iss = issues.find(i => i.id === numId);
    const pillCat = typeof window.resolvePillCategoryForIssue === 'function'
      ? window.resolvePillCategoryForIssue(iss)
      : (iss && iss.category ? iss.category : 'all');
    const hasPill = Boolean(document.querySelector(`.shuruh-cat-btn[data-shuruh-cat="${pillCat}"]`));
    shuruhState.category = hasPill ? pillCat : 'all';
    shuruhState.showRoadmap = false;
    shuruhState.query = '';
    shuruhState.deepSearchActive = false;
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';
    renderDeepSearchPanel();
    shuruhState.selectedIssueId = numId;
    shuruhState.selectedSubIssueId = null;

    const finishOpen = () => {
      shuruhState.showRoadmap = false;
      shuruhState.selectedIssueId = numId;
      renderShuruhTab();
      if (typeof window.trackEncyclopediaEvent === 'function') {
        window.trackEncyclopediaEvent('issue_open', {
          section: 'shuruh_eight',
          issue_id: String(numId),
          sub_issue_id: shuruhState.selectedSubIssueId ? String(shuruhState.selectedSubIssueId) : '',
          issue_title: iss ? (iss.shortTitle || iss.title || '') : '',
          source: 'shuruh_roadmap'
        });
      }
      if (typeof window.updateUrlHash === 'function') {
        window.updateUrlHash(`shuruh/${shuruhState.selectedSubIssueId || numId}`);
      }
      const detailEl = document.getElementById('shuruhDetail');
      if (detailEl) detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };

    if (!getShuruhIndex().ready && window.EncyclopediaLoader && typeof window.EncyclopediaLoader.ensureSubIssuesData === 'function') {
      renderShuruhTab();
      window.EncyclopediaLoader.ensureSubIssuesData().then(finishOpen);
    } else {
      finishOpen();
    }
  };

  window.selectShuruhIssue = function (issueId) {
    shuruhState.showRoadmap = false;
    shuruhState.selectedIssueId = Number(issueId);
    shuruhState.selectedSubIssueId = null;
    renderShuruhTab();
    if (typeof window.trackEncyclopediaEvent === 'function') {
      const idx = getShuruhIndex();
      const parent = idx.ready ? idx.issueById.get(Number(issueId)) : null;
      window.trackEncyclopediaEvent('issue_open', {
        section: 'shuruh_eight',
        issue_id: String(issueId),
        sub_issue_id: shuruhState.selectedSubIssueId ? String(shuruhState.selectedSubIssueId) : '',
        issue_title: parent ? (parent.shortTitle || parent.title || '') : ''
      });
    }
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`shuruh/${shuruhState.selectedSubIssueId || issueId}`);
    }
    if (window.innerWidth < 768) {
      if (typeof window.closeMobileIndexDrawer === 'function') window.closeMobileIndexDrawer();
      const panel = document.getElementById('shuruhIssueListPanel');
      if (panel) panel.classList.add('hidden');
    }
    const detailEl = document.getElementById('shuruhDetail');
    if (detailEl) detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  window.selectShuruhSubIssue = function (parentId, subId, autoOpenBookKey) {
    shuruhState.showRoadmap = false;
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = String(subId);
    if (autoOpenBookKey) {
      if (!shuruhState.multiOpen) shuruhState.openBooks = {};
      shuruhState.openBooks[autoOpenBookKey] = true;
    }
    renderShuruhTab({ scrollToBookKey: autoOpenBookKey || null });
    if (typeof window.trackEncyclopediaEvent === 'function') {
      const idx = getShuruhIndex();
      const entry = idx.ready ? idx.subById.get(String(subId)) : null;
      window.trackEncyclopediaEvent('issue_open', {
        section: 'shuruh_eight',
        issue_id: String(parentId),
        sub_issue_id: String(subId),
        book_key: autoOpenBookKey || '',
        issue_title: entry ? (entry.sub.shortTitle || entry.sub.title || '') : ''
      });
    }
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(autoOpenBookKey ? `shuruh/${subId}/${autoOpenBookKey}` : `shuruh/${subId}`);
    }
    if (window.innerWidth < 768) {
      if (typeof window.closeMobileIndexDrawer === 'function') window.closeMobileIndexDrawer();
      const panel = document.getElementById('shuruhIssueListPanel');
      if (panel) panel.classList.add('hidden');
    }
    if (!autoOpenBookKey) {
      const detailEl = document.getElementById('shuruhDetail');
      if (detailEl) detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  window.toggleShuruhBook = function (bookKey, isAvail) {
    if (!isAvail) {
      shuruhState.openUnavailableInfo[bookKey] = !shuruhState.openUnavailableInfo[bookKey];
      renderShuruhTab();
      return;
    }
    const currentlyOpen = Boolean(shuruhState.openBooks[bookKey]);
    if (currentlyOpen) {
      delete shuruhState.openBooks[bookKey];
    } else {
      if (!shuruhState.multiOpen) {
        shuruhState.openBooks = {};
      }
      shuruhState.openBooks[bookKey] = true;
    }
    renderShuruhTab();
  };

  window.expandAllAvailableShuruh = function (sid) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const cellMap = store[String(sid)] || {};
    shuruhState.multiOpen = true;
    savePrefs();
    idx.books.forEach(b => {
      if (cellMap[b.key] && cellMap[b.key].available) {
        shuruhState.openBooks[b.key] = true;
      }
    });
    renderShuruhTab();
  };

  window.collapseAllShuruh = function () {
    shuruhState.openBooks = {};
    shuruhState.openUnavailableInfo = {};
    renderShuruhTab();
  };

  function applyGlobalReadingPrefAttrs() {
    if (typeof document === 'undefined') return;
    const root = document.documentElement;
    if (shuruhState.wideLineSpacing) {
      root.setAttribute('data-line-spacing', 'wide');
    } else {
      root.removeAttribute('data-line-spacing');
    }
    if (!shuruhState.showInlinePages) {
      root.setAttribute('data-hide-inline-pages', 'true');
    } else {
      root.removeAttribute('data-hide-inline-pages');
    }
  }

  window.getShuruhReadingPrefs = function () {
    return {
      multiOpen: Boolean(shuruhState.multiOpen),
      wideLineSpacing: Boolean(shuruhState.wideLineSpacing),
      showInlinePages: Boolean(shuruhState.showInlinePages),
      fontStep: shuruhState.fontStep
    };
  };

  window.toggleShuruhOpenMode = function () {
    shuruhState.multiOpen = !shuruhState.multiOpen;
    if (!shuruhState.multiOpen) {
      const openKeys = Object.keys(shuruhState.openBooks).filter(k => shuruhState.openBooks[k]);
      if (openKeys.length > 1) {
        shuruhState.openBooks = { [openKeys[0]]: true };
      }
    }
    savePrefs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    notify(shuruhState.multiOpen ? 'وضع فتح الشروح: متعدد للمقارنة' : 'وضع فتح الشروح: شرح واحد (مفرد)');
    if (window.state && window.state.activeTab === 'shuruh') renderShuruhTab();
  };

  window.adjustShuruhFont = function (delta) {
    const next = shuruhState.fontStep + Number(delta);
    if (next < 0 || next >= FONT_SIZES_REM.length) return;
    shuruhState.fontStep = next;
    savePrefs();
    if (typeof window.setGlobalFontStep === 'function') {
      window.setGlobalFontStep(next, { fromShuruh: true });
    }
    if (window.state && window.state.activeTab === 'shuruh') renderShuruhTab();
  };

  window.syncShuruhFontStepFromGlobal = function (stepIdx) {
    const clamped = Math.max(0, Math.min(FONT_SIZES_REM.length - 1, Number(stepIdx)));
    if (shuruhState.fontStep === clamped) return;
    shuruhState.fontStep = clamped;
    savePrefs();
    if (window.state && window.state.activeTab === 'shuruh') {
      renderShuruhTab();
    }
  };

  window.toggleShuruhInlinePages = function () {
    shuruhState.showInlinePages = !shuruhState.showInlinePages;
    savePrefs();
    applyGlobalReadingPrefAttrs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    notify(shuruhState.showInlinePages ? 'تم إظهار فواصل الصفحات' : 'تم إخفاء فواصل الصفحات');
    if (window.state && window.state.activeTab === 'shuruh') renderShuruhTab();
  };

  window.toggleShuruhLineSpacing = function () {
    shuruhState.wideLineSpacing = !shuruhState.wideLineSpacing;
    savePrefs();
    applyGlobalReadingPrefAttrs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    notify(shuruhState.wideLineSpacing ? 'تباعد الأسطر: واسع' : 'تباعد الأسطر: مريح');
    if (window.state && window.state.activeTab === 'shuruh') renderShuruhTab();
  };

  window.retryLoadCurrentShuruhChunk = function () {
    shuruhState.chunkError = null;
    renderShuruhTab();
  };

  window.resetShuruhFilters = function () {
    shuruhState.category = 'all';
    shuruhState.showRoadmap = true;
    shuruhState.query = '';
    shuruhState.deepSearchActive = false;
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';
    if (window.state && window.state.activeTab === 'shuruh') {
      const gInp = document.getElementById('globalSearch');
      const cBtn = document.getElementById('clearSearchBtn');
      if (gInp) gInp.value = '';
      if (cBtn) cBtn.classList.add('hidden');
    }
    renderDeepSearchPanel();
    renderShuruhTab();
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash('shuruh');
    }
  };

  window.copyShuruhMatnOnly = function (parentId, subId) {
    const subs = getSubsForParent(parentId) || [];
    const sub = subs.find(s => String(s.id) === String(subId));
    if (!sub) return;
    const cleanMatn = String(sub.matn || '').replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '');
    const txt = `متن «مختصر التحرير» لابن النجار الفتوحي — المسألة الجزئية (${sub.id}: ${sub.shortTitle || sub.title}):\n${cleanMatn}`;
    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(txt, `تم نسخ متن الجزئية (${sub.id})`);
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(() => notify(`تم نسخ متن الجزئية (${sub.id})`));
    } else {
      notify('تعذّر النسخ التلقائي في هذا المتصفح');
    }
  };

  window.copySingleSharhWithCitation = function (subId, bookKey) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const entry = idx.subById.get(String(subId));
    const book = idx.bookByKey.get(bookKey);
    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const cell = store[String(subId)] && store[String(subId)][bookKey];
    if (!entry || !book || !cell || !cell.available) return;

    const pdfInfo = (cell.pdfPageStart && cell.pdfPageEnd)
      ? (cell.pdfPageStart === cell.pdfPageEnd ? ` (PDF ص ${cell.pdfPageStart})` : ` (PDF ص ${cell.pdfPageStart}–${cell.pdfPageEnd})`)
      : '';

    const cleanCopyText = String(cell.text || '').replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '');
    const cleanMatn = String(entry.sub.matn || '').replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '');
    const fnSection = Array.isArray(cell.footnotes) && cell.footnotes.length
      ? ['----------------------------------------', 'الحواشي:', ...cell.footnotes.map(f => `(${f.num})${f.page ? ` [${f.page}]` : ''} ${f.text}`)]
      : [];

    const payload = [
      `【${book.title} — ${book.author}】`,
      `المسألة الجزئية (${entry.sub.id}): ${entry.sub.title}`,
      `متن مختصر التحرير: ${cleanMatn}`,
      `العزو: ${cell.pageCitation || ''}${pdfInfo}${book.edition ? ` | ${book.edition}` : ''}`,
      `----------------------------------------`,
      cleanCopyText,
      ...fnSection
    ].join('\n');

    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(payload, `تم نسخ شرح «${book.title}» للجزئية (${subId}) مع عزوه`);
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(payload).then(() => {
        notify(`تم نسخ شرح «${book.title}» للجزئية (${subId}) مع عزوه`);
      });
    } else {
      notify('تعذّر النسخ التلقائي في هذا المتصفح');
    }
  };

  /* -------------------- Bidirectional Cross-Jump & Deep Linking (Tab 2 <-> Tab 8) -------------------- */

  window.openShuruhFromHash = function (sidOrIssue, bookKey) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const raw = toAscii(String(sidOrIssue || '').trim());
    shuruhState.category = 'all';
    shuruhState.showRoadmap = false;
    shuruhState.query = '';
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';

    if (idx.subById.has(raw)) {
      const entry = idx.subById.get(raw);
      shuruhState.selectedIssueId = entry.parent.id;
      shuruhState.selectedSubIssueId = raw;
    } else if (/^\d+$/.test(raw) && idx.issueById.has(parseInt(raw, 10))) {
      shuruhState.selectedIssueId = parseInt(raw, 10);
      shuruhState.selectedSubIssueId = null;
    }

    if (bookKey && idx.bookByKey.has(bookKey)) {
      if (!shuruhState.multiOpen) shuruhState.openBooks = {};
      shuruhState.openBooks[bookKey] = true;
    }

    renderShuruhTab({ scrollToBookKey: (bookKey && idx.bookByKey.has(bookKey)) ? bookKey : null });
    requestAnimationFrame(() => {
      const det = document.getElementById('shuruhDetail');
      if (det && !bookKey) {
        det.scrollIntoView({ behavior: 'smooth', block: 'start' });
        det.classList.add('deeplink-highlight');
        setTimeout(() => det.classList.remove('deeplink-highlight'), 2400);
      }
    });
  };

  window.openShuruhForSubIssue = function (parentId, subId) {
    shuruhState.category = 'all';
    shuruhState.showRoadmap = false;
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = subId ? String(subId) : null;
    if (typeof window.switchTab === 'function') {
      window.switchTab('shuruh', { skipHash: true });
    }
    if (typeof window.trackEncyclopediaEvent === 'function') {
      window.trackEncyclopediaEvent('issue_open', {
        section: 'shuruh_eight',
        issue_id: String(parentId),
        sub_issue_id: subId ? String(subId) : '',
        source: 'sharh_crosslink'
      });
    }
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`shuruh/${subId || parentId}`);
    }
  };

  window.openUnifiedSharhFromShuruh = function (parentId, subId) {
    if (!window.state) return;
    window.state.category = 'all';
    window.state.sharhShowRoadmap = false;
    window.state.pillarFocus = 'all';
    const pf = document.getElementById('pillarFocus');
    if (pf) pf.value = 'all';
    document.querySelectorAll('.cat-btn').forEach(b => {
      const active = b.dataset.cat === 'all';
      b.classList.toggle('active-tab', active);
      b.classList.toggle('inactive-tab', !active);
    });
    window.state.selectedIssueId = Number(parentId);
    window.state.selectedSubIssueId = String(subId);
    window.state.subIssueViewMode = 'single';
    if (typeof window.switchTab === 'function') {
      window.switchTab('sharh');
    }
    if (typeof window.trackEncyclopediaEvent === 'function') {
      window.trackEncyclopediaEvent('issue_open', {
        section: 'unified_sharh',
        issue_id: String(parentId),
        sub_issue_id: subId ? String(subId) : '',
        source: 'shuruh_crosslink'
      });
    }
  };

  /* -------------------- Suggestions & Global Search Integration -------------------- */

  window.getShuruhSuggestionTargets = function () {
    const idx = getShuruhIndex();
    return idx.ready ? idx.suggestionTargets : [];
  };

  window.openSuggestionForShuruh = function (subId, bookKey) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const entry = idx.subById.get(String(subId));
    const book = idx.bookByKey.get(bookKey);
    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const cell = store[String(subId)] && store[String(subId)][bookKey];
    if (!entry) return;

    const targetVal = `جزئية ${entry.sub.id}: ${entry.sub.shortTitle || entry.sub.title}`;
    const banner = book
      ? `شروح مختصر التحرير — [${book.order}. ${book.title} — ${book.author}] على الجزئية (${entry.sub.id})${cell && cell.pageCitation ? ` (${cell.pageCitation})` : ''}`
      : `شروح مختصر التحرير — الجزئية (${entry.sub.id}): ${entry.sub.title}`;

    if (typeof window.switchTab === 'function' && typeof window.setSuggestionContext === 'function') {
      window.switchTab('suggestions');
      window.setSuggestionContext('شروح مختصر التحرير (9 شروح)', targetVal, banner);
      if (book && cell && cell.pageCitation) {
        const refInput = document.getElementById('sugReference');
        if (refInput && !refInput.value.trim()) {
          refInput.value = `${book.title} — ${book.author.split('(')[0].trim()} (${cell.pageCitation})`;
        }
      }
      setTimeout(() => {
        const msgEl = document.getElementById('sugMessage');
        if (msgEl) msgEl.focus();
      }, 120);
    }
  };

  window.setShuruhQueryFromGlobal = function (val) {
    shuruhState.query = String(val ?? '');
    const inp = document.getElementById('shuruhSearchInput');
    if (inp && inp.value !== shuruhState.query) {
      inp.value = shuruhState.query;
    }
    renderShuruhTab();
  };

  window.runShuruhDeepSearch = runShuruhDeepSearch;

  window.filterDeepSearchByBook = function (bookKey) {
    shuruhState.deepSearchBookFilter = bookKey || 'all';
    if (!shuruhState.query.trim() && shuruhState.deepSearchQueryExecuted) {
      shuruhState.query = shuruhState.deepSearchQueryExecuted;
    }
    runShuruhDeepSearch();
  };

  window.closeShuruhDeepSearch = function () {
    shuruhState.deepSearchActive = false;
    renderDeepSearchPanel();
    renderShuruhTab();
  };

  window.openDeepSearchResult = function (parentId, subId, bookKey) {
    shuruhState.category = 'all';
    shuruhState.showRoadmap = false;
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = String(subId);
    if (!shuruhState.multiOpen) shuruhState.openBooks = {};
    shuruhState.openBooks[bookKey] = true;
    renderShuruhTab({ scrollToBookKey: bookKey });
    if (typeof window.trackEncyclopediaEvent === 'function') {
      window.trackEncyclopediaEvent('issue_open', {
        section: 'shuruh_eight',
        issue_id: String(parentId),
        sub_issue_id: String(subId),
        book_key: bookKey || '',
        source: 'shuruh_deep_search'
      });
    }
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`shuruh/${subId}/${bookKey}`);
    }
  };

  window.renderShuruhTab = renderShuruhTab;

  /* -------------------- Initialization -------------------- */

  window.initShuruhTab = function () {
    loadPrefs();
    applyGlobalReadingPrefAttrs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    syncStickyHeaderOffset();

    if (typeof window !== 'undefined') {
      window.addEventListener('resize', syncStickyHeaderOffset, { passive: true });
      const stickyNav = typeof document !== 'undefined' ? document.querySelector('.sticky-nav-bar') : null;
      if (stickyNav && typeof ResizeObserver === 'function') {
        const ro = new ResizeObserver(() => syncStickyHeaderOffset());
        ro.observe(stickyNav);
      }
    }

    document.querySelectorAll('.shuruh-cat-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const cat = btn.dataset.shuruhCat || 'all';
        if (cat === 'all') {
          window.showShuruhRoadmapView();
        } else {
          shuruhState.category = cat;
          shuruhState.showRoadmap = false;
          renderShuruhTab();
          if (typeof window.updateUrlHash === 'function') {
            window.updateUrlHash(`shuruh/${shuruhState.selectedSubIssueId || shuruhState.selectedIssueId}`);
          }
        }
      });
    });

    const searchEl = document.getElementById('shuruhSearchInput');
    if (searchEl) {
      searchEl.addEventListener('input', e => {
        shuruhState.query = e.target.value;
        renderShuruhTab();
      });
      searchEl.addEventListener('keydown', e => {
        if (e.key === 'Enter' && shuruhState.query.trim().length >= 2) {
          e.preventDefault();
          runShuruhDeepSearch();
        }
      });
    }
  };
})();
