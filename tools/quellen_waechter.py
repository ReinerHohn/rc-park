#!/usr/bin/env python3
"""quellen_waechter.py - QUELLEN-WAECHTER: Gestalt (Masse/Konturen) darf nicht aus dichter Wolke / LoD2 / DOM1 kommen, wenn kein Fotomass vorliegt (28.11.2026).
Anlass (Audit 28.11.): 9 von 10 Stellen, an denen Gestalt aus Wolke/LoD2/DOM1 kam (Wolkenscheiben-Dach, Wolken-Baender, kasten0 ...), prueft KEIN Foto-Tor -
die Quelle stand aber die ganze Zeit in elemente.json ('quelle'). KERNMETHODE (CLAUDE.md): Form = Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto, Hoehe, Gegenprobe.
Verwandt: tools/endmodell_tor.py (Foto-F1 je Zone am fertigen Modell), tools/bestand_tor.py, tools/vorbau_fototor.py.
Spec: modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md Invariante 1+2 (Invariante 4 = tools/endmodell_tor.py).
Vorlaeufer: keiner (bisher las niemand das Feld 'quelle' maschinell; Sackgassen-Tor in gesamtkette.py prueft nur, ob Ergebnisse verbaut werden).

29.11.2026 QUELLE ALS FELD (Tore-Audit Vorschlag 2, Nutzer 21:45): prueft das FELD gestalt_quelle (tools/gestalt_quelle.gueltig), kein Regex auf Text mehr.
Liest (rein JSON, CPU, < 1 s):
  modelle/<objekt>/elemente.json            je Eintrag gestalt_quelle (Foto-Messung, >= 3 Fotos) oder rolle ohne Gestalt (vorgang/bericht/veto); rolle basis = ROT
  modelle/<objekt>/audit/koerper_auto.json  gebaute Haufen: rund = gueltiger Foto-Umriss (gestalt_quelle.gestalt_aus_rund), sonst Feld gestalt_quelle
  modelle/<objekt>/audit/quellen_veto.json  jedes Veto = ROT (Ursache klaeren); audit/nicht_gebaut.json = Liste mit Fotoauftrag (kein Rot)
Modus: --modus streng (Standard seit 29.11.2026, rc 5 bei Rot) | melden (rc 0); Standard aus RCPARK_QUELLEN_MODUS.
Aufruf: python3 -I tools/quellen_waechter.py modelle/<objekt>/objekt.json|<ordner> [--aus audit/quellen_waechter.json] [--modus streng|melden]
rc: 0 = gruen oder melden, 5 = rot im Modus streng, 1 = Absturz.
"""
import sys, os, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gestalt_quelle as GQ

RC_ROT = 5
RC_NICHT_GEPRUEFT = 3   # nichts zu pruefen = kein Urteil (nie stilles Gruen)
# 29.11.2026: die Regex-Pruefung auf Fliesstext (QUELLE_GESTALT/FOTOMASS/NEGATION, 28.11.) ist ersetzt - Text ist kein Beleg; es zaehlt nur das Feld gestalt_quelle.


def pruefe_feld(e):
    """29.11.2026 QUELLE ALS FELD: Eintrag -> None (gruen / nicht Gestalt) oder dict(quelle_art, grund). Liest NUR das Feld gestalt_quelle (gestalt_quelle.gueltig) und
    die Rolle; kein Regex auf Fliesstext mehr. rolle 'basis' (LoD2-Grundriss + Wand bis Traufe) ist ROT: Grundkoerper ohne Fotomass."""
    rolle = str(e.get("rolle") or "")
    if rolle == "basis": return dict(quelle_art=["Grundkoerper"], grund="Grundkoerper (LoD2-Grundriss/Wand) ohne Fotomass - Fotokanten-Grundriss fehlt")
    if rolle in GQ.ROLLEN_OHNE_GESTALT: return None
    ok, grund = GQ.gueltig(e.get("gestalt_quelle"))
    return None if ok else dict(quelle_art=["ohne Fotomessung"], grund=grund)


pruefe_eintrag = pruefe_feld     # alter Name (Tests/Aufrufer); prueft jetzt das Feld


