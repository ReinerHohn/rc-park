import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
S = sys.argv[1]
st = {'b': 'Bestand 24.11.', 'e': '1128e', 'h': '1128h'}
A = {k: np.load(f'{S}/{k}_alle.npy') for k in st}
# Turm-Ecken (Rahmen x,y): aus Bestand-Schnitt grob
ecken = {'NW (Nord/West)': (3.6, 21.2), 'NO (Nord/Ost)': (3.6, 9.2), 'SW (Sued/West)': (-8.0, 21.0), 'SO (Sued/Ost)': (-8.0, 9.0)}
fig, ax = plt.subplots(3, 4, figsize=(20, 15))
for i, k in enumerate(st):
    P = A[k]; P = P[(P[:, 2] > 4) & (P[:, 2] < 35.5)]
    for j, (nm, (cx, cy)) in enumerate(ecken.items()):
        q = P[(np.abs(P[:, 0] - cx) < 1.2) & (np.abs(P[:, 1] - cy) < 1.2)]
        a = ax[i, j]; sc = a.scatter(q[:, 0], q[:, 1], c=q[:, 2], s=0.3, cmap='viridis', vmin=4, vmax=35.5)
        a.set_xlim(cx - 1.2, cx + 1.2); a.set_ylim(cy - 1.2, cy + 1.2); a.set_aspect('equal'); a.grid(alpha=.3)
        a.set_title(f'{st[k]} Ecke {nm}')
fig.colorbar(sc, ax=ax, shrink=0.5, label='z [m]')
fig.savefig(f'{S}/ecken.png', dpi=55)
# Silhouette je Ansicht (wie seiten.jpg): aeusserste Ausdehnung je z-Scheibe, Turmbereich
turm = dict(x=(-8.6, 4.4), y=(8.4, 21.6))
print('Silhouette je z (4..35 m): Lage-Median, RMS um Gerade, Anzahl Spruenge > 5 cm (H0 0,6 mm)')
for k in st:
    P = A[k]; P = P[(P[:, 2] > 4) & (P[:, 2] < 35.5) & (P[:, 0] > turm['x'][0]) & (P[:, 0] < turm['x'][1]) & (P[:, 1] > turm['y'][0]) & (P[:, 1] < turm['y'][1])]
    zs = np.unique(P[:, 2]); out = []
    for nm, ax_, sg in (('+x Nord', 0, 1), ('-x Sued', 0, -1), ('+y West', 1, 1), ('-y Ost', 1, -1)):
        e = np.array([(sg * P[P[:, 2] == z, ax_]).max() for z in zs])
        c = np.polyfit(zs, e, 1); r = e - np.polyval(c, zs)
        out.append(f"{nm}: {sg*np.median(e):+.2f} m, RMS {r.std()*100:.1f} cm, Spruenge>5cm {int((np.abs(np.diff(e))>0.05).sum())}, Lot {np.degrees(np.arctan(c[0])):+.2f} Grad")
    print(st[k], ' | '.join(out))
