"""Música original de comedia para La familia Frutero (sin derechos de terceros).
Alegre (pizzicato + marimba) → tensión cuando baja la mano → trombón triste en el silencio final.
Uso: python comedia_frutas.py salida.mid planos.json"""
import json, sys
import mido

sal, planos = sys.argv[1], json.load(open(sys.argv[2]))["planos"]
t_ini = {}; acu = 0.0
for p in planos:
    t_ini[p["n"]] = acu; acu += float(p["duracion"])
TOTAL = acu; TENSION = t_ini.get(7, TOTAL * 0.75); FINAL = t_ini.get(9, TOTAL - 2.5)
BPM = 128; SPB = 60 / BPM; TPB = 480
mid = mido.MidiFile(ticks_per_beat=TPB)
ev = []  # (segundo, canal, tipo, nota, vel)
def nota(t, dur, ch, n, v=80):
    ev.append((t, ch, "on", n, v)); ev.append((t + dur, ch, "off", n, 0))
progr = [(48, 52, 55), (53, 57, 60), (55, 59, 62), (48, 52, 55)]  # C F G C
mel = [72, 76, 79, 76, 77, 74, 71, 74, 72, 76, 79, 84, 83, 79, 74, 72]
t = 0.0; i = 0
while t < TENSION - 0.01:
    ac = progr[(i // 8) % 4]
    nota(t, SPB * 0.4, 0, ac[0] - 12, 70)                     # bajo pizzicato
    if i % 2: [nota(t, SPB * 0.3, 0, n, 55) for n in ac]       # acorde a contratiempo
    nota(t, SPB * 0.45, 1, mel[i % len(mel)], 62 if i % 4 else 75)  # marimba
    t += SPB; i += 1
# tensión: trémolo grave de cuerdas que sube + timbal
t = TENSION; k = 0
while t < FINAL - 0.05:
    n = 40 + k // 4
    nota(t, SPB / 2 * 0.9, 2, n, 60 + min(40, k * 2)); nota(t, SPB / 2 * 0.9, 2, n + 6, 50 + min(40, k * 2))
    if k % 4 == 0: nota(t, 0.3, 9, 47, 90)
    t += SPB / 2; k += 1
# trombón triste: wah wah wah waaah
for j, (n, d) in enumerate([(58, 0.45), (57, 0.45), (56, 0.45), (55, 1.1)]):
    nota(FINAL + 0.15 + j * 0.5, d, 3, n, 95)
progs = {0: 45, 1: 12, 2: 48, 3: 57}
tr = mido.MidiTrack(); mid.tracks.append(tr)
tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM)))
for ch, pg in progs.items(): tr.append(mido.Message("program_change", channel=ch, program=pg, time=0))
ult = 0
for s, ch, tp, n, v in sorted(ev, key=lambda e: (e[0], e[2] == "on")):
    tk = int(round(s / SPB * TPB)); d = max(0, tk - ult); ult += d
    tr.append(mido.Message("note_on" if tp == "on" else "note_off", channel=ch, note=n, velocity=v, time=d))
mid.save(sal); print("duración", round(TOTAL, 1), "s")
