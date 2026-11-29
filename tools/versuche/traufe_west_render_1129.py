import trimesh,numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
A='/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129a_2026-11-29_0510.stl'
B='/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129b_2026-11-29_1409.stl'
xs=np.arange(-106,54,0.5); zs=np.arange(405,462,0.25)
X,Z=np.meshgrid(xs,zs); 
res={}
for k,f in (('1129a',A),('1129b',B)):
    m=trimesh.load(f)
    o=np.c_[X.ravel(),np.full(X.size,400.0),Z.ravel()]; d=np.tile([0,-1,0],(X.size,1))
    loc,ri,_=m.ray.intersects_location(o,d,multiple_hits=False)
    Y=np.full(X.size,np.nan); Y[ri]=loc[:,1]; res[k]=Y.reshape(X.shape)
np.savez('/media/oem/rcdaten/tmp/agent_traufe_1129/west_tiefe.npz',xs=xs,zs=zs,**res)
fig,ax=plt.subplots(2,2,figsize=(16,9))
for i,k in enumerate(res):
    im=ax[0,i].imshow(res[k],origin='lower',extent=[xs[0],xs[-1],zs[0],zs[-1]],vmin=244,vmax=257,cmap='viridis',aspect='auto'); ax[0,i].set_title(f'{k}: West(+y) Tiefe y [mm], Ansicht von +y'); plt.colorbar(im,ax=ax[0,i])
d=res['1129b']-res['1129a']
im=ax[1,0].imshow(d,origin='lower',extent=[xs[0],xs[-1],zs[0],zs[-1]],vmin=-4,vmax=4,cmap='RdBu',aspect='auto'); ax[1,0].set_title('b - a [mm] (rot = b weiter draussen)'); plt.colorbar(im,ax=ax[1,0])
for k,c in (('1129a','b'),('1129b','r')):
    for xc,ls in ((-80,'-'),(-25,'--'),(30,':')):
        j=np.argmin(abs(xs-xc)); ax[1,1].plot(res[k][:,j],zs,c+ls,label=f'{k} x={xc}')
ax[1,1].set_xlim(244,258); ax[1,1].legend(fontsize=7); ax[1,1].set_title('Schnitte y(z) an drei x'); ax[1,1].set_xlabel('y mm'); ax[1,1].set_ylabel('z mm')
plt.tight_layout(); plt.savefig('/media/oem/rcdaten/tmp/agent_traufe_1129/traufe_west.jpg',dpi=80)
