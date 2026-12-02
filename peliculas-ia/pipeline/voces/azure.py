#!/usr/bin/env python3
"""Voces con Azure AI Speech (plan gratuito F0, región France Central).
La clave la pone el proxy del entorno; aquí va un marcador. Lee planos.json → audio/plano_NN_K.wav
Uso: python3 azure.py <carpeta_produccion>"""
import json, subprocess, sys, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape
URL = "https://francecentral.tts.speech.microsoft.com/cognitiveservices/v1"
prod = Path(sys.argv[1]); datos = json.loads((prod / "planos.json").read_text())
(prod / "audio").mkdir(exist_ok=True)
for pl in datos["planos"]:
    for i, l in enumerate(pl.get("audio", []), 1):
        v = datos["personajes"][l["quien"]]["voz"]
        texto = escape(l["texto"])
        if v.get("velocidad"):
            texto = f"<prosody rate='{v['velocidad']}'>{texto}</prosody>"
        if v.get("estilo"):
            texto = f"<mstts:express-as style='{l.get('estilo', v['estilo'])}'>{texto}</mstts:express-as>"
        ssml = (f"<speak version='1.0' xmlns:mstts='https://www.w3.org/2001/mstts' xml:lang='{v['idioma']}'>"
                f"<voice name='{v['nombre']}'>{texto}</voice></speak>")
        req = urllib.request.Request(URL, data=ssml.encode(), headers={
            "Ocp-Apim-Subscription-Key": "proxy-injected", "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "neido"})
        out = prod / "audio" / f"plano_{pl['n']:02d}_{i}.wav"
        out.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                 capture_output=True, text=True).stdout)
        print(f"plano {pl['n']} línea {i} ({l['quien']}): {d:.1f} s")
