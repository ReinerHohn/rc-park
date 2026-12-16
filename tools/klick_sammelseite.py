#!/usr/bin/env python3
"""klick_sammelseite.py - SAMMEL-KLICKSEITE(N) fuer alle klickbaren Finder-Flecken der Klassen a (Ecke/Anschlusskante) und c (Lage/Zaehlung)
(15.12.2026, Planschritt P-D, Zweig klick-sammlung-1215). KEINE neue Seitenmethode: baut mit dem BESTEHENDEN Baustein tools/ecken_klickseite.py
(sichtfotos_je_ecke = Sicht/Pose/Relevanz/Aufloesung/Lagebeleg, seite_bauen = Handy-Seite mit grossen Tasten, nummerierten Kandidaten, 'Ecke nicht erkennbar',
'Foto taugt nicht', 'Kein Kandidat passt - eigenen Punkt setzen' (Triangulation aus >= 2 Fotos), Text-kopieren, Export ecken_wahl_v1 mit foto_sha256/kamera_sha256).
Je Fleck (Gruppe naher Flecken derselben Klasse, CLUSTER_M) ist eine 'Ecke' mit Namen = Fleck-id (b001, r019 ...).
Kandidaten NIE erfunden, nur Finder-Daten: Fleckmitte (Fotokante laut Finder), Gegenstueck (Modellkante laut Finder, nur bei 'versetzt'), Enden des Fleck-Kastens
laengs seiner laengsten Achse; fuer Bestand-Zeilen (Klasse c ohne Kasten) nur die Mitte -> dann ist 'eigenen Punkt setzen' der Weg (seite_bauen verlangt >= 2 Kandidaten:
die Mitte wird dann mit dem Fassadenpunkt 'Mitte +/- halbe Breite' laengs der Wand ergaenzt, aus der Bestand-Zeile).
Rueckweg: tools/ecken_wahl_lesen.py (unveraendert) -> tools/klick_peilpunkte.py lesen -> modelle/<obj>/wahlen/klick_peilpunkte.json (versioniert, tools/nutzer_wahl.py).
Seiten mit Fotos NIE ins Repo (rcdaten/tmp). Gestalt kommt nicht aus dieser Seite: Klickpunkte sind Foto-Peilpunkte (SPEC_GESTALT_AUS_FOTOKANTEN).

Aufruf: tools/py tools/klick_sammelseite.py --arbeitsliste A.json --objekt <kurzkette repo>/modelle/<obj>/objekt.json [--stl modell.stl] [--max 24] [--je_seite 8] [--n 4] --aus_ordner DIR
Test: tools/test_klick_sammlung.py
Verwandt: tools/klick_buendel.py, tools/ecken_klickseite.py, tools/abweichung_klickseite.py"""
import argparse, json, math, os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

CLUSTER_M = 1.5     # m: Flecken derselben Klasse naeher als das = EIN Klickpunkt (Fleck-Kaesten des Finders sind 0,4-8 m; Arbeitswert, Register klick_sammelseite.CLUSTER_M)
KAND_SPANNE_M = 1.0 # m: Kandidaten laengs des Fleck-Kastens hoechstens so weit von der Mitte (b001: Kastenenden 6 m auseinander -> nur 1 Foto mit Lagebeleg; Arbeitswert, Register)
KAND_MIN_M = 0.15   # m: Kandidaten naeher als das werden zusammengelegt (unterscheidbar am Foto ~ tor_meter.METER_TOR 0,12 m; Arbeitswert, Register)
SCHEMA_SVG = ('<svg viewBox="0 0 340 120" xmlns="http://www.w3.org/2000/svg" style="max-width:340px;width:100%"><rect x="20" y="20" width="140" height="90" fill="#ddd" stroke="#555"/>'
              '<rect x="160" y="40" width="60" height="70" fill="#bbb" stroke="#555"/><circle cx="160" cy="40" r="9" fill="none" stroke="#d00" stroke-width="4"/>'
              '<text x="180" y="28" font-size="16" fill="#d00">Kante/Ecke im Foto</text><text x="20" y="16" font-size="14" fill="#333">Nummer passt? antippen. Sonst: eigenen Punkt in 2 Fotos</text></svg>')
