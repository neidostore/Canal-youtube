"""Música original de reality tropical para Frutero Island (sin derechos de terceros).
Ritmo latino tipo dembow a 96 BPM, acordes menores con pad cálido, steel drums y bajo sintetizado.
Secciones: normal → tensión (cuerdas en trémolo y pulso grave) → golpe final (stinger) antes del negro.
Uso: python reality_tropical.py salida.mid duracion_total [inicio_tension] [inicio_final]"""
import sys
import mido

sal, TOTAL = sys.argv[1], float(sys.argv[2])
TENSION = float(sys.argv[3]) if len(sys.argv) > 3 else TOTAL * 0.75
FINAL = float(sys.argv[4]) if len(sys.argv) > 4 else TOTAL - 3
BPM = 96; SPB = 60 / BPM; TPB = 480
ev = []


def nota(t, dur, ch, n, v=80):
    ev.append((t, ch, "on", n, v)); ev.append((t + dur, ch, "off", n, 0))


# Am - F - C - G  (cada acorde, un compás de 4 tiempos)
progr = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
graves = [45, 41, 48, 43]
# melodía de steel drum (2 compases que se repiten con variación)
mel = [(0, 76, .5), (.75, 74, .25), (1, 72, .5), (1.5, 74, .5), (2.5, 76, .5), (3, 79, 1),
       (4, 77, .5), (4.75, 76, .25), (5, 74, .5), (5.5, 72, .5), (6.5, 71, .5), (7, 72, 1)]
COMPAS = 4 * SPB
c = 0
while c * COMPAS < TENSION - 0.01:
    t0 = c * COMPAS; ac = progr[c % 4]
    for b in range(4):                                     # dembow: bombo en cada tiempo
        tb = t0 + b * SPB
        nota(tb, .1, 9, 36, 100)
        nota(tb + .75 * SPB, .1, 9, 38, 70)                # caja en la "a" del tiempo
        if b % 2: nota(tb + .5 * SPB, .1, 9, 38, 85)       # y en el "y" de 2 y 4
        nota(tb + .5 * SPB, .05, 9, 42, 50)                # charles
    for b in (0, 1.5, 2, 3.5):                             # bajo sintetizado sincopado
        nota(t0 + b * SPB, .35 * SPB, 2, graves[c % 4], 90)
    [nota(t0, COMPAS * .95, 1, n, 45) for n in ac]         # pad cálido
    if c >= 2:                                             # la melodía entra tras 2 compases
        for (b, n, d) in mel:
            tb = t0 + (b - (4 if c % 2 else 0)) * SPB
            if t0 <= tb < t0 + COMPAS:
                nota(tb, d * SPB * .9, 0, n, 72)
    c += 1
# tensión: cuerdas en trémolo que suben, bombo como latido, sin melodía
t = TENSION; k = 0
while t < FINAL - 0.05:
    n = 45 + (k // 16)
    nota(t, SPB / 4 * .9, 3, n, 55 + min(45, k)); nota(t, SPB / 4 * .9, 3, n + 3, 50 + min(45, k))
    if k % 8 == 0: nota(t, .15, 9, 36, 110)
    if k % 8 == 3: nota(t, .15, 9, 36, 80)
    if k % 16 == 0: nota(t, SPB * 4, 1, n - 12, 60)
    t += SPB / 4; k += 1
# golpe final: timbal + acorde grave + platillo
nota(FINAL, 2.5, 9, 49, 120); nota(FINAL, .4, 9, 47, 127); nota(FINAL, .4, 9, 36, 127)
for n in (33, 45, 48, 52): nota(FINAL, 2.8, 3, n, 110)

progs = {0: 114, 1: 89, 2: 38, 3: 44}   # steel drums, pad cálido, bajo synth, cuerdas trémolo
mid = mido.MidiFile(ticks_per_beat=TPB); tr = mido.MidiTrack(); mid.tracks.append(tr)
tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM)))
for ch, pg in progs.items():
    tr.append(mido.Message("program_change", channel=ch, program=pg, time=0))
ult = 0
for s, ch, tp, n, v in sorted(ev, key=lambda e: (e[0], e[2] == "on")):
    tk = int(round(s / SPB * TPB)); d = max(0, tk - ult); ult += d
    tr.append(mido.Message("note_on" if tp == "on" else "note_off", channel=ch, note=n, velocity=v, time=d))
mid.save(sal); print("duración", round(TOTAL, 1), "s")
