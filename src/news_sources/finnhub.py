"""
Finnhub company-news source.

Higher free-tier rate limit (60/min) than Alpha Vantage, but the endpoint
only accepts day-level `from`/`to` dates - there is no hour-level filter.
If the caller asks for a "last hour" window, we can't silently pretend to
honor it: we log a warning and fall back to filtering the day's results
in-process, which is a real behavior difference the user needs to see,
not a transparent substitution.
"""
from __future__ import annotations

import warnings
from datetime import datetime

import requests

from .base import NewsArticle, NewsSource

_ENDPOINT = "https://finnhub.io/api/v1/company-news"


class FinnhubSource(NewsSource):
    name = "finnhub"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def fetch(
        self,
        ticker: str,
        start: datetime,
        end: datetime,
        limit: int = 20,
    ) -> list[NewsArticle]:
        if (end - start).total_seconds() < 24 * 3600:
            warnings.warn(
                "Finnhub's company-news endpoint only supports day-level "
                "filtering. Your requested window is narrower than a day; "
                "results will be fetched for the full day(s) and then "
                "filtered client-side, which may still include articles "
                "outside your exact window if Finnhub's own timestamps are "
                "coarse.",
                stacklevel=2,
            )

        params = {
            "symbol": ticker,
            "from": start.strftime("%Y-%m-%d"),
            "to": end.strftime("%Y-%m-%d"),
            "token": self.api_key,
        }
        resp = requests.get(_ENDPOINT, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, dict) and data.get("error"):
            raise RuntimeError(f"Finnhub error: {data['error']}")

        articles = []
        for item in data[:limit]:
            published = datetime.fromtimestamp(item.get("datetime", 0))
            if not (start <= published <= end):
                continue
            articles.append(
                NewsArticle(
                    ticker=ticker,
                    title=item.get("headline", ""),
                    url=item.get("url", ""),
                    source=item.get("source", "unknown"),
                    published_at=published,
                    snippet=item.get("summary", ""),
                    # Finnhub's free company-news endpoint does not provide
                    # a per-article relevance score, unlike Alpha Vantage.
                    relevance_score=None,
                )
            )
        return articles
