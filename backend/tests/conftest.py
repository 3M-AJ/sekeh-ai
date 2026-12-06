import json
import os
import sys
import tempfile

import numpy as np
import pytest

# Ensure backend/ is importable
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from chat_api import create_app
from chat_api.extensions import db
from chat_api.models import User, Job, Company


def parse_sse_response(raw_text: str) -> list[tuple[str, dict]]:
    """Parse raw text/event-stream body into list of (event_name, parsed_json)."""
    events = []
    normalized = raw_text.replace("\r\n", "\n")
    for block in normalized.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        event_name = None
        data_lines = []
        for line in block.split("\n"):
            if line.startswith("event:"):
                event_name = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:"):].strip())
        if event_name and data_lines:
            events.append((event_name, json.loads("\n".join(data_lines))))
    return events


@pytest.fixture()
def app():
    db_fd, db_path = tempfile.mkstemp(suffix=".sqlite")
    os.close(db_fd)
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "JWT_SECRET_KEY": "test-jwt-secret",
            "SECRET_KEY": "test-app-secret",
            "BILLING_MODE": "disabled",
            "JOB_SEARCH_COST_COINS": 10,
            "BILLING_PRICE_VERSION": "v1",
            "EMBED_EXPECTED_DIM": 8,
            "INTERVIEW_MAX_MAIN_QUESTIONS": 3,
            "INTERVIEW_MAX_FOLLOWUPS_PER_QUESTION": 1,
            "GOOGLE_CLIENT_ID": "test-google-client-id.apps.googleusercontent.com",
        }
    )
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def create_user_and_headers(app):
    def _factory(username: str = "alice", google_id: str | None = None):
        with app.app_context():
            user = User(
                username=username,
                email=f"{username}@gmail.com",
                google_id=google_id or f"google-sub-{username}",
                full_name=username.title(),
                auth_provider="google",
                role="user",
            )
            db.session.add(user)
            db.session.commit()
            user_id = user.user_id

        from flask_jwt_extended import create_access_token

        with app.app_context():
            token = create_access_token(identity=str(user_id))
        headers = {"Authorization": f"Bearer {token}"}
        return user_id, headers

    return _factory


