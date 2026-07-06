"""
Configuration loaded from environment variables (or a local .env file).

Required:
  ANTHROPIC_API_KEY      - used for LLM sentiment reasoning
  ALPHAVANTAGE_API_KEY   - required if --source alphavantage (default)
  FINNHUB_API_KEY        - required if --source finnhub

Nothing here has a hardcoded fallback API key on purpose - if a key is
missing, the program should fail loudly at startup, not silently degrade.
"""
import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv is optional; env vars can be set another way.
    pass


@dataclass(frozen=True)
class Config:
    anthropic_api_key: str
    alphavantage_api_key: str | None
    finnhub_api_key: str | None
    llm_model: str


def load_config() -> Config:
    return Config(
        anthropic_api_key=_require("ANTHROPIC_API_KEY"),
        alphavantage_api_key=os.environ.get("ALPHAVANTAGE_API_KEY"),
        finnhub_api_key=os.environ.get("FINNHUB_API_KEY"),
        llm_model=os.environ.get("LLM_MODEL", "claude-sonnet-5"),
    )


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            f"Set it in your shell or in a .env file (see .env.example)."
        )
    return value
