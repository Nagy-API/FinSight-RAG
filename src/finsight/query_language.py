"""Turn Arabic questions into English search queries for the English filings.

The filings, the BM25 index, and the default embedding model are all English, so an
Arabic question cannot match them directly. A glossary keeps this step local, free, and
predictable; the LLM still receives the original question and answers in its language.
"""

from __future__ import annotations

import re
import unicodedata

# Terms are written without the definite article "ال" or attached prefixes.
ARABIC_GLOSSARY = {
    # Companies and segments
    "أبل": "Apple",
    "ألفابت": "Alphabet",
    "جوجل": "Google",
    "غوغل": "Google",
    "قوقل": "Google",
    "أمازون": "Amazon",
    "أمازون ويب": "AWS",
    "خدمات أمازون ويب": "AWS",
    "ميتا": "Meta",
    "فيسبوك": "Facebook",
    "فيس بوك": "Facebook",
    "مايكروسوفت": "Microsoft",
    "كلاود": "Cloud",
    "سحابة": "Cloud",
    "سحابية": "Cloud",
    "حوسبة سحابية": "Cloud",
    "يوتيوب": "YouTube",
    "واتساب": "WhatsApp",
    "إنستجرام": "Instagram",
    "آيفون": "iPhone",
    "آيباد": "iPad",
    "ماك": "Mac",
    # Income statement
    "مبيعات": "net sales",
    "صافي مبيعات": "net sales",
    "إيراد": "revenue",
    "إيرادات": "revenue",
    "عائدات": "revenue",
    "دخل": "income",
    "ربح": "net income",
    "أرباح": "net income",
    "مكسب": "net income",
    "مكاسب": "net income",
    "خسارة": "net loss",
    "خسائر": "net loss",
    "صافي دخل": "net income",
    "صافي ربح": "net income",
    "صافي أرباح": "net income",
    "دخل تشغيلي": "operating income",
    "دخل تشغيل": "operating income",
    "ربح تشغيلي": "operating income",
    "أرباح تشغيلية": "operating income",
    "مجمل ربح": "gross margin",
    "إجمالي ربح": "gross margin",
    "هامش": "margin",
    "هامش ربح": "margin",
    "هامش إجمالي": "gross margin",
    "هامش ربح إجمالي": "gross margin",
    "هامش تشغيل": "operating margin",
    "هامش تشغيلي": "operating margin",
    "هامش ربح تشغيلي": "operating margin",
    "ربحية سهم": "earnings per share",
    "ربح سهم": "earnings per share",
    "أرباح سهم": "earnings per share",
    "عائد سهم": "earnings per share",
    "تكلفة": "cost",
    "تكاليف": "costs",
    "مصروفات": "expenses",
    "مصاريف": "expenses",
    "نفقات": "expenses",
    "مصروفات تشغيلية": "operating expenses",
    "مصروفات تشغيل": "operating expenses",
    "مصاريف تشغيلية": "operating expenses",
    "نفقات تشغيلية": "operating expenses",
    "بحث تطوير": "research and development",
    "بحث": "search",
    "تسويق": "marketing",
    "ضريبة": "income taxes",
    "ضرائب": "income taxes",
    "إعلان": "advertising",
    "إعلانات": "advertising",
    "اشتراكات": "subscriptions",
    "خدمات": "services",
    "منتجات": "products",
    # Balance sheet
    "أصول": "assets",
    "موجودات": "assets",
    "أصول متداولة": "current assets",
    "التزامات": "liabilities",
    "خصوم": "liabilities",
    "مطلوبات": "liabilities",
    "دين": "debt",
    "ديون": "debt",
    "قروض": "debt",
    "مخزون": "inventories",
    "حقوق مساهمين": "shareholders' equity",
    "حقوق ملكية": "shareholders' equity",
    # Cash flow
    "نقد": "cash",
    "نقدية": "cash",
    "كاش": "cash",
    "سيولة": "cash liquidity",
    "ما يعادل نقد": "cash equivalents",
    "نقد ما يعادله": "cash and cash equivalents",
    "تدفق نقدي": "cash flow",
    "تدفقات نقدية": "cash flow",
    "تدفق نقدي حر": "free cash flow",
    "تدفقات نقدية حرة": "free cash flow",
    "تدفق نقدي تشغيلي": "operating cash flow",
    "تدفقات نقدية تشغيلية": "operating cash flow",
    "أنشطة تشغيلية": "operating activities",
    "أنشطة تشغيل": "operating activities",
    "أنشطة استثمارية": "investing activities",
    "أنشطة استثمار": "investing activities",
    "أنشطة تمويلية": "financing activities",
    "أنشطة تمويل": "financing activities",
    "نفقات رأسمالية": "capital expenditures",
    "مصروفات رأسمالية": "capital expenditures",
    "مصاريف رأسمالية": "capital expenditures",
    "إنفاق رأسمالي": "capital expenditures",
    "سهم": "share",
    "أسهم": "shares",
    "إعادة شراء": "repurchases",
    "إعادة شراء أسهم": "repurchases of common stock",
    "توزيعات": "dividends",
    "توزيعات أرباح": "dividends",
    # People and usage
    "موظف": "headcount employees",
    "موظفين": "headcount employees",
    "مستخدمين": "people",
    "مستخدمين نشطين": "active people",
    "مستخدمين نشطين يوميا": "daily active people",
    "عائلة": "family",
    "عائلة تطبيقات": "family of apps",
    "تطبيقات": "apps",
    # Comparisons and outlook
    "إجمالي": "total",
    "مجموع": "total",
    "نمو": "growth",
    "نمو سنوي": "year-over-year growth",
    "زيادة": "increase",
    "ارتفاع": "increase",
    "زاد": "increase",
    "انخفاض": "decrease",
    "تراجع": "decrease",
    "تغير": "change",
    "نسبة": "percentage",
    "معدل": "rate",
    "نطاق": "range",
    "أساس سنوي": "year over year",
    "عام سابق": "prior year",
    "عام ماضي": "prior year",
    "سنة سابقة": "prior year",
    "سنة ماضية": "prior year",
    "توقعات": "outlook expect",
    "توقع": "expect",
    "تتوقع": "expect",
    "تتوقعها": "expect",
    "متوقع": "expected",
    "متوقعة": "expected",
    # Periods
    "ربع أول": "Q1",
    "ربع ثاني": "Q2",
    "ربع ثالث": "Q3",
    "ربع رابع": "Q4",
    "ربع": "quarter",
    "سنة": "year",
    "عام": "year",
    "سنة مالية": "fiscal year",
    "عام مالي": "fiscal year",
    "شهر": "months",
    "أشهر": "months",
    "شهور": "months",
    "آخر اثني عشر شهرا": "trailing twelve months",
    "آخر 12 شهرا": "trailing twelve months",
    "آخر 12 شهر": "trailing twelve months",
    "يناير": "January",
    "فبراير": "February",
    "مارس": "March",
    "أبريل": "April",
    "مايو": "May",
    "يونيو": "June",
    "يوليو": "July",
    "أغسطس": "August",
    "سبتمبر": "September",
    "أكتوبر": "October",
    "نوفمبر": "November",
    "ديسمبر": "December",
}

