#!/usr/bin/env python3
"""bau_cache.py - BAU NUR NEU, WENN SICH EINE EINGABE GEAENDERT HAT (28.11.2026, Nutzer: Laufzeit der Gesamtkette deutlich senken).
Schalter RCPARK_BAU_CACHE=1 (Standard AUS, bis Phase 2 am echten Lauf Treffer + gleiches STL belegt). Aufruf nur aus tools/bauen_abnehmen.sh anstelle von
'eval "$GEN"'; Pruefstand, Tore, Abnahme, kette_beleg (STL frisch) und gesamtkette bau_wirkung laufen danach UNVERAENDERT (keine Sollwerte, kein Tor faellt weg).

WARUM (Messung Laeufe kette-schwabentor-integ-1128a..d, Logs /media/oem/scan/rc-park_daten/job_logs/): 12 Bauten = 28,9 min. a/b/c starteten nach Abbruch
neu und bauten 'bauen' + 'bauen_mit_fotodach' je dreimal (6 Bauten, ~1140 s), d setzte fort. Bei unveraenderten Eingaben ist jeder Wiederholbau derselbe Stand.
WIE: der erste Bau laeuft unter tools/datei_spur.py (strace -f): JEDE Datei, die der Generator (samt Importen, Kindprozessen, C-Bibliotheken) liest, prueft
oder vergeblich sucht, kommt mit Inhalt-Hash (gelesen), Groesse+mtime (nur stat), 'fehlt' (gesucht, nicht da) bzw. Namensliste (gelistetes Verzeichnis) in einen
Eintrag; dazu Befehl + Umgebung (ohne fluechtige Variablen, UMGEBUNG_FLUECHTIG). Alle geschriebenen Dateien (STL, elemente.json, ...) kommen als Inhalt
(blobs/<sha1>) in den Eintrag. Naechster Bau: stimmt ALLES ueberein -> Ausgaben zurueckschreiben (atomar, neue mtime), Generator nicht starten. Sonst neu (Grund
wird gemeldet). Damit sind objekt.json, masstabelle, Bauplaene (audit/*.json), Relief, Generator-Code und jede tools-Bibliothek automatisch im Schluessel -
auch was keiner von Hand aufzaehlen wuerde. Kein Eintrag, wenn: rc != 0, Generator liest eine Datei, die er danach selbst ueberschreibt (Stand nicht
wiederholbar), strace fehlt oder laeuft schon aussen (RCPARK_SPUR_AKTIV) - dann einfach bauen wie bisher.
Ablage: RCPARK_BAU_CACHE_DIR (Standard /media/oem/scan/rc-park_tmp/bau_cache)/<ziel>_<sha(ROOT)[:8]>/{eintraege/*.json, blobs/}; je Ziel hoechstens
MAX_EINTRAEGE, gesamt hoechstens MAX_MB; kein Speichern unter MIN_FREI_GB frei (Platzregel CLAUDE.md, scan knapp).
Verwandt/Vorlaeufer: tools/datei_spur.py (Spur), tools/bau_wirkung.py (R1-R4 nach jedem Bau, bleibt aktiv), tools/kette_beleg.py stl (STL frisch),
tools/code_stand.py (Code-Stand fein - hier ersetzt durch den Inhalt-Hash jeder gelesenen Datei), tools/ketten_probe.py (Probelauf).
Test: tools/test_bau_cache.py. Nur Standardbibliothek.
CLI: bau_cache.py bauen <ziel> "<generator-befehl>"   (cwd = Repo-Wurzel; rc = rc des Generators bzw. 0 bei Treffer)
     bau_cache.py zeigen <ziel>
"""
import os, re, sys, json, time, shutil, hashlib, subprocess, tempfile

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
sys.path.insert(0, T)
import datei_spur as DS

