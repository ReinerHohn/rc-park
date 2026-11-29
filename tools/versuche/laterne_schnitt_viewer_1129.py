import trimesh,numpy as np,fast_simplification, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, cv2
S=87/1000.; yc=15.32  # Schnitt durch Mittelstab + Pfosten +-x
fig,ax=plt.subplots(1,4,figsize=(22,8))
for i,(k,f) in enumerate((('1129a','/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129a_2026-11-29_0510.stl'),('1129b','/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129b_2026-11-29_1409.stl'))):
    m=trimesh.load(f,process=False); m.merge_vertices(); V=np.asarray(m.vertices)*S; F=np.asarray(m.faces)
    ms=[(k+' STL',trimesh.Trimesh(V,F,process=False))]
    if k=='1129b':
        Vs,Fs=fast_simplification.simplify(V.astype(np.float32),F.astype(np.int32),target_reduction=1-150000/len(F)); ms.append((k+' wie Viewer (Quadrik 150k)',trimesh.Trimesh(Vs,Fs,process=False)))
    for j,(t,mm) in enumerate(ms):
        a=ax[i+j]
        s=mm.section(plane_origin=[0,yc,0],plane_normal=[0,1,0])
        if s is not None:
            for e in s.discrete: 
                if e[:,2].max()>43: a.plot(e[:,0],e[:,2],'k-',lw=1)
        a.set_xlim(-5,0.6); a.set_ylim(43,54); a.set_aspect('equal'); a.set_title(t+f': Schnitt y={yc:.2f} m'); a.grid(alpha=.3)
im=cv2.imread('/home/oem/git/rc-park/modelle/schwabentor-1122/audit/laterne_foto.jpg')
if im is not None: ax[3].imshow(im[:,:,::-1]); ax[3].set_title('audit/laterne_foto.jpg (1129b, Fotokanten)'); ax[3].axis('off')
plt.tight_layout(); plt.savefig('/media/oem/rcdaten/tmp/agent_traufe_1129/laterne.jpg',dpi=70)
