from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

EDGE_DRIVER_PATH = r"D:\project\edgedriver_win64\msedgedriver.exe"

options = Options()
# options.add_argument("--headless=new")  # اگر خواستی بدون باز شدن مرورگر
options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
options.add_argument("--ignore-certificate-errors")
options.add_argument("--allow-insecure-localhost")
options.set_capability("acceptInsecureCerts", True)

service = Service(EDGE_DRIVER_PATH)
driver = webdriver.Edge(service=service, options=options)

try:
    url = "https://jobvision.ir/jobs/job-detail/1181793"

    print("⏳ در حال بارگذاری صفحه...")
    driver.get(url)
    time.sleep(5)  # صبر برای لود JS

    print("🎯 عنوان صفحه:", driver.title)

    # نمایش بخشی از HTML واقعی لود شده
    html = driver.page_source
    print("\n=== چند خط اول page_source ===")
    print(html[:1000])
    print("\n===========================\n")

    # صبر برای لود شدن کامل بخش job-detail
    print("⏳ در حال انتظار برای job-detail ...")
    job_detail_el = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.CLASS_NAME, "job-detail"))
    )
    print("✅ job-detail پیدا شد.")

    # گرفتن HTML این بخش
    job_detail_html = job_detail_el.get_attribute("outerHTML")

    # ساخت یک صفحه HTML تمیز
    output_html = f"""
<!DOCTYPE html>
<html lang="fa">
<head>
    <meta charset="utf-8">
    <title>Job Detail Saved</title>
</head>
<body dir="rtl">
{job_detail_html}
</body>
</html>
"""

    # ذخیره فایل
    output_path = "job_detail_edge.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(output_html)

    print(f"💾 ذخیره شد: {output_path}")

finally:
    driver.quit()
