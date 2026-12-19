#!/usr/bin/env python3
"""test_seiten_blickschraege.py - OEFFNUNGSSEITEN tiefer Fenster aus der Blickschraege (laibung_aus_fotos.seiten_fenster, 19.12.2026, Auftrag P0-C).

Verwandt: tools/test_hoehe_blickschraege.py (gleiche Gerade fuer waagerechte Kanten), tools/test_laibung_aus_fotos.py (Hinterkante/Tiefe der Laibung),
tools/test_nische_bogenachse.py (Lage im Blendbogen, nicht Breite).
Befund (Bogenfenster Nord f00 z 23,5-25,4, Kurzkette 092236; Agent fenster-lage-1219): Lage stimmt, BREITE nicht - Modell links 0,67 / rechts 0,55 m. Die Seiten
kamen aus dem fusionierten Wandbild (Messflaeche 0,4 m vor der Oeffnung) und mischen Vorderkante und Laibungs-Hinterkante. Tiefen-Sweep am Echtfoto: Fotos von
aussen sehen die Vorderkante (Steigung 0,59-0,66 = Sturz-Vorderkante), Fotos, die die Laibung sehen, die Hinterkante (Steigung ~1,05 = Laibungstiefe).
Erwartung (synthetisch; Kameras alle LINKS vom Fenster wie am Nordturm, 14 Stueck 18-70 m; Fenster wahr u -0,30..+0,38, Vorderkante 0,62 m, Hinterkante 1,04 m
hinter w = 0; Wandbild-Werte -0,34 / +0,30):
  A linke Seite (Fotos von aussen): Vorderkante -0,30 +- 0,02, Steigung 0,62 +- 0,05 -> q.u0, Art 'vorderkante'.
  B rechte Seite (alle Fotos sehen die Laibung): Vorderkante NICHT gemessen -> u1 bleibt 0,30, Hinterkante nur Beleg, Urteil nennt den Fotoauftrag
    (SEITE_HINTERKANTE_ERSATZ False: Bild 113205 zeigt die Hinterkante nicht als Seite). B2 mit Ersatz an: u1 = Hinterkante, Urteil nennt die ANNAHME.
  C Rundbogen: Kaempfer = Scheitel - halbe NEUE Breite.
  D Kante im Feld ist die HINTERKANTE (Steigung 1,04 = Laibung): keine Vorderkante (fehler), Seite faellt auf die gemessene Hinterkante bzw. bleibt.
  E nur 2 Fotos von aussen, keine Hinterkante -> nichts geaendert, Fotoauftrag im Urteil.
  F flache Laibung (< 0,3 m) -> nichts gemessen, Eintrag unveraendert (f03-Schlitz).
  G Verschiebung > SEITE_AEND_MAX -> nicht uebernommen.
< 10 s, nur CPU. Rote Probe: --alt = Stand vor dem Fix (seiten_fenster nicht aufgerufen) muss A, B, C ROT zeigen.
"""
import sys, os, copy, argparse, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import laibung_aus_fotos as LA

ALT = "--alt" in sys.argv
C = 0.01; S_REF = -0.40; F = 0
A_ARGS = argparse.Namespace(min_fotos=3, k_spanne=0.1, staerke_rel=0.4)
U_V, T_V, U_H, T_H = -0.30, 0.62, 0.38, 1.04


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def kameras(n=14, links=True):
    rng = np.random.default_rng(5); K = {}
    for i, cw in enumerate(np.linspace(18, 70, n)):
        cu = float(rng.uniform(-14, -1.5)) if links else float(rng.uniform(1.5, 14)); K[f"k{i:02d}"] = (cu, float(cw), 1.5)
    return K


def u_obs(K, u, T):
    """Lage, in der eine senkrechte Kante (u, T hinter w = 0) auf der Abtastebene w = S_REF erscheint."""
    Cu, Cw, _ = K; return Cu + (u - Cu) * (Cw - S_REF) / (Cw + T)


def feld(ua, ue, kante, innen_rechts, seed, hoehe=1.0):
    """Feld (Zeilen z, Spalten u ab ua): aussen hell (200), innen (Oeffnung) dunkel (60); innen_rechts: Oeffnung rechts der Kante (linke Seite)."""
    from scipy import ndimage as ndi
    rng = np.random.default_rng(seed); uu = ua + C * (np.arange(int(round((ue - ua) / C))) + 0.5)
    g = np.where(uu >= kante, 60.0, 200.0) if innen_rechts else np.where(uu <= kante, 60.0, 200.0)
    G = np.repeat(g[None, :], int(hoehe / C), axis=0) + rng.normal(0, 3.0, (int(hoehe / C), len(uu)))
    return np.clip(ndi.gaussian_filter(G, 0.8), 1, 255).astype(np.uint8)


