"""Run a script, or Inspect, with requests to Claude spread evenly across every process that uses this file.

Usage: uv run python scripts/paced.py inspect eval-retry <log>
       uv run python scripts/paced.py scripts/check_other_faiths.py <log folder>
OpenRouter lets a new account send 20 requests a minute to Claude. Without this, runs that share the limit spend
most of their time waiting to try again. It changes when a request is sent, never what is sent.
"""

import asyncio
import fcntl
import os
import runpy
import sys
import time

from inspect_ai.model._providers.openrouter import OpenRouterAPI

from truthandway.bible import ROOT

GAP = 60 / float(os.environ.get("PER_MINUTE", "18.5"))
NEXT = ROOT / "logs" / ".next-request"


def turn() -> float:
    """Reserve the next free moment, and return how long to wait for it."""
    with open(NEXT, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        now = time.time()
        at = max(float(f.read() or 0) + GAP, now)
        f.truncate(0)
        f.write(str(at))
    return at - now


send = OpenRouterAPI.generate


async def generate(self, *args, **kwargs):
    if "claude" in self.model_name:
        await asyncio.sleep(turn())
    return await send(self, *args, **kwargs)


OpenRouterAPI.generate = generate

if __name__ == "__main__":
    sys.argv = sys.argv[1:]
    if sys.argv[0] == "inspect":
        from inspect_ai._cli.main import main

        main()
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[0])))
        runpy.run_path(sys.argv[0], run_name="__main__")
