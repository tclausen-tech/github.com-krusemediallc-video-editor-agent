#!/usr/bin/env python3
"""UOOW Short 9:16 - trecho do call center (Neto x Gkay)."""
import sys; sys.argv = ['x', 'none']
import build as B
from build import *  # noqa
import subprocess, math, numpy as np
from PIL import Image, ImageDraw, ImageFilter

SW, SH = 1080, 1920
SEQ = [('C', 35.30, 38.30, 'hook'), ('C', 48.60, 62.55, 'plano'), ('N', 193.05, 227.90, 'resp')]
_t = 0.0; TLs = []
for kind, a, b, name in SEQ:
    f0 = round(_t * FPS); _t += b - a; f1 = round(_t * FPS)
    TLs.append(dict(kind=kind, a=a, b=b, name=name, f0=f0, nf=f1 - f0, o0=f0 / FPS))
TOT = round(_t * FPS)

B.init_assets()
LOGO = scale_to_h(colorize(B.LOGO_H, WHITE), 54)

def vbg():
    yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
    d = np.sqrt(((xx - SW * 0.5) / SW) ** 2 + ((yy - SH * 0.42) / SH) ** 2)
    t = np.clip(d / 0.7, 0, 1)[..., None]
    rgb = np.array([84, 22, 66], np.float32) * (1 - t) + np.array(DARK, np.float32) * t
    return Image.fromarray(rgb.astype(np.uint8)).convert('RGBA')
VBG = vbg()
WAVS = B.WAV

def bgv(t):
    fr = VBG.copy(); off = int((t * 38) % B.PERIOD)
    fr.alpha_composite(WAVS.crop((off, 0, off + SW, 1080)), (0, 600))
    return fr

def title_bar(kicker, title):
    return header_img(kicker, title)

def cap(fr, groups, t, y, hlfn=None, bleep=None, size=64):
    g, idx = find_group(groups, t)
    if g is None: return
    h = hlfn(g['words'][idx]) if hlfn else TEAL
    im = caption_img(g, idx, h, size, bleep)
    if im.width > SW - 60:
        im = im.resize((SW - 60, int(im.height * (SW - 60) / im.width)), Image.LANCZOS)
    k = ease_back((t - g['s'] + 0.05) / 0.12)
    paste_center(fr, im, SW / 2, y, scale=0.85 + 0.15 * k)

def clip_frames(a, b):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', '-i', 'clip.mp4', '-t', f'{b - a + 0.5:.3f}',
                          '-vf', f'fps={FPS}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    last = None
    while True:
        buf = p.stdout.read(2560 * 1440 * 3)
        if len(buf) < 2560 * 1440 * 3:
            while True: yield last
        last = Image.frombytes('RGB', (2560, 1440), buf); yield last

HEAD_C = header_img('NETO X GKAY', 'O PLANO "INFALÍVEL"')
HEAD_N = header_img('CONTRAPONTO', 'NÃO VAI DAR CERTO')

