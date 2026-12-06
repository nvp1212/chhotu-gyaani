#!/usr/bin/env python3
"""Generate an original, copyright-free soft music-box lullaby loop for kids videos.

Everything is synthesised here (no samples), so the channel owns it outright.
Usage: python3 engine/make_music.py brand/chhotugyaani-music.mp3
"""
import subprocess, sys, wave
import numpy as np

SR = 44100
BPM = 84
BEAT = 60 / BPM
# C major pentatonic, gentle up-and-down lullaby phrases (original melody)
NOTES = {"C5": 523.25, "D5": 587.33, "E5": 659.25, "G5": 783.99, "A5": 880.00,
         "C6": 1046.50, "G4": 392.00, "A4": 440.00, "E4": 329.63, "C4": 261.63}
MELODY = [("E5", 1), ("G5", 1), ("A5", 2), ("G5", 1), ("E5", 1), ("D5", 2),
          ("C5", 1), ("D5", 1), ("E5", 1), ("G5", 1), ("E5", 4),
          ("A5", 1), ("C6", 1), ("A5", 2), ("G5", 1), ("E5", 1), ("G5", 2),
          ("E5", 1), ("D5", 1), ("C5", 1), ("D5", 1), ("C5", 4)]
BASS = [("C4", 4), ("A4", 4), ("E4", 4), ("G4", 4), ("C4", 4), ("A4", 4), ("G4", 4), ("C4", 4)]


def bell(freq, dur):
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * 3.2) * (1 - np.exp(-t * 400))  # soft attack, music-box decay
    tone = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
            + 0.12 * np.sin(2 * np.pi * freq * 3.01 * t))
    return tone * env


def pad(freq, dur):
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.8)
    return 0.25 * env * (np.sin(2 * np.pi * freq / 2 * t) + 0.5 * np.sin(2 * np.pi * freq * 0.75 * t))


def track(events, voice):
    total = sum(b for _, b in events) * BEAT
    out = np.zeros(int(SR * (total + 2)))
    pos = 0.0
    for name, beats in events:
        s = voice(NOTES[name], beats * BEAT + 1.5)
        i = int(pos * SR)
        out[i:i + len(s)] += s[:len(out) - i]
        pos += beats * BEAT
    return out[:int(SR * total)]


def main(dst):
    mel = track(MELODY, bell)
    bass = track(BASS, pad)
    n = min(len(mel), len(bass))
    mix = 0.55 * mel[:n] + 0.45 * bass[:n]
    # simple echo for warmth
    d = int(SR * 0.28)
    mix[d:] += 0.25 * mix[:-d]
    mix = np.tile(mix, 2)
    mix = mix / np.max(np.abs(mix)) * 0.6
    pcm = (mix * 32767).astype(np.int16)
    wav = dst + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-b:a", "128k", dst], check=True)
    import os; os.remove(wav)
    print(f"wrote {dst} ({len(pcm) / SR:.1f}s loop)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "brand/chhotugyaani-music.mp3")
