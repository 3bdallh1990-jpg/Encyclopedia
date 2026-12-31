#!/usr/bin/env python3
"""
Round-2 Deep Structural, Punctuation & Lexicon-Guided OCR Restoration Engine
===========================================================================
Operates on `data/terms_sources.js` (all 766 book entries + 4,941 footnotes)
using the verified 139,353-word Encyclopedia Reference Lexicon + Hunspell-ar.

Layers:
  1. Ornamental divider & chapter-divider plate removal (Nashaa page-number
     box tassels `ار مسا` / `سسسسسا` / `ويتزار`, Shamil plates `ثانانا / ل د از`).
  2. Strict ASCII symbol elimination (`* < > + ' " ~ ^ | \\ @ $ % &`) outside
     Sano's verified parenthesized English equivalents.
  3. Conflicting punctuation normalization (`؛؟:` `،؛` `'.` `،.` `::` `،،`)
     and per-paragraph guillemet balancing (`count('«') == count('»')`).
  4. Stray `0`/`1` pseudo-bullet & `1 لأول` -> `الأول` repair, plus Sano
     bullet (`• `) and example marker normalization.
  5. Systematic Arabic OCR structural restoration:
     - Glued tanween-alif split (`شرعًالعذر` -> `شرعًا لعذر`)
     - Double tanween cleanup (`ًاً` -> `اً`)
     - Leading-diacritic dropped-letter repair (`ُمِلَ`->`عُمِلَ`, `ُلْف`->`كُلِّف`, `ُقتض`->`مقتضٍ`)
     - Calligraphy ligatures (`كِلَنْهِ`/`كَلنهُ`->`رحمه الله`, `النبي كي`->`النبي ﷺ`)
     - Lexicon-guarded tanween-comma-as-hamza (`شرعاء`->`شرعاً،`, `العدوء`->`العدو،`)
     - Lexicon-guarded dropped final hamza (`الأسما`->`الأسماء`, `وبنا، على`->`وبناءً على`)
     - Curated high-frequency Usul OCR dictionary
     - Ultra-conservative UNIQUE-match Arabic OCR confusion-pair corrector
       backed by the 9.2M-token Encyclopedia Reference Lexicon + Hunspell-ar!
"""

from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

LEXICON_PATH = Path("/tmp/enc_arabic_lexicon.json")

DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR_TOKEN_RE = re.compile(r"[\u0621-\u064A\u064B-\u065F\u0670]+")
SANO_EN_RE = re.compile(r"\([A-Za-z][A-Za-z0-9\s,\-\/'\.;:&]{2,}\)")

# Verified Usul scholars, book titles & technical terms not in modern Hunspell-ar
SCHOLAR_WHITELIST: set[str] = {
    "الأسمندي", "للأسمندي", "الحصكفي", "الشوشاوي", "المسطاسي", "الباقلاني",
    "البزدوي", "السرخسي", "الدبوسي", "الشيرازي", "الآمدي", "الزركشي", "التفتازاني",
    "القرافي", "الطوفي", "المرداوي", "الفتوحي", "السبكي", "المحلي", "الأسنوي",
    "الإسنوي", "البيضاوي", "الإيجي", "الأيجي", "الجرجاني", "الرازي", "الجويني",
    "الغزالي", "الشاطبي", "الشوكاني", "البعلي", "الكفوي", "الفيروزآبادي",
    "الزبيدي", "الفيومي", "الأنصاري", "الكلوذاني", "السمعاني", "الصيمري",
    "الشنشوري", "السلمي", "النملة", "سانو", "الشنقيطي", "العثيمين", "القحطاني",
    "الأرموي", "الكاتبي", "الأبهري", "البخاري", "النسفي", "السعد", "العضد",
    "الماوردي", "الروياني", "الصفي", "الهندي", "التلمساني", "المازري",
    "الباجي", "الكيا", "الهراسي", "الأبياري", "الكوراني", "المناوي",
    "الكرابيسي", "المزني", "البويطي", "الشاشي", "الجصاص", "الخوارزمي",
    "السمرقندي", "اللامشي", "التفليسي", "الأصفهاني", "الشهرستاني", "المقري",
    "المواق", "المغيلي", "الونشريسي", "الرهوني", "البناني", "العطار",
    "الدمشقي", "المقدسي", "العسقلاني", "السيوطي", "النووي", "الرافعي",
    "التقريب", "المستصفى", "المعتمد", "الإحكام", "المحصول", "المنخول",
    "البرهان", "اللمع", "التبصرة", "القواطع", "العدة", "التمهيد", "الواضح",
    "المسودة", "التحبير", "التحرير", "الروضة", "الموافقات", "التنقيح",
    "النفائس", "الكافية", "المنهاج", "التحصيل", "الحاصل", "البحر", "المحيط",
    "الإيضاح", "التقرير", "فواتح", "الرحموت", "تيسير", "التلويح", "التوضيح",
    "كشف", "الأسرار", "إيساغوجي", "إرشاد", "الفحول", "مذكرة", "المهذب",
    "إتحاف", "البصائر", "الذخر", "الحرير", "الكوكب", "المنير", "الخصائص",
    "والزاء", "والحاء", "والخاء", "فالباقلاني", "للبابرتي", "البابرتي", "تنقيحة",
    "للجويني", "للغزالي", "للرازي", "للآمدي", "للطوفي", "للزركشي", "للقرافي",
}

# Known ornamental / divider / chapter-plate garbage patterns (drop entire line/para)
ORNAMENT_PARA_RE = re.compile(
    r"(?:"
    r"ويتزار|سسسس|مببب|سمسس|دبلبيب|ممسس|متاارق|لتتاري|رتتار|"
    r"ثانانا|ثاثانا|ثالثانا|ثانالا|نانانا|قالانا|ناقانا|قانثانا|اانا|نالانا|اناا|"
    r"ار\s+مسا|نه\s+مسا|ا\s+سس[ااً]+|رنا\s+سسا|كيزا\s*\d*\s*سسا|زا،?\s*سسا|ثااة،?\s*سسا|يجري\s+سسا|انمع\s+سيس[ااً]+|"
    r"لاتم\s+سسا|بار\s+يسا|ركعبار،?\s*يسا|ربق\s+لي|رمث\s+لي|ار\s+عر\s+لي|بيط\s*-|ل\s+د\s+از|ب\s+لس\s+ذا|"
    r"بثفات\s+مصطلحات|مصطلحات\s+الأدلة\.\s*يب|"
    r"ءءء|اااي\s+انها|المسحث\s+الخا|المحث\s+التا"
    r")"
)

