#!/usr/bin/env python3
"""form_klickseite.py - FORMVARIANTEN zur Auswahl per Einzelklick (14.12.2026, Plan G1 Traufe/Umgang + G2 Durchfahrt; Schwester von tools/ecken_klickseite.py).

Zweck: Bei Befunden, in denen die Fotokanten MEHRERE Formen stuetzen (Traufkante: 3 Sweep-Kandidaten; Umgang: offen/geschlossen/Pfostenzahl; Durchfahrt:
Tonne/flache Decke/Stirnbogen+Decke/Innenwand), zeigt die Seite je Variante dasselbe Foto mit der eingezeichneten Variante NEBENEINANDER (Beschriftung: was ist das,
was unterscheidet sie, woher kommt der Kandidat). Ein Tipp waehlt, 'Keine passt' und 'Foto taugt nicht' wie bei den Ecken. Export Schema form_wahl_v1,
Rueckleser tools/form_wahl_lesen.py (Schalter RCPARK_FORM_WAHL, Standard AUS).

KANDIDATEN NIE ERFUNDEN: nur aus den Mess-JSONs der Kette (audit/dach_profil.json traufe_foto.kandidaten = Kanten-Tiefen-Sweep, audit/umgang_auto.json = Fotokanten/
Pfosten-Punktwertung, audit/oeffnungen_auto.json innen_foto = Decken-/Laibungs-Sweep). Zu wenige echte Kandidaten (< 2) -> Bauteil ohne Seite, Zahl im Protokoll.
Fotos: dieselbe Fotowahl wie die Ecken (ecken_klickseite.sichtfotos_je_ecke: Sicht, Pose, Relevanz, Aufloesung, Lagebeleg an den Eckpunkten des Bauteils).

Aufruf: tools/py tools/form_klickseite.py --kurzkette <.../kurz_X/repo/modelle/schwabentor-1122> --bauteile traufe,umgang,durchfahrt [--seite -n] [--fid f00] --aus seite.html
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, tools/form_wahl_lesen.py, tools/test_form_klickseite.py"""
import sys, os, json, math, base64, hashlib, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
EXPORT_FORMAT = "form_wahl_v1"
PANEL_PX = 340        # px Breite eines Varianten-Bildes (Handy: zwei nebeneinander lesbar; Arbeitswert, Seite < 2 MB)
JPEG_Q = 68
MIN_VARIANTEN = 2     # unter dieser Zahl echter Kandidaten wird KEINE Auswahl angeboten (Zahl im Protokoll statt Erfindung)
MAX_VARIANTEN = 4
STIRN_MIN = 0.1       # m: kleinste Stirntiefe (= Zellraster ZELLE_M des Decken-Sweeps, durchfahrt_innen_fotos); 'Decke ab der Stirn' (Variante 2) wird so ausgedrueckt
UMG_PFOSTEN_MIN_PUNKTE = 0.0   # Pfostenzahl-Alternative nur mit gueltiger Punktwertung > diesem Wert (Beleg: umgang_auto pfosten_bewertung.gueltig)
FARBEN = {"a": (0, 140, 255), "b": (0, 220, 255), "c": (255, 120, 0), "d": (60, 220, 60), "e": (255, 0, 200)}   # BGR: orange, gelb, blau, gruen, magenta


def _sha(pfad): return hashlib.sha256(open(pfad, "rb").read()).hexdigest()
def _arr(p): return np.asarray(p, float)


