#!/usr/bin/env python3
"""test_linien_bauteile.py - fester synthetischer Test fuer tools/linien_bauteile.py + bauteile.linien_aus_json (24.11.2026), < 30 s, nur CPU.
Verwandt: tools/test_sohlbank.py (gleiche Bauweise des Bautests).

Szene: Wand f00 (o = 0, d = x, n = -y, Ebene w = 0, u 0..12, z 0..20), triangulierte Kantenpunkte wie ein Ebenen-Sweep (Rauschen w 2 cm, z 1 cm, 10 Fotos):
  - senkrechte Fugenkanten ueberall (duerfen keine Linie ergeben),
  - FARBKANTE z 5,00 ueber die ganze Wand, flach (w 0)                       -> KEIN Bauteil (linienhaft nie per Farbe),
  - GESIMS: Wandanschluss z 10,00 (w 0) + Vorderkante z 10,40 (w 0,20), ganze Breite -> gesims z 10,0..10,4(+Abdeckung), Ausladung 0,20 +-0,03,
  - VERDACHUNG ueber einem Fenster (fenster_auto u 4..6, z 5,6..6,6): Anschluss z 7,00 (w 0) + Vorderkante 7,10 (w 0,12), u 3,5..6,5 -> typ verdachung,
  - BALKENKOEPFE: 3 kompakte Haufen u 2 / 6 / 10, z 12,4..12,8, w 0,30 -> Reihe n 3, Teilung 4,0, Ausladung 0,30 +-0,04,
  - UHR (uhren_auto u 6, z 16, d 2): vorstehender Ring w 0,2 -> darf weder Band noch Balkenkopf werden,
  - Kante z 14,0 (w 0,2) nur aus 2 Fotos -> nicht gebaut (Form aus >= 3 Fotos).
ROTE PROBEN (muessen scheitern bzw. anschlagen): (a) Gesims ohne Ausladung (alle w 0) -> kein Gesims; (b) ohne uhren_auto.json wird der Uhrring als Haufen sichtbar
  (Ausschluss wirkt); (c) Bau ohne Wand an der Stelle -> nichts gebaut; (d) Profil unter Druckmindestmass -> angehoben + Vermerk.
Bauteil: bauteile.linien_aus_json an einem Wandquader (Flaeche bei w 0): Zuwachs = Profilflaeche vor der Wand x Laenge, ein Stueck.
"""
import sys, os, json, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def szene(rng, gesims_w=0.20, uhr=True):
    P = []; R = []
    def linie(u0, u1, z, w, n, fotos=10):
        u = rng.uniform(u0, u1, n); P.append(np.c_[u, -(w + rng.normal(0, 0.02, n)), z + rng.normal(0, 0.01, n)]); R.append(rng.integers(0, fotos, n))
    for u_ in np.arange(0.4, 12, 0.9):                                   # senkrechte Fugen
        z = rng.uniform(0, 20, 300); P.append(np.c_[u_ + rng.normal(0, 0.01, 300), rng.normal(0, 0.02, 300), z]); R.append(rng.integers(0, 10, 300))
    linie(0, 12, 5.0, 0.0, 1500)                                          # Farbkante
    linie(0, 12, 10.0, 0.0, 1500); linie(0, 12, 10.4, gesims_w, 1500)     # Gesims
    linie(3.5, 6.5, 7.0, 0.0, 600); linie(3.5, 6.5, 7.1, 0.12, 600)       # Verdachung
    for uc in (2.0, 6.0, 10.0):                                           # Balkenkoepfe (Umriss)
        for z_ in (12.4, 12.8): linie(uc - 0.2, uc + 0.2, z_, 0.30, 80)
        for u_ in (uc - 0.2, uc + 0.2):
            z = rng.uniform(12.4, 12.8, 80); P.append(np.c_[u_ + rng.normal(0, 0.01, 80), -(0.30 + rng.normal(0, 0.02, 80)), z]); R.append(rng.integers(0, 10, 80))
    t = rng.uniform(0, 2 * np.pi, 800); P.append(np.c_[6 + np.cos(t), -(0.2 + rng.normal(0, 0.02, 800)), 16 + np.sin(t)]); R.append(rng.integers(0, 10, 800))   # Uhrring
    linie(1, 4, 14.0, 0.2, 400, fotos=2)                                  # nur 2 Fotos
    return np.vstack(P).astype(np.float32), np.concatenate(R)


