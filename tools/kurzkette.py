#!/usr/bin/env python3
"""kurzkette.py - 5-MINUTEN-KURZKETTE vor jedem Langlauf (30.11.2026, Irrfahrt-Bericht 2 B, Nutzerentscheidung 30.11.).
WARUM: Rueckschritte wurden erst nach Stunden bemerkt - 1120 -> 1122: 11/11 auf 4/11, 21 Laeufe lang, weil referenz_hand.json fehlte und der Handvergleich still
uebersprungen wurde; 1128e lief ohne merge-1128 (171 Commits); 25.11. Kette 4,5 h am alten STL. Die Kurzkette prueft in Minuten, ob der Code DIESES Commits
auf dem eingefrorenen Wolken-/Kamerastand baut und nicht schlechter ist; ohne gruenes Ergebnis zum selben Commit startet tools/job_start.sh keine volle Kette.
Verwandt: tools/bauteil_schleife.py (Stand, Ueberlagerung, Teilbau-Mechanik - hier wiederverwendet: planen(kurz=...), ueberlagerung, huelle_pruefen),
tools/gesamtkette.py --teilbau (Bau, neben_details, bestand_tor --nur_zonen --max_fotos, hand_vergleich, bauweise_bilanz), tools/bauweise_bilanz.py, tools/ketten_probelauf.sh
(Stufenfolge auf einem kleinen Objekt - prueft den Ablauf, nicht die Bauweise). Vorlaeufer: keiner mit Sperre.

ABLAUF lauf: (1) Codestand = HEAD des Repos, tools/ ohne uncommittete Aenderung (sonst ROT: Ergebnis gehoerte zu keinem Commit). (2) Stand = --stand oder neuester
eingefrorener Stand (bauteil_schleife.neuester_stand), geschlossen, referenz_hand.json vorhanden (sonst ROT, Fall 1122). (3) Bezug: Bauweise-Bilanz des Standes.
(4) Teilbau-Kopie nach --wurzel, gesamtkette --teilbau mit NUR den Stufen --stufen (Standard keine: nur Generator) + Bau + Detailbilder + Bestand-Tor je Zone auf
--fotos Fotos + Handvergleich + Bauweise-Bilanz. Veraltete Messstufen werden NICHT nachgezogen, sondern als 'veraltet' gemeldet (die prueft der volle Lauf).
(5) Pruefungen: Kette rc 0/4/6 ohne Absturz, STL neuer als der Start, Codestand am Ende unveraendert, Bauweise x >= Stand, kein NEUER BESTAND RUECKSCHRITT,
Handvergleich gelaufen (referenz_hand), Dauer <= --ziel_min (sonst WARNUNG 'zu langsam' - Ziel, kein Sperrgrund: Generator allein
braucht 8-10 min, Messung 30.11.; eine Dauer-Sperre haette jeden Langlauf blockiert). Ergebnis: <aus>/kurzkette_ergebnis.json und <wurzel>/ergebnisse/<commit>.json.
  kurzkette.py lauf [--ziel schwabentor-1122] [--stand DIR] [--repo R] [--fotos 3] [--stufen m1,m2] [--wurzel W] [--ziel_min 10]   (als Job, Skill langer-job)
  kurzkette.py sperre <repo>    -> rc 0: gruenes Ergebnis zum HEAD (und tools/ sauber), sonst rc 8 'KURZKETTE SPERRE: ...'.
                                   Notausstieg RCPARK_KURZKETTE_NOTAUS=<Grund> -> rc 0, laute Zeile + <wurzel>/notaus.log
  kurzkette.py codestand <repo> -> HEAD und ob tools/ sauber ist
rc lauf: 0 GRUEN, 5 ROT (Liste), 2 verweigert (Stand/Platz/Kette laeuft), 1 Absturz.
"""
import os, re, sys, json, time, shutil, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); sys.path.insert(0, T)
import bauteil_schleife as BS

WURZEL = os.environ.get("RCPARK_KURZKETTE_WURZEL", "/media/oem/rcdaten/rc-park_kurzkette")
PY = "/media/oem/scan/venv-seg/bin/python"
RC_ROT, RC_VERWEIGERT, RC_SPERRE = 5, 2, 8
F1_TOL = 0.05                     # geerbter F1-Rueckschritt zaehlt als NEU, wenn er um mehr als das tiefer liegt als im Stand (ANNAHME 30.11.: 3 statt 8 Fotos streuen so)
GUT_RC_KETTE = (0, 4, 6)          # gesamtkette: 0 alles ok, 4 rote Stufe(n), 6 Bestand/Stufigkeit - Urteile stehen einzeln in den Pruefungen; 3/1 = Abbruch/Absturz


