#!/usr/bin/env python3
"""laufzeit_vergleich.py - STUFENZEITEN zweier Kettenlaeufe vergleichen (04.12.2026).
Anlass: endmodell_tor 9,6 -> 19,5 min (Lauf 1130d -> 1204a) blieb 4 Tage unbemerkt; Gewinne (konvergenz, bestand_tor) wurden von neuen
Rueckschritten (+22 min) aufgefressen, Gesamtzeit netto gleich. Nutzer: "wir drehen uns im Kreis".
Dauer je Stufe = Abstand zum naechsten Stufenstart '[HH:MM:SS] name:' im Job-Log; die letzte Stufe endet an 'Kette Ende HH:MM'.
Aufruf: python3 -I tools/laufzeit_vergleich.py ALT.log NEU.log [--min 1.0] [--faktor 1.5]
  -> Liste LANGSAMER/SCHNELLER, Zeile 'LAUFZEIT-RUECKSCHRITT: ...' je Stufe mit neu >= faktor x alt UND +>= min Minuten; rc 0 immer (meldet nur).
Verwandt: Skill stand-und-hebel (Schritt 2 Zeit), tools/befund_status.py (LZ-Befunde). Test: tools/test_laufzeit_vergleich.py"""
import argparse, re, sys

STUFE = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\] ([A-Za-z0-9_]+):")
ENDE = re.compile(r"Kette Ende (\d\d):(\d\d)")


def stufenzeiten(text):
    """{stufe: sekunden Wandzeit} - Summe, falls eine Stufe mehrfach startet.
    06.12.2026 FLIESSBAND: die Zeile einer nebenher gerechneten Stufe (endmodell_tor/konvergenz) wird erst beim Einsammeln geschrieben, traegt aber den
    START-Stempel, also einen Zeitpunkt VOR der Vorgaengerzeile. Solche rueckwaerts gestempelten Zeilen eroeffnen keine Strecke (sonst bekaeme die Stufe
    die ganze Zeit bis zur naechsten Zeile, main1206a: 8,0 -> 23,0 min, real 13,7 min nebenher ohne Wandzeit); ihre Dauer: nebenher(), das Warten anderer
    Stufen auf sie: wartezeiten()."""
    st, ende, letzt = [], None, None
    for l in text.split("\n"):
        m = STUFE.match(l)
        if m:
            t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
            if letzt is not None and -43200 < t - letzt < 0: continue      # rueckwaerts gestempelt (Mitternacht waere ~ -86000 = vorwaerts)
            st.append((t, m[4])); letzt = t; continue
        e = ENDE.search(l)
        if e: ende = int(e[1]) * 3600 + int(e[2]) * 60
    if ende is not None and st: st.append((ende, None))
    out = {}
    for (t, n), (t2, _) in zip(st, st[1:]):
        d = (t2 - t) % 86400            # ueber Mitternacht
        if d > 6 * 3600: continue        # Zeitsprung (Neustart im selben Log) - keine Stufendauer
        out[n] = out.get(n, 0) + d
    return out


NEBENHER = re.compile(r"parallel_fliessband_(\w+): \{[^}]*'dauer_s': (\d+)")
WARTET = re.compile(r"FLIESSBAND: \w+ wartete (\d+) s auf (\w+)")


def nebenher(text):
    """{stufe: sekunden} je uebernommener Fliessband-Stufe (rechnete nebenher, keine eigene Wandzeit)."""
    out = {}
    for n, d in NEBENHER.findall(text): out[n] = out.get(n, 0) + int(d)
    return out


def wartezeiten(text):
    """{fliessband_stufe: sekunden}, die andere Stufen auf sie warten mussten (Budget RAM/VRAM) - diese Zeit steht in der Wandzeit der WARTENDEN Stufe."""
    out = {}
    for d, n in WARTET.findall(text): out[n] = out.get(n, 0) + int(d)
    return out


def vergleich(alt, neu, min_min=1.0, faktor=1.5):
    zeilen, rot = [], []
    for k in sorted(set(alt) | set(neu), key=lambda k: neu.get(k, 0) - alt.get(k, 0), reverse=True):
        a, b = alt.get(k, 0) / 60, neu.get(k, 0) / 60
        if abs(b - a) < 0.5: continue
        zeilen.append(f"{'LANGSAMER' if b > a else 'SCHNELLER'} {b - a:+5.1f} min {k} ({a:.1f} -> {b:.1f})")
        if b - a >= min_min and b >= faktor * max(a, 0.01): rot.append(f"{k} {a:.1f} -> {b:.1f} min")
    return zeilen, rot


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("alt"); ap.add_argument("neu")
    ap.add_argument("--min", type=float, default=1.0); ap.add_argument("--faktor", type=float, default=1.5)
    a = ap.parse_args()
    ta, tn = open(a.alt, errors="replace").read(), open(a.neu, errors="replace").read()
    A, N = stufenzeiten(ta), stufenzeiten(tn)
    print(f"Summe alt {sum(A.values()) / 60:.0f} min, neu {sum(N.values()) / 60:.0f} min")
    z, r = vergleich(A, N, a.min, a.faktor)
    for x in z: print(x)
    for k in sorted(set(nebenher(ta)) | set(nebenher(tn))):
        print(f"NEBENHER {k}: alt {nebenher(ta).get(k, 0) / 60:.1f} min, neu {nebenher(tn).get(k, 0) / 60:.1f} min (keine Wandzeit); Wartezeit anderer Stufen auf sie: "
              f"alt {wartezeiten(ta).get(k, 0) / 60:.1f}, neu {wartezeiten(tn).get(k, 0) / 60:.1f} min (steht bei der wartenden Stufe)")
    if r: print("LAUFZEIT-RUECKSCHRITT: " + "; ".join(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
