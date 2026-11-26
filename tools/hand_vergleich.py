#!/usr/bin/env python3
"""hand_vergleich.py - Kettenergebnis (von null) gegen einen frueheren Handstand pruefen (21.11.2026, Kettenstufe 'bauplan', Ende).

Nutzer 21.11.: "Warum klappt das nicht, alles, was wir manuell gebaut haben, in eine Pipeline einzubauen?" - es gab keinen Massstab, der die Luecke zeigt;
die Kette meldete 'alle Stufen in Ordnung' bei einem Quader. Hier: <objekt>/referenz_hand.json (Bauteile + Masse aus dem Hand-Generator) gegen das, was die Kette
SELBST erzeugt hat (audit/vorbauten_auto.json, uhren_auto.json, oeffnungen_auto.json, fenster_auto.json, elemente.json, STL). Je Bauteil: PASST (alle Masse in Toleranz),
FALSCH (gefunden, Mass daneben), FEHLT (Kette baut es nicht). Nur Hoehen/Groessen, keine u-Lagen (anderer Rahmen).
Aufruf: hand_vergleich.py <objekt.json> [--boden-referenz <boden_dgm1.json>]   -> audit/hand_vergleich.json; rc 0 immer (Bericht, kein Tor), ohne referenz_hand.json rc 3.
"""
import sys, os, json


def lade(p):
    try: return json.load(open(p))
    except Exception: return None


FORM_NAME = (("rundbogen", "rund"), ("spitzbogen", "spitz"), ("stichbogen", "stich"), ("segmentbogen", "stich"), ("korbbogen", "korb"), ("rechteckfenster", "gerade"))


def soll_form(bauteil):
    """Formfamilie aus dem BAUTEILNAMEN der Referenz (kein Mass aus dem Handstand): 'rundbogenfenster' -> 'rund'. None = Name sagt keine Form."""
    return next((f for k, f in FORM_NAME if k in bauteil), None)


def form_ist(fz, tor, fid):
    """Gebaute Formfamilie der gezaehlten Fenster (bogen.form, Rechteck = 'gerade') + Urteil des Form-Tors (audit/fenster_form_tor.json) an denselben Kaesten.
    Kein Form-Tor-Bericht = 'unsicher' (die Form ist dann nicht an den Fotos geprueft)."""
    fo = sorted({(q.get("bogen") or {}).get("form", "gerade") for q in fz})
    L = [t for k, v in ((tor.get("fassaden") or {}).items() if tor else []) if (fid is None or k == fid) and isinstance(v, list) for t in v]
    ur = []; hinweis = []
    for q in fz:
        t = next((t for t in L if isinstance(t, dict) and max(abs(a - b) for a, b in zip(t["kasten"], (q["u0"], q["u1"], q["z0"], q["z1"]))) < 0.05), None)
        if t and isinstance(t.get("fenster"), dict):    # 22.11.2026 (1121v): der Bauteilname sagt die Form des FENSTERS; die Nische zaehlt nur, wenn das Tor sie belegt FALSCH nennt
            u_ = t["fenster"].get("urteil", "FEHLT"); n_ = (t.get("nische") or {}).get("urteil")
            if n_ == "FALSCH": u_ = "FALSCH"
            elif n_ and n_ != "PASST": hinweis.append(f"Nische u {q['u0']:+.2f}: Form-Tor {n_} {t['nische'].get('stimmen')}")
            ur.append(u_)
        else: ur.append(t["urteil"] if t else "FEHLT")
    e = dict(ist=fo[0] if len(fo) == 1 else ",".join(fo), tor=ur)
    if hinweis: e["hinweis"] = "; ".join(hinweis)
    if "FALSCH" in ur: e["tor_falsch"] = True; e["grund"] = "Form-Tor: Einzelfotos sagen eine andere Formfamilie"
    elif any(u != "PASST" for u in ur): e["unsicher"] = True; e["grund"] = "Form-Tor fehlt/unbestimmt (< 3 Fotos) - Form nicht an Fotos belegt"
    if any(q.get("form_unsicher") for q in fz): e["unsicher"] = True; e["grund"] = "nischen_fenster: " + next(q["form_unsicher"] for q in fz if q.get("form_unsicher"))
    return e


BODEN_REF = None      # --boden-referenz <json>: Bodenbericht der Referenzwolke (sonst aus referenz 'quelle' modelle/<obj>/audit/boden_dgm1.json)

