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


def auto_wahl(Z, n, b):
    """Generische Zonenwahl: Gruppen-Zonen (kein '~'), rund -> radius, fassade (z-Hoehe >= 0,3 m) -> hoehe; Zonen, deren z-Bereich (+-0,5 m) eine schon
    gewaehlte Zone derselben Art/Fassade schneidet, fallen weg (sonst veraendert eine Einpflanzung die Nachbarzone). Vorzeichen abwechselnd."""
    out, belegt = [], []
    for z in sorted(Z):
        g = (Z[z] or {}).get("geo") or {}
        if "~" in z or g.get("art") not in ("rund", "fassade") or g["z1"] - g["z0"] < 0.3: continue
        if any(not (g["z1"] + 0.5 < z0 or g["z0"] - 0.5 > z1) for z0, z1 in belegt): continue
        art = "radius" if g["art"] == "rund" else "hoehe"; s = b if len(out) % 2 == 0 else -b
        out.append(f"{z}:{art}:{s:+.3f}"); belegt.append((g["z0"], g["z1"]))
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


def teile_einpflanzen(a, Z):
    import shutil
    os.makedirs(a.teile_aus, exist_ok=True); wahr = {}; ein = {}
    for e in a.ein:
        z, art, b = e.split(":"); ein[z] = (art, float(b))
    neu = []
    for f in sorted(os.listdir(a.teile_ref)):
        if not f.endswith(".stl"): continue
        z = f[:-4]; zg = z.split("~")[0]; src = os.path.join(a.teile_ref, f)
        if zg not in ein: shutil.copyfile(src, os.path.join(a.teile_aus, f)); continue
        art, b = ein[zg]; T = _stl_dreiecke(src) / a.mm_je_m
        T2 = TEIL_ARTEN[art](T, Z[zg]["geo"], b); _schreiben(T2 * a.mm_je_m, os.path.join(a.teile_aus, f))
        if z == zg:
            neu.append(T2); ext0, ext1 = np.ptp(T.reshape(-1, 3), 0), np.ptp(T2.reshape(-1, 3), 0)
            wahr[z] = dict(art=art, betrag_m=b, erwartet="zu gross" if b > 0 else "zu klein", ecken=int(T.size // 3),
                           ausdehnung_m_vorher=np.round(ext0, 3).tolist(), ausdehnung_m_nachher=np.round(ext1, 3).tolist())
            print(f"  {z}: {art} {b:+.3f} m, Ausdehnung {np.round(ext0, 3)} -> {np.round(ext1, 3)} m", flush=True)
    fehlt = set(ein) - set(wahr)
    if fehlt: sys.exit(f"FEHLER: kein Teil fuer {sorted(fehlt)} in {a.teile_ref}")
    # Gesamt-STL wie konvergenz.teile_schreiben zerlegt: Flaechen der Zone (auswahl) und grosse, den Kasten querende Dreiecke (zerteilt) raus,
    # deren Stuecke AUSSERHALB der Zone wieder rein, eingepflanzte Teile dazu (sonst verdeckt das alte grosse Dreieck das geschrumpfte Teil).
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
    import neben_details as ND, konvergenz as KV
    G = _stl_dreiecke(a.stl) / a.mm_je_m; rest = np.ones(len(G), bool); dazu = []
    lo_, hi_ = G.min(1), G.max(1); kante_ = np.linalg.norm(G - np.roll(G, 1, axis=1), axis=2).max(1)
    for z in wahr:
        g = dict(Z[z]["geo"]); g.setdefault("name", z); sel = ND.auswahl(G, g); kmin, kmax = KV.bauteil_kasten(g, rand=0.3)
        gross = rest & ~sel & (kante_ > 0.1) & (lo_ <= kmax).all(1) & (hi_ >= kmin).all(1)
        if gross.any():
            Tz = KV.zerteilen(G[gross], kmin, kmax, kante=0.25); dazu.append(Tz[~ND.auswahl(Tz, g)])
        rest &= ~sel & ~gross
    _schreiben(np.concatenate([G[rest]] + dazu + neu) * a.mm_je_m, a.aus)
    print(f"Gesamt-STL: {int((~rest).sum())} Dreiecke raus, {sum(len(t) for t in dazu)} Stuecke ausserhalb + {sum(len(t) for t in neu)} eingepflanzte -> {a.aus}", flush=True)
    return wahr


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--zonen", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--ein", action="append", default=[], help="zone:art:betrag_m (+ = Modell groesser)")
    ap.add_argument("--auto", type=int, default=0, help="N Zonen selbst waehlen (rund -> radius, fassade -> hoehe; z-Bereiche getrennt, Vorzeichen abwechselnd)")
    ap.add_argument("--betrag", type=float, default=0.10, help="Kantenverschiebung fuer --auto (m, > Druckmass 0,07)")
    ap.add_argument("--teile_ref", help="03.12.: ausgeschnittene Zonen-Teile des Originals (dreiervergleich teile/<stl>) - am Teil einpflanzen")
    ap.add_argument("--teile_aus", help="Ausgabe-Teileordner (= <dreiervergleich --aus>/teile/<neuer stl-name>)")
    ap.add_argument("--mm_je_m", type=float, default=1000.0 / 87, help="STL-Einheit je Meter Wirklichkeit (objekt.json stl_massstab 87, stl_einheit_mm -> 1000/87)")
    a = ap.parse_args(argv)
    Z = json.load(open(a.zonen)); Z = Z.get("zonen", Z); m = trimesh.load(a.stl, force="mesh"); V = np.asarray(m.vertices, float) / a.mm_je_m      # Zonen in m Wirklichkeit
    wahr = {}
    if a.auto: a.ein = a.ein + auto_wahl(Z, a.auto, a.betrag)
    if not a.ein: sys.exit("FEHLER: keine Zone (--ein oder --auto)")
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
