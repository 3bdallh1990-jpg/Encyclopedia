/* ==========================================================================
 * الشروح التسعة (7 شروح أصيلة + 2 للاستزادة) — التسلسل الصافي [1]–[810] + المقدمة والخاتمة
 * تحميل ديناميكي رشيق لحزم الكتب الـ 12 (data/shuruh_810/book_01..12.js)
 * ========================================================================== */
(function () {
  'use strict';

  const PREFS_STORAGE_KEY = 'hanbali_shuruh_mukhtasar_prefs_v2';
  const FONT_SIZES_REM = [0.92, 1.0, 1.12, 1.24, 1.36];

  const shuruhState = {
    bookFilter: 'all',       // 'all' | 1..12
    coverageFilter: 'all',   // 'all' | 'available' | 'pending'
    showRoadmap: true,
    selectedKey: '1',        // 'intro' | '1'..'810' | 'outro'
    query: '',
    multiOpen: true,
    openBooks: {},
    openUnavailableInfo: {},
    fontStep: 1,
    showInlinePages: true,
    wideLineSpacing: false,
    booksDirectoryOpen: false,
    loadingBookFile: null,
    chunkError: null,
    deepSearchActive: false,
    deepSearchRunning: false,
    deepSearchLoadedCount: 0,
    deepSearchTotalChunks: 12,
    deepSearchBookFilter: 'all',
    deepSearchResults: [],
    deepSearchQueryExecuted: '',
    axisFilter: 'all'
  };

  let __indexCache = null;
  const __bundlePromises = {};
  const __loadedBundles = new Set();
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

  function formatPagesChip(pages) {
    if (!Array.isArray(pages) || !pages.length) return '';
    if (pages.length === 1) return `ص ${pages[0]}`;
    return `ص ${Math.min(...pages)}–${Math.max(...pages)}`;
  }

  function parseIssueNumQuery(raw) {
    const s = toAscii(String(raw || '').trim());
    const m = /^(?:مسألة\s*)?(?:#|\[)?(\d{1,3})(?:\])?$/.exec(s);
    if (!m) return null;
    const num = parseInt(m[1], 10);
    if (num < 1 || num > 810) return null;
    return num;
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
    } catch (e) {}
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify({
        multiOpen: shuruhState.multiOpen,
        fontStep: shuruhState.fontStep,
        showInlinePages: shuruhState.showInlinePages,
        wideLineSpacing: shuruhState.wideLineSpacing
      }));
    } catch (e) {}
  }

  function syncStickyHeaderOffset() {
    if (typeof document === 'undefined') return;
    const nav = document.querySelector('.sticky-nav-bar');
    if (nav && nav.offsetHeight > 0) {
      document.documentElement.style.setProperty('--shuruh-sticky-top', `${nav.offsetHeight}px`);
    }
  }

  /* -------------------- Pure [1]–[810] Manifest & Master Index -------------------- */

  function getManifest() {
    return window.SHURUH_810_MANIFEST || null;
  }

  function resolveShuruhKey(rawKey, idx) {
    const k = String(rawKey == null ? '' : rawKey).trim();
    if (idx && idx.aliasToPrimary && idx.aliasToPrimary.has(k)) {
      return idx.aliasToPrimary.get(k);
    }
    if (window.ISSUE_GROUPS_MAP && typeof window.ISSUE_GROUPS_MAP.resolveKey === 'function') {
      const r = window.ISSUE_GROUPS_MAP.resolveKey(k);
      if (r && r.isGrouped) {
        return { primaryKey: r.key, axisIndex: r.axisIndex, isSecondary: r.isSecondary, memberNum: r.memberNum, group: r.group };
      }
    }
    return { primaryKey: k, axisIndex: null, isSecondary: false, memberNum: /^\d+$/.test(k) ? Number(k) : null, group: null };
  }

  function getShuruhIndex() {
    const manifest = getManifest();
    if (!manifest || !Array.isArray(manifest.books)) return { ready: false };
    if (__indexCache && __indexCache.ready) return __indexCache;

    const G = window.ISSUE_GROUPS_MAP || null;
    const flatItems = [];
    const navOrder = [];
    const byKey = new Map();
    const aliasToPrimary = new Map();

    const introMeta = {
      key: 'intro',
      kind: 'intro',
      issue_number: 0,
      book_index: 1,
      book_or_bab: 'مقدمة المتن',
      chapter_or_fasl: 'مقدمة المتن',
      bundle_file: 'book_01.js',
      title: (manifest.intro && manifest.intro.title) || 'مقدمة المتن',
      marginal: 'خطبة المصنف ومنهجه واصطلاحه',
      printed_pages: (manifest.intro && manifest.intro.printed_pages) || [20],
      status: 'available',
      available_books: (manifest.intro && manifest.intro.available_books) || [],
    };
    introMeta._search = normAr(`${introMeta.title} ${introMeta.marginal} مقدمه الخطبه البسمله`);
    flatItems.push(introMeta);
    navOrder.push('intro');
    byKey.set('intro', introMeta);

    manifest.books.forEach(book => {
      (book.chapters || []).forEach(ch => {
        (ch.issues || []).forEach(it => {
          const key = String(it.issue_number);
          const groupInfo = G && typeof G.resolveKey === 'function' ? G.resolveKey(key) : null;
          const isSec = Boolean(it.merged_into || (groupInfo && groupInfo.isGrouped && groupInfo.isSecondary));
          if (isSec) {
            const pKey = String(it.merged_into || (groupInfo && groupInfo.key) || '1');
            const axIdx = Number(it.axis_index || (groupInfo && groupInfo.axisIndex) || 1);
            aliasToPrimary.set(key, {
              primaryKey: pKey,
              axisIndex: axIdx,
              isSecondary: true,
              memberNum: it.issue_number,
              group: (groupInfo && groupInfo.group) || null,
            });
            const host = byKey.get(pKey);
            if (host) {
              host._search += ' ' + normAr(`[${it.issue_number}] ${it.issue_number} ${it.title} ${it.mutairi_marginal_title || ''}`);
            }
            return;
          }

          const isPrimaryGroup = Boolean(it.group_id || (groupInfo && groupInfo.isGrouped && !groupInfo.isSecondary));
          const grp = (groupInfo && groupInfo.group) || null;
          const displayRange = it.display_range || (grp && grp.display_range) || `[${it.issue_number}]`;
          const memberKeys = Array.isArray(it.merged_issues)
            ? it.merged_issues.map(String)
            : (grp && Array.isArray(grp.issue_numbers) ? grp.issue_numbers.map(String) : [key]);
          const axesSearch = grp && Array.isArray(grp.axes) ? grp.axes.map(a => `${a.title} ${a.range_label}`).join(' ') : '';

          const entry = {
            key,
            kind: 'issue',
            issue_number: it.issue_number,
            book_index: book.book_index,
            book_or_bab: book.book_or_bab,
            chapter_or_fasl: ch.chapter_or_fasl,
            bundle_file: book.bundle_file,
            is_group: isPrimaryGroup,
            group: grp,
            display_range: displayRange,
            member_keys: memberKeys,
            title: (grp && grp.title) || it.title,
            marginal: (grp && grp.mutairi_marginal_title) || it.mutairi_marginal_title || '',
            printed_pages: (grp && grp.printed_pages) || it.printed_pages || [],
            status: it.status || 'pending',
            available_books: it.available_books || [],
          };
          entry._search = normAr(`${displayRange} ${memberKeys.join(' ')} ${entry.title} ${entry.marginal} ${axesSearch} ${ch.chapter_or_fasl} ${book.book_or_bab}`);
          flatItems.push(entry);
          navOrder.push(key);
          byKey.set(key, entry);
        });
      });
    });

    const outroMeta = {
      key: 'outro',
      kind: 'outro',
      issue_number: 811,
      book_index: 13,
      book_or_bab: 'خاتمة الكتاب',
      chapter_or_fasl: 'خاتمة الكتاب',
      bundle_file: 'book_12.js',
      title: (manifest.outro && manifest.outro.title) || 'خاتمة الكتاب',
      marginal: 'خاتمة كتاب مختصر التحرير',
      printed_pages: (manifest.outro && manifest.outro.printed_pages) || [291],
      status: 'available',
      available_books: (manifest.outro && manifest.outro.available_books) || [],
    };
    outroMeta._search = normAr(`${outroMeta.title} خاتمه الكتاب اخر المختصر`);
    flatItems.push(outroMeta);
    navOrder.push('outro');
    byKey.set('outro', outroMeta);

    const books = [...(manifest.commentaries || [])].sort((a, b) => (a.order || a.id) - (b.order || b.id));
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
      flatItems,
      navOrder,
      byKey,
      aliasToPrimary,
    };
    return __indexCache;
  }

  /* -------------------- Dynamic <script> Bundle Loader (book_01..12.js) -------------------- */

  function loadBookBundle(bundleFile) {
    if (!bundleFile) return Promise.reject(new Error('Missing bundle filename'));
    if (__loadedBundles.has(bundleFile)) return Promise.resolve(bundleFile);
    if (__bundlePromises[bundleFile]) return __bundlePromises[bundleFile];

    const rawUrl = `./data/shuruh_810/${bundleFile}`;
    const versionedUrl = typeof window.withBuildVersion === 'function' ? window.withBuildVersion(rawUrl) : rawUrl;

    __bundlePromises[bundleFile] = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = versionedUrl;
      script.async = true;
      script.onload = () => {
        __loadedBundles.add(bundleFile);
        resolve(bundleFile);
      };
      script.onerror = () => {
        delete __bundlePromises[bundleFile];
        if (script.parentNode) script.parentNode.removeChild(script);
        reject(new Error(`تعذّر تحميل حزمة الشروح: data/shuruh_810/${bundleFile}`));
      };
      document.head.appendChild(script);
    });

    return __bundlePromises[bundleFile];
  }

  function loadMutairiMatnBundle(bookIndexOrFile) {
    let bfile = '';
    if (typeof bookIndexOrFile === 'string' && /\.js$/i.test(bookIndexOrFile.trim())) {
      bfile = bookIndexOrFile.trim();
    } else {
      const bi = Number(bookIndexOrFile) || 1;
      const mf = window.MUTAIRI_810_MANIFEST || getManifest();
      const hit = mf && Array.isArray(mf.books) ? mf.books.find(b => Number(b.book_index) === bi) : null;
      bfile = (hit && hit.bundle_file) ? hit.bundle_file : `book_${String(Math.min(12, Math.max(1, bi))).padStart(2, '0')}.js`;
    }
    const cacheKey = `m810_${bfile}`;
    if (__loadedBundles.has(cacheKey)) return Promise.resolve(true);
    if (__bundlePromises[cacheKey]) return __bundlePromises[cacheKey];
    const rawUrl = `./data/mutairi_810/bundles/${bfile}`;
    const versionedUrl = typeof window.withBuildVersion === 'function' ? window.withBuildVersion(rawUrl) : rawUrl;
    __bundlePromises[cacheKey] = new Promise((resolve) => {
      const s = document.createElement('script');
      s.src = versionedUrl;
      s.async = true;
      s.onload = () => { __loadedBundles.add(cacheKey); resolve(true); };
      s.onerror = () => { delete __bundlePromises[cacheKey]; resolve(false); };
      document.head.appendChild(s);
    });
    return __bundlePromises[cacheKey];
  }

  function getNormalizedCommentaryBlob(key) {
    const store = window.SHURUH_810_DATA;
    if (!store || !store[key]) return '';
    if (__normTextCache.has(key)) return __normTextCache.get(key);
    const cellMap = store[key];
    const parts = [];
    Object.keys(cellMap).forEach(bk => {
      const c = cellMap[bk];
      if (c && c.available && !c.isReference && c.text) {
        parts.push(c.pageCitation || '', c.text);
        if (Array.isArray(c.footnotes) && c.footnotes.length) {
          for (const fn of c.footnotes) {
            if (fn && fn.text) parts.push(fn.text);
          }
        }
      }
    });
    const norm = normAr(parts.join(' '));
    __normTextCache.set(key, norm);
    return norm;
  }

  /* -------------------- Book, Coverage & Query Filtering -------------------- */

  function getFilteredItems() {
    const idx = getShuruhIndex();
    if (!idx.ready) return [];
    const qRaw = shuruhState.query.trim();
    const parsedNum = parseIssueNumQuery(qRaw);
    const qNorm = normAr(qRaw);
    const resolvedTargetKey = parsedNum ? resolveShuruhKey(String(parsedNum), idx).primaryKey : null;

    return idx.flatItems.filter(it => {
      if (shuruhState.coverageFilter !== 'all') {
        if (it.kind !== 'issue') {
          if (shuruhState.coverageFilter !== 'available') return false;
        } else if (it.status !== shuruhState.coverageFilter) {
          return false;
        }
      }
      if (shuruhState.bookFilter !== 'all') {
        if (it.kind === 'intro' || it.kind === 'outro') {
          if (shuruhState.bookFilter !== it.kind) return false;
        } else if (Number(it.book_index) !== Number(shuruhState.bookFilter)) {
          return false;
        }
      }
      if (parsedNum) {
        return it.kind === 'issue' && (it.key === resolvedTargetKey || it.issue_number === parsedNum);
      }
      if (qNorm.length >= 2) {
        if (it._search.includes(qNorm)) return true;
        const blob = getNormalizedCommentaryBlob(it.key);
        if (blob && blob.includes(qNorm)) return true;
        return false;
      }
      return true;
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
        : 'التعريف بالشروح التسعة ومصوراتها (7 + 2)';
    }

    if (!shuruhState.booksDirectoryOpen) return;
    const idx = getShuruhIndex();
    if (!idx.ready) return;

    const renderDirCard = (b, isEnrich) => {
      const avail = b.availableIssues || 0;
      const tot = b.totalIssues || 810;
      const covCls = b.isPartial
        ? 'tint-warning text-[var(--warning)]'
        : 'tint-success text-[var(--success)]';
      const covTxt = b.isPartial
        ? (isEnrich ? `مربوط على ${avail} من ${tot} مسألة` : `شرح قطعة (${avail} من ${tot} مسألة)`)
        : (isEnrich ? `مربوط على ${avail} من ${tot} مسألة` : `متاح في ${avail} من ${tot} مسألة`);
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

  /* -------------------- Book Filter Pills, Coverage Filters & Roadmap -------------------- */

  function renderBookFilterPills(idx) {
    const wrap = document.getElementById('shuruhCategoryFilters');
    if (!wrap || !idx.ready) return;

    const pills = [
      { id: 'all', label: `الكل - خريطة الأبواب (${idx.manifest.total_issues})` },
      { id: 'intro', label: 'مقدمة المتن' },
      ...idx.manifest.books.map(b => ({
        id: String(b.book_index),
        label: `${b.book_or_bab} (${b.issue_count})`
      })),
      { id: 'outro', label: 'خاتمة الكتاب' }
    ];

    wrap.innerHTML = pills.map(p => {
      const active = String(shuruhState.bookFilter) === p.id && (p.id !== 'all' || shuruhState.showRoadmap);
      return `<button type="button" data-shuruh-book="${esc(p.id)}" class="shuruh-cat-btn ${active ? 'active-tab' : 'inactive-tab'} px-3 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer transition">${esc(p.label)}</button>`;
    }).join('');

    wrap.querySelectorAll('button[data-shuruh-book]').forEach(btn => {
      btn.addEventListener('click', () => {
        const val = btn.getAttribute('data-shuruh-book');
        if (val === 'intro' || val === 'outro') {
          window.openShuruhIssue810(val);
          return;
        }
        if (val === 'all') {
          shuruhState.bookFilter = 'all';
          shuruhState.showRoadmap = (shuruhState.coverageFilter === 'all' && !shuruhState.query.trim());
          renderShuruhTab();
          if (shuruhState.showRoadmap && typeof window.updateUrlHash === 'function') window.updateUrlHash('shuruh');
          return;
        }
        const nextBook = Number(val);
        const switchingBook = Number(shuruhState.bookFilter) !== nextBook;
        shuruhState.bookFilter = nextBook;
        shuruhState.showRoadmap = false;
        const list = getFilteredItems();
        if (list.length && (switchingBook || !list.some(x => x.key === shuruhState.selectedKey))) {
          shuruhState.selectedKey = list[0].key;
        }
        renderShuruhTab();
        if (typeof window.updateUrlHash === 'function') window.updateUrlHash(`shuruh/${shuruhState.selectedKey}`);
      });
    });
  }

  function renderSectionSubNav(idx) {
    const container = document.getElementById('shuruhSubNav');
    const subNavApi = window.EncyclopediaSectionSubNav;
    if (!container || !subNavApi) return;

    const bookNum = Number(shuruhState.bookFilter);
    if (!idx || !idx.ready || isShuruhRoadmapVisible() || !Number.isFinite(bookNum) || bookNum < 1) {
      subNavApi.hide(container);
      return;
    }

    const book = (idx.manifest.books || []).find(b => Number(b.book_index) === bookNum);
    if (!book) {
      subNavApi.hide(container);
      return;
    }

    const chapters = (book.chapters || []).map((ch, cIdx) => {
      const issues = [];
      (ch.issues || []).forEach(rawIt => {
        const entry = idx.byKey.get(String(rawIt.issue_number));
        if (!entry) return;
        issues.push({
          key: entry.key,
          num: entry.issue_number,
          displayRange: entry.display_range || `[${entry.issue_number}]`,
          title: entry.title,
          badgeTone: entry.status === 'available' ? 'success' : 'warning',
          badgeText: entry.available_books && entry.available_books.length ? `${entry.available_books.length}/9` : ''
        });
      });
      return {
        chapterIndex: cIdx + 1,
        title: ch.chapter_or_fasl,
        startIssue: ch.start_issue,
        endIssue: ch.end_issue,
        rawIssueCount: Array.isArray(ch.issues) ? ch.issues.length : issues.length,
        issues
      };
    }).filter(ch => ch.issues.length > 0);

    subNavApi.render(container, {
      tabId: 'shuruh',
      bookIndex: book.book_index,
      bookTitle: book.book_or_bab,
      bookStartIssue: book.start_issue,
      bookEndIssue: book.end_issue,
      bookTotalIssues: book.issue_count,
      selectedKey: shuruhState.selectedKey,
      chapters,
      onSelectIssue: (key, evInfo) => {
        if (shuruhState.query.trim()) {
          shuruhState.query = '';
          const inp = document.getElementById('shuruhSearchInput');
          if (inp) inp.value = '';
        }
        window.openShuruhIssue810(key, null, { skipScroll: true });
        if (evInfo && evInfo.source !== 'chapter') {
          subNavApi.smartScrollToDetail(document.getElementById('shuruhDetail'));
        }
      }
    });
  }

  function syncCoverageButtons() {
    document.querySelectorAll('#shuruhCoverageFilters button[data-shuruh-cov]').forEach(btn => {
      const val = btn.getAttribute('data-shuruh-cov') || 'all';
      const active = shuruhState.coverageFilter === val;
      btn.classList.toggle('active-tab', active);
      btn.classList.toggle('inactive-tab', !active);
    });
  }

  const SHURUH_BOOK_ORDINALS_AR = [
    '', 'القسم الأول', 'القسم الثاني', 'القسم الثالث', 'القسم الرابع',
    'القسم الخامس', 'القسم السادس', 'القسم السابع', 'القسم الثامن',
    'القسم التاسع', 'القسم العاشر', 'القسم الحادي عشر', 'القسم الثاني عشر',
    'القسم الثالث عشر'
  ];

  function renderShuruhRoadmapGrid(idx) {
    const grid = document.getElementById('shuruhRoadmapGrid');
    if (!grid || !idx.ready) return;

    const mutairiBooksByIdx = new Map();
    if (window.MUTAIRI_810_MANIFEST && Array.isArray(window.MUTAIRI_810_MANIFEST.books)) {
      window.MUTAIRI_810_MANIFEST.books.forEach(b => mutairiBooksByIdx.set(Number(b.book_index), b));
    }

    const introCard = `
      <div class="roadmap-book-card rounded-xl border border-[var(--card-border)] bg-[var(--content)] p-3.5 flex flex-col justify-between gap-2.5 min-w-0">
        <div class="space-y-2 min-w-0">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[10px] font-extrabold">المقدمة</span>
          </div>
          <h4 class="text-sm font-extrabold text-[var(--foreground)] m-0">مقدمة المتن (الخطبة ومنهج المصنف)</h4>
          <p class="text-[11px] text-[var(--muted-foreground)] m-0">شروح الخطبة والبسملة واصطلاح ابن النجار في الشروح التسعة.</p>
          <details class="roadmap-intro-details">
            <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">تمهيد مقدمة المتن</summary>
            <div class="roadmap-book-intro mt-1.5 space-y-1.5 text-xs leading-relaxed text-[var(--foreground)] prose-ar">
              <p class="m-0">يستهلّ ابن النجار مختصره بالبسملة والحمدلة والصلاة والسلام على النبي ﷺ وآله وصحبه، ثم يبيّن أصله «تحرير المنقول» للمرداوي، ويضبط اصطلاحه في الترجيح وحكاية الخلاف بين «في وجه» و«في قول» أو «على قول».</p>
            </div>
          </details>
        </div>
        <button type="button" onclick="window.openShuruhIssue810('intro')" class="w-full px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">عرض شروح مقدمة المتن ←</button>
      </div>`;

    const bookCards = idx.manifest.books.map(book => {
      const bookOrdLabel = SHURUH_BOOK_ORDINALS_AR[book.book_index] || `القسم ${book.book_index}`;
      const mBook = mutairiBooksByIdx.get(Number(book.book_index));
      const introParas = (mBook && mBook.section_intro && Array.isArray(mBook.section_intro.paragraphs))
        ? mBook.section_intro.paragraphs
        : [];
      const bookIntroHtml = introParas.length
        ? `<details class="roadmap-intro-details">
             <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">تمهيد القسم</summary>
             <div class="roadmap-book-intro mt-1.5 space-y-1.5 text-xs leading-relaxed text-[var(--foreground)] prose-ar">
               ${introParas.map(p => `<p class="m-0">${esc(p)}</p>`).join('')}
             </div>
           </details>`
        : '';

      const chRows = (book.chapters || []).map(ch => `
          <button type="button" onclick="window.openShuruhIssue810('${ch.start_issue}')" class="w-full text-right px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] hover:border-[var(--primary)] transition flex items-center justify-between gap-2 text-xs cursor-pointer">
            <span class="font-semibold text-[var(--foreground)] leading-snug">${esc(ch.chapter_or_fasl)}</span>
          </button>`).join('');

      return `
        <div class="roadmap-book-card rounded-xl border border-[var(--card-border)] bg-[var(--content)] p-3.5 space-y-2.5 min-w-0">
          <div class="flex items-center justify-between gap-2">
            <span class="px-2 py-0.5 rounded-md tint-primary border text-[var(--primary)] text-[10px] font-extrabold">${esc(bookOrdLabel)}</span>
          </div>
          <h4 class="text-sm font-extrabold text-[var(--foreground)] m-0 leading-snug">${esc(book.book_or_bab)}</h4>
          <div class="flex flex-wrap gap-1.5 text-[10px] font-bold">
            <span class="px-2 py-0.5 rounded-full tint-success border text-[var(--success)]">شروح متاحة: ${book.covered_count}</span>
            ${book.pending_count ? `<span class="px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)]">بانتظار الاستكمال: ${book.pending_count}</span>` : ''}
          </div>
          ${bookIntroHtml}
          <details class="roadmap-chapters-details">
            <summary class="text-xs font-bold text-[var(--primary)] py-1 px-1">الفصول (${book.chapters_count})</summary>
            <div class="mt-2 space-y-1.5 max-h-64 overflow-y-auto pl-1">${chRows}</div>
          </details>
          <div class="pt-1 border-t border-[var(--card-border)] flex items-center justify-between gap-2">
            <button type="button" onclick="window.openShuruhBook810(${book.book_index})" class="flex-1 px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-bold text-[var(--foreground)] hover:text-[var(--primary)] transition cursor-pointer">تصفّح شروح الباب ←</button>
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
          <p class="text-[11px] text-[var(--muted-foreground)] m-0">تعليقات الشراح على خاتمة ابن النجار الفتوحي.</p>
        </div>
        <button type="button" onclick="window.openShuruhIssue810('outro')" class="w-full px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer">عرض شروح خاتمة الكتاب ←</button>
      </div>`;

    grid.innerHTML = introCard + bookCards + outroCard;
  }

  function isShuruhRoadmapVisible() {
    return Boolean(
      shuruhState.showRoadmap &&
      shuruhState.bookFilter === 'all' &&
      shuruhState.coverageFilter === 'all' &&
      !shuruhState.query.trim() &&
      !shuruhState.deepSearchActive
    );
  }
  window.isShuruhRoadmapVisible = isShuruhRoadmapVisible;

  /* -------------------- Reading Preferences DOM Sync -------------------- */

  function applyGlobalReadingPrefAttrs() {
    if (typeof document === 'undefined') return;
    const detail = document.getElementById('shuruhDetail');
    if (!detail) return;
    detail.style.setProperty('--shuruh-font-size', `${FONT_SIZES_REM[shuruhState.fontStep] || 1.0}rem`);
  }

  /* -------------------- Sidebar & Main Detail Rendering -------------------- */

  function renderSidebarList(filtered) {
    const listEl = document.getElementById('shuruhIssueList');
    const countEl = document.getElementById('shuruhFilteredCount');
    if (countEl) countEl.textContent = String(filtered.length);
    if (!listEl) return;

    if (!filtered.length) {
      listEl.innerHTML = `
        <div class="p-4 text-center space-y-2">
          <div class="text-xs text-[var(--muted-foreground)]">لا توجد مسائل مطابقة للتصفية الحالية.</div>
          <button type="button" onclick="runShuruhDeepSearch()" class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold cursor-pointer">ابحث في كامل نصوص الشروح التسعة</button>
        </div>`;
      return;
    }

    let lastCh = '';
    const parts = [];
    for (const it of filtered) {
      const chKey = `${it.book_or_bab} — ${it.chapter_or_fasl}`;
      if (chKey !== lastCh) {
        lastCh = chKey;
        parts.push(`<div class="px-2 pt-2.5 pb-1 text-[10px] font-extrabold text-[var(--primary)] border-b border-[var(--card-border)]/70">${esc(it.chapter_or_fasl)}</div>`);
      }
      const isSel = it.key === shuruhState.selectedKey;
      const specialLabel = it.kind === 'intro' ? 'المقدمة' : (it.kind === 'outro' ? 'الخاتمة' : '');
      const dotCls = it.status === 'available' ? 'bg-[var(--success)]' : 'bg-[var(--warning)]';
      const axesBadge = it.is_group && it.group && Array.isArray(it.group.axes) ? `${it.group.axes.length} محاور` : '';
      parts.push(`
        <button
          type="button"
          data-shuruh-key="${esc(it.key)}"
          onclick="window.openShuruhIssue810('${esc(it.key)}')"
          class="w-full text-right p-2.5 rounded-lg border transition cursor-pointer ${isSel ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] shadow-sm' : 'bg-[var(--content)] hover:border-[var(--primary)] text-[var(--foreground)] border-[var(--card-border)]'}"
        >
          <div class="flex items-center justify-between gap-1.5 mb-1">
            <span class="inline-flex items-center gap-1.5">
              <span class="w-2 h-2 rounded-full ${isSel ? 'bg-white' : dotCls} shrink-0"></span>
              ${specialLabel ? `<span class="text-[11px] font-extrabold">${esc(specialLabel)}</span>` : ''}
              ${axesBadge ? `<span class="px-1.5 py-0.5 rounded-full text-[9px] font-bold ${isSel ? 'bg-white/20 text-white' : 'tint-primary text-[var(--primary)]'}">${esc(axesBadge)}</span>` : ''}
            </span>
            <span class="text-[10px] ${isSel ? 'text-white/85' : 'text-[var(--muted-foreground)]'} font-semibold">${it.available_books.length ? `${it.available_books.length}/9` : 'بانتظار الشرح'}</span>
          </div>
          <div class="text-xs font-bold leading-snug line-clamp-2">${esc(it.title)}</div>
        </button>`);
    }
    listEl.innerHTML = parts.join('');
  }

  function renderCommentaryCardHtml(book, cell, key, idx, rx, isEnrichment, activeAxisFilter) {
    const isAvail = Boolean(cell && cell.available);
    const isRef = Boolean(isAvail && cell.isReference);
    const isOpen = isAvail ? Boolean(shuruhState.openBooks[book.key]) : Boolean(shuruhState.openUnavailableInfo[book.key]);

    // Resolve actual display cell (if reference, pull text from primaryIssueKey within same loaded bundle)
    let resolvedCell = cell;
    let primaryMeta = null;
    if (isRef && cell.primaryIssueKey) {
      const store = window.SHURUH_810_DATA || {};
      const pRow = store[cell.primaryIssueKey];
      if (pRow && pRow[book.key] && pRow[book.key].available) {
        resolvedCell = pRow[book.key];
      }
      primaryMeta = idx.byKey.get(String(cell.primaryIssueKey)) || null;
    }

    // Optional single-axis slice for grouped multi-axis issues ([1-9], [10-11], etc.)
    // When this cell is an external isReference to another grouped issue (e.g., [10-11] -> [1-9] Axis 4),
    // slice by cell.externalAxisIndex instead of the current issue's local activeAxisFilter!
    let axisSlice = null;
    let axisMissingInBook = false;
    let effectiveRef = isRef ? cell : null;
    if (isRef && cell.externalAxisIndex && resolvedCell && Array.isArray(resolvedCell.axisSegments)) {
      axisSlice = resolvedCell.axisSegments.find(seg => Number(seg.axis_index) === Number(cell.externalAxisIndex)) || null;
    } else if (!isRef && activeAxisFilter && activeAxisFilter !== 'all' && resolvedCell && Array.isArray(resolvedCell.axisSegments)) {
      axisSlice = resolvedCell.axisSegments.find(seg => Number(seg.axis_index) === Number(activeAxisFilter)) || null;
      if (!axisSlice) {
        const axExtRef = resolvedCell.externalAxisRefs && resolvedCell.externalAxisRefs[String(activeAxisFilter)];
        if (axExtRef && axExtRef.primaryIssueKey) {
          effectiveRef = axExtRef;
          const store = window.SHURUH_810_DATA || {};
          const extRow = store[axExtRef.primaryIssueKey];
          if (extRow && extRow[book.key] && extRow[book.key].available) {
            resolvedCell = extRow[book.key];
            if (axExtRef.externalAxisIndex && Array.isArray(resolvedCell.axisSegments)) {
              axisSlice = resolvedCell.axisSegments.find(seg => Number(seg.axis_index) === Number(axExtRef.externalAxisIndex)) || null;
            }
          }
        } else {
          axisMissingInBook = true;
        }
      }
    }

    const bodyText = axisSlice ? (axisSlice.text || '') : (axisMissingInBook ? '' : ((resolvedCell && resolvedCell.text) || ''));
    const bodyFootnotes = axisSlice ? (axisSlice.footnotes || []) : (axisMissingInBook ? [] : ((resolvedCell && resolvedCell.footnotes) || []));
    const matchCount = (isAvail && rx && bodyText) ? countMatchesWithRegex(bodyText, rx) : 0;
    const fnCount = Array.isArray(bodyFootnotes) ? bodyFootnotes.length : 0;
    const cite = (axisSlice && axisSlice.pageCitation) || (effectiveRef && effectiveRef.pageCitation) || (cell && cell.pageCitation) || (resolvedCell && resolvedCell.pageCitation) || '';
    const driveUrl = (effectiveRef && effectiveRef.driveUrl) || (cell && cell.driveUrl) || (resolvedCell && resolvedCell.driveUrl) || book.driveUrl || '';

    const accentBorder = isOpen
      ? (isEnrichment ? 'border-[var(--chart-1)]' : 'border-[var(--primary)]')
      : 'border-[var(--card-border)]';
    const badgeBg = isEnrichment ? 'bg-[var(--chart-1)] text-white' : 'bg-[var(--primary)] text-[var(--primary-foreground)]';
    const dispOrder = book.groupOrder || book.order;

    let scopeBanner = '';
    if (effectiveRef && effectiveRef.primaryIssueKey) {
      const covList = Array.isArray(effectiveRef.coversIssues) ? effectiveRef.coversIssues.map(n => `[${n}]`).join('، ') : `[${effectiveRef.primaryIssueKey}]`;
      const targetLabel = effectiveRef.externalDisplayRange
        ? `${effectiveRef.externalDisplayRange}${effectiveRef.externalAxisIndex ? ` (المحور ${effectiveRef.externalAxisIndex})` : ''}`
        : `[${effectiveRef.primaryIssueKey}]`;
      const openCall = effectiveRef.externalAxisIndex
        ? `window.openShuruhIssue810('${esc(effectiveRef.primaryIssueKey)}', '${esc(book.key)}', { axisIndex: ${Number(effectiveRef.externalAxisIndex)} })`
        : `window.openShuruhIssue810('${esc(effectiveRef.primaryIssueKey)}', '${esc(book.key)}')`;
      scopeBanner = `
        <div class="p-3 rounded-lg tint-primary border text-xs flex flex-wrap items-center justify-between gap-2">
          <span><strong>نص تراثي متصل:</strong> أورد المصنّف شرح هذه المسألة متصلاً ضمن المسألة <strong>${esc(targetLabel)}</strong> (يشمل المسائل: ${esc(covList)}) دون بترٍ لكلامه.</span>
          <button type="button" onclick="${openCall}" class="px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-bold hover:opacity-90 transition cursor-pointer shrink-0">الانتقال إلى المسألة ${esc(targetLabel)} ←</button>
        </div>`;
    } else if (cell && Array.isArray(cell.coversIssues) && cell.coversIssues.length > 1) {
      const covList = cell.coversIssues.map(n => `[${n}]`).join('، ');
      scopeBanner = `
        <div class="px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--card-border)] text-[11px] text-[var(--muted-foreground)]">
          نطاق هذا المقطع التراثي المتصل: يشمل المسائل <strong>${esc(covList)}</strong>.
        </div>`;
    }

    let bodySection = '';
    if (isOpen && isAvail) {
      if (axisMissingInBook) {
        bodySection = `
          <div class="p-3.5 sm:p-4 border-t border-[var(--card-border)] bg-[var(--content)]/55 text-xs text-[var(--muted-foreground)] prose-ar flex items-center justify-between flex-wrap gap-2">
            <span>تناول الشارح هذا المحور مدمجاً ضمن سياق المحاور الأخرى من المسألة الموحّدة دون فصل.</span>
            <button type="button" onclick="window.setShuruhAxisFilter('all')" class="px-2.5 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-bold cursor-pointer">عرض كامل شرح المسألة</button>
          </div>`;
      } else {
        const formatted = formatCommentaryBodyHtml(bodyText, book.key, rx, bodyFootnotes, book.title);
        const surfaceCls = [
          'shuruh-reading-surface',
          shuruhState.wideLineSpacing ? 'shuruh-spacing-wide' : '',
          !shuruhState.showInlinePages ? 'shuruh-hide-inline-pages' : ''
        ].filter(Boolean).join(' ');
        bodySection = `
          <div class="p-3.5 sm:p-5 border-t border-[var(--card-border)] space-y-3 bg-[var(--card)]">
            ${scopeBanner}
            <div class="flex items-center justify-between flex-wrap gap-2 text-[11px] pb-2 border-b border-[var(--card-border)]">
              <div class="flex items-center gap-2 flex-wrap text-[var(--muted-foreground)]">
                ${axisSlice ? `<span class="px-2 py-0.5 rounded tint-primary border text-[var(--primary)] font-bold">المحور ${axisSlice.axis_index} ${esc(axisSlice.range_label)}</span>` : ''}
                ${cite ? `<span class="px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] font-bold text-[var(--foreground)]">${esc(cite)}</span>` : ''}
                ${fnCount ? `<span class="px-2 py-0.5 rounded tint-warning border text-[var(--warning)] font-bold">${fnCount} حاشية تفاعلية</span>` : ''}
              </div>
              <div class="flex items-center gap-1.5 flex-wrap">
                ${driveUrl ? `<a href="${esc(driveUrl)}" target="_blank" rel="noopener noreferrer" class="px-2 py-1 rounded-md bg-[var(--content)] border border-[var(--border)] text-[var(--link)] font-bold hover:border-[var(--primary)] transition">المصورة ↗</a>` : ''}
                <div class="card-actions-group">
                  <button type="button" onclick="window.copyShuruhBookLink810('${esc(key)}','${esc(book.key)}')" class="card-action-icon" title="نسخ رابط هذا الشرح" aria-label="نسخ رابط الشرح">🔗</button>
                  <button type="button" onclick="window.copyShuruhBookText810('${esc(key)}','${esc(book.key)}')" class="card-action-icon" title="نسخ نص الشرح" aria-label="نسخ نص الشرح">📋</button>
                  <button type="button" onclick="window.openSuggestionForShuruh('${esc(key)}','${esc(book.key)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذا الشرح" aria-label="إرسال ملاحظة">💬</button>
                </div>
              </div>
            </div>
            <div class="${surfaceCls}" style="font-size:${FONT_SIZES_REM[shuruhState.fontStep] || 1.0}rem">${formatted}</div>
          </div>`;
      }
    } else if (isOpen && !isAvail) {
      const note = (cell && cell.text) || book.coverageNote || 'لم يرد شرح مستقل لهذا الموضع في هذا الكتاب.';
      bodySection = `
        <div class="p-3.5 border-t border-[var(--card-border)] bg-[var(--content)]/60 text-xs text-[var(--muted-foreground)] prose-ar">
          ${esc(note)}
        </div>`;
    }

    return `
      <div id="shuruh-book-card-${esc(book.key)}" class="rounded-xl border ${accentBorder} ${isOpen ? 'overflow-visible shuruh-card-open shadow-sm' : 'overflow-hidden bg-[var(--content)]'} transition">
        <div
          class="${isOpen ? 'shuruh-open-sticky-header' : ''} px-3.5 py-3 bg-[var(--content)] flex items-center justify-between gap-2.5 flex-wrap cursor-pointer select-none"
          data-shuruh-card-toggle="${esc(book.key)}"
          data-shuruh-card-avail="${isAvail ? '1' : '0'}"
        >
          <div class="flex items-center gap-2.5 min-w-0 flex-1">
            <span class="inline-flex items-center justify-center w-6 h-6 rounded-lg ${isAvail ? badgeBg : 'bg-[var(--card)] border border-[var(--card-border)] text-[var(--muted-foreground)]'} text-xs font-extrabold shrink-0">${dispOrder}</span>
            <div class="min-w-0">
              <div class="text-xs sm:text-sm font-extrabold text-[var(--foreground)] truncate">${esc(book.title)}</div>
              <div class="text-[11px] text-[var(--muted-foreground)] truncate">${esc(book.author)}${cite ? ` • ${esc(cite)}` : ''}</div>
            </div>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap shrink-0">
            ${matchCount ? `<span class="px-2 py-0.5 rounded-full bg-[var(--primary)] text-[var(--primary-foreground)] text-[10px] font-bold">${matchCount} مطابقة</span>` : ''}
            ${axisMissingInBook ? `<span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[10px] font-semibold">مدمج مع المحاور الأخرى</span>` : ''}
            ${isRef ? `<span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[10px] font-bold">متصل مع [${esc(cell.primaryIssueKey)}]</span>` : ''}
            ${!isAvail ? `<span class="px-2 py-0.5 rounded-full bg-[var(--card)] border border-[var(--card-border)] text-[var(--muted-foreground)] text-[10px] font-semibold">غير متاح هنا</span>` : ''}
            <button
              type="button"
              data-shuruh-toggle-btn="${esc(book.key)}"
              data-shuruh-card-avail="${isAvail ? '1' : '0'}"
              aria-expanded="${isOpen ? 'true' : 'false'}"
              class="px-2.5 py-1 rounded-lg border text-xs font-bold transition cursor-pointer ${isOpen ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]' : 'bg-[var(--card)] text-[var(--foreground)] border-[var(--border)] hover:border-[var(--primary)]'}"
            >${isOpen ? 'إغلاق ▴' : (isAvail ? 'قراءة الشرح ▾' : 'التوضيح ▾')}</button>
          </div>
        </div>
        ${bodySection}
      </div>`;
  }

  function extractMatnFromRec(rec) {
    if (!rec) return '';
    return String(
      rec.matn_text ||
      rec.text ||
      (rec.elements && rec.elements.fakk_wa_surah && rec.elements.fakk_wa_surah.matn) ||
      ''
    ).trim();
  }

  function formatMatnBlockHtml(rawMatn, q, rx, footnotes) {
    const clean = String(rawMatn || '').trim();
    if (!clean) return '';
    if (typeof window.renderFormattedMatnHtml === 'function') {
      return window.renderFormattedMatnHtml(clean, q || '', footnotes);
    }
    return clean.split(/\n+/).map(l => l.trim()).filter(Boolean)
      .map(line => `<p class="sharh-matn-para">${hiWithRegex(line, rx)}</p>`)
      .join('');
  }

  function getMatnPlainTextForMeta(meta, mStore, curAxisFilter) {
    if (!meta || !mStore) return '';
    const isGrouped = Boolean(meta.is_group && meta.group && Array.isArray(meta.group.axes));
    if (isGrouped) {
      const targetAxes = curAxisFilter === 'all'
        ? meta.group.axes
        : meta.group.axes.filter(a => Number(a.axis_index) === Number(curAxisFilter));
      const parts = targetAxes.map(ax => {
        const texts = (ax.issues || []).map(num => extractMatnFromRec(mStore[String(num)])).filter(Boolean);
        if (!texts.length) return '';
        return targetAxes.length > 1
          ? `المحور ${ax.axis_index}: ${ax.title}\n${texts.join('\n')}`
          : texts.join('\n');
      }).filter(Boolean);
      if (parts.length) return parts.join('\n\n');
    }
    return extractMatnFromRec(mStore[meta.key]);
  }

  function renderShuruhMatnBoxHtml(meta, mStore, curAxisFilter, q, rx) {
    if (!meta || !mStore) return '';
    const isGrouped = Boolean(meta.is_group && meta.group && Array.isArray(meta.group.axes));
    const matnBoxTitle = meta.kind === 'intro'
      ? 'مقدمة متن «مختصر التحرير» (لابن النجار الفتوحي)'
      : (meta.kind === 'outro'
        ? 'خاتمة متن «مختصر التحرير» (لابن النجار الفتوحي)'
        : 'متن «مختصر التحرير» (لابن النجار الفتوحي)');

    let contentHtml = '';
    if (isGrouped) {
      const targetAxes = curAxisFilter === 'all'
        ? meta.group.axes
        : meta.group.axes.filter(a => Number(a.axis_index) === Number(curAxisFilter));
      const axisBlocks = targetAxes.map(ax => {
        const itemsHtml = (ax.issues || []).map(num => {
          const r = mStore[String(num)];
          const txt = extractMatnFromRec(r);
          return txt ? formatMatnBlockHtml(txt, q, rx, r && r.footnotes) : '';
        }).filter(Boolean).join('');
        if (!itemsHtml) return '';
        if (targetAxes.length > 1) {
          return `
            <div class="space-y-1.5">
              <div class="text-xs font-extrabold text-[var(--primary)]">المحور ${ax.axis_index}: ${esc(ax.title)}</div>
              <div class="space-y-1">${itemsHtml}</div>
            </div>`;
        }
        return itemsHtml;
      }).filter(Boolean);
      if (axisBlocks.length) {
        contentHtml = axisBlocks.join('<hr class="border-[var(--card-border)] my-2.5" />');
      }
    }

    if (!contentHtml) {
      const matnRec = mStore[meta.key] || null;
      const singleText = extractMatnFromRec(matnRec);
      if (singleText) {
        contentHtml = formatMatnBlockHtml(singleText, q, rx, matnRec && matnRec.footnotes);
      }
    }

    if (!contentHtml) return '';

    return `
      <div id="shuruhMatnBox" class="p-4 sm:p-5 rounded-xl tint-primary border space-y-2.5 shadow-sm">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs sm:text-sm font-bold text-[var(--primary)]">${esc(matnBoxTitle)}</span>
          <button type="button" onclick="window.copyShuruhMatnOnly('${esc(meta.key)}')" class="text-[11px] font-bold text-[var(--primary)] hover:underline cursor-pointer">نسخ المتن</button>
        </div>
        <blockquote class="matn-text sharh-matn-box-text text-base sm:text-xl font-bold m-0">${contentHtml}</blockquote>
      </div>`;
  }

  function ensureShuruhDetailDelegation() {
    const detailEl = document.getElementById('shuruhDetail');
    if (!detailEl || detailEl.dataset.shuruhDelegated === '1') return;
    detailEl.dataset.shuruhDelegated = '1';
    detailEl.addEventListener('click', (ev) => {
      const expandBtn = ev.target.closest('[data-shuruh-expand-all]');
      if (expandBtn) {
        ev.preventDefault();
        window.expandAllAvailableShuruh(expandBtn.getAttribute('data-shuruh-expand-all') || shuruhState.selectedKey);
        return;
      }
      const collapseBtn = ev.target.closest('[data-shuruh-collapse-all]');
      if (collapseBtn) {
        ev.preventDefault();
        window.collapseAllShuruh();
        return;
      }
      const toggleBtn = ev.target.closest('[data-shuruh-toggle-btn]');
      if (toggleBtn) {
        ev.preventDefault();
        const bk = toggleBtn.getAttribute('data-shuruh-toggle-btn');
        const avail = toggleBtn.getAttribute('data-shuruh-card-avail') === '1';
        window.toggleShuruhBook(bk, avail);
        return;
      }
      const cardHead = ev.target.closest('[data-shuruh-card-toggle]');
      if (cardHead && !ev.target.closest('button,a,input,select')) {
        ev.preventDefault();
        const bk = cardHead.getAttribute('data-shuruh-card-toggle');
        const avail = cardHead.getAttribute('data-shuruh-card-avail') === '1';
        window.toggleShuruhBook(bk, avail);
      }
    });
  }

  function renderDetailView(idx, opts) {
    const detailEl = document.getElementById('shuruhDetail');
    if (!detailEl) return;
    ensureShuruhDetailDelegation();

    const meta = idx.byKey.get(shuruhState.selectedKey) || idx.flatItems[0];
    if (!meta) return;
    shuruhState.selectedKey = meta.key;

    const store = window.SHURUH_810_DATA || {};
    const mStore = window.MUTAIRI_810_DATA || {};
    const needShuruh = !store[meta.key];
    const memberKeys = Array.isArray(meta.member_keys) && meta.member_keys.length ? meta.member_keys : [meta.key];
    const needMatn = !mStore[meta.key] || memberKeys.some(mk => !mStore[mk]);

    if (needShuruh || needMatn) {
      shuruhState.loadingBookFile = meta.bundle_file;
      detailEl.innerHTML = `
        <div class="p-8 text-center space-y-2">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-[var(--primary)] border-t-transparent animate-spin"></div>
          <div class="text-xs font-bold text-[var(--primary)]">جارٍ تحميل نصوص الشروح التسعة لهذا الباب...</div>
        </div>`;
      Promise.all([
        needShuruh ? loadBookBundle(meta.bundle_file) : Promise.resolve(),
        needMatn ? loadMutairiMatnBundle(meta.bundle_file || meta.book_index) : Promise.resolve()
      ]).then(() => {
        shuruhState.loadingBookFile = null;
        shuruhState.chunkError = null;
        renderDetailView(idx, opts);
      }).catch(err => {
        shuruhState.loadingBookFile = null;
        shuruhState.chunkError = err.message;
        detailEl.innerHTML = `
          <div class="p-6 text-center space-y-3">
            <div class="text-xs text-red-600 font-bold">${esc(err.message)}</div>
            <button type="button" onclick="retryLoadCurrentShuruhChunk()" class="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold cursor-pointer">إعادة المحاولة</button>
          </div>`;
      });
      return;
    }

    if (window.EncyclopediaFootnotes) window.EncyclopediaFootnotes.clearScope('shuruh');

    const row = store[meta.key] || {};
    const isGrouped = Boolean(meta.is_group && meta.group && Array.isArray(meta.group.axes));
    const curAxisFilter = isGrouped ? shuruhState.axisFilter : 'all';

    const qTrim = shuruhState.query.trim();
    const rx = buildHighlightRegex(qTrim);
    const matnBoxHtml = renderShuruhMatnBoxHtml(meta, mStore, curAxisFilter, qTrim, rx);

    const navIdx = idx.navOrder.indexOf(meta.key);
    const prevKey = navIdx > 0 ? idx.navOrder[navIdx - 1] : null;
    const nextKey = navIdx >= 0 && navIdx < idx.navOrder.length - 1 ? idx.navOrder[navIdx + 1] : null;
    const prevMeta = prevKey ? idx.byKey.get(prevKey) : null;
    const nextMeta = nextKey ? idx.byKey.get(nextKey) : null;

    const specialBadge = meta.kind === 'intro' ? 'المقدمة' : (meta.kind === 'outro' ? 'خاتمة الكتاب' : '');
    const headingTitle = meta.title;
    const shortShuruhTitle = (m) => {
      if (!m) return '';
      const t = String(m.title || '').trim();
      return t.length > 30 ? t.slice(0, 29) + '…' : t;
    };

    const navBar = (isTop) => `
      <div class="flex items-center justify-between gap-2 flex-wrap ${isTop ? 'pb-3 border-b border-[var(--card-border)]' : 'pt-4 border-t border-[var(--card-border)]'}">
        <button
          type="button"
          ${prevMeta ? `onclick="window.openShuruhIssue810('${esc(prevMeta.key)}')"` : 'disabled'}
          title="${prevMeta ? esc(prevMeta.title) : ''}"
          class="px-3 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition max-w-[44%] truncate ${prevMeta ? 'hover:border-[var(--primary)] hover:text-[var(--primary)] cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
        >→ السابق${prevMeta ? `: ${esc(shortShuruhTitle(prevMeta))}` : ''}</button>
        <div class="flex items-center gap-1.5 flex-wrap">
          <button type="button" onclick="window.showShuruhRoadmapView()" class="px-2.5 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-semibold cursor-pointer">خريطة الأبواب</button>
          <input
            type="number"
            min="1"
            max="810"
            placeholder="انتقال برقم المسألة"
            class="w-32 px-2 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs text-center"
            onkeydown="if(event.key==='Enter'){const v=parseInt(this.value,10);if(v>=1&&v<=810){window.openShuruhIssue810(String(v));this.value='';}}"
          />
        </div>
        <button
          type="button"
          ${nextMeta ? `onclick="window.openShuruhIssue810('${esc(nextMeta.key)}')"` : 'disabled'}
          title="${nextMeta ? esc(nextMeta.title) : ''}"
          class="px-3 py-1.5 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold transition max-w-[44%] truncate ${nextMeta ? 'hover:border-[var(--primary)] hover:text-[var(--primary)] cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
        >التالي${nextMeta ? `: ${esc(shortShuruhTitle(nextMeta))}` : ''} ←</button>
      </div>`;

    let bodyHtml = '';
    if (meta.status === 'pending' && meta.available_books.length === 0) {
      bodyHtml = `
        <div class="p-5 rounded-xl tint-warning border space-y-2">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="px-2.5 py-0.5 rounded-full text-xs font-bold border tint-warning text-[var(--warning)]">بانتظار استكمال ربط الشروح التسعة</span>
            ${meta.marginal ? `<span class="text-xs font-bold text-[var(--foreground)]">العنوان الجانبي: «${esc(meta.marginal)}»</span>` : ''}
          </div>
          <p class="text-xs sm:text-sm text-[var(--foreground)] prose-ar m-0 leading-relaxed">
            أُفردت هذه المسألة في موضعها الصحيح بنصها المشكول، وهي بانتظار استكمال ربط نصوص الشروح التسعة عليها.
          </p>
        </div>`;
    } else {
      const availPrimary = idx.primaryBooks.filter(b => row[b.key] && row[b.key].available).length;
      const availEnrich = idx.enrichmentBooks.filter(b => row[b.key] && row[b.key].available).length;
      const openAvailCount = idx.books.filter(b => row[b.key] && row[b.key].available && shuruhState.openBooks[b.key]).length;
      const primaryCards = idx.primaryBooks.map(b => renderCommentaryCardHtml(b, row[b.key], meta.key, idx, rx, false, curAxisFilter)).join('');
      const enrichCards = idx.enrichmentBooks.map(b => renderCommentaryCardHtml(b, row[b.key], meta.key, idx, rx, true, curAxisFilter)).join('');

      const axisFilterBar = isGrouped ? `
        <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/65 p-3 space-y-2">
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <span class="text-xs font-extrabold text-[var(--primary)]">محاور المسألة الموحّدة (متسقة مع تطور المسائل والشرح الكبير على مختصر التحرير):</span>
            <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">جميع المقاطع والحواشي محفوظة حرفياً</span>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap" role="group" aria-label="تصفية الشروح التسعة حسب المحور">
            <button type="button" onclick="window.setShuruhAxisFilter('all')" class="px-2.5 py-1 rounded-lg border text-[11px] font-bold transition cursor-pointer ${curAxisFilter === 'all' ? 'active-tab' : 'inactive-tab'}">الكل (${meta.group.axes.length} محاور)</button>
            ${meta.group.axes.map(ax => `
              <button type="button" onclick="window.setShuruhAxisFilter(${ax.axis_index})" class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition cursor-pointer ${Number(curAxisFilter) === Number(ax.axis_index) ? 'active-tab' : 'inactive-tab'}">
                المحور ${ax.axis_index}: ${esc(ax.title)}
              </button>
            `).join('')}
          </div>
        </div>
      ` : '';

      bodyHtml = `
        ${axisFilterBar}
        <div class="flex items-center justify-between flex-wrap gap-2 p-2.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)]">
          <div class="text-xs font-bold text-[var(--foreground)]">
            الشروح المتاحة في هذه المسألة: <span class="text-[var(--primary)]">${availPrimary}</span> أصيلة + <span class="text-[var(--chart-1)]">${availEnrich}</span> للاستزادة${openAvailCount > 0 ? ` <span class="text-[var(--muted-foreground)] font-semibold">• ${openAvailCount} مفتوح</span>` : ''}
          </div>
          <div class="flex items-center gap-1.5 flex-wrap">
            <button type="button" data-shuruh-expand-all="${esc(meta.key)}" class="px-2.5 py-1 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-bold cursor-pointer">فتح جميع الشروح المتاحة</button>
            <button type="button" data-shuruh-collapse-all="1" class="px-2.5 py-1 rounded-lg bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-semibold cursor-pointer">طيّ الكل</button>
          </div>
        </div>
        <div class="space-y-3">
          <div class="text-xs font-extrabold text-[var(--primary)]">أولاً: شروح «مختصر التحرير» السبعة بترتيبها الزمني</div>
          <div class="space-y-2.5">${primaryCards}</div>
        </div>
        ${idx.enrichmentBooks.length ? `
          <div class="space-y-3 pt-2 border-t border-[var(--card-border)]">
            <div class="text-xs font-extrabold text-[var(--chart-1)]">ثانياً: لمن أراد الاستزادة (التحبير وإتحاف ذوي البصائر)</div>
            <div class="space-y-2.5">${enrichCards}</div>
          </div>
        ` : ''}`;
    }

    detailEl.innerHTML = `
      ${navBar(true)}
      <header class="border-b border-[var(--card-border)] pb-4 space-y-2.5" data-shuruh-key="${esc(meta.key)}" data-issue-number="${meta.kind === 'issue' ? meta.issue_number : ''}">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5">
          <div class="space-y-1.5 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-[11px] font-semibold text-[var(--muted-foreground)]">
              <span>${esc(meta.book_or_bab)}</span>
              ${meta.chapter_or_fasl && meta.chapter_or_fasl !== meta.book_or_bab ? `<span>←</span><span>${esc(meta.chapter_or_fasl)}</span>` : ''}
            </div>
            <div class="flex flex-wrap items-center gap-2">
              ${specialBadge ? `<span class="px-2.5 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold">${esc(specialBadge)}</span>` : ''}
              ${meta.marginal && meta.marginal !== meta.title && meta.kind === 'issue' ? `<span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] text-[var(--muted-foreground)]">${esc(meta.marginal)}</span>` : ''}
            </div>
            <h3 class="text-base sm:text-xl font-extrabold text-[var(--foreground)] m-0 leading-snug">${esc(headingTitle)}</h3>
          </div>
          <div class="flex flex-col items-end gap-2 shrink-0 self-end sm:self-start">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <a href="#sharh/${esc(meta.key)}" onclick="if(typeof window.openMutairi810Issue==='function'){window.openMutairi810Issue('${esc(meta.key)}', { resetFilters: true });return false;}" class="px-2.5 py-1.5 rounded-lg tint-primary border text-[var(--primary)] font-bold hover:opacity-90 transition whitespace-nowrap">الشرح الكبير ←</a>
              <a href="#tatawwur/${esc(meta.key)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('tatawwur/${esc(meta.key)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition whitespace-nowrap">تطور المسألة ←</a>
            </div>
            <div class="card-actions-group" aria-label="إجراءات المسألة">
              <button type="button" onclick="window.copyShuruhIssueLink810('${esc(meta.key)}')" class="card-action-icon" title="رابط المسألة" aria-label="نسخ رابط المسألة">🔗</button>
              <button type="button" onclick="window.copyShuruhIssueText810('${esc(meta.key)}')" class="card-action-icon" title="نسخ المسألة" aria-label="نسخ المسألة">📋</button>
              <button type="button" onclick="window.openSuggestionForShuruh('${esc(meta.key)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذه المسألة" aria-label="إرسال ملاحظة">💬</button>
            </div>
          </div>
        </div>
      </header>
      ${matnBoxHtml}
      <div class="space-y-4">${bodyHtml}</div>
      ${navBar(false)}
    `;

    applyGlobalReadingPrefAttrs();
    if (opts && opts.scrollToBookKey) {
      requestAnimationFrame(() => {
        const card = document.getElementById(`shuruh-book-card-${opts.scrollToBookKey}`);
        if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
  }

  /* -------------------- Full-Corpus Deep Search across all 12 Book Bundles -------------------- */

  function renderDeepSearchPanel() {
    const panel = document.getElementById('shuruhDeepSearchPanel');
    if (!panel) return;
    if (!shuruhState.deepSearchActive) {
      panel.classList.add('hidden');
      panel.innerHTML = '';
      return;
    }
    panel.classList.remove('hidden');

    if (shuruhState.deepSearchRunning) {
      panel.innerHTML = `
        <div class="p-5 text-center space-y-2">
          <div class="inline-block w-5 h-5 rounded-full border-2 border-[var(--primary)] border-t-transparent animate-spin"></div>
          <div class="text-xs font-bold text-[var(--primary)]">جارٍ تحميل والبحث في نصوص وحواشي الشروح التسعة (${shuruhState.deepSearchLoadedCount}/${shuruhState.deepSearchTotalChunks})...</div>
        </div>`;
      return;
    }

    const idx = getShuruhIndex();
    const q = shuruhState.deepSearchQueryExecuted;
    const rx = buildHighlightRegex(q);
    const filtered = shuruhState.deepSearchBookFilter === 'all'
      ? shuruhState.deepSearchResults
      : shuruhState.deepSearchResults.filter(r => r.bookKey === shuruhState.deepSearchBookFilter);

    const bookCounts = {};
    shuruhState.deepSearchResults.forEach(r => { bookCounts[r.bookKey] = (bookCounts[r.bookKey] || 0) + 1; });

    const filterPills = [
      `<button type="button" onclick="filterDeepSearchByBook('all')" class="px-2.5 py-1 rounded-lg border text-xs font-bold cursor-pointer ${shuruhState.deepSearchBookFilter === 'all' ? 'active-tab' : 'inactive-tab'}">الكل (${shuruhState.deepSearchResults.length})</button>`,
      ...idx.books.filter(b => bookCounts[b.key]).map(b =>
        `<button type="button" onclick="filterDeepSearchByBook('${esc(b.key)}')" class="px-2.5 py-1 rounded-lg border text-xs font-semibold cursor-pointer ${shuruhState.deepSearchBookFilter === b.key ? 'active-tab' : 'inactive-tab'}">${esc(b.shortTitle || b.title)} (${bookCounts[b.key]})</button>`
      )
    ].join('');

    const rowsHtml = filtered.slice(0, 120).map(r => `
      <button type="button" onclick="openDeepSearchResult('${esc(r.key)}','${esc(r.bookKey)}')" class="w-full text-right p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)] transition space-y-1 cursor-pointer">
        <div class="flex items-center justify-between gap-2 flex-wrap text-xs">
          <span class="font-extrabold text-[var(--foreground)]">${esc(r.issueLabel)} — ${esc(r.bookTitle)}</span>
          <span class="text-[10px] font-bold text-[var(--primary)]">${esc(r.pageCitation || '')}${r.inFootnote ? ' • في الحاشية' : ''}</span>
        </div>
        <div class="text-xs text-[var(--muted-foreground)] prose-ar leading-relaxed">${hiWithRegex(r.snippet, rx)}</div>
      </button>`).join('');

    panel.innerHTML = `
      <div class="p-4 space-y-3">
        <div class="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--card-border)] pb-2.5">
          <div class="text-xs sm:text-sm font-extrabold text-[var(--foreground)]">نتائج البحث العميق في الشروح التسعة وحواشيها عن «<span class="text-[var(--primary)]">${esc(q)}</span>» (${filtered.length} موضع)</div>
          <button type="button" onclick="closeShuruhDeepSearch()" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-bold cursor-pointer">إغلاق النتائج ✕</button>
        </div>
        <div class="flex items-center gap-1.5 flex-wrap">${filterPills}</div>
        <div class="space-y-2 max-h-[60vh] overflow-y-auto">${rowsHtml || '<div class="p-4 text-center text-xs text-[var(--muted-foreground)]">لم يُعثر على مطابقات في نصوص وحواشي الشروح التسعة.</div>'}</div>
      </div>`;
  }

  function runShuruhDeepSearch() {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const inp = document.getElementById('shuruhSearchInput');
    const q = String((inp && inp.value) || shuruhState.query || '').trim();
    if (q.length < 2) {
      notify('يرجى كتابة حرفين على الأقل للبحث العميق في الشروح التسعة');
      return;
    }
    shuruhState.query = q;
    shuruhState.deepSearchActive = true;
    shuruhState.deepSearchRunning = true;
    shuruhState.deepSearchLoadedCount = 0;
    shuruhState.deepSearchTotalChunks = idx.manifest.bundles.length;
    shuruhState.deepSearchQueryExecuted = q;
    shuruhState.deepSearchBookFilter = 'all';
    renderDeepSearchPanel();

    const bundles = idx.manifest.bundles.map(b => b.file);
    Promise.all(bundles.map(bf => loadBookBundle(bf).then(() => {
      shuruhState.deepSearchLoadedCount++;
      renderDeepSearchPanel();
    }).catch(() => { shuruhState.deepSearchLoadedCount++; }))).then(() => {
      const qNorm = normAr(q);
      const store = window.SHURUH_810_DATA || {};
      const results = [];
      for (const it of idx.flatItems) {
        const row = store[it.key];
        if (!row) continue;
        for (const bk of idx.books) {
          const cell = row[bk.key];
          if (!cell || !cell.available || cell.isReference) continue;
          const plain = String(cell.text || '').replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '');
          const nPlain = normAr(plain);
          let snippet = '';
          let inFn = false;
          if (nPlain.includes(qNorm)) {
            const pos = plain.search(buildHighlightRegex(q) || /$^/);
            const s = Math.max(0, pos - 60);
            snippet = (s > 0 ? '...' : '') + plain.slice(s, s + 210) + (s + 210 < plain.length ? '...' : '');
          } else if (Array.isArray(cell.footnotes)) {
            for (const fn of cell.footnotes) {
              if (fn && fn.text && normAr(fn.text).includes(qNorm)) {
                inFn = true;
                snippet = `حاشية (${fn.num}): ${String(fn.text).slice(0, 190)}${String(fn.text).length > 190 ? '...' : ''}`;
                break;
              }
            }
          }
          if (snippet) {
            results.push({
              key: it.key,
              issueLabel: it.kind === 'issue' ? `[${it.issue_number}] ${it.title}` : it.title,
              bookKey: bk.key,
              bookTitle: bk.title,
              pageCitation: cell.pageCitation || '',
              inFootnote: inFn,
              snippet
            });
          }
        }
      }
      shuruhState.deepSearchResults = results;
      shuruhState.deepSearchRunning = false;
      renderDeepSearchPanel();
    });
  }

  /* -------------------- Main Tab Render -------------------- */

  function renderShuruhTab(opts) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;

    syncStickyHeaderOffset();
    renderBookFilterPills(idx);
    syncCoverageButtons();
    renderBooksDirectory();

    const showRoadmap = isShuruhRoadmapVisible();
    const roadmapPanel = document.getElementById('shuruhRoadmapPanel');
    const masterGrid = document.getElementById('shuruhMasterDetailGrid');
    if (roadmapPanel) roadmapPanel.classList.toggle('hidden', !showRoadmap);
    if (masterGrid) masterGrid.classList.toggle('hidden', showRoadmap);

    const resetBtn = document.getElementById('shuruhResetFiltersBtn');
    const hasFilters = shuruhState.bookFilter !== 'all' || shuruhState.coverageFilter !== 'all' || shuruhState.query.trim().length > 0;
    if (resetBtn) resetBtn.classList.toggle('hidden', !hasFilters);

    const deepBtn = document.getElementById('shuruhDeepSearchBtn');
    if (deepBtn) deepBtn.classList.toggle('tint-primary', shuruhState.query.trim().length >= 2);

    if (showRoadmap) {
      renderSectionSubNav(idx);
      renderShuruhRoadmapGrid(idx);
      const countEl = document.getElementById('shuruhFilteredCount');
      if (countEl) countEl.textContent = String(idx.manifest.total_issues);
      if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
      return;
    }

    if (typeof window.updateFloatingMobileIndexBtn === 'function') window.updateFloatingMobileIndexBtn();
    const filtered = getFilteredItems();
    if (filtered.length && !filtered.some(x => x.key === shuruhState.selectedKey)) {
      shuruhState.selectedKey = filtered[0].key;
    }
    renderSectionSubNav(idx);
    renderSidebarList(filtered);
    renderDetailView(idx, opts);
  }

  /* -------------------- Global Search Integration -------------------- */

  function searchForGlobal(rawQuery, qNorm) {
    const idx = getShuruhIndex();
    if (!idx.ready) return [];
    const results = [];
    const store = window.SHURUH_810_DATA || {};
    const parsedNum = parseIssueNumQuery(rawQuery);
    if (parsedNum) {
      const resolved = resolveShuruhKey(String(parsedNum), idx);
      const it = idx.byKey.get(resolved.primaryKey);
      if (it && it.available_books.length) {
        const bk = idx.bookByKey.get(it.available_books[0]);
        const axNote = resolved.isSecondary && resolved.axisIndex ? ` • المحور ${resolved.axisIndex}` : '';
        results.push({
          key: String(parsedNum),
          bookKey: bk ? bk.key : 'kawkab',
          bookTitle: bk ? bk.title : 'الشروح التسعة',
          issueTitle: it.title,
          pageCitation: `${it.available_books.length} شروح متاحة${axNote}`,
          snippet: ''
        });
      }
      return results;
    }
    if (!qNorm || qNorm.length < 2) return [];
    const loadedKeys = Object.keys(store);
    for (let ki = 0; ki < loadedKeys.length && results.length < 5; ki++) {
      const k = loadedKeys[ki];
      const row = store[k];
      const meta = idx.byKey.get(k);
      if (!row || !meta) continue;
      for (let bi = 0; bi < idx.books.length && results.length < 5; bi++) {
        const bk = idx.books[bi];
        const c = row[bk.key];
        if (!c || !c.available || c.isReference || !c.text) continue;
        const inText = normAr(c.text).includes(qNorm);
        let fnHit = null;
        if (!inText && Array.isArray(c.footnotes)) {
          for (const f of c.footnotes) {
            if (f && f.text && normAr(f.text).includes(qNorm)) {
              fnHit = { num: f.num, snippet: String(f.text).slice(0, 120) };
              break;
            }
          }
        }
        if (inText || fnHit) {
          results.push({
            key: k,
            bookKey: bk.key,
            bookTitle: bk.title,
            issueTitle: meta.kind === 'issue' ? `${meta.is_group ? meta.display_range : `[${meta.issue_number}]`} ${meta.title}` : meta.title,
            pageCitation: fnHit ? `في الحاشية (${fnHit.num})` : (c.pageCitation || ''),
            snippet: fnHit ? fnHit.snippet : ''
          });
        }
      }
    }
    return results;
  }

  /* -------------------- Public Window Actions & Exports -------------------- */

  function refreshShuruhDetailOnly(opts) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    shuruhState.showRoadmap = false;
    const roadmapPanel = document.getElementById('shuruhRoadmapPanel');
    const masterGrid = document.getElementById('shuruhMasterDetailGrid');
    if (roadmapPanel) roadmapPanel.classList.add('hidden');
    if (masterGrid) masterGrid.classList.remove('hidden');
    renderDetailView(idx, opts);
  }

  window.setShuruhAxisFilter = function (axisVal) {
    shuruhState.axisFilter = (axisVal === 'all' || axisVal == null) ? 'all' : Number(axisVal);
    refreshShuruhDetailOnly();
  };

  window.openShuruhIssue810 = function (key, autoOpenBookKey, opts) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const rawK = String(key || '1');
    const resolved = resolveShuruhKey(rawK, idx);
    const meta = idx.byKey.get(resolved.primaryKey) || idx.byKey.get('1');
    if (!meta) return;

    if (shuruhState.selectedKey !== meta.key) {
      shuruhState.axisFilter = 'all';
    }
    if (resolved.isSecondary && resolved.axisIndex) {
      shuruhState.axisFilter = resolved.axisIndex;
    } else if (opts && opts.axisIndex) {
      shuruhState.axisFilter = Number(opts.axisIndex);
    }

    shuruhState.selectedKey = meta.key;
    shuruhState.showRoadmap = false;
    shuruhState.deepSearchActive = false;
    if (opts && opts.resetFilters) {
      shuruhState.bookFilter = 'all';
      shuruhState.coverageFilter = 'all';
      shuruhState.query = '';
      const inp = document.getElementById('shuruhSearchInput');
      if (inp) inp.value = '';
    } else if (meta.kind === 'intro' || meta.kind === 'outro') {
      if (shuruhState.bookFilter !== 'all' && shuruhState.bookFilter !== meta.kind) {
        shuruhState.bookFilter = 'all';
      }
      if (shuruhState.coverageFilter === 'pending') {
        shuruhState.coverageFilter = 'all';
      }
    } else if (shuruhState.bookFilter !== 'all' && Number(shuruhState.bookFilter) !== Number(meta.book_index)) {
      shuruhState.bookFilter = Number(meta.book_index);
    }
    if (shuruhState.coverageFilter !== 'all' && meta.status !== shuruhState.coverageFilter) {
      shuruhState.coverageFilter = 'all';
    }
    if (autoOpenBookKey) {
      if (!shuruhState.multiOpen) shuruhState.openBooks = {};
      shuruhState.openBooks[autoOpenBookKey] = true;
    }

    if (window.state && window.state.activeTab !== 'shuruh' && typeof window.switchTab === 'function') {
      window.switchTab('shuruh', { skipHash: true, skipScroll: true });
    }
    renderDeepSearchPanel();
    renderShuruhTab({ scrollToBookKey: autoOpenBookKey || null });
    if (typeof window.updateUrlHash === 'function' && !(opts && opts.skipHash)) {
      window.updateUrlHash(autoOpenBookKey ? `shuruh/${meta.key}/${autoOpenBookKey}` : `shuruh/${meta.key}`);
    }
    if (window.innerWidth < 768 && typeof window.closeMobileIndexDrawer === 'function') {
      window.closeMobileIndexDrawer();
    }
    if (!autoOpenBookKey && !(opts && opts.skipScroll)) {
      const det = document.getElementById('shuruhDetail');
      if (det) det.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  window.openShuruhBook810 = function (bookIndex) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    shuruhState.bookFilter = Number(bookIndex);
    shuruhState.showRoadmap = false;
    const list = getFilteredItems();
    if (list.length) shuruhState.selectedKey = list[0].key;
    renderShuruhTab();
    if (typeof window.updateUrlHash === 'function') window.updateUrlHash(`shuruh/${shuruhState.selectedKey}`);
  };

  window.toggleShuruhBooksDirectory = function (forceState) {
    shuruhState.booksDirectoryOpen = typeof forceState === 'boolean' ? forceState : !shuruhState.booksDirectoryOpen;
    renderBooksDirectory();
  };

  window.showShuruhRoadmapView = function (opts) {
    shuruhState.bookFilter = 'all';
    shuruhState.coverageFilter = 'all';
    shuruhState.query = '';
    shuruhState.showRoadmap = true;
    shuruhState.deepSearchActive = false;
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';
    renderDeepSearchPanel();
    if (!(opts && opts.skipRender)) {
      renderShuruhTab();
      if (typeof window.updateUrlHash === 'function') window.updateUrlHash('shuruh');
    }
  };

  window.toggleShuruhBook = function (bookKey, isAvail) {
    const bk = String(bookKey || '');
    if (!bk) return;
    let avail = isAvail;
    if (typeof avail !== 'boolean') {
      const store = window.SHURUH_810_DATA || {};
      const row = store[String(shuruhState.selectedKey)] || {};
      avail = Boolean(row[bk] && row[bk].available);
    }
    if (avail) {
      const wasOpen = Boolean(shuruhState.openBooks[bk]);
      if (!shuruhState.multiOpen) shuruhState.openBooks = {};
      shuruhState.openBooks[bk] = !wasOpen;
    } else {
      shuruhState.openUnavailableInfo[bk] = !shuruhState.openUnavailableInfo[bk];
    }
    refreshShuruhDetailOnly();
  };

  window.expandAllAvailableShuruh = function (key) {
    const targetKey = String(key || shuruhState.selectedKey || '1');
    const store = window.SHURUH_810_DATA || {};
    const row = store[targetKey] || {};
    shuruhState.multiOpen = true;
    savePrefs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    shuruhState.openBooks = {};
    Object.keys(row).forEach(bk => {
      if (row[bk] && row[bk].available) shuruhState.openBooks[bk] = true;
    });
    refreshShuruhDetailOnly();
  };

  window.collapseAllShuruh = function () {
    shuruhState.openBooks = {};
    shuruhState.openUnavailableInfo = {};
    refreshShuruhDetailOnly();
  };

  window.getShuruhReadingPrefs = function () {
    return {
      multiOpen: shuruhState.multiOpen,
      fontStep: shuruhState.fontStep,
      showInlinePages: shuruhState.showInlinePages,
      wideLineSpacing: shuruhState.wideLineSpacing
    };
  };

  window.toggleShuruhOpenMode = function () {
    shuruhState.multiOpen = !shuruhState.multiOpen;
    savePrefs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    notify(shuruhState.multiOpen ? 'تم تفعيل وضع المقارنة (فتح عدة شروح معاً)' : 'تم تفعيل وضع الشرح الواحد');
  };

  window.adjustShuruhFont = function (delta) {
    shuruhState.fontStep = Math.max(0, Math.min(FONT_SIZES_REM.length - 1, shuruhState.fontStep + Number(delta || 0)));
    savePrefs();
    applyGlobalReadingPrefAttrs();
    refreshShuruhDetailOnly();
  };

  window.syncShuruhFontStepFromGlobal = function (stepIdx) {
    if (typeof stepIdx === 'number' && stepIdx >= 0 && stepIdx < FONT_SIZES_REM.length) {
      shuruhState.fontStep = stepIdx;
      savePrefs();
      applyGlobalReadingPrefAttrs();
    }
  };

  window.toggleShuruhInlinePages = function () {
    shuruhState.showInlinePages = !shuruhState.showInlinePages;
    savePrefs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    refreshShuruhDetailOnly();
  };

  window.toggleShuruhLineSpacing = function () {
    shuruhState.wideLineSpacing = !shuruhState.wideLineSpacing;
    savePrefs();
    if (typeof window.syncUnifiedSettingsUI === 'function') window.syncUnifiedSettingsUI();
    refreshShuruhDetailOnly();
  };

  window.retryLoadCurrentShuruhChunk = function () {
    shuruhState.chunkError = null;
    refreshShuruhDetailOnly();
  };

  window.resetShuruhFilters = function () {
    window.showShuruhRoadmapView();
  };

  window.copyShuruhIssueLink810 = function (key) {
    const idx = getShuruhIndex();
    const resolved = resolveShuruhKey(key || shuruhState.selectedKey || '1', idx);
    const meta = (idx.ready && idx.byKey.get(resolved.primaryKey)) || null;
    const k = meta ? meta.key : String(key || shuruhState.selectedKey || '1');
    const label = meta ? `الشروح التسعة: ${meta.title}` : `الشروح التسعة — ${k}`;
    if (typeof window.copyDeepLink === 'function') {
      window.copyDeepLink(`shuruh/${k}`, label);
    }
  };

  window.copyShuruhBookLink810 = function (key, bookKey) {
    const idx = getShuruhIndex();
    const k = String(key || shuruhState.selectedKey || '1');
    const bk = idx.ready ? idx.bookByKey.get(bookKey) : null;
    const label = bk ? `${bk.title} — ${k}` : `${bookKey} — ${k}`;
    if (typeof window.copyDeepLink === 'function') {
      window.copyDeepLink(`shuruh/${k}/${bookKey}`, label);
    }
  };

  window.copyShuruhMatnOnly = function (key) {
    const idx = getShuruhIndex();
    const resolved = resolveShuruhKey(key || shuruhState.selectedKey || '1', idx);
    const meta = (idx.ready && idx.byKey.get(resolved.primaryKey)) || null;
    const mStore = window.MUTAIRI_810_DATA || {};
    const curAxisFilter = (meta && meta.is_group) ? shuruhState.axisFilter : 'all';
    const txt = meta
      ? getMatnPlainTextForMeta(meta, mStore, curAxisFilter)
      : extractMatnFromRec(mStore[String(key || shuruhState.selectedKey || '1')]);
    if (txt && typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(txt, 'تم نسخ نص المتن بنجاح');
    }
  };

  window.copyShuruhIssueText810 = function (key) {
    const idx = getShuruhIndex();
    if (!idx.ready) return;
    const resolved = resolveShuruhKey(key || shuruhState.selectedKey || '1', idx);
    const meta = idx.byKey.get(resolved.primaryKey) || idx.byKey.get(String(key || '1'));
    if (!meta) return;
    const mStore = window.MUTAIRI_810_DATA || {};
    const store = window.SHURUH_810_DATA || {};
    const curAxisFilter = meta.is_group ? shuruhState.axisFilter : 'all';
    const matnTxt = getMatnPlainTextForMeta(meta, mStore, curAxisFilter);
    const row = store[meta.key] || {};
    const parts = [`# ${meta.title}`];
    if (matnTxt) {
      parts.push(`## متن «مختصر التحرير» (لابن النجار الفتوحي)\n${matnTxt}`);
    }
    const openedBooks = idx.books.filter(b => shuruhState.openBooks[b.key] && row[b.key] && row[b.key].available);
    openedBooks.forEach(b => {
      let c = row[b.key];
      if (c && c.isReference && c.primaryIssueKey && store[c.primaryIssueKey]) {
        c = store[c.primaryIssueKey][b.key];
      }
      if (c && c.text) {
        const clean = String(c.text).replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '').trim();
        parts.push(`## ${b.title} — ${b.author}${c.pageCitation ? ` (${c.pageCitation})` : ''}\n${clean}`);
      }
    });
    const payload = parts.filter(Boolean).join('\n\n---\n\n');
    if (payload && typeof window.copyTextReliable === 'function') {
      const msg = openedBooks.length
        ? `تم نسخ نص المسألة مع الشروح المفتوحة (${openedBooks.length}) بنجاح`
        : 'تم نسخ عنوان المسألة ونص المتن بنجاح';
      window.copyTextReliable(payload, msg);
    }
  };

  window.copyShuruhBookText810 = function (key, bookKey) {
    const store = window.SHURUH_810_DATA || {};
    let c = store[String(key)] && store[String(key)][bookKey];
    if (c && c.isReference && c.primaryIssueKey && store[c.primaryIssueKey]) {
      c = store[c.primaryIssueKey][bookKey];
    }
    if (c && c.text && typeof window.copyTextReliable === 'function') {
      const clean = String(c.text).replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '');
      window.copyTextReliable(clean, 'تم نسخ نص الشرح بنجاح');
    }
  };

  window.openSuggestionForShuruh = function (key, bookKey) {
    const idx = getShuruhIndex();
    const resolved = resolveShuruhKey(key || shuruhState.selectedKey || '1', idx);
    const k = resolved.primaryKey || String(key || shuruhState.selectedKey || '1');
    const meta = (idx.ready && idx.byKey.get(k)) || null;
    const book = (idx.ready && bookKey) ? idx.bookByKey.get(bookKey) : null;
    const store = window.SHURUH_810_DATA || {};
    const cell = (bookKey && store[k]) ? store[k][bookKey] : null;
    const targets = typeof window.getMutairi810SuggestionTargets === 'function'
      ? window.getMutairi810SuggestionTargets()
      : [];
    const found = targets.find(t => t.key === k) || null;
    const targetVal = found ? found.value : (meta ? meta.title : k);
    const banner = book
      ? `الشروح التسعة — [${book.title} — ${book.author}] على: ${meta ? meta.title : k}${cell && cell.pageCitation ? ` (${cell.pageCitation})` : ''}`
      : `الشروح التسعة — ${found ? found.label : (meta ? meta.title : k)}`;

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

  window.openShuruhFromHash = function (keyRaw, bookKey) {
    const clean = toAscii(String(keyRaw || '')).trim().toLowerCase();
    if (clean === 'intro' || clean === 'outro' || /^\d{1,3}$/.test(clean)) {
      const k = (clean === 'intro' || clean === 'outro') ? clean : String(Math.max(1, Math.min(810, parseInt(clean, 10))));
      window.openShuruhIssue810(k, bookKey || null, { skipHash: true, resetFilters: true });
    } else {
      window.showShuruhRoadmapView();
    }
  };

  window.selectShuruhSubIssue = function (keyOrParent, maybeSub, autoBook) {
    const k = String(keyOrParent || '1');
    window.openShuruhIssue810(k, autoBook || null);
  };

  window.setShuruhQueryFromGlobal = function (val) {
    shuruhState.query = String(val ?? '');
    const inp = document.getElementById('shuruhSearchInput');
    if (inp && inp.value !== shuruhState.query) inp.value = shuruhState.query;
    if (shuruhState.query.trim()) shuruhState.showRoadmap = false;
    renderShuruhTab();
  };

  window.runShuruhDeepSearch = runShuruhDeepSearch;

  window.filterDeepSearchByBook = function (bookKey) {
    shuruhState.deepSearchBookFilter = bookKey || 'all';
    renderDeepSearchPanel();
  };

  window.closeShuruhDeepSearch = function () {
    shuruhState.deepSearchActive = false;
    renderDeepSearchPanel();
    renderShuruhTab();
  };

  window.openDeepSearchResult = function (key, bookKey) {
    window.openShuruhIssue810(String(key), bookKey, { resetFilters: false });
  };

  window.SHURUH_810_UI = {
    renderTab: renderShuruhTab,
    openKey: window.openShuruhIssue810,
    openBook: window.openShuruhBook810,
    showRoadmap: window.showShuruhRoadmapView,
    searchForGlobal,
    isRoadmapVisible: isShuruhRoadmapVisible,
    getSelectedKey: () => shuruhState.selectedKey
  };

  window.renderShuruhTab = renderShuruhTab;

  /* -------------------- Initialization -------------------- */

  window.initShuruhTab = function () {
    loadPrefs();
    applyGlobalReadingPrefAttrs();
    ensureShuruhDetailDelegation();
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

    document.querySelectorAll('#shuruhCoverageFilters button[data-shuruh-cov]').forEach(btn => {
      btn.addEventListener('click', () => {
        const val = btn.getAttribute('data-shuruh-cov') || 'all';
        shuruhState.coverageFilter = val;
        shuruhState.showRoadmap = (val === 'all' && shuruhState.bookFilter === 'all' && !shuruhState.query.trim());
        renderShuruhTab();
      });
    });

    const searchEl = document.getElementById('shuruhSearchInput');
    if (searchEl) {
      searchEl.addEventListener('input', e => {
        shuruhState.query = e.target.value || '';
        if (shuruhState.query.trim()) shuruhState.showRoadmap = false;
        renderShuruhTab();
      });
      searchEl.addEventListener('keydown', e => {
        if (e.key === 'Enter') {
          const num = parseIssueNumQuery(shuruhState.query);
          if (num) {
            e.preventDefault();
            window.openShuruhIssue810(String(num));
          } else if (shuruhState.query.trim().length >= 2) {
            e.preventDefault();
            runShuruhDeepSearch();
          }
        }
      });
    }
  };
})();
