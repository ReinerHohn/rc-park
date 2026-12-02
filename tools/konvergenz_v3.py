#!/usr/bin/env python3
"""konvergenz_v3.py - KONVERGIERENDE SCHLEIFE GEGEN DEN BEZUG (Handmodell V3) als Kettenstufe (KET52, 02.12.2026).

Auftrag KET52 (Plan modelle/PLAN_HANDMODELL_IN_KETTE.md, Methode modelle/METHODE_EBENEN_BAUPLAN.md 'Abweichungsschleife'): die Kette soll OHNE Menschen und
OHNE Agenten je Teil gegen den V3-Vergleich konvergieren und Details weiter verfeinern. OBERSTE REGEL: Gestalt nur aus Fotokanten - V3 ist hier NUR Massstab
(Rangliste, 'erreicht'), nie Quelle: die ANNAHME eines Umbaus haengt allein an der Foto-F1 (gleiche Fotos, gleiche Kameras); Varianten kommen nur aus den
Messwerten der Bausteine selbst (Fotos). Wolke/LoD2/DOM1 werden nicht gelesen.
Verwandt/Vorlaeufer (wiederverwendet, nichts dupliziert): tools/versuche/dreiervergleich_1128/dreiervergleich.py (Foto-F1 je Zone, N Modelle, gleicher
Fotosatz, Stoermaske, eingefrorene Zonen + Zonen aus der gebauten Geometrie), tools/konvergenz.py teile_schreiben (Zonen-Teile ausschneiden),
tools/ebenen_schleife.py (Annahmeregel/Abbruchregel 21.11., Kennzahl Ebene statt Foto-F1, Kandidat nur Wandversatz/Rechteck, Standard AUS seit K7),
tools/generator_elemente_schleife.py (Wolke als Wahrheit - verletzt die OBERSTE REGEL, nie in der Kette), tools/bauteil_schleife.py (Teilbau, Agent je Teil),
tools/abweichungsfinder.py (Flecken ohne Bezug, baut nichts), tools/konvergenz.py (misst F1 je Seite, baut nichts), tools/hand_vergleich.py (Masse gegen Handstand).

JE RUNDE
 1 MESSEN   Foto-F1 je Zone und Foto (dreiervergleich: Kette und Bezug auf DENSELBEN gemeinsamen Fotos, >= MIN_FOTOS). Nur Zonen, deren ausgeschnittenes Teil
            sich geaendert hat, werden neu gemessen (Cache je Zone + Teil-Hash; gleiche Fotokanten, gleicher Bildbereich -> gleiche F1).
 2 RANGLISTE Abstand je Zone = Bezug - Kette (gepaart ueber gemeinsame Fotos), groesster zuerst; ohne Bezug (zweites Objekt) bezugsfrei 1 - F1. Zonen, die den
            Bezug erreicht haben, bleiben in der Liste (weiter verfeinern), nach den offenen. BAUWEISE x/N zaehlt hier NICHT (zaehlt nur Werkzeuge).
 3 UMBAU    je Zone der naechste nicht versuchte Kandidat aus den Bau-Eingaben der Zone (Eintraege mit Kasten u0..z1 in den JSON-Dateien, die der Generator
            WIRKLICH liest - per Audit-Hook beim Bau ermittelt; Zuordnung Zone <-> Eintrag nur ueber Fassade + Kastenueberlappung). Varianten nur aus Daten:
              R1 '<x>_vorher'  frueher aus Fotos gemessene Variante (Form, Mass) -> Tausch
              R2 Messwert gleichen Namens in einem Untereintrag (z. B. Tiefe einer Seitenmessung) statt des eingetragenen Werts (ANNAHME-Werte werden ersetzt)
              R3 Bauart ohne geometrisches Unterteil (Untereintrag mit Kasten/Umriss), wenn Geschwister desselben Bausteins ohne dieses Unterteil gebaut sind
            Lage/Kasten wird nie geraten. Bis BATCH_MAX Zonen je Runde gemeinsam (getrennte Zonen), ein Generatorlauf.
 4 ANNAHME  behalten nur, wenn die Foto-F1 SEINER Zone gepaart um >= GEWINN_MIN und > K_SE x SE steigt UND keine andere Zone um > VERLUST_MAX und > K_SE x SE
            sinkt (Nachkontrolle nach dem Zuruecknehmen der verworfenen); sinkt eine fremde Zone in einer Sammelprobe -> alles zurueck, einzeln wiederholen.
 5 ABBRUCH  Summe der Gewinne einer Runde < KONV_SCHWELLE in FLACH_RUNDEN Runden hintereinander = konvergiert; keine Kandidaten mehr = erschoepft;
            Rundenlimit mit weiter steigender Kennzahl = NICHT KONVERGIERT (laut, rc 4); ein schon gesehener Zustand = ZYKLUS (laut, rc 4); Zeitbudget.
 ENDKONTROLLE  der Endstand wird in ALLEN Zonen neu gemessen (Verdeckung wirkt ueber Zonen hinweg); sinkt eine Zone gepaart gegen den Start -> alle
            Umbauten zurueck (nie schlechter als der Start), rc 5.
 VORLAUF   Startmessung je Zone gegen die Startmessung des vorigen Laufs (audit/konvergenz_v3_start.json): Rueckschritt mit Ursache 'Eingabe fehlt (Stand ohne
            Stufe?)' / 'Eintraege der Zone geaendert' / 'gleiche Eingaben -> Code' - so meldet die Schleife einen veralteten Stand selbst (Kurzkette 1201y).
Ausgaben (audit/): konvergenz_v3.jsonl (je Runde und Teil: runde, teil, f1_vorher, f1_nachher, bezug, behalten, ursache, kandidat), konvergenz_v3.json
(Ergebnis, Status je Teil), konvergenz_v3.png (F1 ueber Runden: Median, schlechtestes Teil, Bezug), konvergenz_v3_entscheid.json (angenommene Varianten ->
im naechsten Lauf zuerst versucht, wieder nur per Foto-Annahme), konvergenz_v3_start.json.

  tools/py seg tools/konvergenz_v3.py kette <objekt.json> --daten D --aus A [--bezug STL|auto|aus] [--bestand B] [--runden N] [--batch N] [--minuten M]
  tools/py seg tools/konvergenz_v3.py bild <audit-Ordner>
rc 0 = gelaufen (konvergiert/erschoepft/rundenlimit/zeitbudget, angenommen oder nicht), 2 = Voraussetzung fehlt (kein Generator/keine Zone/keine Messung),
3 = nichts zu tun (keine Zone mit Kandidat), 4 = NICHT KONVERGIERT oder ZYKLUS, 5 = Endkontrolle rot -> Start wiederhergestellt.
"""
import os, sys, json, copy, time, hashlib, shlex, subprocess, shutil, glob, argparse, re
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
if T not in sys.path: sys.path.insert(0, T)

