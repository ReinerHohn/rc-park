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
Grenze: Ecken an der Kastengrenze verschieben sich mit (kleine Risse im Netz sind fuer die Rueckprojektion egal, nicht druckfaehig)."""
import sys, json, argparse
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


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--zonen", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--ein", action="append", default=[], help="zone:art:betrag_m (+ = Modell groesser)")
    ap.add_argument("--auto", type=int, default=0, help="N Zonen selbst waehlen (rund -> radius, fassade -> hoehe; z-Bereiche getrennt, Vorzeichen abwechselnd)")
    ap.add_argument("--betrag", type=float, default=0.10, help="Kantenverschiebung fuer --auto (m, > Druckmass 0,07)")
    ap.add_argument("--mm_je_m", type=float, default=1000.0 / 87, help="STL-Einheit je Meter Wirklichkeit (objekt.json stl_massstab 87, stl_einheit_mm -> 1000/87)")
    a = ap.parse_args(argv)
    Z = json.load(open(a.zonen)); Z = Z.get("zonen", Z); m = trimesh.load(a.stl, force="mesh"); V = np.asarray(m.vertices, float) / a.mm_je_m      # Zonen in m Wirklichkeit
    wahr = {}
    if a.auto: a.ein = a.ein + auto_wahl(Z, a.auto, a.betrag)
    if not a.ein: sys.exit("FEHLER: keine Zone (--ein oder --auto)")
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
