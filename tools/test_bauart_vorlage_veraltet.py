#!/usr/bin/env python3
"""test_bauart_vorlage_veraltet.py - oeffnung_bauart darf beim zweiten Lauf auf derselben Fensterliste die FRISCHEN Ergebnisse der Vorstufen nicht verwerfen.

Befund 16.12.2026 (P-N, Kurzkette kurz_20261216_150641): nischen_fenster.json zeigte die rechte Blendnische Nord f00 korrekt auf der Bogenachse (1,279..3,399,
Achse 2,303; Fenster 2,002..2,552), die Fensterliste, die der Generator baut (fenster_auto.json), aber den ALTEN Stand 1,279..2,639 / Fenster 1,929..2,479
(0,34 m neben der Achse). Ursache (gemessen am Kettenlog): oeffnung_bauart fand in der Eingabe schon eigene Eintraege (Kurzkette startet auf der Fensterliste
des Vorlaufs) und lud deshalb die GANZE Vorlage *_vor_bauart.json des Vorlaufs (10:32) - damit waren nischen_fenster, schlitze, loch_gewaende dieses Laufs weg.
KLASSE: Idempotenz einer Kettenstufe ueber eine Vorlage-Datei, die die Eingabe als Ganzes ersetzt (veraltet, sobald eine Vorstufe neu rechnet).
Soll: nur die eigenen Eintraege der Stufe werden auf ihren Vor-Stand zurueckgesetzt, alles andere bleibt aus der aktuellen Eingabe.

(A) synthetisch: Eingabe mit frischer Nische + eigenem bauart-Eintrag, Vorlage mit alter Nische -> Nische bleibt frisch, bauart-Eintrag auf Vor-Stand.
(B) Kettendaten (nur wenn der Lauf noch da ist): oeffnung_bauart auf die Eingabe des Laufs (fenster_auto_vor_loch.json = nach nischen_fenster) mit der
    Vorlage des Laufs -> jede gemessene Nische mit Fenster (lage_rahmen >= 3 Fotos, >= 20 Grad) hat Nischenmitte = Bogenachse +- 6 cm und
    Fenstermitte = Achse +- 6 cm (ACHSE_TOL nischen_fenster).
--alt: (B) mit dem alten Verhalten (Vorlage ersetzt alles) -> muss ROT sein."""
import os, sys, json, shutil, copy, subprocess
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
FEHLER = []
LAUF = os.environ.get("RCPARK_TEST_LAUF", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_150641")
TOL = 0.06          # = nischen_fenster.ACHSE_TOL
MIN_FOTOS, MIN_GRAD = 3, 20.0


def pruef(ok, txt):
    print(("ok    " if ok else "FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def teil_a():
    import oeffnung_bauart as OB
    q = "oeffnung_bauart: Mehrheit der Einzelfoto-Orthos"
    nische_neu = dict(u0=1.0, u1=2.0, z0=0.0, z1=2.0, nische=dict(u0=0.5, u1=2.5, z0=-0.2, z1=2.6))
    nische_alt = dict(u0=0.9, u1=1.9, z0=0.0, z1=2.0, nische=dict(u0=0.5, u1=2.0, z0=-0.2, z1=2.6))
    roh = dict(u0=4.0, u1=4.5, z0=0.0, z1=1.0)
    gem = dict(roh, u0=4.05, u1=4.45, loch=dict(u0=4.05, u1=4.45, z0=0.0, z1=1.0, quelle=q))
    gem_neu = dict(gem, vor_bauart=copy.deepcopy(roh))
    # alte Datei ohne 'vor_bauart' -> Zuordnung ueber die Vorlage (Ueberlappung)
    J = {"f09": {"fenster": [gem, nische_neu]}}; V = {"f09": {"fenster": [nische_alt, roh]}}
    E, hinweis = OB.eingabe_zuruecksetzen(copy.deepcopy(J), V)
    F = E["f09"]["fenster"]; n_ = [e for e in F if e.get("nische")]; b_ = [e for e in F if not e.get("nische")]
    pruef(len(F) == 2, f"A1 zwei Eintraege bleiben ({len(F)})")
    pruef(n_ and n_[0]["nische"]["u1"] == 2.5, f"A2 frische Nische bleibt (u1 {n_[0]['nische']['u1'] if n_ else None}, Vorlage haette 2.0)")
    pruef(b_ and b_[0].get("u0") == 4.0 and "loch" not in b_[0], f"A3 eigener Eintrag auf Vor-Stand aus der Vorlage ({b_[0] if b_ else None})")
    # neue Datei mit 'vor_bauart' im Eintrag -> ohne Vorlage
    E2, _ = OB.eingabe_zuruecksetzen({"f09": {"fenster": [copy.deepcopy(gem_neu), copy.deepcopy(nische_neu)]}}, None)
    b2 = [e for e in E2["f09"]["fenster"] if not e.get("nische")]
    pruef(b2 and b2[0].get("u0") == 4.0 and "loch" not in b2[0] and "vor_bauart" not in b2[0], "A4 Vor-Stand aus dem Eintrag selbst (ohne Vorlage-Datei)")
    # eigener Eintrag ohne Vor-Stand und ohne passende Vorlage -> bleibt wie er ist, sichtbar gemeldet
    E3, h3 = OB.eingabe_zuruecksetzen({"f09": {"fenster": [copy.deepcopy(gem)]}}, {"f09": {"fenster": []}})
    pruef(E3["f09"]["fenster"][0].get("loch") and h3, f"A5 ohne Vor-Stand: Eintrag bleibt + Hinweis ({h3})")


def teil_b(alt=False):
    A = os.path.join(LAUF, "repo/modelle/schwabentor-1122/audit"); fein = os.path.join(LAUF, "daten/fassade_fein")
    ein, vorl, nf = (os.path.join(A, n) for n in ("fenster_auto_vor_loch.json", "fenster_auto_vor_bauart.json", "nischen_fenster.json"))
    if not all(os.path.exists(p) for p in (ein, vorl, nf, fein)):
        print(f"(B) uebersprungen: Kettenlauf {LAUF} nicht (mehr) da"); return
    d = temp_ordner("bauart_vorlage_"); fa = os.path.join(d, "fenster_auto.json")
    shutil.copy(ein, fa); shutil.copy(vorl, os.path.join(d, "fenster_auto_vor_bauart.json"))
    env = dict(os.environ, **({"RCPARK_BAUART_VORLAGE_ALT": "1"} if alt else {}))
    py = "/media/oem/scan/venv-seg/bin/python" if os.path.exists("/media/oem/scan/venv-seg/bin/python") else sys.executable
    r = subprocess.run([py, "-W", "ignore", "-I", os.path.join(T, "oeffnung_bauart.py"), fa, fein, "--objekt", os.path.join(LAUF, "repo/modelle/schwabentor-1122/objekt.json")],
                       cwd=os.path.join(LAUF, "repo"), env=env, capture_output=True, text=True, timeout=900)
    pruef(r.returncode in (0, 3), f"B0 oeffnung_bauart rc {r.returncode} {r.stderr[-300:] if r.returncode not in (0, 3) else ''}")
    J = json.load(open(fa)); NF = json.load(open(nf)); n_gepr = 0
    for fid, br in NF.items():
        if not isinstance(br, list): continue
        for rec in br:
            N, Fe = rec.get("nische") or {}, rec.get("fenster") or {}; lr = Fe.get("lage_rahmen") or {}; ach = (N.get("achse") or {}).get("achse")
            if not str(rec.get("urteil", "")).startswith("NISCHE") or ach is None or "fehler" in N or "fehler" in Fe: continue
            if (lr.get("n_fotos") or 0) < MIN_FOTOS or (lr.get("spreizung_grad") or 0) < MIN_GRAD: continue
            k = [e for e in J[fid]["fenster"] if e.get("nische") and min(e["nische"]["u1"], N["u1"]) > max(e["nische"]["u0"], N["u0"]) and min(e["z1"], Fe["z1"]) > max(e["z0"], Fe["z0"])]
            if len(k) != 1: pruef(False, f"B {fid} Nische {N['u0']}..{N['u1']}: {len(k)} Eintraege in fenster_auto.json"); continue
            e = k[0]; nm = (e["nische"]["u0"] + e["nische"]["u1"]) / 2; fm = (e["u0"] + e["u1"]) / 2; n_gepr += 1
            pruef(abs(nm - ach) <= TOL, f"B {fid} Nische gebaut {e['nische']['u0']:.3f}..{e['nische']['u1']:.3f} Mitte {nm:.3f} gegen Bogenachse {ach:.3f} (+-{TOL})")
            pruef(abs(fm - lr.get("achse", ach)) <= TOL, f"B {fid} Fenster gebaut {e['u0']:.3f}..{e['u1']:.3f} Mitte {fm:.3f} gegen Achse {lr.get('achse', ach):.3f} "
                                                         f"(+-{TOL}, {lr['n_fotos']} Fotos, {lr['spreizung_grad']} Grad)")
    pruef(n_gepr >= 2, f"B mindestens 2 Nischen mit Fenster geprueft ({n_gepr})")
    shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    alt = "--alt" in sys.argv
    if not alt: teil_a()
    if "--ohne_kette" not in sys.argv: teil_b(alt)
    print(f"{'GRUEN' if not FEHLER else 'ROT'}: {len(FEHLER)} Fehler"); sys.exit(1 if FEHLER else 0)
