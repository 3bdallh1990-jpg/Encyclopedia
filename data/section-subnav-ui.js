/* ============================================================================
 * شريط التنقل الفرعي الموحّد (الأبواب والفصول والمسائل الجزئية)
 * يعمل بسلوك موحّد داخل:
 *   4. الشرح الكبير (mutairi-810-sharh-ui.js)
 *   5. الشروح التسعة (shuruh-mukhtasar-ui.js)
 *   6. تطور المسائل الأصولية (tatawwur-ui.js)
 * مبني على الترتيب والترقيم المعتمدين في متن «مختصر التحرير» [1]–[810]
 * ============================================================================ */
(function () {
  'use strict';

  const BOOK_ORDINALS_AR = [
    '',
    'القسم الأول',
    'القسم الثاني',
    'القسم الثالث',
    'القسم الرابع',
    'القسم الخامس',
    'القسم السادس',
    'القسم السابع',
    'القسم الثامن',
    'القسم التاسع',
    'القسم العاشر',
    'القسم الحادي عشر',
    'القسم الثاني عشر',
    'القسم الثالث عشر'
  ];

  // Per-tab persistent sub-nav UI state (collapse state, scope mode, last active book)
  const tabUiState = new Map();

  function getTabState(tabId) {
    if (!tabUiState.has(tabId)) {
      tabUiState.set(tabId, {
        bookIndex: null,
        collapsed: false,
        scopeMode: 'all', // 'all' (all issues of the selected section) | 'chapter' (active chapter only)
      });
    }
    return tabUiState.get(tabId);
  }

  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatIssueCountAr(n) {
    const c = Number(n) || 0;
    if (c === 1) return 'مسألة واحدة';
    if (c === 2) return 'مسألتان';
    if (c >= 3 && c <= 10) return `${c} مسائل`;
    return `${c} مسألة`;
  }

  function formatChapterCountAr(n) {
    const c = Number(n) || 0;
    if (c === 1) return 'باب واحد';
    if (c === 2) return 'بابان';
    if (c >= 3 && c <= 10) return `${c} أبواب وفصول`;
    return `${c} باباً وفصلاً`;
  }

  function formatRange(startNum, endNum) {
    const a = Number(startNum);
    const b = Number(endNum);
    if (!a && !b) return '';
    if (!b || a === b) return `[${a}]`;
    return `[${a}–${b}]`;
  }

  function truncateText(text, maxLen) {
    const s = String(text || '').trim();
    if (s.length <= maxLen) return s;
    return s.slice(0, maxLen - 1).trimEnd() + '…';
  }

  function scrollHorizontalCenter(scroller, targetEl) {
    if (!scroller || !targetEl) return;
    if (scroller.scrollWidth <= scroller.clientWidth + 2) return;
    const sRect = scroller.getBoundingClientRect();
    const tRect = targetEl.getBoundingClientRect();
    const targetCenter = tRect.left + tRect.width / 2;
    const scrollerCenter = sRect.left + sRect.width / 2;
    const delta = targetCenter - scrollerCenter;
    if (Math.abs(delta) > 10) {
      scroller.scrollLeft += delta;
    }
  }

  function smartScrollToDetail(detailEl) {
    if (!detailEl) return;
    const rect = detailEl.getBoundingClientRect();
    // Only scroll smoothly when the detail article is mostly below the viewport fold
    if (rect.top > window.innerHeight * 0.78) {
      detailEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function hide(containerEl) {
    if (!containerEl) return;
    containerEl.classList.add('hidden');
    containerEl.innerHTML = '';
  }

  function resetTabState(tabId) {
    if (tabId) tabUiState.delete(tabId);
  }

  function render(containerEl, cfg) {
    if (!containerEl) return;
    if (!cfg || !cfg.bookIndex || !Array.isArray(cfg.chapters) || !cfg.chapters.length) {
      hide(containerEl);
      return;
    }

    const tabId = String(cfg.tabId || 'default');
    const ui = getTabState(tabId);
    const bookIndex = Number(cfg.bookIndex);

    // When switching to a different main section, always ensure sub-nav is expanded
    if (ui.bookIndex !== bookIndex) {
      ui.bookIndex = bookIndex;
      ui.collapsed = false;
    }

    const selectedKey = String(cfg.selectedKey || '');
    const chapters = cfg.chapters;

    // Flatten all issues in exact [1]–[810] order while identifying the active chapter
    let activeChapterIdx = 0;
    let totalEntriesCount = 0;
    chapters.forEach((ch, idx) => {
      const list = Array.isArray(ch.issues) ? ch.issues : [];
      totalEntriesCount += list.length;
      if (list.some(it => String(it.key) === selectedKey)) {
        activeChapterIdx = idx;
      }
    });

    const activeChapter = chapters[activeChapterIdx] || chapters[0];
    const bookOrdLabel = BOOK_ORDINALS_AR[bookIndex] || `القسم ${bookIndex}`;
    const bookRangeLabel = formatRange(cfg.bookStartIssue, cfg.bookEndIssue);
    const bookIssuesCount = Number(cfg.bookTotalIssues) || totalEntriesCount;
    const selectId = `enc-subnav-select-${tabId}`;
    const bodyId = `enc-subnav-body-${tabId}`;

    // Build grouped <select> options covering all chapters & issues of this section
    const selectGroupsHtml = chapters.map(ch => {
      const chRange = formatRange(ch.startIssue, ch.endIssue);
      const chRawCount = Number(ch.rawIssueCount) || (ch.issues ? ch.issues.length : 0);
      const groupLabel = `${ch.chapterIndex}. ${ch.title} ${chRange} (${formatIssueCountAr(chRawCount)})`;
      const optsHtml = (ch.issues || []).map(it => {
        const isSel = String(it.key) === selectedKey;
        const optText = `${it.displayRange} ${it.title}`;
        return `<option value="${escHtml(it.key)}" ${isSel ? 'selected' : ''}>${escHtml(optText)}</option>`;
      }).join('');
      return `<optgroup label="${escHtml(groupLabel)}">${optsHtml}</optgroup>`;
    }).join('');

    // Build Row A: Chapters strip
    const chaptersHtml = chapters.map((ch, idx) => {
      const isAct = idx === activeChapterIdx;
      const chRange = formatRange(ch.startIssue, ch.endIssue);
      const chRawCount = Number(ch.rawIssueCount) || (ch.issues ? ch.issues.length : 0);
      const firstKey = (ch.issues && ch.issues.length) ? String(ch.issues[0].key) : String(ch.startIssue || '');
      const fullTitle = `${ch.title} — ${chRange} (${formatIssueCountAr(chRawCount)})`;
      return `
        <button
          type="button"
          data-subnav-chapter-key="${escHtml(firstKey)}"
          data-subnav-chapter-idx="${ch.chapterIndex}"
          ${isAct ? 'aria-current="true"' : ''}
          title="${escHtml(fullTitle)}"
          class="enc-subnav-pill enc-subnav-chapter-pill ${isAct ? 'is-active' : ''}"
        >
          <span class="enc-subnav-pill-idx">${ch.chapterIndex}</span>
          <span class="enc-subnav-pill-text">${escHtml(truncateText(ch.title, 44))}</span>
          <span class="enc-subnav-pill-meta">${escHtml(chRange)} · ${chRawCount}</span>
        </button>`;
    }).join('');

    // Build Row B: Issues strip (either all issues in the section or active chapter only)
    const chaptersForIssues = ui.scopeMode === 'chapter' ? [activeChapter] : chapters;
    let visibleIssueCount = 0;
    const issuesParts = [];
    chaptersForIssues.forEach((ch) => {
      const list = Array.isArray(ch.issues) ? ch.issues : [];
      if (ui.scopeMode === 'all' && chapters.length > 1 && list.length > 0) {
        issuesParts.push(
          `<span class="enc-subnav-ch-marker" aria-hidden="true" title="${escHtml(ch.title)}">${ch.chapterIndex}. ${escHtml(truncateText(ch.title, 26))}</span>`
        );
      }
      list.forEach(it => {
        visibleIssueCount++;
        const isAct = String(it.key) === selectedKey;
        const dotHtml = it.badgeTone
          ? `<span class="enc-subnav-dot is-${escHtml(it.badgeTone)}" aria-hidden="true"></span>`
          : '';
        const extraBadgeHtml = it.badgeText
          ? `<span class="enc-subnav-issue-extra">${escHtml(it.badgeText)}</span>`
          : '';
        issuesParts.push(`
          <button
            type="button"
            data-subnav-issue-key="${escHtml(it.key)}"
            ${isAct ? 'aria-current="true"' : ''}
            title="${escHtml(`${it.displayRange} ${it.title}`)}"
            class="enc-subnav-pill enc-subnav-issue-pill ${isAct ? 'is-active' : ''}"
          >
            ${dotHtml}
            <span class="enc-subnav-issue-num">${escHtml(it.displayRange)}</span>
            <span class="enc-subnav-issue-title">${escHtml(truncateText(it.title, 46))}</span>
            ${extraBadgeHtml}
          </button>`);
      });
    });

    const activeChRange = formatRange(activeChapter.startIssue, activeChapter.endIssue);
    const activeChRawCount = Number(activeChapter.rawIssueCount) || (activeChapter.issues ? activeChapter.issues.length : 0);

    containerEl.classList.remove('hidden');
    containerEl.innerHTML = `
      <div class="enc-subnav-head">
        <div class="enc-subnav-title-group">
          <span class="enc-subnav-ordinal">${escHtml(bookOrdLabel)}</span>
          <strong class="enc-subnav-book-title">${escHtml(cfg.bookTitle || '')}</strong>
          <span class="enc-subnav-stats">
            ${escHtml(formatChapterCountAr(chapters.length))} • ${escHtml(formatIssueCountAr(bookIssuesCount))} ${escHtml(bookRangeLabel)}
          </span>
        </div>

        <div class="enc-subnav-controls">
          <div class="enc-subnav-select-wrap">
            <label for="${escHtml(selectId)}" class="enc-subnav-select-label">انتقال سريع:</label>
            <select id="${escHtml(selectId)}" class="enc-subnav-select">
              ${selectGroupsHtml}
            </select>
          </div>
          <button
            type="button"
            data-subnav-toggle-collapse
            aria-expanded="${ui.collapsed ? 'false' : 'true'}"
            aria-controls="${escHtml(bodyId)}"
            class="enc-subnav-collapse-btn"
          >
            <span aria-hidden="true">${ui.collapsed ? '▾' : '▴'}</span>
            <span>${ui.collapsed ? 'عرض الأبواب والمسائل' : 'طيّ الشريط'}</span>
          </button>
        </div>
      </div>

      <div id="${escHtml(bodyId)}" class="enc-subnav-body ${ui.collapsed ? 'hidden' : ''}">
        <!-- Row 1: Chapters (الأبواب والفصول) -->
        <div class="enc-subnav-row">
          <div class="enc-subnav-row-head">
            <span class="enc-subnav-row-label">الأبواب والفصول (${chapters.length})</span>
            <span class="enc-subnav-row-hint">الباب الحالي: <strong>${activeChapter.chapterIndex}/${chapters.length}</strong> — ${escHtml(truncateText(activeChapter.title, 42))} ${escHtml(activeChRange)}</span>
          </div>
          <div class="enc-subnav-strip enc-subnav-chapters" data-subnav-chapters-strip>
            ${chaptersHtml}
          </div>
        </div>

        <!-- Row 2: Sub-issues (المسائل الجزئية) -->
        <div class="enc-subnav-row">
          <div class="enc-subnav-row-head">
            <span class="enc-subnav-row-label">
              المسائل الجزئية (${ui.scopeMode === 'chapter'
                ? `${visibleIssueCount} في الباب الحالي • ${formatIssueCountAr(activeChRawCount)}`
                : `${visibleIssueCount} عنصر • ${formatIssueCountAr(bookIssuesCount)} ${bookRangeLabel}`})
            </span>
            <div class="enc-subnav-scope-group" role="group" aria-label="نطاق عرض المسائل الفرعية">
              <button
                type="button"
                data-subnav-scope="all"
                aria-pressed="${ui.scopeMode === 'all' ? 'true' : 'false'}"
                class="enc-subnav-scope-btn ${ui.scopeMode === 'all' ? 'is-active' : ''}"
              >كل القسم (${totalEntriesCount})</button>
              <button
                type="button"
                data-subnav-scope="chapter"
                aria-pressed="${ui.scopeMode === 'chapter' ? 'true' : 'false'}"
                class="enc-subnav-scope-btn ${ui.scopeMode === 'chapter' ? 'is-active' : ''}"
              >الباب الحالي (${(activeChapter.issues || []).length})</button>
            </div>
          </div>
          <div class="enc-subnav-strip enc-subnav-issues" data-subnav-issues-strip>
            ${issuesParts.join('')}
          </div>
        </div>
      </div>
    `;

    // Bind events cleanly on the rendered container
    const selectEl = containerEl.querySelector(`#${selectId}`);
    if (selectEl) {
      selectEl.addEventListener('change', () => {
        if (selectEl.value && typeof cfg.onSelectIssue === 'function') {
          cfg.onSelectIssue(selectEl.value, { source: 'select' });
        }
      });
    }

    const collapseBtn = containerEl.querySelector('[data-subnav-toggle-collapse]');
    if (collapseBtn) {
      collapseBtn.addEventListener('click', () => {
        ui.collapsed = !ui.collapsed;
        render(containerEl, cfg);
      });
    }

    containerEl.querySelectorAll('[data-subnav-scope]').forEach(btn => {
      btn.addEventListener('click', () => {
        const nextMode = btn.getAttribute('data-subnav-scope') === 'chapter' ? 'chapter' : 'all';
        if (ui.scopeMode !== nextMode) {
          ui.scopeMode = nextMode;
          render(containerEl, cfg);
        }
      });
    });

    containerEl.querySelectorAll('[data-subnav-chapter-key]').forEach(btn => {
      btn.addEventListener('click', () => {
        const targetKey = btn.getAttribute('data-subnav-chapter-key');
        if (targetKey && typeof cfg.onSelectIssue === 'function') {
          cfg.onSelectIssue(targetKey, { source: 'chapter' });
        }
      });
    });

    containerEl.querySelectorAll('[data-subnav-issue-key]').forEach(btn => {
      btn.addEventListener('click', () => {
        const targetKey = btn.getAttribute('data-subnav-issue-key');
        if (targetKey && typeof cfg.onSelectIssue === 'function') {
          cfg.onSelectIssue(targetKey, { source: 'issue' });
        }
      });
    });

    // Horizontally center active chapter & active issue inside their own scrollers (without scrolling the page)
    if (!ui.collapsed) {
      requestAnimationFrame(() => {
        const chStrip = containerEl.querySelector('[data-subnav-chapters-strip]');
        const activeChBtn = chStrip && chStrip.querySelector('.enc-subnav-chapter-pill.is-active');
        scrollHorizontalCenter(chStrip, activeChBtn);

        const issStrip = containerEl.querySelector('[data-subnav-issues-strip]');
        const activeIssBtn = issStrip && issStrip.querySelector('.enc-subnav-issue-pill.is-active');
        scrollHorizontalCenter(issStrip, activeIssBtn);
      });
    }
  }

  window.EncyclopediaSectionSubNav = {
    render,
    hide,
    resetTabState,
    smartScrollToDetail
  };
})();
