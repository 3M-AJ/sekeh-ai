import os
import tempfile

from sqlalchemy import create_engine, inspect, text

from chat_api.extensions import db
from chat_api.models import Job
from migrate import run_migrations


def test_explore_requires_authentication(client):
    res = client.get("/api/jobs/explore")
    assert res.status_code == 401


def test_explore_newest_pagination_search_and_bookmarks(
    client, create_user_and_headers, seed_jobs, deterministic_providers
):
    _, headers_a = create_user_and_headers("explorer_a")
    _, headers_b = create_user_and_headers("explorer_b")
    job_ids = seed_jobs(4)

    # User A bookmarks the first seeded job
    toggle_res = client.post(
        "/api/bookmarks/toggle",
        json={"job_url": "https://jobs.example.com/1", "job_title": "آبدارچی اداری"},
        headers=headers_a,
    )
    assert toggle_res.status_code == 201

    # Page 1 (per_page=2): newest first -> job_ids[3], job_ids[2]
    r1 = client.get("/api/jobs/explore?sort=newest&page=1&per_page=2", headers=headers_a)
    assert r1.status_code == 200
    d1 = r1.get_json()["data"]
    assert d1["sort"] == "newest"
    assert d1["total"] == 4
    assert d1["pages"] == 2
    assert d1["has_more"] is True
    assert [j["job_id"] for j in d1["jobs"]] == [job_ids[3], job_ids[2]]
    assert all(j["match_percent"] is None for j in d1["jobs"])
    assert all(j["rank_basis"] is None for j in d1["jobs"])

    # Page 2: job_ids[1], job_ids[0] (bookmarked for user A, not for user B)
    r2 = client.get("/api/jobs/explore?sort=newest&page=2&per_page=2", headers=headers_a)
    assert r2.status_code == 200
    d2 = r2.get_json()["data"]
    assert d2["has_more"] is False
    assert [j["job_id"] for j in d2["jobs"]] == [job_ids[1], job_ids[0]]
    assert d2["jobs"][1]["bookmarked"] is True
    assert d2["jobs"][1]["company_reviews"] == {"rating": 4.3, "count": 18}

    # Other user does not see user A's bookmark
    r2_b = client.get("/api/jobs/explore?sort=newest&page=2&per_page=2", headers=headers_b)
    assert r2_b.status_code == 200
    assert r2_b.get_json()["data"]["jobs"][1]["bookmarked"] is False

    # Search filter works in newest mode
    r_q = client.get("/api/jobs/explore?sort=newest&q=پایتون", headers=headers_a)
    assert r_q.status_code == 200
    dq = r_q.get_json()["data"]
    assert dq["total"] == 1
    assert dq["jobs"][0]["job_title"] == "توسعه‌دهنده پایتون"

    # Zero embedding API calls in newest mode
    assert deterministic_providers["calls"]["embed"] == []


