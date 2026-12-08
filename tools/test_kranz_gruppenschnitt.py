#!/usr/bin/env python3
"""test_kranz_gruppenschnitt.py - 08.12.2026 (Zweig kranz-gruppenschnitt-1208): Kranz-Ringkanten als SCHNITT der Hoehenwinkel-Gruppen + Kranz-Fotowahl nach Hoehenwinkel.
Anlass Schwabentor real (Bericht kranz-kameras-1208): 1319 Kameras, aber kranz_foto_sweep bekam die 120 groessten Pixelradien (= naechste, steile Fotos, Median 52 Grad);
das Hoehenprofil max_r der Summenkarte war ein Grat, der Grat-Guard verwarf - obwohl flach/mittel/steil an EINEM Radius dieselbe Hoehe zeigten (z 11,78 bei r 2,02).
Szene (wie test_rund_kranz): Schaft r 1,5 bis z 8,0, KRANZ r 2,0 von z 8,00 bis 8,45, Aufsatz r 1,5. Fotos analytisch gerendert:
  40 STEILE Nahfotos (Hoehenwinkel ~60-70 Grad, dominieren: 83 %), 4 mittlere (~30), 4 flache (~13, Tele).
 H1 Fotowahl: aus 40 steilen (beste Aufloesung) + 5 verdeckten + 4 mittleren + 4 flachen mit n_max 15 -> je Hoehenwinkel-Band ~5, keine verdeckte Sicht
    (ROT alter Weg 'groesste Pixelradien': nur steile).
 H2 Nahfoto-Dominanz: alle 36 Fotos -> Ober- UND Unterkante aus dem Gruppen-Schnitt (+-5 cm), Bootstrap-Streuung <= 5 cm; kranz_messen ohne Kantenstufe/Wolke
    -> beide Kanten Quelle foto_sweep (ROT alter Weg: Grat-Guard/Max ueber alle Radien verwirft oder verfehlt).
 H3 Gegenprobe: nur die steilen Fotos (ein Hoehenwinkel) -> KEINE Kante, Fotoauftrag mit konkretem Hoehenwinkel + Abstand (nicht Pauschale).
 H4 Gegenprobe: Gruppen schneiden sich nicht (flache Gruppe sieht eine um 0,3 m versetzte Kante = falsch registrierte Kameras) -> keine Kante an der Stelle, abweichende Gruppe benannt.
Ohne Objektdaten, CPU, < 60 s."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, rund_aus_umriss as RU, flaeche_ortho as FO

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

CX, CY, RS, RK, ZU, ZO, RA, ZA = 0.3, -0.2, 1.5, 2.0, 8.0, 8.45, 1.5, 9.6
W, Hh = 480, 640
rng = np.random.default_rng(7)


def kamera(az, d, h, F, ziel_z=8.2):
    C = np.array([CX + d * math.cos(az), CY + d * math.sin(az), h]); zv = np.array([CX, CY, ziel_z]) - C; zv /= np.linalg.norm(zv)
    xv = np.cross(zv, [0, 0, 1.0]); xv /= np.linalg.norm(xv); yv = np.cross(zv, xv); Rm = np.stack([xv, yv, zv]); t = -Rm @ C
    return dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=t.tolist(), f_px=F, cx=W / 2, cy=Hh / 2, k1=0.0), C, Rm


def render(C, Rm, F, dz=0.0):
    """dz: Kranz fuer dieses Foto um dz versetzt gerendert (Gegenprobe H4: Kamera falsch registriert)."""
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(Hh) + 0.5); d = np.stack([(u - W / 2) / F, (v - Hh / 2) / F, np.ones_like(u)], -1) @ Rm
    ox, oy, oz = C[0] - CX, C[1] - CY, C[2] - dz; a = d[..., 0] ** 2 + d[..., 1] ** 2; b = 2 * (ox * d[..., 0] + oy * d[..., 1])
    T = np.full(u.shape, np.inf); G = np.zeros(u.shape)
    def zyl(r, z0, z1, grau):
        c = ox * ox + oy * oy - r * r; disc = b * b - 4 * a * c; t = (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a); z = oz + t * d[..., 2]
        ok = (disc > 0) & (t > 0) & (z >= z0) & (z <= z1) & (t < T); T[ok] = t[ok]; G[ok] = grau
    def ring(z, r0, r1, grau):
        t = (z - oz) / np.where(np.abs(d[..., 2]) < 1e-9, 1e-9, d[..., 2]); rr = np.hypot(ox + t * d[..., 0], oy + t * d[..., 1])
        ok = (t > 0) & (rr >= r0) & (rr <= r1) & (t < T); T[ok] = t[ok]; G[ok] = grau
    zyl(RS, 0.0, ZU, 205); zyl(RK, ZU, ZO, 220); ring(ZU, RS, RK, 160); ring(ZO, RA, RK, 190); zyl(RA, ZO, ZA, 205); ring(ZA, 0.0, RA, 215)
    hinter = 60 + 40 * (np.floor(u / 21) % 2) + 25 * np.sin(v / 13)
    return np.clip(np.where(np.isinf(T), hinter, G) + rng.normal(0, 5, u.shape), 0, 255).astype(np.uint8)


def gruppe(n, d, h, F, az0, dz=0.0):
    out = []
    for i in range(n):
        c, C, Rm = kamera(az0 + 2 * math.pi * i / n, d + 0.5 * (i % 3), h + 0.3 * (i % 2), F)
        B = RU.Bild(c, render(C, Rm, F, dz), (0, 0, W, Hh), FO.projektion); B.Cxy = C[:2]; B.C = C; B.mpp = float(np.linalg.norm(C[:2] - [CX, CY])) / F; out.append(B)
    return out


steil = gruppe(40, 4.5, 1.6, 300.0, 0.1)            # nah, steil, Weitwinkel: groesste Pixelradien
mittel = gruppe(4, 13.0, 1.6, 600.0, 0.4)
flach = gruppe(4, 30.0, 1.6, 1300.0, 0.7)            # weit weg, flach, Tele
alle = steil + mittel + flach
def el_(B): return math.degrees(math.atan2(8.2 - B.C[2], math.hypot(B.C[0] - CX, B.C[1] - CY) - RK))
print("  Hoehenwinkel steil/mittel/flach:", [round(f(el_(B) for B in g_), 1) for g_ in (steil, mittel, flach) for f in (min, max)])

# ---- H1 Fotowahl ----
kand = [dict(nr=f"s{i}", el=el_(B), az=math.degrees(math.atan2(B.C[1] - CY, B.C[0] - CX)), mpp=B.mpp * 0.5, frei=True) for i, B in enumerate(steil)]
kand += [dict(nr=f"v{i}", el=62.0, az=40.0 * i, mpp=0.001, frei=False) for i in range(5)]                                     # verdeckt, beste Aufloesung
kand += [dict(nr=f"m{i}", el=el_(B), az=math.degrees(math.atan2(B.C[1] - CY, B.C[0] - CX)), mpp=B.mpp, frei=True) for i, B in enumerate(mittel)]
kand += [dict(nr=f"f{i}", el=el_(B), az=math.degrees(math.atan2(B.C[1] - CY, B.C[0] - CX)), mpp=B.mpp, frei=True) for i, B in enumerate(flach)]
wahl, wi = RU.kranz_fotowahl(kand, 15, mpp_max=1.0) if hasattr(RU, "kranz_fotowahl") else ([], dict(grund="kranz_fotowahl fehlt (alter Weg)"))
alt = [k["nr"] for k in sorted(kand, key=lambda k: k["mpp"])[:15]]                                                           # alter Weg: groesste Pixelradien
n_ = {p: sum(w.startswith(p) for w in wahl) for p in "smfv"}
print("  Fotowahl:", wi, n_)
pruef(n_["f"] >= 4 and n_["m"] >= 4 and n_["s"] >= 4 and n_["v"] == 0 and len(wahl) == 15, f"H1 Fotowahl nach Hoehenwinkel: steil/mittel/flach/verdeckt = {n_['s']}/{n_['m']}/{n_['f']}/{n_['v']}")
pruef(not any(w[0] in "mf" for w in alt), f"H1 ROT alter Weg (groesste Pixelradien): {sum(w[0] in 'mf' for w in alt)} flache/mittlere von 15")
sv = [k["nr"] for k in kand if k["nr"][0] == "s"]
pruef(len({round(k['az'] // 45) for k in kand if k['nr'] in wahl and k['nr'][0] == 's'}) >= 3, "H1 steile Wahl ueber >= 3 Azimut-Sektoren verteilt")

# ---- H2 Nahfoto-Dominanz ----
sp, info = RU.kranz_foto_sweep(alle, CX, CY, RS, RK, 7.0, 9.0)
print("  H2 Spitzen:", [(s["z"], s["r"], s["staerke"], s.get("gruppen_z"), s.get("streuung")) for s in sp], "Gruppen", info.get("gruppen"))
print("  H2 verworfen:", [(v["z"], v.get("r"), v["grund"][:40]) for v in info.get("verworfen", [])][:6])
ob = [s for s in sp if abs(s["z"] - ZO) <= 0.05]; un = [s for s in sp if abs(s["z"] - ZU) <= 0.05]
pruef(bool(ob) and abs(ob[0]["r"] - RK) <= 0.15 and (ob[0].get("streuung") or 9) <= 0.05, f"H2 Oberkante aus Gruppen-Schnitt: {ob[:1]} (Soll z {ZO} r {RK})")
pruef(bool(un) and abs(un[0]["r"] - RK) <= 0.15 and (un[0].get("streuung") or 9) <= 0.05, f"H2 Unterkante aus Gruppen-Schnitt: {un[:1]} (Soll z {ZU} r {RK})")
smax = max([s["staerke"] for s in sp] or [0])
pruef(not [s for s in sp if min(abs(s["z"] - ZO), abs(s["z"] - ZU)) > 0.1 and s["staerke"] >= getattr(RU, "FS_OBEN_ANTEIL", 0.5) * smax],
      f"H2 keine kraeftige Scheinkante (schwache < {getattr(RU, "FS_OBEN_ANTEIL", 0.5):g} x staerkste zaehlen nicht als Oberkante): {[(s['z'], s['staerke']) for s in sp]}")
r0_ = 1.5; P = [[z, RS if z < ZU or z > ZO + 0.3 else RK, 50, 0.1] for z in np.round(np.arange(4.25, 10.0, 0.5), 2)]     # Silhouetten-Profil mit Ueberstand um die Traufe
P = [[z, (2.06 if 7.7 <= z <= 8.8 else RS)] + [50, 0.1] for z, *_ in P]
K2 = RU.kranz_messen(P, RS, CX, CY, 0.5, 8.25, KP=None, W=None, tan_blick=0.5, log=lambda *a: None, bilder=alle)
pruef(K2.get("gueltig") and K2.get("quelle_oberkante") == "foto_sweep" and K2.get("quelle_unterkante") == "foto_sweep" and abs(K2["z_oberkante"] - ZO) <= 0.05
      and abs(K2["z_unterkante"] - ZU) <= 0.05, f"H2 kranz_messen: Kranz {K2.get('z_unterkante')}..{K2.get('z_oberkante')} aus {K2.get('quelle_unterkante')}/{K2.get('quelle_oberkante')} ({K2.get('grund')})")

# ---- H3 Gegenprobe: nur steile Fotos ----
sp3, i3 = RU.kranz_foto_sweep(steil, CX, CY, RS, RK, 7.0, 9.0)
fa = i3.get("fotoauftrag") or ""
print("  H3:", i3.get("grund"), "|", fa[:220])
pruef(not sp3, f"H3 ein Hoehenwinkel (Gruppen {i3.get('gruppen')}): keine Kante ({[s['z'] for s in sp3]})")
pruef("FLACH" in fa and "Grad" in fa and " m horizontal" in fa, "H3 Fotoauftrag konkret (Hoehenwinkel + Abstand)")
K3 = RU.kranz_messen(P, RS, CX, CY, 0.5, 8.25, KP=None, W=None, tan_blick=0.5, log=lambda *a: None, bilder=steil)
pruef("foto_sweep" not in (K3.get("quelle_oberkante"), K3.get("quelle_unterkante")) and "FLACH" in (K3.get("fotoauftrag") or ""), f"H3 kranz_messen: Quellen {K3.get('quelle_oberkante')}/{K3.get('quelle_unterkante')}, Fotoauftrag uebernommen")

# ---- H4 Gegenprobe: flache Gruppe 0,3 m versetzt ----
flach_v = gruppe(4, 30.0, 1.6, 1300.0, 0.7, dz=0.3)
sp4, i4 = RU.kranz_foto_sweep(steil[:8] + mittel + flach_v, CX, CY, RS, RK, 7.0, 9.0)
ab4 = [v.get("abweichend") for v in i4.get("verworfen", []) if v.get("abweichend")]
print("  H4:", [(s["z"], s.get("gruppen_z")) for s in sp4], ab4[:3])
pruef(not [s for s in sp4 if abs(s["z"] - ZO) <= 0.05 or abs(s["z"] - ZU) <= 0.05], f"H4 Gruppen uneinig -> keine Kante an der wahren Hoehe ({[s['z'] for s in sp4]})")
pruef(bool(ab4) and not [s for s in sp4 if abs(s["z"] - ZO - 0.3) <= 0.05], f"H4 abweichende Gruppe benannt, versetzte Kante nicht uebernommen: {ab4[:2]}")
print("alle Tests bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
