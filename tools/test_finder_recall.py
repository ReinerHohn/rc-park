#!/usr/bin/env python3
"""test_finder_recall.py - Attrappen-Test fuer tools/finder_recall.py + Schema 'ort' in tools/befund_status.py (08.12.2026, < 1 s).
WARUM: Methoden-Review 08.12. / Doku/projekt/kanten-messen/finder_recall.md: kein Befund trug eine 3D-Koordinate, der Recall des
Abweichungsfinders war nur geschaetzt (6/11). Geprueft: Trefferregel (Fleckmitte <= BUENDEL_M aus der Datei bzw. in der Kiste),
'ungeprueft' zaehlt nie als Treffer, entschiedene Befunde zaehlen nicht, Befunde ohne ort = 'ort fehlt', Schema-Pruefung (nur Quellen
finder_fleck/foto_triangulation, Beweis Pflicht), ort_aus_fleck (Beweis aus Fleckenliste), recall.json + Laufbuchzeile, CLI ort_setzen.
Aufruf: python3 -I tools/test_finder_recall.py   rc 0 = alles gruen."""
import os, sys, json, tempfile, subprocess

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []


def pruef(bed, text):
    print(("ok     " if bed else "FEHLER ") + text)
    if not bed: FEHLER.append(text)


def attrappe(tmp):
    A = dict(werkzeug="tools/abweichungsfinder.py", finder_version="abc123", stl_sha1="s1", objekt="/x/modelle/testobj/objekt.json",
             konstanten=dict(BUENDEL_M=0.8, TOL_M=0.2),
             befunde=[dict(id=1, art="fehlt_kante", mitte=[0.5, 0, 0], seite="Nord", kasten=[[0.4, -0.1, -0.1], [0.6, 0.1, 0.1]], schwere=1.0),
                      dict(id=2, art="versetzt", mitte=[10, 10, 10], seite="Sued", schwere=0.5),
                      dict(id=3, art="ungeprueft", mitte=[20, 0, 0], seite="West", schwere=0.0),
                      dict(id=4, art="zuviel_kante", mitte=[30, 1, 1], seite="Ost", schwere=0.3)])
    pa = os.path.join(tmp, "audit", "abweichungen.json"); os.makedirs(os.path.dirname(pa))
    json.dump(A, open(pa, "w"))
    bew = lambda fid: dict(abweichungen="/alt/abweichungen.json", fleck_id=fid, finder_version="alt")
    B = dict(frist_h=24, befunde=[
        dict(id="A", quelle="blindpruefer", objekt="testobj", text="a", erstellt="2026-12-08T10:00+01:00", status="offen", beleg="",
             ort=dict(xyz=[0, 0, 0], seite="Nord", quelle="finder_fleck", beweis=bew(1))),                       # 0,5 m -> gefunden
        dict(id="B", quelle="blindpruefer", objekt="testobj", text="b", erstellt="2026-12-08T10:00+01:00", status="in_arbeit", beleg="",
             ort=dict(xyz=[11, 10, 10], seite="Sued", quelle="finder_fleck", beweis=bew(2))),                    # 1,0 m -> nicht gefunden
        dict(id="C", quelle="blindpruefer", objekt="testobj", text="c", erstellt="2026-12-08T10:00+01:00", status="offen", beleg="",
             ort=dict(kiste=dict(min=[29, 0, 0], max=[31, 2, 2]), seite="Ost", quelle="foto_triangulation",
                      beweis=dict(fotos=["f1", "f2"], werkzeug="tools/foto_mass.py"))),                          # in der Kiste -> gefunden
        dict(id="D", quelle="blindpruefer", objekt="testobj", text="d", erstellt="2026-12-08T10:00+01:00", status="offen", beleg=""),  # ort fehlt
        dict(id="E", quelle="blindpruefer", objekt="testobj", text="e", erstellt="2026-12-08T10:00+01:00", status="offen", beleg="",
             ort=dict(xyz=[20, 0, 0], seite="West", quelle="finder_fleck", beweis=bew(3))),                      # nur ungeprueft dort -> nicht gefunden
        dict(id="F", quelle="blindpruefer", objekt="testobj", text="f", erstellt="2026-12-08T10:00+01:00", status="gebaut", beleg="x",
             ort=dict(xyz=[100, 0, 0], seite="Nord", quelle="finder_fleck", beweis=bew(9))),                     # entschieden -> zaehlt nicht
        dict(id="G", quelle="blindpruefer", objekt="anderes", text="g", erstellt="2026-12-08T10:00+01:00", status="offen", beleg="")]) # anderes Objekt
    pb = os.path.join(tmp, "befunde_status.json"); json.dump(B, open(pb, "w"))
    return pa, pb


