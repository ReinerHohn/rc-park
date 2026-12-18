#!/usr/bin/env python3
"""bauteil_bestand_waechter.py - BESTANDS-WAECHTER BAUTEILZAHL: je Familie und Wand Zahl und Lage der GEBAUTEN Bauteile gegen den besten Stand (29.11.2026).

Anlass (Kettenlauf schwabentor-1122 1129b, Nutzerbefund am Bild): an der Nordwand (f00, +x) fehlte das LINKE Rundbogen-Nischenfenster, das 1129a gebaut hatte.
Kein Tor wurde rot: das Bestand-Tor (tools/bestand_tor.py) gab fuer fenster_f00 'kein Urteil' ('0 gemeinsame Fotos < 3 (Zone fehlt im neuen Modell)') - und
dieselbe Meldung stand schon in 1129a, als beide Fenster da waren. Die Zonen-F1 kann ein FEHLENDES Bauteil also nicht von einer Messluecke unterscheiden.
Fehlerklassen: (a) Bauteil, das im Vorlauf belegt gebaut wurde, verschwindet im Folgelauf ohne Meldung; (b) Tor urteilt nicht ueber ein fehlendes Bauteil.
Methode: die Bauplan-Listen der Kette (was GEBAUT wurde, nicht was erkannt wurde) je Familie und Fassade:
  fenster  audit/fenster_bau.json   <fid>.fenster[]  (u0,u1,z0,z1)      nische  dieselben Eintraege, Schluessel 'nische'
  oeffnung audit/oeffnungen_auto.json <fid>.oeffnungen[] mit gebaut=true, 'kasten'   vorbau  audit/vorbauten_auto.json fassaden[].gruppen[]
Zuordnung Bestand -> neu ueber KASTEN-UEBERLAPPUNG je Familie+Fassade (nie ueber Namen/Reihenfolge), gierig nach groesster IoU, IoU >= IOU_MIN.
  IOU_MIN 0,39 = zwei gleich grosse Kaesten, in BEIDEN Achsen um 25 % der Groesse verschoben: (0,75^2)/(2 - 0,75^2) = 0,39 (25 % = SUCH in
  tools/nischen_fenster.py: so ungenau trifft ein Erkennerkasten die Kante; Fenster 0,53 m in 0,69 m gibt 0,77).
ROT (rc 5): Bestandsbauteil ohne Partner -> 'BAUTEIL fenster f00 (Nord, u -1.93, z 24.23, 0.69 x 1.52 m) fehlt gegenueber Bestand'.
  Fehlt im neuen Stand die ganze Liste (Datei fehlt/kaputt), obwohl der Bestand Bauteile dieser Familie hat: alle rot ('NICHT GEMESSEN').
Neue Bauteile (kein Bestandspartner) = Bericht 'neu', nicht rot.
Bestand: modelle/<objekt>/bestand/bauteile.json - schreibt tools/bestand_tor.py beim Anlegen/Fortschreiben mit (gleicher Stand wie bestand.json);
  '--anlegen_aus <audit-ordner>' legt ihn aus einem eingefrorenen guten Stand an (z. B. stand_*/repo/modelle/<objekt>/audit), nur auf Ansage.
Verwandt: tools/bestand_tor.py (Zonen-F1; 'kein Urteil' + fehlendes Bauteil hier -> RUECKSCHRITT dort), tools/zonen_namen_pruefen.py (Zuordnung ueber Kasten).
Aufruf:  bauteil_bestand_waechter.py modelle/<objekt>/objekt.json [--audit DIR] [--bestand bauteile.json] [--anlegen_aus AUDIT-DIR] [--aus bericht.json]
rc: 0 = alle Bestandsbauteile da, 2 = kein Bestand (kein Urteil), 5 = Bauteil fehlt (ROT), 1 = Absturz.
Test: tools/test_bauteil_bestand_waechter.py.
"""
import sys, os, json, argparse, time

IOU_MIN = 0.39
RC_ROT = 5
PHANTOM_ABSTAND = 1.0 # gestrichenes Phantom 'wieder da', wenn die Mitte eines neuen Bauteils naeher als 1 x Diagonale des gestrichenen Kastens liegt (Beleg: f03 u 4,17
                      # gestrichen z 19,57-19,75, kurz_20261216_170815 z 19,74-19,90 = derselbe Stein, dz 0,16 bei Diagonale 0,36; IoU 0,04 haette ihn verpasst)