_LETTER_VARIANTS = str.maketrans("أإآٱىةؤئ", "اااايهوي", "ـ")
_ARABIC_WORD = re.compile(r"[\u0621-\u064a]+")
_TOKEN = re.compile(r"[\u0621-\u064a]+|[A-Za-z0-9]+(?:[.,&'’-][A-Za-z0-9]+)*")
_PREFIX = re.compile(r"[وف]?(?:لل|[بكل]?ال|[بكل])?")
_SUFFIX = re.compile(r"(?:ها|هم|ه)$")
_MIN_STEM = 2


def _normalize(text: str) -> str:
    """Unify digits and spelling variants, and drop diacritics."""
    decomposed = unicodedata.normalize("NFKC", text).translate(_LETTER_VARIANTS)
    return "".join(
        str(unicodedata.digit(char)) if char.isdigit() else char
        for char in decomposed
        if not unicodedata.combining(char)
    )


def _word_forms(word: str) -> set[str]:
    """Return a word with and without its attached prefixes and pronoun suffixes."""
    if not _ARABIC_WORD.fullmatch(word):
        return {word}
    prefix = _PREFIX.match(word).group()
    starts = {0, len(prefix)} | ({1} if word[0] in "وف" else set())
    stems = {word[start:] for start in starts}
    stems |= {_SUFFIX.sub("", stem) for stem in stems}
    return {stem for stem in stems if len(stem) >= _MIN_STEM}


_PHRASES = sorted(
    ((tuple(_normalize(term).split()), english) for term, english in ARABIC_GLOSSARY.items()),
    key=lambda item: len(item[0]),
    reverse=True,
)


def to_search_query(question: str) -> str:
    """Translate the known terms of an Arabic question; return other questions unchanged."""
    normalized = _normalize(question)
    if not _ARABIC_WORD.search(normalized):
        return question

    tokens = _TOKEN.findall(normalized)
    forms = [_word_forms(token) for token in tokens]
    output: list[str] = []
    translated = False
    index = 0
    while index < len(tokens):
        for words, english in _PHRASES:
            candidates = forms[index : index + len(words)]
            if len(candidates) == len(words) and all(map(set.__contains__, candidates, words)):
                output.append(english)
                translated = True
                index += len(words)
                break
        else:
            if not _ARABIC_WORD.fullmatch(tokens[index]):
                output.append(tokens[index])
            index += 1
    return " ".join(output) if translated else question