def test_explore_resume_match_ranking_caching_and_invalidation(
    client, create_user_and_headers, seed_jobs, deterministic_providers
):
    _, headers_a = create_user_and_headers("matcher_a")
    _, headers_b = create_user_and_headers("matcher_b")
    seed_jobs(4)

    # Create a Python developer resume (includes contact PII to test redaction)
    res_py = client.post(
        "/api/resumes",
        json={
            "title": "رزومه بک‌اند پایتون",
            "content": "۴ سال سابقه توسعه سرویس‌های بک‌اند با پایتون و فلسک. موبایل: 09123456789 ایمیل: dev@example.com",
        },
        headers=headers_a,
    )
    assert res_py.status_code == 201
    py_resume_id = res_py.get_json()["data"]["id"]

    # Create a Pantry resume for switching comparison
    res_pantry = client.post(
        "/api/resumes",
        json={
            "title": "رزومه آبدارچی",
            "content": "۳ سال سابقه پذیرایی جلسات اداری، نظافت آشپزخانه و تدارکات شرکت.",
        },
        headers=headers_a,
    )
    assert res_pantry.status_code == 201
    pantry_resume_id = res_pantry.get_json()["data"]["id"]

    # Page 1 with Python resume -> Python job must rank #1 with 100%
    r1 = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={py_resume_id}&page=1&per_page=2",
        headers=headers_a,
    )
    assert r1.status_code == 200
    d1 = r1.get_json()["data"]
    assert d1["sort"] == "resume_match"
    assert d1["total"] == 4
    assert d1["has_more"] is True
    assert d1["resume"] == {"id": py_resume_id, "title": "رزومه بک‌اند پایتون"}
    assert d1["jobs"][0]["job_title"] == "توسعه‌دهنده پایتون"
    assert d1["jobs"][0]["match_percent"] == 100
    assert d1["jobs"][0]["rank_basis"] == "resume_match"
    assert d1["jobs"][0]["match_percent"] >= d1["jobs"][1]["match_percent"]

    # PII must have been scrubbed before embedding call
    assert len(deterministic_providers["calls"]["embed"]) == 1
    assert "09123456789" not in deterministic_providers["calls"]["embed"][0]
    assert "dev@example.com" not in deterministic_providers["calls"]["embed"][0]

    # Page 2 must reuse cached resume embedding -> ZERO new embedding calls
    r2 = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={py_resume_id}&page=2&per_page=2",
        headers=headers_a,
    )
    assert r2.status_code == 200
    d2 = r2.get_json()["data"]
    assert d2["has_more"] is False
    assert len(d2["jobs"]) == 2
    assert len(deterministic_providers["calls"]["embed"]) == 1
    # Scores across page 1 -> page 2 stay monotonically non-increasing
    all_scores = [j["match_percent"] for j in d1["jobs"]] + [
        j["match_percent"] for j in d2["jobs"]
    ]
    assert all_scores == sorted(all_scores, reverse=True)

    # Switching to Pantry resume ranks آبدارچی اداری #1
    r_pantry = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={pantry_resume_id}&page=1&per_page=4",
        headers=headers_a,
    )
    assert r_pantry.status_code == 200
    dp = r_pantry.get_json()["data"]
    assert dp["jobs"][0]["job_title"] == "آبدارچی اداری"
    assert dp["jobs"][0]["match_percent"] == 100
    assert len(deterministic_providers["calls"]["embed"]) == 2

    # Updating the Python resume content invalidates its cached embedding
    upd = client.put(
        f"/api/resumes/{py_resume_id}",
        json={
            "title": "رزومه آبدارچی جدید",
            "content": "۵ سال سابقه پذیرایی جلسات و مدیریت آشپزخانه اداری در تهران",
        },
        headers=headers_a,
    )
    assert upd.status_code == 200

    r_after_upd = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={py_resume_id}&page=1&per_page=4",
        headers=headers_a,
    )
    assert r_after_upd.status_code == 200
    assert r_after_upd.get_json()["data"]["jobs"][0]["job_title"] == "آبدارچی اداری"
    assert len(deterministic_providers["calls"]["embed"]) == 3

    # Ownership check: user B cannot use user A's resume_id
    r_other = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={py_resume_id}",
        headers=headers_b,
    )
    assert r_other.status_code == 404
    assert r_other.get_json()["errorKey"] == "resume.notFound"


