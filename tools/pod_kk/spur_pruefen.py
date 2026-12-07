#!/usr/bin/env python3
"""spur_pruefen.py - Datei-Spur (strace) einer Pod-Kurzkette auswerten (tools/pod_kurzkette.sh, 07.12.2026). Nur Standardbibliothek.
WARUM: Auf dem Pod liegen fuer nicht hochgeladene Dateien nur ATTRAPPEN (Groesse + mtime fuer Fingerabdruecke/Verzeichnislisten, Inhalt leer) und manches
fehlt ganz. Liest eine Stufe eine Attrappe, rechnet sie still mit Nullen -> ROT. Oeffnet sie eine Datei, die es nicht gibt (ENOENT), ist das entweder
normal (optionale Datei) oder eine Luecke im Hochladen -> Liste; lokal prueft pod_kurzkette.sh, welche davon LOKAL existieren (= Luecke, WARNUNG).
Spur: strace -f --seccomp-bpf -y -e trace=open,openat,creat,execve -o <spur> (je Zeile: pid syscall(...) = fd</aufgeloester/pfad> bzw. = -1 ENOENT).
Aufruf: spur_pruefen.py <spur> --attrappen A --aus J   -> J = {attrappe_gelesen:[...], enoent:[...], oeffnungen:n}; rc 0, 6 = Attrappe gelesen, 3 Aufruf.
"""
import os, re, sys, json, argparse

Z = re.compile(r'^(\d+)\s+(open|openat|creat|execve)\((.*)$')
WIEDER = re.compile(r'^(\d+)\s+<\.\.\. (open|openat|creat|execve) resumed>(.*)$')
PFAD = re.compile(r'"((?:[^"\\]|\\.)*)"')
FD = re.compile(r'=\s+(\d+)<(.*)>\s*$')
FEHL = re.compile(r'=\s+-1\s+(E[A-Z]+)')
WURZELN = ("/media/oem/", "/home/oem/")


def lesend(sys_, fl):
    """fl = Text nach dem Pfad-Argument (Flags bis zur Klammer)."""
    if sys_ in ("creat", "execve"): return sys_ == "execve"
    fl = fl.split(")")[0]
    if "O_WRONLY" in fl: return False
    if "O_RDWR" in fl and "O_TRUNC" in fl: return False
    return "O_DIRECTORY" not in fl


def auswerten(spur, attrappen):
    A = set()
    for p in open(attrappen):
        p = p.strip()
        if p: A.add(p); A.add(os.path.realpath(p))
    gel, eno, n, offen = {}, set(), 0, {}
    for z in open(spur, errors="replace"):
        m = Z.match(z)
        if m:
            pid, sc, rest = m.groups()
            if "<unfinished ...>" in rest: offen[pid] = (sc, rest); continue
        else:
            w = WIEDER.match(z)
            if not w or w.group(1) not in offen: continue
            pid = w.group(1); sc, rest0 = offen.pop(pid); rest = rest0.replace("<unfinished ...>", "") + w.group(3)
        n += 1
        pm = PFAD.search(rest); p = pm.group(1) if pm else ""
        f = FD.search(rest)
        if f:
            ziel = f.group(2)
            if (ziel in A or p in A) and lesend(sc, rest[pm.end():] if pm else rest): gel.setdefault(ziel, sc)
            continue
        e = FEHL.search(rest)
        if e and e.group(1) == "ENOENT" and p.startswith(WURZELN): eno.add(p)
        elif sc == "execve" and e and p.startswith(WURZELN): eno.add(p)
    return dict(oeffnungen=n, attrappe_gelesen=sorted(gel), enoent=sorted(eno))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("spur"); ap.add_argument("--attrappen", required=True); ap.add_argument("--aus", required=True)
    a = ap.parse_args(argv)
    R = auswerten(a.spur, a.attrappen); json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"SPUR: {R['oeffnungen']} Oeffnungen, ATTRAPPE GELESEN {len(R['attrappe_gelesen'])}, ENOENT unter /media/oem,/home/oem {len(R['enoent'])}")
    for p in R["attrappe_gelesen"][:20]: print(f"  ATTRAPPE GELESEN: {p}")
    return 6 if R["attrappe_gelesen"] else 0


if __name__ == "__main__":
    sys.exit(main())
