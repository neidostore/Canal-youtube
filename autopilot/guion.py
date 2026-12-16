"""Formato estándar de guion de Shock Mental → escenas.json de montar.py.

Un guion es un JSON con esta forma (Short):
{
  "formato": "short", "tipo": "ranking" | "curiosidad" | "historia", "categoria": "dinero",
  "tema": "...", "titulo_ranking": "LO MÁS LOCO VENDIDO",          # solo rankings (≤ 30 caracteres)
  "titulo": "...", "descripcion": "...", "comentario": "...", "etiquetas": ["..."],
  "fotos": {"nombre": "Archivo de Commons.jpg"},                   # solo Commons con licencia libre
  "clips": {"nombre": 1234567},                                    # ids del catálogo de Pexels (planos genéricos)
  "clips_commons": {"nombre": {"archivo": "Vídeo de Commons.webm", "desde": 12, "segundos": 8}},  # vídeo REAL de lo nombrado
  "frases": [
    {"t": "texto narrado", "img": ["nombre"] | "vid": ["nombre"],
     "rank": {"n": 5, "texto": "Algo · 2,9 M$", "emoji": "📱"},       # solo al presentar un puesto
     "sonido_real": 0.8,                                           # solo con vid: se oye el sonido original del clip (0-1)
     "respiro": 2.5,                                               # con sonido_real: segundos de silencio de la voz tras la frase
     "efecto": "cristal", "efecto_en": "roto",                     # efecto de sonido (EFECTOS) en esa palabra
     "cifra": "2,9 M$", "cifra_en": 3.0, "emoji": "😂", "emoji_en": 1.0, "kw": "palabra clave",
     "partida": "nombre"}                                          # solo largos: pantalla partida con otra foto o clip declarado
  ],
  "fuentes": [{"dato": "...", "fuente": "Medio", "url": "https://..."}],
  "portada_segundo": 2
}
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from . import medios
from .nucleo import PROD

BASE_ESTILO = {
    "tema": "shock",
    "voz": {"idioma": "es-US", "nombre": "es-US-Chirp3-HD-Achird", "velocidad": 1.15},
    "estilo": {"dinamico": True, "plano": 1.4},
    "formato": "vertical",
    "marca": {"logo": "marca/shockmental/perfil-sin-eslogan.png", "nombre": "SHOCK MENTAL"},
    "musica": {"archivo": "musica/wallpaper.mp3", "volumen": 0.09, "credito": '"Wallpaper" de Kevin MacLeod (incompetech.com)'},
}
# Biblioteca de música (elegida por el dueño el 1-dic-2026; Kevin MacLeod, incompetech.com, CC BY 4.0).
# Cada vídeo usa la de su ambiente y no repite la de los últimos vídeos montados.
# El volumen de cada tema iguala su sonoridad a la de Wallpaper (medida con volumedetect); five_armies.mp3 empieza en el 0:18.
MUSICAS = {   # 1-dic-2026: el dueño decide quedarse SOLO con Wallpaper (la de siempre). Las otras siguen en produccion/musica.
    "tension": [("wallpaper", "Wallpaper", 0.09)],
    "epica": [("wallpaper", "Wallpaper", 0.09)],
    "curiosa": [("wallpaper", "Wallpaper", 0.09)],
    # 9-dic-2026 (dueño, tras escuchar la prueba): SOLO misterio/investigación lleva Darkest Child; todo lo demás, Wallpaper
    # («no quiero cambiar mucho de estilo porque le da personalidad al canal»). Volumen igualado a Wallpaper (-15,0 vs -11,7 dB).
    "misterio": [("darkest_child", "Darkest Child", 0.131)],
}
# Tipos de Short con lista numerada del 5 al 1 en pantalla (3-dic-2026: «cosas» = serie «Mini Dosis de Shock #N: 5 cosas que no sabías»)
LISTA = ("ranking", "cosas")

# Efectos de sonido de la Biblioteca de audio de YouTube (prueba 4 aprobada por el dueño el 10-dic-2026: «Está ok»).
# Los archivos viven en produccion/efectos/yt (fuera de git: no se pueden redistribuir). nombre → (archivo sin .wav, volumen)
EFECTOS = {
    "explosion": ("yt/explosion_sweep", 0.77), "magia": ("yt/magic_chime_c", 0.55), "alarma": ("yt/siren_whistle_c", 0.66),
    "risa": ("yt/male_laugh_c", 0.66), "boing": ("yt/cartoon_boing", 0.88), "golpe": ("yt/cartoon_thunk_c", 0.66),
    "cristal": ("yt/glass_shatter", 0.9), "aplausos": ("yt/hand_claps_c", 0.55), "pop": ("yt/pop", 0.6),
    "burbujas": ("yt/bubbles_c", 0.6), "salpicadura": ("yt/water_splash_c", 0.6), "whoosh": ("yt/swoosh", 0.6),
    "celebracion": ("yt/crowd_celebration_c", 0.55), "eructo": ("yt/burp", 0.6), "cencerro": ("yt/cowbell", 0.6),
    "bofetada": ("yt/slap", 0.6), "silbato": ("yt/slide_whistle_drum", 0.6), "tictac": ("yt/clock_ticking_c", 0.5),
    "gato": ("yt/cat_purr", 0.6), "perro": ("yt/dog_snarl", 0.6), "zombi": ("yt/zombie_roar", 0.5),
    "caida": ("yt/drums_falling", 0.6), "metal": ("yt/metal_thud", 0.6), "chirrido": ("yt/straw_squeak_6", 0.5),
}


def _sfx(f: dict) -> dict | None:
    """«efecto» del guion → sfx de montar, sonando en la palabra «efecto_en» (voz a 1,15× ≈ 2,8 palabras/s)."""
    nombre = f.get("efecto")
    if nombre not in EFECTOS:
        return None
    archivo, vol = EFECTOS[nombre]
    if not (PROD / "efectos" / f"{archivo}.wav").exists():
        print(f"AVISO: falta el efecto «{nombre}» ({archivo}.wav): la frase irá sin él")
        return None
    en, w = 0.0, (f.get("efecto_en") or "").lower()
    if w and w in f["t"].lower():
        en = round(len(f["t"][: f["t"].lower().find(w)].split()) / 2.8, 2)
    return {"nombre": archivo, "vol": vol, "en": en}
AMBIENTE_TIPO = {"cosas": "curiosa", "ranking": "epica", "historia": "tension", "misterio": "tension", "curiosidad": "curiosa", "dosis": "curiosa", "quiz": "curiosa", "versus": "epica"}


def poner_musica(g: dict, video_id: str, evitar=()) -> dict:
    """Elige la música del vídeo (una sola vez) y pone su crédito en la descripción."""
    import zlib
    if not (g.get("musica") or {}).get("id"):
        if g.get("categoria") == "misterio" or g.get("tipo") == "misterio":
            amb = "misterio"
        else:
            amb = g.get("musica_ambiente") if g.get("musica_ambiente") in MUSICAS else AMBIENTE_TIPO.get(g.get("tipo"), "curiosa")
            if amb == "misterio":   # el guionista no puede pedir la de misterio para un vídeo que no lo es
                amb = "tension"
        ops = [m for m in MUSICAS[amb] if m[0] not in evitar] or MUSICAS[amb]
        mid, titulo, vol = ops[zlib.crc32(video_id.encode()) % len(ops)]
        g["musica"] = {"id": mid, "titulo": titulo, "archivo": f"musica/{mid}.mp3", "volumen": vol,
                       "credito": f'"{titulo}" de Kevin MacLeod (incompetech.com)'}
    cred = g["musica"]["credito"]
    desc = g.get("descripcion") or ""
    if cred not in desc:
        import re
        nueva, n = re.subn(r'["«“][^"»”\n]{1,40}["»”] de Kevin MacLeod \(incompetech\.com\)', cred.replace("\\", "\\\\"), desc)
        g["descripcion"] = nueva if n else desc.rstrip() + f"\nMúsica: {cred}. Licencia CC BY 4.0: http://creativecommons.org/licenses/by/4.0/"
    return g


PALABRAS_POR_SEGUNDO = 2.9   # voz del canal a 1,15x (medido en los rankings 07-09)
BASE_LARGO = {
    "tema": "shock", "tarjetas": "tarjetas-shock.html",
    "intro": {"video": "marca/shockmental/intro/intro.mp4", "audio": "marca/shockmental/intro/intro_audio.wav"},
    "musica": BASE_ESTILO["musica"], "estilo": {"dinamico": True, "plano": 1.6},
    "marco": {"titulo": "SHOCK&nbsp;<i>MENTAL</i>", "lema": "Tu dosis de asombro 🧠⚡", "logo": "marca/shockmental/perfil-sin-eslogan.png"},
    "voz": BASE_ESTILO["voz"], "videos_inicio": {},
}
NUMEROS = ["", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce"]


def todas_frases(g: dict) -> list[dict]:
    """Frases de un Short (g.frases) o de un largo (g.bloques[].frases)."""
    if g.get("formato") == "largo":
        return [f for b in g.get("bloques", []) for f in b.get("frases", [])]
    return g.get("frases", [])


def duracion_estimada(g: dict) -> float:
    fr = todas_frases(g)
    return sum(len(f["t"].split()) for f in fr) / PALABRAS_POR_SEGUNDO + 0.4 * len(fr)


def minimo_largo(g: dict, cfg: dict | None) -> float:
    """Duración mínima de un largo; la serie «Dosis» (formato «25 cosas que no sabías hace 5 minutos») tiene la suya."""
    cfg = cfg or {}
    serie = cfg.get("calendario", {}).get("serie_dosis") or {}
    if g.get("tipo") == "dosis" and serie.get("min_segundos"):
        return serie["min_segundos"]
    return cfg.get("calidad", {}).get("largo_min_segundos", 240)


def medios_de(g: dict) -> dict[str, str]:
    """Fotos y clips de un guion: clave única («foto:Archivo.jpg», «commons:Vídeo.webm», «pixabay:123», «pexels:456») → nombre."""
    m = {}
    for n, v in (g.get("fotos") or {}).items():
        m[f"foto:{v}"] = n
    for n, v in (g.get("clips") or {}).items():
        m[f"pexels:{v}"] = n
    for n, c in (g.get("clips_commons") or {}).items():
        if isinstance(c, dict):
            m[f"pixabay:{c['pixabay']}" if c.get("pixabay") else f"commons:{c.get('archivo')}"] = n
    return m


def repetidos(con, g: dict, video_id: str) -> list[str]:
    """11-dic-2026 (dueño: «algunos clips me suenan de algún ranking… cuidado para no repetir»): en los largos, ninguna foto
    ni clip que ya haya salido en un vídeo aprobado, programado o publicado (Short o largo)."""
    if g.get("formato") != "largo":
        return []
    mios, usados = medios_de(g), {}
    for vid, gj in con.execute("SELECT id, guion FROM videos WHERE id<>? AND guion IS NOT NULL AND "
                               "estado IN ('aprobado','programado','publicado')", (video_id,)):
        for k in set(medios_de(json.loads(gj) if isinstance(gj, str) else gj)) & set(mios):
            usados.setdefault(k, vid)
    return [f"«{mios[k]}» ({k.split(':', 1)[1]}) ya salió en {vid}: busca otra foto o clip, o cambia el dato" for k, vid in usados.items()]


def validar(g: dict, cfg: dict | None = None) -> list[str]:
    """Errores que impiden producir. Lista vacía = válido."""
    e = []
    for k in ("formato", "tipo", "tema", "titulo", "descripcion", "fuentes", "bloques" if g.get("formato") == "largo" else "frases"):
        if not g.get(k):
            e.append(f"falta «{k}»")
    if e:
        return e
    nombres_img, nombres_vid = set(g.get("fotos", {})), set(g.get("clips", {})) | set(g.get("clips_commons", {}))
    for n, c in (g.get("clips_commons") or {}).items():
        if not isinstance(c, dict) or not (str(c.get("archivo", "")).strip() or str(c.get("pixabay", "")).isdigit()):
            e.append(f"clips_commons «{n}»: falta «archivo» (título en Commons) o «pixabay» (id del vídeo)")
        elif not 1 <= float(c.get("segundos", 12)) <= 30 or float(c.get("desde", 0)) < 0:
            e.append(f"clips_commons «{n}»: «segundos» entre 1 y 30 y «desde» ≥ 0")
        if n in (g.get("clips") or {}):
            e.append(f"clip «{n}» repetido en clips y clips_commons")
    frases = todas_frases(g)
    for i, f in enumerate(frases):
        if not f.get("t", "").strip():
            e.append(f"frase {i + 1} sin texto")
        img, vid = f.get("img"), f.get("vid")
        if not img and not vid:
            e.append(f"frase {i + 1} sin imagen ni clip")
        if img and vid:
            e.append(f"frase {i + 1}: usa img o vid, no las dos")
        if f.get("sonido_real") is not None and (not vid or not 0 < float(f["sonido_real"]) <= 1):
            e.append(f"frase {i + 1}: «sonido_real» va solo con vid y entre 0 y 1")
        if f.get("respiro") is not None and (f.get("sonido_real") is None or not 0.5 <= float(f["respiro"]) <= 5):
            e.append(f"frase {i + 1}: «respiro» (0,5-5 s) va solo en frases con «sonido_real»")
        if f.get("efecto") is not None and f["efecto"] not in EFECTOS:
            e.append(f"frase {i + 1}: efecto «{f['efecto']}» no existe (usa uno de: {', '.join(EFECTOS)})")
        for n in img or []:
            if n not in nombres_img:
                e.append(f"frase {i + 1}: foto «{n}» no declarada en fotos")
        for n in vid or []:
            if n not in nombres_vid:
                e.append(f"frase {i + 1}: clip «{n}» no declarado en clips")
        if f.get("partida") is not None and (g["formato"] != "largo" or f["partida"] not in nombres_img | nombres_vid):
            e.append(f"frase {i + 1}: «partida» (solo en largos) debe ser una foto o clip declarado")
    for i, f in enumerate(g.get("extra_tiktok") or []):   # frases solo de la versión de TikTok
        for n in f.get("img") or []:
            if n not in nombres_img:
                e.append(f"extra_tiktok {i + 1}: foto «{n}» no declarada en fotos")
        for n in f.get("vid") or []:
            if n not in nombres_vid:
                e.append(f"extra_tiktok {i + 1}: clip «{n}» no declarado en clips")
        if not f.get("t", "").strip() or not (f.get("img") or f.get("vid")):
            e.append(f"extra_tiktok {i + 1}: necesita texto e img o vid")
    gancho = frases[0]["t"]
    if len(gancho.split()) > 30:
        e.append(f"gancho demasiado largo ({len(gancho.split())} palabras; máximo 30)")
    if g["formato"] == "largo" and g.get("tipo") == "misterio" and isinstance(cfg, dict)             and (cfg.get("calendario", {}).get("serie_misterios")):
        # 9-dic-2026 (dueño: «sí»): serie «Misterios de Shock», como la Dosis: título con número y miniatura collage con sello rojo
        if not re.search(r"🔎 Misterios de Shock #\d+", g.get("titulo", "")):
            e.append("título de la serie fuera de plantilla: debe terminar en «🔎 Misterios de Shock #N»")
        m0 = (g.get("miniaturas") or [{}])[0]
        if m0.get("layout") != "collage" or m0.get("sello1") != "MISTERIOS":
            e.append("miniatura A de Misterios: collage de 4 fotos con sello1 «MISTERIOS», numero «#N», sello3 «DE SHOCK», categoria «misterio»")
    if g["formato"] == "largo" and g.get("tipo") == "dosis" and _episodio_dosis(g) >= 2:
        # 4-dic-2026 (dueño): desde la Dosis #2, formato XpressTV: la mayoría de los datos con VÍDEO real (y su sonido)
        datos = [b for b in g["bloques"] if b.get("numero")]
        con_vid = sum(1 for b in datos if any(f.get("vid") for f in b.get("frases", [])))
        con_son = sum(1 for f in frases if f.get("sonido_real"))
        if datos and con_vid / len(datos) < 0.6:
            e.append(f"solo {con_vid} de {len(datos)} datos llevan vídeo: en la Dosis hace falta vídeo real en al menos el 60 % "
                     "(cambia los datos sin vídeo libre por otros que sí lo tengan)")
        if con_son < 3:
            e.append(f"solo {con_son} frases con sonido_real: en la Dosis, al menos 3 momentos donde se oiga el sonido real del clip")
        # 10-dic-2026 (dueño, prueba 4 «Está ok»): efectos de sonido en los momentos graciosos, como XpressTV.
        # Prueba 5 (dueño: «quizá hay demasiados efectos»): pocos y escogidos, como mucho uno por dato.
        con_fx = sum(1 for f in frases if f.get("efecto"))
        if not 4 <= con_fx <= 8:
            e.append(f"{con_fx} frases con «efecto»: en la Dosis, 4-8 efectos de sonido, solo en los momentos más graciosos o sorprendentes")
        for b in datos:
            if sum(1 for f in b.get("frases", []) if f.get("efecto")) > 1:
                e.append(f"dato «{b.get('nombre', '?')}»: como mucho un «efecto» por dato")
        # 7-dic-2026 (dueño): la Dosis es VARIADA, sin tema único, y con el título fijo de la serie
        n_ser = (cfg.get("calendario", {}).get("serie_dosis") or {}).get("datos", 25) if isinstance(cfg, dict) else 25
        if not g.get("titulo", "").startswith(f"{n_ser} cosas que no sabías hace 5 minutos"):
            e.append(f"título de la Dosis fuera de plantilla: debe empezar por «{n_ser} cosas que no sabías hace 5 minutos ⚡ Dosis #N»")
    if g["formato"] == "largo":
        mn = minimo_largo(g, cfg)
        if duracion_estimada(g) < mn:
            e.append(f"duración estimada {duracion_estimada(g):.0f} s < {mn} s para un vídeo largo")
    if g["formato"] == "short" and g["tipo"] in LISTA:
        if not g.get("titulo_ranking"):
            e.append("falta titulo_ranking")
        elif len(g["titulo_ranking"]) > 32:
            e.append("titulo_ranking demasiado largo (no cabe en pantalla, máximo 32)")
        puestos = sorted(f["rank"]["n"] for f in frases if f.get("rank"))
        if puestos != [1, 2, 3, 4, 5]:
            e.append(f"la lista debe tener los números 1-5 exactamente una vez (tiene {puestos})")
    if not all(f.get("url", "").startswith("http") for f in g["fuentes"]):
        e.append("todas las fuentes necesitan URL")
    max_s = (cfg or {}).get("calidad", {}).get("short_max_segundos", 75)
    if g["formato"] == "short" and duracion_estimada(g) > max_s:
        e.append(f"duración estimada {duracion_estimada(g):.0f} s > {max_s} s: recorta frases")
    return e


def _episodio_dosis(g: dict) -> int:
    m = re.search(r"Dosis (?:de Shock )?#(\d+)", g.get("titulo", ""))   # 7-dic: el guionista escribió «Dosis de Shock #2»
    return int(m.group(1)) if m else 0


def _frase_larga(f: dict, fotos: set | None = None) -> dict:
    x = {"t": f["t"]}
    if f.get("img"):
        x["img"] = f["img"]
    else:
        x["vid"] = f["vid"]
    for k in ("kw", "rotulo"):
        if f.get(k):
            x[k] = f[k]
    if f.get("vid") and f.get("sonido_real"):
        x["sonido"] = float(f["sonido_real"])
        if f.get("respiro"):
            x["respiro"] = float(f["respiro"])   # la voz calla y se oye el sonido real del clip
    if _sfx(f):
        x["sfx"] = _sfx(f)
    marcas = []
    if f.get("partida"):   # 10-dic-2026 (dueño, prueba 5): comparación en pantalla partida, como XpressTV
        x["partida"] = {"img": f["partida"]} if f["partida"] in (fotos or set()) else {"vid": f["partida"]}
    if f.get("emoji"):
        marcas.append({"tipo": "emoji", "emoji": f["emoji"], "tam": 200, "en": float(f.get("emoji_en", 0.4)),
                       "pos": [0.75, 0.24] if f.get("partida") else [0.76, f.get("emoji_y", 0.5)]})   # x 0.86 caía bajo los botones de TikTok/YouTube
    if f.get("cifra"):     # etiqueta roja grande con la cifra del dato («+380 KM/H»)
        marcas.append({"tipo": "texto", "texto": f["cifra"].upper(), "tam": 90, "en": float(f.get("cifra_en", 1.0)),
                       "fondo": "#E62117", "pos": [0.25, 0.2] if f.get("partida") else [0.5, 0.22]})
    if marcas:
        x["marcas"] = marcas
    return x


def _videos_commons(d: dict, cvid: dict | None):
    """Clips reales de Commons ya recortados: su id en produccion/clips, su crédito y empiezan en el momento elegido."""
    for n, (cid, c) in (cvid or {}).items():
        d["videos"][n] = cid
        d.setdefault("credito_videos", {})[n] = medios.credito_video(c)
        d.setdefault("videos_inicio", {})[n] = 0


def a_escenas_largo(g: dict, cred: dict, cvid: dict | None = None) -> dict:
    """Vídeo largo horizontal con el estilo de las Dosis: gancho, intro, bloques numerados y cierre."""
    d = copy.deepcopy(BASE_LARGO)
    if (g.get("musica") or {}).get("archivo"):
        d["musica"] = {k: g["musica"][k] for k in ("archivo", "volumen", "credito")}
    d["titulo"] = g["titulo"]
    d["videos"] = dict(g.get("clips", {}))
    _videos_commons(d, cvid)
    d["fotos"] = {n: 0 for n in g.get("fotos", {})}
    d["credito_fotos"] = {n: medios.credito_texto(cred[n]) for n in g.get("fotos", {})}
    bloques = []
    for i, b in enumerate(g["bloques"]):
        frases = [_frase_larga(f, set(g.get("fotos", {}))) for f in b["frases"]]
        if b.get("numero") and g.get("tipo") == "dosis" and frases:
            # Formato XpressTV (4-dic-2026, dueño): sin tarjeta ni «Número X» hablado; el número va en un rótulo y el ritmo no para
            frases[0]["rotulo"] = {"texto": f"#{b['numero']}", **({"arriba": b["etiqueta"]} if b.get("etiqueta") else {})}
        elif b.get("numero"):
            n = b["numero"]
            frases.insert(0, {"t": f"Número {NUMEROS[n] if n < len(NUMEROS) else n}.",
                              "card": {"tipo": "numero", "n": n, "tema": b.get("etiqueta", "")}})
        bloques.append({"nombre": b["nombre"], "frases": frases})
        if i == 0:
            bloques.append({"nombre": "Intro", "intro": True})   # la intro va justo después del gancho
            if g.get("tipo") == "dosis":   # 3-dic-2026 (dueño): intro propia de la serie tras el logo del canal
                ep = re.search(r"Dosis (?:de Shock )?#(\d+)", g.get("titulo", ""))
                datos = sum(1 for x in g["bloques"] if x.get("numero")) or 25
                if ep:
                    bloques.append({"nombre": "Serie", "frases": [{
                        "t": f"{datos} cosas que no sabías hace 5 minutos. Esto es… la Dosis de Shock número {ep.group(1)}.",
                        "card": {"tipo": "serie", "n": int(ep.group(1)), "datos": datos}}]})
    bloques.append({"nombre": "Cierre", "final": 1.0, "frases": [
        {"t": g.get("cierre_pregunta", "¿Qué te ha sorprendido más? Te leo en los comentarios."), "card": {"tipo": "final"}},
        {"t": g.get("cierre_suscribete", "Y si quieres tu próxima dosis de asombro, suscríbete a Shock Mental."), "card": {"tipo": "final"}}]})
    d["bloques"] = bloques
    return d


def _voz_oficial(g: dict | None = None) -> dict:
    """Perfil oficial, o el elegido para este vídeo desde Telegram (🎙️ VOZ). «Regenerar» varía la velocidad un 1 %."""
    from .voz import PERFILES, perfil_actual, BASE as BASE_VOZ
    p = dict(perfil_actual())
    if p.get("api") == "gemini" and not (g and g.get("perfil_voz") in PERFILES):
        # Gemini: «regenerar» pide otra interpretación (cambia la clave de caché con un número de toma)
        return {k: p[k] for k in ("api", "nombre", "modelo_api", "instruccion", "palabras_seg", "aire") if k in p} | \
               {"toma": (g or {}).get("regenerar_voz", 0)}
    if g and g.get("perfil_voz") in PERFILES:
        p = {**p, **BASE_VOZ, "velocidad": PERFILES[g["perfil_voz"]]["velocidad"]}
    if g and g.get("regenerar_voz"):
        p["velocidad"] = round(p["velocidad"] + (0.01 if g["regenerar_voz"] % 2 else -0.01), 2)
    return {"idioma": p["idioma"], "nombre": p["nombre"], "velocidad": p["velocidad"],
            **({"modelo": p["modelo"], "instruccion": p.get("instruccion", "")} if p.get("modelo") else {})}


def _texto_voz(frases_src: list[dict], frases_out: list[dict]):
    """El guionista puede escribir en «voz» la versión hablada (con pausas y dirección); los subtítulos usan «t»."""
    from .voz import perfil_actual
    if perfil_actual().get("estilo") == "actual":   # el gerente eligió la interpretación de siempre (A): sin dirección extra
        return
    for s, o in zip(frases_src, frases_out):   # misma cantidad y orden (las tarjetas de número se excluyen antes)
        if s.get("voz"):
            o["voz"] = s["voz"]


def a_escenas(g: dict, cred: dict, cvid: dict | None = None) -> dict:
    """Convierte un guion validado en escenas.json para montar.py."""
    if g["formato"] == "largo":
        d = a_escenas_largo(g, cred, cvid)
        d["voz"] = _voz_oficial(g)
        for b_src in g["bloques"]:
            for b in d["bloques"]:
                if b.get("nombre") == b_src["nombre"]:
                    _texto_voz(b_src["frases"], [f for f in b["frases"] if "card" not in f])
        return d
    d = copy.deepcopy(BASE_ESTILO)
    if (g.get("musica") or {}).get("archivo"):
        d["musica"] = {k: g["musica"][k] for k in ("archivo", "volumen", "credito")}
    d["voz"] = _voz_oficial(g)
    d["titulo"] = g["titulo"]
    if g["tipo"] in LISTA:
        d["ranking"] = {"titulo": g["titulo_ranking"].upper(), "puestos": [5, 4, 3, 2, 1], "desde_frase": 1}
    d["videos"] = dict(g.get("clips", {}))
    _videos_commons(d, cvid)
    d["fotos"] = {n: 0 for n in g.get("fotos", {})}
    d["credito_fotos"] = {n: medios.credito_texto(cred[n]) for n in g.get("fotos", {})}
    frases = []
    for f in g["frases"]:
        x = {"t": f["t"]}
        if f.get("img"):
            x["img"] = f["img"]
        else:
            x["vid"] = f["vid"]
            if f.get("sonido_real"):
                x["sonido"] = float(f["sonido_real"])   # sonido original del clip, bajo la voz y más alto en las pausas
                if f.get("respiro"):
                    x["respiro"] = float(f["respiro"])   # la voz calla y se oye el sonido real del clip
        marcas = []
        if f.get("rank"):
            x["rank"] = f["rank"]
            x["sfx"] = {"nombre": "ding", "vol": 0.4 if f["rank"]["n"] == 1 else 0.25, "en": 0.1}
        elif _sfx(f):
            x["sfx"] = _sfx(f)
        if f.get("cifra"):
            marcas.append({"tipo": "texto", "texto": f["cifra"], "pos": [0.5, 0.68], "tam": 60,   # 0.78 lo tapaba el título de YouTube / texto de TikTok
                           "en": f.get("cifra_en", 2.0), "fondo": f.get("cifra_color", "#E53935")})
        if f.get("emoji"):
            marcas.append({"tipo": "emoji", "emoji": f["emoji"], "pos": [0.76, 0.37], "tam": 170, "en": f.get("emoji_en", 1.0)})
        if marcas:
            x["marcas"] = marcas
        if f.get("kw") and g["tipo"] not in LISTA:
            x["kw"] = f["kw"]
        frases.append(x)
    _texto_voz(g["frases"], frases)
    if g.get("portada_texto"):   # titular grande sobre la imagen del gancho: sirve de portada del Short
        frases[0].setdefault("marcas", []).insert(0, {"tipo": "texto", "texto": g["portada_texto"], "pos": [0.5, 0.30],
                                                      "tam": 96, "en": 0.0, "fondo": "#FFD21F", "tinta": "#0B0B10"})
    if g.get("formula") == "familia":
        # 16-dic-2026 (dueño: «sí»): PRUEBA en 4 rankings (una sola familia de animales): pantalla completa y solo el puesto
        # actual en la lista. Los demás Shorts no cambian. «encuadre»: {foto o clip: x 0-1 | [[segundo, x], …]}
        d["estilo"]["lleno"] = True
        d["encuadre"] = g.get("encuadre") or {}
        d["ranking"]["modo"] = "actual"
    bloque = {"nombre": "Ranking" if g["tipo"] in LISTA else g["tema"], "frases": frases}
    if g["tipo"] not in LISTA:
        bloque["final"] = 0.4
    d["bloques"] = [bloque]
    return d


def preparar(g: dict, video_id: str) -> Path:
    """Descarga fotos y clips, y escribe produccion/auto/<id>/escenas.json. Devuelve la carpeta."""
    carpeta = PROD / "auto" / video_id
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "guion.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    cred = medios.bajar_commons(carpeta, g.get("fotos", {})) if g.get("fotos") else {}
    ok = medios.bajar_pexels(list(g.get("clips", {}).values()))
    faltan = [n for n, i in g.get("clips", {}).items() if not ok.get(i)]
    if faltan:
        raise ValueError(f"clips de Pexels no disponibles: {faltan} (elige otros ids)")
    cvid = {n: (medios.bajar_pixabay_video(int(c["pixabay"]), float(c.get("desde", 0)), float(c.get("segundos", 12)))
                if c.get("pixabay") else
                medios.bajar_commons_video(c["archivo"], float(c.get("desde", 0)), float(c.get("segundos", 12))))
            for n, c in (g.get("clips_commons") or {}).items()}
    (carpeta / "escenas.json").write_text(json.dumps(a_escenas(g, cred, cvid), ensure_ascii=False, indent=1), encoding="utf-8")
    return carpeta


def version_tiktok(g: dict) -> dict | None:
    """Short alargado para TikTok (su programa de pago pide más de 1 minuto): las frases de `extra_tiktok`
    se insertan justo antes del cierre (las 2 últimas frases: pregunta + suscripción)."""
    extra = g.get("extra_tiktok") or []
    if g.get("formato") != "short" or not extra:
        return None
    g2 = json.loads(json.dumps(g))
    fr = g2["frases"]
    corte = max(1, len(fr) - 2)
    g2["frases"] = fr[:corte] + extra + fr[corte:]
    return g2


def preparar_tiktok(g: dict, video_id: str, carpeta_base: Path) -> Path | None:
    """Carpeta produccion/auto/<id>-tiktok con las mismas fotos (sin volver a descargarlas) y su escenas.json."""
    import shutil
    g2 = version_tiktok(g)
    if not g2:
        return None
    carpeta = PROD / "auto" / f"{video_id}-tiktok"
    carpeta.mkdir(parents=True, exist_ok=True)
    if (carpeta_base / "fotos").exists():
        shutil.copytree(carpeta_base / "fotos", carpeta / "fotos", dirs_exist_ok=True)
    if (carpeta_base / "creditos_commons.json").exists():
        shutil.copy2(carpeta_base / "creditos_commons.json", carpeta / "creditos_commons.json")
    return preparar(g2, f"{video_id}-tiktok")


def slug(texto: str) -> str:
    t = re.sub(r"[^a-z0-9]+", "-", texto.lower().translate(str.maketrans("áéíóúñü", "aeiounu"))).strip("-")
    return t[:40]
