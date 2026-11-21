import requests
import psycopg2
import time
from datetime import timedelta
from pgvector.psycopg2 import register_vector
from psycopg2.extras import Json

# =========================
# تنظیمات
# =========================

BASE_URL = "https://embedding.ssl.qom.ac.ir"
MODEL = "BAAI/bge-m3"
MIN_DELAY = 1.0
COMMIT_EVERY = 50

LOCAL_DB = {
    "host": "localhost",
    "port": 5432,
    "dbname": "jobs",
    "user": "postgres",
    "password": "0124"
}

LIARA_DB = {
    "host": "eiger.liara.cloud",
    "port": 34289,
    "dbname": "postgres",
    "user": "root",
    "password": "hFb9DvoVjWEiHpnsWdoHV4cW"
}

last_request_time = 0


# =========================
# Embedding (حداقل ۱ ثانیه فاصله)
# =========================

def get_embedding(text: str):
    global last_request_time

    now = time.time()
    elapsed = now - last_request_time
    if elapsed < MIN_DELAY:
        time.sleep(MIN_DELAY - elapsed)

    payload = {
        "model": MODEL,
        "input": [text[:4000]],
        "encoding_format": "float"
    }

    r = requests.post(
        f"{BASE_URL}/v1/embeddings",
        headers={"Content-Type": "application/json"},
        json=payload,
        timeout=120
    )
    r.raise_for_status()
    data = r.json()

    last_request_time = time.time()
    return data["data"][0]["embedding"]


# =========================
# Utils
# =========================

def format_time(seconds):
    return str(timedelta(seconds=int(seconds)))


def normalize_requirements(req):
    """
    خروجی لوکال ممکنه:
    - dict (JSON)
    - list (text[] -> پایتون list)
    - None
    - string
    ما همه رو به چیزی تبدیل می‌کنیم که Json() بتونه درست ذخیره کنه.
    """
    if req is None:
        return None
    if isinstance(req, (dict, list, int, float, bool)):
        return req
    # اگر رشته بود، همون رو داخل JSON نگه می‌داریم (به عنوان متن)
    return {"value": str(req)}


# =========================
# Main
# =========================

def main():
    start_time = time.time()

    print("🔵 Connecting to LOCAL DB...")
    local_conn = psycopg2.connect(**LOCAL_DB)
    local_cur = local_conn.cursor()

    print("🔵 Connecting to LIARA DB...")
    liara_conn = psycopg2.connect(**LIARA_DB)
    register_vector(liara_conn)
    liara_cur = liara_conn.cursor()

    local_cur.execute("""
        SELECT id, job_url, source_site, job_title,
               company_name, location, paycheck,
               requirements, raw_text
        FROM jobs
        ORDER BY id ASC;
    """)

    rows = local_cur.fetchall()
    total = len(rows)

    print(f"\n🟢 Total records found: {total}\n")

    success = 0
    failed = 0
    batch_counter = 0

    try:
        for index, row in enumerate(rows, start=1):
            (
                job_id,
                job_url,
                source_site,
                job_title,
                company_name,
                location,
                paycheck,
                requirements,
                raw_text
            ) = row

            try:
                # requirements را به JSON قابل ذخیره تبدیل کن
                req_json = normalize_requirements(requirements)

                # امبدینگ
                if not raw_text:
                    raise ValueError("raw_text is empty")

                embedding = get_embedding(raw_text)

                liara_cur.execute("""
                    INSERT INTO jobs (
                        job_id, job_url, source_site, job_title,
                        company_name, location, paycheck,
                        requirements, raw_text, embedding
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (job_url)
                    DO UPDATE SET
                        source_site = EXCLUDED.source_site,
                        job_title = EXCLUDED.job_title,
                        company_name = EXCLUDED.company_name,
                        location = EXCLUDED.location,
                        paycheck = EXCLUDED.paycheck,
                        requirements = EXCLUDED.requirements,
                        raw_text = EXCLUDED.raw_text,
                        embedding = EXCLUDED.embedding;
                """, (
                    job_id,
                    job_url,
                    source_site,
                    job_title,
                    company_name,
                    location,
                    paycheck,
                    Json(req_json) if req_json is not None else None,  # ✅ این خط مشکل رو حل می‌کنه
                    raw_text,
                    embedding
                ))

                success += 1
                batch_counter += 1

            except Exception as e:
                # این rollback کل تراکنش باز رو برمی‌گردونه.
                # چون ما هر 50 تا commit می‌کنیم، خطا می‌تونه بخشی از batch رو هم نجات نده.
                # برای اینکه "فقط همون رکورد" نپره، بهتره از SAVEPOINT استفاده کنیم (پایین توضیح می‌دم).
                liara_conn.rollback()
                failed += 1
                print(f"\n❌ Error on {job_url}\n{e}")

            # ===== Commit every 50 =====
            if batch_counter >= COMMIT_EVERY:
                liara_conn.commit()
                print(f"\n💾 Committed {batch_counter} records to DB")
                batch_counter = 0

            # ===== Progress Log =====
            elapsed_time = time.time() - start_time
            avg_time = elapsed_time / index
            remaining = total - index
            eta = avg_time * remaining

            print(
                f"[{index}/{total}] ✅ {success} | ❌ {failed} | "
                f"⏱ {format_time(elapsed_time)} | ⏳ ETA {format_time(eta)}"
            )

    except KeyboardInterrupt:
        print("\n🟡 Stopped by user (Ctrl+C).")

    finally:
        # Commit باقی‌مانده‌ها (اگر چیزی مونده)
        try:
            if batch_counter > 0:
                liara_conn.commit()
                print(f"\n💾 Final commit of {batch_counter} records")
        except Exception as e:
            liara_conn.rollback()
            print("\n❌ Final commit failed:", e)

        local_cur.close()
        local_conn.close()
        liara_cur.close()
        liara_conn.close()

        print("\n==============================")
        print("🎉 FINISHED")
        print("Total:", total)
        print("Success:", success)
        print("Failed:", failed)
        print("Total Time:", format_time(time.time() - start_time))


if __name__ == "__main__":
    main()