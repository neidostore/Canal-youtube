"""Servicio local de Windows: candados, red, reintentos, copias de seguridad y estado.

Lo usan las tareas del Programador de tareas de Windows (ciclo cada 2 h, distribución cada 10 min), que no dependen de
que Claude Code esté abierto. Todo es local y gratuito: Python, SQLite y el Programador de tareas.

- Candados con el PID dentro: si el proceso que lo creó ya no existe (corte de luz, reinicio), el candado se ignora.
- Red: antes de trabajar se comprueba Internet; si no hay, se espera con pausas crecientes (15 s, 30 s, 60 s…).
- Copia diaria de la base de datos con la API de copia de SQLite (segura aunque la base esté en uso). Se guardan 14.
- Estado de cada ejecución en `ajustes` («servicio_<orden>»): si falla 3 veces seguidas se avisa por Telegram (una vez),
  y se vuelve a avisar cuando se recupera.
"""
from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
import time
import traceback
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .nucleo import DB_RUTA, PRIVADO, ahora, ajuste, db

COPIAS = PRIVADO / "copias"
HOSTS = (("api.telegram.org", 443), ("www.googleapis.com", 443), ("open.tiktokapis.com", 443))
TAREAS_WINDOWS = ("ShockMental-Autopilot-Ciclo", "ShockMental-Autopilot-Distribuir")
LOGS = (PRIVADO / "ciclo.log", PRIVADO / "distribuir.log")


# ---------- candados ----------
def _vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":   # sin lanzar procesos: se pregunta a Windows si ese PID sigue activo
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        codigo = ctypes.c_ulong()
        try:
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259   # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class Ocupado(Exception):
    pass


@contextmanager
def candado(nombre: str, max_horas: float = 2.0):
    """Impide dos procesos a la vez con el mismo nombre. Un candado viejo o de un proceso muerto no bloquea."""
    ruta = PRIVADO / f"{nombre}.lock"
    if ruta.exists():
        try:
            pid = int(ruta.read_text().strip() or 0)
        except ValueError:
            pid = 0
        joven = time.time() - ruta.stat().st_mtime < max_horas * 3600
        if joven and _vivo(pid) and pid != os.getpid():
            raise Ocupado(f"«{nombre}» ya está en marcha (proceso {pid})")
    ruta.write_text(str(os.getpid()))
    try:
        yield
    finally:
        ruta.unlink(missing_ok=True)


