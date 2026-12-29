#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EVA ASCII Christmas Tree v2 — чистая реализация (свой код).

Визуальный ориентир — стороннее демо с видео владельца (широкий вращающийся
конус-«хвоя», золотая гирлянда-спираль с провисанием, мигающие огоньки,
звезда с лучом, подарки, пунктирная земля). Алгоритм и символы — свои.

Запуск:
  python3 eva_tree.py                     # живьём в терминале
  python3 eva_tree.py --music             # + Jingle Bells (public domain, свой synth)
  python3 eva_tree.py --music-file F.wav  # крутить СВОЙ аудиофайл владельца
  python3 eva_tree.py --save-music F.wav  # только собрать wav
  python3 eva_tree.py --dump-frame 45 --png out.png
  python3 eva_tree.py --out-html index.html
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time

import numpy as np

W, H = 92, 62
FPS = 30
TAU = math.pi * 2
MSG = "MERRY CHRISTMAS 2026"
APEX, BASE = 7, 52
CX = W / 2 - 0.5
HWMAX = 41.0

NEEDLES = ["@", "#", "%", "&", "X", "W", "M", "N", "8", "8", "x", "o", "*", "A", "V", "v", "w", "%", "@", "#"]
GREENS = np.array([[22, 96, 40], [30, 130, 52], [40, 165, 66], [64, 205, 86], [105, 235, 118]], float)
GOLD = np.array([255, 214, 96], float)
WHITE = np.array([228, 240, 255], float)
DIM = (86, 96, 116)
LIGHT_SET = [(232, 58, 58), (245, 205, 92), (235, 242, 255), (86, 235, 140), (245, 140, 60)]
LIGHT_CH = ["●", "◉", "✺", "•"]
STAR_ROWS = ["...✦...", "..███..", ".█████.", "███████", ".█████.", "..███..", "...█..."]


def rgb_seq(c):
    return f"\x1b[38;2;{int(c[0])};{int(c[1])};{int(c[2])}m"


