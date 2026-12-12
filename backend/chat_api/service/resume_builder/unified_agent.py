"""Unified single-turn conversational resume builder agent (ported from intelligent-resume-builder)."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Callable

from config import Config
from ..qom_llm import qom_chat
from .extractor import (
    LLMExtractionError,
    LLMInvalidJSONError,
    LLMServiceError,
    LLMTimeoutError,
    ResumeLLMExtractor,
    _is_timeout_exception,
)


@dataclass
class UnifiedAgentResult:
    extracted_resume: dict[str, Any] = field(default_factory=dict)
    operations: list[dict[str, Any]] = field(default_factory=list)
    analysis: dict[str, Any] = field(default_factory=dict)
    next_question: str | None = None
    memory_summary: str = ""
    intent: str = "answer"


class UnifiedResumeAgent:
    """One structured LLM request for extraction, JSON-pointer edits, memory summary, and questioning."""

    def __init__(
        self,
        llm_fn: Callable[..., str] | None = None,
        max_retries: int | None = None,
        timeout: int | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.llm_fn = llm_fn
        self.max_retries = max(
            0,
            Config.RESUME_BUILDER_LLM_MAX_RETRIES if max_retries is None else max_retries,
        )
        self.timeout = (
            Config.RESUME_BUILDER_LLM_TIMEOUT if timeout is None else timeout
        )
        self.max_tokens = (
            Config.RESUME_BUILDER_LLM_MAX_TOKENS if max_tokens is None else max_tokens
        )

    def _call_llm(self, prompt: str) -> str:
        messages = [
            {
                "role": "system",
                "content": (
                    "تو دستیار هوشمند رزومه‌سازی فارسی هستی. "
                    "فقط یک شیء JSON معتبر مطابق قرارداد خواسته‌شده برگردان و هیچ متن اضافه‌ای خارج از JSON ننویس."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        try:
            if self.llm_fn is not None:
                raw = self.llm_fn(
                    messages,
                    temperature=0.1,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout,
                )
            else:
                raw = qom_chat(
                    messages,
                    temperature=0.1,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout,
                )
        except LLMExtractionError:
            raise
        except Exception as exc:
            if _is_timeout_exception(exc):
                raise LLMTimeoutError(f"Unified resume agent timed out: {exc}") from exc
            raise LLMServiceError(f"Unified resume agent LLM call failed: {exc}") from exc

        if not isinstance(raw, str) or not raw.strip():
            raise LLMServiceError("LLM returned an empty response for unified resume agent.")
        return raw

    def invoke(
        self,
        *,
        user_message: str,
        current_resume: dict[str, Any],
        conversation_summary: str = "",
        recent_messages: list[dict[str, Any]] | None = None,
        previous_questions: list[dict[str, Any]] | None = None,
        deficiencies: list[str] | None = None,
        suppressed_facts: list[str] | None = None,
    ) -> UnifiedAgentResult:
        prompt = self.build_prompt(
            user_message=user_message,
            current_resume=current_resume,
            conversation_summary=conversation_summary,
            recent_messages=recent_messages or [],
            previous_questions=previous_questions or [],
            deficiencies=deficiencies or [],
            suppressed_facts=suppressed_facts or [],
        )
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw = self._call_llm(prompt)
                parsed = self._parse_json(raw)
                return self._parse_result(parsed)
            except (LLMTimeoutError, LLMServiceError):
                raise
            except (ValueError, TypeError, json.JSONDecodeError, LLMInvalidJSONError) as error:
                last_error = error
                if attempt < self.max_retries:
                    prompt += "\nپاسخ قبلی معتبر نبود. فقط JSON مطابق قرارداد خروجی بده."
        raise LLMExtractionError(f"Unified LLM response was invalid: {last_error}") from last_error

    @classmethod
    def build_prompt(
        cls,
        *,
        user_message: str,
        current_resume: dict[str, Any],
        conversation_summary: str,
        recent_messages: list[dict[str, Any]],
        previous_questions: list[dict[str, Any]],
        deficiencies: list[str],
        suppressed_facts: list[str],
    ) -> str:
        contract = {
            "intent": "answer|add|edit|remove|clarify",
            "extracted_resume": {
                "personal_info": {
                    "first_name": None,
                    "last_name": None,
                    "full_name": None,
                    "birth_date": None,
                    "birth_date_raw": None,
                    "gender": None,
                },
                "contact_info": {
                    "email": None,
                    "phone": None,
                    "city": None,
                    "country": None,
                    "linkedin": None,
                    "github": None,
                    "website": None,
                },
                "professional_summary": None,
                "key_strengths": [],
                "career_objective": None,
                "work_experiences": [],
                "internships": [],
                "educations": [],
                "skills": [],
                "tools_platforms": [],
                "languages": [],
                "projects": [],
                "other_projects": [],
                "certificates": [],
                "interests": [],
            },
            "operations": [
                {"op": "add|replace|remove|merge", "path": "/json/pointer", "value": None}
            ],
            "analysis": {"deficiencies": [], "deficiency_codes": [], "coverage_score": 0},
            "next_question": None,
            "memory_summary": "",
        }
        sections = [
            "تو دستیار ساخت رزومه حرفه‌ای فارسی هستی. فقط یک JSON معتبر مطابق قرارداد زیر برگردان.",
            "",
            "قواعد قطعی:",
            "1. فقط بر اساس فکت‌هایی که کاربر صریحاً گفته عمل کن؛ هیچ نام، مهارت، سابقه، عدد یا دستاوردی را حدس نزن.",
            "2. از فکت‌های فعلی و جدید برای نوشتن professional_summary استفاده کن. خلاصه باید حرفه‌ای و معرفی‌کننده باشد، اما کاملاً وفادار به فکت‌ها بماند. اگر کاربر گفت مهندسی کامپیوتر خوانده‌ام، می‌توانی او را مهندس کامپیوتر معرفی کنی؛ سابقه یا مهارتی که گفته نشده اضافه نکن.",
            "3. برای اطلاعات جدید extracted_resume را به‌صورت داده‌های استخراج‌شده برگردان و اطلاعات قبلی را بدون دلیل حذف نکن.",
            "4. برای ویرایش یا حذف اطلاعات موجود از operations استفاده کن. حذف مبهم ممنوع است؛ در ابهام intent را clarify کن.",
            "5. اگر سؤال بعدی لازم است، فقط یک سؤال کوتاه فارسی در next_question بنویس و سؤال تکراری تولید نکن.",
            "6. خلاصه مکالمه را کوتاه و factual در memory_summary به‌روزرسانی کن.",
            "7. در work_experiences از کلیدهای company_name، job_title، duration، description، key_responsibilities، achievements استفاده کن. در educations از institution_name، degree، field_of_study، relevant_courses، academic_projects، achievements. در skills و languages هر آیتم آبجکت {\"name\": \"...\", \"level\": \"...\"} است.",
            "",
            "قرارداد JSON:",
            json.dumps(contract, ensure_ascii=False),
            "رزومه فعلی:",
            json.dumps(current_resume, ensure_ascii=False),
            "خلاصه مکالمه:",
            conversation_summary,
            "پیام‌های اخیر:",
            json.dumps(recent_messages, ensure_ascii=False),
            "سؤال‌های قبلی:",
            json.dumps(previous_questions, ensure_ascii=False),
            "کمبودهای فعلی:",
            json.dumps(deficiencies, ensure_ascii=False),
            "فکت‌ها یا بخش‌هایی که کاربر حذف کرده و نباید دوباره اضافه شوند:",
            json.dumps(suppressed_facts, ensure_ascii=False),
            "پیام جدید کاربر:",
            user_message,
        ]
        return "\n".join(sections)

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        json_block = ResumeLLMExtractor.extract_json_block(raw)
        try:
            value = json.loads(json_block)
        except json.JSONDecodeError as error:
            try:
                value = json.loads(ResumeLLMExtractor.repair_common_json_errors(json_block))
            except json.JSONDecodeError:
                raise LLMInvalidJSONError(f"Invalid JSON output: {error}") from error
        if not isinstance(value, dict):
            raise LLMInvalidJSONError("Unified response must be a JSON object.")
        return value

    @staticmethod
    def _unwrap_payload(data: dict[str, Any]) -> dict[str, Any]:
        """Accept provider wrappers such as {"json": {...}} or {"result": {...}}."""
        value = data
        for key in ("json", "result", "response"):
            nested = value.get(key)
            if isinstance(nested, dict) and len(value) <= 3:
                value = nested
        return value

    @staticmethod
    def _looks_like_resume(data: dict[str, Any]) -> bool:
        return bool(
            set(data)
            & {
                "personal_info",
                "contact_info",
                "professional_summary",
                "work_experiences",
                "educations",
                "skills",
                "projects",
            }
        )

    @classmethod
    def _parse_result(cls, data: dict[str, Any]) -> UnifiedAgentResult:
        data = cls._unwrap_payload(data)
        operations = data.get("operations") or []
        if not isinstance(operations, list):
            operations = []

        extracted = data.get("extracted_resume")
        if extracted is None:
            extracted = data.get("resume")
        if extracted is None and isinstance(data.get("resume_data"), dict):
            extracted = cls._convert_legacy_resume_data(data["resume_data"])
        if extracted is None and cls._looks_like_resume(data):
            extracted = data
        extracted = extracted or {}
        if not isinstance(extracted, dict):
            raise TypeError("extracted_resume must be an object")

        analysis = data.get("analysis") or {}
        if not isinstance(analysis, dict):
            analysis = {}

        next_q = data.get("next_question")
        if not next_q and isinstance(data.get("assistant_message"), str):
            next_q = data["assistant_message"]

        return UnifiedAgentResult(
            extracted_resume=ResumeLLMExtractor.normalize_common_model_shape(extracted),
            operations=[item for item in operations if isinstance(item, dict)],
            analysis=analysis,
            next_question=str(next_q).strip() if next_q else None,
            memory_summary=str(data.get("memory_summary") or "").strip(),
            intent=str(data.get("intent") or "answer"),
        )

    @staticmethod
    def _convert_legacy_resume_data(legacy: dict[str, Any]) -> dict[str, Any]:
        """Gracefully convert legacy flat resume_data dicts into ResumeSchema shape."""
        out: dict[str, Any] = {}
        if legacy.get("summary"):
            out["professional_summary"] = str(legacy["summary"]).strip()
        if legacy.get("target_role"):
            out["career_objective"] = str(legacy["target_role"]).strip()

        exp_list = legacy.get("experience")
        if isinstance(exp_list, list) and exp_list:
            out["work_experiences"] = [
                {
                    "job_title": str(legacy.get("target_role") or "").strip() or None,
                    "description": str(item).strip(),
                    "key_responsibilities": [str(item).strip()],
                    "status": "confirmed",
                }
                for item in exp_list
                if str(item).strip()
            ]
        elif legacy.get("target_role"):
            out["work_experiences"] = [
                {
                    "job_title": str(legacy["target_role"]).strip(),
                    "status": "confirmed",
                }
            ]

        skills_list = legacy.get("skills")
        if isinstance(skills_list, list) and skills_list:
            out["skills"] = [
                {"name": str(item).strip(), "status": "confirmed"}
                for item in skills_list
                if str(item).strip()
            ]

        edu_list = legacy.get("education")
        if isinstance(edu_list, list) and edu_list:
            out["educations"] = [
                {"degree": str(item).strip(), "status": "confirmed"}
                for item in edu_list
                if str(item).strip()
            ]

        proj_list = legacy.get("projects")
        if isinstance(proj_list, list) and proj_list:
            out["projects"] = [
                {"name": str(item).strip()[:200], "description": str(item).strip(), "status": "confirmed"}
                for item in proj_list
                if str(item).strip()
            ]

        links_list = legacy.get("links")
        if isinstance(links_list, list) and links_list:
            contact: dict[str, Any] = {}
            for link in links_list:
                s = str(link).strip()
                if not s:
                    continue
                low = s.lower()
                if "linkedin" in low and not contact.get("linkedin"):
                    contact["linkedin"] = s
                elif "github" in low and not contact.get("github"):
                    contact["github"] = s
                elif not contact.get("website") and "." in s:
                    contact["website"] = s
            if contact:
                out["contact_info"] = contact
        return out
