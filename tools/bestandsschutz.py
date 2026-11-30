#!/usr/bin/env python3
"""bestandsschutz.py - BESTANDSSCHUTZ generisch: eine WEICHE Regel (Farbe, Mehrheit, Rangfolge/Anzahl-Kappe, Teilueberlappung mit einer Ausschlusszone) darf ein
Bauteil des besten Stands (modelle/<objekt>/bestand/bauteile.json, tools/bauteil_bestand_waechter.py) nicht STILL verwerfen. Verwurf dann nur, wenn die EINE
Rueckprojektion am Bestandsmodell (endmodell_tor.json im Bestands-Audit, tools/rueckprojektion.py) das Bauteil 'erfunden' misst (Spec Invariante 7).
Synonyme: Bestandsschutz, stiller Verwurf, Rueckschritt, Bestand-Tor, weiche Regel, Bestandsbauteil, nie schlechter als der Bestand.
Verwandt: tools/schlitze_wandbild.py (Fenster, erster Nutzer 30.11. df5dd7efa), tools/linien_bauteile.py (Gesims/Band/Verdachung, 30.11. Kette 1130b),
  tools/bauteil_bestand_waechter.py (schreibt bestand/bauteile.json, meldet 'fehlt gegenueber Bestand'), tools/endmodell_tor.py (Zonen der Rueckprojektion).
REGEL: Der Bestand ist NIE Mass oder Form (Quelle der Gestalt bleiben die Fotokanten DIESES Laufs) - er schuetzt nur vor dem stillen Verwurf. Harte Regeln
  (Formfamilie >= 3 Fotos, Ausladung nicht messbar, Druckmindestmass) bleiben hart; das entscheidet der Aufrufer.
Funktionen: iou(a, b) Kasten-IoU (u0, u1, z0, z1); bestand_laden(pfad, familie) -> (bauteile, audit-ordner des Bestands);
  rueckprojektion_laden(pfad) -> Zonen mit Fassade + Kasten (fehlt u: nur z aus dem Zonennamen '<art>_<fid>_z<dm>-<dm>');
  schutz(k, fid, bestand, rp, iou_min, passt=None) -> None (kein Bestandsbauteil) oder dict(bestand, iou, erfunden, rueckprojektion).
"""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bauteil_bestand_waechter import IOU_MIN      # gleiche Zuordnungsregel wie der Waechter, der den Rueckschritt meldet (Herleitung dort)
_ZONE_NAME = re.compile(r"^([a-z]+)_(f\d\d)_z(\d+)-(\d+)$")


def iou(a, b):
    """IoU zweier Kaesten (u0, u1, z0, z1) - wie bauteil_bestand_waechter.iou."""
    i = max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])) * max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
    fa = (a["u1"] - a["u0"]) * (a["z1"] - a["z0"]); fb = (b["u1"] - b["u0"]) * (b["z1"] - b["z0"])
    return i / max(fa + fb - i, 1e-9)


def iou_z(a, b):
    """IoU nur der Hoehenintervalle (Zone ohne u-Ausdehnung)."""
    i = max(0.0, min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]))
    return i / max((a["z1"] - a["z0"]) + (b["z1"] - b["z0"]) - i, 1e-9)


def bestand_laden(pfad, familie):
    """Bestandsbauteile (bauteile.json) der Familie -> (liste, audit-ordner des Bestands). familie = Name ('fenster') oder Praefix mit '*' ('linie_*')."""
    if not pfad or not os.path.exists(pfad): return [], None
    try: B = json.load(open(pfad))
    except Exception: return [], None
    passt = (lambda f: str(f).startswith(familie[:-1])) if familie.endswith("*") else (lambda f: f == familie)
    return [b for b in (B.get("bauteile") or []) if passt(b.get("familie")) and all(x in b for x in ("fassade", "u0", "u1", "z0", "z1"))], B.get("audit")


