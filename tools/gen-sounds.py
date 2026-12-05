#!/usr/bin/env python3
"""LUNA system sounds, synthesised from scratch (no samples).
usage: gen-sounds.py <out-dir>
  startup.wav  – soft rising bell chord over an ocean-wave swell (~2.4 s)
  notify.wav   – short two-note chime (~0.6 s)
"""
import sys, wave
from pathlib import Path
import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def bell(freq, dur, t0, total, amp=0.3, decay=3.2, bright=1.0):
    """FM-ish bell: sine + soft inharmonic partials, quick attack, exponential decay"""
    n = int(total * SR); out = np.zeros(n)
    s = int(t0 * SR); k = min(n - s, int(dur * SR))
    t = np.arange(k) / SR
    env = (1 - np.exp(-t * 180)) * np.exp(-t * decay)
    tone = (np.sin(2 * np.pi * freq * t + 0.6 * bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 6))
            + 0.25 * bright * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * decay * 2.2)
            + 0.12 * np.sin(2 * np.pi * freq * 0.5 * t))
    out[s:s + k] = amp * env * tone
    return out


def lowpass(x, a):
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x):
        acc += a * (v - acc); y[i] = acc
    return y


def reverb(x, mix=0.28):
    """small feedback-delay room: a few comb echoes, soft"""
    y = x.copy()
    for d, g in ((0.031, 0.42), (0.047, 0.36), (0.071, 0.30), (0.113, 0.24), (0.167, 0.18)):
        k = int(d * SR); e = np.zeros_like(x)
        for rep in range(1, 7):
            if rep * k >= len(x): break
            e[rep * k:] += x[:len(x) - rep * k] * g ** rep
        y += mix * e
    return y


def stereo_write(path, l, r):
    m = max(np.abs(l).max(), np.abs(r).max(), 1e-9)
    l, r = l / m * 0.7, r / m * 0.7
    # 10 ms fade-out so nothing clicks
    f = np.linspace(1, 0, int(0.01 * SR)); l[-len(f):] *= f; r[-len(f):] *= f
    data = (np.stack([l, r], 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())


def startup(out):
    T = 2.6
    n = int(T * SR); t = np.arange(n) / SR
    # wave: filtered noise swelling in and washing away
    noise = lowpass(rng.standard_normal(n), 0.035)
    swell = np.sin(np.clip(t / 2.2, 0, 1) * np.pi) ** 1.6
    wash_l = noise * swell * 0.55
    wash_r = np.roll(noise, int(0.013 * SR)) * swell * 0.55
    # rising bells: A major add9 (A3 E4 A4 C#5 E5 B5) – bright, calm
    notes = [(220.0, 0.00), (329.63, 0.13), (440.0, 0.26), (554.37, 0.39), (659.26, 0.52), (987.77, 0.70)]
    l = np.zeros(n); r = np.zeros(n)
    for i, (f, st) in enumerate(notes):
        b = bell(f, T - st, st, T, amp=0.34 - 0.03 * i, decay=1.9 + 0.25 * i, bright=0.8)
        pan = 0.5 + (i - 2.5) * 0.12           # spread left → right as it rises
        l += b * (1 - pan) * 2; r += b * pan * 2
    l = reverb(l + wash_l); r = reverb(r + wash_r)
    stereo_write(out / "startup.wav", l, r)


def notify(out):
    T = 0.7
    b = bell(880.0, T, 0.0, T, amp=0.32, decay=7, bright=0.6) + bell(1318.5, T - 0.09, 0.09, T, amp=0.28, decay=8, bright=0.5)
    b = reverb(b, 0.2)
    stereo_write(out / "notify.wav", b, b)


o = Path(sys.argv[1]); o.mkdir(parents=True, exist_ok=True)
startup(o); notify(o)
print("sounds ->", o)
