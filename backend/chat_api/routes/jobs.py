from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_

from ..extensions import db
from ..models.job import Job
from ..utils.requirements_utils import normalize_requirements
from ..utils.response_utils import api_ok, api_error

jobs_bp = Blueprint("jobs", __name__)


@jobs_bp.route("/jobs", methods=["GET"])
@jwt_required()
def list_jobs():
    """Lightweight, paginated, authenticated catalog of real DB jobs for Mock Interview selection."""
    q = (request.args.get("q") or "").strip()
    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", 15)), 1), 50)
    except ValueError:
        return api_error("page and per_page must be integers", 400, code="INVALID_PAGINATION")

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
        return api_error("job not found", 404, code="JOB_NOT_FOUND")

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