def anlegen(d, P, R, uhr=True):
    os.makedirs(os.path.join(d, "obj", "audit"), exist_ok=True); os.makedirs(os.path.join(d, "eb", "f00_wand"), exist_ok=True); os.makedirs(os.path.join(d, "fa"), exist_ok=True)
    sw = os.path.join(d, "eb", "f00_wand", "sweep.npz"); np.savez(sw, P=P, s=np.ones(len(P), np.float32), ref=R, fotos=np.array([f"k{i}.jpg" for i in range(10)]))
    F_ = dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u=[0, 12], z=[0, 20])
    json.dump(dict(ebenen=[dict(id="f00_wand", art="wand", fassade="f00", o=F_["o"], d=F_["d"], n=F_["n"], w=0.0, zone=[0.0, 12.0, 0.0, 20.0], sweep=sw)]),
              open(os.path.join(d, "eb", "ebenen.json"), "w"))
    json.dump(dict(fassaden=[F_]), open(os.path.join(d, "fa", "fassaden.json"), "w"))
    json.dump({}, open(os.path.join(d, "obj", "objekt.json"), "w"))
    json.dump(dict(f00=dict(o=F_["o"], d=F_["d"], n=F_["n"], fenster=[dict(u0=4.0, u1=6.0, z0=5.6, z1=6.6)])), open(os.path.join(d, "obj", "audit", "fenster_auto.json"), "w"))
    if uhr: json.dump(dict(f00=dict(o=F_["o"], d=F_["d"], n=F_["n"], uhren=[dict(u=6.0, z=16.0, d_aussen=2.0)])), open(os.path.join(d, "obj", "audit", "uhren_auto.json"), "w"))


def laufen(d):
    aus = os.path.join(d, "linien.json")
    r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "linien_bauteile.py"), os.path.join(d, "obj", "objekt.json"), os.path.join(d, "eb"), os.path.join(d, "fa"),
                        "--aus", aus, "--ohne_kappa"], capture_output=True, text=True)
    return r, (json.load(open(aus))["fassaden"]["f00"] if os.path.exists(aus) else {})