def fenster(T_ab_wand=0.64):
    return dict(u0=-0.34, u1=0.30, z0=23.5, z1=25.38, bogen=dict(form="rund", kaempfer=25.06, scheitel=25.38), laibung=dict(tiefe_ab_wand=T_ab_wand),
                nische=dict(u0=-1.05, u1=1.05, z0=23.5, z1=25.9))


def felder_links(KK, T_kante=T_V, u_kante=U_V, n=None):
    ua, ue = -0.34 - 0.25, -0.34 + 0.15; out = {}
    for i, (k, K) in enumerate(list(KK.items())[:n]): out[k] = (feld(ua, ue, u_obs(K, u_kante, T_kante), True, i), ua, S_REF)
    return out


def lauf(q, fs, kh, wb=-0.40):
    if ALT: return []
    return LA.seiten_fenster(q, fs, KK, C, A_ARGS, w_bezug=wb, kante_hinten=kh)


KK = kameras()


def main():
    print("A/B/C: linke Seite Vorderkante aus Fotos von aussen, rechte Seite gemessene Hinterkante")
    q = fenster(); lauf(q, dict(links=felder_links(KK)), dict(rechts=U_H)); sf = q.get("seiten_fotos") or {}
    pruef(abs(q["u0"] - U_V) <= 0.02, f"A u0 {q['u0']:+.3f} (Soll {U_V:+.2f} +- 0,02, Wandbild -0,34)")
    pruef(abs(((sf.get("links") or {}).get("tiefe") or 0) - T_V) <= 0.05 and (sf.get("links") or {}).get("art") == "vorderkante",
          f"A Steigung {(sf.get('links') or {}).get('tiefe')} m (Soll {T_V} +- 0,05), Art {(sf.get('links') or {}).get('art')}")
    pruef(q["u1"] == 0.30 and (ALT or ((sf.get("rechts") or {}).get("hinterkante") == U_H and "Fotoauftrag" in str((sf.get("rechts") or {}).get("urteil")))),
          f"B u1 {q['u1']:+.3f} bleibt (Hinterkante nur Beleg), Urteil {(sf.get('rechts') or {}).get('urteil')}")
    LA.SEITE_HINTERKANTE_ERSATZ = True; q2 = fenster(); lauf(q2, dict(links=felder_links(KK)), dict(rechts=U_H)); LA.SEITE_HINTERKANTE_ERSATZ = False
    pruef(abs(q2["u1"] - U_H) <= 0.005 and "ANNAHME" in str(((q2.get("seiten_fotos") or {}).get("rechts") or {}).get("urteil")), f"B2 Ersatz an: u1 {q2['u1']:+.3f} (Soll {U_H:+.2f}, ANNAHME)")
    kp = q["bogen"]["kaempfer"]; soll = q["bogen"]["scheitel"] - 0.5 * (q["u1"] - q["u0"])
    pruef(abs(kp - soll) <= 0.002 and abs(kp - 25.06) > 0.01, f"C Kaempfer {kp} (Soll {soll:.3f} = Scheitel - halbe neue Breite)")

    print("D: Kante im Feld ist die Hinterkante (Steigung 1,04) -> keine Vorderkante")
    q = fenster(); lauf(q, dict(links=felder_links(KK, T_kante=T_H, u_kante=-0.32)), {}); sf = q.get("seiten_fotos") or {}
    pruef(q["u0"] == -0.34 and (ALT or bool((sf.get("links") or {}).get("fehler"))),
          f"D u0 {q['u0']} bleibt -0,34, Grund {(sf.get('links') or {}).get('fehler')}")

    print("E: nur 2 Fotos von aussen, keine Hinterkante -> nichts geaendert, Fotoauftrag")
    q = fenster(); lauf(q, dict(links=felder_links(KK, n=2)), {}); sf = q.get("seiten_fotos") or {}
    pruef(q["u0"] == -0.34 and q["u1"] == 0.30 and (ALT or "Fotoauftrag" in str((sf.get("rechts") or {}).get("urteil"))),
          f"E unveraendert {q['u0']}/{q['u1']}, Urteil rechts {(sf.get('rechts') or {}).get('urteil')}")

    print("F: flache Laibung -> nicht gemessen")
    q = fenster(T_ab_wand=0.06); q0 = copy.deepcopy(q); lauf(q, dict(links=felder_links(KK)), dict(rechts=U_H))
    pruef(q == q0, "F Eintrag unveraendert")

    print("G: Verschiebung > SEITE_AEND_MAX -> nicht uebernommen")
    q = fenster(); lauf(q, {}, dict(rechts=0.30 + LA.SEITE_AEND_MAX + 0.05))
    pruef(q["u1"] == 0.30, f"G u1 {q['u1']} bleibt 0,30")

    print(("ALT" if ALT else "NEU") + f": {F} Fehler")
    return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
