"""End-to-end tests for the full intelligent-resume-builder integration in Chat Mode."""

from __future__ import annotations

import json

from conftest import parse_sse_response


def test_chat_resume_builder_full_pipeline_forms_and_exports(
    app, client, create_user_and_headers, monkeypatch
):
    _, headers_a = create_user_and_headers("rb_full_user")
    _, headers_b = create_user_and_headers("rb_other_user")

    turn_counter = {"n": 0}

    def fake_unified_llm(messages, temperature=None, max_tokens=None, timeout=None):
        turn_counter["n"] += 1
        if turn_counter["n"] == 1:
            return json.dumps(
                {
                    "intent": "add",
                    "extracted_resume": {
                        "personal_info": {"full_name": "سارا محمدی"},
                        "contact_info": {
                            "email": "sara@example.com",
                            "city": "تهران",
                            "github": "github.com/saramohammadi",
                            "linkedin": "linkedin.com/in/saramohammadi",
                        },
                        "professional_summary": "توسعه‌دهنده پایتون با تجربه ساخت APIهای مقیاس‌پذیر.",
                        "work_experiences": [
                            {
                                "company_name": "نوا",
                                "job_title": "توسعه‌دهنده بک‌اند",
                                "duration": "۳ سال",
                                "key_responsibilities": ["طراحی و توسعه API با FastAPI"],
                            }
                        ],
                        "skills": [
                            {"name": "Python", "level": "پیشرفته"},
                            {"name": "FastAPI", "level": "پیشرفته"},
                        ],
                        "tools_platforms": ["Docker", "PostgreSQL"],
                    },
                    "operations": [],
                    "analysis": {},
                    "next_question": "آخرین مدرک تحصیلی و دانشگاه خود را بفرمایید.",
                    "memory_summary": "کاربر سارا محمدی توسعه‌دهنده بک‌اند پایتون در شرکت نوا است.",
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "intent": "edit",
                "extracted_resume": {
                    "educations": [
                        {
                            "institution_name": "دانشگاه تهران",
                            "degree": "کارشناسی",
                            "field_of_study": "مهندسی کامپیوتر",
                        }
                    ]
                },
                "operations": [
                    {
                        "op": "replace",
                        "path": "/contact_info/city",
                        "value": "اصفهان",
                    }
                ],
                "analysis": {},
                "next_question": "آیا پروژه شاخصی برای افزودن به رزومه دارید؟",
                "memory_summary": "سارا محمدی کارشناسی مهندسی کامپیوتر از دانشگاه تهران دارد و ساکن اصفهان است.",
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr("chat_api.service.resume_builder.qom_chat", fake_unified_llm)

    # 1. Create resume_builder chat
    r_create = client.post(
        "/api/chats",
        json={"mode": "resume_builder"},
        headers={**headers_a, "Idempotency-Key": "rb-full-create"},
    )
    assert r_create.status_code == 201
    chat_id = r_create.get_json()["data"]["chat"]["chat_id"]

    # Initial GET returns empty 5-node coverage graph
    r_init = client.get(f"/api/chats/{chat_id}/messages", headers=headers_a)
    assert r_init.status_code == 200
    init_state = r_init.get_json()["data"]["resume_builder_state"]
    assert init_state["coverage_score"] == 0.0
    assert set(init_state["coverage_graph"]["nodes"].keys()) == {
        "personal_info",
        "education",
        "work_experience",
        "projects",
        "interactive_skills",
    }

    # 2. First conversational turn
    r_turn1 = client.post(
        f"/api/chats/{chat_id}/messages",
        json={
            "action": "message",
            "content": "من سارا محمدی هستم، ۳ سال توسعه‌دهنده بک‌اند در شرکت نوا بودم و با پایتون، FastAPI، Docker و PostgreSQL کار می‌کنم.",
        },
        headers={**headers_a, "Idempotency-Key": "rb-full-turn1"},
    )
    assert r_turn1.status_code == 200
    events1 = dict(parse_sse_response(r_turn1.get_data(as_text=True)))
    assert "resume_builder_state" in events1
    rb1 = events1["resume_builder_state"]
    assert rb1["coverage_score"] > 0
    assert rb1["structured_data"]["personal_info"]["full_name"] == "سارا محمدی"
    assert rb1["next_question"] == "آخرین مدرک تحصیلی و دانشگاه خود را بفرمایید."

    # 3. Second turn with JSON-pointer replace operation
    r_turn2 = client.post(
        f"/api/chats/{chat_id}/messages",
        json={
            "action": "message",
            "content": "کارشناسی مهندسی کامپیوتر از دانشگاه تهران دارم و الان ساکن اصفهان هستم.",
        },
        headers={**headers_a, "Idempotency-Key": "rb-full-turn2"},
    )
    assert r_turn2.status_code == 200
    events2 = dict(parse_sse_response(r_turn2.get_data(as_text=True)))
    rb2 = events2["resume_builder_state"]
    assert rb2["coverage_score"] >= rb1["coverage_score"]
    assert rb2["structured_data"]["contact_info"]["city"] == "اصفهان"
    assert rb2["structured_data"]["educations"][0]["institution_name"] == "دانشگاه تهران"

    # 4. Direct form edit via PATCH (zero LLM call)
    edited = dict(rb2["structured_data"])
    edited["projects"] = [
        {
            "name": "سامانه رزومه‌ساز",
            "role": "توسعه‌دهنده اصلی",
            "tech_stack": ["Python", "React"],
            "outcomes": ["کاهش ۵۰ درصدی زمان ساخت رزومه"],
            "status": "confirmed",
            "evidence": [],
        }
    ]
    r_patch = client.patch(
        f"/api/chats/{chat_id}/resume-builder/data",
        json={"structured_data": edited},
        headers=headers_a,
    )
    assert r_patch.status_code == 200
    rb3 = r_patch.get_json()["data"]["resume_builder_state"]
    assert rb3["coverage_score"] > rb2["coverage_score"]
    assert turn_counter["n"] == 2  # No LLM call made by form PATCH!

    # 5. Export JSON, PDF, and DOCX
    r_json = client.get(f"/api/chats/{chat_id}/resume-builder/export/json", headers=headers_a)
    assert r_json.status_code == 200
    json_data = r_json.get_json()["data"]
    assert json_data["resume"]["personal_info"]["full_name"] == "سارا محمدی"
    assert "graph" in json_data

    r_pdf = client.get(f"/api/chats/{chat_id}/resume-builder/export/pdf", headers=headers_a)
    assert r_pdf.status_code == 200
    assert r_pdf.mimetype == "application/pdf"
    assert r_pdf.data.startswith(b"%PDF-")

    r_docx = client.get(f"/api/chats/{chat_id}/resume-builder/export/docx", headers=headers_a)
    assert r_docx.status_code == 200
    assert "wordprocessingml" in r_docx.mimetype
    assert r_docx.data.startswith(b"PK")  # Valid OOXML zip archive

    # 6. Cross-user isolation
    assert client.get(f"/api/chats/{chat_id}/resume-builder/export/pdf", headers=headers_b).status_code == 404
    assert client.get(f"/api/chats/{chat_id}/resume-builder/export/docx", headers=headers_b).status_code == 404
    assert client.patch(
        f"/api/chats/{chat_id}/resume-builder/data",
        json={"structured_data": edited},
        headers=headers_b,
    ).status_code == 404
