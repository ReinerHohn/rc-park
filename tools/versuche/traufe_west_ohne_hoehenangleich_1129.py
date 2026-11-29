import sys,json,trimesh,numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0,'/home/oem/git/rc-park/.claude/worktrees/agent-aa4e98a458dcf795c/tools'); import hoehen_angleich as H
W='/media/oem/rcdaten/tmp/agent_traufe_1129/'
J=json.load(open(W+'b/hoehen_angleich.json'))
m=trimesh.load('/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129b_2026-11-29_1409.stl')
S=87/1000.
V=np.asarray(m.vertices,float)*S
dz=H.verschiebung(V,J); print('Vertices mit dz>0.01:',int((abs(dz)>0.01).sum()),'max',dz.max())
Q=H.zurueckrechnen(V,J).astype(float)/S
mu=trimesh.Trimesh(Q,m.faces,process=False)
d=np.load(W+'west_tiefe.npz'); xs,zs=d['xs'],d['zs']; X,Z=np.meshgrid(xs,zs)
o=np.c_[X.ravel(),np.full(X.size,400.0),Z.ravel()]; r=np.tile([0,-1,0],(X.size,1))
loc,ri,_=mu.ray.intersects_location(o,r,multiple_hits=False); Y=np.full(X.size,np.nan); Y[ri]=loc[:,1]; Yu=Y.reshape(X.shape)
np.savez(W+'west_tiefe_b_ohne_hoehenangleich.npz',Yu=Yu)
fig,ax=plt.subplots(2,3,figsize=(20,9))
for i,(k,A_) in enumerate((('1129a',d['1129a']),('1129b',d['1129b']),('1129b ohne Hoehenangleich (+x z36.79)',Yu))):
    im=ax[0,i].imshow(A_,origin='lower',extent=[xs[0],xs[-1],zs[0],zs[-1]],vmin=244,vmax=257,aspect='auto'); ax[0,i].set_title(k+': Tiefe y mm, Blick von West(+y); links -x, rechts +x'); plt.colorbar(im,ax=ax[0,i])
for i,(k,D) in enumerate((('b - a',d['1129b']-d['1129a']),('(b ohne HA) - a',Yu-d['1129a']),('b - (b ohne HA) = Wirkung Hoehenangleich',d['1129b']-Yu))):
    im=ax[1,i].imshow(D,origin='lower',extent=[xs[0],xs[-1],zs[0],zs[-1]],vmin=-4,vmax=4,cmap='RdBu_r',aspect='auto'); ax[1,i].set_title(k+' [mm H0] (rot=weiter aussen)'); plt.colorbar(im,ax=ax[1,i])
plt.tight_layout(); plt.savefig(W+'traufe_west.jpg',dpi=75)
for k,A_ in (('a',d['1129a']),('b',d['1129b']),('b_ohneHA',Yu)):
    # Unterkante der Traufe (+y Ueberstand y>=248.5) je x: niedrigstes z mit Treffer y>248.5 im Band z 425-440
    zu=[]
    for j,x in enumerate(xs):
        c=np.where((A_[:,j]>248.5)&(zs>=427)&(zs<=441))[0]; zu.append(zs[c[0]] if len(c) else np.nan)
    zu=np.array(zu); sel=(xs>-85)&(xs<38)
    p=np.polyfit(xs[sel],zu[sel],1); res=zu[sel]-np.polyval(p,xs[sel])
    print(k,'Traufunterkante +y: Gerade z=%.3f x + %.1f, Rest std %.2f mm, max %.2f mm'%(p[0],p[1],np.nanstd(res),np.nanmax(abs(res))), ' z bei x=-80,-40,0,20,35:',[float(zu[np.argmin(abs(xs-v))]) for v in (-80,-40,0,20,35)])
