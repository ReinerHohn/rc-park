#!/usr/bin/env python3
"""Verwandt: tools/leerlauf_messen.py, tools/warteschlange.py (Buchung), tools/auto_schleife.py (Nachtfrage-Datei)
vorab_tor.py - VORAB-TOR: prueft VOR dem Start eines Jobs, ob er ueberhaupt laufen kann, statt dass er erst beim Start verweigert und der Rechner steht.
Anlass (Nacht 07./08.12.2026, Leerlauf-Untersuchung /media/oem/rcdaten/tmp/leerlauf_bericht_0812.md): vier Kurzketten verweigerten erst beim Start mit
'zu wenig Platz auf /media/oem/rcdaten/rc-park_kurzkette/...' (15:18, 18:28, 01:27, 03:15). Jedes Mal folgte eine Frage an den schlafenden Nutzer, der
Rechner stand (01:27-01:45 und ab 03:15). Klasse: 'Vorab-Bedingung erst beim Start geprueft, Folge = Frage + Stillstand'.

Was es tut (NUR LESEN, loescht nie etwas):
  pruefen   Platz gegen den Bedarf (gleiche Formel wie bauteil_schleife._platz: frei >= Bedarf + Reserve), RAM-/GPU-Buchung als Hinweis.
            Fehlt Platz: Liste der Kandidaten (alte Kurzketten-Laeufe mit Groesse, geschuetzte getrennt) und EIN Eintrag in nachtfragen.md
            (fuer den Morgen, statt den Nutzer nachts zu fragen). rc 0 = frei, rc 6 = Platz fehlt (Frage notiert), rc 2 = Aufruffehler.
  kandidaten  nur die Kandidatenliste (rc 0).
  raeumen   bei Platzmangel (wie pruefen) Kandidaten OHNE Bezug loeschen, aelteste zuerst, nur soweit noetig (frei >= Bedarf + Reserve); die juengsten 3
            Laeufe bleiben. Jede Loeschung = Zeile in aufgeraeumt.log (Zeit, Pfad, GB, Grund). Pfad-Pruefung je Lauf (_loeschbar): genau
            <KK_WURZEL>/<obj>/kurz_JJJJMMTT_HHMMSS, kein Symlink (auch Eltern nicht), Unterordner repo vorhanden, nicht in laufender Befehlszeile.
            rc 0 = Platz reicht jetzt (auch ohne Loeschen), rc 6 = reicht trotz Raeumen nicht, rc 2 = Aufruffehler (nur --art kurzkette).
Geschuetzt (nie Kandidat ohne Kennzeichnung): die juengsten --behalten Laeufe, Laeufe, deren Name in einer laufenden Befehlszeile steht (z. B. Pod-Lauf
mit --stufen_log .../kurz_X/kurzkette.log), Laeufe, die als Beleg in OFFENEN Befunden von tools/befunde_status.json stehen (auch Kurzform 'HHMMSS', 09.12. WER161)
und Laeufe, aus denen modelle/<obj>/bestand/finder_bezug.json bzw. bestenliste.json stammt (Gruppe 'Beleg').
'pruefen' und 'kandidaten' loeschen nie. NUR 'raeumen' loescht (Nutzerfreigabe 08.12.2026: "hoer auf bloed rumzufragen ... Wir muessen das automatisieren"),
und nur Kurzketten-Laeufe OHNE Bezug (Memory feedback-alte-laeufe-selbst-loeschen), nie Rohdaten/Bestand/Bezugslaeufe/tmp/Fotos.

Aufruf:  vorab_tor.py pruefen --art kurzkette --ziel schwabentor-1122 [--name NAME] [--notieren] [--ram_mb N --gpu_mb N]
         vorab_tor.py pruefen --pfad /media/oem/rcdaten --bedarf_gb 20 [--reserve_gb 15]
         vorab_tor.py kandidaten [--ziel schwabentor-1122]
Umgebung (Tests): VORAB_NACHTFRAGEN (Datei), VORAB_KK_WURZEL, VORAB_STAND_WURZEL, VORAB_FREI_GB (ersetzt die Platzabfrage), VORAB_PS (Datei statt ps),
VORAB_REF (Doppelpunkt-Liste der Belegdateien), VORAB_BEFUNDE (befunde_status.json), VORAB_BESTAND (glob der bestand-Ordner), VORAB_BUCHUNG (Ordner mit .ram_buchung/.gpu_buchung), VORAB_LOG (aufgeraeumt.log).
Test: tools/test_vorab_tor.py. Python: Standardbibliothek."""
import json, os, re, sys, glob, time, shutil, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
DATEN = "/media/oem/scan/rc-park_daten"
NACHTFRAGEN = os.environ.get("VORAB_NACHTFRAGEN", os.path.join(DATEN, "nachtfragen.md"))
KK_WURZEL = os.environ.get("VORAB_KK_WURZEL", "/media/oem/rcdaten/rc-park_kurzkette")
STAND_WURZEL = os.environ.get("VORAB_STAND_WURZEL", "/media/oem/rcdaten/rc-park_teilbau")
AUFGERAEUMT_LOG = os.environ.get("VORAB_LOG", os.path.join(DATEN, "aufgeraeumt.log"))
GiB = 2 ** 30


