#!/usr/bin/env python3
"""Vídeo «explicado» vertical 1080x1920 a partir de guion.json, todo dibujado con código.
Voz Azure (proxy pone la clave), subtítulos palabra a palabra, boca sincronizada con la voz,
parpadeo, entradas con rebote, música original y efectos sintetizados.
Uso: python3 render.py <carpeta_produccion>   → salida/video.mp4"""
import json, math, random, re, subprocess, sys, urllib.request, wave
from pathlib import Path
from xml.sax.saxutils import escape
import numpy as np
import cairo
sys.path.insert(0, str(Path(__file__).parent))
import dibujo as d

FPS = 25
URL = "https://francecentral.tts.speech.microsoft.com/cognitiveservices/v1"
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
PIPE = Path(__file__).resolve().parents[1]
prod = Path(sys.argv[1]).resolve()
g = json.loads((prod / "guion.json").read_text())
(prod / "audio").mkdir(exist_ok=True); (prod / "salida").mkdir(exist_ok=True)
tmp = prod / "tmp"; tmp.mkdir(exist_ok=True)
voz = g["voz"]


# Palabras que la voz lee mal: se cambian SOLO en el audio (los subtítulos no cambian).
# Valor que empieza por "ipa:" = pronunciación exacta sonido a sonido (ʎ = «ll», β = «v» suave).
PRONUNCIACION = {"déjà vu": "ipa:deʎaˈβu", "deja vu": "ipa:deʎaˈβu"}
PRONUNCIACION.update(g.get("pronunciacion", {}))


def para_voz(texto):
    texto = escape(texto)
    for k, v in PRONUNCIACION.items():
        nuevo = f"<phoneme alphabet='ipa' ph='{v[4:]}'>{k}</phoneme>" if v.startswith("ipa:") else escape(v)
        texto = re.sub(re.escape(escape(k)), nuevo, texto, flags=re.I)
    return texto


