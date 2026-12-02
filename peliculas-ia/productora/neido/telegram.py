"""Fase 2: avisos y decisiones por el bot de Telegram (@NeidoStudioRevisionBot, Cloudflare Worker).
La clave del bot la añade el proxy de la sesión; en otro equipo se pone en la variable NEIDO_BOT_CLAVE."""
import json, os, urllib.request
from .notificador import Notificador

URL = os.environ.get("NEIDO_BOT_URL", "https://neido-bot.neidostore.workers.dev").rstrip("/")
CLAVE = os.environ.get("NEIDO_BOT_CLAVE", "proxy-injected")

def peticion(ruta, datos=None):
    req = urllib.request.Request(f"{URL}/api/{ruta}", method="POST" if datos is not None else "GET",
                                 data=json.dumps(datos).encode() if datos is not None else None,
                                 headers={"Authorization": f"Bearer {CLAVE}", "Content-Type": "application/json",
                                          "User-Agent": "neido-productora/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")

class TelegramNotificador(Notificador):
    def __init__(self, archivo=None, instancia="0"):
        super().__init__(archivo); self.instancia = instancia
    def enviar(self, tipo, texto, proyecto=None, decision=None, puerta=None):
        m = super().enviar(tipo, texto, proyecto, decision, puerta)
        try:
            if decision is not None and puerta:
                peticion("decision", {"id": f"{self.instancia}-{decision}", "proyecto": proyecto, "tipo": puerta, "titulo": texto,
                                      "texto": m.get("detalle", ""), "enlace": m.get("enlace")})
            else:
                peticion("mensaje", {"texto": texto})
        except Exception as e:                     # sin conexión: queda en el archivo y se reintenta en la próxima pasada
            m["error_envio"] = str(e)
        return m

def sincronizar(orquestador):
    """Recoge lo que el propietario pulsó en Telegram y se lo pasa al CEO. Devuelve cuántas decisiones aplicó."""
    pendientes = peticion("decisiones").get("decisiones", [])
    aplicadas = []
    for d in pendientes:
        inst, _, num = str(d["id"]).partition("-")
        if inst != orquestador.bd.instancia:       # es de otra instalación: no es nuestra
            continue
        try:
            orquestador.decidir(int(num), d["respuesta"], d.get("comentario") or ("(audio)" if d.get("voz_file_id") else ""))
            aplicadas.append(d["id"])
        except ValueError as e:                   # ya respondida o no válida: se marca igualmente para no repetirla
            orquestador.bd.log("CEO", f"Decisión {d['id']} de Telegram ignorada: {e}", d.get("proyecto"), "aviso")
            aplicadas.append(d["id"])
    if aplicadas:
        peticion("decisiones/recogidas", {"ids": aplicadas})
    return len(aplicadas)
