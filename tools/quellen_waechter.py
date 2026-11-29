#!/usr/bin/env python3
"""quellen_waechter.py - QUELLEN-WAECHTER: Gestalt (Masse/Konturen) darf nicht aus dichter Wolke / LoD2 / DOM1 kommen, wenn kein Fotomass vorliegt (28.11.2026).
Anlass (Audit 28.11.): 9 von 10 Stellen, an denen Gestalt aus Wolke/LoD2/DOM1 kam (Wolkenscheiben-Dach, Wolken-Baender, kasten0 ...), prueft KEIN Foto-Tor -
die Quelle stand aber die ganze Zeit in elemente.json ('quelle'). KERNMETHODE (CLAUDE.md): Form = Fotokanten; Wolke/LoD2/DOM1 nur Lage-Veto, Hoehe, Gegenprobe.
Verwandt: tools/endmodell_tor.py (Foto-F1 je Zone am fertigen Modell), tools/bestand_tor.py, tools/vorbau_fototor.py.
Spec: modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md Invariante 1+2 (Invariante 4 = tools/endmodell_tor.py).
Vorlaeufer: keiner (bisher las niemand das Feld 'quelle' maschinell; Sackgassen-Tor in gesamtkette.py prueft nur, ob Ergebnisse verbaut werden).

Liest (rein JSON, CPU, < 1 s):
  modelle/<objekt>/elemente.json            Liste {element, quelle, hinweis, <Masse>}
  modelle/<objekt>/audit/koerper_auto.json  {quelle, haufen: [{id, form, angenommen, kreis.quelle, mass_quelle, schaft_quelle, ...}]}
ROT je Eintrag: Gestalt-Quelle (Wolke|LoD2|DOM1 in element/quelle) UND kein Fotomass (FOTOMASS-Muster in quelle/element, Feld beleg/foto_f1/foto_umriss/foto_mass,
mass_quelle/kreis.quelle mit Foto) - "NICHT aus Fotos" hebt einen Fotobeleg desselben Eintrags auf.
AUSNAHMEN (nur erlaubte Rollen, nie Gestalt): Feld 'rolle' in ROLLEN_ERLAUBT, oder Eintrag traegt nur Hoehenwerte (HOEHE_SCHLUESSEL) = Rolle 'hoehe'.
Modus: --modus melden (Standard, rc 0 + Zeilen 'QUELLE ROT: ...') | streng (rc 5 bei Rot); Standard aus RCPARK_QUELLEN_MODUS. Umschalten auf streng nur nach Nutzerfreigabe.
Aufruf: python3 -I tools/quellen_waechter.py modelle/<objekt>/objekt.json [--aus audit/quellen_waechter.json] [--modus melden|streng]
rc: 0 = gruen oder melden, 5 = rot im Modus streng, 1 = Absturz.
"""
import sys, os, re, json, argparse, time

RC_ROT = 5
RC_NICHT_GEPRUEFT = 3   # nichts zu pruefen = kein Urteil (nie stilles Gruen)
QUELLE_GESTALT = {"dichte Wolke": re.compile(r"Wolke|wolke_rest|koerper_schleife|dach_profil_wolke", re.I),
                  "LoD2": re.compile(r"LoD2|LOD2|GroundSurface", re.I), "DOM1": re.compile(r"DOM1|Laser", re.I)}
FOTOMASS = re.compile(r"Fotokant|foto_umriss|FOTO-UMRISS|Sweep|foto_f1|teil_fotoform|Himmelskante|aus (\d+ )?(kalibrierten |entzerrten )?(Einzel)?Fotos|"
                      r"Fotos:|Einzelfoto|Wandbild|Mehrfoto|Mantellinien|Umrissbeob", re.I)
NEGATION = re.compile(r"NICHT aus (den )?Fotos|ohne Fotomass", re.I)
ROLLEN_ERLAUBT = {"lage_veto", "lage-veto", "hoehe", "gegenprobe"}
HOEHE_SCHLUESSEL = {"hoehe", "z_vorher", "dz", "first", "traufe", "hoehe_m"}
OHNE_MASS = {"seite", "seite_name", "element", "quelle", "hinweis", "rolle", "beleg", "verworfen"}


def _zahl(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) or (isinstance(v, list) and v and all(isinstance(x, (int, float, list, dict)) for x in v)) or isinstance(v, dict)


