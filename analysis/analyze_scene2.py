# analyze_scene2.py : 장면 2 (Bistro) 실험 A·B·C
#   A: 틀린 픽셀 비율 대 공유 비율 (시점 무리별: 앉은 시점 / 선 시점 / 전체)
#   B: 예측 상한 검증 (선형 값) + 화면 값(sRGB)에서 1/255를 넘는 비율
#   C: 반사 무리(낮음/중간/높음) × 시점 무리별 공유 비율 (오차 0 설정, 같은 화질 설정)
import os, sys, csv, json
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = r'C:\usr\CSE4330_VR'
sys.path.insert(0, os.path.join(BASE, 'scene1'))
import make_sh as M                                   # sh_basis, normalize

CAP = os.path.join(BASE, 'captures', 'scene2')
NPZ = os.path.join(BASE, 'scene2', 'out', 'bistro.npz')
OUT = os.path.join(BASE, 'analysis', 'scene2')
LEVELS = [0.1, 0.5, 1.0]                              # 틀린 픽셀 비율 기준선 (%)
GROUPS = ['seated', 'standing', 'all']                # 기준점 0, 1, 전체
TIERS = ['low (r* < 2 m)', 'mid (2-4.5 m)', 'high (>= 4.5 m)']
EYES = 'LR'
SAME_Q = 0.1                                          # 실험 C의 '같은 화질' 기준 (%)
os.makedirs(OUT, exist_ok=True)

def srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)

lay = json.load(open(os.path.join(CAP, 'layout.json'), encoding='utf-8'))
ipd, tau = lay['ipd'], lay['tau']
cosmax = np.cos(np.radians(lay['share_max_deg']))
vp_anchor = np.array([v['anchor'] for v in lay['viewpoints']])
vp_center = np.array([v['center'] for v in lay['viewpoints']], float)
vp_right = np.array([v['right'] for v in lay['viewpoints']], float)
nvp = len(vp_anchor)
def in_group(v, g):
    return g == 2 or vp_anchor[v] == g

# ======================= 실험 A =======================
rows = list(csv.DictReader(open(os.path.join(CAP, 'share_ratio.csv'), encoding='utf-8')))
configs = {}
for r in rows:
    c = configs.setdefault(r['config'], dict(method=int(r['method']), param=float(r['param']), ratio={}))
    c['ratio'][int(r['vp'])] = float(r['ratio'])

def load(cfg, vp, eye):
    return np.asarray(Image.open(os.path.join(CAP, cfg, f'vp{vp:02d}_{eye}.png')).convert('RGB'))

gt = {(v, e): load('m1', v, e) for v in range(nvp) for e in EYES}
mask = {k: ~((g[..., 0] == 255) & (g[..., 1] == 0) & (g[..., 2] == 255)) for k, g in gt.items()}

# 이미지마다 틀린 픽셀 비율을 한 번만 계산
wrong_img, maxd_img = {}, {}
for name in configs:
    for (v, e), g in gt.items():
        d = np.abs(load(name, v, e).astype(np.int16) - g.astype(np.int16)).max(-1)[mask[(v, e)]]
        wrong_img[(name, v, e)] = (d > 1).mean() * 100
        maxd_img[(name, v, e)] = int(d.max())
    print(f'  {name} done')

results = []
for gi, gname in enumerate(GROUPS):
    vs = [v for v in range(nvp) if in_group(v, gi)]
    for name, c in configs.items():
        w = [wrong_img[(name, v, e)] for v in vs for e in EYES]
        results.append(dict(group=gname, config=name, method=c['method'], param=c['param'],
                            share=float(np.mean([c['ratio'][v] for v in vs]) * 100),
                            wrong=float(np.mean(w)), wrong_max=float(np.max(w)),
                            maxdiff=max(maxd_img[(name, v, e)] for v in vs for e in EYES)))
