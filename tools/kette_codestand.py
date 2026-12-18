#!/usr/bin/env python3
"""kette_codestand.py [--wurzel DIR] [--ziel NAME] [--json] - CODESTAND-PREFLIGHT der Kette: Git-Stempel + Zweig-Sperre (28.11.2026).
Anlass: Kette 1128e/1128f liefen aus `main` OHNE den Integrationszweig merge-1128 (171 Commits: Kamerawahl je Zone, Sicht je Bildstelle,
Tuer-Gewaende) -> Bestand-Tor rot (Eingang f02 50153->1287, Tuer F1 0,81->0,71), ~2 h verloren. Derselbe Fehler schon 27.11. (Kette 1127b aus main,
Bestwerte aus merge_probe34). Die Logs nannten den Codestand nicht; man sah ihn nur an Pfaden (merge_probe34, kette_integ, Hauptordner).
Verwandt: tools/code_stand.py (Fingerabdruck der Werkzeug-INHALTE fuer Zwischenstaende), tools/bestand_tor.py code_stand()/code_hinweis()
(Codestand Bestand gegen Lauf), tools/zweige_inventur.py (ungemergte Zweige), tools/merge_sperre.sh. Vorlaeufer: tools/kette_preflight.py (nur auf
Zweig merge-1128: Objekt/Generator/compile, kein Git-Stand) - dieses Werkzeug ist dort einzuhaengen, sobald merge-1128 in main ist.

STEMPEL (immer, auch ohne Sperre): HEAD-Hash, Zweig, detached ja/nein, uncommittete/gestagte Dateien unter tools/, Wurzel, Zeit.
SPERRE (Abbruch, gesamtkette rc 3):
  - Code-Checkout ist detached oder auf einem Zweig, der weder `main` noch in tools/integrationszweige.txt steht;
  - ein in tools/integrationszweige.txt genannter Zweig ist NICHT Vorfahr von HEAD (git merge-base --is-ancestor) - der Lauf rechnete ohne ihn;
  - uncommittete Aenderungen an tools/*.py|*.sh (Lauf nicht wiederholbar; Fall kette_integ: detached + 20 gestagte tools-Dateien).
  Ueberstimmen: RCPARK_PREFLIGHT_ZWEIG=0 (Meldung 'UEBERSTIMMT' im Log und im Bericht, kein stilles Weiterlaufen).
  Kein Git (git archive, z. B. tools/ketten_probelauf.sh) oder Testziel `_schnelltest*`: nur Stempel, keine Sperre.
tools/integrationszweige.txt: je Zeile `<zweig>  # Grund`; Zweig, der in main gemergt ist, darf stehen bleiben (ist dann Vorfahr) oder geloescht werden.
Exit (CLI): 0 = frei, 3 = gesperrt.
"""
import os, re, sys, json, subprocess, time, argparse

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER)
LISTE = os.path.join(HIER, "integrationszweige.txt")


def _git(wurzel, *a, roh=False):
    try:
        r = subprocess.run(["git", "-C", wurzel, *a], capture_output=True, text=True, timeout=30)
        return r.returncode, (r.stdout if roh else r.stdout.strip())
    except Exception as e:
        return 99, str(e)


def integrationszweige(pfad=LISTE):
    out = []
    try:
        for z in open(pfad, encoding="utf-8"):
            z = z.split("#", 1)[0].strip()
            if z: out.append(z.split()[0])
    except OSError: pass
    return out


def stempel(wurzel=R0):
    """Git-Stempel des Code-Checkouts. git=False, wenn kein Git (git archive)."""
    rc, top = _git(wurzel, "rev-parse", "--show-toplevel")
    S = dict(wurzel=os.path.realpath(wurzel), zeit=time.strftime("%Y-%m-%d %H:%M:%S"), git=rc == 0)
    if rc != 0: return S
    S["head"] = _git(wurzel, "rev-parse", "HEAD")[1]
    rc_b, br = _git(wurzel, "symbolic-ref", "-q", "--short", "HEAD")
    S["zweig"] = br if rc_b == 0 else ""; S["detached"] = rc_b != 0
    _, st = _git(wurzel, "status", "--porcelain", "-z", "--", "tools", roh=True)              # -z: kein Strip-Verlust der Statusspalte
    S["tools_uncommittet"] = [l[3:] for l in st.split("\0") if len(l) > 3 and l[3:].endswith((".py", ".sh"))]
    S["betreff"] = _git(wurzel, "log", "-1", "--format=%s")[1][:120]
    return S


