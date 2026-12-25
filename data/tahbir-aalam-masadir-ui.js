/* ============================================================================
 * فهرس الأعلام والمصادر الأصولية الحنبلية في «التحبير شرح التحرير» للمرداوي
 * واجهة الحقل المستقل + محرك الربط التفاعلي مع متن «التحبير» وبطاقة التعريف المنبثقة
 * ============================================================================ */
(function () {
  'use strict';

  const PREFS_KEY = 'enc_tahbir_aalam_prefs_v1';

  const aalamState = {
    subTab: 'scholars',        // 'scholars' | 'sources'
    query: '',
    letter: 'all',
    era: 'all',
    status: 'all',
    sort: 'alpha',             // 'alpha' | 'mentions' | 'chronological'
    scholarsExpanded: false,
    linkingEnabled: true,
    initialized: false,
    modalOpen: false,
    modalType: null,
    modalId: null,
  };

  let _scholarMap = null;
  let _sourceMap = null;
  let _linkEngine = null;

  /* -------------------- Utilities -------------------- */

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normAr(str) {
    return String(str == null ? '' : str)
      .replace(/[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ى/g, 'ي')
      .replace(/ة/g, 'ه')
      .replace(/ؤ/g, 'و')
      .replace(/ئ/g, 'ي')
      .toLowerCase()
      .trim();
  }

  function escapeRegex(s) {
    return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  function notify(msg) {
    if (typeof window.showToast === 'function') {
      window.showToast(msg);
      return;
    }
    const toast = document.getElementById('toast');
    if (toast) {
      toast.textContent = msg;
      toast.classList.remove('hidden');
      clearTimeout(window.__aalamToastTimer);
      window.__aalamToastTimer = setTimeout(() => toast.classList.add('hidden'), 2400);
    }
  }

  function loadPrefs() {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (!raw) return;
      const p = JSON.parse(raw);
      if (typeof p.linkingEnabled === 'boolean') aalamState.linkingEnabled = p.linkingEnabled;
    } catch (_) {}
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({
        linkingEnabled: aalamState.linkingEnabled,
      }));
    } catch (_) {}
  }

  function getData() {
    return window.TAHBIR_AALAM_MASADIR_DATA || null;
  }

  function ensureMaps() {
    const data = getData();
    if (!data) return false;
    if (_scholarMap && _sourceMap) return true;
    _scholarMap = new Map();
    _sourceMap = new Map();
    (data.scholars || []).forEach(s => _scholarMap.set(s.id, s));
    (data.sources || []).forEach(b => _sourceMap.set(b.id, b));
    return true;
  }

  function getScholar(id) {
    return ensureMaps() ? (_scholarMap.get(id) || null) : null;
  }

  function getSource(id) {
    return ensureMaps() ? (_sourceMap.get(id) || null) : null;
  }

  /* -------------------- Interactive Text Linker for Al-Tahbir -------------------- */

  const ARABIC_LETTER_RE = /[\u0621-\u064A\u0671]/;
  const DIACRITICS_OPT = '[\\u064B-\\u065F\\u0670\\u0640]*';

  function patternToFlexibleArabicRegex(pat) {
    // Allow optional Arabic diacritics and alif/ya/ta-marbuta variations inside matched text
    let out = '';
    for (let i = 0; i < pat.length; i++) {
      const ch = pat[i];
      if (ch === ' ') {
        out += '\\s+';
      } else if (ch === 'أ' || ch === 'إ' || ch === 'آ' || ch === 'ا') {
        out += '[أإآا]' + DIACRITICS_OPT;
      } else if (ch === 'ي' || ch === 'ى') {
        out += '[يى]' + DIACRITICS_OPT;
      } else if (ch === 'ة' || ch === 'ه') {
        out += '[ةه]' + DIACRITICS_OPT;
      } else if (ARABIC_LETTER_RE.test(ch)) {
        out += escapeRegex(ch) + DIACRITICS_OPT;
      } else {
        out += escapeRegex(ch);
      }
    }
    return out;
  }

  function buildLinkEngine() {
    if (_linkEngine) return _linkEngine;
    const data = getData();
    if (!data || !Array.isArray(data.linkRules) || !data.linkRules.length) return null;
    ensureMaps();

    // Sort longest first (already sorted in data, reinforce)
    const rules = data.linkRules.slice().sort((a, b) => b.p.length - a.p.length);
    const normMap = new Map();
    const parts = [];

    for (const r of rules) {
      const key = normAr(r.p);
      if (!key || normMap.has(key)) continue;
      normMap.set(key, r);
      parts.push(patternToFlexibleArabicRegex(r.p));
    }

    const masterRegex = new RegExp('(' + parts.join('|') + ')', 'g');
    _linkEngine = { masterRegex, normMap };
    return _linkEngine;
  }

  function isValidArabicBoundary(text, startIdx, endIdx, matchedStr) {
    // Allow Arabic proclitic conjunctions/prepositions before an Arabic-starting match: و، ف، ب، ل، ك
    if (startIdx > 0 && ARABIC_LETTER_RE.test(matchedStr[0])) {
      const prev = text[startIdx - 1];
      if (ARABIC_LETTER_RE.test(prev)) {
        // Only allow single-letter Arabic prefixes (و، ف، ب، ل، ك) when preceded by non-letter or start of string
        const isPrefix = (prev === 'و' || prev === 'ف' || prev === 'ب' || prev === 'ل' || prev === 'ك');
        const beforePrev = startIdx >= 2 ? text[startIdx - 2] : '';
        if (!isPrefix || (beforePrev && ARABIC_LETTER_RE.test(beforePrev))) {
          return false;
        }
      }
    }
    if (endIdx < text.length && ARABIC_LETTER_RE.test(matchedStr[matchedStr.length - 1])) {
      const next = text[endIdx];
      if (ARABIC_LETTER_RE.test(next)) {
        return false;
      }
    }
    return true;
  }

  function passesContextGuards(text, startIdx, endIdx, rule) {
    if (rule.nb && rule.nb.length) {
      const rawBefore = text.slice(Math.max(0, startIdx - 32), startIdx);
      const beforeNorm = normAr(rawBefore);
      // Trim a single attached proclitic (و/ف/ب/ل/ك) immediately before the match when checking immediate-prefix guards
      const beforeTrim = beforeNorm.replace(/[وفبلك]$/, '').trim();
      for (const nb of rule.nb) {
        const nbNorm = normAr(nb);
        if (!nbNorm) continue;
        if (nbNorm.length <= 4) {
          if (beforeTrim.endsWith(nbNorm) || beforeNorm.endsWith(nbNorm)) {
            return false;
          }
        } else {
          if (beforeNorm.endsWith(nbNorm) || beforeNorm.includes(nbNorm)) {
            return false;
          }
        }
      }
    }
    if (rule.na && rule.na.length) {
      const after = normAr(text.slice(endIdx, Math.min(text.length, endIdx + 32)));
      for (const na of rule.na) {
        if (after.startsWith(normAr(na))) {
          return false;
        }
      }
    }
    return true;
  }

  function linkifyPlainSegment(plainText) {
    const engine = buildLinkEngine();
    if (!engine || !plainText || plainText.length < 3) return plainText;

    engine.masterRegex.lastIndex = 0;
    let result = '';
    let lastPos = 0;
    let m;

    while ((m = engine.masterRegex.exec(plainText)) !== null) {
      const matched = m[0];
      const startIdx = m.index;
      const endIdx = startIdx + matched.length;
      const rule = engine.normMap.get(normAr(matched));

      if (!rule || !isValidArabicBoundary(plainText, startIdx, endIdx, matched) || !passesContextGuards(plainText, startIdx, endIdx, rule)) {
        continue;
      }

      const isScholar = rule.t === 'scholar';
      const item = isScholar ? getScholar(rule.id) : getSource(rule.id);
      if (!item) continue;

      result += plainText.slice(lastPos, startIdx);
      const cls = isScholar ? 'tahbir-ref-chip tahbir-ref-scholar' : 'tahbir-ref-chip tahbir-ref-source';
      const tip = isScholar
        ? `عَلَم حنبلي: ${item.indexName} (${item.deathHijri}) — انقر لعرض البطاقة`
        : `مصدر أصولي حنبلي: ${item.indexName} — انقر لعرض البطاقة`;
      result += `<button type="button" class="${cls}" data-ref-type="${rule.t}" data-ref-id="${esc(rule.id)}" onclick="window.openTahbirRefModal('${rule.t}','${esc(rule.id)}')" title="${esc(tip)}">${matched}</button>`;
      lastPos = endIdx;
    }

    if (lastPos === 0) return plainText;
    result += plainText.slice(lastPos);
    return result;
  }

  /**
   * Safely linkifies Hanbali scholars and Hanbali Usul sources inside rendered HTML
   * of Al-Tahbir without touching HTML tags, buttons, anchors, page badges, or footnotes.
   */
  function linkifyHtml(htmlStr) {
    if (!aalamState.linkingEnabled || !htmlStr || typeof htmlStr !== 'string') return htmlStr;
    if (!buildLinkEngine()) return htmlStr;

    // Split into HTML tags vs text nodes; skip text inside <button>, <a>, <code>, <script>, <style>, or page-badge spans
    const tokens = htmlStr.split(/(<[^>]+>)/g);
    let skipDepth = 0;
    const skipStack = [];

    for (let i = 0; i < tokens.length; i++) {
      const tok = tokens[i];
      if (!tok) continue;
      if (tok[0] === '<') {
        const lower = tok.toLowerCase();
        if (/^<(button|a|code|script|style)\b/.test(lower)) {
          skipDepth++;
          skipStack.push(lower.match(/^<([a-z0-9]+)/)[1]);
        } else if (/^<span\b[^>]*class=["'][^"']*(shuruh-page-badge|fn-badge|tahbir-ref-chip)/.test(lower)) {
          skipDepth++;
          skipStack.push('span');
        } else if (/^<\/([a-z0-9]+)\s*>/.test(lower)) {
          const closingTag = lower.match(/^<\/([a-z0-9]+)/)[1];
          if (skipStack.length && skipStack[skipStack.length - 1] === closingTag) {
            skipStack.pop();
            skipDepth = Math.max(0, skipDepth - 1);
          }
        }
        continue;
      }
      if (skipDepth === 0) {
        tokens[i] = linkifyPlainSegment(tok);
      }
    }

    return tokens.join('');
  }

  /* -------------------- Filtering & Sorting -------------------- */

  function getFilteredScholars() {
    const data = getData();
    if (!data) return [];
    const q = normAr(aalamState.query);
    let list = data.scholars.filter(s => {
      if (aalamState.letter !== 'all' && s.letter !== aalamState.letter) return false;
      if (aalamState.era !== 'all' && s.era !== aalamState.era) return false;
      if (q) {
        const blob = normAr([
          s.indexName, s.fullName, s.kunya, s.laqab, s.deathHijri, s.era,
          (s.tahbirAliases || []).join(' '), s.bio, s.usulWorks
        ].join(' '));
        if (!blob.includes(q)) return false;
      }
      return true;
    });

    if (aalamState.sort === 'mentions') {
      list = list.slice().sort((a, b) => (b.mentionsCount - a.mentionsCount) || a.indexName.localeCompare(b.indexName, 'ar'));
    } else if (aalamState.sort === 'chronological') {
      list = list.slice().sort((a, b) => (a.deathYear - b.deathYear) || a.indexName.localeCompare(b.indexName, 'ar'));
    }
    return list;
  }

  function getFilteredSources() {
    const data = getData();
    if (!data) return [];
    const q = normAr(aalamState.query);
    let list = data.sources.filter(b => {
      if (aalamState.letter !== 'all' && b.letter !== aalamState.letter) return false;
      if (aalamState.status !== 'all') {
        if (aalamState.status === 'مخطوط') {
          if (!String(b.status).includes('مخطوط')) return false;
        } else if (b.status !== aalamState.status) {
          return false;
        }
      }
      if (q) {
        const compText = (b.comparativeProfile || []).map(c => `${c.axis} ${c.detail}`).join(' ');
        const studyText = b.studyIntro ? `${b.studyIntro.title} ${b.studyIntro.authors} ${b.studyIntro.description}` : '';
        const blob = normAr([
          b.indexName, b.fullTitle, (b.tahbirShortNames || []).join(' '),
          b.authorDisplay, b.coreBadge, b.lineageBadge, b.lineageNote,
          b.subjectMethodology, b.stature, b.encyclopediaRole,
          (b.strengths || []).join(' '), (b.limitations || []).join(' '),
          compText, studyText, b.status, b.statusDetails
        ].join(' '));
        if (!blob.includes(q)) return false;
      }
      return true;
    });

    if (aalamState.sort === 'mentions') {
      list = list.slice().sort((a, b) => (b.mentionsCount - a.mentionsCount) || a.indexName.localeCompare(b.indexName, 'ar'));
    }
    return list;
  }

  function getLetterCounts(subTab) {
    const data = getData();
    const counts = {};
    if (!data) return counts;
    const arr = subTab === 'scholars' ? data.scholars : data.sources;
    arr.forEach(item => {
      counts[item.letter] = (counts[item.letter] || 0) + 1;
    });
    return counts;
  }

  /* -------------------- Status Styling -------------------- */

  function getStatusBadgeHtml(status) {
    if (status === 'مطبوع') {
      return '<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold tint-success border text-[var(--success)]">مطبوع</span>';
    }
    if (String(status).includes('مخطوط')) {
      return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold tint-warning border text-[var(--warning)]">${esc(status)}</span>`;
    }
    return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[var(--content)] border border-[var(--border)] text-[var(--muted-foreground)]">${esc(status)}</span>`;
  }

  /* -------------------- Card Renderers -------------------- */

  function renderSubissueChips(sampleSubissues, totalSubs) {
    if (!sampleSubissues || !sampleSubissues.length) {
      return '<span class="text-xs text-[var(--muted-foreground)]">ورد في مقدمة التحبير أو مواضع متفرقة من الطبعة المحققة.</span>';
    }
    const maxShow = 10;
    const shown = sampleSubissues.slice(0, maxShow);
    const chips = shown.map(sid => {
      const parentId = parseInt(String(sid).split('.')[0], 10) || 1;
      return `<button type="button" onclick="window.jumpFromAalamToTahbir(${parentId}, '${esc(sid)}')" class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] hover:text-[var(--primary)] text-[11px] font-bold transition" title="انتقل مباشرةً إلى نص «التحبير» في الجزئية ${esc(sid)}">جزئية ${esc(sid)} ◂</button>`;
    }).join('');
    const more = totalSubs > maxShow
      ? `<span class="text-[11px] text-[var(--muted-foreground)] font-semibold px-1">+${totalSubs - maxShow} جزئية أخرى</span>`
      : '';
    return `<div class="flex flex-wrap items-center gap-1.5">${chips}${more}</div>`;
  }

  function renderScholarCard(s, isModal) {
    const linkedBooksHtml = (s.usulBookIds && s.usulBookIds.length)
      ? `<div class="flex flex-wrap gap-1.5 mt-1.5">
          ${s.usulBookIds.map(bid => {
            const b = getSource(bid);
            if (!b) return '';
            const action = isModal
              ? `window.openTahbirRefModal('source','${esc(bid)}')`
              : `window.openAalamEntry('source','${esc(bid)}')`;
            return `<button type="button" onclick="${action}" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg tint-chart1 border text-[var(--chart-1)] text-xs font-bold hover:opacity-85 transition">
              <span>📘 ${esc(b.indexName)}</span>
            </button>`;
          }).join('')}
        </div>`
      : '';

    const aliasesHtml = (s.tahbirAliases || []).map(a =>
      `<span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-semibold text-[var(--foreground)]">${esc(a)}</span>`
    ).join('');

    const citsHtml = (s.sampleCitations || []).slice(0, 6).map(c =>
      `<span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] text-[11px] font-semibold">${esc(c)}</span>`
    ).join('');

    const mentionsLabel = s.mentionsCount > 0
      ? `${s.mentionsCount.toLocaleString('ar-EG')} موضعاً في التحبير`
      : 'مذكور في التحبير';

    const detailsBodyHtml = `
      <div class="flex items-center justify-between gap-2 flex-wrap">
        <p class="text-xs sm:text-sm font-semibold text-[var(--muted-foreground)] m-0">${esc(s.fullName)}</p>
        <span class="px-2.5 py-0.5 rounded-full bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-bold text-[var(--muted-foreground)] shrink-0">${esc(s.era)}</span>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
        <div class="p-2.5 rounded-lg bg-[var(--content)] border border-[var(--card-border)]">
          <span class="font-bold text-[var(--primary)]">الكنية:</span>
          <span class="text-[var(--foreground)] font-medium mr-1">${esc(s.kunya || '—')}</span>
        </div>
        <div class="p-2.5 rounded-lg bg-[var(--content)] border border-[var(--card-border)]">
          <span class="font-bold text-[var(--primary)]">اللقب والشهرة:</span>
          <span class="text-[var(--foreground)] font-medium mr-1">${esc(s.laqab || '—')}</span>
        </div>
      </div>

      <div class="space-y-1.5">
        <div class="text-xs font-bold text-[var(--primary)]">الترجمة والمكانة العلمية والأصولية:</div>
        <p class="text-xs sm:text-sm leading-relaxed text-[var(--foreground)] prose-ar m-0">${esc(s.bio)}</p>
      </div>

      <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1">
        <div class="text-xs font-bold text-[var(--chart-1)]">إسهاماته ومصنفاته في أصول الفقه وما يتصل به:</div>
        <p class="text-xs sm:text-sm text-[var(--foreground)] prose-ar m-0">${esc(s.usulWorks)}</p>
        ${linkedBooksHtml}
      </div>

      <div class="space-y-2 pt-1">
        <div class="flex flex-wrap items-center gap-1.5">
          <span class="text-[11px] font-bold text-[var(--muted-foreground)]">صيغ ذكره في التحبير:</span>
          ${aliasesHtml}
        </div>
        ${citsHtml ? `
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-bold text-[var(--muted-foreground)]">نماذج مواضعه المطبوعة:</span>
            ${citsHtml}
          </div>
        ` : ''}
        <div class="space-y-1 pt-1">
          <div class="text-[11px] font-bold text-[var(--muted-foreground)]">الانتقال المباشر إلى مواضعه في نص «التحبير»:</div>
          ${renderSubissueChips(s.sampleSubissues, s.subissueCount)}
        </div>
      </div>

      <div class="flex items-center justify-between gap-2 pt-2.5 border-t border-[var(--card-border)] flex-wrap">
        <div class="flex items-center gap-1.5 flex-wrap">
          ${isModal ? `
            <button type="button" onclick="window.openAalamEntry('scholar','${esc(s.id)}')" class="px-3 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition">
              فتح البطاقة في الفهرس ↗
            </button>
          ` : '<span></span>'}
        </div>
        <div class="card-actions-group mr-auto">
          <button type="button" onclick="window.copyDeepLink && window.copyDeepLink('aalam/scholar/${esc(s.id)}', '${esc(s.indexName)}')" class="card-action-icon" title="نسخ رابط البطاقة" aria-label="نسخ رابط البطاقة">🔗</button>
          <button type="button" onclick="window.copyAalamCard('scholar','${esc(s.id)}')" class="card-action-icon" title="نسخ نص البطاقة" aria-label="نسخ نص البطاقة">📋</button>
          <button type="button" onclick="window.suggestOnAalamEntry('scholar','${esc(s.id)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة علمية" aria-label="إرسال ملاحظة علمية">💬</button>
        </div>
      </div>
    `;

    if (isModal) {
      return `
        <article id="modal-scholar-${esc(s.id)}" class="aalam-entry-card bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-3.5 transition shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--card-border)] pb-3">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="w-7 h-7 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold inline-flex items-center justify-center shrink-0">${esc(s.letter)}</span>
              <h3 class="text-base sm:text-lg font-extrabold text-[var(--foreground)] m-0">${esc(s.indexName)}</h3>
              <span class="px-2.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-bold">ت ${esc(s.deathHijri)}</span>
            </div>
            <span class="px-2.5 py-0.5 rounded-full tint-success border text-[var(--success)] text-[11px] font-bold">${mentionsLabel}</span>
          </div>
          ${detailsBodyHtml}
        </article>
      `;
    }

    return `
      <details id="aalam-scholar-${esc(s.id)}" class="aalam-entry-card aalam-scholar-details bg-[var(--card)] border border-[var(--border)] rounded-xl transition shadow-sm overflow-hidden" ${aalamState.scholarsExpanded ? 'open' : ''}>
        <summary class="p-3.5 sm:p-4 flex items-center justify-between gap-2.5 hover:bg-[var(--content)]/50 transition">
          <span class="flex items-center gap-2.5 min-w-0 flex-1 flex-wrap">
            <span class="w-7 h-7 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-extrabold inline-flex items-center justify-center shrink-0">${esc(s.letter)}</span>
            <span class="text-sm sm:text-base font-extrabold text-[var(--foreground)] leading-snug">${esc(s.indexName)}</span>
            <span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-bold shrink-0">ت ${esc(s.deathHijri)}</span>
            <span class="px-2 py-0.5 rounded-full tint-success border text-[var(--success)] text-[11px] font-bold shrink-0">${mentionsLabel}</span>
          </span>
          <span class="aalam-chevron inline-flex items-center justify-center w-7 h-7 rounded-lg bg-[var(--content)] border border-[var(--border)] text-[var(--muted-foreground)] text-xs shrink-0" aria-hidden="true">▾</span>
        </summary>
        <div class="px-4 sm:px-5 pb-4 sm:pb-5 pt-3.5 border-t border-[var(--card-border)] space-y-3.5">
          ${detailsBodyHtml}
        </div>
      </details>
    `;
  }

  function renderSourceCard(b, isModal) {
    const authorsHtml = (b.authorIds || []).map(aid => {
      const s = getScholar(aid);
      if (!s) return '';
      const action = isModal
        ? `window.openTahbirRefModal('scholar','${esc(aid)}')`
        : `window.openAalamEntry('scholar','${esc(aid)}')`;
      return `<button type="button" onclick="${action}" class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-85 transition">
        <span>👤 ${esc(s.indexName)} (${esc(s.deathHijri)})</span>
      </button>`;
    }).join('');

    const shortNamesHtml = (b.tahbirShortNames || []).map(n =>
      `<span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-semibold text-[var(--foreground)]">«${esc(n)}»</span>`
    ).join('');

    const citsHtml = (b.sampleCitations || []).slice(0, 6).map(c =>
      `<span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] text-[11px] font-semibold">${esc(c)}</span>`
    ).join('');

    const isNonTahbirOnly = (b.sourceScope === 'core' || b.sourceScope === 'encyclopedia') && !b.mentionsCount && !(b.tahbirShortNames && b.tahbirShortNames.length);
    const mentionsLabel = b.mentionsCount > 0
      ? `${b.mentionsCount.toLocaleString('ar-EG')} موضعاً في المتن`
      : (b.sourceScope === 'core'
          ? 'مصدر محوري في الموسوعة'
          : (b.sourceScope === 'encyclopedia' ? 'مصدر مساند في الموسوعة' : 'مذكور في مقدمة التحبير'));

    const statureLabel = isNonTahbirOnly
      ? 'مكانته في المكتبة الأصولية الحنبلية ودوره في الموسوعة:'
      : 'مكانته في المكتبة الأصولية الحنبلية وعناية المرداوي به:';

    const showEncyclopediaRole = Boolean(b.encyclopediaRole && b.encyclopediaRole.trim() !== String(b.subjectMethodology || '').trim());

    const lineageHtml = b.lineageNote ? `
      <div class="p-3 rounded-lg tint-primary border space-y-1.5">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <span class="text-xs font-bold text-[var(--primary)]">موقعه في سلسلة النسب العلمي (شجرة التحرير وشروحه):</span>
          ${b.lineageBadge ? `<span class="px-2 py-0.5 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-bold">${esc(b.lineageBadge)}</span>` : ''}
        </div>
        <p class="text-xs sm:text-sm leading-relaxed text-[var(--foreground)] prose-ar m-0">${esc(b.lineageNote)}</p>
      </div>
    ` : '';

    const encyclopediaRoleHtml = showEncyclopediaRole ? `
      <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1">
        <div class="text-xs font-bold text-[var(--chart-2)]">وظيفته ودوره المعتمد في الموسوعة والتحرير:</div>
        <p class="text-xs sm:text-sm leading-relaxed text-[var(--foreground)] prose-ar m-0">${esc(b.encyclopediaRole)}</p>
      </div>
    ` : '';

    const strengthsLimitationsHtml = ((b.strengths && b.strengths.length) || (b.limitations && b.limitations.length)) ? `
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        ${(b.strengths && b.strengths.length) ? `
          <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1.5">
            <div class="text-xs font-bold text-[var(--success)]">أبرز المزايا المنهجية:</div>
            <ul class="list-disc pr-4 space-y-1 text-xs prose-ar text-[var(--foreground)] m-0">
              ${b.strengths.map(s => `<li>${esc(s)}</li>`).join('')}
            </ul>
          </div>
        ` : ''}
        ${(b.limitations && b.limitations.length) ? `
          <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1.5">
            <div class="text-xs font-bold text-[var(--warning)]">ملاحظات الاستعمال والتكامل:</div>
            <ul class="list-disc pr-4 space-y-1 text-xs prose-ar text-[var(--muted-foreground)] m-0">
              ${b.limitations.map(l => `<li>${esc(l)}</li>`).join('')}
            </ul>
          </div>
        ` : ''}
      </div>
    ` : '';

    const comparativeProfileHtml = (b.comparativeProfile && b.comparativeProfile.length) ? `
      <details open class="aalam-scholar-details rounded-lg bg-[var(--content)] border border-[var(--card-border)] overflow-hidden">
        <summary class="px-3 py-2.5 flex items-center justify-between gap-2 text-xs font-bold text-[var(--chart-1)] hover:bg-[var(--card)]/60 transition cursor-pointer">
          <span>التحليل المنهجي المفصّل للكتاب (${b.comparativeProfile.length} معايير علمية)</span>
          <span class="aalam-chevron inline-flex items-center justify-center w-6 h-6 rounded-md bg-[var(--card)] border border-[var(--border)] text-[var(--muted-foreground)] text-[11px] shrink-0" aria-hidden="true">▾</span>
        </summary>
        <dl class="px-3 pb-3 pt-2 border-t border-[var(--card-border)] space-y-2 m-0 text-xs">
          ${b.comparativeProfile.map(row => `
            <div class="grid grid-cols-1 sm:grid-cols-[150px_1fr] gap-1 sm:gap-2 pb-1.5 border-b border-[var(--card-border)] last:border-b-0 last:pb-0">
              <dt class="font-bold text-[var(--foreground)]">${esc(row.axis)}:</dt>
              <dd class="text-[var(--muted-foreground)] prose-ar m-0">${esc(row.detail)}</dd>
            </div>
          `).join('')}
        </dl>
      </details>
    ` : '';

    const studyIntroHtml = b.studyIntro ? `
      <div class="p-3 rounded-lg tint-chart1 border space-y-1.5">
        <div class="text-xs font-bold text-[var(--chart-1)]">${esc(b.studyIntro.title)}</div>
        <div class="text-xs font-semibold text-[var(--foreground)]">${esc(b.studyIntro.authors)}</div>
        <p class="text-xs sm:text-sm leading-relaxed text-[var(--muted-foreground)] prose-ar m-0">${esc(b.studyIntro.description)}</p>
      </div>
    ` : '';

    const tahbirMetaHtml = (!isNonTahbirOnly || shortNamesHtml || citsHtml || (b.sampleSubissues && b.sampleSubissues.length)) ? `
      <div class="space-y-2 pt-1">
        ${shortNamesHtml ? `
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-bold text-[var(--muted-foreground)]">اسمه المختصر وصيغ وروده في التحبير:</span>
            ${shortNamesHtml}
          </div>
        ` : ''}
        ${citsHtml ? `
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-bold text-[var(--muted-foreground)]">نماذج مواضع ذكره المطبوعة:</span>
            ${citsHtml}
          </div>
        ` : ''}
        ${!isNonTahbirOnly ? `
          <div class="space-y-1 pt-1">
            <div class="text-[11px] font-bold text-[var(--muted-foreground)]">الانتقال المباشر إلى مواضعه في نص «التحبير»:</div>
            ${renderSubissueChips(b.sampleSubissues, b.subissueCount)}
          </div>
        ` : ''}
      </div>
    ` : '';

    return `
      <article id="${isModal ? 'modal-source-' : 'aalam-source-'}${esc(b.id)}" class="aalam-entry-card bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 space-y-3.5 transition shadow-sm">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5 border-b border-[var(--card-border)] pb-3">
          <div class="space-y-1">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="w-7 h-7 rounded-lg bg-[var(--chart-1)] text-white text-xs font-extrabold inline-flex items-center justify-center shrink-0">${esc(b.letter)}</span>
              <h3 class="text-base sm:text-lg font-extrabold text-[var(--foreground)] m-0">${esc(b.indexName)}</h3>
              ${getStatusBadgeHtml(b.status)}
              ${b.coreBadge ? `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold tint-primary border text-[var(--primary)]">${esc(b.coreBadge)}</span>` : ''}
            </div>
            <p class="text-xs sm:text-sm font-semibold text-[var(--muted-foreground)] m-0">${esc(b.fullTitle)}</p>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap shrink-0">
            <span class="px-2.5 py-0.5 rounded-full tint-chart1 border text-[var(--chart-1)] text-[11px] font-bold">${mentionsLabel}</span>
          </div>
        </div>

        <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1.5">
          <div class="text-xs font-bold text-[var(--primary)]">المؤلف:</div>
          <div class="text-xs sm:text-sm font-semibold text-[var(--foreground)]">${esc(b.authorDisplay)}</div>
          ${authorsHtml ? `<div class="flex flex-wrap gap-1.5 pt-1">${authorsHtml}</div>` : ''}
        </div>

        ${lineageHtml}

        <div class="space-y-1">
          <div class="text-xs font-bold text-[var(--chart-1)]">موضوع الكتاب ومنهجه الأصولي:</div>
          <p class="text-xs sm:text-sm leading-relaxed text-[var(--foreground)] prose-ar m-0">${esc(b.subjectMethodology)}</p>
        </div>

        <div class="space-y-1">
          <div class="text-xs font-bold text-[var(--primary)]">${statureLabel}</div>
          <p class="text-xs sm:text-sm leading-relaxed text-[var(--foreground)] prose-ar m-0">${esc(b.stature)}</p>
        </div>

        ${encyclopediaRoleHtml}
        ${strengthsLimitationsHtml}
        ${comparativeProfileHtml}
        ${studyIntroHtml}

        <div class="p-3 rounded-lg bg-[var(--content)] border border-[var(--card-border)] space-y-1">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-xs font-bold text-[var(--foreground)]">بيان حال الكتاب (الطباعة / التحقيق / المخطوط / الفقد):</span>
            ${getStatusBadgeHtml(b.status)}
          </div>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0">${esc(b.statusDetails)}</p>
        </div>

        ${tahbirMetaHtml}

        <div class="flex items-center justify-between gap-2 pt-2.5 border-t border-[var(--card-border)] flex-wrap">
          <div class="flex items-center gap-1.5 flex-wrap">
            ${isModal ? `
              <button type="button" onclick="window.openAalamEntry('source','${esc(b.id)}')" class="px-3 py-1 rounded-lg bg-[var(--chart-1)] text-white text-xs font-bold hover:opacity-90 transition">
                فتح البطاقة في الفهرس ↗
              </button>
            ` : '<span></span>'}
          </div>
          <div class="card-actions-group mr-auto">
            <button type="button" onclick="window.copyDeepLink && window.copyDeepLink('aalam/source/${esc(b.id)}', '${esc(b.indexName)}')" class="card-action-icon" title="نسخ رابط البطاقة" aria-label="نسخ رابط البطاقة">🔗</button>
            <button type="button" onclick="window.copyAalamCard('source','${esc(b.id)}')" class="card-action-icon" title="نسخ نص البطاقة" aria-label="نسخ نص البطاقة">📋</button>
            <button type="button" onclick="window.suggestOnAalamEntry('source','${esc(b.id)}')" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة علمية" aria-label="إرسال ملاحظة علمية">💬</button>
          </div>
        </div>
      </article>
    `;
  }

  /* -------------------- Standalone Tab Renderer -------------------- */

  function renderAalamTab() {
    const data = getData();
    const root = document.getElementById('aalamMasadirRoot');
    if (!root) return;
    if (!data) {
      root.innerHTML = '<div class="p-6 rounded-xl bg-[var(--card)] border border-[var(--border)] text-center text-sm text-[var(--muted-foreground)]">تعذّر تحميل بيانات فهرس الأعلام والمصادر الأصولية الحنبلية.</div>';
      return;
    }
    ensureMaps();

    const isScholars = aalamState.subTab === 'scholars';
    const letterCounts = getLetterCounts(aalamState.subTab);
    const items = isScholars ? getFilteredScholars() : getFilteredSources();
    const totalInSubTab = isScholars ? data.scholars.length : data.sources.length;

    // Alphabetical Filter Bar
    const lettersBarHtml = `
      <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="التصفية بالحروف الأبجدية">
        <button type="button" onclick="window.setAalamLetter('all')" class="px-2.5 py-1 rounded-lg border text-xs font-bold transition ${
          aalamState.letter === 'all'
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]'
            : 'bg-[var(--content)] text-[var(--foreground)] border-[var(--border)] hover:border-[var(--primary)]'
        }">الكل (${totalInSubTab})</button>
        ${data.arabicLetters.map(l => {
          const cnt = letterCounts[l] || 0;
          const active = aalamState.letter === l;
          if (!cnt) {
            return `<span class="px-2 py-1 rounded-lg border border-transparent text-xs font-semibold text-[var(--muted-foreground)] opacity-35 select-none" aria-hidden="true">${esc(l)}</span>`;
          }
          return `<button type="button" onclick="window.setAalamLetter('${esc(l)}')" class="px-2.5 py-1 rounded-lg border text-xs font-bold transition ${
            active
              ? (isScholars ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]' : 'bg-[var(--chart-1)] text-white border-[var(--chart-1)]')
              : 'bg-[var(--card)] text-[var(--foreground)] border-[var(--border)] hover:border-[var(--primary)]'
          }" title="${cnt} مدخل بحرف ${esc(l)}">${esc(l)} <span class="text-[10px] opacity-80">(${cnt})</span></button>`;
        }).join('')}
      </div>
    `;

    // Secondary filter (Era for scholars / Status for sources)
    const secondaryFilterHtml = isScholars
      ? `<select id="aalamEraFilter" onchange="window.setAalamEra(this.value)" class="px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold text-[var(--foreground)]">
          <option value="all" ${aalamState.era === 'all' ? 'selected' : ''}>كل الطبقات الزمنية</option>
          ${(data.eras || []).map(era => `<option value="${esc(era)}" ${aalamState.era === era ? 'selected' : ''}>${esc(era)}</option>`).join('')}
        </select>`
      : `<select id="aalamStatusFilter" onchange="window.setAalamStatus(this.value)" class="px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold text-[var(--foreground)]">
          <option value="all" ${aalamState.status === 'all' ? 'selected' : ''}>كل الحالات (مطبوع / مخطوط / مفقود)</option>
          <option value="مطبوع" ${aalamState.status === 'مطبوع' ? 'selected' : ''}>مطبوع (${data.stats.printedSources})</option>
          <option value="مخطوط" ${aalamState.status === 'مخطوط' ? 'selected' : ''}>مخطوط / محقق جامعي (${data.stats.manuscriptSources})</option>
          <option value="مفقود" ${aalamState.status === 'مفقود' ? 'selected' : ''}>مفقود (${data.stats.lostSources})</option>
        </select>`;

    const sortHtml = `
      <select id="aalamSortSelect" onchange="window.setAalamSort(this.value)" class="px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs font-semibold text-[var(--foreground)]">
        <option value="alpha" ${aalamState.sort === 'alpha' ? 'selected' : ''}>الترتيب الألفبائي الفهرسي</option>
        <option value="mentions" ${aalamState.sort === 'mentions' ? 'selected' : ''}>الأكثر وروداً في التحبير</option>
        ${isScholars ? `<option value="chronological" ${aalamState.sort === 'chronological' ? 'selected' : ''}>الترتيب التاريخي (سنة الوفاة)</option>` : ''}
      </select>
    `;

    // Render list grouped by letter when alphabetical, or flat list otherwise
    let listHtml = '';
    if (!items.length) {
      listHtml = `
        <div class="p-8 rounded-xl bg-[var(--card)] border border-[var(--border)] text-center space-y-2.5">
          <div class="text-sm font-bold text-[var(--foreground)]">لا توجد نتائج مطابقة لمعايير البحث والتصفية الحالية</div>
          <button type="button" onclick="window.resetAalamFilters()" class="px-4 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold">إعادة ضبط الفلاتر</button>
        </div>
      `;
    } else if (aalamState.sort === 'alpha' && aalamState.letter === 'all') {
      const grouped = new Map();
      items.forEach(it => {
        if (!grouped.has(it.letter)) grouped.set(it.letter, []);
        grouped.get(it.letter).push(it);
      });
      const sections = [];
      grouped.forEach((arr, letter) => {
        sections.push(`
          <div class="space-y-3">
            <div class="flex items-center gap-2.5 pt-2">
              <span class="w-8 h-8 rounded-xl ${isScholars ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'bg-[var(--chart-1)] text-white'} text-sm font-extrabold inline-flex items-center justify-center shadow-sm">${esc(letter)}</span>
              <span class="text-sm font-extrabold text-[var(--foreground)]">حرف ${esc(letter)}</span>
              <span class="px-2 py-0.5 rounded-full bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-bold text-[var(--muted-foreground)]">${arr.length}</span>
              <div class="flex-1 h-px bg-[var(--card-border)]"></div>
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
              ${arr.map(it => isScholars ? renderScholarCard(it, false) : renderSourceCard(it, false)).join('')}
            </div>
          </div>
        `);
      });
      listHtml = sections.join('');
    } else {
      listHtml = `
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
          ${items.map(it => isScholars ? renderScholarCard(it, false) : renderSourceCard(it, false)).join('')}
        </div>
      `;
    }

    const hasActiveFilters = aalamState.query.trim() || aalamState.letter !== 'all' || (isScholars ? aalamState.era !== 'all' : aalamState.status !== 'all');

    root.innerHTML = `
      <!-- 1. Overview & Compact Stats Header -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base sm:text-lg font-extrabold text-[var(--foreground)] m-0">ثامناً: الأعلام والمصادر الأصولية الحنبلية</h2>
          <details class="sec-info-disclosure">
            <summary>ℹ️ منهج القسم ونبذة عنه</summary>
            <div class="sec-info-body prose-ar">
              فهرس علمي موثّق يجمع بين الجرد الاستقرائي الكامل لكتاب «التحبير شرح التحرير» للمرداوي من مقدمته إلى خاتمته (في <strong class="text-[var(--foreground)]">الأعلام والعلماء الحنابلة</strong> و<strong class="text-[var(--foreground)]">المصادر الأصولية الحنبلية</strong> مع توحيد الصيغ والكنى والألقاب والربط التفاعلي المباشر بنص «التحبير»)، وبين البطاقات التعريفية والتحليلية المفصّلة لمتن «مختصر التحرير» وشروحه المحورية وسائر المصادر الأصولية والوسائل المساندة المعتمدة في الموسوعة.
            </div>
          </details>
        </div>

        <!-- Slim Compact Stats Strip -->
        <div class="sec-stats-strip">
          <span><strong>${data.stats.scholarsCount}</strong> علماً حنبلياً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong class="text-[var(--chart-1)]">${data.stats.sourcesCount}</strong> مصدراً (${data.stats.printedSources} مطبوع، ${data.stats.manuscriptSources} مخطوط، ${data.stats.lostSources} مفقود)</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${data.stats.totalMentionsIndexed.toLocaleString('ar-EG')}+</strong> موضعاً موثّقاً في التحبير</span>
        </div>

        <!-- 2. Two Primary Tracks (Tabs) -->
        <div class="flex flex-wrap items-center gap-2 pt-1" role="tablist" aria-label="مسارا الفهرس">
          <button
            type="button"
            role="tab"
            aria-selected="${isScholars ? 'true' : 'false'}"
            onclick="window.setAalamSubTab('scholars')"
            class="flex-1 sm:flex-none px-4 py-2.5 rounded-xl border text-xs sm:text-sm font-extrabold transition flex items-center justify-center gap-2 ${
              isScholars
                ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)] shadow-sm'
                : 'bg-[var(--content)] text-[var(--foreground)] border-[var(--border)] hover:border-[var(--primary)]'
            }"
          >
            <span>👤 الأعلام الحنابلة</span>
            <span class="px-2 py-0.5 rounded-full text-[11px] ${isScholars ? 'bg-white/20 text-white' : 'bg-[var(--card)] text-[var(--primary)]'}">${data.stats.scholarsCount}</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected="${!isScholars ? 'true' : 'false'}"
            onclick="window.setAalamSubTab('sources')"
            class="flex-1 sm:flex-none px-4 py-2.5 rounded-xl border text-xs sm:text-sm font-extrabold transition flex items-center justify-center gap-2 ${
              !isScholars
                ? 'bg-[var(--chart-1)] text-white border-[var(--chart-1)] shadow-sm'
                : 'bg-[var(--content)] text-[var(--foreground)] border-[var(--border)] hover:border-[var(--chart-1)]'
            }"
          >
            <span>📘 المصادر الأصولية الحنبلية</span>
            <span class="px-2 py-0.5 rounded-full text-[11px] ${!isScholars ? 'bg-white/20 text-white' : 'bg-[var(--card)] text-[var(--chart-1)]'}">${data.stats.sourcesCount}</span>
          </button>
        </div>
      </div>

      <!-- 3. Search, Filters & Alphabetical Index Bar -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3.5">
        <div class="flex flex-col md:flex-row gap-2.5">
          <div class="relative flex-1">
            <input
              id="aalamSearchInput"
              type="search"
              aria-label="بحث في الأعلام والمصادر"
              value="${esc(aalamState.query)}"
              oninput="window.setAalamQuery(this.value)"
              placeholder="${isScholars ? 'ابحث باسم العَلَم، الكنية، اللقب، صيغة التحبير، أو المصنف الأصولي (مثال: أبو الخطاب، الكلوذاني، ابن عقيل)...' : 'ابحث بعنوان المصدر، الاسم المختصر في التحبير، المؤلف، أو المنهج (مثال: التمهيد، العدة، المسودة، الواضح)...'}"
              class="w-full px-3.5 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] text-xs sm:text-sm text-[var(--foreground)] focus:outline-none focus:border-[var(--primary)]"
            />
          </div>
          <div class="flex flex-wrap items-center gap-2">
            ${secondaryFilterHtml}
            ${sortHtml}
            ${isScholars ? `
              <button
                id="aalamScholarsViewToggleBtn"
                type="button"
                onclick="window.toggleAalamScholarsExpanded()"
                aria-pressed="${aalamState.scholarsExpanded ? 'true' : 'false'}"
                class="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
                title="التبديل بين العرض الموجز والعرض المفصل لجميع بطاقات الأعلام"
              >
                ${aalamState.scholarsExpanded ? '<span aria-hidden="true">▴</span><span>عرض موجز للكل</span>' : '<span aria-hidden="true">▾</span><span>عرض مفصل للكل</span>'}
              </button>
            ` : ''}
            ${hasActiveFilters ? `<button type="button" onclick="window.resetAalamFilters()" class="px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] text-xs font-bold text-[var(--muted-foreground)]">مسح التصفية ✕</button>` : ''}
          </div>
        </div>

        <div class="pt-2 border-t border-[var(--card-border)] space-y-1.5">
          <div class="flex items-center justify-between gap-2 text-[11px] text-[var(--muted-foreground)] flex-wrap">
            <span class="font-bold">التصفية السريعة بالحروف الأبجدية (مع تجاهل «ال» التعريف):</span>
            <span id="aalamShownCount" class="font-bold text-[var(--foreground)]">المعروض: ${items.length} من ${totalInSubTab}</span>
          </div>
          ${lettersBarHtml}
        </div>
      </div>

      <!-- 4. Entries Grid -->
      <div id="aalamResultsContainer" class="space-y-5">
        ${listHtml}
      </div>
    `;
  }

  function renderAalamResultsOnly() {
    const data = getData();
    const gridEl = document.getElementById('aalamResultsContainer');
    const cntEl = document.getElementById('aalamShownCount');
    if (!data || !gridEl) {
      renderAalamTab();
      return;
    }
    const isScholars = aalamState.subTab === 'scholars';
    const items = isScholars ? getFilteredScholars() : getFilteredSources();
    const totalInSubTab = isScholars ? data.scholars.length : data.sources.length;
    if (cntEl) cntEl.textContent = `المعروض: ${items.length} من ${totalInSubTab}`;

    if (!items.length) {
      gridEl.innerHTML = `
        <div class="p-8 rounded-xl bg-[var(--card)] border border-[var(--border)] text-center space-y-2.5">
          <div class="text-sm font-bold text-[var(--foreground)]">لا توجد نتائج مطابقة لمعايير البحث والتصفية الحالية</div>
          <button type="button" onclick="window.resetAalamFilters()" class="px-4 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold">إعادة ضبط الفلاتر</button>
        </div>
      `;
    } else if (aalamState.sort === 'alpha' && aalamState.letter === 'all') {
      const grouped = new Map();
      items.forEach(it => {
        if (!grouped.has(it.letter)) grouped.set(it.letter, []);
        grouped.get(it.letter).push(it);
      });
      const sections = [];
      grouped.forEach((arr, letter) => {
        sections.push(`
          <div class="space-y-3">
            <div class="flex items-center gap-2.5 pt-2">
              <span class="w-8 h-8 rounded-xl ${isScholars ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'bg-[var(--chart-1)] text-white'} text-sm font-extrabold inline-flex items-center justify-center shadow-sm">${esc(letter)}</span>
              <span class="text-sm font-extrabold text-[var(--foreground)]">حرف ${esc(letter)}</span>
              <span class="px-2 py-0.5 rounded-full bg-[var(--content)] border border-[var(--card-border)] text-[11px] font-bold text-[var(--muted-foreground)]">${arr.length}</span>
              <div class="flex-1 h-px bg-[var(--card-border)]"></div>
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
              ${arr.map(it => isScholars ? renderScholarCard(it, false) : renderSourceCard(it, false)).join('')}
            </div>
          </div>
        `);
      });
      gridEl.innerHTML = sections.join('');
    } else {
      gridEl.innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
          ${items.map(it => isScholars ? renderScholarCard(it, false) : renderSourceCard(it, false)).join('')}
        </div>
      `;
    }
  }

  /* -------------------- Interactive Profile Modal (from Al-Tahbir text) -------------------- */

  function ensureModalElement() {
    let modal = document.getElementById('tahbirRefModal');
    if (modal) return modal;

    modal = document.createElement('div');
    modal.id = 'tahbirRefModal';
    modal.className = 'hidden fixed inset-0 z-[90] flex items-center justify-center p-3 sm:p-5 bg-black/55 backdrop-blur-[2px]';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-label', 'بطاقة تعريف العَلَم أو المصدر الأصولي');
    modal.innerHTML = `
      <div class="w-full max-w-2xl max-h-[88vh] overflow-y-auto rounded-2xl bg-[var(--background)] border border-[var(--border)] shadow-2xl p-3 sm:p-4 space-y-3" onclick="event.stopPropagation()">
        <div class="flex items-center justify-between gap-2 px-1">
          <span id="tahbirRefModalTitle" class="text-xs sm:text-sm font-extrabold text-[var(--primary)]">بطاقة تعريفية من فهرس الأعلام والمصادر الأصولية</span>
          <button type="button" onclick="window.closeTahbirRefModal()" class="px-2.5 py-1 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold hover:border-[var(--primary)] transition">إغلاق ✕</button>
        </div>
        <div id="tahbirRefModalBody"></div>
      </div>
    `;
    modal.addEventListener('click', closeTahbirRefModal);
    document.body.appendChild(modal);

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && aalamState.modalOpen) {
        closeTahbirRefModal();
      }
    });

    return modal;
  }

  function openTahbirRefModal(type, id) {
    ensureMaps();
    const isScholar = type === 'scholar';
    const item = isScholar ? getScholar(id) : getSource(id);
    if (!item) return;

    const modal = ensureModalElement();
    const titleEl = document.getElementById('tahbirRefModalTitle');
    const bodyEl = document.getElementById('tahbirRefModalBody');
    if (titleEl) {
      titleEl.textContent = isScholar
        ? '👤 بطاقة عَلَم حنبلي — فهرس التحبير شرح التحرير'
        : '📘 بطاقة مصدر أصولي حنبلي — فهرس التحبير شرح التحرير';
    }
    if (bodyEl) {
      bodyEl.innerHTML = isScholar ? renderScholarCard(item, true) : renderSourceCard(item, true);
    }

    aalamState.modalOpen = true;
    aalamState.modalType = type;
    aalamState.modalId = id;
    modal.classList.remove('hidden');
  }

  function closeTahbirRefModal() {
    const modal = document.getElementById('tahbirRefModal');
    if (modal) modal.classList.add('hidden');
    aalamState.modalOpen = false;
  }

  /* -------------------- Navigation & Actions -------------------- */

  function openAalamEntry(type, id, opts) {
    const options = opts || {};
    closeTahbirRefModal();
    ensureMaps();
    const isScholar = type === 'scholar';
    const item = isScholar ? getScholar(id) : getSource(id);
    if (!item) return;

    aalamState.subTab = isScholar ? 'scholars' : 'sources';
    aalamState.query = '';
    aalamState.letter = 'all';
    aalamState.era = 'all';
    aalamState.status = 'all';
    aalamState.sort = 'alpha';

    if (typeof window.switchTab === 'function') {
      window.switchTab('aalam', { skipScroll: true, skipHash: true });
    }
    renderAalamTab();

    if (!options.skipHash && typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`aalam/${type}/${id}`);
    }

    requestAnimationFrame(() => {
      const card = document.getElementById(`aalam-${type}-${id}`);
      if (card) {
        if (card.tagName === 'DETAILS') card.open = true;
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        card.classList.add('ring-2', 'ring-[var(--primary)]');
        setTimeout(() => card.classList.remove('ring-2', 'ring-[var(--primary)]'), 2400);
      }
    });
  }

  function syncAalamExpandToggleBtn() {
    const btn = document.getElementById('aalamScholarsViewToggleBtn');
    if (!btn) return;
    const expanded = Boolean(aalamState.scholarsExpanded);
    btn.setAttribute('aria-pressed', expanded ? 'true' : 'false');
    btn.innerHTML = expanded
      ? '<span aria-hidden="true">▴</span><span>عرض موجز للكل</span>'
      : '<span aria-hidden="true">▾</span><span>عرض مفصل للكل</span>';
  }

  window.toggleAalamScholarsExpanded = function () {
    aalamState.scholarsExpanded = !aalamState.scholarsExpanded;
    const container = document.getElementById('aalamResultsContainer');
    if (container) {
      container.querySelectorAll('details.aalam-scholar-details').forEach(d => {
        d.open = aalamState.scholarsExpanded;
      });
    }
    syncAalamExpandToggleBtn();
  };

  function jumpFromAalamToTahbir(parentId, subId) {
    closeTahbirRefModal();
    if (typeof window.switchTab === 'function') {
      window.switchTab('shuruh', { skipScroll: true, skipHash: true });
    }
    const runOpen = () => {
      if (typeof window.openDeepSearchResult === 'function') {
        window.openDeepSearchResult(parentId, subId, 'tahbir');
      }
    };
    if (window.EncyclopediaLoader && typeof window.EncyclopediaLoader.ensureSubIssuesData === 'function') {
      window.EncyclopediaLoader.ensureSubIssuesData().then(runOpen);
    } else {
      runOpen();
    }
  }

  function copyAalamCard(type, id) {
    ensureMaps();
    let text = '';
    if (type === 'scholar') {
      const s = getScholar(id);
      if (!s) return;
      text = [
        `العَلَم: ${s.indexName} (ت ${s.deathHijri})`,
        `الاسم الكامل: ${s.fullName}`,
        `الكنية: ${s.kunya} | اللقب: ${s.laqab}`,
        `الترجمة: ${s.bio}`,
        `مصنفاته الأصولية: ${s.usulWorks}`,
        `المصدر: موسوعة الأصول الحنبلية — فهرس الأعلام والمصادر الأصولية في «التحبير شرح التحرير»`,
      ].join('\n');
    } else {
      const b = getSource(id);
      if (!b) return;
      const parts = [
        `المصدر الأصولي: ${b.fullTitle}`,
        (b.tahbirShortNames && b.tahbirShortNames.length) ? `اسمه في التحبير: ${b.tahbirShortNames.join('، ')}` : '',
        `المؤلف: ${b.authorDisplay}`,
        b.lineageNote ? `موقعه في سلسلة النسب العلمي (${b.lineageBadge || ''}): ${b.lineageNote}` : '',
        `موضوعه ومنهجه: ${b.subjectMethodology}`,
        `مكانته: ${b.stature}`,
        (b.encyclopediaRole && b.encyclopediaRole !== b.subjectMethodology) ? `وظيفته ودوره في الموسوعة: ${b.encyclopediaRole}` : '',
        (b.strengths && b.strengths.length) ? `أبرز المزايا المنهجية:\n- ${b.strengths.join('\n- ')}` : '',
        (b.limitations && b.limitations.length) ? `ملاحظات الاستعمال والتكامل:\n- ${b.limitations.join('\n- ')}` : '',
        (b.comparativeProfile && b.comparativeProfile.length) ? `التحليل المنهجي المفصّل:\n` + b.comparativeProfile.map(r => `- ${r.axis}: ${r.detail}`).join('\n') : '',
        b.studyIntro ? `${b.studyIntro.title} (${b.studyIntro.authors}): ${b.studyIntro.description}` : '',
        `حاله: ${b.status} — ${b.statusDetails}`,
        `المصدر: موسوعة الأصول الحنبلية — فهرس الأعلام والمصادر الأصولية الحنبلية`,
      ].filter(Boolean);
      text = parts.join('\n');
    }

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => notify('تم نسخ البطاقة التعريفية ✓'));
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
      notify('تم نسخ البطاقة التعريفية ✓');
    }
  }

  function suggestOnAalamEntry(type, id) {
    closeTahbirRefModal();
    ensureMaps();
    const item = type === 'scholar' ? getScholar(id) : getSource(id);
    if (!item) return;
    const label = type === 'scholar' ? `عَلَم حنبلي: ${item.indexName}` : `مصدر أصولي حنبلي: ${item.indexName}`;
    if (typeof window.switchTab === 'function' && typeof window.setSuggestionContext === 'function') {
      window.switchTab('suggestions');
      window.setSuggestionContext('الأعلام والمصادر الأصولية الحنبلية', label, `الأعلام والمصادر الأصولية الحنبلية — ${label}`);
      setTimeout(() => {
        const msg = document.getElementById('sugMessage');
        if (msg) msg.focus();
      }, 120);
    }
  }

  /* -------------------- State Mutators -------------------- */

  window.setAalamSubTab = function (tab) {
    aalamState.subTab = tab === 'sources' ? 'sources' : 'scholars';
    aalamState.letter = 'all';
    if (aalamState.subTab === 'sources' && aalamState.sort === 'chronological') {
      aalamState.sort = 'alpha';
    }
    renderAalamTab();
    if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(aalamState.subTab === 'sources' ? 'aalam/sources' : 'aalam');
    }
  };

  window.setAalamQuery = function (val) {
    aalamState.query = String(val == null ? '' : val);
    renderAalamResultsOnly();
  };

  window.setAalamLetter = function (letter) {
    aalamState.letter = letter || 'all';
    renderAalamTab();
  };

  window.setAalamEra = function (era) {
    aalamState.era = era || 'all';
    renderAalamTab();
  };

  window.setAalamStatus = function (status) {
    aalamState.status = status || 'all';
    renderAalamTab();
  };

  window.setAalamSort = function (sort) {
    aalamState.sort = sort || 'alpha';
    renderAalamTab();
  };

  window.resetAalamFilters = function () {
    aalamState.query = '';
    aalamState.letter = 'all';
    aalamState.era = 'all';
    aalamState.status = 'all';
    aalamState.sort = 'alpha';
    renderAalamTab();
  };

  window.toggleTahbirAutoLinking = function () {
    aalamState.linkingEnabled = !aalamState.linkingEnabled;
    savePrefs();
    notify(aalamState.linkingEnabled ? 'تم تفعيل الربط التفاعلي في نص «التحبير» ✓' : 'تم إيقاف الربط التفاعلي في نص «التحبير»');
    if (typeof window.syncUnifiedSettingsUI === 'function') {
      window.syncUnifiedSettingsUI();
    }
    if (window.state && window.state.activeTab === 'aalam') {
      renderAalamTab();
    }
    if (typeof window.renderShuruhTab === 'function') {
      window.renderShuruhTab();
    }
  };

  window.openTahbirRefModal = openTahbirRefModal;
  window.closeTahbirRefModal = closeTahbirRefModal;
  window.openAalamEntry = openAalamEntry;
  window.jumpFromAalamToTahbir = jumpFromAalamToTahbir;
  window.copyAalamCard = copyAalamCard;
  window.suggestOnAalamEntry = suggestOnAalamEntry;
  window.renderAalamTab = renderAalamTab;

  window.openAalamFromHash = function (arg1, arg2) {
    if ((arg1 === 'scholar' || arg1 === 'source') && arg2) {
      openAalamEntry(arg1, arg2, { skipHash: true });
      return;
    }
    if (arg1 === 'sources') {
      aalamState.subTab = 'sources';
    } else {
      aalamState.subTab = 'scholars';
    }
    renderAalamTab();
  };

  window.TAHBIR_AALAM_MASADIR_UI = {
    linkifyHtml,
    isLinkingEnabled: () => aalamState.linkingEnabled,
    renderTahbirLinkerBar: function () {
      const enabled = aalamState.linkingEnabled;
      return `
        <div class="mb-3 px-3 py-2 rounded-lg bg-[var(--content)] border border-[var(--card-border)] flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="font-bold text-[var(--foreground)]">الربط التفاعلي في «التحبير»:</span>
            <span class="inline-flex items-center gap-1"><span class="inline-block w-2.5 h-2.5 rounded-full bg-[var(--primary)]"></span><span class="text-[var(--muted-foreground)]">عَلَم حنبلي</span></span>
            <span class="inline-flex items-center gap-1"><span class="inline-block w-2.5 h-2.5 rounded-full bg-[var(--chart-1)]"></span><span class="text-[var(--muted-foreground)]">مصدر أصولي حنبلي</span></span>
            <span class="text-[var(--muted-foreground)] hidden sm:inline">(انقر على أي اسم مظلّل لفتح بطاقته فوراً)</span>
          </div>
          <div class="flex items-center gap-1.5">
            <button type="button" onclick="window.toggleTahbirAutoLinking()" class="px-2 py-0.5 rounded-md border font-bold transition ${
              enabled ? 'tint-success text-[var(--success)] border-[var(--success)]' : 'bg-[var(--card)] text-[var(--muted-foreground)] border-[var(--border)]'
            }">${enabled ? 'مفعّل ✓' : 'متوقف'}</button>
            <button type="button" onclick="switchTab('aalam')" class="px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--border)] hover:border-[var(--primary)] font-bold text-[var(--primary)] transition">فهرس الأعلام والمصادر ↗</button>
          </div>
        </div>
      `;
    },
    searchForGlobal: function (normQuery) {
      const data = getData();
      if (!data || !normQuery) return [];
      const hits = [];
      for (const s of data.scholars) {
        const hay = normAr([s.indexName, s.fullName, s.kunya, s.laqab, (s.tahbirAliases || []).join(' ')].join(' '));
        if (hay.includes(normQuery)) {
          hits.push({
            type: 'scholar',
            id: s.id,
            title: s.indexName,
            subtitle: `عَلَم حنبلي (ت ${s.deathHijri}) — ${s.fullName}`,
            badge: 'الأعلام الحنابلة',
          });
          if (hits.length >= 6) break;
        }
      }
      for (const b of data.sources) {
        const studyTitle = b.studyIntro ? b.studyIntro.title : '';
        const hay = normAr([b.indexName, b.fullTitle, (b.tahbirShortNames || []).join(' '), b.authorDisplay, b.coreBadge, studyTitle].join(' '));
        if (hay.includes(normQuery)) {
          hits.push({
            type: 'source',
            id: b.id,
            title: b.indexName,
            subtitle: `مصدر أصولي حنبلي (${b.status}) — ${b.authorDisplay}`,
            badge: 'المصادر الأصولية',
          });
          if (hits.length >= 10) break;
        }
      }
      return hits;
    },
  };

  window.initAalamTab = function () {
    if (aalamState.initialized) return;
    aalamState.initialized = true;
    loadPrefs();
    ensureMaps();
    if (typeof window.syncUnifiedSettingsUI === 'function') {
      window.syncUnifiedSettingsUI();
    }
  };
})();
