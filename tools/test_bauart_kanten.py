#!/usr/bin/env python3
"""test_bauart_kanten.py - erwartete Kanten je Baustein (tools/bauart_kanten.py) + Messung je erwarteter Kante (kante_signiert.messen erwartet=).
Methodenwechsel 03.12.2026 Schritt 2 "Kantenwahl aus der Bauart". Synthetisch, Lochkamera frontal (Wand Z=10 m, f 1500 px), Masslisten wie der Generator.
Faelle (je ALT = ohne erwartete Kanten, NEU = mit; ALT muss scheitern, NEU treffen, richtiges Modell ohne neuen Befund):
  A Rundbogen-/Rechteckfenster in Mauerwerk mit Rahmen + Laibung (besonnte Laibung = Doppelkante hell/dunkel): Modell rechts 3 cm zu schmal.
    ALT: Doppelkante = Streifen -> kein Urteil. NEU: Laibung erwartet (Abstand aus der Geometrie) -> +0,03 m.
  B Uhr auf Putz mit konzentrischen Ringen (heller Aussenring vor dunklem Zifferblatt, Modell = flache Scheibe): Radius 3 cm zu klein.
    ALT: misst die staerkere Ringkante (falsches Vorzeichen) bzw. Streifen. NEU: Ringkante erwartet (Suchfenster bis zur halben Distanz, kein Streifen) -> -0,03 m.
  C Ortstein unter einem flachen Band (Nachbarteil ohne Tiefenstufe, Fotokante des Steins schwach): ALT nimmt die Bandkante 0,12 m hoeher ('zu klein'),
    NEU: Bandkante gehoert dem Nachbarn (Nachbarregel) -> kein Befund.
  D Gemalte Fuge neben einer Bandkante (keine erwartete Kante): bleibt Streifen -> kein Urteil (Fugen = Kanten, die zu keiner erwarteten passen).
Laufzeit < 10 s (GPU, wenn vorhanden; der CPU-Weg ist in tools/test_kante_gpu.py bitgleich geprueft). rc 0 = alles gruen, 1 = Fehler.
Aufruf: tools/py tools/test_bauart_kanten.py"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import bauart_kanten as BK, kante_signiert as KS, pfade as PF

F = 1500.0; CX, CY = 800.0, 600.0; W, H = 1600, 1200; Z0 = 10.0; TOL = 0.01
KAM = dict(R=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]), t=np.zeros(3), f=F, cx=CX, cy=CY, tr=None)   # Welt (u, Tiefe, Hoehe) -> Kamera
FASSADE = dict(o=[0.0, Z0], d=[1.0, 0.0], n=[0.0, -1.0])                                                     # Fassade w = 0 bei Tiefe Z0, n zur Kamera
fehler = []


def px(u, z, tiefe):
    return np.stack([F * np.asarray(u) / tiefe + CX, -F * np.asarray(z) / tiefe + CY], -1)


def poly(P):
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.round(np.asarray(P) * 16).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=4); return m.astype(bool)


def recht(u0, u1, z0, z1, tiefe=Z0):
    return poly(px([u0, u1, u1, u0], [z0, z0, z1, z1], tiefe))


def scheibe(u, z, r, tiefe=Z0, n=720):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); return poly(px(u + r * np.cos(a), z + r * np.sin(a), tiefe))


def foto(g, seed):
    rng = np.random.default_rng(seed)
    return np.clip(cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0) + rng.normal(0, 2.0, (H, W)), 0, 255).astype(np.uint8)


def mauerwerk(seed=3, fugen=True):
    """Wand 120 mit Steinkoernung und (fugen) Lagerfugen alle 0,3 m (dunkel, 2 cm) - Mauerwerk; ohne Fugen = Putz."""
    rng = np.random.default_rng(seed); g = np.full((H, W), 120.0, np.float32)
    t_ = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.5); g += t_ * (6.0 / max(float(t_.std()), 1e-6))
    for zf in (np.arange(-2.0, 2.0, 0.3) if fugen else []): g[recht(-6, 6, zf, zf + 0.02)] -= 35.0
    return g


def erwartet(masslisten, teil_ecken, md):
    d = PF.temp_ordner(prefix="bk_test_")   # Datenplatte, beim Ende entfernt
    for datei, feld, liste in masslisten: json.dump(dict(fassaden={"t": dict(FASSADE, **{feld: liste})}), open(os.path.join(d, datei), "w"))
    K = BK.kanten_objekt(d); eig, _ = BK.kanten_zone(K, teil_ecken)
    return K, BK.kantenkarte(K, KAM, (H, W), (0, 0), eigen=eig, md=md)


def ecken(u0, u1, z0, z1, w=0.0):
    return np.array([[u, Z0 - w, z] for u in (u0, u1) for z in (z0, z1)])


def dm(r, richtung, feld="d_m"):
    return None if not r else ((r.get("je_richtung") or {}).get(richtung) or {}).get(feld)


def pruef(name, ist, soll):
    ok = (ist is None) if soll is None else (ist is not None and abs(ist - soll) <= TOL)
    print(f"  {'OK ' if ok else 'ROT'} {name}: soll {soll if soll is None else f'{soll:+.3f}'}, ist {ist}")
    if not ok: fehler.append(f"{name}: soll {soll}, ist {ist}")


# ---- A Fenster mit Rahmen + Laibung in Mauerwerk
def fall_a(s):
    u0, u1, z0, z1, tf = 1.0, 2.0, -0.6, 0.6, 0.3
    g = mauerwerk(); vorn, hinten = recht(u0, u1, z0, z1), recht(u0, u1, z0, z1, Z0 + tf)
    g[vorn] = 205.0; g[hinten] = 165.0                                                   # besonnte Laibung (hell), Innenraum mittel
    gray = foto(g, 7)
    u1m = u1 - s; vm, hm = recht(u0, u1m, z0, z1), recht(u0, u1m, z0, z1, Z0 + tf)
    teil = recht(-4, 4, -2, 2) & ~vm
    td = np.where(teil, Z0, 0.0).astype(np.float32)
    md = np.where(teil, Z0, np.where(hm, Z0 + tf + 2.0, np.where(vm, Z0 + 0.5 * tf, 30.0))).astype(np.float32)
    K, E = erwartet([("fenster_auto.json", "fenster", [dict(u0=u0, u1=u1m, z0=z0, z1=z1, tiefe=tf)])], ecken(u0 - 0.3, u1m + 0.3, z0 - 0.3, z1 + 0.3), md)
    return KS.messen(gray, teil, teil, td, md, F), KS.messen(gray, teil, teil, td, md, F, erwartet=E), K, E


# ---- B Uhr mit konzentrischen Ringen (Modell flache Scheibe)
def fall_b(s):
    uc, zc, ra, band = -1.5, 0.0, 0.6, 0.08
    g = mauerwerk(fugen=False); g[scheibe(uc, zc, ra, Z0 - 0.05)] = 210.0; g[scheibe(uc, zc, ra - band, Z0 - 0.05)] = 60.0
    gray = foto(g, 8)
    ram = ra + s; sm = scheibe(uc, zc, ram, Z0 - 0.05)
    td = np.where(sm, Z0 - 0.05, 0.0).astype(np.float32); md = np.where(sm, Z0 - 0.05, Z0).astype(np.float32)
    U = dict(u=uc, z=zc, d_aussen=2 * ram, vektor=dict(ra=ram, band=dict(r_g1=ram, r_g0=ram - band)))
    K, E = erwartet([("uhren_auto.json", "uhren", [U])], ecken(uc - ram, uc + ram, zc - ram, zc + ram, 0.05), md)
    return KS.messen(gray, sm, sm, td, md, F), KS.messen(gray, sm, sm, td, md, F, erwartet=E), K, E


# ---- C Ortstein unter flachem Band (Nachbarteil ohne Tiefenstufe)
def fall_c():
    g = mauerwerk(); st = recht(0.0, 0.8, 0.0, 0.4, Z0 - 0.05); g[st] += 3.0                 # verwitterter Stein: kaum Kontrast zur Wand
    g[recht(-0.5, 1.5, 0.52, 0.8)] = 215.0                                               # helles Band 0,12 m ueber dem Stein, buendig (keine Tiefenstufe)
    gray = foto(g, 9)
    td = np.where(st, Z0 - 0.05, 0.0).astype(np.float32); md = np.where(st, Z0 - 0.05, Z0).astype(np.float32)
    K, E = erwartet([("ortsteine_auto.json", "kanten", [dict(u_kante=0.0, z0=0.0, z1=0.8, lagen=2, lang_m=0.8, kurz_m=0.5, vorsprung_m=0.05, richtung=1)]),
                     ("linien_auto.json", "bauteile", [dict(u0=-0.5, u1=1.5, z0=0.52, z1=0.8, ausladung=0.0)])], ecken(0.0, 0.8, 0.0, 0.4, 0.05), md)
    return KS.messen(gray, st, st, td, md, F), KS.messen(gray, st, st, td, md, F, erwartet=E), K, E


# ---- D gemalte Fuge neben einer Bandkante (keine erwartete Kante)
def fall_d():
    g = mauerwerk(); b = recht(-3.0, -1.0, 1.0, 1.5, Z0 - 0.1); g[b] = 200.0; g[recht(-3.0, -1.0, 1.56, 1.6)] = 40.0   # Farbfuge 6-10 cm ueber dem Band
    gray = foto(g, 10)
    td = np.where(b, Z0 - 0.1, 0.0).astype(np.float32); md = np.where(b, Z0 - 0.1, Z0).astype(np.float32)
    K, E = erwartet([("linien_auto.json", "bauteile", [dict(u0=-3.0, u1=-1.0, z0=1.0, z1=1.5, ausladung=0.1)])], ecken(-3.0, -1.0, 1.0, 1.5, 0.1), md)
    return KS.messen(gray, b, b, td, md, F), KS.messen(gray, b, b, td, md, F, erwartet=E), K, E


def main():
    # Bausteine: Doppelkanten aus der Geometrie (Abstand = Laibungstiefe, Radiendifferenz, Bandhoehe)
    _, _, K, E = fall_a(0.03)
    arten = sorted({k["art"] for k in K}); lb = [k for k in K if k["art"] == "laibung"]
    print(f"Fenster: Kanten {[(k['art'], k['doppel']) for k in K]}")
    if arten != ["laibung", "rahmen"] or not lb or abs(lb[0]["doppel"][0][1] - 0.3) > 1e-6: fehler.append(f"Fenster-Kanten falsch: {arten}")
    if E is None or not E["eigen"][[k["id"] for k in K]].all(): fehler.append("Fenster: eigene Kanten nicht in der Karte")
    _, _, K, _ = fall_b(-0.03)
    rr = sorted(round(abs(float(np.linalg.norm(k["uzw"][0, :2] - [-1.5, 0.0]))), 3) for k in K)
    print(f"Uhr: Radien {rr}, Doppel {[k['doppel'] for k in K]}")
    if len(K) != 2 or abs(K[0]["doppel"][0][1] - 0.08) > 1e-6: fehler.append(f"Uhr-Ringe falsch: {rr}")
    print("A Fenster Rahmen + Laibung (Modell rechts 3 cm zu schmal = Wand zu gross, Richtung links):")
    a, b, _, _ = fall_a(0.03); pruef("A ALT links", dm(a, "links"), None); pruef("A NEU links", dm(b, "links"), +0.03)
    a, b, _, _ = fall_a(0.0); pruef("A NEU richtiges Modell links", dm(b, "links"), 0.0)
    print("B Uhr konzentrische Ringe (Radius 3 cm zu klein):")
    a, b, _, _ = fall_b(-0.03)
    alt = [dm(a, r) for r in ("oben", "unten", "links", "rechts")]; neu = [dm(b, r) for r in ("oben", "unten", "links", "rechts")]
    print(f"  ALT je Richtung {alt} | NEU {neu} | je_kante {[(v['art'], v['d_m']) for v in (b.get('je_kante') or {}).values()]}")
    if sum(1 for x in alt if x is not None and abs(x + 0.03) <= TOL) >= 3: fehler.append(f"B ALT trifft schon ({alt}) - Test nicht trennscharf")
    for r, x in zip(("oben", "unten", "links", "rechts"), neu): pruef(f"B NEU {r}", x, -0.03)
    um = [v for v in (b.get("je_kante") or {}).values() if v["art"] == "umriss"]
    pruef("B NEU je_kante umriss", um[0]["d_m"] if um else None, -0.03)
    a, b, _, _ = fall_b(0.0); pruef("B NEU richtiges Modell oben", dm(b, "oben"), 0.0)
    print("C Ortstein unter flachem Band (Nachbarteil, Steinkante schwach, Modell richtig):")
    a, b, _, _ = fall_c()
    ao, bo = dm(a, "oben"), dm(b, "oben")
    print(f"  ALT oben {ao} (n_fremd -) | NEU oben {bo} (n_fremd {b.get('n_fremd')})")
    if ao is None or ao > -0.08: fehler.append(f"C ALT nimmt die Bandkante nicht ({ao}) - Test nicht trennscharf")
    if bo is not None and abs(bo) > TOL: fehler.append(f"C NEU: Bandkante (Nachbar) zaehlt noch: oben {bo}")
    print(f"  {'OK ' if (bo is None or abs(bo) <= TOL) else 'ROT'} C NEU: kein Befund aus der Nachbarkante")
    print("D gemalte Fuge ueber einer Bandkante (nicht erwartet):")
    a, b, _, _ = fall_d(); pruef("D ALT oben", dm(a, "oben"), None); pruef("D NEU oben (Fuge bleibt Streifen)", dm(b, "oben"), None)
    print("test_bauart_kanten:", "alle gruen" if not fehler else f"{len(fehler)} FEHLER: " + " | ".join(fehler))
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
