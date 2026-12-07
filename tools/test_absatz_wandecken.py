#!/usr/bin/env python3
"""test_absatz_wandecken.py - synthetischer Test (07.12.2026, Befund ABW107 Schwabentor-1122: obere Turmecken 0,24-0,38 m innen, Abweichungsfinder main1206d
#4/#11) fuer den ABSATZ (Ruecksprung) des Turmkoerpers aus Fotokanten:
  dach_punkte.wandecken_profil / absatz_aus_profil  senkrechte Turmkanten je Hoehe aus Silhouettenstrahlen (Hoehe je Strahl an der Kante, nicht die Zeilenhoehe)
                                                    -> Stufe je Ecke (Bruchstelle + Versatz aus >= 3 Fotos), gemeinsame Bruchstelle aus >= 3 Ecken;
  turm_vektor.absatz_ecken / wand_teil              Wandprisma unten bis zur Bruchstelle, darueber das Prisma der oberen Ecken (gestuft statt lotrecht);
  bauteile.wandversatz_fassade                      'wandversatz_abschnitt' gilt nur fuer Anfragen MIT Hoehe in seinem Abschnitt (Ortsteine/Umgang), sonst unveraendert;
  ortsteine.ecke_gesetzt                            Ecke je Stein (Hoehe des Steins) - Ortsteine ueber dem Absatz enden an der oberen Ecke.
ROT-Proben: lotrechter Turm -> kein Absatz; gleichmaessiger Anzug (0,4 m ueber 20 m) -> kein Absatz (keine Stufe); Stufe an nur 2 Ecken -> kein Absatz.
Synthetisch, < 30 s, ohne Daten."""
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dach_punkte as DP

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)

H = 5.2; ZA = 28.5; ZK = 34.0                                       # Wand halb, Absatzhoehe, Wandkopf
UNTEN = np.array([[-H, -H], [H, -H], [H, H], [-H, H]])             # Ecken ccw: (-,-) (+,-) (+,+) (-,+)
# obere Ecken: je Ecke eigener Versatz (wie am Schwabentor: Seiten verschieden tief), alle nach innen
VERSATZ = np.array([[0.30, 0.10], [-0.40, 0.05], [-0.25, -0.30], [0.15, -0.20]])
OBEN = UNTEN + VERSATZ


def kamera(az, dist=30.0, h=1.7, f=1100.0, W=1600, Hh=1200, ziel=24.0):
    C = np.array([dist * np.cos(az), dist * np.sin(az), h]); z = np.array([0, 0, ziel]) - C; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z]); t = -R @ C
    return dict(name=f"k{int(np.degrees(az)):03d}_{int(dist)}", R=R, t=t, f=f, cx=W / 2, cy=Hh / 2, k1=0.0, W0=W, H0=Hh, C=C)


def prismen(unten, oben, za, zk):
    """Liste von (Grundriss, z0, z1): unterer Teil bis za, oberer bis zk (oben None = lotrecht)."""
    if oben is None: return [(unten, 0.0, zk)]
    return [(unten, 0.0, za), (oben, za, zk)]


def maske(k, teile):
    m = np.full((k["H0"], k["W0"]), 255, np.uint8)                     # 255 = Himmel (wie Cache umriss_*.png: > 127 Himmel)
    for P, z0, z1 in teile:
        Q = np.array([[x, y, z] for z in (z0, z1) for x, y in P])
        u, v, zc = DP.proj(Q, k, 1.0)
        if (zc <= 0).any(): continue
        cv2.fillConvexPoly(m, cv2.convexHull(np.stack([u, v], 1).round().astype(np.int32)), 0)
    return m


def kameras(tmp, teile, tag):
    ks = []
    for i in range(24):
        for d_ in (26.0, 38.0):
            k = kamera(np.radians(7 + i * 15 + (5 if d_ > 30 else 0)), dist=d_)
            p = os.path.join(tmp, f"umriss_{tag}_{k['name']}.png"); cv2.imwrite(p, maske(k, teile)); k["maske"] = p; ks.append(k)
    return ks


def messen(ks, zk):
    kk = []
    for k in ks:
        m = cv2.imread(k["maske"], cv2.IMREAD_GRAYSCALE); kk.append((k, m.shape[1] / k["W0"], m <= 127))
    O, D, Fo = DP.wandecken_strahlen(kk, np.zeros(2), zk + 1.0, 18.0, zk)
    prof = DP.wandecken_profil(O, D, Fo, [np.array(p, float) for p in UNTEN], 20.0, zk)
    return prof, DP.absatz_aus_profil(prof)


