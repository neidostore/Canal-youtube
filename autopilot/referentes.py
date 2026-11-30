"""Agente · Analista de referentes (canales que se están haciendo virales en nuestro nicho).

Una vez por semana (lunes) busca con la API oficial de YouTube los Shorts y vídeos en español más vistos del último mes
sobre rankings y curiosidades, y se queda con los que más destacan: muchas vistas al día y, sobre todo, muchas vistas
para los suscriptores que tiene el canal (eso indica que el formato engancha, no que el canal ya fuera grande).
El «estratega» (cerebro) los estudia y deja lecciones e ideas adaptadas a Shock Mental, sin abandonar los rankings.

Coste: ~1.700 unidades de cuota de la API a la semana (una subida cuesta 1.600; el límite diario es 10.000).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .nucleo import ajuste, log, nueva_tarea

BUSQUEDAS = ["top 5 ranking", "los más caros del mundo", "curiosidades que no sabías", "datos curiosos",
             "ranking mundo récord", "top 10 increíble", "sabías que", "misterios sin resolver"]
REGIONES = ["ES", "MX"]


def _segundos(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def recoger(yt, dias: int = 30, por_busqueda: int = 25) -> list[dict]:
    """Vídeos destacados del nicho en español en los últimos `dias` días, ordenados por lo que más «rompe»."""
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in BUSQUEDAS:
        for reg in REGIONES:
            r = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=desde, regionCode=reg,
                                 relevanceLanguage="es", maxResults=por_busqueda).execute()
            ids += [i["id"]["videoId"] for i in r.get("items", []) if i["id"].get("videoId")]
    ids = list(dict.fromkeys(ids))
    videos = []
    for k in range(0, len(ids), 50):
        videos += yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[k:k + 50])).execute().get("items", [])
    canales = {}
    cids = list({v["snippet"]["channelId"] for v in videos})
    for k in range(0, len(cids), 50):
        for c in yt.channels().list(part="snippet,statistics", id=",".join(cids[k:k + 50])).execute().get("items", []):
            canales[c["id"]] = c
    ahora = datetime.now(timezone.utc)
    out = []
    for v in videos:
        sn, st = v["snippet"], v.get("statistics", {})
        if not (sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "es").startswith("es"):
            continue   # solo español: es lo que podemos imitar
        vistas = int(st.get("viewCount", 0))
        if vistas < 100_000:
            continue
        c = canales.get(sn["channelId"], {})
        subs = int(c.get("statistics", {}).get("subscriberCount", 0) or 0)
        dias_pub = max(1.0, (ahora - datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 86400)
        dur = _segundos(v.get("contentDetails", {}).get("duration"))
        out.append({"titulo": sn["title"], "canal": sn["channelTitle"], "suscriptores_canal": subs,
                    "videos_canal": int(c.get("statistics", {}).get("videoCount", 0) or 0),
                    "vistas": vistas, "vistas_dia": round(vistas / dias_pub), "likes": int(st.get("likeCount", 0) or 0),
                    "comentarios": int(st.get("commentCount", 0) or 0), "duracion_s": dur, "es_short": dur <= 180,
                    "vistas_por_suscriptor": round(vistas / max(subs, 1000), 1), "publicado": sn["publishedAt"][:10],
                    "descripcion": (sn.get("description") or "")[:300], "etiquetas": (sn.get("tags") or [])[:10],
                    "url": f"https://youtu.be/{v['id']}"})
    # lo que más interesa: formato que rompe (muchas vistas para su tamaño) y que sigue tirando (vistas al día)
    out.sort(key=lambda x: (min(x["vistas_por_suscriptor"], 50) * 2 + x["vistas_dia"] / 20_000), reverse=True)
    return out[:40]


def semanal(con, avisar=None, forzar: bool = False):
    """Lunes (o a mano con forzar): recoge referentes y encarga al estratega que los analice."""
    from . import youtube
    semana = datetime.now().strftime("%G-W%V")
    if not youtube.conectado() or (not forzar and (datetime.now().weekday() != 0 or ajuste(con, "referentes_semana") == semana)):
        return None
    from .youtube import SY
    lista = recoger(SY.servicio("shockmental"))
    ajuste(con, "referentes_semana", semana)
    ajuste(con, "referentes_ultimo", {"semana": semana, "videos": lista})
    nueva_tarea(con, "estratega", datos={"semana": semana, "referentes": lista})
    log(con, f"{len(lista)} vídeos referentes recogidos para el estratega", agente="referentes")
    return lista
