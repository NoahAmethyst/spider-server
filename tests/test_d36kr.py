import asyncio
from pathlib import Path

import pytest
import requests

from pb import spider_pb2
from service import d36kr


RECENT_HTML = (Path(__file__).parent / "fixtures/d36kr_recent.html").read_bytes()


def mock_page(monkeypatch, html=RECENT_HTML, status=200):
    response = requests.Response()
    response.status_code = status
    response.url = "https://letschuhai.com/recent/"
    response._content = html
    monkeypatch.setattr(d36kr.requests, "get", lambda *args, **kwargs: response)


def test_latest_articles_from_current_html(monkeypatch):
    mock_page(monkeypatch)

    items = d36kr.get_36kr_hot()

    assert len(items) == 10
    assert items[0].title == "36氪出海·洞察｜卖到全球之后，中国企业开始学做“本地公司”"
    assert items[0].url == "https://letschuhai.com/d2b5c69f"
    assert [item.rank for item in items] == list(range(1, 11))
    assert all(item.title and item.url.startswith("https://letschuhai.com/") for item in items)


def test_article_titles_ignore_css_classes_and_category_links(monkeypatch):
    mock_page(monkeypatch, """
    <nav><h3><a href="/navigation">导航</a></h3></nav>
    <main>
      <article class="new-card-class">
        <a href="/industry/trending">热点</a>
        <h3 class="new-title-class"><a href="/first"><span>第一篇文章</span></a></h3>
      </article>
      <article><h3><a href="https://letschuhai.com/second">第二篇文章</a></h3></article>
    </main>
    <aside><article><h3><a href="/other">侧栏</a></h3></article></aside>
    """.encode())

    items = d36kr.get_36kr_hot()

    assert [(item.title, item.url, item.rank) for item in items] == [
        ("第一篇文章", "https://letschuhai.com/first", 1),
        ("第二篇文章", "https://letschuhai.com/second", 2),
    ]


def test_incomplete_articles_do_not_break_remaining_news(monkeypatch):
    mock_page(monkeypatch, b"""
    <main>
      <article><h3>No link</h3></article>
      <article><h3><a href="/empty"> </a></h3></article>
      <article><h3><a href="">Missing URL</a></h3></article>
      <article><h3><a href="/valid">Valid article</a></h3></article>
    </main>
    """)

    [item] = d36kr.get_36kr_hot()

    assert (item.title, item.url, item.rank) == ("Valid article", "https://letschuhai.com/valid", 1)


@pytest.mark.parametrize("html", [b"<html>Access denied</html>", b"<main><article><h3>No link</h3></article></main>"])
def test_missing_articles_raise_explicit_error(monkeypatch, html):
    mock_page(monkeypatch, html)

    with pytest.raises(ValueError, match="36Kr overseas.*no articles"):
        d36kr.get_36kr_hot()


def test_http_error_is_not_parsed_as_news(monkeypatch):
    mock_page(monkeypatch, status=503)

    with pytest.raises(requests.HTTPError):
        d36kr.get_36kr_hot()


@pytest.mark.parametrize("size, expected_count", [(0, 10), (3, 3)])
def test_rpc_returns_latest_articles_with_existing_size_contract(monkeypatch, size, expected_count):
    from server.server import SpiderService

    mock_page(monkeypatch)

    response = asyncio.run(SpiderService().D36KrHot(spider_pb2.SpiderReq(size=size), None))

    assert len(response.d36KrHotList) == expected_count
    assert not response.error


def test_rpc_exposes_parse_failure_in_error_field(monkeypatch):
    from server.server import SpiderService

    mock_page(monkeypatch, b"<html>Unexpected page</html>")

    response = asyncio.run(SpiderService().D36KrHot(spider_pb2.SpiderReq(), None))

    assert not response.d36KrHotList
    assert "no articles" in response.error
