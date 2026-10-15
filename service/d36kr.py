from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from pb import spider_pb2


def get_36kr_hot():
    """Return 36Kr overseas news in the latest-articles page order."""
    url = "https://letschuhai.com/recent/"
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/74.0.3729.169 Safari/537.36",
        "Upgrade-Insecure-Requests": "1",
        "Host": "letschuhai.com",
        "Referer": "https://letschuhai.com/recent",
    }

    response = requests.get(url, headers=headers, timeout=120)

    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")

    data = []
    # Article headings identify news links without relying on generated CSS names.
    for article in soup.select("main article"):
        link = article.select_one("h3 a[href]")
        if link is None:
            continue
        title = link.get_text(" ", strip=True)
        href = link["href"].strip()
        if not title or not href:
            continue
        data.append(spider_pb2.D36KrHot(
            title=title,
            url=urljoin(url, href),
            rank=len(data) + 1,
        ))

    if not data:
        raise ValueError("36Kr overseas latest-articles HTML contains no articles")

    return data
