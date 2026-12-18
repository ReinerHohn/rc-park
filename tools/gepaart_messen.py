#!/usr/bin/env python3
"""gepaart_messen.py - GEPAARTE MESSUNG alt/neu in EINEM Befehl, ohne Agent (11.12.2026, Nutzer: viele Skripte, wenig Tokens, keine Qualitaet verlieren).
Verwandt: tools/abweichungsfinder.py, tools/restkarte_vergleich.py, tools/gepaart_messen.sh (Job mit GPU/RAM-Buchung), .claude/workflows/v3-bauteil.js.
Ursache (11.12.): ein Agent-Skript kopierte die ALTE abweichungen_liste.json statt der echten Finder-Ausgabe -> Vergleich auf nichts; Platzprobleme erst nach dem Bau.
Hier: je STL Finder (gleicher Fotosatz/Bezug/Kameras wie das Bestand-Tor) -> AUS/finder_<alt|neu>/liste/abweichungen.json (Cache nur bei gleichem stl_sha1),
dann restkarte_vergleich.vergleich -> AUS/gepaart_<tag>.json + EINE Zeile JSON auf stdout (urteil besser|gleich|schlechter|unvergleichbar, Zahlen).
Aufruf: python3 -I tools/gepaart_messen.py ALT.stl NEU.stl --tag galerie --aus DIR --daten KURZKETTE/daten [--repo REPO] [--objekt schwabentor-1122] [--neu_rechnen]
(venv-seg-Python fuer den Finder; Aufruf besser ueber tools/gepaart_messen.sh). rc 0 = Zahlen geschrieben (auch 'schlechter'), 2 = Eingabe fehlt, 4 = Finder fehlgeschlagen."""
import os, sys, json, hashlib, argparse, subprocess

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
PY = os.environ.get("RC_PY", "/media/oem/scan/venv-seg/bin/python")


def sha12(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:12]


def ergebnis_ok(json_pfad, stl):
    """Cache gilt nur, wenn die Finder-Ausgabe zum SELBEN STL gehoert (stl_sha1) - nie veraltete Datei (Lehre 11.12.)."""
    try: return json.load(open(json_pfad)).get("stl_sha1", "")[:12] == sha12(stl)
    except Exception: return False


def _daten_ok(repo, objekt):
    """Fehlende Datenteile einer Repo-Wurzel (leer = vollstaendig): messprotokoll/*.json, bestand/finder_fotosatz.json + finder_bezug.json, objekt.json."""
    od = os.path.join(repo, "modelle", objekt); fehlt = []
    if not os.path.exists(os.path.join(od, "objekt.json")): fehlt.append(os.path.join(od, "objekt.json"))
    mp = os.path.join(od, "messprotokoll")
    if not (os.path.isdir(mp) and any(f.endswith(".json") for f in os.listdir(mp))): fehlt.append(mp + "/*.json (leer/fehlt: sonst 'keine Kameras')")
    for f in ("finder_fotosatz.json", "finder_bezug.json"):
        if not os.path.exists(os.path.join(od, "bestand", f)): fehlt.append(os.path.join(od, "bestand", f))
    return fehlt