_D = r"[\u064B-\u065F\u0670]*"

# High-precision curated Round-2 OCR word/phrase repairs
ROUND2_FIXES: list[tuple[re.Pattern[str], str]] = [
    # Calligraphy ligatures (رحمه الله / ﷺ / تعالى) — diacritic-tolerant!
    (re.compile(r"\bك[َُِّ]*ل[َُِّ]*[نث][َُِّْ]*ه[َُِ]?\b"), "رحمه الله"),
    (re.compile(r"\bك[َُِ]*ثن[َُِ]*ه[َُِ]?\b"), "رحمه الله"),
    (re.compile(r"\bكَلله\b"), "رحمه الله"),
    (re.compile(r"\bاللقوض\b"), "النقوض"),
    (re.compile(
        r"\b(النبي|الرسول|محمد|رسول\s+الله|بقوله|لقوله|قوله|مبعثه|سنته|هديه|فعله|بأمره|المصطفى)"
        + _D + r"\s+(?:ك" + _D + r"ة|ك" + _D + r"ل" + _D + r"ل" + _D + r"ة|ك" + _D + r"ي" + _D + r"ة|ك" + _D + r"ي|ك" + _D + r"ل" + _D + r"ى|ك" + _D + r"ل)"
        + _D + r"(?=\s|[،؛\.\:\-\»]|$)"
    ), r"\1 ﷺ"),
    (re.compile(r"\bقال\s+الله\s+8\s*:"), "قال الله تعالى:"),
    (re.compile(r"\bتعا\s+لى\b"), "تعالى"),
    (re.compile(r"\bالله\s+تعا(?=\s|[:،؛\.]|$)"), "الله تعالى"),
    # Glued tanween-alif (tanween fath NEVER occurs mid-word in Arabic!)
    (re.compile(r"([\u0621-\u064A]{2,}ًا)([\u0621-\u064A]{2,})"), r"\1 \2"),
    (re.compile(r"([\u0621-\u064A]{2,}اً)([\u0621-\u064A]{2,})"), r"\1 \2"),
    # Double tanween
    (re.compile(r"ًاً|اًً|ًاّ|اًّ"), "اً"),
    # Verified Quranic verse OCR restorations (diacritic-tolerant, repeated across multiple entries)
    (re.compile(r"«إألم[^\]]{10,120}\[إبراهيم:\s*14\]»?"), "﴿أَلَمْ تَرَ كَيْفَ ضَرَبَ اللَّهُ مَثَلًا كَلِمَةً طَيِّبَةً كَشَجَرَةٍ طَيِّبَةٍ أَصْلُهَا ثَابِتٌ وَفَرْعُهَا فِي السَّمَاءِ﴾ [إبراهيم: 24]"),
    (re.compile(r"«آ[\u064B-\u065F]*س[\u064B-\u065F]*ل[\u064B-\u065F]*ه[\u064B-\u065F]*ا[^\]]{5,80}إبراهيم[^\]]*\]"), "﴿أَصْلُهَا ثَابِتٌ وَفَرْعُهَا فِي السَّمَاءِ﴾ [إبراهيم: 24]"),
    (re.compile(r"\(إإِنَ\s+الله\s+متم[^\]]{5,60}\[النساء:\s*58\]»?"), "﴿إِنَّ اللَّهَ يَأْمُرُكُمْ أَن تُؤَدُّوا الْأَمَانَاتِ إِلَىٰ أَهْلِهَا﴾ [النساء: 58]"),
    (re.compile(r"«?ف[\u064B-\u065F]*إ[\u064B-\u065F]*د[\u064B-\u065F]*ا[^\]]{5,45}\[البقرة:\s*700\]»?"), "﴿فَإِذَا قَضَيْتُم مَّنَاسِكَكُمْ﴾ [البقرة: 200]"),
    (re.compile(r"«يِذًا\s+فَوْيِيٍ\s+الصَّلَزةٌ\s+تَشَيِرْا\s+في\s+الأ\s*\[الجمعة:\s*10\]"), "﴿فَإِذَا قُضِيَتِ الصَّلَاةُ فَانتَشِرُوا فِي الْأَرْضِ﴾ [الجمعة: 10]"),
    (re.compile(r"\(ات(\d{3,4})\)"), r"(ت\1)"),
    (re.compile(r"\bمجازاً\s+ك\s+كما\b"), "مجازاً كما"),
    (re.compile(r"«أالكم\s+أنير\s+تنتتث»\s*وجب:ن"), "﴿الْحَجُّ أَشْهُرٌ مَّعْلُومَاتٌ﴾ [البقرة: 197]"),
    (re.compile(r"«إت[\u064B-\u065F]*اذ[\u064B-\u065F]*كر[\u064B-\u065F]*الله[^\]]{5,60}حج\]"), "﴿فَاذْكُرُوا اللَّهَ عِندَ الْمَشْعَرِ الْحَرَامِ﴾ [البقرة: 198]"),
    (re.compile(r"ودلا\s+ت[\u064B-\u065F]*ف[\u064B-\u065F]*ن[\u064B-\u065F]*\s+حن[\u064B-\u065F]*\s+ي[\u064B-\u065F]*ت[\u064B-\u065F]*ه[\u064B-\u065F]*د[\u064B-\u065F]*ك[^0-9]{0,20}80"), "﴿وَلَا تَقْرَبُوهُنَّ حَتَّىٰ يَطْهُرْنَ﴾ [البقرة: 222]"),
    (re.compile(r"(?:وإن\s+إن\s+)?شن\s+5\s+حمل\s+فقا[^:]{5,60}رتترى:"), "﴿وَإِن كُنَّ أُولَاتِ حَمْلٍ فَأَنفِقُوا عَلَيْهِنَّ حَتَّىٰ يَضَعْنَ حَمْلَهُنَّ﴾ [الطلاق: 6]،"),
    (re.compile(r"ورك\s+يوشب\s+وأسم\s+نكت\s+في\s+الْ?مَ?سَ?جِ?دٍ?ة،\s*وجتر:\s*بم"), "﴿وَلَا تُبَاشِرُوهُنَّ وَأَنتُمْ عَاكِفُونَ فِي الْمَسَاجِدِ﴾ [البقرة: 187]،"),
    # Specific verified Round-2 OCR repairs (including #131 القضاء + top corpus OOVs)
    (re.compile(r"\bالإأحكام\b"), "الإحكام"),
    (re.compile(r"\bاللإحكام\b"), "للإحكام"),
    (re.compile(r"\bالأآمدي\b"), "الآمدي"),
    (re.compile(r"\bالتجير\b"), "التحبير"),
    (re.compile(r"\bالمستصفيى\b"), "المستصفى"),
    (re.compile(r"\bاصطلاخا\b"), "اصطلاحاً"),
    (re.compile(r"\bالكتاتب\b"), "الكتاب"),
    (re.compile(r"\bالواءجب\b"), "الواجب"),
    (re.compile(r"\bالوادجب\b"), "الواجب"),
    (re.compile(r"\bالذهمن\b"), "الذهن"),
    (re.compile(r"\bابن\s+بزهان\b"), "ابن برهان"),
    (re.compile(r"\bابن\s+زهان\b"), "ابن برهان"),
    (re.compile(r"\bججعل\b"), "جعل"),
    (re.compile(r"\bرججحه\b"), "رجحه"),
    (re.compile(r"\bقياسن\b"), "قياس"),
    (re.compile(r"\bموحب\b"), "موجب"),
    (re.compile(r"\bالتزتيب\b"), "الترتيب"),
    (re.compile(r"\bيتزتب\b"), "يترتب"),
    (re.compile(r"\bالعققل\b"), "العقل"),
    (re.compile(r"\bاللسكوت\b"), "السكوت"),
    (re.compile(r"\bانيها\s*:"), "ثانيها:"),
    (re.compile(r"\bانيهما\s*:"), "ثانيهما:"),
    (re.compile(r"\bالثها\s*:"), "ثالثها:"),
    (re.compile(r"\bاتظر\s*:"), "انظر:"),
    (re.compile(r"\bالسايقين\b"), "السابقين"),
    (re.compile(r"\bالسايقة\b"), "السابقة"),
    (re.compile(r"\bالجهمور\b"), "الجمهور"),
    (re.compile(r"\bالجتهدين\b"), "المجتهدين"),
    (re.compile(r"\bالجتهد\b"), "المجتهد"),
    (re.compile(r"\bيسع\s+الفقية\b"), "يسع الفقيه"),
    (re.compile(r"\bاللغق\b"), "اللغة"),
    (re.compile(r"\bجزثيه\b"), "جزئيه"),
    (re.compile(r"\bبمقهوم\b"), "بمفهوم"),
    (re.compile(r"\bقذفالزوجة\b"), "قذف الزوجة"),
    (re.compile(r"\bزيذد\b"), "زيد"),
    (re.compile(r"\bالغوب\b"), "الثوب"),
    (re.compile(r"\bاتقييد\b"), "تقييد"),
    (re.compile(r"\bوالزوم\b"), "واللزوم"),
    (re.compile(r"\bقوطم\b"), "قولهم"),
    (re.compile(r"\bالحدثني\b"), "«حدثني"),
    (re.compile(r"\bالمريل\b"), "المرسل"),
    (re.compile(r"\bالاستشاء\b"), "الاستثناء"),
    (re.compile(r"\bصحاي[ًًا]+\b"), "صحابياً"),
    (re.compile(r"\bوغبر\s+بهذا\b"), "وعبّر بهذا"),
    (re.compile(r"\bمتوققًا\b"), "متوقفًا"),
    (re.compile(r"\bالمطلب\s+لأول\b"), "المطلب الأول"),
    (re.compile(r"\bالمطلب\s+الثا\s*(?:ني|لى)\b"), "المطلب الثاني"),
    (re.compile(r"\bالمبحث\s+الثا\s*ني\b"), "المبحث الثاني"),
    (re.compile(r"\bلمبحث\s+الثا\s*ل\s*بحث\s+الثاني\b"), "المبحث الثاني"),
    (re.compile(r"\bالمعتى\b|\bلمعتى\b"), "المعنى"),
    (re.compile(r"\bللغوي\b"), "اللغوي"),
    (re.compile(r"\bمعنىئ\b"), "معنى"),
    (re.compile(r"\bبمعنئ\b"), "بمعنى"),
    (re.compile(r"\bلمعنئ\b"), "لمعنى"),
    (re.compile(r"\bقضاءء\b"), "قضاء،"),
    (re.compile(r"\bالعدوء(?=\s|[،؛\.]|$)"), "العدو،"),
    (re.compile(r"\bالحدء(?=\s|[،؛\.]|$)"), "الحد،"),
    (re.compile(r"\bواحدء(?=\s|[،؛\.]|$)"), "واحد،"),
    (re.compile(r"\bالمغنيء(?=\s|[،؛\.]|$)"), "المغني،"),
    (re.compile(r"\bالفتاوىء(?=\s|[،؛\.]|$)"), "الفتاوى،"),
    (re.compile(r"\bفقط،ء\b"), "فقط،"),
    (re.compile(r"\bبعينه\s+ا\("), "بعينه»"),
    (re.compile(r"\bعلما،\s+البلاغة\b"), "علماء البلاغة"),
    (re.compile(r"\bالايما،\b"), "الإيماء،"),
    (re.compile(r"\bمقزن[ًا]+\b"), "مقترناً"),
    (re.compile(r"\bمتكث[ًا]+\b"), "متكئاً"),
    (re.compile(r"\bحدذد\b"), "حدّد"),
    (re.compile(r"\bمجمو\s+الفتاوى\b"), "مجموع الفتاوى"),
    (re.compile(r"\b(?:ثلاة|ثلائة|لاله)\s+هطالب\b"), "ثلاثة مطالب"),
    (re.compile(r"\bزيد\s+فط\b"), "زيد فقط"),
    (re.compile(r"\b(بدليل|أو|الشافعي)\s+ظي(?=\s|[،؛\.]|$)"), r"\1 ظني"),
    (re.compile(r"\bالمنا\s+سبا(?=\s|[،؛\.]|$)"), "المناسب"),
    (re.compile(r"\bالمنا\s+سباء(?=\s|[،؛\.]|$)"), "المناسب،"),
    (re.compile(r"\bالمنا\s+وله\b"), "المناولة"),
    # #131 القضاء specific verified fixes (against scanned PDFs!)
    (re.compile(r"\bأسم\s+لفعل\b"), "اسم لفعل"),
    (re.compile(r"\bمثل\s+م\s+فات\b"), "مثل ما فات"),
    (re.compile(r"\bوقبّه\b"), "وقته"),
    (re.compile(r"\bفل\s+كل\s+م\s+خرج\b"), "فعل كل ما خرج"),
    (re.compile(r"\bفل\s+كل\s+ما\s+خرج\b"), "فعل كل ما خرج"),
    (re.compile(r"\bإس[\u064B-\u065F]*ت[\u064B-\u065F]*دراك[ًا]+"), "استدراكاً"),
    (re.compile(r"\bلماسبق\b"), "لما سبق"),
    (re.compile(r"\bوجود[ُ]?\s+(?:ُقتض|مض|فتض)[:؛]?\b"), "وجود مقتضٍ"),
    (re.compile(r"\bولا\s+(?:يخلر|خلر)\b"), "ولا يخلو"),
    (re.compile(r"\bقضاءً\s+مَا\s+(?=وجب|لا\s+يجب)"), "قضاءً لما "),
    (re.compile(r"\bالقضًا\b"), "القضاء"),
    (re.compile(r"\bثم\s+أذاها\b"), "ثم أدّاها"),
    (re.compile(r"\bالمحدّه\b|\bالمحده\b"), "المحدّد"),
    (re.compile(r"\bالمحدّد\s+ها\s+شرع"), "المحدّد لها شرع"),
    (re.compile(r"\bمطلقاً\s+كم\s+كمن\b"), "مطلقاً، كمن"),
    (re.compile(r"\bضرعاء\b|\bضرعاً\b"), "شرعاً،"),
    (re.compile(r"\bشرعاء\b"), "شرعاً،"),
    (re.compile(r"\bأداء\s+اليْن\b"), "أداء الدَّيْن"),
    (re.compile(r"\bوبنا،\s+على\b"), "وبناءً على"),
    (re.compile(r"\bبنا،\s+على\b"), "بناءً على"),
    (re.compile(r"\bسوا،\s+(?=كان|أكان|في|من)"), "سواءً "),
    (re.compile(r"\bالدليل\s+الثانى\b"), "الدليل الثاني"),
    (re.compile(r"\bبعض\s+العلماء[؛؟:]+\s+وهو\s*:"), "بعض العلماء، وهو:"),
    (re.compile(r"«اقضاء»"), "«قضاء»"),
    (re.compile(r"«ادليلاً»"), "«دليلاً»"),
    (re.compile(r"\bلو\s*(?:ُلْف|ئْلف|لْف)\s+بالأداء\b"), "لو كُلِّف بالأداء"),
    (re.compile(r"\bكل\s+فعل\s+[\u064B-\u065F]*م[\u064B-\u065F]*ل[\u064B-\u065F]*"), "كل فعل عُمِلَ"),
    (re.compile(r"\bطُ\s+يختصان\b"), "لا يختصان"),
    (re.compile(r"\bكته\s+الأداء\b"), "كنه الأداء"),
    (re.compile(r"\bبالأمره\b"), "بالأمر"),
    (re.compile(r"\bالدبوسي\s*\(ت0\s*0\("), "الدبوسي (ت430)"),
    (re.compile(r"\bالشيرازي\s*\(ت4771\)"), "الشيرازي (ت476)"),
    (re.compile(r"\bالدبوسى\b"), "الدبوسي"),
    (re.compile(r"\bالطوفى\b"), "الطوفي"),
    (re.compile(r"\bوالطوفى\b"), "والطوفي"),
    (re.compile(r"\bوالزركشى\b"), "والزركشي"),
    (re.compile(r"\bالتفتازانى\b"), "التفتازاني"),
    (re.compile(r"\bوالتفتازانى\b"), "والتفتازاني"),
    (re.compile(r"\bالفتوحى\b"), "الفتوحي"),
    (re.compile(r"\bالنسفى\b"), "النسفي"),
    (re.compile(r"\bالجرجانى\b"), "الجرجاني"),
    (re.compile(r"\bالشافعى\b"), "الشافعي"),
    (re.compile(r"\bسيأتى\b"), "سيأتي"),
    (re.compile(r"\bالحتبلي\b"), "الحنبلي"),
    (re.compile(r"\bثتبية\s*:|\bتنيسك\s*:|\bنشيه\s*:"), "تنبيه:"),
    (re.compile(r"\bمنله\b"), "منه"),
    (re.compile(r"\bومنله\b"), "ومثله"),
    (re.compile(r"\bلأصوليي\b"), "الأصوليين"),
    (re.compile(r"\bقريا\s+في\s+نظر\b"), "قريباً في نظر"),
    (re.compile(r"\bاموضوع\b"), "الموضوع"),
    (re.compile(r"\bاللفطظ\b"), "اللفظ"),
    (re.compile(r"\bزمبان\s+وادض\b"), "زمان واحد"),
    # Fix `1 لأول` / `1 لأصوليين` / `1 الرابع` (OCR read ا/أ as 1!)
    (re.compile(r"(?<![0-9/])\b1\s+ل([\u0621-\u064A]{2,})"), r"ال\1"),
    (re.compile(r"(?:^|(?<=\n))\s*1\s+(ال[\u0621-\u064A]{3,})"), r"\1"),
    # Fix stray `)ل ` / `)0 إ:` / `إ:` after sentences
    (re.compile(r"\)\s*0\s*إ\s*:?"), "."),
    (re.compile(r"\)\s*ل(?=\s+وقد|\s+و)"), "."),
    # Fix `اما فعل بعد وقته` -> `«ما فعل بعد وقته`
    (re.compile(r":\s*اما\s+فعل\s+بعد\s+وقته"), ": «ما فعل بعد وقته"),
    # Fix `إنذ وضعت` -> `وإن وضعت`
    (re.compile(r"\bوإنذ\s+وضعت\b"), "وإن وضعت"),
]

