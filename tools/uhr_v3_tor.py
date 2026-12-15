#!/usr/bin/env python3
"""uhr_v3_tor.py - FINDER-TOR fuer den V3-Uhr-Baukasten (14.12.2026, Planschritt G5, Klasse "Baukasten ohne Tor").
Verwandt: tools/uhr_variante.py (Tor vektor gegen raster, Messbauten mit UHR_VARIANTE), tools/abweichungsfinder.py (--zone/--zone_teil, Zonenmessung), tools/uhr_v3_tor.py ist das Tor fuer den V3-Baukasten.

BEFUND: bauteile.uhren_aus_json baut die V3-Uhr (uhr_v3_bauen, Baukasten aus U['v3']) IMMER, sobald uhr_auf_ebene U['v3'] liefert. tools/uhr_variante.py misst nur
'vektor' gegen 'raster' (Messbauten mit UHR_VARIANTE gesetzt = V3 uebersprungen). Der V3-Baukasten durchlief also NIE ein Rueckprojektions-Tor (Nutzerentscheid
29.11.: Baukasten nur mit Tor). Kurzkette 221616: Nord-Uhr-Zone im Finder 0,90 (Bezug, auch mit OHNE_UHR_V3) -> 2,45 (V3), Gesamt 54,31 -> 56,21; vier Hypothesen
(Wandebene, Ziffernmass, Ringhoehe, Mitte/Durchmesser) widerlegt (modelle/NICHTS_GEBRACHT.md).

TOR: je Uhr mit U['v3'] zwei Messbauten (alt = OHNE_UHR_V3=1, U['variante'] raster/vektor wie entschieden; v3 = Baukasten), Finder NUR mit den Kameras, die die Uhr
sehen (abweichungsfinder --zone, dieselbe Liste fuer beide Modelle, aus Kamerapose), Summe der Flecken-Schwere in der Zone (Uhr samt direkter Umgebung: Abstand zur
Uhrmitte <= ZONE_ABSTAND_M waagerecht, |z - z_Uhr| <= Radius + ZONE_RAND_M). Weniger Schwere gewinnt; Unterschied < GLEICHSTAND_SCHWERE -> alt (der bereits per
Foto-F1 entschiedene Pfad; V3 hat keine F1-Messung). Nicht gemessen -> alt ("kein Baukasten ohne Tor"). Ergebnis U['v3_tor'] in audit/uhren_auto.json; der Generator
baut V3 nur, wenn U['v3_tor']['gewaehlt'] != 'alt' (RCPARK_UHR_V3_ERZWINGEN=1 ignoriert die Entscheidung - nur fuer die Messbauten).

Aufruf: tools/py tools/uhr_v3_tor.py audit/uhren_auto.json --objekt modelle/<ziel>/objekt.json --daten DATEN [--aus ORDNER]   Exit 0 ok, 3 keine V3-Uhr, 5 Messung gescheitert.
"""
import sys, os, json, subprocess, shutil, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
ZONE_RAND_M = 3.0          # Register: uhr_v3_tor.ZONE_RAND_M
ZONE_ABSTAND_M = 8.0       # Register: uhr_v3_tor.ZONE_ABSTAND_M
GLEICHSTAND_SCHWERE = 0.05  # Register: uhr_v3_tor.GLEICHSTAND_SCHWERE
ZONE_KAMERAS_MAX = 40      # je Kameraschnitt (a gerade / b ungerade Position der sortierten Zonenliste); Beleg: Doku 15.12. (30 Kameras, ein Schnitt: Nord im Lauf 1 alt, in der Kette V3 - Voll 160 Kameras: alt)


