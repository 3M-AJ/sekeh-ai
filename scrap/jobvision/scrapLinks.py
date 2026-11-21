import re
import requests
import xml.etree.ElementTree as ET

SITEMAP_URL = "https://jobvision.ir/sitemap/jobposts.xml"
DETAIL_API = "https://candidateapi.jobvision.ir/api/v1/JobPost/Detail"
BASE_URL = "https://jobvision.ir"

# چیزهایی که می‌خوای بر اساسشون کتگوری «برنامه‌نویس / دولوپر» رو تشخیص بدی
TARGET_CATEGORY_KEYWORDS_FA = ["توسعه نرم افزار", "برنامه نویسی"]
TARGET_CATEGORY_KEYWORDS_EN = ["Developer", "Software Development"]

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# ۱) گرفتن سایت‌مپ
print("در حال دانلود سایت‌مپ...")
resp = requests.get(SITEMAP_URL, headers=headers)
resp.raise_for_status()

ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
root = ET.fromstring(resp.content)

job_urls = [loc.text for loc in root.findall(".//sm:url/sm:loc", ns)]
print("تعداد کل آگهی‌ها در سایت‌مپ:", len(job_urls))

# ۲) استخراج jobPostId از URLها
job_ids = set()

job_id_pattern = re.compile(r"/(\d+)")
for url in job_urls:
    m = job_id_pattern.search(url)
    if m:
        job_ids.add(int(m.group(1)))

print("تعداد jobPostId یکتا:", len(job_ids))

selected_links = []

# ⚠ برای تست اولیه، می‌تونی فقط روی چند تا اجرا کنی:
# job_ids_to_process = list(job_ids)[:1000]  # فقط ۲۰۰ تا اول
job_ids_to_process = list(job_ids)  # کلش

for idx, job_id in enumerate(job_ids_to_process, start=1):
    try:
        params = {"jobPostId": job_id}
        r = requests.get(DETAIL_API, headers=headers, params=params, timeout=15)
        if r.status_code != 200:
            print(f"⛔ {job_id} → status {r.status_code}")
            continue

        data = r.json().get("data")
        if not data:
            continue

        job_categories = data.get("jobCategories", []) or []
        title = data.get("title", "")

        # تبدیل همه چیز به lower برای مقایسه انگلیسی
        title_en_lower = (title or "").lower()

        # فلگ برای انتخاب
        is_target = False

        # A) چک روی jobCategories
        for cat in job_categories:
            title_fa = (cat.get("titleFa") or "").strip()
            title_en = (cat.get("titleEn") or "").strip()

            if any(k in title_fa for k in TARGET_CATEGORY_KEYWORDS_FA):
                is_target = True
                break

            if any(k.lower() in title_en.lower() for k in TARGET_CATEGORY_KEYWORDS_EN):
                is_target = True
                break

        # B) اگر از روی کتگوری مطمئن نشدیم، می‌تونیم عنوان شغل را هم چک کنیم
        if not is_target:
            if any(k.lower() in title_en_lower for k in ["developer", "programmer"]):
                is_target = True

        if is_target:
            job_link = f"{BASE_URL}/jobs/job-detail/{job_id}"
            print(f"✅ [{idx}] {job_id} → {job_link}")
            selected_links.append(job_link)
        else:
            job_link = f"{BASE_URL}/jobs/job-detail/{job_id}"
            print(f"❌ [{idx}] {job_id} → {job_link}")

    except Exception as e:
        print(f"⚠ خطا برای jobId={job_id}: {e}")

print("🎯 تعداد آگهی‌های کتگوری موردنظر:", len(selected_links))

out_file = "developer_jobs_from_sitemap.txt"
with open(out_file, "w", encoding="utf-8") as f:
    for link in selected_links:
        f.write(link + "\n")

print(f"✔ لینک‌ها در فایل {out_file} ذخیره شدند.")
