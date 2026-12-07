#!/usr/bin/env python3
"""ausgabe_sandbox.py - BEFEHL MIT UEBERLAGERTEN AUSGABEORDNERN (07.12.2026, Laufzeit Kurzkette: bauplan_uhren_variante 236-376 s auf dem kritischen Pfad).

WARUM: Messbauten (z. B. tools/uhr_variante.py: Generatorlauf mit UHR_VARIANTE=vektor) schreiben ueber dieselben festen Pfade wie der echte Bau - Datei-Spur
des Laufs 07.12. (stufen_spur.jsonl): bauen_mit_bauplan schreibt 63 Dateien (STL, elemente.json, audit/fenster_bau|nicht_gebaut|quellen_veto.json, relief/*),
der Vektor-Messbau GENAU dieselben 63. Danach musste der Stand mit einem dritten Generatorlauf (~1,5 min) neu gebaut werden - und der ist nicht einmal per
Konstruktion gleich, weil der Generator elemente.json/nicht_gebaut/quellen_veto VOR dem Ueberschreiben liest (lesen_vor_schreiben).
WIE: der Befehl laeuft in einem eigenen Mount-Namensraum (unshare -rm, ohne root) mit overlayfs (userxattr) UEBER den genannten Ordnern: er sieht die echten
Dateien, alles was er schreibt/loescht/umbenennt landet in <arbeit>/oben_<i>; die echten Ordner bleiben unberuehrt (kein Sichern/Zurueckschreiben, kein
Neubau). Was ausserhalb der Ordner liegt (Temp, GPU-Slots, Sperren), schreibt er wie sonst. Verfuegbar ab Kernel 5.11; sonst rc der Pruefung != 0 -> Aufrufer
nimmt den alten Weg (laut melden). Abschalten: RCPARK_OHNE_SANDBOX=1.
API: verfuegbar() -> bool; aufraeumen(arbeit); lauf(cmd, ordner, arbeit, cwd=None, env=None) -> (rc, ausgabe_text); datei(arbeit, ordner, pfad) -> Pfad der geschriebenen Fassung
     in der Sandbox oder None (nicht geschrieben/geloescht); geschrieben(arbeit, ordner) -> {echter_pfad: 'W'|'D'}.
Verwandt/Vorlaeufer: tools/kette_probe_ns.sh (unshare -rm, Kopien ueber echte Pfade gebunden - ganze Kette), tools/bau_cache.py + tools/datei_spur.py
(strace-Spur, Ausgaben zurueckschreiben), tools/stufen_spur_cache.py. Test: tools/test_ausgabe_sandbox.py, tools/test_uhr_variante.py Teil 10. Nur Standardbibliothek.
CLI: ausgabe_sandbox.py pruefen   (rc 0 = verfuegbar)
"""
import os, sys, stat, shlex, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

_VERFUEGBAR = None


def _skript(ordner, arbeit):
    """bash-Rumpf: je Ordner overlay mounten (lower = echter Ordner, upper/work in arbeit), dann den Befehl ("$@") ausfuehren."""
    z = []
    for i, d in enumerate(ordner):
        if any(c in d for c in ",:\n"): raise ValueError(f"Ordnerpfad mit , oder : kann nicht ueberlagert werden: {d}")
        o, w = os.path.join(arbeit, f"oben_{i}"), os.path.join(arbeit, f"werk_{i}")
        z.append(f"mount -t overlay overlay -o {shlex.quote(f'lowerdir={d},upperdir={o},workdir={w},userxattr')} {shlex.quote(d)} || exit 97")
    z.append('exec "$@"')
    return "\n".join(z)


def _vorbereiten(ordner, arbeit):
    ordner = [os.path.realpath(d) for d in ordner]
    if len(set(ordner)) != len(ordner): raise ValueError(f"Ordner doppelt: {ordner}")
    for a in ordner:
        for b in ordner:
            if a != b and b.startswith(a + os.sep): raise ValueError(f"verschachtelte Ordner nicht erlaubt: {a} / {b}")
    os.makedirs(arbeit, exist_ok=True)
    for i in range(len(ordner)):
        for n in (f"oben_{i}", f"werk_{i}"): os.makedirs(os.path.join(arbeit, n), exist_ok=True)
    return ordner