TEXT_ART = {"fehlt_kante": "im Foto ist eine Kante, das Modell hat dort keine", "zuviel_kante": "das Modell hat eine Kante, das Foto nicht",
            "versetzt": "Kante im Modell liegt neben der Fotokante", "fehlt_umriss": "Umriss im Foto, Modell fehlt dort", "zuviel_umriss": "Modell ragt ueber den Fotoumriss",
            "umriss_innen": "Innenumriss weicht ab", "rest_rueckschritt": "schlechter als der Vorlauf", "kantentiefe": "Kante in falscher Tiefe"}


def gruppen(eintraege, klassen=("a", "c"), cluster_m=CLUSTER_M):
    """Klickbare Eintraege mit 3D-Mitte, gierig nach Schwere: naeher als cluster_m an einer Gruppe derselben Klasse = Mitglied. -> Liste dict(kopf, mitglieder, schwere)."""
    E = sorted([e for e in eintraege if e.get("klickbar") and e["klasse"] in klassen and e.get("mitte")], key=lambda e: -e["schwere"])
    G = []
    for e in E:
        for g in G:
            if g["kopf"]["klasse"] == e["klasse"] and np.linalg.norm(np.array(g["kopf"]["mitte"]) - np.array(e["mitte"])) < cluster_m:
                g["mitglieder"].append(e["id"]); g["schwere"] += e["schwere"]; break
        else: G.append(dict(kopf=e, mitglieder=[e["id"]], schwere=e["schwere"]))
    for g in G: g["schwere"] = round(g["schwere"], 3)
    return sorted(G, key=lambda g: -g["schwere"])


def kandidaten(e, breite_m=0.5):
    """Finder-Daten -> [{punkt, stimmen, herkunft}] (>= 2, sonst ValueError). stimmen = Rang fuer die Anzeige, keine Messung."""
    P = [(list(map(float, e["mitte"])), "Fleckmitte (Fotokante laut Finder)")]
    if e.get("gegenstueck"): P.append((list(map(float, e["gegenstueck"])), "Gegenstueck (Modellkante laut Finder)"))
    k = e.get("kasten")
    if k:
        a, b = np.array(k[0], float), np.array(k[1], float); ax = int(np.argmax(np.abs(b - a))); m = (a + b) / 2
        h = min(abs(b[ax] - a[ax]) / 2, KAND_SPANNE_M)                    # lange Flecken: nicht die fernen Enden (Fotowahl braucht ein kompaktes Fenster), sondern +/- KAND_SPANNE_M
        for s, t in ((-h, "Kasten -"), (h, "Kasten +")):
            p = np.array(e["mitte"], float); p[ax] += s; P.append((p.tolist(), f"{t}{h:.1f} m laengs (Finder-Kasten)"))
    elif e.get("quelle") == "rot":
        import re
        mm = re.search(r", ([\d.]+) x ([\d.]+) m\)", e.get("text") or "")
        h = float(mm.group(2)) / 2 if mm else breite_m
        for s, t in ((-h, "Unterkante"), (h, "Oberkante")):
            p = list(map(float, e["mitte"])); p[2] += s; P.append((p, t + " laut Bestand-Zeile"))
    out = []
    for p, t in P:
        if all(np.linalg.norm(np.array(p) - np.array(q["punkt"])) >= KAND_MIN_M for q in out): out.append(dict(punkt=[round(x, 3) for x in p], stimmen=len(P) - len(out), herkunft=t))
    if len(out) < 2: raise ValueError(f"{e['id']}: weniger als 2 unterscheidbare Kandidaten aus Finder-Daten")
    return out


def beschreibung(g):
    e = g["kopf"]; art = TEXT_ART.get(e.get("art"), e.get("art") or "Abweichung")
    ziel = "Mitte des Bauteils antippen" if e["klasse"] == "c" else "echte Kante/Ecke im Foto antippen"
    satz = f"{e.get('seite') or ''} z {e['mitte'][2]:.1f} m, {e['bauteil'][:28]}: {art}. {ziel} (Nummer oder eigener Punkt in 2 Fotos)."
    if len(g["mitglieder"]) > 1: satz += f" [{len(g['mitglieder'])} Flecken]"
    return dict(kurz=f"{e['id']} {e['bauteil'][:30]}", satz=satz, art=e["klasse"], schema_svg=SCHEMA_SVG, beispiel=dict(art=e["klasse"], ecke=None, b64="", hinweis="Kandidaten = Finder-Daten, kein Beispielbild"))