def render_clip(seg, emit):
    rd = clip_frames(seg['a'], seg['b'])
    def hlfn(w): return TEAL if w.get('speaker_id') == 'speaker_0' else PINK
    def bl(w): return any(w['start'] < e and w['end'] > s for s, e in BLEEP)
    for i in range(seg['nf']):
        tl = i / FPS; t = seg['a'] + tl
        src = next(rd)
        fr = bgv(seg['o0'] + tl)
        # main crop 1650x1238 (no watermark / hashtag) -> 1080x810
        main = src.crop((480, 0, 480 + 1650, 1238)).resize((1080, 810), Image.BILINEAR)
        z = 1 + 0.05 * (1 - ease_out(tl / 0.25)) if tl < 0.25 else 1
        if z != 1:
            main = main.resize((int(1080 * z), int(810 * z)), Image.BILINEAR).crop((int(540 * z - 540), int(405 * z - 405), int(540 * z + 540), int(405 * z + 405)))
        fr.paste(main, (0, 430))
        d = ImageDraw.Draw(fr)
        d.rectangle([0, 426, SW, 430], fill=TEAL); d.rectangle([0, 1240, SW, 1244], fill=TEAL)
        paste_a(fr, HEAD_C, 40, 220)
        paste_a(fr, LOGO, SW - 50 - LOGO.width, 140)
        cap(fr, CG, t, 1330, hlfn=hlfn, bleep=bl, size=60)
        if any(s - 0.05 <= t <= e + 0.15 for s, e in BLEEP):
            st = Image.new('RGBA', (260, 120), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
            sd.rounded_rectangle([0, 0, 259, 119], 24, fill=RED); sd.text((130, 60), 'PIII!', font=font('k', 64), fill=WHITE, anchor='mm')
            paste_center(fr, st.rotate(6, expand=True, resample=Image.BICUBIC), SW / 2, 1100)
        if tl < 0.1:
            paste_a(fr, Image.new('RGBA', (SW, SH), (255, 255, 255, 255)), 0, 0, alpha=(1 - tl / 0.1) * 0.6)
        emit(fr)

T_TEL = B.at('por telefone'); T_VU = B.T_VU; T_VT = B.T_VT; T_SOZ = B.T_SOZ
CARDS_N = [(T_TEL, 'VOTO POR TELEFONE?', 'ficou lá atrás, com o orelhão', RED),
           (T_VU, 'VOTO ÚNICO', 'conta com CPF • 1 voto por pessoa', TEAL),
           (T_VT, 'VOTO DA TORCIDA', 'repete, mas tem verificação anti-robô', YEL)]

def render_n(seg, emit):
    src = Image.open('ff/z_n5.png').convert('RGB')
    mask = Image.new('L', (1000, 563), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, 999, 562], 22, fill=255)
    border = rrect((1012, 575), 26, None, outline=TEAL + (255,), width=6)
    chip = B.pause_chip()
    cards = [(c[0], card_img(c[1], c[2], c[3], w=960)) for c in CARDS_N]
    for i in range(seg['nf']):
        tl = i / FPS; t = seg['a'] + tl
        fr = bgv(seg['o0'] + tl)
        paste_a(fr, HEAD_N, 40, 220)
        paste_a(fr, LOGO, SW - 50 - LOGO.width, 140)
        z = 1.22 + 0.1 * tl / (seg['b'] - seg['a'])
        sw, sh = src.size; cw, ch = sw / z, sh / z; x0 = (sw - cw) / 2 - sw * 0.04
        win = src.crop((int(x0), int(sh * 0.01), int(x0 + cw), int(sh * 0.01 + ch))).resize((1000, 563), Image.BILINEAR).convert('RGBA')
        win.putalpha(mask)
        ww = Image.new('RGBA', (1012, 575), (0, 0, 0, 0)); ww.alpha_composite(win, (6, 6)); ww.alpha_composite(border); ww.alpha_composite(chip, (12, 14))
        paste_center(fr, ww, SW / 2, 430 + 287, scale=0.85 + 0.15 * ease_back(tl / 0.45))
        for j, (ct, im) in enumerate([c for c in cards if c[0] <= t]):
            kc = (t - ct) / 0.35
            paste_a(fr, im, 52 + (1 - ease_back(kc)) * 500, 1030 + j * 140, alpha=min(1, kc * 2))
        if t < 226.40: cap(fr, NG, t, 1520)
        ks = (t - T_SOZ) / 0.25
        if ks > 0:
            im = Image.new('RGBA', (900, 200), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
            dd.rounded_rectangle([10, 10, 890, 190], 20, outline=RED, width=12, fill=(30, 0, 8, 220))
            dd.text((450, 100), 'CALL CENTER? NÃO ROLA', font=font('k', 60), fill=RED, anchor='mm')
            im = im.rotate(-8, expand=True, resample=Image.BICUBIC)
            paste_center(fr, im, SW / 2, 720, scale=1.6 - 0.6 * ease_out(ks))
        ke = (t - (T_SOZ + 0.9)) / 0.3
        if ke > 0:
            p = rrect((760, 96), 48, PINK + (255,)); pd = ImageDraw.Draw(p)
            pd.text((380, 48), 'VÍDEO COMPLETO NO CANAL', font=font('k', 40), fill=WHITE, anchor='mm')
            paste_center(fr, p, SW / 2, 920, scale=0.6 + 0.4 * ease_back(ke))
        if tl < 0.12:
            paste_a(fr, Image.new('RGBA', (SW, SH), (255, 255, 255, 255)), 0, 0, alpha=(1 - tl / 0.12) * 0.7)
        emit(fr)

def video():
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{SW}x{SH}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', 'short_v.mp4'],
                         stdin=subprocess.PIPE)
    emit = lambda fr: p.stdin.write(fr.convert('RGB').tobytes())
    for s in TLs:
        (render_clip if s['kind'] == 'C' else render_n)(s, emit)
    p.stdin.close(); p.wait()

