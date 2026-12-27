from urllib.parse import quote
from flask import Blueprint, request, jsonify, Response
from flask_jwt_extended import jwt_required, get_jwt_identity

from chat_api.extensions import db
from chat_api.models.resume import Resume
from chat_api.service.pdf_service import generate_resume_pdf
from flasgger import swag_from
from chat_api.service.docs_path import doc
from chat_api.utils.response_utils import api_error_from_key
resume_bp = Blueprint("resume", __name__)


# -------------------------
# create resume
# -------------------------
@resume_bp.route("/resumes", methods=["POST"])
@swag_from(doc("resume", "create_resume.yml"))
@jwt_required()
def create_resume():
    """
    
    """
    user_id = get_jwt_identity()
    data = request.get_json() or {}

    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()

    if not title:
        return api_error_from_key("validation.entryRequired", params={"entry": "title"})

    if not content:
        return api_error_from_key("validation.entryRequired", params={"entry": "content"})

    resume = Resume(user_id=user_id, title=title, content=content)

    db.session.add(resume)
    db.session.commit()

    return jsonify({
        "message": "resume created successfully",
        "data": {
            "id": resume.id,
            "title": resume.title,
            "content": resume.content,
            "created_at": resume.created_at.isoformat(),
            "updated_at": resume.updated_at.isoformat()
        }
    }), 201


# -------------------------
# list resumes
# -------------------------
@resume_bp.route("/resumes", methods=["GET"])
@swag_from(doc("resume", "list_resumes.yml"))
@jwt_required()
def list_resumes():
    """
   
    """
    user_id = get_jwt_identity()

    resumes = (
        Resume.query
        .filter_by(user_id=user_id)
        .order_by(Resume.updated_at.desc())
        .all()
    )

    return jsonify({
        "data": [
            {
                "id": resume.id,
                "title": resume.title,
                "content": resume.content,
                "created_at": resume.created_at.isoformat(),
                "updated_at": resume.updated_at.isoformat()
            }
            for resume in resumes
        ]
    }), 200


# -------------------------
# get single resume
# -------------------------
@resume_bp.route("/resumes/<int:resume_id>", methods=["GET"])
@swag_from(doc("resume", "get_resume.yml"))
@jwt_required()
def get_resume(resume_id):
    """
    
    """
    user_id = get_jwt_identity()

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()

    if not resume:
        return api_error_from_key("resume.notFound")

    return jsonify({
        "data": {
            "id": resume.id,
            "title": resume.title,
            "content": resume.content,
            "created_at": resume.created_at.isoformat(),
            "updated_at": resume.updated_at.isoformat()
        }
    }), 200


# -------------------------
# update resume
# -------------------------
@resume_bp.route("/resumes/<int:resume_id>", methods=["PUT", "PATCH"])
@swag_from(doc("resume", "update_resume.yml"))
@jwt_required()
def update_resume(resume_id):
    """
    
    """
    user_id = get_jwt_identity()
    data = request.get_json() or {}

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()

    if not resume:
        return api_error_from_key("resume.notFound")

    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            return api_error_from_key("validation.entryEmpty", params={"entry": "title"})
        resume.title = title

    if "content" in data:
        content = (data.get("content") or "").strip()
        if not content:
            return api_error_from_key("validation.entryEmpty", params={"entry": "content"})
        if content != resume.content:
            resume.content = content
            resume.embedding = None
            resume.embedding_content_hash = None

    db.session.commit()

    return jsonify({
        "message": "resume updated successfully",
        "data": {
            "id": resume.id,
            "title": resume.title,
            "content": resume.content,
            "created_at": resume.created_at.isoformat(),
            "updated_at": resume.updated_at.isoformat()
        }
    }), 200


# -------------------------
# delete resume
# -------------------------
@resume_bp.route("/resumes/<int:resume_id>", methods=["DELETE"])
@swag_from(doc("resume", "delete_resume.yml"))
@jwt_required()
def delete_resume(resume_id):
    """
   
    """
    user_id = get_jwt_identity()

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()

    if not resume:
        return api_error_from_key("resume.notFound")

    db.session.delete(resume)
    db.session.commit()

    return jsonify({"message": "resume deleted successfully"}), 200


# -------------------------
# import resume content
# -------------------------
@resume_bp.route("/resumes/<int:resume_id>/import", methods=["GET"])
@swag_from(doc("resume", "import_resume_content.yml"))
@jwt_required()
def import_resume_content(resume_id):
    """
    
    """
    user_id = get_jwt_identity()

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()

    if not resume:
        return api_error_from_key("resume.notFound")

    return jsonify({"data": {"content": resume.content}}), 200


# -------------------------
# download resume as PDF
# -------------------------
@resume_bp.route("/resumes/<int:resume_id>/download", methods=["GET"])
@swag_from(doc("resume", "download_resume.yml"))
@jwt_required()
def download_resume(resume_id):
    user_id = int(get_jwt_identity())

    resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()
    if not resume:
        return api_error_from_key("resume.notFound")

    pdf_bytes = generate_resume_pdf(resume.title, resume.content)
    ascii_name = f"resume-{resume.id}.pdf"
    utf8_name = quote(f"{resume.title or ascii_name}.pdf")

    return Response(
        pdf_bytes,
        status=200,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
