from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flasgger import swag_from
from sqlalchemy import or_

from ..extensions import db
from ..models.job import Job
from ..service.docs_path import doc
from ..service.job_explore import (
    EXPLORE_SORT_MODES,
    ExploreServiceError,
    list_explore_jobs,
)
from ..utils.requirements_utils import normalize_requirements
from ..utils.response_utils import api_ok, api_error_from_key

jobs_bp = Blueprint("jobs", __name__)


@jobs_bp.route("/jobs/explore", methods=["GET"])
@swag_from(doc("jobs", "explore_jobs.yml"))
@jwt_required()
def explore_jobs():
    """Paginated Explore feed of job cards sorted by newest or saved-resume embedding similarity."""
    user_id = int(get_jwt_identity())
    sort = (request.args.get("sort") or "newest").strip().lower()
    if sort not in EXPLORE_SORT_MODES:
        return api_error_from_key("validation.invalidSort")

    q = (request.args.get("q") or "").strip()
    source_site = (request.args.get("source_site") or "").strip()
    location = (request.args.get("location") or "").strip()

    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", 12)), 1), 48)
    except ValueError:
        return api_error_from_key("validation.invalidPagination")

    resume_id: int | None = None
    raw_resume_id = (request.args.get("resume_id") or "").strip()
    if sort == "resume_match":
        if not raw_resume_id:
            return api_error_from_key("validation.invalidResumeId")
        try:
            resume_id = int(raw_resume_id)
        except ValueError:
            return api_error_from_key("validation.invalidResumeId")
        if resume_id <= 0:
            return api_error_from_key("validation.invalidResumeId")

    try:
        payload = list_explore_jobs(
            user_id=user_id,
            sort=sort,
            resume_id=resume_id,
            q=q,
            source_site=source_site,
            location=location,
            page=page,
            per_page=per_page,
        )
    except ExploreServiceError as exc:
        return api_error_from_key(exc.error_key)

    return api_ok(data=payload, message="ok", http_status=200)


@jobs_bp.route("/jobs", methods=["GET"])
@jwt_required()
def list_jobs():
    """Lightweight, paginated, authenticated catalog of real DB jobs for Mock Interview selection."""
    q = (request.args.get("q") or "").strip()
    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", 15)), 1), 50)
    except ValueError:
        return api_error_from_key("validation.invalidPagination")

    query = db.session.query(Job)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Job.job_title.ilike(like),
                Job.company_name.ilike(like),
                Job.location.ilike(like),
            )
        )

    total = query.count()
    jobs = (
        query.order_by(Job.job_id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    items = [
        {
            "job_id": j.job_id,
            "title": j.job_title or "آگهی شغلی",
            "job_title": j.job_title or "آگهی شغلی",
            "company_name": j.company_name,
            "location": j.location,
            "paycheck": j.paycheck,
            "source_site": j.source_site,
            "source": "catalog",
        }
        for j in jobs
    ]

    return api_ok(
        data={
            "jobs": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        },
        message="ok",
        http_status=200,
    )


@jobs_bp.route("/jobs/<int:job_id>", methods=["GET"])
@jwt_required()
def get_job_preview(job_id):
    """Authorized single-job preview for Mock Interview draft reconstruction."""
    job = db.session.get(Job, job_id)
    if not job:
        return api_error_from_key("jobsearch.jobNotFound")

    return api_ok(
        data={
            "job": {
                "job_id": job.job_id,
                "title": job.job_title or "آگهی شغلی",
                "job_title": job.job_title or "آگهی شغلی",
                "company_name": job.company_name,
                "location": job.location,
                "paycheck": job.paycheck,
                "source_site": job.source_site,
                "job_url": job.job_url,
                "requirements": normalize_requirements(job.requirements, job.raw_text or "", max_items=8),
                "description": job.raw_text,
                "source": "catalog",
            }
        },
        message="ok",
        http_status=200,
    )