# ---- Modulkonstanten (Register tools/schwellen_register.json)
GEWINN_MIN = 0.02        # Mindestgewinn Foto-F1 der eigenen Zone (Kreis-Tor 10.11.: Gewinn Foto-F1 >= 0,02, Doku/projekt/bauteile-kreis/kreis.md)
VERLUST_MAX = 0.005      # erlaubter Verlust einer fremden Zone (Formfund-Tor 11.11.: Foto-Note je geaendertem Teil faellt <= 0,005)
K_SE = 2.0               # Signifikanz gepaart (k x Standardfehler, wie bestand_tor/dreiervergleich k = 2)
MIN_FOTOS = 3            # gemeinsame Fotos je Urteil (CLAUDE.md: Formfamilie/Mass aus >= 3 Fotos)
KONV_SCHWELLE = 0.02     # Rundengewinn darunter = flache Runde (Plateau-Regel 24.11.: 2 Laeufe < 2 Punkte, Doku/projekt/kanten-messen/foto-tore.md)
FLACH_RUNDEN = 2         # flache Runden hintereinander = konvergiert (Plateau-Regel 24.11. / ebenen_schleife 21.11.: zweimal ohne Gewinn)
RUNDEN_MAX = 6           # Rundenlimit (ANNAHME Rechenbudget: je Runde 1 Generatorlauf ~3 min + Messung der geaenderten Zonen ~2-5 min)
BATCH_MAX = 4            # Zonen je Sammelprobe (ANNAHME: getrennte Zonen, ein Generatorlauf; Kopplung faengt die Nachkontrolle)
ALT_MIN_ABS = 0.02       # m: Messwert-Variante muss sich um >= 2 cm unterscheiden (Foto-Lagetoleranz oeffnung_bauart FUGE_TOL_PX 1-2 cm)
ALT_MIN_REL = 0.10       # ... und um >= 10 % des eingetragenen Werts (kleinere Unterschiede = Messstreuung)
UEBERLAPP_MIN = 0.30     # Anteil der Kastenflaeche (Eintrag oder Zone), ab dem ein Eintrag zur Zone gehoert (ANNAHME; Zonenkasten = Erkennerkasten + Rand)
ZEIT_MAX_MIN = 180       # Zeitbudget der Schleife in min (ANNAHME: Kette ~2,5 h, Schleife hoechstens ebenso lang)

BOX = ("u0", "u1", "z0", "z1")
FOTO_EINIG = 0.75      # R4: Anteil Fotos mit gleichem Vorzeichen des Kantenversatzes (Fotos einig, sonst Ursache klaeren statt bauen; Klasse B)
_FEHLT = "__fehlt__"


