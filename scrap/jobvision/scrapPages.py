import os
import gc
import time
import random
import requests
import psycopg2
from psycopg2.extras import Json
from bs4 import BeautifulSoup

from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ----------------------------
# تنظیمات
# ----------------------------
BASE_DIR = "jobvision"
LINK_FILE = os.path.join(BASE_DIR, "links.txt")
SOURCE_SITE = "jobvision"
BATCH_SIZE = 50
MIN_SLEEP = 2
MAX_SLEEP = 5
LONG_SLEEP_TIME = 45 

EMBEDDING_BASE_URL = "https://embedding.ssl.qom.ac.ir"
EMBEDDING_MODEL = "BAAI/bge-m3"
EMBEDDING_MIN_DELAY = 1.0
DB_URL = "postgresql://postgres:bd2zW3noXMTquJMuh9Jc@remote-fanhab.runflare.com:31050/sekeh-dbiel_db"

last_embedding_request_time = 0

# ----------------------------
# مدیریت دیتابیس با قابلیت وصل مجدد
# ----------------------------
conn = None
cursor = None

def connect_db():
    global conn, cursor
    try:
        if conn:
            cursor.close()
            conn.close()
    except:
        pass
    conn = psycopg2.connect(DB_URL)
    conn.autocommit = False
    cursor = conn.cursor()
    print("✅ اتصال دیتابیس برقرار شد.")

def ensure_connection():
    """بررسی سلامت اتصال و وصل مجدد در صورت نیاز"""
    global conn, cursor
    try:
        if conn is None or conn.closed != 0:
            connect_db()
        else:
            # یک کوئری تست برای اطمینان از زنده بودن کانکشن
            cursor.execute("SELECT 1")
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        print("🔄 اتصال دیتابیس قطع شده بود. در حال تلاش برای وصل مجدد...")
        connect_db()

# ----------------------------
# تنظیمات درایور
# ----------------------------
def create_driver():
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    # جلوگیری از نمایش ارورهای قرمز سلنیوم در کنسول
    options.add_argument("--log-level=3") 
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
    return webdriver.Edge(options=options)

# ----------------------------
# سایر توابع
# ----------------------------
def clean_text(text):
    if not text: return ""
    return " ".join([line.strip() for line in text.split("\n") if line.strip()])

def extract_info_box(soup):
    info_box = {}
    items = soup.select(".job-detail-header ul li")
    for li in items:
        spans = li.find_all("span")
        if len(spans) >= 2:
            info_box[clean_text(spans[0].get_text())] = clean_text(spans[1].get_text())
    return info_box

def get_embedding(text: str):
    global last_embedding_request_time
    now = time.time()
    elapsed = now - last_embedding_request_time
    if elapsed < EMBEDDING_MIN_DELAY: time.sleep(EMBEDDING_MIN_DELAY - elapsed)
    try:
        payload = {"model": EMBEDDING_MODEL, "input": [text[:4000]], "encoding_format": "float"}
        r = requests.post(f"{EMBEDDING_BASE_URL}/v1/embeddings", json=payload, timeout=60)
        r.raise_for_status()
        last_embedding_request_time = time.time()
        return r.json()["data"][0]["embedding"]
    except Exception as e:
        print(f"⚠️ امبدینگ ناموفق: {e}")
        return None

# ----------------------------
# شروع پردازش
# ----------------------------
if not os.path.exists(LINK_FILE):
    print(f"❌ فایل {LINK_FILE} پیدا نشد.")
    exit()

with open(LINK_FILE, "r", encoding="utf-8") as f:
    links = [line.strip() for line in f if line.strip()]

driver = create_driver()
connect_db() # اولین اتصال
failed_links = []
batch_counter = 0

try:
    for index, url in enumerate(links, start=1):
        
        # آزادسازی منابع هر 50 لینک
        if index > 1 and (index - 1) % BATCH_SIZE == 0:
            print(f"\n♻️ Batch {BATCH_SIZE} تکمیل شد. آزادسازی رم و ریست دیتابیس...")
            driver.quit()
            gc.collect()
            connect_db() # ری‌کانکت کامل
            print(f"💤 اسلیپ طولانی ({LONG_SLEEP_TIME} ثانیه)...")
            time.sleep(LONG_SLEEP_TIME)
            driver = create_driver()

        print(f"📌 ({index}/{len(links)}) پردازش: {url}")

        try:
            driver.get(url)
            WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "h1")))
            
            soup = BeautifulSoup(driver.page_source, "html.parser")
            title = clean_text(soup.select_one("h1").get_text()) if soup.select_one("h1") else "N/A"
            company = clean_text(soup.select_one(".job-detail-header a").get_text()) if soup.select_one(".job-detail-header a") else "N/A"
            
            info = extract_info_box(soup)
            loc = info.get("موقعیت مکان", info.get("شهر", ""))
            pay = info.get("حقوق", "")
            
            desc = clean_text(soup.find("div", class_="job-detail").get_text()) if soup.find("div", class_="job-detail") else ""
            
            raw_text = f"شغل: {title}\nشرکت: {company}\nتوضیحات: {desc}"
            embedding = get_embedding(raw_text)

            # --- بخش حساس دیتابیس ---
            ensure_connection() # چک کردن اتصال قبل از تراکنش
            
            cursor.execute(
                """
                INSERT INTO jobs 
                (job_url, source_site, job_title, company_name, paycheck, location, raw_text, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (job_url) DO UPDATE SET
                    job_title = EXCLUDED.job_title,
                    raw_text = EXCLUDED.raw_text,
                    embedding = EXCLUDED.embedding
                """,
                (url, SOURCE_SITE, title, company, pay, loc, raw_text, embedding)
            )
            
            conn.commit() # برای اطمینان، بعد از هر لینک کامیت می‌کنیم یا می‌تونی طبق منطق خودت دسته‌جمعی کنی
            print("✅ ذخیره شد.")

        except Exception as e:
            print(f"❌ خطا در این لینک: {e}")
            failed_links.append(url)
            try:
                if conn and not conn.closed:
                    conn.rollback()
            except:
                pass

        time.sleep(random.uniform(MIN_SLEEP, MAX_SLEEP))

finally:
    driver.quit()
    if conn:
        conn.close()
    if failed_links:
        with open(os.path.join(BASE_DIR, "failed_links_jobvision.txt"), "w", encoding="utf-8") as f:
            for l in failed_links: f.write(l + "\n")
    print("\n🎉 پایان.")