def pruefen(S, liste=None, ziel="", wurzel=R0):
    """-> Liste der Sperrgruende (leer = frei)."""
    if not S.get("git") or str(ziel).startswith("_schnelltest"): return []
    iz = integrationszweige() if liste is None else liste
    g = []
    if S.get("detached"): g.append(f"Code-Checkout detached auf {S.get('head', '')[:9]} - Kette nur aus main oder einem Integrationszweig (tools/integrationszweige.txt)")
    elif S.get("zweig") not in ["main"] + iz: g.append(f"Code-Checkout auf Zweig '{S.get('zweig')}' - weder main noch Integrationszweig (tools/integrationszweige.txt)")
    for z in iz:
        if z == S.get("zweig"): continue
        ref = next((r for r in (z, "origin/" + z, "origin/sicherung-zweige/" + z) if _git(wurzel, "rev-parse", "-q", "--verify", r + "^{commit}")[0] == 0), None)
        if not ref:
            g.append(f"Integrationszweig '{z}' existiert hier nicht (Liste veraltet oder Zweig nur auf anderem Rechner: git fetch)"); continue
        if _git(wurzel, "merge-base", "--is-ancestor", ref, "HEAD")[0] != 0:
            n = _git(wurzel, "rev-list", "--count", "HEAD.." + ref)[1]
            g.append(f"Integrationszweig '{z}' ({n} Commits) ist NICHT in diesem Code-Stand - zuerst mergen (Fall 1128e/f: merge-1128 fehlte)")
    if S.get("tools_uncommittet"):
        g.append(f"{len(S['tools_uncommittet'])} uncommittete tools-Dateien ({', '.join(S['tools_uncommittet'][:5])}) - Lauf waere nicht wiederholbar; erst committen")
    return g


SCHALTER_MUSTER = re.compile(r"^(RCPARK_|OHNE_|ANSCHLUSSDACH_)|_WAHL$")


def schalter(env=None):
    """16.12.2026 (P-D, Klassen 2/10 klassen-absicherung): Umgebungs-Schalter, die einen Lauf veraendern (RCPARK_*, OHNE_*, ANSCHLUSSDACH_*, *_WAHL) -> sortiertes dict.
    Anlass: kurz_20261215_170753 lief mit RCPARK_FORM_WAHL (Finder 51,478), Laeufe ohne 54,30/54,59 - der Unterschied stand in keinem Log/Ergebnis."""
    env = os.environ if env is None else env
    return {k: env[k] for k in sorted(env) if SCHALTER_MUSTER.search(k)}


def preflight(wurzel=R0, ziel="", drucken=True):
    """Fuer gesamtkette: -> (stempel, gruende, gesperrt). Schalter RCPARK_PREFLIGHT_ZWEIG=0 ueberstimmt mit Meldung."""
    S = stempel(wurzel); G = pruefen(S, ziel=ziel, wurzel=wurzel)
    aus = os.environ.get("RCPARK_PREFLIGHT_ZWEIG", "1") == "0"
    S["sperre"] = G; S["ueberstimmt"] = bool(G and aus); S["schalter"] = schalter()
    if drucken:
        print("CODESTAND DES LAUFS: " + (f"{S.get('zweig') or 'DETACHED'} @{S.get('head', '')[:9]} ({S.get('betreff', '')[:60]}) in {S['wurzel']}"
              + (f", {len(S['tools_uncommittet'])} uncommittete tools-Dateien" if S.get("tools_uncommittet") else "") if S.get("git") else f"kein Git in {S['wurzel']} (git archive?)"), flush=True)
        print("SCHALTER DES LAUFS: " + (" ".join(f"{k}={v}" for k, v in S["schalter"].items()) or "keine"), flush=True)
        for g in G: print(("CODESTAND UEBERSTIMMT (RCPARK_PREFLIGHT_ZWEIG=0): " if aus else "CODESTAND GESPERRT: ") + g, flush=True)
    return S, G, bool(G and not aus)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--wurzel", default=R0); ap.add_argument("--ziel", default=""); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    S, G, gesperrt = preflight(a.wurzel, a.ziel, drucken=not a.json)
    if a.json: print(json.dumps(S, ensure_ascii=False, indent=1))
    return 3 if gesperrt else 0


if __name__ == "__main__":
    sys.exit(main())