SCHALTER = "RCPARK_BAU_CACHE"
MAX_EINTRAEGE = 8             # je Ziel (Kette: bauen, fotodach, fassaden, fenster, bauplan, wolkenkoerper, hoehen, korrektur)
MAX_MB = 3000                 # alle Ziele zusammen (STL Schwabentor ~60 MB je Stand)
MIN_FREI_GB = 15              # wie Mindestplatz interne SSD (Memory feedback-interne-ssd-nur-noetiges)
# Umgebung: ALLE Variablen gehen in den Schluessel ausser diesen (Kennungen des Jobs/Terminals; aendern den Bau nicht). Unbekannte fluechtige Variable = nur ein Fehltreffer.
# Bibliotheken/Interpreter (System, venvs): Groesse+mtime statt Inhalt-Hash (Neuinstallation aendert beides; spart je Pruefung das Lesen von ~100-300 MB .so)
STAT_STATT_HASH = ("/usr/", "/lib/", "/lib64/", "/bin/", "/etc/", "/opt/", os.path.expanduser("~/.venvs/"), os.path.expanduser("~/.local/lib/"), "/media/oem/scan/venv-")
UMGEBUNG_FLUECHTIG = re.compile(r"^(RCPARK_JOB|MEMORY_PRESSURE_\w+|RCPARK_RAM_MB|RCPARK_GPU_MB|RCPARK_SPUR_AKTIV|RCPARK_KETTE_LOG|JOB_\w+|INVOCATION_ID|JOURNAL_STREAM|SYSTEMD_\w+|MANAGERPID|"
                                r"PWD|OLDPWD|SHLVL|_|TERM\w*|COLORTERM|SSH_\w+|DISPLAY|WAYLAND_\w+|XDG_\w+|DBUS_\w+|LS_COLORS|COLUMNS|LINES|WINDOWID|TMUX\w*|STY|"
                                r"CLAUDE\w*|OTEL_\w+|GPG_\w+|DESKTOP_\w+|SESSION_MANAGER|XAUTHORITY|GNOME_\w+|VTE_\w+|MAIL|HISTFILE|PS1|PROMPT_COMMAND|_BA_INNEN|MIT|T_BAU)$")


def an(env=None): return (os.environ if env is None else env).get(SCHALTER) == "1"


def ablage(ziel, env=None):
    env = os.environ if env is None else env
    b = env.get("RCPARK_BAU_CACHE_DIR") or "/media/oem/scan/rc-park_tmp/bau_cache"
    return os.path.join(b, f"{ziel}_{hashlib.sha1(ROOT.encode()).hexdigest()[:8]}")


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def _stat(p):
    try: s = os.stat(p)
    except OSError: return None
    return ["d"] if os.path.isdir(p) else [s.st_size, s.st_mtime_ns]


def _liste(p, aus=()):
    """Namensliste eines gelisteten Ordners ohne die eigenen Ausgaben des Eintrags (die stehen beim Speichern schon drin, beim Pruefen evtl. geloescht)."""
    ohne = {os.path.basename(q) for q in aus if os.path.dirname(q) == p}
    try: return hashlib.sha1("\n".join(sorted(n for n in os.listdir(p) if n not in ohne)).encode("utf-8", "surrogateescape")).hexdigest()
    except OSError: return None


UMGEBUNG_FREITEXT = re.compile(r"^RCPARK_KURZKETTE_NOTAUS$")      # 07.12.2026: Begruendungstext, steuert keine Rechnung


def umgebung(env):
    """Schluessel-Umgebung ohne fluechtige Variablen. 07.12.2026 (main1207b -> main1207c 0 Treffer, 2. Fall nach MEMORY_PRESSURE_WATCH 05.12.): KLASSE
    'Wert enthaelt den Jobnamen' generisch raus (RCPARK_VRAM_PROFIL=.../vram_profil_<job>.jsonl), statt Variablen einzeln nachzutragen; dazu Freitext."""
    job = env.get("RCPARK_JOB") or ""
    return {k: v for k, v in sorted(env.items())
            if not UMGEBUNG_FLUECHTIG.match(k) and not UMGEBUNG_FREITEXT.match(k) and not (len(job) >= 6 and job in v)}


def schluessel(gen, env):
    return hashlib.sha1(json.dumps([gen, umgebung(env)], sort_keys=True).encode("utf-8", "surrogateescape")).hexdigest()