HALB = 0.5            # 'Abfall unter die Haelfte' = Rueckschritt (gleiche Regel wie das Eingangs-Tor in bestand_tor.bestand_diff, anteil=0.5)
RELIEF_MIN_M2 = 0.1   # kleinster belegter Relief-Abfall, der zaehlt (ANNAHME: Groessenordnung der kleinsten gebauten Oeffnung 0,32 x 0,18 m = 0,06 m2, aufgerundet)
QUELLEN = ("fenster_bau.json", "oeffnungen_auto.json", "vorbauten_auto.json", "linien_auto.json", "elemente.json")


def _kasten(e, k=("u0", "u1", "z0", "z1")):
    try: return [round(float(e[x]), 3) for x in k]
    except (KeyError, TypeError, ValueError): return None


def seite_name(n, konv):
    """Fassadennormale (x, y) -> Seitenname aus objekt.json 'seiten_konvention' ({'+x': 'Nord', ...}); ohne Konvention die Achse ('+x')."""
    if not n or len(n) < 2: return "?"
    ax = 0 if abs(n[0]) >= abs(n[1]) else 1; s = ("+" if n[ax] >= 0 else "-") + "xy"[ax]
    return (konv or {}).get(s, s)


def bauteile_lesen(audit, konv=None):
    """-> (liste, quellen_ok). liste = [dict(familie, fassade, seite, u0, u1, z0, z1)], quellen_ok = {datei: True/False (fehlt/kaputt)}."""
    L, ok = [], {}
    def lade(n):
        try: J = json.load(open(os.path.join(audit, n))); ok[n] = True; return J
        except (OSError, ValueError): ok[n] = False; return None
    def dazu(fam, fid, n, k, quelle):
        if k and k[1] > k[0] and k[3] > k[2]: L.append(dict(familie=fam, fassade=fid, seite=seite_name(n, konv), u0=k[0], u1=k[1], z0=k[2], z1=k[3], quelle=quelle))
    J = lade("fenster_bau.json")
    for fid, F in (J or {}).items():
        if not isinstance(F, dict): continue
        for q in F.get("fenster") or []:
            dazu("fenster", fid, F.get("n"), _kasten(q), "fenster_bau.json")
            if isinstance(q.get("nische"), dict): dazu("nische", fid, F.get("n"), _kasten(q["nische"]), "fenster_bau.json")
    J = lade("oeffnungen_auto.json")
    for fid, F in (J or {}).items():
        if not isinstance(F, dict): continue
        for o in F.get("oeffnungen") or []:
            if o.get("gebaut") and isinstance(o.get("kasten"), list) and len(o["kasten"]) == 4: dazu("oeffnung", fid, F.get("n"), [round(float(v), 3) for v in o["kasten"]], "oeffnungen_auto.json")
    J = lade("vorbauten_auto.json")
    for F in (J or {}).get("fassaden", []) if isinstance(J, dict) else []:
        for g in F.get("gruppen") or []: dazu("vorbau", F.get("id"), F.get("n"), _kasten(g), "vorbauten_auto.json")
    J = lade("linien_auto.json")                                           # 29.11. Linien-Bauteile (Gesims/Band/Verdachung): Lage, Ausladung, Hoehe
    for fid, F in ((J or {}).get("fassaden") or {}).items() if isinstance(J, dict) else []:
        for b in (F or {}).get("bauteile") or []:
            k = _kasten(b); n0 = len(L); dazu("linie_" + str(b.get("art") or b.get("typ")), fid, F.get("n"), k, "linien_auto.json")
            if len(L) > n0:
                L[-1].update(ausladung=b.get("ausladung"), hoehe=round(k[3] - k[2], 3))
                if b.get("uebertragen"): L[-1]["annahme"] = f"Ausladung uebertragen von {b['uebertragen']}"
        for r in (F or {}).get("balkenkoepfe") or []:                      # 07.12.2026: gebaute Balkenkoepfe je Kopf (Reihe = u-Liste), Lage + Ausladung
            try: b_, z0_, z1_ = float(r["b"]), float(r["z0"]), float(r["z1"])
            except (KeyError, TypeError, ValueError): continue
            for u_ in r.get("u") or []:
                n0 = len(L); dazu("balkenkopf", fid, F.get("n"), [round(u_ - b_ / 2, 3), round(u_ + b_ / 2, 3), round(z0_, 3), round(z1_, 3)], "linien_auto.json")
                if len(L) > n0: L[-1].update(ausladung=r.get("ausladung"))
    return L, ok