def test_explore_validation_degraded_and_embedding_errors(
    app, client, create_user_and_headers, seed_jobs, deterministic_providers
):
    _, headers = create_user_and_headers("edge_user")

    # Invalid sort option
    r_bad_sort = client.get("/api/jobs/explore?sort=random_invalid", headers=headers)
    assert r_bad_sort.status_code == 400
    assert r_bad_sort.get_json()["errorKey"] == "validation.invalidSort"

    # Invalid pagination
    r_bad_page = client.get("/api/jobs/explore?page=abc", headers=headers)
    assert r_bad_page.status_code == 400
    assert r_bad_page.get_json()["errorKey"] == "validation.invalidPagination"

    # Missing / invalid resume_id in resume_match mode
    for qs in (
        "sort=resume_match",
        "sort=resume_match&resume_id=0",
        "sort=resume_match&resume_id=abc",
    ):
        r_bad_rid = client.get(f"/api/jobs/explore?{qs}", headers=headers)
        assert r_bad_rid.status_code == 400
        assert r_bad_rid.get_json()["errorKey"] == "validation.invalidResumeId"

    # Unusable (too short) resume content
    short_rid = client.post(
        "/api/resumes",
        json={"title": "کوتاه", "content": "سلام"},
        headers=headers,
    ).get_json()["data"]["id"]
    r_short = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={short_rid}",
        headers=headers,
    )
    assert r_short.status_code == 400
    assert r_short.get_json()["errorKey"] == "jobsearch.unusableResume"

    # Valid resume
    valid_rid = client.post(
        "/api/resumes",
        json={
            "title": "رزومه پایتون",
            "content": "۳ سال تجربه توسعه وب با پایتون، فلسک و پستگرس در تهران",
        },
        headers=headers,
    ).get_json()["data"]["id"]

    # Add an unembedded job ONLY -> degraded=True, unscored_count=1, no fake 0% cards
    with app.app_context():
        db.session.add(
            Job(
                job_url="https://jobs.example.com/no-emb",
                source_site="Jobinja",
                job_title="کارشناس فروش بدون امبدینگ",
                company_name="شرکت تست",
                raw_text="توضیحات آگهی بدون بردار امبدینگ",
                embedding=None,
            )
        )
        db.session.commit()

    r_deg = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={valid_rid}",
        headers=headers,
    )
    assert r_deg.status_code == 200
    deg = r_deg.get_json()["data"]
    assert deg["jobs"] == []
    assert deg["total"] == 0
    assert deg["unscored_count"] == 1
    assert deg["degraded"] is True

    # Seed embedded jobs -> unembedded job excluded & reported in unscored_count
    seed_jobs(2)
    r_mix = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={valid_rid}",
        headers=headers,
    )
    assert r_mix.status_code == 200
    mix = r_mix.get_json()["data"]
    assert mix["total"] == 2
    assert mix["unscored_count"] == 1
    assert mix["degraded"] is False

    # Embedding provider outage on a fresh (uncached) resume -> 503
    fresh_rid = client.post(
        "/api/resumes",
        json={
            "title": "رزومه جدید",
            "content": "مهندس نرم‌افزار با تجربه کار با داکر، پایتون و لینوکس",
        },
        headers=headers,
    ).get_json()["data"]["id"]

    deterministic_providers["state"]["embed_fail"] = True
    r_fail = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={fresh_rid}",
        headers=headers,
    )
    assert r_fail.status_code == 503
    assert r_fail.get_json()["errorKey"] == "jobsearch.embeddingUnavailable"

    deterministic_providers["state"]["embed_fail"] = False
    deterministic_providers["state"]["embed_bad_dim"] = True
    r_bad_dim = client.get(
        f"/api/jobs/explore?sort=resume_match&resume_id={fresh_rid}",
        headers=headers,
    )
    assert r_bad_dim.status_code == 503
    assert r_bad_dim.get_json()["errorKey"] == "jobsearch.embeddingInvalid"


def test_migration_006_adds_resume_embedding_columns_idempotently():
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    url = f"sqlite:///{path}"
    try:
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE resumes (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, title VARCHAR(120), content TEXT)"
                )
            )
        engine.dispose()

        applied = run_migrations(url)
        assert "006_resume_embeddings" in applied
        assert run_migrations(url) == []

        engine = create_engine(url)
        with engine.connect() as conn:
            cols = {col["name"] for col in inspect(conn).get_columns("resumes")}
            assert {"embedding", "embedding_content_hash"}.issubset(cols)
        engine.dispose()
    finally:
        if os.path.exists(path):
            os.remove(path)
