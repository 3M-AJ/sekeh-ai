import json
import psycopg2
import requests
from bs4 import BeautifulSoup
import sys # برای خروج از برنامه در صورت عدم اتصال به دیتابیس

# -------------------------------
# 1. تنظیمات دیتابیس (اتصال به دیتابیس اصلی پروژه)
# -------------------------------
DB_CONFIG = {
    "host": "cho-oyu.liara.cloud",
    "port": 30085,
    "user": "root",
    "password": "ORx0P7O6ARxrxZjwceEpblNs",
    "database": "postgres"
}

# -------------------------------
# 2. تابع ساخت خودکار جدول
# -------------------------------
def setup_database():
    """به دیتابیس متصل شده و جدول companies را با ساختار صحیح ایجاد می‌کند."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        
        # این کوئری تمام ستون‌هایی که اسکرپ می‌کنید را شامل می‌شود
        create_table_query = """
        CREATE TABLE IF NOT EXISTS companies (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            activity TEXT,
            members TEXT,
            url TEXT,
            reviews JSONB
        );
        """
        cur.execute(create_table_query)
        print("✅ جدول 'companies' با موفقیت آماده شد.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ خطا در آماده‌سازی دیتابیس: {e}")
        print("برنامه متوقف شد. لطفاً اطلاعات اتصال به دیتابیس را بررسی کنید.")
        sys.exit() # اگر دیتابیس آماده نشود، ادامه نده

# -------------------------------
# 3. اسکرپر (بدون تغییر)
# -------------------------------
def scrape_company_reviews(url: str) -> dict:
    # این تابع شما عالی است و نیازی به تغییر ندارد
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    name_el = soup.select_one(".c-info .c-name")
    company_name = name_el.get_text(strip=True) if name_el else None
    meta_items = soup.select(".c-info .c-metaItem")
    activity = meta_items[0].get_text(strip=True) if len(meta_items) > 0 else None
    members = meta_items[1].get_text(strip=True) if len(meta_items) > 1 else None
    reviews = []
    for section in soup.select("section.c-cardText.o-box"):
        if not section.find("time"):
            continue
        body = section.find("div", class_="c-cardText-body")
        if not body:
            continue
        main_paragraphs, pros, cons = [], [], []
        for p in body.find_all("p"):
            b = p.find("b")
            if b:
                title = b.get_text(strip=True)
                if "مزایا" in title:
                    pros = [span.get_text(strip=True) for span in p.find_all("span", class_="label")]
                    continue
                if "معایب" in title:
                    cons = [span.get_text(strip=True) for span in p.find_all("span", class_="label")]
                    continue
            text = p.get_text(separator="\n", strip=True)
            if text:
                main_paragraphs.append(text)
        if not main_paragraphs and not pros and not cons:
            continue
        main_text = "\n\n".join(main_paragraphs) if main_paragraphs else None
        reviews.append({"text": main_text, "pros": pros, "cons": cons})
    return {
        "company_name": company_name,
        "activity": activity,
        "members": members,
        "reviews": reviews,
    }

# -------------------------------
# 4. تابع ذخیره یا به‌روزرسانی در دیتابیس
# -------------------------------
def save_or_update_db(conn, url, result):
    """رکورد را درج می‌کند و در صورت وجود، آن را آپدیت می‌کند."""
    cur = conn.cursor()
    # استفاده از ON CONFLICT برای مدیریت هوشمندانه رکوردهای تکراری
    insert_query = """
        INSERT INTO companies (name, activity, members, url, reviews)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (name) DO UPDATE SET
            activity = EXCLUDED.activity,
            members = EXCLUDED.members,
            url = EXCLUDED.url,
            reviews = EXCLUDED.reviews;
    """
    try:
        cur.execute(insert_query, (
            result["company_name"],
            result["activity"],
            result["members"],
            url,
            json.dumps(result["reviews"], ensure_ascii=False) # `ensure_ascii=False` برای ذخیره صحیح فارسی
        ))
        conn.commit()
        print(f"✅ رکورد برای شرکت '{result['company_name']}' در دیتابیس ذخیره/آپدیت شد.")
    except Exception as e:
        conn.rollback()
        print(f"❌ خطا در ذخیره رکورد برای {url}: {e}")
    finally:
        cur.close()

# -------------------------------
# 5. اجرای اصلی
# -------------------------------
if __name__ == "__main__":
    # مرحله اول: آماده‌سازی دیتابیس و جدول
    setup_database()

    links_file = "tajrobe/links.txt"
    try:
        with open(links_file, "r", encoding="utf-8") as f:
            urls = [line.strip() for line in f if line.strip()]
        print(f"\n{len(urls)} لینک برای پردازش خوانده شد.")
    except FileNotFoundError:
        print(f"❌ فایل لینک‌ها پیدا نشد: {links_file}")
        sys.exit()

    try:
        conn = psycopg2.connect(**DB_CONFIG)
        print("✅ اتصال به دیتابیس برای پردازش لینک‌ها برقرار شد.\n")
        
        for url in urls:
            try:
                print(f"🔍 در حال اسکرپ: {url}")
                result = scrape_company_reviews(url)

                if not result.get("company_name"):
                    print(f"⚠️ نام شرکت در این لینک یافت نشد. رد می‌شویم: {url}")
                    continue

                # ذخیره در دیتابیس
                save_or_update_db(conn, url, result)

                # ذخیره در فایل TXT (بدون تغییر)
                txt_output = f"scrap/tajrobe/{result['company_name'].replace('/', '_')}.txt"
                with open(txt_output, "w", encoding="utf-8") as f:
                    f.write(f"نام شرکت: {result.get('company_name')}\n")
                    f.write(f"لینک: {url}\n")
                    f.write(f"نظرات: {json.dumps(result['reviews'], indent=2, ensure_ascii=False)}\n")
                print(f"📁 فایل متنی ذخیره شد: {txt_output}\n")

            except requests.exceptions.RequestException as e:
                print(f"❌ خطا در دسترسی به لینک {url}: {e}\n")
            except Exception as e:
                print(f"❌ خطای پیش‌بینی‌نشده در پردازش {url}: {e}\n")

    except Exception as e:
        print(f"❌ خطا در اتصال به دیتابیس در حین پردازش: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()
            print("🔗 اتصال به دیتابیس بسته شد.")

    print("\n🎉 تمام لینک‌ها پردازش شدند.")