# ======================================================================= Daten: Eintraege, Varianten, Patches
def hash_json(o):
    return hashlib.sha1(json.dumps(o, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _ist_zahl(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _hat_kasten(d):
    return isinstance(d, dict) and all(_ist_zahl(d.get(k)) for k in BOX)


def _fassade_von(pfad, d):
    for k in ("fassade", "fid"):
        if isinstance(d.get(k), str): return d[k]
    for p in reversed(pfad):
        if isinstance(p, str) and re.fullmatch(r"f\d+", p): return p
    return None


def eintraege_finden(E):
    """E = {datei: json}. Liefert die AEUSSERSTEN Eintraege mit Kasten u0..z1: [{datei, pfad, eintrag, fassade}] (Untereintraege mit Kasten gehoeren dazu)."""
    out = []

    def lauf(o, datei, pfad):
        if isinstance(o, dict):
            if _hat_kasten(o): out.append(dict(datei=datei, pfad=list(pfad), eintrag=o, fassade=_fassade_von(pfad, o))); return
            for k, v in o.items(): lauf(v, datei, pfad + [k])
        elif isinstance(o, list):
            for i, v in enumerate(o): lauf(v, datei, pfad + [i])
    for d in sorted(E): lauf(E[d], d, [])
    return out


def _ueberlapp(a, b):
    du = min(a["u1"], b["u1"]) - max(a["u0"], b["u0"]); dz = min(a["z1"], b["z1"]) - max(a["z0"], b["z0"])
    if du <= 0 or dz <= 0: return 0.0
    fa = max(1e-9, (a["u1"] - a["u0"]) * (a["z1"] - a["z0"])); fb = max(1e-9, (b["u1"] - b["u0"]) * (b["z1"] - b["z0"]))
    return du * dz / min(fa, fb)


def eintrag_in_zone(rec, geo):
    """Eintrag gehoert zur Zone: gleiche Fassade und Kastenueberlappung >= UEBERLAPP_MIN (bezogen auf den kleineren Kasten). Rundzonen: keine Zuordnung."""
    if not geo or geo.get("art", "fassade") != "fassade" or not rec.get("fassade") or rec["fassade"] != geo.get("fassade"): return False
    return _ueberlapp(rec["eintrag"], geo) >= UEBERLAPP_MIN


def _zahlen_unter(o, name, pfad=()):
    """Numerische Werte in Untereintraegen unter Schluessel == name oder name_*."""
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if _ist_zahl(v) and isinstance(k, str) and (k == name or k.startswith(name + "_")) and pfad: out.append((".".join(map(str, pfad + (k,))), float(v)))
            elif isinstance(v, (dict, list)) and len(pfad) < 3: out += _zahlen_unter(v, name, pfad + (k,))
    elif isinstance(o, list):
        for i, v in enumerate(o[:50]):
            if isinstance(v, dict): out += _zahlen_unter(v, name, pfad + (i,))
    return out


def _geometrisch(v):
    if _hat_kasten(v): return True
    return isinstance(v, dict) and any(isinstance(x, list) and len(x) >= 3 and all(isinstance(p, list) and len(p) == 2 and all(map(_ist_zahl, p)) for p in x[:5])
                                       for x in v.values())


def _sig(k):
    return f"{k['datei']}|{'/'.join(map(str, k['pfad']))}|{k['op']}|{k['schluessel']}|{json.dumps(k.get('wert'), sort_keys=True, default=str)}"


def varianten(rec, alle):
    """Kandidaten fuer EINEN Eintrag nur aus den Daten (R1 Tausch '<x>_vorher', R2 Messwert gleichen Namens, R3 Bauart ohne geometrisches Unterteil)."""
    e = rec["eintrag"]; out = []
    def neu(op, k, wert, ursache):
        p = dict(datei=rec["datei"], pfad=list(rec["pfad"]), op=op, schluessel=k, wert=wert, alt=copy.deepcopy(e.get(k, _FEHLT)), ursache=ursache)
        p["sig"] = _sig(p); out.append(p)
    for k in sorted(e):                                                          # R1
        if isinstance(k, str) and k.endswith("_vorher"):
            b = k[:-len("_vorher")]
            if b in e and e[b] != e[k] and b not in BOX: neu("tausche", b, None, f"R1 '{b}' -> frueher aus Fotos gemessene Variante '{k}'")
    geschw0 = [r["eintrag"] for r in alle if r["datei"] == rec["datei"] and r["eintrag"] is not e]
    for k in sorted(e):                                                          # R2
        v = e[k]
        if k in BOX or not isinstance(v, float): continue
        gesehen = set()
        # 02.12.2026 (Lauf h2: alle 6 R2-Kandidaten <= 0 bzw. Versatz statt Absolutmass, z. B. gewaende.bauart_mess.tiefe = Vorstand Gewaende-Wand,
        # loch.seite_fotos.*.tiefe_kante = Kantentiefe zur Messebene): nur Werte > 0 und - bei >= 2 Geschwisterwerten - im Bereich der Geschwister
        gw = [float(g[k]) for g in geschw0 if _ist_zahl(g.get(k))]
        lo, hi = (min(gw), max(gw)) if len(gw) >= 2 else (0.0, float("inf"))
        for pf, w in _zahlen_unter(e, k):
            if w <= 0 or not (lo - 1e-9 <= w <= hi + 1e-9): continue
            if abs(w - v) >= max(ALT_MIN_ABS, ALT_MIN_REL * abs(v)) and round(w, 4) not in gesehen:
                gesehen.add(round(w, 4)); neu("setze", k, w, f"R2 '{k}' {v:.3f} -> {w:.3f} (Messwert '{pf}' desselben Eintrags)")
    geschw = [r["eintrag"] for r in alle if r["datei"] == rec["datei"] and r["eintrag"] is not e]
    for k in sorted(e):                                                          # R3
        if k in BOX or not _geometrisch(e[k]): continue
        if any(k not in g for g in geschw): neu("loesche", k, None, f"R3 Bauart ohne Unterteil '{k}' (Geschwister desselben Bausteins ohne '{k}')")
    return out


def _knoten(E, datei, pfad):
    o = E[datei]
    for p in pfad: o = o[p]
    return o


def patch_anwenden(E, k):
    o = _knoten(E, k["datei"], k["pfad"]); s = k["schluessel"]
    if k["op"] == "tausche":
        o[s], o[s + "_vorher"] = o[s + "_vorher"], o[s]
    elif k["op"] == "setze":
        if k.get("alt") is None and "alt" not in k: k["alt"] = copy.deepcopy(o.get(s, _FEHLT))
        o[s] = copy.deepcopy(k["wert"])
    elif k["op"] == "loesche":
        o.pop(s, None)
    elif k["op"] == "kasten":
        for a, b in k["wert"].items(): o[a] = b
    else: raise ValueError(f"unbekannte Operation {k['op']}")


def patch_umkehr(k):
    if k["op"] == "tausche": return dict(k)
    if k["op"] == "kasten": return dict(k, wert=copy.deepcopy(k["alt"]), alt=copy.deepcopy(k["wert"]))
    alt = k.get("alt", _FEHLT)
    if alt == _FEHLT: return dict(k, op="loesche", wert=None)
    return dict(k, op="setze", wert=copy.deepcopy(alt))


def fotomass_varianten(rec, dm_je_foto):
    """R4 VARIANTENGENERATOR (02.12.2026): Mass aus den FOTOKANTEN statt aus dem Eintrag. dm_je_foto = vorzeichenbehafteter Kantenversatz
    Modellkante minus Fotokante je Foto (m, > 0 = Modell zu gross; teil_fotoform 'groesse', tools/kante_signiert.py). Kandidat nur, wenn
    >= MIN_FOTOS Fotos, Mehrheit FOTO_EINIG gleichen Vorzeichens und |Median| >= ALT_MIN_ABS: Kasten des Eintrags um den Median nach innen
    (zu gross) bzw. aussen (zu klein) verschieben. Gestalt = Foto, Annahme wie immer allein per gepaarter Foto-F1."""
    v = [float(x) for x in (dm_je_foto or {}).values() if _ist_zahl(x)]
    e = rec["eintrag"]
    if len(v) < MIN_FOTOS or not _hat_kasten(e): return []
    med = float(np.median(v)); gleich = np.mean([np.sign(x) == np.sign(med) for x in v])
    if abs(med) < ALT_MIN_ABS or gleich < FOTO_EINIG: return []
    neu_ = dict(u0=e["u0"] + med, u1=e["u1"] - med, z0=e["z0"] + med, z1=e["z1"] - med)
    if neu_["u1"] - neu_["u0"] <= ALT_MIN_ABS or neu_["z1"] - neu_["z0"] <= ALT_MIN_ABS: return []
    k = dict(datei=rec["datei"], pfad=list(rec["pfad"]), op="kasten", schluessel="kasten", wert={a: round(b, 4) for a, b in neu_.items()},
             alt={a: e[a] for a in BOX}, ursache=f"R4 Mass aus Fotokanten: Kasten {'-' if med > 0 else '+'}{abs(med):.3f} m je Seite "
                                              f"(Median Kantenversatz {med:+.3f} m aus {len(v)} Fotos, {100 * gleich:.0f} % gleiches Vorzeichen)")
    k["sig"] = _sig(k); return [k]


def kandidat_waehlen(teil, zone_e, versucht, alle=None, bevorzugt=(), fotomass=None):
    """Naechster nicht versuchter Kandidat der Zone (bevorzugt = im vorigen Lauf angenommene Signaturen zuerst). Markiert ihn als versucht.
    fotomass = {foto: d_m} der Zone im aktuellen Stand -> R4-Kandidaten (Mass aus Fotokanten) vor R1-R3."""
    K = [v for r in zone_e for v in fotomass_varianten(r, fotomass)] if fotomass else []
    K += [v for r in zone_e for v in varianten(r, alle if alle is not None else zone_e)]
    K = sorted(K, key=lambda k: (k["sig"] not in bevorzugt,))
    for k in K:
        if k["sig"] in versucht: continue
        versucht[k["sig"]] = True; return dict(k, teil=teil)
    return None


# ======================================================================= Messung, Urteil
def mittel(je):
    return float(np.mean(list(je.values()))) if je else None


def gepaart(a, b):
    """d = b - a ueber die gemeinsamen Fotos -> (d_mittel, se, n)."""
    F = sorted(set(a or {}) & set(b or {}))
    if not F: return None, None, 0
    d = np.array([b[f] - a[f] for f in F], float); n = len(F)
    return float(d.mean()), (float(d.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0), n


def gewinn_pruefen(vorher, nachher, gewinn_min=None, k_se=None):
    g = GEWINN_MIN if gewinn_min is None else gewinn_min; k = K_SE if k_se is None else k_se
    d, se, n = gepaart(vorher, nachher)
    if n < MIN_FOTOS: return False, d if d is not None else 0.0, se or 0.0, n, f"kein Urteil ({n} gemeinsame Fotos < {MIN_FOTOS})"
    ok = d >= g and d > k * se
    return ok, d, se, n, ("steigt" if ok else f"steigt nicht (d {d:+.3f} < max({g}, {k} x SE {se:.3f}))")


def sinkt(vorher, nachher):
    d, se, n = gepaart(vorher, nachher)
    return n >= MIN_FOTOS and d < -VERLUST_MAX and d < -K_SE * se, d, se, n


def abstand(teil, M, bezug):
    """Abstand zum Bezug (gepaart, falls Bezug je Foto), sonst bezugsfrei 1 - F1."""
    f = mittel(M.get(teil) or {})
    if f is None: return None, None
    b = (bezug or {}).get(teil) if bezug else None
    if b is None: return (1.0 - f), None
    if isinstance(b, dict):
        d, _, n = gepaart(M[teil], b)
        return (d if n >= MIN_FOTOS else None), (mittel({x: b[x] for x in M[teil] if x in b}) if n else None)
    return float(b) - f, float(b)


def rangliste(M, bezug, teile=None):
    R = []
    for t in (teile or sorted(M)):
        je = M.get(t) or {}
        if len(je) < MIN_FOTOS: R.append(dict(teil=t, f1=mittel(je), abstand=None, bezug=None, status="kein_fotomass")); continue
        a, b = abstand(t, M, bezug)
        R.append(dict(teil=t, f1=round(mittel(je), 4), abstand=None if a is None else round(a, 4), bezug=None if b is None else round(b, 4),
                      status="erreicht" if (bezug and a is not None and a <= 0) else "offen"))
    gut = [r for r in R if r["status"] != "kein_fotomass"]
    offen = sorted([r for r in gut if r["status"] == "offen"], key=lambda r: -(r["abstand"] if r["abstand"] is not None else 1 - r["f1"]))
    erreicht = sorted([r for r in gut if r["status"] == "erreicht"], key=lambda r: r["f1"])     # erreichte weiter verfeinern, schwaechstes zuerst
    return offen + erreicht + [r for r in R if r["status"] == "kein_fotomass"]


def zusammenfassung(runde, M, bezug):
    f = {t: mittel(v) for t, v in M.items() if len(v) >= MIN_FOTOS}
    if not f: return dict(runde=runde, median=None, schlechtestes=None, schlechtestes_teil=None, n=0)
    w = min(f, key=f.get); bz = [abstand(t, M, bezug)[1] for t in f] if bezug else []
    bz = [x for x in bz if x is not None]
    return dict(runde=runde, median=round(float(np.median(list(f.values()))), 4), schlechtestes=round(f[w], 4), schlechtestes_teil=w, n=len(f),
                bezug_median=round(float(np.median(bz)), 4) if bz else None, mittel=round(float(np.mean(list(f.values()))), 4))


# ======================================================================= die Schleife (generisch, welt = Messung + Kandidaten + Bau)
def schleife(welt, bezug, protokoll=None, cfg=None, log=print):
    """welt: teile(), messen() -> {teil: {foto: f1}}, naechster_kandidat(teil) -> Patch|None, anwenden([..]), zuruecknehmen([..]), fingerabdruck(),
    optional zurueckstellen(k). bezug: {teil: f1 | {foto: f1}} oder None (bezugsfrei). Liefert dict(status, rc, verlauf, teile, angenommen)."""
    C = dict(RUNDEN_MAX=RUNDEN_MAX, BATCH_MAX=BATCH_MAX, KONV_SCHWELLE=KONV_SCHWELLE, FLACH_RUNDEN=FLACH_RUNDEN, ZEIT_MAX_MIN=ZEIT_MAX_MIN)
    C.update(cfg or {}); t0 = time.time()
    fh = open(protokoll, "a") if protokoll else None
    def schreib(**z):
        if fh: fh.write(json.dumps(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), **z), ensure_ascii=False, default=str) + "\n"); fh.flush()
    M = welt.messen(); teile = list(welt.teile())
    verlauf = [zusammenfassung(0, M, bezug)]; schreib(art="runde", **verlauf[0], gewinn=0.0, angenommen=0)
    log(f"KONVERGENZ-V3 Start: {verlauf[0]}")
    gesehen = {welt.fingerabdruck()}; flach = 0; einzeln = []; angenommen = []; status = None; letzte_gewinn = 0.0
    for r in range(1, int(C["RUNDEN_MAX"]) + 1):
        if (time.time() - t0) / 60 > C["ZEIT_MAX_MIN"]: status = "zeitbudget"; break
        rang = rangliste(M, bezug, teile); batch = []
        for x in [x for x in rang if x["status"] != "kein_fotomass"]:
            if einzeln and x["teil"] not in einzeln: continue
            k = welt.naechster_kandidat(x["teil"])
            if k is None: continue
            batch.append((x, k))
            if len(batch) >= (1 if einzeln else int(C["BATCH_MAX"])): break
        if not batch and einzeln: einzeln = []; continue
        if not batch: status = "erschoepft"; break
        if einzeln: einzeln = [t for t in einzeln if t != batch[0][1]["teil"]]
        K = [k for _, k in batch]; ziel = {k["teil"] for k in K}
        welt.anwenden(K); M2 = welt.messen()
        urteil = {}
        for x, k in batch:
            ok, d, se, n, g = gewinn_pruefen(M.get(k["teil"]), M2.get(k["teil"]))
            urteil[k["sig"]] = (ok, d, se, n, f"Foto-F1 {k['teil']} {g}")
        fremd = [(t,) + sinkt(M.get(t), M2.get(t))[1:] for t in M if t not in ziel and sinkt(M.get(t), M2.get(t))[0]]
        behalten = [k for k in K if urteil[k["sig"]][0]]; weg = [k for k in K if not urteil[k["sig"]][0]]
        sammel_zurueck = False
        if fremd:
            txt = "; ".join(f"anderes Teil sinkt: {t} (d {d:+.3f}, SE {se:.3f}, {n} Fotos)" for t, d, se, n in fremd)
            welt.zuruecknehmen(K); M2 = welt.messen()
            for k in K: urteil[k["sig"]] = (False,) + urteil[k["sig"]][1:4] + ((urteil[k["sig"]][4] + "; " + txt) if len(K) == 1 else f"Sammelprobe: {txt} -> einzeln wiederholen",)
            if len(K) > 1:
                sammel_zurueck = True; einzeln = [k["teil"] for k in K]
                for k in K:
                    if hasattr(welt, "zurueckstellen"): welt.zurueckstellen(k)
            behalten = []
        else:
            if weg: welt.zuruecknehmen(weg)
            if weg and behalten:                                                  # Nachkontrolle: Zustand NUR mit den behaltenen Umbauten
                M3 = welt.messen()
                nach = [(t,) + sinkt(M.get(t), M3.get(t))[1:] for t in M if t not in {k["teil"] for k in behalten} and sinkt(M.get(t), M3.get(t))[0]]
                schwach = [k for k in behalten if not gewinn_pruefen(M.get(k["teil"]), M3.get(k["teil"]))[0]]
                if nach or schwach:
                    txt = "; ".join([f"anderes Teil sinkt: {t} (d {d:+.3f}, SE {se:.3f}, {n} Fotos)" for t, d, se, n in nach] +
                                    [f"Gewinn {k['teil']} ohne die verworfenen Umbauten weg" for k in schwach])
                    welt.zuruecknehmen(behalten); M3 = welt.messen()
                    for k in behalten: urteil[k["sig"]] = (False,) + urteil[k["sig"]][1:4] + (f"Sammelprobe-Nachkontrolle: {txt} -> einzeln wiederholen",)
                    if len(behalten) > 1 or nach:
                        sammel_zurueck = True; einzeln = [k["teil"] for k in behalten]
                        for k in behalten:
                            if hasattr(welt, "zurueckstellen"): welt.zurueckstellen(k)
                    behalten = []
                M2 = M3
            elif weg: M2 = welt.messen()
        gewinn = 0.0
        for x, k in batch:
            ok, d, se, n, g = urteil[k["sig"]]; b = k in behalten
            f1v = mittel(M.get(k["teil"]) or {}); f1n = mittel(M2.get(k["teil"]) or {}) if b else mittel(M.get(k["teil"]) or {})
            if b: gewinn += d; angenommen.append(dict(runde=r, **{q: k[q] for q in ("teil", "sig", "datei", "pfad", "op", "schluessel", "wert", "ursache") if q in k}))
            schreib(art="teil", runde=r, teil=k["teil"], f1_vorher=None if f1v is None else round(f1v, 4), f1_nachher=None if f1n is None else round(f1n, 4),
                    f1_probe=None if d is None or f1v is None else round(f1v + d, 4), d=None if d is None else round(d, 4), se=None if se is None else round(se, 4), n_fotos=n,
                    bezug=x.get("bezug"), abstand_vorher=x.get("abstand"), behalten=b, ursache=g if b else g,
                    kandidat={q: k.get(q) for q in ("datei", "pfad", "op", "schluessel", "wert", "ursache")})
            log(f"  Runde {r} {k['teil']}: {'BEHALTEN' if b else 'verworfen'} d {d if d is not None else float('nan'):+.3f} - {k['ursache'][:90]} | {g[:140]}")
        if behalten:
            M = M2; fp = welt.fingerabdruck()
            if fp in gesehen:
                status = "zyklus"; schreib(art="ende", status=status, runde=r, meldung="ZYKLUS: Zustand schon gesehen")
                log(f"ZYKLUS: Runde {r} fuehrt in einen schon gesehenen Zustand zurueck - Schleife bricht LAUT ab (Varianten widersprechen sich / Messung nicht stabil)")
                break
            gesehen.add(fp)
        z = zusammenfassung(r, M, bezug); z.update(gewinn=round(gewinn, 4), angenommen=len(behalten), sammelprobe_zurueck=sammel_zurueck)
        verlauf.append(z); schreib(art="runde", **z); letzte_gewinn = gewinn
        log(f"Runde {r}: Gewinn {gewinn:+.3f}, Median {z['median']}, schlechtestes {z['schlechtestes_teil']} {z['schlechtestes']}")
        if not sammel_zurueck:
            flach = flach + 1 if gewinn < C["KONV_SCHWELLE"] else 0
            if flach >= C["FLACH_RUNDEN"]: status = "konvergiert"; break
    if status is None: status = "nicht_konvergiert" if letzte_gewinn >= C["KONV_SCHWELLE"] else "rundenlimit"
    rc = 4 if status in ("nicht_konvergiert", "zyklus") else 0
    if status == "nicht_konvergiert":
        log(f"NICHT KONVERGIERT: Rundenlimit {C['RUNDEN_MAX']} erreicht, letzte Runde noch Gewinn {letzte_gewinn:+.3f} >= {C['KONV_SCHWELLE']} - Schleife bricht LAUT ab")
    T_ = {}
    for x in rangliste(M, bezug, teile):
        hat = any(a["teil"] == x["teil"] for a in angenommen)
        T_[x["teil"]] = dict(x, verbessert=hat)
    erg = dict(status=status, rc=rc, verlauf=verlauf, teile=T_, angenommen=angenommen, runden=len(verlauf) - 1, minuten=round((time.time() - t0) / 60, 1))
    if status != "zyklus": schreib(art="ende", status=status, rc=rc, runden=len(verlauf) - 1, angenommen=len(angenommen))
    if fh: fh.close()
    return erg


# ======================================================================= Kettenwelt: Generator + dreiervergleich
SEG_PY = "/media/oem/scan/venv-seg/bin/python"
DV = os.path.join(T, "versuche", "dreiervergleich_1128", "dreiervergleich.py")
HOOK = r"""
import sys, os, json, runpy, atexit
_L = set(); _S = set(); _W = os.O_WRONLY | os.O_RDWR
def _h(ev, a):
    if ev == 'open' and a and isinstance(a[0], (str, bytes)):
        m = a[1] if len(a) > 1 else 'r'; fl = a[2] if len(a) > 2 else 0
        p = os.path.abspath(a[0] if isinstance(a[0], str) else a[0].decode(errors='replace'))
        if (isinstance(m, str) and any(c in m for c in 'wax+')) or (m is None and isinstance(fl, int) and fl & _W): _S.add(p); return
        _L.add(p)
    elif ev in ('os.rename', 'os.replace') and len(a) > 1 and isinstance(a[1], str): _S.add(os.path.abspath(a[1]))
sys.addaudithook(_h)
atexit.register(lambda: json.dump(sorted(_L - _S), open(os.environ['KV3_GELESEN'], 'w')))
S = sys.argv[1]; sys.argv = [S]; sys.path.insert(0, os.path.dirname(os.path.abspath(S)))
runpy.run_path(S, run_name='__main__')
"""


class KettenWelt:
    """Die Kette als Welt der Schleife: Bau-Eingaben (JSON unter modelle/<obj>/, die der Generator liest) + Generator + Foto-F1 je Zone (dreiervergleich).
    R = Repo-Wurzel mit modelle/<obj>/objekt.json (Kette: das Repo selbst; Probe: eine Arbeitskopie des Standes)."""

    def __init__(self, objp, daten, aus, bezug_stl=None, bestand=None, fotos=8, nur_zonen=None, log=print, bevorzugt=(), zonen_modell=True, nur_fotosatz=True):
        self.objp = os.path.abspath(objp); self.od = os.path.dirname(self.objp); self.R = os.path.dirname(os.path.dirname(self.od)); self.obj = json.load(open(self.objp))
        self.daten, self.aus, self.bezug_stl, self.fotos, self.log = daten, os.path.abspath(aus), bezug_stl, fotos, log
        self.bestand = bestand or os.path.join(self.od, "bestand", "bestand.json"); self.nur_zonen = nur_zonen; self.zonen_modell = zonen_modell; self.nur_fotosatz = nur_fotosatz
        for d in ("stl", "dv", "teile_h", "gelesen"): os.makedirs(os.path.join(self.aus, d), exist_ok=True)
        self.E = {}; self.eingaben = []; self.gelesen = []; self.versucht = {}; self.bevorzugt = set(bevorzugt)
        self.mess = {}; self.dm = {}; self.H_akt = {}; self.H = {}; self.stl_von = {}; self.zonen = {}; self.bezug_je = {}; self.k0 = None; self.disk_fp = None; self.baus = 0; self.messungen = 0
        g = self.obj.get("generator") or ""; tok = shlex.split(g)
        self.gen_env = {}; i = 0
        while i < len(tok) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tok[i]): k_, v_ = tok[i].split("=", 1); self.gen_env[k_] = v_; i += 1
        if len(tok) < i + 2: raise RuntimeError(f"objekt.json 'generator' nicht lesbar: {g!r}")
        self.gen_py = os.path.expanduser(tok[i]); self.gen_skript = os.path.join(self.R, tok[i + 1]) if not os.path.isabs(tok[i + 1]) else tok[i + 1]
        self.stl_ziel = os.path.join(self.R, self.obj["stl"]) if not os.path.isabs(self.obj["stl"]) else self.obj["stl"]

    # ---- Bau-Eingaben
    def _eingaben_laden(self, gelesen):
        E = {}
        for p in gelesen:
            if not (p.startswith(self.od + os.sep) and p.endswith(".json")) or os.path.basename(p) == "objekt.json": continue
            try: E[os.path.relpath(p, self.R)] = json.load(open(p))
            except Exception: continue
        self.E = E; self.eingaben = sorted(E)

    def _schreiben(self, dateien):
        for d in sorted(set(dateien)):
            p = os.path.join(self.R, d); t = p + f".kv3.{os.getpid()}.tmp"
            json.dump(self.E[d], open(t, "w"), indent=1, ensure_ascii=False); os.replace(t, p)

    def fingerabdruck(self):
        return hash_json({d: self.E[d] for d in self.eingaben})[:16]

    def teile(self):
        return sorted(self.zonen)

    # ---- Bau
    def _bau(self):
        fp = self.fingerabdruck() if self.E else "start"
        if fp in self.stl_von and os.path.exists(self.stl_von[fp]): return fp, self.stl_von[fp]
        gp = os.path.join(self.aus, "gelesen", fp + ".json"); env = dict(os.environ, **self.gen_env, KV3_GELESEN=gp, MALLOC_ARENA_MAX="2")
        t0 = time.time(); m0 = os.path.getmtime(self.stl_ziel) if os.path.exists(self.stl_ziel) else 0
        r = subprocess.run(["nice", "-n", "15", self.gen_py, "-c", HOOK, self.gen_skript], cwd=self.R, env=env, capture_output=True, text=True)
        self.baus += 1
        if r.returncode != 0 or not os.path.exists(self.stl_ziel) or os.path.getmtime(self.stl_ziel) <= m0:
            raise RuntimeError(f"Generator rc {r.returncode} / kein frisches STL: {(r.stderr or r.stdout)[-600:]}")
        gelesen = json.load(open(gp)) if os.path.exists(gp) else []
        if not self.E:
            self._eingaben_laden(gelesen); self.gelesen = sorted(p for p in gelesen if p.startswith(self.R + os.sep)); fp = self.fingerabdruck()
            json.dump(self.E, open(os.path.join(self.aus, "eingaben_start.json"), "w"), ensure_ascii=False)
            os.replace(gp, os.path.join(self.aus, "gelesen", fp + ".json"))
        ziel = os.path.join(self.aus, "stl", f"k_{fp}.stl"); shutil.copyfile(self.stl_ziel, ziel)
        self.stl_von[fp] = ziel; self.disk_fp = fp
        self.log(f"  Bau {self.baus}: {fp} in {time.time() - t0:.0f} s")
        return fp, ziel

    def bauen_endstand(self):
        """Das STL auf der Platte (objekt.json 'stl', elemente.json) muss zum aktuellen Zustand gehoeren."""
        fp = self.fingerabdruck()
        if self.disk_fp != fp: self.stl_von.pop(fp, None); self._bau()

    # ---- Zonen-Teile, Hash
    def _hashes(self, fp, stl):
        if fp in self.H: return self.H[fp]
        import konvergenz as KVZ
        td = os.path.join(self.aus, "teile_h", fp); shutil.rmtree(td, True); os.makedirs(td)
        KVZ.teile_schreiben(stl, self.obj, {z: dict(geo=e["geo"]) for z, e in self.zonen.items()}, td)
        H = {}
        for z in self.zonen:
            p = os.path.join(td, z + ".stl")
            H[z] = hashlib.sha1(open(p, "rb").read()).hexdigest()[:16] if os.path.exists(p) else "leer"
        shutil.rmtree(td, True); self.H[fp] = H
        return H

    # ---- Messung (dreiervergleich, GPU)
    def _dv(self, stls, extra, name):
        cmd = ["nice", "-n", "15", SEG_PY, "-W", "ignore", "-I", DV, "--objekt", self.objp, "--aus", os.path.join(self.aus, "dv"), "--daten", self.daten,
               "--bestand", self.bestand, "--fotos", str(self.fotos), "--sigma_ref", "k0", "--stoermaske", "an", "--ergebnis_name", name] + (["--nur_fotosatz"] if self.nur_fotosatz else [])
        # nur_fotosatz (02.12.2026 Laufzeit, gemessen 1201h): Zone nur in ihren --fotos Fotos messen statt in allen 79 Fotos des Vereinigungssatzes (48 s je Foto)
        for nm, p in stls.items(): cmd += ["--stl", f"{nm}={p}"]
        t0 = time.time(); r = subprocess.run(cmd + extra, capture_output=True, text=True, env=dict(os.environ, PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True"))
        open(os.path.join(self.aus, "dv", name + ".log"), "w").write(r.stdout[-20000:] + "\n--- stderr\n" + r.stderr[-8000:])
        ep = os.path.join(self.aus, "dv", name + ".json")
        if r.returncode != 0 or not os.path.exists(ep): raise RuntimeError(f"dreiervergleich rc {r.returncode}: {(r.stderr or r.stdout)[-600:]}")
        self.messungen += 1; self.log(f"  Messung {name}: {time.time() - t0:.0f} s")
        return json.load(open(ep))

    def messen(self):
        fp, stl = self._bau()
        if self.k0 is None:                                                       # Startmessung: Bezug + Start, alle Zonen (+ Zonen aus der gebauten Geometrie)
            self.k0 = stl; stls = ({"v3_a": self.bezug_stl} if self.bezug_stl else {}); stls["k0"] = stl
            ex = (["--zonen_modell", self.od, "--zonen_daten", self.daten] if self.zonen_modell else []) + (["--nur_zonen", self.nur_zonen] if self.nur_zonen else [])
            J = self._dv(stls, ex, "e_k0")
            ZJ = json.load(open(os.path.join(self.aus, "dv", "zonen.json")))["zonen"]
            self.zonen = {z: ZJ[z] for z, e in J["zonen"].items() if z in ZJ and e.get("n_fotos", 0) >= MIN_FOTOS}
            self.kein_fotomass = sorted(z for z, e in J["zonen"].items() if e.get("n_fotos", 0) < MIN_FOTOS)
            H = self._hashes(fp, stl)
            self._dm_lesen("k0", self.zonen, H)
            for z in self.zonen:
                self.mess[(z, H[z])] = J["zonen"][z]["modelle"]["k0"]["f1_je_foto"]
                if self.bezug_stl: self.bezug_je[z] = J["zonen"][z]["modelle"]["v3_a"]["f1_je_foto"]
            self.start_ergebnis = J
        H = self._hashes(fp, stl)
        fehl = [z for z in self.zonen if (z, H[z]) not in self.mess]
        if fehl:
            nm = f"k_{fp[:10]}"; stls = ({"v3_a": self.bezug_stl} if self.bezug_stl else {}); stls.update(k0=self.k0); stls[nm] = stl
            J = self._dv(stls, ["--nur_messen", nm, "--vereinigt_aus", ",".join(n for n in stls if n != nm), "--nur_zonen", ",".join(fehl)], "e_" + nm)
            self._dm_lesen(nm, fehl, H)
            for z, e in J["zonen"].items():
                if z in self.zonen and nm in e.get("modelle", {}): self.mess[(z, H[z])] = e["modelle"][nm]["f1_je_foto"]
            fehl2 = [z for z in fehl if (z, H[z]) not in self.mess]
            if fehl2: raise RuntimeError(f"Zonen nicht gemessen: {fehl2}")
        self.H_akt = H
        return {z: self.mess[(z, H[z])] for z in self.zonen}

    def _dm_lesen(self, nm, zonen, H):
        """Kantenversatz d_m je Zone und Foto (teil_fotoform 'groesse', Modell minus Foto) aus der Messung dieses Standes -> R4-Kandidaten."""
        try: T = json.load(open(os.path.join(self.aus, "dv", f"mess_{nm}.json"))).get("teile") or {}
        except Exception: return
        for z in zonen:
            je = {f: (v.get("groesse") or {}).get("d_m") for f, v in (T.get(z) or {}).items() if isinstance(v, dict) and not f.startswith("_")}
            self.dm[(z, H[z])] = {f: x for f, x in je.items() if _ist_zahl(x)}

    def endkontrolle(self):
        """Endstand in ALLEN Zonen neu messen (Verdeckung wirkt zonenuebergreifend) -> {zone: {foto: f1}}."""
        fp, stl = self._bau(); nm = f"ende_{fp[:10]}"
        stls = ({"v3_a": self.bezug_stl} if self.bezug_stl else {}); stls.update(k0=self.k0); stls[nm] = stl
        J = self._dv(stls, ["--nur_messen", nm, "--vereinigt_aus", ",".join(n for n in stls if n != nm), "--nur_zonen", ",".join(sorted(self.zonen))], "e_" + nm)
        k0 = {z: e["modelle"]["k0"]["f1_je_foto"] for z, e in J["zonen"].items() if z in self.zonen}
        return {z: e["modelle"][nm]["f1_je_foto"] for z, e in J["zonen"].items() if z in self.zonen and nm in e["modelle"]}, k0, nm

    # ---- Kandidaten
    def naechster_kandidat(self, teil):
        A = eintraege_finden(self.E)
        return kandidat_waehlen(teil, [r for r in A if eintrag_in_zone(r, self.zonen[teil]["geo"])], self.versucht, alle=A, bevorzugt=self.bevorzugt,
                                fotomass=self.dm.get((teil, self.H_akt.get(teil))))

    def anwenden(self, K):
        for k in K: patch_anwenden(self.E, k)
        self._schreiben(k["datei"] for k in K)

    def zuruecknehmen(self, K):
        for k in reversed(K): patch_anwenden(self.E, patch_umkehr(k))
        self._schreiben(k["datei"] for k in K)

    def zurueckstellen(self, k):
        self.versucht.pop(k["sig"], None)

    def zone_eintraege(self):
        A = eintraege_finden(self.E)
        return {z: [hash_json(r["eintrag"])[:12] for r in A if eintrag_in_zone(r, e["geo"])] for z, e in self.zonen.items()}


# ======================================================================= Bild
def bild(jsonl, png, titel=""):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    Z = [json.loads(l) for l in open(jsonl) if l.strip()]
    lauf_start = max([i for i, z in enumerate(Z) if z.get("art") == "runde" and z.get("runde") == 0] or [0])
    R = [z for z in Z[lauf_start:] if z.get("art") == "runde"]; TL = [z for z in Z[lauf_start:] if z.get("art") == "teil"]
    if not R: return False
    x = [z["runde"] for z in R]
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    ax[0].plot(x, [z["median"] for z in R], "o-", color="#1f77b4", label="Median Foto-F1 (Kette)")
    ax[0].plot(x, [z["schlechtestes"] for z in R], "s-", color="#d62728", label="schlechtestes Teil")
    if any(z.get("bezug_median") is not None for z in R):
        ax[0].plot(x, [z.get("bezug_median") for z in R], "--", color="#2ca02c", label="Bezug V3 (Median, nur Massstab)")
    for z in R: ax[0].annotate(f"{z.get('angenommen', 0)}", (z["runde"], z["median"]), textcoords="offset points", xytext=(4, 6), fontsize=8)
    ax[0].set_xlabel("Runde"); ax[0].set_ylabel("Foto-F1"); ax[0].set_ylim(0, 1.02); ax[0].grid(alpha=.3); ax[0].legend(fontsize=8); ax[0].set_title("Konvergenz (Zahl = angenommene Umbauten)")
    teile = sorted({z["teil"] for z in TL})
    for t in teile:
        P = [(0, None)] + [(z["runde"], z["f1_nachher"]) for z in TL if z["teil"] == t]
        v0 = next((z["f1_vorher"] for z in TL if z["teil"] == t), None); P = [(0, v0)] + P[1:]
        ax[1].plot([p[0] for p in P], [p[1] for p in P], ".-", label=t[:22])
        mk = [z for z in TL if z["teil"] == t and z["behalten"]]
        ax[1].plot([z["runde"] for z in mk], [z["f1_nachher"] for z in mk], "k*", ms=9)
    ax[1].set_xlabel("Runde"); ax[1].set_title("je bearbeitetem Teil (* = behalten)"); ax[1].set_ylim(0, 1.02); ax[1].grid(alpha=.3)
    if len(teile) <= 14: ax[1].legend(fontsize=7)
    fig.suptitle(titel or os.path.basename(os.path.dirname(jsonl))); fig.tight_layout(); fig.savefig(png, dpi=110); plt.close(fig)
    return True


# ======================================================================= Kette
def bezug_finden(od, arg):
    if arg in (None, "", "aus"): return None
    if arg != "auto": return os.path.abspath(arg)
    rh = os.path.join(od, "referenz_hand.json")
    try: p = json.load(open(rh)).get("bezug_stl")
    except Exception: p = None
    return p if p and os.path.exists(p) else None


def vorlauf_pruefen(start_alt, M0, gelesen, zone_e):
    """Startmessung gegen den vorigen Lauf: Rueckschritt je Zone mit Ursache (Eingabe fehlt / Eintraege geaendert / gleiche Eingaben -> Code)."""
    out = []
    if not start_alt: return out
    fehlt = sorted(set(start_alt.get("gelesen") or []) - set(gelesen)); neu = sorted(set(gelesen) - set(start_alt.get("gelesen") or []))
    for z, je in M0.items():
        alt = (start_alt.get("zonen") or {}).get(z)
        if not alt: continue
        s_, d, se, n = sinkt(alt.get("f1_je_foto") or {}, je)
        if not s_: continue
        ea, en = alt.get("eintraege") or [], zone_e.get(z) or []
        if fehlt: u = "Eingabe fehlt im Stand (Stufe nicht gelaufen? veralteter Stand): " + ", ".join(os.path.basename(f) for f in fehlt[:6])
        elif sorted(ea) != sorted(en): u = f"Eintraege der Zone geaendert ({len(ea)} -> {len(en)}, {len(set(ea) ^ set(en))} verschieden)"
        else: u = "gleiche Eingaben -> Generator-/Werkzeug-Code geaendert"
        out.append(dict(zone=z, d=round(d, 4), se=round(se, 4), n=n, ursache=u, neue_eingaben=[os.path.basename(f) for f in neu[:6]]))
    return out


def kette(a):
    t0 = time.time(); objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); au = os.path.join(od, "audit"); os.makedirs(au, exist_ok=True)
    jl = os.path.join(au, "konvergenz_v3.jsonl"); ep = os.path.join(au, "konvergenz_v3_entscheid.json"); sp = os.path.join(au, "konvergenz_v3_start.json")
    bezug = bezug_finden(od, a.bezug)
    bev = set()
    try: bev = {x["sig"] for x in json.load(open(ep)).get("angenommen", [])}
    except Exception: pass
    W = KettenWelt(objp, a.daten, a.aus, bezug_stl=bezug, bestand=a.bestand, fotos=a.fotos, nur_zonen=a.nur_zonen, bevorzugt=bev, zonen_modell=not a.ohne_zonen_modell, nur_fotosatz=not a.alle_fotos)
    print(f"KONVERGENZ-V3 {os.path.basename(od)}: Bezug {'bezugsfrei (kein Bezug)' if not bezug else bezug}, Generator {os.path.basename(W.gen_skript)}", flush=True)
    try:
        M0 = W.messen()
    except Exception as e:
        print(f"KONVERGENZ-V3 VORAUSSETZUNG FEHLT: {type(e).__name__}: {str(e)[:500]}", flush=True)
        json.dump(dict(status="voraussetzung", fehler=str(e)[:800], zeit=time.strftime("%Y-%m-%d %H:%M:%S")), open(os.path.join(au, "konvergenz_v3.json"), "w"), indent=1, ensure_ascii=False)
        return 2
    if not W.zonen:
        print("KONVERGENZ-V3: keine Zone mit >= 3 gemeinsamen Fotos - nichts zu messen", flush=True); return 2
    ze = W.zone_eintraege()
    hand0 = hand_messen(W)
    if hand0: print(f"  HAND-MASSE (nur Rangliste/Bericht): passt {hand0.get('passt')}/{hand0.get('gesamt')}, offen: " + ", ".join(f"{x['bauteil']} {x['abstand_m']}" for x in hand0.get('falsch') or []), flush=True)
    try: alt = json.load(open(sp))
    except Exception: alt = None
    vl = vorlauf_pruefen(alt, M0, W.gelesen, ze)
    for v in vl: print(f"  VORLAUF-RUECKSCHRITT {v['zone']}: d {v['d']:+.3f} (SE {v['se']:.3f}, {v['n']} Fotos) - {v['ursache']}", flush=True)
    json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=W.k0, gelesen=W.gelesen, zonen={z: dict(f1_je_foto=M0[z], eintraege=ze[z]) for z in M0}),
              open(sp, "w"), indent=0, ensure_ascii=False)
    mit_kand = [z for z in W.zonen if ze[z]]
    print(f"  {len(W.zonen)} Zonen gemessen ({len(mit_kand)} mit Bau-Eintraegen), {len(W.kein_fotomass)} ohne Fotomass (ROT: {', '.join(W.kein_fotomass[:8])}), "
          f"Bau-Eingaben {len(W.eingaben)}: {', '.join(os.path.basename(e) for e in W.eingaben)}", flush=True)
    fh = open(jl, "a"); fh.write(json.dumps(dict(art="lauf", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), objekt=os.path.basename(od), bezug=bezug, eingaben=W.eingaben,
                                                 vorlauf_rueckschritt=vl, kein_fotomass=W.kein_fotomass), ensure_ascii=False) + "\n"); fh.close()
    bz = W.bezug_je if bezug else None
    erg = schleife(W, bz, protokoll=jl, cfg=dict(RUNDEN_MAX=a.runden, BATCH_MAX=a.batch, ZEIT_MAX_MIN=a.minuten), log=lambda s: print(s, flush=True))
    rc = erg["rc"]; ende = None
    if erg["angenommen"]:
        try:
            Mend, K0, nm = W.endkontrolle()
            rot = [(z,) + sinkt(K0[z], Mend[z])[1:] for z in Mend if z in K0 and sinkt(K0[z], Mend[z])[0]]
            ende = dict(name=nm, rot=[dict(zone=z, d=round(d, 4), se=round(se, 4), n=n) for z, d, se, n in rot],
                        zonen={z: dict(start=round(mittel(K0[z]), 4), ende=round(mittel(Mend[z]), 4), bezug=None if not bz or z not in bz else round(mittel({f: bz[z][f] for f in Mend[z] if f in bz[z]}) or 0, 4))
                               for z in Mend if z in K0})
            if rot:
                print(f"KONVERGENZ-V3 ENDKONTROLLE ROT: {', '.join(f'{z} {d:+.3f}' for z, d, _, _ in rot)} - alle Umbauten zurueck (nie schlechter als der Start)", flush=True)
                rc = 5
        except Exception as e:
            ende = dict(fehler=f"{type(e).__name__}: {str(e)[:400]}"); print(f"KONVERGENZ-V3 ENDKONTROLLE NICHT GEMESSEN: {ende['fehler']}", flush=True)
    if rc == 5: _start_wiederherstellen(W)
    W.bauen_endstand()
    hand1 = hand_messen(W) if hand0 else None
    if erg["angenommen"] and rc != 5:
        json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), angenommen=erg["angenommen"]), open(ep, "w"), indent=1, ensure_ascii=False)
    E_ = dict(erg, endkontrolle=ende, hand_vorher=hand0, hand_nachher=hand1, vorlauf_rueckschritt=vl, kein_fotomass=W.kein_fotomass, bezug=bezug, eingaben=W.eingaben, baus=W.baus, messungen=W.messungen,
              rc=rc, minuten_gesamt=round((time.time() - t0) / 60, 1))
    json.dump(E_, open(os.path.join(au, "konvergenz_v3.json"), "w"), indent=1, ensure_ascii=False, default=str)
    try: bild(jl, os.path.join(au, "konvergenz_v3.png"), f"{os.path.basename(od)}: Konvergenz gegen {'V3 (nur Massstab)' if bezug else 'Foto (bezugsfrei)'}")
    except Exception as e: print(f"  Bild nicht erzeugt: {e}", flush=True)
    v0, v1 = erg["verlauf"][0], erg["verlauf"][-1]
    print(f"KONVERGENZ-V3 ERGEBNIS: Status {erg['status']} nach {erg['runden']} Runden, {len(erg['angenommen'])} Umbauten behalten, Median F1 {v0['median']} -> {v1['median']}, "
          f"schlechtestes {v0['schlechtestes_teil']} {v0['schlechtestes']} -> {v1['schlechtestes_teil']} {v1['schlechtestes']}, "
          f"Hand-Masse {(hand0 or {}).get('passt')} -> {(hand1 or {}).get('passt')}/{(hand0 or {}).get('gesamt')}, rc {rc}, {E_['minuten_gesamt']} min", flush=True)
    return rc


