"""Preparación para TikTok: comprueba la versión de TikTok de cada Short y la registra (sin tocar el original).

El vídeo lo monta el Productor (montar.py) y la versión larga para TikTok la hace `director.version_tiktok`. Aquí solo se
COMPRUEBA, con ffprobe (FFmpeg, gratuito), lo que TikTok exige o recomienda, y se guarda en `tiktok_contenidos`:
- vertical 9:16 y al menos 720 px de ancho (lo nuestro: 1080×1920);
- vídeo H.264 y audio AAC en MP4 (los que acepta la Content Posting API);
- duración entre 3 s y el máximo de la cuenta (por defecto 10 min);
- peso: hasta 64 MB va en un trozo; más, en varios (tiktok.publicar lo hace solo);
- sin marca de agua: el archivo sale de nuestro montaje (produccion/auto/…), nunca de una descarga de TikTok/YouTube;
- huella SHA-256: si el mismo archivo ya se preparó para otro vídeo, se avisa (no se envía dos veces).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from .nucleo import PROD, REPO, ahora, fila

TABLA = """
CREATE TABLE IF NOT EXISTS tiktok_contenidos (   -- una fila por Short: lo que irá a TikTok y en qué estado está
  video_id TEXT PRIMARY KEY, version INTEGER, archivo_original TEXT, archivo_tiktok TEXT, sha256 TEXT,
  comprobaciones TEXT, apto INTEGER, texto TEXT, hashtags TEXT, gancho TEXT, texto_origen TEXT,
  detectado TEXT, actualizado TEXT
);
"""
MAX_DUR = 600
MIN_ANCHO = 720


def tabla(con):
    con.executescript(TABLA)


def _sha256(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def medir(archivo: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,avg_frame_rate:format=duration,size,format_name",
                        "-of", "json", str(archivo)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f"ffprobe no puede leer {archivo.name}: {r.stderr[-200:]}")
    d = json.loads(r.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    return {"ancho": v.get("width"), "alto": v.get("height"), "video": v.get("codec_name"), "audio": a.get("codec_name"),
            "fps": round(float(num) / float(den or 1), 2) if float(den or 1) else 0,
            "duracion": round(float(d.get("format", {}).get("duration") or 0), 1),
            "mb": round(int(d.get("format", {}).get("size") or 0) / 1024 / 1024, 1),
            "contenedor": d.get("format", {}).get("format_name", "")}


def comprobar(archivo: Path, max_dur: int | None = None) -> dict:
    """{'medidas', 'checks': {nombre: (ok, texto)}, 'apto', 'resumen'}. «apto» = se puede enviar a TikTok."""
    m = medir(archivo)
    max_dur = max_dur or MAX_DUR
    propio = str(archivo.resolve()).startswith(str(PROD.resolve()))
    vertical = bool(m["ancho"] and m["alto"] and abs(m["ancho"] / m["alto"] - 9 / 16) < 0.02)
    checks = {
        "formato": (vertical and (m["ancho"] or 0) >= MIN_ANCHO, f"{m['ancho']}×{m['alto']}" + ("" if vertical else " (no es 9:16)")),
        "codecs": (m["video"] == "h264" and m["audio"] == "aac" and "mp4" in m["contenedor"], f"{m['video']}/{m['audio']}"),
        "duracion": (3 <= m["duracion"] <= max_dur, f"{m['duracion']:.0f} s" + (f" (máx. {max_dur} s)" if m["duracion"] > max_dur else "")),
        "peso": (m["mb"] <= 4000, f"{m['mb']} MB" + (" (se sube en trozos)" if m["mb"] > 64 else "")),
        "sin_marca_de_agua": (propio, "montaje propio" if propio else "archivo de fuera del montaje: revisar"),
        "fps": (0 < m["fps"] <= 60, f"{m['fps']} fps"),
    }
    apto = all(ok for ok, _ in checks.values())
    resumen = ("✅ " if apto else "⚠️ ") + " · ".join(t if ok else f"❌ {t}" for ok, t in checks.values())
    return {"medidas": m, "checks": {k: {"ok": ok, "texto": t} for k, (ok, t) in checks.items()}, "apto": apto, "resumen": resumen}


def preparar(con, v: dict, max_dur: int | None = None) -> dict | None:
    """Registra/actualiza la versión de TikTok de un Short ya montado. Devuelve la fila o None si no aplica."""
    if v["formato"] != "short" or not v.get("carpeta"):
        return None
    tabla(con)
    salida = REPO / v["carpeta"] / "salida"
    original = salida / "video.mp4"
    if not original.exists():
        return None
    larga = salida / "video_tiktok.mp4"
    archivo = larga if larga.exists() else original
    previo = fila(con.execute("SELECT * FROM tiktok_contenidos WHERE video_id=?", (v["id"],)).fetchone())
    sha = _sha256(archivo)
    if previo and previo["sha256"] == sha and previo["version"] == v["version"]:
        return previo   # ya comprobado: no se repite
    c = comprobar(archivo, max_dur)
    otro = con.execute("SELECT video_id FROM tiktok_contenidos WHERE sha256=? AND video_id<>?", (sha, v["id"])).fetchone()
    if otro:
        c["checks"]["no_duplicado"] = {"ok": False, "texto": f"es el mismo archivo que {otro[0]}"}
        c["apto"] = False
        c["resumen"] += f" · ❌ duplicado de {otro[0]}"
    con.execute("INSERT INTO tiktok_contenidos (video_id, version, archivo_original, archivo_tiktok, sha256, comprobaciones, apto, "
                "detectado, actualizado) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(video_id) DO UPDATE SET version=excluded.version, "
                "archivo_original=excluded.archivo_original, archivo_tiktok=excluded.archivo_tiktok, sha256=excluded.sha256, "
                "comprobaciones=excluded.comprobaciones, apto=excluded.apto, actualizado=excluded.actualizado",
                (v["id"], v["version"], str(original.relative_to(REPO)), str(archivo.relative_to(REPO)), sha,
                 json.dumps(c, ensure_ascii=False), int(c["apto"]), ahora(), ahora()))
    return fila(con.execute("SELECT * FROM tiktok_contenidos WHERE video_id=?", (v["id"],)).fetchone())


def texto(con, v: dict) -> str:
    """El texto que se publica en TikTok: el del TikTok Growth Director si ya lo escribió; si no, el automático."""
    from .distribucion import titulo_tiktok
    tabla(con)
    r = con.execute("SELECT texto, hashtags FROM tiktok_contenidos WHERE video_id=?", (v["id"],)).fetchone()
    if r and r[0]:
        tags = json.loads(r[1] or "[]")
        return (r[0].strip() + " " + " ".join("#" + t.lstrip("#") for t in tags)).strip()
    return titulo_tiktok(v["guion"])


def resumen_ficha(con, v: dict) -> dict:
    """Lo que la ficha de Telegram enseña de TikTok: comprobaciones, archivo y texto previsto."""
    tabla(con)
    r = fila(con.execute("SELECT * FROM tiktok_contenidos WHERE video_id=?", (v["id"],)).fetchone())
    if not r:
        return {}
    c = json.loads(r["comprobaciones"] or "{}")
    return {"tiktok_comprobaciones": c.get("resumen"), "tiktok_apto": bool(r["apto"]),
            "tiktok_archivo": Path(r["archivo_tiktok"]).name, "tiktok_titulo": texto(con, v),
            "tiktok_texto_de": "TikTok Growth Director" if r["texto"] else "automático (el Director aún no lo ha revisado)"}
