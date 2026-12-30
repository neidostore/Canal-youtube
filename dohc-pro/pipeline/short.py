#!/usr/bin/env python3
"""DOHC PRO · Short vertical 1080x1920 a partir de guion.json, con gráficos de motor animados por código.
Voz Azure (la clave la pone el proxy), subtítulos palabra a palabra, música y efectos sintetizados (sin derechos de terceros).
Uso: python3 dohc-pro/pipeline/short.py <carpeta>   → <carpeta>/salida/video.mp4
Tipos de plano: imagen, letras, culata (foco admision|escape), valvulas, taco, anio, logo, ficha."""
import hashlib, json, math, re, subprocess, sys, urllib.request, wave
from pathlib import Path
from xml.sax.saxutils import escape
import numpy as np
import cairo
from PIL import Image

FPS, W, H, SR = 25, 1080, 1920, 24000
URL = "https://francecentral.tts.speech.microsoft.com/cognitiveservices/v1"
RAIZ = Path(__file__).resolve().parents[1]
ROJO, BLANCO, NEGRO, TIT, AZUL = (0.882, 0.071, 0.118), (0.933, 0.941, 0.953), (0.04, 0.04, 0.047), (0.50, 0.52, 0.54), (0.35, 0.65, 1.0)
FG, FS = "Kanit Black", "Chakra Petch"   # tipografías de marca (instaladas en el sistema)

prod = Path(sys.argv[1]).resolve()
g = json.loads((prod / "guion.json").read_text())
for d in ("audio", "salida"):
    (prod / d).mkdir(exist_ok=True)
voz = g["voz"]


