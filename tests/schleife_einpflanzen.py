#!/usr/bin/env python3
"""schleife_einpflanzen.py - EINPFLANZ-TEST fuer die Schleife Synthetik <-> Realitaet (02.12.2026, Interview: Ziel = Vorhersagekraft an
Schwabentor, Martinstor, Kaufhaus). Ohne Nutzerbefunde braucht die Realitaet eine bekannte Wahrheit: ein ECHTES Modell (V3 bzw. Bestand) bekommt
in einzelnen Zonen einen bekannten Fehler (Kante um +-betrag verschoben), dann wird es an den echten Fotos gemessen wie jedes Modell
(dreiervergleich). Wahrheit je Zone = eingepflanzte Richtung; unveraenderte Zonen = Gegenprobe (Falschmeldung = Befund, den das Original nicht hat).
Arten (Zonen-Geometrie aus zonen.json des dreiervergleich):
  radius  'rund'-Zone: Ecken im z-Bereich mit Achsabstand > 0,3 r ruecken radial um betrag (+ = Modell zu gross)
  hoehe   'fassade'-Zone mit w-Bereich: Ecken im Kasten (u, w, z) ruecken von der Kastenmitte weg um betrag (obere Haelfte +, untere -)
Aufruf (Generator-Umgebung, trimesh):  tools/py tests/schleife_einpflanzen.py --stl V3.stl --zonen zonen.json --aus EIN.stl
        --ein laterne:radius:+0.10 --ein rund_rund0_dach:radius:-0.10 ...   -> EIN.stl + EIN.stl.json (Wahrheit je Zone)
Grenze: Ecken an der Kastengrenze verschieben sich mit (kleine Risse im Netz sind fuer die Rueckprojektion egal, nicht druckfaehig).

03.12.2026 BEFUND (Nachtlauf Schwabentor v3_ein): Treffer 0/4 in ALLEN Varianten, gemessene Verschiebung ein-ref je Zone ~0 (0,015/-0,007/0/0 m statt
+-0,10). Ursache: dreiervergleich schneidet die Zonen-Teile aus dem eingepflanzten STL mit DEMSELBEN Kasten neu aus (konvergenz.teile_schreiben,
Flaechenauswahl im Kasten) - nach aussen gerueckte Kanten fallen aus dem Kasten (Gesims z-Ausdehnung 16,27 mm vorher = nachher), die Einpflanzung
kommt im gemessenen Teil nicht an. Die Synthetik verschiebt dagegen das Teil selbst.
NEU --teile_ref DIR --teile_aus DIR: wie die Synthetik am AUSGESCHNITTENEN Teil einpflanzen (Kanten um betrag je Seite: radius radial um die
Zonenachse, hoehe oben +b / unten -b um die Teilmitte); Teile-Ordner fuer dreiervergleich vorbelegen (schneidet nicht neu, wenn *.stl da sind);
--aus = Gesamt-STL fuer die Verdeckung = Original ohne die Flaechen der Teile (Dreiecksabgleich) + eingepflanzte Teile."""
import os, sys, json, argparse
import numpy as np
import trimesh


def maske_rund(V, g):
    a = np.asarray(g["achse"], float); r = np.hypot(V[:, 0] - a[0], V[:, 1] - a[1])
    return (V[:, 2] >= g["z0"]) & (V[:, 2] <= g["z1"]) & (r > 0.3 * g["r"]) & (r <= 1.3 * g["r"]), r, a


def radius(V, g, b):
    m, r, a = maske_rund(V, g); out = V.copy(); e = (V[m, :2] - a) / r[m, None]
    out[m, :2] = V[m, :2] + e * b; return out, int(m.sum())


