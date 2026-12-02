"""Agente 9 · Publicador y Agente 10 · Analista (API oficial de YouTube).

Requisitos: ~/.canales-youtube/client_secret.json y la autorización del canal (docs/autopilot/03-google-oauth.md).
Sin ellos, todo queda en espera y el panel lo indica; no se rompe nada.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .nucleo import PROD, REPO, ahora, estado_video, fila, js, log

sys.path.insert(0, str(PROD / "herramientas"))
import subir_youtube as SY  # noqa: E402

CATEGORIA = {"short": 24, "largo": 27}   # 24 = Entretenimiento, 27 = Educación


def conectado() -> bool:
    return SY.SECRETO.exists() and (SY.TOKENS / "shockmental.json").exists()


def _credenciales():
    return SY.credenciales("shockmental")


# ---------- Publicador ----------
def _solo_tiktok(con, items_bot: dict):
    """Aprobados en Telegram con «Solo TikTok» (vídeo + versión): YouTube queda omitido y TikTok, pendiente para su hora.
    No sube nada a YouTube. Una vez programado deja de estar «aprobado», así que nunca se repite."""
    from .director import RV
    from .distribucion import solo_tiktok
    for v in map(fila, con.execute("SELECT * FROM videos WHERE estado='aprobado' AND prueba=0 AND youtube_id IS NULL").fetchall()):
        it = items_bot.get(v["id"])
        if not it or it.get("estado") != "aprobado" or not it.get("solo_tiktok") or str(it.get("version_aprobada")) != str(v["version"]):
            continue
        if v["formato"] != "short":
            continue   # los largos no van a TikTok
        solo_tiktok(con, v, it["fecha_utc"])
        con.commit()
        RV.bot(RV.conf(), "programado", {"id": v["id"], "version": v["version"], "youtube_id": None})
        log(con, "aprobado «Solo TikTok»: YouTube omitido, TikTok pendiente para su hora", agente="publicador", video_id=v["id"])


def publicar_aprobados(con, cfg, items_bot: dict, avisar):
    """Sube en PRIVADO y programa SOLO lo que tú aprobaste en Telegram (vídeo + versión). Nunca dos veces."""
    if cfg["general"]["modo"] != "produccion":
        return
    _solo_tiktok(con, items_bot)   # «Solo TikTok»: no se toca YouTube
    if not conectado():
        log(con, "hay vídeos aprobados pero YouTube no está conectado", agente="publicador", nivel="aviso")
        return
    from .director import RV
    yt = SY.servicio("shockmental")
    for v in map(fila, con.execute("SELECT * FROM videos WHERE estado='aprobado' AND prueba=0 AND youtube_id IS NULL")):
        it = items_bot.get(v["id"])
        if not it or it.get("estado") != "aprobado" or str(it.get("version_aprobada")) != str(v["version"]):
            continue   # sin aprobación inequívoca de ESTA versión no se sube nada
        if it.get("solo_tiktok"):
            continue
        carpeta = REPO / v["carpeta"]
        g = v["guion"]
        desc = g["descripcion"]
        cap = carpeta / "salida" / "capitulos.txt"
        if v["formato"] == "largo" and cap.exists() and "00:00" not in desc:
            desc = desc.split("\n\n", 1)[0] + "\n\n" + cap.read_text(encoding="utf-8").strip() + "\n\n" + desc.split("\n\n", 1)[-1]
        largo = None
        if g.get("origen_largo"):   # Short reciclado → enlace al vídeo largo (lleva horas de visualización al largo)
            largo = fila(con.execute("SELECT youtube_id, titulo FROM videos WHERE id=?", (g["origen_largo"],)).fetchone())
            if largo and largo.get("youtube_id"):
                desc = f"🎬 Vídeo completo: https://youtu.be/{largo['youtube_id']}\n\n" + desc
        f = {"titulo": g["titulo"], "descripcion": desc, "etiquetas": g.get("etiquetas", []), "categoria": CATEGORIA[v["formato"]],
             "para_ninos": False, "sintetico": False, "comentario": g.get("comentario")}
        local = datetime.fromisoformat(it["fecha_utc"].replace("Z", "+00:00")).astimezone(ZoneInfo(cfg["general"]["zona"]))
        mini = carpeta / "salida" / "miniatura.png"
        try:
            vid = SY.subir(yt, f, carpeta / "salida" / "video.mp4", "private", local.strftime("%Y-%m-%dT%H:%M"),
                           mini if (v["formato"] == "largo" and mini.exists()) else None, False)
        except SystemExit as e:   # hora demasiado próxima
            avisar(f"⚠️ No subo «{g['titulo']}»: {e}. Pulsa 📅 Cambiar fecha.")
            continue
        estado_video(con, v["id"], "programado", youtube_id=vid)
        from .distribucion import preparar
        preparar(con, v, it["fecha_utc"], vid)   # misma aprobación → YouTube (programado) + TikTok (a su hora)
        con.commit()   # se guarda YA: así nunca se sube dos veces
        RV.bot(RV.conf(), "programado", {"id": v["id"], "version": v["version"], "youtube_id": vid})
        log(con, f"subido y programado https://youtu.be/{vid} para {local:%d/%m %H:%M}", agente="publicador", video_id=v["id"])
        if largo and largo.get("youtube_id"):   # la API no permite poner el «vídeo relacionado» de un Short
            avisar(f"🔗 «{g['titulo']}» sale del largo «{largo['titulo']}». En YouTube Studio (o la app) → editar el Short → "
                   f"«Vídeo relacionado» → elige ese largo. Así los que vean el Short pueden saltar al vídeo completo.")


# ---------- Analista ----------
def _analytics():
    from googleapiclient.discovery import build
    return build("youtubeAnalytics", "v2", credentials=_credenciales(), cache_discovery=False)


def analizar(con, cfg, avisar):
    """Una vez al día: suscriptores, Shorts 90 días, horas 12 meses, rendimiento por vídeo y alertas."""
    hoy = date.today().isoformat()
    if not conectado() or con.execute("SELECT 1 FROM canal WHERE fecha=?", (hoy,)).fetchone():
        return
    yt, ya = SY.servicio("shockmental"), _analytics()
    stats = yt.channels().list(part="statistics", mine=True).execute()["items"][0]["statistics"]
    q = lambda **kw: ya.reports().query(ids="channel==MINE", endDate=hoy, **kw).execute()
    tipo = q(startDate=(date.today() - timedelta(days=90)).isoformat(), metrics="views", dimensions="creatorContentType")
    shorts90 = sum(r[1] for r in tipo.get("rows", []) if str(r[0]).lower() == "shorts")   # la API lo da en minúsculas
    largo = q(startDate=(date.today() - timedelta(days=365)).isoformat(), metrics="estimatedMinutesWatched", dimensions="creatorContentType")
    horas = round(sum(r[1] for r in largo.get("rows", []) if str(r[0]).lower() == "videoondemand") / 60, 1)
    porvideo = q(startDate=cfg["objetivos"]["inicio"], metrics="views,averageViewDuration,averageViewPercentage,subscribersGained",
                 dimensions="video", sort="-views", maxResults=200)
    filas = porvideo.get("rows", [])
    media = round(sum(r[1] for r in filas) / max(1, len(filas)))
    datos = {"suscriptores": int(stats.get("subscriberCount", 0)), "vistas_totales": int(stats.get("viewCount", 0)),
             "videos": int(stats.get("videoCount", 0)), "vistas_shorts_90d": int(shorts90),
             "horas_12m": horas, "horas_nota": "aproximadas (minutos de vídeos no-Shorts); YouTube Studio da las «horas válidas» exactas",
             "media_vistas": media}
    con.execute("INSERT OR REPLACE INTO canal (fecha, datos) VALUES (?,?)", (hoy, js(datos)))
    for r in filas:
        con.execute("INSERT OR REPLACE INTO metricas (video_id, youtube_id, fecha, datos) VALUES "
                    "((SELECT id FROM videos WHERE youtube_id=?),?,?,?)",
                    (r[0], r[0], hoy, js({"vistas": r[1], "duracion_media": r[2], "porcentaje_visto": r[3], "subs": r[4]})))
    # alertas: solo vídeos hechos por el autopilot y UNA sola vez por vídeo (los antiguos ya los conoces)
    from .nucleo import ajuste
    for r in filas[:5]:
        t = con.execute("SELECT titulo FROM videos WHERE youtube_id=?", (r[0],)).fetchone()
        if not t or not media or r[1] <= 2.5 * media or ajuste(con, f"alerta_exito_{r[0]}"):
            continue
        ajuste(con, f"alerta_exito_{r[0]}", hoy)
        avisar(f"🚀 «{t[0]}» va muy por encima de la media ({r[1]} vistas; la media es {media}). "
               f"Le he dicho al investigador que proponga una segunda parte. https://youtu.be/{r[0]}")
        con.execute("INSERT INTO ideas (tema, formato, tipo, origen, puntuacion, creada) VALUES (?,?,?,?,?,?)",
                    (f"Segunda parte de «{t[0]}» (mismo formato y gancho, datos nuevos)", "short", "ranking", "analista", 90, ahora()))
        con.execute("INSERT INTO lecciones (fecha, origen, texto) VALUES (?,?,?)",
                    (ahora(), "analista", f"ÉXITO: «{t[0]}» hizo {r[1]} vistas ({r[3]:.0f} % visto). Repite tema, gancho y formato."))
    log(con, f"métricas: {datos}", agente="analista")
    leer_comentarios(con, yt)


def comentarios_fijados(con, avisar):
    """El comentario del guion (aprobado contigo junto al vídeo) se publica en cuanto el vídeo es público.
    La API no permite fijarlo: te aviso para que lo fijes con un toque (sube la conversación y los suscriptores)."""
    if not conectado():
        return
    pend = [v for v in map(fila, con.execute("SELECT * FROM videos WHERE estado IN ('programado','publicado') AND youtube_id IS NOT NULL"))
            if (v["guion"] or {}).get("comentario") and not (v["guion"] or {}).get("comentario_publicado")]
    if not pend:
        return
    yt = SY.servicio("shockmental")
    estados = {i["id"]: i["status"]["privacyStatus"] for i in yt.videos().list(
        part="status", id=",".join(v["youtube_id"] for v in pend[:50])).execute().get("items", [])}
    for v in pend:
        if estados.get(v["youtube_id"]) != "public":
            continue
        g = v["guion"]
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": v["youtube_id"], "topLevelComment": {
                "snippet": {"textOriginal": g["comentario"]}}}}).execute()
        except Exception as e:
            log(con, f"no pude publicar el comentario: {e}", agente="community", nivel="aviso", video_id=v["id"])
            continue
        g["comentario_publicado"] = True
        con.execute("UPDATE videos SET guion=? WHERE id=?", (js(g), v["id"]))
        # 30-nov-2026: el dueño decidió no fijarlos (no es imprescindible) → sin aviso por Telegram
        log(con, "comentario publicado (sin fijar, por decisión del dueño)", agente="community", video_id=v["id"])


# ---------- Community Manager (borradores; publicar requiere tu ✅) ----------
def leer_comentarios(con, yt):
    from .nucleo import nueva_tarea
    canal_id = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    r = yt.commentThreads().list(part="snippet", allThreadsRelatedToChannelId=canal_id, maxResults=50, order="time").execute()
    nuevos = 0
    for th in r.get("items", []):
        s = th["snippet"]["topLevelComment"]["snippet"]
        if th["snippet"].get("totalReplyCount", 0) or s.get("authorChannelId", {}).get("value") == canal_id:
            continue
        if con.execute("INSERT OR IGNORE INTO comentarios (id, youtube_id, autor, texto, fecha) VALUES (?,?,?,?,?)",
                       (th["id"], s.get("videoId"), s.get("authorDisplayName"), s.get("textOriginal", "")[:1000], s.get("publishedAt"))).rowcount:
            nuevos += 1
    if nuevos:
        nueva_tarea(con, "community", datos={"nuevos": nuevos})


def publicar_respuestas(con, aprobadas: list[str], avisar):
    if not aprobadas or not conectado():
        return []
    yt = SY.servicio("shockmental")
    hechas = []
    for cid in aprobadas:
        c = fila(con.execute("SELECT * FROM comentarios WHERE id=? AND estado='enviado' AND tipo IN ('rutinario','idea')", (cid,)).fetchone())
        if not c or not c["borrador"]:
            continue
        yt.comments().insert(part="snippet", body={"snippet": {"parentId": cid, "textOriginal": c["borrador"]}}).execute()
        con.execute("UPDATE comentarios SET estado='respondido' WHERE id=?", (cid,))
        hechas.append(cid)
    if hechas:
        avisar(f"💬 Publicadas {len(hechas)} respuestas que aprobaste.")
    return hechas
