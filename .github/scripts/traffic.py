"""Save GitHub traffic stats to CSV files so they outlive GitHub's 14-day window.

Usage: python traffic.py OUTPUT_DIR
Needs GITHUB_REPOSITORY (set by Actions) and TRAFFIC_TOKEN (a token that can read
this repository's traffic).

Writes, in OUTPUT_DIR:
  clones.csv, views.csv     one row per day: date,count,uniques
  referrers.csv, paths.csv  14-day totals as of each run: as_of,<name>,count,uniques

Re-running is safe: a day already in the file is overwritten with GitHub's newer
figure (the latest day is partial until the next run), and a run on the same date
replaces that date's referrer and path rows.
"""
import csv
import datetime
import json
import os
import sys
import urllib.request

API = "https://api.github.com"


def get(path):
    req = urllib.request.Request(
        f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}/traffic/{path}",
        headers={
            "Authorization": f"Bearer {os.environ['TRAFFIC_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, fields, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def save_daily(out, name, items):
    path = os.path.join(out, f"{name}.csv")
    by_date = {r["date"]: r for r in read_rows(path)}
    for it in items:
        day = it["timestamp"][:10]
        by_date[day] = {"date": day, "count": it["count"], "uniques": it["uniques"]}
    write_rows(path, ["date", "count", "uniques"], [by_date[d] for d in sorted(by_date)])
    return len(items)


def save_snapshot(out, name, key, items, as_of):
    path = os.path.join(out, f"{name}.csv")
    rows = [r for r in read_rows(path) if r["as_of"] != as_of]
    rows += [{"as_of": as_of, key: it[key], "count": it["count"], "uniques": it["uniques"]}
             for it in items]
    write_rows(path, ["as_of", key, "count", "uniques"], rows)


def main(out, fetch=get, today=None):
    os.makedirs(out, exist_ok=True)
    as_of = today or datetime.date.today().isoformat()
    clones = fetch("clones")
    views = fetch("views")
    save_daily(out, "clones", clones.get("clones", []))
    save_daily(out, "views", views.get("views", []))
    save_snapshot(out, "referrers", "referrer", fetch("popular/referrers"), as_of)
    save_snapshot(out, "paths", "path", fetch("popular/paths"), as_of)
    print(f"Last 14 days: {clones.get('count', 0)} clones ({clones.get('uniques', 0)} unique), "
          f"{views.get('count', 0)} views ({views.get('uniques', 0)} unique)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: traffic.py OUTPUT_DIR")
    if not os.environ.get("TRAFFIC_TOKEN"):
        sys.exit("TRAFFIC_TOKEN is not set: add it under Settings > Secrets and variables > Actions")
    main(sys.argv[1])
