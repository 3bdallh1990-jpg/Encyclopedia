# منظومة إنتاج الفيديو التعريفي الشامل (`promo-video/`)

تُدير هذه المنظومة كامل خط إنتاج الفيديو التعريفي الرسمي لـ **«موسوعة الأصول الحنبلية»** بدقة `1920×1080` (`1080p @ 30fps`)، بصوت عربي فصيح مضبوط بالشكل التام و**بلا موسيقى إطلاقاً** (مؤثرات انتقالية صوتية هادئة غير موسيقية فقط)، مع دعم الاستبدال الفوري للتعليق الصوتي بتسجيل بشري بأمر واحد.

## بنية المجلد
- [`voiceover_script.json`](voiceover_script.json): النص الكامل المشكول للمشاهد الخمسة، والأرقام المحققة من المستودع، وقائمة العبارات المحظورة.
- [`HUMAN_RECORDING_GUIDE.md`](HUMAN_RECORDING_GUIDE.md): دليل الاستوديو لتسجيل التعليق البشري (المقاطع الخمسة، المدد المستهدفة، ونص كل مقطع بالشكل التام).
- [`generate_tts.py`](generate_tts.py): يولّد المقاطع الصوتية الخمسة (`audio/01_intro.mp3` إلى `audio/05_pdf_library_outro.mp3`) عبر `edge-tts` (`ar-SA-HamedNeural`) مع `audio/timings.json` و`audio/subtitles-ar.vtt`.
- [`capture_assets.py`](capture_assets.py): يشغّل خادم الموقع المحلي ويلتقط عبر `Playwright` جميع لقطات الواجهة الحيّة بدقة `1080p`، ويصوّر صفحات الـ PDF الفعلية ولقطات الحركة التفاعلية للحواشي ثنائية الاتجاه.
- [`build_video.py`](build_video.py): يركّب المشاهد الخمسة بـ 21 لقطة متزامنة مع الصوت والمؤثرات غير الموسيقية (نبرة تقليب ورق خفيفة + نسيم انتقال هادئ + نقرة حاشية ناعمة)، ويصدّر الفيديو النهائي في `output/encyclopedia-intro-1080p.mp4` ويزامنه تلقائياً مع الموقع (`assets/intro-video/intro-v2.mp4`، `poster-v2.webp`، `subtitles-ar.vtt`، و`data/intro-video-ui.js`).
- [`replace_voiceover.py`](replace_voiceover.py): سكربت استبدال الصوت الآلي بتسجيل بشري (لمقطع واحد أو لجميع المقاطع الخمسة) بأمر واحد.

## أوامر التشغيل السريعة

### 1. إعادة بناء الفيديو بالكامل
```bash
python3 promo-video/generate_tts.py
python3 promo-video/capture_assets.py
python3 promo-video/build_video.py
```

### 2. استبدال التعليق الصوتي بتسجيل بشري (أمر واحد)
ضع ملفاتك الصوتية المسجّلة في مجلد (مثلاً `./human_takes/`) بالأسماء التالية (بصيغة `.wav` أو `.mp3` أو `.m4a` أو `.flac`):
- `01_intro.wav`
- `02_sharh_kabir.wav`
- `03_shuruh_tatawwur.wav`
- `04_terms_section.wav`
- `05_pdf_library_outro.wav`

ثم نفّذ فحصاً تجريبياً (`--dry-run`) أو الاستبدال الفعلي المباشر:
```bash
# فحص تجريبي دون تعديل
python3 promo-video/replace_voiceover.py --input-dir ./human_takes --dry-run

# استبدال كامل وإعادة بناء الفيديو ومزامنة الموقع تلقائياً
python3 promo-video/replace_voiceover.py --input-dir ./human_takes

# أو استبدال مقطع واحد فقط (مثلاً المشهد الثاني)
python3 promo-video/replace_voiceover.py --segment 02_sharh_kabir=./my_take2.wav
```
