"""
Opportunistic full-text extraction. Explicitly NOT part of the core
pipeline - enabled only with --extract, and failures are silent by design
(see sentiment.py for why: there is no promised "deep" tier to report as
broken).

Expect this to work on smaller/free finance sites and largely fail on
Bloomberg, WSJ, Barron's, Reuters, and similar hard-paywalled sources -
that asymmetry is inherent to the sources, not a bug in this function.
"""
from __future__ import annotations

import requests

try:
    import trafilatura
except ImportError:
    trafilatura = None


def try_extract(url: str, timeout: int = 15) -> str | None:
    """Best-effort full article text extraction. Returns None on any
    failure - callers should treat None as "no bonus text available",
    not as an error to surface."""
    if trafilatura is None:
        return None

    try:
        downloaded = trafilatura.fetch_url(url, timeout=timeout)
        if not downloaded:
            return None
        text = trafilatura.extract(downloaded)
        if not text or len(text.strip()) < 200:
            # Too short to be a real article body - likely a paywall stub
            # or a cookie-consent page. Treat as extraction failure.
            return None
        return text.strip()
    except (requests.RequestException, Exception):
        # Broad catch is intentional here: this is a best-effort path
        # feeding an optional feature, not core logic. Any failure mode
        # (timeout, malformed HTML, JS-rendered shell, etc.) should
        # degrade to "no bonus text", never crash the batch.
        return None
