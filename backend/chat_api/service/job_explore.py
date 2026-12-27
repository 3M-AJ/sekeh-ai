from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import numpy as np
from flask import current_app
from sqlalchemy import or_

from ..extensions import db
from ..models.bookmark import Bookmark
from ..models.job import Job
from ..models.resume import Resume
from ..utils.requirements_utils import normalize_requirements
from . import embeddings
from .company_reviews import clean_company_name
from .job_search import (
    _coerce_valid_vector,
    _expected_embed_dim,
    _fetch_company_reviews_orm,
)
from .pii_sanitizer import is_usable_resume_text, sanitize_contact_pii

EXPLORE_SORT_MODES = ("newest", "resume_match")


class ExploreServiceError(RuntimeError):
    def __init__(self, message: str, *, error_key: str):
        super().__init__(message)
        self.error_key = error_key


def _content_hash(sanitized_text: str) -> str:
    return hashlib.sha256(sanitized_text.encode("utf-8")).hexdigest()


def _normalize_company_reviews(reviews: Any) -> dict[str, Any] | None:
    if reviews is None:
        return None
    if isinstance(reviews, str) and reviews.strip():
        try:
            reviews = json.loads(reviews)
        except (ValueError, TypeError):
            return None
    if not isinstance(reviews, dict):
        return None
    rating = reviews.get("rating")
    if not isinstance(rating, (int, float)) or not math.isfinite(float(rating)):
        return None
    raw_count = reviews.get("count", 0)
    try:
        count = max(int(raw_count or 0), 0)
    except (TypeError, ValueError):
        count = 0
    return {"rating": float(rating), "count": count}


def _fetch_bookmarked_urls(user_id: int, job_urls: list[str]) -> set[str]:
    clean_urls = [u for u in job_urls if u]
    if not clean_urls:
        return set()
    rows = (
        db.session.query(Bookmark.job_url)
        .filter(Bookmark.user_id == user_id, Bookmark.job_url.in_(clean_urls))
        .all()
    )
    return {row[0] for row in rows if row[0]}


def _apply_explore_filters(query, *, q: str = "", source_site: str = "", location: str = ""):
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Job.job_title.ilike(like),
                Job.company_name.ilike(like),
                Job.location.ilike(like),
                Job.source_site.ilike(like),
            )
        )
    if source_site:
        query = query.filter(Job.source_site.ilike(f"%{source_site}%"))
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    return query


def _serialize_explore_cards(
    jobs: list[Job],
    *,
    user_id: int,
    scores_by_job_id: dict[int, float] | None = None,
    rank_basis: str | None = None,
) -> list[dict[str, Any]]:
    if not jobs:
        return []

    company_names = [j.company_name for j in jobs if j.company_name]
    reviews_map = _fetch_company_reviews_orm(company_names)
    bookmarked_urls = _fetch_bookmarked_urls(
        user_id, [j.job_url for j in jobs if j.job_url]
    )

    score_label = "تطابق رزومه" if rank_basis == "resume_match" else None
    cards: list[dict[str, Any]] = []
    for job in jobs:
        job_id = int(job.job_id)
        title = (job.job_title or "").strip() or "آگهی شغلی"
        cn = clean_company_name(job.company_name)
        match_percent = (
            embeddings.clamp_percent(scores_by_job_id[job_id])
            if scores_by_job_id is not None and job_id in scores_by_job_id
            else None
        )
        cards.append(
            {
                "job_id": job_id,
                "title": title,
                "job_title": title,
                "company_name": (job.company_name or "").strip(),
                "location": job.location,
                "paycheck": job.paycheck,
                "requirements": normalize_requirements(
                    job.requirements, job.raw_text or "", max_items=6
                ),
                "match_percent": match_percent,
                "rank_basis": rank_basis if match_percent is not None else None,
                "score_label": score_label if match_percent is not None else None,
                "job_url": job.job_url,
                "source_site": (job.source_site or "").strip(),
                "company_reviews": _normalize_company_reviews(reviews_map.get(cn)),
                "bookmarked": bool(job.job_url and job.job_url in bookmarked_urls),
            }
        )
    return cards


def _resolve_resume_embedding(
    resume: Resume,
    *,
    expected_dim: int,
) -> tuple[np.ndarray, dict[str, Any]]:
    if not is_usable_resume_text(resume.content):
        raise ExploreServiceError(
            "Selected resume content is empty or unusable",
            error_key="jobsearch.unusableResume",
        )

    sanitized_content = sanitize_contact_pii(resume.content)
    if not is_usable_resume_text(sanitized_content):
        raise ExploreServiceError(
            "Selected resume content is empty or unusable",
            error_key="jobsearch.unusableResume",
        )

    digest = _content_hash(sanitized_content)
    resume_meta = {"id": int(resume.id), "title": resume.title}
    resume_id = int(resume.id)

    if resume.embedding_content_hash == digest:
        cached_vec = _coerce_valid_vector(resume.embedding, expected_dim)
        if cached_vec is not None:
            return cached_vec, resume_meta

    # Release DB read transaction before external embedding call
    db.session.rollback()

    try:
        raw_vec = embeddings.get_embedding(
            sanitized_content, task_type="RETRIEVAL_QUERY"
        )
    except Exception as exc:
        raise ExploreServiceError(
            "Embedding service unavailable",
            error_key="jobsearch.embeddingUnavailable",
        ) from exc

    query_vec = _coerce_valid_vector(raw_vec, expected_dim)
    if query_vec is None:
        raise ExploreServiceError(
            "Embedding vector invalid or dimension mismatch",
            error_key="jobsearch.embeddingInvalid",
        )

    # Cache embedding on the resume row for fast pagination on subsequent scroll pages
    try:
        refreshed = db.session.get(Resume, resume_id)
        if refreshed is not None:
            refreshed.embedding = query_vec.tolist()
            refreshed.embedding_content_hash = digest
            db.session.commit()
    except Exception as exc:  # pragma: no cover - defensive persistence guard
        db.session.rollback()
        current_app.logger.warning(
            "Failed to persist cached embedding for resume %s: %s", resume_id, exc
        )

    return query_vec, resume_meta


