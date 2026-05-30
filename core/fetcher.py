"""
数据抓取
支持网页、API、RSS 三种数据源，带重试
"""

import json
import requests
from typing import Optional

from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from core.config import config
from core.logger import get_logger

log = get_logger("fetcher")

try:
    import feedparser
except ImportError:
    feedparser = None


class DataFetcher:

    def __init__(self):
        self.cfg = config.settings.fetcher
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.cfg.user_agent})

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout)),
        reraise=True,
    )
    def _request(self, url, method="GET", headers=None, body=None):
        kwargs = {"timeout": self.cfg.timeout, "headers": headers or {}}
        if body:
            kwargs["data"] = body
        resp = self.session.request(method, url, **kwargs)
        resp.raise_for_status()
        return resp

    def fetch_webpage(self, url, method="GET", headers=None, body=None):
        try:
            resp = self._request(url, method, headers, body)
            resp.encoding = resp.apparent_encoding or "utf-8"
            soup = BeautifulSoup(resp.text, "html.parser")
            # 去掉无关标签
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            text = " ".join(soup.stripped_strings)
            return text[:self.cfg.max_content_length]
        except requests.HTTPError as e:
            log.error(f"HTTP {e.response.status_code}: {url}")
            return f"Error: HTTP {e.response.status_code}"
        except requests.RequestException as e:
            log.error(f"请求失败: {url} - {e}")
            return f"Error: {e}"

    def fetch_api(self, url, method="GET", headers=None, body=None):
        hdrs = {"Accept": "application/json"}
        if headers:
            hdrs.update(headers)

        try:
            resp = self._request(url, method, hdrs, body)
            data = resp.json()
            text = json.dumps(data, ensure_ascii=False, indent=2)
            return text[:self.cfg.max_content_length]
        except (json.JSONDecodeError, ValueError):
            # 返回的不是 JSON，当纯文本处理
            return resp.text[:self.cfg.max_content_length]
        except requests.RequestException as e:
            log.error(f"API 请求失败: {url} - {e}")
            return f"Error: {e}"

    def fetch_rss(self, url, headers=None):
        if feedparser is None:
            return "Error: feedparser 未安装，无法解析 RSS"

        try:
            resp = self._request(url, "GET", headers)
            feed = feedparser.parse(resp.text)
            if not feed.entries:
                return "RSS Feed 无条目"

            items = []
            for entry in feed.entries[:10]:
                title = getattr(entry, "title", "无标题")
                link = getattr(entry, "link", "")
                summary = getattr(entry, "summary", "")[:200]
                published = getattr(entry, "published", "")
                items.append(f"[{published}] {title}\n  链接: {link}\n  摘要: {summary}")

            return "\n---\n".join(items)[:self.cfg.max_content_length]
        except Exception as e:
            log.error(f"RSS 解析失败: {url} - {e}")
            return f"Error: {e}"

    def fetch(self, source_type, url, method="GET", headers=None, body=None) -> str:
        """统一入口，按 source_type 分发"""
        if source_type == "webpage":
            return self.fetch_webpage(url, method, headers, body)
        elif source_type == "api":
            return self.fetch_api(url, method, headers, body)
        elif source_type == "rss":
            return self.fetch_rss(url, headers)
        else:
            return f"Error: 不支持的数据源类型 {source_type}"
