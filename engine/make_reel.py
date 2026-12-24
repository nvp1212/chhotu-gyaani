#!/usr/bin/env python3
"""Render a faceless 9:16 Hinglish Reel from a script JSON.

Output (next to the JSON, in <reel_id>/):
  reel.mp4     1080x1920, 30fps, H.264 + AAC (Instagram Reels spec)
  cover.jpg    1080x1920 cover image
  subtitles.srt
  caption.txt  caption + hashtags, ready to paste or publish via API

Voice providers (env TTS_PROVIDER):
  espeak      offline robotic draft voice (default, no key needed)
  elevenlabs  ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID  (best Hinglish quality)
  openai      OPENAI_API_KEY, OPENAI_TTS_VOICE (default "alloy")

Usage: python3 engine/make_reel.py content/2026-12-02/r1-ai-tools.json
"""
import json, os, subprocess, sys, textwrap, tempfile, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
def _font(name, *system):
    """Bundled font if present, else the system copy (GitHub runner installs them with apt)."""
    for c in [ROOT / "fonts" / name, *map(Path, system)]:
        if c.exists():
            return str(c)
    raise SystemExit(f"font {name} not found; install fonts-inter fonts-noto-core fonts-noto-color-emoji fonts-dejavu-core")


FONT_EMOJI = _font("NotoColorEmoji.ttf", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")


def load_brand(name="brand"):
    global BRAND, C
    BRAND = json.loads((ROOT / "brand" / f"{name}.json").read_text())
    C = {k: hex2rgb(v) for k, v in BRAND["colors"].items()}



W, H = 1080, 1920
FONT_BOLD = _font("Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Bold.otf")
FONT_SEMI = _font("Inter-SemiBold.otf", "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf")
FONT_MONO = _font("DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf")


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


load_brand()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed:\n{r.stderr[-2000:]}")
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]).strip())


# ---------------------------------------------------------------- voice
def tts(text, out_wav):
    provider = os.environ.get("TTS_PROVIDER") or (
        "elevenlabs" if os.environ.get("ELEVENLABS_API_KEY") else
        "openai" if os.environ.get("OPENAI_API_KEY") else "edge")
    provider = provider.lower()
    if provider == "edge":
        # Free Microsoft neural voices (pip install edge-tts). Unofficial free service: if it is
        # unreachable we fall back to the offline espeak voice so the pipeline never stops.
        vc = BRAND.get("voice", {})
        voice = os.environ.get("EDGE_VOICE") or vc.get("edge_voice", "hi-IN-MadhurNeural")
        mp3 = Path(str(out_wav) + ".mp3")
        r = subprocess.run(["edge-tts", "--voice", voice, f"--rate={vc.get('rate', '-5%')}",
                            f"--pitch={vc.get('pitch', '+0Hz')}", "--text", text,
                            "--write-media", str(mp3)], capture_output=True, text=True)
        if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 0:
            run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", str(out_wav)])
            mp3.unlink()
            return
        print("  edge voice unavailable, using offline draft voice")
        mp3.unlink(missing_ok=True)
        provider = "espeak"
    if provider == "espeak":
        voice = os.environ.get("ESPEAK_VOICE", "hi" if BRAND.get("style") == "kids" else "en-us")
        run(["espeak-ng", "-v", voice, "-s", os.environ.get("ESPEAK_SPEED", "160"),
             "-w", str(out_wav), text])
        return
    import requests
    mp3 = Path(str(out_wav) + ".mp3")
    if provider == "elevenlabs":
        vid = os.environ["ELEVENLABS_VOICE_ID"]
        r = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
            headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
            json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")},
            timeout=120)
    elif provider == "openai":
        r = requests.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
            json={"model": os.environ.get("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
                  "voice": os.environ.get("OPENAI_TTS_VOICE", "alloy"), "input": text,
                  "instructions": "Energetic Indian tech creator speaking Hinglish."},
            timeout=120)
    else:
        raise SystemExit(f"Unknown TTS_PROVIDER {provider}")
    r.raise_for_status()
    mp3.write_bytes(r.content)
    run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", str(out_wav)])
    mp3.unlink()


