"""Fase 2 sin red: el notificador de Telegram llama a la API correcta y sincronizar aplica las respuestas."""
import tempfile, unittest
from pathlib import Path
from unittest import mock
from neido.db import BD
from neido.agentes.base import crear_agentes
from neido.orquestador import Orquestador
from neido import telegram
from test_nucleo import dobles

class Telegram(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.bd = BD(Path(self.tmp.name) / "t.sqlite")
        self.llamadas = []; self.respuestas = {"decisiones": {"decisiones": []}}
        def falsa(ruta, datos=None):
            self.llamadas.append((ruta, datos)); return self.respuestas.get(ruta, {"ok": True})
        self.p = mock.patch.object(telegram, "peticion", falsa); self.p.start()
        self.o = Orquestador(self.bd, crear_agentes(self.bd, dobles()), telegram.TelegramNotificador(instancia=self.bd.instancia))
    def tearDown(self):
        self.p.stop(); self.bd.c.close(); self.tmp.cleanup()

    def test_decision_va_al_bot_con_su_tipo(self):
        pid = self.o.nuevo_proyecto("Bot"); self.o.avanzar(pid)
        ruta, datos = self.llamadas[-1]
        self.assertEqual(ruta, "decision"); self.assertEqual(datos["tipo"], "aprobar")

    def test_sincronizar_aplica_y_marca(self):
        pid = self.o.nuevo_proyecto("Bot"); self.o.avanzar(pid)
        did = self.llamadas[-1][1]["id"]
        self.assertTrue(did.startswith(self.bd.instancia + "-"))
        self.respuestas["decisiones"] = {"decisiones": [{"id": did, "proyecto": pid, "respuesta": "aprobar"}]}
        self.assertEqual(telegram.sincronizar(self.o), 1)
        self.assertEqual(self.llamadas[-1], ("decisiones/recogidas", {"ids": [did]}))
        self.assertEqual(self.o.avanzar(pid), "esperando")           # siguió hasta el paso 18
        self.assertEqual(self.o.proyecto(pid)["paso"], 18)

    def test_aviso_sin_decision_va_como_mensaje(self):
        self.o.solicitar_gasto(self.o.nuevo_proyecto("Gasto"), "prueba", 1.0)
        self.assertEqual(self.llamadas[-1][0], "decision")
        self.o.noti.enviar("alerta", "hola")
        self.assertEqual(self.llamadas[-1], ("mensaje", {"texto": "hola"}))

if __name__ == "__main__":
    unittest.main()
