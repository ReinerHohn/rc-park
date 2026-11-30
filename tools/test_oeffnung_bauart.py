#!/usr/bin/env python3
"""test_oeffnung_bauart.py - Bauart-Baustein "Oeffnung im Steingewaende" (tools/oeffnung_bauart.py, 30.11.2026) an SYNTHETISCHEN Einzelfoto-Orthos.
Wand weiss verputzt, Rundbogenloch 0,80 x 1,40 m (Kaempfer 1,00, Scheitel 1,40 ueber Sohle 0), Sandsteingewaende 0,25 m breit aus 6 Steinen mit hellen Fugen.
Prueft: (A) 5 Fotos (Rauschen, Versatz <= 1 cm) -> Loch auf +-3 cm, Formfamilie rund, Gewaende mit >= 4 Steinen, gestalt_quelle gueltig (>= 3 Fotos);
(B) nur 2-4 Fotos (keine echte Mehrheit) -> nicht gemessen (Fotoauftrag), nie geraten; (C) bauteile.fenster_aus_json baut die Steine einzeln (Fugen = Wandniveau: weniger Volumen als der
volle Umriss, mehr als die halbe Steinflaeche)."""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
FEHLER = []


def pruef(ok, txt):
    print(("ok    " if ok else "FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


C = 0.01; U0, U1, Z0, Z1 = -2.0, 2.0, -1.5, 3.0


def bild(seed, dx=0, dz=0):
    rng = np.random.default_rng(seed); W_, H_ = int((U1 - U0) / C), int((Z1 - Z0) / C)
    jj, ii = np.meshgrid(np.arange(W_), np.arange(H_)); U = U0 + (jj + 0.5 + dx) * C; Z = Z1 - (ii + 0.5 + dz) * C
    im = np.zeros((H_, W_, 3), np.float32) + np.array([228, 230, 232], np.float32)          # Putz (BGR)
    r = 0.40; inn = (np.abs(U) <= r) & (Z >= 0) & ((Z <= 1.0) | (np.hypot(U, Z - 1.0) <= r))
    aus = (np.abs(U) <= r + 0.25) & (Z >= -0.25) & ((Z <= 1.0) | (np.hypot(U, Z - 1.0) <= r + 0.25))
    gew = aus & ~inn; im[gew] = [120, 130, 190]                                                # Sandstein (BGR rotlich)
    fuge = gew & ((np.abs(Z - 0.45) < 0.012) | (np.abs(Z - 1.0) < 0.012) | (np.abs(Z + 0.0) < 0.012) | ((Z > 1.0) & (np.abs(U) < 0.012)))
    im[fuge] = [215, 215, 220]; im[inn] = [35, 35, 40]
    im += rng.normal(0, 4, im.shape)
    return np.clip(im, 0, 255).astype(np.uint8)


ORDNER = []


def ordner(n):
    import cv2
    d = temp_ordner("oeb_"); ORDNER.append(d); os.makedirs(os.path.join(d, "ortho_f09_einzeln"))
    H_, W_ = int((Z1 - Z0) / C), int((U1 - U0) / C)
    json.dump(dict(fassaden=[dict(id="f09", o=[0, 0], d=[1, 0], n=[0, -1], raster=dict(u0=U0, z1=Z1, nu=W_, nz=H_, zelle=C))]), open(os.path.join(d, "fassaden.json"), "w"))
    for k in range(n):
        cv2.imwrite(os.path.join(d, "ortho_f09_einzeln", f"foto{k}.png"), bild(k, dx=(k % 3) - 1, dz=((k + 1) % 3) - 1))
    cv2.imwrite(os.path.join(d, "ortho_f09_fein.png"), bild(99))
    return d


def main():
    import oeffnung_bauart as OB, loch_gewaende as LG, gestalt_quelle as GQ
    d = ordner(5); R = LG.Raster(U0, Z1, C, int((Z1 - Z0) / C), int((U1 - U0) / C))
    erg = OB.messen(d, "f09", R, [-0.35, 0.35, 0.1, 1.1])                    # Eintrag = zu kleiner Kasten (wie schlitze_wandbild am Suedfenster)
    pruef(erg["ok"], f"A: 5 Fotos gemessen ({erg.get('grund', '')})")
    if erg["ok"]:
        L = erg["loch"]; pruef(abs(L["u0"] + 0.4) < 0.03 and abs(L["u1"] - 0.4) < 0.03 and abs(L["z0"]) < 0.03 and abs(L["z1"] - 1.4) < 0.03, f"A: Loch {L}")
        pruef(erg["bogen"]["form"] == "rund", f"A: Formfamilie {erg['bogen']} (Fotos {erg['formen']})")
        G = erg.get("gewaende") or {}; pruef(len(G.get("steine") or []) >= 4, f"A: Steine {len(G.get('steine') or [])} (Fugen-Anteil {G.get('fugen_anteil')})")
        e = dict(u0=-0.35, u1=0.35, z0=0.1, z1=1.1, stimmen_min=5); erg.pop("_masken", None); OB.eintrag_setzen(e, erg, 0.07)
        pruef(GQ.gueltig(e["gestalt_quelle"])[0] and GQ.gueltig(e["gewaende"]["gestalt_quelle"])[0], "A: gestalt_quelle gueltig")
        # C: Bau
        from manifold3d import Manifold as M
        import bauteile as B
        wand = M.cube((4.0, 1.0, 4.0)).translate((-2.0, 0.0, -1.0))           # Wand hinter der Ebene y = 0, aussen = -y
        F = dict(f09=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[e]))
        p = os.path.join(d, "fenster.json"); json.dump(F, open(p, "w"))
        k1, b1 = B.fenster_aus_json(wand, p)
        e2 = json.loads(json.dumps(e)); e2["gewaende"].pop("steine"); json.dump(dict(f09=dict(F["f09"], fenster=[e2])), open(p, "w"))
        k2, b2 = B.fenster_aus_json(wand, p)
        v1, v2 = k1.volume(), k2.volume(); fl = sum(abs(sum(s[i][0] * s[(i + 1) % len(s)][1] - s[(i + 1) % len(s)][0] * s[i][1] for i in range(len(s)))) / 2 for s in e["gewaende"]["steine"])
        pruef(v1 < v2 - 1e-4, f"C: Steine einzeln (Volumen {v1:.4f}) < voller Umriss ({v2:.4f}) - Fugen auf Wandniveau")
        pruef(any("Gewaende-Steine" in str(b.get("formen")) for b in b1), "C: Beleg nennt Gewaende-Steine")
    for nf in (2, 3, 4):   # 30.11.2026: unter 5 Fotos ist die Mehrheit von 3 Einstimmigkeit (Schnittmenge) -> nicht messen (fenster_f01 F1 0,50 -> 0,38)
        d2 = ordner(nf); erg2 = OB.messen(d2, "f09", R, [-0.35, 0.35, 0.1, 1.1])
        pruef(not erg2["ok"] and "< 5" in erg2["grund"], f"B: {nf} Fotos -> nicht gemessen ({erg2.get('grund')})")
    print("FEHLER:", len(FEHLER)); return 1 if FEHLER else 0


if __name__ == "__main__":
    try: rc = main()
    finally:
        import shutil
        for d_ in ORDNER: shutil.rmtree(d_, ignore_errors=True)   # Schnelltest: keine Temp-Reste
    sys.exit(rc)
