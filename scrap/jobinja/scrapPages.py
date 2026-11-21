import os
import time
import random
import requests
from bs4 import BeautifulSoup
import psycopg2
from psycopg2.extras import Json

# ----------------------------
# تنظیمات اسکریپت
# ----------------------------
LINK_FILE = r"D:\project\scrap\jobinja\link.txt"
LAST_PROCESSED_FILE = r"D:\project\scrap\jobinja\last_processed.txt"
SOURCE_SITE = "jobinja"

MIN_SLEEP = 2
MAX_SLEEP = 5

# هر چندتا درخواست یک وقفه‌ی بلند بگذار
LONG_BREAK_EVERY = 50
LONG_BREAK_MIN = 60
LONG_BREAK_MAX = 120

MAX_RETRY = 5
TIMEOUT = 25

DEBUG_DIR = "debug_pages"
os.makedirs(DEBUG_DIR, exist_ok=True)

# کلاس اصلی صفحه آگهی
JOBVIEW_CLASS = "c-jobView o-box o-box--padded u-marginBottom40"

# ----------------------------
# تنظیمات امبدینگ
# ----------------------------
EMBEDDING_BASE_URL = "https://embedding.ssl.qom.ac.ir"
EMBEDDING_MODEL = "BAAI/bge-m3"
EMBEDDING_MIN_DELAY = 1.0

last_embedding_request_time = 0

# ----------------------------
# تنظیمات اتصال دیتابیس
# ----------------------------
DATABASE_URL = "postgresql://postgres:sDksZ3JawUNFLj9ts4nh@remote-fanhab.runflare.com:32634/sekehdbvzu_db"
RECONNECT_EVERY = 50

# متغیرهای اتصال سراسری
conn = None
cursor = None


# ----------------------------
# تمیز کردن متن
# ----------------------------
def clean_text(text: str) -> str:
    if not text:
        return ""
    lines = text.split("\n")
    cleaned = [line.strip() for line in lines if line.strip()]
    return " ".join(cleaned)


def pick_from_info_box(info_box, keys):
    for k in keys:
        if k in info_box and info_box[k]:
            return info_box[k]
    return ""


def clean_url(url: str) -> str:
    return url.split("?")[0].strip()


def is_challenge_page(html: str) -> bool:
    """
    تشخیص «واقعاً چالش/بلاک/ارور» با علائم بسیار قطعی.
    """
    if not html:
        return True

    low = html.lower()

    signals = [
        'class="error-section',
        "error-section--waiting",
        "//#domain#/",
        "attention required",
        "verify you are human",
        "cf-chl",            # Cloudflare challenge
        "cf-error",
        "please enable javascript",
        "access denied",
    ]
    return any(s in low for s in signals)


def save_debug(html: str, index: int, url: str, note: str):
    safe_note = note.replace(" ", "_")
    path = os.path.join(DEBUG_DIR, f"debug_{index}_{safe_note}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"<!-- URL: {url} -->\n")
        f.write(html or "")
    print(f"🧾 debug saved: {path}")


def looks_like_job_page(html: str) -> bool:
    """
    معیار طلایی: اگر همان سکشنی که برای استخراج نیاز داری در HTML هست،
    پس صفحه واقعیه.
    """
    return (JOBVIEW_CLASS in (html or ""))


# ----------------------------
# امبدینگ
# ----------------------------
def get_embedding(text: str):
    """
    دریافت امبدینگ از سرویس با حداقل تاخیر ۱ ثانیه
    """
    global last_embedding_request_time

    now = time.time()
    elapsed = now - last_embedding_request_time
    if elapsed < EMBEDDING_MIN_DELAY:
        time.sleep(EMBEDDING_MIN_DELAY - elapsed)

    try:
        payload = {
            "model": EMBEDDING_MODEL,
            "input": [text[:4000]],
            "encoding_format": "float"
        }

        r = requests.post(
            f"{EMBEDDING_BASE_URL}/v1/embeddings",
            headers={"Content-Type": "application/json"},
            json=payload,
            timeout=120
        )
        r.raise_for_status()
        data = r.json()

        last_embedding_request_time = time.time()
        return data["data"][0]["embedding"]

    except Exception as e:
        print(f"⚠️ خطا در امبدینگ: {e}")
        return None


def normalize_requirements(req):
    """
    تبدیل requirements به فرمت JSON-سازگار
    """
    if req is None:
        return None
    if isinstance(req, (dict, list, int, float, bool)):
        return req
    return {"value": str(req)}


# ----------------------------
# Session پایدار
# ----------------------------
session = requests.Session()
session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://jobinja.ir/",
    "Connection": "keep-alive",
})