def daten_repo(repo, objekt, explizit=None):
    """Repo-Wurzel fuer DATEN (messprotokoll, Fotos, bestand/finder_*): explizit (--daten_repo/RCPARK_DATEN_REPO) > repo selbst > Haupt-Checkout (git-common-dir,
    wenn repo ein Worktree/Kurzketten-Kopie ist). Ursache 13.12.: ein Worktree als --repo hat weder messprotokoll noch Fotos -> 'keine Kameras' ohne Hinweis.
    -> (pfad, fehlt_je_kandidat); pfad None = kein Kandidat vollstaendig."""
    kand = [k for k in (explizit or os.environ.get("RCPARK_DATEN_REPO"), repo) if k]
    try:
        g = subprocess.run(["git", "-C", repo, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True).stdout.strip()
        if g: kand.append(os.path.dirname(g.rstrip("/")))
    except Exception: pass
    fehlt = {}; ex = os.path.abspath(explizit or os.environ.get("RCPARK_DATEN_REPO") or "") if (explizit or os.environ.get("RCPARK_DATEN_REPO")) else None; voll = []
    for k in dict.fromkeys(os.path.abspath(k) for k in kand):
        f = _daten_ok(k, objekt)
        if not f:
            if k == ex: return k, fehlt                                  # explizit gewinnt
            voll.append(k)
        else: fehlt[k] = f
    # 17.12.2026 (P-W Laterne): ein Worktree hat nur die EINGECHECKTEN Messprotokolle (72 von 2397) - 'vollstaendig' nach _daten_ok, aber der Finder fand 1 Kamera
    # und meldete 'gleich' (stiller Eingabeverlust). Unter den vollstaendigen Kandidaten gewinnt der mit den meisten Messprotokollen.
    if voll: return max(voll, key=lambda k: (_n_protokolle(k, objekt), -voll.index(k))), fehlt
    return None, fehlt


def _n_protokolle(repo, objekt):
    mp = os.path.join(repo, "modelle", objekt, "messprotokoll")
    try: return sum(1 for f in os.listdir(mp) if f.endswith(".json"))
    except OSError: return 0


def finder_befehl(repo, objekt, stl, aus, daten, bestand):
    return [PY, "-W", "ignore", "-I", os.path.join(HIER, "abweichungsfinder.py"), os.path.join(repo, "modelle", objekt, "objekt.json"), "--stl", stl,
            "--name", "liste", "--aus", aus, "--kameras", "0", "--kameras_wie", os.path.join(bestand, "finder_fotosatz.json"), "--bilder", "30",
            "--daten", daten, "--bezug", os.path.join(bestand, "finder_bezug.json")]


def zusammenfassung(v):
    """vergleich()-dict -> kompakte Zahlen; kein Urteil (Fotosatz nicht gepaart) = 'unvergleichbar'."""
    f = v.get("foto") or {}; u = v.get("urteil") or f.get("urteil")
    return dict(urteil=u if u in ("besser", "gleich", "schlechter") else "unvergleichbar", text=v.get("text", ""),
                restwert_je_foto_m=f.get("delta_summe_m"), restwert_summe_m=f.get("delta_summe_m"), restwert_mittel_je_foto_m=f.get("delta_mittel_m"), fotos_schlechter=f.get("schlechter"), fotos_besser=f.get("besser"),
                rueckschritt_flecken=len(v.get("flecken") or []), besser_flecken=len(v.get("besser") or []), hinweise=v.get("hinweis") or [])


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("alt"); ap.add_argument("neu"); ap.add_argument("--tag", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--daten", required=True); ap.add_argument("--repo", default=os.path.dirname(HIER)); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--daten_repo", default=None, help="Repo-Wurzel mit messprotokoll/Fotos/bestand (Standard: --repo, sonst Haupt-Checkout)")
    ap.add_argument("--neu_rechnen", action="store_true"); ap.add_argument("--trocken", action="store_true"); a = ap.parse_args(argv)
    fehlt = [p for p in (a.alt, a.neu, a.daten) if not os.path.exists(p)]
    dr, dfehlt = daten_repo(a.repo, a.objekt, a.daten_repo)
    if dr is None:
        fehlt += [x for v in dfehlt.values() for x in v]; print(f"gepaart_messen: KEINE Daten-Repo-Wurzel vollstaendig (geprueft: {', '.join(dfehlt)})", file=sys.stderr)
    else: a.repo = dr
    bestand = os.path.join(a.repo, "modelle", a.objekt, "bestand")
    if fehlt: print(json.dumps({"fehler": "Eingabe fehlt", "fehlt": fehlt}, ensure_ascii=False)); return 2
    ergebnis = {}
    for rolle, stl in (("alt", a.alt), ("neu", a.neu)):
        aus = os.path.join(a.aus, f"finder_{rolle}"); j = os.path.join(aus, "liste", "abweichungen.json"); ergebnis[rolle] = j
        if not a.neu_rechnen and ergebnis_ok(j, stl): print(f"{rolle}: Cache (stl_sha1 gleich)", file=sys.stderr); continue
        cmd = finder_befehl(a.repo, a.objekt, stl, aus, a.daten, bestand)
        if a.trocken: print(" ".join(cmd)); continue
        os.makedirs(aus, exist_ok=True); r = subprocess.run(["nice", "-n", "15"] + cmd, capture_output=True, text=True)
        if r.returncode != 0 or not ergebnis_ok(j, stl):
            print(json.dumps({"fehler": f"Finder {rolle} fehlgeschlagen/ohne passende Ausgabe", "rc": r.returncode, "ende": (r.stdout + r.stderr)[-400:]}, ensure_ascii=False)); return 4
    if a.trocken: return 0
    import restkarte_vergleich as RV
    z = zusammenfassung(RV.vergleich(ergebnis["alt"], ergebnis["neu"])); z.update(tag=a.tag, alt=a.alt, neu=a.neu, ergebnisdatei=ergebnis["neu"])
    open(os.path.join(a.aus, f"gepaart_{a.tag}.json"), "w").write(json.dumps(z, ensure_ascii=False, indent=1)); print(json.dumps(z, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