def hoehe(V, g, b):
    o, d, n = (np.asarray(g[k], float) for k in ("o", "d", "n"))
    u = (V[:, :2] - o) @ d; w = (V[:, :2] - o) @ n
    m = (u >= g["u0"]) & (u <= g["u1"]) & (V[:, 2] >= g["z0"]) & (V[:, 2] <= g["z1"])
    if "w0" in g: m &= (w >= g["w0"]) & (w <= g["w1"])
    zc = 0.5 * (g["z0"] + g["z1"]); out = V.copy(); out[m, 2] += np.where(V[m, 2] >= zc, b, -b); return out, int(m.sum())


ARTEN = dict(radius=radius, hoehe=hoehe)
FLAECHE_TOL = 0.01           # 03.12.2026: Flaechenbilanz des Gesamt-STL-Umbaus (Rest + Originalteile = Original); Rand-Stuecke der Teile-Zerlegung < 1 %


AUTO_ABSTAND = 0.5          # m Mindestabstand zwischen eingepflanzten Zonen (Kasten + Rand), sonst veraendert eine Einpflanzung die Nachbarzone


def zonen_kasten(g):
    """Achsenparalleler Kasten (x0, y0, z0, x1, y1, z1) einer Zonen-Geometrie in m (rund: Achse +- r; fassade: Ecken u0..u1 x w0..w1 im Rahmen o/d/n)."""
    if g.get("art") == "rund":
        x, y = map(float, g["achse"][:2]); r = float(g["r"]); return (x - r, y - r, g["z0"], x + r, y + r, g["z1"])
    o, d, n = (np.asarray(g[k][:2], float) for k in ("o", "d", "n"))
    E = np.array([o + d * u + n * w for u in (g["u0"], g["u1"]) for w in (g.get("w0", 0.0), g.get("w1", 0.0))])
    return (*E.min(0), g["z0"], *E.max(0), g["z1"])


def auto_wahl(Z, n, b):
    """Generische Zonenwahl: Gruppen-Zonen (kein '~'), rund -> radius, fassade (z-Hoehe >= 0,3 m) -> hoehe; Zonen, deren Kasten (+ AUTO_ABSTAND) den Kasten
    einer schon gewaehlten Zone schneidet, fallen weg (sonst veraendert eine Einpflanzung die Nachbarzone). Vorzeichen abwechselnd.
    03.12.2026 (Kaufhaus: 5 Fenster f02 nebeneinander in gleicher Hoehe -> nur 1 waehlbar): Abstand raeumlich statt nur in z."""
    out, belegt = [], []
    for z in sorted(Z):
        g = (Z[z] or {}).get("geo") or {}
        if "~" in z or g.get("art") not in ("rund", "fassade") or g["z1"] - g["z0"] < 0.3: continue
        k = zonen_kasten(g)
        if any(all(k[i] - AUTO_ABSTAND <= q[i + 3] and k[i + 3] + AUTO_ABSTAND >= q[i] for i in range(3)) for q in belegt): continue
        art = "radius" if g["art"] == "rund" else "hoehe"; s = b if len(out) % 2 == 0 else -b
        out.append(f"{z}:{art}:{s:+.3f}"); belegt.append(k)
        if len(out) >= n: break
    return out


def _stl_dreiecke(p):
    m = trimesh.load(p, force="mesh"); return np.asarray(m.vertices, float)[np.asarray(m.faces)]


def _schreiben(T, p):
    trimesh.Trimesh(vertices=T.reshape(-1, 3), faces=np.arange(len(T) * 3).reshape(-1, 3), process=False).export(p)


def teil_radius(T, g, b):
    a = np.asarray(g["achse"], float); P = T.reshape(-1, 3).copy(); r = np.hypot(P[:, 0] - a[0], P[:, 1] - a[1])
    m = r > 1e-6; P[m, :2] = a + (P[m, :2] - a) * ((r[m] + b) / r[m])[:, None]; return P.reshape(T.shape)


def teil_hoehe(T, g, b):
    P = T.reshape(-1, 3).copy(); zc = 0.5 * (P[:, 2].min() + P[:, 2].max()); P[:, 2] += np.where(P[:, 2] >= zc, b, -b); return P.reshape(T.shape)


