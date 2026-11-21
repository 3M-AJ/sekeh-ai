import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE_URL = "https://jobinja.ir"
# شبکه
# CATEGORY_URL = "https://jobinja.ir/jobs/category/it-devops-server-jobs/%D8%A7%D8%B3%D8%AA%D8%AE%D8%AF%D8%A7%D9%85-%D8%A2%DB%8C-%D8%AA%DB%8C-%D8%AF%D9%88%D8%A7%D9%BE%D8%B3-%D8%B3%D8%B1%D9%88%D8%B1?preferred_before=1771581468&sort_by=relevance_desc"
# وب 
CATEGORY_URL = "https://jobinja.ir/jobs/category/it-software-web-development-jobs/%D8%A7%D8%B3%D8%AA%D8%AE%D8%AF%D8%A7%D9%85-%D9%88%D8%A8-%D8%A8%D8%B1%D9%86%D8%A7%D9%85%D9%87-%D9%86%D9%88%DB%8C%D8%B3-%D9%86%D8%B1%D9%85-%D8%A7%D9%81%D8%B2%D8%A7%D8%B1?preferred_before=1771581468&sort_by=relevance_desc"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
}

session = requests.Session()
session.headers.update(headers)

all_links = set()

for page in range(1, 20): # 1 تا 131
    url = f"{CATEGORY_URL}?&page={page}"
    print(f"Fetching page {page}: {url}")

    try:
        resp = session.get(url, timeout=20)
    except requests.RequestException as e:
        print(f"⚠️ خطا در درخواست صفحه {page}: {e}")
        time.sleep(3)
        continue

    if resp.status_code != 200:
        print(f"⚠️ صفحه {page} با کد {resp.status_code} برگشت.")
        time.sleep(2)
        continue

    soup = BeautifulSoup(resp.text, "html.parser")
    tags = soup.find_all("a", class_="c-jobListView__titleLink")

    if not tags:
        print(f"❌ لینک شغلی در صفحه {page} پیدا نشد (ممکنه ساختار صفحه عوض شده باشه یا کپچا باشه).")
        # اگر خواستی وقتی چیزی پیدا نشد، اسکریپت قطع بشه، این خط رو از حالت کامنت دربیار:
        # break
    else:
        for tag in tags:
            href = tag.get("href")
            if not href:
                continue
            full_url = urljoin(BASE_URL, href)  # نسبی -> کامل
            all_links.add(full_url)

        print(f"✅ {len(tags)} لینک از صفحه {page} اضافه شد. مجموع: {len(all_links)}")

    time.sleep(1.2)  # برای جلوگیری از فشار زیاد به سایت

with open("jobinja/links.txt", "w", encoding="utf-8") as f:
    for link in sorted(all_links):
        f.write(link + "\n")

print(f"\nDone ✅ Total unique links saved: {len(all_links)} -> links.txt") 