"""Responsable de TikTok · Content Posting API oficial (developers.tiktok.com, leída el 28-nov-2026).

Limitaciones reales (no se pueden saltar):
- App SIN auditar: «Direct Post» solo publica en privado (SELF_ONLY), en cuentas privadas, con un máximo de 5 usuarios en 24 h.
- La API NO permite programar una hora: el PC publica cuando llega la hora (ciclo de distribución cada 10 minutos).
- Modo «inbox» (scope video.upload): el vídeo llega a tu bandeja de TikTok como borrador y tú lo publicas en la app con 2 toques.
  No necesita auditoría, sirve con la cuenta pública y cumple las reglas de la API: privacidad y avisos los eliges tú en la app.
  Es el modo POR DEFECTO hasta que la app pase la auditoría.
- Tokens: el de acceso dura 2 h y el de refresco 180 días. Cada refresco devuelve un token nuevo que sustituye al anterior.
Secretos en ~/.canales-youtube/tiktok.json (fuera del repositorio). Nunca en Telegram ni en el código.
"""
from __future__ import annotations

import json
import secrets
import time
import urllib.parse
from pathlib import Path

import requests

from .nucleo import PRIVADO

CONF = PRIVADO / "tiktok.json"
API = "https://open.tiktokapis.com/v2"


class SinConexion(Exception):
    pass


def conf() -> dict:
    return json.loads(CONF.read_text(encoding="utf-8")) if CONF.exists() else {}


def _guardar(c: dict):
    CONF.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


def conectado() -> bool:
    c = conf()
    return bool(c.get("refresh_token")) and c.get("refresh_expira", 0) > time.time() + 86400


def url_autorizacion(redirect_uri: str) -> str:
    c = conf()
    if not c.get("client_key"):
        raise SinConexion("falta client_key: crea la app en developers.tiktok.com (docs/autopilot/05-tiktok.md)")
    c["state"] = secrets.token_urlsafe(16)
    c["redirect_uri"] = redirect_uri
    _guardar(c)
    # video.list y user.info.stats (Display API, solo lectura): métricas públicas de NUESTROS vídeos y seguidores de la cuenta
    alcance = "user.info.basic,user.info.stats,video.upload,video.list" + (",video.publish" if c.get("modo") == "directo" else "")
    return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": c["client_key"], "scope": alcance, "response_type": "code",
        "redirect_uri": redirect_uri, "state": c["state"]})


def _token(datos: dict) -> dict:
    c = conf()
    r = requests.post(f"{API}/oauth/token/", data={"client_key": c["client_key"], "client_secret": c["client_secret"], **datos},
                      headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=60).json()
    if "access_token" not in r:
        raise SinConexion(f"TikTok no da el token: {r.get('error_description') or r}")
    c.update(access_token=r["access_token"], expira=time.time() + r["expires_in"] - 120, refresh_token=r["refresh_token"],
             refresh_expira=time.time() + r["refresh_expires_in"], open_id=r.get("open_id"), scope=r.get("scope"))
    _guardar(c)   # el refresh_token cambia en cada refresco: se sustituye SIEMPRE
    return c


def canjear_codigo(code: str, state: str) -> dict:
    c = conf()
    if state != c.get("state"):
        raise SinConexion("el «state» no coincide: autorización rechazada por seguridad")
    c = _token({"code": code, "grant_type": "authorization_code", "redirect_uri": c["redirect_uri"]})
    info = requests.get(f"{API}/user/info/?fields=open_id,display_name", headers={"Authorization": f"Bearer {c['access_token']}"},
                        timeout=60).json()
    c["cuenta"] = (info.get("data", {}).get("user") or {}).get("display_name")
    _guardar(c)
    return c


def _acceso() -> str:
    c = conf()
    if not c.get("refresh_token"):
        raise SinConexion("TikTok no está conectado")
    if c.get("expira", 0) < time.time():
        if c.get("refresh_expira", 0) < time.time():
            raise SinConexion("la autorización de TikTok ha caducado: hay que volver a conectar")
        c = _token({"grant_type": "refresh_token", "refresh_token": c["refresh_token"]})
    return c["access_token"]


def _post(ruta: str, cuerpo: dict) -> dict:
    r = requests.post(f"{API}{ruta}", json=cuerpo, timeout=60,
                      headers={"Authorization": f"Bearer {_acceso()}", "Content-Type": "application/json; charset=UTF-8"}).json()
    err = r.get("error", {})
    if err.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok {ruta}: {err.get('code')} · {err.get('message')}")
    return r.get("data", {})


def directo() -> bool:
    return conf().get("modo") == "directo" and conectado()


