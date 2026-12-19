"""墙内搜索引擎爬虫拦截与 robots.txt 的回归测试。"""
from __future__ import annotations


def test_robots_blocks_cn_crawlers(client):
    text = client.get("/robots.txt").text
    assert "User-agent: Baiduspider" in text
    assert "User-agent: 360Spider" in text
    assert "User-agent: Sogou web spider" in text
    assert "Disallow: /admin" in text
    assert "Sitemap:" in text


def test_cn_crawlers_get_403(client):
    for ua in (
        "Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)",
        "Mozilla/5.0 (compatible; 360Spider)",
        "Sogou web spider/4.0",
        "Mozilla/5.0 (compatible; Bytespider; spider-feedback@bytedance.com)",
        "Mozilla/5.0 (compatible; PetalBot;+https://webmaster.petalsearch.com/site/petalbot)",
    ):
        response = client.get("/", headers={"User-Agent": ua})
        assert response.status_code == 403, ua


def test_other_search_bots_still_allowed(client):
    for ua in (
        "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
        "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    ):
        response = client.get("/", headers={"User-Agent": ua})
        assert response.status_code == 200, ua
