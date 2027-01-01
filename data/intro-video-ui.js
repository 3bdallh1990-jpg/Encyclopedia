/* ==========================================================================
 * المشغّل التفاعلي للفيديو التعريفي الشامل (v3.0) — موسوعة الأصول الحنبلية
 * - فيديو موشن جرافيك 2.5D/3D بدقة 1920x1080 (30fps) مع تدفق سريع (faststart)
 * - 5 فصول متكاملة (المقدمة • الشرح الكبير و٧ مجلدات PDF • الشروح والتطور • المصطلحات الأصولية • المكتبة والبحث والخاتمة)
 * - تعليق صوتي عربي فصيح منقّح بلا موسيقى إطلاقاً + نص مصاحب اختياري (CC / WebVTT)
 * ========================================================================== */
(function () {
  'use strict';

  const TOTAL_DURATION = 301.104;
  const ASSET_BASE = './assets/intro-video/';
  const VIDEO_FILE = 'intro-v2.mp4';
  const POSTER_FILE = 'poster-v2.webp';
  const VTT_FILE = 'subtitles-ar.vtt';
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
    "num": "١",
    "start": 0.0,
    "end": 38.28,
    "label": "المقدمة والهوية",
    "fullTitle": "المشهد ١: التعريف بموسوعة الأصول الحنبلية وغايتها العلمية وهويتها المحدّثة"
  },
  {
    "id": 2,
    "num": "٢",
    "start": 38.28,
    "end": 125.112,
    "label": "الشرح الكبير و٧ مجلدات PDF",
    "fullTitle": "المشهد ٢: قسم «الشرح الكبير على مختصر التحرير» والمجلدات السبعة التفاعلية والحواشي"
  },
  {
    "id": 3,
    "num": "٣",
    "start": 125.112,
    "end": 183.696,
    "label": "الشروح والتطور",
    "fullTitle": "المشهد ٣: الشروح التسعة المقارنة، وتطور المسائل الأصولية، والمجموعات الموحّدة"
  },
  {
    "id": 4,
    "num": "٤",
    "start": 183.696,
    "end": 252.816,
    "label": "المصطلحات الأصولية",
    "fullTitle": "المشهد ٤: قسم المصطلحات الأصولية والمعاجم المدققة ومجلد «الجامع للمصطلحات»"
  },
  {
    "id": 5,
    "num": "٥",
    "start": 252.816,
    "end": 301.104,
    "label": "المكتبة والبحث والخاتمة",
    "fullTitle": "المشهد ٥: المكتبة المطبوعة الكاملة (٢٠ مجلداً PDF) والبحث الشامل والخاتمة"
  }
];

  const SUBTITLES = [
  {
    "start": 0.6,
    "end": 5.12,
    "text": "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. مَرْحَباً بِكُمْ فِي «مَوْسُوعَةِ الأُصُولِ"
  },
  {
    "start": 5.12,
    "end": 10.466,
    "text": "الحَنْبَلِيَّةِ»؛ مَشْرُوعٍ رَقْمِيٍّ وَمَطْبُوعٍ يُقَرِّبُ التُّرَاثَ الأُصُولِيَّ الحَنْبَلِيَّ"
  },
  {
    "start": 10.466,
    "end": 15.757,
    "text": "وَيُحَرِّرُ مَسَائِلَهُ حَوْلَ مَتْنِ «مُخْتَصَرِ التَّحْرِيرِ» لِابْنِ النَّجَّارِ الفُتُوحِيِّ"
  },
  {
    "start": 15.757,
    "end": 16.694,
    "text": "رَحِمَهُ اللَّهُ."
  },
  {
    "start": 17.194,
    "end": 22.167,
    "text": "تَسْتَوْعِبُ المَوْسُوعَةُ ثَمَانِمِئَةٍ وَعَشْرَ مَسَائِلَ مَعَ المُقَدِّمَةِ وَالخَاتِمَةِ،"
  },
  {
    "start": 22.167,
    "end": 26.98,
    "text": "وَأَلْفَيْنِ وَمِئَتَيْنِ وَسَبْعاً وَعِشْرِينَ فَرْعاً فِي اثْنَيْ عَشَرَ بَاباً وَمِئَةٍ"
  },
  {
    "start": 26.98,
    "end": 27.997,
    "text": "وَخَمْسَةِ فُصُولٍ."
  },
  {
    "start": 28.447,
    "end": 33.182,
    "text": "وَتَنْتَظِمُ فِي ثَمَانِيَةِ أَقْسَامٍ أُصُولِيَّةٍ وَثَلَاثَةِ مَسَارَاتٍ تَعْلِيمِيَّةٍ"
  },
  {
    "start": 33.182,
    "end": 37.546,
    "text": "وَبَحْثِيَّةٍ، فِي خِزَانَةٍ مُيَسَّرَةٍ لِلطَّالِبِ وَالبَاحِثِ عَلَى السَّوَاءِ."
  },
  {
    "start": 38.78,
    "end": 43.385,
    "text": "فِي صَدْرِ المَوْسُوعَةِ يَأْتِي القِسْمُ الرَّابِعُ: «الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ"
  },
  {
    "start": 43.385,
    "end": 47.586,
    "text": "التَّحْرِيرِ»، مُكْتَمِلاً فِي جَمِيعِ المَسَائِلِ الثَّمَانِمِئَةِ وَالعَشْرِ مَعَ"
  },
  {
    "start": 47.586,
    "end": 49.003,
    "text": "المُقَدِّمَةِ وَالخَاتِمَةِ."
  },
  {
    "start": 49.453,
    "end": 54.653,
    "text": "يَعْتَمِدُ بِنْيَةً تَحْرِيرِيَّةً مُحْكَمَةً تَدْمُجُ تَمْهِيدَ البَابِ وَالفَصْلِ مَعَ مَعْنَاهُ"
  },
  {
    "start": 54.653,
    "end": 57.413,
    "text": "فِي وَحْدَةٍ تَمْهِيدِيَّةٍ وَاحِدَةٍ مُتَمَاسِكَةٍ."
  },
  {
    "start": 57.863,
    "end": 62.882,
    "text": "وَدَاخِلَ كُلِّ مَسْأَلَةٍ يُعْرَضُ المَتْنُ مَشْكُولاً، ثُمَّ فَكُّ العِبَارَةِ وَالفُرُوعُ"
  },
  {
    "start": 62.882,
    "end": 67.684,
    "text": "مُنْتَظِمَةً بِسَلَاسَةٍ، وَأَقْوَالُ العُلَمَاءِ مَعَ الِاكْتِفَاءِ بِعِبَارَةِ «وَهُوَ"
  },
  {
    "start": 67.684,
    "end": 71.939,
    "text": "المُعْتَمَدُ فِي المَذْهَبِ» بِلَا شَارَاتٍ زَائِدَةٍ، مَعَ بَسْطِ الأَدِلَّةِ"
  },
  {
    "start": 71.939,
    "end": 75.268,
    "text": "وَالمُنَاقَشَاتِ وَسَبَبِ الخِلَافِ وَثَمَرَتِهِ وَالقُيُودِ."
  },
  {
    "start": 75.768,
    "end": 80.598,
    "text": "وَأُخْرِجَ «الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ» فِي سَبْعَةِ مُجَلَّدَاتٍ"
  },
  {
    "start": 80.598,
    "end": 85.978,
    "text": "تَفَاعُلِيَّةٍ بِصِيغَةِ «بِي دِي إِفْ»، تَبْلُغُ أَرْبَعَةَ آلَافٍ وَأَرْبَعَمِئَةٍ وَاثْنَتَيْنِ"
  },
  {
    "start": 85.978,
    "end": 91.468,
    "text": "وَأَرْبَعِينَ صَفْحَةً بِأَغْلِفَةٍ مُحَدَّثَةٍ وَأَلْفٍ وَمِئَةٍ وَعَشْرِ عَلَامَاتٍ مَرْجِعِيَّةٍ."
  },
  {
    "start": 91.918,
    "end": 97.184,
    "text": "بِتَوْسِيطٍ حَصْرِيٍّ لِعَنَاوِينِ الأَبْوَابِ وَالفُصُولِ، وَمُحَاذَاةٍ يُمْنَى لِلْمَسَائِلِ"
  },
  {
    "start": 97.184,
    "end": 101.442,
    "text": "وَالفُرُوعِ، مَعَ مَنْعِ انْفِصَالِ العَنَاوِينِ فِي أَوَاخِرِ الصَّفَحَاتِ."
  },
  {
    "start": 101.892,
    "end": 107.368,
    "text": "وَتَتَمَيَّزُ المُجَلَّدَاتُ السَّبْعَةُ بِحَوَاشٍ تَفَاعُلِيَّةٍ ثُنَائِيَّةِ الِاتِّجَاهِ فِي أَلْفٍ"
  },
  {
    "start": 107.368,
    "end": 112.2,
    "text": "وَثَمَانِمِئَةٍ وَثَلَاثٍ وَأَرْبَعِينَ حَاشِيَةً بِثَلَاثَةِ آلَافٍ وَسِتِّمِئَةٍ وَسِتٍّ"
  },
  {
    "start": 112.2,
    "end": 116.71,
    "text": "وَثَمَانِينَ رَابِطاً دَاخِلِيّاً؛ فَيَنْقُرُ القَارِئُ عَلَى الرَّقْمِ فِي المَتْنِ"
  },
  {
    "start": 116.71,
    "end": 122.079,
    "text": "فَيَنْتَقِلُ إِلَى الحَاشِيَةِ أَسْفَلَ الصَّفْحَةِ، ثُمَّ يَنْقُرُ عَلَيْهَا فَيَعُودُ لِمَوْضِعِهِ"
  },
  {
    "start": 122.079,
    "end": 124.388,
    "text": "فَوْراً بِوَقَارٍ طِبَاعِيٍّ كِلَاسِيكِيٍّ."
  },
  {
    "start": 125.612,
    "end": 130.804,
    "text": "وَيَتَكَامَلُ مَعَهُ القِسْمُ الخَامِسُ: «الشُّرُوحُ التِّسْعَةُ»، الَّذِي يَجْمَعُ سَبْعَةَ"
  },
  {
    "start": 130.804,
    "end": 135.939,
    "text": "شُرُوحٍ أَصِيلَةٍ مَعَ «التَّحْبِيرِ» وَ«إِتْحَافِ ذَوِي البَصَائِرِ» لِلِاسْتِزَادَةِ، فِي"
  },
  {
    "start": 135.939,
    "end": 140.848,
    "text": "وَاحِدٍ وَعِشْرِينَ أَلْفاً وَسَبْعِمِئَةٍ وَثَمَانٍ وَخَمْسِينَ حَاشِيَةً مُحَرَّرَةً."
  },
  {
    "start": 141.298,
    "end": 146.52,
    "text": "وَقَدْ وُحِّدَتِ المَبَاحِثُ المُتَرَابِطَةُ فِي مِئَةٍ وَتِسْعٍ وَخَمْسِينَ مَجْمُوعَةً مُوَحَّدَةَ"
  },
  {
    "start": 146.52,
    "end": 151.219,
    "text": "المَحَاوِرِ تَتَّسِقُ بَيْنَ «الشَّرْحِ الكَبِيرِ» وَ«الشُّرُوحِ التِّسْعَةِ» وَ«تَطَوُّرِ"
  },
  {
    "start": 151.219,
    "end": 154.979,
    "text": "المَسَائِلِ» لِتَيْسِيرِ المُقَارَنَةِ مَعَ حِفْظِ النُّصُوصِ كَامِلَةً."
  },
  {
    "start": 155.429,
    "end": 160.44,
    "text": "أَمَّا القِسْمُ السَّادِسُ، «تَطَوُّرُ المَسَائِلِ الأُصُولِيَّةِ»، فَيَتَتَبَّعُ المَسْأَلَةَ"
  },
  {
    "start": 160.44,
    "end": 165.131,
    "text": "عَبْرَ أَرْبَعَةٍ وَعِشْرِينَ مَصْدَراً حَنْبَلِيّاً مِنَ الإِمَامِ أَحْمَدَ إِلَى ابْنِ"
  },
  {
    "start": 165.131,
    "end": 170.143,
    "text": "النَّجَّارِ، فِي ثَمَانِيَةِ آلَافٍ وَثَمَانِيَةٍ وَثَلَاثِينَ شَاهِداً مُوَثَّقاً وَتَحْلِيلٍ"
  },
  {
    "start": 170.143,
    "end": 170.729,
    "text": "رُبَاعِيٍّ."
  },
  {
    "start": 171.179,
    "end": 176.308,
    "text": "وَيُتَاحُ كَذَلِكَ فِي اثْنَيْ عَشَرَ مُجَلَّداً مَطْبُوعاً بِصِيغَةِ «بِي دِي إِفْ»، تَبْلُغُ"
  },
  {
    "start": 176.308,
    "end": 181.709,
    "text": "سِتَّةَ آلَافٍ وَثَمَانَمِئَةٍ وَخَمْساً وَخَمْسِينَ صَفْحَةً مَعَ مُجَلَّدٍ خَاصٍّ لِلْكَشَّافَاتِ"
  },
  {
    "start": 181.709,
    "end": 182.964,
    "text": "السِّتَّةِ الجَامِعَةِ."
  },
  {
    "start": 184.196,
    "end": 188.954,
    "text": "وَيُفْرِدُ القِسْمُ السَّابِعُ «مُعْجَمَ المُصْطَلَحَاتِ الأُصُولِيَّةِ» فِي خَمْسِمِئَةِ"
  },
  {
    "start": 188.954,
    "end": 194.14,
    "text": "مُصْطَلَحٍ أُصُولِيٍّ خَالِصٍ: أَرْبَعِمِئَةٍ وَسَبْعٍ وَعِشْرِينَ مِنْ «مُخْتَصَرِ التَّحْرِيرِ»"
  },
  {
    "start": 194.14,
    "end": 198.363,
    "text": "وَشُرُوحِهِ، وَثَلَاثٍ وَسَبْعِينَ فِي مُلْحَقِ المُصْطَلَحَاتِ المُشْتَرَكَةِ."
  },
  {
    "start": 198.813,
    "end": 203.828,
    "text": "وَيَسْتَنِدُ إِلَى تَدْقِيقِ ثَلَاثَةِ مَعَاجِمَ مُعْتَمَدَةٍ: «الشَّامِلِ» لِلنَّمْلَةِ،"
  },
  {
    "start": 203.828,
    "end": 209.011,
    "text": "وَ«مُعْجَمِ سَانُو»، وَ«المُصْطَلَحَاتِ الأُصُولِيَّةِ وَتَسَلْسُلِهَا التَّارِيخِيِّ»، مَعَ"
  },
  {
    "start": 209.011,
    "end": 213.856,
    "text": "حَقْلِ الِاسْتِزَادَةِ مِنْ مَوْسُوعَةِ رَفِيقِ العَجَمِ فِي أَرْبَعِمِئَةٍ وَخَمْسَةِ"
  },
  {
    "start": 213.856,
    "end": 214.645,
    "text": "مُصْطَلَحَاتٍ."
  },
  {
    "start": 215.095,
    "end": 221.25,
    "text": "بِنُصُوصٍ مُدَقَّقَةٍ وَآيَاتٍ قُرْآنِيَّةٍ مُوَثَّقَةٍ وَحَوَاشٍ مَفْصُولَةٍ، وَخَمْسِمِئَةِ مُلَخَّصٍ"
  },
  {
    "start": 221.25,
    "end": 226.089,
    "text": "عِلْمِيٍّ مُوَحَّدٍ، وَسِجِلِّ المُرَادِفَاتِ وَتَحْرِيرِ الفُرُوقِ الدَّقِيقَةِ."
  },
  {
    "start": 226.54,
    "end": 231.691,
    "text": "وَيُتَوَّجُ القِسْمُ بِمُجَلَّدٍ مَطْبُوعٍ فَاخِرٍ بِعُنْوَانِ «الجَامِعُ لِلْمُصْطَلَحَاتِ"
  },
  {
    "start": 231.691,
    "end": 236.786,
    "text": "الأُصُولِيَّةِ» فِي ثَمَانِمِئَةٍ وَثَمَانٍ وَسَبْعِينَ صَفْحَةً، مَعَ بَحْثٍ وَتَصْفِيَةٍ"
  },
  {
    "start": 236.786,
    "end": 239.334,
    "text": "فَوْرِيَّةٍ وَرَبْطٍ مُبَاشِرٍ بِالمَسَائِلِ."
  },
  {
    "start": 239.784,
    "end": 244.961,
    "text": "إِلَى جَانِبِ مُشَجَّرَاتِ المَتْنِ التَّفَاعُلِيَّةِ، وَحَقِيبَةِ «النَّظْمِ الصَّغِيرِ» فِي"
  },
  {
    "start": 244.961,
    "end": 250.026,
    "text": "تِسْعِينَ بَيْتاً، وَ«نِظَامِ الأُصُولِ» فِي سَبْعِمِئَةٍ وَأَرْبَعٍ وَثَمَانِينَ مَادَّةً،"
  },
  {
    "start": 250.026,
    "end": 252.086,
    "text": "وَفَهْرَسِ الأَعْلَامِ وَالمَصَادِرِ."
  },
  {
    "start": 253.316,
    "end": 258.755,
    "text": "تَجْتَمِعُ إِصْدَارَاتُ المَوْسُوعَةِ فِي مَكْتَبَةٍ رَقْمِيَّةٍ مِنْ عِشْرِينَ مُجَلَّداً بِصِيغَةِ"
  },
  {
    "start": 258.755,
    "end": 263.76,
    "text": "«بِي دِي إِفْ» بِإِجْمَالِيِّ اثْنَيْ عَشَرَ أَلْفاً وَمِئَةٍ وَخَمْسٍ وَسَبْعِينَ صَفْحَةً:"
  },
  {
    "start": 263.76,
    "end": 268.927,
    "text": "سَبْعَةٍ لِـ«الشَّرْحِ الكَبِيرِ عَلَى مُخْتَصَرِ التَّحْرِيرِ»، وَاثْنَيْ عَشَرَ لِـ«تَطَوُّرِ"
  },
  {
    "start": 268.927,
    "end": 273.442,
    "text": "المَسَائِلِ»، وَمُجَلَّدِ «الجَامِعِ لِلْمُصْطَلَحَاتِ»، مَعَ طَبْعَتَيْ النِّظَامِ"
  },
  {
    "start": 273.442,
    "end": 274.204,
    "text": "وَالحَقِيبَةِ."
  },
  {
    "start": 274.704,
    "end": 279.468,
    "text": "وَيُمَكِّنُكَ البَحْثُ الشَّامِلُ الفَوْرِيُّ مِنَ الوُصُولِ إِلَى أَيِّ مَسْأَلَةٍ أَوْ مُصْطَلَحٍ"
  },
  {
    "start": 279.468,
    "end": 283.654,
    "text": "أَوْ قَاعِدَةٍ أَوْ حَاشِيَةٍ عَبْرَ الأَقْسَامِ الثَّمَانِيَةِ بِلَمْحَةِ بَصَرٍ عَلَى"
  },
  {
    "start": 283.654,
    "end": 284.809,
    "text": "الحَاسُوبِ وَالجَوَّالِ."
  },
  {
    "start": 285.309,
    "end": 290.692,
    "text": "ابْدَأْ رِحْلَتَكَ العِلْمِيَّةَ الآنَ فِي «مَوْسُوعَةِ الأُصُولِ الحَنْبَلِيَّةِ»؛ تَصَفَّحِ"
  },
  {
    "start": 290.692,
    "end": 296.364,
    "text": "الأَقْسَامَ التَّفَاعُلِيَّةَ وَحَمِّلِ المُجَلَّدَاتِ مَجَّاناً. وَصَلَّى اللَّهُ وَسَلَّمَ عَلَى"
  },
  {
    "start": 296.364,
    "end": 299.778,
    "text": "نَبِيِّنَا مُحَمَّدٍ، وَعَلَى آلِهِ وَصَحْبِهِ أَجْمَعِينَ."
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
        <div class="iv-card-title">يمكنك مشاهدة الفيديو مباشرةً على Google Drive</div>
        <div class="iv-outro-actions">
          <a href="${DRIVE_HD_URL}" target="_blank" rel="noopener" class="iv-cta-primary">فتح نسخة 1080p على Google Drive ↗</a>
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
      <div class="iv-header">
        <h2 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">جولة شاملة في موسوعة الأصول الحنبلية</h2>
        <div class="flex items-center justify-center gap-2 flex-wrap text-[11px] text-[var(--muted-foreground)] font-semibold">
          <span>فيديو تعريفي 2.5D • بدون موسيقى • نص مصاحب اختياري</span>
          <a href="${DRIVE_HD_URL}" target="_blank" rel="noopener" class="px-2.5 py-0.5 rounded-full bg-[var(--content)] border border-[var(--border)] hover:border-[var(--primary)] text-[var(--primary)] font-bold transition whitespace-nowrap">نسخة 1080p الأصلية (Google Drive) ↗</a>
        </div>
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

      <div class="iv-chapters-strip" role="navigation" aria-label="فصول الفيديو التعريفي">
        ${chapterPillsHtml}
      </div>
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
