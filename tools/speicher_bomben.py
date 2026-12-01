#!/usr/bin/env python3
"""speicher_bomben.py - Speicher-Bomben AUTOMATISCH finden (Nutzer 01.12.2026: "solche Fehler musst du in Zukunft automatisch finden und suche weitere").
Verwandt: tools/speicher_wache.py (Wache je Job), tools/ram_profil.py (Profil je Funktion), tools/ram_messlauf.py (RAM-Messlauf Swap), tools/auslastung_messen.py (PSI/Swap-Proben); Vorlaeufer: keiner.

Lehre: Kurzketten 1201m-q starben am OOM-Killer, weil EIN Generator-Prozess ~24 GB brauchte (8,4 GB RAM + 15,2 GB Swap bei 15 GB RAM): bauteile.hohlraum
schnitt 15 Kopien lazy (manifold3d wertet erst am Ende alle gleichzeitig aus). Das Systemprotokoll zeigte es (Tasktabelle der OOM-Meldung), es las nur niemand.

Befehle:
  oom [--seit H] [--befund]   Kernel-OOM-Ereignisse der letzten H Stunden (Standard 72) aus journalctl -k; je Ereignis der groesste Prozess mit RAM+SWAP.
                              BOMBE = ein Prozess > 90 % des physischen RAMs (RAM+Swap). --befund legt je Ereignis einen Befund an (befund_status.py, idempotent).
                              rc 3 bei Ereignissen. Aufruf aus dem Sitzungsbeginn und von der Speicherwache.
  statisch [Dateien...]       Verdachtsstellen im Code: Schleife, die ein Manifold-Objekt immer weiter verknuepft (x = x ^ .. / + / -) ohne Auswertung
                              (num_tri/volume/status/decompose/to_mesh) -> lazy Kette waechst (manifold3d). Nur Dateien mit 'manifold3d'. rc 3 bei Verdacht.
  profil <json>               Auswertung des Laufzeitprofils (RCPARK_RAMPROFIL=1, ram_profil.py): die groessten Spitzen je Funktion.
"""
import os, re, sys, ast, json, glob, subprocess, datetime as dt

HIER = os.path.dirname(os.path.abspath(__file__))
SCHWELLE_BOMBE = 0.9                                                   # Anteil des physischen RAMs, den EIN Prozess (RAM+Swap) ueberschreitet


def mem_total_kb():
    for z in open("/proc/meminfo"):
        if z.startswith("MemTotal"): return int(z.split()[1])
    return 16 * 1024 * 1024


def oom_ereignisse(text, ram_kb=None):
    """Zerlegt Kernel-Journal-Text in OOM-Ereignisse. Je Ereignis: zeit, getoetet (name, pid, anon_kb), Tasktabelle -> groesster Prozess (rss+swap), freier Swap, memcg."""
    ram_kb = ram_kb or mem_total_kb(); ev = []; cur = None
    for z in text.splitlines():
        m = re.search(r"^(\w+ +\d+ [\d:]+) \S+ kernel: (.*)$", z)
        if not m: continue
        zeit, rest = m.group(1), m.group(2)
        if "invoked oom-killer" in rest:
            cur = dict(zeit=zeit, tabelle=[], swap_frei_kb=None, getoetet=None, memcg="", ausloeser=rest.split(" invoked")[0].strip()); ev.append(cur); continue
        if cur is None: continue
        mt = re.match(r"\[ *(\d+)\]\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(-?\d+)\s+(.+)$", rest)
        if mt:
            g = mt.groups(); rss_p, swap_p = int(g[4]), int(g[9])      # Seiten (4 kB)
            cur["tabelle"].append(dict(pid=int(g[0]), name=g[11].strip(), rss_kb=rss_p * 4, swap_kb=swap_p * 4)); continue
        ms = re.match(r"Free swap\s*=\s*(\d+)kB", rest)
        if ms: cur["swap_frei_kb"] = int(ms.group(1)); continue
        mc = re.search(r"oom-kill:.*task_memcg=(\S+?),task=", rest)
        if mc: cur["memcg"] = mc.group(1); continue
        mk = re.match(r"Out of memory: Killed process (\d+) \((.+?)\) total-vm:\d+kB, anon-rss:(\d+)kB", rest)
        if mk: cur["getoetet"] = dict(pid=int(mk.group(1)), name=mk.group(2), anon_kb=int(mk.group(3))); cur = None
    for e in ev:
        tb = sorted(e["tabelle"], key=lambda t: -(t["rss_kb"] + t["swap_kb"]))
        e["groesster"] = tb[0] if tb else None
        if e["groesster"]:
            e["groesster"]["gesamt_gb"] = round((tb[0]["rss_kb"] + tb[0]["swap_kb"]) / 1048576, 1)
            e["bombe"] = (tb[0]["rss_kb"] + tb[0]["swap_kb"]) > SCHWELLE_BOMBE * ram_kb
        else: e["bombe"] = False
        e["ram_gb"] = round(ram_kb / 1048576, 1)
    return [e for e in ev if e["getoetet"] or e["tabelle"]]


