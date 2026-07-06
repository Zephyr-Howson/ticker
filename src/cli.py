from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from . import extraction
from .config import load_config
from .news_sources import AlphaVantageSource, FinnhubSource
from .sentiment import SentimentAnalyzer

TIMEFRAME_CHOICES = ["hour", "today", "week", "custom"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch recent news for a stock ticker, with links, snippets, "
            "and LLM-reasoned sentiment. Discovery/relevance comes from "
            "Alpha Vantage or Finnhub; sentiment is computed by an LLM "
            "reading title+snippet (and full text if --extract succeeds), "
            "not by the news API's own sentiment field."
        )
    )
    parser.add_argument("ticker", help="Stock ticker, e.g. AAPL")
    parser.add_argument(
        "--timeframe",
        choices=TIMEFRAME_CHOICES,
        default="today",
        help=(
            "hour/today/week are relative to now. Use 'custom' with "
            "--start and --end for an explicit window."
        ),
    )
    parser.add_argument("--start", help="ISO datetime, required if --timeframe custom")
    parser.add_argument("--end", help="ISO datetime, required if --timeframe custom")
    parser.add_argument(
        "--source",
        choices=["alphavantage", "finnhub"],
        default="alphavantage",
        help=(
            "alphavantage supports hour-level filtering but is capped at "
            "25 req/day free tier. finnhub has a much higher rate limit "
            "but only supports day-level filtering. See README."
        ),
    )
    parser.add_argument(
        "--limit", type=int, default=15, help="Max articles to fetch and analyze"
    )
    parser.add_argument(
        "--extract",
        action="store_true",
        help=(
            "Attempt opportunistic full-article extraction before sentiment "
            "analysis. Expect this to fail silently on paywalled sources - "
            "that's normal, not a bug. See extraction.py."
        ),
    )
    return parser


def resolve_window(args) -> tuple[datetime, datetime]:
    now = datetime.now()
    if args.timeframe == "hour":
        return now - timedelta(hours=1), now
    if args.timeframe == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0), now
    if args.timeframe == "week":
        return now - timedelta(days=7), now
    # custom
    if not args.start or not args.end:
        raise SystemExit("--timeframe custom requires both --start and --end (ISO format)")
    return datetime.fromisoformat(args.start), datetime.fromisoformat(args.end)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config()
    start, end = resolve_window(args)

    if args.source == "alphavantage":
        if not config.alphavantage_api_key:
            raise SystemExit("ALPHAVANTAGE_API_KEY not set (required for --source alphavantage)")
        source = AlphaVantageSource(config.alphavantage_api_key)
    else:
        if not config.finnhub_api_key:
            raise SystemExit("FINNHUB_API_KEY not set (required for --source finnhub)")
        source = FinnhubSource(config.finnhub_api_key)

    if args.source == "finnhub" and args.timeframe == "hour":
        print(
            "WARNING: Finnhub only supports day-level filtering. "
            "'--timeframe hour' will fetch today's articles and cannot "
            "guarantee they fall within the last hour specifically.\n",
            file=sys.stderr,
        )

    print(f"Fetching {args.ticker} news from {args.source} "
          f"({start.isoformat()} to {end.isoformat()})...", file=sys.stderr)

    articles = source.fetch(args.ticker, start, end, limit=args.limit)

    if not articles:
        print("No articles found for that ticker/window.")
        return 0

    analyzer = SentimentAnalyzer(config.anthropic_api_key, config.llm_model)

    for article in articles:
        if args.extract:
            article.extracted_text = extraction.try_extract(article.url)
        result = analyzer.analyze(article)
        article.sentiment_label = result.label
        article.sentiment_confidence = result.confidence
        article.sentiment_reasoning = result.reasoning

    _print_report(articles)
    return 0


def _print_report(articles) -> None:
    for a in articles:
        depth = "full-text" if a.extracted_text else "snippet-only"
        relevance = f"{a.relevance_score:.2f}" if a.relevance_score is not None else "n/a"
        print("-" * 80)
        print(f"{a.title}")
        print(f"  {a.url}")
        print(f"  Source: {a.source} | Published: {a.published_at} | "
              f"Relevance: {relevance} | Analysis basis: {depth}")
        print(f"  Quick summary: {a.snippet[:280] or '(none provided)'}")
        print(f"  Sentiment: {a.sentiment_label.upper()} "
              f"(confidence {a.sentiment_confidence:.2f})")
        print(f"  Why: {a.sentiment_reasoning}")
    print("-" * 80)


if __name__ == "__main__":
    sys.exit(main())
