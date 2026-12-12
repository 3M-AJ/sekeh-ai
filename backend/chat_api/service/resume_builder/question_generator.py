"""Question generation, priority sorting, and non-repeating question selection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json
import re
from typing import Any, Callable

from .prompts import build_question_polish_prompt


class QuestionPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class GeneratedQuestion:
    text: str
    priority: QuestionPriority
    source_deficiency: str
    question_code: str | None = None


_CODE_QUESTIONS: dict[str, str] = {
    "personal_info.name": "لطفاً نام و نام خانوادگی کامل خود را بنویسید.",
    "personal_info.location": "شهر یا محل سکونت شما کجاست؟",
    "personal_info.contact": "لطفاً یک راه ارتباطی مانند ایمیل یا شماره تماس خود را وارد کنید.",
    "personal_info.links": "اگر لینک LinkedIn، GitHub یا وب‌سایت شخصی دارید، لطفاً ارسال کنید.",
    "personal_info.summary": "در یک یا دو جمله، هدف شغلی یا خلاصه‌ای از تخصص خود را بیان کنید.",
    "personal_info.additional": "آیا زبان خارجی، گواهی‌نامه تخصصی یا علاقه‌مندی حرفه‌ای دارید که در رزومه ثبت شود؟",
    "education.degrees": "آخرین مدرک تحصیلی، رشته و نام دانشگاه یا مؤسسه آموزشی خود را بفرمایید.",
    "education.courses": "چه دروس کلیدی یا دوره‌های آموزشی مرتبطی گذرانده‌اید؟",
    "education.academic_projects": "آیا پروژه دانشگاهی مهم یا دستاورد آموزشی خاصی داشته‌اید؟",
    "work_experience.experiences": "لطفاً نام شرکت و عنوان شغلی خود در سوابق کاری (یا کارآموزی) را مشخص کنید.",
    "work_experience.duration": "مدت زمان همکاری یا بازه تاریخ شروع و پایان سوابق کاری شما چقدر بوده است؟",
    "work_experience.responsibilities": "مهم‌ترین وظایف و مسئولیت‌های شما در این موقعیت شغلی چه بوده است؟",
    "work_experience.achievements": "چه دستاورد کلیدی یا نتیجه قابل اندازه‌گیری در سوابق کاری خود داشته‌اید؟",
    "projects.projects": "اگر پروژه شاخص یا نمونه‌کاری انجام داده‌اید، عنوان و توضیح کوتاهی از آن بنویسید.",
    "projects.details": "در پروژه‌های خود چه نقشی داشتید و از چه فناوری‌ها یا ابزارهایی استفاده کردید؟",
    "projects.outcomes": "نتیجه نهایی پروژه‌ها چه بود؟ اگر لینک GitHub یا دمو دارید نیز بنویسید.",
    "projects.other_projects": "آیا پروژه شخصی یا متن‌باز دیگری دارید که بخواهید اضافه کنید؟",
    "interactive_skills.technical": "مهم‌ترین مهارت‌های فنی و تخصصی شما چیست؟",
    "interactive_skills.levels": "سطح تسلط خود در مهارت‌های ذکرشده (مثلاً مقدماتی، متوسط یا پیشرفته) را مشخص کنید.",
    "interactive_skills.tools": "با چه ابزارها، نرم‌افزارها یا پلتفرم‌هایی در کار خود استفاده می‌کنید؟",
    "interactive_skills.languages": "چه زبان‌های برنامه‌نویسی، فریم‌ورک‌ها یا مهارت‌های تکمیلی دیگری دارید؟",
}


class QuestionGenerator:
    """Generate prioritized Persian follow-up questions from gap deficiencies."""

    def __init__(self, llm_fn: Callable[..., str] | None = None) -> None:
        self.llm_fn = llm_fn

    def generate(
        self,
        deficiencies: list[str],
        *,
        deficiency_codes: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        questions: list[GeneratedQuestion] = []
        codes = deficiency_codes or []

        for idx, deficiency in enumerate(deficiencies):
            code = codes[idx] if idx < len(codes) else None
            priority = self.classify_priority(deficiency, code=code)
            raw_question = self.build_rule_based_question(deficiency, code=code)

            if self.llm_fn is not None:
                polished = self._polish_question_with_llm(raw_question, deficiency)
            else:
                polished = raw_question

            questions.append(
                GeneratedQuestion(
                    text=polished,
                    priority=priority,
                    source_deficiency=deficiency,
                    question_code=code,
                )
            )

        questions = self._sort_questions(questions)
        return [
            {
                "text": q.text,
                "priority": q.priority.value,
                "source_deficiency": q.source_deficiency,
                "question_code": q.question_code,
            }
            for q in questions
        ]

    @staticmethod
    def classify_priority(deficiency: str, code: str | None = None) -> QuestionPriority:
        if code and code.startswith("provenance."):
            return QuestionPriority.HIGH
        d = deficiency.casefold()

        high_keywords = [
            "نام و نام خانوادگی",
            "نام و نام‌خانوادگی",
            "نام شرکت",
            "عنوان شغلی",
            "سابقه کاری با نام شرکت",
            "مدرک تحصیلی",
            "دانشگاه",
            "ایمیل یا شماره تلفن",
            "تاریخ",
            "مدت",
            "تأیید شود",
        ]
        medium_keywords = [
            "مهارت",
            "سطح تسلط",
            "مسئولیت",
            "وظایف",
            "دستاورد",
            "توضیحات",
            "پروژه",
            "ابزار",
            "خلاصه حرفه‌ای",
            "محل سکونت",
        ]

        if any(k.casefold() in d for k in high_keywords):
            return QuestionPriority.HIGH
        if any(k.casefold() in d for k in medium_keywords):
            return QuestionPriority.MEDIUM
        return QuestionPriority.LOW

    @staticmethod
    def build_rule_based_question(deficiency: str, code: str | None = None) -> str:
        if code and code in _CODE_QUESTIONS:
            return _CODE_QUESTIONS[code]

        d = deficiency.strip()
        if "تأیید شود" in d or "یافت نشد" in d:
            return f"{d} لطفاً صحت این مورد را تأیید یا اصلاح بفرمایید."
        if "شرکت" in d:
            return "لطفاً نام شرکت و عنوان شغلی مرتبط با سابقه کاری خود را بفرمایید."
        if "دانشگاه" in d or "مدرک تحصیلی" in d:
            return "لطفاً مقطع تحصیلی، رشته و نام دانشگاه یا مؤسسه آموزشی خود را بگویید."
        if "تاریخ شروع" in d or "start_date" in d or "مدت" in d:
            return "لطفاً تاریخ شروع و پایان یا مدت زمان این سابقه را مشخص کنید."
        if "تاریخ پایان" in d or "end_date" in d:
            return "لطفاً تاریخ پایان این سابقه (یا اشتغال فعلی) را اعلام کنید."
        if "مسئولیت" in d or "وظایف" in d:
            return "مهم‌ترین وظایف و مسئولیت‌های شما در این شغل چه بوده است؟"
        if "دستاورد" in d:
            return "چه دستاوردهای مهم یا قابل اندازه‌گیری در این موقعیت شغلی داشته‌اید؟"
        if "سطح تسلط" in d:
            return "لطفاً سطح تسلط خود را برای مهارت‌های ذکرشده بیان کنید."
        if "مهارت" in d:
            return "لطفاً مهم‌ترین مهارت‌های فنی و تخصصی خود را بنویسید."
        if "نام و نام" in d:
            return "لطفاً نام و نام خانوادگی کامل خود را وارد کنید."
        if "ایمیل" in d or "تلفن" in d or "تماس" in d:
            return "لطفاً ایمیل یا شماره تماس خود را برای درج در رزومه بنویسید."
        if "محل سکونت" in d:
            return "در کدام شهر سکونت دارید؟"
        if "پروژه" in d:
            return "لطفاً درباره یکی از پروژه‌ها یا نمونه‌کارهای خود توضیح کوتاه بدهید."
        return f"لطفاً این مورد را تکمیل کنید: {d}"

    def _polish_question_with_llm(self, question: str, deficiency: str) -> str:
        if self.llm_fn is None:
            return question
        prompt = build_question_polish_prompt(question, deficiency)
        try:
            raw = self.llm_fn([{"role": "user", "content": prompt}], temperature=0.1, max_tokens=150)
            cleaned = self.clean_question_text(raw)
            return cleaned or question
        except Exception:
            return question

    @classmethod
    def clean_question_text(cls, value: Any) -> str:
        if isinstance(value, dict):
            value = value.get("question", value.get("text", ""))
        elif isinstance(value, list):
            value = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in value
            )
        text = str(value or "").strip()
        text = re.sub(r"^```(?:json|text)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
        if not text:
            return ""

        try:
            parsed = json.loads(text)
        except (TypeError, json.JSONDecodeError):
            parsed = None
        if isinstance(parsed, (dict, list)):
            cleaned = cls.clean_question_text(parsed)
            if cleaned:
                return cleaned
        if isinstance(parsed, str):
            text = parsed.strip()

        match = re.search(r'"question"\s*:\s*("(?:\\.|[^"\\])*")', text, flags=re.DOTALL)
        if match:
            try:
                return str(json.loads(match.group(1))).strip()
            except json.JSONDecodeError:
                pass
        return text.strip().strip('"').strip("'").strip()

    @staticmethod
    def _sort_questions(questions: list[GeneratedQuestion]) -> list[GeneratedQuestion]:
        order = {
            QuestionPriority.HIGH: 0,
            QuestionPriority.MEDIUM: 1,
            QuestionPriority.LOW: 2,
        }
        return sorted(questions, key=lambda q: order[q.priority])


def normalize_question_key(text: str) -> str:
    return " ".join((text or "").casefold().split())


def update_question_history_on_answer(
    qa_history: list[dict[str, Any]],
    current_question: dict[str, Any] | None,
    current_deficiency_codes: list[str],
    answer_text: str,
) -> list[dict[str, Any]]:
    """Mark previously asked questions as answered and record the user's answer."""
    updated = [dict(item) for item in (qa_history or []) if isinstance(item, dict)]
    active_codes = set(current_deficiency_codes or [])
    prev_q_text = (current_question or {}).get("text")

    matched_current = False
    for item in updated:
        code = item.get("question_code")
        q_text = item.get("question_text") or item.get("text")
        if prev_q_text and q_text == prev_q_text and not item.get("answer"):
            item["answered"] = True
            item["answer"] = answer_text
            matched_current = True
        elif code and code not in active_codes:
            item["answered"] = True

    if prev_q_text and not matched_current:
        updated.append(
            {
                "text": prev_q_text,
                "question_text": prev_q_text,
                "question_code": (current_question or {}).get("question_code"),
                "priority": (current_question or {}).get("priority", "medium"),
                "source_deficiency": (current_question or {}).get("source_deficiency"),
                "answered": True,
                "answer": answer_text,
            }
        )
    return updated


def select_next_question(
    deficiencies: list[str],
    deficiency_codes: list[str],
    *,
    qa_history: list[dict[str, Any]],
    asked_deficiency_codes: list[str],
    asked_deficiencies: list[str],
    max_questions: int,
    llm_fn: Callable[..., str] | None = None,
) -> dict[str, Any] | None:
    """Select the highest-priority non-duplicate question if under max_questions."""
    if not deficiencies or len(qa_history) >= max_questions:
        return None

    blocked_codes = set(asked_deficiency_codes or [])
    blocked_deficiencies = set(asked_deficiencies or [])
    seen_texts = {
        normalize_question_key(str(item.get("question_text") or item.get("text") or ""))
        for item in (qa_history or [])
        if item.get("question_text") or item.get("text")
    }

    generator = QuestionGenerator(llm_fn=llm_fn)
    candidates = generator.generate(deficiencies, deficiency_codes=deficiency_codes)

    for candidate in candidates:
        code = candidate.get("question_code")
        src = candidate.get("source_deficiency")
        norm_text = normalize_question_key(candidate["text"])

        if code and code in blocked_codes:
            continue
        if src and src in blocked_deficiencies:
            continue
        if norm_text in seen_texts:
            continue
        return candidate

    return None