TEIL_ARTEN = dict(radius=teil_radius, hoehe=teil_hoehe)

# 03.12.2026 UMRISS-BESITZER (Ursache 'Messung wandert mit dem Modell'): rund_rund0_dach -0,10 rutschte unter den Mauerradius, die Mauerkrone verdeckte
# den Dachfuss, der linke Aussenrand des Teils verschwand -> 'zu klein' war am Teil nicht mehr messbar (Soll falsch, nicht die Messung). Generische
# Probe ohne Kameras: Parallelprojektion aus 8 Himmelsrichtungen x 2 Blickhoehen (waagrecht, 25 Grad von unten wie Bodenfotos), z-Puffer aus
# Flaechenpunkten, Aussenrand-Zellen = sichtbare Teilzelle mit Nachbar ohne Teil, der leer ist oder > TIEFE_ABS dahinter liegt (wie kante_signiert.
# rand_punkte). Behaelt das eingepflanzte Teil weniger als UMRISS_MIN seiner Aussenrand-Zellen, wechselt der Umriss den Besitzer -> Zone ueberspringen.
UMRISS_ZELLE = 0.05          # m Rasterzelle (Druckmass 0,07 m: feiner als das, was der Test unterscheiden soll)
UMRISS_MIN = 0.5             # Anteil Aussenrand nachher/vorher; darunter misst die Zone nicht mehr ihre eigene Kante
UMRISS_TIEFE = 0.02          # = kante_signiert.TIEFE_ABS
UMRISS_FENSTER = 2.0         # m: Rest-Geometrie nur im z-Bereich des Teils +- Fenster (Verdecker in der Naehe; Laufzeit)


def _flaechenpunkte(T, dichte, seed=0):
    """Gleichverteilte Punkte auf den Dreiecken, ~dichte Punkte je m2 (mindestens die Ecken)."""
    if not len(T): return np.zeros((0, 3))
    A = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); n = np.maximum(1, np.round(A * dichte)).astype(int)
    i = np.repeat(np.arange(len(T)), n); rng = np.random.default_rng(seed); u, v = rng.random(len(i)), rng.random(len(i)); s = u + v > 1
    u[s], v[s] = 1 - u[s], 1 - v[s]
    P = T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])
    return np.concatenate([P, T.reshape(-1, 3)])


def _aussenrand_zellen(Pt, Pr, blick, zelle=UMRISS_ZELLE):
    from scipy import ndimage
    v = np.asarray(blick, float); v /= np.linalg.norm(v); a = np.cross(v, [0, 0, 1.0]); a /= np.linalg.norm(a); c = np.cross(a, v)
    lo = np.array([(Pt @ a).min(), (Pt @ c).min()]) - 3 * zelle; hi = np.array([(Pt @ a).max(), (Pt @ c).max()]) + 3 * zelle
    sh = tuple(np.ceil((hi - lo) / zelle).astype(int) + 1)

    def puffer(P):
        D = np.full(sh, np.inf)
        if not len(P): return D
        ij = np.floor((np.stack([P @ a, P @ c], 1) - lo) / zelle).astype(int); m = (ij >= 0).all(1) & (ij[:, 0] < sh[0]) & (ij[:, 1] < sh[1])
        np.minimum.at(D, (ij[m, 0], ij[m, 1]), (P @ v)[m]); return D
    Dt, Dr = puffer(Pt), puffer(Pr)
    fin = ndimage.binary_closing(np.isfinite(Dt), iterations=1) | np.isfinite(Dt)                # Abtastluecken im Teil schliessen
    Dt = np.where(np.isfinite(Dt), Dt, ndimage.grey_erosion(np.where(np.isfinite(Dt), Dt, np.inf), size=3)); Dt[~fin] = np.inf
    vis = fin & (Dt <= Dr + UMRISS_TIEFE)
    Dm = np.minimum(Dt, Dr); rand = np.zeros(sh, bool)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        fq = np.roll(fin, (dx, dy), (0, 1)); dq = np.roll(Dm, (dx, dy), (0, 1))
        rand |= vis & ~fq & (~np.isfinite(dq) | (dq > Dt + UMRISS_TIEFE))
    return int(rand.sum())


