#!/usr/bin/env python3
"""test_linien_gedrehte_wand.py - Linien-Bauteile (Gesims/Band) auf einer GEDREHTEN gebauten Wand (29.11.2026, Grundkoerper aus Fotokanten R3, Runde 3).

Befund (schwabentor-1122, Vergleich alt/neu 29.11.): die Westwand f03 steht im Grundkoerper aus Fotokanten ~1 Grad gedreht gegen die Fassadenebene (LoD2-Rahmen);
bauteile.linien_aus_json setzte das Gesims mit EINER Sondentiefe (Median aus 3 Stellen) parallel zum Fassadenrahmen -> am einen Ende im Mauerwerk eingegraben
(Vorstand 0), am anderen 0,1 m zu weit vorn. Klasse: jedes waagerechte Linienbauteil auf einer Wand, die nicht parallel zur Messebene steht.
Soll: Vorstand des Gesimses vor der gebauten Wand ist an jeder Stelle = Fotomass (Ausladung), auch bei 1 Grad Drehung.
Szene: Wand u 0..12, z 0..20, Vorderflaeche w(u) = b (u - 6) mit b = tan(1 Grad); Gesims-Profil z 10,0..10,5, Ausladung 0,20 (wie test_linien_bauteile).
Pruefungen: (1) Vorstand an u 1 / 6 / 11 je 0,20 +- 0,01; (2) ein Stueck; (3) Beleg nennt die Wanddrehung;
GUARD: (4) parallele Wand -> Ergebnis volumengleich mit dem bisherigen Weg (kein Drehen bei Drehung unter der Schwelle);
(5) unruhige Wand (Relief-Stufen, Sonden ohne Gerade) -> bisheriger Weg (Median) + Vermerk, kein Drehen.
Quelle der Gestalt: Profil/Ausladung aus den Fotokanten (JSON), Lage der Rueckseite an der gebauten Wand (Grundkoerper aus Fotokanten). Nur CPU, < 30 s.
"""
import sys, os, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import bauteile as BT
from manifold3d import Manifold as M
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wand_koerper(Wd, b, stufen=False):
    """Wandquader u 0..12, z 0..20, Rueckseite w -1, Vorderflaeche w = b (u - 6); stufen=True: Relief-Stufen +-4 cm im 1-m-Raster (unruhig)."""
    if not stufen: return Wd.huelle([(u, z, w) for u in (0.0, 12.0) for z in (0.0, 20.0) for w in (-1.0, b * (u - 6.0))])
    k = Wd.kasten(0, 12, 0, 20, -1.0, -0.04)
    for i in range(12):
        k = k + Wd.kasten(i, i + 1, 0, 20, -0.5, 0.04 if i % 2 else -0.02)
    return k


def vorstand(k, Wd, u):
    g = BT.flaeche_w(k, Wd, u, 10.45, halb=0.02); w = BT.flaeche_w(k, Wd, u, 9.0, halb=0.02)
    return None if g is None or w is None else g - w


