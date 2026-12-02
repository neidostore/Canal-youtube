"""Avisos al propietario. Fase 1: consola/archivo. Fase 2: Telegram (mismos métodos)."""
import json, time

BOTONES = {"aprobar": ["APROBAR", "RECHAZAR", "SOLICITAR CAMBIOS", "VER RESULTADO"],
           "publicar": ["PUBLICAR", "RECHAZAR", "SOLICITAR CAMBIOS", "VER RESULTADO"],
           "gasto": ["APROBAR", "RECHAZAR"]}

class Notificador:
    def __init__(self, archivo=None):
        self.enviados = []; self.archivo = archivo
    def enviar(self, tipo, texto, proyecto=None, decision=None, puerta=None):
        m = {"fecha": time.time(), "tipo": tipo, "texto": texto, "proyecto": proyecto,
             "decision": decision, "botones": BOTONES.get(puerta, [])}
        self.enviados.append(m)
        if self.archivo:
            with open(self.archivo, "a", encoding="utf-8") as f:
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
        return m