def main():
    rng = np.random.default_rng(7); d = temp_ordner("test_linien_")
    P, R = szene(rng); anlegen(d, P, R); r, W = laufen(d)
    pruef(r.returncode == 0, f"rc {r.returncode} {r.stdout.strip()[-300:]} {r.stderr[-300:]}")
    B = W.get("bauteile", []); G = [b for b in B if b["typ"] == "gesims"]; V = [b for b in B if b["typ"] == "verdachung"]
    pruef(len(G) == 1 and abs(G[0]["z0"] - 10.0) <= 0.05 and 10.35 <= G[0]["z1"] <= 10.55 and abs(G[0]["ausladung"] - 0.20) <= 0.03 and G[0]["u1"] - G[0]["u0"] >= 10,
          f"Gesims gemessen: {[(b['z0'], b['z1'], b['ausladung'], b['u0'], b['u1']) for b in G]} (soll z 10,0..10,4+, a 0,20, ganze Breite)")
    pruef(len(V) == 1 and abs(V[0]["z0"] - 7.0) <= 0.05 and abs(V[0]["ausladung"] - 0.12) <= 0.03 and 3.3 <= V[0]["u0"] <= 3.8 and 6.2 <= V[0]["u1"] <= 6.7,
          f"Verdachung ueber dem Fenster: {[(b['z0'], b['z1'], b['ausladung'], b['u0'], b['u1']) for b in V]} (soll z 7,0..7,1+, a 0,12, u 3,5..6,5)")
    pruef(not any(b["z0"] - 0.1 <= 5.0 <= b["z1"] + 0.1 for b in B), "Farbkante z 5,0 (flach) ist kein Bauteil")
    pruef(not any(b["z0"] - 0.1 <= 14.0 <= b["z1"] + 0.1 for b in B), "Kante aus nur 2 Fotos (z 14,0) nicht gebaut")
    K = W.get("balkenkoepfe", [])
    pruef(len(K) == 1 and K[0]["n"] == 3 and all(abs(t - 4.0) <= 0.25 for t in K[0]["teilung"]) and abs(K[0]["ausladung"] - 0.30) <= 0.04,
          f"Balkenkopf-Reihe: {[(k['n'], k['u'], k['teilung'], k['ausladung'], k['z0'], k['z1']) for k in K]} (soll 3 Stueck, Teilung 4,0, a 0,30)")
    pruef(not any(abs(0.5 * (k["z0"] + k["z1"]) - 16) < 1.5 for k in K) and not any(15 <= b["z0"] <= 17 for b in B), "Uhrring weder Band noch Balkenkopf")
    # ROTE PROBE (a): Gesims ohne Ausladung -> kein Gesims
    d2 = temp_ordner("test_linien_a_"); P2, R2 = szene(np.random.default_rng(7), gesims_w=0.0); anlegen(d2, P2, R2); _, W2 = laufen(d2)
    pruef(not any(b["typ"] == "gesims" for b in W2.get("bauteile", [])), f"ROT (a) flaches 'Gesims' wird nicht gebaut: {[b['typ'] for b in W2.get('bauteile', [])]}")
    # ROTE PROBE (b): ohne uhren_auto.json schlaegt der Uhrring an (der Ausschluss ist es, der ihn fernhaelt)
    d3 = temp_ordner("test_linien_b_"); anlegen(d3, P, R, uhr=False); _, W3 = laufen(d3)
    um = [k for k in W3.get("kanten", []) if 15 <= k["z"] <= 17 and k.get("zustand")] + [k for k in W3.get("balkenkoepfe", []) if 15 <= k["z0"] <= 17]
    pruef(len(um) > 0, f"ROT (b) ohne Uhr-Ausschluss erscheint der Ring als Kandidat ({len(um)})")
    # Bau
    import bauteile as BT
    Wd = BT.Wand([0, 0], [1, 0], aussen=[0, -5]); wand = Wd.kasten(0, 12, 0, 20, -1.0, 0.0)
    jd = os.path.join(d, "bau.json")
    json.dump(dict(fassaden=dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], bauteile=[dict(typ="gesims", u0=1.0, u1=11.0, z0=10.0, z1=10.5, ausladung=0.2, fotos=10, kanten=[dict(aus=None), dict(aus=None)],
              profil=[[10.0, 0.0], [10.4, 0.2], [10.5, 0.2]])], balkenkoepfe=[dict(n=2, u=[3.0, 7.0], b=0.4, z0=12.4, z1=12.8, ausladung=0.3)]))), open(jd, "w"))
    k, bel = BT.linien_aus_json(wand, jd)
    soll = 10.0 * (0.5 * 0.4 * 0.2 + 0.1 * 0.2) + 2 * 0.4 * 0.4 * 0.3            # Gesims: Dreieck (Unterseite) + Abdeckplatte; 2 Koepfe
    dv = k.volume() - wand.volume()
    pruef(abs(dv - soll) < 0.02 * soll and len(k.decompose()) == 1 and len(bel) == 2, f"Bau: Zuwachs {dv:.4f} m3 (soll {soll:.4f}), Stuecke {len(k.decompose())}, Belege {[b['element'] for b in bel]}")
    # ROTE PROBE (d) 25.11.2026 (Probelauf 32: Generator TypeError 'sequence item 0: expected str instance, NoneType'): Kante ohne Herkunft ('aus': None) darf den Bau nicht abstuerzen
    jd2 = os.path.join(d, "bau_aus_none.json"); J2 = json.load(open(jd)); J2["fassaden"]["f00"]["bauteile"][0]["kanten"] = [dict(z=10.0, aus=None), dict(z=10.4)]
    json.dump(J2, open(jd2, "w"))
    try: k3, bel3 = BT.linien_aus_json(wand, jd2); ok3 = len(bel3) == 2
    except Exception as e: ok3 = False; print("   ", type(e).__name__, e)
    pruef(ok3, "ROT (d) Kante mit aus=None stuerzt den Bau nicht ab (Probelauf 32)")
    k2, b2 = BT.linien_aus_json(Wd.kasten(0, 12, 0, 5, -1.0, 0.0), jd)                # ROT (c): keine Wand an der Stelle
    pruef(abs(k2.volume() - Wd.kasten(0, 12, 0, 5, -1.0, 0.0).volume()) < 1e-6 and any("NICHT gebaut" in b["element"] for b in b2), f"ROT (c) ohne Wand nichts gebaut: {[b['element'] for b in b2]}")
    t_, ann = BT.linien_profil(Wd, 1.0, 2.0, [[10.0, 0.0], [10.02, 0.03]], 0.0, druck_min=0.0696)   # ROT (d)
    pruef(t_ is not None and any("Druckmindestmass" in x for x in ann) and len(ann) == 2, f"ROT (d) Profil unter Druckmindestmass angehoben: {ann}")
    test_25_11(d)
    test_29_11(d)
    test_30_11()
    print(f"test_linien_bauteile: {F} Fehler"); return 1 if F else 0


