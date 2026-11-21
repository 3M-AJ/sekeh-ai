import requests
from bs4 import BeautifulSoup

url = "https://tajrobe.github.io/"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

response = requests.get(url, headers=headers, timeout=20)
response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

# مرتب‌سازی HTML برای ذخیره بهتر
pretty_html = soup.prettify()

# ذخیره در فایل HTML
output_path = "output.html"
with open(output_path, "w", encoding="utf-8") as f:
    f.write(pretty_html)

print(f"✔ فایل با موفقیت ذخیره شد: {output_path}")