def main():
    d = temp_ordner("test_linien_gedreht_"); Wd = BT.Wand([0, 0], [1, 0], aussen=[0, -1])
    jd = os.path.join(d, "bau.json")
    json.dump(dict(fassaden=dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], bauteile=[dict(typ="gesims", u0=0.5, u1=11.5, z0=10.0, z1=10.5, ausladung=0.2, fotos=10,
              kanten=[dict(aus="sweep")], profil=[[10.0, 0.0], [10.4, 0.2], [10.5, 0.2]])]))), open(jd, "w"))
    b = np.tan(np.radians(1.0))
    wand = wand_koerper(Wd, b); k, bel = BT.linien_aus_json(wand, jd)
    vs = {u: vorstand(k, Wd, u) for u in (1.0, 6.0, 11.0)}
    print("   Vorstand je u:", {u: (None if v is None else round(v, 3)) for u, v in vs.items()})
    pruef(all(v is not None and abs(v - 0.2) <= 0.01 for v in vs.values()), f"(1) Gesims-Vorstand ueberall 0,20 +- 0,01 auf der um 1 Grad gedrehten Wand: {vs}")
    pruef(len(k.decompose()) == 1, f"(2) ein Stueck ({len(k.decompose())})")
    h = " ".join(str(x.get("hinweis", "")) for x in bel)
    pruef("Wand gedreht" in h, f"(3) Beleg nennt die Wanddrehung: {h[:200]}")
    # GUARD (4): parallele Wand -> wie bisher
    wp = wand_koerper(Wd, 0.0); kp, belp = BT.linien_aus_json(wp, jd)
    soll = 11.0 * (0.5 * 0.4 * 0.2 + 0.1 * 0.2)
    pruef(abs((kp.volume() - wp.volume()) - soll) < 0.02 * soll and "Wand gedreht" not in " ".join(str(x.get("hinweis", "")) for x in belp),
          f"(4) parallele Wand: Zuwachs {kp.volume() - wp.volume():.4f} (soll {soll:.4f}), nicht gedreht")
    # GUARD (5): unruhige Wand -> keine Drehung, Vermerk
    wu = wand_koerper(Wd, 0.0, stufen=True); ku, belu = BT.linien_aus_json(wu, jd); hu = " ".join(str(x.get("hinweis", "")) for x in belu)
    pruef("Wand gedreht" not in hu and len(ku.decompose()) == 1, f"(5) Relief-Stufen ohne Gerade: nicht gedreht, gebaut ({hu[:160]})")
    relief(d, Wd, b)
    fenster(d, Wd, b)
    relief_auf_gedrehter_wand(d, Wd, b)
    print("ERGEBNIS:", "OK" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)


def relief(d, Wd, b):
    """RELIEF auf der gedrehten Wand (fassaden_kette.koerper_flaeche_neigung + relief_einsatz.koerper(flaeche_neigung)): Reliefbild u 0..12, z 2..8, Steinhoehe 0,03 ueberall
    (Putzniveau 0) -> Relief-Vorderseite muss an jeder Stelle 0,03 + Sockel vor der GEBAUTEN Wand stehen. Alt (parallel, eine Sondentiefe): am Ende versenkt/zu weit vorn.
    GUARD: parallele Wand -> keine Neigung (None)."""
    import fassaden_kette as FK, relief_einsatz as RE
    px = 0.1; H_, W_ = 60, 120; npz = os.path.join(d, "rel.npz")
    np.savez(npz, rel=np.full((H_, W_), 0.03, np.float32), px=px, u0=0.0, z0=2.0, a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), putz_niveau_m=0.0)
    wand = wand_koerper(Wd, b)
    fl = FK.koerper_flaeche(wand, [0, 0], [1, 0], [0, -1], [(fu * 12, 2 + fz * 6) for fu in (0.3, 0.5, 0.7) for fz in (0.3, 0.6, 0.9)])
    neig, vm = FK.koerper_flaeche_neigung(wand, npz)
    pruef(neig is not None and abs(neig[0] - b) < 0.002, f"(6) Relief: Neigung der gebauten Wand erkannt m {None if neig is None else round(neig[0], 4)} (soll {b:.4f}), {vm[:90]}")
    def vorn(k, u): return BT.flaeche_w(k, Wd, u, 5.0, halb=0.02)
    for name, ng in (("neu", neig), ("alt", None)):
        rk = RE.koerper(npz, tiefe=0.06, flaeche=fl, flaeche_neigung=ng, kontur=None); k = wand + rk
        vs = [vorn(k, u) - (b * (u - 6.0)) for u in (1.0, 6.0, 11.0)]
        if name == "neu": pruef(all(abs(v - 0.035) <= 0.01 for v in vs), f"(7) Relief-Vorderseite ueberall 0,035 vor der gebauten Wand: {[round(v, 3) for v in vs]}")
        else: pruef(max(vs) - min(vs) > 0.1, f"ROT-Probe (7a) ohne Neigung (alter Weg) Relief am Ende versenkt/vorn: {[round(v, 3) for v in vs]}")
    neig_p, _ = FK.koerper_flaeche_neigung(wand_koerper(Wd, 0.0), npz)
    pruef(neig_p is None, "(8) parallele Wand -> keine Neigung")



