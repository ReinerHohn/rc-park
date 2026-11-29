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
QUELLEN = ("fenster_bau.json", "oeffnungen_auto.json", "vorbauten_auto.json")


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
    return L, ok


def iou(a, b):
    i = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])) * max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
    fa = (a["u1"] - a["u0"]) * (a["z1"] - a["z0"]); fb = (b["u1"] - b["u0"]) * (b["z1"] - b["z0"])
    return i / max(fa + fb - i, 1e-9)


def zeile(b, wort="fehlt gegenueber Bestand"):
    return (f"BAUTEIL {b['familie']} {b['fassade']} ({b['seite']}, u {(b['u0'] + b['u1']) / 2:+.2f}, z {(b['z0'] + b['z1']) / 2:.2f}, "
            f"{b['u1'] - b['u0']:.2f} x {b['z1'] - b['z0']:.2f} m) {wort}")


def vergleichen(best, neu, quellen_ok=None, iou_min=IOU_MIN):
    """REINE Logik. best/neu = Listen aus bauteile_lesen. -> dict(fehlt=[...], passt=[(b, n, iou)], neu=[...], rot=[zeilen]).
    quellen_ok: {datei: False} = Liste im neuen Stand nicht lesbar -> deren Bestandsbauteile 'NICHT GEMESSEN' (rot)."""
    gruppen = {}
    for b in best: gruppen.setdefault((b["familie"], b["fassade"]), ([], []))[0].append(b)
    for n in neu: gruppen.setdefault((n["familie"], n["fassade"]), ([], []))[1].append(n)
    fehlt, passt, neu_ = [], [], []
    for (fam, fid), (B, N) in sorted(gruppen.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        P = sorted(((iou(b, n), i, j) for i, b in enumerate(B) for j, n in enumerate(N)), reverse=True); ib, jn = set(), set()
        for v, i, j in P:
            if v < iou_min: break
            if i in ib or j in jn: continue
            ib.add(i); jn.add(j); passt.append((B[i], N[j], round(v, 3)))
        fehlt += [b for i, b in enumerate(B) if i not in ib]; neu_ += [n for j, n in enumerate(N) if j not in jn]
    rot = [zeile(b, "NICHT GEMESSEN (Liste " + b.get("quelle", "?") + " fehlt im neuen Stand)" if (quellen_ok or {}).get(b.get("quelle")) is False else "fehlt gegenueber Bestand") for b in fehlt]
    return dict(fehlt=fehlt, passt=passt, neu=neu_, rot=rot)


def bestand_schreiben(pfad, audit, konv, quelle):
    L, ok = bauteile_lesen(audit, konv)
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle=quelle, audit=os.path.abspath(audit), listen=ok, bauteile=L), open(pfad, "w"), indent=1, ensure_ascii=False)
    return L


def pruefen(objekt_json, audit=None, bestand=None):
    """Fuer bestand_tor: -> None (kein Bestand) oder vergleichen()-Ergebnis + 'bestand'-Pfad."""
    od = os.path.dirname(os.path.abspath(objekt_json)); konv = (json.load(open(objekt_json)) or {}).get("seiten_konvention")
    bp = bestand or os.path.join(od, "bestand", "bauteile.json")
    try: BJ = json.load(open(bp))
    except (OSError, ValueError): return None
    neu, ok = bauteile_lesen(audit or os.path.join(od, "audit"), konv)
    V = vergleichen(BJ.get("bauteile") or [], neu, ok); V["bestand"] = bp; V["bestand_zeit"] = BJ.get("zeit"); return V


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--audit"); ap.add_argument("--bestand"); ap.add_argument("--aus")
    ap.add_argument("--anlegen_aus", help="Bestand-Bauteilliste aus diesem Audit-Ordner (eingefrorener guter Stand) anlegen/ueberschreiben, dann pruefen")
    ap.add_argument("--iou_min", type=float, default=IOU_MIN)
    a = ap.parse_args(argv)
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); konv = (json.load(open(op)) or {}).get("seiten_konvention")
    audit = a.audit or os.path.join(od, "audit"); bp = a.bestand or os.path.join(od, "bestand", "bauteile.json"); aus = a.aus or os.path.join(audit, "bauteil_waechter.json")
    if a.anlegen_aus:
        L = bestand_schreiben(bp, a.anlegen_aus, konv, f"angelegt aus {os.path.abspath(a.anlegen_aus)}"); print(f"BAUTEIL-BESTAND angelegt: {len(L)} Bauteile -> {bp}")
    try: BJ = json.load(open(bp))
    except (OSError, ValueError):
        print(f"BAUTEIL-WAECHTER: kein Bestand {bp} - kein Urteil"); json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), urteil="kein Bestand", rot=[]), open(aus, "w"), indent=1); return 2
    neu, ok = bauteile_lesen(audit, konv); V = vergleichen(BJ.get("bauteile") or [], neu, ok, a.iou_min)
    for b, n, v in V["passt"]: print(f"  passt {b['familie']} {b['fassade']} u {(b['u0'] + b['u1']) / 2:+.2f} z {(b['z0'] + b['z1']) / 2:.2f} -> u {(n['u0'] + n['u1']) / 2:+.2f} z {(n['z0'] + n['z1']) / 2:.2f} (IoU {v})")
    for n in V["neu"]: print("  " + zeile(n, "neu (kein Bestandspartner)"))
    for r in V["rot"]: print("BAUTEIL-WAECHTER ROT: " + r, flush=True)
    json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), bestand=bp, bestand_zeit=BJ.get("zeit"), iou_min=a.iou_min, listen=ok, rot=V["rot"],
                   passt=[dict(bestand=b, neu=n, iou=v) for b, n, v in V["passt"]], neu=V["neu"], fehlt=V["fehlt"]), open(aus, "w"), indent=1, ensure_ascii=False)
    print(f"BAUTEIL-WAECHTER: {len(V['passt'])} passt, {len(V['fehlt'])} fehlen, {len(V['neu'])} neu -> {aus}")
    return RC_ROT if V["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