UMRISS_HOEHEN = (0, 25, 50, 70)   # Grad Blick nach oben; Bodenfotos sehen hohe Teile steil (Dachfuss-Verlust erst ab 50 Grad: 0,57 / 70 Grad 0,28)
UMRISS_N_MIN = 50                  # Blickhoehe nur werten, wenn das Originalteil dort so viele Aussenrand-Zellen hat


def umriss_anteil(T0, T1, R, zelle=UMRISS_ZELLE):
    """Aussenrand-Zellen des eingepflanzten Teils T1 / des Originalteils T0 vor dem Rest R (Dreiecke in m), je Blickhoehe summiert ueber 8 Himmels-
    richtungen; Ergebnis = schlechteste Blickhoehe (ANNAHME: jede Blickhoehe kommt in den Fotos vor). -> (anteil, n0, n1, je_hoehe)."""
    z0, z1 = T0[..., 2].min() - UMRISS_FENSTER, T0[..., 2].max() + UMRISS_FENSTER
    R = R[(R[..., 2].max(1) >= z0) & (R[..., 2].min(1) <= z1)]; dichte = 4.0 / zelle ** 2
    P0, P1, Pr = _flaechenpunkte(T0, dichte), _flaechenpunkte(T1, dichte), _flaechenpunkte(R, dichte, seed=1)
    je = {}
    for hoch in UMRISS_HOEHEN:
        n0 = n1 = 0
        for w in range(0, 360, 45):
            e = np.radians(w); h = np.radians(hoch); blick = (np.cos(e) * np.cos(h), np.sin(e) * np.cos(h), np.sin(h))   # Blick nach oben (+z)
            n0 += _aussenrand_zellen(P0, Pr, blick, zelle); n1 += _aussenrand_zellen(P1, Pr, blick, zelle)
        je[hoch] = (n0, n1)
    gw = {h: n1 / n0 for h, (n0, n1) in je.items() if n0 >= UMRISS_N_MIN}
    if not gw: return 0.0, 0, 0, je
    h = min(gw, key=gw.get); return gw[h], je[h][0], je[h][1], je


