#!/usr/bin/env python3
"""dreiervergleich.py - N Modell-STL eines Objekts mit DEMSELBEN Fotosatz, DENSELBEN Kameras und DEMSELBEN Bildbereich je Zone gegen die Fotokanten
messen (Foto-F1 je Zone) - wie das Bestand-Tor, nur fuer beliebig viele Staende nebeneinander (28.11.2026, Nutzer: V3-Handmodell, Bestand 24.11.,
Kette 1128i gegen die Fotokanten abgleichen; FOTO ENTSCHEIDET, kein Modell ist Sollwert).

Wiederverwendet (nichts dupliziert): bestand_tor.zonen_einfrieren / teile_ausschneiden / zonen_f1 / f1_von (Zonen aus der Erkennung, eingefrorene
Kaesten des Bestands haben Vorrang), teil_fotoform.main (Messung, GPU).
Abweichungen vom Tor (alle drei machen den Vergleich FAIR, nicht lockerer):
- sigma_fest an (Metrik v3): Fotokanten je Foto aus EINEM Referenz-STL (--sigma_ref), sonst aendert jedes Modell die Canny-Glaettung und damit die
  Fotokanten (foto_diff._dmed_fest, Befund 11.11.). Alle Modelle werden an denselben Fotokanten gemessen.
- Bildbereich = VEREINIGUNG der Zonen-Teile ALLER Modelle (--bereich_von auf einen Ordner mit je Zone allen Teilen zusammen): ein Modell, das in der
  Zone etwas weglaesst, bekommt den Recall-Verlust (Schrumpf-Falle, L38); ein Modell ohne Teil in der Zone wird als Phantom im Bereich der anderen gemessen.
- Fotosatz je Zone = eingefrorener Satz (Bestand) bzw. Ansichten + Fassadenfotos (Erkennung), fuer alle Modelle gleich.
Urteil je Zone: gepaart ueber die gemeinsamen Fotos, Sieger = hoechste mittlere F1; 'klar' wenn Abstand zum Zweiten > k x Standardfehler der
gepaarten Differenz (k = 2 wie bestand_tor). Praezision niedrig = erfundene Form (rot), Recall niedrig = fehlende Form (gelb).

Aufruf (GPU, venv-seg; > 5 min -> tools/job_start.sh):
  tools/py seg tools/versuche/dreiervergleich_1128/dreiervergleich.py --objekt <haupt>/modelle/<obj>/objekt.json --stl v3=A.stl --stl kette=B.stl ...
      --aus /media/oem/rcdaten/tmp/<ordner> [--sigma_ref kette] [--fotos 8] [--nur_zonen a,b] [--nur_auswerten]
Ausgaben in --aus: zonen.json, teile/<stl>/, teile/_vereinigt/, mess_<stl>.json (teil_fotoform-Bericht), bilder/<stl>/, ergebnis.json, ergebnis.txt.
Das Objektverzeichnis wird NUR gelesen; teil_fotoform braucht <R0>/modelle/<name>/objekt.json -> Spiegel-Objekt _dv_<obj> (nur objekt.json mit
absoluten Pfaden, Kameras ueber masstabelle-Ordner des Originals), wird am Ende entfernt.
"""
import sys, os, re, json, argparse, shutil, atexit, glob
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(os.path.dirname(HIER)); R0 = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import bestand_tor as BT


def zonen_bestimmen(od, daten, n, bestand_p):
    """Zonen der Erkennung (audit/neben_details.json) + eingefrorene Bestand-Zonen (Vorrang, gleicher Kasten + Fotosatz wie das Tor)."""
    import zonen_namen_pruefen as ZN
    Z = BT.zonen_einfrieren(od, daten, n)
    B = BT.bestand_lesen(bestand_p) or {}; BZ = {z: e for z, e in (B.get("zonen") or {}).items() if e.get("geo") and e.get("fotos")}
    Z, umb = ZN.zonen_zuordnen(Z, BZ)                                             # 29.11.2026: Zuordnung ueber den Kasten, nicht den Namen
    quelle = {z: ("bestand (eingefroren)" if z in BZ else "erkennung") for z in Z}
    for a_, b_ in umb.items(): quelle[b_] = quelle[b_] + f" (erkannt als {a_})"
    return Z, quelle


def zonen_aus_modell(ods, ref_stl, daten, n, schon, achsen_aus_stl=False):
    """29.11.2026 (Abdeckungs-Tor, Tuermchenhaube ohne Zone): Zonen aus der GEBAUTEN Geometrie (tools/endmodell_tor.zonen_ableiten: koerper_auto-Teile inkl. Dach/Haube
    der Rundkoerper, elemente.json) fuer einen oder mehrere Objektordner (alt/neu); gleicher Name in mehreren Ordnern -> Vereinigung (rund: groesster Radius,
    weitester Hoehenbereich), damit alle Modelle im SELBEN Bereich gemessen werden. Schon vorhandene Zonen (Saat/Bestand) bleiben. -> {zone: dict(geo, fotos, herkunft)}.
    03.12.2026 achsen_aus_stl (nur Rueckfall ohne Erkennung/Bestand): Rundbauteile aus elemente.json (r + Hoehe, ohne Lage) bekommen ihre Achsen aus dem
    Referenz-STL (endmodell_tor.rund_achsen) statt einer Grundriss-Scheibe. Standard aus = bisherige Zonen (--zonen_modell bitgleich)."""
    import endmodell_tor as ET
    obj = json.load(open(os.path.join(ods[0], "objekt.json"))); bbox, ztop = ET.modell_rahmen(ref_stl, obj); out = {}
    T_ = None
    if achsen_aus_stl:
        import neben_details as ND
        fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0; T_ = ND.stl_laden(ref_stl, fk).reshape(-1, 3, 3)
    for od in ods:
        for z, e in ET.zonen_ableiten(od, daten, bbox, ztop, stl_dreiecke=T_).items():
            if z in schon: continue
            if e["geo"]["art"] == "rund" and z not in out:                # gleiches Koerperteil mit leicht verschobener Achse (Name aus gerundeter Lage) -> gleiche Zone
                gl = [k for k, v in out.items() if v["geo"]["art"] == "rund" and k.rsplit("_", 1)[-1] == z.rsplit("_", 1)[-1]
                      and np.hypot(*(np.asarray(v["geo"]["achse"][:2]) - np.asarray(e["geo"]["achse"][:2]))) < 0.5 * min(v["geo"]["r"], e["geo"]["r"])]
                if gl: z = gl[0]
            if z in out and out[z]["geo"]["art"] == e["geo"]["art"] == "rund":
                g = out[z]["geo"]; g["r"] = max(g["r"], e["geo"]["r"]); g["z0"] = min(g["z0"], e["geo"]["z0"]); g["z1"] = max(g["z1"], e["geo"]["z1"])
            elif z not in out: out[z] = dict(e, herkunft=f"modell {os.path.basename(os.path.dirname(os.path.dirname(od)))}: {e.get('herkunft')}")
    F = ET.fotos_vorrat(ods[0], daten, out, n)            # 03.12.2026: endmodell_tor.fotos_waehlen -> fotos_vorrat (geometrischer Vorrat, gleiche Ausgabe)
    for z in out: out[z]["fotos"] = F.get(z) or []
    return out


