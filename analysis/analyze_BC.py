# analyze_BC.py : 실험 B (예측식 검증), 실험 C (칸별 판정)
import os, sys, json, csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = r'C:\usr\CSE4330_VR'
sys.path.insert(0, os.path.join(BASE, 'scene1'))
import make_sh as M                     # sh_basis, normalize를 그대로 사용

CAP = os.path.join(BASE, 'captures', 'scene1')
NPZ = os.path.join(BASE, 'scene1', 'out')
OUT = os.path.join(BASE, 'analysis', 'scene1')
MATS = ['matte', 'semi', 'gloss']
GRADE = {'matte': 'weak', 'semi': 'medium', 'gloss': 'strong'}   # 장면 2의 광택 등급과 같은 기준(r* 최대 <2 / 2-4.5 / >=4.5 m)
SAME_Q = '0.1'                                                    # 실험 C '같은 화질' 기준(%), results_A.json의 키
os.makedirs(OUT, exist_ok=True)

lay = json.load(open(os.path.join(CAP, 'layout.json'), encoding='utf-8'))
ipd, tau = lay['ipd'], lay['tau']
cosmax = np.cos(np.radians(lay['share_max_deg']))
right = np.array(lay['right'], float)
vps = np.array(lay['viewpoints'], float)
data = {m: np.load(os.path.join(NPZ, f'bob_{m}.npz')) for m in MATS}

def quat_to_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z),     2 * (x * z + w * y)],
                     [2 * (x * y + w * z),     1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y),     2 * (y * z + w * x),     1 - 2 * (x * x + y * y)]])

def world(obj):
    R = quat_to_mat(obj['rotation'])
    d = data[MATS[obj['material']]]
    pw = (d['v'] * obj['scale']) @ R.T + np.array(obj['position'], float)
    nw = d['N'] @ R.T
    return pw, nw, d['sh'], d['s'], R

def srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)

def eval_sh(C, d_os):                    # 셰이더와 같은 계산 (saturate 포함)
    return np.clip(np.einsum('vk,vkc->vc', M.sh_basis(d_os), C), 0.0, 1.0)

# ================= 실험 B =================
actual_all = {m: [] for m in MATS}
bound_all = {m: [] for m in MATS}
disp_all = {m: [] for m in MATS}      # ④가 공유한 점의 화면 값(sRGB) 차이
for c in vps:
    eyes = [c - right * ipd / 2, c + right * ipd / 2]
    for obj in lay['objects']:
        pw, nw, C, s, R = world(obj)
        to_c = c - pw
        r = np.linalg.norm(to_c, axis=1)
        sel = np.sum(nw * to_c, axis=1) / r > cosmax          # 75° 이내만
        if not sel.any():
            continue
        cc = eval_sh(C[sel], M.normalize(pw[sel] - c) @ R)     # 가운데 방향 색
        bound = s[sel] * ipd / (2 * r[sel])
        m = MATS[obj['material']]
        for e in eyes:
            ce = eval_sh(C[sel], M.normalize(pw[sel] - e) @ R)  # 그 눈 방향 색
            actual_all[m].append(np.abs(ce - cc).max(1))
            bound_all[m].append(bound)
            disp_all[m].append(np.abs(srgb(ce) - srgb(cc)).max(1)[bound < tau])

print('실험 B: 예측 상한 검증 (선형 값) / ④가 공유한 점의 화면 값 차이')
for m in MATS:
    print(f'  {m}: r* max {data[m]["s"].max() * ipd / (2 * tau):.2f} m → 광택 등급 {GRADE[m]}')
print(f'{"material":8s} {"samples":>9s} {"violate%":>9s} {"bound/actual p10":>17s} {"median":>8s} {"p90":>8s}   {"disp>1/255 %":>12s} {"disp max×255":>12s}')
plt.figure(figsize=(6, 4))
rowsB = []
EDGES = np.linspace(-0.5, 2.5, 121)                  # log10(상한/실제) 구간 (그림 6용)
hcounts, hsamples, hviol = [], [], []
for m in MATS:
    a = np.concatenate(actual_all[m]); b = np.concatenate(bound_all[m])
    viol = (a > b * (1 + 1e-6) + 1e-9).mean() * 100
    ok = a > 1e-4                                           # 오차가 거의 0인 점은 비율에서 제외
    ratio = b[ok] / a[ok]
    p10, p50, p90 = np.percentile(ratio, [10, 50, 90]) if ok.any() else (np.nan,) * 3
    dp = np.concatenate(disp_all[m])
    dv = (dp > 1 / 255).mean() * 100 if len(dp) else np.nan
    dm = dp.max() * 255 if len(dp) else np.nan
    print(f'{m:8s} {len(a):9d} {viol:9.4f} {p10:17.2f} {p50:8.2f} {p90:8.2f}   {dv:12.3f} {dm:12.2f}')
    rowsB.append(dict(material=m, grade=GRADE[m], samples=len(a), violate_pct=viol, ratio_p10=p10, ratio_median=p50,
                      ratio_p90=p90, shared4_display_over_1_pct=dv, shared4_display_max_255=dm))
    if ok.any():
        plt.hist(np.log10(ratio), bins=60, histtype='step', label=m)
    lr = np.log10(np.clip(ratio, 10 ** EDGES[0], 10 ** EDGES[-1])) if ok.any() else np.array([])
    hcounts.append(np.histogram(lr, EDGES)[0]); hsamples.append(len(a))
    hviol.append(int((a > b * (1 + 1e-6) + 1e-9).sum()))