def fenster(d, Wd, b):
    """FENSTER auf der gedrehten Wand (bauteile.fenster_aus_json + wand_lokal): zwei Rechteckfenster u 0,6..1,6 und 10,4..11,4, z 4..6. Soll: beide gebaut
    (alt: rechtes verworfen - Vorsatz-Sonde 3-8 cm vor der Fassadenebene lag IN der 8 cm vorstehenden Wand), Laibung je 0,12 m tief ab der GEBAUTEN Flaeche."""
    sub = os.path.join(d, "fenster"); os.makedirs(sub, exist_ok=True); jd = os.path.join(sub, "fenster_auto.json")
    json.dump(dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[dict(u0=0.6, u1=1.6, z0=4.0, z1=6.0, stimmen_min=3), dict(u0=10.4, u1=11.4, z0=4.0, z1=6.0, stimmen_min=3)])), open(jd, "w"))
    def lauf(wand):
        BT.DURCH.clear(); k, bel = BT.fenster_aus_json(wand, jd)
        n_ = sum(int(x["element"].split()[0]) for x in bel if "automatisch erkannt" in x["element"])
        t_ = []
        for u in (1.1, 10.9):
            wf = b_w(wand, u); wl = BT.flaeche_w(k, Wd, u, 5.0, w_aussen=0.6, w_innen=-0.8, halb=0.02, schritt=0.002)   # Nischengrund (Fenster = Kasten bis w - tiefe)
            t_.append(None if wl is None else round(wf - wl, 3))
        return n_, t_, " ".join(str(x.get("wandlage", "")) for x in bel)
    def b_w(wand, u): return BT.flaeche_w(wand, Wd, u, 5.0, w_aussen=0.6, w_innen=-0.6, halb=0.02)
    n_, t_, ann = lauf(wand_koerper(Wd, b))
    pruef(n_ == 2 and all(x is not None and abs(x - 0.12) <= 0.015 for x in t_), f"(9) Fenster auf gedrehter Wand: {n_} gebaut, Laibung ab gebauter Flaeche {t_} (soll 2 x 0,12); {ann[:140]}")
    np_, tp_, _ = lauf(wand_koerper(Wd, 0.0))
    pruef(np_ == 2 and all(x is not None and abs(x - 0.12) <= 0.015 for x in tp_), f"(10) parallele Wand unveraendert: {np_} Fenster, Laibung {tp_}")



def relief_auf_gedrehter_wand(d, Wd, b):
    """(11) 29.11. abends (Pod-Vergleich Runde 3: Gesims West 'Wand unruhig (Sonden-Rest 0,031 > 0,015) - Gang 0,215 nicht als Drehung genommen'): auf der
    gedrehten Wand sitzen Reliefsteine (+-3 cm) -> die Sonden streuen, die Drehung (Gang 0,19 m) ist trotzdem eindeutig. Soll: gedreht, Vorstand ueberall 0,20 +- 0,04."""
    wand = wand_koerper(Wd, b)
    for i, h in enumerate([0.035, 0.0, 0.035, 0.0, 0.035, 0.035, 0.0, 0.035, 0.0, 0.0, 0.035, 0.035]):          # Steinfeld unter dem Gesims (z 8..9,9), je 1 m
        if h > 0: wand = wand + Wd.huelle([(u, z, w) for u in (i + 0.1, i + 0.9) for z in (8.0, 9.9) for w in (b * (u - 6.0) - 0.05, b * (u - 6.0) + h)])
    jd = os.path.join(d, "bau.json"); k, bel = BT.linien_aus_json(wand, jd); h_ = " ".join(str(x.get("hinweis", "")) for x in bel)
    vs = {u: vorstand(k, Wd, u) for u in (1.0, 6.0, 11.0)}
    print("   (11) Vorstand je u:", {u: (None if v is None else round(v, 3)) for u, v in vs.items()})
    pruef("Wand gedreht" in h_ and all(v is not None and abs(v - 0.2) <= 0.04 for v in vs.values()), f"(11) Reliefsteine auf gedrehter Wand: gedreht erkannt, Vorstand {vs}; {h_[:150]}")


if __name__ == "__main__":
    main()
