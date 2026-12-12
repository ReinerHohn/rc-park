#!/usr/bin/env python3
"""test_hoehen_angleich.py - synthetische Pruefung von tools/hoehen_angleich.py (Hoehen-Angleich waagerechter Bauteile, 24.11.2026) und bauteile.hoehen_aus_json.

Nachgebaut: Turm 10 x 8 x 20 m, Gesimse z 6 und 13 (0,4 m hoch, 0,4 m Ausladung), Traufplatte 20 m (wie tools/test_hoehensitz.py). Wolke = WAHRE Form.
MODELL: das obere Gesims sitzt ringsum 0,6 m zu hoch (13,6) - typisch fuer eine Hoehe aus einem auf die Wandebene entzerrten Foto (Auskragungs-Falle).
  A  Fotokanten an den WAHREN Gesimskanten (13,0 / 13,4) + senkrechte Eckkanten + Rauschen -> Wolke und Kanten einig -> Korrektur ~ -0,6 je Seite angenommen;
     nach der Abbildung sitzt das Gesims (Hoehensitz steigt je Seite), Gesims z 6 und Traufe z 20 bleiben (Verschiebung ~0), Abbildung umkehrbar.
  B  Fotokanten an der MODELL-Hoehe (13,6 / 14,0) -> Quellen uneinig / Kanten stuetzen das Modell -> KEINE Korrektur (Guard: zwei Quellen noetig).
  C  keine Kantendatei -> rc 3, nichts angenommen (nur Bericht).
  F  Faltungs-Guard: gemessene ('sitzt') Nachbarlinie 0,2 m unter einer -0,6-m-Korrektur -> verworfen; unbelegte (Vormodell) seit 29.11.2026 kein Festpunkt.
  V  (29.11.2026 Quelle als Feld) zwei gleich starke Gesims-Kantenpaare im Foto -> mehrdeutig, keine Korrektur (frueher entschied die Wolke).
  G  bauteile.hoehen_aus_json verschiebt einen Manifold-Koerper (warp_batch), Beleg 'Hoehenangleich'; ohne angenommene Korrektur unveraendert.
Nur CPU, ~1-2 min. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_hoehen_angleich.py
"""
import sys, os, json, io, contextlib
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import hoehensitz as HS, hoehen_angleich as HA
from test_hoehensitz import kam, box, stl

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def turm(z_oben=13.0):
    teile = [box([10, 8, 20], [0, 0, 10]), box([11.2, 9.2, 0.3], [0, 0, 20.15]), box([6, 5, 4], [0, 0, 22.3])]
    for zu in (6.0, z_oben):
        teile += [box([0.4, 8.8, 0.4], [5.2, 0, zu + 0.2]), box([0.4, 8.8, 0.4], [-5.2, 0, zu + 0.2]), box([10.8, 0.4, 0.4], [0, 4.2, zu + 0.2]), box([10.8, 0.4, 0.4], [0, -4.2, zu + 0.2])]
    return trimesh.util.concatenate(teile)


def kantenpunkte(z_gesims, rng):
    """Triangulierte Kantenpunkte wie die Kantenstufe: waagerechte Gesimskanten (Unter-/Oberkante, Aussenflaeche), Gesims z 6, Traufe, senkrechte Ecken, Rauschen."""
    P = []
    for zk in (z_gesims, z_gesims + 0.4, 6.0, 6.4, 20.0):
        for s in (1, -1):
            x = rng.uniform(-5, 5, 400); P.append(np.c_[x, np.full(400, 4.4 * s), np.full(400, zk)])
            y = rng.uniform(-4, 4, 400); P.append(np.c_[np.full(400, 5.4 * s), y, np.full(400, zk)])
    for cx in (5, -5):
        for cy in (4, -4): P.append(np.c_[np.full(600, cx), np.full(600, cy), rng.uniform(0, 20, 600)])
    P.append(rng.uniform([-6, -5, 0], [6, 5, 22], (1500, 3)))
    P = np.vstack(P); return (P + rng.normal(0, 0.03, P.shape)).astype(np.float32)


