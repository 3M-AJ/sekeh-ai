import psycopg2
from psycopg2 import sql

# ----------------------------
# مشخصات دیتابیس
# ----------------------------
host = "cho-oyu.liara.cloud"
port = 30085
user = "root"
password = "ORx0P7O6ARxrxZjwceEpblNs"
database = "postgres"
# ----------------------------
# اتصال به دیتابیس
# ----------------------------
try:
    conn = psycopg2.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database
    )
    conn.autocommit = True
    cursor = conn.cursor()
    print("✅ اتصال موفق به دیتابیس")
except Exception as e:
    print("❌ خطا در اتصال:", e)
    exit()

# ----------------------------
# فعال‌سازی اکستنشن pgvector  <-  (بخش اضافه شده)
# ----------------------------
try:
    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    print("✅ اکستنشن vector با موفقیت فعال شد")
except Exception as e:
    print("❌ خطا در فعال‌سازی اکستنشن:", e)
    # اگر در فعال‌سازی هم خطا وجود داشت، بهتر است ادامه ندهیم
    cursor.close()
    conn.close()
    exit()

# ----------------------------
# ساخت جدول
# ----------------------------
create_table_query = """
CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    company_name TEXT NOT NULL,
    job_url TEXT NOT NULL UNIQUE,
    raw_text TEXT,
    embedding VECTOR(1536)
);
"""
try:
    cursor.execute(create_table_query)
    print("✅ جدول jobs با موفقیت ساخته شد")
except Exception as e:
    print("❌ خطا در ساخت جدول:", e)

# ----------------------------
# بستن اتصال
# ----------------------------
cursor.close()
conn.close()