def widerlegungen_lesen(audit):
    """07.12.2026 (Kurzkette int-1206c: widerlegte 'Loecher' an den Konsolen als 'fehlt gegenueber Bestand' rot): Widerlegungsbelege dieses Laufs ->
    [(fassade, kasten-dict, grund)]. Quelle: linien_auto.json fassaden.<fid>.fenster_widerlegt (Loch mit nur ANGENOMMENER Tiefe, an dessen Stelle ein
    Mehrfoto-belegter Vorsprung gemessen ist - Parallaxe oder Umriss, Grund nennt Messung und Streuung)."""
    try: J = json.load(open(os.path.join(audit, "linien_auto.json")))
    except (OSError, ValueError): return []
    W = []
    for fid, F in ((J or {}).get("fassaden") or {}).items() if isinstance(J, dict) else []:
        for f in (F or {}).get("fenster_widerlegt") or []:
            if all(k in f for k in ("u0", "u1", "z0", "z1")): W.append((fid, f, str(f.get("grund") or "")))
    return W


ERSETZT_ANTEIL = 0.5     # Ueberlappung (Schnitt / kleinere Flaeche), ab der ein neues Bauteil 'an der Stelle' des Bestandsbauteils steht (Auftrag 07.12.2026: >= 50 %)


def _ueberlapp(a, b):
    i = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])) * max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
    return i / max(min((a["u1"] - a["u0"]) * (a["z1"] - a["z0"]), (b["u1"] - b["u0"]) * (b["z1"] - b["z0"])), 1e-9)


def ersetzt_durch(b, neu, widerlegt, iou_min=IOU_MIN):
    """Fehlendes Bestandsbauteil b ist ERSETZT, wenn (1) ein Widerlegungsbeleg dieses Laufs genau dieses Bauteil trifft (gleiche Fassade, IoU >= iou_min) und
    (2) an seiner Stelle ein neues Bauteil ANDERER Familie steht (Ueberlappung >= ERSETZT_ANTEIL). -> (neues Bauteil, grund) oder None. Ohne Beleg: None (bleibt ROT)."""
    bel = max(((iou(b, w), g) for fid, w, g in widerlegt if fid == b.get("fassade")), default=(0.0, ""))
    if bel[0] < iou_min: return None
    kand = sorted(((_ueberlapp(b, n), i) for i, n in enumerate(neu) if n.get("fassade") == b.get("fassade") and n.get("familie") != b.get("familie")), reverse=True)
    return (neu[kand[0][1]], bel[1]) if kand and kand[0][0] >= ERSETZT_ANTEIL else None


def verwuerfe_lesen(audit):
    """Verwurfslisten der Stufen dieses Laufs -> [(fassade, kasten-dict, grund, stufe)]: nischen_fenster.json (art 'ohne_paar' u. a. mit 'NICHT GEBAUT'/'kein Fenster'),
    schlitze_wandbild.json ('verworfen' + 'verworfen_masse_liste'). Damit nennt eine ROT-Zeile 'fehlt' den Grund des Verwurfs (knapp verfehlte Schwelle sichtbar)."""
    V = []
    try: N = json.load(open(os.path.join(audit, "nischen_fenster.json")))
    except (OSError, ValueError): N = {}
    for fid, L in (N or {}).items():
        for r in L if isinstance(L, list) else []:
            za = r.get("zone_aussen"); u = str(r.get("urteil") or "")
            if za and len(za) == 4 and (u.startswith(("NICHT GEBAUT", "kein Fenster", "nische_geschwister:")) or "Fenster ohne Nische" in u):
                V.append((fid, dict(u0=za[0], u1=za[1], z0=za[2], z1=za[3]), u, "nischen_fenster"))
    try: S = json.load(open(os.path.join(audit, "schlitze_wandbild.json")))
    except (OSError, ValueError): S = {}
    for fid, F in (S or {}).items():
        for x in ((F or {}).get("verworfen") or []) + ((F or {}).get("verworfen_masse_liste") or []) if isinstance(F, dict) else []:
            if all(k in x for k in ("u0", "u1", "z0", "z1")): V.append((fid, x, str(x.get("grund", "")), "schlitze_wandbild"))
    try: T = json.load(open(os.path.join(audit, "fenster_tiefe_tor.json")))     # 07.12.2026 TOR122: Stufe, die ein Fenster aus der Bauliste nimmt (Eingang fenster_auto_roh.json)
    except (OSError, ValueError): T = {}
    for fid, L in (T or {}).items():
        for r in L if isinstance(L, list) else []:
            k = r.get("kasten")
            if str(r.get("urteil") or "").startswith("VERWORFEN") and isinstance(k, list) and len(k) == 4:
                V.append((fid, dict(u0=k[0], u1=k[1], z0=k[2], z1=k[3]), str(r["urteil"]), "fenster_tiefe_tor"))
    return V