def abweichung(E):
    """None = alle Eingaben wie beim Eintrag, sonst Grund (erste Abweichung)."""
    for p, s in E["eingaben"].items():
        if not os.path.isfile(p): return f"Eingabe fehlt: {p}"
        if os.path.getsize(p) != s[0]: return f"Eingabe geaendert (Groesse): {p}"
        if _sha(p) != s[1]: return f"Eingabe geaendert (Inhalt): {p}"
    for p, s in E["nur_stat"].items():
        if _stat(p) != s: return f"Datei/Ordner geaendert (stat): {p}"
    for p in E["fehlend"]:
        if os.path.lexists(p): return f"neu vorhanden (vorher gesucht, fehlte): {p}"
    for p, h in E["gelistet"].items():
        if _liste(p, E["ausgaben"]) != h: return f"Verzeichnisinhalt geaendert: {p}"
    return None


def _eintraege(ab):
    d = os.path.join(ab, "eintraege")
    if not os.path.isdir(d): return []
    L = []
    for n in os.listdir(d):
        if n.endswith(".json"):
            try: L.append(json.load(open(os.path.join(d, n))))
            except Exception: pass
    return sorted(L, key=lambda e: -e.get("zeit", 0))


def suchen(ziel, gen, env):
    """-> (Eintrag | None, Gruende je geprueftem Eintrag)."""
    k = schluessel(gen, env); gr = []
    for E in _eintraege(ablage(ziel, env)):
        if E.get("schluessel") != k: gr.append(f"{E['id']}: anderer Befehl/Umgebung"); continue
        a = abweichung(E)
        if a is None: return E, gr
        gr.append(f"{E['id']}: {a}")
    return None, gr


def wiederherstellen(E, ab):
    """Ausgaben des Eintrags an ihren Ort (atomar per os.replace, neue mtime), geloeschte Dateien entfernen."""
    for p, s in E["ausgaben"].items():
        if s == "d": os.makedirs(p, exist_ok=True); continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".bau_cache_", dir=os.path.dirname(p)); os.close(fd)
        shutil.copyfile(os.path.join(ab, "blobs", s), tmp); os.replace(tmp, p)
        if "rechte" in E and p in E["rechte"]: os.chmod(p, E["rechte"][p])
    for p in E["geloescht"]:
        if os.path.isfile(p) or os.path.islink(p): os.remove(p)


def _frei_gb(p):
    try: st = os.statvfs(p); return st.f_bavail * st.f_frsize / 2**30
    except OSError: return 0.0


def _aufraeumen(ab):
    E = _eintraege(ab)
    for e in E[MAX_EINTRAEGE:]:
        try: os.remove(os.path.join(ab, "eintraege", e["id"] + ".json"))
        except OSError: pass
    basis = os.path.dirname(ab); alle = []
    for z in (os.listdir(basis) if os.path.isdir(basis) else []):
        alle += [(e, os.path.join(basis, z)) for e in _eintraege(os.path.join(basis, z))]
    alle.sort(key=lambda x: -x[0].get("zeit", 0)); mb = 0.0; behalten = set()
    for e, a in alle:
        mb += e.get("mb", 0)
        if mb > MAX_MB and (e, a) != alle[0]:
            try: os.remove(os.path.join(a, "eintraege", e["id"] + ".json"))
            except OSError: pass
        else: behalten |= {(a, s) for s in e["ausgaben"].values() if s != "d"}
    for z in (os.listdir(basis) if os.path.isdir(basis) else []):
        bd = os.path.join(basis, z, "blobs")
        for b in (os.listdir(bd) if os.path.isdir(bd) else []):
            if (os.path.join(basis, z), b) not in behalten:
                try: os.remove(os.path.join(bd, b))
                except OSError: pass


