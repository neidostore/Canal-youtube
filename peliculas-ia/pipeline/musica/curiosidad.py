"""Música original de fondo para los vídeos «explicado» (sin derechos de terceros).
Ritmo ligero y curioso a 112 BPM: pizzicato + marimba + bajo + percusión suave.
Uso: python curiosidad.py salida.mid duracion_total"""
import sys
import mido

sal, TOTAL = sys.argv[1], float(sys.argv[2])
BPM = 112; SPB = 60 / BPM; TPB = 480
ev = []


def nota(t, dur, ch, n, v=80):
    ev.append((t, ch, "on", n, v)); ev.append((t + dur, ch, "off", n, 0))


progr = [(50, 53, 57), (46, 50, 53), (48, 52, 55), (45, 49, 52)]   # Dm Bb C A
graves = [38, 34, 36, 33]
mel = [(0, 74), (.5, 77), (1, 81), (1.5, 77), (2, 76), (2.5, 74), (3, 73), (3.5, 76),
       (4, 74), (4.5, 69), (5, 70), (5.5, 74), (6, 72), (6.5, 76), (7, 73), (7.5, 69)]
COMPAS = 4 * SPB
c = 0
while c * COMPAS < TOTAL:
    t0 = c * COMPAS; ac = progr[c % 4]
    for b in range(4):
        tb = t0 + b * SPB
        nota(tb, .2 * SPB, 0, ac[b % 3] + 12, 62)                 # pizzicato
        nota(tb + .5 * SPB, .2 * SPB, 0, ac[(b + 1) % 3] + 12, 50)
        nota(tb, .1, 9, 36 if b % 2 == 0 else 39, 55)             # bombo / palmada
        nota(tb + .5 * SPB, .05, 9, 42, 30)
    for b in (0, 2, 2.5):
        nota(t0 + b * SPB, .4 * SPB, 2, graves[c % 4], 75)
    if c >= 1:
        for (b, n) in mel:
            tb = t0 + (b - (4 if c % 2 else 0)) * SPB
            if t0 <= tb < t0 + COMPAS:
                nota(tb, .3 * SPB, 1, n, 58)
    c += 1

mid = mido.MidiFile(ticks_per_beat=TPB); tr = mido.MidiTrack(); mid.tracks.append(tr)
tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM)))
for ch, prog in ((0, 45), (1, 12), (2, 32)):   # pizzicato, marimba, bajo acústico
    tr.append(mido.Message("program_change", channel=ch, program=prog))
ev = [e for e in ev if e[0] < TOTAL]
ev.sort(key=lambda e: (e[0], e[2] == "on"))
ult = 0
for t, ch, tipo, n, v in ev:
    tick = int(round(t / SPB * TPB))
    tr.append(mido.Message("note_on" if tipo == "on" else "note_off", channel=ch, note=n, velocity=v, time=tick - ult))
    ult = tick
mid.save(sal)