def verwurf_zu(b, V, vorlauf=()):
    """Verwuerfe dieses Laufs, deren Kasten das fehlende Bestandsbauteil b ueberlappt (IoU >= IOU_MIN) -> ' [verworfen in <stufe>: <grund>]' oder ''.
    TOR122 (main1207b): die naechstgelegene Stufe ist nicht die Verlust-Stufe - schlitze_wandbild verwarf den Kasten auch im Vorlauf, ohne dass das Fenster fehlte.
    Mit `vorlauf` (Verwuerfe des Vorlaufs, gleiche Form): Stufen, die denselben Ort schon im Vorlauf verwarfen, sind NICHT ursaechlich -> nur als 'auch im Vorlauf' genannt;
    genannt wird die Stufe, die NEU verwirft (sonst Hinweis 'schon im Vorlauf, Ursache offen')."""
    def treffer(Q): return sorted(((iou(b, x), st, g) for fid, x, g, st in Q if fid == b.get("fassade") and iou(b, x) >= IOU_MIN), reverse=True)    # gleiche Zuordnungsregel wie Bestand->neu
    T = treffer(V)
    if not T: return ""
    if not vorlauf:                                       # ohne Vorlauf-Wissen alle verwerfenden Stufen nennen (nie nur die naechstgelegene als Ursache)
        je = {}
        for _, st, g in T: je.setdefault(st, g)
        return " [verworfen in " + "; ".join(f"{st}: {g[:100]}" for st, g in je.items()) + (" - Verlust-Stufe ohne Vorlauf (--vorlauf) nicht eindeutig]" if len(je) > 1 else "]")
    alt = {st for _, st, _ in treffer(vorlauf)}
    neu = [t for t in T if t[1] not in alt]; frueher = [t for t in T if t[1] in alt]
    if not neu: return f" [Verwurf nur in {', '.join(sorted(alt))}, schon im Vorlauf ohne Verlust - Verlust-Stufe nicht erkannt]"
    return f" [verworfen in {neu[0][1]}: {neu[0][2][:140]}" + (f"; auch im Vorlauf: {', '.join(sorted({t[1] for t in frueher}))}" if frueher else "") + "]"


def relief_lesen(od):
    """elemente.json (Objektordner) -> {wand: {element-schluessel: m2 'Tiefensprung belegt'}} - die aus Fotokanten belegte Relief-Flaeche je Wand und Relief-Art."""
    import re
    try: E = json.load(open(os.path.join(od, "elemente.json")))
    except (OSError, ValueError): return None
    R = {}
    for e in E if isinstance(E, list) else []:
        t = str(e.get("element", "")); m = re.match(r"^(.*?): .*?([0-9.]+) m2 Tiefensprung belegt", t); w = re.search(r"\b(w\d\d)", t)
        if m and w:
            try: R.setdefault(w.group(1), {})[m.group(1)] = float(m.group(2))
            except ValueError: pass
    return R


def relief_vergleichen(alt, neu):
    """-> Zeilen ROT: je Relief-Art (in beiden Staenden) und je Wand (Summe) Abfall unter HALB x Bestand UND um >= RELIEF_MIN_M2."""
    rot = []
    if not alt: return rot
    neu = neu or {}
    for w, A in sorted(alt.items()):
        Nw = neu.get(w) or {}
        paare = [(k, A[k], Nw[k]) for k in sorted(A) if k in Nw] + [(f"Summe {w}", sum(A.values()), sum(Nw.values()))]
        for k, a, n in paare:
            if n < HALB * a and a - n >= RELIEF_MIN_M2: rot.append(f"RELIEF {w} '{k}' Tiefensprung belegt {a:.2f} -> {n:.2f} m2 (unter die Haelfte) gegenueber Bestand")
    return rot


MATERIAL_FOTOS_MIN = 3   # Materialzone gilt als belegt ab Hauptfoto + 2 einigen Gegenfotos (steine_aus_foto BESTAETIGT_STRENG + 1)


