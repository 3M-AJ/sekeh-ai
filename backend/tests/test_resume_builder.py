"""Comprehensive unit and API integration tests for the Resume Builder feature."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import pytest
import requests
from pydantic import ValidationError

from chat_api.extensions import db
from chat_api.models import Resume, ResumeBuilderSession
from chat_api.service.resume_builder.extractor import (
    LLMExtractionError,
    LLMServiceError,
    LLMTimeoutError,
    ResumeLLMExtractor,
)
from chat_api.service.resume_builder.gap_analyzer import GapAnalyzer, analyze_gaps
from chat_api.service.resume_builder.merger import (
    EntityResolver,
    apply_answer_fallback,
    merge_resume_data,
)
from chat_api.service.resume_builder.normalizer import (
    PersianTextNormalizer,
    get_normalizer,
)
from chat_api.service.resume_builder.pdf_renderer import PdfResumeRenderer
from chat_api.service.resume_builder.question_generator import (
    QuestionGenerator,
    select_next_question,
    update_question_history_on_answer,
)
from chat_api.service.resume_builder.renderer import (
    derive_resume_title,
    normalize_profile_url,
    render_structured_resume_text,
)
from chat_api.service.resume_builder.schemas import (
    DataStatus,
    ResumeSchema,
    WorkExperience,
)


# ============================================================
# 1. Pure Function Tests: Normalizer (ported from reference)
# ============================================================
def test_normalizer_singleton_is_reused():
    first = get_normalizer()
    second = get_normalizer()
    assert first is second


def test_normalizer_persian_characters_and_digits():
    norm = PersianTextNormalizer()
    assert norm.normalize("ي و ك و ١٤٠٢") == "ی و ک و ۱۴۰۲"


def test_normalizer_informal_prefix_spacing():
    norm = PersianTextNormalizer()
    assert "می‌خوام" in norm.normalize("می خوام")
    assert "نمی‌تونم" in norm.normalize("نمی تونم")


def test_normalizer_removes_noise_without_destroying_contacts():
    norm = PersianTextNormalizer()
    result = norm.remove_noise(
        "سلام؛ *** ایمیل ali.dev+1@example.com و سایت https://example.com/path?a=1 و شماره +98 912 345 6789"
    )
    assert "***" not in result
    assert "ali.dev+1@example.com" in result
    assert "https://example.com/path?a=1" in result
    assert "+98 912 345 6789" in result


def test_normalizer_splits_sentences():
    norm = PersianTextNormalizer()
    sentences = norm.split_sentences(
        "من برنامه‌نویس هستم. الان در حال کارم. فردا برمی‌گردم."
    )
    assert len(sentences) == 3


# ============================================================
# 2. Pure Function Tests: Pydantic Schemas
# ============================================================
def test_resume_schema_accepts_valid_data_and_rejects_invalid():
    resume = ResumeSchema(
        personal_info={"first_name": "علی", "last_name": "احمدی", "status": "confirmed"},
        contact_info={"email": "ali@example.com", "github": "github.com/aliahmadi"},
        work_experiences=[
            {
                "company_name": "شرکت الف",
                "job_title": "توسعه‌دهنده بک‌اند",
                "start_date": "2021-01-01",
                "end_date": "2023-06-01",
            }
        ],
        skills=[{"name": "Python", "level": "پیشرفته"}],
    )
    assert str(resume.contact_info.email) == "ali@example.com"
    assert str(resume.contact_info.github).startswith("https://github.com/")
    assert resume.skills[0].status == DataStatus.UNVERIFIED

    with pytest.raises(ValidationError):
        ResumeSchema(contact_info={"email": "not-an-email"})

    with pytest.raises(ValidationError):
        WorkExperience(
            company_name="X",
            start_date=date(2023, 1, 1),
            end_date=date(2020, 1, 1),
        )

    with pytest.raises(ValidationError):
        ResumeSchema(unexpected_field="nope")


# ============================================================
# 3. Pure Function Tests: LLM Extractor & JSON Repair
# ============================================================
def test_extractor_parses_fenced_and_thinking_json_and_repairs_trailing_comma():
    calls = []

    def fake_llm(messages, **kwargs):
        calls.append(messages)
        return (
            "<think>analyzing input...</think>\n"
            "```json\n"
            '{"personal_info": {"first_name": "علی", "last_name": "احمدی",}, '
            '"skills": [{"name": "Python", "level": "پیشرفته",}]}\n'
            "```"
        )

    extractor = ResumeLLMExtractor(llm_fn=fake_llm, max_retries=0)
    result = extractor.extract("من علی احمدی هستم و به Python مسلطم.")
    assert result.personal_info.first_name == "علی"
    assert result.skills[0].name == "Python"
    # Verify prompt injection delimiter is present
    assert "<USER_INPUT>" in calls[0][1]["content"]


def test_extractor_retries_after_invalid_json_then_succeeds():
    outputs = iter(
        [
            "not valid json at all",
            '{"personal_info": {"full_name": "سارا رضایی"}}',
        ]
    )
    extractor = ResumeLLMExtractor(llm_fn=lambda *a, **kw: next(outputs), max_retries=1)
    result = extractor.extract("من سارا رضایی هستم.")
    assert result.personal_info.full_name == "سارا رضایی"


def test_extractor_rejects_empty_llm_output_without_silent_fallback():
    extractor = ResumeLLMExtractor(llm_fn=lambda *a, **kw: "   ", max_retries=1)
    with pytest.raises(LLMServiceError):
        extractor.extract("متن نمونه")


def test_extractor_maps_timeout_to_llm_timeout_error():
    def timeout_llm(*a, **kw):
        raise RuntimeError("LLM request failed: ReadTimeout") from requests.exceptions.ReadTimeout("timed out")

    extractor = ResumeLLMExtractor(llm_fn=timeout_llm, max_retries=1)
    with pytest.raises(LLMTimeoutError):
        extractor.extract("متن نمونه")


# ============================================================
# 4. Pure Function Tests: Gap Analyzer
# ============================================================
def test_gap_analyzer_scores_and_flags_hallucinations():
    resume = ResumeSchema(
        personal_info={"first_name": "علی", "last_name": "احمدی"},
        work_experiences=[
            {
                "company_name": "شرکت خیالی",
                "job_title": "مدیر فنی",
            }
        ],
        skills=[{"name": "Python"}],
    )
    result = GapAnalyzer(resume, "من علی احمدی هستم و مدیر فنی بودم.").run_analysis()
    assert result["is_valid"] is False
    assert any("شرکت خیالی" in d for d in result["deficiencies"])
    assert any("سطح تسلط" in d for d in result["deficiencies"])
    assert "graph" in result

    # Monotonic score preservation
    monotonic = analyze_gaps(resume, "من علی احمدی هستم", previous_score=55.0)
    assert monotonic["coverage_score"] == 55.0


# ============================================================
# 5. Pure Function Tests: Question Generator & Deduplication
# ============================================================
def test_question_generator_priority_sorting_and_deduplication():
    gen = QuestionGenerator()
    questions = gen.generate(
        [
            "پروژه‌های شخصی، متن‌باز یا کوچک‌تر وارد نشده است.",
            "نام شرکت و عنوان شغلی مشخص نیست.",
        ],
        deficiency_codes=["projects.other_projects", "work_experience.experiences"],
    )
    assert questions[0]["priority"] == "high"
    assert "شرکت" in questions[0]["text"]

    # Select next question skips already-asked codes and duplicate text
    first_q = select_next_question(
        ["نام شرکت مشخص نیست.", "مهارت‌های فنی وارد نشده است."],
        ["work_experience.experiences", "interactive_skills.technical"],
        qa_history=[],
        asked_deficiency_codes=[],
        asked_deficiencies=[],
        max_questions=8,
    )
    assert first_q is not None
    assert first_q["question_code"] == "work_experience.experiences"

    history = update_question_history_on_answer(
        [{"text": first_q["text"], "question_text": first_q["text"], "question_code": first_q["question_code"], "answered": False}],
        first_q,
        ["work_experience.experiences", "interactive_skills.technical"],
        "شرکت سکه",
    )
    assert history[0]["answered"] is True
    assert history[0]["answer"] == "شرکت سکه"

    second_q = select_next_question(
        ["نام شرکت مشخص نیست.", "مهارت‌های فنی وارد نشده است."],
        ["work_experience.experiences", "interactive_skills.technical"],
        qa_history=history,
        asked_deficiency_codes=["work_experience.experiences"],
        asked_deficiencies=["نام شرکت مشخص نیست."],
        max_questions=8,
    )
    assert second_q is not None
    assert second_q["question_code"] == "interactive_skills.technical"


# ============================================================
# 6. Pure Function Tests: Merger & Entity Resolution
# ============================================================
def test_merger_entity_resolution_and_answer_fallback():
    resolver = EntityResolver(threshold=0.7)
    assert (
        resolver.find_work_experience_match(
            [{"company_name": "Acme", "job_title": "Engineer"}],
            {"achievements": ["کاهش مصرف حافظه به میزان ۳۰ درصد"]},
        ).index
        == 0
    )

    merged = merge_resume_data(
        {"work_experiences": [{"company_name": "فناوران داده", "job_title": "توسعه‌دهنده بک‌اند"}]},
        {"work_experiences": [{"achievements": ["کاهش زمان پاسخ API به میزان ۴۰ درصد"]}]},
    )
    assert len(merged.work_experiences) == 1
    assert merged.work_experiences[0].company_name == "فناوران داده"
    assert merged.work_experiences[0].achievements == ["کاهش زمان پاسخ API به میزان ۴۰ درصد"]

    # Direct answer fallback when LLM returns empty schema on follow-up
    fallback_merged = apply_answer_fallback(
        merged,
        {"text": "مهم‌ترین وظایف و مسئولیت‌های شما در این موقعیت شغلی چه بوده است؟", "question_code": "work_experience.responsibilities"},
        "طراحی سرویس‌های REST و بهینه‌سازی کوئری‌های PostgreSQL",
    )
    assert "PostgreSQL" in (fallback_merged.work_experiences[0].description or "")


# ============================================================
# 7. Pure Function Tests: Renderer & Persian PDF Renderer
# ============================================================
def test_text_and_pdf_renderers_produce_clean_output():
    sample = {
        "personal_info": {"full_name": "علی احمدی"},
        "contact_info": {
            "email": "ali@example.com",
            "phone": "۰۹۱۲۱۲۳۴۵۶۷",
            "city": "تهران",
            "github": "https://github.com/github.com/aliahmadi",
        },
        "professional_summary": "توسعه‌دهنده ارشد پایتون & معماری وب <FastAPI/Flask>.",
        "work_experiences": [
            {
                "job_title": "توسعه‌دهنده بک‌اند",
                "company_name": "شرکت سکه",
                "duration": "۱۴۰۱ تا اکنون",
                "description": "پیاده‌سازی API و پایگاه داده",
                "key_responsibilities": ["توسعه سرویس‌های Flask و PostgreSQL"],
                "achievements": ["بهبود سرعت پاسخ‌دهی ۴۰٪"],
            }
        ],
        "educations": [
            {
                "degree": "کارشناسی",
                "field_of_study": "مهندسی کامپیوتر",
                "institution_name": "دانشگاه تهران",
            }
        ],
        "skills": [{"name": "Python", "level": "پیشرفته"}, {"name": "Flask", "level": "پیشرفته"}],
        "languages": [{"name": "انگلیسی", "level": "پیشرفته"}],
    }

    assert normalize_profile_url(sample["contact_info"]["github"], "github") == "https://github.com/aliahmadi"
    title = derive_resume_title(sample)
    assert "علی احمدی" in title

    rendered_text = render_structured_resume_text(sample)
    assert "توسعه‌دهنده بک‌اند" in rendered_text
    assert "Python (پیشرفته)" in rendered_text
    assert "None" not in rendered_text

    pdf_bytes = PdfResumeRenderer().render(sample)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000


# ============================================================
# 8. End-to-End Flask Route Integration Tests
# ============================================================
def test_resume_builder_full_session_lifecycle_and_exports(
    app, client, create_user_and_headers, monkeypatch
):
    uid_a, headers_a = create_user_and_headers("rb_owner")
    _, headers_b = create_user_and_headers("rb_stranger")

    llm_calls = []

    def mock_qom_chat(messages, temperature=None, max_tokens=None, timeout=None):
        llm_calls.append({"messages": messages, "timeout": timeout})
        user_msg = messages[-1]["content"]
        if "دانشگاه تهران" in user_msg:
            return json.dumps(
                {
                    "educations": [
                        {
                            "degree": "کارشناسی",
                            "field_of_study": "مهندسی کامپیوتر",
                            "institution_name": "دانشگاه تهران",
                        }
                    ],
                    "skills": [
                        {"name": "Python", "level": "پیشرفته"},
                        {"name": "Flask", "level": "پیشرفته"},
                    ],
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "personal_info": {
                    "first_name": "علی",
                    "last_name": "احمدی",
                    "full_name": "علی احمدی",
                },
                "contact_info": {
                    "email": "ali@example.com",
                    "city": "تهران",
                },
                "professional_summary": "برنامه‌نویس بک‌اند پایتون با ۳ سال تجربه.",
                "work_experiences": [
                    {
                        "company_name": "شرکت نمونه",
                        "job_title": "توسعه‌دهنده بک‌اند",
                        "duration": "۳ سال",
                        "description": "توسعه سرویس‌های وب با پایتون",
                    }
                ],
                "skills": [{"name": "Python"}],
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr("chat_api.service.resume_builder.extractor.qom_chat", mock_qom_chat)

    # 1) Requires JWT
    assert client.post("/api/resume-builder/sessions", json={"raw_text": "تست"}).status_code == 401

    # 2) Validation error on empty payload
    bad_res = client.post("/api/resume-builder/sessions", json={}, headers=headers_a)
    assert bad_res.status_code == 400
    assert bad_res.get_json()["status"] == 400

    # 3) Create session
    create_res = client.post(
        "/api/resume-builder/sessions",
        json={"raw_text": "من علي احمدي هستم در تهران، ایمیل ali@example.com، ۳ سال توسعه‌دهنده بک‌اند در شرکت نمونه با Python."},
        headers=headers_a,
    )
    assert create_res.status_code == 201
    session_data = create_res.get_json()["data"]
    session_id = session_data["session_id"]
    assert session_data["structured_data"]["personal_info"]["full_name"] == "علی احمدی"
    assert session_data["coverage_score"] > 0
    assert session_data["next_question"] is not None
    assert len(llm_calls) == 1
    assert llm_calls[0]["timeout"] >= 120

    # 4) Ownership enforcement: other user gets 404
    assert client.get(f"/api/resume-builder/sessions/{session_id}", headers=headers_b).status_code == 404
    assert client.post(
        f"/api/resume-builder/sessions/{session_id}/answers",
        json={"answer": "تست"},
        headers=headers_b,
    ).status_code == 404

    # 5) Restore session via GET
    get_res = client.get(f"/api/resume-builder/sessions/{session_id}", headers=headers_a)
    assert get_res.status_code == 200
    assert get_res.get_json()["data"]["session_id"] == session_id

    # 6) Submit answer -> merges education & skill levels
    ans_res = client.post(
        f"/api/resume-builder/sessions/{session_id}/answers",
        json={"answer": "کارشناسی مهندسی کامپیوتر از دانشگاه تهران دارم و در Python و Flask پیشرفته هستم."},
        headers=headers_a,
    )
    assert ans_res.status_code == 200
    updated_data = ans_res.get_json()["data"]
    assert updated_data["version"] == 2
    assert len(updated_data["structured_data"]["educations"]) == 1
    assert updated_data["structured_data"]["personal_info"]["full_name"] == "علی احمدی"
    assert updated_data["coverage_score"] >= session_data["coverage_score"]
    assert len(llm_calls) == 2

    # 7) Finalize saves to `resumes` table WITHOUT calling LLM
    fin_res = client.post(
        f"/api/resume-builder/sessions/{session_id}/finalize",
        json={},
        headers=headers_a,
    )
    assert fin_res.status_code == 200
    fin_payload = fin_res.get_json()["data"]
    saved_resume_id = fin_payload["resume"]["id"]
    assert "علی احمدی" in fin_payload["resume"]["title"]
    assert "Python (پیشرفته)" in fin_payload["resume"]["content"]
    assert len(llm_calls) == 2  # No extra LLM call!

    with app.app_context():
        db_resume = db.session.get(Resume, saved_resume_id)
        assert db_resume is not None
        assert db_resume.user_id == uid_a

    # 8) Export JSON & PDF WITHOUT calling LLM
    json_res = client.get(
        f"/api/resume-builder/sessions/{session_id}/export/json",
        headers=headers_a,
    )
    assert json_res.status_code == 200
    assert "attachment" in json_res.headers.get("Content-Disposition", "")
    assert json_res.get_json()["data"]["resume"]["personal_info"]["full_name"] == "علی احمدی"

    pdf_res = client.get(
        f"/api/resume-builder/sessions/{session_id}/export/pdf",
        headers=headers_a,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.mimetype == "application/pdf"
    assert pdf_res.data.startswith(b"%PDF")
    assert "attachment" in pdf_res.headers.get("Content-Disposition", "")
    assert len(llm_calls) == 2  # Still 2 LLM calls!

    # 9) Import existing Resume into a new session
    imp_res = client.post(
        "/api/resume-builder/sessions",
        json={"resume_id": saved_resume_id},
        headers=headers_a,
    )
    assert imp_res.status_code == 201
    imp_session_id = imp_res.get_json()["data"]["session_id"]

    # Importing another user's resume returns 404
    assert (
        client.post(
            "/api/resume-builder/sessions",
            json={"resume_id": saved_resume_id},
            headers=headers_b,
        ).status_code
        == 404
    )

    # 10) Delete session
    del_res = client.delete(f"/api/resume-builder/sessions/{imp_session_id}", headers=headers_a)
    assert del_res.status_code == 200
    assert client.get(f"/api/resume-builder/sessions/{imp_session_id}", headers=headers_a).status_code == 404


def test_session_lazy_expiration_and_llm_error_codes(
    app, client, create_user_and_headers, monkeypatch
):
    _, headers = create_user_and_headers("ttl_user")

    monkeypatch.setattr(
        "chat_api.service.resume_builder.extractor.qom_chat",
        lambda *a, **kw: '{"personal_info": {"full_name": "کاربر تستی"}}',
    )
    res = client.post(
        "/api/resume-builder/sessions",
        json={"raw_text": "من کاربر تستی هستم."},
        headers=headers,
    )
    assert res.status_code == 201
    sid = res.get_json()["data"]["session_id"]

    # Force expire session in DB
    with app.app_context():
        row = db.session.get(ResumeBuilderSession, sid)
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.session.commit()

    # Lazy expiration returns 404 and deletes row
    assert client.get(f"/api/resume-builder/sessions/{sid}", headers=headers).status_code == 404
    with app.app_context():
        assert db.session.get(ResumeBuilderSession, sid) is None

    # LLM Timeout -> 504
    def fail_timeout(*a, **kw):
        raise RuntimeError("LLM request failed: ReadTimeout") from requests.exceptions.ReadTimeout("timeout")

    monkeypatch.setattr("chat_api.service.resume_builder.extractor.qom_chat", fail_timeout)
    r_504 = client.post(
        "/api/resume-builder/sessions",
        json={"raw_text": "متن تستی برای خطای وقفه زمانی"},
        headers=headers,
    )
    assert r_504.status_code == 504

    # LLM Empty/Upstream Error -> 502
    monkeypatch.setattr("chat_api.service.resume_builder.extractor.qom_chat", lambda *a, **kw: "")
    r_502 = client.post(
        "/api/resume-builder/sessions",
        json={"raw_text": "متن تستی برای خروجی خالی"},
        headers=headers,
    )
    assert r_502.status_code == 502
