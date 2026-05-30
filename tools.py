# 旧版兼容，实际代码在 core/fetcher.py
from core.fetcher import DataFetcher


def fetch_webpage_content(url):
    return DataFetcher().fetch_webpage(url)