def material_lesen(audit):
    """audit/fassaden_kette.json -> {wand: {quader, steinzone, fotostein}}: Materialzone (Stein/Putz) je Wand, wie die Fassaden-Kette sie entschieden hat
    (quader = Quader-Tor; steinzone = Steinzonen-Tor [z0, z1] oder None; fotostein = Fotostufe 5c [z0, z1] oder None). 29.11.2026: Nord w00/w02 kippten
    1129a -> 1129b zwischen Stein und Putz, weil die Entscheidung an EINEM Foto hing."""
    try: FK = json.load(open(os.path.join(audit, "fassaden_kette.json")))
    except (OSError, ValueError): return None
    M = {}
    for w in FK.get("waende", []) if isinstance(FK, dict) else []:
        sz, ff = w.get("steinzone"), w.get("foto_feld")
        M[w.get("name")] = dict(quader=w.get("quader"), steinzone=list(sz) if sz else None, fotostein=[ff[2], ff[3]] if ff else None,
                                steinzone_fotos=w.get("steinzone_fotos"), fotostein_fotos=w.get("foto_feld_fotos"))
    return M


def material_vergleichen(alt, neu, hinweise=None):
    """-> Zeilen ROT: Wechsel Stein <-> Putz je Wand gegenueber Bestand (Quader-Tor True <-> False, Steinzone bzw. Fotostein-Feld da <-> weg).
    Ausnahme (29.11.2026, Nord w02): war die Zone im BESTAND aus weniger als MATERIAL_FOTOS_MIN einigen Fotos belegt (alte Kette: erstes einiges Paar genuegte;
    Bestand ohne Zaehlung = so entstanden), ist ihr Wegfall kein gleichwertiger Verlust -> Zeile in `hinweise` statt ROT."""
    rot = []
    if not alt: return rot
    if neu is None: return ["MATERIAL: audit/fassaden_kette.json fehlt im neuen Stand - Materialzonen NICHT GEMESSEN"]
    for w, A in sorted(alt.items()):
        N = neu.get(w)
        if N is None: rot.append(f"MATERIAL {w}: Wand fehlt im neuen Stand"); continue
        if isinstance(A.get("quader"), bool) and isinstance(N.get("quader"), bool) and A["quader"] != N["quader"]:
            rot.append(f"MATERIAL {w}: Quader-Tor {'Stein' if A['quader'] else 'Putz'} -> {'Stein' if N['quader'] else 'Putz'} gegenueber Bestand")
        for k, wort in (("steinzone", "Steinzone"), ("fotostein", "Fotostein-Feld (Fotostufe 5c)")):
            if bool(A.get(k)) != bool(N.get(k)):
                nf = A.get(k + "_fotos")
                if A.get(k) and not N.get(k) and (nf or 0) < MATERIAL_FOTOS_MIN:
                    if hinweise is not None: hinweise.append(f"MATERIAL {w}: {wort} {A.get(k)} weg - Bestand war nur aus EINEM Paar belegt ({nf or 'ungezaehlt, alte Kette'} Fotos < {MATERIAL_FOTOS_MIN}), kein gleichwertiger Verlust")
                    continue
                rot.append(f"MATERIAL {w}: {wort} {A.get(k) or 'keine'} -> {N.get(k) or 'keine'} (Stein <-> Putz) gegenueber Bestand")
    return rot


def _linie_wert(b, n):
    """Zuordnungswert zweier Linien-Bauteile: Ueberlappung in u (Anteil der kuerzeren) x Ueberlappung in z (Anteil der niedrigeren); 0 = kein Partner
    (u-Ueberlappung < HALB oder z-Bereiche getrennt)."""
    ou = max(0.0, min(b["u1"], n["u1"]) - max(b["u0"], n["u0"])) / max(min(b["u1"] - b["u0"], n["u1"] - n["u0"]), 1e-9)
    oz = max(0.0, min(b["z1"], n["z1"]) - max(b["z0"], n["z0"])) / max(min(b["z1"] - b["z0"], n["z1"] - n["z0"]), 1e-9)
    return ou * oz if ou >= HALB and oz > 0 else 0.0


def iou(a, b):
    i = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])) * max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
    fa = (a["u1"] - a["u0"]) * (a["z1"] - a["z0"]); fb = (b["u1"] - b["u0"]) * (b["z1"] - b["z0"])
    return i / max(fa + fb - i, 1e-9)


def zeile(b, wort="fehlt gegenueber Bestand"):
    return (f"BAUTEIL {b['familie']} {b['fassade']} ({b['seite']}, u {(b['u0'] + b['u1']) / 2:+.2f}, z {(b['z0'] + b['z1']) / 2:.2f}, "
            f"{b['u1'] - b['u0']:.2f} x {b['z1'] - b['z0']:.2f} m) {wort}")


