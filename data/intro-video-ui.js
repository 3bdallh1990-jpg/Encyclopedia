/* ==========================================================================
 * المشغّل التفاعلي للفيديو التعريفي الشامل (v2) — موسوعة الأصول الحنبلية
 * - المشغّل الرئيسي: نسخة الويب والجوال السريعة (1920x1080 faststart — 56.04 م.ب)
 * - المصدر الاحتياطي / التحميل الكامل: النسخة الكاملة 1080p بلا موسيقى (95.96 م.ب على Google Drive)
 * - 10 فصول سريعة مطابقة لهيكلة الموقع (المقدمة + الأقسام ١ إلى ٨ + الختام)
 * - تعليق صوتي عربي فصيح بلا موسيقى إطلاقاً + نص مصاحب اختياري (CC / WebVTT)
 * ========================================================================== */
(function () {
  'use strict';

  const TOTAL_DURATION = 343.9;
  const ASSET_BASE = './assets/intro-video/';
  const VIDEO_FILE = 'intro-v2.mp4';
  const POSTER_FILE = 'poster-v2.webp';
  const VTT_FILE = 'subtitles-ar.vtt';
  const DRIVE_WEB_URL = 'https://drive.google.com/file/d/16FoQ19GavLqBbS3xvVQ6FwB5WTRtL0ga/view';
  const DRIVE_HD_URL = 'https://drive.google.com/file/d/1nodksIOyupDIRlanGNdtIt5v1DWZyGHm/view';
  const SPEEDS = [1, 1.25, 1.5, 0.75];

  function assetUrl(file) {
    const raw = ASSET_BASE + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  function brandLogoUrl(file) {
    const raw = './assets/' + file;
    return typeof window.withBuildVersion === 'function' ? window.withBuildVersion(raw) : raw;
  }

  const CHAPTERS = [
  {
    "id": 1,
    "num": "م",
    "start": 0.0,
    "end": 45.286,
    "label": "المقدمة والرئيسية",
    "fullTitle": "المشهد الافتتاحي ومسحة الصفحة الرئيسية والأقسام الثمانية"
  },
  {
    "id": 2,
    "num": "١",
    "start": 45.286,
    "end": 74.284,
    "label": "المشجّرات",
    "fullTitle": "القسم ١: مشجّرات مختصر التحرير (١٢ باباً و١٠٥ فصول و٨١٠ مسائل)"
  },
  {
    "id": 3,
    "num": "٢",
    "start": 74.284,
    "end": 96.947,
    "label": "النظم الصغير",
    "fullTitle": "القسم ٢: حقيبة النظم الصغير (٩٠ بيتاً في ٢٦ درساً)"
  },
  {
    "id": 4,
    "num": "٣",
    "start": 96.947,
    "end": 121.39,
    "label": "نظام الأصول",
    "fullTitle": "القسم ٣: نظام أصول فقه الحنابلة (٧٨٤ مادة نظامية)"
  },
  {
    "id": 5,
    "num": "٤",
    "start": 121.39,
    "end": 170.025,
    "label": "الشرح الكبير",
    "fullTitle": "القسم ٤: الشرح الكبير على مختصر التحرير (٧ مجلدات PDF)"
  },
  {
    "id": 6,
    "num": "٥",
    "start": 170.025,
    "end": 206.174,
    "label": "الشروح التسعة",
    "fullTitle": "القسم ٥: الشروح التسعة على مختصر التحرير والحواشي التفاعلية"
  },
  {
    "id": 7,
    "num": "٦",
    "start": 206.174,
    "end": 241.865,
    "label": "تطور المسائل",
    "fullTitle": "القسم ٦: تطور المسائل الأصولية عند الحنابلة (١٢ مجلداً PDF)"
  },
  {
    "id": 8,
    "num": "٧",
    "start": 241.865,
    "end": 284.133,
    "label": "المصطلحات",
    "fullTitle": "القسم ٧: معجم المصطلحات الأصولية (٥٠٠ مصطلح ومجلد الجامع ٨٧٨ ص PDF)"
  },
  {
    "id": 9,
    "num": "٨",
    "start": 284.133,
    "end": 315.25,
    "label": "الأعلام والمصادر",
    "fullTitle": "القسم ٨: الأعلام (١٠٤) والمصادر المعتمدة (٣٣)"
  },
  {
    "id": 10,
    "num": "✦",
    "start": 315.25,
    "end": 343.9,
    "label": "الختام والبحث",
    "fullTitle": "التجاوب والبحث الشامل وإجمالي ٢٠ مجلداً مطبوعاً PDF"
  }
];

  const SUBTITLES = [
  {
    "start": 0.6,
    "end": 4.822,
    "text": "عِنْدَمَا يَبْحَثُ طَالِبُ العِلْمِ فِي مَسْأَلَةٍ أُصُولِيَّةٍ وَاحِدَةٍ،"
  },
  {
    "start": 4.822,
    "end": 8.93,
    "text": "كَمُقْتَضَى الأَمْرِ المُجَرَّدِ، يَتَشَتَّتُ بَيْنَ عَشَرَاتِ المُتُونِ"
  },
  {
    "start": 8.93,
    "end": 11.326,
    "text": "وَالشُّرُوحِ وَالحَوَاشِي المُتَبَاعِدَةِ."
  },
  {
    "start": 11.726,
    "end": 15.104,
    "text": "مِنْ هُنَا وُلِدَتْ مَوْسُوعَةُ الأُصُولِ الحَنْبَلِيَّةِ؛"
  },
  {
    "start": 15.104,
    "end": 19.122,
    "text": "مَنَصَّةٌ تَفَاعُلِيَّةٌ تَجْمَعُ أُصُولَ الحَنَابِلَةِ حَوْلَ مَتْنِ"
  },
  {
    "start": 19.122,
    "end": 22.616,
    "text": "مُخْتَصَرِ التَّحْرِيرِ فِي خِزَانَةٍ وَاحِدَةٍ مُيَسَّرَةٍ."
  },
  {
    "start": 23.016,
    "end": 27.569,
    "text": "فِي الصَّفْحَةِ الرَّئِيسِيَّةِ تَجِدُ النُّبْذَةَ وَالبَحْثَ الشَّامِلَ،"
  },
  {
    "start": 27.569,
    "end": 31.374,
    "text": "وَإِحْصَاءَاتٍ مُحَدَّثَةً: ثَمَانُمِئَةٍ وَعَشْرُ مَسَائِلَ،"
  },
  {
    "start": 31.374,
    "end": 34.244,
    "text": "وَتِسْعَةُ شُرُوحٍ، وَخَمْسُمِئَةِ مُصْطَلَحٍ،"
  },
  {
    "start": 34.244,
    "end": 38.61,
    "text": "وَسَبْعُمِئَةٍ وَأَرْبَعٌ وَثَمَانُونَ مَادَّةً فِي نِظَامِ الأُصُولِ،"
  },
  {
    "start": 38.61,
    "end": 43.413,
    "text": "وَخَمْسَةٌ وَعِشْرُونَ أَلْفَ حَاشِيَةٍ، تَنْتَظِمُ فِي ثَمَانِيَةِ أَقْسَامٍ"
  },
  {
    "start": 43.413,
    "end": 44.286,
    "text": "مُتَكَامِلَةٍ."
  },
  {
    "start": 45.286,
    "end": 49.261,
    "text": "نَبْدَأُ بِالقِسْمِ الأَوَّلِ: مُشَجَّرَاتِ مُخْتَصَرِ التَّحْرِيرِ،"
  },
  {
    "start": 49.261,
    "end": 53.471,
    "text": "حَيْثُ تَرْتَسِمُ الخَرِيطَةُ البَصَرِيَّةُ الكَامِلَةُ لِاثْنَيْ عَشَرَ"
  },
  {
    "start": 53.471,
    "end": 57.563,
    "text": "بَابًا وَمِئَةٍ وَخَمْسَةِ فُصُولٍ وَثَمَانِمِئَةٍ وَعَشْرِ مَسَائِلَ."
  },
  {
    "start": 57.913,
    "end": 61.177,
    "text": "وَبِنَقْرَةٍ عَلَى بَابِ الأَمْرِ وَالنَّهْيِ وَالعُمُومِ،"
  },
  {
    "start": 61.177,
    "end": 63.935,
    "text": "تَتَفَرَّعُ العُقَدُ مِنَ البَابِ إِلَى الفَصْلِ،"
  },
  {
    "start": 63.935,
    "end": 68.156,
    "text": "فَالْمَسْأَلَةِ ثَلَاثِمِئَةٍ وَثَلَاثٍ وَثَمَانِينَ فِي مُقْتَضَى الأَمْرِ"
  },
  {
    "start": 68.156,
    "end": 72.04,
    "text": "المُجَرَّدِ، مَعَ تَقْسِيمَاتِهَا وَأَدَوَاتِ الطَّيِّ وَالتَّوْسِيعِ"
  },
  {
    "start": 72.04,
    "end": 73.334,
    "text": "وَالبَحْثِ الفَوْرِيِّ."
  },
  {
    "start": 74.284,
    "end": 77.635,
    "text": "وَفِي القِسْمِ الثَّانِي: حَقِيبَةِ النَّظْمِ الصَّغِيرِ،"
  },
  {
    "start": 77.635,
    "end": 81.633,
    "text": "نَجِدُ مَنْظُومَةً تَعْلِيمِيَّةً مِنْ تِسْعِينَ بَيْتًا فِي سِتَّةٍ"
  },
  {
    "start": 81.633,
    "end": 85.689,
    "text": "وَعِشْرِينَ دَرْسًا وَثَمَانِيَةِ أَقْسَامٍ لِلحِفْظِ وَالتَّأْسِيسِ."
  },
  {
    "start": 86.039,
    "end": 90.143,
    "text": "تُعْرَضُ الأَبْيَاتُ مَضْبُوطَةً بِالشَّكْلِ فِي شَطْرَيْنِ مُتَقَابِلَيْنِ"
  },
  {
    "start": 90.143,
    "end": 92.659,
    "text": "مَعَ التَّرْقِيمِ، كَأَبْيَاتِ بَابِ الأَمْرِ،"
  },
  {
    "start": 92.659,
    "end": 95.997,
    "text": "مَعَ أَدَوَاتِ التَّسْمِيعِ وَالصَّوْتِيَّاتِ وَالتَّدْرِيبِ."
  },
  {
    "start": 96.947,
    "end": 100.708,
    "text": "ثُمَّ نَنْتَقِلُ إِلَى القِسْمِ الثَّالِثِ: نِظَامِ أُصُولِ فِقْهِ"
  },
  {
    "start": 100.708,
    "end": 104.811,
    "text": "الحَنَابِلَةِ، الَّذِي يَصُوغُ قَوَاعِدَ التَّحْرِيرِ وَالتَّحْبِيرِ فِي"
  },
  {
    "start": 104.811,
    "end": 108.857,
    "text": "سَبْعِمِئَةٍ وَأَرْبَعٍ وَثَمَانِينَ مَادَّةً نِظَامِيَّةً مُحَرَّرَةً."
  },
  {
    "start": 109.208,
    "end": 113.352,
    "text": "وَفِي بَابِ الأَمْرِ تُقَرِّرُ المَادَّةُ الرَّابِعَةُ وَالتِّسْعُونَ بَعْدَ"
  },
  {
    "start": 113.352,
    "end": 117.169,
    "text": "المِئَتَيْنِ أَنَّ الأَمْرَ المُجَرَّدَ عَنِ القَرِينَةِ حَقِيقَةٌ فِي"
  },
  {
    "start": 117.169,
    "end": 120.44,
    "text": "الوُجُوبِ، مَعَ شَرْحٍ مُوجَزٍ وَرَبْطٍ بِمَادَّةِ الفَوْرِ."
  },
  {
    "start": 121.39,
    "end": 125.72,
    "text": "وَنَصِلُ إِلَى القِسْمِ الرَّابِعِ: الشَّرْحِ الكَبِيرِ عَلَى مُخْتَصَرِ"
  },
  {
    "start": 125.72,
    "end": 130.17,
    "text": "التَّحْرِيرِ، الشَّرْحِ المُوَحَّدِ، بِفَهْرَسِهِ الشَّجَرِيِّ المُرَقَّمِ"
  },
  {
    "start": 130.17,
    "end": 134.5,
    "text": "مِنْ وَاحِدٍ إِلَى ثَمَانِمِئَةٍ وَعَشْرٍ. وَعِنْدَ فَتْحِ مَسْأَلَتِنَا"
  },
  {
    "start": 134.5,
    "end": 138.229,
    "text": "يَبْرُزُ عُنْوَانُهَا وَإِطَارُ المَتْنِ مَضْبُوطًا بِدِقَّةٍ."
  },
  {
    "start": 138.579,
    "end": 142.334,
    "text": "يَلِيهِ حَقْلُ التَّمْهِيدِ وَفَكِّ العِبَارَةِ وَتَحْرِيرِ مَحَلِّ"
  },
  {
    "start": 142.334,
    "end": 146.033,
    "text": "النِّزَاعِ، لِضَبْطِ نُقْطَةِ الخِلَافِ الأُصُولِيِّ قَبْلَ عَرْضِ"
  },
  {
    "start": 146.033,
    "end": 146.706,
    "text": "الأَقْوَالِ."
  },
  {
    "start": 147.056,
    "end": 150.459,
    "text": "ثُمَّ تَتَتَابَعُ الْمَسَائِلُ الْفَرْعِيَّةُ الْمُرَقَّمَةُ؛"
  },
  {
    "start": 150.459,
    "end": 153.918,
    "text": "وَبِفَتْحِ الْفَرْعِ الأَوَّلِ يَتَّضِحُ تَرْتِيبُ الأَقْوَالِ"
  },
  {
    "start": 153.918,
    "end": 157.6,
    "text": "وَالرِّوَايَاتِ، وَتَبْرُزُ شَارَةُ الْمُعْتَمَدِ فِي الْمَذْهَبِ،"
  },
  {
    "start": 157.6,
    "end": 160.891,
    "text": "مَعَ الأَدِلَّةِ وَالتَّعْلِيلِ وَالْقُيُودِ وَالثَّمَرَةِ."
  },
  {
    "start": 161.075,
    "end": 164.742,
    "text": "كَمَا يَضُمُّ هَذَا القِسْمُ مَكْتَبَةَ المُجَلَّدَاتِ السَّبْعَةِ"
  },
  {
    "start": 164.742,
    "end": 168.297,
    "text": "المَطْبُوعَةِ بِصِيغَةِ بِي دِي إِف، وَالجَاهِزَةِ لِلتَّحْمِيلِ"
  },
  {
    "start": 168.297,
    "end": 169.075,
    "text": "المَجَّانِيِّ."
  },
  {
    "start": 170.025,
    "end": 174.722,
    "text": "بِنَفْسِ رَقْمِ المَسْأَلَةِ المُوَحَّدِ ثَلَاثِمِئَةٍ وَثَلَاثٍ وَثَمَانِينَ،"
  },
  {
    "start": 174.722,
    "end": 179.299,
    "text": "نَنْتَقِلُ إِلَى القِسْمِ الخَامِسِ: الشُّرُوحِ التِّسْعَةِ عَلَى مُخْتَصَرِ"
  },
  {
    "start": 179.299,
    "end": 183.575,
    "text": "التَّحْرِيرِ؛ سَبْعَةِ شُرُوحٍ أَصِيلَةٍ وَشَرْحَيْنِ لِلِاسْتِزَادَةِ."
  },
  {
    "start": 183.925,
    "end": 187.233,
    "text": "يَتَنَقَّلُ المُؤَشِّرُ بَيْنَ شَرْحِ الكَوْكَبِ المُنِيرِ،"
  },
  {
    "start": 187.233,
    "end": 191.381,
    "text": "وَالذُّخْرِ الحَرِيرِ، وَالتَّحْبِيرِ شَرْحِ التَّحْرِيرِ عَلَى المَقْطَعِ"
  },
  {
    "start": 191.381,
    "end": 195.137,
    "text": "ذَاتِهِ، لِلمُقَارَنَةِ الفَوْرِيَّةِ بَيْنَ عِبَارَاتِ الشُّرَّاحِ"
  },
  {
    "start": 195.137,
    "end": 196.539,
    "text": "وَأَرْقَامِ الصَّفَحَاتِ."
  },
  {
    "start": 196.889,
    "end": 200.318,
    "text": "وَبِالنَّقْرِ عَلَى أَيِّ رَقْمِ حَاشِيَةٍ تَفَاعُلِيَّةٍ،"
  },
  {
    "start": 200.318,
    "end": 204.515,
    "text": "يَنْبَثِقُ نَصُّهَا وَتَوْثِيقُهَا وَإِحَالَاتُهَا فَوْرًا فِي مَوْضِعِ"
  },
  {
    "start": 204.515,
    "end": 205.224,
    "text": "القِرَاءَةِ."
  },
  {
    "start": 206.174,
    "end": 210.08,
    "text": "وَفِي القِسْمِ السَّادِسِ: تَطَوُّرِ المَسَائِلِ الأُصُولِيَّةِ عِنْدَ"
  },
  {
    "start": 210.08,
    "end": 213.707,
    "text": "الحَنَابِلَةِ، نَتَتَبَّعُ المَسْأَلَةَ ذَاتَهَا عَبْرَ القُرُونِ"
  },
  {
    "start": 213.707,
    "end": 217.78,
    "text": "الهِجْرِيَّةِ: مِنَ الإِمَامِ أَحْمَدَ وَأَبِي يَعْلَى وَأَبِي الخَطَّابِ"
  },
  {
    "start": 217.78,
    "end": 221.798,
    "text": "وَابْنِ عَقِيلٍ، إِلَى ابْنِ قُدَامَةَ وَابْنِ مُفْلِحٍ وَالمَرْدَاوِيِّ"
  },
  {
    "start": 221.798,
    "end": 222.914,
    "text": "وَابْنِ النَّجَّارِ."
  },
  {
    "start": 223.264,
    "end": 228.056,
    "text": "تَعْرِضُ كُلُّ بِطَاقَةِ شَاهِدٍ نَصِّيٍّ اسْمَ الإِمَامِ وَسَنَةَ وَفَاتِهِ،"
  },
  {
    "start": 228.056,
    "end": 232.412,
    "text": "وَالكِتَابَ، وَنَصَّ الشَّاهِدِ الحَرْفِيَّ، وَالجُزْءَ وَالصَّفْحَةَ."
  },
  {
    "start": 232.762,
    "end": 237.095,
    "text": "وَقَدْ جُمِعَ هَذَا التَّأْرِيخُ فِي اثْنَيْ عَشَرَ مُجَلَّدًا بِصِيغَةِ بِي"
  },
  {
    "start": 237.095,
    "end": 240.915,
    "text": "دِي إِف، فِي أَكْثَرَ مِنْ سِتَّةِ آلَافٍ وَثَمَانِمِئَةِ صَفْحَةٍ."
  },
  {
    "start": 241.865,
    "end": 245.572,
    "text": "أَمَّا القِسْمُ السَّابِعُ: مُعْجَمُ المُصْطَلَحَاتِ الأُصُولِيَّةِ،"
  },
  {
    "start": 245.572,
    "end": 249.662,
    "text": "فَيَضُمُّ خَمْسَمِئَةِ مُصْطَلَحٍ بِفَهْرَسٍ هِجَائِيٍّ يَجْمَعُ الْجَامِعَ"
  },
  {
    "start": 249.662,
    "end": 252.878,
    "text": "الْمُوَحَّدَ، وَالشَّامِلَ لِلنَّمْلَةِ، وَمُعْجَمَ سَانُو،"
  },
  {
    "start": 252.878,
    "end": 255.768,
    "text": "وَنَشْأَةَ الْمُصْطَلَحَاتِ، وَمَوْسُوعَةَ الْعَجَمِ."
  },
  {
    "start": 255.939,
    "end": 258.89,
    "text": "وَتَعْرِضُ بِطَاقَةُ الأَمْرِ نَصَّ المُخْتَصَرِ،"
  },
  {
    "start": 258.89,
    "end": 261.66,
    "text": "وَالتَّعْرِيفَ اللُّغَوِيَّ وَالاصْطِلَاحِيَّ،"
  },
  {
    "start": 261.66,
    "end": 264.671,
    "text": "وَمُقَارَنَةَ الحُدُودِ، وَالآيَاتِ المُوَثَّقَةَ،"
  },
  {
    "start": 264.671,
    "end": 269.127,
    "text": "وَالْحَوَاشِي الْعِلْمِيَّةَ الْمَفْصُولَةَ البَالِغَةَ قُرَابَةَ خَمْسَةِ"
  },
  {
    "start": 269.127,
    "end": 270.151,
    "text": "آلَافِ حَاشِيَةٍ."
  },
  {
    "start": 270.535,
    "end": 274.905,
    "text": "وَقَدْ جُمِعَ هَذَا القِسْمُ فِي مُجَلَّدٍ مَطْبُوعٍ بِعُنْوَانِ الجَامِعِ"
  },
  {
    "start": 274.905,
    "end": 279.158,
    "text": "لِلمُصْطَلَحَاتِ الأُصُولِيَّةِ، فِي ثَمَانِمِئَةٍ وَثَمَانٍ وَسَبْعِينَ"
  },
  {
    "start": 279.158,
    "end": 283.233,
    "text": "صَفْحَةً بِصِيغَةِ بِي دِي إِف، جَاهِزًا لِلتَّحْمِيلِ المَجَّانِيِّ."
  },
  {
    "start": 284.133,
    "end": 287.877,
    "text": "وَثَامِنُهَا قِسْمُ الأَعْلَامِ وَالمَصَادِرِ المُعْتَمَدَةِ."
  },
  {
    "start": 287.877,
    "end": 292.664,
    "text": "فِي تَبْوِيبِ الأَعْلَامِ تَتَعَرَّفُ عَلَى مِئَةٍ وَأَرْبَعَةٍ مِنْ أَئِمَّةِ"
  },
  {
    "start": 292.664,
    "end": 297.144,
    "text": "الحَنَابِلَةِ؛ كَبِطَاقَةِ القَاضِي أَبِي يَعْلَى الفَرَّاءِ بِطَبَقَتِهِ"
  },
  {
    "start": 297.144,
    "end": 300.704,
    "text": "وَسَنَةِ وَفَاتِهِ وَمُصَنَّفَاتِهِ وَمَوَاضِعِ وُرُودِهِ."
  },
  {
    "start": 301.104,
    "end": 304.985,
    "text": "وَبِنَقْرَةٍ عَلَى تَبْوِيبِ المَصَادِرِ تَظْهَرُ بِطَاقَاتُ ثَلَاثَةٍ"
  },
  {
    "start": 304.985,
    "end": 308.645,
    "text": "وَثَلَاثِينَ كِتَابًا مُعْتَمَدًا؛ كَبِطَاقَةِ التَّحْبِيرِ شَرْحِ"
  },
  {
    "start": 308.645,
    "end": 312.692,
    "text": "التَّحْرِيرِ بِبَيَانَاتِ الطَّبْعَةِ وَالتَّحْقِيقِ وَمَنْهَجِ الكِتَابِ"
  },
  {
    "start": 312.692,
    "end": 314.3,
    "text": "وَارْتِبَاطِهِ بِالأَقْسَامِ."
  },
  {
    "start": 315.25,
    "end": 319.6,
    "text": "تَعْمَلُ المَوْسُوعَةُ بِتَجَاوُبٍ كَامِلٍ عَلَى الحَاسُوبِ وَاللَّوْحِيِّ"
  },
  {
    "start": 319.6,
    "end": 324.126,
    "text": "وَالهَاتِفِ، مَعَ مُحَرِّكِ بَحْثٍ شَامِلٍ يَصِلُ بِكَ إِلَى أَيِّ مَسْأَلَةٍ"
  },
  {
    "start": 324.126,
    "end": 325.89,
    "text": "أَوْ مُصْطَلَحٍ فِي لَحَظَاتٍ."
  },
  {
    "start": 326.24,
    "end": 330.793,
    "text": "مَوْسُوعَةُ الأُصُولِ الحَنْبَلِيَّةِ؛ خِزَانَةٌ عِلْمِيَّةٌ مَفْتُوحَةٌ"
  },
  {
    "start": 330.793,
    "end": 335.724,
    "text": "وَمَجَّانِيَّةٌ تَضُمُّ عِشْرِينَ مُجَلَّدًا مَطْبُوعًا بِصِيغَةِ بِي دِي إِف."
  },
  {
    "start": 335.724,
    "end": 338.886,
    "text": "تَصَفَّحْهَا الآنَ عَبْرَ رَابِطِهَا الرَّسْمِيِّ،"
  },
  {
    "start": 338.886,
    "end": 341.921,
    "text": "وَاجْعَلْ أُصُولَ الحَنَابِلَةِ بَيْنَ يَدَيْكَ."
  }
];

  const vState = {
    started: false,
    playing: false,
    ended: false,
    buffering: false,
    hasError: false,
    currentTime: 0,
    duration: TOTAL_DURATION,
    volume: 1.0,
    muted: false,
    speedIdx: 0,
    subtitlesOn: false,
    fullscreen: false,
    activeChapterId: 1,
    activeSubIdx: -1,
    sourceAttached: false
  };

  let videoEl = null;

  function fmtTime(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return String(m).padStart(2, '0') + ':' + String(r).padStart(2, '0');
  }

  function findChapter(t) {
    for (let i = CHAPTERS.length - 1; i >= 0; i--) {
      if (t >= CHAPTERS[i].start - 0.05) return CHAPTERS[i];
    }
    return CHAPTERS[0];
  }

  function findSubtitleIndex(t) {
    let lo = 0;
    let hi = SUBTITLES.length - 1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      const cue = SUBTITLES[mid];
      if (t < cue.start) hi = mid - 1;
      else if (t > cue.end) lo = mid + 1;
      else return mid;
    }
    return -1;
  }

  function ensureVideoSource() {
    if (!videoEl || vState.sourceAttached) return;
    vState.sourceAttached = true;
    const srcEl = videoEl.querySelector('source');
    const url = assetUrl(VIDEO_FILE);
    if (srcEl) {
      srcEl.src = url;
    } else {
      videoEl.src = url;
    }
    videoEl.preload = 'metadata';
    videoEl.load();
    disableNativeTracks();
  }

  function disableNativeTracks() {
    if (!videoEl || !videoEl.textTracks) return;
    for (let i = 0; i < videoEl.textTracks.length; i++) {
      videoEl.textTracks[i].mode = 'hidden';
    }
  }

  function updateBufferedBar() {
    const bufEl = document.getElementById('ivProgressBuffered');
    if (!bufEl || !videoEl || !videoEl.buffered || videoEl.buffered.length === 0) return;
    const dur = vState.duration || TOTAL_DURATION;
    let end = 0;
    for (let i = 0; i < videoEl.buffered.length; i++) {
      if (videoEl.buffered.start(i) <= vState.currentTime + 1) {
        end = Math.max(end, videoEl.buffered.end(i));
      }
    }
    bufEl.style.width = `${Math.min(100, (end / dur) * 100).toFixed(2)}%`;
  }

  function syncUI(force) {
    const dur = vState.duration || TOTAL_DURATION;
    const t = Math.max(0, Math.min(dur, vState.currentTime));

    const poster = document.getElementById('ivPosterOverlay');
    if (poster) poster.classList.toggle('hidden', vState.started);

    const endedOverlay = document.getElementById('ivEndedOverlay');
    if (endedOverlay) endedOverlay.classList.toggle('hidden', !vState.ended && !vState.hasError);

    const loadingBadge = document.getElementById('ivLoadingBadge');
    if (loadingBadge) loadingBadge.classList.toggle('hidden', !vState.buffering || vState.hasError);

    const chap = findChapter(t);
    if (chap.id !== vState.activeChapterId || force) {
      vState.activeChapterId = chap.id;
      document.querySelectorAll('.iv-chap-pill').forEach((btn) => {
        const active = Number(btn.dataset.ivChapter) === chap.id;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-current', active ? 'true' : 'false');
      });
    }

    const subEl = document.getElementById('ivSubtitleBar');
    if (subEl) {
      const subIdx = vState.subtitlesOn ? findSubtitleIndex(t) : -1;
      if (subIdx !== vState.activeSubIdx || force) {
        vState.activeSubIdx = subIdx;
        subEl.textContent = subIdx >= 0 ? SUBTITLES[subIdx].text : '';
      }
      const showSub = vState.started && vState.subtitlesOn && subIdx >= 0 && !vState.ended;
      subEl.classList.toggle('is-visible', showSub);
    }

    const pct = dur > 0 ? (t / dur) * 100 : 0;
    const fillEl = document.getElementById('ivProgressFill');
    if (fillEl) fillEl.style.width = `${pct.toFixed(3)}%`;

    const rangeEl = document.getElementById('ivSeekRange');
    if (rangeEl) {
      rangeEl.max = String(dur.toFixed(2));
      rangeEl.value = String(t.toFixed(2));
      rangeEl.setAttribute('aria-valuetext', `${fmtTime(t)} — ${chap.label}`);
    }

    const timeEl = document.getElementById('ivTimeReadout');
    if (timeEl) timeEl.textContent = `${fmtTime(t)} / ${fmtTime(dur)}`;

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

    const speedBtn = document.getElementById('ivSpeedBtn');
    const curSpeed = SPEEDS[vState.speedIdx];
    if (speedBtn && speedBtn.dataset.speed !== String(curSpeed)) {
      speedBtn.dataset.speed = String(curSpeed);
      speedBtn.textContent = `${curSpeed}×`;
      speedBtn.setAttribute('aria-label', `سرعة التشغيل ${curSpeed}x`);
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

  function setVideoTimeSafely(targetSec) {
    if (!videoEl) return;
    const clamped = Math.max(0, Math.min((vState.duration || TOTAL_DURATION) - 0.05, Number(targetSec) || 0));
    vState.currentTime = clamped;
    if (videoEl.readyState >= 1) {
      try { videoEl.currentTime = clamped; } catch (e) {}
    } else {
      const onMeta = () => {
        try { videoEl.currentTime = clamped; } catch (e) {}
      };
      videoEl.addEventListener('loadedmetadata', onMeta, { once: true });
    }
  }

  function startPlayback(fromSec) {
    if (!videoEl) return;
    vState.started = true;
    vState.ended = false;
    vState.hasError = false;
    ensureVideoSource();

    if (typeof fromSec === 'number') {
      setVideoTimeSafely(fromSec);
    } else if (vState.currentTime >= (vState.duration || TOTAL_DURATION) - 0.3) {
      setVideoTimeSafely(0);
    }

    videoEl.muted = vState.muted;
    videoEl.volume = vState.muted ? 0 : vState.volume;
    videoEl.playbackRate = SPEEDS[vState.speedIdx];
    vState.buffering = videoEl.readyState < 3;

    const p = videoEl.play();
    if (p && typeof p.then === 'function') {
      p.then(() => {
        vState.playing = true;
        vState.buffering = false;
        syncUI(true);
      }).catch(() => {
        vState.playing = false;
        vState.buffering = false;
        syncUI(true);
      });
    } else {
      vState.playing = !videoEl.paused;
      syncUI(true);
    }
    syncUI(true);
  }

  function pausePlayback() {
    vState.playing = false;
    vState.buffering = false;
    if (videoEl && !videoEl.paused) {
      try { videoEl.pause(); } catch (e) {}
    }
    syncUI(false);
  }

  function seekTo(sec, autoPlay) {
    if (!videoEl) return;
    const target = Math.max(0, Math.min((vState.duration || TOTAL_DURATION) - 0.05, Number(sec) || 0));
    vState.started = true;
    vState.ended = false;
    vState.hasError = false;
    ensureVideoSource();
    setVideoTimeSafely(target);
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
      if (shell.requestFullscreen) {
        vState.fullscreen = true;
        shell.classList.add('is-fullscreen');
        shell.requestFullscreen().catch(() => {});
      } else if (shell.webkitRequestFullscreen) {
        vState.fullscreen = true;
        shell.classList.add('is-fullscreen');
        try { shell.webkitRequestFullscreen(); } catch (e) {}
      } else if (videoEl && typeof videoEl.webkitEnterFullscreen === 'function') {
        try { videoEl.webkitEnterFullscreen(); } catch (e) {}
      } else {
        vState.fullscreen = true;
        shell.classList.add('is-fullscreen');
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

  function renderEndedContent(isError) {
    const host = document.getElementById('ivEndedCardBody');
    if (!host) return;
    if (isError) {
      host.innerHTML = `
        <div class="iv-card-kicker">تعذّر تحميل البث المباشر مؤقتاً</div>
        <div class="iv-card-title">يمكنك مشاهدة الفيديو أو تحميله عبر Google Drive</div>
        <div class="iv-outro-actions">
          <a href="${DRIVE_WEB_URL}" target="_blank" rel="noopener noreferrer" class="iv-cta-primary">نسخة الويب والجوال (Drive) ↗</a>
          <a href="${DRIVE_HD_URL}" target="_blank" rel="noopener noreferrer" class="iv-cta-secondary">النسخة الكاملة 1080p (Drive) ↗</a>
          <button type="button" class="iv-cta-secondary" data-iv-action="replay">↻ إعادة المحاولة</button>
        </div>
      `;
    } else {
      host.innerHTML = `
        <div class="iv-card-kicker">اكتملت الجولة التعريفية الشاملة</div>
        <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
        <div class="iv-card-sub">ابدأ التصفح التفاعلي للأقسام الثمانية والمجلدات العشرين</div>
        <div class="iv-outro-actions">
          <button type="button" class="iv-cta-primary" data-iv-explore="sharh">تصفّح الشرح الكبير</button>
          <button type="button" class="iv-cta-secondary" data-iv-explore="glossary">معجم المصطلحات</button>
          <button type="button" class="iv-cta-secondary" data-iv-action="replay">↻ إعادة المشاهدة</button>
        </div>
      `;
    }
  }

  function renderPlayer() {
    const mount = document.getElementById('homeIntroVideoMount');
    if (!mount) return;

    const totalFmt = fmtTime(TOTAL_DURATION);
    const chapterSegmentsHtml = CHAPTERS.map((ch) => {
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

    const chapterPillsHtml = CHAPTERS.map((ch) => `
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
      <div class="iv-header iv-header--compact">
        <h2 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">جولة شاملة في موسوعة الأصول الحنبلية</h2>
        <span class="iv-header-pill">${totalFmt} • بدون موسيقى</span>
      </div>

      <div id="ivPlayerShell" class="iv-player-shell" tabindex="0">
        <div id="ivStage" class="iv-stage" role="region" aria-label="عرض الفيديو التعريفي الشامل لموسوعة الأصول الحنبلية">
          <video
            id="ivVideoEl"
            class="iv-video-el"
            width="1920"
            height="1080"
            preload="none"
            playsinline
            poster="${assetUrl(POSTER_FILE)}"
            aria-label="الفيديو التعريفي الشامل لموسوعة الأصول الحنبلية"
          >
            <source type="video/mp4" />
            <track kind="captions" srclang="ar" label="العربية" src="${assetUrl(VTT_FILE)}" />
          </video>

          <div id="ivLoadingBadge" class="iv-loading-badge hidden" aria-live="polite">
            <span class="iv-spinner" aria-hidden="true"></span>
            <span>جارٍ تحميل الفيديو...</span>
          </div>

          <div id="ivSubtitleBar" class="iv-subtitle-bar" aria-live="polite"></div>

          <div id="ivPosterOverlay" class="iv-poster-overlay">
            <img class="iv-poster-bg" src="${assetUrl(POSTER_FILE)}" alt="" width="1280" height="720" decoding="async" aria-hidden="true" />
            <div class="iv-poster-card" style="position:relative;z-index:2">
              <div class="iv-brand-logo-wrap">
                <img class="iv-brand-logo" src="${brandLogoUrl('logo-full.webp')}" alt="الشعار الرسمي لموسوعة الأصول الحنبلية" width="170" height="180" decoding="async" />
              </div>
              <div class="iv-card-kicker">الفيديو التعريفي الشامل (الإصدار المحدّث) • ${totalFmt}</div>
              <div class="iv-card-title">موسوعة الأصول الحنبلية</div>
              <div class="iv-card-sub">إعداد: عبد الله أحمد الحريتي</div>
              <button type="button" id="ivBigPlayBtn" class="iv-big-play-btn" aria-label="تشغيل الفيديو التعريفي">
                <span class="iv-play-triangle" aria-hidden="true">▶</span>
                <span>تشغيل الجولة التعريفية (${totalFmt})</span>
              </button>
              <div class="iv-card-pills">
                <span>تعليق عربي فصيح</span>
                <span>بدون موسيقى</span>
                <span>الأقسام الثمانية كاملةً</span>
              </div>
            </div>
          </div>

          <div id="ivEndedOverlay" class="iv-center-overlay hidden">
            <div id="ivEndedCardBody" class="iv-center-card"></div>
          </div>
        </div>

        <div class="iv-controls" dir="ltr">
          <div class="iv-progress-wrap" id="ivProgressWrap">
            <div class="iv-progress-track">
              <div id="ivProgressBuffered" class="iv-progress-buffered" style="width:0%"></div>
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
              aria-valuetext="00:00 — المقدمة والرئيسية"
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
              <button type="button" id="ivSpeedBtn" class="iv-ctrl-btn" data-speed="1" aria-label="سرعة التشغيل 1x" title="تغيير سرعة التشغيل">1×</button>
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
              <button type="button" id="ivCcBtn" class="iv-ctrl-btn" aria-label="إظهار أو إخفاء النص المصاحب" aria-pressed="false" title="النص المصاحب (الترجمة)">
                <span>CC</span><span class="hidden sm:inline">النص</span>
              </button>
              <button type="button" id="ivFsBtn" class="iv-ctrl-btn" aria-label="ملء الشاشة" title="ملء الشاشة">⛶</button>
            </div>
          </div>
        </div>
      </div>

      <details id="ivChaptersDisclosure" class="iv-chapters-disclosure">
        <summary class="iv-chapters-toggle">
          <span class="iv-chapters-toggle-main">
            <span class="iv-chapters-toggle-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="8" y1="6" x2="21" y2="6"></line>
                <line x1="8" y1="12" x2="21" y2="12"></line>
                <line x1="8" y1="18" x2="21" y2="18"></line>
                <line x1="3" y1="6" x2="3.01" y2="6"></line>
                <line x1="3" y1="12" x2="3.01" y2="12"></line>
                <line x1="3" y1="18" x2="3.01" y2="18"></line>
              </svg>
            </span>
            <span class="iv-chapters-toggle-title">فصول الفيديو التعريفي</span>
            <span class="iv-chapters-count-pill">10 فصول</span>
          </span>
          <span class="iv-chapters-toggle-action">
            <span class="iv-chapters-action-label iv-chapters-action-open">عرض الفصول</span>
            <span class="iv-chapters-action-label iv-chapters-action-close">إخفاء الفصول</span>
            <svg class="iv-chapters-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </span>
        </summary>
        <div class="iv-chapters-panel">
          <div class="iv-chapters-strip" role="navigation" aria-label="فصول الفيديو التعريفي">
            ${chapterPillsHtml}
          </div>
          <div class="iv-details-footer">
            <span class="iv-details-note">فيديو تعريفي 2.5D • تعليق عربي فصيح بدون موسيقى • نص مصاحب اختياري (CC)</span>
            <div class="iv-details-links">
              <a href="${DRIVE_WEB_URL}" target="_blank" rel="noopener noreferrer" class="iv-drive-link">نسخة الويب والجوال (Drive) ↗</a>
              <a href="${DRIVE_HD_URL}" target="_blank" rel="noopener noreferrer" class="iv-drive-link">النسخة الكاملة 1080p (Drive) ↗</a>
            </div>
          </div>
        </div>
      </details>
    `;

    videoEl = document.getElementById('ivVideoEl');
    renderEndedContent(false);
    bindVideoEvents();
    bindEvents(mount);
    syncUI(true);
  }

  function bindVideoEvents() {
    if (!videoEl) return;

    videoEl.addEventListener('loadedmetadata', () => {
      if (Number.isFinite(videoEl.duration) && videoEl.duration > 10) {
        vState.duration = videoEl.duration;
      }
      disableNativeTracks();
      updateBufferedBar();
      syncUI(true);
    });

    videoEl.addEventListener('timeupdate', () => {
      vState.currentTime = videoEl.currentTime || 0;
      syncUI(false);
    });

    videoEl.addEventListener('progress', updateBufferedBar);

    videoEl.addEventListener('waiting', () => {
      if (vState.started && !vState.ended) {
        vState.buffering = true;
        syncUI(false);
      }
    });

    videoEl.addEventListener('playing', () => {
      vState.playing = true;
      vState.ended = false;
      vState.buffering = false;
      vState.hasError = false;
      syncUI(false);
    });

    videoEl.addEventListener('canplay', () => {
      vState.buffering = false;
      updateBufferedBar();
      syncUI(false);
    });

    videoEl.addEventListener('pause', () => {
      vState.playing = false;
      vState.buffering = false;
      syncUI(false);
    });

    videoEl.addEventListener('ended', () => {
      vState.playing = false;
      vState.ended = true;
      vState.buffering = false;
      vState.currentTime = vState.duration || TOTAL_DURATION;
      renderEndedContent(false);
      syncUI(true);
    });

    videoEl.addEventListener('error', () => {
      if (!vState.sourceAttached) return;
      vState.playing = false;
      vState.buffering = false;
      vState.hasError = true;
      renderEndedContent(true);
      syncUI(true);
    });
  }

  function bindEvents(mount) {
    const shell = document.getElementById('ivPlayerShell');
    const bigPlay = document.getElementById('ivBigPlayBtn');
    const playPauseBtn = document.getElementById('ivPlayPauseBtn');
    const stage = document.getElementById('ivStage');
    const seekRange = document.getElementById('ivSeekRange');
    const progressWrap = document.getElementById('ivProgressWrap');
    const hoverTip = document.getElementById('ivHoverTip');
    const speedBtn = document.getElementById('ivSpeedBtn');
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
          vState.hasError = false;
          vState.sourceAttached = false;
          startPlayback(0);
          return;
        }
        if (e.target.closest('button, a')) return;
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
        const hoverSec = ratio * (vState.duration || TOTAL_DURATION);
        const ch = findChapter(hoverSec);
        hoverTip.textContent = `${fmtTime(hoverSec)} • ${ch.num}. ${ch.label}`;
        hoverTip.style.left = `${(ratio * 100).toFixed(1)}%`;
        hoverTip.classList.remove('hidden');
      });
      progressWrap.addEventListener('pointerleave', () => {
        hoverTip.classList.add('hidden');
      });
    }

    if (speedBtn) {
      speedBtn.addEventListener('click', () => {
        vState.speedIdx = (vState.speedIdx + 1) % SPEEDS.length;
        if (videoEl) videoEl.playbackRate = SPEEDS[vState.speedIdx];
        syncUI(false);
      });
    }

    if (muteBtn) {
      muteBtn.addEventListener('click', () => {
        vState.muted = !vState.muted;
        if (!vState.muted && vState.volume <= 0.01) vState.volume = 0.85;
        if (videoEl) {
          videoEl.muted = vState.muted;
          videoEl.volume = vState.muted ? 0 : vState.volume;
        }
        syncUI(false);
      });
    }

    if (volRange) {
      volRange.addEventListener('input', (e) => {
        const val = Number(e.target.value) / 100;
        vState.volume = Math.max(0, Math.min(1, val));
        vState.muted = vState.volume <= 0.005;
        if (videoEl) {
          videoEl.muted = vState.muted;
          videoEl.volume = vState.muted ? 0 : vState.volume;
        }
        syncUI(false);
      });
    }

    if (ccBtn) {
      ccBtn.addEventListener('click', () => {
        vState.subtitlesOn = !vState.subtitlesOn;
        syncUI(true);
      });
    }

    if (fsBtn) {
      fsBtn.addEventListener('click', toggleFullscreen);
    }

    if (shell) {
      shell.addEventListener('keydown', (e) => {
        if (e.target && e.target.tagName === 'INPUT') return;
        const k = e.key.toLowerCase();
        if (k === ' ' || k === 'k') {
          e.preventDefault();
          if (vState.playing) pausePlayback();
          else startPlayback();
        } else if (k === 'arrowright') {
          e.preventDefault();
          seekTo(vState.currentTime + 5, vState.playing);
        } else if (k === 'arrowleft') {
          e.preventDefault();
          seekTo(vState.currentTime - 5, vState.playing);
        } else if (k === 'm') {
          if (muteBtn) muteBtn.click();
        } else if (k === 'c') {
          if (ccBtn) ccBtn.click();
        } else if (k === 'f') {
          toggleFullscreen();
        }
      });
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
        const curShell = document.getElementById('ivPlayerShell');
        if (!fsEl && vState.fullscreen) {
          vState.fullscreen = false;
          if (curShell) curShell.classList.remove('is-fullscreen');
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
    const ch = CHAPTERS.find((c) => c.id === Number(chapterId));
    if (ch) startPlayback(ch.start);
  };
})();
