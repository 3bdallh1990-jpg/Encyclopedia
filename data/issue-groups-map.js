/* مصدر الحقيقة الموحّد لخريطة تجميع المسائل الأصولية عبر الأقسام الثلاثة (تطور المسائل • الشرح الموحّد • الشروح التسعة) */
(function () {
  'use strict';

  const RAW = {
    schema: 'encyclopedia_issue_groups_v1',
    version: '1.0.0',
    groups: [
      {
        group_id: 'grp_001_009',
        status: 'active',
        pilot: true,
        suggestion_ref: 'SUG-20261229-6950',
        primary_issue: 1,
        primary_key: '1',
        book_index: 1,
        book_title: 'المقدمة المنطقية',
        chapter_index: 1,
        chapter_title: 'مقدمة (مبادئ علم أصول الفقه)',
        issue_numbers: [1, 2, 3, 4, 5, 6, 7, 8, 9],
        display_range: '[1–9]',
        title: 'مبادئ علم أصول الفقه: موضوع العلم، وتعريف «الأصل» و«الفقه» و«أصول الفقه»',
        short_title: 'مبادئ علم أصول الفقه وتعريفه وموضوعه',
        mutairi_marginal_title: 'موضوع العلم • الأصل • الفقه والفقيه • أصول الفقه والأصولي',
        printed_pages: [21, 22],
        axes: [
          {
            axis_index: 1,
            id: 'axis_1',
            title: 'موضوع العلم وما يتوقف عليه طلبه',
            issues: [1, 2, 3],
            range_label: '[1–3]',
            expected_tatawwur_entries: 15
          },
          {
            axis_index: 2,
            id: 'axis_2',
            title: 'تعريف «الأصل» وإطلاقاته',
            issues: [4, 5],
            range_label: '[4–5]',
            expected_tatawwur_entries: 14
          },
          {
            axis_index: 3,
            id: 'axis_3',
            title: 'تعريف «الفقه» و«الفقيه»',
            issues: [6, 7],
            range_label: '[6–7]',
            expected_tatawwur_entries: 21
          },
          {
            axis_index: 4,
            id: 'axis_4',
            title: 'تعريف «أصول الفقه» لقباً و«الأصولي»',
            issues: [8, 9],
            range_label: '[8–9]',
            expected_tatawwur_entries: 19
          }
        ]
      }
    ]
  };

  const byPrimaryKey = {};
  const byMemberIssue = {};
  const byGroupId = {};

  RAW.groups.forEach(g => {
    if (g.status !== 'active') return;
    byPrimaryKey[String(g.primary_key)] = g;
    byGroupId[g.group_id] = g;
    (g.axes || []).forEach(ax => {
      (ax.issues || []).forEach(num => {
        byMemberIssue[String(num)] = {
          group: g,
          axis: ax,
          axisIndex: ax.axis_index,
          isPrimary: Number(num) === Number(g.primary_issue)
        };
      });
    });
  });

  function resolveKey(rawKey) {
    const k = String(rawKey == null ? '' : rawKey).trim();
    const hit = byMemberIssue[k];
    if (!hit) {
      return {
        key: k,
        isGrouped: false,
        group: null,
        axis: null,
        axisIndex: null,
        memberNum: /^\d+$/.test(k) ? Number(k) : null,
        isSecondary: false
      };
    }
    return {
      key: String(hit.group.primary_key),
      isGrouped: true,
      group: hit.group,
      axis: hit.axis,
      axisIndex: hit.axisIndex,
      memberNum: Number(k),
      isSecondary: !hit.isPrimary
    };
  }

  function getGroupByPrimary(key) {
    return byPrimaryKey[String(key)] || null;
  }

  function isSecondaryMember(numOrKey) {
    const hit = byMemberIssue[String(numOrKey)];
    return Boolean(hit && !hit.isPrimary);
  }

  function getAxisForMember(numOrKey) {
    const hit = byMemberIssue[String(numOrKey)];
    return hit ? hit.axis : null;
  }

  window.ISSUE_GROUPS_MAP = {
    schema: RAW.schema,
    version: RAW.version,
    groups: RAW.groups,
    byPrimaryKey,
    byMemberIssue,
    byGroupId,
    resolveKey,
    getGroupByPrimary,
    isSecondaryMember,
    getAxisForMember
  };
})();