def am_ort(b, kand):
    """16.12.2026 P-W (kurz_20261216_170815: Schlitz f03 'fehlt' mit Verwurfsgrund 'fuellt zu 100 % Steinfarbe' - tatsaechlich stand er da, nur auf 0,20 statt
    0,75 m geschrumpft; das Fenster z 34,3 nur 0,33 m verschoben): 'fehlt' und 'Mass geaendert' sind verschiedene Ursachenklassen. Unzugeordnetes neues Bauteil
    GLEICHER Familie und Fassade, das das fehlende b ueberlappt -> ' [am Ort: ...]' (Flaechenanteil, Mittenversatz) oder ''. Urteil bleibt ROT (keine Schwelle gelockert)."""
    T = sorted(((iou(b, n), j) for j, n in enumerate(kand) if n.get("familie") == b.get("familie") and n.get("fassade") == b.get("fassade") and iou(b, n) > 0), reverse=True)
    if not T: return ""
    n = kand[T[0][1]]; fb = (b["u1"] - b["u0"]) * (b["z1"] - b["z0"]); fn = (n["u1"] - n["u0"]) * (n["z1"] - n["z0"])
    du = (n["u0"] + n["u1"] - b["u0"] - b["u1"]) / 2; dz = (n["z0"] + n["z1"] - b["z0"] - b["z1"]) / 2
    return (f" [am Ort steht {n['familie']} u {n['u0']:.2f}..{n['u1']:.2f} z {n['z0']:.2f}..{n['z1']:.2f} (IoU {T[0][0]:.2f} < {IOU_MIN}): Flaeche {fn / max(fb, 1e-9) * 100:.0f} % "
            f"des Bestands, Mitte du {du:+.2f} dz {dz:+.2f} m - MASS GEAENDERT, nicht verschwunden; Ursache in der Mess-Stufe suchen]")


def phantome_zurueck(gestrichen, neu, iou_min=IOU_MIN):
    """16.12.2026 P-W (kurz_20261216_170815: Fenster f03 u 4,17-4,46 z 19,74-19,90 = 'Einzelstein im Putz', vom Nutzer am 01.12. gestrichen, wieder gebaut - kein Tor
    las bestand/bauteile.json 'gestrichen'): neues Bauteil gleicher Familie/Fassade auf einem gestrichenen (IoU >= iou_min oder Mittenabstand <= PHANTOM_ABSTAND x
    Diagonale: kleine Teile wandern zwischen Laeufen um ihre eigene Groesse; nicht fuer Linien - deren Diagonale ist die Laenge) -> ROT-Zeilen."""
    out = []
    for g in gestrichen or []:
        b = (g or {}).get("bauteil") or {}
        for n in neu:
            if gestrichen_deckt(b, n, iou_min):
                dm = (((n["u0"] + n["u1"] - b["u0"] - b["u1"]) / 2) ** 2 + ((n["z0"] + n["z1"] - b["z0"] - b["z1"]) / 2) ** 2) ** 0.5
                out.append(zeile(n, f"PHANTOM WIEDER GEBAUT: deckt gestrichenes Bauteil u {b['u0']:.2f}..{b['u1']:.2f} z {b['z0']:.2f}..{b['z1']:.2f} (IoU {iou(b, n):.2f}, Mittenabstand {dm:.2f} m; "
                                    f"{str(g.get('grund', ''))[:80]}; {g.get('freigabe', '')}; Beleg {g.get('beleg', '')})")); break
    return out


def gestrichen_deckt(b, n, iou_min=IOU_MIN):
    """True, wenn Bauteil n (familie, fassade, u0..z1) auf dem gestrichenen Kasten b liegt: gleiche Familie+Fassade und IoU >= iou_min oder Mittenabstand
    <= PHANTOM_ABSTAND x Diagonale (nicht fuer Linien). EINE Zuordnung fuer Waechter (phantome_zurueck) UND Bau (fassaden_kette.fenster_gestrichen_anwenden),
    17.12.2026 P-W: die Streichung galt bisher nur im Waechter, der Bau schnitt den gestrichenen Stein f03 z 19,8 jeden Lauf wieder."""
    if not all(k in b for k in ("u0", "u1", "z0", "z1")) or not all(k in n for k in ("u0", "u1", "z0", "z1")): return False
    if n.get("familie") != b.get("familie") or n.get("fassade") != b.get("fassade"): return False
    dg = ((b["u1"] - b["u0"]) ** 2 + (b["z1"] - b["z0"]) ** 2) ** 0.5
    dm = (((n["u0"] + n["u1"] - b["u0"] - b["u1"]) / 2) ** 2 + ((n["z0"] + n["z1"] - b["z0"] - b["z1"]) / 2) ** 2) ** 0.5
    return iou(b, n) >= iou_min or (dm <= PHANTOM_ABSTAND * dg and not str(b.get("familie")).startswith("linie_"))


