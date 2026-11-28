import sys, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
S = sys.argv[1]
st = {'b': 'Bestand 24.11.', 'e': '1128e', 'h': '1128h'}
col = {'b': 'tab:green', 'e': 'tab:blue', 'h': 'tab:red'}
D = {k: np.load(f'{S}/{k}.npz') for k in st}
seite = {'f00_wand': 'Nord +x', 'f01_wand': 'Sued -x', 'f02_wand': 'Ost -y', 'f03_wand': 'West +y'}
def fit(z, y):
    k = np.isfinite(y)
    if k.sum() < 10: return None
    A = np.c_[np.ones(k.sum()), z[k]]; c, *_ = np.linalg.lstsq(A, y[k], rcond=None)
    r = y[k] - A @ c
    return c, r
for w in seite:
    fig, ax = plt.subplots(1, 3, figsize=(15, 7), sharey=True)
    for k in st:
        z = D[k]['zs']; y = D[k][f'{w}_w']; lo = D[k][f'{w}_lo']; hi = D[k][f'{w}_hi']
        out = [st[k]]
        f = fit(z, y)
        if f:
            c, r = f
            out.append(f"Wand w {np.nanmedian(y):+.3f} m, Neigung {np.degrees(np.arctan(c[1])):+.2f} Grad ({c[1]*100:+.2f} cm/m), Rest RMS {r.std()*100:.1f} cm (H0 {r.std()/0.087:.2f} mm), max {np.abs(r).max()*100:.0f} cm")
        for nm, v in (('lo', lo), ('hi', hi)):
            g = fit(z, v)
            if g:
                c2, r2 = g
                d1 = np.abs(np.diff(v[np.isfinite(v)]))
                out.append(f"Kante {nm}: Mitte {np.nanmedian(v):+.2f} m, Rest RMS {r2.std()*100:.1f} cm, p95 {np.percentile(np.abs(r2),95)*100:.0f} cm, Sprung>10cm {int((d1>0.10).sum())}x, max Sprung {d1.max()*100:.0f} cm")
        q = D[k][f'{w}_quer']; out.append(f"quer p90 |Abw| median {np.nanmedian(q)*100:.1f} cm")
        print(w, seite[w], ' | '.join(out))
        ax[0].plot(y, z, color=col[k], label=st[k]); ax[1].plot(lo, z, color=col[k]); ax[2].plot(hi, z, color=col[k])
    ax[0].set_title(f'{w} ({seite[w]}): Wandlage w(z) [m]'); ax[1].set_title('Kante u-min (Rand) [m]'); ax[2].set_title('Kante u-max (Rand) [m]')
    ax[0].set_ylabel('z [m real]'); ax[0].legend()
    for a in ax: a.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f'{S}/profil_{w}.png', dpi=70); plt.close(fig)
# Draufsicht
fig, ax = plt.subplots(1, 4, figsize=(20, 5.5))
for i, zz in enumerate((3, 12, 25, 34)):
    for k in st:
        P = np.load(f'{S}/{k}_z{zz}.npy')
        ax[i].plot(P[:, 0], P[:, 1], ',', color=col[k], alpha=.6, label=st[k])
    ax[i].set_title(f'Schnitt z={zz} m'); ax[i].set_aspect('equal'); ax[i].grid(alpha=.3)
    ax[i].set_xlim(-10, 6); ax[i].set_ylim(7, 23)
ax[0].legend(markerscale=40)
fig.tight_layout(); fig.savefig(f'{S}/draufsicht.png', dpi=70)
