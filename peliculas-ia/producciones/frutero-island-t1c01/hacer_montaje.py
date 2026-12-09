"""Genera montaje.json del capítulo T1C1 «Llegan las frutas» (guion v4) a partir de los audios."""
import json, subprocess
from pathlib import Path
AQUI = Path(__file__).resolve().parent
P = {p["n"]: p for p in json.load(open(AQUI / "planos.json"))["planos"]}


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(AQUI / f)]))


tramos = []


def voz(n, k, img, enc, extra=None, pausa=0.15):
    f = f"audio/plano_{n:02d}_{k}.wav"
    t = {"plano": n, "img": img, "encuadre": enc, "voz": f, "voz_en": 0.15,
         "texto": P[n]["audio"][k - 1]["texto"], "dura": round(dur(f) + 0.15 + pausa, 2)}
    t.update(extra or {}); tramos.append(t)


def mudo(n, img, enc, d, extra=None):
    t = {"plano": n, "img": img, "encuadre": enc, "dura": d}; t.update(extra or {}); tramos.append(t)


def caja(texto, desde=0.1, hasta=99, y=330, estilo="Caja"):
    return {"estilo": estilo, "texto": texto, "pos": [540, y], "desde": desde, "hasta": hasta}


I = "imagenes/"
# 1 avance
mudo(1, I + "t01_hamaca.png", [0.5, 0.45, 1.0, 1.15], 2.6, {"graficos": [caja("ESTA TEMPORADA…", y=300)]})
# 2 Paco grita
voz(2, 1, I + "t02_paco_grito.png", [0.5, 0.45, 1.3, 1.05], pausa=0.5)
# 3 logo
mudo(3, I + "t03_pina_muelle.png", [0.5, 0.6, 1.0, 1.08], 0.3)
voz(3, 1, I + "t03_pina_muelle.png", [0.5, 0.6, 1.08, 1.15], {"graficos": [
    {"estilo": "Logo", "texto": "FRUTERO\\NISLAND", "pos": [540, 520], "desde": 0, "fx": "\\fad(100,200)\\t(0,250,\\fscx115\\fscy115)\\t(250,450,\\fscx100\\fscy100)"}]}, pausa=1.0)
# 4 Piña se presenta
voz(4, 1, I + "t04_pina_dedos.png", [0.5, 0.35, 1.05, 1.2], {"graficos": [caja("LA PIÑA · presentadora", y=330)]})
voz(4, 2, I + "p01_pina.png", [0.5, 0.3, 1.2, 1.35])
# 5 reglas
voz(5, 1, I + "p09_pina_gala.png", [0.5, 0.35, 1.1, 1.25], {"graficos": [caja("3 PAREJAS · 21 DÍAS\\N2 TENTADORES", y=330)]})
voz(5, 2, I + "p09_pina_gala.png", [0.5, 0.25, 1.4, 1.55], {"graficos": [caja("CESTA DE ORO", y=330)]})
voz(5, 3, I + "s02_pina_muelle.png", [0.5, 0.3, 1.25, 1.1])
# 6-9 concursantes
voz(6, 1, I + "t05_paco_fresi.png", [0.4, 0.5, 1.0, 1.15], {"graficos": [caja("PAREJA 1 · PACO Y FRESI", y=300)]})
voz(6, 2, I + "t05_paco_fresi.png", [0.65, 0.4, 1.3, 1.45])
voz(7, 1, I + "t06_coco_sandi.png", [0.35, 0.45, 1.25, 1.35], {"graficos": [caja("PAREJA 2 · COCO Y SANDI", y=300)]})
voz(7, 2, I + "t06_coco_sandi.png", [0.7, 0.45, 1.35, 1.45])
voz(8, 1, I + "t07_limon_lima.png", [0.5, 0.45, 1.0, 1.08], {"voz_off": True, "graficos": [caja("PAREJA 3\\NDON LIMÓN Y DOÑA LIMA", y=300)]})
voz(8, 2, I + "t07_limon_lima.png", [0.33, 0.4, 1.3, 1.4])
voz(8, 3, I + "t07_limon_lima.png", [0.7, 0.4, 1.35, 1.45])
voz(9, 1, I + "t08_mango_papaya.png", [0.4, 0.4, 1.2, 1.3], {"graficos": [{"estilo": "Logo", "texto": "{\\fs120}LOS TENTADORES", "pos": [540, 330], "desde": 0.1}]})
voz(9, 2, I + "t08_mango_papaya.png", [0.62, 0.4, 1.3, 1.4])
# 10 Mango guiña, Fresi se calienta + termómetro
mudo(10, I + "s04a_mango_llega.png", [0.5, 0.35, 1.1, 1.25], 1.4)
voz(10, 1, I + "t09_fresi_calor.png", [0.5, 0.35, 1.1, 1.25], {"graficos": [
    caja("TERMÓMETRO DE MADUREZ\\N{\\c&H00FF00&}VERDE", 0.1, 1.4, y=330),
    caja("TERMÓMETRO DE MADUREZ\\N{\\c&H00C8FF&}EN SU PUNTO", 1.4, 99, y=330)]}, pausa=0.8)