# ----------------------------
# مدیریت اتصال به دیتابیس
# ----------------------------
def connect_db():
    global conn, cursor
    for attempt in range(1, 6):
        try:
            # بستن ایمن اتصالات قبلی در صورت وجود
            try:
                if cursor:
                    cursor.close()
            except Exception:
                pass
            try:
                if conn:
                    conn.close()
            except Exception:
                pass

            # تنظیم Keep-Alive برای جلوگیری از قطع ارتباط فایروال یا سرور دیتابیس
            conn_args = {
                "dsn": DATABASE_URL,
                "keepalives": 1,
                "keepalives_idle": 30,
                "keepalives_interval": 10,
                "keepalives_count": 5
            }
            conn = psycopg2.connect(**conn_args)
            conn.autocommit = False
            cursor = conn.cursor()
            print("✅ با موفقیت به دیتابیس متصل شد.")
            return
        except Exception as e:
            wait_time = attempt * 5
            print(f"❌ خطا در اتصال به دیتابیس (تلاش {attempt}/5): {e}. تلاش مجدد در {wait_time} ثانیه...")
            time.sleep(wait_time)
    raise Exception("عدم موفقیت در برقراری ارتباط با دیتابیس پس از چندین تلاش.")


def check_and_reconnect():
    """
    بررسی زنده بودن اتصال و تلاش برای اتصال مجدد در صورت نیاز
    """
    global conn, cursor
    if conn is None or cursor is None:
        print("🔌 اتصال وجود ندارد. تلاش برای اتصال مجدد...")
        connect_db()
        return

    try:
        # با اجرای یک کوئری ساده وضعیت را چک می‌کنیم
        cursor.execute("SELECT 1;")
    except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
        print(f"⚠️ اتصال دیتابیس قطع شده است ({e}). تلاش برای برقراری مجدد ارتباط...")
        connect_db()


def execute_query_with_retry(query, params=None):
    """
    اجرای کوئری دیتابیس با پشتیبانی از Reconnect و بازسازی Cursor در صورت قطعی
    """
    global cursor
    for attempt in range(1, 4):
        try:
            check_and_reconnect()
            cursor.execute(query, params)
            return
        except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
            print(f"⚠️ خطای اجرای دستور دیتابیس (تلاش {attempt}/3): {e}. تلاش مجدد...")
            # ملزم کردن تابع بعدی به اتصال مجدد کامل با ریست کردن اتصالات
            connect_db()
        except Exception as e:
            # در صورت بروز خطاهای ساختاری یا دیگر خطاها بلافاصله خطا صادر شود
            raise e
    raise Exception("ناموفق بودن اجرای کوئری پس از ۳ بار تلاش به علت قطعی مکرر دیتابیس.")


def commit_with_retry():
    """
    عملیات Commit به همراه منطق بازسازی اتصال در صورت قطعی
    """
    global conn
    for attempt in range(1, 4):
        try:
            check_and_reconnect()
            conn.commit()
            return
        except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
            print(f"⚠️ خطای عملیات Commit (تلاش {attempt}/3): {e}. تلاش برای بازیابی اتصال...")
            connect_db()
        except Exception as e:
            raise e
    raise Exception("عدم امکان ثبت تغییرات (Commit) در دیتابیس پس از تلاش‌های مکرر.")


