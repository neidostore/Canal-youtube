#!/usr/bin/env python3
"""Montaje vertical (Shorts, 1080x1920) estilo frutinovela, con planos cortos de 1-3 s.

Lee <prod>/montaje.json:
  {"tramos": [ {"plano": 1, "img": "imagenes/p01_pina.png", "dura": 3.2,
                "encuadre": [cx, cy, zoom_ini, zoom_fin],   # centro (0-1) y zoom 1=imagen entera
                "voz": "audio/plano_01_1.wav", "voz_en": 0.3, "texto": "...",   # opcional
                "rotulo": "EPISODIO 1", "nombre": "FRESI", "negro": true}, ...],
   "final": {"titulo": "CONTINUARÁ…", "sub": "¿Quién crees que se va?"}}
Si existe <prod>/clips/tramo_NN.mp4 (NN = número de tramo, labios de MuseTalk ya encuadrados), se usa para ese tramo.
Si existe <prod>/clips/plano_NN.mp4 (vídeo con labios), sustituye a la imagen de ese plano:
cada tramo del plano usa el trozo del vídeo que le corresponde (mismo encuadre, sin movimiento).
Música original: pipeline/musica/reality_tropical.py (sin derechos de terceros), renderizada con fluidsynth.
Uso: python3 montar_vertical.py <carpeta_produccion>   →  <prod>/salida/episodio.mp4
"""
import json, subprocess, sys, shutil, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import subtitulos

W, H, FPS = 1080, 1920, 25
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"


def ff(*a):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg falló: " + r.stderr[-1500:])