def spiegel_objekt(objp):
    """<R0>/modelle/_dv_<obj>/objekt.json mit absoluten Pfaden (Original bleibt unberuehrt)."""
    obj = json.load(open(objp)); od = os.path.dirname(os.path.abspath(objp)); r_orig = os.path.dirname(os.path.dirname(od))
    for k in ("stl", "masstabelle", "elemente", "audit", "fotos_dir"):
        if isinstance(obj.get(k), str) and not os.path.isabs(obj[k]): obj[k] = os.path.join(r_orig, obj[k])
    obj["masstabelle"] = os.path.join(od, "masstabelle.json")      # k_datei: zweiter Suchort = Ordner der Masstabelle = Original-Objektordner (Kameras)
    obj["generator"] = "false"                                     # nie bauen (Teile kommen aus --teile_dir)
    nm = f"_dv_{os.path.basename(od)}_{os.getpid()}"; sd = os.path.join(R0, "modelle", nm)   # je Prozess eigener Spiegel (parallele Laeufe je STL-Teilmenge)
    os.makedirs(sd, exist_ok=True); json.dump(obj, open(os.path.join(sd, "objekt.json"), "w"), indent=1, ensure_ascii=False)
    atexit.register(shutil.rmtree, sd, True)
    return nm, obj


def stl_zusammen(pfade, ziel):
    """Binaere STL aneinanderhaengen (Vereinigung der Zonen-Teile aller Modelle = gemeinsamer Bildbereich)."""
    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); A = []
    for p in pfade:
        raw = open(p, "rb").read(); n = int(np.frombuffer(raw[80:84], "<u4")[0]); A.append(np.frombuffer(raw, dt, count=n, offset=84))
    A = np.concatenate(A) if A else np.zeros(0, dt)
    with open(ziel, "wb") as fh: fh.write(b"\0" * 80 + np.uint32(len(A)).tobytes() + A.tobytes())


def vorbelegt_(td, p, Z, k, nm):
    """03.12.2026 EINPFLANZUNG AM TEIL (tests/schleife_einpflanzen.py --teile_aus, Lauf-1-Lehre Schwabentor): der Teile-Ordner ist vorbelegt (einpflanzung.json mit
    sha1 des Gesamt-STL). Die Frische-Pruefung (30.11.) haette ihn ohne Marke geloescht und aus dem Gesamt-STL NEU geschnitten -> Einpflanzung weg (Lauf 1: 0/4,
    still). Passt der Inhalt des STL zum Vermerk und liegt je Zone ein Teil da: Marke setzen = Teile gelten als frisch. Sonst laute WARNUNG (dann neu geschnitten)."""
    import stufen_cache as SC, hashlib
    vb = os.path.join(td, "einpflanzung.json")
    if not os.path.exists(vb) or SC.ist_frisch(td, k)[0]: return False
    V = json.load(open(vb)); sha = hashlib.sha1(open(p, "rb").read()).hexdigest()
    fehlt = [z for z in Z if not os.path.exists(os.path.join(td, z + ".stl")) and z in (V.get("teile") or [])]
    if V.get("gesamt_sha1") == sha and not fehlt:
        SC.merken(td, k, dict(stl=p, vorbelegt=vb)); print(f"{nm}: Zonen-Teile VORBELEGT (Einpflanzung am Teil, {len(V.get('teile') or [])} Teile) - nicht neu geschnitten", flush=True); return True
    print(f"WARNUNG {nm}: einpflanzung.json passt nicht ({'STL-Inhalt anders' if V.get('gesamt_sha1') != sha else 'Teile fehlen: ' + ', '.join(fehlt[:5])}) -> Teile werden "
          f"NEU geschnitten, die Einpflanzung am Teil geht verloren", flush=True); return False


