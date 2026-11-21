import requests
from bs4 import BeautifulSoup

def scrape_tajrobe_page(url: str) -> str:
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    main = soup.find("main")
    if main is None:
        main = soup.body or soup

    # حذف تگ‌های اضافی
    for tag in main.find_all(["script", "style", "noscript"]):
        tag.decompose()

    raw_text = main.get_text("\n")

    # پاک کردن خطوط خالی
    lines = [line.strip() for line in raw_text.splitlines()]
    lines = [line for line in lines if line]

    cleaned_text = "\n".join(lines)
    return cleaned_text


if __name__ == "__main__":
    url = "https://tajrobe.github.io/%D8%AF%DB%8C-%DA%A9%D8%A7%D9%85%D9%BE%DB%8C%D9%88%D8%AA%D8%B1/"
    content = scrape_tajrobe_page(url)

    # ذخیره در فایل
    with open("output.txt", "w", encoding="utf-8") as f:
        f.write(content)

    print"محتوا با موفقیت در فایل output.txt ذخیره شد."
3