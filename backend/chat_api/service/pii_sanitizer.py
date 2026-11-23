import re
from urllib.parse import urlparse


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IRAN_PHONE_RE = re.compile(r"(?:\+?98|0098|0)?9\d{2}[\s\-]?\d{3}[\s\-]?\d{4}\b")
LANDLINE_RE = re.compile(r"\b0\d{2,3}[\s\-]?\d{7,8}\b")
NATIONAL_ID_RE = re.compile(r"(?:کد\s*ملی|شماره\s*ملی|national\s*id)\s*[:：]?\s*\d{10}", re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Generic non-searchable phrases or city-only inputs
NON_SEARCHABLE_EXACT = {
    "find me a job",
    "find a job",
    "job",
    "jobs",
    "work",
    "help",
    "hello",
    "hi",
    "سلام",
    "کار",
    "شغل",
    "کار میخوام",
    "کار می‌خوام",
    "شغل میخوام",
    "شغل می‌خوام",
    "برام کار پیدا کن",
    "برای من کار پیدا کن",
    "یه کار پیدا کن",
    "دنبال کارم",
    "دنبال کار هستم",
    "دنبال شغل هستم",
    "کاریابی",
}

IRAN_CITIES_ONLY = {
    "تهران", "مشهد", "اصفهان", "شیراز", "تبریز", "کرج", "قم", "اهواز",
    "کرمانشاه", "ارومیه", "رشت", "زاهدان", "همدان", "کرمان", "یزد", "اردبیل",
    "بندرعباس", "اراک", "اسلامشهر", "زنجان", "سنندج", "قزوین", "خرم‌آباد",
    "گرگان", "ساری", "بجنورد", "بوشهر", "بیرجند", "ایلام", "سمنان", "کیش",
    "tehran", "mashhad", "isfahan", "shiraz", "tabriz", "karaj", "qom",
    "ahvaz", "rasht", "yazd", "kerman", "kish", "remote", "دورکاری", "حضوری",
}

PLACEHOLDER_TEXTS = {
    "paste your resume or tell us what kind of job you're looking for.",
    "find job opportunities using this resume.",
    "find suitable job opportunities using this resume.",
    "start a mock interview for this position.",
    "رزومه خود را وارد کنید یا بگویید به دنبال چه شغلی هستید.",
    "با استفاده از این رزومه فرصت‌های شغلی مناسب را پیدا کن.",
    "مصاحبه آزمایشی برای این موقعیت شغلی را شروع کن.",
}


def sanitize_contact_pii(text: str) -> str:
    """Remove contact PII (phones, emails, national IDs) before LLM/embedding calls."""
    if not text:
        return ""
    cleaned = EMAIL_RE.sub("[email-redacted]", text)
    cleaned = IRAN_PHONE_RE.sub("[phone-redacted]", cleaned)
    cleaned = LANDLINE_RE.sub("[phone-redacted]", cleaned)
    cleaned = NATIONAL_ID_RE.sub("[id-redacted]", cleaned)
    return cleaned.strip()


def is_placeholder_text(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", (text or "").strip()).lower()
    return normalized in PLACEHOLDER_TEXTS


def is_link_only_text(text: str) -> bool:
    """Return True if text consists solely of URLs / whitespace / punctuation."""
    raw = (text or "").strip()
    if not raw:
        return True
    without_urls = URL_RE.sub("", raw)
    # Remove punctuation and whitespace
    remaining = re.sub(r"[\s\W_]+", "", without_urls, flags=re.UNICODE)
    return len(remaining) < 6


def is_valid_search_input(text: str) -> bool:
    """
    Validate that free-text search input (when no saved/pasted resume is given)
    contains at least one searchable target role, skill, or experience signal.
    Rejects empty, placeholder, generic 'find me a job', city-only, or link-only text.
    """
    raw = (text or "").strip()
    if not raw or is_placeholder_text(raw):
        return False
    if is_link_only_text(raw):
        return False

    normalized = re.sub(r"[.!؟?،,؛;:\-\(\)\[\]\"'«»]+", " ", raw).strip()
    normalized = re.sub(r"\s+", " ", normalized).lower()

    if len(normalized) < 3:
        return False
    if normalized in NON_SEARCHABLE_EXACT:
        return False
    if normalized in IRAN_CITIES_ONLY:
        return False

    # Reject "کار در تهران" / "شغل در شیراز" / "job in tehran" (generic + city only)
    tokens = [t for t in normalized.split(" ") if t]
    filler = {
        "در", "توی", "تو", "شهر", "استان", "کار", "شغل", "برام", "برای", "من",
        "پیدا", "کن", "میخوام", "می‌خوام", "دنبال", "هستم", "یه", "یک", "فقط",
        "ترجیحا", "ترجیحاً", "in", "at", "for", "a", "an", "the", "job", "jobs",
        "find", "me", "looking", "want", "please", "preferably",
    }
    meaningful = [t for t in tokens if t not in filler and t not in IRAN_CITIES_ONLY]
    if not meaningful:
        return False

    return True


def is_usable_resume_text(text: str) -> bool:
    raw = (text or "").strip()
    if not raw or len(raw) < 15:
        return False
    if is_placeholder_text(raw) or is_link_only_text(raw):
        return False
    return True


def normalize_url_display(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return raw
    return raw