results.sort(key=lambda r: (GROUPS.index(r['group']), r['method'], r['param']))
with open(os.path.join(OUT, 'results_A.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.DictWriter(f, fieldnames=list(results[0].keys())); wr.writeheader(); wr.writerows(results)

def at_level(points, w, geometric):
    pts = sorted(points, key=lambda p: (p['share'], p['wrong']))
    for a, b in zip(pts, pts[1:]):
        if a['wrong'] <= w < b['wrong']:
            t = (w - a['wrong']) / (b['wrong'] - a['wrong'])
            share = a['share'] + t * (b['share'] - a['share'])
            param = a['param'] * (b['param'] / a['param']) ** t if geometric else a['param'] + t * (b['param'] - a['param'])
            return share, param
    if pts and pts[-1]['wrong'] <= w:
        return pts[-1]['share'], pts[-1]['param']
    if pts and pts[0]['wrong'] > w:
        return 0.0, float('nan')                      # 가장 적게 공유해도 w%를 넘음
    return float('nan'), float('nan')

summary = {}
for gname in GROUPS:
    R = [r for r in results if r['group'] == gname]
    print(f'\n[실험 A · {gname}]')
    print(f'{"config":12s} {"share%":>7s} {"wrong%":>8s} {"worst%":>8s} {"maxdiff":>7s}')
    for r in R:
        print(f'{r["config"]:12s} {r["share"]:7.2f} {r["wrong"]:8.4f} {r["wrong_max"]:8.4f} {r["maxdiff"]:7d}')
    m3 = [r for r in R if r['method'] == 2]; m4 = [r for r in R if r['method'] == 3]
    print(f'{"wrong%":>7s} {"③ share":>9s} {"④ share":>9s} {"④-③ %p":>9s}   {"③ r*":>7s}  {"④ τ×255":>8s}')
    summary[gname] = {}
    for w in LEVELS:
        s3, p3 = at_level(m3, w, False); s4, p4 = at_level(m4, w, True)
        print(f'{w:7.2f} {s3:9.2f} {s4:9.2f} {s4 - s3:9.2f}   {p3:6.2f} m  {p4 * 255:8.2f}')
        summary[gname][str(w)] = dict(share3=s3, share4=s4, diff=s4 - s3, rstar=p3, tau=p4)
json.dump(summary, open(os.path.join(OUT, 'results_A.json'), 'w'), indent=2)

fig, axes = plt.subplots(2, 2, figsize=(10, 8))
for row, gname in enumerate(GROUPS[:2]):
    R = [r for r in results if r['group'] == gname]
    m2 = [r for r in R if r['method'] == 1]
    top = max(r['wrong'] for r in R) * 1.08 + 1e-3
    for ax, ymax in zip(axes[row], [top, min(top, 1.2)]):
        for meth, lab, mk in [(2, '(3) distance rule', 'o'), (3, '(4) proposed rule', 's')]:
            pts = sorted([r for r in R if r['method'] == meth], key=lambda p: (p['share'], p['wrong']))
            ax.plot([p['share'] for p in pts], [p['wrong'] for p in pts], marker=mk, label=lab)
        if m2:
            ax.scatter([m2[0]['share']], [m2[0]['wrong']], marker='x', color='k', label='(2) share all')
        for w in LEVELS:
            ax.axhline(w, ls='--', lw=0.8, color='gray')
        ax.set_ylim(-0.05 * ymax, ymax); ax.set_xlim(0, 102)
        ax.set_xlabel('shared vertices (%)'); ax.set_ylabel('pixels wrong by > 1/255 (%)')
    axes[row][0].set_title(f'{gname}: all'); axes[row][1].set_title(f'{gname}: zoom')
axes[0][0].legend(loc='upper left')
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig_A.png'), dpi=200); plt.close()

# ======================= 실험 B =======================
d = np.load(NPZ)
obj = lay['objects'][0]
def quat_to_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
Rm = quat_to_mat(obj['rotation'])
pw = (d['v'] * obj['scale']) @ Rm.T + np.array(obj['position'], float)
nw = d['N'] @ Rm.T
C, s = d['sh'], d['s']
# 반사 무리: 재질별 r* 최대로 구분 (낮음 < 2 m <= 중간 < 4.5 m <= 높음)
rstar_v = s * ipd / (2 * tau)
mat_rmax = np.array([rstar_v[d['mat_id'] == k].max() for k in range(len(d['mat_names']))])
mat_tier = np.where(mat_rmax >= 4.5, 2, np.where(mat_rmax >= 2.0, 1, 0))
tier = mat_tier[d['mat_id']]
print('\n[반사 무리] 중간/높음 재질')
for k, name in enumerate(d['mat_names']):
    if mat_tier[k] > 0:
        print(f'  {TIERS[mat_tier[k]]:18s} {name} (r* max {mat_rmax[k]:.2f} m)')
lit = (d['N'] @ M.normalize(np.array(M.LIGHT_DIR, float))) > 0

def eval_sh(Cv, dir_os):
    return np.clip(np.einsum('vk,vkc->vc', M.sh_basis(dir_os), Cv), 0.0, 1.0)

acc = {t: dict(a=[], b=[], disp=[]) for t in range(3)}
for v in range(nvp):
    c = vp_center[v]
    to_c = c - pw
    r = np.linalg.norm(to_c, axis=1)
    sel = np.sum(nw * to_c, axis=1) / r > cosmax
    idx = np.where(sel)[0]
    cc = eval_sh(C[idx], M.normalize(pw[idx] - c) @ Rm)
    bound = s[idx] * ipd / (2 * r[idx])
    share4 = bound < tau
    for e in (c - vp_right[v] * ipd / 2, c + vp_right[v] * ipd / 2):
        ce = eval_sh(C[idx], M.normalize(pw[idx] - e) @ Rm)
        act = np.abs(ce - cc).max(1)
        dsp = np.abs(srgb(ce) - srgb(cc)).max(1)            # 화면 값 차이
        for t in range(3):
            k = tier[idx] == t
            acc[t]['a'].append(act[k]); acc[t]['b'].append(bound[k])
            acc[t]['disp'].append(dsp[k & share4])           # ④가 공유한 점의 화면 값 차이

print('\n[실험 B] 예측 상한 검증 (선형 값) / ④가 공유한 점의 화면 값 차이')
print(f'{"tier":22s} {"samples":>9s} {"violate%":>9s} {"b/a p10":>8s} {"median":>8s} {"p90":>8s}   {"disp>1/255 %":>12s} {"disp max×255":>12s}')
rowsB = []
EDGES = np.linspace(-0.5, 2.5, 121)                  # log10(상한/실제) 구간 (그림 6용)
hcounts, hsamples, hviol = [], [], []
plt.figure(figsize=(6, 4))
for t in range(3):
    a = np.concatenate(acc[t]['a']); b = np.concatenate(acc[t]['b']); dp = np.concatenate(acc[t]['disp'])
    viol = (a > b * (1 + 1e-6) + 1e-9).mean() * 100
    ok = a > 1e-4
    p10, p50, p90 = np.percentile(b[ok] / a[ok], [10, 50, 90]) if ok.any() else (np.nan,) * 3
    dv = (dp > 1 / 255).mean() * 100 if len(dp) else np.nan
    dm = dp.max() * 255 if len(dp) else np.nan
    print(f'{TIERS[t]:22s} {len(a):9d} {viol:9.4f} {p10:8.2f} {p50:8.2f} {p90:8.2f}   {dv:12.3f} {dm:12.2f}')
    rowsB.append(dict(tier=TIERS[t], samples=len(a), violate_pct=viol, ratio_p10=p10, ratio_median=p50,
                      ratio_p90=p90, shared4_display_over_1_pct=dv, shared4_display_max_255=dm))
    if ok.any():
        plt.hist(np.log10(b[ok] / a[ok]), bins=60, histtype='step', label=TIERS[t])
    lr = np.log10(np.clip(b[ok] / a[ok], 10 ** EDGES[0], 10 ** EDGES[-1])) if ok.any() else np.array([])
    hcounts.append(np.histogram(lr, EDGES)[0]); hsamples.append(len(a))
    hviol.append(int((a > b * (1 + 1e-6) + 1e-9).sum()))
plt.xlabel('log10(bound / actual error)'); plt.ylabel('count'); plt.legend(); plt.tight_layout()
plt.savefig(os.path.join(OUT, 'fig_B.png'), dpi=200); plt.close()
np.savez(os.path.join(OUT, 'hist_B.npz'), edges=EDGES, counts=np.array(hcounts),
         samples=np.array(hsamples), violations=np.array(hviol))
with open(os.path.join(OUT, 'results_B.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.DictWriter(f, fieldnames=list(rowsB[0].keys())); wr.writeheader(); wr.writerows(rowsB)

# ======================= 실험 C =======================
settings = {'zero-error': (s.max() * ipd / (2 * tau), tau)}
q = summary['all'][str(SAME_Q)]
if not (np.isnan(q['rstar']) or np.isnan(q['tau'])):
    settings[f'same-quality ({SAME_Q}%)'] = (q['rstar'], q['tau'])

rowsC = []
for label, (rstar, tau4) in settings.items():
    print(f'\n[실험 C · {label}]  ③ r* = {rstar:.2f} m,  ④ τ = {tau4 * 255:.2f}/255   (75° 안의 꼭짓점 중 공유 비율)')
    print(f'{"tier":22s}' + ''.join(f'{g:>26s}' for g in GROUPS[:2]))
    table = {}
    for gi in range(2):
        f3 = {t: [] for t in range(3)}; f4 = {t: [] for t in range(3)}
        f3l = {t: [] for t in range(3)}; f4l = {t: [] for t in range(3)}
        for v in [v for v in range(nvp) if vp_anchor[v] == gi]:
            to_c = vp_center[v] - pw
            r = np.linalg.norm(to_c, axis=1)
            ok = np.sum(nw * to_c, axis=1) / r > cosmax
            sh3 = ok & (r > rstar); sh4 = ok & (s * ipd / (2 * r) < tau4)
            for t in range(3):
                k = ok & (tier == t); kl = k & lit
                f3[t].append(sh3[k].mean() * 100 if k.any() else np.nan)
                f4[t].append(sh4[k].mean() * 100 if k.any() else np.nan)
                f3l[t].append(sh3[kl].mean() * 100 if kl.any() else np.nan)
                f4l[t].append(sh4[kl].mean() * 100 if kl.any() else np.nan)
        for t in range(3):
            table[(gi, t)] = (np.nanmean(f3[t]), np.nanmean(f4[t]), np.nanmean(f3l[t]), np.nanmean(f4l[t]))
            rowsC.append(dict(setting=label, group=GROUPS[gi], tier=TIERS[t],
                              share3=table[(gi, t)][0], share4=table[(gi, t)][1],
                              share3_lit=table[(gi, t)][2], share4_lit=table[(gi, t)][3]))
    for t in range(3):
        print(f'{TIERS[t]:22s}' + ''.join(
            f'   ③ {table[(gi, t)][0]:5.1f}% ④ {table[(gi, t)][1]:5.1f}% (lit {table[(gi, t)][3]:4.0f}%)' for gi in range(2)))

with open(os.path.join(OUT, 'results_C.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.DictWriter(f, fieldnames=list(rowsC[0].keys())); wr.writeheader(); wr.writerows(rowsC)

# 그림 C: 오차 0 설정, 반사 무리 × 시점 무리
Z = [r for r in rowsC if r['setting'] == 'zero-error']
fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
for gi, ax in enumerate(axes):
    R = [r for r in Z if r['group'] == GROUPS[gi]]
    x = np.arange(3)
    ax.bar(x - 0.2, [r['share3'] for r in R], 0.4, label='(3) distance rule')
    ax.bar(x + 0.2, [r['share4'] for r in R], 0.4, label='(4) proposed rule')
    ax.set_xticks(x); ax.set_xticklabels(['low\n(r* < 2 m)', 'mid\n(2-4.5 m)', 'high\n(>= 4.5 m)'])
    ax.set_title(f'{GROUPS[gi]} (zero-error setting)'); ax.set_ylim(0, 100)
axes[0].set_ylabel('shared among vertices within 75° (%)'); axes[0].legend()
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig_C.png'), dpi=200); plt.close()
print(f'\nsaved → {OUT}')