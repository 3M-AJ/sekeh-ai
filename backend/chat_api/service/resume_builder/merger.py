"""Smart merging of extracted resume data with entity resolution and direct-answer fallbacks."""

from __future__ import annotations

import copy
from dataclasses import dataclass
import re
from typing import Any

from .schemas import ResumeSchema


@dataclass(frozen=True)
class EntityMatch:
    index: int | None
    score: float
    reason: str


class EntityResolver:
    """Resolve incoming work experience data to an existing resume entity."""

    def __init__(self, threshold: float = 0.72) -> None:
        self.threshold = threshold

    def find_work_experience_match(
        self, existing: list[dict[str, Any]], incoming: dict[str, Any]
    ) -> EntityMatch:
        if not existing:
            return EntityMatch(None, 0.0, "no_existing_entities")

        incoming_company = self._normalize(incoming.get("company_name"))
        incoming_title = self._normalize(incoming.get("job_title"))
        has_identity = bool(incoming_company or incoming_title)
        best = EntityMatch(None, 0.0, "no_match")

        for index, candidate in enumerate(existing):
            company_exact = bool(
                incoming_company
                and incoming_company == self._normalize(candidate.get("company_name"))
            )
            title_exact = bool(
                incoming_title
                and incoming_title == self._normalize(candidate.get("job_title"))
            )
            if company_exact or title_exact:
                exact_fields = []
                if company_exact:
                    exact_fields.append("company_name")
                if title_exact:
                    exact_fields.append("job_title")
                return EntityMatch(index, 1.0, "exact:" + ",".join(exact_fields))

            score = self._score(incoming, candidate)
            if score > best.score:
                best = EntityMatch(index, score, "token_similarity")

        if not has_identity and existing:
            return EntityMatch(len(existing) - 1, 1.0, "latest_for_detail_only")
        if (
            len(existing) == 1
            and bool(incoming_title)
            and not incoming_company
            and best.index is None
        ):
            return EntityMatch(0, 0.65, "single_entity_partial_identity")
        if (
            len(existing) == 1
            and bool(incoming_company)
            and not incoming_title
            and not self._normalize(existing[0].get("company_name"))
        ):
            return EntityMatch(0, 0.65, "single_entity_missing_company")
        if best.index is not None and best.score >= self.threshold:
            return best
        return EntityMatch(None, best.score, best.reason)

    def _score(self, incoming: dict[str, Any], candidate: dict[str, Any]) -> float:
        scores: list[float] = []
        incoming_company = self._normalize(incoming.get("company_name"))
        candidate_company = self._normalize(candidate.get("company_name"))
        incoming_title = self._normalize(incoming.get("job_title"))
        candidate_title = self._normalize(candidate.get("job_title"))
        if incoming_company and candidate_company:
            scores.append(self._field_similarity(incoming_company, candidate_company))
        if incoming_title and candidate_title:
            scores.append(self._field_similarity(incoming_title, candidate_title))
        return max(scores, default=0.0)

    @staticmethod
    def _field_similarity(left: str, right: str) -> float:
        if left == right:
            return 1.0
        left_tokens = set(left.split())
        right_tokens = set(right.split())
        if not left_tokens or not right_tokens:
            return 0.0
        return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)

    @staticmethod
    def _normalize(value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return re.sub(r"\s+", " ", value.strip().casefold())


def _merge_string_lists(old: list[Any], new: list[Any]) -> list[Any]:
    result = list(old)
    seen = {
        str(x).strip().casefold()
        for x in result
        if isinstance(x, str) and x.strip()
    }
    for item in new:
        if isinstance(item, str):
            s = item.strip()
            if s and s.casefold() not in seen:
                seen.add(s.casefold())
                result.append(s)
        elif item not in result:
            result.append(item)
    return result


def _merge_accumulated_list(old: list[Any], new: list[Any]) -> list[Any]:
    if all(isinstance(x, str) for x in old + new):
        return _merge_string_lists(old, new)

    result = [copy.deepcopy(x) for x in old]
    identity_keys = ("name", "institution_name", "degree", "role", "url")

    for incoming in new:
        if isinstance(incoming, dict):
            identity = next(
                (
                    str(incoming.get(k)).strip().casefold()
                    for k in identity_keys
                    if incoming.get(k)
                ),
                None,
            )
            match_idx = None
            if identity:
                for idx, existing in enumerate(result):
                    if isinstance(existing, dict) and any(
                        str(existing.get(k) or "").strip().casefold() == identity
                        for k in identity_keys
                        if existing.get(k)
                    ):
                        match_idx = idx
                        break
            elif len(result) == 1 and isinstance(result[0], dict):
                # Detail-only follow-up for a single education/project item
                match_idx = 0

            if match_idx is None:
                if incoming not in result:
                    result.append(copy.deepcopy(incoming))
            else:
                result[match_idx] = merge_dict_preserve(result[match_idx], incoming, overwrite_scalars=True)
        elif incoming not in result:
            result.append(incoming)
    return result


def _merge_internship_lists(old: list[Any], new: list[Any]) -> list[Any]:
    result = [copy.deepcopy(item) for item in old if isinstance(item, dict)]
    for incoming in new:
        if not isinstance(incoming, dict):
            continue
        inc_co = str(incoming.get("company_name") or "").strip().casefold()
        inc_role = str(incoming.get("role") or "").strip().casefold()
        candidates = [
            idx
            for idx, ex in enumerate(result)
            if (inc_co and str(ex.get("company_name") or "").strip().casefold() == inc_co)
            or (inc_role and str(ex.get("role") or "").strip().casefold() == inc_role)
        ]
        idx = candidates[0] if candidates else (len(result) - 1 if (result and not inc_co and not inc_role) else None)
        if idx is None:
            result.append(copy.deepcopy(incoming))
        else:
            result[idx] = merge_dict_preserve(result[idx], incoming, overwrite_scalars=True)
    return result


def merge_dict_preserve(
    old: dict[str, Any],
    new: dict[str, Any],
    *,
    resolver: EntityResolver | None = None,
    overwrite_scalars: bool = False,
) -> dict[str, Any]:
    """Merge extracted dictionaries without losing previously established resume facts."""
    ent_resolver = resolver or EntityResolver()
    merged = copy.deepcopy(old)

    for key, value in new.items():
        if value is None or value == "" or value == []:
            continue
        if key is False:
            continue
        if key == "is_current" and value is False and merged.get("is_current") is True:
            continue

        if key == "work_experiences" and isinstance(value, list):
            work_res = [copy.deepcopy(it) for it in merged.get(key, []) if isinstance(it, dict)]
            for incoming in value:
                if not isinstance(incoming, dict):
                    continue
                match = ent_resolver.find_work_experience_match(work_res, incoming)
                if match.index is None:
                    work_res.append(copy.deepcopy(incoming))
                else:
                    existing = work_res[match.index]
                    combined = merge_dict_preserve(existing, incoming, resolver=ent_resolver, overwrite_scalars=True)
                    if existing.get("company_name") and incoming.get("company_name"):
                        combined["company_name"] = existing["company_name"]
                    if existing.get("job_title") and incoming.get("job_title"):
                        combined["job_title"] = existing["job_title"]
                    work_res[match.index] = combined
            merged[key] = work_res
        elif key == "internships" and isinstance(value, list):
            merged[key] = _merge_internship_lists(merged.get(key, []), value)
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_dict_preserve(
                merged[key], value, resolver=ent_resolver, overwrite_scalars=overwrite_scalars
            )
        elif isinstance(value, list) and isinstance(merged.get(key), list):
            merged[key] = _merge_accumulated_list(merged[key], value)
        elif key == "status":
            if value not in (None, "unverified"):
                merged[key] = value
        elif key == "confidence":
            if value is not None:
                merged[key] = value
        elif key == "professional_summary":
            # Allow updated summary as more facts accumulate
            merged[key] = value
        elif not overwrite_scalars and merged.get(key) not in (None, "", []):
            continue
        else:
            merged[key] = value

    # Sync full_name if first_name and last_name exist
    p_info = merged.get("personal_info")
    if isinstance(p_info, dict):
        if not p_info.get("full_name") and p_info.get("first_name") and p_info.get("last_name"):
            p_info["full_name"] = f"{p_info['first_name']} {p_info['last_name']}".strip()
        elif p_info.get("full_name") and not p_info.get("first_name") and not p_info.get("last_name"):
            parts = str(p_info["full_name"]).strip().split()
            if len(parts) >= 2:
                p_info["first_name"] = parts[0]
                p_info["last_name"] = " ".join(parts[1:])

    return merged


def apply_operations(resume: dict[str, Any], operations: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply RFC6902-like add/replace/remove/merge operations if provided."""
    result = copy.deepcopy(resume)
    for operation in operations:
        op = str(operation.get("op", "")).lower()
        path = operation.get("path")
        if not isinstance(path, str) or not path.startswith("/"):
            continue
        parts = [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/") if part]
        if not parts:
            continue
        parent: Any = result
        try:
            for part in parts[:-1]:
                parent = parent[int(part)] if isinstance(parent, list) else parent[part]
            key = parts[-1]
            if op in {"add", "replace", "merge"}:
                value = operation.get("value")
                if op == "merge" and isinstance(parent, dict) and isinstance(parent.get(key), dict) and isinstance(value, dict):
                    parent[key] = {**parent[key], **value}
                elif isinstance(parent, list) and key == "-":
                    parent.append(value)
                elif isinstance(parent, list):
                    idx = int(key)
                    if op == "add":
                        parent.insert(idx, value)
                    else:
                        parent[idx] = value
                else:
                    parent[key] = value
            elif op == "remove":
                if isinstance(parent, list):
                    parent.pop(int(key))
                else:
                    parent.pop(key, None)
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return result


def apply_answer_fallback(
    resume: ResumeSchema,
    previous_question: dict[str, Any] | str | None,
    answer: str,
) -> ResumeSchema:
    """Preserve direct user answers when the LLM extractor omits short follow-up details."""
    if isinstance(previous_question, dict):
        q_text = str(previous_question.get("text") or "")
        q_code = str(previous_question.get("question_code") or "")
    else:
        q_text = str(previous_question or "")
        q_code = ""

    clean_ans = (answer or "").strip()
    if not clean_ans or (not q_text and not q_code):
        return resume

    data = resume.model_dump(mode="json")

    if (q_code == "personal_info.location" or "سکونت" in q_text or "کدام شهر" in q_text) and not (
        data["contact_info"].get("city") or data["contact_info"].get("country")
    ):
        data["contact_info"]["city"] = clean_ans[:100]
        return ResumeSchema.model_validate(data)

    if ("زبان خارجی" in q_text or q_code == "personal_info.additional") and "زبان" in q_text and not data.get("languages"):
        data["languages"] = [
            {
                "name": clean_ans[:100],
                "status": "confirmed",
                "confidence": 0.8,
                "evidence": [{"source_text": clean_ans}],
            }
        ]
        return ResumeSchema.model_validate(data)

    if q_code == "work_experience.responsibilities" or any(
        term in q_text for term in ("وظایف", "مسئولیت", "توضیحات")
    ):
        work_items = data.get("work_experiences") or []
        if work_items:
            target = work_items[-1]
            if not target.get("description") and not target.get("key_responsibilities"):
                target["description"] = clean_ans[:4000]
                target["key_responsibilities"] = [clean_ans]
                ev = target.setdefault("evidence", [])
                if not any(item.get("source_text") == clean_ans for item in ev):
                    ev.append({"source_text": clean_ans})
                return ResumeSchema.model_validate(data)

    if q_code == "work_experience.achievements" or "دستاورد" in q_text:
        work_items = data.get("work_experiences") or []
        if work_items:
            target = work_items[-1]
            if not target.get("achievements"):
                target["achievements"] = [clean_ans]
                ev = target.setdefault("evidence", [])
                if not any(item.get("source_text") == clean_ans for item in ev):
                    ev.append({"source_text": clean_ans})
                return ResumeSchema.model_validate(data)

    if q_code == "interactive_skills.levels" or "سطح تسلط" in q_text:
        skills = data.get("skills") or []
        if len(skills) == 1 and not skills[0].get("level"):
            skills[0]["level"] = clean_ans[:50]
            return ResumeSchema.model_validate(data)

    return resume


def merge_resume_data(
    existing: ResumeSchema | dict[str, Any] | None,
    incoming: ResumeSchema | dict[str, Any],
    *,
    previous_question: dict[str, Any] | str | None = None,
    raw_answer: str | None = None,
) -> ResumeSchema:
    """Validate and merge incoming ResumeSchema into existing ResumeSchema."""
    base_schema = (
        existing
        if isinstance(existing, ResumeSchema)
        else ResumeSchema.model_validate(existing or {})
    )
    inc_schema = (
        incoming
        if isinstance(incoming, ResumeSchema)
        else ResumeSchema.model_validate(incoming)
    )

    merged_dict = merge_dict_preserve(
        base_schema.model_dump(mode="json"),
        inc_schema.model_dump(mode="json"),
    )
    merged_schema = ResumeSchema.model_validate(merged_dict)
    if previous_question and raw_answer:
        merged_schema = apply_answer_fallback(merged_schema, previous_question, raw_answer)
    return merged_schema