def audio():
    SR = B.SR; N = int(TOT / FPS * SR) + SR; out = np.zeros((N, 2), np.float32)
    narr = load('narr.mp3', 'loudnorm=I=-16:TP=-1.5:LRA=11')
    clip = load('clip.mp4', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11')
    for s, e in BLEEP:
        i0, i1 = int(s * SR) - 600, int(e * SR) + 600; n = i1 - i0; tt = np.arange(n) / SR
        env = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / 240.0)
        clip[i0:i1] = (0.28 * np.sin(2 * np.pi * 1000 * tt) * env)[:, None]
    gain = np.zeros(N, np.float32)
    def put(sig, o, g=1.0):
        i0 = int(round(o * SR)); i1 = min(N, i0 + len(sig))
        if i1 > i0: out[i0:i1] += sig[:i1 - i0] * g
    sfx = {k: load(f'snd/{k}.mp3', 'loudnorm=I=-16:TP=-1.5') for k in ['whoosh', 'scratch', 'pop', 'ring', 'phone', 'buzzer']}
    for s in TLs:
        o0 = s['f0'] / FPS; i0 = int(o0 * SR); i1 = min(N, i0 + int(s['nf'] / FPS * SR))
        src = clip if s['kind'] == 'C' else narr
        seg = src[int(s['a'] * SR):int(s['a'] * SR) + (i1 - i0)].copy()
        if s['kind'] == 'N': seg[int((226.40 - s['a']) * SR):] = 0
        fade = np.minimum(1, np.arange(len(seg)) / (0.03 * SR))[:, None]
        put(seg * fade, o0)
        gain[i0:i1] = 0.05 if s['kind'] == 'C' else 0.16
        if s['kind'] == 'C' and o0 > 0: put(sfx['whoosh'], o0 - 0.2, 0.5)
        if s['kind'] == 'N':
            put(sfx['scratch'], o0 - 0.05, 0.45)
            ot = lambda tn: o0 + tn - s['a']
            for ct, *_ in CARDS_N: put(sfx['pop'], ot(ct), 0.55)
            put(sfx['ring'], ot(T_TEL), 0.35); put(sfx['phone'], ot(T_SOZ - 0.2), 0.3); put(sfx['buzzer'], ot(T_SOZ + 0.6), 0.4)
            put(sfx['pop'], ot(T_SOZ + 0.9), 0.5)
    mus = load('snd/musA.mp3', 'loudnorm=I=-16:TP=-1.5')[int(20 * SR):int(20 * SR) + N]
    k = int(0.25 * SR); g = np.convolve(gain, np.ones(k) / k, mode='same')
    tail = int(1.0 * SR); g[-tail:] *= np.linspace(1, 0, tail)
    out += mus * g[:, None]
    out = out[:int(TOT / FPS * SR)]; out.tofile('short.f32')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', 'short.f32',
                    '-af', 'loudnorm=I=-14:TP=-1.0:LRA=11', '-ar', str(SR), 'short.wav'], check=True)

if __name__ == '__main__':
    print('dur', TOT / FPS)
    video(); audio()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'short_v.mp4', '-i', 'short.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', '-shortest', 'UOOW_Short_Neto_CallCenter.mp4'], check=True)
    print('ok')
