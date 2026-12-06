#!/usr/bin/env python3
"""Research today's trending AI/tech topics and write 3 Hinglish Reel scripts.

Step 1: Claude + web search finds verifiable, recent stories (with source URLs).
Step 2: Claude writes 3 scripts as JSON matching engine/make_reel.py's format,
        one per content pillar, and adds them to calendar.csv as status=review.

Nothing is auto-approved: a script stays "review" until you (or the approve
command) flip it to "ready", because news claims need a human glance.

Needs: pip install anthropic ; ANTHROPIC_API_KEY (or `ant auth login`).
Usage: python3 engine/generate_scripts.py [YYYY-MM-DD]
       python3 engine/generate_scripts.py kids [YYYY-MM-DD]   # one kids learning story
       python3 engine/generate_scripts.py approve YYYY-MM-DD
"""
import csv, json, os, sys, datetime as dt
from pathlib import Path
import anthropic

ROOT = Path(__file__).resolve().parent.parent
BRAND = json.loads((ROOT / "brand" / "brand.json").read_text())
MODEL = "claude-opus-5-5"
SLOTS = ["12:30", "18:30", "21:00"]  # IST; tune from weekly report data
client = anthropic.Anthropic()

SCENE = {"type": "object", "additionalProperties": False,
         "required": ["tag", "show", "say", "code"],
         "properties": {"tag": {"type": "string"}, "show": {"type": "string"},
                        "say": {"type": "string"}, "code": {"type": "string"}}}
LINE = {"type": "object", "additionalProperties": False, "required": ["show", "say"],
        "properties": {"show": {"type": "string"}, "say": {"type": "string"}}}
REEL = {"type": "object", "additionalProperties": False,
        "required": ["id", "pillar", "cover_title", "hook", "scenes", "cta", "caption", "hashtags", "fact_check"],
        "properties": {
            "id": {"type": "string"}, "pillar": {"type": "string"}, "cover_title": {"type": "string"},
            "hook": LINE, "scenes": {"type": "array", "items": SCENE}, "cta": LINE,
            "caption": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}},
            "fact_check": {"type": "array", "items": {"type": "string"}}}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reels"],
          "properties": {"reels": {"type": "array", "items": REEL}}}

STYLE = f"""You write scripts for {BRAND['name']} ({BRAND['handle']}), a faceless Instagram Reels
channel for Indian students and developers. Content pillars: {'; '.join(BRAND['pillars'])}.

Voice: friendly "bhai" energy, Hinglish in Roman script (no Devanagari), simple words, no cringe.
Format per reel (20–40 seconds spoken):
- hook: on-screen text of max 8 words that creates curiosity in the first second; say = 1 sentence.
- 3–5 scenes. show = max 10 words on screen; wrap 1–2 key words in *asterisks* to highlight.
  say = one or two short spoken sentences. code = a short code snippet (max 6 lines) or "".
  tag = 1–2 word label.
- cta: follow/save/share/comment prompt mentioning {BRAND['handle']}.
- caption: 300–700 chars, Hinglish, emojis OK, ends with a question to drive comments.
- hashtags: 8–12, mix of broad (#ai #java) and niche Hinglish/India tags, always include #techbhai.
- id: kebab-case slug starting r1-, r2-, r3-.
- fact_check: list every factual claim with the source URL that supports it.
Rules: only state facts the research supports; never invent statistics, prices, dates or
release names; no medical/financial promises; no copyrighted lyrics; no claims about real people
beyond what sources say. Prefer evergreen how-to value; news must still teach something useful."""


def research(day):
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "medium"},
        tools=[{"type": "web_search_20260209", "name": "web_search", "max_uses": 8}],
        messages=[{"role": "user", "content":
                   f"Today is {day}. Find the most talked-about stories of the last 72 hours in: "
                   "ChatGPT/OpenAI, Claude/Anthropic, Gemini/Google AI, big tech news, Java, AWS, developer tools. "
                   "Prefer official announcements and reputable outlets. Return 8 candidate topics, each with: "
                   "one-line summary, why Indian students/devs would care, and source URLs. "
                   "Mark anything you could not confirm from an official source as UNCONFIRMED."}])
    if msg.stop_reason == "refusal":
        raise SystemExit("research request was declined")
    return "\n".join(b.text for b in msg.content if b.type == "text")


def write_scripts(day, notes):
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=STYLE,
        messages=[{"role": "user", "content":
                   f"Date: {day}. Research notes:\n\n{notes}\n\n"
                   "Write exactly 3 reels: r1 = AI tools/news (ChatGPT, Claude or Gemini), "
                   "r2 = coding (Java or general dev; can be evergreen), r3 = AWS/cloud or tech news. "
                   "Skip any UNCONFIRMED story."}])
    if msg.stop_reason == "refusal":
        raise SystemExit("script request was declined")
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)["reels"]


KIDS = json.loads((ROOT / "brand" / "chhotugyaani.json").read_text())
ART = {"type": "array", "items": {"type": "string"}}
KLINE = {"type": "object", "additionalProperties": False, "required": ["art", "show", "say"],
         "properties": {"art": ART, "show": {"type": "string"}, "say": {"type": "string"}}}
KSCENE = {"type": "object", "additionalProperties": False, "required": ["tag", "art", "show", "say"],
          "properties": {"tag": {"type": "string"}, "art": ART, "show": {"type": "string"}, "say": {"type": "string"}}}