def lauf(cmd, ordner, arbeit, cwd=None, env=None, timeout=None):
    """cmd (Liste) mit ueberlagerten Ordnern ausfuehren. Rueckgabe (rc, stdout+stderr). rc 97 = Sandbox liess sich nicht aufbauen."""
    ordner = _vorbereiten(ordner, arbeit)
    open(os.path.join(arbeit, "ordner.txt"), "w").write("\n".join(ordner) + "\n")
    r = subprocess.run(["unshare", "-rm", "bash", "-c", _skript(ordner, arbeit), "sandbox"] + list(cmd), cwd=cwd, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return r.returncode, r.stdout


def verfuegbar():
    """Einmal je Prozess: klappt unshare -rm + overlayfs (userxattr) mit Schreiben, Loeschen, Umbenennen, ohne den echten Ordner zu aendern?"""
    global _VERFUEGBAR
    if os.environ.get("RCPARK_OHNE_SANDBOX") == "1": return False
    if _VERFUEGBAR is not None: return _VERFUEGBAR
    t = None
    try:
        try:
            from pfade import temp_ordner; t = temp_ordner("sandbox_probe_")
        except Exception: t = tempfile.mkdtemp(prefix="sandbox_probe_")
        d = os.path.join(t, "echt"); os.makedirs(d)
        open(os.path.join(d, "a"), "w").write("alt"); open(os.path.join(d, "b"), "w").write("b")
        rc, _ = lauf(["bash", "-c", f"echo neu > {d}/a.teil && mv {d}/a.teil {d}/a && rm {d}/b && cat {d}/a"], [d], os.path.join(t, "arbeit"), timeout=30)
        _VERFUEGBAR = (rc == 0 and open(os.path.join(d, "a")).read() == "alt" and os.path.exists(os.path.join(d, "b"))
                       and geschrieben(os.path.join(t, "arbeit"), [d]) == {os.path.join(os.path.realpath(d), "a"): "W", os.path.join(os.path.realpath(d), "b"): "D"})
    except Exception as e:
        print(f"AUSGABE-SANDBOX NICHT VERFUEGBAR: {e}"); _VERFUEGBAR = False
    finally:
        if t: aufraeumen(t)
    return _VERFUEGBAR


def aufraeumen(arbeit):
    """Arbeitsordner loeschen (overlayfs legt werk_<i>/work mit Modus 000 an - vorher Rechte zurueck)."""
    if os.path.isdir(arbeit):
        subprocess.run(["chmod", "-R", "u+rwx", arbeit], stderr=subprocess.DEVNULL); subprocess.run(["rm", "-rf", arbeit])


def _oben(arbeit, ordner, pfad):
    p = os.path.realpath(os.path.dirname(pfad)); p = os.path.join(p, os.path.basename(pfad))
    for i, d in enumerate(os.path.realpath(x) for x in ordner):
        if p == d or p.startswith(d + os.sep): return os.path.join(arbeit, f"oben_{i}", os.path.relpath(p, d))
    return None


def _whiteout(p):
    try: s = os.lstat(p)
    except OSError: return False
    return stat.S_ISCHR(s.st_mode) and s.st_rdev == 0


def datei(arbeit, ordner, pfad):
    """Pfad der in der Sandbox geschriebenen Fassung von pfad, oder None (nicht geschrieben, geloescht oder ausserhalb der Ordner)."""
    o = _oben(arbeit, ordner, pfad)
    return o if o and os.path.isfile(o) and not _whiteout(o) else None


def geschrieben(arbeit, ordner):
    """{echter_pfad: 'W' (geschrieben/neu) | 'D' (geloescht)} - alles, was der Befehl in den Ordnern geaendert haette (Verzeichnisse selbst nicht)."""
    erg = {}
    for i, d in enumerate(os.path.realpath(x) for x in ordner):
        o = os.path.join(arbeit, f"oben_{i}")
        for w, dn, fn in os.walk(o):
            for n in fn + [x for x in dn if _whiteout(os.path.join(w, x))]:
                q = os.path.join(w, n); erg[os.path.join(d, os.path.relpath(q, o))] = "D" if _whiteout(q) else "W"
    return erg


if __name__ == "__main__":
    if sys.argv[1:2] == ["pruefen"]:
        ok = verfuegbar(); print("AUSGABE-SANDBOX " + ("verfuegbar" if ok else "NICHT verfuegbar")); sys.exit(0 if ok else 3)
    print(__doc__); sys.exit(2)