def hand_messen(W):
    """tools/hand_vergleich.py auf dem aktuellen Stand (nur Bericht/Rangliste, nie Annahme): -> dict(passt, gesamt, falsch=[{bauteil, abstand_m}])."""
    if not os.path.exists(os.path.join(W.od, "referenz_hand.json")): return None
    W.bauen_endstand()
    r = subprocess.run(["python3", os.path.join(T, "hand_vergleich.py"), os.path.relpath(W.objp, W.R)], cwd=W.R, capture_output=True, text=True)
    try: J = json.load(open(os.path.join(W.od, "audit", "hand_vergleich.json")))
    except Exception: return dict(fehler=f"hand_vergleich rc {r.returncode}")
    F = []
    for b in J.get("bauteile") or []:
        if b.get("urteil") == "PASST": continue
        ab = [abs(float(m["ist"]) - float(m["soll"])) for m in (b.get("masse") or {}).values() if isinstance(m, dict) and not m.get("ok") and _ist_zahl(m.get("ist")) and _ist_zahl(m.get("soll"))]
        F.append(dict(bauteil=b.get("bauteil"), urteil=b.get("urteil"), abstand_m=round(max(ab), 3) if ab else None))
    return dict(passt=J.get("passt"), gesamt=J.get("gesamt"), passt_bezugsfrei=J.get("passt_bezugsfrei"), falsch=sorted(F, key=lambda x: -(x["abstand_m"] or 9)))


