#!/usr/bin/env python3
"""klick_buendel.py - EINE Sammelseite aus den bestehenden Klickseiten + EIN Rueckweg (15.12.2026, P-D, Zweig klick-sammlung-1215).

  bauen --teil "Titel=seite.html" [--teil ...] --aus sammel.html [--titel T]
     Buendelt fertige Klickseiten (tools/klick_sammelseite.py -> Ecken-Seiten ecken_wahl_v1, tools/form_klickseite.py -> form_wahl_v1) unveraendert als iframe-srcdoc
     in EIN HTML: grosse Reitertasten, je Reiter die Originalseite mit ihren eigenen Tasten (Text kopieren bleibt dort), oben 'ALLES kopieren' = ein Text mit allen
     Exporten {format klick_buendel_v1, teile:[{titel, export}]}. Kopf: <title> + <meta name="claude:search">. Keine neue Klickmethode.
  lesen <buendel_export.json> --manifest sammel_manifest.json --od modelle/<obj> [--neu]
     Teilt den Text auf: ecken_wahl_v1 -> tools/klick_peilpunkte.aus_exporten -> <od>/wahlen/klick_peilpunkte.json; form_wahl_v1 -> tools/form_wahl_lesen (pruefen,
     gewaehlt_aus_export) -> <od>/wahlen/form_wahl.json. Ohne --neu wird zu bestehenden Wahlen dazugelegt (gleiches Bauteil/gleicher Punkt = neue Wahl gilt).
     abweichung_wahl_v1/_v2/_v3 (tools/abweichung_klickseite.py, 16.12.; v2 = mehrere Klassen + Notiz je Stelle; v3 = Tipp zuerst, Strich/Rahmen, alle Stellen gemerkt) -> tools/abweichung_wahl.aus_exporten -> <od>/wahlen/abweichung_wahl.json (Manifest
     abweichung_klick_manifest_v1 mit --manifest dazugeben).
     Danach liest die Kette die Dateien OHNE Umgebungsvariable (tools/nutzer_wahl.py). rc 0 geschrieben, 2 unbrauchbar (nichts geschrieben).
Test: tools/test_klick_sammlung.py
Verwandt: tools/klick_arbeitsliste.py, tools/klick_peilpunkte.py, tools/ecken_wahl_lesen.py"""
import argparse, html as _html, json, os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
FORMAT = "klick_buendel_v1"

