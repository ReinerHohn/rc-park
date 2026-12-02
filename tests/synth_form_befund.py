"""Formklasse: Kuppel (Kugelhaube) gegen Kegel (02.12.2026, Synthetik-Eichung).
Foto = Sockel 2 x 1 m mit Halbkreis-Kuppel (Radius r) obendrauf. Modell A = Kuppel (richtig), Modell B = Kegel (Dreieck, falsch).
Umriss als GEORDNETES Polygon (Sockel unten -> rechte Seite -> Dach -> linke Seite); Fassung vom Vormittag hatte ungeordnete Punkte
(Kuppel halb leer, Kegel Zickzack - Pruefbild), FK1 von 0d9eeec1c war deshalb ungueltig.
Erwartung: B -> 'form falsch' oder Versatz/Urteil am Dach, A -> 'form passt'. Aufruf: python synth_form_befund.py [r ...]"""
import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import test_kante_richtung as T
import kante_signiert as KS

X0, X1, Y0, YD = 0.5, 2.5, 1.0, 2.0      # Sockel; Dach beginnt bei YD


def umriss(dach, n=400):
    """Geordnetes Polygon: unten links -> unten rechts -> hoch rechts -> Dach (rechts nach links) -> runter links."""
    t = np.linspace(0, 1, n)
    unten = np.stack([X0 + (X1 - X0) * t, np.full(n, Y0)], 1)
    rechts = np.stack([np.full(n, X1), Y0 + (YD - Y0) * t], 1)
    links = np.stack([np.full(n, X0), YD - (YD - Y0) * t], 1)
    P = np.vstack([unten, rechts, dach, links])
    return np.column_stack([P, np.full(len(P), T.Z0)])


def kuppel(h, n=400):
    """Halbe Ellipse ueber der Sockelbreite, Hoehe h (h = Breite/2 -> Halbkreis)."""
    a = np.linspace(0, np.pi, n); cx, rx = (X0 + X1) / 2, (X1 - X0) / 2
    return np.stack([cx + rx * np.cos(a), YD + h * np.sin(a)], 1)


def kegel(h, n=400):
    t = np.linspace(0, 1, n); cx = (X0 + X1) / 2
    return np.vstack([np.stack([X1 - (X1 - cx) * t, YD + h * t], 1), np.stack([cx - (cx - X0) * t, YD + h - h * t], 1)])


def szene_k(wahr, modell, seed):
    rng = np.random.default_rng(seed)
    mw = T.maske_poly(T.proj(wahr)); g = np.full((T.H, T.W), 120.0); g[mw] += 80
    g = np.clip(cv2.GaussianBlur(g, (0, 0), 1.0) + rng.normal(0, 3.0, (T.H, T.W)), 0, 255).astype(np.uint8)
    mm = T.maske_poly(T.proj(modell))
    td = np.where(mm, T.Z0, 0.0).astype(np.float32); md = np.where(mm, T.Z0, 12.0).astype(np.float32)
    return KS.messen(g, mm, mm, td, md, T.F, punkte=False)


def lauf(h_foto, h_modell, form_modell, seeds=(1, 2, 3, 4, 5)):
    wahr = umriss(kuppel(h_foto)); mod = umriss(form_modell(h_modell))
    je = {f"f{i}": szene_k(wahr, mod, s) for i, s in enumerate(seeds)}
    return KS.urteil(je), je


if __name__ == "__main__":
    hs = [float(x) for x in sys.argv[1:]] or [1.0, 0.5, 0.3, 0.15]
    fehler = []
    for h in hs:
        for lab, fm, soll in (("A Kuppel (richtig)", kuppel, "form passt"), ("B Kegel  (falsch)", kegel, "form falsch")):
            u, je = lauf(h, h, fm)
            jr = u.get("je_richtung_urteil") or {}
            print(f"h={h:4.2f} {lab}: form_urteil={u.get('form_urteil')} c={u.get('form_c_px')} schwelle={u.get('form_schwelle_px')} "
                  f"urteil={u.get('urteil')} d_m={u.get('d_m')} oben={ (jr.get('oben') or {}).get('d_m') }")
            if u.get("form_urteil") != soll: fehler.append(f"h={h} {lab}: {u.get('form_urteil')} statt {soll}")
    print("FEHLER: " + str(len(fehler)) + ("".join("\n  " + f for f in fehler)))
    sys.exit(1 if fehler else 0)