def main():
    print("test_hoehen_angleich:")
    R0 = temp_ordner("test_hoehen_angleich_"); OD = os.path.join(R0, "modelle", "probe"); MP = os.path.join(OD, "messprotokoll")
    for d in (MP, os.path.join(OD, "sfm"), os.path.join(R0, "modelle", "stl"), os.path.join(R0, "daten", "probe", "fotos")): os.makedirs(d, exist_ok=True)
    SK = {"+x": "Sued", "-x": "Nord", "+y": "Ost", "-y": "West", "quelle": "Test"}
    obj = dict(name="probe", stl="modelle/stl/probe.stl", stl_massstab=87, stl_einheit_mm=True, zentrierung="achse", audit="modelle/probe/audit",
               fotos_dir="daten/probe/fotos", seiten_konvention=SK, elemente="modelle/probe/elemente.json")
    OJ = os.path.join(OD, "objekt.json"); json.dump(obj, open(OJ, "w"))
    json.dump([dict(seite="wand", element="Gesims oben z 13.60..14.00 m", quelle="Test"), dict(seite="wand", element="Gesims unten", quelle="Test", z0=6.0, z1=6.4)],
              open(os.path.join(OD, "elemente.json"), "w"))
    wahr = turm(13.0); modell = turm(13.6); stl_m = os.path.join(R0, "modelle", "stl", "probe.stl"); stl(modell, stl_m)
    S = dict(k=1, seiten={}, ersetzungen=[])
    for ax, C in {"+x": [30.0, 0, 8], "-x": [-30.0, 0, 8], "+y": [0, 30.0, 8], "-y": [0, -30.0, 8]}.items():
        nr = f"k{ax[1]}{'p' if ax[0] == '+' else 'm'}"; json.dump(dict(foto=nr, kamera=kam(C, [0, 0, 8.0])), open(os.path.join(MP, f"K-{nr}.json"), "w"))
        S["seiten"][ax] = dict(name=SK[ax], fotos=[nr])
    sp = os.path.join(R0, "fotosatz.json"); json.dump(S, open(sp, "w"))
    Pw = np.asarray(trimesh.sample.sample_surface(wahr, 1500000, seed=5)[0]) + np.random.default_rng(6).normal(0, 0.02, (1500000, 3))
    np.save(os.path.join(OD, "sfm", "punkte_modell_probe.npy"), Pw.astype(np.float32))
    rng = np.random.default_rng(3)
    REF = lambda P_: rng.integers(0, 9, len(P_))     # 29.11.2026: 'ref' = Referenzfoto je Kantenpunkt (wie sweep.npz) -> Fotozahl der gestalt_quelle (9 Fotos)
    PA_, PB_ = kantenpunkte(13.0, rng), kantenpunkte(13.6, rng)
    kA = os.path.join(R0, "kanten_wahr.npz"); np.savez(kA, P=PA_, ref=REF(PA_)); kB = os.path.join(R0, "kanten_modell.npz"); np.savez(kB, P=PB_, ref=REF(PB_))
    N = ["--n-modell", "1500000", "--n-wolke", "1500000", "--fotosatz", sp]

    def lauf(name, extra):
        jp = os.path.join(R0, name + ".json"); buf = io.StringIO()
        with contextlib.redirect_stdout(buf): rc = HA.main([OJ, "--aus", jp] + N + extra)
        if rc not in (0, 2, 3): print(buf.getvalue()[-2000:])
        return rc, (json.load(open(jp)) if os.path.exists(jp) else {}), buf.getvalue()

    # --- A: beide Quellen einig
    rc, A, txt = lauf("A", ["--kanten", kA, "--bild", os.path.join(R0, "ha.png")])
    ang = [q for q in A.get("korrekturen", []) if q.get("angenommen")]
    seiten_ang = sorted({q["achse"] for q in ang})
    pruef(rc == 0 and seiten_ang == sorted(["+x", "-x", "+y", "-y"]), f"A: rc {rc}, Korrekturen auf allen vier Seiten ({seiten_ang})")
    pruef(all(-0.72 <= q["dz"] <= -0.48 and 13.4 <= q["z"] <= 14.2 for q in ang), f"A: dz ~ -0,6 am oberen Gesims ({[(q['achse'], q['z'], q['dz']) for q in ang]})")
    pruef(all(any("Gesims oben" in b for b in q.get("bauteile", [])) for q in ang), "A: Bauteil-Zuordnung nennt 'Gesims oben'")
    pruef(os.path.exists(os.path.join(R0, "ha.png")), "A: Kontrollbild geschrieben")
    Pt = np.array([[0, 4.0, 6.2], [5.0, 0, 6.2], [0, -4.0, 20.0], [5.0, 0, 20.1], [0, 4.0, 13.8], [-5.0, 0, 13.8], [0, 0, 13.8]], float)
    d = HA.verschiebung(Pt, A)
    pruef(np.all(np.abs(d[:4]) < 0.02) and np.all(d[4:6] < -0.45), f"A: Gesims z 6 und Traufe z 20 bleiben, oberes Gesims verschoben ({np.round(d, 3).tolist()})")
    pruef(abs(d[6]) < 0.05, f"A: Kern (Turmmitte, ausserhalb der Aussenschale) bleibt ({d[6]:.3f})")
    Q = np.c_[rng.uniform(-5.5, 5.5, 5000), rng.uniform(-4.5, 4.5, 5000), rng.uniform(0, 22, 5000)]
    W_ = HA.verschoben(Q, A); back = HA.zurueckrechnen(W_, A)
    pruef(float(np.abs(back - Q).max()) < 0.01, f"A: Abbildung umkehrbar (Fixpunkt, max {np.abs(back - Q).max():.4f} m)")
    zz = np.linspace(0, 22, 2000); col = np.c_[np.full(2000, 5.0), np.zeros(2000), zz]; zn = HA.verschoben(col, A)[:, 2]
    pruef(np.all(np.diff(zn) > 0), "A: Abbildung streng monoton in z (keine Faltung)")
    # Hoehensitz vorher / nachher (Modell-STL mit der Abbildung)
    T = HS.np.asarray(modell.vertices, float); m2 = modell.copy(); m2.vertices = HA.verschoben(T, A); stl_n = os.path.join(R0, "modelle", "stl", "probe_nach.stl"); stl(m2, stl_n)
    hs = {}
    for nm, sp_ in (("vor", stl_m), ("nach", stl_n)):
        jp = os.path.join(R0, f"hs_{nm}.json")
        with contextlib.redirect_stdout(io.StringIO()): HS.main([OJ, "--fotosatz", sp, "--json", jp, "--stl", sp_, "--n-modell", "1500000", "--n-wolke", "1500000"])
        hs[nm] = {ax: e["hoehensitz"] for ax, e in json.load(open(jp))["seiten"].items()}
    pruef(all((hs["nach"][ax] or 0) >= (hs["vor"][ax] or 0) + 0.1 for ax in hs["vor"]), f"A: Hoehensitz steigt je Seite (vor {hs['vor']}, nach {hs['nach']})")
    # Basis-Rueckrechnung: dasselbe JSON, STL bereits korrigiert + Beleg -> misst gegen die unkorrigierte Basis, gleiche Korrekturen
    elem0 = json.load(open(os.path.join(OD, "elemente.json")))
    def belege(faktor=1.0):   # Belege wie bauteile.hoehen_aus_json sie schreibt (seite, z_vorher, dz, rolle korrektur)
        return [dict(seite=q["achse"], element=f"{HA.ELEMENT_BELEG}: Linie z {q['z']:.2f} um {q['dz'] * faktor:+.2f} m", quelle="Test", z_vorher=q["z"], dz=round(q["dz"] * faktor, 3), rolle="korrektur") for q in ang]
    json.dump(elem0 + belege(), open(os.path.join(OD, "elemente.json"), "w"))
    os.replace(os.path.join(R0, "A.json"), os.path.join(R0, "A2.json")); import shutil; shutil.copy(os.path.join(R0, "A2.json"), os.path.join(R0, "A.json"))
    import time as _t; os.utime(os.path.join(R0, "A.json"), (_t.time() - 60, _t.time() - 60)); os.utime(stl_n, None)   # Bau nach dem JSON (Platte mit grober Zeitaufloesung)
    rc2, A2, txt2 = lauf("A", ["--kanten", kA, "--stl", stl_n])
    pruef("zurueckgerechnet" in A2.get("basis", "") and sorted({q["achse"] for q in A2["korrekturen"] if q.get("angenommen")}) == seiten_ang
          and all(abs(q2["dz"] - q["dz"]) < 0.1 for q, q2 in zip(sorted(ang, key=lambda q: q["achse"]), sorted([q for q in A2["korrekturen"] if q.get("angenommen")], key=lambda q: q["achse"]))),
          f"A: korrigiertes STL -> Basis zurueckgerechnet, gleiche Korrekturen (kein Aufschaukeln) ({A2.get('basis')})")
    if "zurueckgerechnet" not in A2.get("basis", ""): print(txt2[:1500])
    # KLASSE 'Frische per mtime' (12.12.2026, Kurzkette 123534 auf fortgeschriebenem Stand: Stand-JSON beim Fortschreiben neu geschrieben = juenger als das STL ->
    # 'unkorrigiertes STL', Kante 'sitzt', Korrektur -x z 9,99 +0,27 m fiel aus dem Bau): JSON JUENGER als das STL, Inhalt gleich -> trotzdem zurueckgerechnet
    shutil.copy(os.path.join(R0, "A2.json"), os.path.join(R0, "A.json")); os.utime(stl_n, (_t.time() - 600, _t.time() - 600)); os.utime(os.path.join(R0, "A.json"), None)
    rc3, A3, txt3 = lauf("A", ["--kanten", kA, "--stl", stl_n])
    pruef("zurueckgerechnet" in A3.get("basis", "") and sorted({q["achse"] for q in A3["korrekturen"] if q.get("angenommen")}) == seiten_ang,
          f"A: JSON juenger als das korrigierte STL (kopierter/fortgeschriebener Stand) -> Basis trotzdem zurueckgerechnet, Korrekturen bleiben ({A3.get('basis')}, {sorted({q['achse'] for q in A3['korrekturen'] if q.get('angenommen')})})")
    # Gegenprobe: Bau traegt ANDERE Korrekturen als das JSON -> nicht zurueckrechnen, laute Zeile
    json.dump(elem0 + belege(0.5), open(os.path.join(OD, "elemente.json"), "w")); shutil.copy(os.path.join(R0, "A2.json"), os.path.join(R0, "A.json"))
    rc4, A4, txt4 = lauf("A", ["--kanten", kA, "--stl", stl_n])
    pruef("zurueckgerechnet" not in A4.get("basis", "") and "BASIS UNKLAR" in txt4, f"A: Bau mit anderen Korrekturen als das JSON -> keine Rueckrechnung, laute Zeile BASIS UNKLAR ({A4.get('basis')})")
    json.dump(elem0 + belege(), open(os.path.join(OD, "elemente.json"), "w")); shutil.copy(os.path.join(R0, "A2.json"), os.path.join(R0, "A.json"))

    # --- T: TAUSCHTEST (25.11.2026, tools/tauschtest.py): Vormodell +-0,3 m verschoben -> gleiche Endhoehe (Wolke + Kanten sind unabhaengig vom Vormodell)
    T_ = A.get("tauschtest") or {}; ta = [t for t in T_.values() if t.get("ergebnis") == "angleichen"]
    pruef(ta and all(t["status"] == "gruen" for t in ta) and all(abs(g["wert"] - t["primaer"]) <= t["toleranz"] for t in ta for g in t["gegenproben"].values()),
          f"T: Tauschtest Vormodell +-0,3 m: Endhoehe gleich an allen angeglichenen Linien ({[(k, t['primaer'], [g['wert'] for g in t['gegenproben'].values()]) for k, t in T_.items() if t.get('ergebnis') == 'angleichen'][:4]})")
    # ROTE PROBE (alter Stand = Mass am Vormodell): eine Messung, die die Linie um ein FESTES dz vom Vormodell verschiebt (Endhoehe folgt dem Vormodell) -> rot
    _orig = HA.messen
    def messen_zirkulaer(L, KP, geo, eh, rahmen):
        se, ko, an, sr = _orig(L, None, geo, eh, rahmen)          # ohne Fotokanten: nur das Vormodell
        for S in se.values():
            for e in S["zuege"]:
                if 13.2 <= e["z"] <= 14.5: e.update(ergebnis="angleichen", dz=-0.6, z_gemessen=round(e["z"] - 0.6, 3), kanten=None)   # oberes Gesims (Modell 13,6 / 14,0, verschoben +-0,3) - fester Versatz vom Vormodell
        return se, ko, an, sr
    HA.messen = messen_zirkulaer
    try:
        L_ = HS.laden(__import__("argparse").Namespace(objekt=OJ, stl=None, wolke=None, fotosatz=sp, kanten=None, aus=None, bild=None, nur_messen=False, n_wolke=1500000, n_modell=1500000, ohne_tauschtest=True))
        geo_ = HS.geo_aus(L_["lo"], L_["hi"]); se_ = messen_zirkulaer(L_, None, geo_, [], L_["rahmen"])[0]
        TR = HA.vormodell_tauschtest(L_, None, geo_, [], L_["rahmen"], se_)
    finally: HA.messen = _orig
    tr = [t for t in TR.values() if t.get("ergebnis") == "angleichen"]
    pruef(tr and all(t["status"] == "rot" for t in tr), f"T: ROTE PROBE Mass folgt dem Vormodell -> Tauschtest rot ({[(k, t['status'], [g['wert'] for g in t['gegenproben'].values()]) for k, t in TR.items()][:3]})")
    rc_o, AO, _ = lauf("AO", ["--kanten", kA, "--ohne-tauschtest"])
    pruef("tauschtest" not in AO, "T: --ohne-tauschtest -> kein Block (Tauschtest-Tor meldet dann NICHT GEMESSEN)")

    # --- K: KANTEN-URTEIL OHNE VORMODELL (25.11.2026, Lauf 1122ze +y:z8.65 rot): gleiche Kantenpunkte + gleiche Wolken-Hoehe -> gleiches Urteil und gleiche
    #     Datenhoehe (z_alt + delta), egal wo das Vormodell liegt. Kantenspitzen bei 8,35 (Gesims) und 8,95 (Nachbarkante, staerker).
    zc_ = np.arange(7.0, 10.0, HA.KANT_BIN) + HA.KANT_BIN / 2; h_ = np.ones_like(zc_)
    for zk, n_ in ((8.35, 60.0), (8.95, 120.0)): h_ += n_ * np.exp(-0.5 * ((zc_ - zk) / 0.04) ** 2)
    def kanten_frei(fn):
        r = [fn(h_, zc_, za, 8.35) for za in (8.65, 8.95, 8.05, 9.25)]
        return all(x["beleg"] == r[0]["beleg"] for x in r) and (not r[0]["beleg"] or max(abs(za + x["delta"] - (8.65 + r[0]["delta"])) for za, x in zip((8.65, 8.95, 8.05, 9.25), r)) < 0.01), [(x["beleg"], x.get("delta")) for x in r]
    ok_, det_ = kanten_frei(HA.kanten_beleg)
    pruef(ok_ and HA.kanten_beleg(h_, zc_, 8.65, 8.35)["beleg"], f"K: kanten_beleg unabhaengig vom Vormodell (Vormodell 8,65/8,95/8,05/9,25 -> {det_})")
    def kanten_mit_vorrang(h, zc, z_alt, z_soll):     # ROTE PROBE = alter Stand bis 25.11.2026 (KANT_VORRANG 1,5 gegen die Kantenspitze an der Modell-Hoehe)
        r = HA.kanten_beleg(h, zc, z_alt, z_soll)
        if r["beleg"] and r["k_neu"] < 1.5 * r["k_alt"]: return dict(r, beleg=False)
        return r
    ok_r, det_r = kanten_frei(kanten_mit_vorrang)
    pruef(not ok_r, f"K: ROTE PROBE Urteil mit Vormodell-Vorrang -> abhaengig ({det_r})")
    h2 = np.ones_like(zc_) + 200.0 * np.exp(-0.5 * ((zc_ - 8.48) / 0.04) ** 2)    # Flanke: nur eine Kante 0,13 m neben der Wolken-Hoehe, ihre Flanke reicht ins Fenster
    pruef(not HA.kanten_beleg(h2, zc_, 8.65, 8.35)["beleg"], "K: Kantenspitze NEBEN der Wolken-Hoehe (Flanke einer Nachbarkante) ist kein Beleg")

    # --- V: Fotokanten an WAHRER und gleich stark an MODELL-Hoehe (zwei Gesims-Kantenpaare im Foto). Bis 29.11.2026 entschied die WOLKE (Wolke zuerst, Mittel) und
    #     glich an - das ist jetzt ROT (Wolke waehlt die Form). Neu: die Fotos sind uneinig -> 'mehrdeutig', KEINE Korrektur am oberen Gesims (Ursache klaeren),
    #     die Wolke steht nur als Veto/Gegenprobe im Bericht.
    PV_ = np.vstack([kantenpunkte(13.0, rng), kantenpunkte(13.6, rng)[:4000]])
    kV = os.path.join(R0, "kanten_beide.npz"); np.savez(kV, P=PV_, ref=REF(PV_))
    rc, V, txt = lauf("V", ["--kanten", kV])
    angV = [q for q in V.get("korrekturen", []) if q.get("angenommen") and 13.0 <= q["z"] <= 14.2]
    grV = [e["grund"] for s_ in V.get("seiten", {}).values() for e in s_["zuege"] if 13.4 <= e["z"] <= 14.2]
    pruef(not angV and grV and any("mehrdeutig" in g for g in grV), f"V: zwei Kantenpaare im Foto -> mehrdeutig, oberes Gesims NICHT angeglichen ({[(q['achse'], q['z'], q['dz']) for q in angV][:4]}; {grV[:2]})")

    # --- B: Kanten an der Modell-Hoehe -> Guard
    rc, B, txt = lauf("B", ["--kanten", kB])
    pruef(rc == 2 and not any(q.get("angenommen") for q in B.get("korrekturen", [])), f"B: Kanten stuetzen das Modell -> keine Korrektur (rc {rc})")
    gr = [e["grund"] for s in B.get("seiten", {}).values() for e in s["zuege"] if 13.4 <= e["z"] <= 14.2]
    pruef(gr and all(("kanten" in g.lower()) or ("uneinig" in g) for g in gr), f"B: Grund je Linie nennt die Fotokanten ({gr[:2]})")

    # --- C: ohne Kantendatei
    rc, C, txt = lauf("C", ["--kanten", os.path.join(R0, "fehlt.npz")])
    pruef(rc == 3 and not any(q.get("angenommen") for q in C.get("korrekturen", [])), f"C: keine Kantenpunkte -> rc 3, nichts angenommen (rc {rc})")

    # --- F: Faltungs-Guard
    korr = [dict(achse="+x", z=13.6, dz=-0.6, t0=-4, t1=4, stuetze=0.8, angenommen=True)]
    # 29.11.2026 QUELLE ALS FELD: eine UNBELEGTE Nachbarlinie (Vormodell, kein Fotomass) ist kein Festpunkt mehr (alt: verworfen = ROT); eine 'sitzt'-Linie (Fotomass) haelt fest
    pruef(HA.faltung_pruefen(korr, [dict(achse="+x", z=13.4, t0=-4, t1=4)], "+x") == [], "F: unbelegte Nachbarlinie 0,2 m darunter -> Korrektur bleibt (kein Festpunkt ohne Fotomass)")
    pruef(HA.faltung_pruefen(korr, [dict(achse="+x", z=13.4, t0=-4, t1=4, fest="sitzt")], "+x") == [0], "F: gemessene 'sitzt'-Linie 0,2 m darunter -> Korrektur verworfen")
    pruef(HA.faltung_pruefen(korr, [dict(achse="+x", z=11.0, t0=-4, t1=4)], "+x") == [], "F: Nachbarlinie 2,6 m entfernt -> Korrektur bleibt")
    pruef(HA.faltung_pruefen(korr, [dict(achse="+x", z=13.4, t0=10, t1=14)], "+x") == [], "F: Nachbarlinie in anderem t-Bereich begrenzt nicht")

    # --- G: Generator-Baustein
    import bauteile as BT
    from manifold3d import Manifold as M
    k0 = M.cube((10.0, 8.0, 20.0)).translate((-5.0, -4.0, 0.0)) + M.cube((10.8, 8.8, 0.4)).translate((-5.4, -4.4, 13.6))
    jp = os.path.join(R0, "A2.json"); k1, bel = BT.hoehen_aus_json(k0, jp)
    zmax_gesims = lambda k: float(k.trim_by_plane((1.0, 0.0, 0.0), 5.2).bounding_box()[5]) if not k.trim_by_plane((1.0, 0.0, 0.0), 5.2).is_empty() else None
    pruef(bel and all(HA.ELEMENT_BELEG in b["element"] for b in bel) and abs(k1.volume() - k0.volume()) / k0.volume() < 0.05,
          f"G: hoehen_aus_json -> Belege '{HA.ELEMENT_BELEG}' ({len(bel)}), Volumen erhalten ({k0.volume():.1f} -> {k1.volume():.1f})")
    zg0, zg1 = zmax_gesims(k0), zmax_gesims(k1)
    pruef(zg0 is not None and zg1 is not None and -0.75 <= zg1 - zg0 <= -0.45, f"G: Gesims-Oberkante im Koerper verschoben ({zg0} -> {zg1})")
    jn = os.path.join(R0, "B.json"); k2, bel2 = BT.hoehen_aus_json(k0, jn)
    pruef(not bel2 and abs(k2.volume() - k0.volume()) < 1e-9, "G: ohne angenommene Korrektur unveraendert")
    print(f"test_hoehen_angleich: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