def rueckprojektion_laden(pfad):
    """Urteile der EINEN Rueckprojektion (endmodell_tor.json-Form: zonen {name: dict(urteil, befunde, geo|kasten, fassade)}) am BESTANDSMODELL
    -> Liste dict(fassade, u0, u1, z0, z1, urteil, befunde, zone, art). Kasten aus 'kasten' (Fenster ohne Rand) bzw. 'geo'; aeltere Berichte (1129a) tragen
    nur den Namen '<art>_<fid>_z<dm>-<dm>' -> fassade + z aus dem Namen, u0/u1 None (Zuordnung dann nur ueber die Hoehe)."""
    if not pfad or not os.path.exists(pfad): return []
    try: Zs = (json.load(open(pfad)).get("zonen") or {})
    except Exception: return []
    out = []
    for nm, e in (Zs.items() if isinstance(Zs, dict) else []):
        if not isinstance(e, dict): continue
        g = e["kasten"] if isinstance(e.get("kasten"), dict) and "u0" in e["kasten"] else (e.get("geo") or {})
        m = _ZONE_NAME.match(str(nm)); fas = e.get("fassade") or (g.get("fassade") if isinstance(g, dict) else None) or (m.group(2) if m else None)
        bef = list(e.get("befunde") or []); art = m.group(1) if m else None
        if isinstance(g, dict) and fas and all(x in g for x in ("u0", "u1", "z0", "z1")):
            out.append(dict(fassade=fas, u0=float(g["u0"]), u1=float(g["u1"]), z0=float(g["z0"]), z1=float(g["z1"]), urteil=e.get("urteil"), befunde=bef, zone=nm, art=art))
        elif m:
            out.append(dict(fassade=fas, u0=None, u1=None, z0=int(m.group(3)) / 10.0, z1=int(m.group(4)) / 10.0, urteil=e.get("urteil"), befunde=bef, zone=nm, art=art))
    return out


def _zone_iou(kb, z):
    return iou_z(kb, z) if z["u0"] is None else iou(kb, z)


def schutz(k, fid, bestand, rp, iou_min=IOU_MIN, passt=None, art=None, rp_min=IOU_MIN):
    """Kandidat k (u0, u1, z0, z1), den nur eine WEICHE Regel verwirft: deckt er ein Bestandsbauteil derselben Fassade (passt(k, b) -> Zuordnungsmass >= iou_min,
    Standard Kasten-IoU; Linien: bauteil_bestand_waechter._linie_wert mit iou_min 1e-9 wie der Waechter), wird er nicht still verworfen. Liefert None (kein Bestandsbauteil) oder dict(bestand=kasten, iou, erfunden, rueckprojektion=Text);
    erfunden=True, wenn die Rueckprojektionszone des Bestandsbauteils (IoU >= rp_min; Zone ohne u: Hoehen-IoU und gleiche art - art = Text oder
    Funktion des Bestandsbauteils) 'erfunden' meldet (Befund 'erfunden' oder Urteil ERFUNDEN / NICHT BELEGT) - dann bleibt der Verwurf."""
    mass = passt or iou
    best = max(((mass(k, b), b) for b in bestand if b.get("fassade") == fid), default=(0.0, None), key=lambda x: x[0])
    if best[1] is None or best[0] < iou_min: return None
    b = best[1]; kb = {x: float(b[x]) for x in ("u0", "u1", "z0", "z1")}; art = art(b) if callable(art) else art
    # Zone ohne u-Ausdehnung (nur Name) zaehlt nur bei gleicher art - sonst deckte ein Band derselben Hoehe ein Fenster
    tr = max(((_zone_iou(kb, z), z) for z in rp if z["fassade"] == fid and (z["u0"] is not None or (art is not None and z.get("art") == art))),
             default=(0.0, None), key=lambda x: x[0])
    if tr[1] is None or tr[0] < rp_min:
        return dict(bestand=kb, iou=round(best[0], 3), erfunden=False, rueckprojektion="kein Urteil (keine Zone der Rueckprojektion deckt das Bestandsbauteil - nicht gemessen)")
    z = tr[1]; erf = ("erfunden" in z["befunde"]) or str(z.get("urteil") or "").upper() in ("ERFUNDEN", "NICHT BELEGT")
    return dict(bestand=kb, iou=round(best[0], 3), erfunden=bool(erf), rueckprojektion=f"Zone {z['zone']}: {z.get('urteil')} {z['befunde']}")