def vergleichen(best, neu, quellen_ok=None, iou_min=IOU_MIN, verwuerfe=(), widerlegt=(), vorlauf=(), gestrichen=()):
    """REINE Logik. best/neu = Listen aus bauteile_lesen. -> dict(fehlt=[...], passt=[(b, n, iou)], neu=[...], rot=[zeilen]).
    quellen_ok: {datei: False} = Liste im neuen Stand nicht lesbar -> deren Bestandsbauteile 'NICHT GEMESSEN' (rot)."""
    gruppen = {}
    for b in best: gruppen.setdefault((b["familie"], b["fassade"]), ([], []))[0].append(b)
    for n in neu: gruppen.setdefault((n["familie"], n["fassade"]), ([], []))[1].append(n)
    fehlt, passt, neu_ = [], [], []
    for (fam, fid), (B, N) in sorted(gruppen.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        lin = str(fam).startswith("linie_"); wert = _linie_wert if lin else iou; schw = 1e-9 if lin else iou_min
        P = sorted(((wert(b, n), i, j) for i, b in enumerate(B) for j, n in enumerate(N)), reverse=True); ib, jn = set(), set()
        for v, i, j in P:
            if v < schw: break
            if i in ib or j in jn: continue
            ib.add(i); jn.add(j); passt.append((B[i], N[j], round(v, 3)))
        fehlt += [b for i, b in enumerate(B) if i not in ib]; neu_ += [n for j, n in enumerate(N) if j not in jn]
    ersetzt = []
    for b in list(fehlt):                                                  # 07.12.2026: nachweislich widerlegtes Bauteil, an dessen Stelle ein anderes steht = ersetzt, nicht 'fehlt'
        e_ = ersetzt_durch(b, neu, widerlegt, iou_min)
        if e_: fehlt.remove(b); ersetzt.append((b, e_[0], e_[1]))
    attr = []
    for b, n, v in passt:                                                  # Linien: Ausladung/Hoehe unter die Haelfte = Rueckschritt (Lage passt, Bauteil verkuemmert)
        for k in ("ausladung", "hoehe"):
            a_, n_ = b.get(k), n.get(k)
            if isinstance(a_, (int, float)) and isinstance(n_, (int, float)) and a_ > 0 and n_ < HALB * a_:
                attr.append(zeile(b, f"{k.capitalize()} {a_:.2f} -> {n_:.2f} m (unter die Haelfte) gegenueber Bestand" + (f" [Bestand: ANNAHME {b['annahme']}]" if b.get("annahme") else "")))
    rot = [zeile(b, "NICHT GEMESSEN (Liste " + b.get("quelle", "?") + " fehlt im neuen Stand)" if (quellen_ok or {}).get(b.get("quelle")) is False else "fehlt gegenueber Bestand" + (f" [Bestand: ANNAHME {b['annahme']}]" if b.get("annahme") else "") + am_ort(b, neu_) + verwurf_zu(b, verwuerfe, vorlauf)) for b in fehlt] + attr
    rot += phantome_zurueck(gestrichen, neu, iou_min)
    return dict(fehlt=fehlt, passt=passt, neu=neu_, rot=rot, ersetzt=ersetzt,
                ersetzt_zeilen=[zeile(b, f"ersetzt durch {n['familie']} {n['fassade']} u {(n['u0'] + n['u1']) / 2:+.2f} z {n['z0']:.2f}-{n['z1']:.2f}, Beleg: {g[:200]}") for b, n, g in ersetzt])


def bestand_schreiben(pfad, audit, konv, quelle):
    L, ok = bauteile_lesen(audit, konv)
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=quelle, audit=os.path.abspath(audit), listen=ok, bauteile=L,
                   relief=relief_lesen(os.path.dirname(os.path.abspath(audit))), material=material_lesen(audit)), open(pfad, "w"), indent=1, ensure_ascii=False)
    return L