def creator_info() -> dict:
    """Lo que la ficha de Telegram debe enseñar antes de publicar (normas de TikTok): cuenta, privacidades, límites."""
    i = _post("/post/publish/creator_info/query/", {})
    return {"nombre": i.get("creator_nickname") or i.get("creator_username") or conf().get("cuenta"),
            "avatar": i.get("creator_avatar_url"), "privacidades": i.get("privacy_level_options", []),
            "max_dur": i.get("max_video_post_duration_sec"), "comentarios_off": bool(i.get("comment_disabled")),
            "duo_off": bool(i.get("duet_disabled")), "stitch_off": bool(i.get("stitch_disabled"))}


def publicar(video: Path, titulo: str, opciones: dict | None = None) -> dict:
    """Sube el MISMO archivo aprobado (sin marcas de agua). Devuelve {publish_id, modo}.
    En modo directo, `opciones` son las que eligió el dueño en Telegram (privacidad, interacciones, contenido comercial)."""
    c = conf()
    tam = video.stat().st_size
    trozo, n = plan_trozos(tam)
    fuente = {"source": "FILE_UPLOAD", "video_size": tam, "chunk_size": trozo, "total_chunk_count": n}
    if c.get("modo") == "directo":
        o = opciones or {}
        info = _post("/post/publish/creator_info/query/", {})   # se vuelve a consultar justo antes de publicar
        privacidad = o.get("privacidad")         # la elige el dueño en Telegram (sin valor por defecto)
        if privacidad not in info.get("privacy_level_options", []):
            raise RuntimeError(f"privacidad «{privacidad}» no permitida; opciones: {info.get('privacy_level_options')}")
        d = _post("/post/publish/video/init/", {"post_info": {
            "title": titulo[:2200], "privacy_level": privacidad,
            "disable_comment": not o.get("comentarios") or bool(info.get("comment_disabled")),
            "disable_duet": not o.get("duo") or bool(info.get("duet_disabled")),
            "disable_stitch": not o.get("stitch") or bool(info.get("stitch_disabled")),
            "brand_organic_toggle": bool(o.get("comercial") and o.get("marca_propia")),
            "brand_content_toggle": bool(o.get("comercial") and o.get("marca_ajena"))}, "source_info": fuente})
    else:
        d = _post("/post/publish/inbox/video/init/", {"source_info": fuente})
    with open(video, "rb") as fh:
        for k in range(n):   # el último trozo se lleva el resto (puede pasar de chunk_size, hasta 128 MB)
            ini = k * trozo
            fin = tam - 1 if k == n - 1 else ini + trozo - 1
            fh.seek(ini)
            datos = fh.read(fin - ini + 1)
            r = requests.put(d["upload_url"], data=datos, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(datos)), "Content-Range": f"bytes {ini}-{fin}/{tam}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"subida a TikTok (trozo {k + 1}/{n}): HTTP {r.status_code} {r.text[:200]}")
    return {"publish_id": d["publish_id"], "modo": c.get("modo", "inbox")}


def plan_trozos(tam: int, trozo: int = 10 * 1024 * 1024) -> tuple[int, int]:
    """Reglas de la Content Posting API (Media Transfer Guide): hasta 64 MB, un solo trozo del tamaño del vídeo;
    si no, trozos de 5-64 MB, total = parte entera de tamaño/trozo, y el último lleva el resto."""
    if tam <= 64 * 1024 * 1024:
        return tam, 1
    return trozo, tam // trozo


def estado(publish_id: str) -> dict:
    return _post("/post/publish/status/fetch/", {"publish_id": publish_id})


CAMPOS_VIDEO = "id,title,video_description,create_time,duration,view_count,like_count,comment_count,share_count,share_url"


def puede_leer_metricas() -> bool:
    return conectado() and "video.list" in (conf().get("scope") or "")


def videos(maximo: int = 20) -> list[dict]:
    """Display API oficial (/v2/video/list/): los vídeos públicos más recientes de la cuenta conectada, con sus métricas
    reales. Necesita el permiso video.list (si no está, se lanza SinConexion y no se inventa nada)."""
    if not puede_leer_metricas():
        raise SinConexion("falta el permiso video.list: hay que volver a autorizar TikTok (python -m autopilot tiktok conectar)")
    out, cursor = [], None
    while len(out) < maximo:
        cuerpo = {"max_count": min(20, maximo - len(out))}
        if cursor:
            cuerpo["cursor"] = cursor
        d = _post(f"/video/list/?fields={CAMPOS_VIDEO}", cuerpo)
        out += d.get("videos", [])
        if not d.get("has_more"):
            break
        cursor = d.get("cursor")
    return out


def perfil() -> dict | None:
    """Seguidores, me gusta y nº de vídeos de la cuenta (permiso user.info.stats). None si no hay permiso."""
    if not (conectado() and "user.info.stats" in (conf().get("scope") or "")):
        return None
    r = requests.get(f"{API}/user/info/?fields=follower_count,following_count,likes_count,video_count",
                     headers={"Authorization": f"Bearer {_acceso()}"}, timeout=60).json()
    if (r.get("error") or {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok /user/info/: {r['error'].get('code')} · {r['error'].get('message')}")
    return (r.get("data") or {}).get("user") or {}