def main():
    from pfade import temp_ordner
    tmp = temp_ordner("test_absatz_wandecken_")
    # ---- 1. Turm mit Absatz bei z 28,5
    ks = kameras(tmp, prismen(UNTEN, OBEN, ZA, ZK), "abs")
    prof, A = messen(ks, ZK)
    pruef(A.get("gueltig"), f"Absatz erkannt ({A.get('grund')})")
    if A.get("gueltig"):
        pruef(abs(A["z"] - ZA) <= DP.ABSATZ_DZ + 0.05, f"Bruchstelle z {A['z']} (wahr {ZA}, +- ein Band {DP.ABSATZ_DZ} m)")
        fe = [float(np.linalg.norm(np.array(e["versatz"]) - v)) for e, v in zip(A["ecken"], VERSATZ)]
        pruef(max(fe) <= 0.06, f"Versatz je Ecke {[e['versatz'] for e in A['ecken']]} (wahr {VERSATZ.tolist()}), Fehler max {max(fe):.3f} m")
        pruef(all(e["fotos_unten"] >= 3 and e["fotos_oben"] >= 3 for e in A["ecken"]), "jede Ecke unten und oben aus >= 3 Fotos")
    # ---- 2. ROT-Proben: lotrecht / gleichmaessiger Anzug / Stufe nur an 2 Ecken -> kein Absatz
    _, A0 = messen(kameras(tmp, prismen(UNTEN, None, ZA, ZK), "lot"), ZK)
    pruef(not A0.get("gueltig"), f"ROT-Probe lotrechter Turm -> kein Absatz ({A0.get('grund')})")
    anz = []
    for z0 in np.arange(0.0, ZK, 1.0):                                   # Anzug: je 1 m eine Scheibe, 0,4 m ueber 20 m nach innen
        s = 0.02 * max(0.0, z0 - 14.0); anz.append((UNTEN * (1 - s / H), z0, z0 + 1.0))
    _, A1 = messen(kameras(tmp, anz, "anz"), ZK)
    pruef(not A1.get("gueltig"), f"ROT-Probe gleichmaessiger Anzug (keine Stufe) -> kein Absatz ({A1.get('grund')})")
    O2 = UNTEN.copy(); O2[1] += VERSATZ[1]; O2[2] += VERSATZ[2]
    _, A2 = messen(kameras(tmp, prismen(UNTEN, O2, ZA, ZK), "zwei"), ZK)
    pruef(not A2.get("gueltig"), f"ROT-Probe Stufe nur an 2 von 4 Ecken -> kein Absatz ({A2.get('grund')})")
    # ---- 3. Bau: turm_vektor gestuft
    import turm_vektor as TV
    NW = ([0, -1.0], [1.0, 0], [0, 1.0], [-1.0, 0])                     # Waende -y, +x, +y, -x; Ecke k = Wand k / Wand k+1 (wie massliste)
    T = dict(ecken=np.roll(UNTEN, -1, 0).tolist(), wandkopf=dict(z=ZK), umlauf=["f00", "f01", "f02", "f03"],
             waende=[dict(fassade=f"f{i:02d}", n=n, o=(H * np.array(n)).tolist(), w=0.0) for i, n in enumerate(NW)])
    if A.get("gueltig"):
        AB, warum = TV.absatz_ecken(T, A)
        pruef(AB is not None and AB.get("gueltig"), f"Absatz in die Massliste uebernommen ({warum})")
        if AB:
            T["absatz"] = AB
            k = TV.wand_teil(T)
            def flaeche(z):
                s = k.slice(z); return s.area()
            fu, fo = flaeche(20.0), flaeche(31.0); wu = float(np.prod(2 * H * np.ones(2)))
            def poly_fl(P): P = np.asarray(P); return 0.5 * abs(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
            pruef(abs(fu - wu) < 0.05, f"Schnitt z 20: {fu:.2f} m2 = unten {wu:.2f}")
            # Toleranz 1,2 m2 = Umfang ~40 m x 3 cm (obere Ecken absolut aus der Silhouette, Versatzfehler je Ecke <= 6 cm, s. oben)
            pruef(abs(fo - poly_fl(OBEN)) < 1.2 and np.allclose(np.sort(np.round(AB["ecken_oben"], 1), 0), np.sort(np.round(OBEN, 1), 0), atol=0.11), f"Schnitt z 31: {fo:.2f} m2 = obere Ecken {poly_fl(OBEN):.2f} (gestuft, nicht lotrecht)")
            pruef(len(k.decompose()) == 1, "Turmkoerper ein Stueck")
            pruef(np.allclose(TV.ecken_bei(T, ZK), AB["ecken_oben"]) and np.allclose(TV.ecken_bei(T, 10.0), T["ecken"]), "ecken_bei: Kopf = obere Ecken, unten = Ebenenschnitt")
            # Wandversatz je Abschnitt (fuer Ortsteine/Umgang): eine Wand mit Ruecksprung
            ka = TV.abschnitt_korrekturen(T)
            pruef(len(ka) >= 3 and all(x["art"] == "wandversatz_abschnitt" and x["z0"] == AB["z"] for x in ka), f"{len(ka)} Abschnitt-Korrekturen ab z {AB['z']}")
    T0 = dict(ecken=UNTEN.tolist(), wandkopf=dict(z=ZK)); k0 = TV.wand_teil(T0)
    pruef(abs(k0.slice(31.0).area() - 4 * H * H) < 0.05, "ohne Absatz: Wandprisma lotrecht wie bisher")
    # ---- 4. bauteile.wandversatz_fassade: Abschnitt nur mit Hoehe
    import json, bauteile as B
    kj = os.path.join(tmp, "schleife_korrekturen.json")
    json.dump(dict(korrekturen=[dict(art="wandversatz", o=[H, 0], n=[1.0, 0], w_soll=-0.1, z0=-0.05, z1=ZK),
                                dict(art="wandversatz_abschnitt", o=[H, 0], n=[1.0, 0], w_soll=-0.45, z0=ZA, z1=ZK)]), open(kj, "w"))
    w_ohne = B.wandversatz_fassade(kj, [H, 0], [1.0, 0]); w_unten = B.wandversatz_fassade(kj, [H, 0], [1.0, 0], z=(20.0, 21.0))
    w_oben = B.wandversatz_fassade(kj, [H, 0], [1.0, 0], z=(30.0, 30.4))
    pruef(abs(w_ohne + 0.1) < 1e-9 and abs(w_unten + 0.1) < 1e-9 and abs(w_oben + 0.45) < 1e-9,
          f"wandversatz_fassade: ohne Hoehe {w_ohne}, unten {w_unten}, oben {w_oben} (erwartet -0,1/-0,1/-0,45)")
    # ---- 4b. Generator: korrekturen_aus_json darf 'wandversatz_abschnitt' NICHT als Kasten anwenden (Kurzkette 2, 07.12.: KeyError 'd', Generator abgestuerzt)
    try:
        kj2 = os.path.join(tmp, "nur_abschnitt.json"); json.dump(dict(korrekturen=[json.load(open(kj))["korrekturen"][1]]), open(kj2, "w"))
        kb, bel = B.korrekturen_aus_json(k0, kj2); kb_ok = abs(kb.volume() - k0.volume()) < 1e-6
    except Exception as x_: kb_ok = False; bel = f"{type(x_).__name__}: {x_}"
    pruef(kb_ok, f"korrekturen_aus_json mit Abschnitt-Eintrag: kein Absturz, Koerper unveraendert ({'ok' if kb_ok else bel})")
    # ---- 5. Ortsteine: Ecke je Stein
    import ortsteine as OS
    Fa = dict(id="fa", o=[0, H], d=[1.0, 0], n=[0, 1.0]); Nb = dict(id="fb", o=[H, 0], d=[0, 1.0], n=[1.0, 0])
    Ku = dict(u_kante=H, z0=20.0, z1=21.0); Ko = dict(u_kante=H, z0=30.0, z1=30.4)
    uu = OS.ecke_gesetzt(Fa, Ku, [Fa, Nb], kj)[0]; uo = OS.ecke_gesetzt(Fa, Ko, [Fa, Nb], kj)[0]
    pruef(abs(uu - (H - 0.1)) < 1e-6 and abs(uo - (H - 0.45)) < 1e-6, f"Ortstein-Ecke unten u {uu:.3f}, oben u {uo:.3f} (erwartet {H - 0.1:.2f} / {H - 0.45:.2f})")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
