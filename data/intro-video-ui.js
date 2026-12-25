/* ==========================================================================
 * المشغّل التفاعلي للفيديو التعريفي والتعليمي — موسوعة الأصول الحنبلية (03:08 / 188 ثانية)
 * - لوحات مائية فاتحة حقيقية (البيج العسلي والتركوازي الفاتح والذهبي الدافئ)
 * - الشعار الرسمي الجديد للموسوعة + «إعداد: عبد الله أحمد الحريتي» بلا ألقاب
 * - لقطات حية كاملة غير مقصوصة (contain) داخل إطار متصفح فاتح أنيق
 * - تعليق صوتي عربي فصيح مضبوط بالشكل بلا موسيقى إطلاقاً (narration.mp3)
 * ========================================================================== */
(function () {
  'use strict';

  const TOTAL_DURATION = 188.04;
  const ASSET_BASE = './assets/intro-video/';

  function assetUrl(file) {
    const raw = ASSET_BASE + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  function brandLogoUrl(file) {
    const raw = './assets/' + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  const CHAPTERS = [
    { id: 1, num: '١', start: 0.0, end: 29.84, label: 'المدخل وعن الموسوعة', fullTitle: 'المشهد الأول: المدخل وعن الموسوعة' },
    { id: 2, num: '٢', start: 29.84, end: 54.96, label: 'المسارات والأقسام', fullTitle: 'المشهد الثاني: المسارات وبوابة الأقسام الثمانية' },
    { id: 3, num: '٣', start: 54.96, end: 110.68, label: 'الأقسام ١ إلى ٥', fullTitle: 'المشهد الثالث: الأقسام التأسيسية والشروح (١ إلى ٥)' },
    { id: 4, num: '٤', start: 110.68, end: 144.25, label: 'الأقسام ٦ إلى ٨', fullTitle: 'المشهد الرابع: أدوات البحث المعمّق والمرجعية (٦ إلى ٨)' },
    { id: 5, num: '٥', start: 144.25, end: 170.7, label: 'رحلة الباحث', fullTitle: 'المشهد الخامس: التكامل العملي في رحلة الباحث' },
    { id: 6, num: '٦', start: 170.7, end: 188.04, label: 'الخاتمة', fullTitle: 'المشهد السادس: الخاتمة' }
  ];

  // 24 choreographed shots synced to the exact spoken duration of each scene (<= 1.35s transitions)
  const SHOTS = [
    // Scene 1: 0.00 - 29.84 (المدخل وعن الموسوعة)
    {
      start: 0.0, end: 14.27, scene: 1, kind: 'watercolor', bg: 'wc_01_intro.webp', img: 'wc_01_intro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.05, x: 0, y: -0.8 },
      heroCard: {
        kicker: 'الفيديو التعريفي والتعليمي الرسمي',
        title: 'موسوعة الأصول الحنبلية',
        sub: 'إعداد: عبد الله أحمد الحريتي'
      }
    },
    {
      start: 14.27, end: 19.91, scene: 1, kind: 'ui', bg: 'wc_01_intro.webp', img: 'ui_01_home_about.webp',
      badge: 'الصفحة الرئيسة • الشعار الرسمي وعن الموسوعة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0, y: -1.0 },
      cursor: { from: [65, 36], to: [50, 62], clickAt: 0.72 }
    },
    {
      start: 19.91, end: 29.84, scene: 1, kind: 'ui', bg: 'wc_01_intro.webp', img: 'ui_01b_home_about_card.webp',
      badge: 'عن الموسوعة • الأصالة والتحقيق وسهولة الوصول',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0, y: -1.2 },
      cursor: { from: [72, 34], to: [38, 52], clickAt: 0.75 }
    },

    // Scene 2: 29.84 - 54.96 (المسارات وبوابة الأقسام الثمانية)
    {
      start: 29.84, end: 38.7, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_02_home_paths.webp',
      badge: 'قسم المسارات • مسارات منهجية لمختلف المستويات',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0, y: 1.4 },
      cursor: { from: [74, 42], to: [50, 44], clickAt: 0.68 }
    },
    {
      start: 38.7, end: 45.37, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_02_home_paths.webp',
      badge: 'التأسيس والتدرّج • الدراسة المنهجية • البحث المقارن',
      from: { s: 1.04, x: 1.2, y: 1.6 }, to: { s: 1.1, x: -1.2, y: 1.8 },
      cursor: { from: [72, 43], to: [28, 44], clickAt: 0.7 }
    },
    {
      start: 45.37, end: 54.96, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_03_home_sections.webp',
      badge: 'أقسام الموسوعة الأصولية الثمانية • شريط التنقّل وبطاقات الأقسام',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0, y: -2.2 },
      cursor: { from: [78, 62], to: [26, 70], clickAt: 0.74 }
    },

    // Scene 3: 54.96 - 110.68 (الأقسام من الأول إلى الخامس)
    {
      start: 54.96, end: 67.72, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_04_mushajjarat_tree.webp',
      badge: '١. مشجّرات مختصر التحرير • أطلس بصري تفاعلي للأبواب والمسائل',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.08, x: 0.8, y: -1.6 },
      cursor: { from: [64, 62], to: [44, 52], clickAt: 0.72 }
    },
    {
      start: 67.72, end: 72.37, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'التكبير والتفرّع والانتقال المباشر إلى كل مسألة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.09, x: 1.2, y: -1.0 },
      cursor: { from: [56, 48], to: [40, 44], clickAt: 0.64 }
    },
    {
      start: 72.37, end: 78.05, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_06_haqiba.webp',
      badge: '٢. حقيبة النظم الصغير • ضبط الأصول الميسّرة حفظاً وفهماً',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.2 },
      cursor: { from: [70, 38], to: [46, 52], clickAt: 0.66 }
    },
    {
      start: 78.05, end: 85.9, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_07_nizam.webp',
      badge: '٣. نظام الأصول • القواعد والضوابط الأصولية في موادّ نظامية محرّرة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.8, y: -1.2 },
      cursor: { from: [66, 40], to: [42, 56], clickAt: 0.68 }
    },
    {
      start: 85.9, end: 94.81, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_08_sharh_intro.webp',
      badge: '٤. الشرح الموحّد • المنهجية السداسية وتحميل PDF و Word',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 1.2, y: 1.4 },
      cursor: { from: [60, 44], to: [30, 22], clickAt: 0.68 }
    },
    {
      start: 94.81, end: 99.32, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_09_sharh_roadmap.webp',
      badge: 'فهرس «خريطة الأبواب» الشامل لـ ١٥٠ مسألة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.2 },
      cursor: { from: [76, 30], to: [56, 52], clickAt: 0.65 }
    },
    {
      start: 99.32, end: 104.6, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_11_shuruh_roadmap.webp',
      badge: '٥. الشروح التسعة • خريطة الأبواب والانتقال الفوري',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.0 },
      cursor: { from: [74, 28], to: [52, 52], clickAt: 0.66 }
    },
    {
      start: 104.6, end: 110.68, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_12_shuruh_detail.webp',
      badge: 'مقارنة مباشرة بين تسعةٍ من أمهات الشروح الحنبلية المعتمدة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.08, x: 0.8, y: -1.4 },
      cursor: { from: [60, 52], to: [42, 66], clickAt: 0.65 }
    },

    // Scene 4: 110.68 - 144.25 (الأقسام من السادس إلى الثامن)
    {
      start: 110.68, end: 119.82, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_13_tatawwur.webp',
      badge: '٦. تطور المسائل • تتبّع تاريخ المسألة الأصولية وتحريراتها عبر العصور',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.2 },
      cursor: { from: [70, 42], to: [44, 56], clickAt: 0.65 }
    },
    {
      start: 119.82, end: 127.66, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_14_glossary.webp',
      badge: '٧. المصطلحات • معجم دقيق للحدود والتعريفات مع البحث الفوري',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.8, y: -1.2 },
      cursor: { from: [68, 30], to: [46, 54], clickAt: 0.58 }
    },
    {
      start: 127.66, end: 133.63, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_15_aalam_masadir.webp',
      badge: '٨. الأعلام والمصادر • تراجم أئمة المذهب الحنبلي',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.8, y: -1.0 },
      cursor: { from: [68, 46], to: [36, 36], clickAt: 0.7 }
    },
    {
      start: 133.63, end: 144.25, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_16_masadir_books.webp',
      badge: 'بطاقات المصادر الأصولية المعتمدة • التحبير وشرح الكوكب المنير والذخر الحرير',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.6 },
      cursor: { from: [66, 62], to: [36, 66], clickAt: 0.64 }
    },

    // Scene 5: 144.25 - 170.70 (التكامل العملي في رحلة الباحث)
    {
      start: 144.25, end: 153.14, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'رحلة الباحث • ١) تصوّر المسألة بصرياً في مشجّرات مختصر التحرير',
      journeyStep: 1,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.08, x: 1.0, y: -1.0 },
      cursor: { from: [58, 48], to: [40, 44], clickAt: 0.66 }
    },
    {
      start: 153.14, end: 158.34, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_10_sharh_detail.webp',
      badge: 'رحلة الباحث • ٢) الخلاصة المحرّرة في الشرح الموحّد',
      journeyStep: 2,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.8, y: -1.4 },
      cursor: { from: [54, 42], to: [48, 58], clickAt: 0.64 }
    },
    {
      start: 158.34, end: 162.04, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_12_shuruh_detail.webp',
      badge: 'رحلة الباحث • ٣) التوسّع في أقوال الشُرّاح عبر الشروح التسعة',
      journeyStep: 3,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.4 },
      cursor: { from: [52, 52], to: [44, 66], clickAt: 0.6 }
    },
    {
      start: 162.04, end: 166.1, scene: 5, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_14_glossary.webp',
      badge: 'رحلة الباحث • ٤) توثيق الحدود من قسم المصطلحات',
      journeyStep: 4,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.8, y: -1.2 },
      cursor: { from: [64, 38], to: [48, 54], clickAt: 0.6 }
    },
    {
      start: 166.1, end: 170.7, scene: 5, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_16_masadir_books.webp',
      badge: 'رحلة الباحث • ٥) توثيق المراجع من الأعلام والمصادر',
      journeyStep: 5,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: -0.8, y: -1.4 },
      cursor: { from: [62, 58], to: [36, 64], clickAt: 0.62 }
    },

    // Scene 6: 170.70 - 188.04 (الخاتمة)
    {
      start: 170.7, end: 188.04, scene: 6, kind: 'watercolor', bg: 'wc_06_outro.webp', img: 'wc_06_outro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.05, x: 0, y: -0.6 },
      outroCard: true
    }
  ];

  // Exact millisecond-verified Arabic subtitle cues aligned verbatim to assets/intro-video/narration.mp3
  const SUBTITLES = [
    { scene: 1, start: 0.85, end: 14.08, text: 'بسم الله الرحمن الرحيم. موسوعة الأصول الحنبلية منصّةٌ علميةٌ رقميةٌ متخصصة، تُعنى بجمع أصول فقه السادة الحنابلة وتحرير مسائله وتقريب متونه وشروحه،' },
    { scene: 1, start: 14.46, end: 19.72, text: 'في بيئةٍ تفاعليةٍ تجمع بين دقة التحقيق العلميّ وسهولة الوصول.' },
    { scene: 1, start: 20.1, end: 28.94, text: 'تستقبلك الصفحة الرئيسة بنبذةٍ وافيةٍ عن الموسوعة ورؤيتها في تذليل الصناعة الأصولية لطلاب العلم والباحثين.' },
    { scene: 2, start: 30.29, end: 38.51, text: 'ومن الواجهة الرئيسة ينطلق الدارس عبر مساراتٍ منهجيةٍ مصمّمة بعناية لتناسب مختلف المستويات،' },
    { scene: 2, start: 38.89, end: 45.18, text: 'سواءٌ أكان طالباً يبتغي التأسيس والتدرّج، أم باحثاً يقصد الاستقصاء والمقارنة،' },
    { scene: 2, start: 45.56, end: 54.06, text: 'ثم تنتظم أمامه أقسام الموسوعة الأصولية الثمانية في شريط التنقّل وبطاقات الأقسام بتسلسلٍ علميٍّ محكم.' },
    { scene: 3, start: 55.41, end: 67.53, text: 'يتصدّر هذه الأقسام قسم «مشجّرات مختصر التحرير»؛ وهو أطلسٌ بصريٌّ تفاعليٌّ يحوّل الأبواب والتقاسيم الأصولية إلى خرائط شجرية متمايزة الألوان،' },
    { scene: 3, start: 67.91, end: 72.18, text: 'تدعم التكبير والتفرّع والانتقال المباشر إلى كل مسألة.' },
    { scene: 3, start: 72.56, end: 77.86, text: 'ويليه قسم «حقيبة النظم الصغير» لضبط الأصول الميسّرة حفظاً وفهماً،' },
    { scene: 3, start: 78.24, end: 85.71, text: 'ثم قسم «نظام الأصول» الذي يصوغ القواعد والضوابط الأصولية في موادَّ نظامية مرتّبة ومحرّرة.' },
    { scene: 3, start: 86.09, end: 94.62, text: 'ثم يأتي قسم «الشرح الموحّد»، مستهلاً بالتعريف بمنهجيته وإتاحة تحميله كاملاً بصيغتَي PDF و Word،' },
    { scene: 3, start: 95.0, end: 99.13, text: 'مع فهرس «خريطة الأبواب» الشامل لمائةٍ وخمسين مسألة.' },
    { scene: 3, start: 99.51, end: 109.78, text: 'وإلى جانبه قسم «الشروح التسعة»، الذي يفتح آفاق المقارنة المباشرة بين تسعةٍ من أمهات الشروح الحنبلية المعتمدة بنقرة واحدة.' },
    { scene: 4, start: 111.13, end: 119.63, text: 'وفي ميدان البحث المعمّق، يتيح قسم «تطور المسائل» تتبّع تاريخ المسألة الأصولية وتحريراتها عبر العصور،' },
    { scene: 4, start: 120.01, end: 127.47, text: 'بينما يوفّر قسم «المصطلحات» معجماً دقيقاً للحدود والتعريفات الأصولية مع خاصية البحث الفوريّ.' },
    { scene: 4, start: 127.85, end: 133.44, text: 'ويُتوّج ذلك بقسم «الأعلام والمصادر»، الذي يضم تراجم أئمة المذهب،' },
    { scene: 4, start: 133.82, end: 143.35, text: 'وبطاقاتٍ تعريفيةً ثريةً بالمصادر الأصولية المعتمدة، كالتحبير، وشرح الكوكب المنير، والذخر الحرير، وغيرها.' },
    { scene: 5, start: 144.7, end: 152.95, text: 'أما التكامل العمليّ في رحلة الباحث داخل الموسوعة، فيبدأ بتصوّر المسألة بصرياً في «مشجّرات مختصر التحرير»،' },
    { scene: 5, start: 153.33, end: 158.15, text: 'ثم النقر عليها لمطالعة خلاصتها المحرّرة في «الشرح الموحّد»،' },
    { scene: 5, start: 158.53, end: 161.85, text: 'والتوسّع في أقوال الشُرّاح عبر «الشروح التسعة»،' },
    { scene: 5, start: 162.23, end: 169.8, text: 'ثم توثيق حدودها ومراجعها من قسمَي «المصطلحات» و«الأعلام والمصادر» في تجربةٍ بحثيةٍ مترابطة.' },
    { scene: 6, start: 171.15, end: 180.81, text: 'موسوعة الأصول الحنبلية، إعداد عبد الله أحمد الحريتي، متاحةٌ مجاناً لخدمة الباحثين وطلاب العلم الشرعي في كل مكان.' },
    { scene: 6, start: 181.19, end: 186.39, text: 'تصفّح أقسامها الثمانية الآن، واجعل أصول الحنابلة بين يديك.' }
  ];

  const JOURNEY_STEPS = [
    '١. المشجّرات',
    '٢. الشرح الموحّد',
    '٣. الشروح التسعة',
    '٤. المصطلحات',
    '٥. الأعلام والمصادر'
  ];

  const vState = {
    started: false,
    playing: false,
    ended: false,
    currentTime: 0,
    volume: 1,
    muted: false,
    subtitlesOn: true,
    fullscreen: false,
    activeShotIdx: -1,
    activeChapterId: 1,
    activeSubIdx: -1,
    audioReady: false,
    audioFailed: false,
    rafId: null,
    lastPerfTs: 0,
    prefetched: new Set(),
    activeLayer: 0
  };

  let audioEl = null;

  function fmtTime(sec) {
    const s = Math.max(0, Math.min(Math.round(TOTAL_DURATION), Math.floor(sec)));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function easeInOut(t) {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  }

  function findShotIndex(t) {
    for (let i = 0; i < SHOTS.length; i++) {
      if (t >= SHOTS[i].start && t < SHOTS[i].end) return i;
    }
    return SHOTS.length - 1;
  }

  function findChapter(t) {
    for (let i = 0; i < CHAPTERS.length; i++) {
      if (t >= CHAPTERS[i].start && t < CHAPTERS[i].end) return CHAPTERS[i];
    }
    return CHAPTERS[CHAPTERS.length - 1];
  }

  function findSubtitleIndex(t) {
    for (let i = 0; i < SUBTITLES.length; i++) {
      if (t >= SUBTITLES[i].start && t <= SUBTITLES[i].end + 0.25) return i;
    }
    return -1;
  }

  function prefetchShotImages(fromIdx) {
    for (let i = fromIdx; i < Math.min(SHOTS.length, fromIdx + 4); i++) {
      [SHOTS[i].img, SHOTS[i].bg].forEach(f => {
        if (!f || vState.prefetched.has(f)) return;
        vState.prefetched.add(f);
        const im = new Image();
        im.decoding = 'async';
        im.src = assetUrl(f);
      });
    }
  }

  function ensureAudio() {
    if (audioEl) return audioEl;
    audioEl = document.getElementById('ivAudioEl');
    if (!audioEl) {
      audioEl = document.createElement('audio');
      audioEl.id = 'ivAudioEl';
      audioEl.preload = 'none';
      audioEl.style.display = 'none';
      document.body.appendChild(audioEl);
    }
    if (!audioEl.dataset.srcLoaded) {
      audioEl.src = assetUrl('narration.mp3');
      audioEl.dataset.srcLoaded = '1';
      audioEl.volume = vState.muted ? 0 : vState.volume;
      audioEl.addEventListener('canplay', () => { vState.audioReady = true; });
      audioEl.addEventListener('error', () => { vState.audioFailed = true; });
      audioEl.addEventListener('ended', () => {
        vState.playing = false;
        vState.ended = true;
        vState.currentTime = TOTAL_DURATION;
        syncUI(true);
      });
    }
    return audioEl;
  }

  function buildOverlayHtml(shot) {
    if (shot.heroCard) {
      return `
        <div class="iv-center-card iv-center-card--hero">
          <div class="iv-brand-logo-wrap">
            <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="الشعار الرسمي لموسوعة الأصول الحنبلية" width="160" height="169" decoding="async" />
          </div>
          <div class="iv-card-kicker">${shot.heroCard.kicker}</div>
          <div class="iv-card-title">${shot.heroCard.title}</div>
          <div class="iv-card-divider" aria-hidden="true"><span>◆</span></div>
          <div class="iv-card-sub">${shot.heroCard.sub}</div>
          <div class="iv-card-pills">
            <span>بدون موسيقى</span>
            <span>تعليق عربي فصيح</span>
            <span>٨ أقسام منهجية</span>
          </div>
        </div>
      `;
    }
    if (shot.outroCard) {
      return `
        <div class="iv-center-card iv-center-card--hero">
          <div class="iv-brand-logo-wrap">
            <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="الشعار الرسمي لموسوعة الأصول الحنبلية" width="160" height="169" decoding="async" />
          </div>
          <div class="iv-card-kicker">مجاناً لخدمة الباحثين وطلاب العلم الشرعي</div>
          <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
          <div class="iv-card-divider" aria-hidden="true"><span>◆</span></div>
          <div class="iv-card-sub">إعداد: عبد الله أحمد الحريتي</div>
          <div class="iv-card-pills">
            <span>قراءة وبحث وتحميل مجاني</span>
            <span>١٥٠ مسألة • ٥٧٦ جزئية</span>
            <span>٩ شروح معتمدة</span>
          </div>
          <div class="iv-outro-actions">
            <button type="button" class="iv-cta-primary" data-iv-explore="roadmap">ابدأ من المشجّرات ←</button>
            <button type="button" class="iv-cta-secondary" data-iv-action="replay">إعادة العرض ↻</button>
          </div>
        </div>
      `;
    }
    return '';
  }

  function buildJourneyRibbonHtml(stepNum) {
    if (!stepNum) return '';
    return `
      <div class="iv-journey-ribbon">
        ${JOURNEY_STEPS.map((lbl, idx) => {
          const n = idx + 1;
          const cls = n === stepNum ? 'is-current' : (n < stepNum ? 'is-done' : '');
          return `<span class="iv-journey-step ${cls}">${lbl}</span>`;
        }).join('<span class="iv-journey-arrow" aria-hidden="true">←</span>')}
      </div>
    `;
  }

  function applyShot(shotIdx) {
    const shot = SHOTS[shotIdx];
    if (!shot) return;
    vState.activeShotIdx = shotIdx;
    prefetchShotImages(shotIdx);

    const layerA = document.getElementById('ivLayerA');
    const layerB = document.getElementById('ivLayerB');
    const bgA = document.getElementById('ivBgA');
    const bgB = document.getElementById('ivBgB');
    const imgA = document.getElementById('ivImgA');
    const imgB = document.getElementById('ivImgB');
    if (!layerA || !layerB || !bgA || !bgB || !imgA || !imgB) return;

    const nextLayerIdx = vState.activeLayer === 0 ? 1 : 0;
    const inLayer = nextLayerIdx === 0 ? layerA : layerB;
    const outLayer = nextLayerIdx === 0 ? layerB : layerA;
    const inBg = nextLayerIdx === 0 ? bgA : bgB;
    const inImg = nextLayerIdx === 0 ? imgA : imgB;

    const bgFile = shot.bg || shot.img;
    if (inBg.getAttribute('data-file') !== bgFile) {
      inBg.src = assetUrl(bgFile);
      inBg.setAttribute('data-file', bgFile);
    }
    if (shot.kind === 'ui' && inImg.getAttribute('data-file') !== shot.img) {
      inImg.src = assetUrl(shot.img);
      inImg.setAttribute('data-file', shot.img);
    }

    inLayer.dataset.kind = shot.kind;
    inLayer.classList.add('is-active');
    outLayer.classList.remove('is-active');
    vState.activeLayer = nextLayerIdx;

    // Corner scene badge
    const badgeEl = document.getElementById('ivCornerBadge');
    if (badgeEl) {
      if (shot.badge) {
        badgeEl.textContent = shot.badge;
        badgeEl.classList.remove('hidden');
      } else {
        badgeEl.classList.add('hidden');
      }
    }

    // Center title / outro overlay
    const centerEl = document.getElementById('ivCenterOverlay');
    if (centerEl) {
      const html = buildOverlayHtml(shot);
      centerEl.innerHTML = html;
      centerEl.classList.toggle('hidden', !html);
    }

    // Practical journey step ribbon (Scene 5)
    const journeyEl = document.getElementById('ivJourneyHost');
    if (journeyEl) {
      const jHtml = buildJourneyRibbonHtml(shot.journeyStep);
      journeyEl.innerHTML = jHtml;
      journeyEl.classList.toggle('hidden', !jHtml);
    }
  }

  function updateShotMotion(t) {
    const shot = SHOTS[vState.activeShotIdx];
    if (!shot) return;
    const dur = Math.max(0.1, shot.end - shot.start);
    const p = Math.max(0, Math.min(1, (t - shot.start) / dur));
    const eased = easeInOut(p);

    const activeBg = vState.activeLayer === 0
      ? document.getElementById('ivBgA')
      : document.getElementById('ivBgB');
    const activeImg = vState.activeLayer === 0
      ? document.getElementById('ivImgA')
      : document.getElementById('ivImgB');

    const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const targetEl = shot.kind === 'watercolor' ? activeBg : activeImg;
    if (targetEl) {
      if (prefersReduced) {
        targetEl.style.transform = `scale(${shot.from.s.toFixed(3)}) translate3d(0%, 0%, 0)`;
      } else {
        const s = lerp(shot.from.s, shot.to.s, eased);
        const x = lerp(shot.from.x, shot.to.x, eased);
        const y = lerp(shot.from.y, shot.to.y, eased);
        targetEl.style.transform = `scale(${s.toFixed(4)}) translate3d(${x.toFixed(2)}%, ${y.toFixed(2)}%, 0)`;
      }
    }
    if (shot.kind === 'ui' && activeBg) {
      activeBg.style.transform = 'scale(1.02) translate3d(0%, 0%, 0)';
    }

    // Animated interactive pointer cursor on UI shots
    const cursorEl = document.getElementById('ivPointer');
    if (cursorEl) {
      if (shot.cursor && !prefersReduced && vState.started) {
        const cp = Math.max(0, Math.min(1, p / 0.82));
        const ce = easeInOut(cp);
        const cx = lerp(shot.cursor.from[0], shot.cursor.to[0], ce);
        const cy = lerp(shot.cursor.from[1], shot.cursor.to[1], ce);
        cursorEl.classList.remove('hidden');
        cursorEl.style.left = `${cx.toFixed(2)}%`;
        cursorEl.style.top = `${cy.toFixed(2)}%`;
        const clickAt = shot.cursor.clickAt || 0.7;
        const clicking = p >= clickAt && p <= clickAt + 0.14;
        cursorEl.classList.toggle('is-clicking', clicking);
      } else {
        cursorEl.classList.add('hidden');
        cursorEl.classList.remove('is-clicking');
      }
    }
  }

  function syncUI(forceShot) {
    const t = Math.max(0, Math.min(TOTAL_DURATION, vState.currentTime));

    const poster = document.getElementById('ivPosterOverlay');
    if (poster) poster.classList.toggle('hidden', vState.started);

    const sIdx = findShotIndex(t);
    if (forceShot || sIdx !== vState.activeShotIdx) {
      applyShot(sIdx);
    }
    updateShotMotion(t);

    const chap = findChapter(t);
    if (chap.id !== vState.activeChapterId || forceShot) {
      vState.activeChapterId = chap.id;
      document.querySelectorAll('.iv-chap-pill').forEach(btn => {
        const active = Number(btn.dataset.ivChapter) === chap.id;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-current', active ? 'true' : 'false');
      });
    }

    const subEl = document.getElementById('ivSubtitleBar');
    if (subEl) {
      const subIdx = findSubtitleIndex(t);
      if (subIdx !== vState.activeSubIdx || forceShot) {
        vState.activeSubIdx = subIdx;
        subEl.textContent = subIdx >= 0 ? SUBTITLES[subIdx].text : '';
      }
      const showSub = vState.started && vState.subtitlesOn && subIdx >= 0;
      subEl.classList.toggle('is-visible', showSub);
    }

    const pct = (t / TOTAL_DURATION) * 100;
    const fillEl = document.getElementById('ivProgressFill');
    if (fillEl) fillEl.style.width = `${pct.toFixed(3)}%`;

    const rangeEl = document.getElementById('ivSeekRange');
    if (rangeEl) {
      rangeEl.value = String(t.toFixed(2));
      rangeEl.style.setProperty('--control-value', String(t.toFixed(2)));
      rangeEl.setAttribute('aria-valuetext', `${fmtTime(t)} — ${chap.label}`);
    }

    const timeEl = document.getElementById('ivTimeReadout');
    if (timeEl) timeEl.textContent = `${fmtTime(t)} / ${fmtTime(TOTAL_DURATION)}`;

    const playStateKey = vState.playing ? 'playing' : (vState.ended ? 'ended' : 'paused');
    const playBtn = document.getElementById('ivPlayPauseBtn');
    if (playBtn && playBtn.dataset.stateKey !== playStateKey) {
      playBtn.dataset.stateKey = playStateKey;
      playBtn.innerHTML = vState.playing
        ? '<span aria-hidden="true">❚❚</span><span class="hidden sm:inline">إيقاف</span>'
        : (vState.ended
          ? '<span aria-hidden="true">↻</span><span class="hidden sm:inline">إعادة</span>'
          : '<span aria-hidden="true">▶</span><span class="hidden sm:inline">تشغيل</span>');
      playBtn.setAttribute('aria-label', vState.playing ? 'إيقاف مؤقت' : 'تشغيل الفيديو');
    }

    const isSilent = vState.muted || vState.volume <= 0.01;
    const muteKey = isSilent ? 'muted' : (vState.volume < 0.5 ? 'low' : 'high');
    const muteBtn = document.getElementById('ivMuteBtn');
    if (muteBtn && muteBtn.dataset.stateKey !== muteKey) {
      muteBtn.dataset.stateKey = muteKey;
      muteBtn.textContent = isSilent ? '🔇' : (vState.volume < 0.5 ? '🔉' : '🔊');
      muteBtn.setAttribute('aria-label', isSilent ? 'إلغاء كتم الصوت' : 'كتم الصوت');
      muteBtn.setAttribute('aria-pressed', isSilent ? 'true' : 'false');
    }

    const volSlider = document.getElementById('ivVolumeRange');
    if (volSlider) {
      const vVal = String(vState.muted ? 0 : Math.round(vState.volume * 100));
      if (volSlider.dataset.lastVal !== vVal) {
        volSlider.dataset.lastVal = vVal;
        volSlider.value = vVal;
        volSlider.style.setProperty('--control-value', vVal);
      }
    }

    const ccKey = vState.subtitlesOn ? 'on' : 'off';
    const ccBtn = document.getElementById('ivCcBtn');
    if (ccBtn && ccBtn.dataset.stateKey !== ccKey) {
      ccBtn.dataset.stateKey = ccKey;
      ccBtn.classList.toggle('is-active', vState.subtitlesOn);
      ccBtn.setAttribute('aria-pressed', vState.subtitlesOn ? 'true' : 'false');
    }

    const fsKey = vState.fullscreen ? 'fs' : 'normal';
    const fsBtn = document.getElementById('ivFsBtn');
    if (fsBtn && fsBtn.dataset.stateKey !== fsKey) {
      fsBtn.dataset.stateKey = fsKey;
      fsBtn.textContent = vState.fullscreen ? '✕' : '⛶';
      fsBtn.setAttribute('aria-label', vState.fullscreen ? 'إنهاء ملء الشاشة' : 'ملء الشاشة');
    }
  }

  function tick(ts) {
    if (!vState.playing) {
      vState.rafId = null;
      return;
    }
    const audio = ensureAudio();
    const audioDiff = (audio && !isNaN(audio.currentTime))
      ? Math.abs(audio.currentTime - vState.currentTime)
      : Infinity;
    const useAudioClock = Boolean(
      audio &&
      !vState.audioFailed &&
      !audio.paused &&
      audio.readyState >= 2 &&
      audioDiff < 1.35
    );
    if (useAudioClock) {
      vState.currentTime = Math.min(TOTAL_DURATION, audio.currentTime);
    } else {
      const dt = vState.lastPerfTs ? Math.min(0.1, (ts - vState.lastPerfTs) / 1000) : 0;
      vState.currentTime = Math.min(TOTAL_DURATION, vState.currentTime + dt);
      if (audio && !vState.audioFailed && !audio.paused && audio.seekable && audio.seekable.length > 0) {
        const maxSeek = audio.seekable.end(audio.seekable.length - 1);
        if (maxSeek >= vState.currentTime + 0.5 && audioDiff >= 1.35 && (!vState.lastSeekSyncTs || ts - vState.lastSeekSyncTs > 800)) {
          vState.lastSeekSyncTs = ts;
          try { audio.currentTime = vState.currentTime; } catch (e) {}
        }
      }
    }
    vState.lastPerfTs = ts;

    if (vState.currentTime >= TOTAL_DURATION) {
      vState.playing = false;
      vState.ended = true;
      if (audio && !audio.paused) audio.pause();
      syncUI(true);
      vState.rafId = null;
      return;
    }

    syncUI(false);
    vState.rafId = requestAnimationFrame(tick);
  }

  function startPlayback(fromSec) {
    vState.started = true;
    vState.ended = false;
    if (typeof fromSec === 'number') {
      vState.currentTime = Math.max(0, Math.min(TOTAL_DURATION - 0.1, fromSec));
    } else if (vState.currentTime >= TOTAL_DURATION - 0.2) {
      vState.currentTime = 0;
    }
    const audio = ensureAudio();
    audio.volume = vState.muted ? 0 : vState.volume;
    try {
      if (audio.readyState >= 1 && Math.abs((audio.currentTime || 0) - vState.currentTime) > 0.25) {
        audio.currentTime = vState.currentTime;
      }
      const p = audio.play();
      if (p && typeof p.catch === 'function') {
        p.catch(() => {});
      }
    } catch (e) {}

    vState.playing = true;
    vState.lastPerfTs = performance.now();
    syncUI(true);
    if (!vState.rafId) {
      vState.rafId = requestAnimationFrame(tick);
    }
  }

  function pausePlayback() {
    vState.playing = false;
    if (audioEl && !audioEl.paused) {
      try { audioEl.pause(); } catch (e) {}
    }
    if (vState.rafId) {
      cancelAnimationFrame(vState.rafId);
      vState.rafId = null;
    }
    syncUI(false);
  }

  function seekTo(sec, autoPlay) {
    const target = Math.max(0, Math.min(TOTAL_DURATION - 0.05, Number(sec) || 0));
    vState.started = true;
    vState.ended = false;
    vState.currentTime = target;
    vState.lastPerfTs = performance.now();
    const audio = ensureAudio();
    try {
      if (audio.readyState >= 1) {
        audio.currentTime = target;
      } else {
        audio.addEventListener('loadedmetadata', () => {
          try { audio.currentTime = vState.currentTime; } catch (e) {}
        }, { once: true });
      }
    } catch (e) {}
    if (autoPlay) {
      startPlayback(target);
    } else {
      syncUI(true);
    }
  }

  function toggleFullscreen() {
    const shell = document.getElementById('ivPlayerShell');
    if (!shell) return;
    const fsEl = document.fullscreenElement || document.webkitFullscreenElement;
    if (!vState.fullscreen) {
      vState.fullscreen = true;
      shell.classList.add('is-fullscreen');
      if (shell.requestFullscreen) {
        shell.requestFullscreen().catch(() => {});
      } else if (shell.webkitRequestFullscreen) {
        try { shell.webkitRequestFullscreen(); } catch (e) {}
      }
    } else {
      vState.fullscreen = false;
      shell.classList.remove('is-fullscreen');
      if (fsEl) {
        if (document.exitFullscreen) document.exitFullscreen().catch(() => {});
        else if (document.webkitExitFullscreen) try { document.webkitExitFullscreen(); } catch (e) {}
      }
    }
    syncUI(false);
  }

  function layerHtml(suffix, active, kind, bgFile, uiFile) {
    return `
      <div id="ivLayer${suffix}" class="iv-layer${active ? ' is-active' : ''}" data-kind="${kind}">
        <img id="ivBg${suffix}" class="iv-layer-bg" src="${assetUrl(bgFile)}" data-file="${bgFile}" alt="" loading="lazy" decoding="async" />
        <div class="iv-browser-frame">
          <div class="iv-browser-chrome" aria-hidden="true">
            <span class="iv-browser-dots"><span></span><span></span><span></span></span>
            <span class="iv-browser-url">3bdallh1990-jpg.github.io/Encyclopedia</span>
            <span style="width:28px"></span>
          </div>
          <div class="iv-browser-viewport">
            <img id="ivImg${suffix}" class="iv-layer-img" src="${assetUrl(uiFile)}" data-file="${uiFile}" alt="لقطة كاملة من واجهة موسوعة الأصول الحنبلية" loading="lazy" decoding="async" />
          </div>
        </div>
      </div>
    `;
  }

  function renderPlayer() {
    const mount = document.getElementById('homeIntroVideoMount');
    if (!mount) return;

    const totalFmt = fmtTime(TOTAL_DURATION);
    const chapterSegmentsHtml = CHAPTERS.map(ch => {
      const widthPct = ((ch.end - ch.start) / TOTAL_DURATION) * 100;
      const leftPct = (ch.start / TOTAL_DURATION) * 100;
      return `
        <span
          class="iv-chapter-marker"
          style="left:${leftPct.toFixed(3)}%;width:${widthPct.toFixed(3)}%"
          title="${ch.num}. ${ch.label} (${fmtTime(ch.start)}–${fmtTime(ch.end)})"
        ></span>
      `;
    }).join('');

    const chapterPillsHtml = CHAPTERS.map(ch => `
      <button
        type="button"
        class="iv-chap-pill${ch.id === 1 ? ' is-active' : ''}"
        data-iv-chapter="${ch.id}"
        data-iv-start="${ch.start}"
        title="${ch.fullTitle}"
      >
        <span class="iv-chap-num">${ch.num}</span>
        <span class="iv-chap-label">${ch.label}</span>
        <span class="iv-chap-time">${fmtTime(ch.start)}</span>
      </button>
    `).join('');

    mount.innerHTML = `
      <div class="iv-header">
        <div class="space-y-0.5">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="px-2.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-[11px] font-bold">الفيديو التعريفي والتعليمي</span>
            <span class="px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)] text-[11px] font-bold">٦ فصول • تعليق فصيح • بدون موسيقى</span>
          </div>
          <h3 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">جولة مرئية تفاعلية في موسوعة الأصول الحنبلية وأقسامها الثمانية</h3>
        </div>
        <div class="text-[11px] text-[var(--muted-foreground)] font-semibold">
          إعداد: عبد الله أحمد الحريتي • نص مصاحب متزامن
        </div>
      </div>

      <div id="ivPlayerShell" class="iv-player-shell">
        <!-- 16:9 Light Watercolor Cinema Stage -->
        <div id="ivStage" class="iv-stage" role="region" aria-label="عرض الفيديو التعريفي لموسوعة الأصول الحنبلية">
          ${layerHtml('A', true, 'watercolor', 'wc_01_intro.webp', 'ui_01_home_about.webp')}
          ${layerHtml('B', false, 'ui', 'wc_01_intro.webp', 'ui_01_home_about.webp')}

          <div class="iv-vignette" aria-hidden="true"></div>
          <div id="ivCornerBadge" class="iv-corner-badge hidden"></div>
          <div id="ivJourneyHost" class="iv-journey-host hidden"></div>

          <div id="ivPointer" class="iv-pointer hidden" aria-hidden="true">
            <span class="iv-pointer-ring"></span>
            <span class="iv-pointer-dot"></span>
          </div>

          <div id="ivCenterOverlay" class="iv-center-overlay hidden"></div>
          <div id="ivSubtitleBar" class="iv-subtitle-bar" aria-live="polite"></div>

          <!-- Welcoming Light Watercolor Poster Overlay -->
          <div id="ivPosterOverlay" class="iv-poster-overlay">
            <div class="iv-poster-card">
              <div class="iv-brand-logo-wrap">
                <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="الشعار الرسمي لموسوعة الأصول الحنبلية" width="170" height="180" loading="lazy" decoding="async" />
              </div>
              <div class="iv-card-kicker">الفيديو التعريفي والتعليمي الرسمي • ${totalFmt}</div>
              <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
              <div class="iv-card-sub">إعداد: عبد الله أحمد الحريتي</div>
              <button type="button" id="ivBigPlayBtn" class="iv-big-play-btn" aria-label="تشغيل الفيديو التعريفي">
                <span class="iv-play-triangle" aria-hidden="true">▶</span>
                <span>تشغيل الجولة التعريفية (${totalFmt})</span>
              </button>
              <div class="iv-card-pills">
                <span>تعليق عربي فصيح</span>
                <span>بدون موسيقى</span>
                <span>٦ مشاهد تفاعلية</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Professional Control Bar -->
        <div class="iv-controls" dir="ltr">
          <div class="iv-progress-wrap" id="ivProgressWrap">
            <div class="iv-progress-track">
              <div id="ivProgressFill" class="iv-progress-fill" style="width:0%"></div>
              <div class="iv-chapter-markers" aria-hidden="true">${chapterSegmentsHtml}</div>
            </div>
            <div id="ivHoverTip" class="iv-hover-tip hidden" dir="rtl"></div>
            <input
              id="ivSeekRange"
              type="range"
              min="0"
              max="${TOTAL_DURATION}"
              step="0.1"
              value="0"
              class="iv-seek-range"
              aria-label="شريط التقدم الزمني للفيديو"
              aria-valuetext="00:00 — المدخل وعن الموسوعة"
            />
          </div>

          <div class="iv-controls-row" dir="rtl">
            <div class="iv-ctrl-group">
              <button type="button" id="ivPlayPauseBtn" class="iv-ctrl-btn iv-ctrl-btn--primary" aria-label="تشغيل الفيديو">
                <span aria-hidden="true">▶</span><span class="hidden sm:inline">تشغيل</span>
              </button>
              <span id="ivTimeReadout" class="iv-time-readout" dir="ltr">00:00 / ${totalFmt}</span>
            </div>

            <div class="iv-ctrl-group">
              <div class="iv-vol-wrap">
                <button type="button" id="ivMuteBtn" class="iv-ctrl-btn" aria-label="كتم الصوت" aria-pressed="false" title="كتم / تشغيل الصوت">🔊</button>
                <input
                  id="ivVolumeRange"
                  type="range"
                  min="0"
                  max="100"
                  step="5"
                  value="100"
                  dir="ltr"
                  class="iv-vol-range"
                  aria-label="مستوى الصوت"
                  style="--attr-min:0;--attr-max:100;--control-value:100"
                />
              </div>
              <button type="button" id="ivCcBtn" class="iv-ctrl-btn is-active" aria-label="إظهار أو إخفاء النص المصاحب" aria-pressed="true" title="النص المصاحب (الترجمة)">
                <span>CC</span><span class="hidden sm:inline">النص</span>
              </button>
              <button type="button" id="ivFsBtn" class="iv-ctrl-btn" aria-label="ملء الشاشة" title="ملء الشاشة">⛶</button>
            </div>
          </div>
        </div>
      </div>

      <!-- 6 Interactive Chapter Quick-Jump Pills -->
      <div class="iv-chapters-strip" role="navigation" aria-label="فصول الفيديو التعريفي">
        ${chapterPillsHtml}
      </div>
    `;

    bindEvents(mount);
    syncUI(true);
  }

  function bindEvents(mount) {
    const bigPlay = document.getElementById('ivBigPlayBtn');
    const playPauseBtn = document.getElementById('ivPlayPauseBtn');
    const stage = document.getElementById('ivStage');
    const seekRange = document.getElementById('ivSeekRange');
    const progressWrap = document.getElementById('ivProgressWrap');
    const hoverTip = document.getElementById('ivHoverTip');
    const muteBtn = document.getElementById('ivMuteBtn');
    const volRange = document.getElementById('ivVolumeRange');
    const ccBtn = document.getElementById('ivCcBtn');
    const fsBtn = document.getElementById('ivFsBtn');

    if (bigPlay) {
      bigPlay.addEventListener('click', (e) => {
        e.stopPropagation();
        startPlayback(0);
      });
    }

    if (playPauseBtn) {
      playPauseBtn.addEventListener('click', () => {
        if (vState.playing) pausePlayback();
        else startPlayback();
      });
    }

    if (stage) {
      stage.addEventListener('click', (e) => {
        const exploreBtn = e.target.closest('[data-iv-explore]');
        if (exploreBtn) {
          e.stopPropagation();
          pausePlayback();
          if (vState.fullscreen) toggleFullscreen();
          if (typeof window.switchTab === 'function') window.switchTab(exploreBtn.dataset.ivExplore);
          return;
        }
        const actionBtn = e.target.closest('[data-iv-action="replay"]');
        if (actionBtn) {
          e.stopPropagation();
          startPlayback(0);
          return;
        }
        if (e.target.closest('button')) return;
        if (!vState.started) startPlayback(0);
        else if (vState.playing) pausePlayback();
        else startPlayback();
      });
    }

    if (seekRange) {
      seekRange.addEventListener('input', (e) => {
        seekTo(parseFloat(e.target.value), false);
      });
      seekRange.addEventListener('change', (e) => {
        seekTo(parseFloat(e.target.value), vState.playing);
      });
    }

    if (progressWrap && hoverTip) {
      progressWrap.addEventListener('pointermove', (e) => {
        const rect = progressWrap.getBoundingClientRect();
        if (!rect.width) return;
        const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const hoverSec = ratio * TOTAL_DURATION;
        const ch = findChapter(hoverSec);
        hoverTip.textContent = `${fmtTime(hoverSec)} • ${ch.num}. ${ch.label}`;
        hoverTip.style.left = `${(ratio * 100).toFixed(1)}%`;
        hoverTip.classList.remove('hidden');
      });
      progressWrap.addEventListener('pointerleave', () => {
        hoverTip.classList.add('hidden');
      });
    }

    if (muteBtn) {
      muteBtn.addEventListener('click', () => {
        vState.muted = !vState.muted;
        if (!vState.muted && vState.volume <= 0.01) vState.volume = 0.85;
        if (audioEl) audioEl.volume = vState.muted ? 0 : vState.volume;
        syncUI(false);
      });
    }

    if (volRange) {
      volRange.addEventListener('input', (e) => {
        const val = Number(e.target.value) / 100;
        vState.volume = Math.max(0, Math.min(1, val));
        vState.muted = vState.volume <= 0.005;
        if (audioEl) audioEl.volume = vState.muted ? 0 : vState.volume;
        syncUI(false);
      });
    }

    if (ccBtn) {
      ccBtn.addEventListener('click', () => {
        vState.subtitlesOn = !vState.subtitlesOn;
        syncUI(false);
      });
    }

    if (fsBtn) {
      fsBtn.addEventListener('click', toggleFullscreen);
    }

    mount.addEventListener('click', (e) => {
      const chapBtn = e.target.closest('.iv-chap-pill');
      if (chapBtn) {
        const startSec = parseFloat(chapBtn.dataset.ivStart || '0');
        startPlayback(startSec);
      }
    });

    if (!window.__ivFsListenerBound) {
      window.__ivFsListenerBound = true;
      const onFsChange = () => {
        const fsEl = document.fullscreenElement || document.webkitFullscreenElement;
        const shell = document.getElementById('ivPlayerShell');
        if (!fsEl && vState.fullscreen) {
          vState.fullscreen = false;
          if (shell) shell.classList.remove('is-fullscreen');
          syncUI(false);
        }
      };
      document.addEventListener('fullscreenchange', onFsChange);
      document.addEventListener('webkitfullscreenchange', onFsChange);
    }
  }

  window.initIntroVideoPlayer = renderPlayer;
  window.pauseIntroVideoPlayer = pausePlayback;
  window.jumpIntroVideoToChapter = function (chapterId) {
    const ch = CHAPTERS.find(c => c.id === Number(chapterId));
    if (ch) startPlayback(ch.start);
  };
})();