# ---------------------------------------------------------------- frames
def background():
    img = Image.new("RGB", (W, H), C["bg"])
    d = ImageDraw.Draw(img)
    top, bot = C["bg"], C["bg2"]
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    if BRAND.get("style") == "kids":
        return img
    # subtle grid = "tech" texture
    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=tuple(min(255, c + 10) for c in C["bg"]), width=1)
    for y in range(0, H, 90):
        d.line([(0, y), (W, y)], fill=tuple(min(255, c + 10) for c in C["bg"]), width=1)
    return img


FONT_DEVA = _font("NotoSansDevanagari-Bold.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf")
_FONTS = {}


def font(path, size):
    if (path, size) not in _FONTS:
        _FONTS[(path, size)] = ImageFont.truetype(path, size)
    return _FONTS[(path, size)]


def is_deva(ch):
    return "\u0900" <= ch <= "\u097f" or ch in "\u200c\u200d"


def segments(text):
    """Split text into runs: Hindi (Devanagari font) vs everything else (Inter). Spaces stay with the run."""
    runs, cur, deva = [], "", None
    for ch in text:
        d = is_deva(ch) if not ch.isspace() else deva
        if deva is None or d == deva or ch.isspace():
            cur += ch
            deva = d if deva is None else deva
        else:
            runs.append((cur, deva))
            cur, deva = ch, d
    if cur:
        runs.append((cur, bool(deva)))
    return runs


def mlen(draw, text, path, size):
    return sum(draw.textlength(t, font=font(FONT_DEVA if dv else path, size)) for t, dv in segments(text))


def mdraw(draw, x, y, text, path, size, fill):
    """Draw mixed Hindi/English text with a shared baseline; returns end x."""
    base = y + int(size * 0.95)
    for t, dv in segments(text):
        f = font(FONT_DEVA if dv else path, size)
        draw.text((x, base), t, font=f, fill=fill, anchor="ls")
        x += draw.textlength(t, font=f)
    return x


def mdraw_center(draw, cx, y, text, path, size, fill):
    return mdraw(draw, cx - mlen(draw, text, path, size) / 2, y, text, path, size, fill)


def fit_text(draw, text, font_path, max_w, max_h, start=120, min_size=44):
    """Largest size where word-wrapped text fits the box. Returns (font, lines, line_height)."""
    size = start
    while True:
        lines = []
        for para in text.split("\n"):
            line = ""
            for word in para.split(" "):
                trial = (line + " " + word).strip()
                if line and mlen(draw, trial.replace("*", ""), font_path, size) > max_w:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            lines.append(line)
        lh = int(size * 1.3)
        fits = lh * len(lines) <= max_h and all(mlen(draw, l.replace("*", ""), font_path, size) <= max_w for l in lines)
        if fits or size <= min_size:
            return font(font_path, size), lines, lh
        size -= 4


def draw_center(draw, text, font_path, box, color, start=120, highlight=None):
    x0, y0, x1, y1 = box
    f, lines, lh = fit_text(draw, text, font_path, x1 - x0, y1 - y0, start)
    size = f.size
    y = y0 + ((y1 - y0) - lh * len(lines)) // 2
    in_span = False
    for line in lines:
        x = x0 + ((x1 - x0) - mlen(draw, line.replace("*", ""), font_path, size)) / 2
        for i, word in enumerate(line.split(" ")):
            opens, closes = word.startswith("*"), word.endswith("*") and len(word) > 1
            hot = highlight and (in_span or opens)
            wd = word.strip("*") + (" " if i < len(line.split(" ")) - 1 else "")
            x = mdraw(draw, x, y, wd, font_path, size, highlight if hot else color)
            in_span = (in_span or opens) and not closes
        y += lh


def emoji_art(img, chars, cx, cy, size):
    """Draw colour emoji as big friendly illustrations (Noto renders at 109px; we scale)."""
    f = ImageFont.truetype(FONT_EMOJI, 109)
    n = len(chars)
    gap = size * 1.05
    x = cx - gap * (n - 1) / 2
    for ch in chars:
        tile = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        tile = tile.resize((size, size), Image.LANCZOS)
        img.paste(tile, (int(x - size / 2), int(cy - size / 2)), tile)
        x += gap