def pruefen(od):
    """-> dict(rot=[...], nicht_gebaut=[...], veto=[...], geprueft=n, gruen=n). Fehlende Dateien = nichts zu pruefen.
    ROT: (1) elemente.json-Eintrag ohne gueltige gestalt_quelle (oder rolle basis), (2) gebauter koerper_auto-Haufen ohne Fotomessung, (3) jedes offene Veto in
    audit/quellen_veto.json (Lage/Hoehe/Freiraum widerspricht dem Foto - Ursache klaeren). nicht_gebaut.json nur als Liste (fehlende Teile sind kein Rot, nur Fotoauftrag)."""
    rot = []; n = 0
    ep = os.path.join(od, "elemente.json")
    if os.path.exists(ep):
        for i, e in enumerate(json.load(open(ep)) or []):
            if not isinstance(e, dict) or e.get("rolle") == "nicht_gebaut": continue
            n += 1; r = pruefe_feld(e)
            if r: rot.append(dict(datei="elemente.json", nr=i, name=str(e.get("element"))[:90], quelle=str(e.get("quelle"))[:120], **r))
    kp = os.path.join(od, "audit", "koerper_auto.json")
    if os.path.exists(kp):
        K = json.load(open(kp))
        for h in K.get("haufen") or []:
            if not h.get("angenommen"): continue                              # nur gebaute Koerper sind Gestalt
            n += 1; gq = GQ.gestalt_aus_rund(h) if h.get("form") == "rund" else h.get("gestalt_quelle")
            ok, grund = GQ.gueltig(gq)
            if not ok: rot.append(dict(datei="audit/koerper_auto.json", nr=h.get("id"), name=f"{h.get('form')} {h.get('id')} kasten {h.get('kasten')}", quelle=str(h.get("mass_quelle"))[:120],
                                       quelle_art=["ohne Fotomessung"], grund=grund))
    def _lies(nm):
        q = os.path.join(od, "audit", nm)
        if not os.path.exists(q): return []
        return [x for v in (json.load(open(q)).get("schritte") or {}).values() for x in v]
    veto = _lies("quellen_veto.json"); ng = _lies("nicht_gebaut.json")
    for v in veto:
        n += 1; rot.append(dict(datei="audit/quellen_veto.json", nr=v.get("schritt"), name=str(v.get("element"))[:90], quelle=str(v.get("quelle"))[:120],
                                quelle_art=["Veto " + str(v.get("art"))], grund=f"VETO {v.get('art')} ({v.get('quelle')}): {v.get('text') or ''} - rot, Ursache klaeren"))
    return dict(rot=rot, nicht_gebaut=ng, veto=veto, geprueft=n, gruen=n - len(rot))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--aus")
    ap.add_argument("--modus", choices=["melden", "streng"], default=os.environ.get("RCPARK_QUELLEN_MODUS", "streng"))   # 29.11.2026: streng (Auftrag Quelle als Feld)
    a = ap.parse_args(argv)
    od = os.path.abspath(a.objekt) if os.path.isdir(a.objekt) else os.path.dirname(os.path.abspath(a.objekt))   # Ordner oder objekt.json (29.11.2026)
    aus = a.aus or os.path.join(od, "audit", "quellen_waechter.json")
    E = pruefen(od)
    if not E["geprueft"]:   # 29.11.2026: Ordner statt objekt.json ergab '0 Eintraege, 0 rot' rc 0 = falsches Gruen (Spec H0 R3/R7). Nichts geprueft ist kein Urteil.
        print(f"Quellen-Waechter NICHT GEPRUEFT: weder elemente.json noch audit/koerper_auto.json / quellen_veto.json mit Eintraegen unter {od}", flush=True); return RC_NICHT_GEPRUEFT
    E.update(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), modus=a.modus, regel="QUELLE ALS FELD: jedes gebaute Element traegt gestalt_quelle (Foto-Messung); Wolke/LoD2/DOM1/Laser nur Veto")
    for r in E["rot"]: print(f"QUELLE ROT: {r['datei']}#{r['nr']} {r['name']} - {r['grund']}", flush=True)
    print(f"Quellen-Waechter: {E['geprueft']} Eintraege, {len(E['rot'])} rot, {len(E['nicht_gebaut'])} nicht gebaut (Fotoauftrag), {len(E['veto'])} Veto (Modus {a.modus})")
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(E, open(aus, "w"), indent=1, ensure_ascii=False)
    return RC_ROT if E["rot"] and a.modus == "streng" else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
