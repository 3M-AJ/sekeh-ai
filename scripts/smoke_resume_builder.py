#!/usr/bin/env python3
"""
End-to-end HTTP smoke test for the Sekkeh Resume Builder API (/api/resume-builder/*).

Usage:
    python scripts/smoke_resume_builder.py --base-url http://127.0.0.1:5000 --token <JWT_ACCESS_TOKEN>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import requests


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test Resume Builder endpoints")
    parser.add_argument("--base-url", default="http://127.0.0.1:5000", help="Backend base URL")
    parser.add_argument("--token", required=True, help="JWT Bearer access token")
    parser.add_argument("--out-dir", default=".", help="Directory to save exported JSON and PDF")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    headers = {
        "Authorization": f"Bearer {args.token}",
        "Content-Type": "application/json",
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1) Creating session...")
    r_create = requests.post(
        f"{base}/api/resume-builder/sessions",
        headers=headers,
        json={
            "raw_text": (
                "من علی احمدی هستم، ساکن تهران. ایمیل من ali@example.com است. "
                "۳ سال به عنوان توسعه‌دهنده بک‌اند پایتون در شرکت نمونه کار کرده‌ام."
            )
        },
        timeout=180,
    )
    r_create.raise_for_status()
    session_data = r_create.json()["data"]
    session_id = session_data["session_id"]
    print(f"   session_id={session_id}, score={session_data['coverage_score']}%, next_q={session_data['next_question']}")

    answers = [
        "کارشناسی مهندسی کامپیوتر از دانشگاه تهران دارم و دروس ساختمان داده و پایگاه داده را گذرانده‌ام.",
        "در Python، Flask و PostgreSQL سطح پیشرفته دارم و از Docker و Git استفاده می‌کنم.",
        "مسئول طراحی APIهای REST و بهینه‌سازی کوئری‌ها بودم و زمان پاسخ‌دهی را ۴۰ درصد کاهش دادم.",
    ]

    for idx, ans in enumerate(answers, start=1):
        print(f"2.{idx}) Submitting answer #{idx}...")
        r_ans = requests.post(
            f"{base}/api/resume-builder/sessions/{session_id}/answers",
            headers=headers,
            json={"answer": ans},
            timeout=180,
        )
        r_ans.raise_for_status()
        s_state = r_ans.json()["data"]
        print(f"   version={s_state['version']}, score={s_state['coverage_score']}%, next_q={s_state['next_question']}")

    print("3) Restoring session state via GET...")
    r_get = requests.get(
        f"{base}/api/resume-builder/sessions/{session_id}",
        headers={"Authorization": f"Bearer {args.token}"},
        timeout=30,
    )
    r_get.raise_for_status()

    print("4) Finalizing session into My Resumes...")
    r_fin = requests.post(
        f"{base}/api/resume-builder/sessions/{session_id}/finalize",
        headers=headers,
        json={"title": "رزومه علی احمدی — بک‌اند پایتون"},
        timeout=30,
    )
    r_fin.raise_for_status()
    saved_resume = r_fin.json()["data"]["resume"]
    print(f"   Saved resume id={saved_resume['id']}, title={saved_resume['title']}")

    print("5) Downloading JSON export...")
    r_json = requests.get(
        f"{base}/api/resume-builder/sessions/{session_id}/export/json",
        headers={"Authorization": f"Bearer {args.token}"},
        timeout=30,
    )
    r_json.raise_for_status()
    json_path = out_dir / f"resume-{session_id}.json"
    json_path.write_text(
        json.dumps(r_json.json()["data"], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"   Saved JSON -> {json_path}")

    print("6) Downloading PDF export...")
    r_pdf = requests.get(
        f"{base}/api/resume-builder/sessions/{session_id}/export/pdf",
        headers={"Authorization": f"Bearer {args.token}"},
        timeout=30,
    )
    r_pdf.raise_for_status()
    pdf_path = out_dir / f"resume-{session_id}.pdf"
    pdf_path.write_bytes(r_pdf.content)
    print(f"   Saved PDF ({len(r_pdf.content)} bytes) -> {pdf_path}")

    print("Smoke test completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
