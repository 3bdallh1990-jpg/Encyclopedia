/* الحقل الحادي عشر: تطور المسائل الأصولية عند الحنابلة (نسخة تجريبية قيد المراجعة) */
(function () {
  'use strict';
  const V = '?v=20261220.1';
  const cache = {}; const loading = {};
  const st = { vol: 0, q: '', sel: '' };
  window.TATAWWUR_REGISTER = function (n, arr) { cache[n] = arr; };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const norm = s => String(s || '').replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه');
  const root = () => document.getElementById('tatawwurRoot');
  function loadScript(src) {
    return new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s); });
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
  function volOf(id) { const M = window.TATAWWUR_MANIFEST || []; return M.find(v => v.items.some(i => i.id === id)); }

  function listHtml() {
    const M = window.TATAWWUR_MANIFEST; const q = norm(st.q.trim());
    let out = '';
    M.forEach(v => {
      if (st.vol && st.vol !== v.vol) return;
      const its = v.items.filter(i => !q || norm(i.t + ' ' + i.c + ' ' + i.pt + ' ' + i.id).includes(q));
      if (!its.length) return;
      out += `<div class="mb-3"><div class="text-xs font-bold text-[var(--primary)] mb-1">${esc(v.label)} <span class="text-[var(--muted-foreground)]">(${its.length})</span></div><div class="space-y-1">` +
        its.map(i => `<button type="button" data-tw-id="${esc(i.id)}" class="w-full text-right px-2.5 py-1.5 rounded-lg border text-xs ${i.id === st.sel ? 'border-[var(--primary)] bg-[var(--content)] font-semibold' : 'border-[var(--border)] hover:border-[var(--primary)]'}"><span class="text-[var(--muted-foreground)]">${esc(i.id)}</span> ${esc(i.t.replace(/^المسألة \([^)]*\):\s*/, ''))}</button>`).join('') + '</div></div>';
    });
    return out || '<p class="text-xs text-[var(--muted-foreground)]">لا نتائج مطابقة.</p>';
  }
  function detailHtml(x) {
    const rows = x.entries.slice().sort((a, b) => a.order - b.order).map((e, k) => `
      <tr class="align-top border-t border-[var(--border)]">
        <td class="p-2 text-xs whitespace-nowrap">${k + 1}</td>
        <td class="p-2 text-xs"><div class="font-semibold">${esc(e.book)}</div><div class="text-[var(--muted-foreground)]">${esc(e.author)}</div><div class="text-[var(--muted-foreground)]">${esc(e.citation)}</div></td>
        <td class="p-2 text-sm prose-ar" style="white-space:pre-wrap">${esc(e.verbatim_text)}</td></tr>`).join('');
    const a = x.analysis || {};
    const ax = [['تطور الصياغة والتحرير', a.tahrir_evolution], ['تطور الأقوال والروايات والتقاسيم', a.aqwal_evolution], ['الأثر والتأثير والمؤثرات', a.influences], ['خلاصة استقرار المذهب', a.madhhab_stability]]
      .map(p => `<div class="rounded-lg border border-[var(--border)] p-3"><div class="text-xs font-bold text-[var(--primary)] mb-1">${p[0]}</div><div class="text-sm prose-ar" style="white-space:pre-wrap">${esc(p[1])}</div></div>`).join('');
    return `<div class="space-y-3">
      <h3 class="text-base font-bold">${esc(x.title)}</h3>
      <div class="text-xs text-[var(--muted-foreground)]">${esc(x.parent_title || '')} — ${esc(x.category_label)}</div>
      <div class="text-xs"><strong>موضعها:</strong> ${esc(x.mukhtasar_location)}</div>
      <blockquote class="rounded-lg border border-[var(--border)] bg-[var(--content)] p-3 text-sm prose-ar">${esc(x.futuhi_matn)}</blockquote>
      <div class="text-sm prose-ar"><strong>تحرير محل النزاع:</strong> ${esc(x.mahall_niza)}</div>
      <div class="overflow-x-auto"><table class="w-full text-right border border-[var(--border)] rounded-lg"><thead><tr class="bg-[var(--content)] text-xs"><th class="p-2">م</th><th class="p-2">الكتاب / المؤلف / الموضع</th><th class="p-2">النص الحرفي (مرتب زمنياً)</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="grid gap-2">${ax}</div></div>`;
  }
  function frame() {
    const M = window.TATAWWUR_MANIFEST;
    root().innerHTML = `
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 space-y-3">
        <h2 class="text-base sm:text-lg font-bold">حادي عشر: تطور المسائل الأصولية عند الحنابلة <span class="text-xs font-semibold px-2 py-0.5 rounded bg-amber-100 text-amber-800">نسخة تجريبية قيد المراجعة</span></h2>
        <p class="text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0">مصفوفة استقرائية تاريخية مقارنة على متن «مختصر التحرير» للفتوحي: 502 مسألة جزئية، لكل منها جدول نصوص حرفية مرتبة زمنياً من الإمام أحمد (ت 241 هـ) إلى ابن المبرد (ت 909 هـ) مع تحليل رباعي لتطور المسألة مبني على النصوص المستخرجة. وهي نسخة تجريبية قيد المراجعة العلمية.</p>
        <div class="flex flex-wrap gap-2">${M.map(v => `<a class="px-2.5 py-1 rounded-lg border border-[var(--border)] text-xs hover:border-[var(--primary)]" href="./${encodeURI(v.pdf)}" target="_blank" rel="noopener" download>⬇ PDF ${esc(v.label.split(':')[0])}</a>`).join('')}</div>
      </div>
      <div class="grid lg:grid-cols-[22rem_1fr] gap-4">
        <aside class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 space-y-2 lg:max-h-[80vh] overflow-y-auto">
          <input id="twQ" type="search" placeholder="بحث في عناوين المسائل…" class="w-full px-3 py-1.5 rounded-lg border border-[var(--border)] bg-transparent text-sm" value="${esc(st.q)}">
          <select id="twVol" class="w-full px-2 py-1.5 rounded-lg border border-[var(--border)] bg-transparent text-xs"><option value="0">كل المجلدات</option>${M.map(v => `<option value="${v.vol}" ${st.vol === v.vol ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select>
          <div id="twList">${listHtml()}</div>
        </aside>
        <div id="twDetail" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 min-h-[10rem] text-sm text-[var(--muted-foreground)]">اختر مسألة من القائمة.</div>
      </div>`;
    const q = document.getElementById('twQ'), vsel = document.getElementById('twVol'), list = document.getElementById('twList');
    q.addEventListener('input', () => { st.q = q.value; list.innerHTML = listHtml(); });
    vsel.addEventListener('change', () => { st.vol = +vsel.value; list.innerHTML = listHtml(); });
    list.addEventListener('click', e => { const b = e.target.closest('[data-tw-id]'); if (b) openIssue(b.getAttribute('data-tw-id')); });
    if (st.sel) openIssue(st.sel, true);
  }
  function openIssue(id, noHash) {
    const v = volOf(id); if (!v) return;
    st.sel = id;
    const d = document.getElementById('twDetail');
    d.textContent = 'جارٍ التحميل…';
    ensureVol(v.vol).then(() => {
      const x = (cache[v.vol] || []).find(i => i.sub_id === id);
      if (!x) return;
      d.className = 'bg-[var(--card)] border border-[var(--border)] rounded-xl p-4';
      d.innerHTML = detailHtml(x);
      const l = document.getElementById('twList'); if (l) l.innerHTML = listHtml();
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + id);
      d.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }).catch(() => { d.textContent = 'تعذّر تحميل بيانات هذا المجلد.'; });
  }
  window.renderTatawwurTab = function () {
    const r = root(); if (!r) return;
    if (r.dataset.ready) return;
    r.textContent = 'جارٍ تحميل الفهرس…';
    ensureManifest().then(() => { r.dataset.ready = '1'; frame(); }).catch(() => { r.textContent = 'تعذّر تحميل الفهرس.'; });
  };
  window.openTatawwurFromHash = function (id) {
    st.sel = id || '';
    const r = root(); if (r) { delete r.dataset.ready; }
    window.renderTatawwurTab();
  };
})();