def codestand(repo):
    """-> dict(head, sauber, geaendert[]): HEAD und uncommittete Aenderungen unter tools/ und modelle/*_gen.py."""
    g = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=60).stdout
    head = g("rev-parse", "HEAD").strip()   # 30.11.: Porcelain nicht strippen (fuehrendes Leerzeichen der 1. Zeile = Statusspalte); erzeugte Doku (*.md, tools/INDEX) ist kein Code
    st = [z[3:] for z in g("status", "--porcelain", "--", "tools", "modelle/*_gen.py").splitlines() if z.strip() and not z.rstrip().endswith(".md")]
    return dict(head=head, sauber=not st, geaendert=st[:20])


def ergebnis_pfad(head, wurzel=WURZEL):
    return os.path.join(wurzel, "ergebnisse", f"{head}.json")


def sperre(repo, wurzel=WURZEL):
    """-> (rc, text). 0 = Langlauf darf starten."""
    na = os.environ.get("RCPARK_KURZKETTE_NOTAUS")
    if na:
        t = f"KURZKETTE NOTAUSSTIEG: RCPARK_KURZKETTE_NOTAUS='{na}' - Langlauf startet OHNE Kurzkette ({repo}, {time.strftime('%Y-%m-%d %H:%M:%S')})"
        try:
            os.makedirs(wurzel, exist_ok=True); open(os.path.join(wurzel, "notaus.log"), "a").write(t + "\n")
        except OSError: pass
        return 0, t
    C = codestand(repo)
    if not C["head"]: return RC_SPERRE, f"KURZKETTE SPERRE: {repo} ist kein git-Repo"
    if not C["sauber"]: return RC_SPERRE, f"KURZKETTE SPERRE: uncommittete Aenderungen unter tools/ ({', '.join(C['geaendert'][:5])}) - erst committen, dann Kurzkette zum Commit"
    p = ergebnis_pfad(C["head"], wurzel)
    try: E = json.load(open(p))
    except (OSError, ValueError): return RC_SPERRE, f"KURZKETTE SPERRE: kein Kurzketten-Ergebnis zum Commit {C['head'][:12]} - zuerst: tools/kurzkette.py lauf --repo {repo} (Job)"
    if not E.get("gruen"): return RC_SPERRE, f"KURZKETTE SPERRE: Kurzkette zum Commit {C['head'][:12]} ROT: " + "; ".join(E.get("rot") or [])[:300]
    return 0, f"KURZKETTE gruen zum Commit {C['head'][:12]} ({E.get('zeit')}, {E.get('dauer_min')} min)"


def _schluessel(x):
    """'fenster_tuer_f04 F1 0.79->0.27' -> ('fenster_tuer_f04', 0.27); 'BAUTEIL fenster f01 (...) fehlt ...' -> (Text bis 'fehlt'/'Hoehe'/Zahl, None)."""
    m = re.match(r"(.*?) F1 [0-9.]+->([0-9.]+)", x)
    if m: return m.group(1), float(m.group(2))
    return re.split(r" fehlt| Hoehe | Tiefensprung| NICHT GEMESSEN| \d+->", x)[0], None


def neue_rueckschritte(neu, stand):
    """Rueckschritte dieses Laufs, die der eingefrorene Stand NICHT schon hatte (geerbte rote Bauteile sind Sache des vollen Laufs/Bauteil-Agenten;
    die Kurzkette sperrt nur, was DIESER Commit verschlechtert). F1-Eintraege: neu, wenn > F1_TOL tiefer als im Stand."""
    S = {}
    for x in stand or []:
        k, v = _schluessel(str(x)); S[k] = v
    out = []
    for x in neu or []:
        k, v = _schluessel(str(x))
        if k not in S or (v is not None and S[k] is not None and v < S[k] - F1_TOL): out.append(str(x))
    return out


def _lade(p):
    try: return json.load(open(p))
    except (OSError, ValueError): return None