def tramo_video(t, prod, tmp, i, desde_plano):
    out = tmp / f"t{i:02d}.mp4"
    d = float(t["dura"]); n = round(d * FPS)
    if t.get("negro"):
        ff("-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={FPS}:d={d}", "-pix_fmt", "yuv420p", out)
        return out
    cx, cy, z0, z1 = t.get("encuadre", [0.5, 0.5, 1.0, 1.06])
    labios = prod / "clips" / f"tramo_{i:02d}.mp4"
    mov = prod / "mov" / f"tramo_{i:02d}.mp4"
    if not labios.exists() and mov.exists():   # movimiento sin labios (tramo sin voz o voz en off): ya viene a su medida
        ff("-i", mov, "-vf", f"fps={FPS},tpad=stop_mode=clone:stop_duration={d},trim=duration={d},setsar=1",
           "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", out)
        return out
    if labios.exists() and mov.exists():   # movimiento + labios: ya viene a su medida
        ff("-i", labios, "-vf", f"fps={FPS},tpad=stop_mode=clone:stop_duration={d},trim=duration={d},setsar=1",
           "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", out)
        return out
    if labios.exists():   # labios (MuseTalk) ya encuadrados: imagen fija hasta que empieza la voz, y fija al acabar
        ve = t.get("voz_en", 0.3)
        ff("-i", labios, "-vf", f"fps={FPS},tpad=start_mode=clone:start_duration={ve}:stop_mode=clone:stop_duration={d},"
           f"trim=duration={d},setsar=1", "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", out)
        return out
    clip = prod / "clips" / f"plano_{t['plano']:02d}.mp4"
    if clip.exists():   # vídeo con labios: encuadre fijo (zoom medio), trozo correspondiente
        z = (z0 + z1) / 2
        cw, ch = f"iw/{z}", f"ih/{z}"
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"crop={cw}:{ch}:'min(max(0,iw*{cx}-{cw}/2),iw-{cw})':'min(max(0,ih*{cy}-{ch}/2),ih-{ch})',"
              f"scale={W}:{H},fps={FPS},tpad=stop_mode=clone:stop_duration={d},trim=duration={d},setsar=1")
        ff("-ss", desde_plano, "-i", clip, "-vf", vf, "-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", out)
        return out
    zz = f"({z0}+({z1}-{z0})*on/{n})"
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{zz}':x='min(max(0,iw*{cx}-iw/zoom/2),iw-iw/zoom)':y='min(max(0,ih*{cy}-ih/zoom/2),ih-ih/zoom)'"
          f":d={n}:s={W}x{H}:fps={FPS},setsar=1")
    ff("-loop", "1", "-i", prod / t["img"], "-vf", vf, "-frames:v", n, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", out)
    return out


def main(prod):
    prod = Path(prod).resolve()
    M = json.load(open(prod / "montaje.json"))
    tramos = M["tramos"]
    sal = prod / "salida"; sal.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    # tiempos
    t0, inicio_plano = 0.0, {}
    for t in tramos:
        t["dura"] = round(float(t["dura"]) * FPS) / FPS
        t["t0"] = t0
        inicio_plano.setdefault(t.get("plano"), t0)
        t0 += float(t["dura"])
    total = t0 + M["final"]["dura"]
    # vídeo
    partes = [tramo_video(t, prod, tmp, i, t["t0"] - inicio_plano.get(t.get("plano"), t["t0"])) for i, t in enumerate(tramos)]
    fin = tmp / "final.mp4"
    ff("-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={FPS}:d={M['final']['dura']}", "-pix_fmt", "yuv420p", fin)
    partes.append(fin)
    (tmp / "lista.txt").write_text("".join(f"file '{p}'\n" for p in partes))
    ff("-f", "concat", "-safe", "0", "-i", tmp / "lista.txt", "-c", "copy", tmp / "mudo.mp4")
    # subtítulos y rótulos
    frases = []
    for t in tramos:
        if t.get("voz"):
            frases.append({"voz": str(prod / t["voz"]), "texto": t["texto"], "inicio": t["t0"] + t.get("voz_en", 0.3)})
        if t.get("rotulo"):
            frases.append({"rotulo": t["rotulo"], "inicio": t["t0"] + 0.1, "dura": min(2.2, t["dura"] - 0.2)})
    a = subtitulos.ass(frases, W, H)
    a = a.replace("[Events]", "Style: Nombre,Inter Display,150,&H0000E5FF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,9,4,2,60,60,330,1\n"
                  "Style: Fin,Inter Display,120,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,7,3,5,60,60,0,1\n"
                  "Style: FinSub,Inter Display,64,&H0000E5FF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1\n"
                  "Style: Logo,Inter Display,170,&H0000D7FF,&H00FFFFFF,&H00005AFF,&H80000000,-1,0,0,0,100,100,4,0,1,12,8,5,40,40,0,1\n"
                  "Style: Caja,Inter Display,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0101010,-1,0,0,0,100,100,1,0,3,14,0,5,40,40,0,1\n"
                  "Style: Nota,DejaVu Serif,70,&H00202020,&H00FFFFFF,&H00C8F0FA,&H00000000,-1,-1,0,0,100,100,0,0,3,26,0,5,60,60,0,1\n\n[Events]")
    extra = []
    for t in tramos:
        if t.get("nombre"):
            extra.append(f"Dialogue: 2,{subtitulos.ts(t['t0'])},{subtitulos.ts(t['t0'] + t['dura'])},Nombre,,0,0,0,,{{\\fad(80,0)}}{t['nombre']}")
        # gráficos libres: {"estilo": "Logo|Caja|Nota|...", "texto": "...", "pos": [x, y], "desde": s, "hasta": s, "fx": "..."}
        for g in t.get("graficos", []):
            a0 = t["t0"] + g.get("desde", 0.1); a1 = t["t0"] + min(g.get("hasta", t["dura"]), t["dura"])
            x, y = g.get("pos", [540, 960])
            extra.append(f"Dialogue: 3,{subtitulos.ts(a0)},{subtitulos.ts(a1)},{g.get('estilo', 'Caja')},,0,0,0,,"
                         f"{{\\pos({x},{y}){g.get('fx', '\\fad(150,100)')}}}{g['texto']}")
    f0 = total - M["final"]["dura"]
    extra.append(f"Dialogue: 2,{subtitulos.ts(f0 + 0.2)},{subtitulos.ts(total)},Fin,,0,0,0,,{{\\fad(300,0)\\pos(540,880)}}{M['final']['titulo']}")
    extra.append(f"Dialogue: 2,{subtitulos.ts(f0 + 1.0)},{subtitulos.ts(total)},FinSub,,0,0,0,,{{\\fad(300,0)\\pos(540,1060)}}{M['final']['sub']}")
    (tmp / "subs.ass").write_text(a + "\n".join(extra) + "\n")
    # música original de reality tropical: normal → tensión → golpe final
    marcas = M["musica"]   # {"tension": s, "final": s}
    subprocess.run([sys.executable, str(AQUI.parent / "musica" / "reality_tropical.py"), str(tmp / "m.mid"),
                    str(total), str(marcas["tension"]), str(marcas["final"])], check=True)
    subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-F", str(tmp / "m.wav"), "-r", "48000", SF2, str(tmp / "m.mid")],
                   check=True, capture_output=True)
    # mezcla: voces en su sitio + música bajita (más baja mientras hablan)
    entradas, filtros, etiquetas = ["-i", tmp / "m.wav"], [], []
    k = 1
    for t in tramos:
        if t.get("voz"):
            ms = int((t["t0"] + t.get("voz_en", 0.3)) * 1000)
            entradas += ["-i", prod / t["voz"]]
            filtros.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},volume=1.6[v{k}]")
            etiquetas.append(f"[v{k}]"); k += 1
    filtros.append(f"{''.join(etiquetas)}amix=inputs={len(etiquetas)}:normalize=0,apad=whole_dur={total}[voces]")
    filtros.append("[voces]asplit[vz][key]")
    filtros.append(f"[0:a]aresample=48000,volume=0.45,apad=whole_dur={total}[mus]")
    filtros.append("[mus][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[musd]")
    filtros.append(f"[vz][musd]amix=inputs=2:normalize=0,atrim=duration={total},alimiter=limit=0.95[a]")
    ff(*entradas, "-filter_complex", ";".join(filtros), "-map", "[a]", "-c:a", "pcm_s16le", tmp / "audio.wav")
    ff("-i", tmp / "mudo.mp4", "-i", tmp / "audio.wav", "-vf", f"ass={tmp / 'subs.ass'}", "-c:v", "libx264", "-crf", "20",
       "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
       sal / "episodio.mp4")
    shutil.copy(tmp / "subs.ass", sal / "episodio.ass")
    shutil.rmtree(tmp)
    print("hecho", sal / "episodio.mp4", round(total, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1])
