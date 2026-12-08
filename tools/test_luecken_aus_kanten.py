#!/usr/bin/env python3
"""test_luecken_aus_kanten.py - Kettenstufe 'bauplan_luecken' (tools/luecken_aus_kanten.py, 08.12.2026 Zweig bruecke-stufe-1208).

Klasse: fehlende Teile zwischen Modellkoerpern blieben unsichtbar, weil keine Kettenstufe die UNERKLAERTEN Fotokanten in Teile umsetzte
(verbindung_kanten war nur ein Werkzeug mit Handkiste). Synthetik (CPU, Wahrheit bekannt; Szene test_abweichung_anbaudach.anbau):
  L1 MIT LUECKE: Fotos zeigen ein Anschlussdach, das Modell nicht; Kantenstufe = Punkte auf Modellkanten (erklaert) + Dachkanten (unerklaert) + eine
     freie Linie 6 m vor dem Turm (Fahrdraht, ohne Anker). Erwartet: Kandidat aus den unerklaerten Kanten (ohne Finder-Fleck), freie Linie als
     'unerklaert_ohne_anker' gemeldet, >= 2 Nullstellen automatisch gewaehlt mit 0 Schein-Kandidaten, alle drei Stichproben gemessen, Teil GEBAUT.
  L2 OHNE LUECKE: Fotos zeigen KEIN Dach (Wahrheit = Modell); Kantenstufe nur erklaerte Punkte, dazu ein Finder-Fleck an derselben Stelle.
     Erwartet: kein Kandidat aus Kanten, der Fleck wird geprueft, NICHTS gebaut, Befund im Ergebnis (nie still).
  L3 Generator: bauteile.luecken_aus_json fuegt gebaute Teile an, OHNE_LUECKEN=1 laesst sie weg.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_luecken_aus_kanten.py
"""
import sys, os, json, math, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luecken_aus_kanten as LK
LK.BAUEN = True                      # Test prueft den Bauweg; in der Kette Standard aus (RCPARK_LUECKEN_BAUEN)
import verbindung_kanten as VK
import test_abweichungsfinder as TA
import test_abweichung_anbaudach as TD
import test_verbindung_kanten as TV

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def linie(a, b, n, rng, refs, rausch=0.02):
    a, b = np.array(a, float), np.array(b, float); t = rng.random(n)[:, None]
    return a + t * (b - a) + rng.normal(0, rausch, (n, 3)), rng.choice(refs, n)


def kantenstufe(modell, dach, rng):
    """Synthetische Kantenstufe: Punkte auf scharfen Modellkanten (erklaert) + optional Dachkanten (unerklaert) + freie Linie ohne Anker."""
    P, R = [], []
    ang = modell.face_adjacency_angles; E = modell.face_adjacency_edges[ang > math.radians(30)]; V = modell.vertices
    for e in E[rng.choice(len(E), min(len(E), 400), replace=False)]:
        p, r = linie(V[e[0]], V[e[1]], 3, rng, np.arange(20)); P.append(p); R.append(r)
    if dach:
        W_, Y = TD.WAND_Y, TD.ACHSE[1]
        for a, b in [((0, W_ + 0.02, 12.2), (0, Y - 0.25, 12.2))] + [((s * 1.5, W_ + 0.02, 10.4), (0, W_ + 0.02, 12.2)) for s in (-1, 1)] \
                + [((s * 1.5, W_ + 0.02, 10.4), (s * 1.5, Y - 0.6, 10.4)) for s in (-1, 1)]:
            p, r = linie(a, b, 40, rng, np.arange(9)); P.append(p); R.append(r)
        p, r = linie((-3, W_ + 7.0, 6.0), (3, W_ + 7.0, 6.0), 60, rng, np.arange(6)); P.append(p); R.append(r)     # Fahrdraht vor dem Turm, ohne Anker
    return dict(P=np.vstack(P), ref=np.concatenate(R))


def kameras(wahr):
    W_ = TD.WAND_Y; K = TV.kameras((0.0, W_ + 0.6, 11.6), (45, 90, 135), 14.0, (13.0, 15.0, 17.0))
    K += TV.kameras((0.0, W_, 8.0), (40, 70, 110, 140), 30.0, (4.0, 10.0, 16.0))
    out = []
    for i, k in enumerate(K):
        im, _ = TA.foto(wahr, k, None); R, _ = __import__("cv2").Rodrigues(np.array(k["rvec"], float)); C = -R.T @ np.array(k["t"], float)
        out.append(dict(nr=f"k{i:02d}", k=k, foto=im, R=R, C=C, az=math.degrees(math.atan2(C[1], C[0])) % 360))
    return out