def lauf(ziel, stand=None, repo=ROOT, fotos=3, stufen=(), wurzel=WURZEL, ziel_min=10.0, kette_cmd=None):
    t0 = time.time(); rot = []; C0 = codestand(repo)
    if not C0["sauber"]: rot.append(f"Codestand nicht committet (tools/: {', '.join(C0['geaendert'][:5])}) - Ergebnis gehoert zu keinem Commit")
    if BS.kette_laeuft(ziel): raise BS.Verweigert(f"es laeuft gerade eine Kette fuer {ziel}")
    stand = os.path.abspath(stand or BS.neuester_stand(ziel, BS.WURZEL))
    ok_h, zh = BS.huelle_pruefen(stand)
    if not ok_h: raise BS.Verweigert(f"Stand {stand} nicht geschlossen: " + " | ".join(zh[:4]))
    if BS.verknuepft_im_stand(stand, ziel): raise BS.Verweigert(f"Stand {stand} nicht eingefroren (Verknuepfung statt Kopie)")
    SM = os.path.join(stand, "repo", "modelle", ziel)
    if not os.path.exists(os.path.join(SM, "referenz_hand.json")): rot.append(f"referenz_hand.json fehlt im Stand ({SM}) - Handvergleich liefe nicht (Fall 1122: 21 Laeufe still)")
    S = json.load(open(os.path.join(stand, "stand.json")))
    P = BS.planen(stand, "kurzkette", os.path.join(repo, "tools"), kurz=list(stufen))
    B_ = _lade(os.path.join(SM, "bestand", "bestand.json")) or {}; BT_stand = (_lade(os.path.join(SM, "audit", "bestand_tor.json")) or {}).get("rueckschritt") or []
    P["zonen"] = sorted((B_.get("zonen") or {}).keys()) or [""]
    aus = os.path.join(wurzel, ziel, f"kurz_{time.strftime('%Y%m%d_%H%M%S')}"); os.makedirs(os.path.dirname(aus), exist_ok=True)
    BS._platz(os.path.dirname(aus), sum(BS._groesse(os.path.join(stand, x)) for x in ("repo", "daten", "aussen")))
    os.makedirs(aus)
    bz = os.path.join(aus, "bauweise_stand.json")
    subprocess.run([sys.executable, "-I", os.path.join(T, "bauweise_bilanz.py"), SM, "--aus", bz, "--ohne_vergleich"], capture_output=True, text=True, timeout=120)
    t_kopie = time.time(); R = BS.ueberlagerung(stand, aus, ziel, S["repo"], os.path.join(repo, "tools")); t_kopie = round(time.time() - t_kopie)
    P.update(repo=R, daten=os.path.join(aus, "daten"), aus=aus, bauteil="kurzkette"); pj = os.path.join(aus, "plan.json"); json.dump(P, open(pj, "w"), indent=1, ensure_ascii=False)
    oj = json.load(open(os.path.join(R, "modelle", ziel, "objekt.json"))); stl = os.path.join(R, oj.get("stl") or f"modelle/stl/{ziel}_1-87.stl")
    print(f"KURZKETTE {ziel}: Commit {C0['head'][:12]}, Stand {stand}, Stufen {P['laufen'] or 'keine (nur Generator)'}, veraltet nicht nachgezogen {len(P['veraltet'])}, "
          f"{len(P['zonen'])} Zonen x {fotos} Fotos, Kopie {t_kopie} s -> {aus}", flush=True)
    env = dict(os.environ, RCPARK_TEILBAU="1", RCPARK_BAUWEISE_VERGLEICH=bz, RCPARK_BESTAND_MAX_FOTOS=str(fotos))
    t_k = time.time()
    cmd = kette_cmd or [PY, "-u", "-I", os.path.join(R, "tools", "gesamtkette.py"), P.get("quelle") or ziel, "--ziel", ziel, "--ab", P["ab"], "--bis", "bauplan", "--teilbau", pj]
    with open(os.path.join(aus, "kurzkette.log"), "w") as L: rk = subprocess.run(cmd, cwd=R, stdout=L, stderr=subprocess.STDOUT, env=env).returncode
    t_k = round(time.time() - t_k)
    log = open(os.path.join(aus, "kurzkette.log"), errors="replace").read()
    erg_z = next((z for z in reversed(log.splitlines()) if "ERGEBNIS DES" in z), "")
    if rk not in GUT_RC_KETTE: rot.append(f"Kette rc {rk} (Abbruch/Absturz) - {aus}/kurzkette.log")
    if "Traceback" in log: rot.append("Traceback im Kettenlog")
    if not (os.path.exists(stl) and os.path.getmtime(stl) > t0): rot.append(f"STL nicht neu gebaut ({stl} aelter als der Start) - Generator lief nicht")
    A = os.path.join(R, "modelle", ziel, "audit")
    BW = _lade(os.path.join(A, "bauweise_bilanz.json")); BZ = _lade(bz) or {}
    if not BW or os.path.getmtime(os.path.join(A, "bauweise_bilanz.json")) < t0: rot.append("Bauweise-Bilanz nicht in diesem Lauf geschrieben")
    elif BZ.get("x") is not None and BW["x"] < BZ["x"]: rot.append(f"BAUWEISE gesunken: {BW['x']}/{BW['N']} < Stand {BZ['x']}/{BZ['N']}")
    BT = _lade(os.path.join(A, "bestand_tor.json"))
    if not BT or os.path.getmtime(os.path.join(A, "bestand_tor.json")) < t0: rot.append("Bestand-Tor nicht gelaufen (kein Vergleich je Bauteil)")
    else:
        nr = neue_rueckschritte(BT.get("rueckschritt"), BT_stand)
        if nr: rot.append(f"BESTAND RUECKSCHRITT NEU (nicht schon im Stand): " + "; ".join(nr)[:400])
    HV = os.path.join(A, "hand_vergleich.json")
    if not (os.path.exists(HV) and os.path.getmtime(HV) >= t0): rot.append("Handvergleich nicht gelaufen (referenz_hand?)")
    C1 = codestand(repo)
    if C1["head"] != C0["head"] or C1["geaendert"] != C0["geaendert"]: rot.append(f"Codestand waehrend des Laufs geaendert ({C0['head'][:12]} -> {C1['head'][:12]}, uncommittet: {', '.join(C1['geaendert'][:5]) or '-'})")
    dauer = round((time.time() - t0) / 60, 1)
    warn = [f"zu langsam: {dauer} min > Ziel {ziel_min} min"] if dauer > ziel_min else []
    E = dict(gruen=not rot, rot=rot, warnung=warn, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), commit=C0["head"], repo=os.path.abspath(repo), ziel=ziel, stand=stand, aus=aus,
             dauer_min=dauer, sekunden=dict(kopie=t_kopie, kette=t_k), kette_rc=rk, ergebnis_zeile=erg_z[:1500], stufen=P["laufen"],
             veraltet_nicht_nachgezogen=sorted(P["veraltet"]), bauweise=dict(stand=BZ.get("x"), N_stand=BZ.get("N"), neu=(BW or {}).get("x"), N_neu=(BW or {}).get("N"),
             klassen=(BW or {}).get("klassen"), zeile=(BW or {}).get("zeile")), bestand=dict(rueckschritt=(BT or {}).get("rueckschritt"), geerbt_aus_stand=len(BT_stand),
             zonen={z: e.get("urteil") for z, e in ((BT or {}).get("zonen") or {}).items()}), fotos_je_zone=fotos)
    json.dump(E, open(os.path.join(aus, "kurzkette_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
    if C0["head"]:
        os.makedirs(os.path.join(wurzel, "ergebnisse"), exist_ok=True); json.dump(E, open(ergebnis_pfad(C0["head"], wurzel), "w"), indent=1, ensure_ascii=False)
    print(("KURZKETTE GRUEN" if not rot else "KURZKETTE ROT") + f": Commit {C0['head'][:12]}, {dauer} min (Kopie {t_kopie} s, Kette {t_k} s), Bauweise "
          f"{BZ.get('x')}/{BZ.get('N')} -> {(BW or {}).get('x')}/{(BW or {}).get('N')}" + ("".join(f"\n  ROT: {r}" for r in rot)) + ("".join(f"\n  WARNUNG: {r}" for r in warn)), flush=True)
    print(f"  Ergebnis {aus}/kurzkette_ergebnis.json; veraltete Messstufen (nicht nachgezogen, prueft der volle Lauf): {len(P['veraltet'])}", flush=True)
    return E


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["lauf", "sperre", "codestand"]); ap.add_argument("repo_pos", nargs="?")
    ap.add_argument("--ziel", default="schwabentor-1122"); ap.add_argument("--stand"); ap.add_argument("--repo", default=ROOT)
    ap.add_argument("--fotos", type=int, default=3); ap.add_argument("--stufen", default=""); ap.add_argument("--wurzel", default=WURZEL)
    ap.add_argument("--ziel_min", type=float, default=10.0)
    a = ap.parse_args(argv); repo = os.path.abspath(a.repo_pos or a.repo)
    if a.modus == "codestand": print(json.dumps(codestand(repo))); return 0
    if a.modus == "sperre":
        rc, t = sperre(repo, a.wurzel); print(t, flush=True); return rc
    try: E = lauf(a.ziel, a.stand, repo, a.fotos, [s for s in a.stufen.split(",") if s], a.wurzel, a.ziel_min)
    except BS.Verweigert as e: print(f"KURZKETTE VERWEIGERT: {e}", flush=True); return RC_VERWEIGERT
    return 0 if E["gruen"] else RC_ROT


if __name__ == "__main__":
    sys.exit(main())