def list_explore_jobs(
    *,
    user_id: int,
    sort: str = "newest",
    resume_id: int | None = None,
    q: str = "",
    source_site: str = "",
    location: str = "",
    page: int = 1,
    per_page: int = 12,
) -> dict[str, Any]:
    if sort not in EXPLORE_SORT_MODES:
        raise ExploreServiceError("Invalid sort option", error_key="validation.invalidSort")

    if sort == "newest":
        try:
            base_query = _apply_explore_filters(
                db.session.query(Job),
                q=q,
                source_site=source_site,
                location=location,
            )
            total = base_query.count()
            page_jobs = (
                base_query.order_by(Job.job_id.desc())
                .offset((page - 1) * per_page)
                .limit(per_page)
                .all()
            )
        except Exception as exc:
            raise ExploreServiceError(
                "Failed to query job catalog",
                error_key="jobsearch.catalogQueryFailed",
            ) from exc

        cards = _serialize_explore_cards(page_jobs, user_id=user_id)
        pages = (total + per_page - 1) // per_page if total > 0 else 0
        return {
            "jobs": cards,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": pages,
            "has_more": page < pages,
            "sort": "newest",
            "resume": None,
            "unscored_count": 0,
            "degraded": False,
        }

    # sort == "resume_match"
    if resume_id is None or resume_id <= 0:
        raise ExploreServiceError(
            "resume_id must be a positive integer",
            error_key="validation.invalidResumeId",
        )

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()
    if not resume:
        raise ExploreServiceError("Resume not found", error_key="resume.notFound")

    expected_dim = _expected_embed_dim()
    query_vec, resume_meta = _resolve_resume_embedding(
        resume, expected_dim=expected_dim
    )

    try:
        base_query = _apply_explore_filters(
            db.session.query(Job.job_id, Job.embedding),
            q=q,
            source_site=source_site,
            location=location,
        )
        candidate_rows = base_query.all()
    except Exception as exc:
        raise ExploreServiceError(
            "Failed to query job catalog",
            error_key="jobsearch.catalogQueryFailed",
        ) from exc

    valid_ids: list[int] = []
    valid_vectors: list[np.ndarray] = []
    unscored_count = 0

    for job_id, raw_emb in candidate_rows:
        vec = _coerce_valid_vector(raw_emb, expected_dim)
        if vec is None:
            unscored_count += 1
            continue
        valid_ids.append(int(job_id))
        valid_vectors.append(vec)

    if not valid_vectors:
        return {
            "jobs": [],
            "total": 0,
            "page": page,
            "per_page": per_page,
            "pages": 0,
            "has_more": False,
            "sort": "resume_match",
            "resume": resume_meta,
            "unscored_count": unscored_count,
            "degraded": unscored_count > 0,
        }

    matrix = np.vstack(valid_vectors)
    norms = np.linalg.norm(matrix, axis=1)
    q_norm = float(np.linalg.norm(query_vec))
    raw_sims = (matrix @ query_vec) / (norms * q_norm)

    scored: list[tuple[int, float]] = []
    for job_id, sim in zip(valid_ids, raw_sims):
        score = float(sim)
        if not math.isfinite(score):
            unscored_count += 1
            continue
        scored.append((job_id, max(0.0, min(1.0, score))))

    # Deterministic tie-breaking matching job_search: highest score first, lowest job_id
    scored.sort(key=lambda item: (-round(item[1], 8), item[0]))

    total = len(scored)
    pages = (total + per_page - 1) // per_page if total > 0 else 0
    start = (page - 1) * per_page
    page_slice = scored[start : start + per_page]

    if not page_slice:
        return {
            "jobs": [],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": pages,
            "has_more": False,
            "sort": "resume_match",
            "resume": resume_meta,
            "unscored_count": unscored_count,
            "degraded": False,
        }

    page_ids = [item[0] for item in page_slice]
    scores_by_job_id = {item[0]: item[1] for item in page_slice}

    fetched_jobs = db.session.query(Job).filter(Job.job_id.in_(page_ids)).all()
    jobs_by_id = {int(j.job_id): j for j in fetched_jobs}
    ordered_jobs = [jobs_by_id[jid] for jid in page_ids if jid in jobs_by_id]

    cards = _serialize_explore_cards(
        ordered_jobs,
        user_id=user_id,
        scores_by_job_id=scores_by_job_id,
        rank_basis="resume_match",
    )

    return {
        "jobs": cards,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "has_more": page < pages,
        "sort": "resume_match",
        "resume": resume_meta,
        "unscored_count": unscored_count,
        "degraded": False,
    }
