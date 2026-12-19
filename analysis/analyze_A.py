# analyze_A.py : 실험 A - 공유 비율 대 화질 (③·④ 곡선, 같은 화질에서의 공유 비율 차이)
import os, csv, json
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = r'C:\usr\CSE4330_VR'
CAP = os.path.join(BASE, 'captures', 'scene1')
OUT = os.path.join(BASE, 'analysis', 'scene1')
LEVELS = [0.1, 0.5, 1.0, 2.0]     # 틀린 픽셀 비율 기준선 (%) — 장면 2와 같은 기준선
os.makedirs(OUT, exist_ok=True)

# --- 1. CSV에서 설정별 공유 비율 모으기
rows = list(csv.DictReader(open(os.path.join(CAP, 'share_ratio.csv'), encoding='utf-8')))
configs = {}
for r in rows:
    c = configs.setdefault(r['config'], dict(method=int(r['method']), param=float(r['param']), ratios=[]))
    c['ratios'].append(float(r['ratio']))
nvp = max(int(r['vp']) for r in rows) + 1

def load(cfg, vp, eye):
    path = os.path.join(CAP, cfg, f'vp{vp:02d}_{eye}.png')
    return np.asarray(Image.open(path).convert('RGB'), dtype=np.int16)

# --- 2. 정답(①) 이미지와 물체 마스크 (마젠타가 아닌 픽셀)
gt = {(v, e): load('m1', v, e) for v in range(nvp) for e in 'LR'}
mask = {k: ~((g[..., 0] == 255) & (g[..., 1] == 0) & (g[..., 2] == 255)) for k, g in gt.items()}

# --- 3. 설정마다 틀린 픽셀 비율 (10시점 × 2눈 = 20장 평균)
results = []
for name, c in configs.items():
    wrong, maxd = [], 0
    for (v, e), g in gt.items():
        m = mask[(v, e)]
        diff = np.abs(load(name, v, e) - g).max(-1)[m]      # RGB 중 최대 차이 (0~255)
        wrong.append((diff > 1).mean() * 100)                # 1단계(1/255)보다 큰 픽셀
        maxd = max(maxd, int(diff.max()))
    results.append(dict(config=name, method=c['method'], param=c['param'],
                        share=float(np.mean(c['ratios']) * 100),
                        wrong=float(np.mean(wrong)), wrong_max=float(np.max(wrong)), maxdiff=maxd))

results.sort(key=lambda r: (r['method'], r['param']))
print(f'{"config":12s} {"share%":>7s} {"wrong%":>7s} {"worst%":>7s} {"maxdiff":>7s}')
for r in results:
    print(f'{r["config"]:12s} {r["share"]:7.2f} {r["wrong"]:7.4f} {r["wrong_max"]:7.4f} {r["maxdiff"]:7d}')

with open(os.path.join(OUT, 'results_A.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    w.writeheader(); w.writerows(results)

# --- 4. 같은 화질(틀린 픽셀 w%)에서의 공유 비율
#     공유 비율이 커지는 순서로 따라가다 처음 w%를 넘는 두 점 사이를 보간
def at_level(points, w, geometric):
    pts = sorted(points, key=lambda p: (p['share'], p['wrong']))
    for a, b in zip(pts, pts[1:]):
        if a['wrong'] <= w < b['wrong']:
            t = (w - a['wrong']) / (b['wrong'] - a['wrong'])
            share = a['share'] + t * (b['share'] - a['share'])
            if geometric:
                param = a['param'] * (b['param'] / a['param']) ** t
            else:
                param = a['param'] + t * (b['param'] - a['param'])
            return share, param
    if pts and pts[-1]['wrong'] <= w:
        return pts[-1]['share'], pts[-1]['param']      # 끝까지 w%를 넘지 않음: 가장 많이 공유한 점
    return float('nan'), float('nan')

m2 = [r for r in results if r['method'] == 1]
m3 = [r for r in results if r['method'] == 2]
m4 = [r for r in results if r['method'] == 3]

print('\n같은 화질에서의 공유 비율')
print(f'{"wrong%":>7s} {"③ share":>9s} {"④ share":>9s} {"④-③ %p":>9s}   {"③ r*":>7s}  {"④ τ×255":>8s}')
summary = {}
for w in LEVELS:
    s3, p3 = at_level(m3, w, geometric=False)
    s4, p4 = at_level(m4, w, geometric=True)
    print(f'{w:7.2f} {s3:9.2f} {s4:9.2f} {s4 - s3:9.2f}   {p3:6.2f} m  {p4 * 255:8.2f}')
    summary[str(w)] = dict(share3=s3, share4=s4, diff=s4 - s3, rstar=p3, tau=p4)
# --- 4b. 오차 0 비교 (장면 2와 같은 형식)
#   측정상 오차 0: 모든 이미지에서 틀린 픽셀이 하나도 없는 설정 중 가장 많이 공유한 것
z3 = [r for r in m3 if r['wrong_max'] == 0]
z4 = [r for r in m4 if r['wrong_max'] == 0]
best3 = max(z3, key=lambda r: r['share']) if z3 else None
best4 = max(z4, key=lambda r: r['share']) if z4 else None
t1 = min(m4, key=lambda r: abs(r['param'] * 255 - 1.0)) if m4 else None
print('\n오차 0 비교')
if best3: print(f'  ③ 측정상 오차 0: r* = {best3["param"]:.2f} m → 공유 {best3["share"]:.1f}%')
print(f'  ④ τ = 1/255: 공유 {t1["share"]:.1f}%, 틀린 픽셀 {t1["wrong"]:.4f}%')
zero = dict(rstar_measured_zero=best3['param'] if best3 else None, share3_measured_zero=best3['share'] if best3 else None,
            share4_tau1=t1['share'], wrong4_tau1=t1['wrong'])
json.dump(dict(levels=summary, rstar_at_1pct=summary['1.0']['rstar'], tau_at_1pct=summary['1.0']['tau'], zero=zero),
          open(os.path.join(OUT, 'results_A.json'), 'w'), indent=2)

# --- 5. 그래프 (왼쪽: 전체, 오른쪽: 0~2.5% 확대)
cap_share = max(r['share'] for r in m3 + m4)          # 75° 조건으로 생기는 공유 비율 상한
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
for ax, ymax in zip(axes, [max(r['wrong'] for r in results) * 1.08 + 1e-3, 2.5]):
    for pts, lab, mk in [(m3, '(3) distance rule', 'o'), (m4, '(4) proposed rule', 's')]:
        pts = sorted(pts, key=lambda p: (p['share'], p['wrong']))
        ax.plot([p['share'] for p in pts], [p['wrong'] for p in pts], marker=mk, label=lab)
    if m2:
        ax.scatter([m2[0]['share']], [m2[0]['wrong']], marker='x', color='k', label='(2) share all')
    for w in LEVELS:
        ax.axhline(w, ls='--', lw=0.8, color='gray')
    ax.axvline(cap_share, ls=':', lw=1, color='gray')
    ax.set_ylim(-0.05 * ymax, ymax)
    ax.set_xlim(0, 102)
    ax.set_xlabel('shared vertices (%)')
    ax.set_ylabel('pixels wrong by > 1/255 (%)')
axes[0].legend(loc='upper left')
axes[0].set_title('all')
axes[1].set_title('zoom: 0-2.5%')
axes[0].text(cap_share, axes[0].get_ylim()[1] * 0.95, ' 75° limit', fontsize=8, color='gray')
plt.tight_layout()
plt.savefig(os.path.join(OUT, 'fig_A.png'), dpi=200)
print(f'\nsaved → {OUT}')