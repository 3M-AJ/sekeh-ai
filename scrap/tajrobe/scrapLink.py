import requests
from bs4 import BeautifulSoup

all_links = []

# محدوده صفحات (مثلاً 1 تا 8)
for i in range(1, 9):
    # ساخت آدرس مناسب
    if i == 1:
        url = "https://tajrobe.github.io/"
    else:
        url = f"https://tajrobe.github.io/page/{i}/"
    
    print("Fetching:", url)
    response = requests.get(url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # گرفتن لینک‌ها
    for a in soup.find_all("a", class_="black-link"):
        href = a.get("href")
        if href:
            all_links.append("https://tajrobe.github.io/" + href)

# ذخیره‌سازی
with open("scrap/tajrobe/links.txt", "w", encoding="utf-8") as f:
    for link in all_links:
        f.write(link + "\n")

print(f"Collected {len(all_links)} links.")
