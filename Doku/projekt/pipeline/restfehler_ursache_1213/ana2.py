import json,math,sys,collections
import numpy as np
sys.argv=["x"]
exec(open("/tmp/claude-29999/s/679559159377/scratchpad/ana.py").read().split("sets={}")[0])
S="/tmp/claude-29999/s/679559159377/scratchpad"
D=json.load(open(S+"/rows.json")); rows=D["rows"]; out=D["out"]
for r in rows:
    K=kam(r["foto"]); r["res_m"]=r["res"]*r["dist"]/K["f_px"]; r["pxm"]=K["f_px"]/r["dist"]
def rank(a):
    o=np.argsort(a); r=np.empty(len(a)); r[o]=np.arange(len(a)); return r
def spear(a,b): return float(np.corrcoef(rank(np.array(a)),rank(np.array(b)))[0,1])
def pres(x,y,z):  # partial spearman x,y | z
    rx,ry,rz=rank(np.array(x)),rank(np.array(y)),rank(np.array(z))
    def resid(a,b): A=np.vstack([b,np.ones_like(b)]).T; return a-A@np.linalg.lstsq(A,a,rcond=None)[0]
    return float(np.corrcoef(resid(rx,rz),resid(ry,rz))[0,1])
print("== alle Beobachtungen n=",len(rows))
print("Median px",np.median([r["res"] for r in rows]),"Median m",np.median([r["res_m"] for r in rows]))
for grp,sel in (("opus",lambda r:r["satz"].startswith("opus")),("codex",lambda r:r["satz"].startswith("codex")),("opus ohne L",lambda r:r["satz"] in("opus_B","opus_R")),("codex ohne L? (codex_L=opus_R)",lambda r:r["satz"].startswith("codex"))):
    R=[r for r in rows if sel(r)]
    print(grp,"n",len(R),"px med",round(np.median([r["res"] for r in R]),1),"m med",round(np.median([r["res_m"] for r in R]),3),"dist med",round(np.median([r["dist"] for r in R]),1),"px/m med",round(np.median([r["pxm"] for r in R]),0))
print("\n== H1 Sitzung (alle Satz, ohne opus_L)")
for lab,sel in (("ohne opus_L",lambda r:r["satz"]!="opus_L"),("alle",lambda r:True),("nur codex",lambda r:r["satz"].startswith("codex")),("nur opus B/R",lambda r:r["satz"] in("opus_B","opus_R"))):
    g=collections.defaultdict(list)
    for r in rows:
        if sel(r): g[r["sess"]].append(r)
    print(lab)
    for s,R in sorted(g.items()): print(f"  {s:15s} n={len(R):2d} px med {np.median([r['res'] for r in R]):5.1f}  m med {np.median([r['res_m'] for r in R]):.3f}  dist med {np.median([r['dist'] for r in R]):4.1f}")
print("Typ buendel vs zusatz (ohne opus_L):")
for t in ("buendel","zusatz(k1=0)","sonst"):
    R=[r for r in rows if r["typ"]==t and r["satz"]!="opus_L"]
    if R: print(" ",t,len(R),round(np.median([r["res"] for r in R]),1),"px")
print("\n== H1b nur-Sitzung-Triangulation (n>=3 einer Sitzung, je Punktsatz)")
sets={}
O=json.load(open(S+"/klicks.json"))
for p in "BRL": sets["opus_"+p]={n:tuple(v) for n,v in O[p].items()}
M=json.load(open(S+"/marken.json"))["punkte"]
for p,d in M.items(): sets["codex_"+p]={k["foto"]:tuple(k["markiert_px"]) for k in d["kameras"]}
for nm,obs in sets.items():
    g=collections.defaultdict(dict)
    for n,uv in obs.items(): g[sess(n)][n]=uv
    for s,o in g.items():
        if len(o)>=3:
            X,res,spr=tri(o); full=out[nm]["X"]
            print(f"  {nm} nur {s}: n={len(o)} med {np.median(list(res.values())):.1f}px spr {spr:.1f} Abstand zu Gesamtpunkt {np.linalg.norm(X-np.array(full)):.2f} m")
print("\n== H2 Randabstand")
sel=[r for r in rows if r["satz"]!="opus_L"]
for lab,R in (("alle ohne opus_L",sel),("alle",rows)):
    print(lab,"Spearman(rand,res_px)=",round(spear([r["rand"] for r in R],[r["res"] for r in R]),2),"| partial|dist",round(pres([r["rand"] for r in R],[r["res"] for r in R],[r["dist"] for r in R]),2),"| Spearman(dist,res_px)",round(spear([r["dist"] for r in R],[r["res"] for r in R]),2),"| Spearman(dist,res_m)",round(spear([r["dist"] for r in R],[r["res_m"] for r in R]),2),"| Spearman(rand,res_m)",round(spear([r["rand"] for r in R],[r["res_m"] for r in R]),2))
print("Median-Restfehler je Satz: mit SfM-k1 / k1=0 / Aenderung")
for nm,o in out.items(): print(f"  {nm}: {o['med']:.1f} / {o['med_k1zero']:.1f} / {100*(o['med_k1zero']-o['med'])/o['med']:+.0f} %")
print("alle Beob: med px K",np.median([r['res'] for r in rows]),"k1=0",np.median([r['res_k1zero'] for r in rows]))
print("Kameramodell: nur f,cx,cy,k1 (K-*.json); cameras.txt der Kurzkette?")
print("\n== H3 Monte-Carlo (Klick-Rauschen, Punkt = triangulierter Punkt, Sollwerte rueckprojiziert)")
for sig in (3,5):
    for nm,obs in sets.items():
        X0=np.array(out[nm]["X"]); names=list(obs); meds=[]
        for _ in range(150):
            o={}
            for n in names:
                u,v,_=proj(kam(n),X0); o[n]=(float(u[0])+rng.normal(0,sig),float(v[0])+rng.normal(0,sig))
            meds.append(np.median(list(tri(o)[1].values())))
        print(f"  sigma {sig}px {nm}: erwarteter Median {np.mean(meds):.1f} (5-95%: {np.percentile(meds,5):.1f}-{np.percentile(meds,95):.1f}) gemessen {out[nm]['med']:.1f}")