def main():
    try:
        import finder_recall as FR, befund_status as BS
    except ImportError as ex:
        pruef(False, f"tools/finder_recall.py importierbar ({ex})"); return 1
    with tempfile.TemporaryDirectory() as tmp:
        pa, pb = attrappe(tmp)
        os.environ["RCPARK_BEFUNDE"] = pb
        d = BS.laden(pb)
        pruef(BS.fehler_der_datei(d) == [], f"gueltige ort-Felder ohne Schemafehler ({BS.fehler_der_datei(d)})")
        # Schema: verbotene Quelle, fehlender Beweis, kaputtes xyz, xyz UND kiste
        for ort, was in ((dict(xyz=[0, 0, 0], quelle="nutzer_gedoppelt", beweis=dict(x=1)), "Quelle nutzer_gedoppelt"),
                         (dict(xyz=[0, 0, 0], quelle="finder_fleck"), "ohne beweis"),
                         (dict(xyz=[0, 0, 0], quelle="finder_fleck", beweis=dict(abweichungen="a")), "finder_fleck ohne fleck_id"),
                         (dict(xyz=[0, 0, 0], quelle="foto_triangulation", beweis=dict(fotos=["f1"])), "foto_triangulation mit 1 Foto"),
                         (dict(xyz=[0, 0], quelle="finder_fleck", beweis=dict(abweichungen="a", fleck_id=1)), "xyz mit 2 Zahlen"),
                         (dict(xyz=[0, 0, 0], kiste=dict(min=[0, 0, 0], max=[1, 1, 1]), quelle="finder_fleck",
                               beweis=dict(abweichungen="a", fleck_id=1)), "xyz und kiste zugleich"),
                         (dict(kiste=dict(min=[2, 0, 0], max=[1, 1, 1]), quelle="finder_fleck", beweis=dict(abweichungen="a", fleck_id=1)), "kiste min > max")):
            d2 = json.loads(json.dumps(d)); d2["befunde"][0]["ort"] = ort
            pruef(any("ort" in f for f in BS.fehler_der_datei(d2)), f"Schemafehler erkannt: {was}")
        # Recall
        R = FR.recall(json.load(open(pa)), d, objekt="testobj")
        pruef(R["gefunden"] == ["A", "C"], f"gefunden A, C (ist {R['gefunden']})")
        pruef([x["id"] for x in R["nicht_gefunden"]] == ["B", "E"], f"nicht gefunden B (1,0 m > 0,8) und E (nur ungeprueft) (ist {R['nicht_gefunden']})")
        pruef(R["ort_fehlt"] == 1 and R["ort_fehlt_ids"] == ["D"], f"ort fehlt = 1 (D), F entschieden + G anderes Objekt nicht gezaehlt (ist {R['ort_fehlt']})")
        pruef(R["recall"] == 0.5 and R["mit_ort"] == 4, f"recall 2/4 = 0,5 (ist {R['recall']}, mit_ort {R['mit_ort']})")
        pruef(R["finder_version"] == "abc123" and R["buendel_m"] == 0.8, "finder_version + BUENDEL_M aus der Datei")
        pruef(R["treffer"]["A"]["fleck_id"] == 1 and abs(R["treffer"]["A"]["abstand_m"] - 0.5) < 1e-6, "Treffer nennt Fleck-ID und Abstand")
        # BUENDEL_M fehlt -> laut, nicht still 0,8
        try:
            FR.recall(dict(befunde=[], konstanten={}), d, objekt="testobj"); pruef(False, "fehlende BUENDEL_M meldet Fehler")
        except ValueError:
            pruef(True, "fehlende BUENDEL_M meldet Fehler")
        # ort_aus_fleck
        o = FR.ort_aus_fleck("A", pa, 1)
        pruef(o["xyz"] == [0.5, 0, 0] and o["quelle"] == "finder_fleck" and o["beweis"]["fleck_id"] == 1
              and o["beweis"]["finder_version"] == "abc123" and o["seite"] == "Nord", f"ort_aus_fleck: Mitte + Beweis ({o})")
        for fid, was in ((3, "ungeprueft"), (77, "unbekannt")):
            try:
                FR.ort_aus_fleck("A", pa, fid); pruef(False, f"ort_aus_fleck lehnt Fleck {was} ab")
            except ValueError:
                pruef(True, f"ort_aus_fleck lehnt Fleck {was} ab")
        # CLI: messen schreibt recall.json + Laufbuchzeile, ort_setzen schreibt den Befund
        lb = os.path.join(tmp, "laufbuch.txt")
        r = subprocess.run([sys.executable, "-I", os.path.join(T, "finder_recall.py"), "messen", pa, "--objekt", "testobj", "--lauf", "L1",
                            "--laufbuch", lb], capture_output=True, text=True, env=dict(os.environ, RCPARK_BEFUNDE=pb))
        rj = os.path.join(tmp, "audit", "recall.json")
        pruef(r.returncode == 0 and os.path.exists(rj), f"messen rc 0 + recall.json ({r.returncode} {r.stdout[-200:]} {r.stderr[-300:]})")
        if os.path.exists(rj):
            J = json.load(open(rj))
            pruef(J.get("recall") == 0.5 and J.get("ort_fehlt") == 1 and J.get("lauf") == "L1", "recall.json Inhalt")
        z = open(lb).read() if os.path.exists(lb) else ""
        pruef("FINDER-RECALL" in z and "2/4" in z and "L1" in z and "ort fehlt 1" in z, f"Laufbuchzeile ({z.strip()})")
        r = subprocess.run([sys.executable, "-I", os.path.join(T, "finder_recall.py"), "ort_setzen", "D", "--abweichungen", pa, "--fleck", "4"],
                           capture_output=True, text=True, env=dict(os.environ, RCPARK_BEFUNDE=pb))
        dD = next(b for b in BS.laden(pb)["befunde"] if b["id"] == "D")
        pruef(r.returncode == 0 and dD.get("ort", {}).get("beweis", {}).get("fleck_id") == 4, f"ort_setzen schreibt ort ({r.stdout.strip()} {r.stderr[-200:]})")
        r = subprocess.run([sys.executable, "-I", os.path.join(T, "finder_recall.py"), "ort_setzen", "A", "--abweichungen", pa, "--fleck", "2"],
                           capture_output=True, text=True, env=dict(os.environ, RCPARK_BEFUNDE=pb))
        pruef(r.returncode != 0, "ort_setzen ueberschreibt vorhandenen ort nicht ohne --ersetzen")
    print(f"{len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
