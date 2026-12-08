#!/usr/bin/env python3
"""test_hoehen_paar_gegenprobe.py - PAAR-GEGENPROBE in tools/hoehen_angleich.py (07.12.2026, Befund TOR131: Bestenlisten-Tor Sued-Laufgang z 36,6 rot gegen
main1206d UND Vorlauf, 49 Fotos schlechter / 27 besser).

Ursache (Kurzketten 1207 12:55 .. 20:28, audit/hoehen_angleich.json Seite -x): die Laufgang-Bruestung z 36,27 (Zug t 14..20) wurde mit ihrer Partnerkante z 37,12
als PAAR gemessen (kanten_spitze) und um +0,27 auf das Paar 36,545 / 37,395 verschoben - obwohl an der Modellhoehe die STAERKERE Kante stand (57 gegen 41,5) und
die Partnerkante in ihrem EIGENEN Zug kein Paar fand ('nicht beide im Foto', Wertung 0) und stehen blieb. Folge: nur der Streifen t 14..20 wurde gehoben
(Rampe 1 m) -> Bruestung als Zelt, Oeffnungsunterkanten im Foto schraeg (Bestenlisten-Tor b02, Foto commons_orig2__052).
Regel (partner_gegenprobe): eine Korrektur mit Partner gilt nur, wenn die Partnerkante selbst dieselbe Verschiebung misst (|dz - dz_p| <= EINIG_M), sonst
behalten + Anker 'verworfen' (wie Faltung).

  W  messen() mit synthetischen Zuegen (Histogramm je Zug wie die echte Aussenschale): Bruestung 36,27 + Partner 37,12, Partner bestaetigt NICHT
     -> keine Korrektur angenommen, Grund nennt die Partnerkante, Anker 'verworfen'. ROT mit dem alten Code (Korrektur +0,27 angenommen).
  G  Gegenprobe: Partner misst dieselbe Verschiebung (+0,27 / +0,25) -> beide angenommen (das Bauteil wandert als Ganzes).
  O  Partner misst die Gegenrichtung (-0,11 / +0,27, Fall +y Traufkasten 1207) -> beide verworfen.
  E  Einzelkante ohne Partner -> unberuehrt angenommen.
  K  kanten_spitze-Asymmetrie (Ursache, Dokumentation): Paar von der Bruestung aus gefunden, von der Partnerkante aus nicht.
Nur numpy, < 2 s. Aufruf: python3 -I tools/test_hoehen_paar_gegenprobe.py   (HA_PFAD=<alte hoehen_angleich.py> prueft eine andere Fassung = rote Probe).
"""
import sys, os, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("HA_PFAD") or os.path.join(HIER, "hoehen_angleich.py")
spec = importlib.util.spec_from_file_location("hoehen_angleich_probe", pfad); HA = importlib.util.module_from_spec(spec); spec.loader.exec_module(HA)
import hoehensitz as HS

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


Z0 = 30.0; DZ = HS.DZ_M


