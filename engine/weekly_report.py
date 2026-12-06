#!/usr/bin/env python3
"""Weekly growth + revenue report from the Instagram Graph API.

Writes reports/weekly-<date>.md and appends a follower snapshot to
reports/followers.csv. Revenue comes from reports/revenue.csv
(date,source,amount_inr,note) — affiliate/sponsor payouts that no API reports.

Usage: python3 engine/weekly_report.py [--days 7]
"""
import csv, os, sys, datetime as dt
from pathlib import Path
from publish_instagram import api, env, IST, ROOT

METRICS = ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions"]


def media_insights(mid):
    out = {}
    try:
        data = api("GET", f"{mid}/insights", metric=",".join(METRICS))["data"]
        out = {d["name"]: d["values"][0]["value"] for d in data}
    except RuntimeError:  # metric names change between API versions; fall back one by one
        for m in METRICS:
            try:
                out[m] = api("GET", f"{mid}/insights", metric=m)["data"][0]["values"][0]["value"]
            except RuntimeError:
                out[m] = None
    return out


def main(days=7):
    uid = env("IG_USER_ID")
    now = dt.datetime.now(IST)
    since = now - dt.timedelta(days=days)
    acct = api("GET", uid, fields="username,followers_count,media_count")
    rep = ROOT / "reports"
    rep.mkdir(exist_ok=True)

    fcsv = rep / "followers.csv"
    prev = None
    if fcsv.exists():
        rows = list(csv.DictReader(open(fcsv)))
        older = [r for r in rows if r["date"] <= since.date().isoformat()]
        prev = int(older[-1]["followers"]) if older else None
    new = not fcsv.exists()
    with open(fcsv, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "followers", "media_count"])
        w.writerow([now.date().isoformat(), acct["followers_count"], acct["media_count"]])

    posts, after = [], None
    while True:
        params = dict(fields="id,caption,media_product_type,timestamp,permalink", limit=50)
        if after:
            params["after"] = after
        page = api("GET", f"{uid}/media", **params)
        batch = [m for m in page["data"]
                 if dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") >= since]
        posts += batch
        after = page.get("paging", {}).get("cursors", {}).get("after")
        if len(batch) < len(page["data"]) or not page.get("paging", {}).get("next"):
            break
    for p in posts:
        p.update(media_insights(p["id"]))

    revenue, rev_rows = 0.0, []
    rcsv = rep / "revenue.csv"
    if rcsv.exists():
        for r in csv.DictReader(open(rcsv)):
            if r["date"] >= since.date().isoformat():
                revenue += float(r["amount_inr"])
                rev_rows.append(r)

    def tot(k):
        return sum(p.get(k) or 0 for p in posts)

    reach = tot("reach")
    inter = tot("total_interactions") or (tot("likes") + tot("comments") + tot("saved") + tot("shares"))
    growth = f"{acct['followers_count'] - prev:+d}" if prev is not None else "n/a (first snapshot)"
    ranked = sorted(posts, key=lambda p: (p.get("views") or p.get("reach") or 0), reverse=True)

    L = [f"# Weekly report — @{acct['username']} — {since.date()} to {now.date()}", "",
         "| Metric | Value |", "|---|---|",
         f"| Followers | {acct['followers_count']:,} ({growth}) |",
         f"| Reels posted | {len(posts)} |",
         f"| Views | {tot('views'):,} |",
         f"| Accounts reached | {reach:,} |",
         f"| Interactions | {inter:,} |",
         f"| Engagement rate (interactions / reach) | {(inter / reach * 100 if reach else 0):.2f}% |",
         f"| Saves / Shares | {tot('saved'):,} / {tot('shares'):,} |",
         f"| Revenue logged | ₹{revenue:,.0f} |", "",
         "## Reels ranked by views", "",
         "| # | Reel | Views | Reach | Saves | Shares |", "|---|---|---|---|---|---|"]
    for i, p in enumerate(ranked, 1):
        title = (p.get("caption") or "").split("\n")[0][:60].replace("|", "/")
        L.append(f"| {i} | [{title}]({p['permalink']}) | {p.get('views') or 0:,} | {p.get('reach') or 0:,} "
                 f"| {p.get('saved') or 0} | {p.get('shares') or 0} |")
    L += ["", "## What to do next week", ""]
    if ranked:
        L.append(f"- Make 2 follow-ups on the top Reel's topic: “{(ranked[0].get('caption') or '')[:70]}”.")
        L.append(f"- Retire or rework the format of the bottom 3 Reels.")
    if reach and tot("saved") / reach < 0.01:
        L.append("- Save rate is under 1% of reach: add more step-by-step / cheat-sheet Reels (they get saved).")
    if reach and tot("shares") / reach < 0.005:
        L.append("- Share rate is low: end more Reels with “isse us dost ko bhejo jo …”.")
    if rev_rows:
        L += ["", "## Revenue entries", ""] + [f"- {r['date']} {r['source']}: ₹{r['amount_inr']} {r.get('note', '')}" for r in rev_rows]
    out = rep / f"weekly-{now.date()}.md"
    out.write_text("\n".join(L) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    d = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 7
    main(d)