def pruefen(objekt_json, audit=None, bestand=None, vorlauf_audit=None):
    vorlauf_audit = vorlauf_audit or os.environ.get("RCPARK_VORLAUF_AUDIT")   # Kette kann den Vorlauf-Audit-Ordner so mitgeben
    """Fuer bestand_tor: -> None (kein Bestand) oder vergleichen()-Ergebnis + 'bestand'-Pfad."""
    od = os.path.dirname(os.path.abspath(objekt_json)); konv = (json.load(open(objekt_json)) or {}).get("seiten_konvention")
    bp = bestand or os.path.join(od, "bestand", "bauteile.json")
    try: BJ = json.load(open(bp))
    except (OSError, ValueError): return None
    au = audit or os.path.join(od, "audit"); neu, ok = bauteile_lesen(au, konv)
    V = vergleichen(BJ.get("bauteile") or [], neu, ok, verwuerfe=verwuerfe_lesen(au), widerlegt=widerlegungen_lesen(au), vorlauf=verwuerfe_lesen(vorlauf_audit) if vorlauf_audit else (), gestrichen=BJ.get("gestrichen") or ()); V["rot"] += relief_vergleichen(BJ.get("relief"), relief_lesen(os.path.dirname(os.path.abspath(au)))); V["hinweise"] = []; V["rot"] += material_vergleichen(BJ.get("material"), material_lesen(au), V["hinweise"]); V["bestand"] = bp; V["bestand_zeit"] = BJ.get("zeit"); return V


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--audit"); ap.add_argument("--bestand"); ap.add_argument("--aus")
    ap.add_argument("--anlegen_aus", help="Bestand-Bauteilliste aus diesem Audit-Ordner (eingefrorener guter Stand) anlegen/ueberschreiben, dann pruefen")
    ap.add_argument("--vorlauf", help="audit-Ordner des Vorlaufs: Verwuerfe, die dort schon standen, gelten nicht als Verlust-Stufe")
    ap.add_argument("--iou_min", type=float, default=IOU_MIN)
    a = ap.parse_args(argv)
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); konv = (json.load(open(op)) or {}).get("seiten_konvention")
    audit = a.audit or os.path.join(od, "audit"); bp = a.bestand or os.path.join(od, "bestand", "bauteile.json"); aus = a.aus or os.path.join(audit, "bauteil_waechter.json")
    if a.anlegen_aus:
        L = bestand_schreiben(bp, a.anlegen_aus, konv, f"angelegt aus {os.path.abspath(a.anlegen_aus)}"); print(f"BAUTEIL-BESTAND angelegt: {len(L)} Bauteile -> {bp}")
    try: BJ = json.load(open(bp))
    except (OSError, ValueError):
        print(f"BAUTEIL-WAECHTER: kein Bestand {bp} - kein Urteil"); json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), urteil="kein Bestand", rot=[]), open(aus, "w"), indent=1); return 2
    neu, ok = bauteile_lesen(audit, konv); V = vergleichen(BJ.get("bauteile") or [], neu, ok, a.iou_min, verwuerfe_lesen(audit), widerlegungen_lesen(audit), verwuerfe_lesen(a.vorlauf) if a.vorlauf else (), BJ.get("gestrichen") or ())
    for z_ in V["ersetzt_zeilen"]: print("BAUTEIL-WAECHTER ERSETZT: " + z_, flush=True)
    V["rot"] += relief_vergleichen(BJ.get("relief"), relief_lesen(os.path.dirname(os.path.abspath(audit))))
    hinw = []; V["rot"] += material_vergleichen(BJ.get("material"), material_lesen(audit), hinw)
    for h in hinw: print("BAUTEIL-WAECHTER HINWEIS: " + h, flush=True)
    for b, n, v in V["passt"]: print(f"  passt {b['familie']} {b['fassade']} u {(b['u0'] + b['u1']) / 2:+.2f} z {(b['z0'] + b['z1']) / 2:.2f} -> u {(n['u0'] + n['u1']) / 2:+.2f} z {(n['z0'] + n['z1']) / 2:.2f} (IoU {v})")
    for n in V["neu"]: print("  " + zeile(n, "neu (kein Bestandspartner)"))
    for r in V["rot"]: print("BAUTEIL-WAECHTER ROT: " + r, flush=True)
    json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), bestand=bp, bestand_zeit=BJ.get("zeit"), iou_min=a.iou_min, listen=ok, rot=V["rot"],
                   passt=[dict(bestand=b, neu=n, iou=v) for b, n, v in V["passt"]], neu=V["neu"], fehlt=V["fehlt"], ersetzt=V["ersetzt_zeilen"]), open(aus, "w"), indent=1, ensure_ascii=False)
    print(f"BAUTEIL-WAECHTER: {len(V['passt'])} passt, {len(V['fehlt'])} fehlen, {len(V['ersetzt'])} ersetzt (widerlegt), {len(V['neu'])} neu -> {aus}")
    return RC_ROT if V["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