def teile_einpflanzen(a, Z):
    ein = {}
    for e in a.ein:
        z, art, b = e.split(":"); ein[z] = (art, float(b))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
    import neben_details as ND, konvergenz as KV
    G = _stl_dreiecke(a.stl) / a.mm_je_m
    umriss = {}
    if getattr(a, "umriss_min", UMRISS_MIN) > 0:                                                    # 03.12.: Umriss-Besitzer pruefen
        for zg in sorted(ein):
            src = os.path.join(a.teile_ref, zg + ".stl")
            if not os.path.exists(src): continue
            art, b = ein[zg]; T = _stl_dreiecke(src) / a.mm_je_m; g = dict(Z[zg]["geo"]); g.setdefault("name", zg)
            q, n0, n1, je = umriss_anteil(T, TEIL_ARTEN[art](T, Z[zg]["geo"], b), G[~ND.auswahl(G, g)])
            umriss[zg] = dict(anteil=round(q, 3), zellen_vorher=n0, zellen_nachher=n1, je_blickhoehe={str(h): list(v) for h, v in je.items()})
            print(f"  Umriss {zg} {art} {b:+.3f}: schlechteste Blickhoehe {n0} -> {n1} Aussenrand-Zellen ({q:.2f}); je Hoehe "
                  + " ".join(f"{h}:{v[1] / max(v[0], 1):.2f}" for h, v in je.items()), flush=True)
            if q < a.umriss_min:
                print(f"  UEBERSPRUNGEN {zg}: Umriss wechselt den Besitzer (Anteil {q:.2f} < {a.umriss_min}) - Zone bleibt unveraendert", flush=True)
                del ein[zg]
    if not ein: sys.exit("FEHLER: alle Einpflanzungen uebersprungen (Umriss-Besitzer)")
    wahr = _gesamt_bauen(a, Z, G, ein, umriss, a.aus, a.teile_aus)
    if getattr(a, "null_aus", None):
        # 03.12.2026 NULL-BEZUG (Probe Kaufhaus: Original mk_px 0 in den Fensterzonen, gleich aufgebautes Gesamt-STL ohne Verschiebung 3,7-19 Tsd. px):
        # der Umbau des Gesamt-STL (Zonenflaechen raus, grosse Dreiecke zerteilt) aendert Verdeckung/Modellkanten selbst. Bezug fuer ein-minus-ref ist darum
        # derselbe Aufbau mit Betrag 0 fuer GENAU die eingepflanzten Zonen, nicht das Original.
        n_ = _gesamt_bauen(a, Z, G, {z: (art, 0.0) for z, (art, _b) in ein.items()}, umriss, a.null_aus, a.null_teile)
        json.dump(dict(quelle=a.stl, zonen=a.zonen, teile_ref=a.teile_ref, null_bezug_fuer=os.path.abspath(a.aus), wahrheit=n_), open(a.null_aus + ".json", "w"), indent=1)
        print(f"NULL-BEZUG (gleicher Aufbau, Betrag 0): {len(n_)} Zonen -> {a.null_aus}", flush=True)
    return wahr


