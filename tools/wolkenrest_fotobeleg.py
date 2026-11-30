#!/usr/bin/env python3
"""wolkenrest_fotobeleg.py - FOTO-ANNAHMEREGEL fuer Koerper aus dem Wolkenrest (Band/Ring/Kasten/Stab aus tools/wolke_rest.py), 28.11.2026.

Anlass (Audit 28.11., Schwabentor-1122): sechs Baender (band0-4, band9) und kasten0 wurden gebaut, weil danach MEHR WOLKENPUNKTE am Modell lagen
(tools/koerper_schleife.py, Gewinn >= 30 %) - Profil, Ausladung und Hoehe stammten aus der dichten Wolke, die Wolke pruefte sich selbst. KERNMETHODE:
Gestalt nur aus Fotokanten + Triangulation; Wolke nur Lage-Veto. Diese Regel entscheidet je Wolken-Haufen OHNE Wolkenmass:
  BAND/RING: Mass nur aus dem Linien-Sweep (audit/linien_auto.json, tools/linien_bauteile.py: waagerechte Mehrfoto-Kanten, Ausladung aus der Tiefe,
     >= MIN_FOTOS Fotos). Passt ein Foto-Bauteil (gleiche Fassade, u ueberlappt, z ueberlappt +-z_rand) -> 'ersetzt' (das Foto-Bauteil baut
     bauteile.linien_aus_json; der Wolkenkoerper wird NICHT gebaut). Liegt der Haufen in einer Ausschlusszone der Linien-Stufe (Vorbau, Uhr, Fenster)
     -> 'ausschluss' (Gestalt dort aus jener Stufe). Sonst 'kein' = NICHT gebaut, Beleg 'kein Fotomass'.
  KASTEN: Oberkante als Fotokante (linien_auto 'kanten': >= MIN_FOTOS Fotos, nicht ausgeschlossen, Ausladung gemessen >= 0,2 m, |z - z1| <= kante_dz (0,3 m Suchfenster),
     u-Ueberlappung >= 50 %) -> 'foto' mit Mass AUS DER KANTE (u0/u1, z1, Front w1 = Ausladung); Unterkante ebenso oder Boden (ANNAHME: Wolke zeigt nur
     den Bodenkontakt = Lage). Sonst 'kein'.
  STAB: der Linien-Sweep misst keine lotrechten Staebe -> immer 'kein' (bis eine lotrechte Kantenstufe existiert).
  Ohne linien_auto.json: alles 'kein' (Kettenstufe 'bauplan_linien' nicht gelaufen).
Die Wolke liefert nur die LAGE (welche Fassade, welcher u/z-Bereich) - nie ein Mass. Rund (Drehkoerper) ist hier nicht geregelt (eigene Stufe).
Verwandt: tools/linien_bauteile.py (liefert das Fotomass), tools/wolke_rest.py (Haufen + Lage), tools/koerper_schleife.py (Treiber, nutzt diese Regel
vor dem Bau; Wolkengewinn nur noch Lage-Veto), tools/bauteile.py wolkenrest_koerper (Generator, nutzt diese Regel), tools/lose_teile.py (Kontakt-Guard).
Vorlaeufer: Annahmeregel 'Wolkenpunkte am Modell' in tools/koerper_schleife.py (21.11., ersetzt). Bibliothek ohne manifold (nur json/math).
"""
import json, math, os

MIN_FOTOS = 3          # wie tools/linien_bauteile.py SW['MIN_FOTOS'] (Formfamilie aus >= 3 Fotos, CLAUDE.md)
FOTO_TYPEN = ("band", "gesims", "verdachung")


def linien_laden(datei):
    if not datei or not os.path.exists(datei): return None
    try: return json.load(open(datei)).get("fassaden") or {}
    except Exception: return None


def _uw(f, x, y):
    o, d, n = f["o"], f["d"], f["n"]; return (x - o[0]) * d[0] + (y - o[1]) * d[1], (x - o[0]) * n[0] + (y - o[1]) * n[1]


def _ecken(H):
    """Grundriss-Ecken (x, y) des Haufens aus seiner Lage (Wolke = nur Lage)."""
    m = H.get("mass") or {}
    if H.get("form") == "kasten" and "o" in m:
        o, d, n = m["o"], m["d"], m["n"]; return [(o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1]) for u in (m["u0"], m["u1"]) for w in (m["w0"], m["w1"])]
    if m.get("grenzen"): g = m["grenzen"]; return [(g[0], g[1]), (g[2], g[1]), (g[0], g[3]), (g[2], g[3])]
    if "x" in m: return [(m["x"], m["y"])]
    k = H.get("kasten")
    if k: return [(k[0], k[1]), (k[3], k[1]), (k[0], k[4]), (k[3], k[4])]
    return []


