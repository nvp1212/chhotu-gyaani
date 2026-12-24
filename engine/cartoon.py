"""Original cartoon characters for Chhotu Gyaani, drawn in code (free, channel-owned).

Characters: chhotu (curious kid), mitu (friendly robot), tipu (water drop).
Each is drawn at 2x and downscaled for smooth edges; poses are cached so a
60-second episode renders quickly.

animate_scene() writes one scene as an animated MP4: blinking, mouth moving with
the narration volume, waving/gesturing arms, bouncing, drifting clouds, and
rain / snow / stars depending on the story.
"""
import math, random, subprocess
from functools import lru_cache
from PIL import Image, ImageDraw

SS = 2                    # supersampling factor
CW, CH = 420, 560         # character canvas at 1x
SKIN = (255, 205, 160)
OUT = (60, 45, 40)        # soft outline colour


def _arm(d, sx, sy, ang, length, width, color, hand):
    ex, ey = sx + length * math.cos(ang), sy + length * math.sin(ang)
    d.line([(sx, sy), (ex, ey)], fill=color, width=width)
    r = width // 2
    d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=color)
    hr = int(width * 0.75)
    d.ellipse([ex - hr, ey - hr, ex + hr, ey + hr], fill=hand, outline=OUT, width=3 * SS)


def _eyes(d, cx, cy, gap, r, blink, look=0):
    for sgn in (-1, 1):
        x = cx + sgn * gap
        if blink:
            d.arc([x - r, cy - r * 0.6, x + r, cy + r * 0.6], 200, 340, fill=OUT, width=5 * SS)
            continue
        d.ellipse([x - r, cy - r * 1.15, x + r, cy + r * 1.15], fill=(255, 255, 255), outline=OUT, width=3 * SS)
        pr = r * 0.6
        px = x + look * r * 0.25
        d.ellipse([px - pr, cy - pr + r * 0.1, px + pr, cy + pr + r * 0.1], fill=(40, 30, 30))
        hr = pr * 0.35
        d.ellipse([px + pr * 0.2, cy - pr * 0.5, px + pr * 0.2 + hr * 2, cy - pr * 0.5 + hr * 2], fill=(255, 255, 255))


def _mouth(d, cx, cy, w, level, lip=(200, 60, 70)):
    if level == 0:
        d.arc([cx - w, cy - w * 0.7, cx + w, cy + w * 0.5], 20, 160, fill=OUT, width=5 * SS)
        return
    h = w * (0.35 + 0.3 * level)
    d.chord([cx - w * 0.8, cy - h * 0.35, cx + w * 0.8, cy + h], 0, 180, fill=lip, outline=OUT, width=3 * SS)
    d.ellipse([cx - w * 0.4, cy + h * 0.35, cx + w * 0.4, cy + h * 0.95], fill=(255, 130, 140))


