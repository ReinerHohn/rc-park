#!/usr/bin/env python3
"""uhr_ziffern_klick.py - KLICKABFRAGE ZIFFERNLAGE der Turmuhren (15.12.2026, Planschritt P-N, ABW65 Nord-Uhr, Finder-Fleck b018).
Verwandt: tools/uhren_wandbild.py (vektor_mass, Zeichenmaske uhr_<fid>_<i>.npz), tools/uhr_auf_ebene.py (Ebene, Mitte/Durchmesser je Foto), tools/wandebenen.py
(Kameras, strahl, projizieren), bauteile.Wand.zifferblatt (Parameter ziffern=), bauteile.uhr_v3_bauen (Schalter RCPARK_UHR_ZIFFERN_WAHL), Test tools/test_uhr_ziffern_klick.py,
Doku Doku/projekt/bauteile-kreis/uhr_ziffern_klick.md. Vorbild Schema: ecken_wahl_v1 / form_wahl_v1 (Zweig klick-g1g2-1214).

Befund: V3-Baukasten-Ziffern (Proportionen relativ zum Durchmesser) liegen neben den Fotoziffern; erhabene V3-Ziffern machen den Finder schlechter (Sued 1,45 -> 2,31).
Messung vor dem Entwurf (Zeichenmaske je 30-Grad-Sektor, Stand /media/oem/rcdaten/tmp/uhr1215/run): die Fotoziffern sitzen auf dem 30-Grad-Raster (Fit Nord Drehung
0,17 Grad, Mittenversatz 0,012 m, Rest RMS 0,012 m; Sued 0,06 Grad, 0,04 m, RMS 0,033 m), der Unterschied zur V3 ist FORM (Bandhoehe 0,55 statt 0,76 m, Breiten bis
0,17 m schmaler) und die Baumitte (V3 0,05 / 0,08 m neben der Maskenmitte). Vier Pflicht-Taps (XII/III/VI/IX) + Ringtap wuerden nur die Lage liefern, die die Maske
schon auf 1-3 cm (Nord) / 3-7 cm (Sued) hat; ein Fingertipp traegt bei 1,1-2,6 px/cm etwa so viel Fehler. Darum die KLEINSTE Abfrage:
  Seite zeigt je Uhr 1-2 Stufenfotos mit den gemessenen Ziffernkaesten (gruen, aus der Zeichenmaske) und zum Vergleich den V3-Kasten (rot gestrichelt).
  0 Taps, wenn alles passt ("Alle Ziffern passen"); sonst je falscher Ziffer "passt nicht" + 1 Tipp auf die ZifferMITTE (in 1 oder 2 Fotos).
Rueckweg: Tipp -> Strahl der SfM-Kamera (k1 entzerrt) -> Schnitt mit der gepeilten Wandebene (wandebenen.json); 2 Fotos -> zusaetzlich Triangulation als Gegenprobe.
Gestalt nur aus Fotos: Lage = Klick oder Zeichenmaske, Form (Hoehe/Breite/Strich) = Zeichenmaske (vektor_mass), nie Wolke.

Aufruf:
  tools/py tools/uhr_ziffern_klick.py seite --audit <modelle/OBJ/audit> --daten <rc-park_daten/OBJ> [--stl modell.stl] [--n 2] --aus seite.html
  tools/py tools/uhr_ziffern_klick.py lesen <export.json> --audit <audit> --daten <daten> --aus ziffern_lage.json      (rc 0 ok, 2 Fehler, 3 nichts beantwortet)
Bau: bauteile.uhr_v3_bauen baut die Ziffern an der gemessenen Lage mit Maskenform, wenn eine Wahl gilt (wahl_aufloesen, tools/nutzer_wahl.py, 15.12.2026 MM83):
  RCPARK_UHR_ZIFFERN_WAHL=<pfad> (0 = aus) > versionierte Datei modelle/<objekt>/wahlen/uhr_ziffern.json > keine (V3-Baukasten).
  Die Datei ist der Export der Seite (uhr_ziffern_wahl_v1 = Nutzerentscheidung + Fotobezug); die Ziffern kommen bei jedem Bau frisch aus der aktuellen Zeichenmaske.
  Neuer Lauf (uhren_auto/Kamera neu) = laute WARNUNG, Tipps werden gegen Ring/Sektor neu geprueft; Klickfoto fehlt/anders = Abbruch. Alte ziffern_lage-Dateien gehen weiter.
Kastengroesse: Breite = Ausdehnung der Maskenpixel + Pixelfussabdruck quer zur Ziffer (Rasterabstand der Projektionen; vektor_mass rechnet bei der Hoehe + 1 px); bauteile.ziffer_striche legt die AEUSSEREN Strichkanten auf den Kasten."""
import os, sys, json, math, time, hashlib, argparse, base64, html as _html
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import wandebenen as WE
from uhr_auf_ebene import Ebene

SCHEMA_WAHL = "uhr_ziffern_wahl_v1"
SCHEMA_LAGE = "uhr_ziffern_lage_v1"
SCHALTER = "RCPARK_UHR_ZIFFERN_WAHL"
WAHL_ART = "uhr_ziffern"          # modelle/<objekt>/wahlen/uhr_ziffern.json (tools/nutzer_wahl.py)
ZIFFERN = 12
ROEM = ("I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")
SEITE_MAX_PX = 900          # Ausschnittbreite fuer das Handy (Pixel, keine Gestaltschwelle)


class LeseFehler(Exception):
    pass


