"""Structured LLM extraction using qom_chat, regex JSON extraction/repair, and Pydantic validation."""

from __future__ import annotations

import json
import re
from typing import Any, Callable

import requests
from pydantic import ValidationError

from config import Config
from ..qom_llm import qom_chat
from .prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_prompt,
    build_retry_user_prompt,
)
from .schemas import ResumeSchema


class LLMExtractionError(Exception):
    """Base error for LLM resume extraction."""


class LLMTimeoutError(LLMExtractionError):
    """Raised when the upstream LLM request times out (maps to HTTP 504)."""


class LLMServiceError(LLMExtractionError):
    """Raised when the upstream LLM fails or returns an empty output (maps to HTTP 502)."""


class LLMInvalidJSONError(LLMExtractionError):
    """Raised when LLM output is not valid JSON."""


class LLMSchemaValidationError(LLMExtractionError):
    """Raised when parsed JSON violates ResumeSchema."""


_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", flags=re.IGNORECASE | re.DOTALL)
_CODE_FENCE_OPEN_RE = re.compile(r"```(?:json|javascript|js|text)?\s*", flags=re.IGNORECASE)
_CODE_FENCE_CLOSE_RE = re.compile(r"\s*```")


def _is_timeout_exception(exc: BaseException) -> bool:
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, (TimeoutError, requests.exceptions.Timeout)):
            return True
        msg = str(current).lower()
        if "timed out" in msg or "timeout" in msg or "readtimeout" in msg or "http 524" in msg:
            return True
        current = current.__cause__ or current.__context__
    return False


