"""SHOCK MENTAL THUMBNAIL DIRECTOR · conceptos, render (plantilla v2), prueba en tamaño móvil y elección.

Cada vídeo largo trae en su guion «miniaturas»: 3 conceptos DISTINTOS (no variaciones de color):
  {"id": "A", "idea": "...", "emocion": "misterio", "curiosidad": "¿qué hay dentro?", "layout": "heroe|centro|numero|comparacion|misterio",
   "categoria": "ranking|ciencia|historia|misterio|tecnologia|datos", "fondo": "nombre_foto" | "gemini",
   "fondo2": "...", "texto": "¿ESTÁ|*AQUÍ*?", "chip": "...", "pos": "70% 40%", "zoom": 1.1, "numero": "#1",
   "prompt_gemini": "... (si el fondo ideal es una ilustración)"}
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from .nucleo import REPO

MOVIL = (246, 138)   # tamaño aproximado de una miniatura en la página de inicio del móvil


def _render(concepto: dict, fondo: Path, fondo2: Path | None, destino: Path, sin_texto=False) -> dict:
    q = {k: v for k, v in concepto.items() if k not in ("idea", "emocion", "curiosidad", "prompt_gemini", "id")}
    q["fondo"] = str(fondo)
    if fondo2:
        q["fondo2"] = str(fondo2)
    for k in ("fondo3", "fondo4"):   # layout «collage» (serie Dosis de Shock): 4 fotos
        if concepto.get(k):
            q[k] = str(fondo.parent / f"{concepto[k]}.jpg")
    if sin_texto:
        q["sin_texto"] = True
    r = subprocess.run(["node", "generar-v2.js", str(destino), json.dumps(q, ensure_ascii=False)], cwd=REPO / "miniaturas",
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def _lum(rgb: np.ndarray) -> float:
    c = rgb / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float((0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]).mean())


def evaluar(concepto: dict, png: Path, fondo_png: Path, caja: dict) -> dict:
    """Pruebas medibles: legible en móvil, contraste del texto, brevedad, fondo con detalle (no plano)."""
    palabras = len(concepto.get("texto", "").replace("|", " ").replace("*", "").split())
    px_movil = caja["fuente_px"] * MOVIL[0] / 1280
    fondo = np.asarray(Image.open(fondo_png).convert("RGB"), dtype=np.float32)
    x0, y0 = max(0, int(caja["x"])), max(0, int(caja["y"]))
    x1, y1 = min(1280, int(caja["x"] + caja["w"])), min(720, int(caja["y"] + caja["h"]))
    L = _lum(fondo[y0:y1, x0:x1]) if x1 > x0 and y1 > y0 else 0.0
    contraste = 1.05 / (L + 0.05)
    detalle = float(np.asarray(Image.open(fondo_png).convert("L").resize((160, 90)), dtype=np.float32).std())
    checks = {
        "legible_movil": px_movil >= 13,          # texto de al menos 13 px en una miniatura de 246 px
        "contraste": contraste >= 3.0,            # texto blanco con sombra sobre el fondo real
        "texto_corto": palabras <= 4,
        "fondo_con_fuerza": detalle >= 35,        # una imagen plana o gris no destaca
        "honesta": bool(concepto.get("curiosidad")),   # el guionista explica qué promesa hace (se revisa en Telegram)
    }
    nota = 100 * sum(checks.values()) / len(checks)
    nota = round(min(100, nota * (0.85 + 0.15 * min(1.0, contraste / 7))), 1)
    movil = png.with_name(png.stem + "_movil.png")
    Image.open(png).resize(MOVIL, Image.LANCZOS).save(movil)
    return {"nota": nota, "checks": checks, "px_movil": round(px_movil, 1), "contraste": round(contraste, 1),
            "palabras": palabras, "detalle": round(detalle, 1), "movil": str(movil)}


COLLAGE = ("fondo", "fondo2", "fondo3", "fondo4")   # arriba-izq, arriba-dcha, abajo-izq, abajo-dcha
VECINOS = ((0, 1), (0, 2), (1, 3), (2, 3))


def _color(foto: Path) -> dict:
    """Color de la foto: saturación de sus zonas más vivas (p90), parte de la imagen con color vivo, brillo, tono y detalle.
    Un sujeto de color sobre fondo negro o blanco liso es BUENO en miniatura: por eso no se usa la media."""
    im = (foto if isinstance(foto, Image.Image) else Image.open(foto)).convert("RGB").resize((160, 90))
    hsv = np.asarray(im.convert("HSV"), dtype=np.float32)
    sat, val = hsv[..., 1] / 255, hsv[..., 2] / 255
    vivos = sat > 0.35
    tono = float(np.median(hsv[..., 0][vivos])) * 360 / 255 if vivos.mean() > 0.05 else -1.0
    return {"sat": float(np.percentile(sat, 90)), "vivo": float((vivos & (val > 0.25)).mean()), "brillo": float(val.mean()), "tono": tono,
            "detalle": float(np.asarray(im.convert("L"), dtype=np.float32).std())}


def _dif_tono(a: float, b: float) -> float:
    if a < 0 or b < 0:
        return 60.0   # foto casi sin color: contrasta con cualquier color
    d = abs(a - b) % 360
    return min(d, 360 - d)


def ordenar_collage(concepto: dict, fotos: Path) -> dict:
    """Coloca las 4 fotos para que dos vecinas no tengan el mismo color, y puntúa el collage.
    Comprobaciones: cada foto con color y fuerza (no apagada, no oscura) y variedad de tonos."""
    from itertools import permutations
    nombres = [concepto.get(k) for k in COLLAGE]
    extras = ["pos", "pos2", "pos3", "pos4"], ["z", "z2", "z3", "z4"]
    datos = {n: _color(fotos / f"{n}.jpg") for n in nombres if n and (fotos / f"{n}.jpg").exists()}
    if len(datos) < 4:
        return {**concepto, "collage": {"error": "faltan fotos para el collage"}}
    mejor = max(permutations(range(4)), key=lambda o: min(_dif_tono(datos[nombres[o[a]]]["tono"], datos[nombres[o[b]]]["tono"]) for a, b in VECINOS))
    c = dict(concepto)
    for i, j in enumerate(mejor):   # cada foto se lleva su encuadre (pos/zoom) a su nuevo sitio
        c[COLLAGE[i]] = nombres[j]
        for lista in extras:
            if concepto.get(lista[j]) is not None:
                c[lista[i]] = concepto[lista[j]]
            else:
                c.pop(lista[i], None)
    vec = min(_dif_tono(datos[c[COLLAGE[a]]]["tono"], datos[c[COLLAGE[b]]]["tono"]) for a, b in VECINOS)
    checks = {f"color_{n}": d["sat"] >= 0.45 and d["vivo"] >= 0.08 and 0.06 <= d["brillo"] <= 0.9 and d["detalle"] >= 28 for n, d in datos.items()}
    checks["vecinas_distintas"] = vec >= 35
    c["collage"] = {"checks": checks, "diferencia_tono_vecinas": round(vec), "fotos": {n: {k: round(v, 2) for k, v in d.items()} for n, d in datos.items()}}
    return c


def dirigir(guion: dict, carpeta: Path) -> dict:
    """Genera los 3 conceptos, los evalúa y elige. Devuelve {elegida, conceptos: [...]}."""
    carpeta = carpeta.resolve()   # el render corre en otra carpeta: rutas absolutas
    salida = carpeta / "salida"
    salida.mkdir(parents=True, exist_ok=True)
    resultados = []
    for c in guion.get("miniaturas", [])[:3]:
        fondo = carpeta / "miniatura_fondo.jpg" if c.get("fondo") == "gemini" else carpeta / "fotos" / f"{c.get('fondo')}.jpg"
        fondo2 = carpeta / "fotos" / f"{c['fondo2']}.jpg" if c.get("fondo2") else None
        if not fondo.exists():
            resultados.append({**c, "error": f"falta el fondo {fondo.name}" + (" (genera la ilustración con Gemini)" if c.get("fondo") == "gemini" else "")})
            continue
        if c.get("layout") == "collage":
            c = ordenar_collage(c, carpeta / "fotos")
            if "error" in c["collage"]:
                resultados.append({**c, "error": c["collage"]["error"]})
                continue
        png = salida / f"miniatura_{c['id']}.png"
        caja = _render(c, fondo, fondo2, png)
        fondo_png = salida / f"miniatura_{c['id']}_fondo.png"
        _render(c, fondo, fondo2, fondo_png, sin_texto=True)
        ev = evaluar(c, png, fondo_png, caja)
        if c.get("collage"):   # el collage no lleva texto: cuentan el color de cada cuadro tal y como se ve, y la variedad
            img = Image.open(png).convert("RGB")
            cuadros = {c[k]: img.crop(caja_q) for k, caja_q in zip(COLLAGE, ((0, 0, 636, 356), (644, 0, 1280, 356),
                                                                          (0, 364, 636, 720), (644, 364, 1280, 720)))}
            visto = {n: _color(q) for n, q in cuadros.items()}
            c["collage"]["visto"] = {n: {k: round(v, 2) for k, v in d.items()} for n, d in visto.items()}
            c["collage"]["checks"].update({f"color_{n}": d["sat"] >= 0.45 and d["vivo"] >= 0.10 and 0.06 <= d["brillo"] <= 0.9
                                           and d["detalle"] >= 28 for n, d in visto.items()})
            ch = {**ev["checks"], **c["collage"]["checks"]}
            ev = {**ev, "checks": ch, "nota": round(100 * sum(ch.values()) / len(ch), 1)}
        resultados.append({**c, "png": str(png), **ev})
    validas = [r for r in resultados if "png" in r]
    if not validas:
        return {"elegida": None, "conceptos": resultados}
    # 15-dic-2026 (gerente): las series (Dosis y Misterios) llevan siempre su collage con el sello del número, aunque otro
    # concepto puntúe más (una foto en blanco y negro bajaba la nota y salían sin sello). La nota solo decide entre iguales.
    candidatas = [r for r in validas if r.get("layout") == "collage" and r.get("numero")] or validas
    elegida = guion.get("miniatura_elegida") or max(candidatas, key=lambda r: r["nota"])["id"]
    e = next((r for r in validas if r["id"] == elegida), validas[0])
    Image.open(e["png"]).save(salida / "miniatura.png")
    return {"elegida": e["id"], "nota": e["nota"], "conceptos": resultados}