def messen_alle(a, nm_obj, Z, stls):
    import teil_fotoform as TF, stufen_cache as SC
    obj_lok = json.load(open(os.path.join(R0, "modelle", nm_obj, "objekt.json")))
    td0 = os.path.join(a.aus, "teile"); tv = os.path.join(td0, "_vereinigt"); os.makedirs(tv, exist_ok=True)
    # 30.11.2026 (Befund UH1: Zwischenstaende nach Existenz wiederverwendet -> Uhr-Variante 3 Laeufe auf der Messung vom 29.11.): jede Stufe hier nur wiederverwenden,
    # wenn ihre Eingaben (STL-INHALT, Zonen, Fotosatz, Code-Stand) gleich sind (stufen_cache.frische_schluessel, Marke *.frische.json); sonst entfernen + neu.
    zj = json.loads(json.dumps(Z, sort_keys=True, default=str)); code = ("teil_fotoform.py", "foto_diff.py", "bestand_tor.py")
    k_teil = {}
    for nm, p in stls.items():
        td = os.path.join(td0, nm)
        if a.nur_messen and nm not in a.nur_messen.split(","): continue          # 29.11.2026: nur die zu messenden STL schneiden (Bestand-STL 178 MB nicht neu laden)
        k_teil[nm] = SC.frische_schluessel(ein=[p], code=code, werte=dict(stufe="teile", zonen=zj))
        vorbelegt_(td, p, Z, k_teil[nm], nm)
        if not (SC.frisch_oder_weg(td, k_teil[nm], f"{nm}: Zonen-Teile") and glob.glob(os.path.join(td, "*.stl"))):
            n = BT.teile_ausschneiden(p, obj_lok, Z, td); print(f"{nm}: {n} Zonen-Teile ausgeschnitten", flush=True); SC.merken(td, k_teil[nm], dict(stl=p))
    alle_m = a.vereinigt_aus.split(",") if a.vereinigt_aus else sorted(d for d in os.listdir(td0) if d != "_vereinigt" and os.path.isdir(os.path.join(td0, d)))   # alle je geschnittenen Modelle (auch aus parallelen Teillaeufen)
    for z in Z:
        pp = [os.path.join(td0, nm, z + ".stl") for nm in alle_m if os.path.exists(os.path.join(td0, nm, z + ".stl"))]
        zv = os.path.join(tv, z + ".stl"); kv = SC.frische_schluessel(ein=pp, werte=dict(stufe="vereinigt"))
        if pp and not SC.frisch_oder_weg(zv, kv, f"vereinigt {z}"): stl_zusammen(pp, zv); SC.merken(zv, kv)   # gleiche Teile -> nie waehrend eines parallelen Teillaufs ueberschreiben
    zz = [z for z in Z if os.path.exists(os.path.join(tv, z + ".stl"))]
    if not zz and k_teil: return 0                                            # 03.12.2026: Aufrufer meldet FEHLER (vorher still 'teil_fotoform 0 Zonen x 0 Fotos'); Pod-Vorstufe (nichts geschnitten) wie bisher
    alle = []
    for z in (getattr(a, "_Z_alle", None) or zz): alle += [f for f in (getattr(a, "_Z_alle", None) or Z)[z]["fotos"] if f not in alle]   # --fotos_alle_zonen: Fotosatz wie der Volllauf
    sd = os.path.join(a.aus, "sigma"); os.makedirs(sd, exist_ok=True)
    rp = os.path.join(sd, "ref.stl"); kr = SC.frische_schluessel(ein=[stls[a.sigma_ref]], werte=dict(stufe="sigma_ref"))
    if not SC.frisch_oder_weg(rp, kr, "sigma/ref.stl"): shutil.copyfile(stls[a.sigma_ref], rp); SC.merken(rp, kr, dict(quelle=a.sigma_ref))   # dmed_* sind je ref-sha geschluesselt (foto_diff._dmed_fest)
    print(f"{len(zz)} Zonen, {len(alle)} Fotos, Fotokanten fest aus {a.sigma_ref}", flush=True)
    if getattr(a, "nur_schneiden", False): print("NUR SCHNEIDEN: Zonen-Teile/Bildbereich/Fotokanten-Referenz stehen, keine Messung", flush=True); return len(zz)
    for nm in (a.nur_messen.split(",") if a.nur_messen else list(stls)):
        p = stls[nm]; mp = os.path.join(a.aus, f"mess_{nm}.json")
        tv_k = [SC.frische_schluessel(ein=[os.path.join(tv, z + ".stl")]) for z in zz]
        kd_ = os.path.join(os.path.dirname(obj_lok.get("masstabelle") or ""), "messprotokoll")      # Kameras je Foto (K-<foto>.json) gehoeren zur Eingabe
        tf_arg = []; nfs = bool(getattr(a, "nur_fotosatz", False))   # 03.12.: Aufrufer mit eigenem Namespace (test_mess_frische) kennen das Feld nicht
        if nfs:   # 02.12.2026 KET52: Urteil nur im Fotosatz -> auch nur dort messen (teil_fotoform --teil_fotos), gleiche Zahlen fuer den Fotosatz
            tfp = os.path.join(a.aus, f"teil_fotos_{nm}.json"); json.dump({z: Z[z]["fotos"] for z in zz}, open(tfp, "w")); tf_arg = ["--teil_fotos", tfp]
        km = SC.frische_schluessel(ein=[p] + [os.path.join(kd_, f"K-{f}.json") for f in alle], code=code, werte=dict(stufe="mess", zonen=zz, fotos=alle, ref=kr, teile=k_teil.get(nm), vereinigt=tv_k, stoermaske=a.stoermaske, objekt=a._objekt, **({"nur_fotosatz": True} if nfs else {})))
        if SC.frisch_oder_weg(mp, km, f"{nm}: Messung"): continue
        tm_ = mp + ".tmp.teil"                                              # Fortsetzungsstand von teil_fotoform: nur zum selben Schluessel
        if os.path.exists(tm_) and not SC.ist_frisch(tm_, km)[0]:
            for q in (mp + ".tmp", tm_, SC.marke(tm_)):
                if os.path.exists(q): os.remove(q)
            print(f"{nm}: Fortsetzungsstand verworfen (andere Eingaben)", flush=True)
        if not os.path.exists(tm_): SC.merken(tm_, km)                     # Marke vor dem Lauf: ein abgebrochener Lauf setzt nur mit gleichem Schluessel fort
        arg = [nm_obj, "--teile_dir", os.path.join(td0, nm), "--nur", ",".join(zz), "--fotos", ",".join(alle), "--stl", p, "--sigma_fest", "an", "--sigma_dir", sd,
               "--bereich_von", tv, "--aus", mp + ".tmp", "--bilder", "--bilder_dir", os.path.join(a.aus, "bilder", nm),
               "--stoermaske", a.stoermaske, "--stoermaske_objekt", a._objekt] + tf_arg   # 29.11.2026: Masken des ORIGINALS (Spiegel-Objekt heisst _dv_<obj>_<pid>)
        print(f"== {nm}: teil_fotoform {len(zz)} Zonen x {len(alle)} Fotos", flush=True)
        erg = TF.main(arg); json.dump(erg, open(mp, "w"), ensure_ascii=False); SC.merken(mp, km, dict(stl=p, fotos=len(alle), zonen=len(zz)))
        for q in (mp + ".tmp", tm_, SC.marke(tm_)):
            if os.path.exists(q): os.remove(q)
    return len(zz)


