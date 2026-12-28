/* ==========================================================================
 * المشغّل التفاعلي للفيديو التعريفي والتعليمي — موسوعة الأصول الحنبلية (03:07 / 187 ثانية)
 * - لوحات مائية فاتحة حقيقية تحيط بإطار متصفح فاتح بنسبة 16:9 صارمة (90% من الكادر)
 * - لقطات 1440x810@2x تملأ إطار المتصفح بالكامل (100% object-fit: cover top center) بلا فراغات
 * - الشعار الرسمي الجديد + «إعداد: عبد الله أحمد الحريتي» بلا ألقاب + «3. نظام الأصول»
 * - تعليق صوتي عربي فصيح مضبوط بالشكل بلا موسيقى إطلاقاً (narration.mp3)
 * ========================================================================== */
(function () {
  'use strict';

  const TOTAL_DURATION = 187.44;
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
    { id: 1, num: '١', start: 0.0, end: 30.38, label: 'المدخل والتعريف', fullTitle: 'المشهد الأول: المدخل وعن الموسوعة' },
    { id: 2, num: '٢', start: 30.38, end: 55.15, label: 'المسارات والأقسام', fullTitle: 'المشهد الثاني: المسارات وبوابة الأقسام الثمانية' },
    { id: 3, num: '٣', start: 55.15, end: 110.22, label: 'الأقسام ١ إلى ٥', fullTitle: 'المشهد الثالث: الأقسام التأسيسية والشروح (١ إلى ٥)' },
    { id: 4, num: '٤', start: 110.22, end: 144.28, label: 'الأقسام ٦ إلى ٨', fullTitle: 'المشهد الرابع: أدوات البحث المعمّق والمرجعية (٦ إلى ٨)' },
    { id: 5, num: '٥', start: 144.28, end: 170.03, label: 'رحلة الباحث', fullTitle: 'المشهد الخامس: التكامل العملي في رحلة الباحث' },
    { id: 6, num: '٦', start: 170.03, end: 187.44, label: 'الخاتمة', fullTitle: 'المشهد السادس: الخاتمة' }
  ];

  // 24 shots synced to exact v3 narration manifest (100% edge-to-edge inside 16:9 browser viewport)
  const SHOTS = [
    // Scene 1: 0.00 - 30.38
    {
      start: 0.0, end: 15.19, scene: 1, kind: 'watercolor', bg: 'wc_01_intro.webp', img: 'wc_01_intro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.05, x: 0, y: -0.8 },
      heroCard: {
        kicker: 'الفيديو التعريفي والتعليمي الرسمي',
        title: 'موسوعة الأصول الحنبلية',
        sub: 'إعداد: عبد الله أحمد الحريتي'
      }
    },
    {
      start: 15.19, end: 20.64, scene: 1, kind: 'ui', bg: 'wc_01_intro.webp', img: 'ui_01_home_about.webp',
      badge: 'الصفحة الرئيسة • الشعار الرسمي وعن الموسوعة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.05, x: 0, y: -1.4 },
      cursor: { from: [65, 36], to: [50, 62], clickAt: 0.72 }
    },
    {
      start: 20.64, end: 30.38, scene: 1, kind: 'ui', bg: 'wc_01_intro.webp', img: 'ui_01b_home_about_card.webp',
      badge: 'عن الموسوعة • الأصالة والتحقيق وسهولة الوصول',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0, y: -1.8 },
      cursor: { from: [72, 34], to: [38, 52], clickAt: 0.75 }
    },

    // Scene 2: 30.38 - 55.15
    {
      start: 30.38, end: 39.05, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_02_home_paths.webp',
      badge: 'قسم المسارات • مسارات منهجية لمختلف المستويات',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0, y: -0.8 },
      cursor: { from: [74, 34], to: [50, 36], clickAt: 0.68 }
    },
    {
      start: 39.05, end: 45.74, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_02_home_paths.webp',
      badge: 'التأسيس والتدرّج • الدراسة المنهجية • البحث المقارن',
      from: { s: 1.05, x: 0.8, y: -0.6 }, to: { s: 1.09, x: -0.8, y: -1.2 },
      cursor: { from: [72, 35], to: [28, 36], clickAt: 0.7 }
    },
    {
      start: 45.74, end: 55.15, scene: 2, kind: 'ui', bg: 'wc_02_paths.webp', img: 'ui_03_home_sections.webp',
      badge: 'أقسام الموسوعة الأصولية الثمانية • شريط التنقّل وبطاقات الأقسام',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0, y: -2.0 },
      cursor: { from: [78, 56], to: [26, 62], clickAt: 0.74 }
    },

    // Scene 3: 55.15 - 110.22
    {
      start: 55.15, end: 68.02, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_04_mushajjarat_tree.webp',
      badge: '١. مشجّرات مختصر التحرير • أطلس بصري تفاعلي للأبواب والتقاسيم',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.5, y: -1.8 },
      cursor: { from: [64, 62], to: [44, 52], clickAt: 0.72 }
    },
    {
      start: 68.02, end: 72.49, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'التكبير والتفرّع والانتقال المباشر إلى كل مسألة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.6, y: -1.4 },
      cursor: { from: [56, 48], to: [40, 44], clickAt: 0.64 }
    },
    {
      start: 72.49, end: 77.98, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_06_haqiba.webp',
      badge: '٢. حقيبة النظم الصغير • ضبط الأصول الميسّرة حفظاً وفهماً',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.5 },
      cursor: { from: [70, 38], to: [46, 52], clickAt: 0.66 }
    },
    {
      start: 77.98, end: 85.65, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_07_nizam.webp',
      badge: '٣. نظام الأصول • القواعد والضوابط الأصولية في موادّ نظامية محرّرة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.5 },
      cursor: { from: [66, 40], to: [42, 56], clickAt: 0.68 }
    },
    {
      start: 85.65, end: 94.54, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_08_sharh_intro.webp',
      badge: '٤. الشرح الموحّد • المنهجية السداسية ومجلدات PDF السبعة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.6, y: -1.2 },
      cursor: { from: [60, 44], to: [26, 20], clickAt: 0.68 }
    },
    {
      start: 94.54, end: 98.86, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_09_sharh_roadmap.webp',
      badge: 'فهرس «خريطة الأبواب» الشامل لـ ٨١٠ مسائل',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.5 },
      cursor: { from: [76, 30], to: [56, 52], clickAt: 0.65 }
    },
    {
      start: 98.86, end: 104.2, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_11_shuruh_roadmap.webp',
      badge: '٥. الشروح التسعة • خريطة الأبواب والانتقال الفوري',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.4 },
      cursor: { from: [74, 28], to: [52, 52], clickAt: 0.66 }
    },
    {
      start: 104.2, end: 110.22, scene: 3, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_12_shuruh_detail.webp',
      badge: 'مقارنة مباشرة بين تسعةٍ من أمهات الشروح الحنبلية المعتمدة',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.8 },
      cursor: { from: [60, 52], to: [42, 66], clickAt: 0.65 }
    },

    // Scene 4: 110.22 - 144.28
    {
      start: 110.22, end: 119.35, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_13_tatawwur.webp',
      badge: '٦. تطور المسائل • تتبّع تاريخ المسألة الأصولية وتحريراتها عبر العصور',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.5 },
      cursor: { from: [70, 42], to: [44, 56], clickAt: 0.65 }
    },
    {
      start: 119.35, end: 127.01, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_14_glossary.webp',
      badge: '٧. المصطلحات • معجم دقيق للحدود والتعريفات مع البحث الفوري',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.5 },
      cursor: { from: [68, 30], to: [46, 54], clickAt: 0.58 }
    },
    {
      start: 127.01, end: 133.01, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_15_aalam_masadir.webp',
      badge: '٨. الأعلام والمصادر • تراجم أئمة المذهب الحنبلي',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.4 },
      cursor: { from: [68, 46], to: [36, 36], clickAt: 0.7 }
    },
    {
      start: 133.01, end: 144.28, scene: 4, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_16_masadir_books.webp',
      badge: 'بطاقات المصادر الأصولية المعتمدة • التحبير وشرح الكوكب المنير والذخر الحرير',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.8 },
      cursor: { from: [66, 62], to: [36, 66], clickAt: 0.64 }
    },

    // Scene 5: 144.28 - 170.03
    {
      start: 144.28, end: 153.15, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'رحلة الباحث • ١) تصوّر المسألة في مشجّرات مختصر التحرير',
      journeyStep: 1,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0.6, y: -1.4 },
      cursor: { from: [58, 48], to: [40, 44], clickAt: 0.66 }
    },
    {
      start: 153.15, end: 158.05, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_10_sharh_detail.webp',
      badge: 'رحلة الباحث • ٢) الخلاصة المحرّرة في الشرح الموحّد',
      journeyStep: 2,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.8 },
      cursor: { from: [54, 42], to: [48, 58], clickAt: 0.64 }
    },
    {
      start: 158.05, end: 161.56, scene: 5, kind: 'ui', bg: 'wc_03_trees.webp', img: 'ui_12_shuruh_detail.webp',
      badge: 'رحلة الباحث • ٣) التوسّع في أقوال الشُرّاح عبر الشروح التسعة',
      journeyStep: 3,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.8 },
      cursor: { from: [52, 52], to: [44, 66], clickAt: 0.6 }
    },
    {
      start: 161.56, end: 165.45, scene: 5, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_14_glossary.webp',
      badge: 'رحلة الباحث • ٤) توثيق الحدود من قسم المصطلحات',
      journeyStep: 4,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: 0.5, y: -1.5 },
      cursor: { from: [64, 38], to: [48, 54], clickAt: 0.6 }
    },
    {
      start: 165.45, end: 170.03, scene: 5, kind: 'ui', bg: 'wc_04_timeline.webp', img: 'ui_16_masadir_books.webp',
      badge: 'رحلة الباحث • ٥) توثيق المراجع من الأعلام والمصادر',
      journeyStep: 5,
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.06, x: -0.5, y: -1.8 },
      cursor: { from: [62, 58], to: [36, 64], clickAt: 0.62 }
    },

    // Scene 6: 170.03 - 187.44
    {
      start: 170.03, end: 187.44, scene: 6, kind: 'watercolor', bg: 'wc_06_outro.webp', img: 'wc_06_outro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.05, x: 0, y: -0.6 },
      outroCard: true
    }
  ];

  // Exact millisecond-verified Arabic subtitle cues aligned verbatim to v3 narration.mp3
  const SUBTITLES = [
    { scene: 1, start: 0.85, end: 15.0, text: 'بسم الله الرحمن الرحيم. موسوعة الأصول الحنبلية منصّةٌ علميةٌ رقميةٌ متخصصة، تُعنى بجمع أصول فقه السادة الحنابلة وتحرير مسائله وتقريب متونه وشروحه،' },
    { scene: 1, start: 15.38, end: 20.45, text: 'في بيئةٍ تفاعليةٍ تجمع بين دقة التحقيق العلميّ وسهولة الوصول.' },
    { scene: 1, start: 20.83, end: 29.48, text: 'تستقبلك الصفحة الرئيسة بنبذةٍ وافيةٍ عن الموسوعة ورؤيتها في تذليل الصناعة الأصولية لطلاب العلم والباحثين.' },
    { scene: 2, start: 30.83, end: 38.86, text: 'ومن الواجهة الرئيسة ينطلق الدارس عبر مساراتٍ منهجيةٍ مصمّمة بعناية لتناسب مختلف المستويات،' },
    { scene: 2, start: 39.24, end: 45.55, text: 'سواءٌ أكان طالباً يبتغي التأسيس والتدرّج، أم باحثاً يقصد الاستقصاء والمقارنة،' },
    { scene: 2, start: 45.93, end: 54.25, text: 'ثم تنتظم أمامه أقسام الموسوعة الأصولية الثمانية في شريط التنقّل وبطاقات الأقسام بتسلسلٍ علميٍّ محكم.' },
    { scene: 3, start: 55.6, end: 67.83, text: 'يتصدّر هذه الأقسام قسم «مشجّرات مختصر التحرير»؛ وهو أطلسٌ بصريٌّ تفاعليٌّ يحوّل الأبواب والتقاسيم الأصولية إلى خرائط شجرية متمايزة الألوان،' },
    { scene: 3, start: 68.21, end: 72.3, text: 'تدعم التكبير والتفرّع والانتقال المباشر إلى كل مسألة.' },
    { scene: 3, start: 72.68, end: 77.79, text: 'ويليه قسم «حقيبة النظم الصغير» لضبط الأصول الميسّرة حفظاً وفهماً،' },
    { scene: 3, start: 78.17, end: 85.46, text: 'ثم قسم «نظام الأصول» الذي يصوغ القواعد والضوابط الأصولية في موادَّ نظامية مرتّبة ومحرّرة.' },
    { scene: 3, start: 85.84, end: 94.35, text: 'ثم يأتي قسم «الشرح الموحّد»، مستهلاً بالتعريف بمنهجيته وإتاحة تحميله كاملاً بصيغتَي PDF و Word،' },
    { scene: 3, start: 94.73, end: 98.67, text: 'مع فهرس «خريطة الأبواب» الشامل لمائةٍ وخمسين مسألة.' },
    { scene: 3, start: 99.05, end: 109.32, text: 'وإلى جانبه قسم «الشروح التسعة»، الذي يفتح آفاق المقارنة المباشرة بين تسعةٍ من أمهات الشروح الحنبلية المعتمدة بنقرة واحدة.' },
    { scene: 4, start: 110.67, end: 119.16, text: 'وفي ميدان البحث المعمّق، يتيح قسم «تطور المسائل» تتبّع تاريخ المسألة الأصولية وتحريراتها عبر العصور،' },
    { scene: 4, start: 119.54, end: 126.82, text: 'بينما يوفّر قسم «المصطلحات» معجماً دقيقاً للحدود والتعريفات الأصولية مع خاصية البحث الفوريّ.' },
    { scene: 4, start: 127.2, end: 132.82, text: 'ويُتوّج ذلك بقسم «الأعلام والمصادر»، الذي يضم تراجم أئمة المذهب،' },
    { scene: 4, start: 133.2, end: 143.38, text: 'وبطاقاتٍ تعريفيةً ثريةً بالمصادر الأصولية المعتمدة، كالتحبير، وشرح الكوكب المنير، والذخر الحرير، وغيرها.' },
    { scene: 5, start: 144.73, end: 152.96, text: 'أما التكامل العمليّ في رحلة الباحث داخل الموسوعة، فيبدأ بتصوّر المسألة بصرياً في «مشجّرات مختصر التحرير»،' },
    { scene: 5, start: 153.34, end: 157.86, text: 'ثم النقر عليها لمطالعة خلاصتها المحرّرة في «الشرح الموحّد»،' },
    { scene: 5, start: 158.24, end: 161.37, text: 'والتوسّع في أقوال الشُرّاح عبر «الشروح التسعة»،' },
    { scene: 5, start: 161.75, end: 169.13, text: 'ثم توثيق حدودها ومراجعها من قسمَي «المصطلحات» و«الأعلام والمصادر» في تجربةٍ بحثيةٍ مترابطة.' },
    { scene: 6, start: 170.48, end: 180.32, text: 'موسوعة الأصول الحنبلية، إعداد عبد الله أحمد الحريتي، متاحةٌ مجاناً لخدمة الباحثين وطلاب العلم الشرعي في كل مكان.' },
    { scene: 6, start: 180.7, end: 185.74, text: 'تصفّح أقسامها الثمانية الآن، واجعل أصول الحنابلة بين يديك.' }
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
            <span>٨١٠ مسائل • ٢٬٢٢٧ فرعاً</span>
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
    const titleA = document.getElementById('ivTitleA');
    const titleB = document.getElementById('ivTitleB');
    if (!layerA || !layerB || !bgA || !bgB || !imgA || !imgB) return;

    const nextLayerIdx = vState.activeLayer === 0 ? 1 : 0;
    const inLayer = nextLayerIdx === 0 ? layerA : layerB;
    const outLayer = nextLayerIdx === 0 ? layerB : layerA;
    const inBg = nextLayerIdx === 0 ? bgA : bgB;
    const inImg = nextLayerIdx === 0 ? imgA : imgB;
    const inTitle = nextLayerIdx === 0 ? titleA : titleB;

    const bgFile = shot.bg || shot.img;
    if (inBg.getAttribute('data-file') !== bgFile) {
      inBg.src = assetUrl(bgFile);
      inBg.setAttribute('data-file', bgFile);
    }
    if (shot.kind === 'ui' && inImg.getAttribute('data-file') !== shot.img) {
      inImg.src = assetUrl(shot.img);
      inImg.setAttribute('data-file', shot.img);
    }
    if (inTitle) {
      inTitle.textContent = shot.badge || 'موسوعة الأصول الحنبلية';
    }

    inLayer.dataset.kind = shot.kind;
    inLayer.classList.add('is-active');
    outLayer.classList.remove('is-active');
    vState.activeLayer = nextLayerIdx;

    const centerEl = document.getElementById('ivCenterOverlay');
    if (centerEl) {
      const html = buildOverlayHtml(shot);
      centerEl.innerHTML = html;
      centerEl.classList.toggle('hidden', !html);
    }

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
            <span id="ivTitle${suffix}" class="iv-browser-title">موسوعة الأصول الحنبلية</span>
            <span class="iv-browser-url">3bdallh1990-jpg.github.io/Encyclopedia</span>
            <span class="iv-browser-dots"><span></span><span></span><span></span></span>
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