def frei_gib(pfad):
    if os.environ.get("VORAB_FREI_GB"): return float(os.environ["VORAB_FREI_GB"])
    p = pfad
    while p and not os.path.exists(p): p = os.path.dirname(p)
    return shutil.disk_usage(p or "/").free / GiB


def groesse_gib(p):
    """Groesse ohne Verknuepfungen zu folgen (du -sb, wie _groesse in bauteil_schleife; Verknuepfungen zaehlen nur mit ihrer Eintragsgroesse)."""
    if not os.path.exists(p): return 0.0
    try:
        o = subprocess.run(["du", "-sb", p], capture_output=True, text=True, timeout=300).stdout.split()
        return int(o[0]) / GiB if o else 0.0
    except (OSError, ValueError, subprocess.TimeoutExpired): return 0.0


def kurzkette_bedarf_gib(ziel):
    """Bedarf einer Kurzkette = Groesse von repo+daten+aussen des juengsten Standes (kurzkette.py: BS._platz(..., sum(_groesse(stand/x))))."""
    s = sorted(glob.glob(os.path.join(STAND_WURZEL, ziel, "stand_*", "stand.json")))
    if not s: return None, "kein eingefrorener Stand gefunden"
    st = os.path.dirname(s[-1])
    return sum(groesse_gib(os.path.join(st, x)) for x in ("repo", "daten", "aussen")), st


def laufende_befehle():
    if os.environ.get("VORAB_PS"):
        try: return open(os.environ["VORAB_PS"]).read()
        except OSError: return ""
    try: return subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired): return ""


def beleg_texte():
    """Belege, die einen Kurzketten-Lauf vor dem Loeschen schuetzen. 09.12.2026 (Nutzer: nachts nicht fragen): frueher zaehlte JEDE Namens-Erwaehnung in
    befunde_status.json und UEBERGABE.md als Bezug -> alle alten Laeufe geschuetzt, nichts loeschbar, Kette wartete nachts auf 'Ja'. Jetzt: nur Befunde mit
    Status offen/in_arbeit (der Beleg wird noch gebraucht); erledigte/widerlegte/geduldete und die Uebergabe (nur Erzaehlung, juengste 3 sind eh geschuetzt) nicht."""
    ref = os.environ.get("VORAB_REF")
    if ref:
        out = {}
        for d in ref.split(":"):
            try: out[d] = open(d, errors="replace").read()
            except OSError: pass
        return out
    f = os.environ.get("VORAB_BEFUNDE", os.path.join(R0, "tools", "befunde_status.json"))
    try:
        bf = json.load(open(f))
        offen = [b for b in bf.get("befunde", []) if b.get("status") in ("offen", "in_arbeit")]
        return dict({f: json.dumps(offen, ensure_ascii=False)}, **bezug_texte())
    except (OSError, ValueError, AttributeError):
        try: return dict({f: open(f, errors="replace").read()}, **bezug_texte())      # unlesbar -> vorsichtig: ganze Datei als Bezug
        except OSError: return bezug_texte()


