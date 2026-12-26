"""Check the API keys in .env. Free: it only asks each company which models the key can use."""

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# name -> (where to ask, headers, models we plan to test or use as the judge)
SERVICES = {
    "ANTHROPIC_API_KEY": (
        "https://api.anthropic.com/v1/models?limit=1000",
        lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01"},
        ["claude-opus-5-6", "claude-opus-5-5", "claude-opus-5", "claude-opus-4-8"]
        + ["claude-sonnet-5-6", "claude-haiku-5-5"],
    ),
    "OPENAI_API_KEY": (
        "https://api.openai.com/v1/models",
        lambda k: {"Authorization": f"Bearer {k}"},
        ["gpt-6.2-sol", "gpt-6.1-sol", "gpt-6-sol", "gpt-5.6-sol", "gpt-5.5", "gpt-6-luna"],
    ),
    "OPENROUTER_API_KEY": (
        "https://openrouter.ai/api/v1/key",
        lambda k: {"Authorization": f"Bearer {k}"},
        [],
    ),
}


def read_env(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        name, eq, value = line.partition("=")
        if eq and not name.lstrip().startswith("#"):
            out[name.strip()] = value.strip().strip("\"'")
    return out


def check(name: str, key: str) -> str:
    url, headers, wanted = SERVICES[name]
    request = urllib.request.Request(url, headers={"User-Agent": "key-check", **headers(key)})
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            data = json.load(r)["data"]
    except urllib.error.HTTPError as e:
        return "rejected. Copy it again" if e.code in (401, 403) else f"error {e.code}"
    except OSError as e:
        return f"couldn't connect ({type(e).__name__})"
    if not wanted:
        return f"works. Spending limit left: {data.get('limit_remaining') or 'none set'}"
    have = {m["id"] for m in data}
    missing = [m for m in wanted if m not in have]
    return "works" + (f", but can't use: {', '.join(missing)}" if missing else ", all models found")


if __name__ == "__main__":
    env = read_env(ROOT / ".env")
    for name in SERVICES:
        key = env.get(name) or os.environ.get(name)
        print(f"{name:20} {check(name, key) if key else 'not filled in yet'}")
