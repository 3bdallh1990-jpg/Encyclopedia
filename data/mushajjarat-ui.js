/* ==========================================================================
 * أولاً: مشجّرات «مختصر التحرير» التفاعلية (Interactive Hierarchical Mindmaps)
 * نظام تشجير أصولي بصري تفاعلي مبني على التسلسل الصافي [1]–[810] والتبويب الحرفي والدموجات الموحّدة:
 * - تفرّع هرمي واضح (متن مختصر التحرير -> مقدمة مبادئ الأصول + الأقسام الـ 12 -> الفصول الـ 105 -> المجموعات الموحّدة والمسائل [1]–[810] مع 2,227 فرعاً)
 * - منحنيات بيزييه (SVG Cubic Bezier) ملونة حسب كل باب وفصل
 * - طيّ وتوسيع الفروع، تكبير وتصغير وتحريك سلس (Zoom & Pan + Pinch)، وبحث فوري داخل المشجرة
 * - ربط مباشر لكل مسألة ومجموعة موحّدة بـ «الشرح الكبير على مختصر التحرير» و«الشروح التسعة» و«تطور المسائل الأصولية»
 * ========================================================================== */
(function () {
  'use strict';

  const SECTION_PALETTE = [
    '#0f766e',
    '#347E78',
    '#0284c7',
    '#d97706',
    '#059669',
    '#e11d48',
    '#4f46e5',
    '#0891b2',
    '#c2410c',
    '#2563eb',
    '#0d9488',
    '#7c3aed',
    '#b45309'
  ];

  const mjState = {
    initialized: false,
    chapterKey: 'all',
    orientation: 'rtl',
    fullscreen: false,
    query: '',
    scale: 0.9,
    tx: 24,
    ty: 24,
    collapsed: new Set(),
    selectedNodeId: null,
    matchNodeIds: new Set(),
    matchList: [],
    matchCursor: 0,
    currentTree: null,
    nodeIndex: new Map(),
    parentIndex: new Map(),
    edgesRaf: null,
    resizeObserver: null
  };

  /* -------------------- Helpers -------------------- */

  function esc(str) {
    if (typeof window.escapeHtml === 'function') return window.escapeHtml(String(str ?? ''));
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normAr(str) {
    if (typeof window.normalizeArabicForSearch === 'function') {
      return window.normalizeArabicForSearch(String(str ?? ''));
    }
    return String(str ?? '')
      .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/ة/g, 'ه')
      .replace(/ى/g, 'ي')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  function clamp(val, min, max) {
    return Math.max(min, Math.min(max, val));
  }

  function arCount(n, singularGen, singleLabel, dualLabel, pluralLabel, accSingular) {
    const num = Number(n || 0);
    const formatted = num.toLocaleString('en-US');
    if (num === 1) return singleLabel;
    if (num === 2) return dualLabel;
    const mod100 = num % 100;
    if (mod100 >= 3 && mod100 <= 10) return `${formatted} ${pluralLabel}`;
    if (mod100 >= 11 && mod100 <= 99) return `${formatted} ${accSingular}`;
    return `${formatted} ${singularGen}`;
  }

  function fmtChapters(n) {
    return arCount(n, 'فصل', 'فصل واحد', 'فصلان', 'فصول', 'فصلاً');
  }

  function fmtIssues(n) {
    return arCount(n, 'مسألة', 'مسألة واحدة', 'مسألتان', 'مسائل', 'مسألة');
  }

  function fmtBranches(n) {
    return arCount(n, 'فرع', 'فرع واحد', 'فرعان', 'فروع', 'فرعاً');
  }

  function fmtGroups(n) {
    return arCount(n, 'مجموعة موحّدة', 'مجموعة موحّدة واحدة', 'مجموعتان موحّدتان', 'مجموعات موحّدة', 'مجموعة موحّدة');
  }

  function fmtAxes(n) {
    return arCount(n, 'محور', 'محور واحد', 'محوران', 'محاور', 'محوراً');
  }

  function fmtUnits(n) {
    return arCount(n, 'وحدة', 'وحدة واحدة', 'وحدتان', 'وحدات', 'وحدة');
  }

  function getBooksManifest() {
    const m = window.MUTAIRI_810_MANIFEST;
    return (m && Array.isArray(m.books)) ? m.books : [];
  }

  function getIssueGroupsIndex() {
    const raw = window.ISSUE_GROUPS_MAP;
    const groups = (raw && Array.isArray(raw.groups))
      ? raw.groups.filter(g => g && g.status === 'active' && Array.isArray(g.issue_numbers) && g.issue_numbers.length > 0)
      : [];
    const byIssue = new Map();
    const byId = new Map();
    for (const g of groups) {
      byId.set(g.group_id, g);
      for (const n of g.issue_numbers) {
        byIssue.set(Number(n), g);
      }
    }
    return { groups, byIssue, byId };
  }

  function countBookUnifiedStats(bookObj, groupsIdx) {
    const chaps = Array.isArray(bookObj && bookObj.chapters) ? bookObj.chapters : [];
    const seenGroups = new Set();
    let unitCount = 0;
    for (const ch of chaps) {
      const seenInCh = new Set();
      for (const iss of (ch.issues || [])) {
        const num = Number(iss.issue_number);
        const grp = groupsIdx.byIssue.get(num);
        if (grp) {
          seenGroups.add(grp.group_id);
          if (!seenInCh.has(grp.group_id)) {
            seenInCh.add(grp.group_id);
            unitCount++;
          }
        } else {
          unitCount++;
        }
      }
    }
    return { groupCount: seenGroups.size, unitCount };
  }

  function getChapterDefs() {
    const books = getBooksManifest();
    const groupsIdx = getIssueGroupsIndex();
    const totalIssues = books.reduce((s, b) => s + Number(b.issue_count || 0), 0) || 810;
    const totalChapters = books.reduce((s, b) => s + ((b.chapters && b.chapters.length) || 0), 0) || 105;
    const totalBranches = books.reduce((s, b) => s + (b.chapters || []).reduce((cs, ch) => cs + (ch.issues || []).reduce((is, x) => is + Number(x.sub_items_count || 0), 0), 0), 0);
    const totalGroups = groupsIdx.groups.length;

    const BOOK_ORD_AR = [
      '', 'القسم الأول', 'القسم الثاني', 'القسم الثالث', 'القسم الرابع',
      'القسم الخامس', 'القسم السادس', 'القسم السابع', 'القسم الثامن',
      'القسم التاسع', 'القسم العاشر', 'القسم الحادي عشر', 'القسم الثاني عشر'
    ];
    let totalUnits = 0;
    const bookDefs = [];

    books.forEach((b, idx) => {
      const bi = Number(b.book_index || idx + 1);
      const isIntroBook = bi === 1 && String(b.book_or_bab || '').includes('مبادئ علم أصول الفقه');
      const chCount = (b.chapters || []).length;
      const issCount = Number(b.issue_count || 0);
      const brCount = (b.chapters || []).reduce((cs, ch) => cs + (ch.issues || []).reduce((is, x) => is + Number(x.sub_items_count || 0), 0), 0);
      const uStats = countBookUnifiedStats(b, groupsIdx);
      totalUnits += uStats.unitCount;

      const ordLabel = isIntroBook
        ? 'مقدمة'
        : (BOOK_ORD_AR[bi - 1] || `القسم ${bi - 1}`);
      const displayTitle = isIntroBook
        ? 'مقدمة (مبادئ علم أصول الفقه)'
        : b.book_or_bab;
      const pillLabel = isIntroBook
        ? 'مقدمة (مبادئ علم أصول الفقه)'
        : b.book_or_bab;
      const subSummary = `${fmtChapters(chCount)} • ${fmtIssues(issCount)}` + (uStats.groupCount > 0 ? ` • ${fmtGroups(uStats.groupCount)}` : '');

      bookDefs.push({
        key: `book_${bi}`,
        shortLabel: pillLabel,
        num: ordLabel,
        title: displayTitle,
        subtitle: subSummary,
        isIntroBook,
        accent: SECTION_PALETTE[idx % SECTION_PALETTE.length],
        bookIndex: bi,
        bookObj: b,
        issueCount: issCount,
        chapterCount: chCount,
        branchCount: brCount,
        groupCount: uStats.groupCount,
        unitCount: uStats.unitCount
      });
    });

    const defs = [{
      key: 'all',
      shortLabel: 'المشجرة الجامعة',
      num: 'المتن كاملاً',
      title: 'متن «مختصر التحرير» لابن النجار الفتوحي',
      subtitle: 'المشجرة الأصولية الجامعة لمقدمة مبادئ الأصول والأقسام الاثني عشر والفصول المئة والخمسة (محدّثة بالدموجات الموحّدة)',
      accent: '#347E78',
      bookIndex: null,
      issueCount: totalIssues,
      chapterCount: totalChapters,
      branchCount: totalBranches,
      groupCount: totalGroups,
      unitCount: totalUnits
    }].concat(bookDefs);

    return defs;
  }

  function buildBookSectionNodes(bookObj, accentBase, baseBreadcrumb, baseLevel) {
    const chaps = Array.isArray(bookObj.chapters) ? bookObj.chapters : [];
    const bi = Number(bookObj.book_index || 1);
    const groupsIdx = getIssueGroupsIndex();

    return chaps.map((ch, cIdx) => {
      const accent = chaps.length > 1
        ? SECTION_PALETTE[(bi + cIdx) % SECTION_PALETTE.length]
        : accentBase;
      const secBread = [...baseBreadcrumb, ch.chapter_or_fasl];
      const issues = Array.isArray(ch.issues) ? ch.issues : [];
      const issByNum = new Map(issues.map(x => [Number(x.issue_number), x]));
      const renderedGroups = new Set();
      const childNodes = [];
      let chGroupCount = 0;

      for (const iss of issues) {
        const num = Number(iss.issue_number);
        const grp = groupsIdx.byIssue.get(num);

        if (grp) {
          if (renderedGroups.has(grp.group_id)) continue;
          renderedGroups.add(grp.group_id);
          chGroupCount++;

          const memberNumsInCh = (grp.issue_numbers || []).map(Number).filter(n => issByNum.has(n));
          const axesList = Array.isArray(grp.axes) ? grp.axes : [];
          const axisByIssue = new Map();
          axesList.forEach(ax => {
            (ax.issues || []).forEach(n => axisByIssue.set(Number(n), ax));
          });

          const groupBread = [...secBread, grp.title];
          const memberNodes = memberNumsInCh.map(mNum => {
            const mIss = issByNum.get(mNum);
            const ax = axisByIssue.get(mNum);
            const axLabel = ax ? `المحور ${ax.axis_index}: ${ax.title}` : '';
            const mBread = ax ? [...groupBread, axLabel, mIss.title || `مسألة ${mNum}`] : [...groupBread, mIss.title || `مسألة ${mNum}`];
            return {
              id: `iss_${mNum}`,
              type: 'issue',
              level: baseLevel + 2,
              accent,
              issueId: mNum,
              badge: `[${mNum}]`,
              axisTag: ax ? `المحور ${ax.axis_index}` : '',
              pageBadge: '',
              title: mIss.title || mIss.mutairi_marginal_title || `مسألة ${mNum}`,
              fullTitle: mIss.title || '',
              marginal: mIss.mutairi_marginal_title || '',
              branchCount: Number(mIss.sub_items_count || 0),
              status: mIss.sharh_status || 'complete',
              matn: axLabel
                ? `${axLabel}${mIss.mutairi_marginal_title ? ` • العنوان الجانبي: ${mIss.mutairi_marginal_title}` : ''}`
                : (mIss.mutairi_marginal_title ? `العنوان الجانبي: ${mIss.mutairi_marginal_title}` : ''),
              breadcrumb: mBread,
              children: []
            };
          });

          const grpBranchTotal = memberNodes.reduce((s, n) => s + (n.branchCount || 0), 0);
          childNodes.push({
            id: `grp_${grp.group_id}`,
            type: 'group',
            level: baseLevel + 1,
            accent,
            issueId: String(grp.primary_key || grp.primary_issue || memberNumsInCh[0] || num),
            groupId: grp.group_id,
            badge: grp.display_range || `[${memberNumsInCh[0]}–${memberNumsInCh[memberNumsInCh.length - 1]}]`,
            axesCount: axesList.length,
            issueCount: memberNodes.length,
            memberIssues: memberNumsInCh,
            title: grp.short_title || grp.title,
            fullTitle: grp.title,
            marginal: grp.mutairi_marginal_title || '',
            branchCount: grpBranchTotal,
            status: 'complete',
            matn: `مسألة موحّدة تضم ${fmtIssues(memberNodes.length)} في ${fmtAxes(axesList.length)} (${grp.display_range || ''}) — انقر (+) لاستعراض المسائل المدمجة`,
            breadcrumb: groupBread,
            children: memberNodes
          });
        } else {
          const brCnt = Number(iss.sub_items_count || 0);
          childNodes.push({
            id: `iss_${num}`,
            type: 'issue',
            level: baseLevel + 1,
            accent,
            issueId: num,
            badge: `[${num}]`,
            pageBadge: '',
            title: iss.title || iss.mutairi_marginal_title || `مسألة ${num}`,
            fullTitle: iss.title || '',
            marginal: iss.mutairi_marginal_title || '',
            branchCount: brCnt,
            status: iss.sharh_status || 'complete',
            matn: iss.mutairi_marginal_title ? `العنوان الجانبي: ${iss.mutairi_marginal_title}` : '',
            breadcrumb: [...secBread, iss.title || `مسألة ${num}`],
            children: []
          });
        }
      }

      const brTotal = issues.reduce((s, x) => s + Number(x.sub_items_count || 0), 0);
      return {
        id: `sec_b${bi}_c${cIdx + 1}`,
        type: 'section',
        level: baseLevel,
        accent,
        tag: chGroupCount > 0 ? `${fmtUnits(childNodes.length)} (${fmtGroups(chGroupCount)})` : '',
        title: ch.chapter_or_fasl,
        issueCount: issues.length,
        unitCount: childNodes.length,
        groupCount: chGroupCount,
        branchCount: brTotal,
        chapterKey: `book_${bi}`,
        breadcrumb: secBread,
        children: childNodes
      };
    });
  }

  function buildTree(chapterKey) {
    const defs = getChapterDefs();
    const def = defs.find(c => c.key === chapterKey) || defs[0];

    if (def.key === 'all') {
      const chapNodes = defs.slice(1).map(bDef => {
        const breadLabel = bDef.isIntroBook ? bDef.title : `${bDef.num}: ${bDef.title}`;
        const chapBread = [def.title, breadLabel];
        const secNodes = buildBookSectionNodes(bDef.bookObj, bDef.accent, chapBread, 2);
        return {
          id: `chap_${bDef.key}`,
          type: 'chapter',
          level: 1,
          accent: bDef.accent,
          tag: bDef.num,
          title: bDef.title,
          shortLabel: bDef.shortLabel,
          subtitle: bDef.subtitle,
          isIntroBook: bDef.isIntroBook,
          chapterKey: bDef.key,
          issueCount: bDef.issueCount,
          chapterCount: bDef.chapterCount,
          branchCount: bDef.branchCount,
          groupCount: bDef.groupCount,
          unitCount: bDef.unitCount,
          breadcrumb: chapBread,
          children: secNodes
        };
      });

      return {
        id: 'root_all',
        type: 'root',
        level: 0,
        accent: def.accent,
        kicker: 'المشجرة الأصولية الجامعة',
        title: def.title,
        subtitle: def.subtitle,
        chapterCount: def.chapterCount,
        issueCount: def.issueCount,
        branchCount: def.branchCount,
        groupCount: def.groupCount,
        unitCount: def.unitCount,
        breadcrumb: [def.title],
        children: chapNodes
      };
    }

    const rootBreadLabel = def.isIntroBook ? def.title : `${def.num}: ${def.title}`;
    const secNodes = buildBookSectionNodes(def.bookObj, def.accent, ['متن «مختصر التحرير»', rootBreadLabel], 1);
    return {
      id: `root_${def.key}`,
      type: 'root',
      level: 0,
      accent: def.accent,
      kicker: def.num,
      title: def.title,
      subtitle: def.subtitle,
      isIntroBook: def.isIntroBook,
      chapterKey: def.key,
      chapterCount: def.chapterCount,
      issueCount: def.issueCount,
      branchCount: def.branchCount,
      groupCount: def.groupCount,
      unitCount: def.unitCount,
      breadcrumb: ['متن «مختصر التحرير»', rootBreadLabel],
      children: secNodes
    };
  }

  function indexTree(root) {
    mjState.nodeIndex.clear();
    mjState.parentIndex.clear();
    function walk(node, parentId) {
      mjState.nodeIndex.set(node.id, node);
      if (parentId) mjState.parentIndex.set(node.id, parentId);
      if (Array.isArray(node.children)) {
        node.children.forEach(ch => walk(ch, node.id));
      }
    }
    walk(root, null);
  }

  function applyDefaultCollapseDepth(root, maxExpandedLevel) {
    mjState.collapsed.clear();
    function walk(node) {
      if (Array.isArray(node.children) && node.children.length > 0) {
        if (node.level >= maxExpandedLevel) {
          mjState.collapsed.add(node.id);
        }
        node.children.forEach(walk);
      }
    }
    walk(root);
  }

  function getAncestorIds(nodeId) {
    const out = new Set();
    let cur = nodeId;
    while (cur) {
      out.add(cur);
      cur = mjState.parentIndex.get(cur) || null;
    }
    return out;
  }

  /* -------------------- Search Inside Active Tree -------------------- */

  function toAsciiDigitsLocal(str) {
    if (typeof window.toAsciiDigits === 'function') return window.toAsciiDigits(String(str ?? ''));
    return String(str ?? '')
      .replace(/[\u0660-\u0669]/g, ch => String(ch.charCodeAt(0) - 0x0660))
      .replace(/[\u06F0-\u06F9]/g, ch => String(ch.charCodeAt(0) - 0x06F0));
  }

  function parseIssueNumQuery(raw) {
    const s = toAsciiDigitsLocal(String(raw ?? '')).trim();
    if (!s) return null;
    const m =
      s.match(/^#?\s*(\d{1,3})$/) ||
      s.match(/^\[\s*(\d{1,3})\s*\]$/) ||
      s.match(/^(?:مسألة|مساله|م)\s*[:#\[\-]?\s*(\d{1,3})\s*\]?$/);
    if (!m) return null;
    const num = parseInt(m[1], 10);
    return Number.isFinite(num) && num >= 1 && num <= 810 ? num : null;
  }

  function runTreeSearch(rawQuery) {
    mjState.query = String(rawQuery || '');
    mjState.matchNodeIds.clear();
    mjState.matchList = [];
    mjState.matchCursor = 0;

    const parsedIssueNum = parseIssueNumQuery(mjState.query);
    const qNorm = normAr(mjState.query);
    if ((!qNorm || (qNorm.length < 2 && parsedIssueNum === null)) || !mjState.currentTree) {
      renderTreeCanvasOnly();
      updateSearchStatus();
      return;
    }

    function walk(node) {
      let descendantMatched = false;
      if (Array.isArray(node.children)) {
        for (const ch of node.children) {
          if (walk(ch)) descendantMatched = true;
        }
      }
      let selfMatch = false;
      if (parsedIssueNum !== null) {
        selfMatch = node.type === 'issue' && Number(node.issueId) === parsedIssueNum;
      } else {
        const hay = normAr(`${node.badge || ''} ${node.tag || ''} ${node.title || ''} ${node.fullTitle || ''} ${node.subtitle || ''} ${node.matn || ''}`);
        selfMatch = hay.includes(qNorm);
      }
      if (selfMatch) {
        mjState.matchNodeIds.add(node.id);
        mjState.matchList.push(node.id);
      }
      if (descendantMatched) {
        mjState.collapsed.delete(node.id);
      }
      return selfMatch || descendantMatched;
    }

    walk(mjState.currentTree);
    renderTreeCanvasOnly();
    updateSearchStatus();

    if (mjState.matchList.length > 0) {
      mjState.selectedNodeId = mjState.matchList[0];
      renderInspector();
      requestAnimationFrame(() => panToNode(mjState.matchList[0]));
    }
  }

  function updateSearchStatus() {
    const el = document.getElementById('mjSearchCount');
    const clearBtn = document.getElementById('mjSearchClearBtn');
    const q = mjState.query.trim();
    const parsedIssueNum = parseIssueNumQuery(q);
    if (clearBtn) clearBtn.classList.toggle('hidden', !q);
    if (!el) return;
    if (q.length < 2 && parsedIssueNum === null) {
      el.classList.add('hidden');
      el.textContent = '';
      return;
    }
    el.classList.remove('hidden');
    if (mjState.matchList.length === 0) {
      el.textContent = 'لا نتائج';
    } else {
      el.textContent = `${mjState.matchCursor + 1} / ${mjState.matchList.length}`;
    }
  }

  /* -------------------- Node & Tree HTML Rendering -------------------- */

  function renderNodeCardHtml(node) {
    const isSelected = mjState.selectedNodeId === node.id;
    const isMatch = mjState.matchNodeIds.has(node.id);
    const hasChildren = Array.isArray(node.children) && node.children.length > 0;
    const isCollapsed = hasChildren && mjState.collapsed.has(node.id);
    const clsExtra = `${isSelected ? ' is-selected' : ''}${isMatch ? ' is-match' : ''}`;
    const accentStyle = `--mj-accent:${node.accent || '#347E78'}`;

    const toggleHtml = hasChildren
      ? `<button
           type="button"
           class="mj-toggle-btn${isCollapsed ? ' is-collapsed' : ''}"
           data-mj-toggle="${esc(node.id)}"
           aria-label="${isCollapsed ? 'توسيع الفرع' : 'طيّ الفرع'}"
           aria-expanded="${isCollapsed ? 'false' : 'true'}"
           title="${isCollapsed ? `توسيع (${node.children.length})` : 'طيّ الفرع'}"
         >${isCollapsed ? `+${node.children.length}` : '−'}</button>`
      : '';

    let cardHtml = '';

    if (node.type === 'root') {
      cardHtml = `
        <div class="mj-card mj-card--root${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-root-kicker">${esc(node.kicker || 'مختصر التحرير')}</div>
          <div class="mj-root-title">${esc(node.title)}</div>
          ${node.subtitle ? `<div class="text-[11px] text-[var(--muted-foreground)] mt-1 leading-relaxed">${esc(node.subtitle)}</div>` : ''}
          <div class="mj-root-meta">
            ${node.chapterCount ? `<span class="mj-root-pill">${fmtChapters(node.chapterCount)}</span>` : ''}
            ${node.groupCount ? `<span class="mj-root-pill">${fmtGroups(node.groupCount)}</span>` : ''}
            <span class="mj-root-pill">${fmtIssues(node.issueCount)}</span>
            ${node.branchCount ? `<span class="mj-root-pill">${fmtBranches(node.branchCount)}</span>` : ''}
          </div>
        </div>
      `;
    } else if (node.type === 'chapter') {
      cardHtml = `
        <div class="mj-card mj-card--section${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-sec-head">
            <span class="mj-sec-tag">${esc(node.tag)}</span>
            <span class="mj-sec-count">${fmtChapters(node.chapterCount)} • ${fmtIssues(node.issueCount)}</span>
          </div>
          <div class="mj-sec-title">${esc(node.shortLabel || node.title)}</div>
          ${node.groupCount ? `<div class="text-[10px] font-semibold text-[var(--muted-foreground)] mt-1">${fmtUnits(node.unitCount)} (${fmtGroups(node.groupCount)})</div>` : ''}
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-focus-chapter="${esc(node.chapterKey)}" title="إفراد مشجرة هذا القسم">إفراد المشجرة ←</button>
          </div>
        </div>
      `;
    } else if (node.type === 'section') {
      cardHtml = `
        <div class="mj-card mj-card--section${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-sec-head">
            <span class="mj-sec-tag">${esc(node.tag || fmtUnits(node.unitCount || node.issueCount))}</span>
            <span class="mj-sec-count">${fmtIssues(node.issueCount)}</span>
          </div>
          <div class="mj-sec-title">${esc(node.title)}</div>
        </div>
      `;
    } else if (node.type === 'group') {
      const axBadge = node.axesCount ? `<span class="mj-sec-count">${fmtAxes(node.axesCount)} • ${fmtIssues(node.issueCount)}</span>` : `<span class="mj-sec-count">${fmtIssues(node.issueCount)}</span>`;
      cardHtml = `
        <div class="mj-card mj-card--issue mj-card--group${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-issue-top">
            <span class="mj-num-badge">موحّدة ${esc(node.badge)}</span>
            ${axBadge}
          </div>
          <div class="mj-issue-title">${esc(node.title)}</div>
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-jump-sharh="${esc(node.issueId)}" title="فتح في الشرح الكبير على مختصر التحرير">الشرح الكبير ←</button>
            <button type="button" class="mj-mini-link mj-mini-link--shuruh" data-mj-jump-shuruh="${esc(node.issueId)}" title="فتح في الشروح التسعة">التسعة ←</button>
            <button type="button" class="mj-mini-link" data-mj-jump-tatawwur="${esc(node.issueId)}" title="فتح في تطور المسائل">التطور ←</button>
          </div>
        </div>
      `;
    } else {
      const brBadge = node.axisTag
        ? `<span class="mj-sec-count">${esc(node.axisTag)}</span>`
        : (node.branchCount
          ? `<span class="mj-sec-count">${fmtBranches(node.branchCount)}</span>`
          : (node.pageBadge ? `<span class="mj-sec-count">${esc(node.pageBadge)}</span>` : ''));
      cardHtml = `
        <div class="mj-card mj-card--issue${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-issue-top">
            <span class="mj-num-badge">${esc(node.badge)}</span>
            ${brBadge}
          </div>
          <div class="mj-issue-title">${esc(node.title)}</div>
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-jump-sharh="${esc(node.issueId)}" title="فتح في الشرح الكبير على مختصر التحرير">الشرح الكبير ←</button>
            <button type="button" class="mj-mini-link mj-mini-link--shuruh" data-mj-jump-shuruh="${esc(node.issueId)}" title="فتح في الشروح التسعة">التسعة ←</button>
            <button type="button" class="mj-mini-link" data-mj-jump-tatawwur="${esc(node.issueId)}" title="فتح في تطور المسائل">التطور ←</button>
          </div>
        </div>
      `;
    }

    return `<div class="mj-node-wrap" style="${accentStyle}">${cardHtml}${toggleHtml}</div>`;
  }

  function renderBranchHtml(node) {
    const hasChildren = Array.isArray(node.children) && node.children.length > 0;
    const isCollapsed = hasChildren && mjState.collapsed.has(node.id);
    const childrenHtml = (hasChildren && !isCollapsed)
      ? `<div class="mj-children">${node.children.map(renderBranchHtml).join('')}</div>`
      : '';
    return `
      <div class="mj-branch" data-branch-id="${esc(node.id)}" data-level="${node.level}">
        ${renderNodeCardHtml(node)}
        ${childrenHtml}
      </div>
    `;
  }

  /* -------------------- SVG Smooth Cubic-Bezier Edge Renderer -------------------- */

  function scheduleDrawEdges() {
    if (mjState.edgesRaf) cancelAnimationFrame(mjState.edgesRaf);
    mjState.edgesRaf = requestAnimationFrame(() => {
      mjState.edgesRaf = null;
      drawEdges();
    });
  }

  function drawEdges() {
    const stage = document.getElementById('mjStage');
    const treeRoot = document.getElementById('mjTreeRoot');
    const svg = document.getElementById('mjEdgesSvg');
    if (!stage || !treeRoot || !svg) return;

    const stageRect = stage.getBoundingClientRect();
    const scale = mjState.scale || 1;
    if (stageRect.width === 0 || stageRect.height === 0) return;

    const unscaledW = Math.max(1, Math.ceil(treeRoot.offsetWidth + 112));
    const unscaledH = Math.max(1, Math.ceil(treeRoot.offsetHeight + 88));
    svg.setAttribute('width', String(unscaledW));
    svg.setAttribute('height', String(unscaledH));
    svg.setAttribute('viewBox', `0 0 ${unscaledW} ${unscaledH}`);

    const selectedChain = mjState.selectedNodeId ? getAncestorIds(mjState.selectedNodeId) : null;
    const isVert = mjState.orientation === 'vertical';
    const parts = [];

    const branches = stage.querySelectorAll('.mj-branch');
    for (let i = 0; i < branches.length; i++) {
      const br = branches[i];
      const childrenWrap = br.querySelector(':scope > .mj-children');
      if (!childrenWrap) continue;
      const parentCard = br.querySelector(':scope > .mj-node-wrap > .mj-card');
      if (!parentCard) continue;

      const pRect = parentCard.getBoundingClientRect();
      const px = isVert
        ? (pRect.left + pRect.width / 2 - stageRect.left) / scale
        : (pRect.left - stageRect.left) / scale;
      const py = isVert
        ? (pRect.bottom - stageRect.top) / scale
        : (pRect.top + pRect.height / 2 - stageRect.top) / scale;

      const childBranches = childrenWrap.children;
      for (let j = 0; j < childBranches.length; j++) {
        const cb = childBranches[j];
        const childCard = cb.querySelector(':scope > .mj-node-wrap > .mj-card');
        if (!childCard) continue;

        const cId = cb.getAttribute('data-branch-id');
        const cNode = mjState.nodeIndex.get(cId);
        const color = (cNode && cNode.accent) || '#347E78';

        const cRect = childCard.getBoundingClientRect();
        const cx = isVert
          ? (cRect.left + cRect.width / 2 - stageRect.left) / scale
          : (cRect.right - stageRect.left) / scale;
        const cy = isVert
          ? (cRect.top - stageRect.top) / scale
          : (cRect.top + cRect.height / 2 - stageRect.top) / scale;

        let d;
        if (isVert) {
          const my = (py + cy) / 2;
          d = `M ${px.toFixed(1)} ${py.toFixed(1)} C ${px.toFixed(1)} ${my.toFixed(1)}, ${cx.toFixed(1)} ${my.toFixed(1)}, ${cx.toFixed(1)} ${cy.toFixed(1)}`;
        } else {
          const mx = (px + cx) / 2;
          d = `M ${px.toFixed(1)} ${py.toFixed(1)} C ${mx.toFixed(1)} ${py.toFixed(1)}, ${mx.toFixed(1)} ${cy.toFixed(1)}, ${cx.toFixed(1)} ${cy.toFixed(1)}`;
        }

        let cls = 'mj-edge-path';
        if (selectedChain) {
          cls += selectedChain.has(cId) ? ' is-highlighted' : ' is-dimmed';
        }
        parts.push(`<path class="${cls}" d="${d}" stroke="${color}" />`);
        parts.push(`<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="3.2" fill="${color}" opacity="${selectedChain && !selectedChain.has(cId) ? '0.28' : '0.88'}" />`);
      }
    }

    svg.innerHTML = parts.join('');
  }

  /* -------------------- Pan, Zoom, Fit & Focus Camera Engine -------------------- */

  function applyStageTransform() {
    const stage = document.getElementById('mjStage');
    if (stage) {
      stage.style.transform = `translate3d(${mjState.tx.toFixed(1)}px, ${mjState.ty.toFixed(1)}px, 0) scale(${mjState.scale.toFixed(4)})`;
    }
    const zEl = document.getElementById('mjZoomReadout');
    if (zEl) zEl.textContent = `${Math.round(mjState.scale * 100)}%`;
  }

  function zoomAt(nextScale, focalX, focalY) {
    const vp = document.getElementById('mjViewport');
    if (!vp) return;
    const clamped = clamp(nextScale, 0.20, 1.85);
    const fx = typeof focalX === 'number' ? focalX : vp.clientWidth / 2;
    const fy = typeof focalY === 'number' ? focalY : vp.clientHeight / 2;
    const ratio = clamped / mjState.scale;
    mjState.tx = fx - (fx - mjState.tx) * ratio;
    mjState.ty = fy - (fy - mjState.ty) * ratio;
    mjState.scale = clamped;
    applyStageTransform();
  }

  function fitToViewport() {
    const vp = document.getElementById('mjViewport');
    const stage = document.getElementById('mjStage');
    const treeRoot = document.getElementById('mjTreeRoot');
    if (!vp || !stage || !treeRoot) return;
    const vw = vp.clientWidth;
    const vh = vp.clientHeight;
    const sw = Math.max(1, treeRoot.offsetWidth + 112);
    const sh = Math.max(1, treeRoot.offsetHeight + 88);
    if (!vw || !vh || !sw || !sh) return;

    const pad = vw < 640 ? 14 : 28;
    const fitScale = clamp(Math.min((vw - pad * 2) / sw, (vh - pad * 2) / sh), 0.24, 1.05);
    mjState.scale = fitScale;

    const scaledW = sw * fitScale;
    const scaledH = sh * fitScale;

    // If tree fits horizontally, center it; if wider than viewport, anchor RTL root neatly on the RIGHT
    if (scaledW <= vw) {
      mjState.tx = (vw - scaledW) / 2;
    } else {
      mjState.tx = vw - scaledW - pad;
    }
    if (scaledH <= vh) {
      mjState.ty = (vh - scaledH) / 2;
    } else {
      mjState.ty = pad;
    }
    applyStageTransform();
  }

  function focusRoot() {
    const vp = document.getElementById('mjViewport');
    const stage = document.getElementById('mjStage');
    const rootCard = stage ? stage.querySelector('.mj-card--root') : null;
    if (!vp || !stage || !rootCard) {
      fitToViewport();
      return;
    }
    const vw = vp.clientWidth;
    const vh = vp.clientHeight;
    const targetScale = vw < 640 ? 0.78 : 0.95;
    mjState.scale = targetScale;
    applyStageTransform();

    const vpRect = vp.getBoundingClientRect();
    const rRect = rootCard.getBoundingClientRect();
    const targetRight = mjState.orientation === 'vertical'
      ? vpRect.left + vpRect.width / 2 + rRect.width / 2
      : vpRect.right - (vw < 640 ? 22 : 44);
    const targetCenterY = mjState.orientation === 'vertical'
      ? vpRect.top + 36 + rRect.height / 2
      : vpRect.top + vpRect.height / 2;

    mjState.tx += targetRight - rRect.right;
    mjState.ty += targetCenterY - (rRect.top + rRect.height / 2);
    applyStageTransform();
  }

  function panToNode(nodeId) {
    const vp = document.getElementById('mjViewport');
    const stage = document.getElementById('mjStage');
    if (!vp || !stage) return;
    const card = stage.querySelector(`.mj-card[data-mj-node="${CSS.escape(nodeId)}"]`);
    if (!card) return;
    const vpRect = vp.getBoundingClientRect();
    const cRect = card.getBoundingClientRect();
    mjState.tx += (vpRect.left + vpRect.width / 2) - (cRect.left + cRect.width / 2);
    mjState.ty += (vpRect.top + vpRect.height / 2) - (cRect.top + cRect.height / 2);
    applyStageTransform();
  }

  /* -------------------- Scholarly Inspector Bar -------------------- */

  function renderInspector() {
    const el = document.getElementById('mjInspector');
    if (!el) return;
    const node = mjState.selectedNodeId ? mjState.nodeIndex.get(mjState.selectedNodeId) : mjState.currentTree;
    if (!node) {
      el.innerHTML = '';
      return;
    }

    const breadcrumbHtml = (node.breadcrumb || []).map((b, i) =>
      `${i > 0 ? '<span class="opacity-45 mx-1" aria-hidden="true">←</span>' : ''}<span>${esc(b)}</span>`
    ).join('');

    let actionsHtml = '';
    if (node.type === 'issue' || node.type === 'sub' || node.type === 'group') {
      actionsHtml = `
        <div class="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            data-mj-jump-sharh="${esc(node.issueId)}"
            class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
          >فتح في الشرح الكبير على مختصر التحرير ←</button>
          <button
            type="button"
            data-mj-jump-shuruh="${esc(node.issueId)}"
            class="px-3 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
          >فتح في الشروح التسعة ←</button>
          <button
            type="button"
            data-mj-jump-tatawwur="${esc(node.issueId)}"
            class="px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
          >فتح في تطور المسائل ←</button>
        </div>
      `;
    } else if (node.type === 'chapter' && node.chapterKey) {
      actionsHtml = `
        <button
          type="button"
          data-mj-focus-chapter="${esc(node.chapterKey)}"
          class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
        >${node.isIntroBook ? 'عرض مشجرة المقدمة مفردةً ←' : 'عرض مشجرة هذا القسم مفردةً ←'}</button>
      `;
    } else if (node.type === 'section' && node.chapterKey) {
      const secStats = `${fmtUnits(node.unitCount || node.issueCount)} • ${fmtIssues(node.issueCount)}` + (node.groupCount ? ` (${fmtGroups(node.groupCount)})` : '');
      actionsHtml = `
        <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">${esc(secStats)} — انقر على أي وحدة أو مسألة متفرعة للانتقال إلى الشروح أو التطور</span>
      `;
    } else {
      const rootStats = node.subtitle || 'اسحب اللوحة للتحريك • انقر (+) لتوسيع الفروع • انقر أي مسألة للمعاينة والانتقال';
      actionsHtml = `
        <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">${esc(rootStats)}</span>
      `;
    }

    const matnExcerpt = node.matn
      ? (node.matn.length > 260 ? node.matn.slice(0, 260).trim() + '...' : node.matn)
      : '';

    el.innerHTML = `
      <div class="mj-inspector-row">
        <div class="space-y-0.5 min-w-0 flex-1">
          <nav aria-label="مسار التنقل في المشجرة" class="text-[11px] text-[var(--muted-foreground)] font-semibold leading-snug">${breadcrumbHtml}</nav>
          <div class="text-xs sm:text-sm font-extrabold text-[var(--foreground)] leading-snug">${esc(node.fullTitle || node.title)}</div>
        </div>
        ${actionsHtml}
      </div>
      ${matnExcerpt ? `<div class="mj-inspector-matn">${esc(matnExcerpt)}</div>` : ''}
    `;
  }

  /* -------------------- Full Workspace & Canvas Rendering -------------------- */

  function renderChapterStripHtml() {
    const defs = getChapterDefs();
    return defs.map(def => {
      const active = mjState.chapterKey === def.key;
      const cnt = Number(def.issueCount || 0);
      return `
        <button
          type="button"
          class="mj-chapter-pill${active ? ' is-active' : ''}"
          data-mj-chapter="${esc(def.key)}"
          aria-pressed="${active ? 'true' : 'false'}"
        >
          <span class="mj-chapter-pill-dot" style="background:${def.accent}"></span>
          <span>${esc(def.shortLabel)}</span>
          <span class="mj-chapter-pill-count">${cnt}</span>
        </button>
      `;
    }).join('');
  }

  function renderTreeCanvasOnly() {
    const treeHost = document.getElementById('mjTreeRoot');
    if (!treeHost || !mjState.currentTree) return;
    treeHost.className = `mj-tree-root ${mjState.orientation === 'vertical' ? 'mj-tree-vertical' : 'mj-tree-rtl'}`;
    treeHost.innerHTML = renderBranchHtml(mjState.currentTree);
    scheduleDrawEdges();
  }

  function renderShell() {
    const mount = document.getElementById('mushajjaratMount');
    if (!mount) return;

    mount.innerHTML = `
      <!-- Fast Chapter Mindmap Switcher -->
      <nav class="mj-chapter-strip" id="mjChapterStrip" aria-label="فهرس مشجرات أبواب مختصر التحرير">
        ${renderChapterStripHtml()}
      </nav>

      <!-- Interactive Mindmap Stage Frame -->
      <div id="mjStageWrap" class="mj-stage-wrap${mjState.fullscreen ? ' is-fullscreen' : ''}">
        <!-- Compact Control Toolbar -->
        <div class="mj-toolbar">
          <div class="mj-toolbar-group">
            <div class="mj-search-box">
              <input
                id="mjSearchInput"
                type="search"
                value="${esc(mjState.query)}"
                placeholder="ابحث برقم المسألة [1]–[810] أو بالعنوان..."
                aria-label="بحث داخل المشجرة"
                class="mj-search-input"
              />
              <button
                id="mjSearchClearBtn"
                type="button"
                class="mj-search-clear${mjState.query ? '' : ' hidden'}"
                aria-label="مسح البحث"
                title="مسح البحث"
              >✕</button>
            </div>
            <span id="mjSearchCount" class="hidden px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)] text-[11px] font-bold"></span>
          </div>

          <div class="mj-toolbar-group">
            <button type="button" class="mj-tool-btn" data-mj-depth="1" title="عرض مستوى الأبواب والفصول فقط">الأبواب والفصول</button>
            <button type="button" class="mj-tool-btn" data-mj-depth="2" title="توسيع حتى مستوى المسائل [1]–[810]">المسائل</button>
            <button type="button" class="mj-tool-btn" data-mj-depth="4" title="توسيع كامل لجميع الأبواب والفصول والمسائل">توسيع الكل</button>
            <button type="button" class="mj-tool-btn" data-mj-action="orient" title="التبديل بين التخطيط الأفقي والعمودي">
              ${mjState.orientation === 'vertical' ? '↔ أفقي' : '↕ عمودي'}
            </button>
          </div>

          <div class="mj-toolbar-group">
            <button type="button" class="mj-tool-btn" data-mj-action="zoom-out" aria-label="تصغير" title="تصغير (−)">−</button>
            <span id="mjZoomReadout" class="mj-zoom-readout">${Math.round(mjState.scale * 100)}%</span>
            <button type="button" class="mj-tool-btn" data-mj-action="zoom-in" aria-label="تكبير" title="تكبير (+)">+</button>
            <button type="button" class="mj-tool-btn" data-mj-action="fit" title="ملاءمة كامل المشجرة في الشاشة">ملاءمة</button>
            <button type="button" class="mj-tool-btn" data-mj-action="focus-root" title="توسيط الجذر بحجم مريح">توسيط</button>
            <button type="button" class="mj-tool-btn${mjState.fullscreen ? ' is-active' : ''}" data-mj-action="fullscreen" aria-label="ملء الشاشة" title="ملء الشاشة">
              ${mjState.fullscreen ? '✕ إنهاء' : '⛶ ملء الشاشة'}
            </button>
          </div>
        </div>

        <!-- 2D Zoom & Pan Interactive Viewport -->
        <div
          id="mjViewport"
          class="mj-viewport"
          role="region"
          tabindex="0"
          aria-label="لوحة المشجرة الأصولية التفاعلية — اسحب للتحريك واستخدم أزرار التكبير والتصغير أو مفاتيح الأسهم"
        >
          <div id="mjStage" class="mj-stage">
            <svg id="mjEdgesSvg" class="mj-edges-svg" aria-hidden="true"></svg>
            <div id="mjTreeRoot" class="mj-tree-root"></div>
          </div>
          <div class="mj-hint-pill">اسحب للتحريك • Ctrl + عجلة الفأرة للتكبير • انقر (+) لتوسيع الفصول والمسائل</div>
        </div>

        <!-- Bottom Scholarly Inspector & Direct Jump Bar -->
        <div id="mjInspector" class="mj-inspector"></div>
      </div>
    `;

    bindStageEvents();
    renderTreeCanvasOnly();
    renderInspector();
    updateSearchStatus();
    requestAnimationFrame(() => {
      drawEdges();
      fitToViewport();
    });
  }

  /* -------------------- Navigation Jumps to Unified Sharh, Nine Shuruh & Tatawwur -------------------- */

  function exitFullscreenIfNeeded() {
    if (mjState.fullscreen) {
      mjState.fullscreen = false;
      const wrap = document.getElementById('mjStageWrap');
      if (wrap) wrap.classList.remove('is-fullscreen');
      document.body.style.overflow = '';
    }
  }

  function jumpToUnifiedSharh(issueId) {
    exitFullscreenIfNeeded();
    const key = String(issueId || '').trim();
    if (!key) return;
    if (typeof window.switchTab === 'function') {
      window.switchTab('sharh', { skipScroll: true, skipHash: true });
    }
    if (typeof window.openMutairi810Issue === 'function') {
      window.openMutairi810Issue(key, { resetFilters: true });
    } else if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`sharh/${key}`);
    }
    const det = document.getElementById('issueDetail');
    if (det) det.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function jumpToNineShuruh(issueId) {
    exitFullscreenIfNeeded();
    const key = String(issueId || '').trim();
    if (!key) return;
    if (typeof window.switchTab === 'function') {
      window.switchTab('shuruh', { skipScroll: true, skipHash: true });
    }
    if (typeof window.openShuruhIssue810 === 'function') {
      window.openShuruhIssue810(key, null, { resetFilters: true });
    } else if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`shuruh/${key}`);
    }
  }

  function jumpToTatawwur(issueId) {
    exitFullscreenIfNeeded();
    const key = String(issueId || '').trim();
    if (!key) return;
    if (typeof window.switchTab === 'function') {
      window.switchTab('tatawwur', { skipScroll: true, skipHash: true });
    }
    if (window.TATAWWUR_UI && typeof window.TATAWWUR_UI.openIssue === 'function') {
      window.TATAWWUR_UI.openIssue(key, 'texts');
    } else if (typeof window.updateUrlHash === 'function') {
      window.updateUrlHash(`tatawwur/${key}`);
    }
  }

  /* -------------------- Interactive Events (Pan, Zoom, Pinch, Click, Keyboard) -------------------- */

  function selectChapterTree(chapterKey, opts) {
    const options = opts || {};
    const defs = getChapterDefs();
    const valid = defs.some(c => c.key === chapterKey) ? chapterKey : 'all';
    mjState.chapterKey = valid;
    mjState.query = '';
    mjState.matchNodeIds.clear();
    mjState.matchList = [];
    mjState.matchCursor = 0;

    mjState.currentTree = buildTree(valid);
    indexTree(mjState.currentTree);

    // Smart default expansion depth:
    // - Overview master tree ('all'): expand level 0 (Root -> 12 books)
    // - Specific book tree: expand level 0 & 1 so all chapters and issues in that book are readily browsable
    const defaultDepth = valid === 'all' ? 1 : 2;
    applyDefaultCollapseDepth(mjState.currentTree, defaultDepth);
    mjState.selectedNodeId = mjState.currentTree.id;

    // Update chapter pills active state
    const strip = document.getElementById('mjChapterStrip');
    if (strip) {
      strip.innerHTML = renderChapterStripHtml();
      const activePill = strip.querySelector('.mj-chapter-pill.is-active');
      if (activePill && typeof activePill.scrollIntoView === 'function') {
        activePill.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
      }
    }

    const searchInp = document.getElementById('mjSearchInput');
    if (searchInp) searchInp.value = '';

    renderTreeCanvasOnly();
    renderInspector();
    updateSearchStatus();

    if (!options.skipHash && typeof window.updateUrlHash === 'function' && window.state && window.state.activeTab === 'roadmap') {
      window.updateUrlHash(valid === 'all' ? 'roadmap' : `roadmap/${valid}`);
    }

    requestAnimationFrame(() => {
      drawEdges();
      fitToViewport();
    });
  }

  function bindStageEvents() {
    const mount = document.getElementById('mushajjaratMount');
    const vp = document.getElementById('mjViewport');
    const searchInp = document.getElementById('mjSearchInput');
    if (!mount || !vp) return;

    // 1. Delegated Click Handler (chapter pills, toolbar buttons, node cards, collapse toggles, jump links)
    mount.addEventListener('click', (e) => {
      const chapBtn = e.target.closest('[data-mj-chapter]');
      if (chapBtn) {
        selectChapterTree(chapBtn.dataset.mjChapter);
        return;
      }

      const focusChapBtn = e.target.closest('[data-mj-focus-chapter]');
      if (focusChapBtn) {
        e.stopPropagation();
        selectChapterTree(focusChapBtn.dataset.mjFocusChapter);
        return;
      }

      const jumpSharhBtn = e.target.closest('[data-mj-jump-sharh]');
      if (jumpSharhBtn) {
        e.stopPropagation();
        jumpToUnifiedSharh(jumpSharhBtn.dataset.mjJumpSharh);
        return;
      }

      const jumpShuruhBtn = e.target.closest('[data-mj-jump-shuruh]');
      if (jumpShuruhBtn) {
        e.stopPropagation();
        jumpToNineShuruh(jumpShuruhBtn.dataset.mjJumpShuruh);
        return;
      }

      const jumpTatBtn = e.target.closest('[data-mj-jump-tatawwur]');
      if (jumpTatBtn) {
        e.stopPropagation();
        jumpToTatawwur(jumpTatBtn.dataset.mjJumpTatawwur);
        return;
      }

      const toggleBtn = e.target.closest('[data-mj-toggle]');
      if (toggleBtn) {
        e.stopPropagation();
        const nodeId = toggleBtn.dataset.mjToggle;
        if (mjState.collapsed.has(nodeId)) {
          mjState.collapsed.delete(nodeId);
        } else {
          mjState.collapsed.add(nodeId);
        }
        renderTreeCanvasOnly();
        return;
      }

      const depthBtn = e.target.closest('[data-mj-depth]');
      if (depthBtn && mjState.currentTree) {
        const d = parseInt(depthBtn.dataset.mjDepth, 10);
        // For overview tree, shift by +1 so "المسائل" opens through book -> chapters -> issues
        const effectiveDepth = mjState.chapterKey === 'all' ? d + 1 : d;
        applyDefaultCollapseDepth(mjState.currentTree, effectiveDepth);
        renderTreeCanvasOnly();
        requestAnimationFrame(() => {
          drawEdges();
          fitToViewport();
        });
        return;
      }

      const actionBtn = e.target.closest('[data-mj-action]');
      if (actionBtn) {
        const act = actionBtn.dataset.mjAction;
        if (act === 'zoom-in') {
          zoomAt(mjState.scale * 1.18);
        } else if (act === 'zoom-out') {
          zoomAt(mjState.scale / 1.18);
        } else if (act === 'fit') {
          fitToViewport();
        } else if (act === 'focus-root') {
          focusRoot();
        } else if (act === 'orient') {
          mjState.orientation = mjState.orientation === 'rtl' ? 'vertical' : 'rtl';
          actionBtn.textContent = mjState.orientation === 'vertical' ? '↔ أفقي' : '↕ عمودي';
          renderTreeCanvasOnly();
          requestAnimationFrame(() => {
            drawEdges();
            fitToViewport();
          });
        } else if (act === 'fullscreen') {
          mjState.fullscreen = !mjState.fullscreen;
          const wrap = document.getElementById('mjStageWrap');
          if (wrap) wrap.classList.toggle('is-fullscreen', mjState.fullscreen);
          actionBtn.classList.toggle('is-active', mjState.fullscreen);
          actionBtn.textContent = mjState.fullscreen ? '✕ إنهاء' : '⛶ ملء الشاشة';
          document.body.style.overflow = mjState.fullscreen ? 'hidden' : '';
          requestAnimationFrame(() => {
            drawEdges();
            fitToViewport();
          });
        }
        return;
      }

      if (e.target.closest('#mjSearchClearBtn')) {
        if (searchInp) searchInp.value = '';
        runTreeSearch('');
        return;
      }

      const card = e.target.closest('[data-mj-node]');
      if (card) {
        const id = card.dataset.mjNode;
        mjState.selectedNodeId = id;
        // Highlight selected card without rebuilding entire DOM
        mount.querySelectorAll('.mj-card.is-selected').forEach(el => el.classList.remove('is-selected'));
        card.classList.add('is-selected');
        renderInspector();
        scheduleDrawEdges();
      }
    });

    // 2. Live Search Input
    if (searchInp) {
      searchInp.addEventListener('input', (e) => {
        runTreeSearch(e.target.value);
      });
      searchInp.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && mjState.matchList.length > 0) {
          e.preventDefault();
          mjState.matchCursor = (mjState.matchCursor + 1) % mjState.matchList.length;
          const targetId = mjState.matchList[mjState.matchCursor];
          mjState.selectedNodeId = targetId;
          mount.querySelectorAll('.mj-card.is-selected').forEach(el => el.classList.remove('is-selected'));
          const card = mount.querySelector(`.mj-card[data-mj-node="${CSS.escape(targetId)}"]`);
          if (card) card.classList.add('is-selected');
          renderInspector();
          updateSearchStatus();
          panToNode(targetId);
          scheduleDrawEdges();
        }
      });
    }

    // 3. Smooth 2D Pointer Pan & Two-Finger Pinch-to-Zoom
    const activePointers = new Map();
    let dragging = false;
    let dragPointerId = null;
    let startX = 0;
    let startY = 0;
    let startTx = 0;
    let startTy = 0;
    let pinchStartDist = 0;
    let pinchStartScale = 1;

    function getPinchInfo() {
      const pts = Array.from(activePointers.values());
      const dx = pts[0].x - pts[1].x;
      const dy = pts[0].y - pts[1].y;
      return {
        dist: Math.hypot(dx, dy),
        midX: (pts[0].x + pts[1].x) / 2,
        midY: (pts[0].y + pts[1].y) / 2
      };
    }

    vp.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 && e.pointerType === 'mouse') return;
      if (e.target.closest('button, a, input')) return;
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

      if (activePointers.size === 1) {
        dragging = false;
        dragPointerId = e.pointerId;
        startX = e.clientX;
        startY = e.clientY;
        startTx = mjState.tx;
        startTy = mjState.ty;
      } else if (activePointers.size === 2) {
        dragging = false;
        const info = getPinchInfo();
        pinchStartDist = info.dist || 1;
        pinchStartScale = mjState.scale;
      }
    });

    vp.addEventListener('pointermove', (e) => {
      if (!activePointers.has(e.pointerId)) return;
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

      if (activePointers.size === 2 && pinchStartDist > 0) {
        const info = getPinchInfo();
        const vpRect = vp.getBoundingClientRect();
        const nextScale = pinchStartScale * (info.dist / pinchStartDist);
        zoomAt(nextScale, info.midX - vpRect.left, info.midY - vpRect.top);
        return;
      }

      if (activePointers.size === 1 && dragPointerId === e.pointerId) {
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;
        if (!dragging && Math.hypot(dx, dy) > 4) {
          dragging = true;
          vp.classList.add('is-panning');
          try { vp.setPointerCapture(e.pointerId); } catch (err) {}
        }
        if (dragging) {
          mjState.tx = startTx + dx;
          mjState.ty = startTy + dy;
          applyStageTransform();
        }
      }
    });

    function endPointer(e) {
      activePointers.delete(e.pointerId);
      if (dragPointerId === e.pointerId) {
        dragging = false;
        dragPointerId = null;
        vp.classList.remove('is-panning');
        try { vp.releasePointerCapture(e.pointerId); } catch (err) {}
      }
      if (activePointers.size < 2) {
        pinchStartDist = 0;
      }
    }

    vp.addEventListener('pointerup', endPointer);
    vp.addEventListener('pointercancel', endPointer);

    // 4. Ctrl+Wheel Zoom (and plain wheel zoom in Fullscreen mode)
    vp.addEventListener('wheel', (e) => {
      if (!e.ctrlKey && !e.metaKey && !mjState.fullscreen) return;
      e.preventDefault();
      const vpRect = vp.getBoundingClientRect();
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
      zoomAt(mjState.scale * factor, e.clientX - vpRect.left, e.clientY - vpRect.top);
    }, { passive: false });

    // Double-click empty viewport canvas -> Fit to screen
    vp.addEventListener('dblclick', (e) => {
      if (e.target.closest('.mj-card, button')) return;
      fitToViewport();
    });

    // 5. Accessible Keyboard Panning, Zoom & Node Selection inside focused viewport
    vp.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.matches('[data-mj-node]')) {
        e.preventDefault();
        e.target.click();
        return;
      }
      if (e.target !== vp) return;
      const step = 72;
      if (e.key === 'ArrowLeft') { e.preventDefault(); mjState.tx += step; applyStageTransform(); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); mjState.tx -= step; applyStageTransform(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); mjState.ty += step; applyStageTransform(); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); mjState.ty -= step; applyStageTransform(); }
      else if (e.key === '+' || e.key === '=') { e.preventDefault(); zoomAt(mjState.scale * 1.15); }
      else if (e.key === '-') { e.preventDefault(); zoomAt(mjState.scale / 1.15); }
      else if (e.key === '0') { e.preventDefault(); fitToViewport(); }
    });

    // Escape key exits fullscreen cleanly
    if (!window.__mjEscBound) {
      window.__mjEscBound = true;
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && mjState.fullscreen) {
          exitFullscreenIfNeeded();
          const btn = document.querySelector('[data-mj-action="fullscreen"]');
          if (btn) {
            btn.classList.remove('is-active');
            btn.textContent = '⛶ ملء الشاشة';
          }
          requestAnimationFrame(() => {
            drawEdges();
            fitToViewport();
          });
        }
      });
    }

    // Re-draw Bezier edges smoothly on viewport resize
    if (typeof ResizeObserver === 'function') {
      if (mjState.resizeObserver) mjState.resizeObserver.disconnect();
      mjState.resizeObserver = new ResizeObserver(() => {
        scheduleDrawEdges();
      });
      mjState.resizeObserver.observe(vp);
    }
  }

  /* -------------------- Public Entrypoints -------------------- */

  function renderMushajjaratTab(opts) {
    const options = opts || {};
    const mount = document.getElementById('mushajjaratMount');
    if (!mount) return;

    const defs = getChapterDefs();
    const requestedKey = options.chapterKey && defs.some(c => c.key === options.chapterKey)
      ? options.chapterKey
      : null;

    if (!mjState.initialized) {
      mjState.initialized = true;
      if (requestedKey) mjState.chapterKey = requestedKey;
      mjState.currentTree = buildTree(mjState.chapterKey);
      indexTree(mjState.currentTree);
      applyDefaultCollapseDepth(mjState.currentTree, mjState.chapterKey === 'all' ? 1 : 2);
      mjState.selectedNodeId = mjState.currentTree.id;
      renderShell();
      return;
    }

    if (requestedKey && requestedKey !== mjState.chapterKey) {
      selectChapterTree(requestedKey, { skipHash: Boolean(options.skipHash) });
      return;
    }

    // Tab just became visible again -> recompute SVG edges & fit cleanly if stage wasn't measured while hidden
    requestAnimationFrame(() => {
      drawEdges();
      const svg = document.getElementById('mjEdgesSvg');
      if (!svg || !svg.innerHTML) {
        fitToViewport();
      }
    });
  }

  window.renderMushajjaratTab = renderMushajjaratTab;
  window.selectMushajjaratChapter = selectChapterTree;
})();