KOPF = """<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITEL__</title><meta name="claude:search" content="__SUCHE__">
<style>body{margin:0;font-family:sans-serif;background:#f4f1ea;color:#222}header{padding:10px 12px;background:#fff8d6;border-bottom:2px solid #d4b106}
h1{font-size:20px;margin:0 0 6px}p{margin:4px 0;font-size:15px}.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.tabs button,.gross{font-size:18px;padding:12px 14px;border-radius:10px;border:2px solid #555;background:#fff;min-height:48px}.tabs button.an{background:#2b6cb0;color:#fff;border-color:#2b6cb0}
.gross{background:#2f855a;color:#fff;border-color:#2f855a;width:100%;margin-top:6px}iframe{width:100%;height:calc(100vh - 60px);border:0;display:none;background:#fff}iframe.an{display:block}
textarea{width:100%;height:70px;font-size:12px;display:none}#msg{font-weight:bold}</style></head><body>
<header><h1>__TITEL__</h1><p>Reiter der Reihe nach antippen und in jedem Reiter waehlen (Nummer, eigener Punkt oder 'nicht erkennbar'). Am Ende hier oben
<b>ALLES kopieren</b> und den Text an Claude schicken.</p><div class="tabs" id="tabs"></div>
<button class="gross" id="alles">ALLES kopieren</button> <span id="msg"></span><textarea id="aus" placeholder="hier erscheint der Text zum Kopieren"></textarea></header>
__RAHMEN__
<script>const T=__TEILE__;const tabs=document.getElementById('tabs');const F=[...document.querySelectorAll('iframe')];
function zeig(i){F.forEach((f,j)=>f.classList.toggle('an',i===j));[...tabs.children].forEach((b,j)=>b.classList.toggle('an',i===j))}
T.forEach((t,i)=>{const b=document.createElement('button');b.textContent=(i+1)+'. '+t;b.onclick=()=>zeig(i);tabs.appendChild(b)});zeig(0);
function sammeln(){const teile=[];F.forEach((f,i)=>{let e=null,fehler=null;try{const w=f.contentWindow;e=w.exportJson?w.exportJson():(w.__export?w.__export():null)}catch(x){fehler=String(x)}
 teile.push({titel:T[i],export:e,fehler:fehler})});return {format:'klick_buendel_v1',zeit:new Date().toISOString(),teile:teile}}
document.getElementById('alles').onclick=()=>{const j=JSON.stringify(sammeln());const t=document.getElementById('aus'),m=document.getElementById('msg');t.style.display='block';t.value=j;t.focus();t.select();let ok=false;
 try{ok=document.execCommand('copy')}catch(x){}if(!ok&&navigator.clipboard){navigator.clipboard.writeText(j).then(()=>{m.textContent='Text kopiert'},()=>{m.textContent='Kopieren gesperrt: Text markieren und kopieren'})}
 else m.textContent=ok?'Text kopiert':'Kopieren gesperrt: Text markieren und kopieren'};
window.__sammeln=sammeln;
if(location.hash==='#selbsttest')window.addEventListener('load',()=>setTimeout(()=>{const s=sammeln();document.getElementById('aus').style.display='block';document.getElementById('msg').textContent='SELBSTTEST '+s.teile.map(t=>t.titel+': '+(t.export?t.export.format:'FEHLER '+t.fehler)).join(' | ')},0));</script></body></html>"""


def bauen(teile, aus, titel="Klick-Sammlung", suche="Klickseite Sammlung Ecken Formwahl Peilpunkte Nutzerwahl"):
    """teile: [(titel, pfad)] -> HTML; -> Bytes."""
    rahmen = "\n".join(f'<iframe title="{_html.escape(t)}" srcdoc="{_html.escape(open(p, encoding="utf-8").read(), quote=True)}"></iframe>' for t, p in teile)
    h = (KOPF.replace("__TITEL__", _html.escape(titel)).replace("__SUCHE__", _html.escape(suche, quote=True)).replace("__TEILE__", json.dumps([t for t, _ in teile], ensure_ascii=False))
         .replace("__RAHMEN__", rahmen))
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); open(aus, "w", encoding="utf-8").write(h)
    return os.path.getsize(aus)


ABW_FORMATE = ("abweichung_wahl_v1", "abweichung_wahl_v2", "abweichung_wahl_v3")   # = abweichung_wahl.FORMATE (Test prueft Gleichheit)