# Arabic OCR single-character visual confusion table (strict high-precision pairs only)
OCR_CONFUSION_MAP: dict[str, str] = {
    "د": "ذ", "ذ": "د",
    "ر": "ز", "ز": "ر",
    "س": "ش", "ش": "س",
    "ص": "ض", "ض": "ص",
    "ط": "ظ", "ظ": "ط",
    "ع": "غ", "غ": "ع",
    "ف": "ق", "ق": "ف",
    "ح": "جخ", "ج": "حخ", "خ": "حج",
    "ب": "تثني", "ت": "بثنة", "ث": "بتنئ", "ن": "بتثي", "ي": "بنتى",
    "ى": "ي", "ة": "هت", "ه": "ة",
    "ئ": "ثيي", "أ": "اإ", "إ": "اأ", "ا": "أإل",
}


def strip_diac(s: str) -> str:
    return DIAC_RE.sub("", s)


class LexicalRestorer:
    def __init__(self, lex_path: Path = LEXICON_PATH) -> None:
        raw: dict[str, int] = json.loads(lex_path.read_text(encoding="utf-8"))
        self.enc_freq: dict[str, int] = raw
        self.enc_valid: set[str] = {w for w, c in raw.items() if c >= 2} | SCHOLAR_WHITELIST
        self.enc_alef: set[str] = {re.sub(r"[أإآٱ]", "ا", w) for w in self.enc_valid}
        self._hunspell_cache: dict[str, bool] = {}
        self.auto_fixes: Counter[str] = Counter()
        self.stats: Counter[str] = Counter()

    def is_in_enc(self, plain_w: str) -> bool:
        if plain_w in self.enc_valid:
            return True
        if re.sub(r"[أإآٱ]", "ا", plain_w) in self.enc_alef:
            return True
        return False

    def preload_hunspell(self, words: set[str]) -> None:
        unknown = [w for w in words if w not in self._hunspell_cache and not self.is_in_enc(w)]
        if not unknown:
            return
        proc = subprocess.run(
            ["hunspell", "-d", "ar", "-l"],
            input="\n".join(unknown) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        invalid = {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()}
        for w in unknown:
            self._hunspell_cache[w] = (w not in invalid)

    def is_valid_word(self, plain_w: str) -> bool:
        if len(plain_w) < 2:
            return True
        if self.is_in_enc(plain_w):
            return True
        return self._hunspell_cache.get(plain_w, False)

    def _find_unique_ocr_fix(self, plain_w: str) -> str | None:
        """
        Ultra-conservative single-edit OCR corrector:
        Only fires on OOV words (len >= 4) and only returns a correction when
        there is a CLEAR, UNAMBIGUOUS high-frequency match in the Encyclopedia lexicon!
        """
        if len(plain_w) < 4 or self.is_valid_word(plain_w):
            return None

        cands: dict[str, int] = {}

        def _check(cand: str) -> None:
            if cand != plain_w:
                f = self.enc_freq.get(cand, 0)
                if f >= 30:
                    cands[cand] = max(cands.get(cand, 0), f)

        # 1. Single confusion-pair substitution
        for i, ch in enumerate(plain_w):
            alts = OCR_CONFUSION_MAP.get(ch)
            if not alts:
                continue
            for alt in alts:
                _check(plain_w[:i] + alt + plain_w[i + 1:])

        # 2. Adjacent character transposition (e.g. الجهمور -> الجمهور)
        for i in range(len(plain_w) - 1):
            if plain_w[i] != plain_w[i + 1]:
                _check(plain_w[:i] + plain_w[i + 1] + plain_w[i] + plain_w[i + 2:])

        # 3. Single duplicate-letter deletion (e.g. العققل -> العقل, ججعل -> جعل)
        for i in range(len(plain_w) - 1):
            if plain_w[i] == plain_w[i + 1]:
                _check(plain_w[:i] + plain_w[i + 1:])

        # 4. Dropped final hamza after alef (`الأسما` -> `الأسماء`, `الاستثنا` -> `الاستثناء`)
        if plain_w.endswith("ا"):
            f_hamza = self.enc_freq.get(plain_w + "ء", 0)
            if f_hamza >= 5:
                return plain_w + "ء"

        if not cands:
            return None

        ranked = sorted(cands.items(), key=lambda kv: -kv[1])
        best_w, best_f = ranked[0]
        if len(ranked) == 1 and best_f >= 40:
            return best_w
        if len(ranked) >= 2:
            second_f = ranked[1][1]
            # Require decisive 12x dominance and high frequency
            if best_f >= 120 and best_f >= second_f * 12:
                return best_w
        return None

    def _is_garbled_ornament_para(self, para: str, is_tail: bool) -> bool:
        s = re.sub(r"\{\{FN:\d+\}\}", "", para).strip()
        if not s:
            return True
        if s == "---":
            return False
        # Direct known ornamental divider/banner signatures (when short!)
        if len(s) <= 85 and ORNAMENT_PARA_RE.search(s):
            return True
        # Short fragmented line with 3+ tiny 1-2 letter Arabic pieces (e.g. `ل د از`, `ب لس ذا`, `ربق لي ال ل`)
        toks = s.split()
        if 1 <= len(toks) <= 8 and len(s) <= 45:
            tiny_ar = sum(1 for t in toks if 1 <= len(strip_diac(t)) <= 2 and re.search(r"[\u0621-\u064A]", t))
            if tiny_ar >= 3 and tiny_ar / len(toks) >= 0.55:
                return True
        # Trailing chapter-divider plate / page-bottom ornament debris (only at the very end of an entry!)
        if is_tail and len(s) <= 55:
            if re.fullmatch(r"(?:في|ربط|رمق|اناا|سا|رز|\d+\s+سا|ار\s+سسا|ل\s+سا|ال\s+ل|اا\s+صا|بق\s+قب|رمق\s+لي(?:\s+ال)?|ريتزار.*|بي\s*-\s*الأب|يق\s*-\s*الأب|بي\s*--?\s*في)", strip_diac(s)):
                return True
            ar_words = [strip_diac(w) for w in re.findall(r"[\u0621-\u064A]{2,}", s)]
            if not ar_words:
                return True
            valid_ratio = sum(1 for w in ar_words if self.is_valid_word(w)) / len(ar_words)
            if valid_ratio < 0.40 and len(ar_words) <= 5:
                return True
            if re.search(r"(?:ثانياً|أولاً|ثالثاً)?\s*مصطلحات\s+الأدلة", s) and len(ar_words) <= 6:
                return True
        return False

    def _balance_paragraph_guillemets(self, p: str) -> str:
        """Guarantee `p.count('«') == p.count('»')` cleanly inside a paragraph."""
        # First convert matched ASCII "..." around Arabic phrases to «...»
        p = re.sub(r'"([^"\n]{2,140})"', r"«\1»", p)
        # Remove empty guillemets
        p = re.sub(r"«\s*»", "", p)

        opens = p.count("«")
        closes = p.count("»")
        if opens == closes:
            # Verify no inverted » before «
            depth = 0
            fixed = []
            for ch in p:
                if ch == "«":
                    depth += 1
                    fixed.append(ch)
                elif ch == "»":
                    if depth > 0:
                        depth -= 1
                        fixed.append(ch)
                    else:
                        fixed.append("،")
                else:
                    fixed.append(ch)
            p = "".join(fixed)
            opens, closes = p.count("«"), p.count("»")

        if closes > opens:
            # Convert extra closing » into ، (walk left-to-right; keep balanced pairs)
            depth = 0
            out = []
            for ch in p:
                if ch == "«":
                    depth += 1
                    out.append(ch)
                elif ch == "»":
                    if depth > 0:
                        depth -= 1
                        out.append(ch)
                    else:
                        out.append("،")
                else:
                    out.append(ch)
            p = "".join(out)
        elif opens > closes:
            # Walk right-to-left or close unclosed « before {{FN:n}} / period / end of para
            # If the unclosed « sits right at the start of a paragraph with no matching close,
            # check if it's a quote (has : before or ≥2 words after) -> close before trailing {{FN:}} or period
            diff = opens - closes
            # First remove stray « at very end of paragraph or immediately before punctuation
            p = re.sub(r"«(?=\s*[\.\،\؛\:\!\؟]|$)", "", p)
            opens, closes = p.count("«"), p.count("»")
            diff = opens - closes
            while diff > 0:
                # Find last unclosed «
                depth = 0
                unclosed_idx = -1
                for i, ch in enumerate(p):
                    if ch == "«":
                        if depth == 0:
                            unclosed_idx = i
                        depth += 1
                    elif ch == "»":
                        if depth > 0:
                            depth -= 1
                if unclosed_idx < 0:
                    break
                # Look ahead from unclosed_idx for natural quote end: before `{{FN:` or `[سورة` or `.` or end of para
                tail = p[unclosed_idx + 1:]
                m_end = re.search(r"(?=\{\{FN:\d+\}\}|\s*\[[^\]]+\]|[\.\؛\!\؟](?:\s|$)|$)", tail)
                if m_end and m_end.start() >= 2:
                    ins = unclosed_idx + 1 + m_end.start()
                    # Strip trailing comma right before inserting »
                    left_s = p[:ins].rstrip(" ،")
                    right_s = p[ins:]
                    p = left_s + "»" + right_s
                else:
                    # Drop isolated stray «
                    p = p[:unclosed_idx] + p[unclosed_idx + 1:]
                diff -= 1

        # Final safety guarantee: if somehow still unequal, remove excess unpaired char
        while p.count("«") > p.count("»"):
            idx = p.rfind("«")
            p = p[:idx] + p[idx + 1:]
        while p.count("»") > p.count("«"):
            idx = p.rfind("»")
            p = p[:idx] + "،" + p[idx + 1:]
        return p

    def clean_text(self, text: str, book_key: str, is_footnote: bool = False) -> str:
        """Apply all 5 Round-2 restoration layers to a body or footnote string."""
        if not text or not text.strip():
            return ""

        # Split into paragraphs for body, single block for footnote
        raw_paras = [text] if is_footnote else re.split(r"\n\n+", text)

        # Drop trailing ornamental/chapter-divider plates from end of body
        if not is_footnote:
            while raw_paras and self._is_garbled_ornament_para(raw_paras[-1], is_tail=True):
                self.stats[f"{book_key}_dropped_tail_plate"] += 1
                raw_paras.pop()

        cleaned_paras: list[str] = []
        for idx, para in enumerate(raw_paras):
            p = para.strip()
            if not p:
                continue
            if p == "---":
                cleaned_paras.append(p)
                continue
            if not is_footnote and self._is_garbled_ornament_para(p, is_tail=(idx == len(raw_paras) - 1)):
                self.stats[f"{book_key}_dropped_ornament_para"] += 1
                continue

            # 1. Protect {{FN:n}} tokens, verified Qur'anic verses `﴿...﴾`, and Sano clean English equivalents
            saved_tokens: list[str] = []

            def _save(m: re.Match[str]) -> str:
                saved_tokens.append(m.group(0))
                return f"\uE100{len(saved_tokens)-1}\uE101"

            p = re.sub(r"﴿[^﴾]+﴾(?:\s*\[[^\[\]]+:\s*\d+(?:–\d+)?\])?", _save, p)
            p = re.sub(r"\{\{FN:\d+\}\}", _save, p)
            if book_key == "sano" and not is_footnote:
                p = SANO_EN_RE.sub(_save, p)

            # 2. Remove inline ornamental garbage bursts & parasitic post-FN fragments (`\uE100..\uE101 إ:`)
            p = re.sub(r"(\uE100\d+\uE101)\s*(?:إ\s*:|ل\s*:|زرك\s+إ\s*:)", r"\1", p)
            p = re.sub(r"\s+زرك\s+إ\s*:?", "", p)
            p = re.sub(r"[^\n\.\،\؛]{0,20}(?:ويتزار|سسسس|مببب|سمسس|دبلبيب|ممسس)[^\n\.\،\؛]{0,20}", " ", p)
            p = re.sub(r"(?:^|\s)(?:ثانانا|ثاثانا|ثالثانا|نانانا|قانثانا|نالانا)(?=\s|[\.\،\؛]|$)", "", p)
            p = re.sub(r"(?:^|[\(\.\:\s])(?:ار\s+مسا|رنا\s+سسا|كيزا\s*\d*\s*سسا|زا،?\s*سسا|ا\s+سس[ااً]+|بار\s+يسا|ركعبار،?\s*يسا|ربق\s+لي)[\.\،\؛»\s]*", " ", p)
            # Clean leading `م المطلب` / `# المطلب` even when followed immediately by a protected FN token!
            p = re.sub(r"^(?:[#م]\s+)+(المطلب)(?=\s|\uE100)", r"\1", p)
            p = re.sub(r"\bالمطلب(\uE100\d+\uE101)?\s+لأول\b", r"المطلب الأول\1", p)
            # Fix diacritic-tolerant `بدليلٍ ظي` -> `بدليلٍ ظني`
            p = re.sub(r"\b(بدليل|أو|الشافعي)[\u064B-\u065F]*\s+ظ[\u064B-\u065F]*ي(?=\s|[،؛\.]|$)", r"\1 ظني", p)
            # Fix calligraphic `رحمه الله` misread as `كله` after scholar names (`ابن تيمية كله`, `الشافعي كله`, `أحمد كله`, etc.)
            p = re.sub(
                r"\b(ابن\s+تيمية|ابن\s+قدامة|ابن\s+مفلح|ابن\s+النجار|ابن\s+الحاجب|ابن\s+السبكي|ابن\s+جني|ابن\s+حزم|ابن\s+القيم|"
                r"الشافعي|أحمد|مالك|أبو\s+حنيفة|الجويني|الغزالي|الرازي|الآمدي|القرافي|الطوفي|الشاطبي|المرداوي|الزركشي|"
                r"الباقلاني|الشيرازي|السرخسي|البزدوي|الدبوسي|السبكي|التفتازاني|الإيجي|الجرجاني|الشنقيطي|الإمام|الشيخ|المصنف|المؤلف)"
                r"[\u064B-\u065F]*\s+ك[\u064B-\u065F]*ل[\u064B-\u065F]*ه[\u064B-\u065F]*(?=\s|[،؛\.\:\(]|$)",
                r"\1 رحمه الله",
                p,
            )

            # 3. Balance guillemets BEFORE stripping stray ASCII quotes (`"..."` -> `«...»`)
            p = self._balance_paragraph_guillemets(p)

            # 4. Sano pseudo-bullet `0 ` -> paragraph break `• ` and `+ ` -> `، `
            if book_key == "sano" and not is_footnote:
                p = re.sub(r"(?:^|(?<=[\.\:\؛]))\s*[0٠]\s+(?=[\u0621-\u064A])", "\n\n• ", p)
                p = re.sub(r"(?<=\s)[0٠]\s+(?=[\u0621-\u064A])", "\n\n• ", p)
                p = re.sub(r"\s+\+\s+(?=كمن|مثل|كمثل)", "، ", p)
                p = re.sub(r"\s+\+\s+", "، ", p)

            # 5. Apply curated Round-2 OCR word/phrase fixes
            for pat, repl in ROUND2_FIXES:
                p = pat.sub(repl, p)

            # Fix calligraphic `رحمه الله` misread as `كله` / `فل` after scholar names (runs AFTER الشافعى -> الشافعي!)
            p = re.sub(
                r"\b(ابن\s+تيمية|ابن\s+قدامة|ابن\s+مفلح|ابن\s+النجار|ابن\s+الحاجب|ابن\s+السبكي|ابن\s+جني|ابن\s+حزم|ابن\s+القيم|"
                r"الشافعي|أحمد|مالك|أبو\s+حنيفة|الجويني|الغزالي|الرازي|الآمدي|القرافي|الطوفي|الشاطبي|المرداوي|الزركشي|"
                r"الباقلاني|الشيرازي|السرخسي|البزدوي|الدبوسي|السبكي|التفتازاني|الإيجي|الجرجاني|الشنقيطي|اللامش[يى]|الإمام|الشيخ|المصنف|المؤلف)"
                r"[\u064B-\u065F]*\s+(?:ك[\u064B-\u065F]*ل[\u064B-\u065F]*ه|ف[\u064B-\u065F]*ل)[\u064B-\u065F]*(?=\s|[،؛\.\:\(]|$)",
                r"\1 رحمه الله",
                p,
            )

            # 6. Strip ALL remaining stray ASCII symbols (`* < > + ' " ~ ^ | \ @ $ % & © ® ™`)
            p = re.sub(r"[*<>+'\"~^|\\@$%&`©®™]", "", p)
            # Also strip stray curly Latin quotes (“ ” ‘ ’)
            p = re.sub(r"[“”‘’]", "", p)

            # 7. Strip orphaned leading diacritics BEFORE 0/1 & split-al checks so `1 َلعقلية` becomes `1 لعقلية` -> `العقلية`!
            p = re.sub(r"(?<![\u0621-\u064A\u064B-\u065F])[\u064B-\u065F]+(?=[\u0621-\u064A])", "", p)
            p = re.sub(r"(?<=\s)[\u064B-\u065F]+(?=\s|$)", "", p)

            # 8. Eliminate ALL standalone `0` artifacts (including right before \uE100 FN token!) and stray `1` split-al/bullets
            p = re.sub(r"(?<![0-9/])\b1\s+ل([\u0621-\u064A]{2,})", r"ال\1", p)
            p = re.sub(r"(?:^|(?<=\s))0+(?=\s|\uE100|$)", "", p)
            p = re.sub(r"(?<=\s)1\s+(?=[\u0621-\u064A]{2,})(?!\s*[\-\)])", "", p)
            p = re.sub(r"^1\s+(?=[\u0621-\u064A]{2,})(?!-)", "", p)
            # Rejoin any split-al prefixes exposed by symbol stripping
            p = re.sub(r"(?<!\S)(وا|فا|با|كا|ا)\s+ل([\u0621-\u064A]{2,})", r"\1ل\2", p)
            # Re-clean `م المطلب` in case stripping exposed it
            p = re.sub(r"^(?:[#م]\s+)+(المطلب)(?=\s|\uE100)", r"\1", p)
            p = re.sub(r"\bالمطلب(\uE100\d+\uE101)?\s+لأول\b", r"المطلب الأول\1", p)

            # 9. Collapse 3+ identical repeated Arabic letters (`لللآمدي` -> `للآمدي`, `ججعل` -> `جعل`)
            def _collapse_repeat(m: re.Match[str]) -> str:
                word = m.group(0)
                two = re.sub(r"([\u0621-\u064A])\1{2,}", r"\1\1", word)
                one = re.sub(r"([\u0621-\u064A])\1{2,}", r"\1", word)
                if self.is_valid_word(strip_diac(two)):
                    return two
                return one

            p = re.sub(r"[\u0621-\u064A\u064B-\u065F]*([\u0621-\u064A])\1{2,}[\u0621-\u064A\u064B-\u065F]*", _collapse_repeat, p)

            # 10. Lexicon-guarded word-level restoration (tanween-comma-as-hamza, dropped hamza, safe unique 1-edit OCR fix)
            def _fix_word(m: re.Match[str]) -> str:
                raw_w = m.group(0)
                plain_w = strip_diac(raw_w)
                if len(plain_w) < 3 or self.is_valid_word(plain_w):
                    return raw_w

                # A. Tanween-comma-as-hamza: `شرعاء` -> `شرعاً،`, `وضعاء` -> `وضعاً،`, `قبحاء` -> `قبحاً،`
                if plain_w.endswith("اء") and len(plain_w) >= 4:
                    stem = plain_w[:-2]
                    if self.is_in_enc(stem) or self.is_in_enc(stem + "ا"):
                        self.stats[f"{book_key}_hamza_comma_fixed"] += 1
                        return stem + "اً،"

                # B. Trailing comma misread as `ء` on non-alef word (`العدوء` -> `العدو،`)
                if plain_w.endswith("ء") and not plain_w.endswith("اء") and len(plain_w) >= 4:
                    stem = plain_w[:-1]
                    if self.is_valid_word(stem):
                        self.stats[f"{book_key}_hamza_comma_fixed"] += 1
                        return stem + "،"

                # C. Safe unique-match OCR confusion-pair fix (also catches dropped final hamza `الأسما`->`الأسماء`)
                fixed = self._find_unique_ocr_fix(plain_w)
                if fixed:
                    self.auto_fixes[f"{plain_w} -> {fixed}"] += 1
                    self.stats[f"{book_key}_lexicon_ocr_fixed"] += 1
                    return fixed

                return raw_w

            p = AR_TOKEN_RE.sub(_fix_word, p)

            # 11. Re-balance guillemets FIRST so any converted `»` -> `،` gets normalized in step 12!
            p = self._balance_paragraph_guillemets(p)

            # 12. Eliminate ALL conflicting punctuation combinations cleanly (loop 3x for chains like `،؛.`)!
            def _norm_punct(s: str) -> str:
                for _ in range(3):
                    s = re.sub(r"؛\s*؟\s*:?", "؟", s)
                    s = re.sub(r"؟\s*:", "؟", s)
                    s = re.sub(r"!؟|؟!", "؟", s)
                    s = re.sub(r"،\s*؛", "،", s)
                    s = re.sub(r"؛\s*،", "؛", s)
                    s = re.sub(r"،\s*\.", ".", s)
                    s = re.sub(r"\.\s*،", ".", s)
                    s = re.sub(r"؛\s*\.", ".", s)
                    s = re.sub(r"\.\s*؛", ".", s)
                    s = re.sub(r",\s*\.", ".", s)
                    s = re.sub(r":\s*،", ":", s)
                    s = re.sub(r"،\s*:", ":", s)
                    s = re.sub(r";\s*\.|\.\s*;", ".", s)
                    s = re.sub(r":{2,}", ":", s)
                    s = re.sub(r"؛{2,}", "؛", s)
                    s = re.sub(r"،{2,}", "،", s)
                    s = re.sub(r"؟{2,}", "؟", s)
                    s = re.sub(r"!{2,}", "!", s)
                s = re.sub(r"\s+([،؛\.\:\!\؟])", r"\1", s)
                s = re.sub(r"\(\s*\)", "", s)
                s = re.sub(r"[ \t]{2,}", " ", s).strip()
                return s

            p = _norm_punct(p)

            # 13. Restore protected {{FN:n}} and Sano English tokens
            for i, tok in enumerate(saved_tokens):
                p = p.replace(f"\uE100{i}\uE101", tok)

            p = re.sub(r"\s+\{\{FN:(\d+)\}\}", r"{{FN:\1}}", p)
            # Clean punctuation collisions both adjacent to AND across {{FN:n}} tokens
            p = re.sub(r"([،؛:])(\{\{FN:\d+\}\})\s*\.", r".\2", p)
            p = re.sub(r"(\.)(\{\{FN:\d+\}\})\s*[،؛]", r".\2", p)
            p = re.sub(r"([،؛:])(\{\{FN:\d+\}\})\s*[،؛:]", r"\1\2", p)
            p = _norm_punct(p)

            # Post-clean drop check in case symbol stripping revealed a pure ornamental divider line!
            if not is_footnote and (not p or self._is_garbled_ornament_para(p, is_tail=(idx == len(raw_paras) - 1))):
                self.stats[f"{book_key}_dropped_ornament_para"] += 1
                continue

            # Split any newly introduced Sano bullet paragraphs cleanly
            if "\n\n" in p and not is_footnote:
                for sub in p.split("\n\n"):
                    sub = _norm_punct(self._balance_paragraph_guillemets(sub.strip()))
                    if sub:
                        cleaned_paras.append(sub)
            elif p:
                cleaned_paras.append(p)

        return "\n\n".join(cleaned_paras).strip() if not is_footnote else " ".join(cleaned_paras).strip()
