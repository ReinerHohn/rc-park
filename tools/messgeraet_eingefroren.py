#!/usr/bin/env python3
"""messgeraet_eingefroren.py - MESSGERAET DES FINDERS JE OBJEKT EINGEFROREN (17.12.2026, Plan P0-C, Befunde KET73/WER162/KET195, Klasse messgeraet_wechsel MM70).
Anlass: Finder-Code 8645f6f8599c -> 6d876e0a4b0c und Kamera-Pool 965/974/976 wechselten zwischen Kurzlaeufen; kurzkette.py meldete das nur als Hinweis
("FINDER-CODE GEWECHSELT ... Bezug neu einfrieren"), 3 von 7 Laeufen waren nicht vergleichbar. Jetzt: <repo>/modelle/<ziel>/messgeraet_eingefroren.json haelt
die zugelassenen Messgeraete (eintraege: finder_version + pool_hash + Zahl Kameras + Zeitstempel + Grund). Die Kurzkette bricht VOR dem Bau ab, wenn ihr
Messgeraet in keinem Eintrag steht (Wechsel nur mit Eintrag), und misst nicht, wenn das STL zum Vorlauf byteidentisch ist und das Messgeraet gleich blieb.
Messgeraet = finder_version (AST-Hash abweichungsfinder.py + fotokanten_tor.py, tools/abweichungsfinder.finder_version) + Pool = fester Fotosatz
(bestand/finder_fotosatz.json, kamera_liste sortiert) + Kantenbeleg-Kameras des Finders (bestand/kamera_kanten_guete.json oder '0', wie kurzkette.finder_env).
Verwandt: tools/abweichung_rauschen.py (Rauschband je finder_version), tools/kette_urteil.messgeraet_paar (Bestenliste-Pool, eigenes Urteil UNVERGLEICHBAR).
Aufruf: python3 -I tools/messgeraet_eingefroren.py zeigen|pruefen|einfrieren --ziel schwabentor-1122 [--repo R] [--tools T] [--grund "..."]
rc 0 = ok/eingetragen, 3 = Messgeraet nicht eingetragen (pruefen). Test: tools/test_messgeraet_eingefroren.py."""
import os, sys, json, time, hashlib, argparse

T = os.path.dirname(os.path.abspath(__file__))
DATEI = "messgeraet_eingefroren.json"
FOTOSATZ = os.path.join("bestand", "finder_fotosatz.json")
KANTENBELEG = os.path.join("bestand", "kamera_kanten_guete.json")
RC_NICHT_EINGETRAGEN = 3


def _sha(b, n=12): return hashlib.sha1(b).hexdigest()[:n]


def finder_version(tools):
    sys.path.insert(0, T)
    import abweichungsfinder as AF                                   # finder_version liest nur Quelltext (AST), kein GPU-Import noetig
    return AF.finder_version(tools)


def kennung(repo, ziel, tools=None, fv=None):
    """Messgeraet-Kennung des Finders, wie die Kurzkette ihn aufruft. tools = Code-Ordner des Finders (Kurzlauf: Repo-Kopie), fv = vorgegebene Version (Tests)."""
    fs = os.path.join(repo, "modelle", ziel, FOTOSATZ); kg = os.path.join(repo, "modelle", ziel, KANTENBELEG)
    satz = sorted(str(x) for x in ((json.load(open(fs)).get("kamera_liste") or []) if os.path.exists(fs) else []))
    kg_sha = _sha(open(kg, "rb").read()) if os.path.exists(kg) else "0"
    n_kg = len((json.load(open(kg)).get("kameras") or {})) if os.path.exists(kg) else 0
    return dict(finder_version=fv or finder_version(tools or os.path.join(repo, "tools")),
                pool_hash=_sha(("\n".join(satz) + "\n#kantenbeleg " + kg_sha).encode()), fotosatz_sha=_sha("\n".join(satz).encode()) if satz else None,
                n_kameras=len(satz), kantenbeleg=kg_sha, n_kantenbeleg=n_kg)


def laden(repo, ziel):
    p = os.path.join(repo, "modelle", ziel, DATEI)
    try: return json.load(open(p))
    except (OSError, ValueError): return None


