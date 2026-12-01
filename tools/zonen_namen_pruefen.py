#!/usr/bin/env python3
"""zonen_namen_pruefen.py <a.json> <b.json> [--min_ueberlapp 0.5] - fuehren zwei Werkzeuge unter DEMSELBEN Zonennamen denselben Kasten?

Anlass 29.11.2026 (Teilbau rundbogenfenster 085535, Abnahme Fenster): dreiervergleich meldete Foto-F1 'fenster_f03' 0,156 -> 0,516, das Detailbild
neben_detail_fenster_f03 des Teilbaus war aber bytegleich mit dem Stand. Ursache: zwei verschiedene Fenster unter demselben Namen. dreiervergleich nahm die
Zonen aus audit/neben_details.json des --objekt (Hauptcheckout: f03 = Schlitzfenster u 0,34-1,49 z 10,8-12,2), der Teilbau aus seiner eigenen Kopie
(f03 = Rundbogenfenster z 21,9-25,0). Die Namen vergibt neben_details.bauteile_sammeln: '<quelle>_<fassade>' + laufender Zaehler '_2', '_3' in der
Reihenfolge der Erkennung (fenster_auto.json) - erkennt ein Lauf ein Fenster mehr oder in anderer Reihenfolge, wandert der Name auf ein anderes Fenster.

Liest beide Formate: neben_details.json ('bauteile': [{name, fassade, u, z}]) und Zonen-JSON von bestand_tor/dreiervergleich ({name: {geo: {fassade, u0, u1, z0, z1}}}).
Je gemeinsamem Namen (nur Fassadenzonen): gleiche Fassade und Ueberlappung u x z (Schnitt / kleinere Flaeche) >= --min_ueberlapp, sonst KOLLISION.
rc 0 = alle gemeinsamen Namen gleich, rc 1 = Kollision (Liste), rc 2 = Datei unlesbar / keine gemeinsamen Namen.
Verwandt: tools/zonen_detailbild.py, tools/bauteil_bestand_waechter.py (Zonen-/Bestandsnamen) - hier nur Pruefung der Zonennamen, kein Bild, kein Bau
"""
import sys, json


def kaesten(p):
    """-> {name: (fassade, u0, u1, z0, z1)} aus neben_details.json oder Zonen-JSON."""
    j = json.load(open(p)); out = {}
    if isinstance(j, dict) and isinstance(j.get("bauteile"), list):
        for b in j["bauteile"]:
            if b.get("art", "fassade") == "fassade" and b.get("u") and b.get("z"):
                out[b["name"]] = (b.get("fassade"), float(b["u"][0]), float(b["u"][1]), float(b["z"][0]), float(b["z"][1]))
        return out
    z = j.get("zonen", j) if isinstance(j, dict) else {}
    for nm, e in z.items():
        g = (e or {}).get("geo", e) if isinstance(e, dict) else None
        if isinstance(g, dict) and g.get("art", "fassade") == "fassade" and all(k in g for k in ("u0", "u1", "z0", "z1")):
            out[nm] = (g.get("fassade"), float(g["u0"]), float(g["u1"]), float(g["z0"]), float(g["z1"]))
    return out


def ueberlapp(a, b):
    """Schnittflaeche u x z / kleinere Flaeche (0 bei anderer Fassade)."""
    if a[0] != b[0]: return 0.0
    du = min(a[2], b[2]) - max(a[1], b[1]); dz = min(a[4], b[4]) - max(a[3], b[3])
    if du <= 0 or dz <= 0: return 0.0
    fl = min((a[2] - a[1]) * (a[4] - a[3]), (b[2] - b[1]) * (b[4] - b[3]))
    return du * dz / fl if fl > 0 else 0.0


def kollisionen(A, B, min_ue=0.5):
    """-> (gemeinsame Namen, [(name, kasten_a, kasten_b, ueberlapp)] mit Ueberlappung < min_ue)."""
    gem = sorted(set(A) & set(B))
    return gem, [(n, A[n], B[n], round(ueberlapp(A[n], B[n]), 3)) for n in gem if ueberlapp(A[n], B[n]) < min_ue]


def _kasten_geo(g):
    """geo-dict (fassade, u0, u1, z0, z1) -> Tupel fuer ueberlapp; Rundteile/unvollstaendig -> None."""
    if not isinstance(g, dict) or g.get("art", "fassade") != "fassade" or not all(k in g for k in ("u0", "u1", "z0", "z1")): return None
    return (g.get("fassade"), float(g["u0"]), float(g["u1"]), float(g["z0"]), float(g["z1"]))


def zonen_zuordnen(erkannt, bestand, min_ue=0.5):
    """ZONEN UEBER DEN KASTEN ZUORDNEN, NICHT UEBER DEN NAMEN (29.11.2026, Vorschlag aus der Abnahme Fenster): erkannt {name: dict(geo, fotos)} dieses Laufs,
    bestand {name: dict(geo, fotos)} eingefroren. Eine erkannte Zone, deren Kasten eine Bestandszone (gleiche Fassade, Ueberlappung >= min_ue) deckt, wird zu DIESER
    Bestandszone (deren Kasten + Fotosatz, Vorrang wie bisher); eine erkannte Zone ohne Partner, deren Name aber im Bestand ein ANDERES Bauteil meint, bekommt
    einen eindeutigen Namen (<name>@<fassade>_z<z0>) statt die Bestandszone zu ueberschreiben. Rundteile: wie bisher ueber den Namen.
    -> (zonen {name: dict(geo, fotos)}, umbenannt {alt: neu})."""
    out = {}; umb = {}
    for z, e in (bestand or {}).items():
        if e.get("geo") and e.get("fotos"): out[z] = dict(geo=e["geo"], fotos=e["fotos"])
    for z, e in (erkannt or {}).items():
        k = _kasten_geo(e.get("geo"))
        if k is None:
            out.setdefault(z, e); continue
        best = max(((ueberlapp(k, kb), zb) for zb, eb in out.items() if (kb := _kasten_geo(eb.get("geo"))) is not None), default=(0.0, None))
        if best[0] >= min_ue:
            if best[1] != z: umb[z] = best[1]
            continue                                                            # Bestandszone (gleicher Kasten) hat Vorrang
        if z in out:
            nz = f"{z}@{k[0]}_z{k[3]:.1f}"; umb[z] = nz; out[nz] = e
        else: out[z] = e
    return out, umb


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    if len(pos) < 2: print(__doc__); return 2
    mu = float(a[a.index("--min_ueberlapp") + 1]) if "--min_ueberlapp" in a else 0.5
    try: A, B = kaesten(pos[0]), kaesten(pos[1])
    except Exception as e: print("unlesbar:", type(e).__name__, e); return 2
    gem, kol = kollisionen(A, B, mu)
    if not gem: print("keine gemeinsamen Zonennamen"); return 2
    for n, ka, kb, ue in kol:
        print(f"KOLLISION {n}: {ka[0]} u {ka[1]:.2f}-{ka[2]:.2f} z {ka[3]:.2f}-{ka[4]:.2f}  gegen  {kb[0]} u {kb[1]:.2f}-{kb[2]:.2f} z {kb[3]:.2f}-{kb[4]:.2f}  (Ueberlappung {ue})")
    print(f"{len(gem)} gemeinsame Namen, {len(kol)} Kollisionen")
    return 1 if kol else 0


if __name__ == "__main__":
    sys.exit(main())
