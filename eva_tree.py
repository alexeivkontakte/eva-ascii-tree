#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eva-ascii-tree — ASCII Christmas Tree для терминала (Acer/любой ANSI-терминал).

Чистая реализация (clean-room), stdlib + numpy. 30 fps, TrueColor ANSI.
Ключи: Space пауза, R рестарт, Esc/Q выход. (В не-TTY режиме --duration/--dump-frame.)
Режимы:
  eva_tree.py                      — живой запуск в терминале
  eva_tree.py --duration 10        — автостоп через N секунд
  eva_tree.py --dump-frame 90 out.png   — отдать кадр N как PNG (нужен Pillow)
  eva_tree.py --out-html page.html --frames 240 --fps 24  — статичная HTML-страница с анимацией (GitHub Pages)
"""
import argparse, math, random, sys, time, json, base64, zlib

try:
    import numpy as np
except ImportError:
    np = None

W, H = 88, 60          # поле ёлки
HUD = 2                # служебные строки сверху
MSG = "MERRY CHRISTMAS 2026"

GOLD=(255,214,90); WOOD=(150,90,40)
GREENS=[(18,74,34),(24,96,40),(30,118,48),(22,86,36)]
LIGHT_COLORS=[(255,70,70),(255,180,60),(120,220,255),(255,120,200),(160,255,140)]
DIM=(96,104,122); SIGN=(255,196,90); SNOWC=(200,215,235)

# Шаблон страницы для GitHub Pages: предпросчитанные ANSI-кадры этого скрипта
# воспроизводит xterm.js (буфер терминала). Внешних данных нет, innerHTML не используется.
HTML_TMPL = """<!doctype html><meta charset="utf-8"><title>EVA ASCII Christmas Tree</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.min.css">
<style>html,body{background:#05070c;margin:0;height:100%;overflow:hidden}body{display:flex;align-items:center;justify-content:center}.xterm-viewport{display:none!important}</style>
<div id="t"></div>
<button id="mb" style="position:fixed;right:14px;bottom:14px;z-index:9;background:#12233d;color:#cfe3ff;border:1px solid #2c4a7a;border-radius:16px;padding:8px 14px;font:13px sans-serif;cursor:pointer">🔈 Включить музыку</button>
<script src="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.min.js"
 integrity="sha384-J4qzUjBl1FxyLsl/kQPQIOeINsmp17OHYXDOMpMxlKX53ZfYsL+aWHpgArvOuof9" crossorigin="anonymous"></script>
<script>
let i=0;const term=new Terminal({disableStdin:true,cursorBlink:false,fontSize:13,theme:{background:'#05070c'},scrollback:1,rows:63,cols:90});
term.open(document.getElementById('t'));
function fit(){const fs=Math.max(5,Math.floor(Math.min(innerWidth/(90*0.61),innerHeight/(63*1.36))));
term.options.fontSize=fs;}
addEventListener('resize',fit);
async function boot(){const bin=Uint8Array.from(atob("@@BLOB@@"),c=>c.charCodeAt(0));
const ds=new DecompressionStream('deflate');const buf=await new Response(new Blob([bin]).stream().pipeThrough(ds)).text();
const frames=buf.split("\\f");fit();term.write(frames[0]);fit();setInterval(()=>{term.write("\\x1b[H"+frames[i++%frames.length])},@@MS@@);}
const EV=@@MUSIC@@;let AC=null,playing=false,timer=null,vCount=0;
const btn=document.getElementById('mb');
function voice(t0,d,f,v){const o=AC.createOscillator(),g=AC.createGain();
 if(v===0){o.type='sawtooth';g.gain.setValueAtTime(0.0001,t0);g.gain.exponentialRampToValueAtTime(0.16,t0+0.02);g.gain.exponentialRampToValueAtTime(0.0001,t0+d);}
 else{o.type='sine';g.gain.setValueAtTime(0.0001,t0);g.gain.exponentialRampToValueAtTime(0.20,t0+0.01);g.gain.exponentialRampToValueAtTime(0.0001,t0+d);}
 o.frequency.value=f;o.connect(g).connect(AC.destination);o.start(t0);o.stop(t0+d+0.05);vCount++;}
function bell(t0){const b=AC.createBuffer(1,Math.floor(AC.sampleRate*0.05),AC.sampleRate);
 const ch=b.getChannelData(0);for(let i=0;i<ch.length;i++)ch[i]=(Math.random()*2-1)*Math.exp(-i/(ch.length*0.18));
 const s=AC.createBufferSource(),bp=AC.createBiquadFilter(),g=AC.createGain();
 s.buffer=b;bp.type='bandpass';bp.frequency.value=7000;bp.Q.value=2;g.gain.value=0.10;
 s.connect(bp).connect(g).connect(AC.destination);s.start(t0);vCount++;}
function playPass(w0){let end=w0;for(const[t,d,f,v]of EV){const t0=w0+t;if(v===2)bell(t0);else voice(t0,d,f,v);if(t0+d>end)end=t0+d;}return end;}
function loopMusic(){const end=playPass(AC.currentTime+0.08);timer=setTimeout(()=>{if(playing)loopMusic();},Math.max(500,(end-AC.currentTime-0.4)*1000));}
btn.onclick=()=>{if(!AC)AC=new AudioContext();if(playing){playing=false;clearTimeout(timer);btn.textContent='🔈 Включить музыку';}
 else{AC.resume();playing=true;loopMusic();btn.textContent='🔇 Музыка вкл';}window.__evaMusic.ctx=AC.state;window.__evaMusic.notes=vCount;};
window.__evaMusic={get state(){return AC?AC.state:'none'},get notes(){return vCount}};
boot();</script>"""

class Tree:
    def __init__(self, seed=7):
        self.rnd = random.Random(seed)
        self.t = 0.0
        self.cols, self.rows = W, H
        self.cx = W // 2
        self.tiers = 7
        self.tier_h = (H - 12) // self.tiers
        self.tree = {}                     # (x,y)->green idx
        self.garland = []                  # [(x,y,phase)]
        self.lights = []                   # [(x,y,color_idx,phase)]
        self.snow = [ [self.rnd.uniform(0,W), self.rnd.uniform(0,H+HUD), self.rnd.uniform(12,26), self.rnd.choice("•*+°·✦")] for _ in range(70) ]
        self.stars_bg = { (self.rnd.randrange(W), self.rnd.randrange(H)) for _ in range(60) }
        self._build_tree()
        self.gifts = self._gifts()

    def _build_tree(self):
        r = self.rnd
        y = 3
        for tier in range(self.tiers):
            h = self.tier_h - 1
            maxw = 6 + tier * 6
            for row in range(h):
                yy = y + row
                half = max(1, int(maxw * (row + 1) / h))
                for x in range(self.cx - half, self.cx + half + 1):
                    edge = (x == self.cx - half) or (x == self.cx + half)
                    if edge and r.random() < 0.25:
                        continue           # рваный край веток
                    self.tree[(x, yy)] = r.randrange(len(GREENS))
                    if r.random() < 0.06:
                        self.tree[(x, yy)] = -1  # снежок
            y += self.tier_h - 2
        self.maxy = max(y for (_x, y) in self.tree)
        # гирлянда — синусоида только внутри ёлки
        yy = 5
        half_at = lambda y: max(2, int((6 + min(self.tiers-1, max(0,(y-3)) // (self.tier_h-2)) * 6)))
        while yy < H - 14:
            amp = half_at(yy)
            for x in range(self.cx - amp, self.cx + amp + 1):
                gy2 = yy + int(math.sin((x - self.cx) / 6.0) * 1.5)
                if (x, gy2) in self.tree or (x, gy2 + 1) in self.tree:
                    self.garland.append((x, gy2, (x + yy) % 7))
            yy += 5
        # огоньки вдоль гирлянды
        for i, (x, y, p) in enumerate(self.garland):
            if i % 6 == 0:
                self.lights.append((x, y, i % len(LIGHT_COLORS), p))

    def _gifts(self):
        g = []
        colors = [ (220,60,70),(70,110,220),(230,180,60),(200,80,180) ]
        x = self.cx - 14
        i = 0
        while x < self.cx + 14:
            wd = self.rnd.randrange(4, 7); ht = self.rnd.randrange(2, 4)
            if x + wd < self.cx + 16 and self.rnd.random() < 0.8:
                g.append((x, self.maxy + 6 + self.rnd.randrange(0,2), wd, ht, colors[i % 4]))
                i += 1
            x += wd + 2
        return g

    # ------- рендер в сетку -------
    def frame_grid(self):
        t = self.t
        grid = [[( " ", (0,0,0)) for _ in range(self.cols)] for _ in range(self.rows)]
        r = self.rnd
        # фоновые звёзды
        for (x, y) in self.stars_bg:
            if 0 <= y < self.rows and 0 <= x < self.cols:
                tw = 0.5 + 0.5 * math.sin(t * 2 + x * 0.7 + y)
                if tw > 0.75:
                    grid[y][x] = ("✦" if tw > 0.93 else "·", SNOWC)
        # снег
        for s in self.snow:
            s[1] += s[2] * 0.033
            s[0] += math.sin(t * 1.3 + s[1]) * 0.06
            if s[1] > self.rows - 4:
                s[1] = -1; s[0] = r.uniform(0, self.cols)
            xi, yi = int(s[0]) % self.cols, int(s[1])
            if 0 <= yi < self.rows - 8 and grid[yi][xi][0] == " ":
                grid[yi][xi] = (s[3], SNOWC)
        # ёлка
        for (x, y), gi in self.tree.items():
            if gi == -1:
                grid[y][x] = ("░", SNOWC)
            else:
                sway = int(1.2 * math.sin(t * 1.1 + y * 0.35))
                xx = min(self.cols - 1, max(0, x + (0 if abs(y-3) < 1 else sway // 2)))
                g = GREENS[gi % len(GREENS)]
                ch = "▓" if (x + y + int(t * 2)) % 9 == 0 else ("∧" if (x * 3 + y) % 7 == 0 else "▲")
                grid[y][xx] = (ch, g)
        # ствол и горшок
        for dy in range(4):
            grid[self.maxy + dy][self.cx] = ("▊", WOOD)
        for dy in range(2):
            for dx in range(-3, 4):
                grid[self.maxy + 4 + dy][self.cx + dx] = ("▄" if dy else "▀", (150, 60, 50))
        # звезда
        pulse = 0.5 + 0.5 * math.sin(t * 3)
        star = [(0,-2),(0,-1),(-1,0),(0,0),(1,0),(-1,-1),(1,-1),(0,1),(2,1),(-2,1)]
        for dx, dy in star:
            x, y = self.cx + dx, 1 + dy
            if 0 <= y:
                col = (255, int(200 + 40*pulse), int(90 + 80*pulse))
                grid[y][x] = ("✹" if (dx,dy) == (0,0) else "✦", col)
        # огоньки (мигают)
        for (x, y, ci, ph) in self.lights:
            on = (math.sin(t * 5 + ph * 0.9) > -0.2)
            c = LIGHT_COLORS[ci]
            if on:
                grid[y][x] = ("●", c)
            else:
                grid[y][x] = ("◡", tuple(v // 4 for v in c))
        # подарки (стоят на полу вокруг горшка)
        for (gx, gy, gw, gh, col) in self.gifts:
            for dy in range(gh):
                for dx in range(gw):
                    yy, xx = gy - gh + 1 + dy, gx + dx
                    if 0 <= yy < self.rows - 2:
                        border = dy == 0 or dy == gh - 1 or dx == 0 or dx == gw - 1
                        ribbon = dx == gw // 2
                        ch = "█" if border and not ribbon else ("▌" if ribbon else "▄")
                        shade = col if border else tuple(v * 3 // 4 for v in col)
                        if ribbon:
                            grid[yy][xx] = ("▦", (240, 230, 140))
                        else:
                            grid[yy][xx] = (ch, shade)
        # подпись
        bright = (math.sin(t * 2.2) > 0)
        sx = (self.cols - len(MSG) * 2) // 2
        for i, ch in enumerate(MSG):
            col = SIGN if bright else tuple(v // 2 for v in SIGN)
            xx = sx + i * 2
            if 0 <= xx < self.cols and H - 3 < self.rows:
                grid[H - 3][xx] = (ch, col)
        return grid

    def frame_ansi(self):
        lines = []
        for row in self.frame_grid():
            out, cur = [], None
            for ch, col in row:
                if cur != col:
                    out.append(f"\x1b[38;2;{col[0]};{col[1]};{col[2]}m")
                    cur = col
                out.append(ch)
            lines.append("".join(out) + "\x1b[0m")
        fps = "• 30 fps"
        hud1 = f"\x1b[38;2;{DIM[0]};{DIM[1]};{DIM[2]}m eva-ascii-tree · rotation {int(self.t*14)%360}° · lights {len(self.lights)} · letters {len(self.tree)}  running \x1b[0m \x1b[38;2;120;220;120m{fps}\x1b[0m"
        return hud1 + "\n" + "\n".join(lines) + "\x1b[0m"

# ─── Музыка: Jingle Bells (мелодия public domain 1857 г.), собственная synth-аранжировка ───
TEMPO = 168.0
NOTES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

def note_hz(name):
    if not name:
        return 0.0
    mid = 12 * (int(name[-1]) + 1) + NOTES[name[0]]
    return 440.0 * 2 ** ((mid - 69) / 12)

# (нота либо None=пауза, длительность в долях); один проход = куплет + припев
VERSE = [("E4",.5),("E4",.5),("E4",1), ("E4",.5),("E4",.5),("E4",1),
         ("E4",.5),("G4",.5),("C4",.75),("D4",.25),("E4",2),
         ("F4",.5),("F4",.5),("F4",1), ("F4",.5),("F4",.5),("F4",1),
         ("F4",.5),("G4",.5),("C4",.75),("D4",.25),("E4",1),
         ("E4",.5),("G4",.5),("G4",1), ("F4",.5),("D4",.5),("E4",1), ("D4",2), ("C4",1),("G3",1)]
CHORUS = [("C4",.5),("C4",.5),("C4",1), ("F4",.5),("E4",.5),("D4",.5),("C4",.5),
          ("C4",.5),("C4",.5),("C4",1), ("D4",.5),("E4",.5),("E4",1),
          ("E4",.5),("G4",.5),("E4",.5),("D4",.5),("C4",1),
          ("G3",.5),("G3",.5),("C4",1), ("D4",.5),("E4",.5),("F4",.5),("E4",.5),
          ("D4",.5),("C4",.5),("D4",.5),("G3",.5),("C4",2), (None,1)]

def music_events(passes=3):
    """Аранжировка: (t_нач, t_длит, частота, голос); 0=мелодия, 1=бас, 2=бубенцы."""
    beat = 60.0 / TEMPO
    score = (VERSE + CHORUS) * passes
    ev, t = [], 0.0
    for name, dur in score:
        hz = note_hz(name)
        if hz > 0:
            ev.append((t, dur * beat * 0.94, hz, 0))
            bs = {"E":"C","G":"C","C":"C","D":"G","F":"F","A":"F"}.get(name[0], "C")
            ev.append((t, min(dur, 0.9) * beat, note_hz(bs + "2"), 1))
        k = 0.0
        while k < dur:
            ev.append((t + k * beat, 0.045, 7000.0, 2))
            k += 0.5
        t += dur * beat
    return ev, t

def write_wav(path, passes=3, sr=22050):
    import wave
    try:
        import numpy as np
    except ImportError:
        sys.exit("numpy обязателен для --save-music/--music (venv узла его имеет)")
    ev, total = music_events(passes)
    n = int((total + 1.0) * sr)
    buf = np.zeros(n + sr, dtype=np.float64)
    for (t0, dur, hz, voice) in ev:
        s0 = int(t0 * sr); ln = max(8, int(dur * sr))
        tt = np.arange(ln) / sr
        if voice == 0:   # мелодия: основная + гармоники, быстрая атака, эксп. затухание
            env = np.exp(-tt * 3.2) * (1 - np.exp(-tt * 180))
            w = np.sin(2*np.pi*hz*tt) + 0.45*np.sin(2*np.pi*2*hz*tt) + 0.18*np.sin(2*np.pi*3*hz*tt)
            buf[s0:s0+ln] += 0.30 * env * w
        elif voice == 1:  # бас
            env = np.exp(-tt * 5.5) * (1 - np.exp(-tt * 300))
            buf[s0:s0+ln] += 0.24 * env * np.sin(2*np.pi*hz*tt)
        else:             # бубенцы: высокочастотный шумовой «звон»
            env = np.exp(-tt * 90)
            rng = np.random.default_rng(int(t0 * 1000) & 0xffffffff)
            buf[s0:s0+ln] += 0.07 * env * rng.standard_normal(ln) * np.sin(2*np.pi*hz*tt)
    peak = float(np.max(np.abs(buf))) or 1.0
    pcm = np.clip(buf / peak * 0.92 * 32767, -32767, 32767).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return total

def play_wav_loop(path):
    """Фоновое зацикленное воспроизведение; None, если плеера нет (headless-нода)."""
    import shutil, threading, subprocess
    player = next((p for p in ("pw-play", "paplay", "aplay", "ffplay") if shutil.which(p)), None)
    if not player:
        return None
    def loop():
        while True:
            cmd = ([player, "-nodisp", "-autoexit", "-loglevel", "quiet", path]
                   if player == "ffplay" else [player, path])
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
            except Exception:
                return
    th = threading.Thread(target=loop, daemon=True)
    th.start()
    return th

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=0)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--dump-frame", type=int, default=-1)
    ap.add_argument("--png", default="")
    ap.add_argument("--out-html", default="")
    ap.add_argument("--frames", type=int, default=240)
    ap.add_argument("--no-tty", action="store_true")
    ap.add_argument("--music", action="store_true", help="играть Jingle Bells в цикле (если есть аудиоплеер)")
    ap.add_argument("--save-music", default="", help="записать полный трек в WAV и выйти")
    a = ap.parse_args()
    tree = Tree()

    if a.save_music:
        tot = write_wav(a.save_music)
        print("saved", a.save_music, "%.1f s" % tot)
        return

    if a.dump_frame >= 0:
        tree.t = a.dump_frame / a.fps
        if a.png:
            from PIL import Image, ImageDraw, ImageFont
            f = None
            for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
                try:
                    f = ImageFont.truetype(fp, 16); break
                except Exception:
                    pass
            g = tree.frame_grid(); cw, chh = 11, 20
            img = Image.new("RGB", (W*cw, (H+HUD)*chh), (5,7,12)); d = ImageDraw.Draw(img)
            for y, row in enumerate(g):
                for x, (c, col) in enumerate(row):
                    if c != " ":
                        d.text((x*cw+1, (y+HUD)*chh-2), c, fill=col, font=f)
            hud = "eva-ascii-tree · running • %d fps · %s" % (int(a.fps), MSG)
            d.text((4, 4), hud, fill=(140,150,170), font=f)
            img.save(a.png); print("saved", a.png)
        else:
            sys.stdout.write(tree.frame_ansi() + "\n")
        return

    if a.out_html:
        fr = []
        for i in range(a.frames):
            tree.t = i / a.fps
            fr.append(tree.frame_ansi())
        blob = base64.b64encode(zlib.compress("\f".join(fr).encode(), 9)).decode()
        # безопасность: кадры — собственные предпросчитанные ANSI-строки этого скрипта;
        # рендерит их xterm.js (буфер терминала, не HTML) — innerHTML с внешними данными не используется.
        mev, mtot = music_events(2)
        mjson = "[" + ",".join("[%g,%g,%g,%d]" % (t, d, f, v) for (t, d, f, v) in mev) + "]"
        html = (HTML_TMPL.replace("@@BLOB@@", blob).replace("@@MS@@", str(int(1000 / a.fps)))
                .replace("@@MUSIC@@", mjson))
        open(a.out_html, "w").write(html)
        print("saved", a.out_html, "%d frames" % a.frames)
        return

    # живой режим
    import tty, termios, select, os
    if a.music:
        import tempfile
        wav = os.path.join(tempfile.gettempdir(), "eva_jingle.wav")
        if not os.path.exists(wav):
            write_wav(wav)
        th = play_wav_loop(wav)
        print("music:", "playing" if th else "аудиоплеер не найден (headless) — трек: " + wav)
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd); tty.setraw(fd)
    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[H")
    paused = False; stop = False; t0 = time.time(); acc = 0.0
    try:
        while not stop:
            dt = 1.0 / a.fps
            if not paused:
                tree.t += dt
                sys.stdout.write("\x1b[H" + tree.frame_ansi() + "\x1b[J")
                sys.stdout.flush()
            r, _, _ = select.select([sys.stdin], [], [], dt)
            if r:
                k = sys.stdin.read(1)
                if k == " ": paused = not paused
                elif k in ("q", "Q", "\x1b"): stop = True
                elif k in ("r", "R"): tree.t = 0; tree.rnd.seed(7); tree.__init__(seed=7)
            if a.duration and time.time() - t0 > a.duration: stop = True
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        sys.stdout.write("\x1b[?25l\x1b[?1049l")

if __name__ == "__main__":
    main()
