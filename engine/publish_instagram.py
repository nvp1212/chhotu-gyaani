#!/usr/bin/env python3
"""Publish Reels through the official Instagram Graph API (Content Publishing).

Requires an Instagram Professional (Creator/Business) account and a Meta app
with instagram_content_publish (+ instagram_basic) permissions. Env vars:
  IG_USER_ID        Instagram professional account ID
  IG_ACCESS_TOKEN   long-lived access token (keep it in a secret store, never in git)
  GRAPH_HOST        graph.facebook.com (Facebook Login) or graph.instagram.com (Instagram Login)
  GRAPH_VERSION     e.g. v23.0 — set to the version your Meta app uses

Commands:
  python3 engine/publish_instagram.py publish <reel_dir>      # one reel, now
  python3 engine/publish_instagram.py due [--dry-run]         # everything in calendar.csv that is due
  python3 engine/publish_instagram.py check                   # verify token + publishing quota

Flow (per Meta docs): create REELS container with upload_type=resumable ->
upload bytes to rupload.facebook.com -> poll status_code until FINISHED ->
media_publish. Already-published reels are recorded in state/published.json so a
retry never double-posts.
"""
import csv, json, os, sys, time, datetime as dt
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "published.json"
HOST = os.environ.get("GRAPH_HOST", "graph.facebook.com")
VER = os.environ.get("GRAPH_VERSION", "v23.0")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
# brand -> (content folder, env-var prefix for that brand's Instagram account)
BRANDS = {"brand": ("content", ""), "chhotugyaani": ("content-kids", "KIDS_")}
_BASE = {k: os.environ.get(k) for k in ("IG_USER_ID", "IG_ACCESS_TOKEN")}


def use_account(brand):
    """Point IG_USER_ID / IG_ACCESS_TOKEN at the right account (KIDS_IG_... for the kids channel)."""
    prefix = BRANDS[brand][1]
    for k, base in _BASE.items():
        v = os.environ.get(prefix + k) if prefix else base
        if v:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)


def env(k):
    v = os.environ.get(k)
    if not v:
        sys.exit(f"Missing {k}. See PLAYBOOK.md > 'Connect Instagram'.")
    return v


def api(method, path, **params):
    params["access_token"] = env("IG_ACCESS_TOKEN")
    r = requests.request(method, f"https://{HOST}/{VER}/{path}", params=params, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
    return r.json()


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(s, indent=2))


def publish(reel_dir, dry_run=False):
    reel_dir = Path(reel_dir)
    key = str(reel_dir.relative_to(ROOT))
    state = load_state()
    if key in state:
        print(f"skip {key}: already published as {state[key]['media_id']}")
        return state[key]["media_id"]
    video = reel_dir / "reel.mp4"
    caption = (reel_dir / "caption.txt").read_text().strip()
    if len(caption) > 2200:
        raise SystemExit(f"{key}: caption over Instagram's 2200-char limit")
    if dry_run:
        print(f"[dry-run] would publish {key} ({video.stat().st_size // 1024} KB)")
        return None
    uid = env("IG_USER_ID")
    c = api("POST", f"{uid}/media", media_type="REELS", upload_type="resumable",
            caption=caption, share_to_feed="true", thumb_offset="0")
    cid, upload_uri = c["id"], c["uri"]
    data = video.read_bytes()
    r = requests.post(upload_uri, data=data, timeout=600, headers={
        "Authorization": f"OAuth {env('IG_ACCESS_TOKEN')}",
        "offset": "0", "file_size": str(len(data))})
    if r.status_code >= 400:
        raise RuntimeError(f"upload failed {r.status_code}: {r.text[:500]}")
    for _ in range(60):  # up to ~10 min of server-side processing
        st = api("GET", cid, fields="status_code,status")
        if st["status_code"] == "FINISHED":
            break
        if st["status_code"] in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {cid} {st}")
        time.sleep(10)
    else:
        raise RuntimeError(f"container {cid} still processing after 10 min")
    media_id = api("POST", f"{uid}/media_publish", creation_id=cid)["id"]
    link = api("GET", media_id, fields="permalink").get("permalink")
    state[key] = {"media_id": media_id, "permalink": link,
                  "published_at": dt.datetime.now(IST).isoformat()}
    save_state(state)
    print(f"PUBLISHED {key} -> {link}")
    return media_id


def due(dry_run=False):
    """Queue mode: each run posts the NEXT unposted 'ready' story (one per time slot).

    Dates in calendar.csv only set the order and the earliest time a story may go out,
    so a missed slot never makes a story expire; it simply goes out at the next slot.
    """
    now = dt.datetime.now(IST)
    published = load_state()
    with open(ROOT / "calendar.csv") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (r["date"], r["time"]))
    for row in rows:
        brand = row.get("brand") or "brand"
        when = dt.datetime.fromisoformat(f"{row['date']}T{row['time']}").replace(tzinfo=IST)
        found = sorted((ROOT / BRANDS[brand][0]).glob(f"*/{row['reel_id']}.json"))
        if row["reel_id"].startswith("L"):   # long YouTube stories are not Reels
            continue
        if row["status"] != "ready" or when > now or not found:
            if row["status"] == "ready" and not found:
                print(f"WARN {row['reel_id']}: story file not found")
            continue
        script = found[0]
        reel_dir = script.parent / row["reel_id"]
        key = str(reel_dir.relative_to(ROOT))
        if key in published:
            continue
        if not (reel_dir / "reel.mp4").exists():
            from make_reel import build  # render just-in-time; videos are not stored in git
            build(script)
        use_account(brand)
        if not dry_run and not (os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN")):
            print(f"rendered {key}; Instagram not connected yet, so not posted")
            return
        try:
            publish(reel_dir, dry_run)
        except Exception as e:
            print(f"FAIL {key}: {e}")
        return  # one story per slot
    print("queue empty: no ready story waiting")


def check():
    uid = env("IG_USER_ID")
    me = api("GET", uid, fields="username,followers_count,media_count")
    print("account:", me)
    try:
        print("quota:", api("GET", f"{uid}/content_publishing_limit", fields="quota_usage,config"))
    except RuntimeError as e:
        print("quota check unavailable:", e)


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    if not args:
        sys.exit(__doc__)
    if args[0] == "publish":
        publish(Path(args[1]).resolve(), dry)
    elif args[0] == "due":
        due(dry)
    elif args[0] == "check":
        check()
    else:
        sys.exit(__doc__)
