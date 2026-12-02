"""Distribución coordinada YouTube Shorts + TikTok de UNA aprobación (mismo vídeo, misma versión).

- YouTube se programa con publishAt (lo publica YouTube a la hora exacta).
- TikTok no admite programar por API: el PC lo sube cuando llega esa hora (comprobación cada 10 minutos)
  y se registra la diferencia real. NO es simultáneo al segundo, y no se dice que lo sea.
- Una fila por plataforma: si una falla, solo se reintenta esa (máximo 3 intentos), nunca la otra.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from . import tiktok as TT
from .nucleo import REPO, ahora, config, decision, fila, log


def preparar(con, v: dict, hora_utc: str, youtube_id: str | None):
    cfg = config()
    con.execute("INSERT OR IGNORE INTO publicaciones (video_id, plataforma, version, estado, id_externo, url, hora_prevista, actualizado) "
                "VALUES (?,?,?,?,?,?,?,?)", (v["id"], "youtube", v["version"], "programado", youtube_id,
                                             f"https://youtu.be/{youtube_id}" if youtube_id else None, hora_utc, ahora()))
    if v["formato"] == "short" and (cfg.get("tiktok", {}).get("activo") or TT.conectado()):
        con.execute("INSERT OR IGNORE INTO publicaciones (video_id, plataforma, version, estado, hora_prevista, actualizado) "
                    "VALUES (?,?,?,?,?,?)", (v["id"], "tiktok", v["version"], "pendiente", hora_utc, ahora()))


def titulo_tiktok(g: dict) -> str:
    """TikTok: texto con gancho + 3 hashtags (tema, #curiosidades, #shockmental) (sin #shorts). Corto a propósito (2-dic-2026): con 3 líneas, el texto de
    TikTok sube y tapa los subtítulos del vídeo."""
    t = g["titulo"].replace("#shorts", "").replace("#Shorts", "").strip()
    tags = [x.replace(" ", "") for x in (g.get("etiquetas") or [])[:1]]
    return f"{t} " + " ".join("#" + x for x in tags + ["curiosidades", "shockmental"])


def enviar_por_telegram(v: dict, archivo: Path, texto: str):
    """Manda al dueño el vídeo de TikTok (comprimido si pasa de los 50 MB de los bots de Telegram) y el texto aparte."""
    import subprocess
    from .director import RV
    envio = archivo
    if archivo.stat().st_size > 48 * 1024 * 1024:
        envio = archivo.with_name("tiktok_telegram.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(archivo), "-c:v", "libx264", "-crf", "25", "-preset", "medium",
                        "-c:a", "copy", "-movflags", "+faststart", str(envio)], check=True)
    c = RV.conf()
    with open(envio, "rb") as fh:
        RV.tg(c, "sendVideo", data={"chat_id": c["dueno_id"], "supports_streaming": "true",
                                    "caption": f"🎵 TikTok · «{v['titulo']}»\nGuárdalo (⋮ → Guardar en la galería) y súbelo con + Crear. "
                                               "El texto para pegar va en el mensaje siguiente."},
              files={"video": (f"{v['id']}_tiktok.mp4", fh, "video/mp4")})
    RV.tg(c, "sendMessage", data={"chat_id": c["dueno_id"], "text": texto})


def ejecutar(con, avisar):
    """Publica en TikTok lo que ya ha llegado a su hora; marca YouTube como publicado cuando pasa su hora."""
    ahora_dt = datetime.now(timezone.utc)
    for p in map(fila, con.execute("SELECT * FROM publicaciones WHERE estado IN ('pendiente','reintentar','programado')")):
        hora = datetime.fromisoformat(p["hora_prevista"].replace("Z", "+00:00"))
        if hora > ahora_dt:
            continue
        v = fila(con.execute("SELECT * FROM videos WHERE id=?", (p["video_id"],)).fetchone())
        if p["plataforma"] == "youtube":
            con.execute("UPDATE publicaciones SET estado='publicado', hora_real=?, actualizado=? WHERE video_id=? AND plataforma='youtube'",
                        (p["hora_prevista"], ahora(), p["video_id"]))
            continue
        if v["version"] != p["version"]:
            con.execute("UPDATE publicaciones SET estado='cancelado', error='la versión cambió tras la aprobación' "
                        "WHERE video_id=? AND plataforma='tiktok'", (p["video_id"],))
            continue
        if not TT.conectado():
            if p["estado"] != "reintentar":
                avisar("🔗 Hay un Short aprobado para TikTok y TikTok no está conectado (o la autorización caducó).\n"
                       "Cuando quieras, escribe /tiktok y te guío para conectarlo. YouTube no se ve afectado.")
            con.execute("UPDATE publicaciones SET estado='reintentar', error='TikTok sin conectar', actualizado=? "
                        "WHERE video_id=? AND plataforma='tiktok'", (ahora(), p["video_id"]))
            continue
        try:
            salida = REPO / v["carpeta"] / "salida"
            larga = salida / "video_tiktok.mp4"   # versión de más de 61 s (Creator Rewards), si existe
            archivo = larga if larga.exists() else salida / "video.mp4"
            opciones = (v["guion"] or {}).get("tiktok_opciones")
            if opciones and opciones.get("omitir"):   # en Telegram elegiste «Solo YouTube»
                con.execute("UPDATE publicaciones SET estado='omitido', actualizado=? WHERE video_id=? AND plataforma='tiktok'",
                            (ahora(), p["video_id"]))
                continue
            if TT.conf().get("modo", "inbox") == "inbox" or not opciones:
                # Sin publicación directa (o sin los ajustes elegidos en Telegram) no se publica nada en TikTok por API:
                # la app de TikTok sigue en «sandbox»: sus borradores nunca llegan (se quedan «procesando»).
                # Hasta que TikTok apruebe la app, el vídeo y el texto van por Telegram y el dueño lo sube con «Crear».
                enviar_por_telegram(v, archivo, titulo_tiktok(v["guion"]))
                con.execute("UPDATE publicaciones SET estado='enviado_telegram', hora_real=?, intentos=intentos+1, error=NULL, "
                            "actualizado=? WHERE video_id=? AND plataforma='tiktok'", (ahora(), ahora(), p["video_id"]))
                log(con, "TikTok: vídeo y texto enviados por Telegram para subirlo a mano", agente="tiktok", video_id=p["video_id"])
                continue
            r = TT.publicar(archivo, titulo_tiktok(v["guion"]), opciones)
            dif = round((datetime.now(timezone.utc) - hora).total_seconds() / 60)
            estado = "en_borradores" if r["modo"] == "inbox" else "publicado"
            con.execute("UPDATE publicaciones SET estado=?, id_externo=?, hora_real=?, intentos=intentos+1, error=NULL, actualizado=? "
                        "WHERE video_id=? AND plataforma='tiktok'", (estado, r["publish_id"], ahora(), ahora(), p["video_id"]))
            yt = con.execute("SELECT url FROM publicaciones WHERE video_id=? AND plataforma='youtube'", (p["video_id"],)).fetchone()
            avisar(f"📤 Distribución de «{v['titulo']}»\n• YouTube: ✅ {yt[0] if yt else ''}\n• TikTok: "
                   + ("📥 en tus borradores de TikTok: ábrelo y pulsa Publicar" if estado == "en_borradores" else "✅ publicado")
                   + f"\n⏱️ Diferencia con YouTube: {dif} min")
            log(con, f"TikTok {estado} ({dif} min tras YouTube)", agente="tiktok", video_id=p["video_id"])
        except Exception as e:
            intentos = p["intentos"] + 1
            nuevo = "reintentar" if intentos < 3 else "fallido"
            con.execute("UPDATE publicaciones SET estado=?, intentos=?, error=?, actualizado=? WHERE video_id=? AND plataforma='tiktok'",
                        (nuevo, intentos, str(e)[:500], ahora(), p["video_id"]))
            log(con, f"TikTok falló ({intentos}/3): {e}", agente="tiktok", nivel="error", video_id=p["video_id"])
            if nuevo == "fallido":
                decision(con, "distribucion", f"TikTok no publicado: «{v['titulo']}»", str(e)[:200], requiere_gerente=True)
                avisar(f"⚠️ TikTok ha fallado 3 veces con «{v['titulo']}» ({str(e)[:200]}). YouTube está bien publicado. "
                       "No reintento más: dime si lo vuelvo a intentar.")