def main():
    rng = np.random.default_rng(0); W_ = TD.WAND_Y
    wahr, modell = TD.anbau(True), TD.anbau(False)
    # L1 mit Luecke
    kams = kameras(wahr); sw = kantenstufe(modell, True, rng)
    # 08.12.2026 Freiraumpruefung (sehstrahl_freiraum) ist UND-Tor der Stufe und sperrt 'ungesehen'. Die synthetische Szene hat keinen Hintergrund mit Kanten
    # hinter dem Teil -> 'ungesehen' (das ist gewollt: kein Beweis, kein Bau). L1 prueft die MECHANIK der Stufe (Bau bei bestandenen Toren), darum hier
    # UNGESEHEN_SPERRT aus; die Sperre selbst prueft L1g (Standard) und test_sehstrahl_freiraum.
    import sehstrahl_freiraum as SF; _sperre = SF.UNGESEHEN_SPERRT; SF.UNGESEHEN_SPERRT = False
    try: R = LK.stufe(modell, kams, sw, befunde=[], max_kisten=2, log=print)
    finally: SF.UNGESEHEN_SPERRT = _sperre
    K = R["kandidaten"]; dach = [k for k in K if k["eingang"] == "kanten" and np.array(k["kasten"])[0][2] < 12.2 < np.array(k["kasten"])[1][2]
                                  and np.array(k["kasten"])[0][1] < W_ + 0.5 < np.array(k["kasten"])[1][1]]
    pruef(bool(dach), f"L1a Kandidat aus unerklaerten Fotokanten am Dach (ohne Finder-Fleck): {[(k['name'], k['quelle'], k['entscheidung']) for k in K]} Eingang {R['eingang']}")
    oa = [b for b in R["befunde"] if b["art"] == "unerklaert_ohne_anker"]
    pruef(bool(oa) and any(abs(b["mitte"][1] - (W_ + 7.0)) < 0.5 for b in oa), f"L1b freie Linie ohne Anker gemeldet: {oa}")
    N = R["nullkontrolle"]
    pruef(N["auswertbar"] >= 2 and N["schein"] == 0, f"L1c Nullkontrolle automatisch: {N['auswertbar']}/{N['stellen']} auswertbar, Schein {N['schein']}: "
          f"{[(n['quelle'], n['entscheidung']) for n in N['kisten']]}")
    sp = (dach[0].get("stichproben") or {}) if dach else {}
    pruef(set(sp) == set(LK.STICHPROBEN) and all("quote_min" in v and "f1_ohne" in v["rueckprojektion"] and "gruppen_stuetzend" in v for v in sp.values()),
          f"L1d drei Stichproben gemessen: {[(n, v.get('n'), v.get('quote_min'), v['rueckprojektion'].get('f1_ohne'), v['rueckprojektion'].get('f1_mit'), v['rueckprojektion'].get('fotos_besser'), v.get('gruppen_stuetzend'), v.get('gruppen_sehend')) for n, v in sp.items()]}")
    pruef(len(R["gebaut"]) >= 1 and R["gebaut"][0]["gestalt_quelle"], f"L1e Teil gebaut: {[(g['name'], g['klasse'], g['volumen_m3']) for g in R['gebaut']]} | {dach[0].get('grund') if dach else ''}")
    fr = (dach[0].get("freiraum") or {}) if dach else {}
    pruef(fr.get("ergebnis") in ("ok", "ungesehen", "schein") and _sperre is True, f"L1g Freiraumpruefung ist in der Stufe verdrahtet und im Beleg (Standard sperrt 'ungesehen'): {fr.get('ergebnis')} Zeugen {fr.get('zeugen')} Strahlen {fr.get('strahlen')}")
    kg = (R["gebaut"][0].get("koerper") or {}) if R["gebaut"] else {}
    pruef(bool(kg) and kg.get("wasserdicht") and kg.get("mindestmass_ok") and (kg.get("volumen_m3") or 0) >= 0.5 and (kg.get("n_flaechen") or 0) >= 4,
          f"L1f geschlossener druckbarer KOERPER (Nutzer 08.12.: kein Stab/Keil): {kg}")
    # L2 ohne Luecke (Fotos zeigen nichts), Finder-Fleck an derselben Stelle
    kams0 = kameras(modell); sw0 = kantenstufe(modell, False, rng)
    R0 = LK.stufe(modell, kams0, sw0, befunde=[dict(art="fehlt_kante", mitte=[0.0, W_ + 0.6, 11.8], schwere=1.0)], max_kisten=2, log=print)
    K0 = R0["kandidaten"]
    pruef(not [k for k in K0 if k["eingang"] == "kanten"] and [k for k in K0 if k["eingang"] == "fleck"],
          f"L2a ohne unerklaerte Kanten kein Kanten-Kandidat, Fleck geprueft: {[(k['name'], k['eingang'], k['entscheidung']) for k in K0]}")
    pruef(not R0["gebaut"] and any(b["art"].startswith("luecke_") for b in R0["befunde"]),
          f"L2b nichts gebaut, Befund gemeldet: gebaut {len(R0['gebaut'])}, Befunde {[(b['art'], (b.get('grund') or '')[:80]) for b in R0['befunde']]}")
    # L3 Generator
    import bauteile as BT
    from manifold3d import Manifold as M
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "l.json"); json.dump(dict(gebaut=[dict(name="K1", klasse="dach", punkte=[[3, 0, 0], [4, 0, 0], [3, 1, 0], [3, 0, 1]], gestalt_quelle=dict(id="x"))]), open(p, "w"))
        k0 = M.cube((1, 1, 1)); k1, b1 = BT.luecken_aus_json(k0, p)
        os.environ["OHNE_LUECKEN"] = "1"
        try: k2, b2 = BT.luecken_aus_json(k0, p)
        finally: os.environ.pop("OHNE_LUECKEN")
        pruef(k1.volume() > k0.volume() + 0.1 and len(b1) == 1 and abs(k2.volume() - k0.volume()) < 1e-9 and not b2,
              f"L3 Generator: mit {k1.volume():.3f} m3 ({len(b1)} Beleg), OHNE_LUECKEN {k2.volume():.3f} m3")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