def speichern(ziel, gen, env, Z, t0):
    """Zusammenfassung der Spur -> Eintrag. -> (id | None, Grund)."""
    if Z is None: return None, "keine Spur (strace fehlt oder aeussere Spur aktiv)"
    if Z["lesen_vor_schreiben"]: return None, f"Generator liest und ueberschreibt dieselbe Datei ({Z['lesen_vor_schreiben'][0]}) - Stand nicht wiederholbar"
    ab = ablage(ziel, env); os.makedirs(os.path.join(ab, "blobs"), exist_ok=True); os.makedirs(os.path.join(ab, "eintraege"), exist_ok=True)
    if _frei_gb(ab) < MIN_FREI_GB: return None, f"unter {MIN_FREI_GB} GB frei auf {ab} - nicht gespeichert"
    ein = {}; nst = list(Z["nur_stat"])
    for p in Z["eingaben"]:
        if not os.path.isfile(p): continue                                    # z. B. ausgefuehrtes Verzeichnis-Programm
        if p.startswith(STAT_STATT_HASH): nst.append(p); continue
        if os.path.getmtime(p) >= t0: return None, f"Eingabe {p} waehrend des Baus geaendert (fremder Schreiber?) - nicht gespeichert"
        ein[p] = [os.path.getsize(p), _sha(p)]
    aus, rechte, mb = {}, {}, 0.0
    for p in Z["ausgaben"]:
        if os.path.isdir(p): aus[p] = "d"; continue
        if not os.path.isfile(p): continue
        s = _sha(p); ziel_b = os.path.join(ab, "blobs", s)
        if not os.path.exists(ziel_b): shutil.copyfile(p, ziel_b + ".tmp"); os.replace(ziel_b + ".tmp", ziel_b)
        aus[p] = s; rechte[p] = os.stat(p).st_mode & 0o7777; mb += os.path.getsize(p) / 2**20
    E = dict(id=time.strftime("%Y%m%d_%H%M%S") + "_" + os.urandom(4).hex(), zeit=time.time(), ziel=ziel, gen=gen, schluessel=schluessel(gen, env),
             eingaben=ein, nur_stat={p: _stat(p) for p in nst if _stat(p) is not None}, fehlend=[p for p in Z["fehlend"] if not os.path.lexists(p)],
             gelistet={p: _liste(p, aus) for p in Z["gelistet"] if _liste(p, aus) is not None}, ausgaben=aus, rechte=rechte, geloescht=Z["geloescht"], mb=round(mb, 1),
             bau_s=round(time.time() - t0, 1))
    pj = os.path.join(ab, "eintraege", E["id"] + ".json"); json.dump(E, open(pj + ".tmp", "w")); os.replace(pj + ".tmp", pj)
    _aufraeumen(ab)
    return E["id"], f"{len(ein)} Eingaben, {len(E['nur_stat'])} stat, {len(E['fehlend'])} fehlend, {len(E['gelistet'])} Listen, {len(aus)} Ausgaben ({E['mb']} MB)"


def bauen(ziel, gen, env=None, cwd=None):
    """-> rc. Treffer: Ausgaben zurueck, rc 0. Sonst Generator (bash -c gen) unter Spur, Eintrag bei rc 0."""
    env = dict(os.environ if env is None else env); cwd = cwd or ROOT
    if not an(env):
        return subprocess.run(["bash", "-c", gen], cwd=cwd, env=env).returncode
    t_s = time.time(); E, gr = suchen(ziel, gen, env)
    if E is not None:
        wiederherstellen(E, ablage(ziel, env))
        print(f"BAU-CACHE: TREFFER {E['id']} - {len(E['eingaben'])} gelesene Eingaben, {len(E['nur_stat'])} stat, {len(E['fehlend'])} fehlende unveraendert; "
              f"{len(E['ausgaben'])} Ausgaben zurueckgeschrieben in {time.time() - t_s:.1f} s (Bau damals {E.get('bau_s')} s); Generator NICHT neu gerechnet", flush=True)
        return 0
    print(f"BAU-CACHE: neu bauen ({'; '.join(gr[:3]) if gr else 'kein Eintrag'}; Pruefung {time.time() - t_s:.1f} s)", flush=True)
    t0 = time.time(); rc, Z = DS.lauf(["bash", "-c", gen], cwd=cwd, env=env, ohne=(ablage(ziel, env),))
    if rc != 0: print(f"BAU-CACHE: Generator rc {rc} - kein Eintrag", flush=True); return rc
    i, g = speichern(ziel, gen, env, Z, t0)
    print(f"BAU-CACHE: {'Eintrag ' + i if i else 'KEIN Eintrag'} ({g})", flush=True)
    return rc


def main(a):
    if len(a) == 3 and a[0] == "bauen": return bauen(a[1], a[2])
    if len(a) == 2 and a[0] == "zeigen":
        for E in _eintraege(ablage(a[1])):
            print(E["id"], f"{len(E['eingaben'])} Eingaben, {len(E['ausgaben'])} Ausgaben, {E['mb']} MB, Bau {E.get('bau_s')} s:", abweichung(E) or "PASST (Treffer)")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