def bezug_texte():
    """09.12.2026 WER161: Laeufe, aus denen ein eingefrorener Bezug stammt (modelle/<obj>/bestand/finder_bezug.json 'quelle'/'lauf', bestenliste.json
    'quelle'), sind Bezug einer offenen Messung -> geschuetzt. Umgebung VORAB_BESTAND (glob der bestand-Ordner, Tests)."""
    out = {}
    for d in glob.glob(os.environ.get("VORAB_BESTAND", os.path.join(R0, "modelle", "*", "bestand"))):
        for n, felder in (("finder_bezug.json", lambda J: [J.get("quelle"), J.get("lauf")]),
                          ("bestenliste.json", lambda J: [r.get("quelle") for r in J.get("referenzen") or []])):
            p = os.path.join(d, n)
            if not os.path.exists(p): continue
            try: out[os.path.join(os.path.basename(os.path.dirname(d)), n)] = " ".join(str(x) for x in felder(json.load(open(p))) if x)
            except (OSError, ValueError, AttributeError): out[p] = open(p, errors="replace").read()     # unlesbar -> vorsichtig
    return out


def erwaehnt(name, text):
    """Lauf kurz_JJJJMMTT_HHMMSS in einem Belegtext genannt? Voller Name ODER Kurzform 'HHMMSS' / 'JJJJMMTT_HHMMSS' als eigenes Zahlwort (09.12.2026 WER161:
    Befunde nennen Laeufe als 'Bestand 211125', '011134/024352', 'kurz_* 125459/134837' - der Schutz suchte nur den vollen Namen, raeumen loeschte
    kurz_20261208_211125 und kurz_20261209_024352 eines in_arbeit-Befunds). Vorsichtig: gleiche Uhrzeit an einem anderen Tag ist mitgeschuetzt."""
    if name in text: return True
    m = re.fullmatch(r"kurz_\d{8}_(\d{6})", name)
    return bool(m) and re.search(r"(?<![0-9A-Za-z])" + m.group(1) + r"(?![0-9A-Za-z])", text) is not None


def kandidaten(ziel, behalten=2):
    """-> Liste dict(name, pfad, gb, schutz) aelteste zuerst. schutz: '' = frei loeschbar (nach Ja), sonst Grund."""
    w = os.path.join(KK_WURZEL, ziel)
    laeufe = sorted(d for d in glob.glob(os.path.join(w, "kurz_*")) if os.path.isdir(d) and not os.path.islink(d))
    ps = laufende_befehle(); belege = beleg_texte(); out = []
    for i, d in enumerate(laeufe):
        n = os.path.basename(d); schutz = ""
        if i >= len(laeufe) - behalten: schutz = f"juengste {behalten}"
        elif n in ps: schutz = "in laufendem Befehl"
        else:
            b = [k if k.endswith(("finder_bezug.json", "bestenliste.json")) else os.path.basename(k) for k, v in belege.items() if erwaehnt(n, v)]
            if b: schutz = "Beleg in " + ", ".join(b)
        out.append(dict(name=n, pfad=d, gb=round(groesse_gib(d), 2), schutz=schutz))
    return out


