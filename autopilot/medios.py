"""Medios con licencia: fotos de Wikimedia Commons (con autor y licencia) y clips de Pexels (catálogo sin conexión).

Commons limita las peticiones (error 429): se hacen pausas y reintentos. User-Agent genérico, sin datos personales.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .nucleo import DATOS, PROD

UA = {"User-Agent": "CuriosidadesBot/1.0 (generic research script; python-urllib)"}
LICENCIAS_OK = ("CC0", "Public domain", "PD", "CC BY", "CC BY-SA", "FAL", "No restrictions")
CATALOGO = DATOS / "pexels.parquet"


def _get(url: str, intentos: int = 5) -> bytes:
    for k in range(intentos):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception as e:  # 429 u otros: espera creciente
            if k == intentos - 1:
                raise
            time.sleep(10 * (k + 1))
    raise RuntimeError("inalcanzable")


def buscar_commons(consulta: str, n: int = 7) -> list[dict]:
    """Busca fotos en Commons. Devuelve título, tamaño y licencia."""
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{consulta} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo", "iiprop": "size|extmetadata",
        "iiextmetadatafilter": "LicenseShortName"})
    d = json.loads(_get(u))
    time.sleep(5)
    pages = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = p["imageinfo"][0]
        out.append({"titulo": p["title"][5:], "ancho": ii["width"], "alto": ii["height"],
                    "licencia": ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")})
    return out


def licencia_valida(lic: str) -> bool:
    return any(lic.startswith(x) or x in lic for x in LICENCIAS_OK) and "NC" not in lic and "ND" not in lic


def bajar_commons(carpeta: Path, fotos: dict[str, str]) -> dict:
    """fotos = {nombre: "Titulo del archivo.jpg"}. Guarda en carpeta/fotos y anota créditos. Rechaza licencias no libres."""
    (carpeta / "fotos").mkdir(parents=True, exist_ok=True)
    cred_f = carpeta / "creditos_commons.json"
    cred = json.loads(cred_f.read_text(encoding="utf-8")) if cred_f.exists() else {}
    for nombre, titulo in fotos.items():
        if (carpeta / "fotos" / f"{nombre}.jpg").exists() and nombre in cred:
            continue
        u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "titles": "File:" + titulo,
            "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1600})
        p = next(iter(json.loads(_get(u))["query"]["pages"].values()))
        if "imageinfo" not in p:
            raise ValueError(f"no existe en Commons: {titulo}")
        ii = p["imageinfo"][0]
        m = ii["extmetadata"]
        lic = m.get("LicenseShortName", {}).get("value", "")
        if not licencia_valida(lic):
            raise ValueError(f"licencia no válida para {titulo}: {lic}")
        img = _get(ii.get("thumburl") or ii["url"])
        (carpeta / "fotos" / f"{nombre}.jpg").write_bytes(img)
        autor = re.sub(r"<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()
        autor = re.split(r"\(talk\)|\n| from |Wikimedia Commons|\.\(", autor)[0].strip(" ,.-") or "Wikimedia Commons"
        cred[nombre] = {"titulo": titulo, "autor": autor[:60], "licencia": lic, "url": ii["descriptionurl"]}
        time.sleep(5)
    cred_f.write_text(json.dumps(cred, ensure_ascii=False, indent=1), encoding="utf-8")
    return cred


def credito_texto(c: dict) -> str:
    lic = c["licencia"]
    return f"Foto: {c['autor']} / {'dominio público' if 'Public domain' in lic or lic == 'PD' else lic}"


def buscar_pexels(patron: str, n: int = 8, min_s: int = 5, max_s: int = 40) -> list[dict]:
    """Busca clips en el catálogo sin conexión (regex sobre el título), ordenados por popularidad."""
    import pandas as pd
    d = pd.read_parquet(CATALOGO)
    d["id"] = d["loc"].str.extract(r"-(\d+)/?$", expand=False)
    d["t"] = d.title.str.split(" · ").str[0]
    d["duration"] = pd.to_numeric(d.duration, errors="coerce")
    d["view_count"] = pd.to_numeric(d.view_count, errors="coerce")
    d = d[(d.duration >= min_s) & (d.duration <= max_s)]
    m = d[d.t.str.contains(patron, case=False, regex=True)].sort_values("view_count", ascending=False).head(n)
    return [{"id": int(r.id), "segundos": int(r.duration), "titulo": r.t[:90]} for r in m.itertuples()]


def _bash() -> str:
    for c in (shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe",
              str(Path.home() / r"AppData\Local\Programs\Git\bin\bash.exe")):
        if c and Path(c).exists():
            return c
    raise RuntimeError("no encuentro Git Bash")


def bajar_pexels(ids: list[int]) -> dict[int, bool]:
    """Descarga clips a produccion/clips con el script existente. Devuelve {id: ok}."""
    clips = PROD / "clips"
    faltan = [i for i in ids if not (clips / f"{i}.mp4").exists()]
    if faltan:
        subprocess.run([_bash(), "descargar.sh", *map(str, faltan)], cwd=clips, capture_output=True, text=True, timeout=900)
    return {i: (clips / f"{i}.mp4").exists() for i in ids}


# ── Vídeos reales de Commons (3-dic-2026): el clip exacto de lo que se nombra, con su sonido original si lo tiene ──
def buscar_commons_video(consulta: str, n: int = 7) -> list[dict]:
    """Busca vídeos en Commons (licencias libres). Devuelve título, segundos, tamaño, licencia y si tiene sonido."""
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{consulta} filetype:video",
        "gsrnamespace": 6, "gsrlimit": n, "prop": "videoinfo", "viprop": "size|extmetadata|metadata",
        "viextmetadatafilter": "LicenseShortName"})
    d = json.loads(_get(u))
    time.sleep(5)
    out = []
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        vi = (p.get("videoinfo") or [{}])[0]
        lic = vi.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
        out.append({"titulo": p["title"][5:], "segundos": round(float(vi.get("duration") or 0), 1),
                    "ancho": vi.get("width"), "alto": vi.get("height"), "licencia": lic, "libre": licencia_valida(lic),
                    "sonido": any(m.get("name") == "audio" for m in vi.get("metadata") or [])})
    return out


def id_clip_commons(titulo: str, desde: float, segundos: float) -> str:
    import hashlib
    return "cv_" + hashlib.md5(f"{titulo}|{desde}|{segundos}".encode()).hexdigest()[:10]


def bajar_commons_video(titulo: str, desde: float = 0, segundos: float = 12) -> tuple[str, dict]:
    """Recorta [desde, desde+segundos] del vídeo de Commons a produccion/clips/<id>.mp4 (con su audio, si tiene).
    Devuelve (id, crédito). Rechaza licencias no libres (NC/ND o sin licencia)."""
    clips = PROD / "clips"
    cid = id_clip_commons(titulo, desde, segundos)
    destino = clips / f"{cid}.mp4"
    meta_f = clips / f"{cid}.json"
    if destino.exists() and meta_f.exists():
        return cid, json.loads(meta_f.read_text(encoding="utf-8"))
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": "File:" + titulo,
        "prop": "videoinfo", "viprop": "url|extmetadata|derivatives|metadata"})
    p = next(iter(json.loads(_get(u))["query"]["pages"].values()))
    if "videoinfo" not in p:
        raise ValueError(f"no existe en Commons: {titulo}")
    vi = p["videoinfo"][0]
    m = vi["extmetadata"]
    lic = m.get("LicenseShortName", {}).get("value", "")
    if not licencia_valida(lic):
        raise ValueError(f"licencia no válida para {titulo}: {lic}")
    # La versión más ligera que siga viéndose bien (720p o 1080p); si no hay, el original
    ders = {re.search(r"\.(\d+)p\.", x["src"]).group(1): x["src"] for x in vi.get("derivatives", [])
            if re.search(r"\.(\d+)p\.vp9\.webm$", x["src"])}
    src = next((ders[k] for k in ("720", "1080", "480") if k in ders), vi["url"])
    tmp = clips / f"{cid}.descarga"
    tmp.write_bytes(_get(src))
    try:
        # 9-dic-2026: se mira el archivo descargado (los .ogv no traen «audio» en los metadatos de Commons y perdían el sonido)
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
                             "-of", "csv=p=0", str(tmp)], capture_output=True, text=True, timeout=120)
        sonido = "audio" in pr.stdout or any(x.get("name") == "audio" for x in vi.get("metadata") or [])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{desde:.2f}", "-i", str(tmp), "-t", f"{segundos:.2f}",
                        "-vf", "scale=-2:'min(1080,ih)'", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                        *(["-c:a", "aac", "-b:a", "160k", "-ar", "48000"] if sonido else ["-an"]),
                        "-movflags", "+faststart", str(destino)], check=True, timeout=600)
    finally:
        tmp.unlink(missing_ok=True)
    autor = re.sub(r"<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()
    autor = re.split(r"\(talk\)|\n| from |Wikimedia Commons|\.\(", autor)[0].strip(" ,.-") or "Wikimedia Commons"
    cred = {"titulo": titulo, "autor": autor[:60], "licencia": lic, "url": vi["descriptionurl"], "sonido": sonido}
    meta_f.write_text(json.dumps(cred, ensure_ascii=False, indent=1), encoding="utf-8")
    time.sleep(5)
    return cid, cred


def credito_video(c: dict) -> str:
    lic = c["licencia"]
    if lic == "Pixabay":
        return f"Vídeo: {c['autor']} / Pixabay"
    return f"Vídeo: {c['autor']} / {'dominio público' if 'Public domain' in lic or lic == 'PD' else lic}"


# ── Búsqueda mundial de clips libres (10-dic-2026, dueño: «busca a nivel mundial que habrá cosas») ──
# Commons ya guarda copias revisadas de grandes archivos libres: NASA (~98.000 vídeos), NOAA (~12.800), DVIDS (~7.400,
# ejército de EE. UU., dominio público), Parques Nacionales y Fish & Wildlife, y ~31.000 vídeos de YouTube con licencia
# CC BY cuya licencia revisó a mano un voluntario de Commons («license review»). Buscar en cada colección saca clips
# que la búsqueda general no muestra entre los primeros.
COLECCIONES_COMMONS = {"general": "", "NASA": "NASA", "NOAA": "NOAA", "DVIDS": "DVIDS",
                       "parques": '"National Park Service"', "fauna": '"Fish and Wildlife Service"',
                       "youtube_cc": '"license review"'}


def buscar_videos_libres(consulta: str, n: int = 5, colecciones: list[str] | None = None) -> list[dict]:
    """Busca `consulta` (en inglés) en Commons por colecciones y, si hay clave, en Pixabay. Solo clips libres,
    sin repetidos; los que tienen sonido primero. Cada resultado lleva «fuente» y cómo declararlo en el guion."""
    vistos, out = set(), []
    for col in colecciones or list(COLECCIONES_COMMONS):
        extra = COLECCIONES_COMMONS.get(col, "")
        try:
            res = buscar_commons_video(f"{consulta} {extra}".strip(), n)
        except Exception as e:   # una colección caída no para las demás
            print(f"AVISO: búsqueda en Commons ({col}) falló: {type(e).__name__}")
            continue
        for r in res:
            if r["libre"] and r["titulo"] not in vistos and r["segundos"] >= 2:
                vistos.add(r["titulo"])
                out.append({**r, "fuente": f"commons/{col}", "declarar": {"archivo": r["titulo"]}})
    if clave_pixabay():
        for r in buscar_pixabay(consulta, n):
            out.append({**r, "declarar": {"pixabay": r["id"]}})
    return sorted(out, key=lambda r: not r.get("sonido"))


def clave_pixabay() -> str:
    """Clave gratuita de la API de Pixabay: variable PIXABAY_API_KEY o el archivo ~/.canales-youtube/pixabay.key.
    Nunca en el código ni en el repositorio."""
    import os
    k = os.environ.get("PIXABAY_API_KEY", "").strip()
    f = Path.home() / ".canales-youtube" / "pixabay.key"
    return k or (f.read_text(encoding="utf-8").strip() if f.exists() else "")


def buscar_pixabay(consulta: str, n: int = 6) -> list[dict]:
    """Vídeos de Pixabay (licencia de Pixabay: uso comercial libre, también en YouTube). Requiere clave_pixabay()."""
    k = clave_pixabay()
    if not k:
        return []
    u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": k, "q": consulta[:100], "per_page": max(10, 3 * n),
                                                                       "safesearch": "true", "order": "popular"})
    try:
        d = json.loads(_get(u, intentos=2))
    except Exception as e:
        print(f"AVISO: búsqueda en Pixabay falló: {type(e).__name__}")   # sin la URL: lleva la clave
        return []
    # Solo grabaciones reales: fuera lo generado con IA, animaciones y 3D (lo que se nombra se ve, de verdad)
    falso = re.compile(r"\b(ai|ai generated|artificial intelligence|generated|cartoon|animation|animated|3d|render|cgi|illustration)\b", re.I)
    reales = [h for h in d.get("hits", []) if not falso.search(h.get("tags", ""))]
    return [{"titulo": h.get("tags", "")[:90], "id": h["id"], "segundos": h.get("duration", 0), "autor": h.get("user", ""),
             "licencia": "Pixabay", "libre": True, "sonido": None, "fuente": "pixabay"} for h in reales[:n]]


def bajar_pixabay_video(vid: int, desde: float = 0, segundos: float = 12) -> tuple[str, dict]:
    """Recorta el vídeo de Pixabay a produccion/clips/<id>.mp4, igual que bajar_commons_video. Devuelve (id, crédito)."""
    clips = PROD / "clips"
    cid = id_clip_commons(f"pixabay:{vid}", desde, segundos)
    destino, meta_f = clips / f"{cid}.mp4", clips / f"{cid}.json"
    if destino.exists() and meta_f.exists():
        return cid, json.loads(meta_f.read_text(encoding="utf-8"))
    k = clave_pixabay()
    if not k:
        raise ValueError("Pixabay no está conectado (falta la clave): usa un clip de Commons o Pexels")
    d = json.loads(_get("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": k, "id": int(vid)}), intentos=2))
    if not d.get("hits"):
        raise ValueError(f"no existe en Pixabay: {vid}")
    h = d["hits"][0]
    v = h["videos"]
    src = next((v[q]["url"] for q in ("large", "medium", "small") if v.get(q, {}).get("url")), None)
    if not src:
        raise ValueError(f"Pixabay {vid} sin archivo descargable")
    tmp = clips / f"{cid}.descarga"
    tmp.write_bytes(_get(src))
    try:
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
                             "-of", "csv=p=0", str(tmp)], capture_output=True, text=True, timeout=120)
        sonido = "audio" in pr.stdout
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{desde:.2f}", "-i", str(tmp), "-t", f"{segundos:.2f}",
                        "-vf", "scale=-2:'min(1080,ih)'", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                        *(["-c:a", "aac", "-b:a", "160k", "-ar", "48000"] if sonido else ["-an"]),
                        "-movflags", "+faststart", str(destino)], check=True, timeout=600)
    finally:
        tmp.unlink(missing_ok=True)
    cred = {"titulo": f"Pixabay {vid}", "autor": (h.get("user") or "Pixabay")[:60], "licencia": "Pixabay",
            "url": h.get("pageURL", ""), "sonido": sonido}
    meta_f.write_text(json.dumps(cred, ensure_ascii=False, indent=1), encoding="utf-8")
    return cid, cred