def praezision_zone(je, gem):
    """PRAEZISION EINER ZONE nur ueber die Fotos, in denen das Modell dort ueberhaupt Kanten hat (29.11.2026).
    Vorher: Mittel der Foto-Praezisionen ueber ALLE Fotos - ein Foto ohne Modellkante (mk_px 0: Schlitz 0,12 m, 7-cm-Gewaende unter der Knickschwelle) zaehlte als
    Praezision 0 = 'erfundene Form', obwohl dort GAR NICHTS gebaut sichtbar ist (Praezision undefiniert; der F1 0 straft es als fehlende Form ueber den Recall).
    Befund Kette 1128i fenster_f03/_2: 'P 0,31/0,23' = 15 bzw. 14 Fotos mit mk_px 0; ueber die Fotos MIT Modellkante 0,69/0,58, pixelgewichtet 0,75/0,54 (V3 0,71/0,63).
    je = teil_fotoform-Eintraege {foto: {praez, mk_px, ...}}, gem = beurteilbare Fotos. Liefert dict(praez, praez_alle, praez_pixel, praez_se, n_mit_kante)."""
    E = [je[f] for f in gem if isinstance(je.get(f), dict) and "praez" in je[f]]
    alle = [float(x["praez"]) for x in E]
    mk = [(float(x["praez"]), float(x.get("mk_px", 1))) for x in E if float(x.get("mk_px", 1)) > 0]   # ohne mk_px (alter Bericht): wie bisher mitzaehlen
    p = np.array([v for v, _ in mk]); w = np.array([m for _, m in mk])
    return dict(praez=round(float(p.mean()), 3) if len(p) else None, praez_alle=round(float(np.mean(alle)), 3) if alle else None,
                praez_pixel=round(float((p * w).sum() / w.sum()), 3) if len(p) and w.sum() > 0 else None,
                praez_se=round(float(p.std(ddof=1) / np.sqrt(len(p))), 3) if len(p) > 1 else None, n_mit_kante=len(p))


def familie_von(zone):
    """Formfamilie einer Zone = Name ohne Fassaden-/Laufnummer ('fenster_f03_2' -> 'fenster', 'fenster_tuer_f04' -> 'fenster_tuer', 'uhr_f00' -> 'uhr')."""
    return re.sub(r"_f\d+(_\d+)?$", "", zone)


def familien_ausreisser(zonen, modell, k=2.0, min_fotos=3, min_zonen=3):
    """FAMILIEN-AUSREISSER-TOR (Methode vergleich-am-foto.md Punkt 3, 29.11.2026): gleichartige Zonen am selben Haus vergleichen, ohne Handmodell.
    Je Zone die Praezision ueber die Fotos MIT Modellkante (praezision_zone). Eine Zone ist AUSREISSER (= Form am Foto nicht belegt, als ANNAHME melden / nicht
    bauen), wenn ihre Praezision um mehr als k x ihren Standardfehler UND um mehr als 3 x die robuste Streuung der Familie (1,4826 x MAD der anderen Zonen)
    unter dem Median der ANDEREN Zonen ihrer Familie liegt (>= min_zonen-1 andere Zonen mit Urteil). Zonen mit Modellkanten in < min_fotos Fotos:
    'nicht belegt' (Form am Foto kaum sichtbar - Praezision nicht beurteilbar, kein Ausreisser-Urteil). Liefert {zone: dict(urteil, praez, familie_median, ...)}."""
    fam = {}
    for z, e in zonen.items():
        m = (e.get("modelle") or {}).get(modell) or {}
        if m: fam.setdefault(familie_von(z), {})[z] = m
    out = {}
    for f, Zs in fam.items():
        gueltig = {z: m for z, m in Zs.items() if m.get("praez") is not None and (m.get("n_mit_kante") or 0) >= min_fotos}
        for z, m in Zs.items():
            if z not in gueltig:
                out[z] = dict(familie=f, urteil="nicht belegt", grund=f"Modellkanten nur in {m.get('n_mit_kante') or 0} Fotos (< {min_fotos})", praez=m.get("praez")); continue
            andere = [v["praez"] for y, v in gueltig.items() if y != z]
            if len(andere) < min_zonen - 1: out[z] = dict(familie=f, urteil="kein Urteil", grund=f"Familie '{f}' hat nur {len(andere)} andere Zonen"); continue
            med = float(np.median(andere)); mad = 1.4826 * float(np.median(np.abs(np.array(andere) - med))); d = med - m["praez"]; se = m.get("praez_se") or 0.0
            aus = d > k * se and d > 3.0 * mad
            out[z] = dict(familie=f, urteil="AUSREISSER" if aus else "passt", praez=m["praez"], praez_alle=m.get("praez_alle"), familie_median=round(med, 3),
                          abstand=round(d, 3), se=se, mad=round(mad, 3), n_mit_kante=m["n_mit_kante"])
    return out


