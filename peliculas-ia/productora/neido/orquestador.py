"""CEO + Director ejecutivo: llevan cada proyecto por los 22 pasos, con puertas del propietario,
reintentos, bloqueo ante fallos y recuperación de trabajos interrumpidos."""
import json, time
from .agentes.base import SinImplementar
from .flujo import POR_NUMERO, ULTIMO

RESPUESTAS = {"aprobar", "rechazar", "cambios", "publicar"}
VOLVER_A = {4: 2, 18: 13, 19: 13}       # "SOLICITAR CAMBIOS" / "RECHAZAR" en la propuesta → nuevas ideas; en el final → reedición

class Orquestador:
    def __init__(self, bd, agentes, notificador, max_intentos=3):
        self.bd, self.ag, self.noti, self.max = bd, agentes, notificador, max_intentos

    # --- proyectos
    def nuevo_proyecto(self, titulo, formato="horizontal", datos=None):
        ahora = time.time()
        pid = self.bd.x("INSERT INTO proyectos(titulo,formato,datos,creado,actualizado) VALUES(?,?,?,?,?)",
                        titulo, formato, json.dumps(datos or {}, ensure_ascii=False), ahora, ahora)
        self.bd.log("CEO", f"Nuevo proyecto «{titulo}» ({formato})", pid)
        return pid

    def proyecto(self, pid):
        return self.bd.q1("SELECT * FROM proyectos WHERE id=?", pid)

    def _estado(self, pid, estado, paso=None):
        if paso is None:
            self.bd.x("UPDATE proyectos SET estado=?, actualizado=? WHERE id=?", estado, time.time(), pid)
        else:
            self.bd.x("UPDATE proyectos SET estado=?, paso=?, actualizado=? WHERE id=?", estado, paso, time.time(), pid)

    # --- recuperación (Responsable de automatización)
    def recuperar(self):
        """Al arrancar: las tareas que quedaron 'en_curso' (corte de luz, cierre…) vuelven a la cola."""
        colgadas = self.bd.q("SELECT id, proyecto, paso FROM tareas WHERE estado='en_curso'")
        for t in colgadas:
            self.bd.x("UPDATE tareas SET estado='pendiente', error='interrumpida; se reanuda' WHERE id=?", t["id"])
            self.bd.log("Responsable de automatización", f"Paso {t['paso']} interrumpido: se reanuda", t["proyecto"], "aviso")
        return len(colgadas)

    # --- decisiones del propietario
    def _decision(self, pid, paso):
        return self.bd.q1("SELECT * FROM decisiones WHERE proyecto=? AND paso=? ORDER BY id DESC LIMIT 1", pid, paso)

    def decidir(self, decision_id, respuesta, comentario=""):
        if respuesta not in RESPUESTAS:
            raise ValueError(f"respuesta no válida: {respuesta}")
        d = self.bd.q1("SELECT * FROM decisiones WHERE id=?", decision_id)
        if d is None or d["respuesta"]:
            raise ValueError("decisión inexistente o ya respondida")
        validas = {"aprobar": {"aprobar", "rechazar", "cambios"}, "publicar": {"publicar", "rechazar", "cambios"},
                   "gasto": {"aprobar", "rechazar"}}[d["tipo"]]
        if respuesta not in validas:
            raise ValueError(f"en una decisión de tipo «{d['tipo']}» solo vale: {', '.join(sorted(validas))}")
        self.bd.x("UPDATE decisiones SET respuesta=?, comentario=?, respondida=? WHERE id=?",
                  respuesta, comentario, time.time(), decision_id)
        self.bd.log("Propietario", f"Paso {d['paso']}: {respuesta.upper()} {comentario}".strip(), d["proyecto"])
        if d["tipo"] == "gasto":
            self.bd.x("UPDATE costes SET estado=? WHERE decision=?", "autorizado" if respuesta == "aprobar" else "denegado", decision_id)
        elif self.proyecto(d["proyecto"])["estado"] == "esperando":
            self._estado(d["proyecto"], "activo")

    # --- gastos (Director financiero): nunca sin autorización
    def solicitar_gasto(self, pid, concepto, importe_eur):
        did = self.bd.x("INSERT INTO decisiones(proyecto,paso,tipo,pregunta,creada) VALUES(?,?,?,?,?)",
                        pid, 0, "gasto", f"{concepto}: {importe_eur:.2f} €", time.time())
        cid = self.bd.x("INSERT INTO costes(proyecto,concepto,importe_eur,decision,fecha) VALUES(?,?,?,?,?)",
                        pid, concepto, importe_eur, did, time.time())
        self.bd.log("Director financiero", f"Solicita autorización de gasto: {concepto} ({importe_eur:.2f} €)", pid, "aviso")
        self.noti.enviar("gasto", f"💶 Gasto propuesto: {concepto} — {importe_eur:.2f} €", pid, did, "gasto")
        return cid

    def gasto_autorizado(self, coste_id):
        c = self.bd.q1("SELECT estado FROM costes WHERE id=?", coste_id)
        return bool(c) and c["estado"] == "autorizado"

    # --- motor
    def avanzar(self, pid, max_pasos=100):
        """Ejecuta pasos hasta terminar, llegar a una puerta del propietario o bloquearse. Devuelve el estado."""
        for _ in range(max_pasos):
            p = self.proyecto(pid)
            if p["estado"] in ("terminado", "cancelado", "bloqueado"):
                return p["estado"]
            paso = p["paso"]
            n, nombre, clave, puerta = POR_NUMERO[paso]
            if puerta:
                d = self._decision(pid, paso)
                if d is None or (d["respuesta"] and self._usada(d)):      # hace falta una decisión nueva
                    did = self.bd.x("INSERT INTO decisiones(proyecto,paso,tipo,pregunta,creada) VALUES(?,?,?,?,?)",
                                    pid, paso, puerta, f"{nombre} · «{p['titulo']}»", time.time())
                    self._estado(pid, "esperando")
                    self.bd.log("CEO", f"Paso {paso} ({nombre}): esperando al propietario", pid)
                    self.noti.enviar("decision", f"🎬 «{p['titulo']}» — {nombre}. Tu decisión.", pid, did, puerta)
                    return "esperando"
                if d["respuesta"] is None:
                    self._estado(pid, "esperando"); return "esperando"
                self._marcar_usada(d)
                r = d["respuesta"]
                if r == puerta:      # "aprobar" abre las puertas de aprobación; solo "publicar" abre la de publicar
                    self._estado(pid, "activo", paso + 1); continue
                if r == "cambios":
                    vuelta = VOLVER_A.get(paso, paso - 1)
                    self.bd.log("CEO", f"Cambios pedidos: se vuelve al paso {vuelta}", pid)
                    self._guardar_comentario(pid, paso, d["comentario"])
                    self._estado(pid, "activo", vuelta); continue
                if r == "rechazar" and paso == 4:
                    self._estado(pid, "activo", VOLVER_A[4]); continue
                self._estado(pid, "cancelado")
                self.noti.enviar("info", f"«{p['titulo']}» cancelado por el propietario.", pid)
                return "cancelado"
            if paso == 20 and not self._publicacion_autorizada(pid):     # doble cerrojo
                self._estado(pid, "bloqueado")
                self.bd.log("CEO", "Intento de publicar sin autorización: bloqueado", pid, "error")
                return "bloqueado"
            if not self._ejecutar(pid, paso, nombre, clave):
                return self.proyecto(pid)["estado"]
            if paso == ULTIMO:
                self._estado(pid, "terminado")
                self.noti.enviar("info", f"✅ «{p['titulo']}» completó los 22 pasos.", pid)
                return "terminado"
            self._estado(pid, "activo", paso + 1)
        return self.proyecto(pid)["estado"]

    def _usada(self, d):
        return bool(self.bd.datos(d["proyecto"]).get("_decisiones_usadas", {}).get(str(d["id"])))
    def _marcar_usada(self, d):
        datos = self.bd.datos(d["proyecto"]); datos.setdefault("_decisiones_usadas", {})[str(d["id"])] = True
        self.bd.guardar_datos(d["proyecto"], datos)
    def _guardar_comentario(self, pid, paso, comentario):
        datos = self.bd.datos(pid); datos.setdefault("cambios_pedidos", []).append({"paso": paso, "comentario": comentario})
        self.bd.guardar_datos(pid, datos)
    def _publicacion_autorizada(self, pid):
        d = self._decision(pid, 19)
        return bool(d) and d["respuesta"] == "publicar"

    def _ejecutar(self, pid, paso, nombre, clave):
        agente = self.ag[clave]
        t = self.bd.q1("SELECT * FROM tareas WHERE proyecto=? AND paso=? AND estado IN ('pendiente','en_curso') ORDER BY id DESC LIMIT 1", pid, paso)
        tid = t["id"] if t else self.bd.x("INSERT INTO tareas(proyecto,paso,agente) VALUES(?,?,?)", pid, paso, agente.nombre)
        intentos = t["intentos"] if t else 0
        while True:
            intentos += 1
            self.bd.x("UPDATE tareas SET estado='en_curso', intentos=?, inicio=? WHERE id=?", intentos, time.time(), tid)
            try:
                salida = agente.ejecutar(pid, paso, self.bd.datos(pid)) or {}
            except SinImplementar as e:
                self.bd.x("UPDATE tareas SET estado='sin_implementar', error=?, fin=? WHERE id=?", str(e), time.time(), tid)
                self._estado(pid, "bloqueado")
                self.bd.log(agente.nombre, str(e), pid, "aviso")
                self.noti.enviar("alerta", f"⏸️ Paso {paso} ({nombre}) sin implementar todavía.", pid)
                return False
            except Exception as e:
                self.bd.x("UPDATE tareas SET error=? WHERE id=?", f"{type(e).__name__}: {e}", tid)
                self.bd.log(agente.nombre, f"Fallo en el paso {paso} (intento {intentos}): {e}", pid, "error")
                if intentos < self.max:
                    continue
                self.bd.x("UPDATE tareas SET estado='fallida', fin=? WHERE id=?", time.time(), tid)
                self._estado(pid, "bloqueado")
                self.noti.enviar("alerta", f"⚠️ Paso {paso} ({nombre}) falló {intentos} veces: {e}", pid)
                return False
            datos = self.bd.datos(pid); datos.update(salida); self.bd.guardar_datos(pid, datos)
            self.bd.x("UPDATE tareas SET estado='hecha', salida=?, fin=? WHERE id=?",
                      json.dumps(salida, ensure_ascii=False), time.time(), tid)
            self.bd.log(agente.nombre, f"Paso {paso} ({nombre}) hecho", pid)
            return True

    def desbloquear(self, pid):
        """Tras arreglar una herramienta: el proyecto sigue desde el paso en que se quedó."""
        self._estado(pid, "activo")