@pytest.fixture()
def seed_jobs(app):
    def _seed(count: int = 4):
        sample_jobs = [
            {
                "job_url": "https://jobs.example.com/1",
                "source_site": "Jobinja",
                "job_title": "آبدارچی اداری",
                "company_name": "شرکت آلفا",
                "location": "تهران",
                "paycheck": "۱۵ تا ۱۸ میلیون",
                "requirements": ["پذیرایی جلسات", "بهداشت آشپزخانه", "نظم و دقت"],
                "raw_text": "پذیرایی در جلسات اداری، آماده‌سازی چای و قهوه و حفظ نظافت آشپزخانه شرکت.",
                "embedding": [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            },
            {
                "job_url": "https://jobs.example.com/2",
                "source_site": "JobVision",
                "job_title": "نیروی خدمات و پذیرایی",
                "company_name": "شرکت بتا",
                "location": "تهران",
                "paycheck": "۱۴ تا ۱۷ میلیون",
                "requirements": ["پذیرایی", "نظافت محیط کار"],
                "raw_text": "نیروی خدمات اداری برای پذیرایی از مهمانان و مدیریت تدارکات آبدارخانه.",
                "embedding": [0.9, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            },
            {
                "job_url": "https://jobs.example.com/3",
                "source_site": "Jobinja",
                "job_title": "توسعه‌دهنده پایتون",
                "company_name": "شرکت گاما",
                "location": "اصفهان",
                "paycheck": "۳۵ تا ۴۵ میلیون",
                "requirements": ["Python", "Flask", "PostgreSQL"],
                "raw_text": "توسعه سرویس‌های بک‌اند با پایتون، فلسک و پایگاه داده پستگرس.",
                "embedding": [0.1, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            },
            {
                "job_url": "https://jobs.example.com/4",
                "source_site": "JobVision",
                "job_title": "مسئول دفتر",
                "company_name": "شرکت دلتا",
                "location": "تهران",
                "paycheck": "۲۰ تا ۲۵ میلیون",
                "requirements": ["هماهنگی جلسات", "آفیس"],
                "raw_text": "هماهنگی جلسات مدیران و امور دفتری روزمره.",
                "embedding": [0.6, 0.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            },
        ]
        ids = []
        with app.app_context():
            db.session.add(
                Company(
                    company_name="شرکت آلفا",
                    reviews={"rating": 4.3, "count": 18},
                )
            )
            for item in sample_jobs[:count]:
                j = Job(**item)
                db.session.add(j)
                db.session.flush()
                ids.append(int(j.job_id))
            db.session.commit()
        return ids

    return _seed


@pytest.fixture()
def deterministic_providers(monkeypatch):
    """
    Deterministic fake LLM & embedding providers (NOT the production static mock).
    Tracks calls so tests can verify zero side effects on create/refresh/draft edits,
    PII scrubbing, and error/retry behavior.
    """
    calls = {"llm": [], "embed": []}
    state = {
        "embed_fail": False,
        "embed_bad_dim": False,
        "llm_fail": False,
        "llm_invalid_json_count": 0,
        "q_counter": 0,
    }

    def fake_embedding(text: str, task_type=None):
        calls["embed"].append(text)
        if state["embed_fail"]:
            raise RuntimeError("embedding timeout")
        if state["embed_bad_dim"]:
            return np.array([1.0, 0.0, 0.0], dtype=float)
        if "python" in text.lower() or "پایتون" in text:
            return np.array([0.1, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=float)
        return np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=float)

    def fake_qom_chat(messages, temperature=None, max_tokens=None, timeout=None):
        calls["llm"].append(messages)
        if state["llm_fail"]:
            raise RuntimeError("provider 503 diagnostic secret")

        if state["llm_invalid_json_count"] > 0:
            state["llm_invalid_json_count"] -= 1
            return "NOT VALID JSON AT ALL"

        system_text = "\n".join(m["content"] for m in messages if m["role"] == "system")
        user_text = "\n".join(m["content"] for m in messages if m["role"] == "user")

        # Resume builder
        if "رزومه‌سازی" in system_text:
            if "آبدارچی" in user_text or "پذیرایی" in user_text:
                return json.dumps(
                    {
                        "status": "awaiting_confirmation",
                        "assistant_message": "پیش‌نویس رزومه آبدارچی اداری شما آماده است. لطفاً بررسی و تایید کنید.",
                        "resume_data": {
                            "title": "رزومه آبدارچی اداری",
                            "target_role": "آبدارچی اداری",
                            "summary": "دارای تجربه پذیرایی جلسات و حفظ بهداشت محیط آشپزخانه اداری.",
                            "experience": ["۳ سال سابقه آبدارچی و پذیرایی در محیط اداری"],
                            "skills": ["پذیرایی جلسات", "بهداشت آشپزخانه", "مدیریت زمان"],
                            "education": [],
                            "projects": [],
                            "links": [],
                        },
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                {
                    "status": "collecting",
                    "assistant_message": "لطفاً عنوان شغلی هدف و مهارت‌ها یا سوابق مرتبط خود را بنویسید.",
                    "resume_data": {"target_role": ""},
                },
                ensure_ascii=False,
            )

        # Mock interview
        if "مصاحبه‌گر" in system_text:
            if "گزارش نهایی" in user_text:
                return json.dumps(
                    {
                        "type": "report",
                        "summary": "بر اساس پاسخ‌های ثبت‌شده در این جلسه، درک خوبی از اولویت‌بندی وظایف و رعایت بهداشت نشان دادید.",
                        "strengths": ["توضیح مشخص درباره اولویت‌بندی جلسات هم‌زمان"],
                        "improvements": ["ارائه مثال دقیق‌تر از مدیریت کمبود موجودی"],
                        "not_assessed": ["موضوعات ردشده یا پوشش‌داده‌نشده"],
                        "practice_suggestion": "برای مصاحبه واقعی دو سناریوی مدیریت زمان در روزهای شلوغ را تمرین کنید.",
                    },
                    ensure_ascii=False,
                )
            if "شفاف‌تر بازنویسی" in user_text:
                return json.dumps(
                    {
                        "type": "question",
                        "text": "به زبان ساده‌تر: اگر دو جلسه هم‌زمان نیاز به پذیرایی داشته باشند، کدام را اول انجام می‌دهید و چطور هماهنگ می‌کنید؟",
                        "competency": "اولویت‌بندی",
                    },
                    ensure_ascii=False,
                )
            state["q_counter"] += 1
            return json.dumps(
                {
                    "type": "question",
                    "text": f"سوال تخصصی شماره {state['q_counter']}: در شرایط شلوغی جلسات اداری، چگونه کیفیت پذیرایی و نظافت را حفظ می‌کنید؟",
                    "competency": "مدیریت کارهای روزمره",
                },
                ensure_ascii=False,
            )

        # Job search summary or general chat
        if "آگهی‌های واقعی منتخب" in user_text:
            return "گزارش تحلیلی: آگهی‌های یافت‌شده از دیتابیس با پروفایل شما مقایسه شدند."

        return "پاسخ عمومی دستیار سکه."

    # Patch across all modules importing qom_chat / get_embedding
    for mod_path in (
        "chat_api.service.qom_llm",
        "chat_api.service.resume_builder",
        "chat_api.service.job_search",
        "chat_api.service.mock_interview",
        "chat_api.service.botMessage",
        "chat_api.service.title_gen",
        "chat_api.service.intent_classifier",
    ):
        monkeypatch.setattr(f"{mod_path}.qom_chat", fake_qom_chat, raising=False)

    for mod_path in (
        "chat_api.service.embeddings",
        "chat_api.service.job_search",
    ):
        monkeypatch.setattr(f"{mod_path}.get_embedding", fake_embedding, raising=False)

    return {"calls": calls, "state": state}