def tts(texto, out):
    if out.exists():
        return
    t = para_voz(texto)
    if voz.get("velocidad"):
        t = f"<prosody rate='{voz['velocidad']}'>{t}</prosody>"
    ssml = f"<speak version='1.0' xml:lang='{voz['idioma']}'><voice name='{voz['nombre']}'>{t}</voice></speak>"
    req = urllib.request.Request(URL, data=ssml.encode(), headers={
        "Ocp-Apim-Subscription-Key": "proxy-injected", "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "neido"})
    out.write_bytes(urllib.request.urlopen(req, timeout=60).read())


def leer_wav(p):
    with wave.open(str(p)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        return a, w.getframerate()


def recortar_silencio(a, sr):
    m = np.where(np.abs(a) > 0.01)[0]
    return a[max(0, m[0] - int(.03 * sr)): m[-1] + int(.08 * sr)] if len(m) else a


def silabas(p):
    return max(1, len([c for i, c in enumerate(p.lower()) if c in "aeiouáéíóúü" and (i == 0 or p.lower()[i - 1] not in "aeiouáéíóúü")]))


def tiempos_palabras(texto, dur):
    """Reparte la duración por sílabas; las comas y puntos añaden pausa."""
    pal = texto.split()
    pesos = [silabas(p) + (1.6 if p[-1] in ".?!…" else 0.9 if p[-1] in ",;:" else 0) for p in pal]
    tot = sum(pesos); t = 0; res = []
    for p, w in zip(pal, pesos):
        res.append((p, t, t + dur * w / tot)); t += dur * w / tot
    return res


# ---------- 1. voz por plano ----------
SR = 24000
planos = g["planos"]
pistas, t = [], 0.4
for i, pl in enumerate(planos):
    wav = prod / "audio" / f"p{i:02d}.wav"
    tts(pl["texto"], wav)
    a, sr = leer_wav(wav); a = recortar_silencio(a, sr)
    pl["ini"], pl["dvoz"] = t, len(a) / sr
    pl["fin"] = t + pl["dvoz"] + pl.get("pausa", 0.18)
    pl["palabras"] = tiempos_palabras(pl["texto"], pl["dvoz"])
    pistas.append((t, a)); t = pl["fin"]
TOTAL = t + 0.6
planos[-1]["fin"] = TOTAL
voz_total = np.zeros(int(TOTAL * SR) + SR)
for t0, a in pistas:
    voz_total[int(t0 * SR): int(t0 * SR) + len(a)] += a
# envolvente para la boca
ven = int(SR / FPS)
env = np.array([np.sqrt(np.mean(voz_total[i * ven:(i + 1) * ven] ** 2)) for i in range(int(TOTAL * FPS) + 1)])
env = np.clip(env / (np.percentile(env[env > 0.005], 90) if (env > 0.005).any() else 1), 0, 1)

# ---------- 2. efectos y música ----------
def sfx_pop(sr=SR):
    n = int(.09 * sr); tt = np.arange(n) / sr
    return 0.5 * np.sin(2 * np.pi * (900 - 5000 * tt) * tt) * np.exp(-tt * 40)


def sfx_whoosh(sr=SR):
    n = int(.28 * sr); rng = np.random.default_rng(1); r = rng.standard_normal(n)
    r = np.convolve(r, np.ones(12) / 12, "same"); tt = np.linspace(0, 1, n)
    return 0.25 * r * np.sin(np.pi * tt) ** 2


efectos = np.zeros_like(voz_total)
for i, pl in enumerate(planos):
    s = sfx_whoosh() if i % 2 else sfx_pop()
    k = int(max(0, pl["ini"] - 0.12) * SR); efectos[k:k + len(s)] += s[:len(efectos) - k]
    if pl.get("cartel"):
        s = sfx_pop(); k = int((pl["ini"] + 0.15) * SR); efectos[k:k + len(s)] += s * 0.8
    ni = len(pl.get("imagenes", []))
    for j in range(1, ni):   # cambio de imagen dentro del plano
        s = sfx_whoosh(); k = int(max(0, pl["ini"] + (pl["fin"] - pl["ini"]) * j / ni - 0.1) * SR)
        efectos[k:k + len(s)] += s[:len(efectos) - k] * 0.8
for pl in planos:   # sonido de estornudo sintetizado (aire + chasquido)
    ni = len(pl.get("imagenes", []))
    for kk, ef in pl.get("efectos_img", {}).items():
        if ef["tipo"] != "estornudo" or not ni: continue
        t_e = pl["ini"] + (pl["fin"] - pl["ini"]) * int(kk) / ni + ef.get("t", 0.5)
        n = int(0.45 * SR); tt = np.arange(n) / SR; rng = np.random.default_rng(3)
        ruido = np.convolve(rng.standard_normal(n), np.ones(4) / 4, "same")
        s_e = 0.55 * ruido * np.exp(-tt * 7) * np.clip(tt / 0.02, 0, 1)
        k0 = int(t_e * SR); efectos[k0:k0 + n] += s_e[:len(efectos) - k0]
mezcla = voz_total * 0.95 + efectos * 0.5
pcm = (np.clip(mezcla, -1, 1) * 32767).astype(np.int16)
with wave.open(str(tmp / "voz.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
subprocess.run([sys.executable, str(PIPE / "musica" / "curiosidad.py"), str(tmp / "m.mid"), str(TOTAL)], check=True)
subprocess.run(["fluidsynth", "-ni", "-g", "0.7", "-F", str(tmp / "m.wav"), "-r", "48000", SF2, str(tmp / "m.mid")],
               check=True, capture_output=True)

# ---------- 3. imagen ----------
reparto = g["reparto"]


def rebote(x):
    """0→1 con rebote (entrada pop)."""
    if x >= 1: return 1.0
    if x <= 0: return 0.0
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


def subtitulo(ctx, pl, tl):
    pal = pl["palabras"]
    act = next((i for i, (_, a, b) in enumerate(pal) if a <= tl < b), None)
    if act is None:
        if tl >= pal[-1][2] and tl < pal[-1][2] + 0.25: act = len(pal) - 1
        else: return
    # grupos de hasta 3 palabras, cortando tras puntuación
    grupos, gr = [], []
    for i, (p, _, _) in enumerate(pal):
        gr.append(i)
        if len(gr) == 3 or p[-1] in ".,?!;:…":
            grupos.append(gr); gr = []
    if gr: grupos.append(gr)
    grupo = next(gr for gr in grupos if act in gr)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    tam = 104; ctx.set_font_size(tam)
    textos = [pal[i][0] for i in grupo]
    anchos = [ctx.text_extents(x).x_advance for x in textos]
    esp = ctx.text_extents(" ").x_advance
    total = sum(anchos) + esp * (len(textos) - 1)
    esc = min(1.0, 960 / total)
    acs = pl.get("actores", [])
    y = pl.get("sub_y", max(950, min(1500, min(a.get("y", 1850) - 430 * a.get("escala", 0.9) for a in acs))) if acs else (1480 if pl.get("imagenes") else 1600))
    ctx.save(); ctx.translate(540, y); ctx.scale(esc, esc)
    x = -total / 2
    for i, txt, an in zip(grupo, textos, anchos):
        ap = pal[i][1]
        if tl >= ap - 0.02:
            k = min(1, (tl - ap + 0.02) / 0.12); s = 0.7 + 0.3 * rebote(k)
            ctx.save(); ctx.translate(x + an / 2, 0); ctx.scale(s, s)
            ctx.move_to(-an / 2, tam * 0.35); ctx.text_path(txt)
            ctx.set_source_rgb(*d.TINTA); ctx.set_line_width(16); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve()
            ctx.set_source_rgb(*(d.hexa("#ffd23f") if i == act else (1, 1, 1))); ctx.fill()
            ctx.restore()
        x += an + esp
    ctx.restore()


_imgs = {}


def imagen(nombre):
    if nombre not in _imgs:
        f = prod / "img" / f"{nombre}.jpg"
        if not f.exists():
            sys.exit(f"Falta {f}: ejecuta primero imagenes.py")
        from PIL import Image
        im = Image.open(f).convert("RGB"); w, h = im.size
        datos = bytearray(Image.merge("RGBA", (*im.split()[::-1], Image.new("L", im.size, 255))).tobytes())  # BGRA
        _imgs[nombre] = cairo.ImageSurface.create_for_data(datos, cairo.FORMAT_ARGB32, w, h, w * 4)
        _imgs[nombre + "_buf"] = datos
    return _imgs[nombre]


def efecto_img(ctx, ef, ti, tg):
    """Efectos animados encima de una imagen: «estornudo» (chorro de gotitas + ¡ACHÍS!) y «presion» (pulso rojo + flechas)."""
    x0, y0, t0 = ef.get("x", 540), ef.get("y", 860), ef.get("t", 0.5)
    if ef["tipo"] == "estornudo":
        u = ti - t0
        if u < 0: return
        rng = random.Random(7)
        if u < 0.25:   # fogonazo blanco
            ctx.rectangle(0, 0, d.W, d.H); ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - u / 0.25)); ctx.fill()
        for _ in range(220):
            ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05) if rng.random() < 0.35 else rng.uniform(0, 2 * math.pi)
            v = rng.uniform(500, 2200); r0 = rng.uniform(4, 16)
            dist = v * (1 - math.exp(-2.2 * u)) / 2.2
            x, y = x0 + math.cos(ang) * dist, y0 + math.sin(ang) * dist * 0.8 + 160 * u * u
            r = r0 * (1 + 2.5 * u); a = max(0, 0.9 - 0.45 * u)
            if a <= 0: continue
            ctx.arc(x, y, r, 0, 2 * math.pi); ctx.set_source_rgba(0.85, 0.95, 1, a); ctx.fill_preserve()
            ctx.set_source_rgba(1, 1, 1, a); ctx.set_line_width(2); ctx.stroke()
        niebla = cairo.RadialGradient(x0, y0, 10, x0, y0, 200 + 700 * min(u, 1))
        niebla.add_color_stop_rgba(0, 1, 1, 1, max(0, 0.55 - 0.4 * u)); niebla.add_color_stop_rgba(1, 1, 1, 1, 0)
        ctx.rectangle(0, 0, d.W, d.H); ctx.set_source(niebla); ctx.fill()
        k = rebote(u / 0.3)
        if k > 0 and u < 1.6:
            ctx.save(); ctx.translate(540, ef.get("texto_y", 640)); ctx.rotate(-0.08); ctx.scale(k, k)
            ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(190)
            e = ctx.text_extents("¡ACHÍS!"); ctx.move_to(-e.x_advance / 2, 60); ctx.text_path("¡ACHÍS!")
            ctx.set_source_rgb(*d.TINTA); ctx.set_line_width(26); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve()
            ctx.set_source_rgb(*d.hexa("#ffd23f")); ctx.fill(); ctx.restore()
    elif ef["tipo"] == "presion":
        pulso = 0.5 + 0.5 * math.sin(ti * 7)
        g = cairo.RadialGradient(x0, y0, 30, x0, y0, 420 + 60 * pulso)
        g.add_color_stop_rgba(0, 1, 0.15, 0.1, 0.55 * pulso + 0.15); g.add_color_stop_rgba(1, 1, 0, 0, 0)
        ctx.rectangle(0, 0, d.W, d.H); ctx.set_source(g); ctx.fill()
        for j in range(8):   # flechas que empujan hacia fuera
            a = j * math.pi / 4 + 0.2
            r1 = 230 + 50 * pulso + 25 * math.sin(ti * 7 + j); r2 = r1 + 180
            ctx.save(); ctx.translate(x0, y0); ctx.rotate(a)
            ctx.move_to(r1, 0); ctx.line_to(r2, 0)
            ctx.move_to(r2 - 60, -48); ctx.line_to(r2, 0); ctx.line_to(r2 - 60, 48)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.set_source_rgb(*d.TINTA); ctx.set_line_width(38); ctx.stroke_preserve()
            ctx.set_source_rgb(1, 0.3, 0.25); ctx.set_line_width(22); ctx.stroke(); ctx.restore()


def cine(ctx, pl, idx, tl, dur, tg):
    """Plano con imágenes generadas: cortes cada pocos segundos, zoom/desplazamiento lento,
    destello en cada corte, sacudida opcional y degradado abajo para leer los subtítulos."""
    n = len(pl["imagenes"]); k = min(n - 1, int(tl / dur * n)) if dur > 0 else 0
    ti = tl - dur * k / n; di = dur / n
    sup_i = imagen(f"p{idx:02d}_{k}")
    w, h = sup_i.get_width(), sup_i.get_height()
    base = max(d.W / w, d.H / h)
    u = min(1, max(0, ti / max(di, 0.1)))
    var = (idx * 3 + k) % 4      # cada imagen se mueve distinto
    z = (1.04 + 0.12 * u) if var in (0, 2) else (1.16 - 0.12 * u)
    dx = (-1 if var in (1, 2) else 1) * 50 * (u - 0.5)
    dy = (1 if var == 3 else -1) * 30 * (u - 0.5)
    if pl.get("tiembla"):
        dx += 9 * math.sin(tg * 47); dy += 7 * math.cos(tg * 39)
    ef0 = pl.get("efectos_img", {}).get(str(k))
    if ef0 and ef0["tipo"] == "estornudo" and 0 <= ti - ef0.get("t", 0.5) < 0.5:
        f = 1 - (ti - ef0.get("t", 0.5)) / 0.5; dx += 28 * f * math.sin(tg * 60); dy += 22 * f * math.cos(tg * 53)
    ctx.save(); ctx.translate(d.W / 2 + dx, d.H / 2 + dy); ctx.scale(base * z, base * z); ctx.translate(-w / 2, -h / 2)
    ctx.set_source_surface(sup_i, 0, 0); ctx.get_source().set_filter(cairo.FILTER_GOOD); ctx.paint(); ctx.restore()
    gr = cairo.LinearGradient(0, d.H * 0.55, 0, d.H)
    gr.add_color_stop_rgba(0, 0, 0, 0, 0); gr.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    ctx.rectangle(0, 0, d.W, d.H); ctx.set_source(gr); ctx.fill()
    ef = pl.get("efectos_img", {}).get(str(k))
    if ef: efecto_img(ctx, ef, ti, tg)
    destello = max(0, 1 - ti / 0.14) if (k > 0 or idx > 0) else 0
    if destello > 0:
        ctx.rectangle(0, 0, d.W, d.H); ctx.set_source_rgba(1, 1, 1, 0.55 * destello); ctx.fill()


def frame(ctx, n):
    tg = n / FPS
    pl = next((p for p in planos if p["ini"] - (0.4 if p is planos[0] else 0) <= tg < p["fin"]), planos[-1])
    tl = tg - pl["ini"]
    dur = pl["fin"] - pl["ini"]
    if pl.get("imagenes"):
        cine(ctx, pl, planos.index(pl), max(0, tl), dur, tg)
        if pl.get("cartel"):
            c = pl["cartel"]; k = rebote((tl - 0.12) / 0.35)
            if k > 0: d.cartel(ctx, c["texto"], 540, c.get("y", 340), k, c.get("tam", 130))
        subtitulo(ctx, pl, tl)
        return
    ctx.save()
    z = 1 + 0.045 * max(0, tl) / dur
    ctx.translate(540, 960); ctx.scale(z, z); ctx.translate(-540, -960)
    if pl.get("fondo") in ("gasolinera", "gasolinera_lluvia"): d.gasolinera(ctx, tg, pl["fondo"] == "gasolinera_lluvia")
    else: d.fondo(ctx, pl.get("fondo", "liso"), tg)
    ef = pl.get("efecto")
    if ef == "billetes": d.billetes(ctx, tg)
    if ef == "bombilla": d.bombilla(ctx, pl.get("efecto_x", 820), pl.get("efecto_y", 700), tg)
    if ef == "alucinaciones": d.alucinaciones(ctx, tg)
    ky = rebote((tl - 0.1) / 0.35)
    for ob in pl.get("objetos", []):   # objetos grandes que entran con rebote
        e = ob.get("escala", 1.0) * (0.3 + 0.7 * ky)
        if ob["tipo"] == "vaqueros": d.vaqueros(ctx, ob["x"], ob["y"], tg, e, ob.get("resalta", True), ob.get("remaches", True))
        if ob["tipo"] == "reloj": d.reloj(ctx, ob["x"], ob["y"], tg, e)
        if ob["tipo"] == "coche": d.coche(ctx, ob["x"], ob["y"], tg, e, ob.get("color", "#4b8fd9"), ob.get("tapa", "derecha"), ob.get("resalta", False))
        if ob["tipo"] == "indicador": d.indicador(ctx, ob["x"], ob["y"], tg, e, ob.get("lado", "izquierda"), ob.get("resalta", True))
        if ob["tipo"] == "memo": d.memo(ctx, ob["x"], ob["y"], tg, e)
        if ob["tipo"] == "cama": d.cama(ctx, ob["x"], ob["y"], tg, e)
        if ob["tipo"] == "hamburguesa": d.hamburguesa(ctx, ob["x"], ob["y"], tg, e)
        if ob["tipo"] == "cerebro": d.cerebro(ctx, ob["x"], ob["y"], tg, e, ob.get("brillo", True))
        if ob["tipo"] == "flecha" and ky > 0.5: d.flecha(ctx, *ob["de"], *ob["a"], tg)
    for j, ac in enumerate(pl.get("actores", [])):
        k = rebote((tl + 0.05 - j * 0.08) / 0.3)
        if k <= 0: continue
        sp = reparto[ac["quien"]]
        habla = ac.get("habla", False)
        boca = float(env[min(n, len(env) - 1)]) if habla else 0
        boca = 0 if boca < 0.12 else min(1, boca * 1.1)
        fase = (hash(ac["quien"]) % 100) / 100 * 3.3
        parp = 1.0 if ((tg + fase) % 3.3) < 0.12 else 0
        ex = ac.get("expr", "normal")
        if isinstance(ex, list):   # cambia de expresión a mitad del plano
            ex = ex[0] if tl < dur * ac.get("cambio", 0.5) else ex[1]
        est = dict(expr=ex, boca=boca, parpadeo=parp, brazos=tuple(ac.get("brazos", ["abajo", "abajo"])),
                   mira=ac.get("mira", 0), ladeo=(0.04 * math.sin(tg * 5) if habla else 0.02 * math.sin(tg * 1.3)))
        if ac.get("tiembla"): est["sacude"] = 0.03 * math.sin(tg * 40)
        e = ac.get("escala", 0.9)
        resp = 1 + 0.008 * math.sin(tg * 2.2 + j)
        ctx.save(); ctx.translate(ac.get("x", 540), ac.get("y", 1850))
        ctx.scale(e * (0.6 + 0.4 * k) * (-1 if ac.get("espejo") else 1), e * (0.6 + 0.4 * k) * resp)
        d.personaje(ctx, sp, est, tg); ctx.restore()
    if ef == "lluvia": d.lluvia(ctx, tg)
    if ef == "burbujas":
        a0 = pl["actores"][0]
        d.burbujas(ctx, a0.get("x", 540), a0.get("y", 1850) - 840 * a0.get("escala", 0.9), tg)
    ctx.restore()
    if pl.get("cartel"):
        c = pl["cartel"]; k = rebote((tl - 0.12) / 0.35)
        if k > 0: d.cartel(ctx, c["texto"], 540, c.get("y", 340), k, c.get("tam", 130))
    subtitulo(ctx, pl, tl)


sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, d.W, d.H)
ctx = cairo.Context(sup)
nfr = int(TOTAL * FPS)
salida = prod / "salida" / "video.mp4"
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "1080x1920", "-r", str(FPS),
                       "-i", "-", "-i", str(tmp / "voz.wav"), "-i", str(tmp / "m.wav"),
                       "-filter_complex", "[2:a]volume=0.16,afade=t=out:st=%.2f:d=1.2[m];[1:a]aresample=48000[v];[v][m]amix=inputs=2:duration=first:normalize=0[a]" % (TOTAL - 1.3),
                       "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-t", f"{TOTAL:.2f}", str(salida)], stdin=subprocess.PIPE)
for n in range(nfr):
    ctx.set_operator(cairo.OPERATOR_SOURCE); ctx.set_source_rgb(0, 0, 0); ctx.paint(); ctx.set_operator(cairo.OPERATOR_OVER)
    frame(ctx, n)
    sup.flush(); ff.stdin.write(bytes(sup.get_data()))
ff.stdin.close(); ff.wait()
print(f"hecho {salida} {TOTAL:.1f} s")