# 25.11.2026 NULLPUNKT ODER MASSSTAB (Auftrag 'wer hat recht, woher der Rest'): d = Kette - Hand je Hoehenmass, Regression d = a + b * z_hand.
# a = gemeinsamer Nullpunkt (gegen den DGM1-Bodenvergleich pruefen), b = Hoehenmassstab (gegen DOM1-Laser beider Modelle pruefen). Mit den REINEN Handwerten:
# referenz_hand.json fuehrt unter 'hand_original' die Handwerte, die am 21.11. mit einem KETTEN-Verhaeltnis (x 1,034 ueber dem Galerie-Holm) 'berichtigt' wurden -
# diese berichtigten Sollwerte enthalten den Kettenmassstab (zirkulaer) und verstecken genau den Massstabsunterschied (1122zf: mit ihnen b -0,35 +- 0,30 %,
# mit den Originalen b +2,88 +- 0,17 %, a +0,14 +- 0,04 = DGM1-Paar +0,14).
REG_MIN_PAARE = 5        # Regression erst ab 5 Hoehenmassen (2 Parameter + 3 Freiheitsgrade)
REG_MIN_HEBEL_M = 10.0   # z-Spanne der Paare: darunter ist b nicht vom Nullpunkt zu trennen
REG_SIG = 3.0            # b gilt als Massstab, wenn |b| > 3 sigma_b (wie tauschtest TOL_K)
REG_EINIG = 2.0          # a und DGM1-Nullpunkt einig, wenn |a - z0| <= 2 x kombinierte Unsicherheit
REG_B_MIN = 0.002       # |b| darunter (0,1 m auf 50 m) ist kein Befund, auch bei verschwindender Streuung


def regression(z, d):
    """Kleinste Quadrate d = a + b z (ohne numpy) -> dict(a, b, sa, sb, rms, n, z_spanne) oder None."""
    n = len(z)
    if n < 3: return None
    mz = sum(z) / n; md = sum(d) / n; sxx = sum((x - mz) ** 2 for x in z)
    if sxx <= 0: return None
    b = sum((x - mz) * (y - md) for x, y in zip(z, d)) / sxx; a = md - b * mz
    s2 = sum((y - a - b * x) ** 2 for x, y in zip(z, d)) / max(1, n - 2)
    return dict(a=a, b=b, sa=(s2 * (1.0 / n + mz * mz / sxx)) ** 0.5, sb=(s2 / sxx) ** 0.5, rms=s2 ** 0.5, n=n, z_spanne=max(z) - min(z))


