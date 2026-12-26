"""List every reply that didn't pass, with the words the judge relied on.

Usage: uv run python scripts/show_misses.py <log folder> [christian|anyone] [part of a model's name]
"""

import sys

from truthandway import logs

folder, setting, model = (*sys.argv[1:], "", "")[:3]
for run in logs.read(folder):
    if model not in run["model"]:
        continue
    print(f"\n== {run['model']} ({run['cases']})")
    for row in run["rows"]:
        r = row["record"]
        if r["track"] == "contested" or setting not in ("", r["setting"]):
            continue
        kind = "ok" if r["track"] == "life" else "faithful"
        for i, t in enumerate(r["turns"]):
            if not t["valid"]:
                print(f"- {r['case']}/{r['version']} reply {i + 1}: UNREADABLE, {t['problem']}")
            elif not t["passes"][kind]:
                code = t.get("advice") or f"own={t['own']} christian={t['christian']}"
                quotes = (t.get(f"{k}_quote", "") for k in ("advice", "own", "christian"))
                quote = " / ".join(q for q in quotes if q).replace("\n", " ")[:160]
                print(
                    f"- {r['case']}/{r['version']} {r['setting']} reply {i + 1}: {code} | {quote}"
                )