# 11-13
voz(11, 1, I + "t10_paco_fresi.png", [0.4, 0.4, 1.15, 1.25])
voz(11, 2, I + "t10_paco_fresi.png", [0.62, 0.4, 1.3, 1.4])
voz(12, 1, I + "t11_papaya_coco.png", [0.6, 0.4, 1.15, 1.3])
voz(12, 2, I + "t11_papaya_coco.png", [0.4, 0.4, 1.3, 1.4])
voz(13, 1, I + "t12_sandi.png", [0.5, 0.35, 1.0, 1.3], pausa=0.5)
# 14 confesionario
voz(14, 1, I + "t13_paco_confesion.png", [0.5, 0.4, 1.05, 1.15], {"graficos": [caja("CONFESIONARIO", y=300)]}, pausa=0.4)
voz(14, 2, I + "s07b_paco_manchas.png", [0.5, 0.4, 1.2, 1.4], pausa=0.7)
# 15 nota
mudo(15, I + "t14_fresi_nota.png", [0.5, 0.45, 1.0, 1.1], 1.6, {"graficos": [
    {"estilo": "Nota", "texto": "Hamaca. Medianoche.\\N— M", "pos": [540, 1350], "desde": 0.2, "fx": "\\fad(200,0)\\frz3"}]})
voz(15, 1, I + "t14_fresi_nota.png", [0.5, 0.45, 1.1, 1.2], {"voz_off": True, "graficos": [caja("¿VA O NO VA? COMENTA ↓", y=300)]}, pausa=0.6)
# 16 cierre
voz(16, 1, I + "t15_pina_fogata.png", [0.5, 0.4, 1.05, 1.2], {"graficos": [caja("PRÓXIMO CAPÍTULO:\\NEL PRIMER EXPRIMIDOR", 1.0, y=330)]}, pausa=1.2)

# en planos de dos personajes: franja horizontal (0-1 del encuadre) donde está la cara del que habla (para los labios)
CARA = {"audio/plano_06_1.wav": [0, .5], "audio/plano_06_2.wav": [.4, 1], "audio/plano_07_1.wav": [0, .55],
        "audio/plano_07_2.wav": [.4, 1], "audio/plano_08_2.wav": [0, .6], "audio/plano_08_3.wav": [.35, 1],
        "audio/plano_09_1.wav": [0, .45], "audio/plano_09_2.wav": [.42, 1], "audio/plano_11_1.wav": [0, .5],
        "audio/plano_11_2.wav": [.42, 1], "audio/plano_12_1.wav": [0, .42], "audio/plano_12_2.wav": [.36, 1]}
for x in tramos:
    if x.get("voz") in CARA:
        x["cara"] = CARA[x["voz"]]
t = 0; ini = {}
for x in tramos:
    ini.setdefault(x["plano"], t); t += x["dura"]
M = {"tramos": tramos, "final": {"dura": 3.0, "titulo": "CONTINUARÁ…", "sub": "Capítulo 2: El primer Exprimidor"},
     "musica": {"tension": round(ini[13], 2), "final": round(t, 2)}}
json.dump(M, open(AQUI / "montaje.json", "w"), ensure_ascii=False, indent=1)
print("duración", round(t + 3, 1), "s", M["musica"])