plt.xlabel('log10(bound / actual error)')
plt.ylabel('count')
plt.legend(); plt.tight_layout()
plt.savefig(os.path.join(OUT, 'fig_B.png'), dpi=200)
np.savez(os.path.join(OUT, 'hist_B.npz'), edges=EDGES, counts=np.array(hcounts),
         samples=np.array(hsamples), violations=np.array(hviol))
with open(os.path.join(OUT, 'results_B.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rowsB[0].keys())); w.writeheader(); w.writerows(rowsB)

# ================= 실험 C =================
s_max = max(data[m]['s'].max() for m in MATS)
settings = {'zero-error': (s_max * ipd / (2 * tau), tau)}      # ③: 가장 반짝이는 점에 맞춘 r*, ④: τ = 1/255
pA = os.path.join(OUT, 'results_A.json')
if os.path.exists(pA):
    A = json.load(open(pA))
    q = A['levels'].get(SAME_Q)
    if q and not (np.isnan(q['rstar']) or np.isnan(q['tau'])):
        settings[f'same-quality ({SAME_Q}%)'] = (q['rstar'], q['tau'])

dists = sorted({o['distance'] for o in lay['objects']}, reverse=True)
rowsC = []
for label, (rstar, tau4) in settings.items():
    print(f'\n실험 C: {label}   ③ r* = {rstar:.2f} m,  ④ τ = {tau4 * 255:.2f}/255   (75° 안의 꼭짓점 기준)')
    table = {}
    for obj in lay['objects']:
        pw, nw, C, s, R = world(obj)
        f3, f4, elig, f3l, f4l = [], [], [], [], []
        lit = (nw @ M.normalize(np.array(M.LIGHT_DIR, float))) > 0        # 빛을 받는 면
        for c in vps:
            to_c = c - pw
            r = np.linalg.norm(to_c, axis=1)
            cos = np.sum(nw * to_c, axis=1) / r
            front = cos > 0
            ok = cos > cosmax
            sh3 = ok & (r > rstar)
            sh4 = ok & (s * ipd / (2 * r) < tau4)
            # 75° 안의 꼭짓점(공유 대상) 중 공유된 비율. 75° 밖은 ③·④ 모두 공유하지 않음
            f3.append(sh3[ok].mean() * 100); f4.append(sh4[ok].mean() * 100)
            kl = ok & lit
            f3l.append(sh3[kl].mean() * 100 if kl.any() else np.nan); f4l.append(sh4[kl].mean() * 100 if kl.any() else np.nan)
            elig.append(ok[front].mean() * 100)
        key = (obj['distance'], obj['material'])
        table[key] = (np.mean(f3), np.mean(f4), np.nanmean(f4l))
        rowsC.append(dict(setting=label, distance=obj['distance'], material=MATS[obj['material']], grade=GRADE[MATS[obj['material']]],
                          eligible_pct_of_front=np.mean(elig), share3=np.mean(f3), share4=np.mean(f4),
                          share3_lit=np.nanmean(f3l), share4_lit=np.nanmean(f4l)))

    def tag(x):
        return ' ALL' if x >= 99 else ('none' if x <= 1 else f'{x:3.0f}%')
    print(f'{"":8s}' + ''.join(f'{m + " (" + GRADE[m] + ")":>30s}' for m in MATS))
    for d in dists:
        print(f'{d:5.1f} m ' + ''.join(f'    ③ {tag(table[(d, i)][0])}  ④ {tag(table[(d, i)][1])} (lit {tag(table[(d, i)][2])})' for i in range(3)))

with open(os.path.join(OUT, 'results_C.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rowsC[0].keys())); w.writeheader(); w.writerows(rowsC)
print(f'\nsaved → {OUT}')