#!/usr/bin/env python3
"""kontext_uebergabe.py - Stop-Hook (Nutzerwunsch 13.12.2026): ab 60 % Kontextfuellung EINMAL je Sitzung auffordern, /uebergabe auszufuehren.
WARUM: Auto-Kompaktierung verliert Details (Zahlen, Pfade, Entscheidungen); die Uebergabe-Datei haelt sie fest.
WIE: Der Hook bekommt per stdin JSON mit transcript_path + session_id. Kontextgroesse = input + cache_read + cache_creation Tokens der LETZTEN
Assistenten-Antwort im Transcript (ANNAHME: das entspricht dem belegten Kontext). Fenstergroesse: Umgebungsvariable KONTEXT_FENSTER (Tokens),
Standard 1000000 (diese Sitzung hat bereits 330000 Tokens belegt, also mindestens 1M-Fenster; bei kleinerem Modell KONTEXT_FENSTER setzen). Schwelle: KONTEXT_SCHWELLE (Standard 0.60).
Ein Hook kann KEINEN Skill selbst starten; er blockiert das Beenden einmal (exit 2) und sagt Claude, was zu tun ist - wie die anderen Stop-Hooks.
Marker je Sitzung: /tmp/kontext_uebergabe_<session>.flag (danach schweigt er, sonst Endlosschleife). Test: --pruefen <transcript.jsonl>.
Einbau (nur der Nutzer, settings.json -> hooks.Stop): {"type":"command","command":"python3 -I /home/oem/git/rc-park/.claude/hooks/kontext_uebergabe.py"}
"""
import os, sys, json

FENSTER = int(os.environ.get("KONTEXT_FENSTER", "1000000"))
SCHWELLE = float(os.environ.get("KONTEXT_SCHWELLE", "0.60"))


def kontext_tokens(pfad):
    letzte = 0
    with open(pfad, encoding="utf-8", errors="replace") as f:
        for zeile in f:
            if '"usage"' not in zeile:
                continue
            try:
                d = json.loads(zeile)
            except ValueError:
                continue
            m = d.get("message") if isinstance(d, dict) else None
            u = m.get("usage") if isinstance(m, dict) else None
            if not isinstance(u, dict) or m.get("role") != "assistant":
                continue
            n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            if n:
                letzte = n
    return letzte


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--pruefen":
        n = kontext_tokens(sys.argv[2])
        print(f"Kontext {n} Tokens = {100 * n / FENSTER:.0f} % von {FENSTER} (Schwelle {SCHWELLE:.0%})")
        return 0
    try:
        eing = json.load(sys.stdin)
    except ValueError:
        return 0
    pfad = eing.get("transcript_path")
    if not pfad or not os.path.exists(pfad) or eing.get("stop_hook_active"):
        return 0
    marker = f"/tmp/kontext_uebergabe_{eing.get('session_id', 'x')}.flag"
    if os.path.exists(marker):
        return 0
    n = kontext_tokens(pfad)
    if n < SCHWELLE * FENSTER:
        return 0
    open(marker, "w").write(str(n))
    sys.stderr.write(f"KONTEXT-UEBERGABE: Kontext bei {100 * n / FENSTER:.0f} % (Schwelle {SCHWELLE:.0%}). Fuehre jetzt Skill /uebergabe beenden aus "
                     "(.claude/UEBERGABE.md neu schreiben, committen, pushen), dann arbeite normal weiter. Das kommt nur einmal je Sitzung.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