def hist(spitzen, zlo, zhi, bg=8.0):
    """Histogramm wie kanten_hist: Untergrund bg je 5-cm-Klasse + Spitzen {z: Zusatz}, gleich geglaettet."""
    e = np.arange(zlo, zhi + HA.KANT_BIN, HA.KANT_BIN); zc = 0.5 * (e[1:] + e[:-1]); h = np.full(len(zc), bg)
    for z, a in spitzen.items(): h[int(np.argmin(np.abs(zc - z)))] += a
    hs = np.convolve(np.pad(h, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    return hs, zc, int(h.sum())


def lauf(linien, eh=(), fotos=None):
    """linien: Liste (z, vz, spitzen_je_zug) -> (korr, seiten) aus HA.messen mit ersetzten Messbausteinen (eine Seite -x, Streifen 0..5)."""
    zi = {round(z, 3): (z - Z0) / DZ - 0.5 for z, _, _ in linien}
    sp = {round(z, 3): s for z, _, s in linien}
    ZG = [dict(idx=[k], vz=vz, streifen=list(range(6)), zi=[zi[round(z, 3)]] * 6, staerke=10.0) for k, (z, vz, _) in enumerate(linien)]
    alt = (HA.seite_linien, HA.zuege, HA.wolke_stimme, HA.kanten_hist, HA.kanten_fotos)
    nz = 400
    HA.seite_linien = lambda PM, PW, ax, geo, rw=None: ([], [], np.zeros((6, nz)), np.zeros((6, nz)))
    HA.zuege = lambda Lm, dz, geo, DZ_: [dict(g) for g in ZG]
    HA.wolke_stimme = lambda zg, Lm, Lw, DZ_: dict(delta=None, stuetze=0.2, stuetze0=0.0, zweite=0.0, mehrdeutig=False)
    zakt = {}

    def kh(KP, ax, geo, t0, t1, r_aussen, zlo, zhi):            # Histogramm des Zugs, dessen Fenster gerade gemessen wird (Mitte = z_alt)
        zm = round(zlo + HA.SUCH_DZ + HA.PARTNER_DZ + 0.5, 3); s = min(sp, key=lambda z: abs(z - zm)); zakt["z"] = s
        return hist(sp[s], zlo, zhi)
    HA.kanten_hist = kh; HA.kanten_fotos = lambda *a: (fotos or {}).get(zakt.get("z"), 49)   # fotos: {z_zug: Fotozahl}, sonst 49
    try:
        geo = dict(z0=Z0, t0=np.array([8.34, 8.34, 0.0]), lo=np.array([-8.0, 8.0, 0.0]), hi=np.array([5.0, 22.0, 50.0]))
        L = dict(PM=None, PW=None, achsen=["-x"], namen={"-x": "Sued"})
        seiten, korr, anker, sr = HA.messen(L, np.zeros((10, 4), np.float32), geo, list(eh), np.zeros(3))
    finally:
        HA.seite_linien, HA.zuege, HA.wolke_stimme, HA.kanten_hist, HA.kanten_fotos = alt
    return korr, seiten, anker


def main():
    print(f"test_hoehen_paar_gegenprobe ({os.path.basename(pfad)}):")
    # W: Fall TOR131. Zug Bruestung: Kante an der Modellhoehe 36,27 (stark) + Paar 36,545/37,395. Zug Partner 37,12: eigene Schale sieht 36,27, aber kein Paar.
    W = [(36.272, -1, {36.27: 110, 36.545: 80, 37.395: 60}), (37.122, +1, {36.27: 110, 38.30: 70})]
    korr, seiten, anker = lauf(W)
    a = [k for k in korr if abs(k["z"] - 36.272) < 1e-3]
    pruef(bool(a) and abs(a[0]["dz"] - 0.27) < 0.06, f"W: Bruestung misst per Paar ~+0,27 (Ausgangslage wie Kette 1207: {[(k['z'], k['dz']) for k in a]})")
    pruef(not any(k.get("angenommen") for k in korr), f"W: KEINE Korrektur angenommen, Partnerkante 37,12 misst selbst nichts ({[(k['z'], k['dz'], k.get('angenommen')) for k in korr]})")
    pruef(bool(a) and "Partnerkante z 37.122" in a[0].get("grund", ""), f"W: Grund nennt die Partnerkante ({a[0].get('grund', '')[-120:] if a else '-'})")
    pruef(any(q.get("fest") == "verworfen" and abs(q["z"] - 36.272) < 1e-3 for q in anker), "W: verworfene Bruestung ist Anker (wie Faltung), nicht 'unbelegt'")
    pruef(all(not any(k_.startswith("_") for k_ in e) for e in seiten["-x"]["zuege"]), "W: keine internen Felder (_i/_ip/_d/_k) im JSON")
    # G: Partner bestaetigt dieselbe Verschiebung -> beide wandern
    G = [(36.272, -1, {36.545: 80, 37.395: 60}), (37.122, +1, {36.52: 70, 37.395: 80})]
    korr, _, _ = lauf(G)
    ang = sorted((k["z"], k["dz"]) for k in korr if k.get("angenommen"))
    pruef(len(ang) == 2 and all(abs(d - 0.27) < 0.06 for _, d in ang), f"G: Partner einig -> beide angenommen ({ang})")
    # O: Gegenrichtung (Traufkasten +y 1207: -0,11 / +0,27)
    O = [(37.572, +1, {37.46: 80, 37.86: 60}), (37.978, -1, {38.25: 80, 37.84: 60})]
    korr, _, _ = lauf(O)
    pruef(len(korr) == 2 and not any(k.get("angenommen") for k in korr), f"O: Partner uneinig ({[(k['z'], k['dz']) for k in korr]}) -> beide verworfen")
    # E: Einzelkante ohne Partner (kein Zug anderen Vorzeichens <= PARTNER_DZ)
    E = [(20.0, -1, {20.25: 80})]
    korr, _, _ = lauf(E, eh=[("Testbauteil z 20.0", [20.0])])     # mit zugeordnetem Bauteil (ohne Bauteil siehe N)
    pruef(len(korr) == 1 and korr[0].get("angenommen") and abs(korr[0]["dz"] - 0.25) < 0.06, f"E: Einzelkante unberuehrt angenommen ({[(k['z'], k['dz'], k.get('angenommen')) for k in korr]})")
    # N: 08.12.2026 Befund Sammelkette 002049: Linie z 37.122 (Sued) ohne Partner (_ip None), ohne Bauteil (bauteile []), Wolke ohne Aussage (delta None)
    #    wurde um +0,73 m angenommen (Traufzone 0,73 m zu hoch). Einzelne Fotokantenspitze ohne zweite Quelle -> behalten, Grund im JSON, kein Anker.
    N = [(37.122, +1, {37.85: 240})]
    korr, seiten, anker = lauf(N)
    zz = seiten["-x"]["zuege"]
    pruef(len(korr) == 1 and not korr[0].get("angenommen"), f"N: Linie ohne Partner UND ohne Bauteil nicht angenommen ({[(k['z'], k['dz'], k.get('angenommen')) for k in korr]})")
    pruef(zz[0].get("ergebnis") == "behalten" and "kein Partner und kein Bauteil" in zz[0].get("grund", ""), f"N: Grund im JSON ({zz[0].get('grund', '')[:110]})")
    pruef(not any(q.get("fest") == "verworfen" for q in anker), "N: kein Anker 'verworfen' (Linie ist unbelegt, Vormodell)")
    # S: 08.12.2026 (fix-rueckschritt-1208, Kurzkette kurz_20261208_105634): die Fotozahl entscheidet NICHT ueber einen Partner-Widerspruch. Mit e9a027de1 (KET138:
    #    staerkere Linie gewinnt) wanderte die Traufkasten-Unterkante +y z 37,572 (72 Fotos) allein um -0,11 m, die Partnerkante z 37,977 (30 Fotos, misst +0,27)
    #    blieb als Anker stehen -> Kasten um 0,11 m gestreckt (verformt), das JSON nannte beim Partner selbst 'Bauteil wandert nur als Ganzes'. INVARIANTE fuer
    #    jedes Fotoverhaeltnis: misst die Partnerkante eine andere Verschiebung (> EINIG_M), wandert KEINE der beiden Kanten (Fotos uneinig -> Vormodell).
    S = [(37.572, +1, {37.46: 80, 37.86: 60}), (37.978, -1, {38.25: 80, 37.84: 60})]
    for fz in ({37.572: 12, 37.978: 49}, {37.572: 72, 37.978: 30}, {37.572: 49, 37.978: 49}):
        korr, seiten, _ = lauf(S, fotos=fz)
        ang = [(k["z"], k["dz"]) for k in korr if k.get("angenommen")]
        pruef(not ang, f"S: Partner uneinig, Fotos {sorted(fz.values())} -> keine Kante wandert allein (angenommen {ang})")
        pruef(all(e.get("ergebnis") != "angleichen" for e in seiten["-x"]["zuege"]), f"S: Zug-Ergebnis passt zur Korrektur ({[(e['z'], e.get('ergebnis')) for e in seiten['-x']['zuege']]})")
    # K: Asymmetrie der Paar-Suche (Ursache) direkt an kanten_spitze
    hA, zcA, _ = hist(W[0][2], 36.272 - 2.8, 36.272 + 2.8); hB, zcB, _ = hist(W[1][2], 37.122 - 2.8, 37.122 + 2.8)
    kA = HA.kanten_spitze(hA, zcA, 36.272, z_partner=37.122); kB = HA.kanten_spitze(hB, zcB, 37.122, z_partner=36.272)
    pruef(kA.get("beleg") and not kB.get("beleg"), f"K: Paar von der Bruestung aus gefunden ({kA.get('delta')}), von der Partnerkante aus nicht ({kB.get('grund', '')[:60]})")
    print("ERGEBNIS:", "GRUEN" if F == 0 else f"ROT ({F} Fehler)")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
