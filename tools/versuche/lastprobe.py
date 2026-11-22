#!/usr/bin/env python3
"""lastprobe.py - synthetischer Speicher-Lastprozess fuer den Nebeneinander-Beweis (22.11.2026, modelle/REGELUNG_NEBENEINANDER_2026-11-22.md).
Belegt Speicher in Schritten und fasst ihn in Runden immer wieder an (jede Seite, wie ein Rechenjob, der sein Feld durchlaeuft).
  lastprobe.py --gb 2 [--rampe-s 10] [--runden 30] [--wachsen-auf GB --wachsen-nach-s S]
Ausgabe je Sekunde: 'T <s> belegt <MiB> runden <n>', am Ende 'FERTIG <s> s runden <n>'. Laufzeit = Mass dafuer, wie stark der Prozess gebremst wurde.
Nur Standardbibliothek; keine echten Pipeline-Jobs."""
import argparse, time, sys

ap = argparse.ArgumentParser(); ap.add_argument("--gb", type=float, required=True); ap.add_argument("--rampe-s", type=float, default=10.0)
ap.add_argument("--runden", type=int, default=30); ap.add_argument("--wachsen-auf", type=float, default=0.0); ap.add_argument("--wachsen-nach-s", type=float, default=0.0)
ap.add_argument("--pause-s", type=float, default=0.0, help="Pause je Runde (Rechenzeit simulieren)")
ap.add_argument("--buchen", action="store_true", help="beim Wachsen die RAM-Buchung des Jobs nachfuehren (tools/ram_buchung.py, wie die Kette je Stufe)")
a = ap.parse_args()
MB = 1 << 20; STUECK = 64 * MB; bloecke = []; t0 = time.time(); runden = 0; letzt = 0.0; gewachsen = False
ZUFALL = __import__("os").urandom(STUECK)   # Zufallsinhalt: zswap/zstd kann ihn nicht verdichten (wie echte Bild-/Punktdaten)


def belegt(): return len(bloecke) * STUECK // MB


def anfassen(b, wert):
    mv = memoryview(b); n = len(range(0, len(b), 4096)); mv[::4096] = bytes([wert]) * n


def melden(f=False):
    global letzt
    if f or time.time() - letzt >= 1: print(f"T {time.time() - t0:.1f} belegt {belegt()} runden {runden}", flush=True); letzt = time.time()


def bis(gb, rampe):
    ziel = int(gb * 1024 * MB // STUECK); schritte = max(1, ziel - len(bloecke)); dt = rampe / schritte
    while len(bloecke) < ziel:
        b = bytearray(ZUFALL); anfassen(b, 1); bloecke.append(b); melden(); time.sleep(dt)


bis(a.gb, a.rampe_s)
while runden < a.runden:
    for i, b in enumerate(bloecke): anfassen(b, (runden + i) % 250 + 2); melden()
    runden += 1
    if a.pause_s: time.sleep(a.pause_s)
    if a.wachsen_auf and not gewachsen and time.time() - t0 >= a.wachsen_nach_s:
        print("WACHSE", flush=True)
        if a.buchen:
            sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))); import ram_buchung as RB
            print("Buchung:", RB.aendern(int(a.wachsen_auf * 1024) + 500, warte_s=0), flush=True)
        bis(a.wachsen_auf, a.rampe_s); gewachsen = True
melden(True); print(f"FERTIG {time.time() - t0:.1f} s runden {runden} belegt {belegt()}", flush=True)