# ---------------- audio ----------------
def tts(texto, out):
    if out.exists():
        return
    t = escape(texto)
    for k, v in g.get("pronunciacion", {}).items():
        t = t.replace(escape(k), f"<phoneme alphabet='ipa' ph='{v}'>{escape(k)}</phoneme>")
    ssml = (f"<speak version='1.0' xml:lang='es-ES'><voice name='{voz['nombre']}'>"
            f"<prosody pitch='{voz.get('tono', '0%')}' rate='{voz.get('velocidad', '0%')}'>{t}</prosody></voice></speak>")
    req = urllib.request.Request(URL, data=ssml.encode(), headers={
        "Ocp-Apim-Subscription-Key": "proxy-injected", "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "dohc-pro"})
    out.write_bytes(urllib.request.urlopen(req, timeout=90).read())


def leer(p):
    with wave.open(str(p)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    m = np.where(np.abs(a) > 0.01)[0]
    return a[max(0, m[0] - 600): m[-1] + 1500] if len(m) else a


def silabas(p):
    p = p.lower()
    return max(1, sum(1 for i, c in enumerate(p) if c in "aeiouáéíóúü" and (i == 0 or p[i - 1] not in "aeiouáéíóúü")))


planos = g["planos"]
pistas, t = [], 0.25 + (g.get("sonido_inicio") or {}).get("solo", 0)  # el acelerón suena solo antes de la voz
for i, pl in enumerate(planos):
    clave = hashlib.md5(json.dumps([voz, pl["texto"]]).encode()).hexdigest()[:8]
    f = prod / "audio" / f"p{i:02d}_{clave}.wav"
    pl["p_ini"] = t  # el plano empieza aquí; si lleva sonido real, la voz entra después de pl["sonido"]["solo"] s
    t += (pl.get("sonido") or {}).get("solo", 0)
    tts(pl["texto"], f)
    a = leer(f)
    dur = len(a) / SR
    pal = pl["texto"].split()
    pesos = [silabas(p) + (1.6 if p[-1] in ".?!:" else 0.9 if p[-1] in ",;" else 0) for p in pal]
    tot, acc, palabras = sum(pesos), 0, []
    for p, w in zip(pal, pesos):
        palabras.append((p, t + dur * acc / tot, t + dur * (acc + w) / tot)); acc += w
    pl.update(ini=t, fin=t + dur, palabras=palabras)
    pistas.append((t, a))
    t += dur + 0.22
TOTAL = t + 0.9
for i, pl in enumerate(planos):           # cada plano visual dura hasta que empieza el siguiente
    pl["v_ini"] = 0 if i == 0 else pl["p_ini"] - 0.1
    pl["v_fin"] = planos[i + 1]["p_ini"] - 0.1 if i + 1 < len(planos) else TOTAL

n = int(TOTAL * SR)
vozp = np.zeros(n, np.float32)
for t0, a in pistas:
    s = int(t0 * SR); vozp[s:s + len(a)] += a[:n - s]

# música original sintetizada: bombo + bajo pulsante + charles, en tono oscuro (sin derechos de terceros)
tt = np.arange(n) / SR
bpm = 120; beat = 60 / bpm
fase = (tt % beat) / beat
bombo = np.sin(2 * np.pi * (45 + 90 * np.exp(-fase * 18)) * (tt % beat)) * np.exp(-fase * 9)
notas = [41.2, 41.2, 49.0, 36.7]          # Mi, Mi, Sol, Re (graves)
nota = np.array(notas)[((tt // (beat * 4)) % 4).astype(int)]
bajo = np.sign(np.sin(2 * np.pi * nota * tt)) * 0.35 * (0.6 + 0.4 * np.exp(-((tt % (beat / 2)) / (beat / 2)) * 4))
rng = np.random.default_rng(3)
charles = rng.standard_normal(n) * np.exp(-(((tt + beat / 2) % beat) / beat) * 40) * 0.25
from numpy.fft import rfft, irfft
def pasa_bajos(x, fc):
    X = rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR); X[fr > fc] = 0; return irfft(X, len(x))
musica = 0.55 * bombo + 0.5 * pasa_bajos(bajo, 400) + 0.35 * np.diff(np.concatenate([[0], charles]))
musica *= np.clip(tt / 1.5, 0, 1) * np.clip((TOTAL - tt) / 1.5, 0, 1)
# acelerón de motor REAL al inicio (grabación con licencia de la biblioteca) y "whoosh" en cada cambio de plano
efectos = np.zeros(n, np.float32)
si = json.loads((prod / "guion.json").read_text()).get("sonido_inicio")
if si:
    crudo = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(si["desde"]), "-t", str(si["dur"]), "-i",
                            str(RAIZ / "biblioteca" / "clips" / si["archivo"]), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                           capture_output=True).stdout
    m = np.frombuffer(crudo, np.int16).astype(np.float32) / 32768
    m = m / (np.abs(m).max() + 1e-9) * si.get("volumen", 0.8)
    m *= np.minimum(1, np.arange(len(m)) / (0.03 * SR)) * np.minimum(1, (len(m) - np.arange(len(m))) / (0.5 * SR))
    solo = si.get("solo", 0); tm = np.arange(len(m)) / SR
    m *= np.where(tm < solo, 1.0, 0.3 + 0.7 * np.exp(-(tm - solo) * 6))  # baja cuando entra la voz
    L = min(len(m), n); efectos[:L] += m[:L]
def sonido_real(si):
    crudo = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(si["desde"]), "-t", str(si["dur"]), "-i",
                            str(RAIZ / "biblioteca" / "clips" / si["archivo"]), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                           capture_output=True).stdout
    m = np.frombuffer(crudo, np.int16).astype(np.float32) / 32768
    m = m / (np.abs(m).max() + 1e-9) * si.get("volumen", 0.8)
    tm = np.arange(len(m)) / SR; solo = si.get("solo", 0)
    m *= np.minimum(1, tm / 0.03) * np.minimum(1, (len(m) / SR - tm) / 0.5)
    return m * np.where(tm < solo, 1.0, si.get("fondo", 0.25) + (1 - si.get("fondo", 0.25)) * np.exp(-(tm - solo) * 6))


for pl in planos:
    if pl.get("sonido"):
        m = sonido_real(pl["sonido"]); s0 = int(pl["p_ini"] * SR); L = min(len(m), n - s0)
        if L > 0: efectos[s0:s0 + L] += m[:L]
for pl in planos[1:]:
    s = int(pl["v_ini"] * SR); Lw = int(0.35 * SR)
    if s + Lw < n:
        ruido = rng.standard_normal(Lw) * np.sin(np.linspace(0, np.pi, Lw)) ** 2
        efectos[s:s + Lw] += pasa_bajos(ruido, 2500) * 0.18
mezcla = vozp * 1.0 + musica * 0.16 + efectos
# compresión suave para que la voz mande
mezcla = np.tanh(mezcla * 1.3) / np.tanh(1.3)
wav = prod / "salida" / "audio.wav"
with wave.open(str(wav), "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mezcla, -1, 1) * 32000).astype(np.int16).tobytes())


# ---------------- dibujo ----------------
def suave(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)


def rebote(x):
    if x >= 1: return 1.0
    if x <= 0: return 0.0
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


def fuente(ctx, fam, tam, cursiva=True):
    ctx.select_font_face(fam, cairo.FONT_SLANT_ITALIC if cursiva else cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(tam)


def texto(ctx, s, x, y, tam, color=BLANCO, fam=FG, borde=10, centro=True, cursiva=True, alfa=1.0):
    fuente(ctx, fam, tam, cursiva)
    e = ctx.text_extents(s)
    x0 = x - e.x_advance / 2 if centro else x
    ctx.move_to(x0, y); ctx.text_path(s)
    if borde:
        ctx.set_source_rgba(0, 0, 0, alfa); ctx.set_line_width(borde); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve()
    ctx.set_source_rgba(*color, alfa); ctx.fill()
    return e.x_advance


_cache = {}


def superficie(nombre):
    if nombre not in _cache:
        p = prod / "img" / nombre
        if not p.exists():
            p = RAIZ / "marca" / "final" / nombre
        im = Image.open(p).convert("RGBA"); w, h = im.size
        r, gg, b, a = im.split()
        buf = bytearray(Image.merge("RGBA", (b, gg, r, a)).tobytes())
        _cache[nombre] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, w * 4), buf)
    return _cache[nombre][0]


CLIPS = RAIZ / "biblioteca" / "clips"


class Clip:
    """Lee un clip REAL de la biblioteca ya recortado a 1080x1920 (vertical), cuadro a cuadro."""
    def __init__(self, nombre, desde=0.0, x=0.5, vel=1.0):
        vf = (f"setpts=PTS/{vel},crop=ih*9/16:ih:(iw-ih*9/16)*{x}:0,scale={W}:{H}:flags=lanczos,fps={FPS},"
              "eq=contrast=1.08:saturation=1.12")
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(desde), "-i", str(CLIPS / nombre), "-an",
                                   "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE)
        self.ult = None

    def cuadro(self):
        b = self.p.stdout.read(W * H * 4)
        if len(b) == W * H * 4: self.ult = bytearray(b)
        if self.ult is None: self.ult = bytearray(W * H * 4)
        return cairo.ImageSurface.create_for_data(self.ult, cairo.FORMAT_ARGB32, W, H, W * 4)

    def cerrar(self):
        self.p.kill()


_lectores = {}


def clip_de(pl, tl, dur):
    """Un plano puede llevar varios clips seguidos: pl["clips"] = [{"archivo", "desde", "x", "vel"}, ...]."""
    cs = pl["clips"]; i = min(int(tl / dur * len(cs)), len(cs) - 1)
    clave = (id(pl), i)
    if clave not in _lectores:
        for k in list(_lectores): _lectores.pop(k).cerrar()
        c = cs[i]; _lectores[clave] = Clip(c["archivo"], c.get("desde", 0), c.get("x", 0.5), c.get("vel", 1.0))
    return _lectores[clave].cuadro(), i > 0 and (tl - i * dur / len(cs)) < 0.1


def video_real(ctx, pl, tl, dur, oscuro=0.0):
    sup, corte = clip_de(pl, tl, dur)
    k = 1.0 + 0.06 * tl / max(dur, 0.1)  # empuje suave de cámara
    ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(k, k); ctx.translate(-W / 2, -H / 2)
    ctx.set_source_surface(sup, 0, 0); ctx.paint(); ctx.restore()
    lg = cairo.LinearGradient(0, 0, 0, H)
    lg.add_color_stop_rgba(0, 0, 0, 0, 0.45); lg.add_color_stop_rgba(0.35, 0, 0, 0, 0.0)
    lg.add_color_stop_rgba(0.65, 0, 0, 0, 0.3); lg.add_color_stop_rgba(1, 0, 0, 0, 0.85)
    ctx.set_source(lg); ctx.paint()
    if oscuro: ctx.set_source_rgba(0.02, 0.02, 0.03, oscuro); ctx.paint()
    if corte: ctx.set_source_rgba(1, 1, 1, 0.35); ctx.paint()


def cartel(ctx, txt, tl, y=520):
    a = rebote(tl / 0.35)
    ctx.save(); ctx.translate(W / 2, y); ctx.scale(max(a, 1e-3), max(a, 1e-3)); ctx.rotate(-0.06)
    fuente(ctx, FG, 170); e = ctx.text_extents(txt)
    ctx.rectangle(-e.x_advance / 2 - 40, -150, e.x_advance + 80, 200); ctx.set_source_rgb(*ROJO); ctx.fill()
    texto(ctx, txt, 0, 0, 170, BLANCO, borde=0)
    ctx.restore()


_fotos = {}


def foto_vertical(nombre):
    """Foto horizontal → lienzo vertical: la foto entera en el centro y, detrás, la misma ampliada y desenfocada."""
    if nombre not in _fotos:
        from PIL import ImageFilter, ImageEnhance
        im = Image.open(CLIPS / nombre).convert("RGB"); w, h = im.size
        k = max(W / w, H / h); bg = im.resize((int(w * k) + 2, int(h * k) + 2)).crop((0, 0, W, H))
        bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(40))).enhance(0.45)
        k2 = W * 1.06 / w if w >= h else 1500 / h
        fg = im.resize((int(w * k2), int(h * k2)), Image.LANCZOS)
        _fotos[nombre] = (bg, fg)
    return _fotos[nombre]


def pil_a_cairo(im):
    b = bytearray(im.convert("RGBA").tobytes("raw", "BGRA"))
    return cairo.ImageSurface.create_for_data(b, cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4), b


def foto_real(ctx, pl, tl, dur):
    fs = pl["fotos"]; i = min(int(tl / dur * len(fs)), len(fs) - 1); tli = tl - i * dur / len(fs); di = dur / len(fs)
    bg, fg = foto_vertical(fs[i])
    sb, _b1 = pil_a_cairo(bg); ctx.set_source_surface(sb, 0, 0); ctx.paint()
    sf, _b2 = pil_a_cairo(fg); k = 1.0 + 0.08 * tli / max(di, 0.1)
    ctx.save(); ctx.translate(W / 2 + (-30 + 60 * tli / max(di, 0.1)) * (1 if i % 2 else -1), 760)
    ctx.scale(k, k); ctx.translate(-fg.width / 2, -fg.height / 2)
    ctx.set_source_surface(sf, 0, 0); ctx.paint(); ctx.restore()
    if i > 0 and tli < 0.1: ctx.set_source_rgba(1, 1, 1, 0.35 * (1 - tli / 0.1)); ctx.paint()
    if pl.get("ficha"):  # rótulo con el modelo y el dato del motor
        a = rebote(tl / 0.35); f1, f2 = pl["ficha"]
        ctx.save(); ctx.translate(W / 2, 300); ctx.scale(max(a, 1e-3), max(a, 1e-3)); ctx.rotate(-0.04)
        fuente(ctx, FG, 92); e = ctx.text_extents(f1); t1 = 92 * min(1.0, 930 / max(e.x_advance, 1))
        fuente(ctx, FG, t1); ancho = max(ctx.text_extents(f1).x_advance, 300) + 70
        ctx.rectangle(-ancho / 2, -88, ancho, 118); ctx.set_source_rgb(*ROJO); ctx.fill()
        texto(ctx, f1, 0, -(92 - t1) * 0.35, t1, BLANCO, borde=0)
        fuente(ctx, FS, 50, cursiva=False); e2 = ctx.text_extents(f2); a2 = e2.x_advance + 50
        ctx.rectangle(-a2 / 2, 40, a2, 70); ctx.set_source_rgb(0.04, 0.04, 0.05); ctx.fill()
        texto(ctx, f2, 0, 92, 50, BLANCO, fam=FS, borde=0, cursiva=False)
        ctx.restore()


def fondo(ctx, tl):
    ctx.set_source_rgb(*NEGRO); ctx.paint()
    # fibra de carbono
    p = 18
    for y in range(0, H, p):
        for x in range(0, W, p):
            if ((x // p) + (y // p)) % 2:
                ctx.rectangle(x, y, p, p)
    ctx.set_source_rgba(1, 1, 1, 0.025); ctx.fill()
    rg = cairo.RadialGradient(W / 2, H * 0.42, 50, W / 2, H * 0.42, 1100)
    rg.add_color_stop_rgba(0, 0.45, 0.02, 0.05, 0.35); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(rg); ctx.paint()
    # líneas de velocidad que cruzan
    for k in range(6):
        y = (180 + k * 290 + tl * 60 * (k % 3 + 1)) % H
        x = ((tl * 900 * (1 + k % 2)) + k * 400) % (W + 800) - 400
        ctx.move_to(x, y); ctx.line_to(x + 300, y)
        ctx.set_source_rgba(*ROJO, 0.25); ctx.set_line_width(3); ctx.stroke()


def imagen_kb(ctx, nombre, tl, dur, cartel=None):
    s = superficie(nombre); iw, ih = s.get_width(), s.get_height()
    k = max(W / iw, H / ih) * (1.08 + 0.10 * tl / max(dur, 0.1))
    ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.translate(-iw / 2 - 20 * tl / max(dur, 1), -ih / 2)
    ctx.set_source_surface(s, 0, 0); ctx.paint(); ctx.restore()
    lg = cairo.LinearGradient(0, 0, 0, H)
    lg.add_color_stop_rgba(0, 0, 0, 0, 0.55); lg.add_color_stop_rgba(0.35, 0, 0, 0, 0.05)
    lg.add_color_stop_rgba(0.62, 0, 0, 0, 0.35); lg.add_color_stop_rgba(1, 0, 0, 0, 0.9)
    ctx.set_source(lg); ctx.paint()
    if cartel:
        a = rebote(tl / 0.35)
        ctx.save(); ctx.translate(W / 2, 520); ctx.scale(max(a, 1e-3), max(a, 1e-3)); ctx.rotate(-0.06)
        fuente(ctx, FG, 170); e = ctx.text_extents(cartel)
        ctx.rectangle(-e.x_advance / 2 - 40, -150, e.x_advance + 80, 200); ctx.set_source_rgb(*ROJO); ctx.fill()
        texto(ctx, cartel, 0, 0, 170, BLANCO, borde=0)
        ctx.restore()


def letras(ctx, tl, pl):
    pal = pl["palabras"]
    def t_de(i): return pal[min(i, len(pal) - 1)][1] - pl["ini"]
    xs = [180, 420, 660, 900]
    for i, (L_, pal_en) in enumerate(zip("DOHC", ["DOUBLE", "OVERHEAD", "", "CAMSHAFT"])):
        a = rebote((tl - t_de(i)) / 0.3)
        if a <= 0: continue
        ctx.save(); ctx.translate(xs[i], 760); ctx.scale(max(a, 1e-3), max(a, 1e-3))
        ctx.rectangle(-105, -230, 210, 280)
        ctx.set_source_rgba(*ROJO, 0.95); ctx.fill()
        texto(ctx, L_, 0, 0, 240, BLANCO, borde=0)
        ctx.restore()
    # palabras en inglés debajo (aparecen con "Double Overhead Camshaft")
    t_en = t_de(4)
    if tl > t_en:
        a = suave((tl - t_en) / 0.4)
        for j, s in enumerate(["DOUBLE", "OVERHEAD", "CAMSHAFT"]):
            texto(ctx, s, W / 2, 960 + j * 105, 92, BLANCO if j != 1 else BLANCO, alfa=a, borde=8)
    t_es = t_de(8)
    if tl > t_es:
        a = suave((tl - t_es) / 0.4)
        ctx.rectangle(60, 1300, W - 120, 8); ctx.set_source_rgba(*ROJO, a); ctx.fill()


def culata(ctx, tl, foco):
    texto(ctx, "2 ÁRBOLES DE LEVAS", W / 2, 380, 84, BLANCO, borde=8)
    ctx.save(); ctx.translate(W / 2, 880); ctx.scale(1.3, 1.3); ctx.translate(-W / 2, -820)
    _culata(ctx, tl, foco)
    ctx.restore()


def _culata(ctx, tl, foco):
    cx, cy = W / 2, 820
    # bloque y culata
    ctx.rectangle(cx - 360, cy - 120, 720, 230); ctx.set_source_rgb(0.18, 0.18, 0.2); ctx.fill_preserve()
    ctx.set_source_rgb(*TIT); ctx.set_line_width(6); ctx.stroke()
    ctx.rectangle(cx - 250, cy + 110, 500, 470); ctx.set_source_rgb(0.12, 0.12, 0.14); ctx.fill_preserve()
    ctx.set_source_rgb(*TIT); ctx.stroke()
    # pistón
    ang = tl * 2 * math.pi * 1.2
    py = cy + 330 + 70 * math.cos(ang)
    ctx.rectangle(cx - 230, py, 460, 150); ctx.set_source_rgb(0.55, 0.57, 0.6); ctx.fill()
    for k in range(3):
        ctx.rectangle(cx - 230, py + 20 + k * 22, 460, 8); ctx.set_source_rgb(0.3, 0.3, 0.32); ctx.fill()
    # dos árboles de levas con lóbulos girando
    for lado, (x, nombre, col) in enumerate([(cx - 170, "ADMISIÓN", AZUL), (cx + 170, "ESCAPE", ROJO)]):
        activo = (foco == "admision" and lado == 0) or (foco == "escape" and lado == 1)
        a_l = ang + (0 if lado == 0 else math.pi)
        ctx.save(); ctx.translate(x, cy - 30); ctx.rotate(a_l)
        ctx.move_to(0, -95)
        ctx.curve_to(55, -95, 62, -20, 58, 10); ctx.arc(0, 0, 58, 0.17, math.pi - 0.17); ctx.curve_to(-62, -20, -55, -95, 0, -95)
        ctx.set_source_rgb(*(col if activo else TIT)); ctx.fill()
        ctx.restore()
        ctx.arc(x, cy - 30, 18, 0, 2 * math.pi); ctx.set_source_rgb(0.1, 0.1, 0.1); ctx.fill()
        # válvula: se abre cuando el lóbulo apunta hacia abajo
        abre = max(0, -math.cos(a_l)) ** 2 * 60
        vy = cy + 70 + abre
        ctx.rectangle(x - 10, cy + 40, 20, vy - cy - 40 + 60); ctx.set_source_rgb(0.75, 0.76, 0.78); ctx.fill()
        ctx.move_to(x - 70, vy + 70); ctx.line_to(x + 70, vy + 70); ctx.line_to(x + 30, vy + 40); ctx.line_to(x - 30, vy + 40); ctx.close_path()
        ctx.set_source_rgb(0.75, 0.76, 0.78); ctx.fill()
        texto(ctx, nombre, x, cy - 170, 58, col if activo else TIT, fam=FS, borde=6, cursiva=False)
        if activo and abre > 15:   # flujo de aire o gases
            for f in range(5):
                prog = ((tl * 1.6 + f / 5) % 1)
                if lado == 0:
                    px_, py_ = x - 300 + prog * 300, cy + 130 + prog * 90
                else:
                    px_, py_ = x + prog * 300, cy + 220 - prog * 90
                ctx.arc(px_, py_, 16 * (abre / 60), 0, 2 * math.pi); ctx.set_source_rgba(*col, 0.85); ctx.fill()


def valvulas(ctx, tl, pl):
    t4 = pl["palabras"][3][1] - pl["ini"]
    for k, (cx, nv, et) in enumerate([(290, 2, "2 VÁLVULAS"), (790, 4, "4 VÁLVULAS")]):
        a = rebote((tl - (0 if k == 0 else t4)) / 0.35)
        if a <= 0: continue
        ctx.save(); ctx.translate(cx, 820); ctx.scale(max(a, 1e-3), max(a, 1e-3))
        ctx.arc(0, 0, 210, 0, 2 * math.pi); ctx.set_source_rgb(0.14, 0.14, 0.16); ctx.fill_preserve()
        ctx.set_source_rgb(*(ROJO if nv == 4 else TIT)); ctx.set_line_width(12); ctx.stroke()
        pos = [(-75, 0, AZUL), (75, 0, ROJO)] if nv == 2 else [(-78, -78, AZUL), (78, -78, AZUL), (-78, 78, ROJO), (78, 78, ROJO)]
        r = 80 if nv == 2 else 62
        for (x, y, c) in pos:
            ctx.arc(x, y, r, 0, 2 * math.pi); ctx.set_source_rgb(*c); ctx.fill()
            ctx.arc(x, y, r * 0.55, 0, 2 * math.pi); ctx.set_source_rgba(0, 0, 0, 0.35); ctx.fill()
        ctx.restore()
        texto(ctx, et, cx, 1110, 70, ROJO if nv == 4 else BLANCO, borde=8)
    texto(ctx, "VISTA DESDE ARRIBA", W / 2, 500, 56, TIT, fam=FS, borde=6, cursiva=False)
    # leyenda
    for x, s_, c in ((250, "ADMISIÓN", AZUL), (700, "ESCAPE", ROJO)):
        ctx.arc(x, 1235, 22, 0, 2 * math.pi); ctx.set_source_rgb(*c); ctx.fill()
        texto(ctx, s_, x + 40, 1252, 52, c, fam=FS, borde=5, cursiva=False, centro=False)


def taco(ctx, tl, dur):
    cx, cy, r = W / 2, 900, 400
    a0, a1, roja = math.radians(140), math.radians(400), math.radians(330)
    for i in range(41):
        a = a0 + (a1 - a0) * i / 40; mayor = i % 5 == 0
        lr = 60 if mayor else 30
        ctx.move_to(cx + (r - lr) * math.cos(a), cy + (r - lr) * math.sin(a)); ctx.line_to(cx + r * math.cos(a), cy + r * math.sin(a))
        ctx.set_source_rgb(*(ROJO if a >= roja else BLANCO)); ctx.set_line_width(10 if mayor else 4); ctx.stroke()
    for k in range(1, 9):
        a = a0 + (a1 - a0) * k / 8
        texto(ctx, str(k), cx + (r - 110) * math.cos(a), cy + (r - 110) * math.sin(a) + 22, 60, ROJO if a >= roja else BLANCO, fam=FS, borde=0, cursiva=False)
    ctx.arc(cx, cy, r + 20, roja, a1); ctx.set_source_rgb(*ROJO); ctx.set_line_width(18); ctx.stroke()
    p = suave(tl / max(0.6, dur * 0.6)) * 0.97 + 0.01 * math.sin(tl * 40)
    a = a0 + (a1 - a0) * p
    ctx.move_to(cx, cy); ctx.line_to(cx + (r - 40) * math.cos(a), cy + (r - 40) * math.sin(a))
    ctx.set_source_rgb(*ROJO); ctx.set_line_width(16); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.arc(cx, cy, 45, 0, 2 * math.pi); ctx.set_source_rgb(0.12, 0.12, 0.13); ctx.fill()
    rpm = int(p * 8000 / 100) * 100
    texto(ctx, f"{rpm:,}".replace(",", "."), cx, cy + 230, 130, BLANCO, borde=8)
    texto(ctx, "RPM", cx, cy + 310, 60, TIT, fam=FS, borde=0, cursiva=False)
    texto(ctx, "+ VUELTAS  ·  + POTENCIA", W / 2, 400, 70, BLANCO, borde=8)


def anio(ctx, tl, pl):
    a = rebote(tl / 0.4)
    ctx.save(); ctx.translate(W / 2, 760); ctx.scale(max(a, 1e-3), max(a, 1e-3))
    texto(ctx, "1912", 0, 0, 330, ROJO, borde=14)
    ctx.restore()
    t2 = pl["palabras"][6][1] - pl["ini"]
    if tl > t2:
        b = suave((tl - t2) / 0.4)
        texto(ctx, "PEUGEOT L76", W / 2, 920, 110, BLANCO, borde=10, alfa=b)
        texto(ctx, "COCHE DE CARRERAS", W / 2, 1010, 54, TIT, fam=FS, borde=0, cursiva=False, alfa=b)
    t3 = pl["palabras"][min(10, len(pl["palabras"]) - 1)][1] - pl["ini"]
    if tl > t3:
        for j, s in enumerate(["DOBLE ÁRBOL", "+ 4 VÁLVULAS"]):
            c = rebote((tl - t3 - j * 0.5) / 0.3)
            if c <= 0: continue
            ctx.save(); ctx.translate(W / 2, 1160 + j * 120); ctx.scale(max(c, 1e-3), max(c, 1e-3))
            fuente(ctx, FG, 80); e = ctx.text_extents(s)
            ctx.rectangle(-e.x_advance / 2 - 30, -80, e.x_advance + 60, 105); ctx.set_source_rgb(*(ROJO if j else (0.2, 0.2, 0.22))); ctx.fill()
            texto(ctx, s, 0, 0, 80, BLANCO, borde=0)
            ctx.restore()


def logo(ctx, tl):
    s = superficie("perfil_800.png")
    a = rebote(tl / 0.45)
    k = 0.95 * a
    ctx.save(); ctx.translate(W / 2, 800); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.translate(-400, -400)
    ctx.arc(400, 400, 400, 0, 2 * math.pi); ctx.clip()
    ctx.set_source_surface(s, 0, 0); ctx.paint(); ctx.restore()
    if tl > 0.8:
        texto(ctx, "MÁQUINAS. POTENCIA. ADRENALINA.", W / 2, 1300, 52, BLANCO, fam=FS, borde=6, cursiva=False, alfa=suave((tl - 0.8) / 0.4))


def subtitulo(ctx, pl, T):
    pal = pl["palabras"]
    act = next((i for i, (_, a, b) in enumerate(pal) if a <= T < b), None)
    if act is None:
        if pal[-1][2] <= T < pal[-1][2] + 0.25: act = len(pal) - 1
        else: return
    grupos, gr = [], []
    for i, (p, _, _) in enumerate(pal):
        gr.append(i)
        if len(gr) == 3 or p[-1] in ".,?!;:":
            grupos.append(gr); gr = []
    if gr: grupos.append(gr)
    grupo = next(x for x in grupos if act in x)
    tam = 96; fuente(ctx, FG, tam)
    txts = [pal[i][0].upper() for i in grupo]
    anchos = [ctx.text_extents(x).x_advance for x in txts]; esp = ctx.text_extents(" ").x_advance
    tot = sum(anchos) + esp * (len(txts) - 1); esc = min(1.0, 980 / tot)
    ctx.save(); ctx.translate(W / 2, 1530); ctx.scale(esc, esc)
    x = -tot / 2
    for i, s, an in zip(grupo, txts, anchos):
        if T >= pal[i][1] - 0.02:
            k = 0.75 + 0.25 * rebote(min(1, (T - pal[i][1] + 0.02) / 0.12))
            ctx.save(); ctx.translate(x + an / 2, 0); ctx.scale(max(k, 1e-3), max(k, 1e-3))
            texto(ctx, s, 0, tam * 0.35, tam, ROJO if i == act else BLANCO, borde=16)
            ctx.restore()
        x += an + esp
    ctx.restore()


def cuadro(T):
    sup = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(sup)
    pl = next((p for p in planos if p["v_ini"] <= T < p["v_fin"]), planos[-1])
    tl, dur = T - pl["v_ini"], pl["v_fin"] - pl["v_ini"]
    tipo = pl["tipo"]
    if tipo == "imagen":
        imagen_kb(ctx, pl["img"], tl, dur, pl.get("cartel"))
    elif tipo == "foto":
        foto_real(ctx, pl, tl, dur)
    elif tipo == "clip":
        video_real(ctx, pl, tl, dur)
        if pl.get("cartel"): cartel(ctx, pl["cartel"], tl)
    else:
        if pl.get("clips"): video_real(ctx, pl, tl, dur, oscuro=pl.get("oscuro", 0.62))
        else: fondo(ctx, T)
        {"letras": lambda: letras(ctx, tl, pl), "culata": lambda: culata(ctx, tl, pl.get("foco")),
         "valvulas": lambda: valvulas(ctx, tl, pl), "taco": lambda: taco(ctx, tl, dur),
         "anio": lambda: anio(ctx, tl, pl), "logo": lambda: logo(ctx, tl)}[tipo]()
    # destello en el cambio de plano
    if tl < 0.12 and pl is not planos[0]:
        ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - tl / 0.12)); ctx.paint()
    # barra de progreso fina (retención)
    ctx.rectangle(0, H - 10, W * T / TOTAL, 10); ctx.set_source_rgb(*ROJO); ctx.fill()
    subtitulo(ctx, pl, T)
    return sup


salida = prod / "salida" / "video.mp4"
ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
for k in range(int(TOTAL * FPS)):
    ff.stdin.write(bytes(cuadro(k / FPS).get_data()))
ff.stdin.close(); ff.wait()
print(f"OK {salida} · {TOTAL:.1f} s")
