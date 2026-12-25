/* الحقل الحادي عشر: تطور المسائل الأصولية عند الحنابلة (نسخة تجريبية قيد المراجعة) */
(function () {
  'use strict';
  const V = '?v=20261225.2';
  const cache = {};
  const loading = {};
  const st = { vol: 0, q: '', sel: '', subTab: 'texts' }; // subTab: 'texts' | 'analysis' | 'all'
  window.TATAWWUR_REGISTER = function (n, arr) { cache[n] = arr; };

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
  const toAscii = s => String(s || '').replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
  const norm = s => toAscii(String(s || ''))
    .replace(/[\u064B-\u0652\u0670\u0640]/g, '')
    .replace(/[أإآ]/g, 'ا')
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
  function volOf(id) {
    const M = window.TATAWWUR_MANIFEST || [];
    return M.find(v => v.items.some(i => i.id === id));
  }

  function getFilteredGroups() {
    const M = window.TATAWWUR_MANIFEST || [];
    const q = norm(st.q.trim());
    const groups = [];
    M.forEach(v => {
      if (st.vol && st.vol !== v.vol) return;
      const its = v.items.filter(i => !q || norm(i.t + ' ' + i.c + ' ' + i.pt + ' ' + i.id).includes(q));
      if (its.length) groups.push({ vol: v.vol, label: v.label, items: its });
    });
    return groups;
  }

  function cleanTitle(t) {
    return String(t || '').replace(/^المسألة \([^)]*\):\s*/, '');
  }

  function listHtml() {
    const groups = getFilteredGroups();
    const q = norm(st.q.trim());
    if (!groups.length) {
      return '<p class="text-xs text-[var(--muted-foreground)] py-4 text-center">لا توجد نتائج مطابقة لعبارة البحث.</p>';
    }
    const matched = groups.reduce((s, g) => s + g.items.length, 0);
    let out = '';
    groups.forEach(g => {
      out += `<div class="mb-3">
        <div class="text-xs font-bold text-[var(--primary)] mb-1.5 flex items-center justify-between gap-2">
          <span>${esc(g.label)}</span>
          <span class="text-[11px] font-normal text-[var(--muted-foreground)]">${g.items.length}</span>
        </div>
        <div class="space-y-1">` +
        g.items.map(i => {
          const active = i.id === st.sel;
          return `<button type="button" data-tw-id="${esc(i.id)}" class="w-full text-right px-2.5 py-1.5 rounded-lg border text-xs transition flex items-start justify-between gap-2 ${active ? 'border-[var(--primary)] bg-[var(--content)] font-semibold shadow-sm' : 'border-[var(--border)] hover:border-[var(--primary)] hover:bg-[var(--content)]/50'}">
            <span class="leading-relaxed"><span class="text-[var(--muted-foreground)] font-mono">${esc(i.id)}</span> ${esc(cleanTitle(i.t))}</span>
            <span class="shrink-0 text-[10px] px-1.5 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${i.n}</span>
          </button>`;
        }).join('') +
        '</div></div>';
    });
    return (q ? `<div class="text-[11px] text-[var(--muted-foreground)] mb-2 pb-1.5 border-b border-[var(--card-border)]">نتائج البحث: ${matched} مسألة</div>` : '') + out;
  }

  function renderQuickIssueSelectBar() {
    const bar = document.getElementById('twQuickNavBar');
    if (!bar) return;
    const groups = getFilteredGroups();
    const { prev, next } = prevNextFor(st.sel);
    const totalFiltered = groups.reduce((s, g) => s + g.items.length, 0);

    const optionsHtml = groups.length
      ? groups.map(g => `
          <optgroup label="${esc(g.label)} (${g.items.length})">
            ${g.items.map(i => `<option value="${esc(i.id)}" ${i.id === st.sel ? 'selected' : ''}>${esc(i.id)} — ${esc(cleanTitle(i.t))} (${i.n} نص)</option>`).join('')}
          </optgroup>
        `).join('')
      : '<option value="">لا توجد مسائل مطابقة</option>';

    bar.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center gap-2">
        <div class="flex items-center gap-1.5 flex-1 min-w-0">
          <span class="text-xs font-bold text-[var(--primary)] shrink-0">المسألة (${totalFiltered}):</span>
          <select
            id="twIssueSelect"
            aria-label="اختيار المسألة في تطور المسائل الأصولية"
            class="flex-1 min-w-0 px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
          >${optionsHtml}</select>
        </div>
        <div class="inline-flex items-center gap-1.5 shrink-0 self-end sm:self-auto">
          <button
            type="button"
            id="twTopPrevBtn"
            ${prev ? `data-tw-nav-id="${esc(prev.id)}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--card)] border border-[var(--border)] text-xs font-bold transition ${prev ? 'hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer' : 'opacity-40 cursor-not-allowed text-[var(--muted-foreground)]'}"
            title="${prev ? `المسألة السابقة (${esc(prev.id)}): ${esc(cleanTitle(prev.t))}` : 'أول مسألة'}"
          >→ السابقة</button>
          <button
            type="button"
            id="twTopNextBtn"
            ${next ? `data-tw-nav-id="${esc(next.id)}"` : 'disabled'}
            class="px-2.5 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold transition ${next ? 'hover:opacity-90 cursor-pointer' : 'opacity-40 cursor-not-allowed'}"
            title="${next ? `المسألة التالية (${esc(next.id)}): ${esc(cleanTitle(next.t))}` : 'آخر مسألة'}"
          >التالية ←</button>
        </div>
      </div>
    `;

    const sel = document.getElementById('twIssueSelect');
    if (sel) {
      sel.addEventListener('change', () => {
        if (sel.value) openIssue(sel.value, false, false);
      });
    }
    bar.querySelectorAll('[data-tw-nav-id]').forEach(btn => {
      btn.addEventListener('click', () => {
        const tid = btn.getAttribute('data-tw-nav-id');
        if (tid) openIssue(tid, false, false);
      });
    });
  }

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

  function flatItems() {
    const groups = getFilteredGroups();
    const out = [];
    groups.forEach(g => {
      g.items.forEach(i => out.push({ vol: g.vol, item: i }));
    });
    if (out.length) return out;
    const M = window.TATAWWUR_MANIFEST || [];
    M.forEach(v => {
      (v.items || []).forEach(i => out.push({ vol: v.vol, item: i }));
    });
    return out;
  }

  function prevNextFor(id) {
    const all = flatItems();
    const idx = all.findIndex(x => x.item.id === id);
    if (idx < 0) return { prev: null, next: null };
    return {
      prev: idx > 0 ? all[idx - 1].item : null,
      next: idx < all.length - 1 ? all[idx + 1].item : null
    };
  }

  function copyPlainText(payload, btn, toastMsg) {
    const orig = btn ? btn.textContent : '';
    const ok = () => {
      if (typeof window.showToast === 'function') window.showToast(toastMsg || 'تم النسخ بنجاح');
      if (btn) {
        btn.textContent = '✓';
        setTimeout(() => { btn.textContent = orig; }, 1500);
      }
    };
    if (typeof window.copyTextReliable === 'function') {
      window.copyTextReliable(payload, toastMsg || 'تم النسخ بنجاح');
      if (btn) {
        btn.textContent = '✓';
        setTimeout(() => { btn.textContent = orig; }, 1500);
      }
      return;
    }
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

  function jumpToTatawwurIssue(rawInput) {
    const inp = document.getElementById('twJumpInput');
    const val = toAscii(String(rawInput !== undefined ? rawInput : (inp ? inp.value : '')).trim());
    if (!val) {
      if (typeof window.showToast === 'function') window.showToast('يرجى إدخال رقم مسألة مثل 16.1 أو 29');
      if (inp) inp.focus();
      return;
    }
    const M = window.TATAWWUR_MANIFEST || [];
    let found = null;
    for (const v of M) {
      found = v.items.find(i => i.id === val);
      if (found) break;
    }
    if (!found && /^\d+$/.test(val)) {
      const prefix = val + '.';
      for (const v of M) {
        found = v.items.find(i => i.id.startsWith(prefix));
        if (found) break;
      }
    }
    if (!found) {
      if (typeof window.showToast === 'function') window.showToast(`لم يُعثر على مسألة برقم «${val}» في فهرس التطور`);
      if (inp) inp.focus();
      return;
    }
    st.vol = 0;
    st.q = '';
    const qEl = document.getElementById('twQ');
    const vEl = document.getElementById('twVol');
    if (qEl) qEl.value = '';
    if (vEl) vEl.value = '0';
    syncResetBtn();
    openIssue(found.id, false, true);
    if (typeof window.showToast === 'function') window.showToast(`تم الانتقال إلى المسألة (${found.id})`);
  }

  function syncResetBtn() {
    const btn = document.getElementById('twResetBtn');
    if (!btn) return;
    const active = st.vol !== 0 || st.q.trim().length > 0;
    btn.classList.toggle('hidden', !active);
  }

  function detailHtml(x) {
    const sorted = x.entries.slice().sort((a, b) => a.order - b.order);
    const textsAllOpen = shouldTextStartOpen();
    const axesAllOpen = getAccMode(AXES_MODE_KEY, 'default') === 'all';
    const { prev, next } = prevNextFor(x.sub_id);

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
          <div class="text-sm prose-ar leading-loose text-[var(--foreground)]" style="white-space:pre-wrap">${esc(e.verbatim_text)}</div>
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
          <div class="text-sm prose-ar leading-relaxed text-[var(--foreground)]" style="white-space:pre-wrap">${esc(p.body)}</div>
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

    return `<div class="space-y-4">
      <!-- Issue Header -->
      <div class="border-b border-[var(--card-border)] pb-3.5 space-y-2">
        <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2.5">
          <div class="space-y-1 min-w-0 flex-1">
            <div class="flex items-center gap-1.5 flex-wrap text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)] font-bold font-mono">${esc(x.sub_id)}</span>
              <span class="px-2 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-semibold">${esc(x.category_label)}</span>
              <span class="text-[var(--muted-foreground)]">${esc(x.parent_title || '')} • <strong class="text-[var(--foreground)]">${sorted.length}</strong> نصاً</span>
            </div>
            <h3 class="text-base sm:text-lg font-bold leading-snug m-0">${esc(x.title)}</h3>
          </div>
          <div class="flex items-center gap-2 shrink-0 self-end sm:self-start">
            <a href="#sharh/${esc(x.sub_id)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${esc(x.sub_id)}');return false;}" class="px-2.5 py-1.5 rounded-lg tint-primary border text-[var(--primary)] text-xs font-bold hover:opacity-90 transition shrink-0">الشرح الموحّد ←</a>
            <div class="card-actions-group">
              <button type="button" onclick="window.copyDeepLink && window.copyDeepLink('tatawwur/${esc(x.sub_id)}', 'تطور المسألة ${esc(x.sub_id)}')" class="card-action-icon" title="نسخ رابط الموضع" aria-label="نسخ رابط الموضع">🔗</button>
              <button type="button" id="twCopyBtn" class="card-action-icon" title="نسخ نص المسألة كاملاً" aria-label="نسخ نص المسألة">📋</button>
              <button type="button" id="twSuggestBtn" class="card-action-icon card-action-icon--note" title="إرسال ملاحظة على هذه المسألة" aria-label="إرسال ملاحظة">💬</button>
            </div>
          </div>
        </div>
        <div class="text-xs leading-relaxed text-[var(--muted-foreground)]"><strong class="text-[var(--foreground)]">موضعها:</strong> ${esc(x.mukhtasar_location)}</div>
      </div>

      <!-- Matn Box -->
      <blockquote class="rounded-xl tint-primary border p-3.5 sm:p-4 space-y-1.5 m-0">
        <div class="text-xs font-bold text-[var(--primary)]">نص عبارة ابن النجار الفتوحي (ت 972 هـ) في «مختصر التحرير»</div>
        <div class="matn-text text-sm sm:text-lg leading-relaxed font-semibold text-[var(--foreground)]">${esc(x.futuhi_matn)}</div>
      </blockquote>

      <!-- Mahall al-Niza -->
      <div class="rounded-xl border border-[var(--card-border)] bg-[var(--content)]/45 p-3.5 text-sm prose-ar leading-relaxed">
        <strong class="text-[var(--primary)]">تحرير محل النزاع:</strong> ${esc(x.mahall_niza)}
      </div>

      <!-- Unified Single-Row Scrollable Tabs for the Selected Issue -->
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

      <!-- Bottom Sequential Navigation -->
      <nav aria-label="التنقل بين مسائل التطور" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-4 mt-2 border-t border-[var(--card-border)]">
        ${prev ? `
          <button
            type="button"
            data-tw-nav-id="${esc(prev.id)}"
            class="w-full text-right px-4 py-3 rounded-xl bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] transition flex items-center gap-2.5 cursor-pointer"
          >
            <span class="text-base text-[var(--primary)] font-bold shrink-0" aria-hidden="true">→</span>
            <span class="min-w-0 flex-1">
              <span class="block text-[11px] font-semibold text-[var(--muted-foreground)]">المسألة السابقة (${esc(prev.id)})</span>
              <span class="block text-xs sm:text-sm font-bold text-[var(--foreground)] truncate">${esc(cleanTitle(prev.t))}</span>
            </span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}

        ${next ? `
          <button
            type="button"
            data-tw-nav-id="${esc(next.id)}"
            class="w-full text-left px-4 py-3 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-95 shadow-sm transition flex items-center justify-end gap-2.5 cursor-pointer"
          >
            <span class="min-w-0 flex-1 text-left">
              <span class="block text-[11px] font-semibold opacity-85">المسألة التالية (${esc(next.id)})</span>
              <span class="block text-xs sm:text-sm font-bold truncate">${esc(cleanTitle(next.t))}</span>
            </span>
            <span class="text-base font-bold shrink-0" aria-hidden="true">←</span>
          </button>
        ` : '<div class="hidden sm:block"></div>'}
      </nav>
    </div>`;
  }

  function frame() {
    const M = window.TATAWWUR_MANIFEST || [];
    const totalIssues = M.reduce((s, v) => s + v.items.length, 0);
    const totalEntries = M.reduce((s, v) => s + v.items.reduce((a, i) => a + (i.n || 0), 0), 0);
    root().innerHTML = `
      <!-- 1. Compact Header + Immediate Search, Volume Filter & Direct Jump -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base sm:text-lg font-bold flex flex-wrap items-center gap-2 m-0">
            <span>حادي عشر: تطور المسائل الأصولية عند الحنابلة</span>
            <span class="text-[11px] font-semibold px-2 py-0.5 rounded-full border border-amber-500/40 bg-amber-500/15 text-amber-800 dark:text-amber-200">نسخة تجريبية</span>
          </h2>
          <div class="flex flex-wrap items-center gap-1.5">
            <details class="sec-info-disclosure">
              <summary>ℹ️ منهج القسم ونبذة عنه</summary>
              <div class="sec-info-body prose-ar space-y-2">
                <p class="m-0">مصفوفة استقرائية تاريخية مقارنة على متن «مختصر التحرير» للفتوحي (ت 972 هـ): لكل مسألة أصولية جدول نصوص حرفية مرتبة زمنياً من الإمام أحمد (ت 241 هـ) إلى ابن المبرد (ت 909 هـ)، متبوعٌ بتحليل رباعي لتطور المسألة مستندٍ إلى النصوص المستخرجة.</p>
                <div class="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-[var(--foreground)]/90 leading-relaxed">
                  <strong>تنبيه للمراجعة العلمية:</strong> هذه نسخة تجريبية منقولة حرفياً من طبعات منصة «تراث»، وقد تبقى فيها بعض رموز الحواشي الرقمية المطبوعة أو التصحيفات النادرة في أصل الطبعة (مثل 140.2 و143.2). كما تقلّ المصادر المتقدمة في بعض مسائل المجلد السادس (مثل 133.4 و144.3 و141.4). نرحب بإرسال أي تصويب عبر تبويب «10. عن الموسوعة والتواصل».
                </div>
              </div>
            </details>

            <details class="sec-info-disclosure">
              <summary>📥 مجلدات PDF (${M.length})</summary>
              <div class="sec-info-body">
                <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                  ${M.map(v => `<a class="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--card)] text-xs font-semibold hover:border-[var(--primary)] transition flex items-center justify-between gap-2" href="./${encodeURI(v.pdf)}" target="_blank" rel="noopener" download><span>⬇ ${esc(v.label)}</span><span class="text-[11px] text-[var(--muted-foreground)]">${v.items.length} مسألة</span></a>`).join('')}
                </div>
              </div>
            </details>
          </div>
        </div>

        <!-- Immediate Top Search, Volume Filter & Direct Jump by Issue Number -->
        <div class="flex flex-col xl:flex-row xl:items-center gap-2.5">
          <div class="relative flex-1 min-w-0">
            <input
              id="twQ"
              type="search"
              aria-label="بحث في مسائل التطور الأصولي"
              placeholder="ابحث في عناوين أو أرقام المسائل الـ ${totalIssues}..."
              class="w-full px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs sm:text-sm text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
              value="${esc(st.q)}"
            />
          </div>
          <div class="flex items-center gap-2 flex-wrap">
            <select
              id="twVol"
              aria-label="تصفية حسب المجلد"
              class="px-2.5 py-2 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs font-semibold text-[var(--foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
            >
              <option value="0">كل المجلدات (${totalIssues})</option>
              ${M.map(v => `<option value="${v.vol}" ${st.vol === v.vol ? 'selected' : ''}>${esc(v.label)} (${v.items.length})</option>`).join('')}
            </select>

            <div class="flex items-center gap-1.5 bg-[var(--content)] border border-[var(--border)] rounded-lg px-2 py-1">
              <label for="twJumpInput" class="text-xs font-semibold text-[var(--muted-foreground)] whitespace-nowrap">مسألة رقم:</label>
              <input
                id="twJumpInput"
                type="text"
                inputmode="decimal"
                placeholder="16.1"
                class="w-16 sm:w-20 text-xs text-center rounded-md px-2 py-1 bg-[var(--card)] border border-[var(--border)] text-[var(--foreground)] placeholder:text-[var(--placeholder)] focus:outline-none focus:ring-2 focus:ring-[var(--primary)]"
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

        <div class="sec-stats-strip">
          <span><strong>${totalIssues}</strong> مسألة جزئية</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${totalEntries.toLocaleString('en-US')}</strong> نصاً موثقاً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>23</strong> مصدراً حنبلياً</span>
          <span class="sec-stats-dot">•</span>
          <span><strong>${M.length}</strong> مجلدات PDF</span>
        </div>
      </div>

      <!-- 2. Workspace: Desktop Sticky Sidebar + Smart Mobile/Desktop Issue Dropdown & Unified Detail Card -->
      <div class="grid lg:grid-cols-[21rem_1fr] gap-4 items-start">
        <aside class="hidden lg:block bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 space-y-2.5 lg:sticky lg:top-16 lg:max-h-[82vh] overflow-y-auto">
          <div class="text-xs font-bold text-[var(--primary)] pb-2 border-b border-[var(--card-border)]">فهرس مسائل التطور (${totalIssues})</div>
          <div id="twList">${listHtml()}</div>
        </aside>

        <div class="min-w-0 space-y-3">
          <!-- Smart Issue Selector Dropdown + Prev/Next Buttons -->
          <div id="twQuickNavBar" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3"></div>

          <!-- Active Issue Unified Detail Card -->
          <div id="twDetail" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 min-h-[12rem] text-sm text-[var(--muted-foreground)]">جارٍ تحميل المسألة…</div>
        </div>
      </div>`;

    const q = document.getElementById('twQ');
    const vsel = document.getElementById('twVol');
    const list = document.getElementById('twList');
    const jumpInp = document.getElementById('twJumpInput');
    const jumpBtn = document.getElementById('twJumpBtn');
    const resetBtn = document.getElementById('twResetBtn');

    const onFilterChange = () => {
      if (list) list.innerHTML = listHtml();
      renderQuickIssueSelectBar();
      syncResetBtn();
    };

    q.addEventListener('input', () => { st.q = q.value; onFilterChange(); });
    vsel.addEventListener('change', () => {
      st.vol = +vsel.value;
      onFilterChange();
      const groups = getFilteredGroups();
      if (groups.length && !groups.some(g => g.items.some(i => i.id === st.sel))) {
        openIssue(groups[0].items[0].id, false, false);
      }
    });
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
        st.q = '';
        st.vol = 0;
        q.value = '';
        vsel.value = '0';
        if (jumpInp) jumpInp.value = '';
        onFilterChange();
      });
    }
    if (list) {
      list.addEventListener('click', e => {
        const b = e.target.closest('[data-tw-id]');
        if (b) openIssue(b.getAttribute('data-tw-id'), false, true);
      });
    }

    renderQuickIssueSelectBar();
    syncResetBtn();

    if (st.sel) {
      openIssue(st.sel, true, false);
    } else if (M.length && M[0].items && M[0].items.length) {
      openIssue(M[0].items[0].id, true, false);
    }
  }

  function bindDetailEvents(d, x) {
    const sorted = x.entries.slice().sort((a, b) => a.order - b.order);
    const copyBtn = document.getElementById('twCopyBtn');
    if (copyBtn) copyBtn.addEventListener('click', () => copyIssueText(x, copyBtn));
    const sugBtn = document.getElementById('twSuggestBtn');
    if (sugBtn) sugBtn.addEventListener('click', () => openSuggestionForTatawwur(x));

    d.querySelectorAll('[data-tw-subtab]').forEach(tabBtn => {
      tabBtn.addEventListener('click', () => {
        const nextTab = tabBtn.getAttribute('data-tw-subtab') || 'texts';
        if (nextTab === st.subTab) return;
        st.subTab = nextTab;
        d.innerHTML = detailHtml(x);
        bindDetailEvents(d, x);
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

    d.querySelectorAll('[data-tw-nav-id]').forEach(btn => {
      btn.addEventListener('click', () => {
        const targetId = btn.getAttribute('data-tw-nav-id');
        if (targetId) openIssue(targetId, false, true);
      });
    });
  }

  function openIssue(id, noHash, doScroll) {
    const v = volOf(id);
    if (!v) return;
    st.sel = id;
    renderQuickIssueSelectBar();
    const d = document.getElementById('twDetail');
    if (!d) return;
    d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 min-h-[12rem] text-sm text-[var(--muted-foreground)]';
    d.textContent = 'جارٍ تحميل بيانات المجلد…';
    ensureVol(v.vol).then(() => {
      const x = (cache[v.vol] || []).find(i => i.sub_id === id);
      if (!x) {
        d.textContent = 'لم يُعثر على هذه المسألة.';
        return;
      }
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5';
      d.innerHTML = detailHtml(x);
      bindDetailEvents(d, x);
      const l = document.getElementById('twList');
      if (l) l.innerHTML = listHtml();
      renderQuickIssueSelectBar();
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + id);
      if (doScroll) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }).catch(() => {
      d.textContent = 'تعذّر تحميل بيانات هذا المجلد.';
    });
  }

  window.jumpToTatawwurIssue = jumpToTatawwurIssue;

  window.renderTatawwurTab = function () {
    const r = root();
    if (!r) return;
    if (r.dataset.ready) return;
    r.textContent = 'جارٍ تحميل الفهرس…';
    ensureManifest().then(() => {
      r.dataset.ready = '1';
      frame();
    }).catch(() => {
      r.textContent = 'تعذّر تحميل الفهرس.';
    });
  };

  window.openTatawwurFromHash = function (id) {
    st.sel = id || '';
    const r = root();
    if (!r) return;
    if (r.dataset.ready && window.TATAWWUR_MANIFEST) {
      if (st.sel) openIssue(st.sel, true, false);
      return;
    }
    window.renderTatawwurTab();
  };
})();
