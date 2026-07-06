"""
Shared contract that every news source (Alpha Vantage, Finnhub, ...) must
implement. Keeping this thin on purpose: the only job of a source is
discovery + relevance + a link, per the design decision that the API layer
is not where the real analytical value comes from.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class NewsArticle:
    ticker: str
    title: str
    url: str
    source: str
    published_at: datetime
    snippet: str = ""
    # Relevance score as reported by the provider, if any (0-1). Not all
    # providers give this - Finnhub's company-news endpoint does not.
    relevance_score: float | None = None
    # Populated later by the sentiment module. Left None until analyzed.
    sentiment_label: str | None = None
    sentiment_confidence: float | None = None
    sentiment_reasoning: str | None = None
    # Populated only if opportunistic extraction succeeds. Absence of this
    # is the normal case, not an error condition - see sentiment.py.
    extracted_text: str | None = None


class NewsSource(ABC):
    """A provider capable of fetching recent news for a ticker."""

    name: str = "base"

    @abstractmethod
    def fetch(
        self,
        ticker: str,
        start: datetime,
        end: datetime,
        limit: int = 20,
    ) -> list[NewsArticle]:
        """Return articles for `ticker` published between start and end.

        Implementations should raise a clear exception (not swallow errors)
        if the provider's granularity can't actually satisfy the requested
        window - e.g. Finnhub only supports day-level filtering, so a
        one-hour window silently returns a full day's worth of noise unless
        the caller is warned.
        """
        raise NotImplementedError