def zone_summe(befunde, P, r_uhr, rand=ZONE_RAND_M, abstand=ZONE_ABSTAND_M):
    """Summe der Schwere der Finder-Befunde in der Zone der Uhr (Modellrahmen der STL). Rueckgabe (summe, anzahl)."""
    P = np.asarray(P, float); s = 0.0; n = 0
    for f in befunde:
        m = np.asarray(f["mitte"], float)
        if abs(m[2] - P[2]) <= r_uhr + rand and float(np.hypot(m[0] - P[0], m[1] - P[1])) <= abstand: s += float(f["schwere"]); n += 1
    return round(s, 3), n


def entscheiden_v3(s_v3, s_alt, gleich=GLEICHSTAND_SCHWERE):
    """Entscheidung auf EINEM Kameraschnitt. s_* = Zonen-Schwere oder None (nicht gemessen). Rueckgabe (gewaehlt 'v3'|'alt', grund)."""
    if s_v3 is None or s_alt is None: return "alt", "Finder-Zone nicht gemessen - kein Baukasten ohne Tor"
    if s_v3 < s_alt - gleich: return "v3", f"Finder-Zone V3 {s_v3:.2f} < alt {s_alt:.2f} - {gleich}"
    return "alt", f"Finder-Zone V3 {s_v3:.2f} nicht < alt {s_alt:.2f} - {gleich}"


def entscheiden_schnitte(paare, gleich=GLEICHSTAND_SCHWERE):
    """STABILE Entscheidung (15.12.2026, Klasse 'Tor misst auf einem Kamerasatz, der den Unterschied nicht stabil zeigt'): paare = [(zone_v3, zone_alt), ...] aus
    mindestens zwei UNABHAENGIGEN Kameraschnitten. V3 nur, wenn JEDER Schnitt V3 vorn sieht; sonst alt (alt ist der Bezug). Rueckgabe (gewaehlt, grund)."""
    if len(paare) < 2: return "alt", "weniger als zwei Kameraschnitte gemessen - kein Baukasten ohne stabiles Tor"
    e = [entscheiden_v3(v, a, gleich) for v, a in paare]
    gew = "v3" if all(g == "v3" for g, _ in e) else "alt"
    return gew, ("alle Schnitte V3 vorn: " if gew == "v3" else "Schnitte uneinig oder alt vorn: ") + " | ".join(g for _, g in e)


def uhr_mitte(F, U):
    """Uhrmitte im Modellrahmen (wie bauteile.Wand.punkt, ohne den schweren Import): a = F['o'], t = Richtung d, u entlang t, z hoch."""
    o = np.array(F["o"], float)[:2]; d = np.array(F["d"], float)[:2]; t = d / np.linalg.norm(d); V = U["v3"]
    return np.array([o[0] + float(V["u"]) * t[0], o[1] + float(V["u"]) * t[1], float(V["z"])]), 0.5 * float(V["d_aussen"])


