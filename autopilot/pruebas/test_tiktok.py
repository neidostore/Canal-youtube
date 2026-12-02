"""Pruebas del departamento de TikTok y del servicio local, SIN red y SIN publicar nada:
candados, copias de la base de datos, plan de trozos, comprobaciones del vídeo, duplicados, textos del
TikTok Growth Director (cifras inventadas y hashtags de relleno se rechazan), «Solo TikTok» y distribución
(el envío a TikTok/Telegram está sustituido por una función de prueba).
Ejecutar:  python -m autopilot.pruebas.test_tiktok
"""
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from autopilot import distribucion as D, nucleo, servicio, tiktok as TT, tiktok_director as TD, tiktok_preparar as TP

EJEMPLO = json.loads((Path(__file__).parent / "guion_ejemplo_memes.json").read_text(encoding="utf-8"))
CARPETA = "produccion/auto/zz-prueba-tiktok"


def _video(ruta: Path):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=720x1280:r=30:d=4",
                    "-f", "lavfi", "-i", "sine=f=440:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", str(ruta)], check=True)


def _alta(con, vid, carpeta, hora):
    con.execute("INSERT INTO videos (id, formato, tipo, estado, version, carpeta, guion, titulo, prueba) VALUES (?,?,?,?,?,?,?,?,0)",
                (vid, "short", "ranking", "aprobado", 1, carpeta, json.dumps(EJEMPLO, ensure_ascii=False), EJEMPLO["titulo"]))
    return nucleo.fila(con.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())


def main():
    tmp = Path(tempfile.mkdtemp())
    nucleo.DB_RUTA = tmp / "prueba.db"
    servicio.PRIVADO = tmp
    servicio.COPIAS = tmp / "copias"
    base = nucleo.REPO / CARPETA
    ok = 0
    try:
        # 1) candados: uno de un proceso vivo bloquea; uno de un proceso muerto, no
        (tmp / "x.lock").write_text(str(os.getppid()))
        try:
            with servicio.candado("x"):
                raise AssertionError("debía estar ocupado")
        except servicio.Ocupado:
            ok += 1
        (tmp / "x.lock").write_text("999999")
        with servicio.candado("x"):
            assert (tmp / "x.lock").read_text() == str(os.getpid())
        assert not (tmp / "x.lock").exists(); ok += 1
        # 2) trozos de subida (Media Transfer Guide)
        assert TT.plan_trozos(30 * 2**20) == (30 * 2**20, 1); ok += 1
        assert TT.plan_trozos(100 * 2**20) == (10 * 2**20, 10); ok += 1
        # 3) textos del Director: sin cifras inventadas ni hashtags de relleno
        g = EJEMPLO["titulo"]
        assert TD._texto_valido("¿Cuál te sorprendió más?", ["memes", "curiosidades", "shockmental"], "guion", g) == []; ok += 1
        assert any("cifra" in e for e in TD._texto_valido("Vale 123456 euros", ["memes", "shockmental"], "guion", g)); ok += 1
        assert any("relleno" in e for e in TD._texto_valido("¿Lo sabías?", ["fyp", "shockmental"], "guion", g)); ok += 1

        with nucleo.db() as con:
            # 4) copia de seguridad de la base de datos
            copia = servicio.copia_bd(con, forzar=True)
            assert copia and copia.exists(); ok += 1
            # 5) comprobaciones del vídeo y duplicados
            _video(base / "a" / "salida" / "video.mp4")
            shutil.copytree(base / "a", base / "b")   # mismo archivo en otro vídeo
            hora = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:00.000Z")
            va, vb = _alta(con, "zz1", f"{CARPETA}/a", hora), _alta(con, "zz2", f"{CARPETA}/b", hora)
            pa = TP.preparar(con, va)
            assert pa["apto"] == 1, pa["comprobaciones"]; ok += 1
            pb = TP.preparar(con, vb)
            assert pb["apto"] == 0 and "duplicado" in pb["comprobaciones"]; ok += 1
            # 6) el Director guarda un texto válido y rechaza uno con cifras inventadas
            r = TD.procesar(con, nucleo.config(), {"datos": {}}, {"textos": [
                {"video_id": "zz1", "texto": "¿Cuál te sorprendió más?", "hashtags": ["memes", "curiosidades", "shockmental"]},
                {"video_id": "zz2", "texto": "Más de 999999 visitas", "hashtags": ["memes", "shockmental"]}]})
            assert r.startswith("1 textos guardados, 1 rechazados"), r; ok += 1
            assert TP.texto(con, va) == "¿Cuál te sorprendió más? #memes #curiosidades #shockmental"; ok += 1
            # 7) «Solo TikTok»: YouTube omitido, TikTok pendiente
            D.solo_tiktok(con, va, hora)
            D.solo_tiktok(con, vb, hora)
            filas = dict(con.execute("SELECT plataforma, estado FROM publicaciones WHERE video_id='zz1'").fetchall())
            assert filas == {"youtube": "omitido", "tiktok": "pendiente"}, filas; ok += 1
            # 8) distribución (sin red): el apto se manda con el texto del Director; el duplicado se bloquea
            enviados = []
            orig = (TT.conectado, TT.conf, D.enviar_por_telegram)
            TT.conectado, TT.conf = (lambda: True), (lambda: {"modo": "inbox"})
            D.enviar_por_telegram = lambda v, archivo, texto: enviados.append((v["id"], texto))
            avisos = []
            try:
                D._ejecutar(con, avisos.append)
            finally:
                TT.conectado, TT.conf, D.enviar_por_telegram = orig
            assert enviados == [("zz1", "¿Cuál te sorprendió más? #memes #curiosidades #shockmental")], enviados; ok += 1
            est = dict(con.execute("SELECT video_id, estado FROM publicaciones WHERE plataforma='tiktok'").fetchall())
            assert est == {"zz1": "enviado_telegram", "zz2": "bloqueado"}, est; ok += 1
            yt = con.execute("SELECT estado FROM publicaciones WHERE plataforma='youtube' AND video_id='zz1'").fetchone()[0]
            assert yt == "omitido"; ok += 1   # un reintento de TikTok nunca toca YouTube
            # 9) segunda pasada: nada se manda dos veces
            D.enviar_por_telegram = lambda *a: enviados.append(a)
            try:
                D._ejecutar(con, avisos.append)
            finally:
                D.enviar_por_telegram = orig[2]
            assert len(enviados) == 1; ok += 1
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"OK: {ok} comprobaciones superadas")


if __name__ == "__main__":
    main()
