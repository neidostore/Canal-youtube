"""Pruebas del núcleo (fase 1). Los agentes de estas pruebas son dobles de prueba: no producen nada real."""
import tempfile, unittest
from pathlib import Path
from neido.db import BD
from neido.agentes.base import Agente, crear_agentes
from neido.agentes.roles import ROLES
from neido.notificador import Notificador
from neido.orquestador import Orquestador

class Eco(Agente):
    """Doble de prueba: anota que pasó por su paso."""
    def ejecutar(self, proyecto, paso, datos):
        return {f"paso_{paso}": self.nombre}

def dobles(fallar=None):
    impl = {}
    for clave in ROLES:
        impl[clave] = type(f"Eco_{clave}", (Eco,), {"clave": clave})
    if fallar:
        impl.update(fallar)
    return impl

class Nucleo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bd = BD(Path(self.tmp.name) / "t.sqlite")
        self.noti = Notificador()
    def tearDown(self):
        self.bd.c.close(); self.tmp.cleanup()
    def orq(self, impl=None):
        return Orquestador(self.bd, crear_agentes(self.bd, impl if impl is not None else dobles()), self.noti)
    def pendiente(self):
        return self.bd.q1("SELECT * FROM decisiones WHERE respuesta IS NULL ORDER BY id DESC")

    def test_hay_22_agentes(self):
        self.assertEqual(len(ROLES), 22)
        self.assertEqual(sorted(r[0] for r in ROLES.values()), list(range(1, 23)))

    def test_flujo_completo_con_puertas(self):
        o = self.orq(); pid = o.nuevo_proyecto("Prueba")
        self.assertEqual(o.avanzar(pid), "esperando")                     # paso 4: propuestas
        self.assertEqual(o.proyecto(pid)["paso"], 4)
        o.decidir(self.pendiente()["id"], "aprobar")
        self.assertEqual(o.avanzar(pid), "esperando")                     # paso 18: resultado final
        self.assertEqual(o.proyecto(pid)["paso"], 18)
        o.decidir(self.pendiente()["id"], "aprobar")
        self.assertEqual(o.avanzar(pid), "esperando")                     # paso 19: autorización de publicar
        with self.assertRaises(ValueError):                               # "aprobar" no basta para publicar
            o.decidir(self.pendiente()["id"], "aprobar")
        o.decidir(self.pendiente()["id"], "publicar")
        self.assertEqual(o.avanzar(pid), "terminado")
        datos = self.bd.datos(pid)
        for paso in [1, 2, 3, 5, 9, 13, 20, 22]:
            self.assertIn(f"paso_{paso}", datos)
        self.assertTrue(any(m["botones"][:1] == ["PUBLICAR"] for m in self.noti.enviados))

    def test_no_publica_sin_autorizacion(self):
        o = self.orq(); pid = o.nuevo_proyecto("Sin permiso")
        self.bd.x("UPDATE proyectos SET paso=20 WHERE id=?", pid)         # alguien intenta saltarse la puerta
        self.assertEqual(o.avanzar(pid), "bloqueado")
        self.assertNotIn("paso_20", self.bd.datos(pid))

    def test_cambios_vuelve_a_editar(self):
        o = self.orq(); pid = o.nuevo_proyecto("Cambios")
        o.avanzar(pid); o.decidir(self.pendiente()["id"], "aprobar"); o.avanzar(pid)
        o.decidir(self.pendiente()["id"], "cambios", "más corto")
        self.assertEqual(o.avanzar(pid), "esperando")                     # reedita (13→17) y vuelve a preguntar en 18
        self.assertEqual(o.proyecto(pid)["paso"], 18)
        self.assertEqual(self.bd.datos(pid)["cambios_pedidos"][0]["comentario"], "más corto")

    def test_rechazar_propuesta_pide_ideas_nuevas(self):
        o = self.orq(); pid = o.nuevo_proyecto("Rechazo")
        o.avanzar(pid); o.decidir(self.pendiente()["id"], "rechazar")
        self.assertEqual(o.avanzar(pid), "esperando")
        self.assertEqual(o.proyecto(pid)["paso"], 4)
        self.assertEqual(self.bd.q1("SELECT COUNT(*) n FROM decisiones WHERE paso=4")["n"], 2)

    def test_reintentos_y_alerta(self):
        class Rompe(Agente):
            clave = "guionista"; veces = 0
            def ejecutar(self, proyecto, paso, datos):
                Rompe.veces += 1
                raise RuntimeError("se cayó la herramienta")
        o = self.orq(dobles({"guionista": Rompe})); pid = o.nuevo_proyecto("Fallo")
        o.avanzar(pid); o.decidir(self.pendiente()["id"], "aprobar")
        self.assertEqual(o.avanzar(pid), "bloqueado")
        self.assertEqual(Rompe.veces, 3)
        self.assertTrue(any(m["tipo"] == "alerta" for m in self.noti.enviados))

    def test_sin_implementar_lo_dice(self):
        o = self.orq({}); pid = o.nuevo_proyecto("Real")                  # agentes reales, aún sin implementar
        self.assertEqual(o.avanzar(pid), "bloqueado")
        t = self.bd.q1("SELECT * FROM tareas WHERE proyecto=?", pid)
        self.assertEqual(t["estado"], "sin_implementar")

    def test_reanuda_tras_corte(self):
        o = self.orq(); pid = o.nuevo_proyecto("Corte")
        self.bd.x("INSERT INTO tareas(proyecto,paso,agente,estado,intentos) VALUES(?,?,?,?,?)", pid, 1, "x", "en_curso", 1)
        o2 = self.orq()                                                   # "reinicio" del programa
        self.assertEqual(o2.recuperar(), 1)
        self.assertEqual(o2.avanzar(pid), "esperando")
        self.assertEqual(self.bd.q1("SELECT estado FROM tareas WHERE proyecto=? AND paso=1", pid)["estado"], "hecha")

    def test_gasto_necesita_autorizacion(self):
        o = self.orq(); pid = o.nuevo_proyecto("Gasto")
        cid = o.solicitar_gasto(pid, "GPU de pago", 5.0)
        self.assertFalse(o.gasto_autorizado(cid))
        did = self.bd.q1("SELECT decision FROM costes WHERE id=?", cid)["decision"]
        o.decidir(did, "rechazar")
        self.assertFalse(o.gasto_autorizado(cid))
        cid2 = o.solicitar_gasto(pid, "GPU de pago", 5.0)
        o.decidir(self.bd.q1("SELECT decision FROM costes WHERE id=?", cid2)["decision"], "aprobar")
        self.assertTrue(o.gasto_autorizado(cid2))

    def test_registro_de_cada_agente(self):
        o = self.orq(); pid = o.nuevo_proyecto("Registro")
        o.avanzar(pid)
        agentes = {r["agente"] for r in self.bd.q("SELECT agente FROM registro WHERE proyecto=?", pid)}
        self.assertTrue({"Investigador de tendencias", "Director creativo", "CEO"} <= agentes)

if __name__ == "__main__":
    unittest.main()