def sha_datei(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def sha_kamera(kam):
    return hashlib.sha256(json.dumps(kam, sort_keys=True).encode()).hexdigest()


def foto_datei(daten, name):
    for n_ in (name, name + ".jpg", name + ".JPG", name + ".png"):
        p = os.path.join(daten, "fotos", n_)
        if os.path.exists(p): return p, n_
    return None, None


def vorzeichen_u(wand):
    """+1, wenn +u im Ansichtsrahmen (von aussen) nach rechts zeigt - gleiche Formel wie bauteile.Wand.zifferblatt (sr)."""
    d = np.array(wand.get("d") or [-wand["n"][1], wand["n"][0]], float); n = np.array(wand["n"], float)
    return 1.0 if d @ np.array([-n[1], n[0]]) > 0 else -1.0


def uhren_laden(audit):
    UH = json.load(open(os.path.join(audit, "uhren_auto.json"))); WEJ = json.load(open(os.path.join(audit, "wandebenen.json")))
    return UH, WEJ


def ebene_fuer(UH, WEJ, fid):
    F = UH[fid]; E = ((WEJ.get("seiten") or {}).get(fid) or {}).get("ebene")
    if E is None: raise LeseFehler(f"keine gepeilte Wandebene fuer {fid} in wandebenen.json")
    wand = dict(o=F["o"], d=F.get("d"), n=F["n"]); return Ebene(wand, E), wand


def ziffern_aus_maske(npz, U):
    """Je Ziffer Mitte (u, z auf der Wand), Hoehe, Breite aus der Zeichenmaske (uhren_wandbild, Mehrheit der Fotos). Sektor = +-15 Grad um 30 n wie vektor_mass;
    Mitte = Mitte der p1..p99-Ausdehnung tangential/radial (ohne Kreislinien); Hoehe = vektor_mass ziffer.hoehe (Median ueber Sektoren und Fotos, Ziffernenden bis an
    den Randwulst - die Sektor-Ausdehnung ohne Kreislinien schneidet die Enden ab, steht nur als hoehe_sektor dabei). Rueckgabe Liste von 12 dict (None = Sektor ohne Zeichen)."""
    import uhren_wandbild as UW
    Z = np.load(npz) if isinstance(npz, str) else npz; G, px, X, Y, rr, ra, ri = UW.gold_aus_npz(Z)
    N = Z["rel"].shape[0]; S_ = 0.5 * N * float(Z["px"]); uc = float(Z["u0"]) + S_; zc = float(Z["z0"]) + S_          # Mitte aus dem rel-Raster (nicht aus px der Maske)
    V = U["vektor"]; sg = int(V.get("richtung", 1)); halb = 180.0 / ZIFFERN
    th = np.degrees(np.arctan2(sg * X, Y)) % 360
    rb = np.arange(ri, ra, px); ib_ = np.floor((rr - ri) / px).astype(int); okb = (rr >= ri) & (ib_ < len(rb)) & (rr < ra + px)
    nb = np.bincount(ib_[okb], minlength=len(rb))[:len(rb)]; gb = np.bincount(ib_[okb & G], minlength=len(rb))[:len(rb)]; prof = np.where(nb > 0, gb / np.maximum(nb, 1), 0.0)
    mid = (rb > ri + 0.25 * (ra - ri)) & (rb < ra - 0.25 * (ra - ri)); pm = float(np.median(prof[mid]))
    kr = np.zeros(len(rb) + 2, bool); kr[1:-1] = prof > 1.6 * pm; kr = kr[:-2] | kr[1:-1] | kr[2:]          # Kreislinien wie vektor_mass (gleiche Regel)
    ib = np.clip(((rr - ri) / px).astype(int), 0, len(rb) - 1); band = G & (rr > ri) & (rr < ra) & ~kr[ib]
    bth, brr = th[band], rr[band]; aus = []; fuss = {}
    for n in range(1, ZIFFERN + 1):
        d_ = (bth - 30 * n + 180) % 360 - 180; s = np.abs(d_) < halb - 1
        if s.sum() < 10: aus.append(None); continue
        tq = brr[s] * np.sin(np.radians(d_[s])); rq = brr[s] * np.cos(np.radians(d_[s]))
        t0, t1, r0, r1 = (float(np.percentile(tq, 1)), float(np.percentile(tq, 99)), float(np.percentile(rq, 1)), float(np.percentile(rq, 99)))
        tm, rm = 0.5 * (t0 + t1), 0.5 * (r0 + r1); p = math.radians(30 * n)
        # Pixelfussabdruck (15.12.2026, Kaesten zu schmal): die Spanne der PixelMITTEN unterschaetzt die Zeichenbreite um den Abstand der Rasterpunkte quer zur
        # Ziffer (Achse III/VI/IX/XII: 1 px; schraeg: Projektionen fast dicht -> ~0). Gemessen als Median-Abstand der verschiedenen Projektionswerte - keine Konstante.
        fu = np.unique(np.round(tq, 9)); fp_ = float(np.median(np.diff(fu))) if len(fu) > 1 else px; fuss[n] = min(fp_, px)
        x = rm * math.sin(p) + tm * math.cos(p); y = rm * math.cos(p) - tm * math.sin(p)          # Ansichtsrahmen: x = sg * u
        aus.append(dict(name=ROEM[n - 1], u=round(uc + sg * x, 4), z=round(zc + y, 4), hoehe=round(float(V["ziffer"]["hoehe"]), 4), hoehe_sektor=round(r1 - r0, 4), breite=round(t1 - t0 + fuss[n], 4), r=rm))
    # Ausreisser der Breitenregel (vektor_mass: Kabel/Zeiger/Spiegelung vor der Ziffer): Lage auf dem 30-Grad-Raster im mittleren Radius der uebrigen Ziffern,
    # Breite aus der Breitenregel der Maske (nI b + nVX wv + (k-1) s), Hoehe = Median - sonst zoege der Zeiger die Ziffer mit (Sued I: 0,45 m breit, 0,18 m daneben)
    zf = V["ziffer"]; gut = [a for a in aus if a and a["name"] not in (zf.get("ausreisser") or [])]
    for j, a in enumerate(aus):
        if a is None or a["name"] not in (zf.get("ausreisser") or []) or len(gut) < ZIFFERN // 2: continue
        t = a["name"]; rm = float(np.median([g["r"] for g in gut])); p = math.radians(30 * (j + 1))
        br = t.count("I") * zf["b"] + sum(c in "VX" for c in t) * zf["wv"] + (len(t) - 1) * zf["s"]
        aus[j] = dict(name=t, u=round(uc + sg * rm * math.sin(p), 4), z=round(zc + rm * math.cos(p), 4), hoehe=round(float(zf["hoehe"]), 4),
                      breite=round(float(br) + fuss.get(j + 1, px), 4), r=rm, ausreisser=True)
    for a in aus:
        if a: a["r"] = round(float(a["r"]), 4)
    return aus, (uc, zc)


def v3_kaesten(U, wand):
    """V3-Baukasten-Ziffern (bauteile.Wand.zifferblatt, Proportionen relativ zum Durchmesser) als Kasten je Ziffer (u, z, hoehe, breite = aeussere Strichkanten) - nur zum Vergleich."""
    V = U["v3"]; ra, ri = 0.5 * float(V["d_aussen"]), 0.5 * float(V.get("d_innen") or 0.66 * V["d_aussen"]); sr = vorzeichen_u(wand)
    import bauteile as BT
    rm = 0.5 * (ra + ri); h = 0.70 * (ra - ri); L = []; b, b6 = max(0.075, BT.UHR_DRUCK_MIN_M), max(0.045, BT.UHR_DRUCK_MIN_M)       # Striche wie uhr_v3_bauen
    for n, txt in enumerate(ROEM, 1):
        xs = [q[0] for s_ in BT.ziffer_striche(txt, h, b, b6) for q in BT.strich_ecken(*s_)]; w = max(xs) - min(xs); p = math.radians(30 * n)   # sichtbare Breite
        L.append(dict(name=txt, u=float(V["u"]) + sr * rm * math.sin(p), z=float(V["z"]) + rm * math.cos(p), hoehe=h, breite=w))
    return L


def kasten_ecken(k, mitte):
    """4 Ecken (u, z) eines Ziffernkastens: radial = Richtung Uhrmitte -> Ziffermitte."""
    du, dz = k["u"] - mitte[0], k["z"] - mitte[1]; r = math.hypot(du, dz) or 1.0; er = np.array([du, dz]) / r; et = np.array([er[1], -er[0]])
    c = np.array([k["u"], k["z"]]); return [c + sr_ * 0.5 * k["hoehe"] * er + st_ * 0.5 * k["breite"] * et for sr_, st_ in ((-1, -1), (-1, 1), (1, 1), (1, -1))]


def ebene_schnitt(eb, C, D):
    """Strahl C + t D mit der Ebene w = E(u, z) schneiden (E linear in u, z -> exakt). Rueckgabe (u, z, t) oder None (parallel/hinter der Kamera)."""
    E = eb.E; o = np.array([eb.o[0], eb.o[1]]); d = eb.d; n = eb.n
    u0 = (C[:2] - o) @ d; w0 = (C[:2] - o) @ n; z0 = C[2]; du = D[:2] @ d; dw = D[:2] @ n; dz = D[2]
    f0 = w0 - eb.w(u0, z0); f1 = dw - E["b_u"] * du - E["c_z"] * dz
    if abs(f1) < 1e-12: return None
    t = -f0 / f1
    if t <= 0: return None
    return float(u0 + t * du), float(z0 + t * dz), float(t)


def fotos_waehlen(U, eb, K, daten, n=2, stl=None, dw=0.0):
    """Fotos der Stufe zuerst (zifferblatt_fotos = Zeichenmaske, dann mitte_fotos.je_foto), Rang = Bildradius x Frontalitaet (wie uhr_auf_ebene.fotos_fuer);
    Bildgroesse muss zur Kamera passen; mit STL: Strahl Kamera -> 9 Uhrpunkte darf vorher nichts treffen (Toleranz = Uhrradius: naeher liegt kein Uhrteil)."""
    import cv2
    ra = 0.5 * float(U["d_aussen"]); uc, zc = float(U["u"]), float(U["z"])
    stufe = list(U.get("zifferblatt_fotos") or []) + [j["foto"] for j in ((U.get("mitte_fotos") or {}).get("je_foto") or [])]
    namen = []
    for s in stufe:
        for k in (s, s + ".jpg", s + ".JPG"):
            if k in K and k not in namen: namen.append(k); break
    import inspect, uhr_auf_ebene as UAE
    extra, _ = UAE.fotos_fuer(K, eb, uc, zc, ra); min_cos = inspect.signature(UAE.fotos_fuer).parameters["min_cos"].default
    mesh = None
    if stl:
        import trimesh; mesh = trimesh.load(stl, force="mesh")
    th = np.linspace(0, 2 * np.pi, 8, endpoint=False); P = np.vstack([eb.X(uc, zc, dw)[None], eb.X(uc + ra * np.sin(th), zc + ra * np.cos(th), dw)])
    rang = []; trichter = dict(stufe=len(namen), weitere=len([e for e in extra if e not in namen]), bild_fehlt=0, nicht_frontal=0, verdeckt=0)
    for k in namen + [e for e in extra if e not in namen]:
        kam = K[k]; Cc = np.array(kam["C"], float); v = P[0] - Cc; dist = float(np.linalg.norm(v)); cosn = float(-(v[:2] @ eb.n) / dist)
        if cosn < min_cos: trichter["nicht_frontal"] += 1; continue            # gleiche Frontalitaetsgrenze wie die Uhr-Stufe (uhr_auf_ebene.fotos_fuer)
        uv, zz = WE.projizieren(kam, P)
        if (zz <= 0).any() or not ((uv[:, 0] >= 0) & (uv[:, 0] < kam["W"]) & (uv[:, 1] >= 0) & (uv[:, 1] < kam["H"])).all(): trichter["nicht_frontal"] += 1; continue
        p_, _ = foto_datei(daten, k)
        if p_ is None: trichter["bild_fehlt"] += 1; continue
        im = cv2.imread(p_, cv2.IMREAD_REDUCED_GRAYSCALE_8)
        if im is None or abs(im.shape[1] * 8 - kam["W"]) > 8 or abs(im.shape[0] * 8 - kam["H"]) > 8: trichter["bild_fehlt"] += 1; continue
        if mesh is not None:
            D = P - Cc; L_ = np.linalg.norm(D, axis=1); D = D / L_[:, None]
            loc, iray, _ = mesh.ray.intersects_location(np.repeat(Cc[None], len(P), 0), D, multiple_hits=False)
            if any(float(np.linalg.norm(loc[j] - Cc)) < L_[i] - ra for j, i in enumerate(iray)): trichter["verdeckt"] += 1; continue
        rpx = float(np.median(np.linalg.norm(uv[1:] - uv[0], axis=1)))
        rang.append(((0 if k in namen else 1), -rpx * cosn, k, round(rpx, 1), round(cosn, 3)))
        if len([r for r in rang if r[0] == 0]) >= 3 * n: break
    rang.sort(); return [dict(foto=r[2], r_px=r[3], frontal=r[4], stufe=r[0] == 0) for r in rang[:n]], trichter


def seite_daten(audit, daten, stl=None, n=2, nur=None):
    """Alle Daten der Seite (ohne HTML): je Uhr Fotos (Ausschnitt base64, Versatz/Skala, Pruefsummen) + Kaesten gemessen/V3 + Ring in Ausschnittpixeln."""
    import cv2
    UH, WEJ = uhren_laden(audit); K = WE.kameras_laden(daten); out = []
    for fid, F in UH.items():
        if not isinstance(F, dict) or (nur and fid not in nur): continue
        for i, U in enumerate(F.get("uhren") or []):
            if not U.get("zifferblatt") or not U.get("vektor"): out.append(dict(fid=fid, idx=i, fehlt="keine Zeichenmaske/vektor_mass")); continue
            eb, wand = ebene_fuer(UH, WEJ, fid); dw = float((U.get("v3") or {}).get("ring_m") or 0.0)
            gem, mitte = ziffern_aus_maske(os.path.join(audit, U["zifferblatt"]), U); v3 = v3_kaesten(U, wand) if U.get("v3") else []
            v3m = (float(U["v3"]["u"]), float(U["v3"]["z"])) if U.get("v3") else mitte
            fotos, trichter = fotos_waehlen(U, eb, K, daten, n=n, stl=stl, dw=dw); ra = 0.5 * float(U["d_aussen"]); FL = []
            for fw in fotos:
                k = fw["foto"]; kam = K[k]; p_, _ = foto_datei(daten, k); im = cv2.imread(p_)
                th = np.linspace(0, 2 * np.pi, 48); uv, _ = WE.projizieren(kam, eb.X(mitte[0] + 1.2 * ra * np.sin(th), mitte[1] + 1.2 * ra * np.cos(th), dw))
                x0, y0 = np.floor(uv.min(0)).astype(int); x1, y1 = np.ceil(uv.max(0)).astype(int)
                x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(im.shape[1], x1), min(im.shape[0], y1)
                s = min(1.0, SEITE_MAX_PX / max(1, x1 - x0)); A = cv2.resize(im[y0:y1, x0:x1], (int((x1 - x0) * s), int((y1 - y0) * s)), interpolation=cv2.INTER_AREA)
                ok_, buf = cv2.imencode(".jpg", A, [cv2.IMWRITE_JPEG_QUALITY, 82])
                def pix(kasten, m_):
                    Q = []
                    for k_ in kasten:
                        if k_ is None: Q.append(None); continue
                        e = kasten_ecken(k_, m_); uv_, _ = WE.projizieren(kam, eb.X(np.array([p[0] for p in e]), np.array([p[1] for p in e]), dw))
                        uvc, _ = WE.projizieren(kam, eb.X(np.array([k_["u"]]), np.array([k_["z"]]), dw))
                        Q.append(dict(name=k_["name"], ecken=[[round((a - x0) * s, 1), round((b - y0) * s, 1)] for a, b in uv_], mitte=[round((uvc[0, 0] - x0) * s, 1), round((uvc[0, 1] - y0) * s, 1)]))
                    return Q
                ring = [[round((a - x0) * s, 1), round((b - y0) * s, 1)] for a, b in WE.projizieren(kam, eb.X(mitte[0] + ra * np.sin(th), mitte[1] + ra * np.cos(th), dw))[0]]
                FL.append(dict(foto=k, foto_sha256=sha_datei(p_), kamera_sha256=sha_kamera(kam), versatz=[int(x0), int(y0)], skala=round(s, 6), breite=A.shape[1], hoehe=A.shape[0],
                               r_px=fw["r_px"], frontal=fw["frontal"], stufe=fw["stufe"], jpg=base64.b64encode(buf.tobytes()).decode(), gemessen=pix(gem, mitte), v3=pix(v3, v3m), ring=ring))
            out.append(dict(fid=fid, idx=i, fotos=FL, trichter=trichter, fehlende_ziffern=[ROEM[j] for j, g in enumerate(gem) if g is None],
                            name=f"Uhr {fid}" + (f" Nr. {i + 1}" if len(F["uhren"]) > 1 else "")))
    return out


SEITE_HTML = r"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Uhr-Ziffern pruefen</title><style>
body{font-family:sans-serif;margin:0;padding:8px;background:#f4f2ee;color:#222;font-size:17px}
h1{font-size:22px;margin:4px 0} h2{font-size:20px;margin:14px 0 4px;border-top:3px solid #888;padding-top:8px}
.gesucht{background:#fff3c4;border:2px solid #d9a400;padding:8px;font-size:18px;border-radius:6px}
.foto{position:relative;margin:8px 0;max-width:900px} .foto img{width:100%;display:block} .foto svg{position:absolute;left:0;top:0;width:100%;height:100%;touch-action:manipulation}
.knopf{font-size:18px;min-height:48px;min-width:48px;margin:3px;border-radius:8px;border:2px solid #555;background:#fff}
.zgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;max-width:520px} .zgrid button{font-size:20px;min-height:52px;border-radius:8px;border:2px solid #2a7;background:#e9fbe9}
.zgrid button.falsch{border-color:#c00;background:#ffd7d7} .zgrid button.aktiv{outline:4px solid #06c}
.ok{background:#2a7;color:#fff} .verworfen img{opacity:.25} textarea{width:100%;height:140px;font-size:12px} .klein{font-size:14px;color:#555}
.leg span{display:inline-block;padding:2px 6px;margin-right:6px;border-radius:4px}
</style></head><body>
<h1>Turmuhr: sitzen die roemischen Ziffern richtig?</h1>
<div class="gesucht"><b>Gesucht:</b> Sitzt jeder <b style="color:#080">gruene Kasten</b> auf einer roemischen Ziffer im Foto?<br>
Ja bei allen: Taste <b>"Alle Ziffern passen"</b> (0 Tipps).<br>Nein bei einer Ziffer: ihre Taste (z. B. <b>VII</b>) druecken, dann im Foto <b>genau auf die Mitte dieser Ziffer</b> tippen.</div>
<p class="leg klein"><span style="border:2px solid #0b0">gruen = aus den Fotos gemessen</span><span style="border:2px dashed #e00">rot gestrichelt = heutiger Baukasten (V3), nur zum Vergleich</span><span style="border:2px solid #fc0">gelb = Aussenrand</span></p>
<div id="uhren"></div>
<h2>Antwort</h2><p class="klein">Unten steht der Text der Antwort. Taste "Text kopieren" und den Text an Claude schicken (kein Download noetig).</p>
<button class="knopf" onclick="kopieren()">Text kopieren</button> <span id="kopiert" class="klein"></span>
<textarea id="aus" readonly></textarea>
<script>
const D = __DATEN__;
const ST = D.uhren.map(u => ({bestaetigt:false, falsch:{}, aktiv:null, klicks:[], verworfen:{}, v3:true}));
function el(t,a,c){const e=document.createElementNS("http://www.w3.org/2000/svg",t);for(const k in a)e.setAttribute(k,a[k]);if(c)e.textContent=c;return e;}
function zeichne(ui,fi){
  const U=D.uhren[ui], F=U.fotos[fi], s=ST[ui], g=document.getElementById(`svg${ui}_${fi}`); g.innerHTML="";
  g.appendChild(el("polygon",{points:F.ring.map(p=>p.join(",")).join(" "),fill:"none",stroke:"#fc0","stroke-width":2}));
  if(s.v3) F.v3.forEach(k=>{ if(k) g.appendChild(el("polygon",{points:k.ecken.map(p=>p.join(",")).join(" "),fill:"none",stroke:"#e00","stroke-width":1.5,"stroke-dasharray":"5,4"})); });
  F.gemessen.forEach(k=>{ if(!k) return; const f=s.falsch[k.name];
    g.appendChild(el("polygon",{points:k.ecken.map(p=>p.join(",")).join(" "),fill:f?"rgba(255,0,0,.12)":"none",stroke:f?"#f33":"#0b0","stroke-width":s.aktiv===k.name?4:2.2}));
    g.appendChild(el("text",{x:k.mitte[0],y:k.mitte[1],fill:"#fff",stroke:"#000","stroke-width":3,"paint-order":"stroke","font-size":Math.max(14,F.breite/45),"text-anchor":"middle","dominant-baseline":"middle"},k.name)); });
  s.klicks.filter(c=>c.foto===F.foto).forEach(c=>{ const x=(c.pixel_orig[0]-F.versatz[0])*F.skala, y=(c.pixel_orig[1]-F.versatz[1])*F.skala, r=Math.max(10,F.breite/60);
    g.appendChild(el("path",{d:`M${x-r},${y}H${x+r}M${x},${y-r}V${y+r}`,stroke:"#06f","stroke-width":3}));
    g.appendChild(el("text",{x:x+r,y:y-r,fill:"#06f",stroke:"#fff","stroke-width":3,"paint-order":"stroke","font-size":Math.max(14,F.breite/45)},c.ziffer)); });
}
function alle(ui){ D.uhren[ui].fotos.forEach((_,fi)=>zeichne(ui,fi)); knoepfe(ui); ausgabe(); }
function knoepfe(ui){ const s=ST[ui]; document.querySelectorAll(`#z${ui} button`).forEach(b=>{ const n=b.dataset.n; b.className=(s.falsch[n]?"falsch":"")+(s.aktiv===n?" aktiv":""); });
  document.getElementById(`ok${ui}`).className="knopf"+(s.bestaetigt?" ok":"");
  const hin=document.getElementById(`hin${ui}`); hin.textContent = s.aktiv?`Jetzt im Foto auf die Mitte von ${s.aktiv} tippen (ein Tipp je Foto, erneut tippen ersetzt).`:(s.bestaetigt?"Bestaetigt: alle Ziffern passen.":""); }
function ziffer(ui,n){ const s=ST[ui]; s.bestaetigt=false;
  if(s.aktiv===n){ s.aktiv=null; } else if(s.falsch[n]){ s.aktiv=n; } else { s.falsch[n]=true; s.aktiv=n; } alle(ui); }
function zurueck(ui){ const s=ST[ui]; if(!s.aktiv) return; const n=s.aktiv; delete s.falsch[n]; s.klicks=s.klicks.filter(c=>c.ziffer!==n); s.aktiv=null; alle(ui); }
function bestaetigen(ui){ const s=ST[ui]; s.bestaetigt=!s.bestaetigt; if(s.bestaetigt){ s.aktiv=null; } alle(ui); }
function tipp(ev,ui,fi){ const s=ST[ui], F=D.uhren[ui].fotos[fi]; if(!s.aktiv||s.verworfen[F.foto]) return;
  const r=ev.currentTarget.getBoundingClientRect(); const x=(ev.clientX-r.left)*F.breite/r.width, y=(ev.clientY-r.top)*F.hoehe/r.height;
  s.klicks=s.klicks.filter(c=>!(c.ziffer===s.aktiv&&c.foto===F.foto));
  s.klicks.push({ziffer:s.aktiv,foto:F.foto,pixel_orig:[+(x/F.skala+F.versatz[0]).toFixed(1),+(y/F.skala+F.versatz[1]).toFixed(1)],foto_sha256:F.foto_sha256,kamera_sha256:F.kamera_sha256});
  alle(ui); }
function verwerfen(ui,fi){ const s=ST[ui], F=D.uhren[ui].fotos[fi]; s.verworfen[F.foto]=!s.verworfen[F.foto]; if(s.verworfen[F.foto]) s.klicks=s.klicks.filter(c=>c.foto!==F.foto);
  document.getElementById(`f${ui}_${fi}`).className="foto"+(s.verworfen[F.foto]?" verworfen":""); document.getElementById(`vb${ui}_${fi}`).textContent=s.verworfen[F.foto]?"Doch verwenden":"Foto taugt nicht"; alle(ui); }
function v3(ui){ ST[ui].v3=!ST[ui].v3; alle(ui); }
function ausgabe(){ const o={schema:D.schema,objekt:D.objekt,erzeugt:D.erzeugt,uhren_sha256:D.uhren_sha256,ebenen_sha256:D.ebenen_sha256,uhren:D.uhren.map((U,ui)=>{const s=ST[ui];return {fid:U.fid,idx:U.idx,bestaetigt:s.bestaetigt,
  passt_nicht:Object.keys(s.falsch),klicks:s.klicks,fotos:U.fotos.map(F=>({foto:F.foto,foto_sha256:F.foto_sha256,kamera_sha256:F.kamera_sha256,verworfen:!!s.verworfen[F.foto]}))};})};
  document.getElementById("aus").value=JSON.stringify(o); }
function kopieren(){ const t=document.getElementById("aus"); t.select(); let ok=false; try{ok=document.execCommand("copy");}catch(e){}
  if(navigator.clipboard) navigator.clipboard.writeText(t.value).then(()=>{document.getElementById("kopiert").textContent="kopiert";},()=>{});
  document.getElementById("kopiert").textContent=ok?"kopiert":"Text markiert - lange druecken und Kopieren waehlen"; }
const H=document.getElementById("uhren");
D.uhren.forEach((U,ui)=>{ const d=document.createElement("div");
  let h=`<h2>${U.name}</h2><p class="klein">${U.fotos.length} Foto(s) aus der Uhr-Stufe, frontal und gross; Trichter ${JSON.stringify(U.trichter)}${U.fehlende_ziffern.length?" - ohne Messung: "+U.fehlende_ziffern.join(", "):""}</p>`;
  h+=`<button id="ok${ui}" class="knopf" onclick="bestaetigen(${ui})">Alle Ziffern passen</button> <button class="knopf" onclick="v3(${ui})">rot an/aus</button> <button class="knopf" onclick="zurueck(${ui})">Markierte Ziffer doch ok</button>`;
  h+=`<div class="zgrid" id="z${ui}">`+["XII","I","II","III","IIII","V","VI","VII","VIII","IX","X","XI"].map(n=>`<button data-n="${n}" onclick="ziffer(${ui},'${n}')">${n}</button>`).join("")+`</div><p id="hin${ui}" style="color:#06c;font-weight:bold"></p>`;
  U.fotos.forEach((F,fi)=>{ h+=`<div class="foto" id="f${ui}_${fi}"><img src="data:image/jpeg;base64,${F.jpg}"><svg id="svg${ui}_${fi}" viewBox="0 0 ${F.breite} ${F.hoehe}" onpointerdown="tipp(event,${ui},${fi})"></svg></div>
     <p class="klein">Foto ${F.foto} (${F.stufe?"Stufenfoto":"weiteres Foto"}, Uhrradius ${F.r_px} px, frontal ${F.frontal}) <button class="knopf" id="vb${ui}_${fi}" onclick="verwerfen(${ui},${fi})">Foto taugt nicht</button></p>`; });
  d.innerHTML=h; H.appendChild(d); });
D.uhren.forEach((_,ui)=>alle(ui));
</script></body></html>"""


def seite_html(daten_seite, meta):
    D = dict(meta, uhren=[u for u in daten_seite if not u.get("fehlt")])
    return SEITE_HTML.replace("__DATEN__", json.dumps(D, ensure_ascii=False).replace("</", "<\\/"))


def lesen(export, audit, daten, streng=True, warn=None):
    """Export der Seite -> Ziffernlage je Uhr. Laut (LeseFehler) bei: falschem Schema, Pruefsumme Foto/Kamera/uhren_auto geaendert, Tipp ohne Kamera,
    Tipp ausserhalb des Ziffernrings, Tipp mehr als einen halben Sektor (15 Grad) neben der Ziffer, zwei Fotos uneinig (> halbe Zifferhoehe), 'passt nicht' ohne Tipp.
    streng=False (Bau aus der versionierten Wahl): uhren_auto/Kamera seit der Seite neu gerechnet -> WARNUNG in warn (Liste) statt Abbruch - die Ziffern kommen aus der
    aktuellen Maske, Tipps laufen ueber die aktuelle Kamera durch dieselben Ring-/Sektor-/Einigkeitspruefungen; Foto fehlt/anders bleibt laut."""
    warn = [] if warn is None else warn
    W = json.load(open(export)) if isinstance(export, str) else export
    if W.get("schema") != SCHEMA_WAHL: raise LeseFehler(f"Schema {W.get('schema')!r} statt {SCHEMA_WAHL}")
    UH, WEJ = uhren_laden(audit)
    if W.get("uhren_sha256") and W["uhren_sha256"] != sha_datei(os.path.join(audit, "uhren_auto.json")):
        if streng: raise LeseFehler("uhren_auto.json hat sich seit der Seite geaendert (Pruefsumme) - Seite neu erzeugen")
        warn.append("uhren_auto.json seit der Klickseite neu gerechnet - Ziffern aus der aktuellen Zeichenmaske, Tipps neu geprueft")
    K = WE.kameras_laden(daten); erg = {}; meldungen = []
    for A in W.get("uhren") or []:
        fid, i = A["fid"], int(A["idx"]); U = UH[fid]["uhren"][i]; eb, wand = ebene_fuer(UH, WEJ, fid)
        for F in A.get("fotos") or []:
            p_, _ = foto_datei(daten, F["foto"])
            if p_ is None: raise LeseFehler(f"{fid}: Foto {F['foto']} fehlt in {daten}/fotos")
            if sha_datei(p_) != F["foto_sha256"]: raise LeseFehler(f"{fid}: Foto {F['foto']} geaendert (Pruefsumme)")
            if F["foto"] not in K and any(c.get("foto") == F["foto"] for c in A.get("klicks") or []): raise LeseFehler(f"{fid}: Kamera {F['foto']} fehlt (Tipp darin)")
            if F["foto"] not in K or sha_kamera(K[F["foto"]]) != F["kamera_sha256"]:
                if streng: raise LeseFehler(f"{fid}: Kamera {F['foto']} fehlt oder geaendert (Pruefsumme)")
                warn.append(f"{fid}: Kamera {F['foto']} seit der Klickseite neu gerechnet")
        gem, mitte = ziffern_aus_maske(os.path.join(audit, U["zifferblatt"]), U)
        ra, ri = float(U["vektor"]["ra"]), float(U["vektor"]["ri"]); sg = int(U["vektor"].get("richtung", 1)); halb = 180.0 / ZIFFERN
        kl = A.get("klicks") or []; falsch = set(A.get("passt_nicht") or [])
        if not A.get("bestaetigt") and not kl and not falsch:
            meldungen.append(f"{fid}: keine Antwort (weder bestaetigt noch Tipps) - nicht geschrieben"); continue
        fehlend = [n for n in falsch if not any(c["ziffer"] == n for c in kl)]
        if fehlend: raise LeseFehler(f"{fid}: 'passt nicht' ohne Tipp: {sorted(fehlend)}")
        Z = []
        for j, g in enumerate(gem):
            name = ROEM[j]; c_ = [c for c in kl if c["ziffer"] == name]
            if not c_:
                if g is None: Z.append(None); continue
                Z.append(dict(g, quelle="foto_maske" + ("_bestaetigt" if A.get("bestaetigt") else ""))); continue
            pts = []; strahlen = []
            for c in c_:
                kam = K.get(c["foto"])
                if kam is None or sha_kamera(kam) != c.get("kamera_sha256"): raise LeseFehler(f"{fid} {name}: Tipp ohne passende Kamera ({c['foto']})")
                Cc, Dd = WE.strahl(kam, np.array(c["pixel_orig"], float)); s = ebene_schnitt(eb, Cc, Dd)
                if s is None: raise LeseFehler(f"{fid} {name}: Strahl trifft die Wandebene nicht ({c['foto']})")
                pts.append(s[:2]); strahlen.append((Cc, Dd))
            P = np.array(pts); um, zm = P.mean(0)
            du, dz = um - mitte[0], zm - mitte[1]; r = math.hypot(du, dz); phi = math.degrees(math.atan2(sg * du, dz)) % 360
            if not (ri <= r <= ra): raise LeseFehler(f"{fid} {name}: Tipp {r:.2f} m von der Mitte, Ziffernring {ri:.2f}..{ra:.2f} m - keine Ziffer")
            dphi = (phi - 30 * (j + 1) + 180) % 360 - 180
            if abs(dphi) > halb: raise LeseFehler(f"{fid} {name}: Tipp bei {phi:.0f} Grad, Ziffer {name} gehoert zu {30 * (j + 1) % 360} Grad (> {halb:.0f} Grad daneben) - falsche Ziffer getippt?")
            hoehe = g["hoehe"] if g else float(U["vektor"]["ziffer"]["hoehe"]); breite = g["breite"] if g else None
            spann = float(max(np.linalg.norm(p - q) for p in P for q in P))          # groesster Abstand zweier Tipps derselben Ziffer
            if spann > 0.5 * hoehe:
                raise LeseFehler(f"{fid} {name}: Tipps in {len(P)} Fotos uneinig ({spann:.2f} m > halbe Zifferhoehe {0.5 * hoehe:.2f} m)")
            e = dict(name=name, u=round(float(um), 4), z=round(float(zm), 4), hoehe=hoehe, breite=breite, quelle="klick", n_klicks=len(P), dphi_grad=round(dphi, 2))
            if len(strahlen) > 1:
                X, ab = WE.tri_strahlen([s_[0] for s_ in strahlen], [s_[1] for s_ in strahlen])
                e["tri"] = dict(punkt=[round(float(x), 4) for x in X], strahlabstand_m=[round(float(a), 4) for a in ab], dw_zur_ebene=round(float((X[:2] - eb.o) @ eb.n - eb.w(um, zm)), 4))
            if g: e["versatz_zur_maske_m"] = round(math.hypot(um - g["u"], zm - g["z"]), 4)
            Z.append(e)
        if any(z is None for z in Z):
            raise LeseFehler(f"{fid}: Ziffern ohne Messung und ohne Tipp: {[ROEM[j] for j, z in enumerate(Z) if z is None]} - bitte dort tippen")
        erg.setdefault(fid, []).append(dict(idx=i, mitte_maske=[round(mitte[0], 4), round(mitte[1], 4)], b=float(U["vektor"]["ziffer"]["b"]), ziffern=Z,
                                            n_klick=sum(1 for z in Z if z["quelle"] == "klick"), bestaetigt=bool(A.get("bestaetigt"))))
    return dict(schema=SCHEMA_LAGE, werkzeug="tools/uhr_ziffern_klick.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), uhren=erg, meldungen=meldungen,
                export_sha256=hashlib.sha256(json.dumps(W, sort_keys=True).encode()).hexdigest())


def wahl_aufloesen(od, fid, idx=0, explizit=None):
    """Fuer den Bau: (Eintrag der Ziffernlage fuer (fid, idx) oder None, Hinweistext oder None). Reihenfolge tools/nutzer_wahl.pfad_waehlen:
    explizit > RCPARK_UHR_ZIFFERN_WAHL (0 = aus) > <od>/wahlen/uhr_ziffern.json > keine. Export (uhr_ziffern_wahl_v1) wird gegen die aktuelle Maske/Kameras
    gelesen (streng=False), alte ziffern_lage (uhr_ziffern_lage_v1) wie bisher. Fehler = RuntimeError (laut, nie still V3)."""
    import nutzer_wahl as NW
    pfad, herkunft = NW.pfad_waehlen(SCHALTER, od, WAHL_ART, explizit=explizit)
    if pfad is None: return None, None
    try: W = json.load(open(pfad))
    except Exception as e: raise RuntimeError(f"{SCHALTER}={pfad} unlesbar: {e}")
    if W.get("schema") == SCHEMA_LAGE: return wahl_fuer(pfad, fid, idx), f"{os.path.basename(pfad)} ({herkunft})"
    if W.get("schema") != SCHEMA_WAHL: raise RuntimeError(f"{SCHALTER}={pfad}: Schema {W.get('schema')!r} statt {SCHEMA_WAHL}/{SCHEMA_LAGE}")
    if not od: raise RuntimeError(f"{SCHALTER}={pfad}: Export braucht den Objektordner (audit, Fotos)")
    O = json.load(open(os.path.join(od, "objekt.json"))); wurzel = os.path.dirname(os.path.dirname(os.path.abspath(od)))
    daten = os.path.dirname(os.path.join(wurzel, O["fotos_dir"])); audit = os.path.join(od, "audit")
    warn = []
    try: L = lesen(W, audit, daten, streng=False, warn=warn)
    except LeseFehler as e: raise RuntimeError(f"{SCHALTER} ABGELEHNT ({pfad}, {herkunft}): {e} (abschalten: {SCHALTER}=0)")
    for w_ in warn: print(f"  WARNUNG {SCHALTER} ({herkunft}): {w_}", flush=True)
    e = next((x for x in (L.get("uhren") or {}).get(fid) or [] if int(x.get("idx", 0)) == int(idx)), None)
    if e is not None and (len(e.get("ziffern") or []) != ZIFFERN or any(z is None or z.get("breite") is None for z in e["ziffern"])):
        raise RuntimeError(f"{SCHALTER}={pfad}: {fid} hat nicht 12 vollstaendige Ziffern")
    warn = [w_ for w_ in warn if not w_[:4].startswith("f") or w_.startswith(f"{fid}:")]         # nur eigene Uhr + allgemeine Warnungen in den Beleg
    return e, f"{os.path.basename(pfad)} ({herkunft})" + (f"; WARNUNG: {'; '.join(warn)}" if warn else "")


def wahl_fuer(pfad, fid, idx=0):
    """Fuer den Bau (bauteile.uhr_v3_bauen): Eintrag der Ziffernlage fuer (fid, idx) oder None. Unlesbare/falsche Datei = laut (RuntimeError)."""
    try: L = json.load(open(pfad))
    except Exception as e: raise RuntimeError(f"RCPARK_UHR_ZIFFERN_WAHL={pfad} unlesbar: {e}")
    if L.get("schema") != SCHEMA_LAGE: raise RuntimeError(f"RCPARK_UHR_ZIFFERN_WAHL={pfad}: Schema {L.get('schema')!r} statt {SCHEMA_LAGE}")
    for e in (L.get("uhren") or {}).get(fid) or []:
        if int(e.get("idx", 0)) == int(idx):
            if len(e.get("ziffern") or []) != ZIFFERN or any(z is None or z.get("breite") is None for z in e["ziffern"]):
                raise RuntimeError(f"RCPARK_UHR_ZIFFERN_WAHL={pfad}: {fid} hat nicht 12 vollstaendige Ziffern")
            return e
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="cmd", required=True)
    a1 = sp.add_parser("seite"); a1.add_argument("--audit", required=True); a1.add_argument("--daten", required=True); a1.add_argument("--stl", default="")
    a1.add_argument("--n", type=int, default=2); a1.add_argument("--nur", default=""); a1.add_argument("--aus", required=True)
    a2 = sp.add_parser("lesen"); a2.add_argument("export"); a2.add_argument("--audit", required=True); a2.add_argument("--daten", required=True); a2.add_argument("--aus", required=True)
    a = ap.parse_args(argv); t0 = time.time()
    if a.cmd == "seite":
        if a.stl and not os.path.exists(a.stl): print("FEHLT STL", a.stl); return 2
        S = seite_daten(a.audit, a.daten, stl=a.stl or None, n=a.n, nur=[x for x in a.nur.split(",") if x] or None)
        for u in S:
            if u.get("fehlt"): print(f"{u['fid']}: NICHT auf der Seite: {u['fehlt']}")
            else: print(f"{u['fid']}: {len(u['fotos'])} Fotos {[f['foto'] for f in u['fotos']]} Trichter {u['trichter']}")
        if not any(u.get("fotos") for u in S): print("KEINE Uhr mit Foto - keine Seite"); return 3
        meta = dict(schema=SCHEMA_WAHL, objekt=os.path.basename(os.path.dirname(os.path.abspath(a.audit))), erzeugt=time.strftime("%Y-%m-%d %H:%M:%S"),
                    uhren_sha256=sha_datei(os.path.join(a.audit, "uhren_auto.json")), ebenen_sha256=sha_datei(os.path.join(a.audit, "wandebenen.json")))
        open(a.aus, "w").write(seite_html(S, meta)); print(f"Seite {a.aus} ({os.path.getsize(a.aus) // 1024} kB, {time.time() - t0:.0f} s)"); return 0
    try: R = lesen(a.export, a.audit, a.daten)
    except LeseFehler as e: print("FEHLER:", e); return 2
    for m in R["meldungen"]: print("MELDUNG:", m)
    if not R["uhren"]: print("KEINE Uhr beantwortet - nichts geschrieben"); return 3
    json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for fid, L in R["uhren"].items():
        for e in L: print(f"{fid}: {e['n_klick']} Ziffern aus Tipps, {12 - e['n_klick']} aus der Zeichenmaske" + (" (bestaetigt)" if e["bestaetigt"] else ""))
    print("geschrieben", a.aus); return 0


if __name__ == "__main__":
    sys.exit(main())