class ResumeLLMExtractor:
    def __init__(
        self,
        llm_fn: Callable[..., str] | None = None,
        schema_model: type[ResumeSchema] = ResumeSchema,
        max_retries: int | None = None,
        timeout: int | None = None,
        max_tokens: int | None = None,
        max_llm_chars: int | None = None,
    ) -> None:
        self.llm_fn = llm_fn
        self.schema_model = schema_model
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
        self.max_llm_chars = (
            Config.RESUME_BUILDER_LLM_MAX_CHARS if max_llm_chars is None else max_llm_chars
        )

    @staticmethod
    def extract_json_block(raw_output: str) -> str:
        """Strip <think> blocks and markdown code fences via regex, then extract balanced JSON object."""
        if not raw_output or not raw_output.strip():
            raise LLMInvalidJSONError("Empty response received from LLM.")

        text = _THINK_BLOCK_RE.sub("", raw_output).strip()
        text = _CODE_FENCE_OPEN_RE.sub("", text)
        text = _CODE_FENCE_CLOSE_RE.sub("", text).strip()

        start = text.find("{")
        if start < 0:
            raise LLMInvalidJSONError("No JSON object found in model output.")

        depth = 0
        in_string = False
        escaped = False
        for index in range(start, len(text)):
            char = text[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return text[start : index + 1]

        raise LLMInvalidJSONError("Incomplete JSON object in model output.")

    @staticmethod
    def repair_common_json_errors(json_block: str) -> str:
        repaired = re.sub(r",(\s*[}\]])", r"\1", json_block)
        return re.sub(
            r'([{\[,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:',
            r'\1"\2":',
            repaired,
        )

    @classmethod
    def parse_json(cls, raw_output: str) -> dict[str, Any]:
        json_block = cls.extract_json_block(raw_output)
        try:
            value = json.loads(json_block)
        except json.JSONDecodeError as error:
            try:
                value = json.loads(cls.repair_common_json_errors(json_block))
            except json.JSONDecodeError:
                raise LLMInvalidJSONError(f"Invalid JSON output: {error}") from error
        if not isinstance(value, dict):
            raise LLMInvalidJSONError("Model output must be a JSON object.")
        # Unwrap provider wrappers such as {"json": {...}} or {"resume": {...}}
        for wrapper_key in ("json", "result", "response", "extracted_resume", "resume"):
            nested = value.get(wrapper_key)
            if isinstance(nested, dict) and len(value) <= 3:
                value = nested
                break
        return value

    @staticmethod
    def normalize_common_model_shape(data: dict[str, Any]) -> dict[str, Any]:
        """Map common LLM output aliases and non-ISO dates to ResumeSchema without inventing facts."""
        valid_statuses = {
            "complete",
            "confirmed",
            "partial",
            "missing",
            "ambiguous",
            "conflicting",
            "inferred",
            "unverified",
            "rejected",
        }
        top_level_keys = {
            "personal_info",
            "contact_info",
            "professional_summary",
            "key_strengths",
            "career_objective",
            "work_experiences",
            "internships",
            "educations",
            "skills",
            "tools_platforms",
            "languages",
            "projects",
            "other_projects",
            "certificates",
            "interests",
        }
        skill_keys = {"name", "level", "status", "source_text", "confidence", "evidence"}
        if (
            "name" in data
            and not (set(data) & top_level_keys)
            and set(data) <= skill_keys
        ):
            data = {"skills": [data]}

        data = dict(data)
        if "education" in data and "educations" not in data:
            data["educations"] = data.pop("education")
        if "summary" in data and "professional_summary" not in data:
            data["professional_summary"] = data.pop("summary")

        section_aliases: dict[str, dict[str, str]] = {
            "personal_info": {},
            "contact_info": {},
            "work_experiences": {
                "company": "company_name",
                "title": "job_title",
                "responsibilities": "key_responsibilities",
                "duties": "key_responsibilities",
                "tasks": "key_responsibilities",
                "accomplishments": "achievements",
            },
            "internships": {
                "company": "company_name",
                "key_responsibilities": "responsibilities",
                "duties": "responsibilities",
                "tasks": "responsibilities",
                "accomplishments": "key_learnings",
            },
            "educations": {
                "institution": "institution_name",
                "university": "institution_name",
                "major": "field_of_study",
            },
            "skills": {"skill": "name", "proficiency": "level"},
            "languages": {"language": "name", "proficiency": "level"},
            "projects": {
                "title": "name",
                "project_name": "name",
                "technologies": "tech_stack",
                "technology_stack": "tech_stack",
                "link": "url",
            },
            "other_projects": {
                "title": "name",
                "project_name": "name",
                "technologies": "tech_stack",
                "technology_stack": "tech_stack",
                "link": "url",
            },
            "certificates": {
                "title": "name",
                "organization": "issuer",
                "link": "url",
            },
        }

        section_keys: dict[str, set[str]] = {
            "personal_info": {
                "first_name", "last_name", "full_name", "birth_date", "birth_date_raw",
                "gender", "status", "source_text", "confidence", "evidence",
            },
            "contact_info": {
                "email", "phone", "city", "country", "linkedin", "github", "website",
                "status", "source_text", "confidence", "evidence",
            },
            "work_experiences": {
                "company_name", "job_title", "duration", "start_date", "end_date",
                "start_date_raw", "end_date_raw", "is_current", "description",
                "key_responsibilities", "achievements", "status", "source_text",
                "confidence", "evidence",
            },
            "internships": {
                "role", "company_name", "duration", "responsibilities", "key_learnings",
                "status", "source_text", "confidence", "evidence",
            },
            "educations": {
                "institution_name", "degree", "field_of_study", "start_date", "end_date",
                "start_date_raw", "end_date_raw", "relevant_courses", "academic_projects",
                "achievements", "status", "source_text", "confidence", "evidence",
            },
            "skills": skill_keys,
            "languages": skill_keys,
            "projects": {
                "name", "description", "role", "problem_statement", "tech_stack",
                "key_features", "outcomes", "url", "start_date", "end_date",
                "start_date_raw", "end_date_raw", "status", "source_text",
                "confidence", "evidence",
            },
            "other_projects": {
                "name", "description", "role", "problem_statement", "tech_stack",
                "key_features", "outcomes", "url", "start_date", "end_date",
                "start_date_raw", "end_date_raw", "status", "source_text",
                "confidence", "evidence",
            },
            "certificates": {
                "name", "issuer", "issue_date", "url", "status", "source_text",
                "confidence", "evidence",
            },
        }

        def normalize_evidence(ev_list: Any) -> list[dict[str, Any]]:
            if not isinstance(ev_list, list):
                return []
            cleaned_ev: list[dict[str, Any]] = []
            for entry in ev_list:
                if isinstance(entry, str) and entry.strip():
                    cleaned_ev.append({"source_text": entry.strip()})
                elif isinstance(entry, dict) and str(entry.get("source_text") or "").strip():
                    ev_item: dict[str, Any] = {
                        "source_text": str(entry["source_text"]).strip(),
                    }
                    if isinstance(entry.get("source_start"), int) and entry["source_start"] >= 0:
                        ev_item["source_start"] = entry["source_start"]
                    if isinstance(entry.get("source_end"), int) and entry["source_end"] >= 0:
                        ev_item["source_end"] = entry["source_end"]
                    ev_type = entry.get("evidence_type") or entry.get("source_type")
                    if isinstance(ev_type, str) and ev_type.strip():
                        ev_item["evidence_type"] = ev_type.strip()
                    cleaned_ev.append(ev_item)
            return cleaned_ev

        def normalize_section(section: Any, section_name: str) -> dict[str, Any] | None:
            if section_name in ("skills", "languages") and isinstance(section, str):
                s_val = section.strip()
                return {"name": s_val, "status": "unverified"} if s_val else None
            if isinstance(section, str):
                s_val = section.strip()
                if not s_val:
                    return {}
                return {
                    "status": "unverified",
                    "evidence": [{"source_text": s_val}],
                }
            if not isinstance(section, dict):
                return {} if section_name in ("personal_info", "contact_info") else None

            raw_copy = dict(section)
            for src_key, dst_key in section_aliases.get(section_name, {}).items():
                if dst_key not in raw_copy and src_key in raw_copy:
                    raw_copy[dst_key] = raw_copy.pop(src_key)

            allowed = section_keys[section_name]
            normalized = {k: v for k, v in raw_copy.items() if k in allowed}

            if section_name == "contact_info":
                for url_key in ("github", "linkedin", "website"):
                    val = normalized.get(url_key)
                    if isinstance(val, str):
                        val = re.sub(r"\s+", "", val.strip())
                        if not val:
                            normalized[url_key] = None
                        elif "://" not in val:
                            if url_key == "github" and "github.com" not in val.lower():
                                normalized[url_key] = "https://github.com/" + val.lstrip("@/")
                            elif url_key == "linkedin" and "linkedin.com" not in val.lower():
                                handle = val.lstrip("@/")
                                if not handle.startswith("in/"):
                                    handle = "in/" + handle
                                normalized[url_key] = "https://www.linkedin.com/" + handle
                            elif "." in val:
                                normalized[url_key] = "https://" + val
                            else:
                                normalized[url_key] = None
                        else:
                            normalized[url_key] = val

            # Normalize string -> list for list fields
            for list_field in (
                "achievements",
                "key_responsibilities",
                "responsibilities",
                "key_learnings",
                "relevant_courses",
                "academic_projects",
                "tech_stack",
                "key_features",
                "outcomes",
            ):
                if list_field in normalized:
                    fval = normalized[list_field]
                    if isinstance(fval, str):
                        normalized[list_field] = [fval.strip()] if fval.strip() else []
                    elif isinstance(fval, list):
                        normalized[list_field] = [
                            str(x).strip() for x in fval if str(x).strip()
                        ]
                    else:
                        normalized[list_field] = []

            # Handle non-ISO dates safely into *_raw
            for date_field in ("start_date", "end_date", "birth_date", "issue_date"):
                d_val = normalized.get(date_field)
                if d_val is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d_val).strip()):
                    raw_str = str(d_val).strip()
                    if date_field in ("start_date", "end_date", "birth_date") and raw_str:
                        normalized[f"{date_field}_raw"] = {"raw_value": raw_str}
                    normalized.pop(date_field, None)
                    if date_field == "end_date" and raw_str in {
                        "اکنون",
                        "تاکنون",
                        "حال",
                        "ادامه دارد",
                        "present",
                        "current",
                    }:
                        normalized["is_current"] = True

            for raw_date_key in ("birth_date_raw", "start_date_raw", "end_date_raw"):
                r_date = normalized.get(raw_date_key)
                if isinstance(r_date, str):
                    normalized[raw_date_key] = {"raw_value": r_date.strip()} if r_date.strip() else None
                elif isinstance(r_date, dict):
                    rv = str(r_date.get("raw_value") or "").strip()
                    if not rv:
                        normalized[raw_date_key] = None
                    else:
                        cleaned_rd: dict[str, Any] = {"raw_value": rv}
                        nv = r_date.get("normalized_value")
                        if nv and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(nv).strip()):
                            cleaned_rd["normalized_value"] = str(nv).strip()
                        for k_opt in ("precision", "calendar"):
                            if isinstance(r_date.get(k_opt), str):
                                cleaned_rd[k_opt] = r_date[k_opt]
                        if isinstance(r_date.get("is_approximate"), bool):
                            cleaned_rd["is_approximate"] = r_date["is_approximate"]
                        normalized[raw_date_key] = cleaned_rd

            if normalized.get("status") == "verified":
                normalized["status"] = "confirmed"
            if not isinstance(normalized.get("status"), str) or normalized.get("status") not in valid_statuses:
                normalized["status"] = "unverified"

            if "evidence" in normalized:
                normalized["evidence"] = normalize_evidence(normalized["evidence"])

            if section_name in ("projects", "other_projects"):
                if not normalized.get("name") and normalized.get("description"):
                    normalized["name"] = " ".join(str(normalized["description"]).split())[:200].rstrip()
                if not str(normalized.get("name") or "").strip():
                    return None

            if section_name in ("skills", "languages", "certificates"):
                name_val = str(normalized.get("name") or "").strip()
                if not name_val or name_val == "...":
                    return None
                normalized["name"] = name_val

            return normalized

        cleaned_top: dict[str, Any] = {}
        for key, value in data.items():
            if key not in top_level_keys:
                continue
            if key in ("personal_info", "contact_info"):
                if isinstance(value, list):
                    value = value[0] if value and isinstance(value[0], dict) else {}
                sec = normalize_section(value, key)
                cleaned_top[key] = sec if isinstance(sec, dict) else {}
            elif key in section_keys:
                if isinstance(value, list):
                    items = [normalize_section(item, key) for item in value]
                    cleaned_top[key] = [it for it in items if isinstance(it, dict)]
                else:
                    cleaned_top[key] = []
            elif key in ("key_strengths", "tools_platforms", "interests"):
                if isinstance(value, list):
                    cleaned_top[key] = [str(x).strip() for x in value if str(x).strip()]
                elif isinstance(value, str) and value.strip():
                    cleaned_top[key] = [value.strip()]
                else:
                    cleaned_top[key] = []
            else:
                if isinstance(value, str):
                    cleaned_top[key] = value.strip() or None
                elif value is None:
                    cleaned_top[key] = None

        return cleaned_top

    def _call_llm(self, user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        try:
            if self.llm_fn is not None:
                raw = self.llm_fn(
                    messages,
                    temperature=0,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout,
                )
            else:
                raw = qom_chat(
                    messages,
                    temperature=0,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout,
                )
        except LLMExtractionError:
            raise
        except Exception as exc:
            if _is_timeout_exception(exc):
                raise LLMTimeoutError(f"LLM extraction timed out: {exc}") from exc
            raise LLMServiceError(f"LLM service call failed: {exc}") from exc

        if not isinstance(raw, str) or not raw.strip():
            raise LLMServiceError("LLM returned an empty response.")
        return raw

    def extract(
        self,
        text: str,
        *,
        current_resume: dict[str, Any] | None = None,
        last_question: str | None = None,
    ) -> ResumeSchema:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must not be empty")

        truncated_text = text.strip()[: self.max_llm_chars]
        prompt = build_extraction_user_prompt(
            truncated_text,
            current_resume=current_resume,
            last_question=last_question,
        )

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw_output = self._call_llm(prompt)
                parsed = self.parse_json(raw_output)
                normalized_shape = self.normalize_common_model_shape(parsed)
                return self.schema_model.model_validate(normalized_shape)
            except (LLMTimeoutError, LLMServiceError):
                # Do not retry hard upstream transport timeouts or empty provider failures blindly
                raise
            except (LLMInvalidJSONError, ValidationError) as error:
                last_error = (
                    LLMSchemaValidationError(str(error))
                    if isinstance(error, ValidationError)
                    else error
                )
                if attempt < self.max_retries:
                    prompt = build_retry_user_prompt(
                        truncated_text,
                        str(last_error),
                        current_resume=current_resume,
                        last_question=last_question,
                    )

        raise LLMExtractionError(
            f"Extraction failed after {self.max_retries + 1} attempts: {last_error}"
        ) from last_error