def pruefe_eintrag(e, standard_quelle=""):
    """Ein Eintrag (elemente.json-Element oder koerper_auto-Haufen) -> None (gruen/nicht zustaendig) oder dict(quelle_art, grund)."""
    txt_q = " ".join(str(e.get(k) or "") for k in ("element", "quelle")) or standard_quelle
    if not str(e.get("quelle") or "").strip(): txt_q = (txt_q + " " + standard_quelle).strip()
    arten = [n for n, rx in QUELLE_GESTALT.items() if rx.search(txt_q)]
    if not arten: return None
    rolle = str(e.get("rolle") or "").lower()
    if rolle in ROLLEN_ERLAUBT: return None
    masse = {k for k, v in e.items() if k not in OHNE_MASS and _zahl(v)}
    if masse and masse <= HOEHE_SCHLUESSEL: return None                       # nur Hoehe = erlaubte Rolle
    belege = [txt_q] + [str((e.get(k) or {}).get("quelle") if isinstance(e.get(k), dict) else e.get(k) or "") for k in ("mass_quelle", "schaft_quelle", "kreis", "umriss")]
    foto = any(FOTOMASS.search(b) for b in belege) or any(e.get(k) for k in ("foto_f1", "foto_umriss", "foto_mass", "beleg"))
    if isinstance(e.get("umriss"), dict) and e["umriss"].get("beobachtungen"): foto = True
    if NEGATION.search(txt_q): foto = False
    if foto: return None
    return dict(quelle_art=arten, grund="Gestalt aus " + "/".join(arten) + " ohne Fotomass (foto_umriss/Sweep/Fotokanten/foto_f1)")


def pruefen(od):
    """-> dict(rot=[...], geprueft=n, gruen=n). Fehlende Dateien = nichts zu pruefen."""
    rot = []; n = 0
    ep = os.path.join(od, "elemente.json")
    if os.path.exists(ep):
        for i, e in enumerate(json.load(open(ep)) or []):
            if not isinstance(e, dict): continue
            n += 1; r = pruefe_eintrag(e)
            if r: rot.append(dict(datei="elemente.json", nr=i, name=str(e.get("element"))[:90], quelle=str(e.get("quelle"))[:120], **r))
    kp = os.path.join(od, "audit", "koerper_auto.json")
    if os.path.exists(kp):
        K = json.load(open(kp)); sq = str(K.get("quelle") or "")
        for h in K.get("haufen") or []:
            if not h.get("angenommen"): continue                              # nur gebaute Koerper sind Gestalt
            n += 1; r = pruefe_eintrag(h, sq)
            if r: rot.append(dict(datei="audit/koerper_auto.json", nr=h.get("id"), name=f"{h.get('form')} {h.get('id')} kasten {h.get('kasten')}", quelle=sq[:120], **r))
    return dict(rot=rot, geprueft=n, gruen=n - len(rot))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--aus")
    ap.add_argument("--modus", choices=["melden", "streng"], default=os.environ.get("RCPARK_QUELLEN_MODUS", "melden"))
    a = ap.parse_args(argv)
    od = os.path.abspath(a.objekt) if os.path.isdir(a.objekt) else os.path.dirname(os.path.abspath(a.objekt))   # Ordner oder objekt.json (29.11.2026)
    aus = a.aus or os.path.join(od, "audit", "quellen_waechter.json")
    E = pruefen(od)
    if not E["geprueft"]:   # 29.11.2026: Ordner statt objekt.json ergab '0 Eintraege, 0 rot' rc 0 = falsches Gruen (Spec H0 R3/R7). Nichts geprueft ist kein Urteil.
        print(f"Quellen-Waechter NICHT GEPRUEFT: weder elemente.json noch audit/koerper_auto.json mit Eintraegen unter {od}", flush=True); return RC_NICHT_GEPRUEFT
    E.update(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), modus=a.modus, regel="KERNMETHODE: Wolke/LoD2/DOM1 nur Lage-Veto, Hoehe, Gegenprobe")
    for r in E["rot"]: print(f"QUELLE ROT: {r['datei']}#{r['nr']} {r['name']} - {r['grund']}", flush=True)
    print(f"Quellen-Waechter: {E['geprueft']} Eintraege, {len(E['rot'])} rot (Modus {a.modus})")
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(E, open(aus, "w"), indent=1, ensure_ascii=False)
    return RC_ROT if E["rot"] and a.modus == "streng" else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