def _gesamt_bauen(a, Z, G, ein, umriss, aus, teile_aus):
    """Teile (ein: {zone: (art, betrag)}) nach teile_aus + Gesamt-STL aus (Original ohne die Zonenflaechen + zerteilte Stuecke ausserhalb + Teile)."""
    import shutil
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
    import neben_details as ND, konvergenz as KV
    os.makedirs(teile_aus, exist_ok=True); wahr = {}
    neu = []
    for f in sorted(os.listdir(a.teile_ref)):
        if not f.endswith(".stl"): continue
        z = f[:-4]; zg = z.split("~")[0]; src = os.path.join(a.teile_ref, f)
        if zg not in ein: shutil.copyfile(src, os.path.join(teile_aus, f)); continue
        art, b = ein[zg]; T = _stl_dreiecke(src) / a.mm_je_m
        T2 = TEIL_ARTEN[art](T, Z[zg]["geo"], b); _schreiben(T2 * a.mm_je_m, os.path.join(teile_aus, f))
        if z == zg:
            neu.append(T2); ext0, ext1 = np.ptp(T.reshape(-1, 3), 0), np.ptp(T2.reshape(-1, 3), 0)
            wahr[z] = dict(art=art, betrag_m=b, erwartet="zu gross" if b > 0 else ("zu klein" if b < 0 else "unveraendert"), ecken=int(T.size // 3), umriss=umriss.get(z),
                           ausdehnung_m_vorher=np.round(ext0, 3).tolist(), ausdehnung_m_nachher=np.round(ext1, 3).tolist())
            print(f"  {z}: {art} {b:+.3f} m, Ausdehnung {np.round(ext0, 3)} -> {np.round(ext1, 3)} m", flush=True)
    fehlt = set(ein) - set(wahr)
    if fehlt: sys.exit(f"FEHLER: kein Teil fuer {sorted(fehlt)} in {a.teile_ref}")
    # Gesamt-STL wie konvergenz.teile_schreiben zerlegt: Flaechen der Zone (auswahl) und grosse, den Kasten querende Dreiecke (zerteilt) raus,
    # deren Stuecke AUSSERHALB der Zone wieder rein, eingepflanzte Teile dazu (sonst verdeckt das alte grosse Dreieck das geschrumpfte Teil).
    # 03.12.2026 FLAECHENVERLUST (Pod-Messung Martinstor/Kaufhaus, tests/test_einpflanz_null_flaeche.py): zerteilen() warf die Stuecke AUSSERHALB des
    # Kastens weg -> Null-Bezug 9,6 % (Martinstor) / 2,4 % (Kaufhaus) weniger Flaeche als das Original, Loecher im Dach, Kontrollzonen kippten.
    # Jetzt: Arbeitsmenge W der Reihe nach je Zone zerlegen (aussen_behalten), Stuecke im Zonen-Auswahlbereich raus - auch Stuecke, die eine fruehere
    # Zone erzeugt hat (sonst bliebe die alte Wand im Kasten einer spaeteren Zone doppelt stehen).
    def _fl(T): return float(0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum()) if len(T) else 0.0
    W = G; raus = 0; a_raus = 0.0
    for z in wahr:
        g = dict(Z[z]["geo"]); g.setdefault("name", z); sel = ND.auswahl(W, g); kmin, kmax = KV.bauteil_kasten(g, rand=0.3)
        kante_ = np.linalg.norm(W - np.roll(W, 1, axis=1), axis=2).max(1)
        gross = ~sel & (kante_ > 0.1) & (W.min(1) <= kmax).all(1) & (W.max(1) >= kmin).all(1)
        raus += int(sel.sum() + gross.sum()); stuecke = [W[~sel & ~gross]]; a_raus += _fl(W[sel])
        if gross.any():
            Tz = KV.zerteilen(W[gross], kmin, kmax, kante=0.25, aussen_behalten=True); dz = ND.auswahl(Tz, g); stuecke.append(Tz[~dz]); a_raus += _fl(Tz[dz])
        W = np.concatenate(stuecke)
    # FLAECHENBILANZ (Fehlerpfad, nie still): Rest + im Zonenbereich Herausgenommenes = Original (Erhaltung beim Zerlegen). Abweichung > FLAECHE_TOL -> Abbruch.
    # Originalteile (teile_ref, separat geschnitten) nur als Hinweiszeile - sie koennen aus einem anderen Schnitt stammen (Test Z8: Hand-Zylinder).
    a_g, a_w = _fl(G), _fl(W); a_t = sum(_fl(_stl_dreiecke(os.path.join(a.teile_ref, z + ".stl")) / a.mm_je_m) for z in wahr)
    bil = (a_w + a_raus) / max(a_g, 1e-9)
    print(f"Flaechenbilanz: Rest {a_w:.2f} + herausgenommen {a_raus:.2f} = {a_w + a_raus:.2f} m2, Original {a_g:.2f} m2 ({bil:.4f}); "
          f"Originalteile teile_ref {a_t:.2f} m2", flush=True)
    if abs(bil - 1) > FLAECHE_TOL:
        sys.exit(f"FEHLER: Gesamt-STL-Umbau verliert/verdoppelt Modellflaeche ({100 * (bil - 1):+.2f} % > {100 * FLAECHE_TOL:.1f} %) - Verdeckung/Modellkanten "
                 f"waeren nicht die des Originals; {aus} nicht geschrieben")
    _schreiben(np.concatenate([W] + neu) * a.mm_je_m, aus)
    print(f"Gesamt-STL: {raus} Dreiecke raus/zerlegt, Rest {len(W)} + {sum(len(t) for t in neu)} eingepflanzte -> {aus}", flush=True)
    # 03.12.2026: Vermerk fuer dreiervergleich (vorbelegt_): ohne ihn loescht dessen Frische-Pruefung den Teile-Ordner und schneidet aus dem Gesamt-STL neu (Lauf-1-Fehler)
    import hashlib
    json.dump(dict(gesamt_stl=os.path.abspath(aus), gesamt_sha1=hashlib.sha1(open(aus, "rb").read()).hexdigest(), teile_ref=os.path.abspath(a.teile_ref),
                   teile=sorted(f[:-4] for f in os.listdir(teile_aus) if f.endswith(".stl")), eingepflanzt=sorted(wahr)),
              open(os.path.join(teile_aus, "einpflanzung.json"), "w"), indent=1)
    return wahr


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--zonen", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--ein", action="append", default=[], help="zone:art:betrag_m (+ = Modell groesser)")
    ap.add_argument("--auto", type=int, default=0, help="N Zonen selbst waehlen (rund -> radius, fassade -> hoehe; z-Bereiche getrennt, Vorzeichen abwechselnd)")
    ap.add_argument("--betrag", type=float, default=0.10, help="Kantenverschiebung fuer --auto (m, > Druckmass 0,07)")
    ap.add_argument("--teile_ref", help="03.12.: ausgeschnittene Zonen-Teile des Originals (dreiervergleich teile/<stl>) - am Teil einpflanzen")
    ap.add_argument("--teile_aus", help="Ausgabe-Teileordner (= <dreiervergleich --aus>/teile/<neuer stl-name>)")
    ap.add_argument("--umriss_min", type=float, default=UMRISS_MIN, help="03.12.: Zone ueberspringen, wenn das Teil weniger als diesen Anteil seiner "
                    "Aussenrand-Zellen behaelt (Umriss wechselt den Besitzer); 0 = aus. Nur mit --teile_ref")
    ap.add_argument("--null_aus", help="03.12.: zusaetzlich NULL-BEZUG = gleicher Aufbau des Gesamt-STL mit Betrag 0 fuer genau die eingepflanzten Zonen "
                    "(Bezug ref fuer ein-minus-ref; das Original verdeckt anders). Nur mit --teile_ref und --null_teile")
    ap.add_argument("--null_teile", help="Teileordner des Null-Bezugs (= <dreiervergleich --aus>/teile/<name>)")
    ap.add_argument("--mm_je_m", type=float, default=1000.0 / 87, help="STL-Einheit je Meter Wirklichkeit (objekt.json stl_massstab 87, stl_einheit_mm -> 1000/87)")
    a = ap.parse_args(argv)
    Z = json.load(open(a.zonen)); Z = Z.get("zonen", Z); m = trimesh.load(a.stl, force="mesh"); V = np.asarray(m.vertices, float) / a.mm_je_m      # Zonen in m Wirklichkeit
    wahr = {}
    if a.auto: a.ein = a.ein + auto_wahl(Z, a.auto, a.betrag)
    if not a.ein: sys.exit("FEHLER: keine Zone (--ein oder --auto)")
    if a.null_aus and not (a.teile_ref and a.null_teile): sys.exit("FEHLER: --null_aus braucht --teile_ref und --null_teile")
    if a.teile_ref:
        wahr = teile_einpflanzen(a, Z); json.dump(dict(quelle=a.stl, zonen=a.zonen, teile_ref=a.teile_ref, wahrheit=wahr), open(a.aus + ".json", "w"), indent=1)
        print(f"EINGEPFLANZT (am Teil): {len(wahr)} Zonen -> {a.teile_aus}"); return
    for e in a.ein:
        z, art, b = e.split(":"); b = float(b); g = Z[z]["geo"]
        V, n = ARTEN[art](V, g, b)
        if n == 0: sys.exit(f"FEHLER: {z} ({art}) trifft keine Ecke - Zone/Geometrie pruefen")
        wahr[z] = dict(art=art, betrag_m=b, erwartet="zu gross" if b > 0 else "zu klein", ecken=n)
        print(f"  {z}: {art} {b:+.3f} m -> {n} Ecken", flush=True)
    m.vertices = V * a.mm_je_m; m.export(a.aus); json.dump(dict(quelle=a.stl, zonen=a.zonen, wahrheit=wahr), open(a.aus + ".json", "w"), indent=1)
    print(f"EINGEPFLANZT: {len(wahr)} Zonen -> {a.aus}")


if __name__ == "__main__":
    main()
