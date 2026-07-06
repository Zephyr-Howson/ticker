# Stock News Sentiment

Fetches recent news for a ticker (hour / today / week / custom window),
returns links + snippets, and computes sentiment via an LLM reasoning over
the article text — not the news API's own black-box sentiment score.

## Why it's built this way (read before extending it)

- **Discovery/relevance comes from the news API. Sentiment does not.**
  Alpha Vantage's and Finnhub's own sentiment fields are unexplainable
  black boxes. This repo uses them only for finding and filtering
  relevant articles, then asks an LLM to read the title + snippet and
  produce a sentiment call with visible reasoning.

- **No full-text extraction in the default path.** Extraction
  (`--extract`) works reasonably well on smaller/free sites and fails
  outright on hard-paywalled sources (Bloomberg, WSJ, Barron's, Reuters).
  Those are disproportionately the sources most likely to matter for a
  stock. Making extraction load-bearing would mean the deepest analysis
  silently gets worse on exactly the highest-value articles — so it's
  opt-in and best-effort, not a promised feature, and failures are
  silent by design (no "extraction failed" flag per article).

- **Alpha Vantage is the default source, not because it's better
  overall, but because it's the only one of the two with hour-level time
  filtering.** Its free tier is 25 requests/day, which is a poor fit if
  you intend to poll a ticker every hour continuously — that's a real
  constraint, not a hypothetical one. Finnhub (`--source finnhub`) has a
  60/min free limit but only day-level filtering; a `--timeframe hour`
  request against Finnhub will warn you and fall back to same-day
  filtering, not silently pretend to honor an hour window it can't
  support.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# fill in ANTHROPIC_API_KEY and at least one of ALPHAVANTAGE_API_KEY / FINNHUB_API_KEY
```

## Usage

```bash
python -m src.cli AAPL --timeframe today
python -m src.cli TSLA --timeframe hour
python -m src.cli MSFT --timeframe week --source finnhub
python -m src.cli NVDA --timeframe custom --start 2026-07-01T00:00 --end 2026-07-04T00:00
python -m src.cli AAPL --timeframe today --extract   # opportunistic full-text
```

## Known limitations, stated plainly

- **Ticker collisions are not resolved here.** Both APIs match on the
  ticker symbol you pass in; if a ticker is ambiguous across exchanges,
  you'll get whatever that symbol resolves to on the provider's end. This
  repo does not do its own entity resolution.
- **Alpha Vantage's rate limit will bite you if you script repeated
  calls.** The code raises a clear `RuntimeError` when it detects a rate
  limit response rather than returning empty results, but it does not
  implement backoff/retry — that's left to the caller.
- **This has not been run against live API responses.** It was built and
  syntax-checked in a sandboxed environment with no network access to
  alphavantage.co, finnhub.io, or general websites. The Anthropic API
  call path uses the real SDK and endpoint shape, but the news-provider
  response parsing has only been checked against the documented JSON
  shape, not a live response. Run it yourself with real keys before
  trusting the output, and expect to fix small field-mapping issues if
  either provider's actual response differs from its docs.
- **Sentiment is a model's judgment, not ground truth.** Treat the label
  and confidence as one analytical input, not a trading signal.

## Tests

`tests/test_no_network.py` covers timestamp parsing, time-window
resolution, and LLM-output-parsing fallback — the logic that doesn't
require live API access. It does not test the actual HTTP calls to Alpha
Vantage, Finnhub, or Anthropic; there's no substitute for running this
against real keys.

```bash
python -m pytest tests/ -v
```
