"""
Alpha Vantage NEWS_SENTIMENT source.

Chosen as the default because it's the only one of the two that supports
minute-level time_from/time_to filtering, which is required for "last hour"
style queries. The tradeoff, made explicit rather than hidden: the free
tier is 25 requests/day, so this is not a good fit for polling a ticker
every hour continuously. That's a usage-pattern problem, not something
this code can fix - if you need frequent polling, use --source finnhub
and accept day-level granularity instead.

We deliberately ignore Alpha Vantage's own overall_sentiment_score/label
fields per the earlier design decision: it's a black box you can't
inspect, and we replace it with an LLM call over title+summary that can
show its reasoning instead.
"""
from __future__ import annotations

from datetime import datetime

import requests

from .base import NewsArticle, NewsSource

_ENDPOINT = "https://www.alphavantage.co/query"


class AlphaVantageSource(NewsSource):
    name = "alphavantage"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def fetch(
        self,
        ticker: str,
        start: datetime,
        end: datetime,
        limit: int = 20,
    ) -> list[NewsArticle]:
        params = {
            "function": "NEWS_SENTIMENT",
            "tickers": ticker,
            "time_from": _to_av_timestamp(start),
            "time_to": _to_av_timestamp(end),
            "sort": "LATEST",
            "limit": str(limit),
            "apikey": self.api_key,
        }
        resp = requests.get(_ENDPOINT, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        if "Note" in data:
            # This is how Alpha Vantage signals a rate-limit hit - it's a
            # 200 response with a "Note" field, not an HTTP error, so it
            # has to be checked for explicitly or it fails silently.
            raise RuntimeError(f"Alpha Vantage rate limit hit: {data['Note']}")
        if "Information" in data and "feed" not in data:
            raise RuntimeError(f"Alpha Vantage error: {data['Information']}")

        articles = []
        for item in data.get("feed", []):
            relevance = None
            for ts in item.get("ticker_sentiment", []):
                if ts.get("ticker", "").upper() == ticker.upper():
                    try:
                        relevance = float(ts.get("relevance_score"))
                    except (TypeError, ValueError):
                        relevance = None
                    break

            articles.append(
                NewsArticle(
                    ticker=ticker,
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    source=item.get("source", "unknown"),
                    published_at=_parse_av_timestamp(item.get("time_published")),
                    snippet=item.get("summary", ""),
                    relevance_score=relevance,
                )
            )
        return articles


def _to_av_timestamp(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M")


def _parse_av_timestamp(raw: str | None) -> datetime:
    if not raw:
        return datetime.min
    return datetime.strptime(raw, "%Y%m%dT%H%M%S")