# sigma, das gemessenen Median erklaert
print("  Noetiges sigma fuer gemessenen Median:")
for nm,obs in sets.items():
    X0=np.array(out[nm]["X"]); names=list(obs)
    for sig in (3,6,9,12,15,20):
        meds=[]
        for _ in range(60):
            o={n:(float(proj(kam(n),X0)[0][0])+rng.normal(0,sig),float(proj(kam(n),X0)[1][0])+rng.normal(0,sig)) for n in names}
            meds.append(np.median(list(tri(o)[1].values())))
        if np.mean(meds)>=out[nm]["med"]: print(f"   {nm}: sigma ~{sig} px (gemessen {out[nm]['med']:.1f})"); break
print("\n== H4 Kreuzprojektion (Punkt aus Satz A in Fotos von Satz B, Abstand zu B-Klick) + Punktabstand")
for a,b in (("opus_B","codex_B"),("opus_R","codex_L"),("opus_L","codex_R")):
    Xa=np.array(out[a]["X"]); Xb=np.array(out[b]["X"])
    def kr(X,obs):
        return [math.hypot(proj(kam(n),X)[0][0]-uv[0],proj(kam(n),X)[1][0]-uv[1]) for n,uv in obs.items()]
    e1=kr(Xa,sets[b]); e2=kr(Xb,sets[a])
    print(f"  {a} vs {b}: 3D {np.linalg.norm(Xa-Xb):.2f} m | Punkt {a} in Fotos {b}: med {np.median(e1):.1f}px | Punkt {b} in Fotos {a}: med {np.median(e2):.1f}px")
# Rest: die gemeinsamen Fotos
print("gemeinsame Fotos Opus/Codex:",set(sets["opus_B"])&set(sets["codex_B"]),set(sets["opus_R"])&set(sets["codex_L"]))
# Codex-Satz nur nahe Fotos (dist<22) vs nur ferne
print("\n== Entfernungsprobe (gleicher Punkt, nahe vs ferne Fotos)")
for nm in ("codex_B","codex_L","codex_R","opus_B","opus_R"):
    R=[r for r in rows if r["satz"]==nm]
    n_=[r for r in R if r["dist"]<25]; f_=[r for r in R if r["dist"]>=25]
    print(f"  {nm}: nahe(<25m) n={len(n_)} px {np.median([r['res'] for r in n_]) if n_ else float('nan'):.1f} m {np.median([r['res_m'] for r in n_]) if n_ else float('nan'):.3f} | ferne n={len(f_)} px {np.median([r['res'] for r in f_]) if f_ else float('nan'):.1f} m {np.median([r['res_m'] for r in f_]) if f_ else float('nan'):.3f}")
# Bild
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
cols={"S06.11":"#1f77b4","S23.11":"#d62728","S26.11":"#2ca02c","S28.11":"#9467bd","commons_orig2":"#ff7f0e","video_frames":"#8c564b","netz_openverse":"#e377c2","andere":"#7f7f7f"}
fig,ax=plt.subplots(1,2,figsize=(14,6.2))
for s,c in cols.items():
    R=[r for r in rows if r["sess"]==s]
    if not R: continue
    for a_,key in zip(ax,("rand","dist")):
        a_.scatter([r[key] for r in R],[r["res"] for r in R],c=c,s=[90 if r["satz"].startswith("opus") else 90 for r in R],marker="o",edgecolor="k",label=f"{s} (n={len(R)})")
for r in rows:
    if r["satz"]=="opus_L":
        for a_,key in zip(ax,("rand","dist")): a_.scatter([r[key]],[r["res"]],s=260,facecolors="none",edgecolors="k",linewidths=1.5)
ax[0].set_xlabel("Randabstand (0 Mitte, 1 Ecke)",fontsize=14); ax[1].set_xlabel("Entfernung Kamera-Punkt (m)",fontsize=14)
for a_ in ax: a_.set_ylabel("Restfehler (px)",fontsize=14); a_.tick_params(labelsize=13); a_.grid(alpha=.3)
ax[0].set_title("Restfehler gegen Randabstand\n(Kreis gross = Opus-L, kein sicherer Punkt)",fontsize=14)
ax[1].set_title("Restfehler gegen Entfernung",fontsize=14)
ax[0].legend(fontsize=11,loc="upper right")
rho=spear([r["rand"] for r in sel],[r["res"] for r in sel]); rho2=spear([r["dist"] for r in sel],[r["res"] for r in sel])
ax[0].text(.02,.95,f"Spearman Rand/Fehler = {rho:+.2f}",transform=ax[0].transAxes,fontsize=14,va="top"); ax[1].text(.02,.95,f"Spearman Entfernung/Fehler = {rho2:+.2f}",transform=ax[1].transAxes,fontsize=14,va="top")
plt.tight_layout(); plt.savefig(S+"/restfehler.jpg",dpi=80,pil_kwargs={"quality":80}); print("bild ok")