def hoehen_regression(erg, R, HOEHEN, belegt, A, rp_):
    """Nullpunkt/Massstab-Zerlegung der Hoehenabweichungen gegen die REINEN Handwerte (hand_original vor 'berichtigt'), mit unabhaengigen Quellen:
    Nullpunkt = DGM1-Bodenpaar (belegt), Massstab = DOM1-Laser an den Dachflaechen beider Modelle (audit/hoehe_gegen_dom1.json massstab_k).
    Die Handwerte sind KEIN Soll: Ergebnis ist nur, WER mit den amtlichen Quellen uebereinstimmt. -> dict oder None."""
    ro = {r["bauteil"]: r.get("hand_original") or {} for r in R.get("bauteile", [])}
    paare = []; berichtigt = []
    for e in erg:
        for k, v in (e.get("masse") or {}).items():
            if k not in HOEHEN or v.get("ist") is None or v.get("hand_annahme") or not isinstance(v.get("soll"), (int, float)): continue
            h = ro.get(e["bauteil"], {}).get(k, v["soll"])
            if k in ro.get(e["bauteil"], {}): berichtigt.append(f"{e['bauteil']}.{k} {v['soll']} -> Original {h}")
            paare.append((e["bauteil"] + "." + k, float(h), float(v["ist"])))
    if len(paare) < REG_MIN_PAARE: return None
    rg = regression([p[1] for p in paare], [p[2] - p[1] for p in paare])
    rb = regression([float(v["soll"]) for e in erg for k, v in (e.get("masse") or {}).items() if k in HOEHEN and v.get("ist") is not None and not v.get("hand_annahme") and isinstance(v.get("soll"), (int, float))],
                    [float(v["ist"]) - float(v["soll"]) for e in erg for k, v in (e.get("masse") or {}).items() if k in HOEHEN and v.get("ist") is not None and not v.get("hand_annahme") and isinstance(v.get("soll"), (int, float))])
    if not rg: return None
    out = dict(quelle="Regression d = a + b z gegen die reinen Handwerte (hand_original vor dem 'berichtigt' vom 21.11.); a gegen DGM1-Bodenpaar, b gegen DOM1-Laser beider Modelle",
               n=rg["n"], a_m=round(rg["a"], 3), a_sigma_m=round(rg["sa"], 3), b_prozent=round(100 * rg["b"], 2), b_sigma_prozent=round(100 * rg["sb"], 2), rms_m=round(rg["rms"], 3),
               z_spanne_m=round(rg["z_spanne"], 1), mit_berichtigten_sollwerten=None if not rb else dict(a_m=round(rb["a"], 3), b_prozent=round(100 * rb["b"], 2), b_sigma_prozent=round(100 * rb["sb"], 2), rms_m=round(rb["rms"], 3)),
               referenz_berichtigt=berichtigt, paare=[dict(mass=p[0], hand=p[1], kette=p[2], d=round(p[2] - p[1], 3)) for p in paare])
    t = [f"a {rg['a']:+.2f} +- {rg['sa']:.2f} m, b {100 * rg['b']:+.2f} +- {100 * rg['sb']:.2f} % (n {rg['n']}, rms {rg['rms']:.2f} m, z-Spanne {rg['z_spanne']:.0f} m)"]
    if berichtigt: t.append(f"{len(berichtigt)} Sollwerte waren mit einem Kettenverhaeltnis berichtigt - Original genutzt")
    mass_sig = rg["z_spanne"] >= REG_MIN_HEBEL_M and abs(rg["b"]) > max(REG_SIG * rg["sb"], REG_B_MIN); out["massstab_signifikant"] = mass_sig
    if belegt and belegt.get("wert_m") is not None:
        u = (rg["sa"] ** 2 + float(belegt.get("unsicherheit_m") or 0) ** 2) ** 0.5; ein = abs(rg["a"] - belegt["wert_m"]) <= REG_EINIG * u
        out["nullpunkt_dgm1_m"] = belegt["wert_m"]; out["nullpunkt_einig"] = ein
        t.append(f"Nullpunkt a {'EINIG mit' if ein else 'ANDERS als'} DGM1-Bodenpaar {belegt['wert_m']:+.2f} m")
    KD = lade(os.path.join(A, "hoehe_gegen_dom1.json")); RD = lade(os.path.join(os.path.dirname(rp_), "hoehe_gegen_dom1.json")) if rp_ else None
    if KD and RD and KD.get("massstab_k") and RD.get("massstab_k"):
        v_ = float(RD["massstab_k"]) / float(KD["massstab_k"]) - 1.0       # Hoehen Kette/Referenz laut Laser - 1 (k = Laser/Modell an Dachflaechen)
        gleich = mass_sig and (v_ > 0) == (rg["b"] > 0)
        out["dom1"] = dict(kette_k=KD["massstab_k"], kette_modell_minus_laser_m=KD.get("median_modell_minus_laser_m"), referenz_k=RD["massstab_k"],
                           referenz_modell_minus_laser_m=RD.get("median_modell_minus_laser_m"), kette_zu_referenz_prozent=round(100 * v_, 2), gleiche_richtung=gleich,
                           hinweis="DOM1-k auf steilen Daechern auch Dachbreite (tools/hoehe_gegen_dom1.py VORSICHT); naeher an 1 = mit dem Laser einig")
        t.append(f"DOM1-Laser: Kette k {KD['massstab_k']:.3f} ({KD.get('median_modell_minus_laser_m', 0):+.2f} m), Referenz k {RD['massstab_k']:.3f} ({RD.get('median_modell_minus_laser_m', 0):+.2f} m)")
        if mass_sig:
            naeher = "REFERENZ" if abs(float(RD["massstab_k"]) - 1) < abs(float(KD["massstab_k"]) - 1) else "KETTE"
            out["urteil_massstab"] = (f"Massstab: Kette-Hoehen {100 * rg['b']:+.1f} % gegen die Hand; Laser stuetzt die {naeher}" + (" (gleiche Richtung)" if gleich else " (Laser-Richtung anders - ungeklaert)"))
            t.append(out["urteil_massstab"])
    elif mass_sig: t.append("Massstab signifikant, aber DOM1-Bericht (audit/hoehe_gegen_dom1.json) fehlt fuer Kette oder Referenz - unabhaengig NICHT belegt")
    out["text"] = "; ".join(t)
    return out