def test_30_11():
    """Blindpruefung wand1 (30.11.2026): Befund 10 (Sued: zwei Platten z 2,34 vor Buckelquadern, im Foto nichts) und Befund 12 (West z 4,3: zwei Wuerfel, Foto ein Stein)."""
    import linien_bauteile as L
    rng = np.random.default_rng(11); dmin = L.druck_min()
    # (j) Einzelkanten-Band: unter der Unterseite steht die Wand weiter vor (Sockel/Bossenfeld) -> Wandstufe, verworfen; echtes Band (Ruecksprung) bleibt
    def feld(w_unter):
        n = 400; u = rng.uniform(1.7, 3.95, n); z = rng.uniform(1.6, 2.3, n); w = rng.normal(w_unter, 0.02, n); r = rng.integers(0, 12, n); return u, z, w, r
    B = dict(typ="band", u0=1.7, u1=3.95, z0=2.343, z1=2.523, ausladung=0.11, kanten=[dict(z=2.453)],
             annahmen=["Hoehe nicht als Kantenpaar gemessen: Unterseite als 45-Grad-Schraege = gemessene Ausladung 0.11 m"])
    g1 = L.stufe_statt_band(B, *feld(0.20)); g0 = L.stufe_statt_band(B, *feld(0.0))
    pruef(g1 is not None and "Wandstufe" in g1, f"(j) Einzelkante ueber vorstehendem Feld (Sweep darunter +0,20 >= 0,11) = Wandstufe, verworfen: {str(g1)[:110]}")
    pruef(g0 is None, f"ROT (j) echtes Band (Wand darunter zurueck, Sweep 0) bleibt: {g0}")
    B2 = dict(B, kanten=[dict(z=2.343), dict(z=2.523)], annahmen=[])
    pruef(L.stufe_statt_band(B2, *feld(0.20)) is None, "ROT (j) Kantenpaar (Hoehe gemessen) wird von der Regel nicht beruehrt")
    # (k) Kopf aus wenigen Sweep-Fotos, Parallaxe aus vielen Fotos flach -> verworfen; ohne Parallaxe-Widerspruch bleibt die Reihe
    P = []; Rf = []
    for uc in (3.0, 4.3):
        for k in range(3):
            n = 40; P.append(np.c_[rng.uniform(uc - 0.15, uc + 0.15, n), rng.uniform(4.3, 4.5, n), rng.normal(0.22, 0.02, n)]); Rf.append(rng.integers(0, 4, n))
    P = np.vstack(P); Rf = np.concatenate(Rf)
    flach2 = lambda h: dict(d=-0.049, streuung=0.003, fotos=33) if h["u"] > 3.6 else None
    rk, Hk = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, flach2)
    # 06.12.2026: der uebrige Einzelkopf u 3,0 (ohne Partner, ohne Parallaxe) steht jetzt ebenfalls mit Grund in der Verwurfsliste (nie still, test_kopf_fotomehrheit.py)
    pruef(len(rk) == 0 and sum(1 for h in Hk if "widerspricht" in str(h.get("verworfen"))) == 1 and any("ohne Reihenpartner" in str(h.get("verworfen")) for h in Hk),
          f"(k) Kopf mit flacher Parallaxe (33 Fotos) verworfen, keine 2er-Reihe: Reihen {[(r['n'], r['u']) for r in rk]}, "
          f"verworfen {[round(h['u'], 2) for h in Hk if h.get('verworfen')]}")
    rk2, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, lambda h: None)
    pruef(len(rk2) == 1 and rk2[0]["n"] == 2, f"ROT (k) ohne Parallaxe-Widerspruch bleibt die Reihe aus 2 Sweep-Koepfen: {[(r['n'], r['u']) for r in rk2]}")
    wenig = lambda h: dict(d=-0.049, streuung=0.003, fotos=2) if h["u"] > 3.6 else None
    rk3, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, wenig)
    pruef(len(rk3) == 1, f"ROT (k) Parallaxe aus nur 2 Fotos entscheidet nicht: {[(r['n'], r['u']) for r in rk3]}")
    # (l) der verbleibende echte Stein: EINZELKOPF wird gebaut, wenn seine Parallaxe ihn aus >= 3 Fotos sicher vorstehend sieht (Ausladung = Parallaxe)
    echt = lambda h: dict(d=-0.049, streuung=0.003, fotos=33) if h["u"] > 3.6 else dict(d=0.12, streuung=0.01, fotos=9)
    rl, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, echt)
    pruef(len(rl) == 1 and rl[0]["n"] == 1 and abs(rl[0]["u"][0] - 3.0) < 0.1 and abs(rl[0]["ausladung"] - 0.12) < 0.005,
          f"(l) Einzelstein aus seiner Parallaxe gebaut (u 3,0, Ausladung 0,12 aus 9 Fotos): {[(r['n'], r['u'], r['ausladung']) for r in rl]}")
    unsicher = lambda h: dict(d=-0.049, streuung=0.003, fotos=33) if h["u"] > 3.6 else dict(d=0.08, streuung=0.03, fotos=9)
    rl2, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, unsicher)
    pruef(len(rl2) == 0, f"ROT (l) Einzelkopf mit unsicherer Parallaxe (0,08 +- 0,03) oder nur Sweep wird nicht gebaut: {[(r['n'], r['u']) for r in rl2]}")


