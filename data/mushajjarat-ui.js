/* ==========================================================================
 * أولاً: مشجّرات «مختصر التحرير» التفاعلية (Interactive Hierarchical Mindmaps)
 * نظام تشجير أصولي بصري تفاعلي مستوحى من منهجية مشجرات «لب الأصول»:
 * - تفرّع هرمي واضح (الكتاب/الباب -> الفصول والمباحث -> المسائل الأم الـ150 -> الجزئيات الـ576)
 * - منحنيات بيزييه (SVG Cubic Bezier) ملونة حسب كل فرع أصولي
 * - طيّ وتوسيع الفروع، تكبير وتصغير وتحريك سلس (Zoom & Pan + Pinch)، وبحث فوري داخل المشجرة
 * - ربط مباشر لكل مسألة وجزئية بـ «الشرح الموحّد» و«الشروح التسعة»
 * ========================================================================== */
(function () {
  'use strict';

  const CHAPTER_DEFS = [
    {
      key: 'all',
      shortLabel: 'المشجرة الجامعة',
      num: 'المتن كاملاً',
      title: 'متن «مختصر التحرير» لابن النجار الفتوحي',
      subtitle: 'المشجرة الأصولية الجامعة للمقدمات والأبواب الثمانية عشر والخاتمة',
      accent: '#347E78',
      cats: null
    },
    {
      key: 'muqaddimat',
      shortLabel: 'المقدمات',
      num: 'المقدمات',
      title: 'المقدمات ومبادئ أصول الفقه والمنطق الأصولي',
      subtitle: 'خطبة الكتاب، مبادئ الفن، الدليل، النظر، العلم، المعلوم، العقل، والحد',
      accent: '#469B94',
      cats: ['muqaddimat']
    },
    {
      key: 'lughawiyat',
      shortLabel: 'المباحث اللغوية',
      num: 'المباحث اللغوية',
      title: 'المباحث اللغوية ودلالات الألفاظ والحروف',
      subtitle: 'الدلالة، الوضع، اللفظ، الترادف، المشترك، الحقيقة، المجاز، الكناية، الاشتقاق، والحروف',
      accent: '#0284c7',
      cats: ['lughawiyat']
    },
    {
      key: 'taklifi',
      shortLabel: 'الأحكام والتكليف',
      num: 'باب الأحكام',
      title: 'الأحكام التكليفية وخطاب الوضع والتكليف',
      subtitle: 'مقدمات الأحكام، الأحكام التكليفية الخمسة، خطاب الوضع، المحكوم فيه وعليه، والعزيمة والرخصة',
      accent: '#d97706',
      cats: ['pre_ahkam', 'taklifi', 'wadai']
    },
    {
      key: 'adillah',
      shortLabel: 'الكتاب والسنة والإجماع',
      num: 'الأبواب 1–3',
      title: 'الأدلة المتفق عليها: الكتاب والسنة والإجماع',
      subtitle: 'الباب الأول: الكتاب • الباب الثاني: السنة النبوية • الباب الثالث: الإجماع',
      accent: '#059669',
      cats: ['adillah']
    },
    {
      key: 'amr_nahy',
      shortLabel: 'الأمر والنهي',
      num: 'البابان 4–5',
      title: 'باب الأمر وباب النهي',
      subtitle: 'صيغة الأمر ومقتضاها والفور والتكرار • حقيقة النهي واقتضاؤه التحريم والفساد',
      accent: '#e11d48',
      cats: ['amr_nahy']
    },
    {
      key: 'amm_takhsis',
      shortLabel: 'العام والتخصيص',
      num: 'البابان 6–7',
      title: 'باب العام والخاص وباب التخصيص',
      subtitle: 'صيغ العموم ومسائله • التخصيص والمخصصات المتصلة والمنفصلة',
      accent: '#4f46e5',
      cats: ['amm_takhsis', 'aam_khass', 'takhsis_taqyid']
    },
    {
      key: 'dalalat_naskh',
      shortLabel: 'الدلالات والنسخ',
      num: 'الأبواب 8–13',
      title: 'المطلق والمجمل والمبيّن والظاهر والمفهوم والنسخ',
      subtitle: 'الأبواب من الثامن إلى الثالث عشر في دلالات الألفاظ والنسخ وأحكامه',
      accent: '#0891b2',
      cats: ['dalalat_naskh']
    },
    {
      key: 'qiyas',
      shortLabel: 'القياس والجدل',
      num: 'الباب 14',
      title: 'باب القياس وقوادح العلة وفصل الجدل',
      subtitle: 'حقيقة القياس وأركانه وشروطه ومسالك العلة والقوادح الأربعة والعشرون والجدل',
      accent: '#c2410c',
      cats: ['qiyas']
    },
    {
      key: 'istidlal_ijtihad',
      shortLabel: 'الاستدلال والاجتهاد والتعارض',
      num: 'الأبواب 15–18',
      title: 'الاستدلال والاجتهاد والتقليد والترجيح والخاتمة',
      subtitle: 'الأدلة المختلف فيها • الاجتهاد • التقليد والإفتاء • ترتيب الأدلة والتعارض والترجيح',
      accent: '#2563eb',
      cats: ['istidlal_ijtihad']
    }
  ];

  const SECTION_PALETTE = [
    '#0d9488',
    '#0284c7',
    '#d97706',
    '#059669',
    '#e11d48',
    '#4f46e5',
    '#0891b2',
    '#c2410c',
    '#2563eb'
  ];

  const mjState = {
    initialized: false,
    chapterKey: 'muqaddimat', // Starts on a rich, scannable chapter or overview — let's default to 'all' for full overview!
    orientation: 'rtl',       // 'rtl' (horizontal right-to-left) | 'vertical' (top-down)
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
    lastSubIssuesCount: 0,
    edgesRaf: null,
    resizeObserver: null
  };

  // Start on the panoramic Overview Master Tree ("المشجرة الجامعة") so users immediately see the entire book structure
  mjState.chapterKey = 'all';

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

  function getIssues() {
    return Array.isArray(window.ISSUES) ? window.ISSUES : [];
  }

  function getSubs(issueId) {
    if (typeof window.getSubIssuesForParent === 'function') {
      return window.getSubIssuesForParent(issueId) || [];
    }
    const store = window.SUB_ISSUES_BY_PARENT || {};
    return store[String(issueId)] || store[issueId] || [];
  }

  function countLoadedSubIssues() {
    const store = window.SUB_ISSUES_BY_PARENT || {};
    return Object.keys(store).length;
  }

  function stripFnTokens(str) {
    return String(str ?? '').replace(/\{\{FN:[0-9٠-٩]+\}\}/g, '').trim();
  }

  function clamp(val, min, max) {
    return Math.max(min, Math.min(max, val));
  }

  /* -------------------- Scholarly Section Grouping (150 Issues -> Authentic Fصول & أبواب) -------------------- */

  function getSectionBucketForIssue(chapterKey, iss) {
    const id = Number(iss.id);
    const bab = String(iss.bab || '').trim();

    if (chapterKey === 'muqaddimat') {
      if (id <= 2) return { key: 'muq_1', tag: 'المبحث الأول', title: 'خطبة الكتاب ومبادئ أصول الفقه' };
      return { key: 'muq_2', tag: 'المبحث الثاني', title: 'الدليل والنظر والعلم والمعلوم والعقل والحد' };
    }

    if (chapterKey === 'lughawiyat') {
      if (id <= 9) return { key: 'lugh_1', tag: 'القسم الأول', title: 'الدلالة ومبدأ اللغات واللفظ والترادف والمشترك' };
      if (id <= 13) return { key: 'lugh_2', tag: 'القسم الثاني', title: 'الحقيقة والمجاز والكناية والاشتقاق' };
      return { key: 'lugh_3', tag: 'القسم الثالث', title: 'فصل في الحروف وتتمة المباحث اللغوية' };
    }

    if (chapterKey === 'taklifi') {
      if (iss.category === 'pre_ahkam') return { key: 'ahk_1', tag: 'القسم الأول', title: 'مقدمات الأحكام (التحسين والتقبيح وحكم الأعيان)' };
      if (iss.category === 'taklifi') return { key: 'ahk_2', tag: 'القسم الثاني', title: 'الأحكام التكليفية الخمسة ومسائلها' };
      return { key: 'ahk_3', tag: 'القسم الثالث', title: 'خطاب الوضع والتكليف والعزيمة والرخصة' };
    }

    if (chapterKey === 'adillah') {
      if (bab.includes('الباب 1')) return { key: 'adl_1', tag: 'الباب 1', title: 'الكتاب (القرآن الكريم)' };
      if (bab.includes('الباب 2')) return { key: 'adl_2', tag: 'الباب 2', title: 'السنة النبوية وأخبار الآحاد' };
      return { key: 'adl_3', tag: 'الباب 3', title: 'الإجماع وحجيته وشروطه' };
    }

    if (chapterKey === 'amr_nahy') {
      if (bab.includes('الباب 4')) return { key: 'an_1', tag: 'الباب 4', title: 'الأمر وصيغته ومقتضياته' };
      return { key: 'an_2', tag: 'الباب 5', title: 'النهي وحقيقته واقتضاؤه الفساد' };
    }

    if (chapterKey === 'amm_takhsis') {
      if (bab.includes('الباب 6') || iss.category === 'aam_khass') {
        return { key: 'am_1', tag: 'الباب 6', title: 'العام والخاص وصيغ العموم' };
      }
      return { key: 'am_2', tag: 'الباب 7', title: 'التخصيص والمخصصات المتصلة والمنفصلة' };
    }

    if (chapterKey === 'dalalat_naskh') {
      if (bab.includes('الباب 8')) return { key: 'dn_8', tag: 'الباب 8', title: 'المطلق والمقيّد' };
      if (bab.includes('الباب 9')) return { key: 'dn_9', tag: 'الباب 9', title: 'المجمل' };
      if (bab.includes('الباب 10')) return { key: 'dn_10', tag: 'الباب 10', title: 'المبيَّن والبيان' };
      if (bab.includes('الباب 11')) return { key: 'dn_11', tag: 'الباب 11', title: 'الظاهر والتأويل' };
      if (bab.includes('الباب 12')) return { key: 'dn_12', tag: 'الباب 12', title: 'المنطوق والمفهوم' };
      return { key: 'dn_13', tag: 'الباب 13', title: 'النسخ وشروطه وأقسامه' };
    }

    if (chapterKey === 'qiyas') {
      if ([113, 114, 115].includes(id)) return { key: 'qy_2', tag: 'المبحث الثاني', title: 'مسالك العلة النقلية والاستنباطية' };
      if (id === 116 || (id >= 121 && id <= 127)) return { key: 'qy_3', tag: 'المبحث الثالث', title: 'قوادح العلة الأربعة والعشرون وخاتمتها' };
      if (id === 117 || id === 128) return { key: 'qy_4', tag: 'المبحث الرابع', title: 'فصل في الجدل وآداب المناظرة' };
      return { key: 'qy_1', tag: 'المبحث الأول', title: 'حقيقة القياس وحجيته ومجاله وأركانه وشروطه' };
    }

    if (chapterKey === 'istidlal_ijtihad') {
      if (bab.includes('الباب 15')) return { key: 'is_15', tag: 'الباب 15', title: 'الاستدلال والأدلة المختلف فيها وفوائد الأصول' };
      if (bab.includes('الباب 16')) return { key: 'is_16', tag: 'الباب 16', title: 'الاجتهاد وشروطه ومسائله' };
      if (bab.includes('الباب 17')) return { key: 'is_17', tag: 'الباب 17', title: 'التقليد والإفتاء وآدابهما' };
      return { key: 'is_18', tag: 'الباب 18', title: 'ترتيب الأدلة والتعارض والترجيح والخاتمة' };
    }

    return { key: 'sec_misc', tag: 'فصل', title: bab || iss.categoryLabel || 'مبحث أصولي' };
  }

  function buildIssueNode(iss, accent, breadcrumbParts) {
    const subs = getSubs(iss.id);
    const issueBread = [...breadcrumbParts, `مسألة ${iss.id}: ${iss.shortTitle}`];
    const subNodes = subs.map(s => ({
      id: `sub_${s.id}`,
      type: 'sub',
      level: 3,
      accent,
      issueId: iss.id,
      subId: String(s.id),
      badge: String(s.id),
      title: s.shortTitle || s.title || '',
      fullTitle: s.title || s.shortTitle || '',
      matn: stripFnTokens(s.matn || ''),
      breadcrumb: [...issueBread, `جزئية ${s.id}`],
      children: []
    }));

    return {
      id: `iss_${iss.id}`,
      type: 'issue',
      level: 2,
      accent,
      issueId: iss.id,
      subId: null,
      badge: `مسألة ${iss.id}`,
      title: iss.shortTitle || iss.title || '',
      fullTitle: iss.title || iss.shortTitle || '',
      subCount: subs.length,
      matn: stripFnTokens(iss.matn || ''),
      breadcrumb: issueBread,
      children: subNodes
    };
  }

  function buildChapterSections(chapDef, baseBreadcrumb) {
    const allIssues = getIssues();
    const chapIssues = allIssues.filter(iss => chapDef.cats.includes(iss.category));
    const bucketMap = new Map();
    const orderedBuckets = [];

    chapIssues.forEach(iss => {
      const b = getSectionBucketForIssue(chapDef.key, iss);
      if (!bucketMap.has(b.key)) {
        const rec = { ...b, issues: [] };
        bucketMap.set(b.key, rec);
        orderedBuckets.push(rec);
      }
      bucketMap.get(b.key).issues.push(iss);
    });

    // Keep natural scholarly ordering inside qiyas buckets
    if (chapDef.key === 'qiyas') {
      const order = { qy_1: 1, qy_2: 2, qy_3: 3, qy_4: 4 };
      orderedBuckets.sort((a, b) => (order[a.key] || 9) - (order[b.key] || 9));
    }

    return orderedBuckets.map((bucket, idx) => {
      const accent = orderedBuckets.length > 1
        ? SECTION_PALETTE[(idx + CHAPTER_DEFS.findIndex(c => c.key === chapDef.key)) % SECTION_PALETTE.length]
        : chapDef.accent;
      const secBread = [...baseBreadcrumb, bucket.title];
      const issueNodes = bucket.issues.map(iss => buildIssueNode(iss, accent, secBread));
      const subTotal = issueNodes.reduce((sum, n) => sum + (n.children.length || 0), 0);

      return {
        id: `sec_${chapDef.key}_${bucket.key}`,
        type: 'section',
        level: 1,
        accent,
        tag: bucket.tag,
        title: bucket.title,
        issueCount: issueNodes.length,
        subCount: subTotal,
        chapterKey: chapDef.key,
        breadcrumb: secBread,
        children: issueNodes
      };
    });
  }

  function buildTree(chapterKey) {
    const def = CHAPTER_DEFS.find(c => c.key === chapterKey) || CHAPTER_DEFS[0];
    const allIssues = getIssues();

    if (def.key === 'all') {
      const chapNodes = CHAPTER_DEFS.slice(1).map((cDef) => {
        const chapBread = [def.title, `${cDef.num}: ${cDef.shortLabel}`];
        const secNodes = buildChapterSections(cDef, chapBread).map(sec => ({
          ...sec,
          level: 2,
          children: sec.children.map(issNode => ({
            ...issNode,
            level: 3,
            children: issNode.children.map(subNode => ({ ...subNode, level: 4 }))
          }))
        }));
        const issueCount = secNodes.reduce((s, x) => s + x.issueCount, 0);
        const subCount = secNodes.reduce((s, x) => s + x.subCount, 0);
        return {
          id: `chap_${cDef.key}`,
          type: 'chapter',
          level: 1,
          accent: cDef.accent,
          tag: cDef.num,
          title: cDef.title,
          shortLabel: cDef.shortLabel,
          subtitle: cDef.subtitle,
          chapterKey: cDef.key,
          issueCount,
          subCount,
          breadcrumb: chapBread,
          children: secNodes
        };
      });

      const totalSubs = chapNodes.reduce((s, c) => s + c.subCount, 0);
      return {
        id: 'root_all',
        type: 'root',
        level: 0,
        accent: def.accent,
        kicker: 'المشجرة الأصولية الجامعة',
        title: def.title,
        subtitle: def.subtitle,
        issueCount: allIssues.length,
        subCount: totalSubs || 576,
        breadcrumb: [def.title],
        children: chapNodes
      };
    }

    const secNodes = buildChapterSections(def, [`${def.num}: ${def.shortLabel}`]);
    const issueCount = secNodes.reduce((s, x) => s + x.issueCount, 0);
    const subCount = secNodes.reduce((s, x) => s + x.subCount, 0);

    return {
      id: `root_${def.key}`,
      type: 'root',
      level: 0,
      accent: def.accent,
      kicker: def.num,
      title: def.title,
      subtitle: def.subtitle,
      chapterKey: def.key,
      issueCount,
      subCount,
      breadcrumb: [`${def.num}: ${def.shortLabel}`],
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

  function runTreeSearch(rawQuery) {
    mjState.query = String(rawQuery || '');
    mjState.matchNodeIds.clear();
    mjState.matchList = [];
    mjState.matchCursor = 0;

    const qNorm = normAr(mjState.query);
    if (!qNorm || qNorm.length < 2 || !mjState.currentTree) {
      renderTreeCanvasOnly();
      updateSearchStatus();
      return;
    }

    function walk(node) {
      const hay = normAr(`${node.badge || ''} ${node.tag || ''} ${node.title || ''} ${node.fullTitle || ''} ${node.subtitle || ''} ${node.matn || ''}`);
      let descendantMatched = false;
      if (Array.isArray(node.children)) {
        for (const ch of node.children) {
          if (walk(ch)) descendantMatched = true;
        }
      }
      const selfMatch = hay.includes(qNorm);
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
    if (clearBtn) clearBtn.classList.toggle('hidden', !q);
    if (!el) return;
    if (q.length < 2) {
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
            <span class="mj-root-pill">${node.issueCount} مسألة أمّ</span>
            ${node.subCount ? `<span class="mj-root-pill">${node.subCount} جزئية</span>` : ''}
          </div>
        </div>
      `;
    } else if (node.type === 'chapter') {
      cardHtml = `
        <div class="mj-card mj-card--section${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-sec-head">
            <span class="mj-sec-tag">${esc(node.tag)}</span>
            <span class="mj-sec-count">${node.issueCount} مسألة</span>
          </div>
          <div class="mj-sec-title">${esc(node.shortLabel || node.title)}</div>
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-focus-chapter="${esc(node.chapterKey)}" title="إفراد مشجرة هذا الباب">إفراد المشجرة ←</button>
          </div>
        </div>
      `;
    } else if (node.type === 'section') {
      cardHtml = `
        <div class="mj-card mj-card--section${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-sec-head">
            <span class="mj-sec-tag">${esc(node.tag)}</span>
            <span class="mj-sec-count">${node.issueCount} مسألة</span>
          </div>
          <div class="mj-sec-title">${esc(node.title)}</div>
        </div>
      `;
    } else if (node.type === 'issue') {
      const subBadge = node.subCount
        ? `<span class="mj-sec-count">${node.subCount} جزئية</span>`
        : '';
      cardHtml = `
        <div class="mj-card mj-card--issue${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-issue-top">
            <span class="mj-num-badge">${esc(node.badge)}</span>
            ${subBadge}
          </div>
          <div class="mj-issue-title">${esc(node.title)}</div>
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-jump-sharh="${node.issueId}" title="فتح في الشرح الموحّد">الشرح الموحّد ←</button>
            <button type="button" class="mj-mini-link mj-mini-link--shuruh" data-mj-jump-shuruh="${node.issueId}" title="فتح في الشروح التسعة">الشروح التسعة ←</button>
          </div>
        </div>
      `;
    } else {
      // Sub-issue leaf node
      cardHtml = `
        <div class="mj-card mj-card--sub${clsExtra}" data-mj-node="${esc(node.id)}" style="${accentStyle}" role="button" tabindex="0">
          <div class="mj-sub-head">
            <span class="mj-sub-id">${esc(node.badge)}</span>
            <span class="mj-sub-title">${esc(node.title)}</span>
          </div>
          <div class="mj-node-links">
            <button type="button" class="mj-mini-link" data-mj-jump-sharh="${node.issueId}" data-mj-jump-sub="${esc(node.subId)}" title="فتح الجزئية في الشرح الموحّد">الموحّد ←</button>
            <button type="button" class="mj-mini-link mj-mini-link--shuruh" data-mj-jump-shuruh="${node.issueId}" data-mj-jump-sub="${esc(node.subId)}" title="فتح الجزئية في الشروح التسعة">التسعة ←</button>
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
      `${i > 0 ? '<span class="opacity-45 mx-1">←</span>' : ''}<span>${esc(b)}</span>`
    ).join('');

    let actionsHtml = '';
    if (node.type === 'issue' || node.type === 'sub') {
      const subAttr = node.subId ? ` data-mj-jump-sub="${esc(node.subId)}"` : '';
      actionsHtml = `
        <div class="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            data-mj-jump-sharh="${node.issueId}"${subAttr}
            class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
          >فتح في الشرح الموحّد ←</button>
          <button
            type="button"
            data-mj-jump-shuruh="${node.issueId}"${subAttr}
            class="px-3 py-1.5 rounded-lg tint-chart1 border text-[var(--chart-1)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
          >فتح في الشروح التسعة ←</button>
        </div>
      `;
    } else if (node.type === 'chapter' && node.chapterKey) {
      actionsHtml = `
        <button
          type="button"
          data-mj-focus-chapter="${esc(node.chapterKey)}"
          class="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-bold hover:opacity-90 transition cursor-pointer"
        >عرض مشجرة هذا الباب مفردةً ←</button>
      `;
    } else if (node.type === 'section' && node.chapterKey) {
      actionsHtml = `
        <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">انقر على أي مسألة متفرعة للانتقال إلى الشرح الموحّد أو الشروح التسعة</span>
      `;
    } else {
      actionsHtml = `
        <span class="text-[11px] font-semibold text-[var(--muted-foreground)]">اسحب اللوحة للتحريك • انقر (+) لتوسيع الفروع • انقر أي مسألة للمعاينة والانتقال</span>
      `;
    }

    const matnExcerpt = node.matn
      ? (node.matn.length > 260 ? node.matn.slice(0, 260).trim() + '...' : node.matn)
      : '';

    el.innerHTML = `
      <div class="mj-inspector-row">
        <div class="space-y-0.5 min-w-0 flex-1">
          <div class="text-[11px] text-[var(--muted-foreground)] font-semibold leading-snug">${breadcrumbHtml}</div>
          <div class="text-xs sm:text-sm font-extrabold text-[var(--foreground)] leading-snug">${esc(node.fullTitle || node.title)}</div>
        </div>
        ${actionsHtml}
      </div>
      ${matnExcerpt ? `<div class="mj-inspector-matn">${esc(matnExcerpt)}</div>` : ''}
    `;
  }

  /* -------------------- Full Workspace & Canvas Rendering -------------------- */

  function renderChapterStripHtml() {
    const allIssues = getIssues();
    return CHAPTER_DEFS.map(def => {
      const active = mjState.chapterKey === def.key;
      const cnt = def.cats ? allIssues.filter(i => def.cats.includes(i.category)).length : allIssues.length;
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
                placeholder="ابحث داخل المشجرة..."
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
            <button type="button" class="mj-tool-btn" data-mj-depth="1" title="عرض مستوى الأبواب والفصول فقط">الأبواب</button>
            <button type="button" class="mj-tool-btn" data-mj-depth="2" title="توسيع حتى مستوى المسائل الأم">المسائل</button>
            <button type="button" class="mj-tool-btn" data-mj-depth="4" title="توسيع كامل شامل للجزئيات التفصيلية">توسيع الكل</button>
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
          <div class="mj-hint-pill">اسحب للتحريك • Ctrl + عجلة الفأرة للتكبير • انقر (+) لتوسيع الجزئيات</div>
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

  /* -------------------- Navigation Jumps to Unified Sharh & Nine Shuruh -------------------- */

  function exitFullscreenIfNeeded() {
    if (mjState.fullscreen) {
      mjState.fullscreen = false;
      const wrap = document.getElementById('mjStageWrap');
      if (wrap) wrap.classList.remove('is-fullscreen');
      document.body.style.overflow = '';
    }
  }

  function jumpToUnifiedSharh(issueId, subId) {
    exitFullscreenIfNeeded();
    const numId = Number(issueId);
    if (!window.state) return;
    const iss = getIssues().find(i => i.id === numId);
    const pillCat = typeof window.resolvePillCategoryForIssue === 'function'
      ? window.resolvePillCategoryForIssue(iss)
      : 'all';
    const hasPill = Boolean(document.querySelector(`.cat-btn[data-cat="${pillCat}"]`));
    window.state.category = hasPill ? pillCat : 'all';
    window.state.sharhShowRoadmap = false;
    window.state.searchQuery = '';
    window.state.selectedIssueId = numId;
    window.state.selectedSubIssueId = subId ? String(subId) : null;
    window.state.subIssueViewMode = 'single';

    document.querySelectorAll('.cat-btn').forEach(b => {
      const active = b.dataset.cat === window.state.category;
      b.classList.toggle('active-tab', active);
      b.classList.toggle('inactive-tab', !active);
    });

    if (typeof window.switchTab === 'function') {
      window.switchTab('sharh', { skipScroll: true });
    }
    if (window.EncyclopediaLoader && typeof window.EncyclopediaLoader.ensureSubIssuesData === 'function') {
      window.EncyclopediaLoader.ensureSubIssuesData().then(() => {
        window.state.sharhShowRoadmap = false;
        window.state.selectedIssueId = numId;
        if (subId) window.state.selectedSubIssueId = String(subId);
        if (typeof window.renderIssueList === 'function') window.renderIssueList();
        if (typeof window.updateUrlHash === 'function') {
          window.updateUrlHash(`sharh/${subId || window.state.selectedSubIssueId || numId}`);
        }
        const det = document.getElementById('issueDetail');
        if (det) det.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    } else {
      const det = document.getElementById('issueDetail');
      if (det) det.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function jumpToNineShuruh(issueId, subId) {
    exitFullscreenIfNeeded();
    const numId = Number(issueId);
    if (subId && typeof window.openShuruhForSubIssue === 'function') {
      window.openShuruhForSubIssue(numId, String(subId));
      return;
    }
    if (typeof window.switchTab === 'function') {
      window.switchTab('shuruh', { skipScroll: true, skipHash: true });
    }
    if (typeof window.openShuruhIssueFromMap === 'function') {
      window.openShuruhIssueFromMap(numId);
    } else if (typeof window.openShuruhForSubIssue === 'function') {
      window.openShuruhForSubIssue(numId, null);
    }
  }

  /* -------------------- Interactive Events (Pan, Zoom, Pinch, Click, Keyboard) -------------------- */

  function selectChapterTree(chapterKey, opts) {
    const options = opts || {};
    const valid = CHAPTER_DEFS.some(c => c.key === chapterKey) ? chapterKey : 'all';
    mjState.chapterKey = valid;
    mjState.query = '';
    mjState.matchNodeIds.clear();
    mjState.matchList = [];
    mjState.matchCursor = 0;

    mjState.currentTree = buildTree(valid);
    indexTree(mjState.currentTree);
    mjState.lastSubIssuesCount = countLoadedSubIssues();

    // Smart default expansion depth:
    // - Overview master tree ('all'): expand level 0 (Root -> 9 chapters) and level 1 (9 chapters -> 26 sections)
    // - Specific chapter tree: expand level 0 & 1 so all parent issues in that chapter are immediately visible,
    //   while Level 3 sub-issues expand cleanly on click!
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
        jumpToUnifiedSharh(jumpSharhBtn.dataset.mjJumpSharh, jumpSharhBtn.dataset.mjJumpSub || null);
        return;
      }

      const jumpShuruhBtn = e.target.closest('[data-mj-jump-shuruh]');
      if (jumpShuruhBtn) {
        e.stopPropagation();
        jumpToNineShuruh(jumpShuruhBtn.dataset.mjJumpShuruh, jumpShuruhBtn.dataset.mjJumpSub || null);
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
        // For overview tree, shift by +1 so "المسائل" opens through parent issues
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

    const requestedKey = options.chapterKey && CHAPTER_DEFS.some(c => c.key === options.chapterKey)
      ? options.chapterKey
      : null;

    const currentSubsCount = countLoadedSubIssues();

    if (!mjState.initialized) {
      mjState.initialized = true;
      if (requestedKey) mjState.chapterKey = requestedKey;
      mjState.currentTree = buildTree(mjState.chapterKey);
      indexTree(mjState.currentTree);
      mjState.lastSubIssuesCount = currentSubsCount;
      applyDefaultCollapseDepth(mjState.currentTree, mjState.chapterKey === 'all' ? 1 : 2);
      mjState.selectedNodeId = mjState.currentTree.id;
      renderShell();
      return;
    }

    if (requestedKey && requestedKey !== mjState.chapterKey) {
      selectChapterTree(requestedKey, { skipHash: Boolean(options.skipHash) });
      return;
    }

    // If deferred sub-issues (576) just finished loading, refresh tree data in place while preserving pan/zoom/collapsed state!
    if (currentSubsCount !== mjState.lastSubIssuesCount) {
      mjState.lastSubIssuesCount = currentSubsCount;
      mjState.currentTree = buildTree(mjState.chapterKey);
      indexTree(mjState.currentTree);
      // Keep newly added Level 2/3 issue sub-branches collapsed by default so view doesn't explode unexpectedly
      mjState.nodeIndex.forEach((node) => {
        if (node.type === 'issue' && node.children.length > 0 && !mjState.query) {
          mjState.collapsed.add(node.id);
        }
      });
      renderTreeCanvasOnly();
      renderInspector();
      scheduleDrawEdges();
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