def auswerten(a, Z, quelle, stls):
    M = {nm: json.load(open(os.path.join(a.aus, f"mess_{nm}.json"))) for nm in stls}
    F = {nm: BT.zonen_f1(m) for nm, m in M.items()}
    out = dict(stl=stls, sigma_ref=a.sigma_ref, k=a.k, fotos="fotosatz" if a.nur_fotosatz else "alle gemeinsam beurteilbaren", zonen={})
    # 29.11.2026 (Pod: leerer Maskenordner lief als 'Stoermaske an'): Bilanz je Modell aus teil_fotoform; Etikett 'mit Maske' nur, wenn Masken da waren
    bil = {nm: (M[nm].get("stoermaske_bilanz") or ({"vorhanden": len(M[nm].get("stoermaske_genutzt") or []), "von": len(M[nm].get("stoermaske_genutzt") or []) + len(M[nm].get("stoermaske_fehlt") or [])} if "stoermaske" in M[nm] else None)) for nm in stls}
    if any(b is not None for b in bil.values()):
        # je Modell zaehlt teil_fotoform nur Fotos, in denen es Teile sieht (k1129a 43, v3_a 44 - beide vollstaendig): Bilanz des schwaechsten Modells, nicht min/max quer
        b_ = min((b or {"vorhanden": 0, "von": 0} for b in bil.values()), key=lambda b: (b.get("vorhanden", 0) / max(1, b.get("von", 0)), b.get("vorhanden", 0)))
        v_, m_ = b_.get("vorhanden", 0), b_.get("von", 0)
        out["stoermaske"] = dict(vorhanden=v_, von=m_, je_modell=bil, etikett="mit Maske" if all((b or {}).get("vorhanden") for b in bil.values()) else "OHNE Maske",
                                 vollstaendig=all(b is not None and b.get("von") and b.get("vorhanden") == b.get("von") for b in bil.values()))
    else: out["stoermaske"] = dict(etikett="aus")
    for z in sorted(Z):
        e = dict(quelle=quelle.get(z), fotosatz=Z[z]["fotos"], modelle={})
        gem = set(Z[z]["fotos"]) if a.nur_fotosatz else None              # Standard: ALLE Fotos, an denen die Zone fuer JEDES Modell beurteilbar war (gleiche Kameras)
        for nm in stls: gem = set((F[nm].get(z) or {}).keys()) if gem is None else gem & set((F[nm].get(z) or {}).keys())
        if a.fotos_praefix: gem = {f for f in gem if any(f.startswith(p_) for p_ in a.fotos_praefix.split(","))}   # Tauschtest Foto-Herkunft (z. B. nur eigene Fotos)
        # 29.11.2026 STOERMASKE (Laubfoto fenster_f01 war Bestfoto mit F1 0,94): Fotos, die teil_fotoform fuer diese Zone wegen Maske ausgeschlossen hat (bei
        # IRGENDEINEM Modell), zaehlen fuer KEIN Modell - gleicher Fotosatz fuer alle; sie stehen nie in f1_je_foto (= Bestfoto der Anzeige).
        ausg = sorted({f for nm in stls for f in ((M[nm].get("stoermaske_ausgeschlossen") or {}).get(z) or {})})
        gem = sorted(set(gem) - set(ausg)); e["maske_ausgeschlossen"] = ausg
        for nm in stls:
            je = (M[nm].get("teile") or {}).get(z) or {}
            rc = [je[f]["recall"] for f in gem]; f1 = [F[nm][z][f] for f in gem]
            P = praezision_zone(je, gem)
            e["modelle"][nm] = dict(f1=round(float(np.mean(f1)), 3) if f1 else None, praez=P["praez"], praez_alle=P["praez_alle"], praez_pixel=P["praez_pixel"],
                                    praez_se=P["praez_se"], n_mit_kante=P["n_mit_kante"],
                                    recall=round(float(np.mean(rc)), 3) if rc else None, f1_je_foto={f: F[nm][z][f] for f in gem},
                                    phantom=z in (M[nm].get("phantom") or []))
            # 29.11.2026 DIE EINE RUECKPROJEKTION (tools/rueckprojektion.bauteil): gute Fotos aus dem gemeinsamen Satz, fehlt/erfunden, Toleranz aus Fotostreuung,
            # Befunde (inkl. RICHTUNG zu klein/zu gross aus kante_signiert) - dieselbe Rechnung wie endmodell_tor
            RB = __import__("rueckprojektion").bauteil(je, fotos=set(gem), null=__import__("rueckprojektion").nullniveau(M[nm].get("teile") or {}))
            e["modelle"][nm].update(befunde=RB["befunde"], urteil_rp=RB["urteil"], **{q: RB[q] for q in ("fehlt", "erfunden", "toleranz", "n_gut", "richtungen") if q in RB})
            if RB.get("groesse"): e["modelle"][nm]["groesse"] = RB["groesse"]
        e["n_fotos"] = len(gem)
        if len(gem) >= a.min_fotos:
            rang = sorted(stls, key=lambda nm: -e["modelle"][nm]["f1"]); e["rang"] = rang
        if len(gem) >= a.min_fotos and len(stls) >= 2:                         # 03.12.2026: EIN Modell (Original allein gemessen, Einpflanz-Test) -> kein Sieger statt IndexError
            s1, s2 = rang[0], rang[1]; d = np.array([F[s1][z][f] - F[s2][z][f] for f in gem]); se = float(d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 1 else 0.0
            e["sieger"] = s1; e["abstand_f1"] = round(float(d.mean()), 3); e["se"] = round(se, 3); e["klar"] = bool(d.mean() > a.k * se)
            paare = {}
            for i, x in enumerate(stls):
                for y in list(stls)[i + 1:]:
                    dd = np.array([F[x][z][f] - F[y][z][f] for f in gem]); s_ = float(dd.std(ddof=1) / np.sqrt(len(dd))) if len(dd) > 1 else 0.0
                    paare[f"{x}-{y}"] = dict(d=round(float(dd.mean()), 3), se=round(s_, 3), klar=bool(abs(dd.mean()) > a.k * s_))
            e["paare"] = paare
            # gepaart nach DERSELBEN Regel wie Bestand/Merge-Sperre (rueckprojektion.gepaart, Nullkontrolle): je Modell gegen das erste (Bezug)
            ref = list(stls)[0]; Mt = {nm: (M[nm].get("teile") or {}).get(z) or {} for nm in stls}
            e["gepaart"] = {nm: {q: v for q, v in __import__("rueckprojektion").gepaart(Mt[ref], Mt[nm], k=a.k, fotos=set(gem)).items() if q != "fotos"}
                            for nm in list(stls)[1:]}
            e["spanne"] = round(e["modelle"][rang[0]]["f1"] - e["modelle"][rang[-1]]["f1"], 3)
        out["zonen"][z] = e
    out["familien_ausreisser"] = {nm: familien_ausreisser(out["zonen"], nm, k=a.k, min_fotos=a.min_fotos) for nm in stls}
    json.dump(out, open(os.path.join(a.aus, a.ergebnis_name + ".json"), "w"), indent=1, ensure_ascii=False)
    sm_ = out["stoermaske"]
    zeilen = [f"Stoermaske: {sm_['etikett']}" + (f" - Masken vorhanden {sm_['vorhanden']} von {sm_['von']}{'' if sm_['vollstaendig'] else ' (UNVOLLSTAENDIG: Fotos ohne Maske unmaskiert gemessen)'}" if "von" in sm_ else "")]
    for z, e in sorted(out["zonen"].items(), key=lambda kv: -(kv[1].get("spanne") or 0)):
        mz = f" | Fotos gewertet {e['n_fotos']} / wegen Maske ausgeschlossen {len(e.get('maske_ausgeschlossen') or [])}"
        if "rang" not in e: zeilen.append(f"{z}: kein Urteil ({e['n_fotos']} gemeinsame Fotos, < {a.min_fotos} nach Maske = kein Fotomass){mz}"); continue
        pz = lambda m: ("-" if m["praez"] is None else f"{m['praez']:.2f}") + f" in {m['n_mit_kante']}/{e['n_fotos']}"     # P nur ueber Fotos mit Modellkante
        gz = lambda m: (lambda G: f", Groesse {G['urteil']} {G['d_m']:+.3f} m" if G and G.get("d_m") is not None else "")(m.get("groesse"))
        mm = ", ".join(f"{nm} {e['modelle'][nm]['f1']:.3f} (P {pz(e['modelle'][nm])}/R {e['modelle'][nm]['recall']:.2f}{', Phantom' if e['modelle'][nm]['phantom'] else ''}{gz(e['modelle'][nm])})" for nm in e["rang"])
        if "sieger" not in e: zeilen.append(f"{z}: {e['n_fotos']} Fotos - {mm}{mz}"); continue
        zeilen.append(f"{z}: Sieger {e['sieger']} {'klar' if e['klar'] else 'knapp'} (+{e['abstand_f1']:.3f}, SE {e['se']:.3f}, {e['n_fotos']} Fotos) - {mm}{mz}")
    zeilen.append("FAMILIEN-AUSREISSER (Praezision nur ueber Fotos mit Modellkante; AUSREISSER = Form am Foto nicht belegt):")
    for nm, A in out["familien_ausreisser"].items():
        for z, r in sorted(A.items()):
            if r["urteil"] in ("AUSREISSER", "nicht belegt"): zeilen.append(f"  {nm} {z}: {r['urteil']} - " + (r.get("grund") or f"P {r['praez']:.2f} gegen Familie '{r['familie']}' {r['familie_median']:.2f} (Abstand {r['abstand']:.2f}, SE {r['se']:.2f}, MAD {r['mad']:.2f})"))
    open(os.path.join(a.aus, a.ergebnis_name + ".txt"), "w").write("\n".join(zeilen) + "\n"); print("\n".join(zeilen))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--stl", action="append", required=True, help="name=pfad")
    ap.add_argument("--aus", required=True); ap.add_argument("--daten"); ap.add_argument("--bestand"); ap.add_argument("--fotos", type=int, default=8)
    ap.add_argument("--sigma_ref", help="Name des STL, aus dem die festen Fotokanten-Glaettungen kommen (Standard: erstes)")
    ap.add_argument("--k", type=float, default=2.0); ap.add_argument("--min_fotos", type=int, default=3); ap.add_argument("--nur_zonen")
    ap.add_argument("--nur_auswerten", action="store_true")
    ap.add_argument("--einzelteile", help="29.11.2026: Komma-Liste STL-Namen, aus deren Komponenten Zonen je Einzelteil entstehen (endmodell_tor.einzelteil_zonen)")
    ap.add_argument("--fotos_alle_zonen", action="store_true", help="mit --nur_zonen: trotzdem den Fotosatz ALLER Zonen messen (gleiche Fotos wie der Volllauf, Nachmessung eines Teils)")
    ap.add_argument("--fotos_praefix", help="nur Fotos mit diesen Praefixen (Komma) urteilen - Gegenprobe gegen Fremd-/Nacht-/Baumfotos")
    ap.add_argument("--ergebnis_name", default="ergebnis", help="Name der Ergebnisdateien (Gegenproben nicht ueberschreiben)")
    ap.add_argument("--nur_fotosatz", action="store_true", help="Urteil nur auf dem eingefrorenen Fotosatz der Zone (wie bestand_tor); Standard: alle gemeinsam beurteilbaren Fotos")
    ap.add_argument("--vereinigt_aus", help="Komma-Liste der Modelle, deren Zonen-Teile den gemeinsamen Bildbereich bilden (Standard: alle geschnittenen). "
                    "Nur Modelle IM RAHMEN nehmen - ein versetztes Modell blaeht den Bereich auf und verduennt den Recall aller")
    ap.add_argument("--ecken", action="store_true", help="Ecken-Zonen (bestand_tor.ecken_zonen aus audit/grundkoerper_fotokanten.json) dazunehmen: Gebaeudeecke direkt am Foto (29.11.2026)")
    ap.add_argument("--nur_messen", help="Komma-Liste: nur diese STL messen (paralleler Teillauf im selben --aus; Auswertung nur wenn alle Messungen da sind)")
    ap.add_argument("--stoermaske", choices=["an", "aus"], default=None, help="29.11.2026: Stoermaske (tools/stoer_sicht.py) an|aus fuer A/B; Standard = RCPARK_STOERMASKE bzw. an")
    ap.add_argument("--zonen_modell", help="29.11.2026: Komma-Liste Objektordner (modelle/<obj> mit elemente.json + audit/koerper_auto.json): Zonen aus der gebauten Geometrie "
                    "(endmodell_tor.zonen_ableiten) zusaetzlich zu Erkennung/Bestand - jedes gebaute Bauteil bekommt eine Zone (Abdeckungs-Tor tools/abdeckung_bauteile.py)")
    ap.add_argument("--nur_schneiden", action="store_true", help="03.12.2026: nur Zonen + Zonen-Teile (--nur_messen bzw. alle STL) + Bildbereich + sigma/ref.stl, keine Messung "
                    "(Vorbereitung Einpflanz-Test am Teil: tests/schleife_einpflanzen.py --teile_ref <aus>/teile/<ref>, ohne GPU)")
    ap.add_argument("--zonen_daten", help="Datenordner mit fassade/fassaden.json fuer die Fotowahl der Modellzonen (Standard --daten; Stand-Kopie: <stand>/daten)")
    ap.add_argument("--zonen_fest", action="store_true", help="03.12.2026: <aus>/zonen.json unveraendert verwenden (Pruefsatz/Einpflanztest = fester Test; sonst bildet die Frische-Regel Zonen aus dem heutigen Objektstand neu und verliert Pruefsatz-Zonen, kombi_0312: 6 von 12)")
    ap.add_argument("--zonen_datei", help="03.12.2026 (tools/rueckrechnung.py): JSON {zonen: {name: {geo, fotos}}, quelle?} vom Aufrufer - Zonen + Fotosatz fest, "
                    "keine Erkennung/kein Bestand (Massliste-Zone eines Parameters). Ohne: bitgleich wie bisher")
    a = ap.parse_args(argv); os.makedirs(a.aus, exist_ok=True)
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); objekt = os.path.basename(od); a._objekt = objekt
    if a.stoermaske is None: a.stoermaske = __import__("stoer_sicht").modus()
    stls = dict(e.split("=", 1) for e in a.stl); a.sigma_ref = a.sigma_ref or next(iter(stls))
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", objekt)
    zp = os.path.join(a.aus, "zonen.json"); import stufen_cache as SC
    bp_ = a.bestand or os.path.join(od, "bestand", "bestand.json")      # 30.11.2026 (Befund UH1): Zonen nur wiederverwenden, wenn Bestand/Objekt/Fassaden gleich sind
    kz_ = SC.frische_schluessel(ein=[bp_, objp, os.path.join(daten, "fassade", "fassaden.json"), os.path.join(od, "audit", "neben_details.json")], code=("bestand_tor.py",), werte=dict(daten=daten, fotos=a.fotos))
    # 03.12.2026 RUECKFALL (Befund Nachtlauf Martinstor/Kaufhaus: "Zonen: 0", rc 0): Erkennung (audit/neben_details.json) und Bestand sind Kettenausgaben -
    # fehlen beide, kommen die Zonen aus dem GEBAUTEN Modell (elemente.json, audit/koerper_auto.json + fenster_bau.json falls da, Rundachsen aus dem Referenz-STL),
    # mit eigenem Frische-Schluessel (Eingaben des Rueckfalls). Liefert die Erkennung Zonen, bleibt alles wie bisher (Schluessel kz_, Zonen bitgleich).
    rp0_ = os.path.join(a.aus, "sigma", "ref.stl"); ref_rf = rp0_ if os.path.exists(rp0_) else stls.get(a.sigma_ref)   # wie --zonen_modell: Saat-Referenz vor dem genannten STL
    rf_ein = [os.path.join(od, "elemente.json"), os.path.join(od, "audit", "koerper_auto.json"), os.path.join(od, "audit", "fenster_bau.json")] + ([ref_rf] if ref_rf else [])
    kz_rf = SC.frische_schluessel(ein=[bp_, objp, os.path.join(daten, "fassade", "fassaden.json"), os.path.join(od, "audit", "neben_details.json")] + rf_ein,
                                  code=("bestand_tor.py", "endmodell_tor.py"), werte=dict(daten=daten, fotos=a.fotos, rueckfall="modell"))
    J = None
    if a.zonen_fest:   # 03.12.2026 Pruefsatz = fester Test: Zonen vom Auftraggeber, NIE aus dem heutigen Objektstand neu (Frische hier bewusst aus)
        J = json.load(open(zp)); print(f"zonen.json: wiederverwendet (fest, --zonen_fest: Pruefsatz-Zonen unveraendert, {len(J['zonen'])} Zonen)", flush=True)
    elif getattr(a, "zonen_datei", None):   # 03.12.2026 Rueckrechnung: Zonen vom Aufrufer (Parameter-Zone + Nullniveau-Zonen), unveraendert uebernommen
        J = json.load(open(a.zonen_datei)); J["quelle"] = J.get("quelle") or {z: "zonen_datei" for z in J["zonen"]}
        json.dump(J, open(zp, "w"), indent=1, ensure_ascii=False); print(f"zonen.json: aus --zonen_datei {a.zonen_datei}", flush=True)
    elif SC.ist_frisch(zp, kz_rf)[0]: J = json.load(open(zp))
    elif SC.ist_frisch(zp, kz_)[0]:
        J = json.load(open(zp))
        if not J.get("zonen") and not a.zonen_modell: J = None; print("zonen.json: 0 Zonen im Stand -> neu (Rueckfall pruefen)", flush=True)
    if J is not None: Z, quelle = J["zonen"], J["quelle"]; print(f"zonen.json: wiederverwendet ({len(Z)} Zonen)", flush=True)
    else:
        SC.frisch_oder_weg(zp, kz_, "zonen.json")                                  # veraltet -> entfernen (Grund im Log)
        Z, quelle = zonen_bestimmen(od, daten, a.fotos, bp_); k_ = kz_
        if not Z and not a.zonen_modell and ref_rf:
            fehlt_ = [os.path.relpath(p, od) for p in (os.path.join(od, "audit", "neben_details.json"), bp_) if not os.path.exists(p)]
            print(f"RUECKFALL Zonen: Erkennung/Bestand liefern 0 Zonen (fehlt: {', '.join(fehlt_) or '-'}) -> Zonen aus dem gebauten Modell "
                  f"(elemente.json, koerper_auto/fenster_bau falls da, Rundachsen aus STL {a.sigma_ref})", flush=True)
            for z, e in zonen_aus_modell([od], ref_rf, daten, a.fotos, set(), achsen_aus_stl=True).items():
                Z[z] = dict(geo=e["geo"], fotos=e["fotos"]); quelle[z] = f"rueckfall modell: {e.get('herkunft')}"
            print(f"RUECKFALL Zonen: {len(Z)} aus dem Modell ({', '.join(sorted(Z)[:12])}{' ...' if len(Z) > 12 else ''})", flush=True); k_ = kz_rf
        json.dump(dict(zonen=Z, quelle=quelle), open(zp, "w"), indent=1, ensure_ascii=False); SC.merken(zp, k_)
    if a.zonen_modell:
        rp_ = os.path.join(a.aus, "sigma", "ref.stl")                  # Referenz-STL der festen Fotokanten (Saat), sonst das genannte STL
        neu = zonen_aus_modell(a.zonen_modell.split(","), rp_ if os.path.exists(rp_) else stls[a.sigma_ref], a.zonen_daten or daten, a.fotos, set(Z))
        for z, e in neu.items(): Z[z] = dict(geo=e["geo"], fotos=e["fotos"]); quelle[z] = e["herkunft"]
        print(f"Zonen aus der Modellgeometrie (endmodell_tor.zonen_ableiten): {len(neu)} neu ({', '.join(sorted(neu)[:12])}{' ...' if len(neu) > 12 else ''})", flush=True)
        json.dump(dict(zonen=Z, quelle=quelle), open(zp, "w"), indent=1, ensure_ascii=False)
    if a.ecken and not any(z.startswith("ecke_") for z in Z):
        EZ, meld = BT.ecken_zonen(od, daten, a.fotos)
        for m_ in meld: print("  ECKEN:", m_, flush=True)
        for z, e in EZ.items(): Z[z] = dict(geo=e["geo"], fotos=e["fotos"]); quelle[z] = "ecke (grundkoerper_fotokanten)"
        json.dump(dict(zonen=Z, quelle=quelle), open(zp, "w"), indent=1, ensure_ascii=False); print(f"  ECKEN: {len(EZ)} Ecken-Zonen dazu", flush=True)
    if a.fotos_alle_zonen: a._Z_alle = dict(Z)
    if a.nur_zonen: Z = {z: e for z, e in Z.items() if any(z.startswith(p) for p in a.nur_zonen.split(","))}
    if a.einzelteile:   # 29.11.2026 Zonen je Einzelteil aus der Geometrie (endmodell_tor.einzelteil_zonen), Kaesten aus den genannten STL, fuer alle Modelle gleich
        ep = os.path.join(a.aus, "zonen_einzel.json")
        if os.path.exists(ep): ZE = json.load(open(ep))
        else:
            import endmodell_tor as ET
            with __import__("pfade").arbeitsordner("einzelteile_") as td_:
                fj_ = os.path.join(daten, "fassade", "fassaden.json"); FA_ = json.load(open(fj_)).get("fassaden") if os.path.exists(fj_) else None
                ZE = ET.einzelteil_zonen([stls[m] for m in a.einzelteile.split(",")], json.load(open(objp)), Z, td_, FA=FA_)
            json.dump(ZE, open(ep, "w"), indent=1, ensure_ascii=False)
        for z, e in ZE.items(): Z[z] = dict(geo=e["geo"], fotos=e["fotos"]); quelle[z] = e["herkunft"]
        print(f"Einzelteil-Zonen: {len(ZE)} aus {a.einzelteile}", flush=True)
    print(f"Zonen: {len(Z)} ({sum(1 for q in quelle.values() if q.startswith('bestand'))} aus dem Bestand eingefroren"
          f"{', %d Rueckfall aus dem Modell' % sum(1 for z in Z if str(quelle.get(z, '')).startswith('rueckfall')) if any(str(q).startswith('rueckfall') for q in quelle.values()) else ''})", flush=True)
    # 03.12.2026 NIE STILL 0 (Befund Nachtlauf: 0 Zonen x 0 Fotos, rc 0 -> Einpflanz-Test lief ins Leere): ohne Zone bzw. ohne Foto ist nichts gemessen -> rc 2
    if not Z:
        print(f"FEHLER: 0 Zonen fuer {objekt} - keine Erkennung (audit/neben_details.json), kein Bestand, nichts aus elemente.json/koerper_auto/fenster_bau "
              f"(oder --nur_zonen filtert alles weg). Nichts gemessen.", flush=True); return 2
    ohne_f = sorted(z for z, e in Z.items() if not e.get("fotos"))
    if ohne_f: print(f"WARNUNG: {len(ohne_f)} Zonen ohne Fotos (ungemessen = ROT): {', '.join(ohne_f[:12])}", flush=True)
    if len(ohne_f) == len(Z):
        print(f"FEHLER: keine Zone hat Fotos (fassade/fassaden.json bzw. messprotokoll/K-*.json fehlen?) - nichts messbar.", flush=True); return 2
    if not a.nur_auswerten:
        nm_obj, _ = spiegel_objekt(objp)
        if messen_alle(a, nm_obj, Z, stls) == 0:
            print("FEHLER: 0 Zonen-Teile im STL (kein Dreieck in den Zonenkaesten) - nichts gemessen.", flush=True); return 2
        if a.nur_schneiden: return 0
    if all(os.path.exists(os.path.join(a.aus, f"mess_{nm}.json")) for nm in stls): auswerten(a, Z, quelle, stls)
    else: print("Auswertung spaeter (nicht alle Messungen vorhanden)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