def bauen(objekt, ziel_dir, env_zus, direkt):
    O = json.load(open(objekt)); R0 = os.path.dirname(os.path.dirname(ziel_dir)); ziel = os.path.basename(ziel_dir)
    env = dict(os.environ, RCPARK_NUR_BAUEN="1", **env_zus)
    bc = ["bash", "-c", O["generator"]] if direkt else ["bash", "tools/bauen_abnehmen.sh", ziel]
    r = subprocess.run(bc, cwd=R0, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    stl = O["stl"] if os.path.isabs(O["stl"]) else os.path.join(R0, O["stl"])
    return r.returncode, stl, r.stdout


def finder(objekt, stl, aus, name, zone, daten, py, teil):
    od = os.path.dirname(os.path.abspath(objekt)); bz = os.path.join(od, "bestand")
    cmd = [py, "-W", "ignore", "-I", os.path.join(HIER, "abweichungsfinder.py"), objekt, "--stl", stl, "--name", name, "--aus", aus, "--kameras", "0",
           "--zone=" + ",".join(f"{x:.4f}" for x in zone), "--zone_max", str(ZONE_KAMERAS_MAX), "--zone_teil", teil, "--bilder", "0"]
    if os.path.exists(os.path.join(bz, "finder_fotosatz.json")): cmd += ["--kameras_wie", os.path.join(bz, "finder_fotosatz.json")]
    if os.path.exists(os.path.join(bz, "finder_bezug.json")): cmd += ["--bezug", os.path.join(bz, "finder_bezug.json")]
    if daten: cmd += ["--daten", daten]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    open(os.path.join(aus, f"finder_{name}.log"), "w").write(r.stdout)
    for pf in (os.path.join(aus, name, "abweichungen.json"), os.path.join(aus, "abweichungen.json")):
        if os.path.exists(pf): return json.load(open(pf)).get("befunde") or []
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("uhren_json"); ap.add_argument("--objekt", required=True); ap.add_argument("--daten"); ap.add_argument("--aus")
    ap.add_argument("--direkt", action="store_true"); a = ap.parse_args()
    J = json.load(open(a.uhren_json)); uhren = [(fid, F, U) for fid, F in J.items() for U in F.get("uhren", []) if isinstance(U.get("v3"), dict)]
    if not uhren: print("UHR-V3-TOR: keine Uhr mit V3 - nichts zu entscheiden"); return 3
    aus = a.aus or os.path.join(os.path.dirname(os.path.abspath(a.uhren_json)), "uhr_v3_tor"); os.makedirs(aus, exist_ok=True)
    zd = os.path.dirname(os.path.abspath(a.objekt)); st = {}
    for var, env in (("alt", {"OHNE_UHR_V3": "1"}), ("v3", {"RCPARK_UHR_V3_ERZWINGEN": "1"})):
        rc, stl, out = bauen(a.objekt, zd, env, a.direkt); open(os.path.join(aus, f"bau_{var}.log"), "w").write(out)
        if rc not in (0, 1) or not os.path.exists(stl): print(f"UHR-V3-TOR: Messbau {var} gescheitert (rc {rc})"); return 5
        st[var] = os.path.join(aus, f"{var}.stl"); shutil.copy2(stl, st[var])
    fb = {}
    for fid, F, U in uhren:
        P, r = uhr_mitte(F, U); zone = [float(P[0]), float(P[1]), float(P[2]), r]
        for var in ("alt", "v3"):
            for teil in ("a", "b"):
                bf = finder(a.objekt, st[var], aus, f"{var}_{fid}_{teil}", zone, a.daten, sys.executable, teil)
                fb[(var, fid, teil)] = None if bf is None else zone_summe(bf, P, r)
        paare = [(None if fb[("v3", fid, t)] is None else fb[("v3", fid, t)][0], None if fb[("alt", fid, t)] is None else fb[("alt", fid, t)][0]) for t in ("a", "b")]
        gew, grund = entscheiden_schnitte(paare)
        U["v3_tor"] = dict(gewaehlt=gew, grund=grund, schnitte={t: dict(zone_v3=fb[("v3", fid, t)], zone_alt=fb[("alt", fid, t)]) for t in ("a", "b")},
                           zone=dict(mitte=[round(x, 3) for x in zone[:3]], radius=round(r, 3), rand_m=ZONE_RAND_M, abstand_m=ZONE_ABSTAND_M),
                           kameras_max=ZONE_KAMERAS_MAX, quelle="tools/uhr_v3_tor.py (Finder-Zonenmessung, zwei Kameraschnitte, gleiche Kameras beider Modelle)")
        print(f"UHR-V3-TOR {fid}: gewaehlt {gew.upper()} ({grund}); Schnitte {paare}")
    json.dump(J, open(a.uhren_json, "w"), indent=1)
    rc, stl, out = bauen(a.objekt, zd, {}, a.direkt)          # Endstand mit der Entscheidung (Generator liest U['v3_tor'])
    print(f"UHR-V3-TOR: Endstand gebaut rc {rc}")
    return 0 if rc in (0, 1) else 5


if __name__ == "__main__": sys.exit(main())