def lesen(B, manifest, od, neu=False, log=print):
    """Buendel-Export -> schreibt <od>/wahlen/klick_peilpunkte.json und/oder form_wahl.json. -> (geschrieben[], fehler[])."""
    import klick_peilpunkte as KP, form_wahl_lesen as FW
    if not isinstance(B, dict) or B.get("format") != FORMAT: return [], [f"Format ist nicht {FORMAT}"]
    E = [t["export"] for t in B.get("teile") or [] if isinstance(t.get("export"), dict) and t["export"].get("format") == "ecken_wahl_v1"]
    Fm = [t["export"] for t in B.get("teile") or [] if isinstance(t.get("export"), dict) and t["export"].get("format") == FW.FORMAT]
    Ab = [t["export"] for t in B.get("teile") or [] if isinstance(t.get("export"), dict) and t["export"].get("format") in ABW_FORMATE]
    fe = [f"Teil {t.get('titel')}: Export nicht lesbar ({t.get('fehler')})" for t in B.get("teile") or [] if not isinstance(t.get("export"), dict)]
    if fe: return [], fe
    wd = os.path.join(od, "wahlen"); out = {}; f = []
    if E:
        pk = os.path.join(wd, KP.WAHL_ART + ".json"); alt = None if neu or not os.path.exists(pk) else json.load(open(pk))
        D, f1 = KP.aus_exporten(E, manifest, alt); f += f1; out[pk] = D
    for d in Fm:
        f2 = FW.pruefen(d)
        if f2: f += f2; continue
        pf = os.path.join(wd, FW.WAHL_ART + ".json"); alt = out.get(pf) or (None if neu or not os.path.exists(pf) else json.load(open(pf)))
        g = FW.gewaehlt_aus_export(d); bt = dict((alt or {}).get("bauteile") or {}); bt.update(g)
        kw = sorted(set((alt or {}).get("keine_wahl") or []) - set(g) | {w["bauteil"] for w in d["wahlen"] if w.get("variante") is None and w["bauteil"] not in bt})
        out[pf] = dict(quelle=dict(werkzeug="tools/klick_buendel.py", seite_id=d.get("seite_id"), kamera_bezug=d.get("kamera_bezug"), format=FW.FORMAT), bauteile=bt, keine_wahl=kw,
                       keine_wahl_gruende={w["bauteil"]: w["grund"] for w in d["wahlen"] if w.get("variante") is None and w["bauteil"] in kw}, verworfen_fotos=d.get("verworfen_fotos") or [])
    if Ab:
        import abweichung_wahl as AW
        MA = dict(seiten=[x for m in manifest.get("_abweichung") or [] for x in m.get("seiten") or []], flecken={k: v for m in manifest.get("_abweichung") or [] for k, v in (m.get("flecken") or {}).items()},
                  stl_sha1=next((m.get("stl_sha1") for m in manifest.get("_abweichung") or []), None))
        pa = os.path.join(wd, AW.WAHL_ART + ".json"); alt = None if neu or not os.path.exists(pa) else json.load(open(pa))
        for e in Ab:
            D, f3 = AW.aus_export(e, MA, alt); f += f3
            if D: out[pa] = alt = D
    if f: return [], f
    os.makedirs(wd, exist_ok=True)
    for p, D in out.items(): json.dump(D, open(p, "w"), indent=1, ensure_ascii=False); log(f"KLICK-BUENDEL -> {p}")
    return list(out), []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="befehl", required=True)
    b = sp.add_parser("bauen"); b.add_argument("--teil", action="append", required=True); b.add_argument("--aus", required=True); b.add_argument("--titel", default="Klick-Sammlung")
    l = sp.add_parser("lesen"); l.add_argument("export"); l.add_argument("--manifest", action="append", required=True, help="Manifest(e) der Sammelseiten (klick_kanten_manifest.json, klick_lage_manifest.json)"); l.add_argument("--od", required=True); l.add_argument("--neu", action="store_true")
    a = ap.parse_args(argv)
    if a.befehl == "bauen":
        T = [tuple(x.split("=", 1)) for x in a.teil]; n = bauen(T, a.aus, a.titel); print(f"KLICK-BUENDEL {len(T)} Teile -> {a.aus} ({n / 1e6:.1f} MB)"); return 0
    try: B = json.load(open(a.export)); Ms = [json.load(open(m)) for m in a.manifest]; M = dict(punkte={k: v for m in Ms for k, v in (m.get("punkte") or {}).items()}, _abweichung=[m for m in Ms if m.get("format") == "abweichung_klick_manifest_v1"])
    except (OSError, ValueError) as x: print("KLICK-BUENDEL FEHLER: nicht lesbar:", x); return 2
    g, f = lesen(B, M, a.od, a.neu)
    if f: print("KLICK-BUENDEL FEHLER:", "; ".join(f)); return 2
    print(f"KLICK-BUENDEL {len(g)} Wahl-Datei(en) geschrieben"); return 0


if __name__ == "__main__":
    sys.exit(main())