def _chhotu(level, blink, arm):
    W, H = CW * SS, CH * SS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = W // 2
    s = SS
    # legs + shoes
    for sgn in (-1, 1):
        x = cx + sgn * 38 * s
        d.rounded_rectangle([x - 20 * s, 400 * s, x + 20 * s, 515 * s], radius=14 * s, fill=SKIN, outline=OUT, width=3 * s)
        d.rounded_rectangle([x - 34 * s + sgn * 8 * s, 500 * s, x + 30 * s + sgn * 8 * s, 535 * s], radius=16 * s,
                            fill=(230, 57, 70), outline=OUT, width=3 * s)
    d.rounded_rectangle([cx - 78 * s, 385 * s, cx + 78 * s, 445 * s], radius=18 * s, fill=(40, 70, 140), outline=OUT, width=3 * s)
    # arms behind body edge
    shoulder_y = 290 * s
    _arm(d, cx - 80 * s, shoulder_y, math.radians(110), 120 * s, 34 * s, (255, 107, 107), SKIN)
    _arm(d, cx + 80 * s, shoulder_y, math.radians(arm), 120 * s, 34 * s, (255, 107, 107), SKIN)
    # t-shirt
    d.rounded_rectangle([cx - 92 * s, 265 * s, cx + 92 * s, 410 * s], radius=40 * s, fill=(255, 107, 107), outline=OUT, width=3 * s)
    st = [(cx + math.cos(math.radians(-90 + i * 36)) * (30 if i % 2 == 0 else 13) * s,
           335 * s + math.sin(math.radians(-90 + i * 36)) * (30 if i % 2 == 0 else 13) * s) for i in range(10)]
    d.polygon(st, fill=(255, 210, 63))
    # head
    hy, hr = 160 * s, 118 * s
    for sgn in (-1, 1):
        d.ellipse([cx + sgn * hr - 22 * s, hy - 10 * s, cx + sgn * hr + 22 * s, hy + 34 * s], fill=SKIN, outline=OUT, width=3 * s)
    d.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], fill=SKIN, outline=OUT, width=3 * s)
    # hair: cap + fringe + tuft
    d.chord([cx - hr - 4 * s, hy - hr - 8 * s, cx + hr + 4 * s, hy + hr * 0.5], 180, 360, fill=(55, 35, 25))
    for i in range(5):
        x = cx - 90 * s + i * 45 * s
        d.ellipse([x - 28 * s, hy - 62 * s, x + 28 * s, hy - 18 * s], fill=(55, 35, 25))
    d.polygon([(cx - 10 * s, hy - hr - 4 * s), (cx + 30 * s, hy - hr - 40 * s), (cx + 26 * s, hy - hr + 10 * s)], fill=(55, 35, 25))
    # face
    for sgn in (-1, 1):
        d.arc([cx + sgn * 42 * s - 20 * s, hy - 26 * s, cx + sgn * 42 * s + 20 * s, hy - 6 * s], 200, 340, fill=(55, 35, 25), width=5 * s)
    _eyes(d, cx, hy + 14 * s, 42 * s, 20 * s, blink)
    for sgn in (-1, 1):
        d.ellipse([cx + sgn * 72 * s - 18 * s, hy + 48 * s, cx + sgn * 72 * s + 18 * s, hy + 66 * s], fill=(255, 150, 150))
    _mouth(d, cx, hy + 66 * s, 30 * s, level)
    return im


def _mitu(level, blink, arm):
    W, H = CW * SS, CH * SS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, s = W // 2, SS
    metal, dark = (150, 190, 230), (70, 100, 140)
    # wheels
    for sgn in (-1, 1):
        x = cx + sgn * 50 * s
        d.ellipse([x - 32 * s, 470 * s, x + 32 * s, 534 * s], fill=(60, 60, 75), outline=OUT, width=3 * s)
        d.ellipse([x - 12 * s, 490 * s, x + 12 * s, 514 * s], fill=(180, 180, 190))
    _arm(d, cx - 95 * s, 330 * s, math.radians(110), 110 * s, 26 * s, dark, (255, 183, 3))
    _arm(d, cx + 95 * s, 330 * s, math.radians(arm), 110 * s, 26 * s, dark, (255, 183, 3))
    d.rounded_rectangle([cx - 100 * s, 290 * s, cx + 100 * s, 480 * s], radius=36 * s, fill=metal, outline=OUT, width=3 * s)
    hx, hy = cx, 395 * s
    d.polygon([(hx, hy + 22 * s), (hx - 26 * s, hy - 4 * s), (hx - 14 * s, hy - 20 * s), (hx, hy - 8 * s),
               (hx + 14 * s, hy - 20 * s), (hx + 26 * s, hy - 4 * s)], fill=(255, 90, 110))
    # neck + head
    d.rectangle([cx - 20 * s, 262 * s, cx + 20 * s, 296 * s], fill=dark)
    d.rounded_rectangle([cx - 130 * s, 70 * s, cx + 130 * s, 270 * s], radius=50 * s, fill=metal, outline=OUT, width=3 * s)
    d.line([(cx, 70 * s), (cx, 22 * s)], fill=dark, width=8 * s)
    glow = (255, 90, 90) if level else (255, 200, 60)
    d.ellipse([cx - 18 * s, 4 * s, cx + 18 * s, 40 * s], fill=glow, outline=OUT, width=3 * s)
    for sgn in (-1, 1):
        d.rounded_rectangle([cx + sgn * 130 * s - 14 * s, 140 * s, cx + sgn * 130 * s + 14 * s, 200 * s], radius=10 * s, fill=dark)
    # screen face
    d.rounded_rectangle([cx - 105 * s, 95 * s, cx + 105 * s, 248 * s], radius=36 * s, fill=(25, 40, 70))
    cyan = (90, 230, 255)
    for sgn in (-1, 1):
        x = cx + sgn * 45 * s
        if blink:
            d.rounded_rectangle([x - 22 * s, 148 * s, x + 22 * s, 156 * s], radius=4 * s, fill=cyan)
        else:
            d.rounded_rectangle([x - 20 * s, 122 * s, x + 20 * s, 172 * s], radius=18 * s, fill=cyan)
    bars = [0.4, 0.8, 1.0, 0.8, 0.4]
    for i, b in enumerate(bars):
        x = cx - 50 * s + i * 25 * s
        h = (4 + level * 9 * b) * s
        d.rounded_rectangle([x - 7 * s, 212 * s - h, x + 7 * s, 212 * s + h], radius=5 * s, fill=cyan)
    return im


