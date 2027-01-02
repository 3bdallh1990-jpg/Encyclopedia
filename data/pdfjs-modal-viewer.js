/* ==========================================================================
   Encyclopedia Unified Responsive RTL PDF.js Modal Viewer
   Works seamlessly on Android Chrome, iOS Safari, and Desktop browsers
   without raw <iframe> PDF failures.
   ========================================================================== */
(function () {
  'use strict';

  const DIALOG_ID = 'encyclopediaPdfViewerDialog';
  let pdfjsLoadPromise = null;
  let activePdfDoc = null;
  let activeLoadingTask = null;
  let activeRenderTask = null;
  let currentPage = 1;
  let totalPages = 0;
  let zoomMode = 'fit'; // 'fit' | 'custom'
  let customScale = 1.0;
  let lastRenderedScale = 1.0;
  let activeUrlKey = '';
  let resizeTimer = null;
  let touchStartX = null;
  let touchStartY = null;

  function getBuildVersion() {
    return (typeof window.APP_BUILD_VERSION === 'string' && window.APP_BUILD_VERSION.trim())
      ? window.APP_BUILD_VERSION.trim()
      : '1';
  }

  function appendVersionParam(url) {
    if (!url) return '';
    const v = encodeURIComponent(getBuildVersion());
    if (/[?&]v=/.test(url)) {
      return url.replace(/([?&]v=)[^&#]*/, '$1' + v);
    }
    const hashIdx = url.indexOf('#');
    const base = hashIdx >= 0 ? url.slice(0, hashIdx) : url;
    const hash = hashIdx >= 0 ? url.slice(hashIdx) : '';
    const sep = base.includes('?') ? '&' : '?';
    return base + sep + 'v=' + v + hash;
  }

  function toArabicDigits(n) {
    return String(n).replace(/\d/g, (d) => '٠١٢٣٤٥٦٧٨٩'[Number(d)]);
  }

  function escHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  const SITE_ROOT_URL = (() => {
    try {
      const cs = document.currentScript;
      if (cs && cs.src) {
        return new URL('../', cs.src).href;
      }
    } catch (_) {}
    return '';
  })();

  function resolveSiteAsset(relPath) {
    const clean = String(relPath || '').replace(/^\.\//, '');
    if (SITE_ROOT_URL) {
      try {
        return new URL(clean, SITE_ROOT_URL).href;
      } catch (_) {}
    }
    return './' + clean;
  }

  function ensurePdfJsLoaded() {
    const workerUrl = appendVersionParam(resolveSiteAsset('assets/vendor/pdfjs/pdf.worker.min.js'));
    if (window.pdfjsLib) {
      if (!window.pdfjsLib.GlobalWorkerOptions.workerSrc) {
        window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;
      }
      return Promise.resolve(window.pdfjsLib);
    }
    if (pdfjsLoadPromise) return pdfjsLoadPromise;

    pdfjsLoadPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = appendVersionParam(resolveSiteAsset('assets/vendor/pdfjs/pdf.min.js'));
      script.async = true;
      script.onload = () => {
        if (!window.pdfjsLib) {
          pdfjsLoadPromise = null;
          reject(new Error('PDF.js library did not initialize.'));
          return;
        }
        window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;
        resolve(window.pdfjsLib);
      };
      script.onerror = () => {
        pdfjsLoadPromise = null;
        reject(new Error('تعذّر تحميل محرك عرض PDF.js'));
      };
      document.head.appendChild(script);
    });

    return pdfjsLoadPromise;
  }

  function cancelPendingRender() {
    if (activeRenderTask) {
      try {
        activeRenderTask.cancel();
      } catch (_) {}
      activeRenderTask = null;
    }
  }

  function destroyActiveDocument() {
    cancelPendingRender();
    if (activeLoadingTask) {
      try {
        activeLoadingTask.destroy();
      } catch (_) {}
      activeLoadingTask = null;
    }
    if (activePdfDoc) {
      try {
        activePdfDoc.destroy();
      } catch (_) {}
      activePdfDoc = null;
    }
    activeUrlKey = '';
    totalPages = 0;
    currentPage = 1;
  }

  function ensureDialog() {
    let dlg = document.getElementById(DIALOG_ID);
    if (dlg) return dlg;

    dlg = document.createElement('dialog');
    dlg.id = DIALOG_ID;
    dlg.className = 'enc-pdf-dialog';
    dlg.setAttribute('dir', 'rtl');
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'encPdfViewerTitle');

    dlg.innerHTML = `
      <header class="enc-pdf-header">
        <div class="enc-pdf-title-wrap">
          <h1 id="encPdfViewerTitle" class="enc-pdf-title"></h1>
          <div id="encPdfViewerMeta" class="enc-pdf-meta"></div>
        </div>
        <div class="enc-pdf-header-actions">
          <a
            id="encPdfDownloadLink"
            href="#"
            download=""
            class="enc-pdf-action-btn enc-pdf-action-primary"
            title="تحميل نسخة PDF كاملة"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            <span>تحميل PDF</span>
          </a>
          <a
            id="encPdfExternalLink"
            href="#"
            target="_blank"
            rel="noopener"
            class="enc-pdf-action-btn enc-pdf-action-secondary"
            title="فتح الملف في تبويب مستقل"
          >فتح ↗</a>
          <button
            type="button"
            id="encPdfCloseBtn"
            class="enc-pdf-close-btn"
            title="إغلاق العارض (Esc)"
            aria-label="إغلاق عارض الكتاب"
          >✕</button>
        </div>
      </header>

      <div class="enc-pdf-toolbar" role="toolbar" aria-label="أدوات تصفّح الصفحات والتكبير">
        <div class="enc-pdf-nav-group">
          <button type="button" id="encPdfPrevBtn" class="enc-pdf-tool-btn" title="الصفحة السابقة (سهم يمين)" aria-label="الصفحة السابقة">
            <span aria-hidden="true">›</span>
            <span>السابق</span>
          </button>
          <form id="encPdfJumpForm" class="enc-pdf-jump-form">
            <label for="encPdfPageInput" class="sr-only">الانتقال إلى صفحة</label>
            <input
              type="number"
              id="encPdfPageInput"
              class="enc-pdf-page-input"
              min="1"
              max="1"
              value="1"
              inputmode="numeric"
              aria-label="رقم الصفحة"
            />
            <span class="enc-pdf-page-sep">/</span>
            <span id="encPdfPageTotal" class="enc-pdf-page-total">—</span>
          </form>
          <button type="button" id="encPdfNextBtn" class="enc-pdf-tool-btn" title="الصفحة التالية (سهم يسار)" aria-label="الصفحة التالية">
            <span>التالي</span>
            <span aria-hidden="true">‹</span>
          </button>
        </div>

        <div id="encPdfQuickJumps" class="enc-pdf-quick-jumps hidden"></div>

        <div class="enc-pdf-zoom-group">
          <button type="button" id="encPdfZoomOutBtn" class="enc-pdf-tool-btn enc-pdf-icon-btn" title="تصغير (−)" aria-label="تصغير الصفحة">−</button>
          <button type="button" id="encPdfZoomFitBtn" class="enc-pdf-tool-btn enc-pdf-zoom-readout" title="ملاءمة عرض الشاشة" aria-label="ملاءمة عرض الصفحة">ملاءمة</button>
          <button type="button" id="encPdfZoomInBtn" class="enc-pdf-tool-btn enc-pdf-icon-btn" title="تكبير (+)" aria-label="تكبير الصفحة">+</button>
        </div>
      </div>

      <div id="encPdfStage" class="enc-pdf-stage" tabindex="0" aria-label="منطقة عرض صفحات الكتاب">
        <div id="encPdfStatus" class="enc-pdf-status hidden" role="status" aria-live="polite">
          <div class="enc-pdf-spinner" aria-hidden="true"></div>
          <div id="encPdfStatusText" class="enc-pdf-status-text">جاري تحميل الكتاب...</div>
          <div class="enc-pdf-progress-track" aria-hidden="true">
            <div id="encPdfProgressBar" class="enc-pdf-progress-bar"></div>
          </div>
        </div>
        <div id="encPdfError" class="enc-pdf-error hidden" role="alert">
          <p id="encPdfErrorMsg" class="m-0 font-bold text-sm"></p>
          <div class="flex items-center justify-center gap-2 flex-wrap mt-3">
            <a id="encPdfErrDl" href="#" download="" class="enc-pdf-action-btn enc-pdf-action-primary">تحميل PDF مباشرةً</a>
            <a id="encPdfErrExt" href="#" target="_blank" rel="noopener" class="enc-pdf-action-btn enc-pdf-action-secondary">فتح في تبويب مستقل ↗</a>
          </div>
        </div>
        <div id="encPdfCanvasWrap" class="enc-pdf-canvas-wrap hidden">
          <canvas id="encPdfCanvas" class="enc-pdf-canvas"></canvas>
        </div>
      </div>
    `;

    document.body.appendChild(dlg);

    // Safari / fallback light dismiss outside dialog box (pointerdown + pointerup)
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const isOutside = (ev) => {
        const r = dlg.getBoundingClientRect();
        return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
      };
      let pressedOutside = false;
      dlg.addEventListener('pointerdown', (ev) => {
        pressedOutside = isOutside(ev);
      });
      dlg.addEventListener('pointerup', (ev) => {
        if (pressedOutside && isOutside(ev)) dlg.close();
        pressedOutside = false;
      });
    }

    const closeBtn = dlg.querySelector('#encPdfCloseBtn');
    if (closeBtn) closeBtn.addEventListener('click', () => dlg.close());

    dlg.addEventListener('close', () => {
      cancelPendingRender();
    });

    const prevBtn = dlg.querySelector('#encPdfPrevBtn');
    const nextBtn = dlg.querySelector('#encPdfNextBtn');
    const jumpForm = dlg.querySelector('#encPdfJumpForm');
    const pageInput = dlg.querySelector('#encPdfPageInput');
    const zoomOutBtn = dlg.querySelector('#encPdfZoomOutBtn');
    const zoomInBtn = dlg.querySelector('#encPdfZoomInBtn');
    const zoomFitBtn = dlg.querySelector('#encPdfZoomFitBtn');
    const stage = dlg.querySelector('#encPdfStage');

    prevBtn.addEventListener('click', () => goToPage(currentPage - 1));
    nextBtn.addEventListener('click', () => goToPage(currentPage + 1));

    jumpForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const val = parseInt(pageInput.value, 10);
      if (!isNaN(val)) goToPage(val);
    });
    pageInput.addEventListener('change', () => {
      const val = parseInt(pageInput.value, 10);
      if (!isNaN(val)) goToPage(val);
    });

    zoomOutBtn.addEventListener('click', () => {
      const base = zoomMode === 'fit' ? lastRenderedScale : customScale;
      zoomMode = 'custom';
      customScale = Math.max(0.5, Math.round((base - 0.2) * 100) / 100);
      renderCurrentPage();
    });

    zoomInBtn.addEventListener('click', () => {
      const base = zoomMode === 'fit' ? lastRenderedScale : customScale;
      zoomMode = 'custom';
      customScale = Math.min(2.6, Math.round((base + 0.2) * 100) / 100);
      renderCurrentPage();
    });

    zoomFitBtn.addEventListener('click', () => {
      zoomMode = 'fit';
      renderCurrentPage();
    });

    // RTL Keyboard shortcuts inside open dialog
    dlg.addEventListener('keydown', (e) => {
      if (!dlg.open) return;
      if (document.activeElement === pageInput) return;
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        goToPage(currentPage + 1);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        goToPage(currentPage - 1);
      } else if (e.key === 'Home') {
        e.preventDefault();
        goToPage(1);
      } else if (e.key === 'End' && totalPages > 0) {
        e.preventDefault();
        goToPage(totalPages);
      } else if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        zoomInBtn.click();
      } else if (e.key === '-') {
        e.preventDefault();
        zoomOutBtn.click();
      } else if (e.key === '0') {
        e.preventDefault();
        zoomFitBtn.click();
      }
    });

    // Mobile RTL horizontal swipe (when page fits horizontally)
    stage.addEventListener('touchstart', (e) => {
      if (e.touches.length !== 1) {
        touchStartX = null;
        return;
      }
      touchStartX = e.touches[0].clientX;
      touchStartY = e.touches[0].clientY;
    }, { passive: true });

    stage.addEventListener('touchend', (e) => {
      if (touchStartX === null || e.changedTouches.length !== 1) return;
      const dx = e.changedTouches[0].clientX - touchStartX;
      const dy = e.changedTouches[0].clientY - touchStartY;
      touchStartX = null;
      touchStartY = null;
      if (zoomMode !== 'fit') return;
      if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 1.5) {
        // RTL book: swiping right advances toward the next page, swiping left goes back
        if (dx > 0) {
          goToPage(currentPage + 1);
        } else {
          goToPage(currentPage - 1);
        }
      }
    }, { passive: true });

    window.addEventListener('resize', () => {
      if (!dlg.open || !activePdfDoc || zoomMode !== 'fit') return;
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        renderCurrentPage(true);
      }, 160);
    });

    return dlg;
  }

  function updateToolbarState() {
    const dlg = document.getElementById(DIALOG_ID);
    if (!dlg) return;
    const prevBtn = dlg.querySelector('#encPdfPrevBtn');
    const nextBtn = dlg.querySelector('#encPdfNextBtn');
    const pageInput = dlg.querySelector('#encPdfPageInput');
    const pageTotal = dlg.querySelector('#encPdfPageTotal');
    const zoomFitBtn = dlg.querySelector('#encPdfZoomFitBtn');

    if (prevBtn) prevBtn.disabled = !activePdfDoc || currentPage <= 1;
    if (nextBtn) nextBtn.disabled = !activePdfDoc || currentPage >= totalPages;
    if (pageInput) {
      pageInput.max = String(Math.max(1, totalPages));
      pageInput.value = String(currentPage);
    }
    if (pageTotal) {
      pageTotal.textContent = totalPages ? toArabicDigits(totalPages) : '—';
    }
    if (zoomFitBtn) {
      zoomFitBtn.textContent = zoomMode === 'fit'
        ? 'ملاءمة'
        : `${Math.round(customScale * 100)}%`;
    }

    dlg.querySelectorAll('.enc-pdf-qjump-btn').forEach((btn) => {
      const p = Number(btn.getAttribute('data-jump-page'));
      btn.classList.toggle('is-active', p === currentPage);
    });
  }

  function setStatus(visible, text, percent) {
    const dlg = document.getElementById(DIALOG_ID);
    if (!dlg) return;
    const statusEl = dlg.querySelector('#encPdfStatus');
    const textEl = dlg.querySelector('#encPdfStatusText');
    const barEl = dlg.querySelector('#encPdfProgressBar');
    if (statusEl) statusEl.classList.toggle('hidden', !visible);
    if (textEl && typeof text === 'string') textEl.textContent = text;
    if (barEl && typeof percent === 'number') {
      barEl.style.width = `${Math.max(4, Math.min(100, percent))}%`;
    }
  }

  function setError(message, href, dlName) {
    const dlg = document.getElementById(DIALOG_ID);
    if (!dlg) return;
    const errEl = dlg.querySelector('#encPdfError');
    const msgEl = dlg.querySelector('#encPdfErrorMsg');
    const dlEl = dlg.querySelector('#encPdfErrDl');
    const extEl = dlg.querySelector('#encPdfErrExt');
    const wrapEl = dlg.querySelector('#encPdfCanvasWrap');

    if (!message) {
      if (errEl) errEl.classList.add('hidden');
      return;
    }
    setStatus(false);
    if (wrapEl) wrapEl.classList.add('hidden');
    if (msgEl) msgEl.textContent = message;
    if (dlEl && href) {
      dlEl.href = href;
      dlEl.setAttribute('download', dlName || '');
    }
    if (extEl && href) extEl.href = href;
    if (errEl) errEl.classList.remove('hidden');
  }

  function goToPage(num) {
    if (!activePdfDoc || !totalPages) return;
    const clamped = Math.max(1, Math.min(totalPages, Number(num) || 1));
    if (clamped === currentPage && !activeRenderTask) {
      updateToolbarState();
      return;
    }
    currentPage = clamped;
    renderCurrentPage(false);
  }

  async function renderCurrentPage(keepScroll) {
    const dlg = document.getElementById(DIALOG_ID);
    if (!dlg || !activePdfDoc) return;

    const stage = dlg.querySelector('#encPdfStage');
    const wrap = dlg.querySelector('#encPdfCanvasWrap');
    const canvas = dlg.querySelector('#encPdfCanvas');
    if (!stage || !canvas || !wrap) return;

    cancelPendingRender();
    updateToolbarState();

    try {
      const page = await activePdfDoc.getPage(currentPage);
      const baseViewport = page.getViewport({ scale: 1 });
      const stagePad = window.innerWidth < 640 ? 16 : 36;
      const availWidth = Math.max(260, stage.clientWidth - stagePad);
      const maxDesktopWidth = 860;
      const fitWidth = Math.min(availWidth, maxDesktopWidth);
      const fitScale = fitWidth / baseViewport.width;

      const cssScale = zoomMode === 'fit' ? fitScale : customScale;
      lastRenderedScale = cssScale;

      const dpr = Math.min(window.devicePixelRatio || 1, 2.25);
      const viewport = page.getViewport({ scale: cssScale });
      const outputScale = dpr;

      canvas.width = Math.floor(viewport.width * outputScale);
      canvas.height = Math.floor(viewport.height * outputScale);
      canvas.style.width = `${Math.floor(viewport.width)}px`;
      canvas.style.height = `${Math.floor(viewport.height)}px`;

      const ctx = canvas.getContext('2d', { alpha: false });
      const transform = outputScale !== 1 ? [outputScale, 0, 0, outputScale, 0, 0] : null;

      const task = page.render({
        canvasContext: ctx,
        transform,
        viewport
      });
      activeRenderTask = task;
      await task.promise;
      if (activeRenderTask === task) activeRenderTask = null;

      wrap.classList.remove('hidden');
      setStatus(false);
      updateToolbarState();
      if (!keepScroll) {
        stage.scrollTop = 0;
      }
    } catch (err) {
      if (err && err.name === 'RenderingCancelledException') return;
      console.error('PDF page render error:', err);
    }
  }

  async function openEncyclopediaPdfViewer(options) {
    const opts = options || {};
    const rawUrl = opts.url || '';
    if (!rawUrl) return;

    const versionedUrl = appendVersionParam(rawUrl);
    const title = opts.title || 'عارض الكتاب المطبوع';
    const metaText = opts.metaText || '';
    const downloadName = opts.downloadName || (rawUrl.split('/').pop() || 'book.pdf');
    const initialPage = Math.max(1, Number(opts.initialPage) || 1);
    const quickJumps = Array.isArray(opts.quickJumps) ? opts.quickJumps : [];

    const dlg = ensureDialog();
    const titleEl = dlg.querySelector('#encPdfViewerTitle');
    const metaEl = dlg.querySelector('#encPdfViewerMeta');
    const dlLink = dlg.querySelector('#encPdfDownloadLink');
    const extLink = dlg.querySelector('#encPdfExternalLink');
    const qjWrap = dlg.querySelector('#encPdfQuickJumps');
    const wrap = dlg.querySelector('#encPdfCanvasWrap');

    if (titleEl) titleEl.textContent = title;
    if (metaEl) {
      metaEl.textContent = metaText;
      metaEl.classList.toggle('hidden', !metaText);
    }
    if (dlLink) {
      dlLink.href = versionedUrl;
      dlLink.setAttribute('download', downloadName);
    }
    if (extLink) {
      extLink.href = versionedUrl;
    }

    if (qjWrap) {
      if (quickJumps.length) {
        qjWrap.innerHTML = quickJumps
          .map(
            (q) =>
              `<button type="button" class="enc-pdf-qjump-btn" data-jump-page="${Number(q.page) || 1}">${escHtml(q.label)}</button>`
          )
          .join('');
        qjWrap.classList.remove('hidden');
        qjWrap.querySelectorAll('.enc-pdf-qjump-btn').forEach((btn) => {
          btn.addEventListener('click', () => {
            goToPage(Number(btn.getAttribute('data-jump-page')) || 1);
          });
        });
      } else {
        qjWrap.innerHTML = '';
        qjWrap.classList.add('hidden');
      }
    }

    setError('');
    if (!dlg.open) dlg.showModal();

    // If same document already loaded, just jump/render immediately
    if (activePdfDoc && activeUrlKey === versionedUrl) {
      zoomMode = 'fit';
      currentPage = Math.max(1, Math.min(totalPages, initialPage));
      await renderCurrentPage(false);
      return;
    }

    destroyActiveDocument();
    zoomMode = 'fit';
    if (wrap) wrap.classList.add('hidden');
    setStatus(true, 'جاري تهيئة عارض الكتاب...', 12);
    updateToolbarState();

    try {
      const pdfjsLib = await ensurePdfJsLoaded();
      setStatus(true, 'جاري تحميل صفحات الكتاب...', 24);

      const loadingTask = pdfjsLib.getDocument({
        url: versionedUrl,
        disableFontFace: true,
        isEvalSupported: false,
        disableAutoFetch: false,
        disableStream: false
      });
      activeLoadingTask = loadingTask;

      loadingTask.onProgress = (prog) => {
        if (prog && prog.total > 0) {
          const pct = Math.round((prog.loaded / prog.total) * 100);
          setStatus(true, `جاري تحميل الكتاب... ${toArabicDigits(pct)}٪`, Math.max(18, pct));
        }
      };

      const pdfDoc = await loadingTask.promise;
      if (activeLoadingTask !== loadingTask) {
        try { pdfDoc.destroy(); } catch (_) {}
        return;
      }

      activeLoadingTask = null;
      activePdfDoc = pdfDoc;
      activeUrlKey = versionedUrl;
      totalPages = pdfDoc.numPages || 1;
      currentPage = Math.max(1, Math.min(totalPages, initialPage));

      setStatus(true, 'جاري رسم الصفحة...', 95);
      await renderCurrentPage(false);
    } catch (err) {
      if (err && (err.name === 'AbortException' || err.message === 'Worker was destroyed')) return;
      console.error('Encyclopedia PDF.js viewer error:', err);
      setError(
        'تعذّر عرض الكتاب داخل النافذة. يمكنك تحميله مباشرةً أو فتحه في تبويب مستقل.',
        versionedUrl,
        downloadName
      );
    }
  }

  // Unify all printed-library PDF preview links across Sharh Muwahhad & Tatawwur into the RTL PDF.js modal
  document.addEventListener('click', (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const target = e.target;
    if (!target || typeof target.closest !== 'function') return;
    const link = target.closest(
      'a.tw-lib-btn-pdf, a.tw-lib-cover-link, a#sharhFeaturedPreviewBtn, a#sharhFeaturedBookLink, a#twInlineFeaturedPreviewBtn, a#twInlineFeaturedBookLink, a#twModalFeaturedPreviewBtn, a#twModalFeaturedBookLink'
    );
    if (!link || link.hasAttribute('download')) return;
    const href = link.getAttribute('href');
    if (!href || href === '#' || !/\.pdf(?:$|[?#])/i.test(href)) return;

    e.preventDefault();

    let title = (link.getAttribute('title') || '').replace(/^معاينة\s+/, '').replace(/\s+بصيغة\s+PDF\s*$/i, '').trim();
    const card = link.closest('.tw-lib-card');
    if (!title && card) {
      const badge = card.querySelector('.tw-lib-vol-badge');
      const subj = card.querySelector('.tw-lib-vol-subject');
      title = [badge && badge.textContent.trim(), subj && subj.textContent.trim()].filter(Boolean).join(' — ');
    }
    if (!title) {
      const stage = link.closest('.sharh-showcase-stage');
      const featTitle = stage && stage.querySelector('.sharh-featured-title');
      if (featTitle) title = featTitle.textContent.trim();
    }
    if (!title) title = 'الكتاب المطبوع (PDF)';

    let dlName = '';
    const dlSibling = card
      ? card.querySelector('a.tw-lib-btn-pdf-dl[download]')
      : (link.closest('.sharh-showcase-stage') && link.closest('.sharh-showcase-stage').querySelector('a[download]'));
    if (dlSibling && dlSibling.getAttribute('download')) {
      dlName = dlSibling.getAttribute('download');
    } else {
      try {
        dlName = decodeURIComponent(href.split('?')[0].split('/').pop() || 'book.pdf');
      } catch (_) {
        dlName = 'book.pdf';
      }
    }

    openEncyclopediaPdfViewer({
      url: href,
      title,
      downloadName: dlName,
      metaText: 'طبعة تراثية مصوّرة (١٧ × ٢٤ سم) • عارض PDF تفاعلي'
    });
  });

  window.openEncyclopediaPdfViewer = openEncyclopediaPdfViewer;
  window.encAppendPdfVersion = appendVersionParam;
})();
