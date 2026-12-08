#!/usr/bin/env python3
"""Verwandt: tools/vorab_tor.py (Vorab-Pruefung), tools/auto_schleife.py (Dauerlauf), tools/kuehlung_messen.py (Messprotokoll)
leerlauf_messen.py - LEERLAUF GEMESSEN statt geschaetzt: Luecken, in denen CPU und GPU des Laptops nichts tun, mit Grund.
Anlass (Nacht 07./08.12.2026, Nutzer: "Ich habe dir gesagt, du sollst die Nacht durcharbeiten"): gemessen 00:57-01:45 und ab 02:25 Stillstand, die
Hauptsitzung bemerkte ihn erst auf Nachfrage. Bericht: /media/oem/rcdaten/tmp/leerlauf_bericht_0812.md.

Quellen (nur lesen):
  - Messung: /media/oem/scan/rc-park_daten/kuehlung_live.jsonl (Dienst rcpark-kuehlung-live, 3-s-Takt: 'kerne' = belegte Kerne aus /proc/stat, 'gpu_w' = GPU-Leistung).
    Fehlt sie oder ist sie alt (> 3 min), misst 'zeile' selbst 2 s /proc/stat + nvidia-smi (dann ist 'seit' nur aus den Job-Zeiten ableitbar).
  - Jobs: journalctl --user (rcpark-*.service Start/Ende/Exit-Status); Waechter-Dienste, Dauerdienste und Pod-Jobs (podkk-*, rechnen entfernt) zaehlen nicht als lokale Arbeit.
  - Fragen: /media/oem/scan/rc-park_daten/nachtfragen.md (tools/vorab_tor.py), job_fehler.log (VERWEIGERT-Zeilen).
Leerlauf-Minute: Mittel 'kerne' < --kerne (Standard 3 von 28) UND 'gpu_w' < --gpu_w (Standard 8 W). Luecke: >= --min (Standard 10) Minuten am Stueck.
Grund-Klassen (Bericht 08.12.): a kein Folgeauftrag / Handbetrieb, b Vorab-Tor (Platz ...) verweigert erst beim Start, c Warten auf Nutzerfreigabe,
d Ergebnis ROT ohne Automatik, e Agentenlimit/Warteschlange. Die Zuordnung ist eine Regel aus den Job-Daten (keine Sitzungsprotokolle) - 'ANNAHME' im Text.

Aufruf:  leerlauf_messen.py zeile                       -> EINE Zeile fuer das Ende jeder Sitzungsantwort ('Leerlauf seit HH:MM: N min, Grund ...')
         leerlauf_messen.py luecken --von '2026-12-07 18:00' --bis '2026-12-08 03:30' [--min 10]
rc: 0 = kein Leerlauf >= --min (zeile) bzw. Liste ausgegeben (luecken); 1 = Leerlauf >= --min laeuft gerade (zeile); 2 = keine Daten.
Umgebung (Tests): LEERLAUF_MESS (jsonl), LEERLAUF_JOURNAL (Datei statt journalctl), LEERLAUF_NACHTFRAGEN, LEERLAUF_JETZT (Epoch), LEERLAUF_OHNE_PROBE=1.
Test: tools/test_leerlauf_messen.py. Python: Standardbibliothek."""
import os, re, sys, json, time, argparse, subprocess, datetime as dt

DATEN = "/media/oem/scan/rc-park_daten"
MESS = os.environ.get("LEERLAUF_MESS", os.path.join(DATEN, "kuehlung_live.jsonl"))
NACHTFRAGEN = os.environ.get("LEERLAUF_NACHTFRAGEN", os.path.join(DATEN, "nachtfragen.md"))
DAUER = ("kuehlung-live", "leistungsprofil", "platz-waechter")          # Dauerdienste: zaehlen nie als Arbeit
REMOTE = ("podkk-",)                                                    # rechnen auf dem Pod, lokal fast nichts


def jetzt(): return float(os.environ.get("LEERLAUF_JETZT") or time.time())
def hm(t): return dt.datetime.fromtimestamp(t).strftime("%H:%M")