def _start_wiederherstellen(W):
    """Endkontrolle rot: alle Bau-Eingaben auf den Start (erste Fassung) zurueck."""
    st = os.path.join(W.aus, "eingaben_start.json")
    if os.path.exists(st):
        W.E = json.load(open(st)); W._schreiben(W.eingaben)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="cmd", required=True)
    k = sp.add_parser("kette"); k.add_argument("objekt"); k.add_argument("--daten", required=True); k.add_argument("--aus", required=True)
    k.add_argument("--bezug", default="auto", help="STL des Bezugs (im Kettenrahmen) | auto (referenz_hand.json 'bezug_stl') | aus (bezugsfrei)")
    k.add_argument("--bestand"); k.add_argument("--fotos", type=int, default=8); k.add_argument("--nur_zonen")
    k.add_argument("--runden", type=int, default=RUNDEN_MAX); k.add_argument("--batch", type=int, default=BATCH_MAX); k.add_argument("--minuten", type=float, default=ZEIT_MAX_MIN)
    k.add_argument("--alle_fotos", action="store_true", help="jede Zone in ALLEN Fotos des Vereinigungssatzes messen (alt, ~10x langsamer); Standard: Fotosatz der Zone")
    k.add_argument("--ohne_zonen_modell", action="store_true", help="nur eingefrorene/erkannte Zonen (ohne Zonen aus der gebauten Geometrie)")
    b = sp.add_parser("bild"); b.add_argument("audit")
    a = ap.parse_args(argv)
    if a.cmd == "bild": return 0 if bild(os.path.join(a.audit, "konvergenz_v3.jsonl"), os.path.join(a.audit, "konvergenz_v3.png")) else 3
    return kette(a)


if __name__ == "__main__":
    sys.exit(main())
