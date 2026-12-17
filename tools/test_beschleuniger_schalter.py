#!/usr/bin/env python3
"""test_beschleuniger_schalter.py - SCHALTER-INVENTAR der Beschleuniger (17.12.2026, Klasse "Beschleuniger-Schalter Standard AUS, Aufrufer vergisst ihn";
Nutzer: "Seit Wochen versuche ich diese Kette zu beschleunigen und du nutzt noch nicht mal Cache. Wie konnte das passieren?" - RCPARK_STUFEN_CACHE war seit
30.11. Standard aus, kein Start setzte ihn, und im Teilbau war er zusaetzlich gesperrt; dasselbe am 07.12. schon einmal).
Prueft (Quelltext, < 2 s):
  1 jede Variable RCPARK_*CACHE*/PARALLEL*/VORZIEHEN*/VORLAUF*/STRAHL_GPU*/WIEDERVERWENDUNG*/RENDER* in tools/*.py|*.sh (ohne test_*) ist entweder
    am Quelltext als Standard AN erkannt oder steht in tools/beschleuniger_register.json (art wert | schalter mit standard/grund/beleg);
  2 Standard AUS (erkannt) ohne Registereintrag mit grund + beleg = ROT; Register sagt 'an', Code sagt AUS = ROT;
  3 jeder Register-Schalter mit kurzkette 'an' steht in kurzkette.BESCHLEUNIGER_STANDARD mit '1' (Kurzkette setzt ihn selbst).
rc 0 = gruen, 1 = FEHLER."""
import os, re, sys, glob, json
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)

MUSTER = re.compile(r"RCPARK_[A-Z0-9_]*(?:CACHE|PARALLEL|VORZIEHEN|VORLAUF|STRAHL_GPU|WIEDERVERWENDUNG|RENDER)[A-Z0-9_]*")
GET = re.compile(r"""environ\.get\(\s*["'](?P<n>RCPARK_[A-Z0-9_]+)["']\s*(?:,\s*(?P<d>["'][^"']*["']|None))?\s*\)\s*(?P<op>==|!=)\s*["'](?P<v>[^"']*)["']""")


def standard_am_code(text):
    """-> {Name: {'an', 'aus'}} aus Ausdruecken environ.get(N[, d]) ==/!= v. v '1' mit == bzw. '0' mit != ist die AN-Bedingung, sonst die AUS-Bedingung."""
    r = {}
    for m in GET.finditer(text):
        n = m.group("n")
        if not MUSTER.fullmatch(n): continue
        d = (m.group("d") or "None").strip("'\""); op, v = m.group("op"), m.group("v")
        wahr = (d == v) if op == "==" else (d != v)
        an_bed = (op == "==" and v == "1") or (op == "!=" and v == "0")
        r.setdefault(n, set()).add("an" if (wahr if an_bed else not wahr) else "aus")
    return r


def inventar(tools=T):
    namen, std = set(), {}
    for f in sorted(glob.glob(os.path.join(tools, "*.py")) + glob.glob(os.path.join(tools, "*.sh"))):
        if os.path.basename(f).startswith("test_"): continue
        t = open(f, errors="replace").read(); namen |= set(MUSTER.findall(t))
        for n, s in standard_am_code(t).items(): std.setdefault(n, set()).update(s)
    return namen, std


def pruefen(namen, std, reg, kurz_standard):
    fehler = []
    for n in sorted(namen):
        e = reg.get(n); s = std.get(n, set())
        if e is None:
            if "aus" in s or not s: fehler.append(f"{n}: {'Standard AUS' if 'aus' in s else 'Standard nicht erkennbar'} und nicht im Register tools/beschleuniger_register.json")
            continue
        if e.get("art") == "schalter":
            if e.get("standard") == "aus" and not (e.get("grund") and e.get("beleg")): fehler.append(f"{n}: Standard AUS ohne grund+beleg im Register")
            if e.get("standard") == "an" and "aus" in s: fehler.append(f"{n}: Register sagt Standard an, Code ist AUS")
            if e.get("kurzkette") == "an" and kurz_standard.get(n) != "1": fehler.append(f"{n}: Register sagt 'Kurzkette setzt an', kurzkette.BESCHLEUNIGER_STANDARD nicht")
        elif e.get("art") != "wert": fehler.append(f"{n}: Registereintrag ohne art wert|schalter")
    return fehler


def main():
    fehler = []
    ok = lambda b, t: (print(("ok    " if b else "FEHLER ") + t), None if b else fehler.append(t))
    # Selbsttest des Erkenners (synthetisch)
    s = standard_am_code('a = os.environ.get("RCPARK_X_CACHE") == "1"\nb = os.environ.get("RCPARK_Y_CACHE", "1") != "0"\nc = os.environ.get("RCPARK_Z_CACHE", "1") == "0"\n'
                         'd = os.environ.get("RCPARK_W_PARALLEL", "0") == "1"')
    ok(s == {"RCPARK_X_CACHE": {"aus"}, "RCPARK_Y_CACHE": {"an"}, "RCPARK_Z_CACHE": {"an"}, "RCPARK_W_PARALLEL": {"aus"}}, f"Erkenner an/aus ({s})")
    ok(pruefen({"RCPARK_NEU_CACHE"}, {"RCPARK_NEU_CACHE": {"aus"}}, {}, {}) != [], "neuer Schalter Standard AUS ohne Eintrag -> ROT (sonst kann es wieder passieren)")
    reg = json.load(open(os.path.join(T, "beschleuniger_register.json")))["schalter"]
    import kurzkette as KK
    namen, std = inventar()
    ok(len(namen) >= 20, f"Inventar gefunden ({len(namen)} Namen)")
    for f in pruefen(namen, std, reg, getattr(KK, "BESCHLEUNIGER_STANDARD", {})): ok(False, f)
    for n in sorted(set(reg) - namen): print(f"HINWEIS: Registereintrag {n} ohne Vorkommen im Code (veraltet?)")
    print(f"test_beschleuniger_schalter: {len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