KSTORY = {"type": "object", "additionalProperties": False,
          "required": ["id", "pillar", "cover_title", "cover_art", "hook", "scenes", "learning", "cta",
                       "caption", "hashtags", "fact_check"],
          "properties": {"id": {"type": "string"}, "pillar": {"type": "string"}, "cover_title": {"type": "string"},
                         "cover_art": ART, "hook": KLINE, "scenes": {"type": "array", "items": KSCENE},
                         "learning": KLINE, "cta": KLINE, "caption": {"type": "string"},
                         "hashtags": ART, "fact_check": ART}}
KIDS_STYLE = f"""You write 45–60 second fun learning stories for {KIDS['name']} ({KIDS['handle']}), an Instagram and
YouTube channel for Indian children aged 4–10 and their parents. Series (use today's): {'; '.join(KIDS['pillars'])}.
Recurring characters: {'; '.join(f"{k}: {v}" for k, v in KIDS['characters'].items())}.

NARRATOR: {KIDS['voice']['narrator']}. Speak to the child directly and lovingly ("मेरे प्यारे बच्चों",
"पता है फिर क्या हुआ?", "अरे वाह!", "शाबाश!"). Gentle wonder, soft humour, short sentences, natural
pauses (use "..." and commas). End the cta like a mother saying goodbye ("कल फिर मिलेंगे, ढेर सारा प्यार!").

LANGUAGE (bilingual, important):
- say: simple spoken Hindi written in Devanagari, the way families talk, keeping everyday English words
  in Latin script (e.g. "Mitu ने बहुत सारे apples देखे"). Short sentences a 5-year-old follows.
- show (on screen, max 8 words): Hindi in Devanagari plus the English keyword in Latin; wrap the
  English keyword in *asterisks* so it is highlighted, e.g. "*Water Cycle*\nपानी का सफ़र".
- learning ("Aaj ka Gyaan"): line 1 = the English term or sentence in *asterisks*, line 2 = short Hindi
  meaning. Kids learn a fact AND an English word every episode.
- cover_title: Hindi question + English keyword. caption: Hindi first, then 1 English line for search,
  the learning, one question parents can ask the child, then "(AI voiceover)".

Structure: hook (a question or surprise) -> 4 story scenes -> learning card -> cta mentioning {KIDS['handle']}.
art = 1–3 emoji that illustrate the scene (drawn large as the picture). tag = "Kahani".
hashtags: 8–10, include #kidsstories #hindistories #kidslearning #chhotugyaani.
id: kebab-case starting k-. fact_check: the learning claim and why it is correct.
Safety: nothing scary, violent, or unsafe to imitate (no fire, knives, strangers, medicine, heights, water play
without an adult); no brands; no shaming; diverse names; science must be correct even when simplified.
Variety: each episode must feel different (new place, new problem, different joke); never reuse a story shape."""


def kids_main(day):
    out = ROOT / "content-kids" / day
    out.mkdir(parents=True, exist_ok=True)
    done = sorted(p.stem for p in (ROOT / "content-kids").glob("*/*.json"))
    pillar = KIDS["pillars"][dt.date.fromisoformat(day).toordinal() % len(KIDS["pillars"])]
    msg = client.beta.messages.create(
        model=MODEL, max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": KSTORY}},
        system=KIDS_STYLE,
        messages=[{"role": "user", "content": f"Date: {day}. Today's pillar: {pillar}. "
                   f"Stories already made (do not repeat the topic): {', '.join(done) or 'none'}. "
                   "Write one new story."}])
    if msg.stop_reason == "refusal":
        raise SystemExit("story request was declined")
    r = json.loads(next(b.text for b in msg.content if b.type == "text"))
    r["brand"], r["slot"] = "chhotugyaani", "19:30"
    (out / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
    with open(ROOT / "calendar.csv", "a", newline="") as f:
        csv.writer(f).writerow([day, "19:30", r["id"], r["pillar"], r["cover_title"].replace("\n", " "),
                                "ready" if os.environ.get("AUTO_APPROVE") == "1" else "review", "chhotugyaani"])
    print(f"wrote {out / (r['id'] + '.json')}")


def main(day):
    out = ROOT / "content" / day
    out.mkdir(parents=True, exist_ok=True)
    notes = research(day)
    (out / "research.md").write_text(notes)
    reels = write_scripts(day, notes)
    cal = ROOT / "calendar.csv"
    with open(cal, "a", newline="") as f:
        w = csv.writer(f)
        for slot, r in zip(SLOTS, reels):
            r["slot"] = slot
            for sc in r["scenes"]:
                if not sc.get("code"):
                    sc.pop("code", None)
            (out / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
            w.writerow([day, slot, r["id"], r["pillar"], r["cover_title"].replace("\n", " "),
                        "ready" if os.environ.get("AUTO_APPROVE") == "1" else "review", "brand"])
            print(f"wrote {out / (r['id'] + '.json')}")


def approve(day):
    cal = ROOT / "calendar.csv"
    rows = list(csv.DictReader(open(cal)))
    for r in rows:
        if r["date"] == day and r["status"] == "review":
            r["status"] = "ready"
    with open(cal, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(f"approved {day}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "approve":
        approve(a[1])
    elif a and a[0] == "kids":
        kids_main(a[1] if len(a) > 1 else (dt.date.today() + dt.timedelta(days=1)).isoformat())
    else:
        main(a[0] if a else (dt.date.today() + dt.timedelta(days=1)).isoformat())
