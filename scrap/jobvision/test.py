from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

EDGE_DRIVER_PATH = r"D:\project\edgedriver_win64\msedgedriver.exe"

options = Options()
# options.add_argument("--headless=new")  # اگر خواستی بدون UI اجرا شود فعال کن
options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
options.add_argument("--ignore-certificate-errors")
options.set_capability("acceptInsecureCerts", True)

driver = webdriver.Edge(options=options)
try:
    url = "https://jobvision.ir/jobs/job-detail/1181793"

    print("⏳ در حال بارگذاری صفحه...")
    driver.get(url)

    # صبر برای لود کامل صفحه (خیلی مهم برای سایت‌های React/Vue)
    WebDriverWait(driver, 30).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )

    # صبر برای لود شدن بخش اصلی آگهی
    job_detail_el = WebDriverWait(driver, 30).until(
        EC.presence_of_element_located((By.CLASS_NAME, "job-detail"))
    )

    print("✅ صفحه کامل لود شد.")

    # ============================
    # گرفتن کل HTML صفحه
    # ============================
    full_html = driver.page_source

    with open("jobvision_full_page.html", "w", encoding="utf-8") as f:
        f.write(full_html)

    print("💾 کل HTML صفحه ذخیره شد → jobvision_full_page.html")

    # ============================
    # گرفتن فقط HTML بخش job-detail
    # ============================
    job_section_html = job_detail_el.get_attribute("outerHTML")

    with open("jobvision_job_detail_section.html", "w", encoding="utf-8") as f:
        f.write(job_section_html)

    print("💾 HTML بخش job-detail ذخیره شد → jobvision_job_detail_section.html")

finally:
    driver.quit()
    print("🚪 مرورگر بسته شد.")