class Tree:
    def __init__(self, seed=7):
        r = random.Random(seed)
        self.rot = 0.0
        self.t = 0.0
        self.nz = {(x, y): r.random() for y in range(H) for x in range(W)}
        self.zph = {(x, y): r.uniform(0, TAU) for y in range(H) for x in range(W)}
        self.flakes = [(r.uniform(0, W), r.uniform(0, H), r.uniform(3, 9), r.uniform(0, TAU))
                       for _ in range(58)]
        self.wraps = [BASE - 4.0 - k * (BASE - APEX - 10.0) / 5.0 for k in range(6)]
        self.lights = []
        warm = [(255, 196, 90), (255, 228, 168), (255, 158, 64), (250, 240, 214)]
        cool = [(255, 84, 70), (120, 255, 150), (110, 168, 255)]
        bulb_ch = "✹●◉✺⊛"
        for i in range(178):
            if i % 10 < 7:
                yc = self.wraps[i % 6] + r.uniform(-1.2, 1.2)
            else:
                yc = r.uniform(APEX + 7, BASE)
            hwv = self._hw(yc)
            xx = r.uniform(CX - hwv * 0.92, CX + hwv * 0.92)
            yy = yc + (r.random() - 0.5) * 2.4
            col = r.choice(warm) if r.random() < 0.78 else r.choice(cool)
            self.lights.append((xx, yy, col, r.uniform(0, TAU), bulb_ch[i % 5],
                                r.uniform(1.6, 4.2)))
        pal = [((216, 66, 60), (240, 200, 96)), ((232, 186, 70), (214, 70, 62)),
               ((70, 158, 92), (240, 200, 96)), ((86, 116, 224), (214, 220, 234)),
               ((220, 96, 140), (244, 236, 240)), ((236, 120, 40), (250, 240, 214))]
        self.gifts = []
        xs = list(range(5, 34, 6)) + list(range(56, 88, 6))
        r.shuffle(xs)
        for i, gx in enumerate(xs[:9]):
            self.gifts.append((gx, 5 + r.randrange(0, 3), 3 + r.randrange(0, 3), pal[i % 6]))
        self.bgstars = [(r.randrange(W), r.randrange(H)) for _ in range(46)]
        self.grid = [[None] * W for _ in range(H)]

    def _hw(self, y):
        t = max(0.0, min(1.0, (y - APEX) / (BASE - APEX)))
        hw = 1.5 + (HWMAX - 1.5) * (t ** 1.13)
        hw += 1.2 * max(0.0, t - 0.85) / 0.15
        hw += 0.7 * t * math.sin(y * 0.88 + self.rot * 1.4)
        return hw

    def _put(self, x, y, ch, col, force=False):
        if not (0 <= x < W and 0 <= y < H):
            return
        if force or self.grid[y][x] is None:
            self.grid[y][x] = (ch, tuple(int(max(0, min(255, v))) for v in col))

    def render(self):
        t = self.t
        self.rot = t * 0.7
        self.grid = [[None] * W for _ in range(H)]
        reveal = min(1.0, t / 3.0)
        gar = max(0.0, min(1.0, (t - 2.6) / 1.6))

        for (fx, fy, fs, fp) in self.flakes:
            yy = int((fy + fs * t) % H)
            xx = int((fx + 3 * math.sin(fp + t * 0.4)) % W)
            ch = "✦" if int(t * 2 + fp * 3) % 9 == 0 else ("·" if fs > 6 else "⋅")
            self._put(xx, yy, ch, (135, 150, 172))
        for (sx, sy) in self.bgstars:
            if int(t + sx + sy) % 13 == 0:
                self._put(sx, sy, "✦", (105, 115, 138))

        apex_vis = APEX + (1 - reveal) * (BASE - APEX)
        for y in range(int(apex_vis), BASE + 1):
            hw = self._hw(y)
            x0, x1 = max(0, int(CX - hw)), min(W - 1, int(CX + hw))
            for x in range(x0, x1 + 1):
                u = max(-1.0, min(1.0, (x - CX) / max(hw, 0.001)))
                th = math.acos(u)
                lum = 0.40 + 0.60 * max(0.0, math.cos(th - 0.7))
                lum *= 0.78 + 0.22 * math.sin(u * 2.1 - self.rot * 2.4 + self.zph[(x, y)] * 0.3)
                lum *= 0.86 + 0.14 * math.sin(3 * t + self.zph[(x, y)] * 4)
                fresh = min(1.0, max(0.0, (y - apex_vis + 2.0) / 4.5))
                nz = self.nz[(x, y)]
                ch = NEEDLES[int(nz * 11 + lum * 6.4) % len(NEEDLES)]
                col = GREENS[min(4, int(nz * 1.6 + lum * 3.0))] * (0.35 + 0.85 * lum)
                if fresh < 1.0:
                    col = fresh * col + (1 - fresh) * WHITE * (0.7 + 0.3 * lum)
                    if fresh < 0.45:
                        ch = "▒"
                if abs(u) > 0.93:
                    col = col * 1.35 + 18
                self._put(x, y, ch, col, force=True)

        if gar > 0:
            nk = max(1, int(math.ceil(len(self.wraps) * gar)))
            for k in range(nk):
                yc = self.wraps[k]
                hw = self._hw(yc)
                for x in range(max(0, int(CX - hw)), min(W, int(CX + hw) + 1)):
                    u = max(-1.0, min(1.0, (x - CX) / max(hw, 0.001)))
                    yy = yc - 1.0 + 2.3 * (1 - u * u) ** 0.9      # провис к центру
                    yi = int(round(yy))
                    if APEX <= yi <= BASE and self.grid[yi][x] is not None:
                        ph = 0.5 + 0.5 * math.sin(x * 0.16 - self.rot * 2.2 + k)
                        col = GOLD * (0.55 + 0.75 * ph)
                        ch = "✱" if ph > 0.72 else ("*" if ph > 0.40 else "˖")
                        self._put(x, yi, ch, col, force=True)

        if reveal > 0.05:
            pulse = 0.7 + 0.3 * math.sin(t * 4)
            for yy in range(max(0, APEX - 11), APEX - 6):
                if (yy + int(t * 6)) % 2 == 0:
                    self._put(int(CX), yy, "¦", GOLD * 0.6, force=True)
            for dy, row in enumerate(STAR_ROWS):
                for dx, ch in enumerate(row):
                    if ch == ".":
                        continue
                    col = GOLD * (0.72 + 0.38 * pulse)
                    self._put(int(CX) - 3 + dx, APEX - 6 + dy, ch, col, force=True)

        for (xx, yy, col, ph, ch, rate) in self.lights:
            b = (0.5 + 0.5 * math.sin(t * rate + ph * 2.3)) ** 1.6
            yi, xi = int(round(yy)), int(round(xx))
            if not (0 <= yi < H and 0 <= xi < W) or self.grid[yi][xi] is None:
                continue
            halo = tuple(min(255, int(v * (0.16 + 0.28 * b))) for v in col)
            for (hx, hy) in ((xi - 1, yi), (xi + 1, yi), (xi, yi - 1), (xi, yi + 1)):
                if 0 <= hy < H and 0 <= hx < W and self.grid[hy][hx] is not None:
                    self._put(hx, hy, "·", halo, force=True)
            g = tuple(min(255, int(v * (0.30 + 0.95 * b))) for v in col)
            glyph = ch if b > 0.55 else ("◦" if b > 0.25 else "˖")
            self._put(xi, yi, glyph, g, force=True)

        for dy in range(2):
            for dx in (-1, 0, 1):
                self._put(int(CX) + dx, BASE + 1 + dy, "▊" if dx else "▉", (126, 84, 46), force=True)

        for (gx, gw, gh, (body, rib)) in self.gifts:
            top = BASE + 2
            cx = gx + gw // 2
            self._put(cx - 1, top - 1, "❦", rib, force=True)        # бант
            self._put(cx + 1, top - 1, "❦", rib, force=True)
            mid = gh // 2
            for dy in range(gh):
                yy = top + dy
                for dx in range(gw):
                    xx = gx + dx
                    if dx == gw // 2:                                # вертикальная лента
                        self._put(xx, yy, "▐" if dy else "▪", rib, force=True)
                    elif dy == 0:                                    # крышка
                        self._put(xx, yy, "▤",
                                  tuple(min(255, int(v * 1.25)) for v in body), force=True)
                    elif gh >= 5 and dy == mid and 0 < dx < gw - 1:  # горизонтальная лента
                        self._put(xx, yy, "─", rib, force=True)
                    elif dy == gh - 1:                               # дно-тень
                        self._put(xx, yy, "▀", tuple(v * 2 // 5 for v in body), force=True)
                    elif dx == 0 or dx == gw - 1:                    # бока
                        self._put(xx, yy, "▌" if dx == 0 else "▐",
                                  tuple(v * 3 // 5 for v in body), force=True)
                    else:                                            # блестящая грань
                        shine = 0.80 + 0.55 * self.nz[(xx % W, (yy * 3) % H)]
                        self._put(xx, yy, "▄",
                                  tuple(min(255, int(v * shine)) for v in body), force=True)

        gy = H - 4
        for x in range(W):
            if self.nz[(x, gy)] > 0.45:
                self._put(x, gy, "-" if self.nz[(x, gy)] > 0.75 else "·", DIM)

        br = 0.55 + 0.45 * math.sin(t * 2.4)
        sx = int(CX) - len(MSG)
        for i, ch in enumerate(MSG):
            self._put(sx + i * 2, H - 2, ch,
                      (int(140 + 115 * br), int(30 + 40 * br), int(30 + 40 * br)), force=True)

    def frame_ansi(self):
        self.render()
        lines = []
        for y in range(H):
            parts, cur = [], None
            for x in range(W):
                cell = self.grid[y][x]
                ch, col = cell if cell else (" ", (0, 0, 0))
                col = (col[0] & 0xE0, col[1] & 0xE0, col[2] & 0xE0)  # палитра 3 бита/канал
                if cur != col:
                    parts.append(rgb_seq(col))
                    cur = col
                parts.append(ch)
            lines.append("".join(parts) + "\x1b[0m")
        deg = int((self.rot / TAU * 360) % 360)
        hud = (f"\x1b[38;2;86;96;116m eva-ascii-tree · rotation {deg:03d}° · lights {len(self.lights)}"
               f" · running \x1b[38;2;110;220;120m• 30 fps\x1b[0m")
        return hud + "\n" + "\n".join(lines) + "\x1b[0m"

    def frame_rgb(self):
        """PNG-доказательство текущего кадра."""
        from PIL import Image, ImageDraw, ImageFont
        self.render()
        cw, chh = 11, 20
        img = Image.new("RGB", (W * cw + 8, (H + 1) * chh + 8), (5, 6, 12))
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 17)
        except OSError:
            font = ImageFont.load_default()
        for y in range(H):
            for x in range(W):
                cell = self.grid[y][x]
                if not cell:
                    continue
                ch, col = cell
                d.text((4 + x * cw, 4 + y * chh), ch, fill=col, font=font)
        d.text((4, 4 + H * chh),
               f"eva-ascii-tree  rotation {int((self.rot/TAU*360)%360):03d}  t={self.t:.1f}s",
               fill=(120, 130, 150), font=font)
        return img


# ============ МУЗЫКА: Jingle Bells (public domain, свой synth) ================
TEMPO = 168
BEAT = 60.0 / TEMPO
E4, D4, C4, B3, A3, G3, F5, G4, A4, B4, C5, D5, E5, G5, B5, E3 = (
    329.63, 293.66, 261.63, 246.94, 220.00, 196.00, 783.99, 392.00, 440.00, 493.88,
    523.25, 587.33, 659.25, 783.99, 987.77, 164.81)

VVERSE = [
    (E4, .75), (E4, .25), (E4, 1), (E4, 1), (E4, .75), (E4, .25), (E4, 1), (E4, .5), (E4, .5),
    (E4, .75), (G4, .25), (A4, 1), (A4, .5), (G4, .5), (E4, 1), (D4, .5), (D4, .5), (E4, 1.5), (.5, 0),
    (C4, .75), (E4, .25), (E4, 1), (E4, 1), (E4, .75), (E4, .25), (E4, 1), (E4, .5), (E4, .5),
    (G4, .75), (G4, .25), (A4, 1), (G4, .5), (E4, .5), (D4, .5), (D4, .5), (E4, 1), (E4, 1), (E4, 1),
]
CHORUS = [
    (E4, .75), (E4, .25), (E4, 1), (E4, 1), (E4, .75), (E4, .25), (E4, 1), (E4, .5), (E4, .5),
    (E4, .75), (G4, .25), (A4, 1), (A4, .5), (G4, .5), (E4, 1), (D4, .5), (D4, .5), (E4, 1.5), (.5, 0),
    (C4, .75), (E4, .25), (E4, 1), (E4, 1), (E4, .75), (E4, .25), (G4, 1), (G4, .5), (A4, .5),
    (G4, 1), (E4, .5), (D4, .5), (D4, 1), (A4, .5), (A4, .5), (A4, .5), (A4, .5),
    (G4, .75), (A4, .25), (B5, 1), (A4, .5), (G4, .5), (E4, .5), (E4, .5), (E4, .5), (E4, .5),
    (D4, .5), (D4, .5), (E4, .5), (G4, .5), (C4, 2),
]
BASS = [
    (E3, 1), (B3, 1), (E3, 1), (B3, 1), (E3, 1), (B3, 1), (E3, 2),
    (C4, 1), (E3, 1), (A3, 1), (B3, 1), (E3, 1), (B3, 1), (E3, 2), (B3, 1), (E3, 1),
]
BELLS = [B5, G5, E5, C5, B5, G5, E5, C5] * 8


def _env(n, fs):
    e = np.ones(n)
    a = int(0.01 * fs); r = int(0.08 * fs)
    if a > 0: e[:a] = np.linspace(0, 1, a)
    if 0 < r < n: e[-r:] *= np.linspace(1, 0, r)
    return e


def _voice(f, dur, fs, kind, gain):
    n = int(dur * fs)
    if n <= 0:
        return np.zeros(0)
    tt = np.arange(n) / fs
    if kind == "bells":
        y = (np.sin(2 * math.pi * f * tt) + 0.4 * np.sin(4 * math.pi * f * tt)
             + 0.15 * np.sin(8.9 * math.pi * f * tt))
        y = y * np.exp(-tt * 3.2)
    elif kind == "bass":
        y = np.sign(np.sin(2 * math.pi * f * tt)) * 0.7 + 0.3 * np.sin(4 * math.pi * f * tt)
        y = y * _env(n, fs)
    else:
        y = np.zeros(n)
        for k in range(1, 9):
            if k % 2:
                y += np.sin(2 * math.pi * f * k * tt) / k
            else:
                y -= 0.35 * np.sin(2 * math.pi * f * k * tt) / k
        y = np.clip(y, -1.2, 1.2) * _env(n, fs)
    return y * gain


def music_wav(fs=22050, loops=3):
    track = (VVERSE + CHORUS + VVERSE[16:] + CHORUS) * max(1, loops // 2)
    total_beats = sum(b for _, b in track)
    total = int(total_beats * BEAT * fs) + fs
    mel = np.zeros(total); bass = np.zeros(total); bells = np.zeros(total)
    pos = 0.0
    for note, beats in track:
        dur = beats * BEAT
        seg = _voice(note, dur, fs, "saw", 0.34)
        i0 = int(pos * fs); i1 = min(total, i0 + len(seg))
        mel[i0:i1] += seg[: i1 - i0]
        pos += dur
    pos = 0.0
    for note, beats in (BASS * 24):
        dur = beats * BEAT
        seg = _voice(note, dur, fs, "bass", 0.22)
        i0 = int(pos * fs); i1 = min(total, i0 + len(seg))
        bass[i0:i1] += seg[: i1 - i0]
        pos += dur
    step = BEAT * 0.5
    for i in range(int(total / fs / step)):
        f = BELLS[i % len(BELLS)] * (1 if (i // len(BELLS)) % 2 == 0 else 1.5)
        seg = _voice(f, step * 0.9, fs, "bells", 0.10 if i % 2 == 0 else 0.045)
        i0 = int(i * step * fs); i1 = min(total, i0 + len(seg))
        bells[i0:i1] += seg[: i1 - i0]
    return np.clip(mel + bass + bells, -1, 1)


def save_wav(path, fs=22050):
    import wave
    pcm = (music_wav(fs) * 32000).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(fs)
        wf.writeframes(pcm.tobytes())
    return path


def play_loop(path=None, fs=22050):
    """Фоновое проигрывание: свой wav или указанный файл владельца (ffplay -loop 0)."""
    if path is None:
        path = os.path.expanduser("~/.cache/eva-jingle.wav")
        if not os.path.exists(path):
            save_wav(path, fs)
    for cmd in (["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-loop", "0", path],
                ["pw-play", path], ["paplay", path], ["aplay", "-q", path]):
        try:
            return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            continue
    print("Аудиоплеер не найден — файл сохранён:", path)
    return None


# ===================== HTML для GitHub Pages ==================================
HTML_TMPL = r"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EVA ASCII Christmas Tree</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.min.css"
 integrity="sha384-y7zxthxgNieebdZ76ZwMGh7G9C3HOeHS8HaLnpfNzO8ZaHBdTaIc7Zj8F6xGnfqB" crossorigin="anonymous">
<style>
 html,body{margin:0;height:100%;background:#05060c;overflow:hidden}
 #wrap{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}
 #pla{display:flex;align-items:center;justify-content:center}
 .xterm-viewport{display:none!important}
 #ctl{position:fixed;top:8px;right:12px;z-index:9;font:13px sans-serif;color:#8ff0a4}
 #ctl label,#ctl button{background:#0d1220;border:1px solid #244;color:#9f6;border-radius:8px;
  padding:5px 10px;cursor:pointer;font:13px sans-serif}
 #fl{display:none}
</style></head>
<body>
<div id="ctl">
 <button id="mb" title="Jingle Bells — публичное достояние, свой синтез">🎵 Музыка</button>
 <label for="fl">🎄 Свой файл</label><input id="fl" type="file" accept="audio/*">
</div>
<div id="wrap"><div id="pla"></div></div>
<script src="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.min.js"
 integrity="sha384-J4qzUjBl1FxyLsl/kQPQIOeINsmp17OHYXDOMpMxlKX53ZfYsL+aWHpgArvOuof9" crossorigin="anonymous"></script>
<script>
const PK=@@FRAMES@@, FPS=30;
const term=new Terminal({disableStdin:true,scrollback:0,cursorBlink:true,fontFamily:"monospace",theme:{background:"#05060c"}});
term.open(document.getElementById('pla'));
function fit(){
  try{
   const cw=term._core._renderService.dimensions.css.cell.width;
   const chh=term._core._renderService.dimensions.css.cell.height;
   const fs=term.options.fontSize;
   const target=Math.min(window.innerWidth/(PK.cols*(cw/fs)),
                         window.innerHeight/((PK.rows+1)*(chh/fs)));
   term.options.fontSize=Math.max(5,Math.floor(target));
  }catch(e){}
  term.resize(PK.cols,PK.rows+1);
}
window.addEventListener('resize',fit);
setTimeout(fit,120);
// упаковка: uint16 на клетку = (индекс символа << 4) | индекс цвета из PAL16
const bin=atob(PK.bin), n=PK.cols*PK.rows, nf=Math.floor((bin.length/2)/n);
const u=new Uint16Array(n*nf);
for(let j=0;j<u.length;j++)u[j]=bin.charCodeAt(2*j)|(bin.charCodeAt(2*j+1)<<8);
const FR=[];
for(let k=0;k<nf;k++){
  const P=[k? "\x1b[2;1H" : "\x1b[H\x1b[2J"+PK.hud+"\r\n"];
  let cur=-1;
  for(let y=0;y<PK.rows;y++){
    for(let x=0;x<PK.cols;x++){
      const v=u[k*n+y*PK.cols+x],col=v&15;
      if(col!==cur){const p=PK.pal[col];P.push("\x1b[38;2;"+p[0]+";"+p[1]+";"+p[2]+"m");cur=col;}
      P.push(PK.table[v>>4]);
    }
    P.push("\x1b[K");if(y<PK.rows-1)P.push("\r\n");
  }
  FR.push(P.join(''));
}
let i=0;
term.write(FR[0]);
setInterval(()=>{i=(i+1)%FR.length;term.write(FR[i]);},1000/FPS);
const MU=@@MUSIC@@;
let ac=null,playing=false,timers=[];
// свой трек «в стиле классики» (108 BPM, bells+synth) — оригинальная композиция
let bg=new Audio('eva-xmas-style.mp3');bg.loop=true;bg.preload='auto';
bg.addEventListener('error',()=>{bg=null;});
function voice(f,t0,dur,kind,g){
  if(!f)return;
  const o=ac.createOscillator(),gn=ac.createGain();
  o.type=kind==='bass'?'square':(kind==='bells'?'sine':'sawtooth');
  o.frequency.value=f;
  gn.gain.setValueAtTime(0,t0);gn.gain.linearRampToValueAtTime(g,t0+0.01);
  gn.gain.setValueAtTime(g,t0+Math.max(0.02,dur*0.7));
  gn.gain.linearRampToValueAtTime(0,t0+dur);
  o.connect(gn).connect(ac.destination);o.start(t0);o.stop(t0+dur+0.02);
}
const SPB=60/168;
function loopMusic(){
  const t0=ac.currentTime+0.05;
  MU.ev.forEach(e=>{voice(e[0],t0+e[1]*SPB,e[2]*SPB*0.92,e[3],e[4]);});
  timers.push(setTimeout(()=>{if(playing)loopMusic();},(MU.dur+0.4)*1000));
}
document.getElementById('mb').onclick=function(){
  if(playing){playing=false;timers.forEach(clearTimeout);timers=[];
    if(ac&&ac.suspend)ac.suspend();
    if(bg)bg.pause();
    this.textContent='🎵 Музыка';userAudioPause();}
  else{playing=true;
    if(ua){userAudioPlay();}
    else if(bg){bg.play().catch(()=>{startSynth();});}
    else{startSynth();}
    this.textContent='🔊 Музыка вкл';}
};
function startSynth(){
  if(!ac)ac=new (window.AudioContext||window.webkitAudioContext)();
  ac.resume&&ac.resume();loopMusic();
}
// пользовательский локальный файл (никуда не загружается, играется только в браузере)
let ua=null;
document.getElementById('fl').onchange=function(){
  const f=this.files[0];if(!f)return;
  if(ua)ua.pause();
  ua=new Audio(URL.createObjectURL(f));ua.loop=true;ua.play();
  document.getElementById('mb').textContent='🎄 Свой файл';
};
function userAudioPlay(){if(ua)ua.play();}
function userAudioPause(){if(ua)ua.pause();}
</script></body></html>"""


PAL16 = [(0, 0, 0), (32, 64, 32), (48, 128, 56), (64, 160, 72), (96, 208, 96),
         (128, 235, 118), (224, 192, 64), (255, 235, 150), (228, 240, 255), (224, 64, 64),
         (96, 224, 128), (96, 128, 192), (128, 96, 64), (96, 112, 128), (192, 96, 128), (240, 144, 64)]


def _nearest_pal(c):
    return min(range(16), key=lambda i: sum((u - v) ** 2 for u, v in zip(c, PAL16[i])))


def synth_events_for_html():
    """Jingle Bells событиями для Web Audio: [freq, t_beat, d_beat, kind, gain]."""
    ev = []
    pos = 0.0
    for note, beats in (VVERSE + CHORUS + VVERSE[16:] + CHORUS) * 2:
        ev.append([round(note, 2) if note > 10 else 0, round(pos, 3), round(beats, 3), "saw", 0.16])
        pos += beats
    melody_beats = pos
    pos = 0.0
    for note, beats in (BASS * 24):
        ev.append([round(note, 2), round(pos, 3), round(beats, 3), "bass", 0.11])
        pos += beats
    for i in range(int(melody_beats * 2)):
        f = BELLS[i % len(BELLS)] * (1 if (i // len(BELLS)) % 2 == 0 else 1.5)
        ev.append([round(f, 2), round(i * 0.5, 3), 0.45, "bells", 0.05 if i % 2 == 0 else 0.022])
    return {"ev": ev, "dur": melody_beats * BEAT}


def build_html(path, nframes=200):
    import array
    import base64
    tree = Tree()
    chars = [" "]
    cidx = {" ": 0}
    a = array.array("H")
    for i in range(nframes):
        tree.t = i / FPS
        tree.render()
        for y in range(H):
            for x in range(W):
                cell = tree.grid[y][x]
                ch, col = cell if cell else (" ", (0, 0, 0))
                ci = cidx.get(ch)
                if ci is None:
                    if len(chars) >= 128:
                        ch, ci = " ", 0
                    else:
                        ci = len(chars)
                        cidx[ch] = ci
                        chars.append(ch)
                a.append((ci << 4) | _nearest_pal(col))
    deg = int((tree.rot / TAU * 360) % 360)
    hud = (f"\x1b[38;2;86;96;116m eva-ascii-tree · rotation {deg:03d}° · lights {len(tree.lights)}"
           f" · running \x1b[38;2;110;220;120m• 30 fps\x1b[0m")
    data = {"cols": W, "rows": H, "table": chars, "pal": PAL16, "hud": hud,
            "bin": base64.b64encode(a.tobytes()).decode("ascii")}
    html = (HTML_TMPL
            .replace("@@FRAMES@@", json.dumps(data))
            .replace("@@MUSIC@@", json.dumps(synth_events_for_html())))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--music", action="store_true", help="играть Jingle Bells (public domain)")
    ap.add_argument("--music-file", help="зациклить СВОЙ аудиофайл (формат зависит от плеера)")
    ap.add_argument("--save-music", metavar="ФАЙЛ.wav")
    ap.add_argument("--dump-frame", type=int)
    ap.add_argument("--png", metavar="ФАЙЛ")
    ap.add_argument("--out-html", metavar="ФАЙЛ")
    a = ap.parse_args()

    if a.save_music:
        print(save_wav(a.save_music))
        return
    if a.out_html:
        print(build_html(a.out_html))
        return
    tree = Tree()
    if a.dump_frame is not None:
        tree.t = a.dump_frame / FPS
        if a.png:
            tree.frame_rgb().save(a.png)
            print(a.png)
        else:
            sys.stdout.write(tree.frame_ansi())
        return

    player = None
    if a.music_file:
        player = play_loop(os.path.expanduser(a.music_file))
    elif a.music:
        player = play_loop()
    try:
        while True:
            tree.t += 1.0 / FPS
            sys.stdout.write("\x1b[H\x1b[2J" + tree.frame_ansi())
            sys.stdout.flush()
            time.sleep(1.0 / FPS)
    except KeyboardInterrupt:
        pass
    finally:
        if player:
            player.terminate()


if __name__ == "__main__":
    main()