# ----------------------------
# مدیریت وضعیت آخرین لینک
# ----------------------------
def get_last_processed_index() -> int:
    """
    بررسی آخرین خط پردازش شده از فایل وضعیت
    """
    if os.path.exists(LAST_PROCESSED_FILE):
        try:
            with open(LAST_PROCESSED_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    return int(content)
        except Exception as e:
            print(f"⚠️ خطا در خواندن آخرین موقعیت پردازش شده: {e}")
    return 0


def update_last_processed_index(index: int):
    """
    ذخیره آخرین ایندکس پردازش شده
    """
    try:
        with open(LAST_PROCESSED_FILE, "w", encoding="utf-8") as f:
            f.write(str(index))
    except Exception as e:
        print(f"⚠️ خطا در بروزرسانی آخرین موقعیت پردازش شده: {e}")


# ----------------------------
# خواندن لینک‌ها
# ----------------------------
with open(LINK_FILE, "r", encoding="utf-8") as f:
    links = [line.strip() for line in f if line.strip()]

print(f"🔎 تعداد کل لینک‌ها: {len(links)}")

# ادامه کار از آخرین نقطه پردازش شده
start_index = get_last_processed_index()
if start_index > 0:
    print(f"🔄 ادامه پردازش لینک‌ها از خط {start_index + 1}...")

failed_links = []

# ----------------------------
# fetch با retry + backoff
# ----------------------------
def fetch_html(url: str, index: int):
    """
    returns: (response_text, final_url) or (None, None)
    """
    for attempt in range(1, MAX_RETRY + 1):
        try:
            r = session.get(url, timeout=TIMEOUT, allow_redirects=True)
            code = r.status_code

            # 404 را retry نکن
            if code == 404:
                print("🗑️ 404 not found (skipping, no retry)")
                return None, None

            if code != 200:
                print(f"⚠️ status={code} attempt={attempt}/{MAX_RETRY}")
                sleep_retry = min(15 * attempt, 120) + random.uniform(2, 10)
                time.sleep(sleep_retry)
                continue

            html = r.text or ""

            # ✅ اولویت 1: اگر صفحه‌ی واقعی آگهی است
            if looks_like_job_page(html):
                return html, r.url

            # ✅ اولویت 2: اگر واقعاً چالش/ارور است
            if is_challenge_page(html):
                print(f"🧱 challenge page detected (len={len(html)}) attempt={attempt}/{MAX_RETRY}")
                save_debug(html, index, url, f"challenge_attempt{attempt}")
                sleep_retry = min(60 * attempt, 300) + random.uniform(10, 30)
                time.sleep(sleep_retry)
                continue

            # ✅ نه job page است، نه challenge: ساختار ناشناخته
            print(f"⚠️ unknown page structure (len={len(html)}) attempt={attempt}/{MAX_RETRY}")
            save_debug(html, index, url, f"unknown_attempt{attempt}")
            sleep_retry = min(20 * attempt, 120) + random.uniform(5, 15)
            time.sleep(sleep_retry)

        except Exception as e:
            print(f"⚠️ attempt {attempt}/{MAX_RETRY} failed: {e}")
            sleep_retry = min(15 * attempt, 120) + random.uniform(2, 10)
            time.sleep(sleep_retry)

    return None, None


# ----------------------------
# اسکریپت و امبدینگ
# ----------------------------
connect_db()
batch_counter = 0
BATCH_SIZE = 10
reconnect_counter = 0

# حلقه پردازش لینک‌ها با پرش از موارد از قبل پردازش‌شده
for index, raw_url in enumerate(links, start=1):
    if index <= start_index:
        continue

    # اتصال مجدد هر 50 لینک به منظور تمیزکاری منابع و پایداری
    if reconnect_counter >= RECONNECT_EVERY:
        try:
            if batch_counter > 0:
                commit_with_retry()
                print(f"💾 {batch_counter} رکورد باقی‌مانده commit شد")
                batch_counter = 0
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            print(f"❌ Commit ناموفق: {e}")
            batch_counter = 0

        print("🔌 قطع و وصل دوره‌ای اتصال دیتابیس...")
        connect_db()
        reconnect_counter = 0
        print(f"✨ اتصال دوباره برقرار شد")

    url = clean_url(raw_url)

    print(f"\n📌 ({index}/{len(links)}) {url}")

    html, final_url = fetch_html(url, index)
    if not html:
        failed_links.append(raw_url)
        reconnect_counter += 1
        update_last_processed_index(index)
        continue

    soup = BeautifulSoup(html, "html.parser")

    section = soup.find("section", class_=JOBVIEW_CLASS)
    if not section:
        print("❌ سکشن پیدا نشد (اما HTML گرفته شد)")
        save_debug(html, index, url, "section_not_found")
        failed_links.append(raw_url)
        reconnect_counter += 1
        update_last_processed_index(index)
        continue

    # ----------------------------
    # استخراج
    # ----------------------------
    title_tag = section.select_one(".c-jobView__titleText h1")
    title = clean_text(title_tag.get_text()) if title_tag else ""

    company_name_tag = soup.select_one("h2.c-companyHeader__name")
    company_name = clean_text(company_name_tag.get_text()) if company_name_tag else ""

    info_box = {}
    for li in section.select("ul.c-jobView__firstInfoBox li.c-infoBox__item"):
        label = li.select_one("h4.c-infoBox__itemTitle")
        value = li.select_one(".tags .black")
        if label and value:
            info_box[clean_text(label.get_text())] = clean_text(value.get_text())

    location = pick_from_info_box(info_box, ["مکان", "محل کار", "شهر", "موقعیت مکانی"])
    paycheck = pick_from_info_box(info_box, ["حقوق", "حقوق ماهانه", "دستمزد"])

    desc_tag = section.select_one(".o-box__text.s-jobDesc")
    desc = clean_text(desc_tag.get_text("\n", strip=True)) if desc_tag else ""

    skills = []
    skills_section = section.find("h4", string="مهارت‌های مورد نیاز")
    if skills_section:
        next_div = skills_section.find_next("div")
        if next_div:
            skill_spans = next_div.find_all("span", class_="black")
            skills = [clean_text(s.get_text()) for s in skill_spans]

    # ----------------------------
    # raw_text
    # ----------------------------
    raw_text = f"""نام شرکت: {company_name}
عنوان شغل: {title}

اطلاعات کلی:
"""
    for k, v in info_box.items():
        raw_text += f"  - {k}: {v}\n"

    raw_text += f"""
شرح موقعیت شغلی:
{desc}

مهارت‌های مورد نیاز:
"""
    for s in skills:
        raw_text += f"  - {s}\n"

    # ----------------------------
    # امبدینگ (بلافاصله)
    # ----------------------------
    print("🔄 درحال محاسبه امبدینگ...")
    embedding = get_embedding(raw_text)
    if embedding is None:
        print("⚠️ امبدینگ ناموفق، رکورد بدون امبدینگ ذخیره می‌شود")

    # ----------------------------
    # ذخیره DB
    # ----------------------------
    try:
        req_json = normalize_requirements(skills)
        
        insert_query = """
            INSERT INTO jobs 
            (job_url, source_site, job_title, company_name, 
             requirements, paycheck, location, raw_text, embedding)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (job_url) DO UPDATE SET
                source_site = EXCLUDED.source_site,
                job_title = EXCLUDED.job_title,
                company_name = EXCLUDED.company_name,
                requirements = EXCLUDED.requirements,
                paycheck = EXCLUDED.paycheck,
                location = EXCLUDED.location,
                raw_text = EXCLUDED.raw_text,
                embedding = EXCLUDED.embedding
        """
        
        params = (
            url,
            SOURCE_SITE,
            title,
            company_name,
            Json(req_json) if req_json is not None else None,
            paycheck,
            location,
            raw_text,
            embedding
        )
        
        execute_query_with_retry(insert_query, params)
        print("✅ ذخیره شد")
        batch_counter += 1
        reconnect_counter += 1

    except Exception as e:
        print(f"❌ خطا در DB: {e}")
        failed_links.append(raw_url)
        reconnect_counter += 1

    # بروزرسانی آخرین موقعیت پردازش شده در دیسک
    update_last_processed_index(index)

    # ----------------------------
    # Batch Commit
    # ----------------------------
    if batch_counter >= BATCH_SIZE:
        try:
            commit_with_retry()
            print(f"💾 {batch_counter} رکورد commit شد")
            batch_counter = 0
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            print(f"❌ Commit ناموفق: {e}")
            batch_counter = 0

    # ----------------------------
    # استراحت‌ها
    # ----------------------------
    if index % LONG_BREAK_EVERY == 0:
        long_sleep = random.uniform(LONG_BREAK_MIN, LONG_BREAK_MAX)
        print(f"⏸ long break {long_sleep:.1f} sec (every {LONG_BREAK_EVERY})")
        
        # بعد از استراحت طولانی احتمال بسته شدن اتصال زیاد است، لذا اتصال مجدد انجام می‌شود
        print("🔌 برقراری اتصال مجدد بعد از استراحت طولانی...")
        connect_db()
        
        time.sleep(long_sleep)

    sleep_time = random.uniform(MIN_SLEEP, MAX_SLEEP)
    print(f"⏳ sleep {sleep_time:.2f} sec")
    time.sleep(sleep_time)


# ----------------------------
# Final Commit
# ----------------------------
if batch_counter > 0:
    try:
        commit_with_retry()
        print(f"💾 {batch_counter} رکورد باقی‌مانده commit شد")
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        print(f"❌ Final commit ناموفق: {e}")

# ----------------------------
# ذخیره لینک‌های fail شده
# ----------------------------
if failed_links:
    with open("failed_links.txt", "w", encoding="utf-8") as f:
        for l in failed_links:
            f.write(l + "\n")

print("\n🎉 پردازش کامل شد")
print(f"❌ تعداد خطاها: {len(failed_links)}")

# بستن نهایی اتصالات
try:
    if cursor:
        cursor.close()
except Exception:
    pass
try:
    if conn:
        conn.close()
except Exception:
    pass
