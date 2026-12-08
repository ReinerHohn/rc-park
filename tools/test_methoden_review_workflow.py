#!/usr/bin/env python3
"""test_methoden_review_workflow.py - Struktur + Syntax des Workflows .claude/workflows/methoden-review.js (08.12.2026; der Workflow wird hier NICHT
ausgefuehrt). Prueft: Pruefer-Liste (GEBIETE) enthaelt 'messpruefer' (ruft tools/methoden_messpruefer.py, Datei existiert) und 'endpunkt' (ein Foto durch alle
Stufen); Skeptiker-Schema verlangt zahlen_geprueft und der Auftrag nennt DREI Zahlen an der Rohdatei; Synthese nennt den Messpruefer zuerst und bekommt
'messung'. Syntax: node --check, falls node da ist, sonst eigene Klammer-/String-Bilanz (Strings, Template-Literale mit ${}, Kommentare).
rc 0 gruen, 1 FEHLER-Zeilen. Rote Probe: der Test laeuft zusaetzlich gegen eine Fassung ohne messpruefer und muss dort rot sein."""
import os, re, sys, shutil, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = os.path.join(ROOT, ".claude", "workflows", "methoden-review.js")


def js_bilanz(s):
    """-> None wenn Klammern/Strings/Template-Literale aufgehen, sonst Fehlertext. Kein voller Parser (Regex-Literale werden nicht erkannt)."""
    st = []; i = 0; n = len(s); paar = {")": "(", "]": "[", "}": "{"}
    while i < n:
        c = s[i]; oben = st[-1] if st else None
        if oben == "`":
            if c == "\\": i += 2; continue
            if c == "`": st.pop()
            elif c == "$" and i + 1 < n and s[i + 1] == "{": st.append("${"); i += 1
            i += 1; continue
        if c in "\"'":
            j = i + 1
            while j < n and s[j] != c:
                if s[j] == "\\": j += 1
                if s[j] == "\n": return f"String ohne Ende ab Zeichen {i}"
                j += 1
            i = j + 1; continue
        if s.startswith("//", i): i = s.find("\n", i); i = n if i < 0 else i; continue
        if s.startswith("/*", i): i = s.find("*/", i) + 2; continue
        if c == "`": st.append("`")
        elif c in "([{": st.append(c)
        elif c in ")]}":
            if c == "}" and oben == "${": st.pop()
            elif not st or st[-1] != paar[c]: return f"Klammer {c} ohne Partner bei Zeichen {i} (Stapel {st[-3:]})"
            else: st.pop()
        i += 1
    return f"offen am Ende: {st[-3:]}" if st else None


def fehler(text, pfad=WF):
    F = []
    node = shutil.which("node")
    if node:
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as t:
            t.write("async function __wf(args, agent, parallel, phase, log) {\n" + re.sub(r"^export ", "", text, flags=re.M) + "\n}\n"); tp = t.name
        k = subprocess.run([node, "--check", tp], capture_output=True, text=True); os.unlink(tp)
        if k.returncode: F.append(f"node --check: {k.stderr.strip()[:200]}")
    b = js_bilanz(text)
    if b: F.append(f"Syntax-Bilanz: {b}")
    g = re.search(r"const GEBIETE = \[(.*?)\n\]", text, re.S)
    keys = re.findall(r"\{ key: '(\w+)'", g.group(1)) if g else []
    if "messpruefer" not in keys: F.append(f"Pruefer-Liste ohne 'messpruefer' (keys {keys})")
    if "endpunkt" not in keys: F.append("Pruefer-Liste ohne 'endpunkt' (ein Foto durch alle Stufen)")
    m = re.search(r"const MESS = `([^`]*)`", text)
    if not m or "tools/methoden_messpruefer.py" not in m.group(1): F.append("MESS ruft tools/methoden_messpruefer.py nicht auf")
    elif not os.path.isfile(os.path.join(ROOT, "tools", "methoden_messpruefer.py")): F.append("tools/methoden_messpruefer.py fehlt")
    if not re.search(r"required: \[[^\]]*'zahlen_geprueft'", text): F.append("Skeptiker-Schema verlangt zahlen_geprueft nicht")
    if "DREI Zahlen" not in text: F.append("Skeptiker-Auftrag ohne 'DREI Zahlen ... an der Rohdatei'")
    if "ZUERST der Messpruefer-Befund" not in text or "MESSPRUEFER:\\n${JSON.stringify(messung)}" not in text: F.append("Synthese nennt Messpruefer nicht zuerst / bekommt messung nicht")
    if re.search(r"\b(publish|git push|git commit)\b", text): F.append("Workflow darf nichts committen/pushen")
    return F


def main():
    text = open(WF).read(); F = fehler(text)
    # rote Probe: ohne messpruefer-Eintrag muss der Test rot sein
    ohne = re.sub(r"  \{ key: 'messpruefer'.*?\n", "", text, count=1)
    if not any("messpruefer" in f for f in fehler(ohne)): F.append("rote Probe: Fassung ohne messpruefer wurde nicht rot")
    if js_bilanz(text.replace("const VOR = {", "const VOR = {{", 1)) is None: F.append("rote Probe: Syntax-Bilanz erkennt eine Extra-Klammer nicht")
    for f in F: print("FEHLER", f)
    print(f"test_methoden_review_workflow: {len(F)} Fehler (node {'ja' if shutil.which('node') else 'fehlt - eigene Bilanz'})")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