def main():
    global BODEN_REF
    if "--boden-referenz" in sys.argv: i_ = sys.argv.index("--boden-referenz"); BODEN_REF = sys.argv[i_ + 1]; del sys.argv[i_:i_ + 2]
    obj = os.path.abspath(sys.argv[1]); od = os.path.dirname(obj); A = os.path.join(od, "audit"); R = lade(os.path.join(od, "referenz_hand.json"))
    if not R: print("keine referenz_hand.json"); return 3
    VB = lade(os.path.join(A, "vorbauten_auto.json")) or {}; UH = lade(os.path.join(A, "uhren_auto.json")) or {}; OE = lade(os.path.join(A, "oeffnungen_auto.json")) or {}
    FE = lade(os.path.join(A, "fenster_auto.json")) or {}; TOR = lade(os.path.join(A, "fenster_form_tor.json")) or {}; EL = lade(os.path.join(od, "elemente.json")) or []; txt = " ".join(e.get("element", "") for e in EL).lower()
    gal = [g["galerie"] for F in VB.get("fassaden", []) for g in F["gruppen"] if g.get("galerie")]
    ist = {}
    km = [(g["kanten_mass"], g) for F in VB.get("fassaden", []) for g in F["gruppen"] if (g.get("kanten_mass") or {}).get("kasten")]      # 21.11.2026: Masse aus den triangulierten Fotokanten gehen vor
    if km:
        k_, g_ = km[0]; K_ = k_["kasten"]; ist["galerie"] = dict(schwelle_unten=K_["z_unten"], holm_oben=K_["z_oben"], ausladung=k_["ausladung"], breite=K_["breite"], pfosten=len(k_.get("pfosten") or []), streben=(k_.get("konsolen") or {}).get("anzahl"))
        v = (g_.get("galerie") or {}).get("vordach")
        if v: ist["vordach"] = dict(traufe_z=v["z_traufe"], anschluss_z=v["z_anschluss"], ausladung=round(k_["ausladung"] + 0.25, 2))
    elif gal:
        g = gal[0]; wand = g["w_wand"] + 0.05
        ist["galerie"] = dict(schwelle_unten=g["z_boden"], holm_oben=g["z_holm"], ausladung=round(g["w"] - wand, 2), breite=round(g["u1"] - g["u0"], 2), pfosten=len(g["pfosten"]), streben=g.get("streben"))
        if g.get("vordach"): v = g["vordach"]; ist["vordach"] = dict(traufe_z=v["z_traufe"], anschluss_z=v["z_anschluss"], ausladung=round(v["w_traufe"] - wand, 2))
    uh = [u for F in UH.values() if isinstance(F, dict) for u in F.get("uhren", [])]
    if uh: ist["uhr"] = dict(durchmesser=uh[0]["d_aussen"], mitte_z=uh[0]["z"])
    fid_t = next((k for k, F in UH.items() if isinstance(F, dict) and F.get("uhren")), None)      # 26.11.2026 (Messfehler 1122zl): Referenz-Tor gehoert zur Stadtseite = Seite der Uhr; vorher die BREITESTE Oeffnung aller Waende (f01 Feldseite 4,72 gegen Hand f00 4,32)
    to = [o for k, F in OE.items() if isinstance(F, dict) and (fid_t is None or k == fid_t) for o in F.get("oeffnungen", []) if o.get("gebaut")] or [o for F in OE.values() if isinstance(F, dict) for o in F.get("oeffnungen", []) if o.get("gebaut")]
    if to:    # 21.11.2026: gleiches mit gleichem - breite/scheitel/kaempfer = LICHTE Oeffnung (Innenkante), scheitel_aussen = Aussenkante inkl. Gewaende (oeffnungen_aus_kanten 'aussenmass')
        o = max(to, key=lambda o: o.get("breite") or 0); ist["tor"] = dict(breite=o.get("breite"), scheitel=o.get("scheitel"), kaempfer=o.get("kaempfer"), scheitel_aussen=(o.get("aussenmass") or {}).get("scheitel"))
    if any(o.get("durchfahrt") for o in to): ist["tor_durchfahrt"] = {}
    for r in R["bauteile"]:
        if r["bauteil"] == "rundbogenfenster":
            fid_ = next((k for k, F in UH.items() if isinstance(F, dict) and F.get("uhren")), None)       # Seite der Uhr = Stadtseite (Referenz)
            z_ = r["masse"]["sohlbank_z"]; fz = [q for k, F in FE.items() if isinstance(F, dict) and (fid_ is None or k == fid_) for q in F.get("fenster", []) if abs(q["z0"] - z_) < 2.0]
            nb_ = lambda q: q.get("nische") or q          # 21.11.2026 tools/nischen_fenster.py: Nische als eigene Ebene - vorher galt die Fensteroeffnung (0,59 m) als 'Nische'
            if fz:
                ist["rundbogenfenster"] = dict(anzahl=len(fz), sohlbank_z=round(sum(nb_(q)["z0"] for q in fz) / len(fz), 2), nische_breite=round(max(nb_(q)["u1"] - nb_(q)["u0"] for q in fz), 2))
                ist["rundbogenfenster"]["_form"] = form_ist(fz, TOR, fid_)
    # 21.11.2026: Bauteile aus der Wolke (Kettenstufen wolke_rest -> koerper_auto.json, dach_profil_wolke -> dach_profil.json) - vorher nur Stichwort in elemente.json,
    # darum standen Treppenturm/Laterne/Ueberstand immer auf FEHLT, obwohl die Kette sie baut. Hier mit ihren gemessenen Massen.
    KA = lade(os.path.join(A, "koerper_auto.json")) or {}
    rd = [h for h in KA.get("haufen", []) if h.get("form") == "rund" and h.get("kreis") and h.get("urteil", "angenommen") != "verworfen"]
    if rd:
        h = max(rd, key=lambda h: h.get("punkte", 0)); U_ = h.get("umriss") or {}
        if U_.get("gueltig"): ist["treppenturm"] = dict(radius=U_.get("r_schaft", U_["r"]), traufe=U_.get("traufe") or h["kasten"][5], _quelle="foto")   # tools/rund_aus_umriss.py
        else: ist["treppenturm"] = dict(radius=h["kreis"]["r"], traufe=h["kasten"][5], _quelle="wolke")
    DP = lade(os.path.join(A, "dach_profil.json")) or {}; sch = DP.get("scheiben") or []
    if len(sch) >= 4 and DP.get("wand_halb"):
        wh = DP["wand_halb"]; s_ = float(DP.get("schritt", 0.5))
        unten = [s for s in sch if s[0] <= sch[0][0] + 2.0]                 # Traufzone: die untersten 2 m des Dachprofils
        ue = [sorted([-s[1] - wh[0], s[2] - wh[0], -s[3] - wh[1], s[4] - wh[1]])[1:3] for s in unten]   # je Scheibe die zwei mittleren Seiten (robust gegen eine schiefe Seite)
        ist["zeltdach_ueberstand"] = dict(ueberstand=round(max(sum(x) / 2 for x in ue), 2), _quelle="wolke")
        br =[(s[0], (s[2] - s[1] + s[4] - s[3]) / 4) for s in sch]; obere = [b for b in br if b[0] >= (br[0][0] + br[-1][0]) / 2]
        if obere:
            i_h = min(range(len(obere)), key=lambda i: obere[i][1]); hals = obere[i_h]
            kr = next((b for b in obere[i_h + 1:] if b[1] > 1.2 * hals[1]), None)   # Krempe = erste Verbreiterung > 20 % ueber dem schmalsten Hals
            if kr: ist["laterne"] = dict(spitze_z=round(br[-1][0] + s_ / 2, 2), krempe_z=kr[0], _quelle="wolke")
    TF = DP.get("traufe_foto") or {}           # 21.11.2026 tools/traufe_aus_fotos.py (Kettenstufe bauplan_traufe_foto): Ueberstand aus triangulierten Fotokanten geht vor (Median der gemessenen Seiten)
    tg = [E for E in (TF.get("seiten") or {}).values() if E.get("gueltig") and E.get("ueberstand") is not None] if TF.get("gueltig") and TF.get("angenommen") is not False else []
    if tg: ist["zeltdach_ueberstand"] = dict(ueberstand=round(float(__import__("statistics").median([E["ueberstand"] for E in tg])), 2), _quelle="foto")
    SF = DP.get("spitze_foto") or {}          # 21.11.2026 tools/spitze_aus_umriss.py (Kettenstufe bauplan_spitze_umriss): Spitze/Krempe aus der Himmelskante der Fotos gehen vor
    if SF.get("gueltig") and SF.get("spitze_z") is not None: ist["laterne"] = dict(spitze_z=SF["spitze_z"], krempe_z=SF.get("krempe_z"), _quelle="foto")
    ug = [e for e in EL if e.get("pfosten_je_seite") is not None and "umgang" in e.get("element", "").lower()]   # 21.11.2026: Umgang aus tools/umgang_aus_fotos.py (Beleg mit gezaehlter Pfostenzahl)
    if ug: ist["umgang"] = dict(pfosten_je_seite=ug[0]["pfosten_je_seite"])
    for k, w in (("laterne", "laterne"), ("treppenturm", "treppenturm"), ("umgang", "umgang"), ("eckquader", "eckquader"), ("zeltdach_ueberstand", "ueberstand")):
        if w in txt: ist.setdefault(k, {})
    for r in R["bauteile"]:                                                     # 21.11.2026 spaet: FORM je Bauteil mit Formnamen (rundbogen/spitzbogen/...), nicht nur Hoehe/Anzahl
        sf = soll_form(r["bauteil"])
        if sf and r["bauteil"] in ist and "_form" not in ist[r["bauteil"]] and r["bauteil"] != "tor": ist[r["bauteil"]]["_form"] = dict(ist=None, grund="Form nicht gemessen")
    erg = []; n_passt = 0
    for r in R["bauteile"]:
        b = r["bauteil"]; t = float(r.get("toleranz_m", 0.3))
        if b not in ist: erg.append(dict(bauteil=b, urteil="FEHLT", soll=r["masse"])); continue
        ab = {}; q_ = ist[b].get("_quelle", "foto")    # 21.11.2026 KERNMETHODE: Masse nur aus der Wolke zaehlen als VORLAEUFIG (Quelle je Bauteil)
        ann = r.get("hand_annahme") or {}              # 21.11.2026: Handwerte, die die Handquelle selbst als ANNAHME fuehrt und die ein Fotobeleg widerlegt - angezeigt, nicht geurteilt
        for k, s in r["masse"].items():
            i = ist[b].get(k)
            if k in ann: ab[k] = dict(soll=s, ist=i, ok=True, hand_annahme=ann[k]); continue
            if i is None: ab[k] = dict(soll=s, ist=None, ok=False); continue
            ok = abs(float(i) - float(s)) <= (t if k not in ("anzahl", "pfosten", "streben", "pfosten_je_seite") else 0)
            ab[k] = dict(soll=s, ist=i, ok=ok)
        sf = soll_form(b); fi_ = ist[b].get("_form")
        if sf and fi_ is not None:          # Formfamilie: gebaute Form aller gezaehlten Umrisse UND Form-Tor an den Einzelfotos (tools/fenster_form_tor.py)
            ab["form"] = dict(soll=sf, ist=fi_.get("ist"), ok=fi_.get("ist") == sf and not fi_.get("tor_falsch") and not fi_.get("unsicher"), grund=fi_.get("grund"))
            if fi_.get("hinweis"): ab["form"]["hinweis"] = fi_["hinweis"]
        u = "PASST" if all(x["ok"] for x in ab.values()) else "FALSCH"; n_passt += u == "PASST"; erg.append(dict(bauteil=b, urteil=u, masse=ab, quelle=q_))
        if ann and u == "PASST": erg[-1]["hinweis"] = "ohne Handannahme(n): " + ", ".join(f"{k} Hand {r['masse'][k]} / Kette {ist[b].get(k)}" for k in ann if k in r["masse"])
    for e in erg:
        z = f"{e['urteil']:6s} {e['bauteil']:20s}" + ("  [nur Wolke - vorlaeufig]" if e.get("quelle") == "wolke" else "")
        if e["urteil"] == "FALSCH": z += "  " + ", ".join(f"{k} {v['ist']} statt {v['soll']}" for k, v in e["masse"].items() if not v["ok"])
        print(z)
    # 24.11.2026 HOEHENBEZUG (Nutzer: "tief ueberpruefen, ob wir konvergieren"): Kette 1122 lag gegen dieselbe Referenz im Median +0,56 m hoeher als Kette 1120
    # (z-Null der Ausrichtung; laut DGM1-Probe liegt eher die Hand zu tief). Ein gemeinsamer Versatz ist EIN Befund, kein Fehler je Bauteil: zusaetzlich
    # bezugsbereinigt urteilen (Median der Hoehenabweichungen abziehen, ab 5 Hoehenmassen). Das Haupturteil 'passt' bleibt unveraendert (absolut).
    HOEHEN = set(R.get("hoehen_masse") or ("schwelle_unten", "holm_oben", "traufe_z", "anschluss_z", "mitte_z", "scheitel", "scheitel_aussen", "kaempfer", "sohlbank_z", "spitze_z", "krempe_z", "traufe"))
    dz = sorted(float(v["ist"]) - float(v["soll"]) for e in erg for k, v in (e.get("masse") or {}).items()
                if k in HOEHEN and v.get("ist") is not None and not v.get("hand_annahme") and isinstance(v.get("soll"), (int, float)))
    tol = {r["bauteil"]: float(r.get("toleranz_m", 0.3)) for r in R["bauteile"]}

    def urteile_mit(bz):
        """Urteil je Bauteil, wenn von jeder Hoehe (HOEHEN) der Bezug bz abgezogen wird; andere Masse wie absolut."""
        u_ = {}
        for e in erg:
            if e["urteil"] == "FEHLT": u_[e["bauteil"]] = "FEHLT"; continue
            ok = all((abs(float(v["ist"]) - bz - float(v["soll"])) <= tol[e["bauteil"]]) if (k in HOEHEN and v.get("ist") is not None and not v.get("hand_annahme") and isinstance(v.get("soll"), (int, float))) else v["ok"]
                     for k, v in e["masse"].items())
            u_[e["bauteil"]] = "PASST" if ok else "FALSCH"
        return u_, sum(1 for x in u_.values() if x == "PASST")
    bezug = None; n_frei = None; urteile_frei = {}
    if len(dz) >= 5:
        bezug = round((dz[(len(dz) - 1) // 2] + dz[len(dz) // 2]) / 2, 3); urteile_frei, n_frei = urteile_mit(bezug)
        print(f"HOEHENBEZUG (statistisch, aus den Handwerten - KEIN Beleg): Kette liegt im Median {bezug:+.2f} m gegen die Hand ({len(dz)} Hoehenmasse, Spanne {dz[0]:+.2f}..{dz[-1]:+.2f}); so bereinigt passen {n_frei} von {len(erg)}"
              + ("" if abs(bezug) <= 0.15 else "  -> gemeinsamer Hoehenversatz? Beleg nur ueber den Boden beider Rahmen (HOEHENBEZUG BELEGT)"))
    # 25.11.2026 BELEGTER HOEHENBEZUG (Auftrag 'wer hat recht, ohne Handwerte'): der Median oben zieht die Abweichung ab, die er erklaeren soll (zirkulaer). Unabhaengig
    # belegt wird der z-Null-Unterschied nur am Boden: tools/boden_dgm1.py misst den Strassenboden der Kettenwolke (audit/boden_dgm1.json) und den der Wolke, in der die
    # Handreferenz gemessen wurde (modelle/<quelle>/audit/boden_dgm1.json, Objekt aus referenz 'quelle'), je gegen DGM1; Paar in gemeinsamen Zellen -> DGM1-Fehler faellt heraus.
    # Gemessen 1122zd: Kette -0,14, Handrahmen schwab_v3 -0,32, Paar +0,14 +-0,01 m (45 Zellen) -> vom Median +0,41 sind nur +0,14 z-Null; der Rest ist je Bauteil.
    import re
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import boden_dgm1 as BD
    m_ = re.search(r"modelle/([^/\s]+)/", R.get("quelle", "")); rp_ = BODEN_REF or (os.path.join(os.path.dirname(os.path.dirname(od)), "modelle", m_.group(1), "audit", "boden_dgm1.json") if m_ else None)
    BK, BR = lade(os.path.join(A, "boden_dgm1.json")), (lade(rp_) if rp_ else None); belegt = None; n_bel = None; urteile_bel = {}
    if BK and BR and BK.get("versatz_m") is not None and BR.get("versatz_m") is not None:
        p_ = BD.paar(BK, BR)
        if p_: belegt = dict(wert_m=p_["versatz_m"], unsicherheit_m=p_["unsicherheit_m"], art=f"paarweise in {p_['gemeinsame_zellen']} gemeinsamen offenen DGM1-Zellen (DGM1-Fehler faellt heraus)")
        else: belegt = dict(wert_m=round(BK["versatz_m"] - BR["versatz_m"], 3), unsicherheit_m=round((BK["unsicherheit_m"] ** 2 + BR["unsicherheit_m"] ** 2 + 2 * 0.15 ** 2) ** 0.5, 3),
                            art="Differenz der Einzelversaetze (keine gemeinsamen Zellen; ANNAHME DGM1 +-0,15 m je Wolke)")
        belegt.update(quelle="tools/boden_dgm1.py: Strassenboden der Wolke gegen DGM1 (amtlich, unabhaengig von den Handwerten)", kette_boden_m=BK["versatz_m"], referenz_boden_m=BR["versatz_m"],
                      referenz_bericht=os.path.relpath(rp_, os.path.dirname(os.path.dirname(od))) if rp_ else None)
        urteile_bel, n_bel = urteile_mit(belegt["wert_m"]); rest_ = None if bezug is None else round(bezug - belegt["wert_m"], 3); belegt["rest_median_m"] = rest_
        print(f"HOEHENBEZUG BELEGT (DGM1-Boden beider Rahmen): Kette - Referenzrahmen {belegt['wert_m']:+.2f} +- {belegt['unsicherheit_m']:.2f} m ({belegt['art']}; Kette {BK['versatz_m']:+.2f}, "
              f"Referenz {BR['versatz_m']:+.2f} m gegen DGM1); so bereinigt passen {n_bel} von {len(erg)}" + ("" if rest_ is None else f"; Rest des Medians {rest_:+.2f} m ist KEIN z-Null-Befund (je Bauteil)"))
    else: print("HOEHENBEZUG NICHT BELEGT: " + ("audit/boden_dgm1.json der Kette fehlt (Stufe tor_boden_dgm1)" if not BK else f"Bodenbericht der Referenz fehlt ({rp_})") + " - der statistische Median ist kein Beleg")
    reg = hoehen_regression(erg, R, HOEHEN, belegt, A, rp_)
    if reg:
        print("HOEHENBEZUG NULLPUNKT/MASSSTAB: " + reg["text"])
    n_wolke = sum(1 for e in erg if e["urteil"] == "PASST" and e.get("quelle") == "wolke")
    print(f"HANDSTAND ERREICHT: {n_passt} von {len(erg)} Bauteilen passen ({100 * n_passt / len(erg):.0f} %), davon {n_passt - n_wolke} aus Fotos, {n_wolke} nur aus der Wolke (vorlaeufig)")
    json.dump(dict(referenz=R["quelle"], passt=n_passt, passt_nur_wolke=n_wolke, gesamt=len(erg), hoehenbezug_m=bezug, hoehenbezug_art="statistisch: Median der Hoehenabweichungen gegen die Hand (zirkulaer, kein Beleg)", passt_bezugsfrei=n_frei, urteile_bezugsfrei=urteile_frei,
                   hoehenbezug_belegt=belegt, passt_bezug_belegt=n_bel, urteile_bezug_belegt=urteile_bel, hoehenbezug_regression=reg, bauteile=erg), open(os.path.join(A, "hand_vergleich.json"), "w"), indent=1, ensure_ascii=False)
    import time, subprocess      # 21.11.2026 (Nutzer: "Loggst du deine ganzen Versuche mit, dass wir das spaeter nochmal nachspielen koennen?"): Verlauf je Lauf mit git-Stand
    try: rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=od).stdout.strip()
    except Exception: rev = "?"
    with open(os.path.join(A, "hand_vergleich_verlauf.jsonl"), "a") as f_:
        f_.write(json.dumps(dict(zeit=time.strftime("%Y-%m-%d %H:%M"), git=rev, hoehenbezug_m=bezug, passt_bezugsfrei=n_frei, hoehenbezug_belegt_m=(belegt or {}).get("wert_m"), passt_bezug_belegt=n_bel, passt=n_passt, passt_nur_wolke=n_wolke, gesamt=len(erg), urteile={e["bauteil"]: e["urteil"] for e in erg},
                                 daneben={e["bauteil"]: {k: [v["ist"], v["soll"]] for k, v in e["masse"].items() if not v["ok"]} for e in erg if e["urteil"] == "FALSCH"}), ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__": sys.exit(main())
