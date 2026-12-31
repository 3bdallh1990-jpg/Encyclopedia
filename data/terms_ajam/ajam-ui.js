/* واجهة القراءة العلمية لحقل «لمن أراد الاستزادة: موسوعة مصطلحات أصول الفقه عند المسلمين (د. رفيق العجم)»
 * تُحمَّل كسولاً عند النقر الأول فقط لفتح الشريط — خارج الحقول الأربعة الأساسية.
 */
(function () {
  'use strict';

  const BOOK_CITATION_PREFIX = 'موسوعة مصطلحات أصول الفقه عند المسلمين، د. رفيق العجم، مكتبة لبنان ناشرون، بيروت، ط1، 1998م';
  const INITIAL_QUOTES_LIMIT = 40;

  // OCR-resilient aliases mapping common OCR garbles in printed citations back to canonical sigla codes
  const AUTHOR_OCR_ALIASES = {
    'شف': 'شف', 'شفاء': 'شف', 'إشف': 'شف', 'لشف': 'شف',
    'شش': 'شش', 'فش': 'شش', 'لشش': 'شش',
    'كل': 'كل', 'ذكل': 'كل',
    'جص': 'جص', 'لجص': 'جص', 'جضص': 'جص', 'جصس': 'جص',
    'بص': 'بص', 'لبص': 'بص',
    'حز': 'حز', 'حن': 'حز', 'لحز': 'حز',
    'بج': 'بج', 'لبج': 'بج',
    'شي': 'شي', 'لشي': 'شي',
    'جون': 'جون', 'زجون': 'جون', 'جرن': 'جون',
    'سر': 'سر', 'لسر': 'سر',
    'غز': 'غز', 'غن': 'غز', 'لغز': 'غز',
    'كلو': 'كلو', 'كلئ': 'كلو', 'لكلو': 'كلو',
    'رز': 'رز', 'لرز': 'رز', 'زن': 'رز', 'ذرن': 'رز',
    'قد': 'قد', 'لقد': 'قد',
    'أمد': 'أمد', 'امد': 'أمد',
    'حا': 'حا', 'حاء': 'حا',
    'رم': 'رم', 'لرم': 'رم',
    'قر': 'قر', 'لقر': 'قر',
    'دق': 'دق', 'لدق': 'دق',
    'نس': 'نس', 'لنس': 'نس',
    'تي': 'تي', 'لتي': 'تي',
    'بخ': 'بخ', 'بيخ': 'بخ', 'لبخ': 'بخ',
    'جو': 'جو', 'لجو': 'جو',
    'سب': 'سب', 'لسب': 'سب',
    'اس': 'اس', 'أس': 'اس', 'إس': 'اس',
    'نج': 'نج', 'ني': 'نج',
    'شط': 'شط', 'لشط': 'شط',
    'تف': 'تف', 'تفاء': 'تف',
    'زر': 'زر', 'لزر': 'زر',
    'أم': 'أم', 'ام': 'أم',
    'مل': 'مل', 'لمل': 'مل',
    'سي': 'سي', 'لسي': 'سي',
    'بد': 'بد', 'بذ': 'بد',
    'نص': 'نص', 'لنص': 'نص',
    'با': 'با', 'باء': 'با',
    'شو': 'شو', 'لشو': 'شو',
    'عا': 'عا', 'عاء': 'عا',
    'صد': 'صد', 'صده': 'صد',
    'سو': 'سو', 'لسو': 'سو',
    'خل': 'خل', 'دخل': 'خل',
    'زه': 'زه', 'زى': 'زه',
    'برد': 'برد', 'لبرد': 'برد',
    'زرق': 'زرق', 'لزرق': 'زرق',
    'دري': 'دري', 'لدري': 'دري',
    'دوا': 'دوا', 'لدوا': 'دوا',
    'مظ': 'مظ', 'مظا': 'مظ', 'لمظ': 'مظ',
    'شل': 'شل', 'لشل': 'شل',
    'عج': 'عج', 'لعج': 'عج',
    'ما': 'ما', 'ماء': 'ما',
    'ح': 'ح', 'وح': 'ح', 'نح': 'ح', 'رح': 'ح'
  };

  const BOOK_OCR_ALIASES = {
    'رس': 'رس', 'رسع': 'رس',
    'ششا': 'ششا', 'ششاء': 'ششا',
    'كف': 'كف',
    'فص': 'فص', 'قفص': 'فص', 'قص': 'فص', 'فصش': 'فص', 'فصض': 'فص', 'قفصت': 'فص',
    'مع': 'مع',
    'حكا': 'حكا', 'حكالاء': 'حكا', 'حكات': 'حكا',
    'حكف': 'حكف',
    'تبص': 'تبص', 'تبضص': 'تبص', 'لمع': 'لمع', 'جا': 'جا', 'جاء': 'جا',
    'جهك': 'جهك', 'جهكث': 'جهك', 'جه': 'جهك',
    'صوس': 'صوس',
    'مس': 'مس', 'من': 'مس',
    'تم': 'تم',
    'مح': 'مح', 'أمح': 'مح',
    'روض': 'روض',
    'حكم': 'حكم',
    'تلو': 'تلو', 'تلوت': 'تلو',
    'تحص': 'تحص',
    'نقح': 'نقح',
    'عمد': 'عمد',
    'كشف': 'كشف',
    'سود': 'سود',
    'بزد': 'بزد', 'برد': 'بزد', 'بزمفف': 'بزد',
    'قعد': 'قعد', 'تعد': 'قعد',
    'علم': 'علم', 'علمة': 'علم',
    'عطر': 'عطر',
    'مهد': 'مهد', 'مهذ': 'مهد', 'مهس': 'مهد',
    'نظر': 'نظر', 'نظ': 'نظر',
    'وفق': 'وفق', 'فقت': 'وفق', 'عصم': 'عصم',
    'وضح': 'وضح', 'نهي': 'نهي',
    'بحر': 'بحر', 'بيحرا': 'بحر',
    'قرر': 'قرر',
    'مرق': 'مرق',
    'رد': 'رد',
    'بدخ': 'بدخ',
    'لب': 'لب',
    'يسر': 'يسر',
    'فح': 'فح',
    'نسم': 'نسم',
    'أمل': 'أمل', 'امل': 'أمل',
    'حصل': 'حصل',
    'خلص': 'خلص',
    'زهص': 'زهص',
    'برص': 'برص', 'برضص': 'برص',
    'صلح': 'صلح', 'صلخ': 'صلح',
    'نهج': 'نهج',
    'دخل': 'دخل',
    'مصف': 'مصف', 'مقف': 'مصف', 'لصف': 'مصف',
    'شلص': 'شلص',
    'أصل': 'أصل', 'اصل': 'أصل',
    'ذر': 'ذر', 'ذرت': 'ذر', 'ذراء': 'ذر', 'قرا': 'قرا', 'فرا': 'قرا',
    'مبا': 'مبا', 'مباء': 'مبا', 'ميا': 'مبا', 'مياء': 'مبا'
  };

  function esc(str) {
    if (typeof window.escapeHtml === 'function') return window.escapeHtml(str);
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normSearch(s) {
    if (typeof window.normalizeArabicForSearch === 'function') {
      return window.normalizeArabicForSearch(String(s || ''));
    }
    return String(s || '')
      .replace(/[\u064b-\u065f\u0670\u0640]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .toLowerCase()
      .trim();
  }

  function highlightSafe(text, query) {
    if (query && typeof window.highlight === 'function') {
      return window.highlight(text, query);
    }
    return esc(text);
  }

  function cleanTokenForSigla(tok) {
    return String(tok || '')
      .replace(/[\u064b-\u065f\u0670\u0640]/g, '')
      .replace(/^[^\u0621-\u064a]+|[^\u0621-\u064a]+$/g, '')
      .replace(/[٠-٩0-9]+$/g, '')
      .trim();
  }

  function resolveSiglaPair(rawAuthorTok, rawBookTok, sigla) {
    if (!sigla || !sigla.authorMap || !sigla.bookMap) return null;
    const aClean = cleanTokenForSigla(rawAuthorTok);
    const bClean = cleanTokenForSigla(rawBookTok);

    let bookCode = BOOK_OCR_ALIASES[bClean] || (sigla.bookMap[bClean] ? bClean : null);
    if (!bookCode && bClean.length >= 3) {
      // Handle attached volume digit/letter like `فص١`, `بزدك`, `مس7`, `بحر١`
      for (let cut = bClean.length - 1; cut >= 2; cut--) {
        const sub = bClean.slice(0, cut);
        if (BOOK_OCR_ALIASES[sub]) {
          bookCode = BOOK_OCR_ALIASES[sub];
          break;
        }
        if (sigla.bookMap[sub]) {
          bookCode = sub;
          break;
        }
      }
    }

    let authorCode = AUTHOR_OCR_ALIASES[aClean] || (sigla.authorMap[aClean] ? aClean : null);

    // Disambiguate `حن` (ابن حزم vs ابن اللحام) using book code
    if (aClean === 'حن' && bookCode === 'قعد') {
      authorCode = 'حن';
    }
    if (bookCode && sigla.bookMap[bookCode]) {
      const bInfo = sigla.bookMap[bookCode];
      if (!authorCode || !sigla.authorMap[authorCode]) {
        authorCode = bInfo.authorCode;
      }
      const aInfo = sigla.authorMap[bInfo.authorCode] || sigla.authorMap[authorCode];
      if (aInfo) {
        return {
          authorCode: bInfo.authorCode,
          authorName: aInfo.name,
          deathH: aInfo.deathH,
          school: aInfo.school,
          bookCode: bookCode,
          bookTitle: bInfo.title
        };
      }
    }

    if (authorCode && sigla.authorMap[authorCode]) {
      const aInfo = sigla.authorMap[authorCode];
      const bookKeys = Object.keys(aInfo.books || {});
      const firstBook = bookKeys[0] || '';
      return {
        authorCode: authorCode,
        authorName: aInfo.name,
        deathH: aInfo.deathH,
        school: aInfo.school,
        bookCode: firstBook,
        bookTitle: firstBook ? aInfo.books[firstBook] : ''
      };
    }
    return null;
  }

  /**
   * Splits a historical quote into `{ bodyText, rawCitation, siglaInfo }`.
   * Recognizes standard `(كلو، تم1، 14، 2)` as well as OCR variants like `(شفء رسء 46 )١` or `لجص؛ فص 147 4)`.
   */
  function parseAjamQuoteCitation(quoteText, sigla) {
    const raw = String(quoteText || '').trim();
    if (!raw) return { bodyText: '', rawCitation: '', siglaInfo: null };

    const tailWindow = Math.min(raw.length, 95);
    const tailStart = raw.length - tailWindow;
    const tail = raw.slice(tailStart);

    // Pattern 1: Parenthesized citation near the end of the quote
    const parenMatches = [];
    const parenRe = /[(（«]([^()（）«»]{3,70})[)）»]?[\s0-9٠-٩.,،؛:ء]*$/g;
    let m;
    while ((m = parenRe.exec(tail)) !== null) {
      parenMatches.push({ index: m.index, full: m[0], inner: m[1] });
    }

    for (let i = parenMatches.length - 1; i >= 0; i--) {
      const pm = parenMatches[i];
      const toks = pm.inner.split(/[\s،؛,.»«+:\-]+/).filter(Boolean);
      if (toks.length >= 2) {
        const resolved = resolveSiglaPair(toks[0], toks[1], sigla);
        if (resolved) {
          const cutAt = tailStart + pm.index;
          return {
            bodyText: raw.slice(0, cutAt).trim(),
            rawCitation: raw.slice(cutAt).trim(),
            siglaInfo: resolved
          };
        }
      }
    }

    // Pattern 2: OCR dropped opening paren (`(` read as `ل` or `0` or space) e.g. `لجص؛ فص 147 4)` or `ح؛ مبا 184`
    const looseRe = /(?:^|\s)([0٠-٩]?\s*[\u0621-\u064a]{1,5})[؛،,»ء.\s]+([\u0621-\u064a]{2,6}[0-9٠-٩؟؛،,.»\s\u0621-\u064a]{0,28}[)）»]?[\s0-9٠-٩.,،؛:]*)$/;
    const lm = tail.match(looseRe);
    if (lm && lm.index != null) {
      const t1 = lm[1].replace(/[0٠-٩\s]+/g, '');
      const restToks = lm[2].split(/[\s،؛,.»«+:\-()]+/).filter(Boolean);
      const t2 = restToks[0] || '';
      // Require either explicit separator `؛`/`،`/`»` or a recognized book code to avoid false splits in prose
      const hasSiglaSep = /[؛،»)]/.test(lm[0]);
      const resolved = hasSiglaSep ? resolveSiglaPair(t1, t2, sigla) : null;
      if (resolved && resolved.bookCode && cleanTokenForSigla(t2) !== '') {
        const bCheck = BOOK_OCR_ALIASES[cleanTokenForSigla(t2)] || (sigla && sigla.bookMap && sigla.bookMap[cleanTokenForSigla(t2)]);
        if (bCheck) {
          const cutAt = tailStart + lm.index;
          return {
            bodyText: raw.slice(0, cutAt).trim(),
            rawCitation: raw.slice(cutAt).trim(),
            siglaInfo: resolved
          };
        }
      }
    }

    return { bodyText: raw, rawCitation: '', siglaInfo: null };
  }

  function formatSiglaTooltipText(info) {
    if (!info) return '';
    const deathPart = info.deathH ? `ت ${info.deathH}هـ` : 'معاصر';
    const meta = [deathPart, info.school].filter(Boolean).join('، ');
    return `${info.authorName} (${meta})${info.bookTitle ? ' — ' + info.bookTitle : ''}`;
  }

  function formatEntryCitationString(entry) {
    const pages = entry && entry.printedPages ? entry.printedPages : '';
    return `(${BOOK_CITATION_PREFIX}${pages ? '، ' + pages : ''})`;
  }

  function buildCopyPlainText(termTitle, entry) {
    const cleanTitle = (entry && entry.title) ? entry.title : termTitle;
    const header = `${cleanTitle} — ${termTitle}`;
    const quotesTxt = (entry && Array.isArray(entry.quotes))
      ? entry.quotes.map(q => `- ${q}`).join('\n\n')
      : '';
    return `${header}\n\n${quotesTxt}\n\n${formatEntryCitationString(entry)}`;
  }

  // ---------------- Shared Accessible Sigla Popover (Native Popover API + Fallback) ----------------
  let siglaPopoverEl = null;
  let activeSiglaTrigger = null;

  function ensureSiglaPopover() {
    if (siglaPopoverEl) return siglaPopoverEl;
    const el = document.createElement('div');
    el.id = 'ajamSiglaPopover';
    el.className = 'ajam-sigla-popover';
    el.setAttribute('role', 'tooltip');
    el.setAttribute('dir', 'rtl');
    if ('popover' in HTMLElement.prototype) {
      el.setAttribute('popover', 'auto');
    } else {
      el.hidden = true;
    }
    el.innerHTML = `
      <div class="ajam-sigla-pop-head">
        <span class="ajam-sigla-pop-badge" id="ajamSiglaPopCode"></span>
        <button type="button" class="ajam-sigla-pop-close" aria-label="إغلاق بطاقة الرمز">✕</button>
      </div>
      <div class="ajam-sigla-pop-author" id="ajamSiglaPopAuthor"></div>
      <div class="ajam-sigla-pop-meta" id="ajamSiglaPopMeta"></div>
      <div class="ajam-sigla-pop-book" id="ajamSiglaPopBook"></div>
    `;
    document.body.appendChild(el);

    el.querySelector('.ajam-sigla-pop-close').addEventListener('click', () => hideSiglaPopover());
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') hideSiglaPopover();
    });
    if (!('popover' in HTMLElement.prototype)) {
      document.addEventListener('click', (e) => {
        if (!el.hidden && !el.contains(e.target) && (!activeSiglaTrigger || !activeSiglaTrigger.contains(e.target))) {
          hideSiglaPopover();
        }
      });
    } else {
      el.addEventListener('toggle', (e) => {
        if (e.newState === 'closed' && activeSiglaTrigger) {
          activeSiglaTrigger.setAttribute('aria-expanded', 'false');
          activeSiglaTrigger = null;
        }
      });
    }
    siglaPopoverEl = el;
    return el;
  }

  function hideSiglaPopover() {
    if (!siglaPopoverEl) return;
    if ('popover' in HTMLElement.prototype) {
      try {
        if (siglaPopoverEl.matches(':popover-open')) siglaPopoverEl.hidePopover();
      } catch (e) {}
    } else {
      siglaPopoverEl.hidden = true;
    }
    if (activeSiglaTrigger) {
      activeSiglaTrigger.setAttribute('aria-expanded', 'false');
      activeSiglaTrigger = null;
    }
  }

  function showSiglaPopover(triggerBtn, info) {
    if (!triggerBtn || !info) return;
    const pop = ensureSiglaPopover();

    if (activeSiglaTrigger && activeSiglaTrigger !== triggerBtn) {
      activeSiglaTrigger.setAttribute('aria-expanded', 'false');
    }

    const codeLabel = [info.authorCode, info.bookCode].filter(Boolean).join('، ');
    pop.querySelector('#ajamSiglaPopCode').textContent = codeLabel ? `الرمز: (${codeLabel})` : 'مصدر أصولي';
    pop.querySelector('#ajamSiglaPopAuthor').textContent = info.authorName || '';
    const deathTxt = info.deathH ? `توفي سنة ${info.deathH}هـ` : 'مؤلف معاصر';
    const metaParts = [deathTxt, info.school ? `المذهب: ${info.school}` : ''].filter(Boolean);
    pop.querySelector('#ajamSiglaPopMeta').textContent = metaParts.join(' • ');
    pop.querySelector('#ajamSiglaPopBook').textContent = info.bookTitle ? `الكتاب: ${info.bookTitle}` : '';

    activeSiglaTrigger = triggerBtn;
    triggerBtn.setAttribute('aria-expanded', 'true');

    if ('popover' in HTMLElement.prototype) {
      try {
        if (!pop.matches(':popover-open')) pop.showPopover();
      } catch (e) {
        pop.hidden = false;
      }
    } else {
      pop.hidden = false;
    }

    // Viewport-safe positioning near trigger on desktop, centered bottom sheet on narrow phones
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    if (vw < 640) {
      pop.style.left = '0.75rem';
      pop.style.right = '0.75rem';
      pop.style.top = 'auto';
      pop.style.bottom = '0.85rem';
      pop.style.maxWidth = 'calc(100vw - 1.5rem)';
    } else {
      const rect = triggerBtn.getBoundingClientRect();
      const popRect = pop.getBoundingClientRect();
      const pw = Math.min(340, popRect.width || 320);
      const ph = popRect.height || 130;
      let top = rect.top - ph - 8;
      if (top < 12) top = rect.bottom + 8;
      if (top + ph > vh - 12) top = Math.max(12, vh - ph - 12);
      let left = rect.left + (rect.width / 2) - (pw / 2);
      left = Math.max(12, Math.min(left, vw - pw - 12));
      pop.style.right = 'auto';
      pop.style.bottom = 'auto';
      pop.style.top = `${Math.round(top)}px`;
      pop.style.left = `${Math.round(left)}px`;
      pop.style.maxWidth = '340px';
    }
  }

  // ---------------- Render Helpers ----------------
  function renderQuoteItemHtml(parsed, idx, q) {
    const bodyHtml = highlightSafe(parsed.bodyText, q || '');
    let citeHtml = '';
    if (parsed.rawCitation) {
      if (parsed.siglaInfo) {
        const tip = formatSiglaTooltipText(parsed.siglaInfo);
        const dataAttr = esc(JSON.stringify(parsed.siglaInfo));
        const shortAuthor = parsed.siglaInfo.authorName.split(' ').slice(-1)[0] || parsed.siglaInfo.authorCode;
        citeHtml = `
          <button
            type="button"
            class="ajam-cite-btn"
            data-ajam-sigla="${dataAttr}"
            aria-expanded="false"
            title="${esc(tip)}"
          >
            <span class="ajam-cite-raw">${esc(parsed.rawCitation)}</span>
            <span class="ajam-cite-hint" aria-hidden="true">ℹ ${esc(shortAuthor)}</span>
          </button>`;
      } else {
        citeHtml = `<span class="ajam-cite-plain">${esc(parsed.rawCitation)}</span>`;
      }
    }

    return `
      <div class="ajam-quote-item">
        <span class="ajam-quote-num" aria-hidden="true">${idx + 1}</span>
        <div class="ajam-quote-body prose-ar">
          <span>${bodyHtml}</span>
          ${citeHtml}
        </div>
      </div>`;
  }

  function renderQuotesListHtml(quotes, sigla, filterQuery, showAll, entryKey) {
    const fq = String(filterQuery || '').trim();
    const fqNorm = normSearch(fq);
    const parsedAll = quotes.map((qTxt, i) => ({
      idx: i,
      raw: qTxt,
      parsed: parseAjamQuoteCitation(qTxt, sigla)
    }));

    const matched = fqNorm
      ? parsedAll.filter(item => {
          const hay = [
            item.raw,
            item.parsed.siglaInfo ? item.parsed.siglaInfo.authorName : '',
            item.parsed.siglaInfo ? item.parsed.siglaInfo.bookTitle : '',
            item.parsed.siglaInfo ? item.parsed.siglaInfo.school : ''
          ].join(' ');
          return normSearch(hay).includes(fqNorm);
        })
      : parsedAll;

    if (matched.length === 0) {
      return {
        html: `<div class="ajam-empty-filter">لا توجد نقول مطابقة لعبارة «${esc(fq)}» في هذا المدخل.</div>`,
        matchCount: 0,
        totalCount: parsedAll.length
      };
    }

    const limit = (fqNorm || showAll) ? matched.length : INITIAL_QUOTES_LIMIT;
    const slice = matched.slice(0, limit);
    const remaining = matched.length - slice.length;

    let html = slice.map(item => renderQuoteItemHtml(item.parsed, item.idx, fq)).join('');
    if (remaining > 0) {
      html += `
        <div class="ajam-more-wrap">
          <button
            type="button"
            class="ajam-more-btn"
            data-ajam-show-all="${esc(entryKey)}"
          >عرض بقية النقول التاريخية (+${remaining} نقلاً)</button>
        </div>`;
    }

    return { html, matchCount: matched.length, totalCount: parsedAll.length };
  }

  function collectCardSigla(record, sigla) {
    const counts = new Map();
    const allEntries = [].concat(record.primaryEntries || [], record.subEntries || []);
    for (let eIdx = 0; eIdx < allEntries.length; eIdx++) {
      const quotes = allEntries[eIdx].quotes || [];
      for (let qIdx = 0; qIdx < quotes.length; qIdx++) {
        const parsed = parseAjamQuoteCitation(quotes[qIdx], sigla);
        if (parsed.siglaInfo) {
          const key = `${parsed.siglaInfo.authorCode}|${parsed.siglaInfo.bookCode}`;
          if (!counts.has(key)) {
            counts.set(key, Object.assign({ count: 0 }, parsed.siglaInfo));
          }
          counts.get(key).count += 1;
        }
      }
    }
    return Array.from(counts.values()).sort((a, b) => (a.deathH || 9999) - (b.deathH || 9999));
  }

  function renderSiglaKeyTableHtml(siglaList) {
    if (!siglaList.length) {
      return '<div class="ajam-empty-filter">لم تُرصد رموز مصادر مختصرة في نقول هذا المدخل.</div>';
    }
    const rows = siglaList.map(item => {
      const code = [item.authorCode, item.bookCode].filter(Boolean).join('، ');
      const death = item.deathH ? `${item.deathH}هـ` : 'معاصر';
      return `
        <tr>
          <td><span class="ajam-sigla-code-pill">${esc(code)}</span></td>
          <td class="font-semibold">${esc(item.authorName)}</td>
          <td>${esc(death)}</td>
          <td>${esc(item.school || '—')}</td>
          <td>${esc(item.bookTitle || '—')}</td>
          <td class="text-center font-bold">${item.count}</td>
        </tr>`;
    }).join('');
    return `
      <div class="ajam-sigla-table-wrap">
        <div class="ajam-sigla-table-note">المؤلفون والمصادر الواردة رموزها في هذا المدخل مرتبةً زمنياً حسب سنة الوفاة (${siglaList.length} مصدراً):</div>
        <div class="ajam-sigla-table-scroll">
          <table class="ajam-sigla-table">
            <thead>
              <tr>
                <th>الرمز</th>
                <th>المؤلف</th>
                <th>الوفاة</th>
                <th>المذهب</th>
                <th>الكتاب</th>
                <th>النقول</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </div>`;
  }

  function renderSubEntryDetailsHtml(termId, sub, sIdx, fq) {
    const subTril = sub.trilingual
      ? `<span class="ajam-sub-tril" dir="ltr">${esc(sub.trilingual.en || '')}${sub.trilingual.fr ? ' / ' + esc(sub.trilingual.fr) : ''}</span>`
      : '';
    return `
      <details
        class="ajam-sub-details"
        data-ajam-sub-details="${termId}:${sIdx}"
        data-term-id="${termId}"
        data-sub-idx="${sIdx}"
        ${fq ? 'open' : ''}
      >
        <summary class="ajam-sub-summary">
          <span class="ajam-sub-title-group">
            <span class="ajam-sub-title">${highlightSafe(sub.title, fq)}</span>
            <span class="ajam-sub-meta-pills">
              <span class="ajam-mini-pill">${esc(sub.printedPages)}</span>
              <span class="ajam-mini-pill">${sub.quotesCount} ${sub.quotesCount <= 10 ? 'نقول' : 'نقلاً'}</span>
              ${subTril}
            </span>
          </span>
        </summary>
        <div class="ajam-sub-body" data-ajam-sub-body="${termId}:${sIdx}"></div>
      </details>`;
  }

  function populateSubEntryBody(detailsEl, record, sIdx, sigla, filterQuery) {
    const bodyEl = detailsEl.querySelector('.ajam-sub-body');
    if (!bodyEl) return;
    const sub = (record.subEntries || [])[sIdx];
    if (!sub) return;
    const entryKey = `sub:${record.termId}:${sIdx}`;
    const rendered = renderQuotesListHtml(sub.quotes || [], sigla, filterQuery, Boolean(filterQuery), entryKey);
    bodyEl.innerHTML = `
      <div class="ajam-sub-toolbar">
        <span class="ajam-sub-cite-text">${esc(formatEntryCitationString(sub))}</span>
        <button
          type="button"
          class="ajam-copy-btn"
          data-ajam-copy-sub="${record.termId}:${sIdx}"
          title="نسخ هذا التفريع مع التوثيق المطبوع الكامل"
        >📋 نسخ مع العزو</button>
      </div>
      <div class="ajam-quotes-list" data-ajam-quotes-box="${esc(entryKey)}">${rendered.html}</div>
    `;
    detailsEl.dataset.renderedQuery = String(filterQuery || '');
  }

  /**
   * Main renderer for an opened «لمن أراد الاستزادة» panel body.
   */
  function renderAjamPanelBody(bodyMountEl, termId, record, sigla, initialQuery) {
    if (!bodyMountEl || !record) return;
    const showFilter = (record.totalQuotes || 0) > 10 || ((record.subEntries || []).length > 0);
    const primEntries = record.primaryEntries || [];
    const subEntries = record.subEntries || [];
    const cardSigla = collectCardSigla(record, sigla);

    const trilingualHtml = record.trilingual ? `
      <div class="ajam-trilingual-bar" role="note" aria-label="المقابل الأجنبي من مسرد العجم">
        <span class="ajam-tril-label">المقابل في مسرد العجم:</span>
        ${record.trilingual.en ? `<span class="ajam-tril-pill" dir="ltr"><strong class="ajam-tril-lang">EN</strong> ${esc(record.trilingual.en)}</span>` : ''}
        ${record.trilingual.fr ? `<span class="ajam-tril-pill" dir="ltr"><strong class="ajam-tril-lang">FR</strong> ${esc(record.trilingual.fr)}</span>` : ''}
      </div>` : '';

    const filterHtml = showFilter ? `
      <div class="ajam-filter-wrap">
        <input
          type="search"
          class="ajam-filter-input"
          data-ajam-filter-input="${termId}"
          placeholder="تصفية داخل نقول العجم وتفريعاته (مثل: ابن قدامة، الكلوذاني، الشافعي، أو كلمة مفتاحية)..."
          aria-label="تصفية داخل نقول وتفريعات موسوعة العجم"
          value="${esc(initialQuery || '')}"
        />
        <span class="ajam-filter-status" data-ajam-filter-status="${termId}"></span>
      </div>` : '';

    const primaryHtml = primEntries.map((pe, pIdx) => {
      const entryKey = `prim:${termId}:${pIdx}`;
      const qRes = renderQuotesListHtml(pe.quotes || [], sigla, initialQuery || '', false, entryKey);
      return `
        <div class="ajam-primary-block" data-ajam-primary-idx="${pIdx}">
          <div class="ajam-entry-head">
            <div class="ajam-entry-head-info">
              <span class="ajam-entry-title-pill">المدخل: «${esc(pe.title)}»</span>
              <span class="ajam-mini-pill">${esc(pe.printedPages)}</span>
              <span class="ajam-mini-pill">${pe.quotesCount} ${pe.quotesCount <= 10 ? 'نقول' : 'نقلاً'} • ${Number(pe.words || 0).toLocaleString('en-US')} كلمة</span>
            </div>
            <button
              type="button"
              class="ajam-copy-btn"
              data-ajam-copy-prim="${termId}:${pIdx}"
              title="نسخ نص المدخل مع التوثيق المطبوع الكامل"
            >📋 نسخ مع العزو</button>
          </div>
          <div class="ajam-quotes-list" data-ajam-quotes-box="${esc(entryKey)}">${qRes.html}</div>
        </div>`;
    }).join('');

    const subsHtml = subEntries.length > 0 ? `
      <div class="ajam-subs-section" data-ajam-subs-section="${termId}">
        <div class="ajam-subs-header">
          <span class="ajam-subs-heading">مداخل وتفريعات أصولية ملحقة من موسوعة العجم</span>
          <span class="ajam-subs-count-pill">${subEntries.length} ${subEntries.length <= 10 ? 'تفريعات' : 'تفريعاً'}</span>
        </div>
        <div class="ajam-subs-list" data-ajam-subs-list="${termId}">
          ${subEntries.map((sub, sIdx) => renderSubEntryDetailsHtml(termId, sub, sIdx, '')).join('')}
        </div>
      </div>` : '';

    bodyMountEl.innerHTML = `
      <div class="ajam-panel-inner" data-ajam-inner-term="${termId}">
        ${trilingualHtml}
        <div class="ajam-controls-row">
          ${filterHtml}
          <button
            type="button"
            class="ajam-sigla-key-btn"
            data-ajam-sigla-key-toggle="${termId}"
            aria-expanded="false"
          >🔑 مفتاح رموز المصادر في هذا المدخل (${cardSigla.length})</button>
        </div>
        <div class="ajam-sigla-key-box hidden" data-ajam-sigla-key-box="${termId}"></div>
        <div class="ajam-primary-wrap" data-ajam-primary-wrap="${termId}">
          ${primaryHtml}
        </div>
        ${subsHtml}
        <div class="ajam-biblio-footer">
          العزو المطبوع: ${esc(BOOK_CITATION_PREFIX)} — تُعرَض هذه المادة كحقل إثرائي مستقل للاستزادة التاريخية والمقارنة خارج الحقول الأربعة المعتمدة.
        </div>
      </div>
    `;

    // Wire interactive events cleanly scoped to this panel
    wireAjamPanelEvents(bodyMountEl, termId, record, sigla, cardSigla);
  }

  function wireAjamPanelEvents(bodyMountEl, termId, record, sigla, cardSigla) {
    const inner = bodyMountEl.querySelector('.ajam-panel-inner');
    if (!inner || inner.dataset.ajamWired === '1') return;
    inner.dataset.ajamWired = '1';

    let currentFilter = '';
    const expandedFullKeys = new Set();

    // 1. Toggle Sigla Key Table
    const keyBtn = inner.querySelector(`[data-ajam-sigla-key-toggle="${termId}"]`);
    const keyBox = inner.querySelector(`[data-ajam-sigla-key-box="${termId}"]`);
    if (keyBtn && keyBox) {
      keyBtn.addEventListener('click', () => {
        const willOpen = keyBox.classList.contains('hidden');
        if (willOpen && !keyBox.dataset.rendered) {
          keyBox.innerHTML = renderSiglaKeyTableHtml(cardSigla);
          keyBox.dataset.rendered = '1';
        }
        keyBox.classList.toggle('hidden', !willOpen);
        keyBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      });
    }

    // 2. Internal fast text/author search filter
    const filterInput = inner.querySelector(`[data-ajam-filter-input="${termId}"]`);
    const filterStatus = inner.querySelector(`[data-ajam-filter-status="${termId}"]`);
    if (filterInput) {
      let timer = null;
      const runFilter = () => {
        currentFilter = filterInput.value.trim();
        const fqNorm = normSearch(currentFilter);
        let totalMatchedQuotes = 0;

        // Re-render primary entries with filter
        (record.primaryEntries || []).forEach((pe, pIdx) => {
          const entryKey = `prim:${termId}:${pIdx}`;
          const box = inner.querySelector(`[data-ajam-quotes-box="${entryKey}"]`);
          if (box) {
            const res = renderQuotesListHtml(pe.quotes || [], sigla, currentFilter, expandedFullKeys.has(entryKey), entryKey);
            box.innerHTML = res.html;
            totalMatchedQuotes += res.matchCount;
          }
        });

        // Filter sub-entries (match on title OR quotes OR resolved author names)
        const subsListEl = inner.querySelector(`[data-ajam-subs-list="${termId}"]`);
        let matchedSubs = 0;
        if (subsListEl) {
          const detailsNodes = subsListEl.querySelectorAll('.ajam-sub-details');
          detailsNodes.forEach((dEl) => {
            const sIdx = Number(dEl.dataset.subIdx);
            const sub = (record.subEntries || [])[sIdx];
            if (!sub) return;
            if (!fqNorm) {
              dEl.classList.remove('hidden');
              if (dEl.open && dEl.dataset.renderedQuery !== '') {
                populateSubEntryBody(dEl, record, sIdx, sigla, '');
              }
              matchedSubs += 1;
              return;
            }
            const titleHit = normSearch(sub.title).includes(fqNorm);
            const quoteHits = (sub.quotes || []).filter(qt => {
              const parsed = parseAjamQuoteCitation(qt, sigla);
              const hay = [
                qt,
                parsed.siglaInfo ? parsed.siglaInfo.authorName : '',
                parsed.siglaInfo ? parsed.siglaInfo.bookTitle : ''
              ].join(' ');
              return normSearch(hay).includes(fqNorm);
            });
            if (titleHit || quoteHits.length > 0) {
              dEl.classList.remove('hidden');
              matchedSubs += 1;
              totalMatchedQuotes += quoteHits.length;
              if (quoteHits.length > 0) {
                dEl.open = true;
                populateSubEntryBody(dEl, record, sIdx, sigla, currentFilter);
              }
            } else {
              dEl.classList.add('hidden');
            }
          });
        }

        if (filterStatus) {
          if (!fqNorm) {
            filterStatus.textContent = '';
          } else {
            const parts = [`${totalMatchedQuotes} نقلاً مطابقاً`];
            if ((record.subEntries || []).length > 0) parts.push(`${matchedSubs} تفريعاً`);
            filterStatus.textContent = parts.join(' • ');
          }
        }
      };

      filterInput.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(runFilter, 120);
      });
    }

    // 3. Lazy-populate sub-entry body on native `<details>` toggle
    inner.addEventListener('toggle', (ev) => {
      const dEl = ev.target;
      if (!(dEl instanceof HTMLDetailsElement) || !dEl.matches('.ajam-sub-details')) return;
      if (dEl.open) {
        const sIdx = Number(dEl.dataset.subIdx);
        if (dEl.dataset.renderedQuery !== currentFilter || !dEl.querySelector('.ajam-quotes-list')) {
          populateSubEntryBody(dEl, record, sIdx, sigla, currentFilter);
        }
      }
    }, true);

    // 4. Delegated click actions inside panel (copy primary, copy sub, show all quotes, sigla popover)
    inner.addEventListener('click', (ev) => {
      const copyPrimBtn = ev.target.closest('[data-ajam-copy-prim]');
      if (copyPrimBtn) {
        ev.preventDefault();
        const parts = copyPrimBtn.dataset.ajamCopyPrim.split(':');
        const pIdx = Number(parts[1]);
        const pe = (record.primaryEntries || [])[pIdx];
        if (pe && typeof window.copyTextReliable === 'function') {
          window.copyTextReliable(
            buildCopyPlainText(record.term, pe),
            `تم نسخ مدخل «${pe.title}» من موسوعة العجم مع العزو`
          );
        }
        return;
      }

      const copySubBtn = ev.target.closest('[data-ajam-copy-sub]');
      if (copySubBtn) {
        ev.preventDefault();
        const parts = copySubBtn.dataset.ajamCopySub.split(':');
        const sIdx = Number(parts[1]);
        const sub = (record.subEntries || [])[sIdx];
        if (sub && typeof window.copyTextReliable === 'function') {
          window.copyTextReliable(
            buildCopyPlainText(record.term, sub),
            `تم نسخ تفريع «${sub.title}» من موسوعة العجم مع العزو`
          );
        }
        return;
      }

      const moreBtn = ev.target.closest('[data-ajam-show-all]');
      if (moreBtn) {
        ev.preventDefault();
        const key = moreBtn.dataset.ajamShowAll;
        expandedFullKeys.add(key);
        const box = inner.querySelector(`[data-ajam-quotes-box="${key}"]`);
        if (!box) return;
        const [kind, , idxStr] = key.split(':');
        const idx = Number(idxStr);
        const entry = kind === 'prim' ? (record.primaryEntries || [])[idx] : (record.subEntries || [])[idx];
        if (entry) {
          const res = renderQuotesListHtml(entry.quotes || [], sigla, currentFilter, true, key);
          box.innerHTML = res.html;
        }
        return;
      }

      const siglaBtn = ev.target.closest('[data-ajam-sigla]');
      if (siglaBtn) {
        ev.preventDefault();
        try {
          const info = JSON.parse(siglaBtn.dataset.ajamSigla);
          if (activeSiglaTrigger === siglaBtn) {
            hideSiglaPopover();
          } else {
            showSiglaPopover(siglaBtn, info);
          }
        } catch (e) {}
      }
    });
  }

  window.TERMS_AJAM_UI = {
    renderAjamPanelBody,
    parseAjamQuoteCitation,
    formatEntryCitationString,
    hideSiglaPopover
  };
})();
