/* ==========================================================================
 * المشغّل التفاعلي للفيديو التعريفي والتعليمي — موسوعة الأصول الحنبلية (3:00 / 180 ثانية)
 * - رسومات مائية معاصرة عالية الدقة (WebP) + لقطات مقربة حادة لواجهة المنصة الفعلية
 * - تعليق صوتي عربي فصيح متأنٍّ بلا موسيقى إطلاقاً (narration.mp3 — 180s)
 * - شريط تقدم مقسّم إلى 6 فصول، ترجمة نصية متزامنة، تحكم بالصوت، وملء الشاشة
 * ========================================================================== */
(function () {
  'use strict';

  const TOTAL_DURATION = 180.0;
  const ASSET_BASE = './assets/intro-video/';

  function assetUrl(file) {
    const raw = ASSET_BASE + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  const CHAPTERS = [
    { id: 1, num: '١', start: 0, end: 25, label: 'المدخل والتعريف', fullTitle: 'المشهد الأول: المدخل المشوق والتعريف بالموسوعة' },
    { id: 2, num: '٢', start: 25, end: 50, label: 'كيف تعمل؟', fullTitle: 'المشهد الثاني: كيف تعمل الموسوعة؟ (المسارات وبوابة الأقسام)' },
    { id: 3, num: '٣', start: 50, end: 100, label: 'الأقسام ١ إلى ٥', fullTitle: 'المشهد الثالث: جولة مقربة في الأقسام التأسيسية والشروح' },
    { id: 4, num: '٤', start: 100, end: 140, label: 'الأقسام ٦ إلى ٨', fullTitle: 'المشهد الرابع: أدوات البحث المعمّق والمرجعية' },
    { id: 5, num: '٥', start: 140, end: 165, label: 'رحلة الباحث', fullTitle: 'المشهد الخامس: تجربة عملية تطبيقية متكاملة' },
    { id: 6, num: '٦', start: 165, end: 180, label: 'الخاتمة', fullTitle: 'المشهد السادس: الخاتمة والدعوة للاستكشاف' }
  ];

  // 24 choreographed shots (Watercolor + Close-up Macro UI) synced tightly to narration cues
  const SHOTS = [
    // Scene 1: 0:00 - 0:25
    {
      start: 0.0, end: 9.2, scene: 1, kind: 'watercolor', img: 'wc_01_intro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.09, x: 0, y: -1.4 },
      heroCard: {
        kicker: 'جولة تعريفية وتعليمية • ٣ دقائق',
        title: 'موسوعة الأصول الحنبلية',
        sub: 'إعداد الباحث: عبد الله أحمد الحريتي'
      }
    },
    {
      start: 9.2, end: 17.0, scene: 1, kind: 'ui', img: 'ui_01_home_about.webp',
      badge: 'الصفحة الرئيسية • عن الموسوعة',
      from: { s: 1.03, x: 0, y: 1.5 }, to: { s: 1.15, x: -2.2, y: -1.5 },
      cursor: { from: [68, 22], to: [52, 46], clickAt: 0.7 }
    },
    {
      start: 17.0, end: 25.0, scene: 1, kind: 'ui', img: 'ui_01_home_about.webp',
      badge: 'الأصالة والتحقيق وسهولة الوصول',
      from: { s: 1.14, x: 2.5, y: -3.5 }, to: { s: 1.24, x: -3.0, y: -6.0 },
      cursor: { from: [74, 62], to: [28, 66], clickAt: 0.78 }
    },

    // Scene 2: 0:25 - 0:50
    {
      start: 25.0, end: 32.6, scene: 2, kind: 'watercolor', img: 'wc_02_paths.webp',
      from: { s: 1.02, x: 0, y: 0 }, to: { s: 1.1, x: 1.2, y: -1.0 },
      sceneCard: { num: 'المشهد الثاني', title: 'كيف تعمل الموسوعة؟', sub: 'المسارات السريعة وبوابة الأقسام الثمانية' }
    },
    {
      start: 32.6, end: 41.5, scene: 2, kind: 'ui', img: 'ui_02_home_paths.webp',
      badge: 'قسم المسارات • اختر مسارك السريع',
      from: { s: 1.05, x: 2.5, y: 1.0 }, to: { s: 1.18, x: -2.5, y: -2.0 },
      cursor: { from: [76, 48], to: [24, 52], clickAt: 0.65 }
    },
    {
      start: 41.5, end: 50.0, scene: 2, kind: 'ui', img: 'ui_03_home_sections.webp',
      badge: 'أقسام الموسوعة الأصولية • الترتيب المنهجي الجديد (١–٨)',
      from: { s: 1.04, x: 2.0, y: 1.5 }, to: { s: 1.16, x: -2.2, y: -3.0 },
      cursor: { from: [82, 34], to: [20, 62], clickAt: 0.75 }
    },

    // Scene 3: 0:50 - 1:40
    {
      start: 50.0, end: 54.0, scene: 3, kind: 'watercolor', img: 'wc_03_trees.webp',
      from: { s: 1.01, x: -1.5, y: 0 }, to: { s: 1.11, x: 1.8, y: -1.0 },
      sceneCard: { num: 'القسم الأول', title: 'مشجرات مختصر التحرير', sub: 'تشجير أصولي بصري تفاعلي للأبواب والمسائل' }
    },
    {
      start: 54.0, end: 58.2, scene: 3, kind: 'ui', img: 'ui_04_mushajjarat_tree.webp',
      badge: '١. مشجرات مختصر التحرير • تفرّع الأبواب بألوان متمايزة',
      from: { s: 1.05, x: -1.5, y: -1.0 }, to: { s: 1.2, x: 2.0, y: -4.5 },
      cursor: { from: [65, 72], to: [42, 60], clickAt: 0.72 }
    },
    {
      start: 58.2, end: 62.0, scene: 3, kind: 'ui', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'تكبير وتصغير ونقر مباشر على عقد المسائل والجزئيات',
      from: { s: 1.06, x: -2.0, y: 1.0 }, to: { s: 1.24, x: 3.5, y: -2.0 },
      cursor: { from: [54, 48], to: [38, 43], clickAt: 0.6 }
    },
    {
      start: 62.0, end: 66.8, scene: 3, kind: 'ui', img: 'ui_06_haqiba.webp',
      badge: '٢. النظم الصغير (حقيبة النظم الصغير)',
      from: { s: 1.04, x: 1.5, y: 1.0 }, to: { s: 1.16, x: -1.8, y: -2.8 },
      cursor: { from: [74, 34], to: [46, 52], clickAt: 0.65 }
    },
    {
      start: 66.8, end: 71.9, scene: 3, kind: 'ui', img: 'ui_07_nizam.webp',
      badge: '٣. نظم الأصول • ٧٨٤ مادة ومنظومة أصولية',
      from: { s: 1.04, x: -1.5, y: 1.2 }, to: { s: 1.16, x: 2.0, y: -2.5 },
      cursor: { from: [68, 36], to: [40, 56], clickAt: 0.68 }
    },
    {
      start: 71.9, end: 81.3, scene: 3, kind: 'ui', img: 'ui_08_sharh_intro.webp',
      badge: '٤. الشرح الموحّد • المنهجية السداسية وأزرار تحميل PDF و Word',
      from: { s: 1.04, x: -1.0, y: 2.2 }, to: { s: 1.18, x: 4.5, y: 4.5 },
      cursor: { from: [62, 46], to: [24, 21], clickAt: 0.7 }
    },
    {
      start: 81.3, end: 85.4, scene: 3, kind: 'ui', img: 'ui_09_sharh_roadmap.webp',
      badge: 'تبويب «الكل - خريطة الأبواب» المفعّل (١٥٠ مسألة)',
      from: { s: 1.04, x: 1.5, y: 1.0 }, to: { s: 1.18, x: -2.0, y: -2.5 },
      cursor: { from: [82, 24], to: [64, 54], clickAt: 0.65 }
    },
    {
      start: 85.4, end: 89.2, scene: 3, kind: 'ui', img: 'ui_10_sharh_detail.webp',
      badge: 'انتقال فوري إلى تفصيل المسألة بالعناصر الستة المحررة',
      from: { s: 1.05, x: -1.5, y: 1.0 }, to: { s: 1.18, x: 2.2, y: -3.2 },
      cursor: { from: [58, 36], to: [46, 62], clickAt: 0.58 }
    },
    {
      start: 89.2, end: 94.2, scene: 3, kind: 'ui', img: 'ui_11_shuruh_roadmap.webp',
      badge: '٥. الشروح التسعة • تبويب «الكل - خريطة الأبواب»',
      from: { s: 1.04, x: 1.5, y: 1.0 }, to: { s: 1.17, x: -2.2, y: -2.5 },
      cursor: { from: [80, 22], to: [56, 54], clickAt: 0.66 }
    },
    {
      start: 94.2, end: 100.0, scene: 3, kind: 'ui', img: 'ui_12_shuruh_detail.webp',
      badge: 'استعراض ومقارنة الشروح الحنبلية التسعة المعتمدة بنقرة واحدة',
      from: { s: 1.05, x: -1.5, y: 1.0 }, to: { s: 1.18, x: 2.5, y: -3.5 },
      cursor: { from: [62, 58], to: [42, 74], clickAt: 0.65 }
    },

    // Scene 4: 1:40 - 2:20
    {
      start: 100.0, end: 105.5, scene: 4, kind: 'watercolor', img: 'wc_04_timeline.webp',
      from: { s: 1.01, x: 1.2, y: 0 }, to: { s: 1.1, x: -1.5, y: -1.0 },
      sceneCard: { num: 'الأقسام ٦ إلى ٨', title: 'أدوات البحث المعمّق والمرجعية', sub: 'تطور المسائل • المصطلحات • الأعلام والمصادر' }
    },
    {
      start: 105.5, end: 113.0, scene: 4, kind: 'ui', img: 'ui_13_tatawwur.webp',
      badge: '٦. تطور المسائل • تتبع تاريخ المسألة وتحريرها عبر العصور',
      from: { s: 1.05, x: 1.8, y: 1.0 }, to: { s: 1.18, x: -2.2, y: -2.8 },
      cursor: { from: [74, 42], to: [44, 58], clickAt: 0.64 }
    },
    {
      start: 113.0, end: 123.8, scene: 4, kind: 'ui', img: 'ui_14_glossary.webp',
      badge: '٧. المصطلحات • ٤٣٥ مصطلحاً أصولياً مع بحث فوري سريع',
      from: { s: 1.05, x: -1.5, y: 1.5 }, to: { s: 1.18, x: 2.0, y: -3.0 },
      cursor: { from: [72, 26], to: [46, 56], clickAt: 0.55 }
    },
    {
      start: 123.8, end: 131.0, scene: 4, kind: 'ui', img: 'ui_15_aalam_masadir.webp',
      badge: '٨. الأعلام والمصادر • تراجم ١٠٤ من الأئمة الأصوليين',
      from: { s: 1.04, x: 1.2, y: 1.8 }, to: { s: 1.16, x: 2.8, y: -1.8 },
      cursor: { from: [72, 46], to: [28, 34], clickAt: 0.74 }
    },
    {
      start: 131.0, end: 140.0, scene: 4, kind: 'ui', img: 'ui_16_masadir_books.webp',
      badge: 'تبويب المصادر الموحّد • ٣٣ مصدراً ببطاقات تعريفية مفصّلة',
      from: { s: 1.05, x: 1.5, y: 0.8 }, to: { s: 1.19, x: -2.0, y: -4.2 },
      cursor: { from: [68, 66], to: [32, 70], clickAt: 0.62 }
    },

    // Scene 5: 2:20 - 2:45 (Practical Journey of a Researcher)
    {
      start: 140.0, end: 148.4, scene: 5, kind: 'ui', img: 'ui_05_mushajjarat_zoom.webp',
      badge: 'رحلة الباحث • ١) تصوّر المسألة في مشجرات مختصر التحرير',
      journeyStep: 1,
      from: { s: 1.08, x: -1.5, y: 0.5 }, to: { s: 1.25, x: 3.5, y: -2.0 },
      cursor: { from: [56, 48], to: [39, 44], clickAt: 0.65 }
    },
    {
      start: 148.4, end: 153.2, scene: 5, kind: 'ui', img: 'ui_10_sharh_detail.webp',
      badge: 'رحلة الباحث • ٢) الخلاصة المحررة في الشرح الموحّد',
      journeyStep: 2,
      from: { s: 1.06, x: -1.5, y: 1.0 }, to: { s: 1.2, x: 2.0, y: -3.0 },
      cursor: { from: [54, 42], to: [48, 62], clickAt: 0.65 }
    },
    {
      start: 153.2, end: 157.8, scene: 5, kind: 'ui', img: 'ui_12_shuruh_detail.webp',
      badge: 'رحلة الباحث • ٣) التوسع في أقوال الشُرّاح عبر الشروح التسعة',
      journeyStep: 3,
      from: { s: 1.06, x: 1.5, y: 0.5 }, to: { s: 1.2, x: -2.0, y: -3.5 },
      cursor: { from: [52, 54], to: [44, 72], clickAt: 0.6 }
    },
    {
      start: 157.8, end: 161.4, scene: 5, kind: 'ui', img: 'ui_14_glossary.webp',
      badge: 'رحلة الباحث • ٤) توثيق الحدود من المصطلحات',
      journeyStep: 4,
      from: { s: 1.06, x: -1.0, y: 1.0 }, to: { s: 1.18, x: 2.0, y: -2.5 },
      cursor: { from: [66, 36], to: [48, 56], clickAt: 0.6 }
    },
    {
      start: 161.4, end: 165.0, scene: 5, kind: 'ui', img: 'ui_16_masadir_books.webp',
      badge: 'رحلة الباحث • ٥) توثيق المصادر في الأعلام والمصادر',
      journeyStep: 5,
      from: { s: 1.06, x: 1.0, y: 0.5 }, to: { s: 1.18, x: -2.0, y: -3.0 },
      cursor: { from: [64, 62], to: [34, 68], clickAt: 0.6 }
    },

    // Scene 6: 2:45 - 3:00 (Finale)
    {
      start: 165.0, end: 180.0, scene: 6, kind: 'watercolor', img: 'wc_06_outro.webp',
      from: { s: 1.0, x: 0, y: 0 }, to: { s: 1.07, x: 0, y: -1.0 },
      outroCard: true
    }
  ];

  // Exact millisecond-verified Arabic subtitle cues aligned to assets/intro-video/narration.mp3
  const SUBTITLES = [
    { scene: 1, start: 1.06, end: 9.13, text: 'بسم الله الرحمن الرحيم.. مرحباً بكم في موسوعة الأصول الحنبلية، من إعداد الباحث عبد الله أحمد الحريتي.' },
    { scene: 1, start: 9.47, end: 16.69, text: 'منصّةٌ علميةٌ معاصرة تجمع أصول فقه الحنابلة حول متن «مختصر التحرير» لابن النجّار الفتوحيّ رحمه الله.' },
    { scene: 1, start: 17.03, end: 24.48, text: 'وفي صدارة الصفحة الرئيسية يظهر قسم «عن الموسوعة»، جامعاً بين الأصالة والتحقيق العلمي وسهولة الوصول.' },
    { scene: 2, start: 25.72, end: 32.48, text: 'كيف تعمل الموسوعة؟ صُمّمت الصفحة الرئيسية بتدرّجٍ منهجيٍّ يُيسّر بداية رحلتك العلمية.' },
    { scene: 2, start: 32.83, end: 41.34, text: 'فمن قسم «المسارات»، يختار الطالب والباحث مسارَه بحسب مستواه وهدفه؛ بين التأسيس، أو التحرير، أو البحث المعمّق.' },
    { scene: 2, start: 41.69, end: 49.48, text: 'ثم ينتقل بسلاسة إلى بوابة «أقسام الموسوعة الأصولية» وشريط التنقل العلويّ بترتيبه المنهجيّ الجديد.' },
    { scene: 3, start: 50.94, end: 61.74, text: 'القسم الأول: «مشجرات مختصر التحرير»؛ مشجّراتٌ بصريةٌ تفاعلية تتفرّع بألوانٍ متمايزة، مع التكبير والتحريك والنقر المباشر على أي مسألة.' },
    { scene: 3, start: 62.14, end: 71.69, text: 'ثم القسمان الثاني والثالث: «حقيبة النظم الصغير» للتأسيس، و«نظم الأصول» لعرض المواد والمنظومات الأصولية بتنسيق بصري مشوّق.' },
    { scene: 3, start: 72.09, end: 81.09, text: 'وفي القسم الرابع: «الشرح الموحّد»؛ تجد البطاقة التعريفية بمنهجيته السداسية وأزرار تحميل نسختَي PDF و Word في موضعها المخصص.' },
    { scene: 3, start: 81.49, end: 88.99, text: 'ومن تبويب «الكل - خريطة الأبواب» المفعّل، تستعرض خريطة الـ 150 مسألة وتنتقل فوراً إلى شرح المسألة.' },
    { scene: 3, start: 89.39, end: 99.40, text: 'وفي القسم الخامس: «الشروح التسعة»؛ تفتح من «الكل - خريطة الأبواب» أيّ مسألة بنقرة واحدة للمقارنة بين تسعة شروح حنبلية معتمدة بوضوح تام.' },
    { scene: 4, start: 101.11, end: 112.32, text: 'وللبحث المعمّق والتأصيل، يأتي القسم السادس: «تطور المسائل»؛ ليتتبع الباحث تاريخ المسألة الأصولية وتحريرها عبر العصور وتلاحق العلماء.' },
    { scene: 4, start: 113.48, end: 123.14, text: 'ويوفّر القسم السابع: «المصطلحات»، معجماً أصولياً محقّقاً يتيح البحث الفوري السريع عن الحدود والتعريفات الدقيقة وتوثيقها.' },
    { scene: 4, start: 124.30, end: 139.32, text: 'ثم يختم القسم الثامن: «الأعلام والمصادر»، بتراجم الأئمة، وبطاقات تعريفية ثرية في تبويب «المصادر»، بعد دمج كافة البيانات التفصيلية للكتب المعتمدة كالتحبير وشرح الكوكب المنير والذخيرة.' },
    { scene: 5, start: 140.85, end: 148.14, text: 'تأمّل التكامل العملي في رحلة الباحث: يبدأ بتصوّر المسألة بصرياً في «مشجرات مختصر التحرير».' },
    { scene: 5, start: 148.77, end: 157.44, text: 'ثم ينقر لينتقل فوراً إلى خلاصتها المحرّرة في «الشرح الموحّد»، ومنه يتوسّع في أقوال الشُرّاح عبر «الشروح التسعة».' },
    { scene: 5, start: 158.07, end: 164.42, text: 'ثم يوثّق مصطلحاتها ومصادرها بكل يسر من قسمَي «المصطلحات» و«الأعلام والمصادر».' },
    { scene: 6, start: 165.69, end: 173.64, text: 'موسوعة الأصول الحنبلية.. متاحة مجاناً قراءةً وبحثاً وتحميلاً، لخدمة طلاب العلم والباحثين.' },
    { scene: 6, start: 174.23, end: 179.34, text: 'ابدأ الآن استكشاف أقسامها الثمانية، واجعل أصول الحنابلة بين يديك.' }
  ];

  const JOURNEY_STEPS = [
    '١. المشجرات',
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
    activeLayer: 0 // alternates 0 and 1 for smooth crossfade
  };

  let audioEl = null;

  function fmtTime(sec) {
    const s = Math.max(0, Math.min(TOTAL_DURATION, Math.floor(sec)));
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
      const f = SHOTS[i].img;
      if (vState.prefetched.has(f)) continue;
      vState.prefetched.add(f);
      const im = new Image();
      im.decoding = 'async';
      im.src = assetUrl(f);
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

  function brandLogoUrl(file) {
    const raw = './assets/' + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  function buildOverlayHtml(shot) {
    if (shot.heroCard) {
      return `
        <div class="iv-center-card iv-center-card--hero">
          <div class="iv-brand-logo-wrap">
            <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="شعار موسوعة الأصول الحنبلية" width="160" height="169" decoding="async" />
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
    if (shot.sceneCard) {
      return `
        <div class="iv-center-card">
          <div class="iv-card-kicker">${shot.sceneCard.num}</div>
          <div class="iv-card-title">${shot.sceneCard.title}</div>
          <div class="iv-card-sub">${shot.sceneCard.sub}</div>
        </div>
      `;
    }
    if (shot.outroCard) {
      return `
        <div class="iv-center-card iv-center-card--hero">
          <div class="iv-brand-logo-wrap">
            <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="شعار موسوعة الأصول الحنبلية" width="160" height="169" decoding="async" />
          </div>
          <div class="iv-card-kicker">مجاناً لطلاب العلم والباحثين</div>
          <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
          <div class="iv-card-divider" aria-hidden="true"><span>◆</span></div>
          <div class="iv-card-sub">إعداد الباحث: عبد الله أحمد الحريتي</div>
          <div class="iv-card-pills">
            <span>قراءة وبحث وتحميل مجاني</span>
            <span>١٥٠ مسألة • ٥٧٦ جزئية</span>
            <span>٩ شروح معتمدة</span>
          </div>
          <div class="iv-outro-actions">
            <button type="button" class="iv-cta-primary" data-iv-explore="roadmap">ابدأ من المشجرات ←</button>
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
    const imgA = document.getElementById('ivImgA');
    const imgB = document.getElementById('ivImgB');
    if (!layerA || !layerB || !imgA || !imgB) return;

    const nextLayerIdx = vState.activeLayer === 0 ? 1 : 0;
    const inLayer = nextLayerIdx === 0 ? layerA : layerB;
    const outLayer = nextLayerIdx === 0 ? layerB : layerA;
    const inImg = nextLayerIdx === 0 ? imgA : imgB;

    const nextSrc = assetUrl(shot.img);
    if (inImg.getAttribute('data-file') !== shot.img) {
      inImg.src = nextSrc;
      inImg.setAttribute('data-file', shot.img);
    }
    inLayer.dataset.kind = shot.kind;
    inLayer.classList.add('is-active');
    outLayer.classList.remove('is-active');
    vState.activeLayer = nextLayerIdx;

    // Corner scene badge (hidden on centered watercolor title cards)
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

    const activeImg = vState.activeLayer === 0
      ? document.getElementById('ivImgA')
      : document.getElementById('ivImgB');

    const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (activeImg) {
      if (prefersReduced) {
        activeImg.style.transform = `scale(${shot.from.s.toFixed(3)}) translate3d(0%, 0%, 0)`;
      } else {
        const s = lerp(shot.from.s, shot.to.s, eased);
        const x = lerp(shot.from.x, shot.to.x, eased);
        const y = lerp(shot.from.y, shot.to.y, eased);
        activeImg.style.transform = `scale(${s.toFixed(4)}) translate3d(${x.toFixed(2)}%, ${y.toFixed(2)}%, 0)`;
      }
    }

    // Animated interactive pointer cursor & click ripple on Macro UI shots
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

    // 1. Poster visibility
    const poster = document.getElementById('ivPosterOverlay');
    if (poster) poster.classList.toggle('hidden', vState.started);

    // 2. Active Shot & Motion
    const sIdx = findShotIndex(t);
    if (forceShot || sIdx !== vState.activeShotIdx) {
      applyShot(sIdx);
    }
    updateShotMotion(t);

    // 3. Active Chapter
    const chap = findChapter(t);
    if (chap.id !== vState.activeChapterId || forceShot) {
      vState.activeChapterId = chap.id;
      document.querySelectorAll('.iv-chap-pill').forEach(btn => {
        const active = Number(btn.dataset.ivChapter) === chap.id;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-current', active ? 'true' : 'false');
      });
    }

    // 4. Synchronized Subtitles
    const subEl = document.getElementById('ivSubtitleBar');
    if (subEl) {
      const subIdx = findSubtitleIndex(t);
      if (subIdx !== vState.activeSubIdx || forceShot) {
        vState.activeSubIdx = subIdx;
        if (subIdx >= 0) {
          subEl.textContent = SUBTITLES[subIdx].text;
        } else {
          subEl.textContent = '';
        }
      }
      const showSub = vState.started && vState.subtitlesOn && subIdx >= 0;
      subEl.classList.toggle('is-visible', showSub);
    }

    // 5. Progress Slider, Chapter Fill & Time Readout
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

    // 6. Play/Pause & Mute & CC & Fullscreen buttons (only mutate DOM on actual state change so clicks are never dropped!)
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
        p.catch(() => {
          // Allow visual motion cinema to continue smoothly even if autoplay/audio policy blocks sound
        });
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

  function renderPlayer() {
    const mount = document.getElementById('homeIntroVideoMount');
    if (!mount) return;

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
            <span class="px-2 py-0.5 rounded-full tint-warning border text-[var(--warning)] text-[11px] font-bold">٣ دقائق • ٦ فصول • بدون موسيقى</span>
          </div>
          <h3 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">جولة مرئية تفاعلية في موسوعة الأصول الحنبلية وأقسامها الثمانية</h3>
        </div>
        <div class="text-[11px] text-[var(--muted-foreground)] font-semibold">
          تعليق صوتي فصيح متزامن مع النص المصاحب
        </div>
      </div>

      <div id="ivPlayerShell" class="iv-player-shell">
        <!-- 16:9 Motion Cinema Stage -->
        <div id="ivStage" class="iv-stage" role="region" aria-label="عرض الفيديو التعريفي لموسوعة الأصول الحنبلية">
          <div id="ivLayerA" class="iv-layer is-active" data-kind="watercolor">
            <img id="ivImgA" class="iv-layer-img" src="${assetUrl('wc_01_intro.webp')}" data-file="wc_01_intro.webp" alt="لوحة مائية تعريفية لموسوعة الأصول الحنبلية" loading="lazy" decoding="async" />
          </div>
          <div id="ivLayerB" class="iv-layer" data-kind="ui">
            <img id="ivImgB" class="iv-layer-img" src="${assetUrl('ui_01_home_about.webp')}" data-file="ui_01_home_about.webp" alt="لقطة مقربة من واجهة موسوعة الأصول الحنبلية" loading="lazy" decoding="async" />
          </div>

          <!-- Soft Watercolor Vignette -->
          <div class="iv-vignette" aria-hidden="true"></div>

          <!-- Top-Right Corner Scene Badge -->
          <div id="ivCornerBadge" class="iv-corner-badge hidden"></div>

          <!-- Practical Journey Ribbon (Scene 5) -->
          <div id="ivJourneyHost" class="iv-journey-host hidden"></div>

          <!-- Interactive Macro Cursor Pointer -->
          <div id="ivPointer" class="iv-pointer hidden" aria-hidden="true">
            <span class="iv-pointer-ring"></span>
            <span class="iv-pointer-dot"></span>
          </div>

          <!-- Centered Watercolor Title / Scene / Outro Overlay -->
          <div id="ivCenterOverlay" class="iv-center-overlay hidden"></div>

          <!-- Synchronized Arabic Subtitles Bar -->
          <div id="ivSubtitleBar" class="iv-subtitle-bar" aria-live="polite"></div>

          <!-- Welcoming Poster Overlay before first Play -->
          <div id="ivPosterOverlay" class="iv-poster-overlay">
            <div class="iv-poster-card">
              <div class="iv-brand-logo-wrap">
                <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="الشعار الرسمي لموسوعة الأصول الحنبلية" width="170" height="180" loading="lazy" decoding="async" />
              </div>
              <div class="iv-card-kicker">الفيديو التعريفي والتعليمي الرسمي • ٣:٠٠</div>
              <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
              <div class="iv-card-sub">التعريف بالموسوعة • آلية العمل • جولة مقربة في الأقسام الثمانية</div>
              <button type="button" id="ivBigPlayBtn" class="iv-big-play-btn" aria-label="تشغيل الفيديو التعريفي">
                <span class="iv-play-triangle" aria-hidden="true">▶</span>
                <span>تشغيل الجولة التعريفية (٣:٠٠)</span>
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
          <!-- 6-Chapter Segmented Progress Scrubber (LTR timeline for universal media intuition) -->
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
              aria-valuetext="00:00 — المدخل والتعريف"
            />
          </div>

          <div class="iv-controls-row" dir="rtl">
            <div class="iv-ctrl-group">
              <button type="button" id="ivPlayPauseBtn" class="iv-ctrl-btn iv-ctrl-btn--primary" aria-label="تشغيل الفيديو">
                <span aria-hidden="true">▶</span><span class="hidden sm:inline">تشغيل</span>
              </button>
              <span id="ivTimeReadout" class="iv-time-readout" dir="ltr">00:00 / 03:00</span>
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
        if (!vState.started) {
          startPlayback(0);
        } else if (vState.playing) {
          pausePlayback();
        } else {
          startPlayback();
        }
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

    // Sync fullscreen state when exited via browser Escape key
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