def _tipu(level, blink, arm):
    W, H = CW * SS, CH * SS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, s = W // 2, SS
    r, cy = 150 * s, 360 * s
    blue = (80, 170, 255)
    _arm(d, cx - r + 20 * s, cy + 20 * s, math.radians(130), 60 * s, 22 * s, blue, blue)
    _arm(d, cx + r - 20 * s, cy + 20 * s, math.radians(arm), 60 * s, 22 * s, blue, blue)
    dist = 1.9 * r
    a = math.acos(r / dist)
    pts = [(cx, cy - dist)]
    start = -90 + math.degrees(a)            # right tangent point, then round the bottom
    for k in range(0, 61):
        ang = math.radians(start + k * (360 - 2 * math.degrees(a)) / 60)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=blue)
    d.line(pts + [pts[0]], fill=OUT, width=3 * s, joint="curve")
    d.ellipse([cx - 95 * s, cy - 120 * s, cx - 55 * s, cy - 50 * s], fill=(210, 240, 255))
    _eyes(d, cx, cy - 10 * s, 45 * s, 24 * s, blink)
    for sgn in (-1, 1):
        d.ellipse([cx + sgn * 80 * s - 18 * s, cy + 30 * s, cx + sgn * 80 * s + 18 * s, cy + 48 * s], fill=(255, 160, 190))
    _mouth(d, cx, cy + 50 * s, 32 * s, level)
    return im


DRAW = {"chhotu": _chhotu, "mitu": _mitu, "tipu": _tipu}


@lru_cache(maxsize=512)
def pose(who, level, blink, arm):
    big = DRAW[who](level, blink, arm)
    return big.resize((CW, CH), Image.LANCZOS)


def who_for(scene):
    t = (scene.get("say", "") + " " + scene.get("show", "")).lower()
    if scene.get("who"):
        return scene["who"]
    if "mitu" in t or "robot" in t:
        return "mitu"
    if "tipu" in t or "बूंद" in t or "boond" in t:
        return "tipu"
    return "chhotu"