def kids_layers(scene, idx, total, kind):
    """Split a kids scene into a sky/ground base and a text overlay for animation."""
    base = background()
    d = ImageDraw.Draw(base)
    d.rectangle([0, H - 420, W, H], fill=(126, 200, 80))
    d.ellipse([-200, H - 520, W + 200, H - 300], fill=(126, 200, 80))
    if any(c in "".join(scene.get("art", [])) for c in "🌙🦉😴"):   # night scenes
        for y in range(0, H - 420):
            t = y / (H - 420)
            d.line([(0, y), (W, y)], fill=(int(30 + 40 * t), int(40 + 50 * t), int(90 + 60 * t)))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    hf = ImageFont.truetype(FONT_BOLD, 40)
    od.rounded_rectangle([60, 100, 60 + od.textlength(BRAND["name"], font=hf) + 60, 180], radius=40, fill=C["accent"])
    od.text((90, 140), BRAND["name"], font=hf, fill=(255, 255, 255), anchor="lm")
    if scene.get("tag"):
        tf = ImageFont.truetype(FONT_BOLD, 34)
        tw = od.textlength(scene["tag"].upper(), font=tf)
        od.rounded_rectangle([W - 60 - tw - 48, 105, W - 60, 175], radius=35, fill=C["accent2"])
        od.text((W - 60 - tw / 2 - 24, 140), scene["tag"].upper(), font=tf, fill=C["text"], anchor="mm")
    learn = kind == "learn"
    card = (70, 880, W - 70, 1250)
    od.rounded_rectangle(card, radius=50, fill=(255, 249, 196) if learn else (255, 255, 255),
                         outline=C["accent"] if learn else None, width=8 if learn else 0)
    draw_center(od, scene.get("show", ""), FONT_BOLD, (card[0] + 50, card[1] + 40, card[2] - 50, card[3] - 40),
                C["text"], 100, highlight=C["accent"])
    say = scene["say"]
    sf, slines, slh = fit_text(od, say, FONT_SEMI, W - 180, 300, 50, 32)
    box_h = slh * len(slines) + 56
    y0 = 1310
    od.rounded_rectangle([60, y0, W - 60, y0 + box_h], radius=30, fill=(43, 45, 66))
    y = y0 + 28
    for line in slines:
        mdraw_center(od, W // 2, y, line, FONT_SEMI, sf.size, (255, 255, 255))
        y += slh
    od.rounded_rectangle([60, H - 120, W - 60, H - 104], radius=8, fill=(255, 255, 255))
    od.rounded_rectangle([60, H - 120, 60 + int((W - 120) * (idx + 1) / total), H - 104], radius=8, fill=C["accent"])
    f = ImageFont.truetype(FONT_EMOJI, 109)
    tiles = []
    for ch in scene.get("art", ["📖"]):
        tile = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        tiles.append(tile.resize((300, 300), Image.LANCZOS))
    return base, ov, tiles


def kids_frame(scene, idx, total, out_png, kind):
    img = background()
    d = ImageDraw.Draw(img)
    # sun + clouds = storybook sky
    d.ellipse([W - 260, 230, W - 80, 410], fill=(255, 214, 102))
    for cx, cy in [(220, 330), (620, 260)]:
        for dx, dy, r in [(-70, 10, 55), (0, -15, 70), (75, 10, 55)]:
            d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=(255, 255, 255))
    d.rectangle([0, H - 420, W, H], fill=(126, 200, 80))
    d.ellipse([-200, H - 520, W + 200, H - 300], fill=(126, 200, 80))
    # header pill
    hf = ImageFont.truetype(FONT_BOLD, 40)
    d.rounded_rectangle([60, 100, 60 + d.textlength(BRAND["name"], font=hf) + 60, 180], radius=40, fill=C["accent"])
    d.text((90, 140), BRAND["name"], font=hf, fill=(255, 255, 255), anchor="lm")
    if scene.get("tag"):
        tf = ImageFont.truetype(FONT_BOLD, 34)
        tw = d.textlength(scene["tag"].upper(), font=tf)
        d.rounded_rectangle([W - 60 - tw - 48, 105, W - 60, 175], radius=35, fill=C["accent2"])
        d.text((W - 60 - tw / 2 - 24, 140), scene["tag"].upper(), font=tf, fill=C["text"], anchor="mm")
    learn = kind == "learn"
    emoji_art(img, scene.get("art", ["📖"]), W // 2, 640, 300 if len(scene.get("art", [])) <= 2 else 230)
    d = ImageDraw.Draw(img)
    card = (70, 860, W - 70, 1250)
    d.rounded_rectangle(card, radius=50, fill=(255, 249, 196) if learn else (255, 255, 255),
                        outline=C["accent"] if learn else None, width=8 if learn else 0)
    draw_center(d, scene.get("show", ""), FONT_BOLD, (card[0] + 50, card[1] + 40, card[2] - 50, card[3] - 40),
                C["text"], 100, highlight=C["accent"])
    say = scene["say"]
    sf, slines, slh = fit_text(d, say, FONT_SEMI, W - 180, 300, 50, 32)
    box_h = slh * len(slines) + 56
    y0 = 1310
    d.rounded_rectangle([60, y0, W - 60, y0 + box_h], radius=30, fill=(43, 45, 66))
    y = y0 + 28
    for line in slines:
        mdraw_center(d, W // 2, y, line, FONT_SEMI, sf.size, (255, 255, 255))
        y += slh
    d.rounded_rectangle([60, H - 120, W - 60, H - 104], radius=8, fill=(255, 255, 255))
    d.rounded_rectangle([60, H - 120, 60 + int((W - 120) * (idx + 1) / total), H - 104], radius=8, fill=C["accent"])
    img.save(out_png)


def frame(scene, idx, total, out_png, kind="body"):
    if BRAND.get("style") == "kids":
        return kids_frame(scene, idx, total, out_png, scene.get("_kind", kind))
    img = background()
    d = ImageDraw.Draw(img)
    handle = BRAND["handle"]
    # top bar
    d.rounded_rectangle([60, 110, 60 + 80, 190], radius=20, fill=C["accent"])
    d.text((100, 150), BRAND["logo_text"], font=ImageFont.truetype(FONT_BOLD, 40), fill=C["bg"], anchor="mm")
    d.text((165, 150), handle, font=ImageFont.truetype(FONT_SEMI, 40), fill=C["text"], anchor="lm")
    if scene.get("tag"):
        tf = ImageFont.truetype(FONT_BOLD, 34)
        tw = d.textlength(scene["tag"].upper(), font=tf)
        d.rounded_rectangle([W - 60 - tw - 48, 115, W - 60, 185], radius=35, fill=C["accent2"])
        d.text((W - 60 - tw / 2 - 24, 150), scene["tag"].upper(), font=tf, fill=C["bg"], anchor="mm")

    show = scene.get("show", "")
    if kind == "hook":
        draw_center(d, show, FONT_BOLD, (70, 420, W - 70, 1180), C["text"], 140, highlight=C["accent"])
    elif scene.get("code"):
        draw_center(d, show, FONT_BOLD, (70, 300, W - 70, 560), C["text"], 90, highlight=C["accent"])
        d.rounded_rectangle([60, 600, W - 60, 1220], radius=28, fill=(13, 17, 23))
        for i, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse([100 + i * 44, 635, 128 + i * 44, 663], fill=col)
        f, lines, lh = fit_text(d, scene["code"], FONT_MONO, W - 200, 480, 54, 28)
        y = 700
        for line in scene["code"].split("\n"):
            d.text((100, y), line, font=f, fill=(201, 209, 217))
            y += lh
    else:
        draw_center(d, show, FONT_BOLD, (70, 380, W - 70, 1220), C["text"], 120, highlight=C["accent"])

    # burned-in subtitle (what the voice says) — Reels are watched muted
    say = scene["say"]
    sf, slines, slh = fit_text(d, say, FONT_SEMI, W - 180, 330, 54, 34)
    box_h = slh * len(slines) + 60
    y0 = 1330
    d.rounded_rectangle([60, y0, W - 60, y0 + box_h], radius=28, fill=(0, 0, 0))
    y = y0 + 30
    for line in slines:
        mdraw_center(d, W // 2, y, line, FONT_SEMI, sf.size, C["sub"])
        y += slh
    # progress bar (keeps viewers to the end)
    d.rounded_rectangle([60, H - 140, W - 60, H - 126], radius=7, fill=(50, 50, 70))
    d.rounded_rectangle([60, H - 140, 60 + int((W - 120) * (idx + 1) / total), H - 126], radius=7, fill=C["accent"])
    img.save(out_png)


def cover(title, out_jpg, art=None):
    if BRAND.get("style") == "kids":
        kids_frame({"show": title, "say": BRAND["tagline"], "art": art or ["📖"]}, 0, 1, out_jpg + ".png", "cover")
        Image.open(out_jpg + ".png").convert("RGB").save(out_jpg, quality=92)
        os.remove(out_jpg + ".png")
        return
    img = background()
    d = ImageDraw.Draw(img)
    # keep text inside the 1080x1350 centre-safe zone (profile grid crops to 4:5 / 3:4)
    d.rounded_rectangle([90, 420, W - 90, 1500], radius=40, outline=C["accent"], width=8)
    draw_center(d, title, FONT_BOLD, (140, 480, W - 140, 1300), C["text"], 150, highlight=C["accent"])
    d.text((W // 2, 1400), BRAND["handle"], font=ImageFont.truetype(FONT_SEMI, 48), fill=C["accent2"], anchor="mm")
    img.convert("RGB").save(out_jpg, quality=92)


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


# ---------------------------------------------------------------- main
def build(script_path):
    script_path = Path(script_path)
    s = json.loads(script_path.read_text())
    load_brand(s.get("brand", "brand"))
    out = script_path.parent / s["id"]
    out.mkdir(parents=True, exist_ok=True)
    scenes = [dict(s["hook"], _kind="hook")] + s["scenes"]
    if s.get("learning"):
        scenes.append(dict(s["learning"], _kind="learn", tag=s["learning"].get("tag", "Aaj ka Gyaan")))
    scenes.append(dict(s["cta"], _kind="cta"))
    tmp = Path(tempfile.mkdtemp(prefix="reel_"))
    segs, t, srt = [], 0.0, []
    for i, sc in enumerate(scenes):
        wav, png, mp4 = tmp / f"{i}.wav", tmp / f"{i}.png", tmp / f"{i}.mp4"
        tts(sc.get("voice", sc["say"]), wav)
        pause = BRAND.get("voice", {}).get("pause_s", 0.35)  # storyteller breath between lines
        dur = duration(wav) + pause
        if BRAND.get("style") == "kids" and BRAND.get("animated", True):
            import cartoon
            base, ov, tiles = kids_layers(sc, i, len(scenes), sc.get("_kind", "body"))
            cartoon.animate_scene(base, ov, tiles, sc, wav, dur, mp4, W, H, pause=pause)
            segs.append(mp4)
            srt.append(f"{i + 1}\n{srt_time(t)} --> {srt_time(t + dur)}\n{sc['say']}\n")
            t += dur
            continue
        frame(sc, i, len(scenes), png, sc.get("_kind", "body"))
        # gentle push-in so the frame is never static
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(wav),
             "-filter_complex",
             f"[0:v]scale=1188:2112,zoompan=z='min(1+0.0006*on,1.08)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,format=yuv420p[v];"
             f"[1:a]apad=pad_dur={pause},aresample=44100[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
             "-ac", "2", str(mp4)])
        segs.append(mp4)
        srt.append(f"{i + 1}\n{srt_time(t)} --> {srt_time(t + dur)}\n{sc['say']}\n")
        t += dur
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs))
    joined = tmp / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
    mcfg = BRAND.get("music", {})
    music = ROOT / mcfg.get("file", "brand/music.mp3")  # only music the channel owns (see make_music.py)
    mvol = mcfg.get("volume", 0.12)
    final = out / "reel.mp4"
    if music.exists():
        run(["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(music), "-filter_complex",
             f"[1:a]volume={mvol}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)])
    else:
        run(["ffmpeg", "-y", "-i", str(joined), "-c", "copy", "-movflags", "+faststart", str(final)])
    (out / "subtitles.srt").write_text("\n".join(srt))
    cover(s["cover_title"], str(out / "cover.jpg"), s.get("cover_art"))
    (out / "caption.txt").write_text(s["caption"].strip() + "\n\n" + " ".join(s["hashtags"]) + "\n")
    shutil.rmtree(tmp)
    print(f"OK {final}  {t:.1f}s  ({len(scenes)} scenes)")
    return final


if __name__ == "__main__":
    for p in sys.argv[1:]:
        build(p)
