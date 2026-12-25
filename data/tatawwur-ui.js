/* الحقل الحادي عشر: تطور المسائل الأصولية عند الحنابلة (نسخة تجريبية قيد المراجعة) */
(function () {
  'use strict';
  const V = '?v=20261225.1';
  const cache = {};
  const loading = {};
  const st = { vol: 0, q: '', sel: '' };
  window.TATAWWUR_REGISTER = function (n, arr) { cache[n] = arr; };

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
  const norm = s => String(s || '')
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

  function listHtml() {
    const M = window.TATAWWUR_MANIFEST || [];
    const q = norm(st.q.trim());
    let out = '';
    let matched = 0;
    M.forEach(v => {
      if (st.vol && st.vol !== v.vol) return;
      const its = v.items.filter(i => !q || norm(i.t + ' ' + i.c + ' ' + i.pt + ' ' + i.id).includes(q));
      if (!its.length) return;
      matched += its.length;
      out += `<div class="mb-3">
        <div class="text-xs font-bold text-[var(--primary)] mb-1.5 flex items-center justify-between gap-2">
          <span>${esc(v.label)}</span>
          <span class="text-[11px] font-normal text-[var(--muted-foreground)]">${its.length}</span>
        </div>
        <div class="space-y-1">` +
        its.map(i => {
          const active = i.id === st.sel;
          const cleanTitle = i.t.replace(/^المسألة \([^)]*\):\s*/, '');
          return `<button type="button" data-tw-id="${esc(i.id)}" class="w-full text-right px-2.5 py-1.5 rounded-lg border text-xs transition flex items-start justify-between gap-2 ${active ? 'border-[var(--primary)] bg-[var(--content)] font-semibold shadow-sm' : 'border-[var(--border)] hover:border-[var(--primary)] hover:bg-[var(--content)]/50'}">
            <span class="leading-relaxed"><span class="text-[var(--muted-foreground)] font-mono">${esc(i.id)}</span> ${esc(cleanTitle)}</span>
            <span class="shrink-0 text-[10px] px-1.5 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${i.n}</span>
          </button>`;
        }).join('') +
        '</div></div>';
    });
    if (!out) {
      return '<p class="text-xs text-[var(--muted-foreground)] py-4 text-center">لا توجد نتائج مطابقة لعبارة البحث.</p>';
    }
    return (q ? `<div class="text-[11px] text-[var(--muted-foreground)] mb-2 pb-1.5 border-b border-[var(--card-border)]">نتائج البحث: ${matched} مسألة</div>` : '') + out;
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

    const payload = lines.join('\n');
    const orig = btn.textContent;
    const ok = () => {
      btn.textContent = '✓ تم النسخ';
      setTimeout(() => { btn.textContent = orig; }, 1800);
    };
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

  function detailHtml(x) {
    const sorted = x.entries.slice().sort((a, b) => a.order - b.order);
    const rows = sorted.map((e, k) => `
      <tr class="align-top border-t border-[var(--card-border)] ${k % 2 ? 'bg-[var(--content)]/40' : ''}">
        <td class="p-2.5 text-xs text-center text-[var(--muted-foreground)] font-semibold whitespace-nowrap w-10">${k + 1}</td>
        <td class="p-2.5 text-xs min-w-[11rem] w-48 space-y-1 border-x border-[var(--card-border)]">
          <div class="font-bold text-[var(--primary)] leading-snug">${esc(e.book)}</div>
          <div class="text-[var(--foreground)]/80 leading-snug">${esc(e.author)}</div>
          <div class="inline-block text-[11px] px-1.5 py-0.5 rounded bg-[var(--content)] border border-[var(--card-border)] text-[var(--muted-foreground)]">${esc(e.citation)}</div>
        </td>
        <td class="p-3 text-sm prose-ar leading-loose" style="white-space:pre-wrap">${esc(e.verbatim_text)}</td>
      </tr>`).join('');
    const a = x.analysis || {};
    const ax = [
      ['1. تطور الصياغة والتحرير', a.tahrir_evolution],
      ['2. تطور الأقوال والروايات والتقاسيم', a.aqwal_evolution],
      ['3. الأثر والتأثير والمؤثرات', a.influences],
      ['4. خلاصة استقرار المذهب', a.madhhab_stability]
    ].map(p => `<div class="rounded-lg border border-[var(--card-border)] bg-[var(--content)]/30 p-3.5 space-y-1.5">
      <div class="text-xs font-bold text-[var(--primary)]">${p[0]}</div>
      <div class="text-sm prose-ar leading-relaxed" style="white-space:pre-wrap">${esc(p[1])}</div>
    </div>`).join('');

    return `<div class="space-y-4">
      <div class="border-b border-[var(--card-border)] pb-3 space-y-2">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <h3 class="text-base sm:text-lg font-bold leading-snug">${esc(x.title)}</h3>
          <div class="flex flex-wrap gap-1.5 shrink-0">
            <a href="#sharh/${esc(x.sub_id)}" onclick="if(typeof window.applyHashRoute==='function'){window.applyHashRoute('sharh/${esc(x.sub_id)}');return false;}" class="px-2.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs font-semibold hover:border-[var(--primary)] transition">↗ الشرح الموحّد</a>
            <button type="button" id="twCopyBtn" class="px-2.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--content)] text-xs font-semibold hover:border-[var(--primary)] transition">نسخ المسألة</button>
          </div>
        </div>
        <div class="text-xs text-[var(--muted-foreground)]">${esc(x.parent_title || '')} — ${esc(x.category_label)} • <strong class="text-[var(--foreground)]">${sorted.length}</strong> نصاً حرفياً موثقاً</div>
        <div class="text-xs leading-relaxed"><strong>موضعها:</strong> ${esc(x.mukhtasar_location)}</div>
      </div>

      <blockquote class="rounded-xl border border-[var(--primary)]/30 bg-[var(--content)] p-3.5 space-y-1">
        <div class="text-[11px] font-bold text-[var(--primary)]">نص عبارة ابن النجار الفتوحي (ت 972 هـ) في «مختصر التحرير»</div>
        <div class="text-sm sm:text-base prose-ar leading-relaxed font-semibold">${esc(x.futuhi_matn)}</div>
      </blockquote>

      <div class="rounded-lg border border-[var(--card-border)] p-3 text-sm prose-ar leading-relaxed">
        <strong class="text-[var(--primary)]">تحرير محل النزاع:</strong> ${esc(x.mahall_niza)}
      </div>

      <div class="space-y-2">
        <div class="text-sm font-bold text-[var(--primary)]">جدول النصوص الحنبلية المرتبة زمنياً</div>
        <div class="overflow-x-auto rounded-xl border border-[var(--border)]">
          <table class="w-full text-right border-collapse">
            <thead>
              <tr class="bg-[var(--content)] text-xs font-bold border-b border-[var(--border)]">
                <th class="p-2.5 text-center w-10">م</th>
                <th class="p-2.5 min-w-[11rem] w-48 border-x border-[var(--card-border)]">الكتاب / المؤلف / الموضع</th>
                <th class="p-2.5">النص الحرفي (مرتب زمنياً)</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </div>

      <div class="space-y-2 pt-1">
        <div class="text-sm font-bold text-[var(--primary)]">دراسة تطور المسألة (المحاور الأربعة)</div>
        <div class="grid gap-2.5">${ax}</div>
      </div>
    </div>`;
  }

  function frame() {
    const M = window.TATAWWUR_MANIFEST || [];
    const totalIssues = M.reduce((s, v) => s + v.items.length, 0);
    const totalEntries = M.reduce((s, v) => s + v.items.reduce((a, i) => a + (i.n || 0), 0), 0);
    root().innerHTML = `
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-6 space-y-3.5">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--card-border)] pb-3">
          <h2 class="text-base sm:text-lg font-bold flex flex-wrap items-center gap-2">
            <span>حادي عشر: تطور المسائل الأصولية عند الحنابلة</span>
            <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full border border-amber-500/40 bg-amber-500/15 text-amber-800 dark:text-amber-200">نسخة تجريبية قيد المراجعة</span>
          </h2>
          <div class="flex flex-wrap gap-1.5 text-[11px]">
            <span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] font-semibold">${totalIssues} مسألة جزئية</span>
            <span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] font-semibold">${totalEntries.toLocaleString('en-US')} نصاً موثقاً</span>
            <span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] font-semibold">23 مصدراً حنبلياً</span>
            <span class="px-2 py-0.5 rounded-md bg-[var(--content)] border border-[var(--card-border)] font-semibold">6 مجلدات PDF</span>
          </div>
        </div>
        <p class="text-xs sm:text-sm text-[var(--muted-foreground)] prose-ar m-0 leading-relaxed">
          مصفوفة استقرائية تاريخية مقارنة على متن «مختصر التحرير» للفتوحي (ت 972 هـ): لكل مسألة أصولية جدول نصوص حرفية مرتبة زمنياً من الإمام أحمد (ت 241 هـ) إلى ابن المبرد (ت 909 هـ)، متبوعٌ بتحليل رباعي لتطور المسألة مستندٍ إلى النصوص المستخرجة.
        </p>
        <div class="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-[var(--foreground)]/90 prose-ar leading-relaxed">
          <strong>تنبيه للمراجعة العلمية:</strong> هذه نسخة تجريبية منقولة حرفياً من طبعات منصة «تراث»، وقد تبقى فيها بعض رموز الحواشي الرقمية المطبوعة أو التصحيفات النادرة في أصل الطبعة (مثل 140.2 و143.2). كما تقلّ المصادر المتقدمة في بعض مسائل المجلد السادس (مثل 133.4 و144.3 و141.4). نرحب بإرسال أي تصويب عبر تبويب «10. الاقتراحات والملاحظات».
        </div>
        <div class="flex flex-wrap gap-2 pt-0.5">
          ${M.map(v => `<a class="px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--content)]/60 text-xs font-semibold hover:border-[var(--primary)] transition" href="./${encodeURI(v.pdf)}" target="_blank" rel="noopener" download>⬇ PDF ${esc(v.label)}</a>`).join('')}
        </div>
      </div>

      <div class="grid lg:grid-cols-[22rem_1fr] gap-4 items-start">
        <aside class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3 space-y-2.5 lg:sticky lg:top-4 lg:max-h-[82vh] overflow-y-auto">
          <input id="twQ" type="search" placeholder="بحث في عناوين أو أرقام المسائل…" class="w-full px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--content)]/40 text-sm focus:outline-none focus:border-[var(--primary)]" value="${esc(st.q)}">
          <select id="twVol" class="w-full px-2 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] text-xs focus:outline-none focus:border-[var(--primary)]">
            <option value="0">كل المجلدات (${totalIssues})</option>
            ${M.map(v => `<option value="${v.vol}" ${st.vol === v.vol ? 'selected' : ''}>${esc(v.label)} (${v.items.length})</option>`).join('')}
          </select>
          <div id="twList">${listHtml()}</div>
        </aside>
        <div id="twDetail" class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 sm:p-5 min-h-[12rem] text-sm text-[var(--muted-foreground)]">اختر مسألة من القائمة لعرض متنها وجدول النصوص الحنبلية المرتبة زمنياً ودراسة التطور.</div>
      </div>`;

    const q = document.getElementById('twQ');
    const vsel = document.getElementById('twVol');
    const list = document.getElementById('twList');
    q.addEventListener('input', () => { st.q = q.value; list.innerHTML = listHtml(); });
    vsel.addEventListener('change', () => { st.vol = +vsel.value; list.innerHTML = listHtml(); });
    list.addEventListener('click', e => {
      const b = e.target.closest('[data-tw-id]');
      if (b) openIssue(b.getAttribute('data-tw-id'), false, true);
    });
    if (st.sel) openIssue(st.sel, true, false);
  }

  function openIssue(id, noHash, doScroll) {
    const v = volOf(id);
    if (!v) return;
    st.sel = id;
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
      const copyBtn = document.getElementById('twCopyBtn');
      if (copyBtn) copyBtn.addEventListener('click', () => copyIssueText(x, copyBtn));
      const l = document.getElementById('twList');
      if (l) l.innerHTML = listHtml();
      if (!noHash && typeof window.updateUrlHash === 'function') window.updateUrlHash('tatawwur/' + id);
      if (doScroll) d.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }).catch(() => {
      d.textContent = 'تعذّر تحميل بيانات هذا المجلد.';
    });
  }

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
