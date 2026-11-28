import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
S = sys.argv[1]
st = {'b': 'Bestand 24.11.', 'e': '1128e', 'h': '1128h'}
col = {'b': 'tab:green', 'e': 'tab:blue', 'h': 'tab:red'}
fig, ax = plt.subplots(2, 4, figsize=(20, 12), sharey=True)
views = (('+x Nord (Silhouette)', 0, 1), ('-x Sued', 0, -1), ('+y West', 1, 1), ('-y Ost', 1, -1))
for k in st:
    P = np.load(f'{S}/{k}_alle.npy')
    P = P[(P[:, 2] > 0.5) & (P[:, 0] > -8.6) & (P[:, 0] < 4.4) & (P[:, 1] > 8.4) & (P[:, 1] < 21.6)]
    zs = np.unique(P[:, 2])
    for j, (nm, a_, sg) in enumerate(views):
        e, lat = [], []
        for z in zs:
            q = P[P[:, 2] == z]; i = np.argmax(sg * q[:, a_]); e.append(q[i, a_]); lat.append(q[i, 1 - a_])
        ax[0, j].plot(e, zs, color=col[k], label=st[k]); ax[1, j].plot(lat, zs, '.', ms=3, color=col[k])
        ax[0, j].set_title(nm + ': aeusserste Lage [m]'); ax[1, j].set_title(nm + ': wo quer (andere Achse) [m]')
ax[0, 0].legend(); ax[0, 0].set_ylabel('z [m]'); ax[1, 0].set_ylabel('z [m]')
for a in ax.ravel(): a.grid(alpha=.3)
fig.tight_layout(); fig.savefig(f'{S}/silhouette.png', dpi=60)
