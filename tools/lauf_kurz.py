#!/usr/bin/env python3
"""Kurzfassung eines Kurzketten-Laufs (spart Tokens beim Auswerten, 11.12.2026).
Aufruf: python3 -I tools/lauf_kurz.py <kurz_ordner>   -> ~15 Zeilen: Urteil, Bauweise, Rot, Rueckschritte, Bilder.
Nur Lesen, keine GPU. Ersetzt das Lesen von urteil.md/kurzkette.log von Hand (Skill lauf-auswerten Schritt 2).
Verwandt: tools/kurzkette.py (erzeugt urteil.json/kurzkette_ergebnis.json), tools/kette_urteil.py (urteil.md), tools/flecken_rangliste.py (Top 5 FLECK-Zeilen, 12.12.2026), Skill lauf-auswerten."""
import json, os, re, sys

def kuerzen(s, n=220): s = " ".join(str(s).split()); return s if len(s) <= n else s[:n - 1] + "…"

def main(ordner):
    e = json.load(open(os.path.join(ordner, "kurzkette_ergebnis.json")))
    print(f"LAUF {os.path.basename(ordner.rstrip('/'))}: rc {e.get('kette_rc')}, {e.get('dauer_min')} min, Commit {str(e.get('commit'))[:9]}, gruen={e.get('gruen')}")
    u = os.path.join(ordner, "urteil.md")
    if os.path.exists(u):
        t = open(u).read().splitlines()
        print("URTEIL:", kuerzen(t[2] if len(t) > 2 else t[0], 380))
        k = [l for l in t if re.match(r"- (NEU|SCHLECHTER|RUECKSCHRITT)", l)]
        for l in k[:8]: print("  NEU SCHLECHTER:", kuerzen(l, 200))
        n = [l for l in t if l.startswith("- ") and "UNVERGLEICHBAR" in "".join(t) and "Messgeraet gewechselt" in l]
        if n: print(f"  MESSGERAET GEWECHSELT in {len(n)} Regionen -> nur gepaart pruefbar")
    b = e.get("bauweise")
    if isinstance(b, dict): print("BAUWEISE:", kuerzen({k: b[k] for k in b if k in ("x", "N", "stand", "N_stand", "neu", "N_neu")}, 200))
    for r in (e.get("rot") or [])[:12]: print("  ROT:", kuerzen(r, 200))
    print(f"  (rot gesamt {len(e.get('rot') or [])}, Warnungen {len(e.get('warnung') or [])})")
    a = os.path.join(ordner, "repo", "modelle")
    for root, _, fs in os.walk(a):
        if root.endswith("audit"):
            for f in ("neben_details.jpg", "seiten.jpg"):
                if f in fs: print("BILD:", os.path.join(root, f))
            fr = os.path.join(root, "flecken_rangliste.json")                   # 12.12.2026: Top 5 der Fleck-Rangliste (tools/flecken_rangliste.py)
            if os.path.exists(fr):
                try:
                    for g in (json.load(open(fr)).get("gruppen") or [])[:5]:
                        u = g.get("urteil") or {}
                        print(f"  FLECK #{g.get('rang')} {g.get('seite')} z {g['band'][0]:.1f}-{g['band'][1]:.1f}: K {g.get('K')} <- "
                              + kuerzen(f"{g.get('ursache')}" + (f" | {u.get('text')}" if u else ""), 150))
                except (ValueError, KeyError, TypeError, IndexError) as ex: print(f"  FLECKEN-RANGLISTE UNLESBAR: {fr} ({ex!r})")
            break

if __name__ == "__main__":
    main(sys.argv[1])