def fassade_fuer(H, L, w_min=-1.0, w_max=3.5):
    """Fassade, vor der der Haufen liegt: Mitte in der Zone (u +-0,5 m), Abstand zur Wandebene w_min..w_max; die naechste gewinnt. -> (fid, u0, u1, w0, w1) oder None."""
    E = _ecken(H); best = None
    if not E: return None
    for fid, f in (L or {}).items():
        U, W = zip(*[_uw(f, x, y) for x, y in E]); um, wm = 0.5 * (min(U) + max(U)), 0.5 * (min(W) + max(W)); z = f.get("zone") or [-1e9, 1e9]
        if not (z[0] - 0.5 <= um <= z[1] + 0.5 and w_min <= wm <= w_max): continue
        if best is None or abs(wm) < abs(best[-1]): best = (fid, min(U), max(U), min(W), max(W), wm)
    return best[:5] if best else None


def _ueber(a0, a1, b0, b1): return max(0.0, min(a1, b1) - max(a0, b0))


def beleg(H, L, z_rand=0.3, kante_dz=0.3, min_fotos=MIN_FOTOS):   # ANNAHME: Suchfenster 0,3 m = Lagefehler der Wolke (Ausladung x tan Blickhoehe), nur Suche, kein Mass
    """Foto-Annahmeregel fuer einen Haufen H (Eintrag aus koerper_auto.json) gegen L (linien_auto.json['fassaden']).
    -> dict(art='ersetzt'|'ausschluss'|'foto'|'kein'|'frei', grund=..., fassade=..., mass=... (nur 'foto': Kastenmass aus Fotokanten im Rahmen der Fassade))."""
    form = H.get("form"); m = H.get("mass") or {}
    # 'frei' (rund u. a.) = nur KANDIDAT der Lage: seit 29.11.2026 (Quelle als Feld) baut bauteile.fotokoerper_aus_wolkenlage Rund nur mit Foto-Umriss (gestalt_quelle)
    if form not in ("band", "ring", "kasten", "stab"): return dict(art="frei", grund=f"Form '{form}' nicht durch diese Regel geregelt (Kandidat; Gestalt nur mit Foto-Messung im Baustein)")
    if L is None: return dict(art="kein", grund="kein Fotomass: audit/linien_auto.json fehlt (Kettenstufe 'bauplan_linien' nicht gelaufen)")
    if form == "stab": return dict(art="kein", grund="kein Fotomass: der Linien-Sweep misst keine lotrechten Staebe (Radius/Profil nur aus der Wolke)")
    z0, z1 = float(m.get("z0", 0)), float(m.get("z1", 0))
    if form == "ring":                                                      # umlaufend: jede Fassade mit einem Foto-Bauteil auf der Hoehe
        tr = [(fid, i, B) for fid, f in L.items() for i, B in enumerate(f.get("bauteile", [])) if B.get("typ") in FOTO_TYPEN and (B.get("fotos") or 0) >= min_fotos and (B.get("ausladung") or 0) > 0
              and _ueber(B["z0"], B["z1"], z0 - z_rand, z1 + z_rand) > 0]
        if tr: return dict(art="ersetzt", fassade=",".join(sorted({t[0] for t in tr})), grund="Mass aus dem Linien-Sweep: " + "; ".join(f"{fid} {B['typ']} z {B['z0']:.2f}..{B['z1']:.2f} Ausladung {B['ausladung']:.2f} m ({B['fotos']} Fotos)" for fid, _, B in tr) + " - gebaut von bauteile.linien_aus_json, Wolkenring nicht gebaut")
        return dict(art="kein", grund=f"kein Fotomass: kein Foto-Bauteil (Linien-Sweep, >= {min_fotos} Fotos) auf z {z0:.2f}..{z1:.2f} an irgendeiner Fassade")
    F_ = fassade_fuer(H, L)
    if F_ is None: return dict(art="kein", grund="kein Fotomass: Lage vor keiner Fassade des Linien-Sweeps")
    fid, u0, u1, w0, w1 = F_; f = L[fid]; um = 0.5 * (u0 + u1)
    if form == "band":
        tr = [(i, B) for i, B in enumerate(f.get("bauteile", [])) if B.get("typ") in FOTO_TYPEN and (B.get("fotos") or 0) >= min_fotos and (B.get("ausladung") or 0) > 0
              and _ueber(B["z0"], B["z1"], z0 - z_rand, z1 + z_rand) > 0 and _ueber(B["u0"], B["u1"], u0, u1) > 0]
        if tr: return dict(art="ersetzt", fassade=fid, grund="Mass aus dem Linien-Sweep: " + "; ".join(f"{fid} {B['typ']} #{i} u {B['u0']:.2f}..{B['u1']:.2f} z {B['z0']:.2f}..{B['z1']:.2f} Ausladung {B['ausladung']:.2f} m ({B['fotos']} Fotos)" for i, B in tr) + " - gebaut von bauteile.linien_aus_json, Wolkenband nicht gebaut")
    else:                                                                   # kasten: Oberkante (und Unterkante oder Boden) als Fotokante
        def kante(zs, aus_min):
            K = [k for k in f.get("kanten", []) if k.get("aus") is None and (k.get("fotos") or 0) >= min_fotos and k.get("ausladung") is not None and k["ausladung"] >= aus_min
                 and abs(k["z"] - zs) <= kante_dz and _ueber(k["u0"], k["u1"], u0, u1) >= 0.5 * min(u1 - u0, k["u1"] - k["u0"])]
            return max(K, key=lambda k: (k["fotos"], -abs(k["z"] - zs))) if K else None
        ko = kante(z1, 0.2)
        if ko:
            ku = None if m.get("bis_boden") else kante(z0, 0.0)
            if m.get("bis_boden") or ku:
                zu = 0.0 if m.get("bis_boden") else float(ku["z"])
                return dict(art="foto", fassade=fid, mass=dict(o=list(f["o"]), d=list(f["d"]), n=list(f["n"]), u0=float(ko["u0"]), u1=float(ko["u1"]), z0=zu, z1=float(ko["z"]), w1=float(ko["ausladung"]),
                                                             fotos=int(min(ko["fotos"], ku["fotos"]) if ku else ko["fotos"])),   # 29.11.2026: Fotozahl fuer gestalt_quelle
                            grund=f"Fotomass: Oberkante {fid} z {ko['z']:.2f} u {ko['u0']:.2f}..{ko['u1']:.2f} Ausladung {ko['ausladung']:.2f} m ({ko['fotos']} Fotos, {ko.get('aus') or 'Linien-Sweep'})"
                                  + (f", Unterkante z {ku['z']:.2f} ({ku['fotos']} Fotos)" if ku else ", unten bis zum Boden (ANNAHME: Wolke zeigt Bodenkontakt = nur Lage)"))
            else: return dict(art="kein", fassade=fid, grund=f"kein Fotomass: Oberkante z {ko['z']:.2f} belegt, Unterkante z {z0:.2f} ohne Fotokante")
    zm = 0.5 * (z0 + z1)
    for a in f.get("ausschluss", []):
        if len(a) >= 5 and a[0] - 0.1 <= um <= a[1] + 0.1 and a[2] - 0.1 <= zm <= a[3] + 0.1:
            return dict(art="ausschluss", fassade=fid, grund=f"kein Fotomass fuer ein {form}: liegt in der Ausschlusszone '{a[4]}' der Linien-Stufe ({fid} u {a[0]:.2f}..{a[1]:.2f} z {a[2]:.2f}..{a[3]:.2f}) - Gestalt dort aus jener Stufe")
    return dict(art="kein", fassade=fid, grund=f"kein Fotomass: an {fid} u {u0:.2f}..{u1:.2f} z {z0:.2f}..{z1:.2f} weder Foto-Bauteil noch " + ("Fotokante der Oberkante" if form == "kasten" else f"Linien-Bauteil (>= {min_fotos} Fotos)"))


if __name__ == "__main__":       # Bericht: python3 -I tools/wolkenrest_fotobeleg.py <audit-Ordner>
    import sys
    A = sys.argv[1]; L = linien_laden(os.path.join(A, "linien_auto.json"))
    for H in json.load(open(os.path.join(A, "koerper_auto.json"))).get("haufen", []):
        if H.get("form") in ("band", "ring", "kasten", "stab") and H.get("mass"): b = beleg(H, L); print(f"{H.get('id')}: {b['art']} - {b['grund']}")