def test_29_11(d):
    """Befund Abnahme schwabentor-1122 (Kette 1128i/1129a, 29.11.2026): 'Koerperzahl 4', loses Teil 4,6 x 11,6 x 8,6 mm = 'Band f00 z 2,35-3,10' - die Stab-Sonde
    traf 0,15 m UNTER dem Band eine vorstehende Reliefzelle (w -0,17), in Bandhoehe lag die gebaute Wand 0,13 m tiefer -> Rueckseite (Sonde - 0,10) 0,027 m vor der Wand.
    Szene: Wand bei w -0,25, darunter ein Sockel bis z 9,95 bei w 0 (Sonde z 9,85 trifft ihn), Band z 10,0..10,5 -> muss mit der Wand EIN Koerper sein."""
    import bauteile as BT
    Wd = BT.Wand([0, 0], [1, 0], aussen=[0, -5])
    wand = Wd.kasten(0, 12, 0, 20, -1.0, -0.25) + Wd.kasten(0, 12, 0, 9.95, -1.0, 0.0)
    jd = os.path.join(d, "bau_stufe.json")
    json.dump(dict(fassaden=dict(f00=dict(o=[0, 0], d=[1, 0], n=[0, -1], bauteile=[dict(typ="band", u0=1.0, u1=11.0, z0=10.0, z1=10.5, ausladung=0.2, fotos=10, kanten=[],
              profil=[[10.0, 0.15], [10.4, 0.2], [10.5, 0.1]])]))), open(jd, "w"))
    k, bel = BT.linien_aus_json(wand, jd)
    import trimesh, lose_teile                                             # dasselbe LOSE-TEILE-Tor wie bauen_abnehmen.sh (Kantennachbarschaft wie im STL)
    me = k.to_mesh(); tm = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=True)
    n = 1 + len(lose_teile.teile_bericht(tm, 1.0, min_mm=0.0)["lose"])
    pruef(n == 1 and k.volume() > wand.volume() + 1e-3, f"(j) Band ueber vorstehendem Sockel, Wand in Bandhoehe 0,25 m tiefer: {n} Koerper (soll 1, rot vor 29.11.: 2), "
          f"Beleg {[b.get('hinweis', '')[-90:] for b in bel]}")
    pruef(any(b.get("rueckseite_verlaengert_m", 0) > 0.1 for b in bel), f"(j) Beleg nennt die Verlaengerung der Rueckseite: {[b.get('rueckseite_verlaengert_m') for b in bel]}")
    # ROT (j2): Wand in Bandhoehe weiter als luecke_max hinter der Sonde -> NICHT gebaut (nie schwebend), Beleg 'kein Kontakt'
    wand2 = Wd.kasten(0, 12, 0, 20, -2.0, -1.2) + Wd.kasten(0, 12, 0, 9.95, -2.0, 0.0)
    k2, bel2 = BT.linien_aus_json(wand2, jd)
    pruef(len(k2.decompose()) == 1 and abs(k2.volume() - wand2.volume()) < 1e-6 and any("kein Kontakt" in b["element"] for b in bel2),
          f"ROT (j2) Wand 1,2 m hinter der Sonde -> nicht gebaut: {[b['element'] for b in bel2]}")