def messung(von, bis):
    """-> {minute_epoch: (kerne_mittel, gpu_w_mittel)} aus der Kuehlungs-Messung."""
    acc = {}
    try: f = open(MESS)
    except OSError: return {}
    with f:
        if bis - von < 6 * 3600 and os.path.getsize(MESS) > 4_000_000:      # kurzer Zeitraum: nur das Dateiende lesen (3-s-Takt ~ 300 B/Zeile)
            f.seek(max(0, os.path.getsize(MESS) - int((jetzt() - von) / 3 * 320) - 200_000)); f.readline()
        for z in f:
            m = re.match(r'\{"t": ([0-9.]+)', z)
            if not m: continue
            t = float(m.group(1))
            if t < von or t > bis: continue
            try: d = json.loads(z)
            except ValueError: continue
            k = int(t // 60) * 60; a = acc.setdefault(k, [0.0, 0.0, 0]); a[0] += d.get("kerne", 0) or 0; a[1] += d.get("gpu_w", 0) or 0; a[2] += 1
    return {k: (v[0] / v[2], v[1] / v[2]) for k, v in acc.items() if v[2]}


def journal_text(von, bis):
    if os.environ.get("LEERLAUF_JOURNAL"):
        try: return open(os.environ["LEERLAUF_JOURNAL"]).read()
        except OSError: return ""
    try:
        return subprocess.run(["journalctl", "--user", "--since", dt.datetime.fromtimestamp(von - 6 * 3600).strftime("%Y-%m-%d %H:%M:%S"),
                               "--until", dt.datetime.fromtimestamp(bis).strftime("%Y-%m-%d %H:%M:%S"), "-o", "short-iso", "--no-pager"],
                              capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired): return ""


def jobs(von, bis):
    """-> Liste dict(name, start, ende|None, rc) der rcpark-Jobs (ohne Waechter/Dauerdienste) aus dem Journal."""
    st, rcs, out = {}, {}, []
    for z in journal_text(von, bis).splitlines():
        m = re.match(r"(\S+) \S+ systemd\[\d+\]: (.*)", z)
        if not m: continue
        try: t = dt.datetime.fromisoformat(m.group(1)).timestamp()
        except ValueError: continue
        msg = m.group(2)
        s = re.match(r"Started rcpark-([\w.@-]+?)\.service", msg)
        if s:
            n = s.group(1)
            if n.endswith(("-gpuwache", "-speicherwache")) or n in DAUER: continue
            st[n] = t; rcs.pop(n, None); continue
        f = re.match(r"rcpark-([\w.@-]+?)\.service: Main process exited, code=\w+, status=(\d+)", msg)
        if f: rcs[f.group(1)] = int(f.group(2))
        e = re.match(r"rcpark-([\w.@-]+?)\.service: (Consumed|Deactivated)", msg)
        if e and e.group(1) in st:
            n = e.group(1); out.append(dict(name=n, start=st.pop(n), ende=t, rc=rcs.pop(n, 0)))
    out += [dict(name=n, start=t, ende=None, rc=None) for n, t in st.items()]
    return sorted(out, key=lambda j: j["start"])


def lokal(j): return not j["name"].startswith(REMOTE)


def fragen_zeiten():
    """Zeitpunkte offener Nachtfragen (Ueberschrift '## DD.MM. HH:MM ...' + Marke mit Datum)."""
    try: txt = open(NACHTFRAGEN).read()
    except OSError: return []
    out = []
    for m in re.finditer(r"## (\d\d)\.(\d\d)\. (\d\d):(\d\d) ([^\n]*)\n<!-- frage:[^>]*:(\d{4})-\d\d-\d\d -->", txt):
        try: out.append((dt.datetime(int(m.group(6)), int(m.group(2)), int(m.group(1)), int(m.group(3)), int(m.group(4))).timestamp(), m.group(5)))
        except ValueError: pass
    return out


def grund(a, b, J):
    """Regel -> (klasse, text) fuer die Luecke [a, b). ANNAHME: Sitzungsverlauf (Fragen im Chat) ist nicht in den Daten; nur Jobs + nachtfragen.md."""
    vor = [j for j in J if lokal(j) and j["ende"] and a - 900 <= j["ende"] <= a + 180]      # der Job, der KURZ vor der Luecke endete (nach Ende, nicht Start)
    vor = max(vor, key=lambda j: j["ende"]) if vor else None
    verw = [j for j in J if lokal(j) and a - 120 <= j["start"] < b and j["ende"] and j["ende"] - j["start"] < 90 and j["rc"] == 2]
    fr = [(t, x) for t, x in fragen_zeiten() if a - 300 <= t < b]
    pod = [j for j in J if not lokal(j) and j["start"] < b and (j["ende"] is None or j["ende"] > a)]
    teile = []
    if vor and vor["rc"] == 5: teile.append(("d", f"{vor['name']} endete {hm(vor['ende'])} ROT (rc 5), kein automatischer Folgeschritt"))
    elif vor and vor["rc"] not in (None, 0): teile.append(("a", f"{vor['name']} endete {hm(vor['ende'])} rc {vor['rc']}, kein Folgeauftrag"))
    elif vor: teile.append(("a", f"{vor['name']} endete {hm(vor['ende'])} rc 0, kein Folgeauftrag vorbereitet"))
    for j in verw: teile.append(("b", f"{j['name']} {hm(j['start'])} sofort verweigert (rc 2, z. B. Platz) - Vorab-Bedingung erst beim Start"))
    for t, x in fr: teile.append(("c", f"Nachtfrage {hm(t)}: {x[:80]}"))
    if not teile: teile.append(("a", "kein lokaler Job endete kurz davor - Handbetrieb/kein Auftrag (ANNAHME)"))
    if pod: teile.append(("-", "nur Pod-Job lief: " + ", ".join(sorted({j['name'] for j in pod}))))
    return teile


def luecken(von, bis, kerne=3.0, gpu_w=8.0, mind=10):
    M = messung(von, bis)
    if not M: return None, []
    leer = sorted(k for k, (c, g) in M.items() if c < kerne and g < gpu_w)
    L, s, p = [], None, None
    for k in leer:
        if s is None: s = p = k
        elif k == p + 60: p = k
        else: L.append((s, p + 60)); s = p = k
    if s is not None: L.append((s, p + 60))
    return M, [(a, b) for a, b in L if (b - a) / 60 >= mind]


def zeile(kerne=3.0, gpu_w=8.0, mind=10):
    t1 = jetzt(); M = messung(t1 - 6 * 3600, t1 + 60)
    frisch = M and max(M) >= t1 - 180
    if not frisch:
        if os.environ.get("LEERLAUF_OHNE_PROBE") != "1": c, g = probe()
        else: c, g = None, None
        J = jobs(t1 - 6 * 3600, t1); akt = [j for j in J if j["ende"] is None and lokal(j)]
        if akt: return 0, f"Rechner arbeitet (Messung kuehlung-live fehlt/alt; Probe {c} Kerne, {g} W): {', '.join(j['name'] for j in akt)}"
        letzte = max((j["ende"] for j in J if j["ende"] and lokal(j)), default=None)
        if letzte is None: return 2, "LEERLAUF unbekannt: keine Messung, keine Jobdaten"
        n = int((t1 - letzte) / 60)
        return (1 if n >= mind else 0), f"Leerlauf seit {hm(letzte)}: {n} min (nur Job-Zeiten, Probe {c} Kerne/{g} W), Grund: " + "; ".join(x for _, x in grund(letzte, t1, J))
    ks = sorted(M); k = ks[-1]
    c, g = M[k]
    if not (c < kerne and g < gpu_w):
        J = jobs(t1 - 6 * 3600, t1); akt = [j["name"] for j in J if j["ende"] is None]
        return 0, f"Rechner arbeitet: {c:.1f} Kerne, GPU {g:.0f} W; Jobs: {', '.join(akt) or 'keine rcpark-Jobs (Sitzung/Agenten)'}"
    s = k
    for kk in reversed(ks):
        cc, gg = M[kk]
        if cc < kerne and gg < gpu_w and kk >= s - 120: s = kk      # 1 Minute Luecke in der Messung toleriert
        else: break
    n = int((t1 - s) / 60); J = jobs(s - 3600, t1)
    return (1 if n >= mind else 0), f"Leerlauf seit {hm(s)}: {n} min, Grund: " + "; ".join(f"[{kl}] {x}" for kl, x in grund(s, t1, J))


def probe():
    def st():
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]; return sum(v), v[3] + v[4]
    try:
        a = st(); time.sleep(2); b = st(); c = round(os.cpu_count() * (1 - (b[1] - a[1]) / max(b[0] - a[0], 1)), 1)
    except OSError: c = None
    try: g = float(subprocess.run(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired): g = None
    return c, g


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modus", choices=["zeile", "luecken"]); ap.add_argument("--von"); ap.add_argument("--bis")
    ap.add_argument("--min", type=float, default=10); ap.add_argument("--kerne", type=float, default=3.0); ap.add_argument("--gpu_w", type=float, default=8.0)
    a = ap.parse_args(argv)
    if a.modus == "zeile":
        rc, z = zeile(a.kerne, a.gpu_w, a.min); print(z); return rc
    von = dt.datetime.fromisoformat(a.von).timestamp() if a.von else jetzt() - 12 * 3600
    bis = dt.datetime.fromisoformat(a.bis).timestamp() if a.bis else jetzt()
    M, L = luecken(von, bis, a.kerne, a.gpu_w, a.min)
    if not M: print("LEERLAUF: keine Messdaten im Zeitraum (kuehlung_live.jsonl)"); return 2
    J = jobs(von, bis); summe = 0; klassen = {}
    for x, y in L:
        d = int((y - x) / 60); summe += d; G = grund(x, y, J)
        for kl, _ in G[:1]: klassen[kl] = klassen.get(kl, 0) + d
        print(f"LUECKE {dt.datetime.fromtimestamp(x).strftime('%d.%m. %H:%M')} - {hm(y)} {d} min: " + "; ".join(f"[{kl}] {t}" for kl, t in G))
    n = len(M); kmit = sum(c for c, _ in M.values()) / n; gmit = sum(g for _, g in M.values()) / n
    print(f"LEERLAUF GESAMT {summe} min von {n} gemessenen Minuten ({100 * summe / n:.0f} %); Klassen (erster Grund je Luecke): "
          + (", ".join(f"{k} {v} min" for k, v in sorted(klassen.items(), key=lambda kv: -kv[1])) or "-"))
    print(f"AUSLASTUNG Mittel {kmit:.1f} Kerne von {os.cpu_count()}, GPU {gmit:.1f} W; Minuten mit GPU > 30 W: {sum(1 for _, g in M.values() if g > 30)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
