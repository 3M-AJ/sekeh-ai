import requests

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://jobinja.ir/",
    "Connection": "keep-alive",
})

url = "https://jobinja.ir/companies/royal-pardaz-tiam-1/jobs/tbsU/%D8%A7%D8%B3%D8%AA%D8%AE%D8%AF%D8%A7%D9%85-%DA%A9%D8%A7%D8%B1%D8%B4%D9%86%D8%A7%D8%B3-%D8%A7%D9%85%D9%86%DB%8C%D8%AA-%D8%B3%DB%8C%D8%B3%D8%AA%D9%85-%D8%B9%D8%A7%D9%85%D9%84-%D9%88-%D8%B3%D8%B1%D9%88%DB%8C%D8%B3-%D9%87%D8%A7%DB%8C-%D9%85%D8%A7%DB%8C%DA%A9%D8%B1%D9%88%D8%B3%D8%A7%D9%81%D8%AA%DB%8C-%D8%AF%D8%B1-%D8%B1%D9%88%DB%8C%D8%A7%D9%84-%D9%BE%D8%B1%D8%AF%D8%A7%D8%B2-%D8%AA%DB%8C%D8%A7%D9%85"

# اگر خواستی پارامترها حذف بشن:
url = url.split("?")[0]

r = session.get(url, timeout=30, allow_redirects=True)

print("STATUS:", r.status_code)
print("FINAL URL:", r.url)
print("LEN:", len(r.text))
print("HEAD:", r.text[:400])

with open("debug.html", "w", encoding="utf-8") as f:
    f.write(r.text)

print("saved debug.html")