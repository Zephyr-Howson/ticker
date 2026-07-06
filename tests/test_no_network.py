"""
Tests for the parts of this repo that don't require live API keys or
network access - Alpha Vantage and Finnhub are not reachable from every
sandboxed environment, so anything hitting them belongs in a separate,
manually-run integration test, not here.
"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cli import build_parser, resolve_window
from src.news_sources.alpha_vantage import _parse_av_timestamp, _to_av_timestamp
from src.sentiment import _parse_result


def test_av_timestamp_roundtrip():
    dt = datetime(2026, 7, 6, 14, 30, 0)
    assert _to_av_timestamp(dt) == "20260706T1430"


def test_av_timestamp_parse():
    parsed = _parse_av_timestamp("20260706T143000")
    assert parsed == datetime(2026, 7, 6, 14, 30, 0)


def test_av_timestamp_parse_missing():
    assert _parse_av_timestamp(None) == datetime.min


def test_resolve_window_hour():
    args = build_parser().parse_args(["AAPL", "--timeframe", "hour"])
    start, end = resolve_window(args)
    assert (end - start).total_seconds() == 3600


def test_resolve_window_custom_requires_start_end():
    args = build_parser().parse_args(["AAPL", "--timeframe", "custom"])
    try:
        resolve_window(args)
        assert False, "expected SystemExit"
    except SystemExit:
        pass


def test_sentiment_parse_valid_json():
    raw = '{"label": "bullish", "confidence": 0.8, "reasoning": "Beat earnings."}'
    result = _parse_result(raw)
    assert result.label == "bullish"
    assert result.confidence == 0.8


def test_sentiment_parse_fenced_json():
    raw = '```json\n{"label": "bearish", "confidence": 0.6, "reasoning": "Missed guidance."}\n```'
    result = _parse_result(raw)
    assert result.label == "bearish"


def test_sentiment_parse_garbage_falls_back():
    result = _parse_result("not json at all")
    assert result.label == "unknown"
    assert result.confidence == 0.0