def beschreibung(e):
    g = e["groesster"] or {}
    return ("%s OOM-Kill: groesster Prozess %s (pid %s) RAM %.1f GB + Swap %.1f GB = %.1f GB bei %.1f GB RAM%s; getoetet %s; Gruppe %s. %s" % (
        e["zeit"], g.get("name", "?"), g.get("pid", "?"), g.get("rss_kb", 0) / 1048576, g.get("swap_kb", 0) / 1048576, g.get("gesamt_gb", 0), e["ram_gb"],
        ", Swap voll" if e["swap_frei_kb"] == 0 else "", (e["getoetet"] or {}).get("name", "?"), e["memcg"].rsplit("/", 1)[-1],
        "SPEICHER-BOMBE: ein einzelner Prozess ueberschreitet den physischen RAM - Ursache im Code suchen (tools/speicher_bomben.py statisch, RCPARK_RAMPROFIL=1)" if e["bombe"] else "viele Verbraucher zusammen - Buchung/Parallelitaet pruefen"))


def befund_anlegen(e):
    bid = "OOM" + re.sub(r"\W", "", e["zeit"])
    try: liste = subprocess.run([sys.executable, "-I", os.path.join(HIER, "befund_status.py"), "liste", "--alle"], capture_output=True, text=True, timeout=60).stdout
    except Exception: liste = ""
    if bid in liste: return False
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "befund_status.py"), "neu", "--quelle", "kette", "--objekt", "system", "--id", bid, "--text", "SPEICHER " + beschreibung(e)[:400]],
                       capture_output=True, text=True, timeout=60)
    return r.returncode == 0