def buchung_text(ram_mb, gpu_mb):
    """Nur Hinweis: RAM verfuegbar abzueglich Buchungen, GPU-Buchungen. job_start.sh WARTET bei Knappheit (kein Abbruch) - hier nur sichtbar machen."""
    bo = os.environ.get("VORAB_BUCHUNG", DATEN)
    def summe(f):
        s = 0
        try:
            for z in open(os.path.join(bo, f)):
                t = z.split()
                if len(t) >= 2 and t[1].isdigit(): s += int(t[1])
        except OSError: pass
        return s
    try:
        mem = {z.split(":")[0]: int(z.split()[1]) // 1024 for z in open("/proc/meminfo") if z.split(":")[0] in ("MemAvailable", "MemTotal")}
    except OSError: mem = {}
    rb, gb = summe(".ram_buchung"), summe(".gpu_buchung")
    z = f"RAM verfuegbar {mem.get('MemAvailable', 0)} MiB, gebucht {rb} MiB; GPU gebucht {gb} MiB (Grenze 7000)"
    warten = []
    if ram_mb and mem and ram_mb > mem.get("MemAvailable", 0): warten.append(f"RAM {ram_mb} MiB > verfuegbar")
    if gpu_mb and gb + gpu_mb > 7000: warten.append(f"GPU {gb}+{gpu_mb} MiB > 7000")
    return z + (" | job_start wird WARTEN: " + "; ".join(warten) if warten else " | Buchung passt")


def frage_notieren(schluessel, titel, zeilen):
    """Ein Eintrag je Schluessel und Tag in nachtfragen.md (fuer den Morgen). -> True neu, False schon notiert."""
    tag = time.strftime("%Y-%m-%d"); marke = f"<!-- frage:{schluessel}:{tag} -->"
    try: alt = open(NACHTFRAGEN).read()
    except OSError: alt = ""
    if marke in alt: return False
    os.makedirs(os.path.dirname(NACHTFRAGEN) or ".", exist_ok=True)
    with open(NACHTFRAGEN, "a") as f:
        if not alt: f.write("# Nachtfragen - Entscheidungen fuer den Morgen (nachts NICHT fragen, Memory feedback-nachts-nicht-fragen)\n\n")
        f.write(f"## {time.strftime('%d.%m. %H:%M')} {titel}\n{marke}\n" + "\n".join(zeilen) + "\n\n")
    return True


def _loeschbar(pfad):
    """Pfad-Pruefung vor jeder Loeschung. -> '' = ok, sonst Grund der Verweigerung. Strikt: genau KK_WURZEL/<obj>/kurz_JJJJMMTT_HHMMSS."""
    if os.path.islink(pfad): return "Symlink"
    if not os.path.isdir(pfad): return "kein Ordner"
    wurzel = os.path.realpath(KK_WURZEL)
    ap = os.path.abspath(pfad); obj = os.path.dirname(ap)
    if os.path.dirname(obj) != os.path.abspath(KK_WURZEL): return "Pfad nicht <Wurzel>/<obj>/kurz_*"
    if os.path.islink(obj) or os.path.islink(KK_WURZEL): return "Symlink im Pfad"
    if os.path.realpath(obj) != os.path.join(wurzel, os.path.basename(obj)) or os.path.realpath(ap) != os.path.join(os.path.realpath(obj), os.path.basename(ap)): return "Symlink im Pfad"
    if not re.fullmatch(r"kurz_\d{8}_\d{6}", os.path.basename(ap)): return "Name passt nicht kurz_JJJJMMTT_HHMMSS"
    if not os.path.isdir(os.path.join(ap, "repo")): return "kein Unterordner repo"
    if os.path.basename(ap) in laufende_befehle(): return "in laufendem Befehl"
    return ""


def _log_loeschung(pfad, gb, grund):
    os.makedirs(os.path.dirname(AUFGERAEUMT_LOG) or ".", exist_ok=True)
    with open(AUFGERAEUMT_LOG, "a") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{pfad}\t{gb:.2f} GB\t{grund}\n")


def _loesche(pfad, gb, grund):
    """Einzige Stelle, die loescht. Erst Log (Spur auch bei Abbruch), dann Ordner."""
    _log_loeschung(pfad, gb, grund); shutil.rmtree(pfad)


def raeumen(pfad, bedarf, reserve, ziel, name, behalten=3):
    """Loescht Kandidaten ohne Bezug (aelteste zuerst) nur soweit, bis frei >= Bedarf + Reserve. -> rc 0 reicht / 6 reicht nicht."""
    base = frei_gib(pfad); noetig = bedarf + reserve; freed = 0.0
    def frei(): return base + freed if os.environ.get("VORAB_FREI_GB") else frei_gib(pfad)
    if frei() >= noetig: print(f"RAEUMEN nicht noetig: frei {frei():.1f} GB >= {noetig:.1f} GB"); return 0
    grund = f"Platz fuer Job {name or '?'}: frei {frei():.1f} GB < Bedarf {bedarf:.1f} + Reserve {reserve:g} GB, ohne Bezug, nicht unter den juengsten {behalten}"
    for k in kandidaten(ziel, behalten):
        if frei() >= noetig: break
        if k["schutz"]: continue
        v = _loeschbar(k["pfad"])
        if v: print(f"RAEUMEN verweigert {k['name']}: {v}"); continue
        try: _loesche(k["pfad"], k["gb"], grund)
        except OSError as e: print(f"RAEUMEN FEHLER {k['name']}: {e}"); continue
        freed += k["gb"]; print(f"RAEUMEN geloescht {k['name']} {k['gb']:.1f} GB (Log {AUFGERAEUMT_LOG})")
    ok = frei() >= noetig
    print(f"RAEUMEN {'reicht' if ok else 'reicht NICHT'}: frei {frei():.1f} GB, noetig {noetig:.1f} GB, freigegeben {freed:.1f} GB")
    return 0 if ok else 6


def platz_pruefen(pfad, bedarf, reserve, ziel, name, notieren, behalten, vorrat=3):
    frei = frei_gib(pfad); noetig = bedarf + reserve
    if frei >= noetig:
        print(f"VORAB frei: Platz {frei:.1f} GB >= {bedarf:.1f} GB Bedarf + {reserve:g} GB Reserve ({pfad})"); return 0
    fehlt = noetig - frei
    print(f"VORAB VERWEIGERT Platz: {pfad} frei {frei:.1f} GB < {bedarf:.1f} GB Bedarf + {reserve:g} GB Reserve (fehlen {fehlt:.1f} GB) - Job {name or '?'} NICHT gestartet")
    K = kandidaten(ziel, behalten) if ziel else []
    frei_k = [k for k in K if not k["schutz"]]; beleg_k = [k for k in K if k["schutz"].startswith("Beleg")]
    z = [f"- Anlass: Job `{name or '?'}` braucht {bedarf:.1f} GB + {reserve:g} GB Reserve auf `{pfad}`, frei {frei:.1f} GB, fehlen {fehlt:.1f} GB.",
         "- Bis zur Entscheidung: Arbeit ohne Platzbedarf waehlen (Agenten/Workflows im Worktree, Pod), nicht warten."]
    ziel_gb = fehlt + bedarf * max(vorrat - 1, 0)       # Vorrat: sonst verweigert schon die UEBERNAECHSTE Kurzkette wieder (je Lauf bleiben ~5,7 GB liegen)
    s = 0.0; wahl = []
    for k in frei_k:
        if s >= ziel_gb: break
        s += k["gb"]; wahl.append(k)
    if frei_k:
        z.append(f"- Kandidaten OHNE Bezug (aelteste zuerst, {sum(k['gb'] for k in frei_k):.1f} GB):")
        z += [f"  - {k['name']} {k['gb']:.1f} GB" for k in frei_k]
    if beleg_k:
        z.append(f"- Laeufe mit BELEG-Bezug (nur nach Pruefung, {sum(k['gb'] for k in beleg_k):.1f} GB): " + ", ".join(f"{k['name']} {k['gb']:.1f} GB ({k['schutz']})" for k in beleg_k))
    gesch = [k for k in K if k["schutz"] and not k["schutz"].startswith("Beleg")]
    if gesch: z.append("- geschuetzt: " + ", ".join(f"{k['name']} ({k['schutz']})" for k in gesch))
    if wahl and s >= fehlt:
        z.append(f"- Vorschlag ({s:.1f} GB = Platz fuer {int((s - fehlt) // bedarf) + 1 if bedarf > 0 else '?'} Kurzketten, Ziel {vorrat}): mit 'Ja, loeschen' freigeben, dann: `rm -r "
                 + " ".join(k["pfad"] for k in wahl) + "`")
    else:
        z.append(f"- Kandidaten ohne Bezug reichen NICHT ({s:.1f} GB < {fehlt:.1f} GB): Belegordner pruefen, Reserve-Regel ({reserve:g} GB auf der grossen Datenplatte) oder Auslagern entscheiden.")
    for l in z: print(l)
    if notieren:
        neu = frage_notieren(f"platz:{pfad}", f"Platz fuer {name or 'Job'} ({pfad})", z)
        print(f"NACHTFRAGE {'notiert' if neu else 'schon notiert'}: {NACHTFRAGEN}")
    return 6


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modus", choices=["pruefen", "kandidaten", "raeumen"])
    ap.add_argument("--art", choices=["kurzkette", "allgemein"], default="allgemein")
    ap.add_argument("--ziel", default="schwabentor-1122"); ap.add_argument("--name", default="")
    ap.add_argument("--pfad"); ap.add_argument("--bedarf_gb", type=float)
    ap.add_argument("--reserve_gb", type=float, default=float(os.environ.get("RCPARK_TEILBAU_RESERVE_GB", "15")))
    ap.add_argument("--behalten", type=int, default=2, help="raeumen behaelt mindestens 3"); ap.add_argument("--notieren", action="store_true")
    ap.add_argument("--vorrat", type=int, default=3, help="Vorschlag schafft Platz fuer so viele Laeufe (Nacht ohne erneute Verweigerung)")
    ap.add_argument("--ram_mb", type=int, default=0); ap.add_argument("--gpu_mb", type=int, default=0)
    a = ap.parse_args(argv)
    if a.modus == "kandidaten":
        for k in kandidaten(a.ziel, a.behalten): print(f"{k['name']} {k['gb']:.2f} GB {k['schutz'] or 'ohne Bezug'}")
        return 0
    if a.modus == "raeumen" and a.art != "kurzkette": print("raeumen nur mit --art kurzkette"); return 2
    if a.art == "kurzkette":
        pfad = a.pfad or os.path.join(KK_WURZEL, a.ziel)
        if a.bedarf_gb is None:
            b, st = kurzkette_bedarf_gib(a.ziel)
            if b is None: print(f"VORAB: Bedarf unbekannt ({st}) - kurzkette.py verweigert selbst; kein Vorab-Urteil"); return 0
            print(f"VORAB Bedarf Kurzkette: {b:.1f} GB (Stand {st})"); a.bedarf_gb = b
    else:
        if not a.pfad or a.bedarf_gb is None: print("pruefen --art allgemein braucht --pfad und --bedarf_gb"); return 2
        pfad = a.pfad
    if a.modus == "raeumen": return raeumen(pfad, a.bedarf_gb, a.reserve_gb, a.ziel, a.name, max(a.behalten, 3))
    print("VORAB Buchung: " + buchung_text(a.ram_mb, a.gpu_mb))
    return platz_pruefen(pfad, a.bedarf_gb, a.reserve_gb, a.ziel if a.art == "kurzkette" else None, a.name, a.notieren, a.behalten, a.vorrat)


if __name__ == "__main__":
    sys.exit(main())
