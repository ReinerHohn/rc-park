import json,glob,os,math,sys,subprocess
import numpy as np, cv2
S="/tmp/claude-29999/s/679559159377/scratchpad"
MP="/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/schwabentor-1122/messprotokoll"
rng=np.random.default_rng(1)
_c={}
def kam(n):
    if n not in _c:
        _c[n]=json.load(open(f"{MP}/K-{n}.json"))["kamera"]
    return _c[n]
def proj(K,P,k1=None):
    R=cv2.Rodrigues(np.array(K["rvec"],float))[0]; t=np.array(K["t"],float)
    X=(np.atleast_2d(P)@R.T)+t; x,y=X[:,0]/X[:,2],X[:,1]/X[:,2]
    k=float(K.get("k1") or 0.0) if k1 is None else k1
    s=1+k*(x*x+y*y); return K["f_px"]*x*s+K["cx"],K["f_px"]*y*s+K["cy"],X[:,2]
def strahl(K,u,v,k1=None):
    k=float(K.get("k1") or 0.0) if k1 is None else k1
    xd=(u-K["cx"])/K["f_px"]; yd=(v-K["cy"])/K["f_px"]; xu,yu=xd,yd
    for _ in range(20):
        s=1+k*(xu*xu+yu*yu); xu,yu=xd/s,yd/s
    R=cv2.Rodrigues(np.array(K["rvec"],float))[0]; t=np.array(K["t"],float); C=-R.T@t
    d=R.T@np.array([xu,yu,1.0]); return C,d/np.linalg.norm(d)
def tri(obs,k1mode="K"):
    """obs: {name:(u,v)}; k1mode 'K' = SfM-k1, 'zero' = 0. liefert X, res{name}, spreizung"""
    names=list(obs); Ks={n:kam(n) for n in names}
    kk=lambda n: None if k1mode=="K" else 0.0
    Sx=[strahl(Ks[n],*obs[n],k1=kk(n)) for n in names]
    A=np.zeros((3,3)); b=np.zeros(3)
    for C,d in Sx:
        M=np.eye(3)-np.outer(d,d); A+=M; b+=M@C
    X=np.linalg.solve(A,b)
    for _ in range(30):
        J=[];r=[]
        for n in names:
            u,v,_=proj(Ks[n],X,kk(n)); r+=[u[0]-obs[n][0],v[0]-obs[n][1]]
            for e in np.eye(3)*1e-4:
                u2,v2,_=proj(Ks[n],X+e,kk(n)); J.append(((u2[0]-u[0])/1e-4,(v2[0]-v[0])/1e-4))
        J=np.array(J).reshape(len(names),3,2).transpose(0,2,1).reshape(-1,3)
        dx=np.linalg.lstsq(J,-np.array(r),rcond=None)[0]; X=X+dx
        if np.linalg.norm(dx)<1e-6: break
    res={}
    for n in names:
        u,v,_=proj(Ks[n],X,kk(n)); res[n]=float(math.hypot(u[0]-obs[n][0],v[0]-obs[n][1]))
    Cs=[s[0] for s in Sx]
    spr=max(math.degrees(math.acos(np.clip(np.dot((a-X)/np.linalg.norm(a-X),(c-X)/np.linalg.norm(c-X)),-1,1))) for a in Cs for c in Cs)
    return X,res,spr
def sess(n):
    for key,s in (("IMG_20261106","S06.11"),("IMG_20261123","S23.11"),("IMG_20261128","S28.11"),("IMG_20261126","S26.11"),
                  ("commons_orig2","commons_orig2"),("video_frames","video_frames"),("netz_commons","netz_commons"),("dl_openverse","netz_openverse"),("online2","online2")):
        if key in n: return s
    return "andere"
def rand(n,u,v):
    K=kam(n); return math.hypot(u-K["cx"],v-K["cy"])/math.hypot(K["cx"],K["cy"])
def typ(n):
    K=kam(n); return "zusatz(k1=0)" if K.get("herkunft")=="abgeleitet" else ("buendel" if K.get("brennweite_quelle")=="buendel" else "sonst")

sets={}
O=json.load(open(S+"/klicks.json"))
for p in "BRL": sets["opus_"+p]={n:tuple(v) for n,v in O[p].items()}
M=json.load(open(S+"/marken.json"))["punkte"]
for p,d in M.items(): sets["codex_"+p]={k["foto"]:tuple(k["markiert_px"]) for k in d["kameras"]}
print({k:len(v) for k,v in sets.items()})
rows=[]
out={}
for name,obs in sets.items():
    try: X,res,spr=tri(obs)
    except Exception as e: print(name,"ERR",e); continue
    X0,res0,spr0=tri(obs,"zero")
    print(f"{name}: n={len(obs)} X={np.round(X,2).tolist()} med={np.median(list(res.values())):.1f} spr={spr:.1f} | k1=0: med={np.median(list(res0.values())):.1f}")
    out[name]=dict(X=X.tolist(),med=float(np.median(list(res.values()))),med_k1zero=float(np.median(list(res0.values()))),spr=spr,n=len(obs))
    for n,(u,v) in obs.items():
        K=kam(n); C=strahl(K,K["cx"],K["cy"])[0]
        rows.append(dict(satz=name,foto=n,sess=sess(n),typ=typ(n),k1=float(K.get("k1") or 0),rand=rand(n,u,v),dist=float(np.linalg.norm(C-X)),res=res[n],res_k1zero=res0[n],spr=spr))
json.dump(dict(rows=rows,out=out),open(S+"/rows.json","w"),indent=1)
for r in rows: print(f"{r['satz']:9s} {r['sess']:14s} {r['typ']:13s} k1={r['k1']:6.3f} rand={r['rand']:.2f} dist={r['dist']:5.1f} res={r['res']:5.1f} res_k1=0:{r['res_k1zero']:5.1f} {r['foto'][-28:]}")