def pruefen(repo, ziel, K):
    """-> (ok, zeile). ok False = hart abbrechen. Datei fehlt -> False (erst einfrieren). Eintrag = gleiche finder_version UND gleicher pool_hash."""
    J = laden(repo, ziel); p = os.path.join(repo, "modelle", ziel, DATEI)
    if not K.get("n_kameras"): return True, f"MESSGERAET OHNE FOTOSATZ ({FOTOSATZ} fehlt) - Finder-Stufe meldet das selbst"
    if not J: return False, (f"MESSGERAET NICHT EINGEFROREN: {p} fehlt (Finder {K['finder_version']}, Pool {K['pool_hash']}, {K['n_kameras']} Kameras) - "
                             f"einfrieren: python3 -I tools/messgeraet_eingefroren.py einfrieren --ziel {ziel} --grund '...'")
    E = [e for e in J.get("eintraege") or [] if e.get("finder_version") == K["finder_version"] and e.get("pool_hash") == K["pool_hash"]]
    if E:
        e = E[-1]; rb = e.get("rauschband") or {}
        return True, (f"MESSGERAET EINGETRAGEN: Finder {K['finder_version']}, Pool {K['pool_hash']} ({K['n_kameras']} Kameras, Kantenbeleg {K['kantenbeleg']}), "
                      f"seit {e.get('zeit')} ({e.get('grund', '')[:80]})" + (f", Rauschband Summe Schwere +-{rb.get('summe_schwere')}" if rb else ", KEIN RAUSCHBAND"))
    fvs = sorted({e.get("finder_version") for e in J.get("eintraege") or []}); pls = sorted({e.get("pool_hash") for e in J.get("eintraege") or []})
    was = ([f"Finder-Hash {K['finder_version']} nicht in {fvs}"] if K["finder_version"] not in fvs else []) + \
          ([f"Pool-Hash {K['pool_hash']} ({K['n_kameras']} Kameras, Kantenbeleg {K['kantenbeleg']}) nicht in {pls}"] if K["pool_hash"] not in pls else []) or \
          [f"Kombination Finder {K['finder_version']} + Pool {K['pool_hash']} nicht eingetragen"]
    return False, (f"MESSGERAET GEWECHSELT OHNE EINTRAG: {'; '.join(was)} ({p}) - Konvergenzurteile waeren Linealwechsel. Erst gepaart messen "
                   f"(tools/abweichung_rauschen.py kurzlauf), dann eintragen: python3 -I tools/messgeraet_eingefroren.py einfrieren --ziel {ziel} --grund '...'")


def einfrieren(repo, ziel, K, grund, rauschband=None, zeit=None):
    p = os.path.join(repo, "modelle", ziel, DATEI)
    J = laden(repo, ziel) or dict(zweck=("Zugelassene Messgeraete des Abweichungsfinders fuer die Kurzkette (tools/messgeraet_eingefroren.py, Plan P0-C 17.12.2026). "
                                         "Neuer Eintrag nur mit Grund + gepaarter Messung; kurzkette.py bricht bei nicht eingetragenem Messgeraet ab."), eintraege=[])
    e = dict(K, zeit=zeit or time.strftime("%Y-%m-%d %H:%M:%S"), grund=grund)
    if rauschband: e["rauschband"] = rauschband
    J["eintraege"] = [x for x in J.get("eintraege") or [] if not (x.get("finder_version") == K["finder_version"] and x.get("pool_hash") == K["pool_hash"])] + [e]
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(J, open(p, "w"), indent=1, ensure_ascii=False); open(p, "a").write("\n")
    return p


def stl_gleich_vorlauf(stl, vorlauf_stl, fv, fv_vorlauf):
    """STL byteidentisch zum Vorlauf UND gleiches Messgeraet -> Messung waere eine Wiederholung. -> (True|False, zeile)."""
    if not (vorlauf_stl and os.path.isfile(vorlauf_stl) and os.path.isfile(stl)): return False, "kein Vorlauf-STL"
    a, b = _sha(open(stl, "rb").read(), 16), _sha(open(vorlauf_stl, "rb").read(), 16)
    if a != b: return False, f"STL geaendert ({b} -> {a})"
    if fv and fv_vorlauf and fv != fv_vorlauf: return False, f"STL gleich ({a}), aber Finder {fv_vorlauf} -> {fv}: Messung = neuer Bezug"
    return True, f"STL UNVERAENDERT: {stl} byteidentisch zum Vorlauf {vorlauf_stl} (sha1 {a}), Messgeraet gleich ({fv}) - keine Messung noetig"


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["zeigen", "pruefen", "einfrieren"]); ap.add_argument("--ziel", default="schwabentor-1122")
    ap.add_argument("--repo", default=os.path.dirname(T)); ap.add_argument("--tools"); ap.add_argument("--grund", default="")
    ap.add_argument("--fotosatz_repo", help="Fotosatz/Kantenbeleg aus diesem Repo (z. B. Integrationszweig), Datei wird in --repo geschrieben")
    ap.add_argument("--rauschband", help="tools/abweichung_rauschen.json-Ausgabe, deren band zum Eintrag kommt (finder_version muss passen)")
    a = ap.parse_args(argv)
    K = kennung(a.fotosatz_repo or a.repo, a.ziel, a.tools)
    if a.modus == "zeigen": print(json.dumps(K, ensure_ascii=False)); return 0
    if a.modus == "pruefen":
        ok, z = pruefen(a.repo, a.ziel, K); print(z); return 0 if ok else RC_NICHT_EINGETRAGEN
    if not a.grund: print("--grund fehlt (Wechsel nur mit Eintrag UND Begruendung)"); return 2
    rb = None
    if a.rauschband:
        R = json.load(open(a.rauschband))
        if R.get("finder_version") != K["finder_version"]: print(f"Rauschband fuer Finder {R.get('finder_version')} != {K['finder_version']}"); return 2
        rb = dict(R.get("band") or {}, datei=a.rauschband, datum=R.get("datum"), stl_sha1=R.get("stl_sha1"))
    print(f"eingetragen -> {einfrieren(a.repo, a.ziel, K, a.grund, rb)}: {json.dumps(K, ensure_ascii=False)}"); return 0


if __name__ == "__main__":
    sys.exit(main())