def param_sha(p): return hashlib.sha256(json.dumps(p, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def var(id_, titel, unterschied, quelle, parameter, linien):
    """Eine Variante: linien = [(name, farbcode, Nx3 Weltpunkte)]; parameter = was die Kettenstufe bei Wahl uebernimmt (Pruefsumme im Export)."""
    return dict(id=id_, titel=titel, unterschied=unterschied, quelle=quelle, parameter=parameter, param_sha=param_sha(parameter),
                linien=[dict(name=n, farbe=f, pts=np.asarray(p, float).tolist()) for n, f, p in linien])


# ---------------------------------------------------------------------------- Kandidaten G1 Traufe
def varianten_traufe(dp, seite):
    """Traufkante je Sweep-Kandidat (traufe_aus_fotos: a = Abstand von der Wandebene, z) der Seite. -> (Varianten, Lagepunkte, Hinweis)."""
    import traufe_aus_fotos as TA
    E = (dp.get("traufe_foto") or {}).get("seiten", {}).get(seite)
    if not E or not E.get("kandidaten"): return [], [], f"Seite {seite}: keine Traufkandidaten im Sweep"
    o = _arr(dp["o"]); e, t, h, hl = TA.rahmen(dp, seite); S = np.linspace(-hl, hl, 24)
    def kante(a, z): return np.c_[o + (h + a) * e + S[:, None] * t, np.full(len(S), z)]
    wand = kante(E["a_wand"], E["z_wand"])
    V = []; gewaehlt = (E.get("a_aussen"), E.get("z_oben"))
    for i, (a, z, st) in enumerate(E["kandidaten"][:MAX_VARIANTEN]):
        ist = (abs(a - gewaehlt[0]) < 1e-6 and abs(z - gewaehlt[1]) < 1e-6)
        V.append(var(f"T{i + 1}", f"Traufkante {a:+.2f} m vor der Wand, z {z:.2f}", ("Das ist die aeusserste bestaetigte Kante: die Kette nimmt sie heute. " if ist else "Anderer Kantenkandidat des Sweeps (nicht die Kette). ")
                     + f"Staerke {st:.1f} x Median; Ueberstand {a - E['a_wand']:.2f} m ueber dem Wandanschluss.",
                     f"audit/dach_profil.json traufe_foto.seiten[{seite}].kandidaten[{i}] ({E.get('fotos')} Fotos)", dict(seite=seite, a=a, z=z, staerke=st, a_wand=E["a_wand"], z_wand=E["z_wand"], kette_waehlt=ist),
                     [("Wandanschluss", "c", wand), ("Traufkante", "a", kante(a, z))]))
    P = [kante(E["a_wand"], E["z_wand"])[0], kante(E["a_wand"], E["z_wand"])[-1]] + [kante(a, z)[k] for a, z, _ in E["kandidaten"][:MAX_VARIANTEN] for k in (0, -1)]
    return V, np.array(P).tolist(), ""


# ---------------------------------------------------------------------------- Kandidaten G1 Umgang
def _kanten_waende(U, oe):
    """Ecken-Polygon -> je Kante die Wand-ID (f00..): parallele Wand mit kleinstem Abstand (oeffnungen_auto o/d/n)."""
    C = [_arr(c) for c in U["ecken"]]; out = []
    for i in range(len(C)):
        a, b = C[i], C[(i + 1) % len(C)]; dv = b - a; dv /= max(np.linalg.norm(dv), 1e-9); m = (a + b) / 2; best = None
        for fid, F in oe.items():
            if not (isinstance(F, dict) and "o" in F and "d" in F): continue
            if abs(float(dv @ _arr(F["d"]))) < 0.9: continue
            ab = abs(float((m - _arr(F["o"])) @ _arr(F["n"])))
            if best is None or ab < best[0]: best = (ab, fid)
        out.append((a, b, best[1] if best else None))
    return out


def varianten_umgang(U, oe):
    """Umgang: offen mit Kettenzahl, offen mit bester gueltiger Punktwertung (nur wenn je Wand abweichend), geschlossen (kein Umgang). -> (Varianten, Lagepunkte, Hinweis)."""
    if not U.get("gefunden") or U.get("z0") is None: return [], [], "umgang_auto: kein Umgang gefunden"
    z0, z1 = float(U["z0"]), float(U["z1"]); K = _kanten_waende(U, oe); W = {w["id"]: w for w in U["waende"]}
    def zahl_kette(fid): return (W.get(fid) or {}).get("pfosten")
    def zahl_beste(fid):
        pb = (W.get(fid) or {}).get("pfosten_bewertung") or {}; g = {int(k): v["punkte"] for k, v in pb.items() if v.get("gueltig") and v["punkte"] > UMG_PFOSTEN_MIN_PUNKTE}
        return max(g, key=g.get) if g else None
    def zeichnen(zahl_fn, name):
        L = []
        for a, b, fid in K:
            n = zahl_fn(fid)
            L.append((f"Umgang unten {fid}", "a", np.array([[*a, z0], [*b, z0]]))); L.append((f"Umgang oben {fid}", "b", np.array([[*a, z1], [*b, z1]])))
            for k in (np.linspace(0.04, 0.96, int(n)) if n else []): p = a + (b - a) * k; L.append((f"Pfosten {fid}", "c", np.array([[*p, z0], [*p, z1]])))
        return L
    V = []
    V.append(var("U1", "Offener Umgang, Pfostenzahl wie die Kette", f"Rueckgesprungener Laufgang z {z0:.2f}-{z1:.2f}; Pfosten je Wand {[zahl_kette(f) for _, _, f in K]} (Kette baut so, pfosten_je_seite {U.get('pfosten_je_seite')}). Pfostenlage gleichmaessig (ANNAHME, nur die Zahl ist gemessen).",
                 "audit/umgang_auto.json (Fotokanten, Mehrheit je Wand)", dict(umgang="offen", z0=z0, z1=z1, pfosten={f: zahl_kette(f) for _, _, f in K}), zeichnen(zahl_kette, "U1")))
    ab = [(f, zahl_kette(f), zahl_beste(f)) for _, _, f in K if zahl_beste(f) is not None and zahl_beste(f) != zahl_kette(f)]
    if ab:
        pf = {f: (zahl_beste(f) or zahl_kette(f)) for _, _, f in K}
        V.append(var("U2", "Offener Umgang, Pfostenzahl nach bester Punktwertung", "Gleich wie 1, aber Pfostenzahl je Wand = hoechste gueltige Punktwertung (Treffer/Fehlt/Extra) statt Kettenwert: " + ", ".join(f"{f} {a} statt {b}" for f, b, a in ab) + ".",
                     "audit/umgang_auto.json waende[].pfosten_bewertung (gueltig, Punkte)", dict(umgang="offen", z0=z0, z1=z1, pfosten=pf), zeichnen(lambda f: pf.get(f), "U2")))
    L3 = []
    for a, b, fid in K: L3.append((f"Wandoberkante {fid}", "b", np.array([[*a, z1], [*b, z1]])))
    V.append(var("U3", "Kein Umgang: geschlossene Wand bis zur Traufe", f"Wand laeuft bis z {z1:.2f} durch (Fries/Traufkasten), kein Rueckversprung, keine Pfosten (Prueffrage: Plan KET167 - ist der Umgang je Seite ueberhaupt fotobelegt?). Die Kette hat den Umgang aus {U.get('fotos_gut')} Fotos; Oberkante: {U.get('oberkante_quelle')}.",
                 "umgang_auto.json (Gegenhypothese: Durchblick-Probe)", dict(umgang="geschlossen", z0=z0, z1=z1), L3))
    P = [[*c, z1] for c in U["ecken"]] + [[*c, z0] for c in U["ecken"]]
    return V, P, ""


# ---------------------------------------------------------------------------- Kandidaten G2 Durchfahrt
def varianten_durchfahrt(oe, fid):
    """Durchfahrt (Stirn der Seite fid): Tonne / flache Decke durchgehend / Stirnbogen + flache Decke / ... + Innenwand zurueck. -> (Varianten, Lagepunkte, Hinweis)."""
    import durchfahrt_pruefen as DP
    F = oe.get(fid) or {}; x = next((s for s in F.get("oeffnungen", []) if s.get("durchfahrt") and s.get("innen_foto")), None)
    if not x: return [], [], f"{fid}: keine Durchfahrt mit Innenmessung (innen_foto)"
    B = x["innen_foto"]; I = x.get("innen") or {}
    if not (B.get("ok") and B.get("art") == "flach" and I.get("decke")): return [], [], f"{fid}: Innenmessung nicht flach/ok ({B.get('grund') or B.get('art')}) - keine zweite Form belegt"
    o, d, n = _arr(F["o"]), _arr(F["d"]), _arr(F["n"]); hb = x["breite"] / 2; uc = x["u"]; k, s = x["kaempfer"], x["scheitel"]; form = x.get("form")
    T = min(float(x.get("tiefe_m") or 5.9), 6.0); decke = float(I["decke"]); sv = float(I.get("stirn_vorn") or 0.75); ul, ur = float(I["u_links"]), float(I["u_rechts"])
    def W(u, w, z):
        u = np.atleast_1d(np.asarray(u, float)); w = np.broadcast_to(np.asarray(w, float), u.shape); z = np.broadcast_to(np.asarray(z, float), u.shape)
        return np.c_[o[None, :] + u[:, None] * d[None, :] - w[:, None] * n[None, :], z]
    A = np.linspace(-hb, hb, 28); ZB = DP._bogen_z(form, hb, k, s, A)
    def bogen(w): return W(uc + A, w, ZB)
    def deckenrahmen(w0, w1):
        return [("Decke", "b", W([ul, ur, ur, ul, ul], [w0, w0, w1, w1, w0], decke))]
    wl = (B.get("waende") or {}).get("links") or {}; wr = (B.get("waende") or {}).get("rechts") or {}
    ruck_l = float(wl["wand"]) if wl.get("ok") and wl.get("art") == "ruecksprung" else None; ruck_r = float(wr["wand"]) if wr.get("ok") and wr.get("art") == "ruecksprung" else None
    V = []
    V.append(var("D1", "Tonnengewoelbe durchgehend", f"Der Spitzbogen der Stirn laeuft als Gewoelbe {T:.1f} m in die Tiefe (so baut die Kette, wenn die Innenform nicht gemessen ist; Bogen z {k:.2f}-{s:.2f}).", "durchfahrt_innen_fotos: Gegenhypothese 'gewoelbe' (Bogenlinie durchgezogen)",
                 dict(fid=fid, art="gewoelbe", tiefe=T), [("Stirnbogen", "a", bogen(0.0)), ("Bogen hinten", "c", bogen(T)), ("Scheitel", "b", W([uc, uc], [0, T], s)), ("Kaempfer links", "b", W([uc - hb, uc - hb], [0, T], k)), ("Kaempfer rechts", "b", W([uc + hb, uc + hb], [0, T], k))]))
    V.append(var("D2", f"Flache Balkendecke durchgehend (z {decke:.2f})", f"Decke liegt flach auf z {decke:.2f} ({decke - s:.2f} m ueber dem Bogenscheitel), von der Stirn an. Messung: {I.get('gestalt_quelle', {}).get('n_fotos')} Fotos, Streuung +-{B.get('decke_mad')} m.",
                 "durchfahrt_innen_fotos innen_foto: Decken-Sweep art flach", dict(fid=fid, art="flach", decke=decke, stirn_vorn=STIRN_MIN, waende=None), [("Stirnbogen", "a", bogen(0.0))] + deckenrahmen(STIRN_MIN, T)))
    V.append(var("D3", f"Stirnbogen {sv:.2f} m tief, dahinter flache Decke", f"Nur die Stirn ist ein Bogen ({sv:.2f} m dick, Messung), dahinter flache Decke z {decke:.2f}: so baut die Kette heute (x['innen']); Innenwaende buendig mit der Stirnkante.",
                 "durchfahrt_innen_fotos innen: decke + stirn_vorn", dict(fid=fid, art="flach", decke=decke, stirn_vorn=sv, waende=None), [("Stirnbogen", "a", bogen(0.0)), ("Bogen Stirnende", "c", bogen(sv))] + deckenrahmen(sv, T)))
    if ruck_l or ruck_r:
        ql = ul - ruck_l if ruck_l else ul; qr = ur + ruck_r if ruck_r else ur
        L = [("Stirnbogen", "a", bogen(0.0)), ("Bogen Stirnende", "c", bogen(sv)), ("Decke", "b", W([ql, qr, qr, ql, ql], [sv, sv, T, T, sv], decke)),
             ("Wand links", "d", W([ql, ql], [sv, T], 0.0)), ("Wand rechts", "d", W([qr, qr], [sv, T], 0.0))]
        V.append(var("D4", "Wie 3, Innenwand zurueckgesetzt", "Wie Variante 3, aber die Innenwaende springen hinter der Stirn zurueck (" + ", ".join(t for t in ((f"links {ruck_l:.2f} m" if ruck_l else ""), (f"rechts {ruck_r:.2f} m" if ruck_r else "")) if t) + "), die Laibung ist also dicker.",
                     "durchfahrt_innen_fotos laibung_sweep (waende.ok ruecksprung)", dict(fid=fid, art="flach", decke=decke, stirn_vorn=sv, waende=dict(links=ql, rechts=qr)), L))
    P = [W(uc - hb, 0.0, 0.0)[0], W(uc + hb, 0.0, 0.0)[0], W(uc - hb, 0.0, k)[0], W(uc + hb, 0.0, k)[0], W(uc, 0.0, s)[0]]
    return V, np.array(P).tolist(), ""


# ---------------------------------------------------------------------------- Bild je (Foto, Variante)
def _px(K, X): import ecken_klickseite as KS; return KS.projiziere(K, X)


def _tiefen(K, X):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; return (np.asarray(X, float) @ R.T + np.array(K["t"], float))[:, 2]


def variante_zeichnen(bgr, K, fenster, sf, v, breite=PANEL_PX):
    """Ausschnitt mit den Linien der Variante (Linien hinter der Kamera werden abgeschnitten). -> BGR-Bild (Breite `breite`)."""
    x0, y0, x1, y1 = fenster; s = breite / float(bgr.shape[1]); im = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); f = s / sf
    for L in v["linien"]:
        P = np.asarray(L["pts"], float); uv = _px(K, P); z = _tiefen(K, P); col = FARBEN.get(L["farbe"], (0, 255, 255)); seg = []
        for i in range(len(P)):
            if z[i] > 0.3 and np.isfinite(uv[i]).all() and abs(uv[i]).max() < 1e6: seg.append(((uv[i][0] - x0) * f, (uv[i][1] - y0) * f))
            else:
                if len(seg) > 1: cv2.polylines(im, [np.round(np.array(seg)).astype(np.int32)], False, col, 2, cv2.LINE_AA)
                seg = []
        if len(seg) > 1: cv2.polylines(im, [np.round(np.array(seg)).astype(np.int32)], False, col, 2, cv2.LINE_AA)
    return im


def bauteil_daten(bauteil_id, titel, frage, varianten, lagepunkte, fotos, qualitaet=JPEG_Q):
    """Seitendaten eines Bauteils: je Foto ein Fenster um ALLE Variantenpunkte, je Variante ein Bild. fotos: [{name,K,pfad,kamera_sha256,weitere}]."""
    import ecken_klickseite as KS
    allp = np.vstack([np.asarray(L["pts"], float) for v in varianten for L in v["linien"]] + [np.asarray(lagepunkte, float)]); fl = []
    for f in fotos:
        K = f["K"]; zt = _tiefen(K, allp)
        if (zt < 0.5).any(): continue                      # Variante laeuft hinter die Kamera -> Foto fuer dieses Bauteil ungeeignet (nie still: Zaehlung unten)
        uv = _px(K, allp); crop, win, im, sf = KS.ausschnitt_bild(K, f["pfad"], uv); bilder = []
        for v in varianten:
            r = variante_zeichnen(crop, K, win, sf, v); ok, buf = cv2.imencode(".jpg", r, [cv2.IMWRITE_JPEG_QUALITY, qualitaet]); bilder.append(base64.b64encode(buf.tobytes()).decode())
        fl.append(dict(name=f["name"], foto_sha256=_sha(f["pfad"]), kamera_sha256=f.get("kamera_sha256", ""), bilder=bilder, weitere=bool(f.get("weitere"))))
    return dict(id=bauteil_id, titel=titel, frage=frage, fotos=fl, varianten=[{k: v[k] for k in ("id", "titel", "unterschied", "quelle", "parameter", "param_sha")} for v in varianten])


# ---------------------------------------------------------------------------- Seite
def seite_bauen(bauteile, aus, kamera_bezug="", hinweise=None):
    D = dict(format=EXPORT_FORMAT, kamera_bezug=kamera_bezug, bauteile=bauteile, hinweise=hinweise or [])
    seite_id = hashlib.sha256(json.dumps([[b["id"], [f["foto_sha256"] for f in b["fotos"]], [v["param_sha"] for v in b["varianten"]]] for b in bauteile]).encode()).hexdigest()[:12]; D["seite_id"] = seite_id
    html = HTML.replace("__DATEN__", json.dumps(D, ensure_ascii=False).replace("</", "<\\/"))
    open(aus, "w").write(html); return dict(bytes=len(html.encode()), seite_id=seite_id)


HTML = r"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Formwahl</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#202428;color:#eee;font-size:15px}
h1{font-size:18px;margin:0;padding:10px 12px;background:#111}
.bt{margin:14px 8px;padding:8px;background:#2a3036;border-radius:8px}
.bt h2{font-size:17px;margin:2px 0 4px}.frage{color:#ffd54a;margin:2px 0 8px}
.leg{margin:6px 0;padding:6px;border-left:6px solid #666;background:#262b30}.leg.sel{border-color:#4cd964;background:#23382a}.leg b{font-size:15px}.leg small{color:#aab}
.zeile{margin:10px 0;padding:6px;background:#1c2024;border-radius:6px}.zeile.weg{opacity:.35}
.pan{display:flex;flex-wrap:wrap;gap:6px}.p{border:3px solid #555;border-radius:4px;cursor:pointer;background:#000;flex:0 0 auto}.p.sel{border-color:#4cd964}
.p img{display:block;width:__PW__px;max-width:46vw;height:auto}.p div{font-size:13px;padding:3px 4px;background:#111}
button{font-size:15px;padding:8px 12px;margin:4px 6px 4px 0;border-radius:6px;border:1px solid #777;background:#333;color:#eee}button.on{background:#7a2a2a}
#aus{width:96%;height:90px;font-size:12px}.farbe{display:inline-block;width:20px;height:5px;margin:0 4px 2px 8px}
</style></head><body><h1>Form waehlen: Foto + eingezeichnete Variante</h1>
<div style="padding:8px 12px;color:#bbb">Je Bauteil: dieselbe Aufnahme mit jeder Variante nebeneinander. Antippe die Variante, deren farbige Linien den sichtbaren Kanten im Foto folgen. Passt keine, oder taugt ein Foto nicht (verdeckt/unscharf), die Tasten nutzen. Unten: Wahl speichern.
Linien: <span class="farbe" style="background:#ff8c00"></span>Hauptkante <span class="farbe" style="background:#ffdc00"></span>Oberkante/Decke <span class="farbe" style="background:#0078ff"></span>Wand/Stirnende <span class="farbe" style="background:#3cdc3c"></span>Innenwand</div>
<div id="wurzel"></div><div style="padding:8px"><button id="speichern">Wahl speichern</button><span id="msg"></span><br><textarea id="aus" readonly></textarea></div>
<script>
const D=__DATEN__;const S={};
function el(t,c,h){const e=document.createElement(t);if(c)e.className=c;if(h!==undefined)e.innerHTML=h;return e}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function zeichne(){const W=document.getElementById('wurzel');W.innerHTML='';D.bauteile.forEach((b,bi)=>{
 const s=S[b.id]=S[b.id]||{wahl:null,grund:null,klicks:[],verw:{}};const bt=el('div','bt');bt.appendChild(el('h2','',esc(b.titel)));bt.appendChild(el('div','frage',esc(b.frage)));
 b.varianten.forEach((v,vi)=>{const l=el('div','leg'+(s.wahl===v.id?' sel':''),'<b>Variante '+(vi+1)+': '+esc(v.titel)+'</b><br>'+esc(v.unterschied)+'<br><small>Quelle: '+esc(v.quelle)+'</small>');bt.appendChild(l)});
 b.fotos.forEach((f,fi)=>{const z=el('div','zeile'+(s.verw[fi]?' weg':''));z.appendChild(el('div','','<small>Foto '+esc(f.name)+(f.weitere?' (weiteres Foto)':'')+'</small>'));const p=el('div','pan');
  b.varianten.forEach((v,vi)=>{const d=el('div','p'+(s.wahl===v.id?' sel':''));d.appendChild(el('img'));d.firstChild.src='data:image/jpeg;base64,'+f.bilder[vi];d.appendChild(el('div','','Variante '+(vi+1)+': '+esc(v.titel)));d.onclick=()=>{if(!s.verw[fi])waehle(b,s,v.id,f)};p.appendChild(d)});
  z.appendChild(p);const t=el('button',s.verw[fi]?'on':'',s.verw[fi]?'Doch verwenden':'Foto taugt nicht');t.onclick=()=>{s.verw[fi]=!s.verw[fi];if(s.verw[fi]&&s.klicks.length&&s.klicks[s.klicks.length-1].foto===f.name){s.wahl=null;s.klicks=[]}zeichne()};z.appendChild(t);bt.appendChild(z)});
 const k=el('button',s.grund==='keine_passt'?'on':'',s.grund==='keine_passt'?'Keine passt (aktiv) - zuruecknehmen':'Keine Variante passt');k.onclick=()=>{if(s.grund==='keine_passt'){s.grund=null}else{s.grund='keine_passt';s.wahl=null;s.klicks=[]}zeichne()};bt.appendChild(k);
 const st=el('div','', s.wahl?'<b style="color:#4cd964">Gewaehlt: '+esc(b.varianten.find(v=>v.id===s.wahl).titel)+'</b>':(s.grund?'<b style="color:#ff8a8a">Keine passt</b>':'<i>noch keine Wahl</i>'));bt.appendChild(st);W.appendChild(bt)})}
function waehle(b,s,id,f){s.wahl=id;s.grund=null;if(f)s.klicks.push({foto:f.name,foto_sha256:f.foto_sha256,kamera_sha256:f.kamera_sha256,variante:id,zeit:new Date().toISOString()});zeichne()}
function export_(){const w=[];const verw=[];D.bauteile.forEach(b=>{const s=S[b.id]||{wahl:null,grund:null,klicks:[],verw:{}};b.fotos.forEach((f,fi)=>{if(s.verw[fi])verw.push({bauteil:b.id,foto:f.name,foto_sha256:f.foto_sha256})});
 const kl=s.klicks.filter(k=>k.variante===s.wahl);if(s.wahl)w.push({bauteil:b.id,variante:s.wahl,param_sha:b.varianten.find(v=>v.id===s.wahl).param_sha,parameter:b.varianten.find(v=>v.id===s.wahl).parameter,klicks:kl,zeit:new Date().toISOString()});
 else w.push({bauteil:b.id,variante:null,grund:s.grund||'keine_wahl',klicks:[]})});
 return {format:'form_wahl_v1',seite_id:D.seite_id,kamera_bezug:D.kamera_bezug,varianten:D.bauteile.map(b=>({bauteil:b.id,varianten:b.varianten.map(v=>({id:v.id,param_sha:v.param_sha,parameter:v.parameter}))})),wahlen:w,verworfen_fotos:verw}}
document.getElementById('speichern').onclick=()=>{const j=JSON.stringify(export_(),null,1);document.getElementById('aus').value=j;const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([j],{type:'application/json'}));a.download='form_wahl_'+D.seite_id+'.json';a.click();document.getElementById('msg').textContent=' gespeichert (oder Text unten kopieren)'};
window.__export=export_;window.__waehle=(bid,vid,fi)=>{const b=D.bauteile.find(x=>x.id===bid);const s=S[bid]=S[bid]||{wahl:null,grund:null,klicks:[],verw:{}};waehle(b,s,vid,b.fotos[fi])};
zeichne();
</script></body></html>""".replace("__PW__", str(PANEL_PX))


# ---------------------------------------------------------------------------- Aufruf
def _lade(p): return json.load(open(p))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kurzkette", required=True, help="Ordner modelle/<objekt> einer Kurzkette (objekt.json, audit/, messprotokoll/)")
    ap.add_argument("--bauteile", default="traufe,umgang,durchfahrt"); ap.add_argument("--seite", default="-n", help="Traufseite (-d,+d,-n,+n)"); ap.add_argument("--fid", default="f00")
    ap.add_argument("--stl", default=None); ap.add_argument("--n", type=int, default=3); ap.add_argument("--aus", required=True)
    try: sys.stdout.reconfigure(line_buffering=True)          # 15.12.2026: Job-Log war ueber 5 h leer (python -I puffert in Datei) - Fortschritt sofort sichtbar
    except Exception: pass
    import time as _t; t_start = _t.time()
    a = ap.parse_args(argv); od = os.path.abspath(a.kurzkette); au = os.path.join(od, "audit"); objekt = os.path.join(od, "objekt.json"); mp = os.path.join(od, "messprotokoll")
    import ecken_klickseite as KS
    stl = a.stl or KS.stl_finden(objekt); print(f"FORMSEITE Sichtpruefung: {'STL ' + str(stl) if stl else 'AUS'}"); bauteile = []; hinweise = []
    oe = _lade(os.path.join(au, "oeffnungen_auto.json")) if os.path.exists(os.path.join(au, "oeffnungen_auto.json")) else {}
    for name in a.bauteile.split(","):
        print(f"FORMSEITE Fortschritt: Bauteil {name} beginnt ({_t.time() - t_start:.0f} s seit Start)"); t_b = _t.time()
        if name == "traufe": V, P, h = varianten_traufe(_lade(os.path.join(au, "dach_profil.json")), a.seite); titel = f"G1 Traufkante Seite {a.seite}"; frage = "Wo endet das Dach? Welche Linie liegt auf der aeusseren unteren Kante der Dachtraufe (ueber der Wand)?"
        elif name == "umgang": V, P, h = varianten_umgang(_lade(os.path.join(au, "umgang_auto.json")), oe); titel = "G1 Umgang unter der Traufe"; frage = "Gibt es unter dem Dach einen offenen, dunklen Laufgang mit Pfosten - und wie viele Pfosten stehen je Seite?"
        elif name == "durchfahrt": V, P, h = varianten_durchfahrt(oe, a.fid); titel = f"G2 Durchfahrt (Stirn {a.fid})"; frage = "Was liegt hinter dem Torbogen: Tonnengewoelbe oder flache Balkendecke, und springen die Innenwaende zurueck?"
        else: print("FORMSEITE unbekanntes Bauteil", name); return 2
        if len(V) < MIN_VARIANTEN: print(f"FORMSEITE {name}: {len(V)} belegte Kandidaten (< {MIN_VARIANTEN}) - KEINE Auswahl angeboten. {h}"); hinweise.append(dict(bauteil=name, varianten=len(V), grund=h)); continue
        fl, info = KS.sichtfotos_je_ecke(objekt, P, a.n, stl, mp, None); print(f"FORMSEITE {name}: {len(V)} Varianten, {len(fl)} Fotos nach Filtern")
        t_s = _t.time() - t_b; t_b = _t.time(); b = bauteil_daten(name, titel, frage, V, P, fl); print(f"FORMSEITE Zeit {name}: Fotowahl {t_s:.1f} s, Bilder {_t.time() - t_b:.1f} s ({len(fl)} Fotos)"); print(f"FORMSEITE {name}: {len(b['fotos'])} Fotos mit allen Linien vor der Kamera"); b["filter_zeile"] = info.get("filter_zeile", "")
        if not b["fotos"]: print(f"FORMSEITE {name}: KEIN Foto mit Lagebeleg/Sicht - keine Seite fuer dieses Bauteil"); hinweise.append(dict(bauteil=name, varianten=len(V), grund="kein Foto")); continue
        bauteile.append(b)
    if not bauteile: print("FORMSEITE FEHLER: kein Bauteil mit Varianten + Fotos"); return 3
    r = seite_bauen(bauteile, a.aus, os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(od)))) , hinweise)
    print(f"FORMSEITE {len(bauteile)} Bauteil(e) -> {a.aus} ({r['bytes'] / 1024:.0f} kB, Seite {r['seite_id']}), gesamt {_t.time() - t_start:.0f} s"); return 0


if __name__ == "__main__":
    sys.exit(main())
