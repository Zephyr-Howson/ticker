"""
Sentiment analysis via LLM reasoning over title + snippet.

Design decision (made explicitly, not by default): we do NOT depend on
full-text extraction. Extraction succeeds most often on lower-tier sources
that already need it least, and fails hardest on paywalled sources
(Bloomberg, WSJ, Reuters, Barron's) that would benefit from it most. Making
extraction load-bearing would mean the deepest analysis silently degrades
on exactly the highest-value articles.

So: every article gets analyzed consistently from title+snippet. Full-text
extraction is attempted opportunistically and, if it works, the extracted
text replaces the snippet as input - producing a genuinely deeper read.
If it fails, we do NOT flag a broken feature to the user; there was never
a promised "deep" tier for that article, so there is nothing to report as
missing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import anthropic

from .news_sources.base import NewsArticle

_SYSTEM_PROMPT = """\
You are a financial news analyst. Given a news article's title and \
available text about a specific stock ticker, assess whether the news is \
likely bullish, bearish, or neutral for that ticker's stock price.

Be skeptical of surface-level tone. Headlines can sound dramatic while the \
underlying financial substance is neutral, and can sound flat while \
containing material information. Judge substance, not tone.

Respond with ONLY a JSON object, no other text, in this exact shape:
{"label": "bullish" | "bearish" | "neutral", "confidence": <float 0-1>, \
"reasoning": "<one or two sentences, plain language, citing the specific \
detail that drove the call>"}
"""


@dataclass
class SentimentResult:
    label: str
    confidence: float
    reasoning: str


class SentimentAnalyzer:
    def __init__(self, api_key: str, model: str):
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def analyze(self, article: NewsArticle) -> SentimentResult:
        # Prefer extracted full text if present (see extraction.py); this
        # is the "opportunistic bonus" path, not the default expectation.
        body = article.extracted_text or article.snippet or "(no snippet available)"

        user_prompt = (
            f"Ticker: {article.ticker}\n"
            f"Title: {article.title}\n"
            f"Source: {article.source}\n"
            f"Text available: {body}"
        )

        response = self._client.messages.create(
            model=self._model,
            max_tokens=300,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )

        raw_text = "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()

        return _parse_result(raw_text)


def _parse_result(raw_text: str) -> SentimentResult:
    # Models occasionally wrap JSON in fences despite instructions not to;
    # strip those defensively rather than crashing the whole batch on one
    # malformed response.
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
        return SentimentResult(
            label=str(parsed.get("label", "neutral")).lower(),
            confidence=float(parsed.get("confidence", 0.0)),
            reasoning=str(parsed.get("reasoning", "")).strip(),
        )
    except (json.JSONDecodeError, ValueError, TypeError):
        return SentimentResult(
            label="unknown",
            confidence=0.0,
            reasoning=f"Could not parse model output: {raw_text[:200]}",
        )