def main(argv=None):
    import ecken_klickseite as KS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--arbeitsliste", required=True); ap.add_argument("--objekt", required=True); ap.add_argument("--stl"); ap.add_argument("--max", type=int, default=24)
    ap.add_argument("--je_seite", type=int, default=8); ap.add_argument("--n", type=int, default=4); ap.add_argument("--klassen", default="a,c"); ap.add_argument("--aus_ordner", required=True)
    ap.add_argument("--fotos"); ap.add_argument("--kamera_bezug", default=""); ap.add_argument("--praefix", default="klick_kanten")
    a = ap.parse_args(argv); A = json.load(open(a.arbeitsliste)); os.makedirs(a.aus_ordner, exist_ok=True)
    G = gruppen(A["eintraege"], tuple(a.klassen.split(",")))
    print(f"KLICK-SAMMEL {len(G)} Gruppen klickbar (Klassen {a.klassen}), Schwere {sum(g['schwere'] for g in G):.2f}; Seite fuer die schwersten {min(a.max, len(G))}")
    ecken, ohne = [], []
    for g in G[:a.max]:
        e = g["kopf"]
        try: kd = kandidaten(e)
        except ValueError as x: ohne.append(dict(id=e["id"], grund=str(x))); continue
        fl, info = KS.sichtfotos_je_ecke(a.objekt, [k["punkt"] for k in kd], a.n, a.stl, None, a.fotos, log=lambda *z: None)
        hl = [f for f in fl if not f.get("weitere")]
        if len(hl) < 2: ohne.append(dict(id=e["id"], grund=f"nur {len(hl)} taugliche Fotos -> Fotoauftrag")); print(f"KLICK-SAMMEL {e['id']}: nur {len(hl)} Fotos -> Fotoauftrag"); continue
        ueb, lagen = KS.uebersicht_fuer_seite(fl, [k["punkt"] for k in kd], info.get("lagen"))
        ecken.append(dict(name=e["id"], kandidaten=kd, fotos=fl, uebersicht=ueb, lagen=lagen, beschreibung=beschreibung(g), verworfen_filter=info.get("verworfen_filter"), filter_zeile=info.get("filter_zeile"),
                          verworfen_pose=info.get("verworfen_pose"), verworfen_relevanz=info.get("verworfen_relevanz"), notfall=info.get("notfall"), hinweis=info.get("hinweis"), lage_zeile=info.get("lage_zeile"),
                          _gruppe=g))
        print(f"KLICK-SAMMEL {e['id']} ({e['klasse']}, S {g['schwere']}, {len(kd)} Kandidaten, {len(hl)} Fotos)")
    seiten = []
    for i in range(0, len(ecken), a.je_seite):
        teil = ecken[i:i + a.je_seite]; aus = os.path.join(a.aus_ordner, f"{a.praefix}_{i // a.je_seite + 1}.html")
        r = KS.seite_bauen([{k: v for k, v in e.items() if k != "_gruppe"} for e in teil], aus, a.kamera_bezug)
        seiten.append(dict(datei=aus, seite_id=r["seite_id"], bytes=r["bytes"], ecken=[e["name"] for e in teil]))
        print(f"KLICK-SAMMEL Seite {aus} ({r['bytes'] / 1024:.0f} kB): {', '.join(e['name'] for e in teil)}")
    M = dict(format="klick_sammel_v1", werkzeug="tools/klick_sammelseite.py", arbeitsliste=os.path.abspath(a.arbeitsliste), objekt=os.path.abspath(a.objekt), seiten=seiten,
             punkte={e["name"]: dict(klasse=e["_gruppe"]["kopf"]["klasse"], bauteil=e["_gruppe"]["kopf"]["bauteil"], mitglieder=e["_gruppe"]["mitglieder"], schwere=e["_gruppe"]["schwere"],
                                     kandidaten=e["kandidaten"]) for e in ecken}, ohne_seite=ohne)
    json.dump(M, open(os.path.join(a.aus_ordner, f"{a.praefix}_manifest.json"), "w"), indent=1, ensure_ascii=False)
    print(f"KLICK-SAMMEL {len(ecken)} Punkte auf {len(seiten)} Seite(n), {len(ohne)} ohne Seite -> {a.aus_ordner}/{a.praefix}_manifest.json"); return 0


if __name__ == "__main__":
    sys.exit(main())