def cmd_oom(argv):
    h = 72; befund = "--befund" in argv
    if "--seit" in argv: h = int(argv[argv.index("--seit") + 1])
    seit = (dt.datetime.now() - dt.timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S")
    try: text = subprocess.run(["journalctl", "-k", "--no-pager", "--since", seit], capture_output=True, text=True, timeout=120).stdout
    except Exception as ex: print("journalctl nicht lesbar:", ex); return 0
    ev = oom_ereignisse(text)
    for e in ev:
        print(("BOMBE " if e["bombe"] else "OOM   ") + beschreibung(e)[:600])
        if befund: befund_anlegen(e)
    print("speicher_bomben oom: %d Ereignis(se) in %d h, davon %d Bomben" % (len(ev), h, sum(e["bombe"] for e in ev)))
    return 3 if ev else 0


# ---------------------------------------------------------------------------------------------------------------- statisch
AUSWERTEN = {"num_tri", "volume", "status", "decompose", "to_mesh", "is_empty", "num_vert", "surface_area", "bounding_box", "num_prop"}
OPS = (ast.BitXor, ast.Add, ast.Sub, ast.BitAnd, ast.BitOr)


def _namen(n):
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _manifold_hinweis(n):
    """RHS enthaelt Manifold-typische Aufrufe (translate/rotate/scale/transform/Manifold/M.cube...) - sonst wahrscheinlich Zahl/numpy."""
    for x in ast.walk(n):
        if isinstance(x, ast.Attribute) and x.attr in ("translate", "rotate", "scale", "transform", "mirror", "cube", "cylinder", "sphere", "extrude", "revolve", "kasten",
                                                       "trim_by_plane", "split_by_plane", "hull", "compose", "batch_boolean"): return True
        if isinstance(x, ast.Name) and x.id in ("Manifold", "M"): return True
    return False


def verdacht_in_quelle(src, datei="?"):
    try: baum = ast.parse(src)
    except SyntaxError: return []
    erg = []
    for sch in ast.walk(baum):
        if not isinstance(sch, (ast.For, ast.While)): continue
        wertet = any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in AUSWERTEN for c in ast.walk(sch))
        if wertet: continue
        for a in ast.walk(sch):
            ziel = rhs = None
            if isinstance(a, ast.Assign) and len(a.targets) == 1 and isinstance(a.targets[0], ast.Name) and isinstance(a.value, ast.BinOp) and isinstance(a.value.op, OPS):
                ziel, rhs = a.targets[0].id, a.value
                if ziel not in _namen(a.value.left): ziel = None        # nur x = x <op> ...
            elif isinstance(a, ast.AugAssign) and isinstance(a.target, ast.Name) and isinstance(a.op, OPS):
                ziel, rhs = a.target.id, a.value
            if ziel and _manifold_hinweis(a if isinstance(a, ast.Assign) else rhs):
                op = a.value.op if isinstance(a, ast.Assign) else a.op
                schnitt = isinstance(op, (ast.BitXor, ast.BitAnd))
                kopie = any(isinstance(x, ast.Attribute) and x.attr in ("translate", "rotate", "scale", "transform", "mirror") for x in ast.walk(a))
                erg.append((datei, a.lineno, ziel, sch.lineno, "HOCH" if (schnitt and kopie) else "niedrig"))   # HOCH = Muster hohlraum: Schnitt mit verschobenen Kopien in der Schleife
    return sorted(set(erg))


def cmd_statisch(argv):
    argv_orig = argv; argv = [a for a in argv if not a.startswith("--")]
    dateien = argv or sorted(glob.glob(os.path.join(HIER, "*.py")) + glob.glob(os.path.join(HIER, "..", "*.py")))
    gesamt = []
    for d in dateien:
        try: s = open(d, encoding="utf-8").read()
        except OSError: continue
        if "manifold3d" not in s: continue
        if os.path.basename(d).startswith("test_"): continue
        gesamt += verdacht_in_quelle(s, os.path.relpath(d, os.path.join(HIER, "..")))
    alle = "--alle" in argv_orig; hoch = [g for g in gesamt if g[4] == "HOCH"]
    for d, z, name, sz, grad in (gesamt if alle else hoch): print("VERDACHT-%s %s:%d  '%s' waechst in Schleife ab Zeile %d ohne Auswertung (num_tri/volume/status) - lazy Kette, RAM-Spitze moeglich" % (grad, d, z, name, sz))
    print("speicher_bomben statisch: %d HOCH (Schnitt mit verschobenen Kopien, Muster hohlraum), %d niedrig (Vereinigungen/Abzuege; nur mit --alle) in %d Dateien - Beleg liefert RCPARK_RAMPROFIL=1" % (len(hoch), len(gesamt) - len(hoch), len({g[0] for g in gesamt})))
    return 3 if hoch else 0


def cmd_profil(argv):
    d = json.load(open(argv[0]))
    h = d.get("hoechster_stand") or {}
    if h: print("HOECHSTER STAND %.1f GB (RAM+Swap) in: %s" % (h.get("gb", 0), " > ".join(h.get("aktiv", [])) or "(ausserhalb gemessener Funktionen)"))
    for v in (d.get("verlauf") or [])[-8:]: print("  verlauf %5.1f GB  %s" % (v["gb"], " > ".join(v["aktiv"])))
    for z in sorted(d.get("aufrufe", []), key=lambda x: -x["delta_mb"])[:15]:
        print("%7d MB Zuwachs, Spitze %7d MB  %-28s x%d  (%.1f s)" % (z["delta_mb"], z["spitze_mb"], z["name"], z["n"], z["sek"]))
    return 0


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    f = {"oom": cmd_oom, "statisch": cmd_statisch, "profil": cmd_profil}.get(c)
    if not f: print(__doc__); sys.exit(2)
    sys.exit(f(sys.argv[2:]))
