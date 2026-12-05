#!/usr/bin/env bash
# worktrees_aufraeumen.sh - gemergte, SAUBERE, nicht gesperrte git-Worktrees entfernen (ohne --force; Zweige bleiben).
# Nutzer 05.12.2026: "merk dir doch mal, dass du die gemergten Worktrees aufraeumst. Zum 1000. Mal bleiben wir da jetzt wieder haengen."
# (vorher am selben Tag "Ja" zur Freigabe). Laeuft automatisch vor der Doku-Pruefung in tools/schnelltest.sh,
# damit weder Schleife noch Agenten noch Hauptsitzung je wieder an "Worktrees: N gemergt+sauber (aufraeumbar)" haengen.
# Nie: --force, unsaubere Worktrees, gesperrte (laufende Agenten), der Haupt-Worktree. Ausgabe: je entferntem eine Zeile.
R0=$(git -C "$(dirname "$0")/.." worktree list --porcelain | awk '/^worktree /{print $2; exit}')
git -C "$R0" worktree prune
git -C "$R0" worktree list --porcelain | awk '
  /^worktree /{w=$2; b=""; l=0} /^branch /{b=$2} /^locked/{l=1}
  /^$/{ if (w!="" && b!="" && !l) print w" "b; w="" }
  END{ if (w!="" && b!="" && !l) print w" "b }' | while read -r w b; do
  [ "$w" = "$R0" ] && continue
  b=${b#refs/heads/}
  git -C "$R0" merge-base --is-ancestor "$b" main 2>/dev/null || continue
  [ -z "$(git -C "$w" status --porcelain 2>/dev/null)" ] || continue
  # 05.12.: frischer Agenten-Worktree (noch ohne eigenen Commit) ist "gemergt+sauber" - wurde beim ersten Lauf versehentlich entfernt.
  # Schutz: ein Prozess arbeitet darin (cwd) ODER der Worktree ist juenger als 6 h -> stehen lassen.
  for p in /proc/[0-9]*/cwd; do case "$(readlink "$p" 2>/dev/null)" in "$w"|"$w"/*) continue 2;; esac; done
  [ -n "$(find "$w" -maxdepth 0 -mmin -360 2>/dev/null)" ] && continue
  gd=$(git -C "$w" rev-parse --git-dir 2>/dev/null); [ -n "$gd" ] && [ -n "$(find "$gd" -maxdepth 1 -name HEAD -mmin -360 2>/dev/null)" ] && continue
  git -C "$R0" worktree remove "$w" 2>/dev/null && echo "worktree entfernt (gemergt+sauber): $w ($b)"
done
exit 0