def test_25_11(d):
    """Befund Kette 1122zd (25.11.2026): Gesims Sued endete vor den Ecken, Balkenkoepfe Sued fehlten (Uhr-Quadrat, Sweep-Schmiere), Ost still ohne Ergebnis."""
    import linien_bauteile as L
    rng = np.random.default_rng(3); c = 0.01; rast = (0.0, 12.0, c)            # Wandraster u 0..12, z 0..12 (Zeile 0 = z 12)
    def bild(kante_u=(0.0, 12.0), z_k=10.0, dz=0.0):
        g = np.full((1200, 1200), 170, np.uint8); i = int((12.0 - (z_k + dz)) / c); j0, j1 = int(kante_u[0] / c), int(kante_u[1] / c)
        g[i:i + 8, j0:j1] = 60; g = np.clip(g.astype(int) + rng.integers(-6, 7, g.shape), 1, 255).astype(np.uint8); return g
    # (e) Enden aus den Einzelfotos: Sweep-Kante nur u 3..9, in 4 Fotos laeuft die Leiste ueber die ganze Wand -> u 0..12
    fotos = [(f"k{i}", bild(dz=0.01 * i), np.array([6.0, -20.0, 0.0])) for i in range(4)]
    K = dict(z=9.97, u0=3.0, u1=9.0); L.linie_verlaengern(K, fotos, rast, 0.0, 12.0)
    pruef(K["u0"] <= 0.3 and K["u1"] >= 11.7 and "verlaengert" in K, f"(e) Gesims-Enden aus Einzelfotos bis an die Wandkanten: u {K['u0']}..{K['u1']} (soll 0..12)")
    fotos2 = [(f"k{i}", bild(kante_u=(3.0, 9.0)), np.array([6.0, -20.0, 0.0])) for i in range(4)]
    K2 = dict(z=9.97, u0=3.0, u1=9.0); L.linie_verlaengern(K2, fotos2, rast, 0.0, 12.0)
    pruef(K2["u0"] >= 2.7 and K2["u1"] <= 9.3, f"ROT (e) Leiste endet im Foto -> keine Verlaengerung: u {K2['u0']}..{K2['u1']}")
    # (f) Uhr als KREIS: Kopf schraeg ueber der Uhr (Ecke des umschreibenden Quadrats) ist frei, der Ring nicht
    R, _, _ = L.ausschluss("f00", dict(uhren=dict(f00=dict(uhren=[dict(u=6.0, z=16.0, d_aussen=4.0)]))), [0, 12, 0, 20])
    pruef(L.in_zone(3.8, 4.2, 17.9, R) is None and L.in_zone(5.8, 6.2, 17.9, R) is not None,
          f"(f) Uhr-Ausschluss als Kreis: Kopf u 4 z 17,9 frei ({L.in_zone(3.8, 4.2, 17.9, R)}), Ring u 6 z 17,9 aus ({L.in_zone(5.8, 6.2, 17.9, R)})")
    pruef(3.8 >= R[0][0] and 17.9 <= R[0][3], "ROT (f) das alte Quadrat haette den Kopf ausgeschlossen")
    # (g) Parallaxe: Block 0,30 m vor der Wand, Wand-Textur fest; 5 Kameras -> d 0,30; Wand allein -> d 0
    tex = rng.integers(80, 200, (1200, 1200)).astype(np.uint8); import cv2; tex = cv2.GaussianBlur(tex, (0, 0), 2)
    Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0]); box = (5.8, 6.2, 5.8, 6.4)
    def ortho(C, dd):
        g = tex.copy(); Cw = float(-C[1]); pu, pz = 6.0, 6.1; su, sz = dd * (pu - C[0]) / (Cw - dd), dd * (pz - C[2]) / (Cw - dd)
        j0, i0 = int(round((5.8 + su) / c)), int(round((12 - 6.4 - sz) / c)); g[i0:i0 + 60, j0:j0 + 40] = 30; g[i0 + 10:i0 + 20, j0 + 5:j0 + 35] = 220; return g
    Cs = [np.array([x, -y, h]) for x, y, h in ((6, 15, 1.5), (2, 14, 1.5), (10, 16, 1.5), (6, 20, -4.0), (4, 12, 8.0))]
    p = L.ausladung_parallaxe([(f"c{i}", ortho(C, 0.30), C) for i, C in enumerate(Cs)], rast, Fw, 0.0, box)
    p0 = L.ausladung_parallaxe([(f"c{i}", ortho(C, 0.0), C) for i, C in enumerate(Cs)], rast, Fw, 0.0, box)
    pruef(p is not None and abs(p["d"] - 0.30) <= 0.05 and p["fotos"] == 5, f"(g) Parallaxe misst Ausladung 0,30: {p}")
    pruef(p0 is not None and abs(p0["d"]) <= 0.03, f"ROT (g) flache Wandmarke -> Parallaxe 0: {p0}")
    # (h) Reihe: Kopf 1 per Sweep vorstehend, Kopf 2 Sweep verschmiert (w um 0) -> nur mit Parallaxe (unsicher -> Nachbarmass ANNAHME) eine Reihe
    P = []; Rf = []
    for uc, ws in ((3.0, None), (9.0, 0.15)):
        for k in range(4):
            n = 120; uu = rng.uniform(uc - 0.2, uc + 0.2, n); zz = rng.uniform(12.4, 12.8, n)
            ww = rng.normal(0.30, 0.02, n) if ws is None else rng.normal(0.0, ws, n); P.append(np.c_[uu, zz, ww]); Rf.append(rng.integers(0, 10, n))
    P = np.vstack(P); Rf = np.concatenate(Rf); dmin = L.druck_min()
    st = lambda h: dict(d=0.22, streuung=0.12, fotos=3) if h["u"] > 6 else dict(d=0.31, streuung=0.03, fotos=5)
    r1, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, st)
    r0, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin)
    pruef(len(r1) == 1 and r1[0]["n"] == 2 and "ANNAHME" in r1[0]["ausladung_aus"] and abs(r1[0]["ausladung"] - 0.30) <= 0.04,
          f"(h) Reihe aus Sweep-Kopf + Parallaxe-Kopf: {[(r['n'], r['u'], r['ausladung'], r['ausladung_aus'][:90]) for r in r1]}")
    pruef(len(r0) == 0, f"ROT (h) ohne Parallaxe nur 1 Kopf -> keine Reihe (Befund 1122zd): {[(r['n'], r['u']) for r in r0]}")
    st_flach = lambda h: dict(d=0.01, streuung=0.02, fotos=5)
    rf, _ = L.balkenkoepfe(P[:, 0], P[:, 1], P[:, 2], Rf, [0, 12, 0, 20], [], 0.3, 19.0, [], dmin, st_flach)
    pruef(len(rf) == 0, f"ROT (h) Parallaxe flach (Farbfleck) -> kein zweiter Kopf: {[(r['n'], r['u']) for r in rf]}")
    # (i) duenne Wand (Sweep < 10 % der besten) wird gemeldet statt still uebergangen
    P1, R1 = szene(np.random.default_rng(7)); d4 = temp_ordner("test_linien_i_"); anlegen(d4, P1, R1)
    sw2 = os.path.join(d4, "eb", "f01_wand"); os.makedirs(sw2, exist_ok=True); np.savez(os.path.join(sw2, "sweep.npz"), P=P1[:200], s=np.ones(200, np.float32), ref=R1[:200], fotos=np.array(["k0.jpg"]))
    EJ = json.load(open(os.path.join(d4, "eb", "ebenen.json"))); e2 = dict(EJ["ebenen"][0], id="f01_wand", fassade="f01", sweep=os.path.join(sw2, "sweep.npz")); EJ["ebenen"].append(e2)
    json.dump(EJ, open(os.path.join(d4, "eb", "ebenen.json"), "w")); FJ = json.load(open(os.path.join(d4, "fa", "fassaden.json"))); FJ["fassaden"].append(dict(FJ["fassaden"][0], id="f01"))
    json.dump(FJ, open(os.path.join(d4, "fa", "fassaden.json"), "w"))
    aus = os.path.join(d4, "linien.json"); r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "linien_bauteile.py"), os.path.join(d4, "obj", "objekt.json"),
                                                            os.path.join(d4, "eb"), os.path.join(d4, "fa"), "--aus", aus, "--ohne_kappa"], capture_output=True, text=True)
    W1 = json.load(open(aus))["fassaden"].get("f01", {}) if os.path.exists(aus) else {}
    pruef("nicht_messbar" in W1 and "WARNUNG" in r.stdout and "nicht_messbar" not in json.load(open(aus))["fassaden"]["f00"], f"(i) duenne Wand f01 gemeldet: {W1.get('nicht_messbar', r.stdout[-200:])[:120]}")


if __name__ == "__main__": sys.exit(main())
