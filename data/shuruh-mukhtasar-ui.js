/* ==========================================================================
 * الحقل الثامن: شروح مختصر التحرير المعتمدة (8 شروح × 150 مسألة × 576 جزئية)
 * تحميل ديناميكي رشيق للحزم (data/shuruh/chunk_01..15.js) متوافق مع https:// و file://
 * ========================================================================== */
(function () {
  'use strict';

  const PREFS_STORAGE_KEY = 'hanbali_shuruh_mukhtasar_prefs_v1';
  const FONT_SIZES_REM = [0.92, 1.0, 1.12, 1.24];

  const shuruhState = {
    category: 'all',
    selectedIssueId: 1,
    selectedSubIssueId: '1.1',
    query: '',
    multiOpen: true,        // true = فتح عدة شروح معاً للمقارنة | false = فتح شرح واحد فقط
    openBooks: {},          // { kawkab: true, dhukhr: true, ... }
    openUnavailableInfo: {},// { saadi: true } عند النقر على شرح غير متاح لمعرفة نطاق شرح المؤلف
    fontStep: 1,            // index in FONT_SIZES_REM (default 1.0rem)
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
      .replace(/[\u064B-\u065F\u0670]/g, '')
      .replace(/[أإآ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .toLowerCase();
  }

  function notify(msg) {
    if (typeof window.showToast === 'function') window.showToast(msg);
  }

  function buildHighlightRegex(query) {
    if (!query || query.trim().length < 2) return null;
    const cleanQ = query.trim().replace(/[\u064B-\u065F\u0670]/g, '');
    if (!cleanQ) return null;
    const diac = '[\\u064B-\\u065F\\u0670]*';
    const pattern = Array.from(cleanQ).map(ch => {
      if ('أإآا'.includes(ch)) return `[أإآا]${diac}`;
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
      if (!raw) return;
      const p = JSON.parse(raw);
      if (p && typeof p === 'object') {
        if (typeof p.multiOpen === 'boolean') shuruhState.multiOpen = p.multiOpen;
        if (typeof p.fontStep === 'number' && p.fontStep >= 0 && p.fontStep < FONT_SIZES_REM.length) {
          shuruhState.fontStep = p.fontStep;
        }
      }
    } catch (e) {
      // Ignore storage errors
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify({
        multiOpen: shuruhState.multiOpen,
        fontStep: shuruhState.fontStep
      }));
    } catch (e) {
      // Ignore storage errors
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
    if (!issues.length || !manifest) return { ready: false };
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
    const bookByKey = new Map();
    books.forEach(b => bookByKey.set(b.key, b));

    __indexCache = {
      ready: true,
      manifest,
      books,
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

    __chunkPromises[chunkFile] = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = `./data/shuruh/${chunkFile}`;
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

  const STANDALONE_PAGE_RE = /^\[(?:ج\s*[0-9٠-٩]+\s*\/\s*|الدرس\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?\]$/;

  const HONORIFIC_PAREN_RE = /^\((?:صلى الله عليه[^)]*|رضي الله عن[^)]*|رحمه الله[^)]*|رحمهم الله[^)]*|عز وجل|جل وعلا|سبحانه وتعالى|تعالى|عليه السلام|عليهم السلام|[0-9٠-٩\s،\-–]+)\)$/;

  function classifyToken(token, bookKey) {
    // 1. Inline page marker: [ج1 / ص 22] or [ص 44] or [الدرس 1 / ص 10]
    if (/^\[(?:ج\s*[0-9٠-٩]+\s*\/\s*|الدرس\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?\]$/.test(token)) {
      return 'page';
    }
    // 2. Quranic verse brackets: ﴿...﴾ or {...} containing Arabic letters
    if (token.startsWith('﴿') && token.endsWith('﴾')) {
      return 'ayah';
    }
    if (token.startsWith('{') && token.endsWith('}') && /[\u0621-\u064A]/.test(token)) {
      return 'ayah';
    }
    // 3. Guillemets «...» (primary Matn delimiter in Hamad, Uthaymeen, Dhukhr, Saadi, Ruhayli)
    if (token.startsWith('«') && token.endsWith('»') && /[\u0621-\u064A]/.test(token)) {
      return 'matn';
    }
    // 4. Double quotes "..." (primary Matn delimiter in Kawkab, also used in Sulami/Ruhayli/Hazimi)
    if (token.startsWith('"') && token.endsWith('"') && /[\u0621-\u064A]/.test(token)) {
      return 'matn';
    }
    // 5. Parentheses (...) (primary Matn delimiter in Dhukhr, Saadi, Hazimi, Sulami, Ruhayli)
    if (token.startsWith('(') && token.endsWith(')')) {
      if (HONORIFIC_PAREN_RE.test(token.trim())) return 'plain';
      if (bookKey !== 'kawkab' && /[\u0621-\u064A]{2,}/.test(token)) {
        return 'matn';
      }
    }
    return 'plain';
  }

  // Combined non-overlapping inline tokenizer preserving every single character
  const INLINE_TOKEN_SPLIT_RE = /(\[(?:ج\s*[0-9٠-٩]+\s*\/\s*|الدرس\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?\]|﴿[^﴾\n]{1,600}﴾|\{[^\{\}\n]{2,600}\}|«[^»\n]{1,260}»|"[^"\n]{1,260}"|\([^()\n]{2,260}\))/g;

  const _D = '[\\u064B-\\u065F\\u0670]*';
  const _QALA = '(?:ث' + _D + 'م' + _D + '\\s+)?(?:و' + _D + ')?(?:ق' + _D + 'ا' + _D + 'ل' + _D + '|ق' + _D + 'و' + _D + 'ل' + _D + 'ه' + _D + ')';
  const _WHO = 'ا' + _D + 'ل' + _D + '(?:م' + _D + 'ص' + _D + 'ن' + _D + 'ف' + _D + '|م' + _D + 'ؤ' + _D + 'ل' + _D + 'ف' + _D + '|ش' + _D + 'ا' + _D + 'ر' + _D + 'ح' + _D + '|ن' + _D + 'ا' + _D + 'ظ' + _D + 'م' + _D + '|ش' + _D + 'ي' + _D + 'خ' + _D + ')';
  const _RAH = 'ر' + _D + 'ح' + _D + 'م' + _D + 'ه' + _D + '\\s+ا' + _D + 'ل' + _D + 'ل' + _D + 'ه' + _D + '(?:\\s+ت' + _D + 'ع' + _D + 'ا' + _D + 'ل' + _D + 'ى' + _D + ')?';
  const LEAD_LABEL_RE = new RegExp(
    '^(' +
      '\\((?:المتن|الشرح)\\)\\s*:?' +
      '|الش' + _D + 'ر' + _D + 'ح' + _D + '\\s*:' +
      '|' + _QALA + '\\s+' + _WHO + '(?:\\s+' + _RAH + ')?\\s*:?' +
      '|' + _QALA + '\\s+' + _RAH + '\\s*:?' +
      '|' + _QALA + '\\s*:' +
    ')'
  );

  function formatParagraphInline(line, bookKey, rx) {
    let rest = line;
    let prefixHtml = '';

    const leadMatch = LEAD_LABEL_RE.exec(rest);
    if (leadMatch) {
      const leadTxt = leadMatch[1];
      prefixHtml = `<span class="shuruh-lead-label">${hiWithRegex(leadTxt, rx)}</span>`;
      rest = rest.slice(leadTxt.length);
    }

    const segments = rest.split(INLINE_TOKEN_SPLIT_RE);
    const bodyHtml = segments.map(seg => {
      if (!seg) return '';
      const kind = classifyToken(seg, bookKey);
      if (kind === 'page') {
        const cleanLabel = seg.slice(1, -1).trim();
        return `<span class="shuruh-page-badge" title="انتقال صفحة في المطبوع">${hiWithRegex(cleanLabel, rx)}</span>`;
      }
      if (kind === 'ayah') {
        return `<span class="shuruh-ayah-inline">${hiWithRegex(seg, rx)}</span>`;
      }
      if (kind === 'matn') {
        return `<span class="shuruh-matn-inline">${hiWithRegex(seg, rx)}</span>`;
      }
      return hiWithRegex(seg, rx);
    }).join('');

    return prefixHtml + bodyHtml;
  }

  function formatCommentaryBodyHtml(rawText, bookKey, rx) {
    const text = String(rawText ?? '');
    if (!text.trim()) {
      return '<p class="text-xs text-[var(--muted-foreground)] m-0">لا يوجد نص متاح.</p>';
    }

    const lines = text.split('\n');
    const htmlBlocks = [];

    for (let i = 0; i < lines.length; i++) {
      const rawLine = lines[i];
      const trimmed = rawLine.trim();
      if (!trimmed) continue;

      if (STANDALONE_PAGE_RE.test(trimmed)) {
        const label = trimmed.slice(1, -1).trim();
        htmlBlocks.push(
          `<div class="shuruh-page-divider" role="separator" aria-label="${esc(label)}">` +
            `<span class="shuruh-page-badge">${hiWithRegex(label, rx)}</span>` +
          `</div>`
        );
        continue;
      }

      // Section bracket headers like [خطبة الكتاب] or [(فَصْلٌ)]
      if (/^\[[^\[\]]{2,70}\]$/.test(trimmed) && !trimmed.includes(':')) {
        htmlBlocks.push(
          `<div class="font-bold text-[var(--primary)] pt-1">${hiWithRegex(trimmed, rx)}</div>`
        );
        continue;
      }

      htmlBlocks.push(`<p class="m-0 shuruh-para">${formatParagraphInline(trimmed, bookKey, rx)}</p>`);
    }

    return htmlBlocks.join('');
  }

  /* -------------------- Top 8-Books Directory Shelf -------------------- */

  function renderBooksDirectory() {
    const panel = document.getElementById('shuruhBooksDirectoryPanel');
    const grid = document.getElementById('shuruhBooksDirectoryGrid');
    const btn = document.getElementById('shuruhBooksDirToggleBtn');
    if (!panel || !grid) return;

    panel.classList.toggle('hidden', !shuruhState.booksDirectoryOpen);
    if (btn) {
      btn.setAttribute('aria-expanded', shuruhState.booksDirectoryOpen ? 'true' : 'false');
      btn.textContent = shuruhState.booksDirectoryOpen
        ? 'إخفاء بطاقات التعريف بالشروح الثمانية ✕'
        : 'بطاقات التعريف بالشروح الثمانية ومصوراتها (8)';
    }

    if (!shuruhState.booksDirectoryOpen) return;
    const idx = getShuruhIndex();
    if (!idx.ready) return;

    grid.innerHTML = idx.books.map(b => {
      const covCls = b.isPartial
        ? 'tint-warning text-[var(--warning)]'
        : 'tint-success text-[var(--success)]';
      const covTxt = b.isPartial
        ? `شرح قطعة (${b.availableSubIssues} من 576 جزئية)`
        : 'شرح كامل (576 من 576 جزئية)';

      return `
        <div class="p-3.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col justify-between gap-2.5">
          <div class="space-y-1.5">
            <div class="flex items-center justify-between gap-2 flex-wrap">
              <span class="inline-flex items-center justify-center w-6 h-6 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold">${b.order}</span>
              <span class="px-2 py-0.5 rounded-full border text-[11px] font-bold ${covCls}">${esc(covTxt)}</span>
            </div>
            <div class="text-xs sm:text-sm font-bold text-[var(--foreground)] leading-snug">${esc(b.title)}</div>
            <div class="text-xs font-semibold text-[var(--primary)] leading-snug">${esc(b.author)}</div>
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
    }).join('');
  }

  /* -------------------- Sidebar & Main Detail Rendering -------------------- */

  function renderCategoryButtons() {
    document.querySelectorAll('.shuruh-cat-btn').forEach(btn => {
      const active = btn.dataset.shuruhCat === shuruhState.category;
      btn.classList.toggle('active-tab', active);
      btn.classList.toggle('inactive-tab', !active);
    });
  }

  function renderShuruhTab(opts) {
    const options = opts || {};
    const idx = getShuruhIndex();
    if (!idx.ready) return;

    renderCategoryButtons();
    renderBooksDirectory();

    const resetBtn = document.getElementById('shuruhResetFiltersBtn');
    const hasFilters = shuruhState.category !== 'all' || shuruhState.query.trim().length > 0;
    if (resetBtn) resetBtn.classList.toggle('hidden', !hasFilters);

    const deepBtn = document.getElementById('shuruhDeepSearchBtn');
    if (deepBtn) {
      deepBtn.classList.toggle('tint-primary', shuruhState.query.trim().length >= 2);
    }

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
            إذا كنت تبحث عن عبارة دقيقة أو علمٍ أو فرعٍ فقهيٍّ داخل بطون الشروح الثمانية كلها (١٤.٥ مليون حرف)، اضغط الزر أدناه لفحص جميع حزم الشروح:
          </p>
          <div class="flex items-center justify-center gap-2.5 flex-wrap pt-1">
            ${shuruhState.query.trim().length >= 2 ? `
              <button type="button" onclick="runShuruhDeepSearch()" class="px-4 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-90 transition">
                البحث الشامل في نصوص الشروح الثمانية عن «${esc(shuruhState.query.trim())}»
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

    let activeSubIdx = activeSubs.findIndex(s => String(s.id) === String(shuruhState.selectedSubIssueId));
    if (activeSubIdx < 0) {
      activeSubIdx = 0;
      shuruhState.selectedSubIssueId = String(activeSubs[0].id);
    }
    const activeSub = activeSubs[activeSubIdx];
    const sid = String(activeSub.id);
    const { prevTarget, nextTarget } = computePrevNextSubIssue(selectedIssue, activeSubIdx, activeSubs, filteredIssues);

    // Sub-issue pills bar
    const subPillsHtml = activeSubs.map(s => {
      const sIdStr = String(s.id);
      const isCur = sIdStr === sid;
      return `
        <button
          type="button"
          onclick="selectShuruhSubIssue(${selectedIssue.id}, '${esc(sIdStr)}')"
          class="text-right px-3 py-2 rounded-lg border text-xs transition flex items-center gap-2 ${
            isCur
              ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] font-bold shadow-sm'
              : 'bg-[var(--content)] border-[var(--border)] hover:border-[var(--primary)] text-[var(--foreground)]'
          }"
        >
          <span class="px-1.5 py-0.5 rounded text-[11px] font-bold ${isCur ? 'bg-white/20' : 'bg-[var(--secondary)] text-[var(--secondary-foreground)]'}">${esc(sIdStr)}</span>
          <span class="leading-snug">${hiWithRegex(s.shortTitle || s.title, rx)}</span>
        </button>
      `;
    }).join('');

    const store = window.SHURUH_MUKHTASAR_DATA || {};
    const subShuruhData = store[sid] || null;
    const availCount = (idx.manifest.availCounts && idx.manifest.availCounts[sid]) ||
      (subShuruhData ? idx.books.filter(b => subShuruhData[b.key] && subShuruhData[b.key].available).length : 0);

    const fontRem = FONT_SIZES_REM[shuruhState.fontStep] || 1.0;

    // Build 8 commentaries cards HTML
    let commentariesHtml = '';
    if (shuruhState.loadingChunkFile && !subShuruhData) {
      commentariesHtml = `
        <div class="p-8 rounded-xl bg-[var(--content)] border border-[var(--card-border)] text-center space-y-2.5">
          <div class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full tint-primary border text-xs font-bold text-[var(--primary)]">
            <span>جارٍ تحميل حزمة الشروح الثمانية لهذه المسألة (${esc(shuruhState.loadingChunkFile)})...</span>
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
      commentariesHtml = idx.books.map(book => {
        const cell = subShuruhData[book.key] || { available: false, pageCitation: '', text: '' };
        const isAvail = Boolean(cell.available);
        const isOpen = isAvail
          ? Boolean(shuruhState.openBooks[book.key])
          : Boolean(shuruhState.openUnavailableInfo[book.key]);

        const matchCount = (isAvail && rx) ? countMatchesWithRegex(cell.text, rx) : 0;

        const pdfRangeLabel = (cell.pdfPageStart && cell.pdfPageEnd)
          ? (cell.pdfPageStart === cell.pdfPageEnd ? `PDF ص ${cell.pdfPageStart}` : `PDF ص ${cell.pdfPageStart}–${cell.pdfPageEnd}`)
          : (cell.pdfPageStart ? `PDF ص ${cell.pdfPageStart}` : '');

        // SharedWith partner sub-issues notice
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

        // Body when expanded
        let expandedPanelHtml = '';
        if (isOpen && isAvail) {
          expandedPanelHtml = `
            <div class="px-3.5 sm:px-5 pb-4 sm:pb-5 pt-3 border-t border-[var(--card-border)] space-y-3.5 bg-[var(--card)] rounded-b-xl">
              <!-- Documentation & Actions Toolbar -->
              <div class="p-2.5 sm:p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5 text-xs">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="px-2.5 py-1 rounded-md tint-primary border font-bold text-[var(--primary)]">
                    العزو: ${esc(cell.pageCitation || 'موثّق')}
                  </span>
                  ${pdfRangeLabel ? `
                    <span class="px-2.5 py-1 rounded-md bg-[var(--card)] border border-[var(--card-border)] font-semibold text-[var(--muted-foreground)]">
                      ${esc(pdfRangeLabel)}
                    </span>
                  ` : ''}
                  ${book.edition ? `
                    <span class="text-[11px] text-[var(--muted-foreground)]">${esc(book.edition)}</span>
                  ` : ''}
                </div>

                <div class="flex flex-wrap items-center gap-1.5 shrink-0">
                  ${book.driveUrl ? `
                    <a
                      href="${esc(book.driveUrl)}"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="px-2.5 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] font-bold hover:opacity-90 transition"
                      title="فتح النسخة المصورة PDF في قوقل درايف (${esc(pdfRangeLabel)})"
                    >فتح المصورة في قوقل درايف${pdfRangeLabel ? ` (${esc(pdfRangeLabel)})` : ''} ↗</a>
                  ` : ''}
                  <button
                    type="button"
                    onclick="copySingleSharhWithCitation('${esc(sid)}', '${esc(book.key)}')"
                    class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] font-bold text-[var(--foreground)] hover:border-[var(--primary)] transition"
                  >نسخ الشرح مع العزو</button>
                  <button
                    type="button"
                    onclick="openSuggestionForShuruh('${esc(sid)}', '${esc(book.key)}')"
                    class="px-2.5 py-1.5 rounded-lg tint-warning border text-[var(--warning)] font-semibold hover:opacity-90 transition"
                  >ملاحظة</button>
                </div>
              </div>

              ${sharedHtml}

              <!-- Full Unabridged Formatted Commentary Text -->
              <div
                class="prose-ar text-[var(--foreground)] space-y-3 pt-1"
                style="font-size: ${fontRem}rem; line-height: 2.05;"
              >
                ${formatCommentaryBodyHtml(cell.text, book.key, rx)}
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
              ${book.driveUrl ? `
                <div class="pt-1">
                  <a
                    href="${esc(book.driveUrl)}"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="inline-flex items-center gap-1 text-[var(--link)] font-bold hover:underline"
                  >الاطلاع على مصورة الكتاب في قوقل درايف ↗</a>
                </div>
              ` : ''}
            </div>
          `;
        }

        // Card header styling
        const cardBorderCls = isOpen && isAvail
          ? 'shuruh-card-open bg-[var(--card)]'
          : (isAvail
            ? 'bg-[var(--card)] border-[var(--border)] hover:border-[var(--primary)]'
            : 'bg-[var(--content)]/65 border-[var(--card-border)] opacity-80 hover:opacity-100');

        const orderBadgeCls = isAvail
          ? (isOpen
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
            : 'tint-primary border text-[var(--primary)]')
          : 'bg-[var(--secondary)] text-[var(--muted-foreground)]';

        return `
          <div id="shuruh-book-card-${esc(book.key)}" class="rounded-xl border transition ${cardBorderCls}">
            <button
              type="button"
              onclick="toggleShuruhBook('${esc(book.key)}', ${isAvail})"
              aria-expanded="${isOpen ? 'true' : 'false'}"
              class="w-full text-right p-3.5 sm:p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 cursor-pointer"
            >
              <!-- Right Side: Number 1..8 + Exact Title + Exact Commentator -->
              <div class="flex items-start gap-3 min-w-0">
                <span class="inline-flex items-center justify-center w-7 h-7 sm:w-8 sm:h-8 rounded-lg text-xs sm:text-sm font-extrabold shrink-0 mt-0.5 ${orderBadgeCls}">
                  ${book.order}
                </span>
                <div class="min-w-0 space-y-0.5">
                  <div class="text-xs sm:text-base font-bold text-[var(--foreground)] leading-snug">
                    ${esc(book.title)}
                  </div>
                  <div class="text-xs sm:text-[0.84rem] font-semibold ${isAvail ? 'text-[var(--primary)]' : 'text-[var(--muted-foreground)]'} leading-snug">
                    ${esc(book.author)}
                  </div>
                </div>
              </div>

              <!-- Left Side: Page Citation Badge + Search Match Badge + Chevron -->
              <div class="flex items-center gap-2 flex-wrap sm:justify-end shrink-0 mr-10 sm:mr-0">
                ${matchCount > 0 ? `
                  <span class="px-2.5 py-1 rounded-full tint-warning border text-[var(--warning)] text-[11px] font-bold">
                    ${matchCount} ${matchCount === 1 ? 'مطابقة' : (matchCount === 2 ? 'مطابقتان' : 'مطابقات')}
                  </span>
                ` : ''}

                ${isAvail ? `
                  <span class="px-2.5 py-1 rounded-lg tint-success border text-[var(--success)] text-xs font-bold" title="رقم الصفحة في المطبوع">
                    ${esc(cell.pageCitation || 'متاح')}
                  </span>
                ` : `
                  <span class="px-2.5 py-1 rounded-lg bg-[var(--secondary)] text-[var(--muted-foreground)] text-[11px] font-semibold">
                    غير مشروح في هذه القطعة
                  </span>
                `}

                <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold ${
                  isOpen
                    ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
                    : 'bg-[var(--content)] border border-[var(--card-border)] text-[var(--foreground)]'
                }">
                  <span>${isOpen ? 'إغلاق' : (isAvail ? 'عرض الشرح' : 'بيان النطاق')}</span>
                  <span>${isOpen ? '▾' : '◂'}</span>
                </span>
              </div>
            </button>

            ${expandedPanelHtml}
          </div>
        `;
      }).join('');
    }

    const openAvailCount = subShuruhData
      ? idx.books.filter(b => subShuruhData[b.key] && subShuruhData[b.key].available && shuruhState.openBooks[b.key]).length
      : 0;

    detailEl.innerHTML = `
      <!-- 1. Parent Issue Header -->
      <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 border-b border-[var(--card-border)] pb-4">
        <div class="space-y-1.5 min-w-0">
          <div class="flex items-center gap-2 flex-wrap text-xs">
            <span class="px-2.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] font-semibold">${esc(selectedIssue.categoryLabel)}</span>
            <span class="text-[var(--muted-foreground)]">مسألة ${selectedIssue.id} من ${idx.issues.length}</span>
            <span class="px-2.5 py-0.5 rounded-full tint-success border text-[var(--success)] font-bold">مقسّمة إلى ${activeSubs.length} مسائل جزئية</span>
          </div>
          <h2 class="text-base sm:text-xl font-bold leading-snug m-0">${hiWithRegex(selectedIssue.title, rx)}</h2>
        </div>

        <div class="flex items-center gap-2 flex-wrap shrink-0">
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

      <!-- 2. Direct Sub-Issues Navigation Strip -->
      <div class="p-3.5 rounded-xl bg-[var(--content)]/60 border border-[var(--card-border)] space-y-2.5">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs font-bold text-[var(--foreground)]">المسائل الجزئية لمتن «مختصر التحرير» في هذه المسألة (${activeSubIdx + 1} من ${activeSubs.length}):</span>
          <span class="text-[11px] text-[var(--muted-foreground)]">اختر الجزئية لاستعراض متنها وشروحها الثمانية</span>
        </div>
        <div class="flex flex-wrap gap-2">
          ${subPillsHtml}
        </div>
      </div>

      <!-- 3. FIRST (ALWAYS AT TOP): Prominent Sub-Issue Matn Card -->
      <div class="p-4 sm:p-5 rounded-xl tint-primary border space-y-3 shadow-sm">
        <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-2.5 pb-2.5 border-b border-[var(--card-border)]">
          <div class="space-y-1 min-w-0">
            <div class="flex items-center gap-2 flex-wrap text-xs">
              <span class="px-2.5 py-0.5 rounded-full bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">
                المسألة الجزئية ${esc(sid)}
              </span>
              <span class="font-bold text-[var(--primary)]">نص المسألة الجزئية من متن «مختصر التحرير»</span>
              <span class="text-[var(--muted-foreground)]">(مشكولاً ومطابقاً حرفياً)</span>
            </div>
            <h3 class="text-sm sm:text-lg font-bold text-[var(--foreground)] leading-snug m-0">
              ${hiWithRegex(activeSub.title, rx)}
            </h3>
          </div>

          <div class="flex items-center gap-2 flex-wrap shrink-0">
            <button
              type="button"
              onclick="openUnifiedSharhFromShuruh(${selectedIssue.id}, '${esc(sid)}')"
              class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition shadow-sm"
            >
              الانتقال للشرح الموحّد لهذه الجزئية ←
            </button>
            <button
              type="button"
              onclick="copyShuruhMatnOnly(${selectedIssue.id}, '${esc(sid)}')"
              class="px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-semibold text-[var(--foreground)] hover:border-[var(--primary)] transition"
            >
              نسخ متن الجزئية
            </button>
          </div>
        </div>

        <blockquote class="matn-text text-base sm:text-xl font-bold text-[var(--foreground)] m-0 leading-[2.15]">
          ${hiWithRegex(activeSub.matn, rx)}
        </blockquote>
      </div>

      <!-- 4. SECOND (DIRECTLY BELOW MATN): The 8 Commentaries Controls & Accordion Fields -->
      <div class="space-y-3">
        <!-- Controls Bar above the 8 Commentaries -->
        <div class="p-3 sm:p-3.5 rounded-xl bg-[var(--content)] border border-[var(--card-border)] flex flex-col xl:flex-row xl:items-center xl:justify-between gap-2.5">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-xs sm:text-sm font-bold text-[var(--foreground)]">
              شروح مختصر التحرير على الجزئية (${esc(sid)}):
            </span>
            <span class="px-2.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-xs font-bold">
              ${availCount} من 8 شروح متاحة
            </span>
            ${openAvailCount > 0 ? `
              <span class="text-xs text-[var(--muted-foreground)]">(${openAvailCount} مفتوح حالياً)</span>
            ` : `
              <span class="text-xs text-[var(--muted-foreground)]">(انقر على أي شرح لفتح نصّه الكامل)</span>
            `}
          </div>

          <div class="flex items-center gap-1.5 sm:gap-2 flex-wrap text-xs">
            <button
              type="button"
              onclick="expandAllAvailableShuruh('${esc(sid)}')"
              class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-bold hover:opacity-90 transition"
            >فتح جميع الشروح المتاحة (${availCount})</button>

            <button
              type="button"
              onclick="collapseAllShuruh()"
              class="px-3 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] font-semibold hover:border-[var(--primary)] transition"
            >طيّ الكل</button>

            <button
              type="button"
              onclick="toggleShuruhOpenMode()"
              class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] font-semibold hover:border-[var(--primary)] transition"
              title="التبديل بين فتح عدة شروح معاً للمقارنة أو الاقتصار على فتح شرح واحد عند النقر"
            >
              وضع الفتح: <strong class="text-[var(--primary)]">${shuruhState.multiOpen ? 'متعدد (مقارنة)' : 'شرح واحد'}</strong>
            </button>

            <div dir="ltr" class="inline-flex items-center rounded-lg border border-[var(--border)] bg-[var(--card)] overflow-hidden" title="تكبير أو تصغير خط الشروح">
              <button
                type="button"
                onclick="adjustShuruhFont(-1)"
                class="px-2.5 py-1.5 font-bold hover:bg-[var(--content)] transition ${shuruhState.fontStep <= 0 ? 'opacity-40 cursor-not-allowed' : ''}"
                aria-label="تصغير الخط"
              >A-</button>
              <span class="text-[var(--border)]">|</span>
              <button
                type="button"
                onclick="adjustShuruhFont(1)"
                class="px-2.5 py-1.5 font-bold hover:bg-[var(--content)] transition ${shuruhState.fontStep >= FONT_SIZES_REM.length - 1 ? 'opacity-40 cursor-not-allowed' : ''}"
                aria-label="تكبير الخط"
              >A+</button>
            </div>
          </div>
        </div>

        <!-- The 8 Ordered Commentary Fields (1..8) -->
        <div class="space-y-2.5">
          ${commentariesHtml}
        </div>
      </div>

      <!-- 5. Bottom Sequential Navigation -->
      <div class="flex items-center justify-between gap-3 flex-wrap pt-4 border-t border-[var(--card-border)] text-xs">
        ${prevTarget ? `
          <button
            type="button"
            onclick="selectShuruhSubIssue(${prevTarget.parentId}, '${esc(prevTarget.subId)}')"
            class="px-3.5 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] font-semibold transition"
          >→ ${esc(prevTarget.label)}</button>
        ` : '<span></span>'}

        ${nextTarget ? `
          <button
            type="button"
            onclick="selectShuruhSubIssue(${nextTarget.parentId}, '${esc(nextTarget.subId)}')"
            class="px-3.5 py-2 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-semibold hover:opacity-90 transition"
          >${esc(nextTarget.label)} ←</button>
        ` : '<span></span>'}
      </div>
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
        if (firstMatch) {
          const count = countMatchesWithRegex(cell.text, rx);
          const pos = firstMatch.index;
          const start = Math.max(0, pos - 85);
          const end = Math.min(cell.text.length, pos + firstMatch[0].length + 115);
          const snippet = (start > 0 ? '... ' : '') +
            cell.text.slice(start, end).replace(/\s+/g, ' ').trim() +
            (end < cell.text.length ? ' ...' : '');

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
            matchCount: count,
            snippet
          });
        }
      }
    }

    shuruhState.deepSearchRunning = false;
    shuruhState.deepSearchResults = results;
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
            جارٍ فحص نصوص الشروح الثمانية كاملةً (${shuruhState.deepSearchLoadedCount} من ${shuruhState.deepSearchTotalChunks} حزمة — ${pct}%)...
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
      `<option value="all" ${shuruhState.deepSearchBookFilter === 'all' ? 'selected' : ''}>جميع الشروح الثمانية (8)</option>`,
      ...idx.books.map(b =>
        `<option value="${esc(b.key)}" ${shuruhState.deepSearchBookFilter === b.key ? 'selected' : ''}>${b.order}. ${esc(b.title)} — ${esc(b.author.split('(')[0].trim())}</option>`
      )
    ].join('');

    panel.innerHTML = `
      <div class="p-4 sm:p-5 space-y-3.5">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 pb-3 border-b border-[var(--card-border)]">
          <div class="space-y-0.5">
            <div class="text-xs sm:text-sm font-bold text-[var(--foreground)]">
              نتائج البحث الشامل في نصوص الشروح الثمانية عن «<span class="text-[var(--primary)]">${esc(q)}</span>»:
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
            لم يُعثر على مطابقات لعبارة «${esc(q)}» في النطاق المحدد.
          </div>
        ` : `
          <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-96 overflow-y-auto pr-1">
            ${shown.map(r => `
              <button
                type="button"
                onclick="openDeepSearchResult(${r.parentId}, '${esc(r.subId)}', '${esc(r.bookKey)}')"
                class="text-right p-3 rounded-xl bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)] transition space-y-1.5"
              >
                <div class="flex items-center justify-between gap-2 flex-wrap text-[11px]">
                  <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-bold">جزئية ${esc(r.subId)}</span>
                  <span class="font-bold text-[var(--success)]">${esc(r.pageCitation)}</span>
                  <span class="text-[var(--warning)] font-bold">${r.matchCount} مطابقة</span>
                </div>
                <div class="text-xs font-bold text-[var(--foreground)]">${r.bookOrder}. ${esc(r.bookTitle)} — <span class="text-[var(--primary)]">${esc(r.bookAuthor.split('(')[0].trim())}</span></div>
                <div class="text-[11px] text-[var(--muted-foreground)]">${esc(r.subTitle)}</div>
                <p class="text-xs prose-ar text-[var(--foreground)] m-0 pt-1 border-t border-[var(--card-border)]">${hiWithRegex(r.snippet, rx)}</p>
              </button>
            `).join('')}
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

  window.selectShuruhIssue = function (issueId) {
    shuruhState.selectedIssueId = Number(issueId);
    shuruhState.selectedSubIssueId = null;
    renderShuruhTab();
    if (window.innerWidth < 768) {
      const panel = document.getElementById('shuruhIssueListPanel');
      if (panel) panel.classList.add('hidden');
    }
    const detailEl = document.getElementById('shuruhDetail');
    if (detailEl) detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  window.selectShuruhSubIssue = function (parentId, subId, autoOpenBookKey) {
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = String(subId);
    if (autoOpenBookKey) {
      if (!shuruhState.multiOpen) shuruhState.openBooks = {};
      shuruhState.openBooks[autoOpenBookKey] = true;
    }
    renderShuruhTab({ scrollToBookKey: autoOpenBookKey || null });
    if (window.innerWidth < 768) {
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

  window.toggleShuruhOpenMode = function () {
    shuruhState.multiOpen = !shuruhState.multiOpen;
    if (!shuruhState.multiOpen) {
      const openKeys = Object.keys(shuruhState.openBooks).filter(k => shuruhState.openBooks[k]);
      if (openKeys.length > 1) {
        shuruhState.openBooks = { [openKeys[0]]: true };
      }
    }
    savePrefs();
    renderShuruhTab();
  };

  window.adjustShuruhFont = function (delta) {
    const next = shuruhState.fontStep + Number(delta);
    if (next < 0 || next >= FONT_SIZES_REM.length) return;
    shuruhState.fontStep = next;
    savePrefs();
    renderShuruhTab();
  };

  window.retryLoadCurrentShuruhChunk = function () {
    shuruhState.chunkError = null;
    renderShuruhTab();
  };

  window.resetShuruhFilters = function () {
    shuruhState.category = 'all';
    shuruhState.query = '';
    const inp = document.getElementById('shuruhSearchInput');
    if (inp) inp.value = '';
    if (window.state && window.state.activeTab === 'shuruh') {
      const gInp = document.getElementById('globalSearch');
      const cBtn = document.getElementById('clearSearchBtn');
      if (gInp) gInp.value = '';
      if (cBtn) cBtn.classList.add('hidden');
    }
    renderShuruhTab();
  };

  window.copyShuruhMatnOnly = function (parentId, subId) {
    const subs = getSubsForParent(parentId) || [];
    const sub = subs.find(s => String(s.id) === String(subId));
    if (!sub) return;
    const txt = `متن «مختصر التحرير» لابن النجار الفتوحي — المسألة الجزئية (${sub.id}: ${sub.shortTitle || sub.title}):\n${sub.matn}`;
    if (navigator.clipboard && navigator.clipboard.writeText) {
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

    const payload = [
      `【${book.title} — ${book.author}】`,
      `المسألة الجزئية (${entry.sub.id}): ${entry.sub.title}`,
      `متن مختصر التحرير: ${entry.sub.matn}`,
      `العزو: ${cell.pageCitation || ''}${pdfInfo}${book.edition ? ` | ${book.edition}` : ''}`,
      `----------------------------------------`,
      cell.text
    ].join('\n');

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(payload).then(() => {
        notify(`تم نسخ شرح «${book.title}» للجزئية (${subId}) مع عزوه`);
      });
    } else {
      notify('تعذّر النسخ التلقائي في هذا المتصفح');
    }
  };

  /* -------------------- Bidirectional Cross-Jump (Tab 2 <-> Tab 8) -------------------- */

  window.openShuruhForSubIssue = function (parentId, subId) {
    shuruhState.category = 'all';
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = subId ? String(subId) : null;
    if (typeof window.switchTab === 'function') {
      window.switchTab('shuruh');
    }
  };

  window.openUnifiedSharhFromShuruh = function (parentId, subId) {
    if (!window.state) return;
    window.state.category = 'all';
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
      window.setSuggestionContext('شروح مختصر التحرير (8 شروح)', targetVal, banner);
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
  };

  window.openDeepSearchResult = function (parentId, subId, bookKey) {
    shuruhState.category = 'all';
    shuruhState.selectedIssueId = Number(parentId);
    shuruhState.selectedSubIssueId = String(subId);
    if (!shuruhState.multiOpen) shuruhState.openBooks = {};
    shuruhState.openBooks[bookKey] = true;
    renderShuruhTab({ scrollToBookKey: bookKey });
  };

  window.renderShuruhTab = renderShuruhTab;

  /* -------------------- Initialization -------------------- */

  window.initShuruhTab = function () {
    loadPrefs();

    document.querySelectorAll('.shuruh-cat-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        shuruhState.category = btn.dataset.shuruhCat || 'all';
        renderShuruhTab();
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

    const mobileBtn = document.getElementById('shuruhMobileListToggle');
    const closeMobileBtn = document.getElementById('shuruhCloseMobileList');
    const listPanel = document.getElementById('shuruhIssueListPanel');
    if (mobileBtn && listPanel) {
      mobileBtn.addEventListener('click', () => listPanel.classList.toggle('hidden'));
    }
    if (closeMobileBtn && listPanel) {
      closeMobileBtn.addEventListener('click', () => listPanel.classList.add('hidden'));
    }
  };
})();