# ---------- red ----------
def hay_red(timeout: float = 5) -> bool:
    for host, puerto in HOSTS:
        try:
            with socket.create_connection((host, puerto), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def esperar_red(pausas=(15, 30, 60, 120), dormir=time.sleep) -> bool:
    """True si hay Internet (ya o tras esperar). Pausas crecientes; en total ~4 min con las de por defecto."""
    if hay_red():
        return True
    for p in pausas:
        dormir(p)
        if hay_red():
            return True
    return False


# ---------- copias de seguridad ----------
def copia_bd(con=None, conservar: int = 14, forzar: bool = False) -> Path | None:
    """Una copia al día de autopilot.db en ~/.canales-youtube/copias (fuera del repositorio). Borra las de más de `conservar`."""
    COPIAS.mkdir(exist_ok=True)
    destino = COPIAS / f"autopilot-{datetime.now().strftime('%Y-%m-%d')}.db"
    if destino.exists() and not forzar:
        return None
    origen = sqlite3.connect(DB_RUTA)
    try:
        copia = sqlite3.connect(destino)
        with copia:
            origen.backup(copia)
        copia.close()
    finally:
        origen.close()
    for viejo in sorted(COPIAS.glob("autopilot-*.db"))[:-conservar]:
        viejo.unlink(missing_ok=True)
    return destino


def recortar_logs(max_mb: float = 5):
    """Si un log pasa de `max_mb`, se guarda la mitad final (los logs no llevan secretos: los tokens no se imprimen)."""
    for f in LOGS:
        if f.exists() and f.stat().st_size > max_mb * 1024 * 1024:
            datos = f.read_bytes()
            f.write_bytes(datos[len(datos) // 2:])


# ---------- ejecución supervisada ----------
def ejecutar(orden: str, trabajo, avisar=None, necesita_red: bool = True, max_horas: float = 2.0) -> str:
    """Ejecuta `trabajo(con)` con candado, red y registro. Devuelve «ok», «ocupado», «sin_red» o «error»."""
    try:
        with candado(orden, max_horas):
            if necesita_red and not esperar_red():
                _registrar(orden, False, "sin conexión a Internet", avisar)
                print(f"{ahora()} sin Internet: «{orden}» se reintentará en la próxima ejecución")
                return "sin_red"
            try:
                with db() as con:
                    trabajo(con)
                _registrar(orden, True, None, avisar)
                return "ok"
            except Exception as e:
                from .nucleo import sin_secretos
                print(sin_secretos(traceback.format_exc()))   # el log nunca lleva tokens
                _registrar(orden, False, sin_secretos(f"{type(e).__name__}: {e}")[:400], avisar)
                return "error"
    except Ocupado as e:
        print(f"{ahora()} {e}; no hago nada")
        return "ocupado"


def _registrar(orden: str, ok: bool, error: str | None, avisar=None):
    with db() as con:
        prev = ajuste(con, f"servicio_{orden}") or {}
        fallos = 0 if ok else prev.get("fallos_seguidos", 0) + 1
        est = {"ultima": ahora(), "ok": ok, "error": error, "fallos_seguidos": fallos,
               "ultimo_ok": ahora() if ok else prev.get("ultimo_ok"), "avisado": prev.get("avisado", False) and not ok}
        texto = None
        if fallos >= 3 and not est["avisado"]:
            texto = (f"⚠️ El servicio «{orden}» ha fallado {fallos} veces seguidas.\nÚltimo error: {error}\n"
                     "Los vídeos y aprobaciones están a salvo: se reintentará solo. Si sigue, escribe /panel o avísame.")
            est["avisado"] = True
        elif ok and prev.get("avisado"):
            texto = f"✅ El servicio «{orden}» vuelve a funcionar."
        ajuste(con, f"servicio_{orden}", est)
    if texto and avisar:
        avisar(texto)   # si no hay red, no llega; se volverá a intentar al recuperarse


def mantenimiento(con):
    """Copia diaria de la base y recorte de logs (una vez al día, dentro del ciclo)."""
    hoy = datetime.now().date().isoformat()
    if ajuste(con, "mantenimiento") == hoy:
        return
    con.commit()
    copia_bd()
    recortar_logs()
    ajuste(con, "mantenimiento", hoy)


# ---------- estado ----------
def _tareas_windows() -> dict:
    out = {}
    for n in TAREAS_WINDOWS:
        ps = (f"$i = Get-ScheduledTaskInfo -TaskName '{n}' -ErrorAction SilentlyContinue; $t = Get-ScheduledTask -TaskName '{n}' "
              "-ErrorAction SilentlyContinue; if ($t) { @{estado=[string]$t.State; ultima=[string]$i.LastRunTime; "
              "resultado=$i.LastTaskResult; siguiente=[string]$i.NextRunTime; recupera=$t.Settings.StartWhenAvailable} | ConvertTo-Json }")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30)
            out[n] = json.loads(r.stdout) if r.stdout.strip() else {"estado": "NO EXISTE"}
        except Exception as e:
            out[n] = {"estado": f"no se pudo consultar ({e})"}
    return out


def estado(con) -> str:
    """Resumen para `python -m autopilot estado`: tareas de Windows, red, conexiones, colas, publicaciones, copias."""
    from . import tiktok as TT
    from .nucleo import config
    L = ["SHOCK MENTAL · estado del servicio", f"Ahora: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ""]
    L.append("Tareas de Windows:")
    for n, t in _tareas_windows().items():
        res = t.get("resultado")
        L.append(f"  • {n}: {t.get('estado')} · última {t.get('ultima', '-')} (resultado {res}{' = OK' if res == 0 else ''}) · "
                 f"siguiente {t.get('siguiente', '-')}" + ("" if t.get("recupera") else " · ⚠️ no recupera ejecuciones perdidas"))
    for orden in ("ciclo", "distribuir"):
        s = ajuste(con, f"servicio_{orden}") or {}
        if s:
            L.append(f"  • {orden}: {'✅' if s.get('ok') else '❌'} {s.get('ultima', '')[:16]}"
                     + (f" · {s['fallos_seguidos']} fallos seguidos · {s.get('error')}" if not s.get("ok") else ""))
    for nombre in ("ciclo", "distribuir"):
        lk = PRIVADO / f"{nombre}.lock"
        if lk.exists():
            L.append(f"  • en marcha ahora: {nombre} (desde {datetime.fromtimestamp(lk.stat().st_mtime).strftime('%H:%M')})")
    L += ["", f"Internet: {'✅' if hay_red() else '❌ sin conexión'}"]
    tk = TT.conf()
    exp = tk.get("refresh_expira")
    L.append(f"TikTok: {'✅ conectado' if TT.conectado() else '❌ sin conectar'} · modo {tk.get('modo', 'inbox')} · cuenta "
             f"{tk.get('cuenta') or '-'}" + (f" · autorización hasta {datetime.fromtimestamp(exp).strftime('%d/%m/%Y')}" if exp else ""))
    L.append(f"Modo del sistema: {config()['general']['modo']}")
    L += ["", "Vídeos por estado: " + ", ".join(f"{e} {n}" for e, n in con.execute(
        "SELECT estado, COUNT(*) FROM videos WHERE estado NOT IN ('publicado','rechazado') GROUP BY estado"))]
    pub = con.execute("SELECT plataforma, estado, COUNT(*) FROM publicaciones WHERE actualizado >= ? GROUP BY plataforma, estado",
                      ((datetime.now(timezone.utc) - timedelta(days=14)).isoformat(),)).fetchall()
    L.append("Publicaciones (14 días): " + (", ".join(f"{p} {e} {n}" for p, e, n in pub) or "ninguna"))
    fall = con.execute("SELECT video_id, plataforma, error FROM publicaciones WHERE estado IN ('fallido','reintentar')").fetchall()
    for v, p, e in fall:
        L.append(f"  ⚠️ {p} {v}: {(e or '')[:90]}")
    t_pend = con.execute("SELECT COUNT(*) FROM tareas WHERE estado='pendiente'").fetchone()[0]
    t_fall = con.execute("SELECT COUNT(*) FROM tareas WHERE estado='fallida' AND actualizada >= ?",
                         ((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),)).fetchone()[0]
    L.append(f"Tareas del cerebro: {t_pend} pendientes · {t_fall} fallidas en 24 h")
    copias = sorted(COPIAS.glob("autopilot-*.db")) if COPIAS.exists() else []
    L.append(f"Copias de la base de datos: {len(copias)}" + (f" · última {copias[-1].name}" if copias else " · ⚠️ ninguna"))
    errores = con.execute("SELECT fecha, agente, mensaje FROM registro WHERE nivel='error' ORDER BY id DESC LIMIT 3").fetchall()
    if errores:
        L += ["", "Últimos errores:"] + [f"  {f[:16]} {a}: {(m or '')[:100]}" for f, a, m in errores]
    return "\n".join(L)