def loudness(wav, fps, frames):
    """Per-frame narration loudness (0..3) used for lip sync."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    import numpy as np
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    step = 16000 / fps
    rms = [float(np.sqrt(np.mean(a[int(i * step):int((i + 1) * step)] ** 2))) if int(i * step) < len(a) else 0.0
           for i in range(frames)]
    ref = (np.percentile([x for x in rms if x > 0] or [1], 90) or 1)
    out, prev = [], 0
    for x in rms:
        v = x / ref
        lvl = 0 if v < 0.12 else 1 if v < 0.45 else 2 if v < 0.8 else 3
        if abs(lvl - prev) > 1:          # smooth jumps so the mouth doesn't flicker
            lvl = prev + (1 if lvl > prev else -1)
        out.append(lvl)
        prev = lvl
    return out


def _cloud(d, cx, cy, k=1.0):
    for dx, dy, r in [(-70, 10, 55), (0, -15, 70), (75, 10, 55)]:
        d.ellipse([cx + (dx - r) * k, cy + (dy - r) * k, cx + (dx + r) * k, cy + (dy + r) * k], fill=(255, 255, 255))


def animate_scene(base, overlay, art_tiles, scene, wav, dur, out_mp4, W, H, fps=30, pause=0.4):
    """base: RGB sky/ground; overlay: RGBA text card etc.; art_tiles: list of RGBA emoji images."""
    frames = int(math.ceil(dur * fps))
    lv = loudness(wav, fps, frames)
    who = who_for(scene)
    kind = scene.get("_kind", "body")
    waving = kind in ("hook", "cta")
    art_s = "".join(scene.get("art", []))
    weather = "rain" if any(c in art_s for c in "🌧☔💧") else "snow" if any(c in art_s for c in "🎄⛄❄🎅") else \
        "stars" if any(c in art_s for c in "🌙⭐🦉😴") else None
    rnd = random.Random(hash(scene.get("say", "")) & 0xffff)
    drops = [(rnd.uniform(0, W), rnd.uniform(0, 860), rnd.uniform(0.6, 1.2)) for _ in range(60)]
    stars = [(rnd.uniform(0, W), rnd.uniform(200, 800), rnd.uniform(0, 6.28)) for _ in range(30)]
    blink_at = set()
    t = rnd.uniform(0.5, 1.5)
    while t < dur:
        f0 = int(t * fps)
        blink_at.update(range(f0, f0 + 4))
        t += rnd.uniform(2.0, 4.0)
    # layout: character on the left, story art on the right
    char_x, char_y = 40, 330
    n = max(1, len(art_tiles))
    art_cx = 735
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
         "-i", str(wav), "-filter_complex", f"[1:a]apad=pad_dur={pause},aresample=44100[a]", "-map", "0:v", "-map", "[a]",
         "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-ac", "2", str(out_mp4)], stdin=subprocess.PIPE)
    for f in range(frames):
        t = f / fps
        img = base.copy()
        d = ImageDraw.Draw(img)
        if weather == "stars":
            for sx, sy, ph in stars:
                r = 4 + 3 * math.sin(t * 3 + ph)
                d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 245, 180))
        else:
            pr = 90 + 6 * math.sin(t * 2)
            d.ellipse([W - 170 - pr, 320 - pr, W - 170 + pr, 320 + pr], fill=(255, 214, 102))
        _cloud(d, (220 + t * 25) % (W + 300) - 150, 300)
        _cloud(d, (640 + t * 15) % (W + 300) - 150, 240, 0.8)
        # story art: pop in, then gentle bob
        pop = min(1.0, t / 0.35)
        pop = 1 - (1 - pop) ** 3
        size0 = 250 if n <= 2 else 190
        gap = size0 * 1.05
        for i, tile in enumerate(art_tiles):
            sz = max(8, int(size0 * (0.6 + 0.4 * pop)))
            tl = tile.resize((sz, sz), Image.LANCZOS)
            x = art_cx - gap * (n - 1) / 2 + i * gap
            y = 600 + 14 * math.sin(t * 2.4 + i * 1.3)
            img.paste(tl, (int(x - sz / 2), int(y - sz / 2)), tl)
        # character
        if waving:
            arm = int(-60 + 28 * math.sin(t * 9)) // 6 * 6
        else:
            arm = int(60 - 50 * max(0, math.sin(t * 1.7))) // 10 * 10 if lv[f] else 70
        ch = pose(who, lv[f], f in blink_at, arm)
        bounce = abs(math.sin(t * (5 if who == "tipu" else 3.2))) * (22 if who == "tipu" else 10)
        img.paste(ch, (char_x, int(char_y - bounce)), ch)
        if weather in ("rain", "snow"):
            for x0, y0, sp in drops:
                if weather == "rain":
                    y = (y0 + t * 700 * sp) % 900
                    d.line([(x0, y), (x0 - 6, y + 26)], fill=(120, 170, 230), width=4)
                else:
                    y = (y0 + t * 90 * sp) % 900
                    x = x0 + 18 * math.sin(t * 1.5 + y0)
                    d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255))
        img.paste(overlay, (0, 0), overlay)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg failed while animating scene")


if __name__ == "__main__":
    # character sheet preview
    sheet = Image.new("RGB", (CW * 3, CH * 2), (143, 211, 255))
    for i, w in enumerate(DRAW):
        sheet.paste(pose(w, 0, False, 70), (i * CW, 0), pose(w, 0, False, 70))
        sheet.paste(pose(w, 3, True, -60), (i * CW, CH), pose(w, 3, True, -60))
    sheet.save("/tmp/characters.png")
    print("saved /tmp/characters.png")
