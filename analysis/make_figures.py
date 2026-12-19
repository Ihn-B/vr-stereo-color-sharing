# make_figures.py : 보고서 그림을 한 스타일로 다시 그린다 (계산은 analyze_*.py, 여기서는 그리기만)
#   그림 1  개념도 (두 눈과 상한, 85°/80°/75° 원뿔)
#   그림 2  같은 화질에서의 공유 (실험 A, Bob · Bistro)
#   그림 3  Bob 오차 지도 (① ② ③ ④)
#   그림 5  시간과 오라클 (bench.csv)
#   그림 6  상한 검증 (실험 B, hist_B.npz)
#   그림 4 (Bistro 공유 지도)는 Unity 화면 캡처를 그대로 쓴다.
import os, csv
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Wedge, Patch

BASE = r'C:\usr\CSE4330_VR'
ANA  = os.path.join(BASE, 'analysis')
CAP  = os.path.join(BASE, 'captures')
OUT  = os.path.join(ANA, 'figures')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 공통 스타일
for name in ['Malgun Gothic', 'NanumGothic', 'Noto Sans CJK KR']:      # 한글 글꼴 (Windows: 맑은 고딕)
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams['font.family'] = name
        break
plt.rcParams.update({
    'axes.unicode_minus': False,
    'font.size': 8, 'axes.titlesize': 8.5, 'axes.labelsize': 8,
    'xtick.labelsize': 7, 'ytick.labelsize': 7, 'legend.fontsize': 7,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#666666', 'axes.linewidth': 0.6,
    'xtick.color': '#444444', 'ytick.color': '#444444',
    'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.5,
    'legend.frameon': False, 'lines.linewidth': 1.6, 'lines.markersize': 4.5,
    'pdf.fonttype': 42, 'savefig.dpi': 300,
})
W1, W2 = 3.35, 6.9            # 한 단 / 두 단 폭 (inch)

# 방식마다 같은 색을 문서 전체에서 사용
C = {
    1: '#9a9a9a',   # ① 눈마다 (정답)
    2: '#4d4d4d',   # ② 모두 공유
    3: '#257de0',   # ③ 거리 규칙
    4: '#f47230',   # ④ 제안 규칙
    5: '#00b894',   # ⑤ 오라클(75°)
    6: '#00b894',   # ⑥ 오라클(제한 없음) - 빗금으로 구분
}
NAME = {1: '① 눈마다', 2: '② 모두 공유', 3: '③ 거리 규칙', 4: '④ 제안 규칙',
        5: '⑤ 오라클(75°)', 6: '⑥ 오라클(제한 없음)'}
GRADE_SHADE = ['#b9c3cc', '#6f8191', '#26394a']    # 약한 → 강한 광택 (한 색의 밝기만 다르게)
GRADE_NAME = ['약한 광택', '중간 광택', '강한 광택']

def save(fig, name):
    for ext in ('pdf', 'png'):
        fig.savefig(os.path.join(OUT, f'{name}.{ext}'), bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    print('saved', name)

def read_csv(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))

# ================================================================ 그림 1: 개념도
def fig_concept():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W2, 2.5), gridspec_kw=dict(width_ratios=[1.05, 1]))
    for ax in (a, b):
        ax.set_aspect('equal'); ax.axis('off'); ax.grid(False)

    # (a) 두 눈과 상한
    L, R, M, P = np.array([-0.55, 0]), np.array([0.55, 0]), np.array([0, 0]), np.array([0, 3.0])
    t = np.linspace(-0.9, 0.9, 40)
    a.plot(t * 1.6, 3.0 + 0.35 * (1 - np.cos(t * 1.4)) + 0.02, color='#888888', lw=1)   # 표면(메시)
    for e, lab in [(L, 'L'), (R, 'R')]:
        a.plot(*zip(e, P), color=C[4], lw=1.2)
        a.plot(*e, 'o', color='#333333', ms=5)
        a.text(e[0], e[1] - 0.28, lab, ha='center', va='top', fontsize=9)
    a.plot(*zip(M, P), color='#333333', lw=1, ls=(0, (3, 2)))
    a.plot(*M, 'o', color='#333333', ms=3.5)
    a.text(0, -0.28, 'M', ha='center', va='top', fontsize=9)
    a.plot(*P, 'o', color=C[4], ms=5)
    # IPD, r 치수선
    a.annotate('', xy=(L[0], -0.85), xytext=(R[0], -0.85), arrowprops=dict(arrowstyle='<->', lw=0.7, color='#444444'))
    a.text(0, -0.95, 'IPD', ha='center', va='top')
    a.annotate('', xy=(1.25, 0), xytext=(1.25, 3.0), arrowprops=dict(arrowstyle='<->', lw=0.7, color='#444444'))
    a.text(1.35, 1.5, 'r', va='center', fontsize=9, style='italic')
    a.text(0.42, 2.2, r'$\frac{IPD}{2r}$', fontsize=9, color=C[4])
    a.set_title('(a) 가운데 방향에서 한 번 계산', loc='left', weight='bold')
    a.text(-2.75, 1.6,
           '각 눈의 색 오차\n'
           r'$\leq s \cdot \frac{IPD}{2r}$' '\n\n'
           '공유 조건\n'
           r'$s \cdot \frac{IPD}{2r} < \tau = \frac{1}{255}$',
           fontsize=7.5, va='center', linespacing=1.4)
    a.set_xlim(-2.8, 1.7); a.set_ylim(-1.3, 4.0)

    # (b) 법선 기준 각도: 85° SH 적합, 80° s 계산, 75° 공유 허용
    O = (0, 0)
    b.plot([-2.1, 2.1], [0, 0], color='#888888', lw=1)                     # 표면
    for deg, col in [(85, '#eeeeee'), (80, '#d9d9d9'), (75, '#fbd3bd')]:
        b.add_patch(Wedge(O, 1.9, 90 - deg, 90 + deg, facecolor=col, edgecolor='none'))
    for deg, lab in [(85, '85° SH 적합'), (80, '80° s 계산'), (75, '75° 공유 허용')]:
        ang = np.radians(90 - deg)
        b.plot([0, 2.0 * np.cos(ang)], [0, 2.0 * np.sin(ang)], color='#777777', lw=0.6)
        b.text(2.05 * np.cos(ang) + 0.05, 2.05 * np.sin(ang), lab, fontsize=7, va='center')
    b.annotate('', xy=(0, 2.1), xytext=(0, 0), arrowprops=dict(arrowstyle='->', lw=1, color='#333333'))
    b.text(0.07, 2.12, '법선', fontsize=7.5)
    # 가운데 방향이 75° 경계에 있을 때 두 눈은 ±5° 안
    ang = np.radians(90 - 75)
    b.plot([0, 1.7 * np.cos(ang)], [0, 1.7 * np.sin(ang)], color=C[4], lw=1.3)
    for d in (+5, -5):
        aa = np.radians(90 - 75 - d)
        b.plot([0, 1.55 * np.cos(aa)], [0, 1.55 * np.sin(aa)], color=C[4], lw=0.8, ls=(0, (2, 1.5)))
    b.set_title('(b) 법선 기준 각도 조건', loc='left', weight='bold')
    b.text(-2.15, 1.55, '가운데 방향이 75° 안이면\n두 눈 방향은 80° 안\n(IPD/2r ≤ 5°, r ≥ 0.36 m)',
           fontsize=7, va='center', linespacing=1.4)
    b.set_xlim(-2.2, 2.9); b.set_ylim(-0.3, 2.8)

    fig.tight_layout(w_pad=1.0)
    save(fig, 'fig1_concept')

# ================================================================ 그림 2: 같은 화질에서의 공유 (실험 A)
def fig_quality_share():
    scenes = [
        ('Bob (통제 장면)',      read_csv(os.path.join(ANA, 'scene1', 'results_A.csv')), None,  'm3_r4.73'),
        ('Bistro (실내 장면)',   read_csv(os.path.join(ANA, 'scene2', 'results_A.csv')), 'all', 'm3_r6.15'),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.55), sharey=True)
    for ax, (title, rows, group, guard3) in zip(axes, scenes):
        if group:
            rows = [r for r in rows if r['group'] == group]
        for r in rows:
            r['share'] = float(r['share']); r['wrong'] = float(r['wrong']); r['method'] = int(r['method'])
        cap = max(r['share'] for r in rows if r['method'] in (2, 3))
        ax.axvspan(cap, 102, color='#f3f3f3', lw=0, zorder=0)
        ax.text(cap + 1.5, 1.6, '75° 밖\n(공유 안 함)', fontsize=6.5, color='#888888')
        for w, lab in [(1.0, '틀린 픽셀 1%'), (0.1, '0.1%')]:
            ax.axhline(w, color='#999999', lw=0.6, ls=(0, (3, 2)), zorder=1)
            ax.text(1, w * 1.15, lab, fontsize=6.5, color='#666666', va='bottom')
        for meth, mk in [(2, 'o'), (3, 's')]:
            pts = sorted([r for r in rows if r['method'] == meth], key=lambda p: (p['share'], p['wrong']))
            ax.plot([p['share'] for p in pts], [p['wrong'] for p in pts], marker=mk, color=C[meth + 1],
                    label=NAME[meth + 1], zorder=3, markeredgecolor='white', markeredgewidth=0.6)
        m2 = [r for r in rows if r['method'] == 1][0]
        ax.plot(m2['share'], m2['wrong'], marker='X', color=C[2], ms=6, ls='none', label=NAME[2], zorder=3)
        # 오차를 보장하는 설정 (표 1의 '오차 보장' 행)
        for cfg, meth in [(guard3, 3), ('m4_t1', 4)]:
            p = [r for r in rows if r['config'] == cfg][0]
            ax.plot(p['share'], p['wrong'], marker='*', ms=11, color=C[meth], markeredgecolor='#222222',
                    markeredgewidth=0.6, ls='none', zorder=4)
            ax.annotate(f"{p['share']:.1f}%", (p['share'], p['wrong']), xytext=(10 if meth == 3 else -10, 9),
                        textcoords='offset points', ha='center', fontsize=6.5, color='#222222')
        ax.set_yscale('symlog', linthresh=1e-3, linscale=0.6)
        ax.set_yticks([0, 1e-3, 1e-2, 1e-1, 1, 10])
        ax.set_yticklabels(['0', '0.001', '0.01', '0.1', '1', '10'])
        ax.set_ylim(-2e-4, 15); ax.set_xlim(0, 102)
        ax.set_xlabel('공유한 꼭짓점 (%)')
        ax.set_title(title, loc='left', weight='bold')
    axes[0].set_ylabel('1/255보다 크게 틀린 픽셀 (%)')
    h, l = axes[0].get_legend_handles_labels()
    h.append(plt.Line2D([], [], marker='*', ms=9, color='#bbbbbb', markeredgecolor='#222222', ls='none'))
    l.append('오차 보장 설정 (표 1)')
    fig.legend(h, l, loc='lower center', ncol=4, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, 'fig2_quality_share')

# ================================================================ 그림 3: Bob 오차 지도
def fig_error_maps(scene='scene1', vp=2, eye='L', gain_full=6):
    configs = [('m2', 2, ''), ('m3_r1.00', 3, 'r* = 1.0 m'), ('m4_t1', 4, 'τ = 1/255')]
    cap = os.path.join(CAP, scene)
    ratio = {r['config']: float(r['ratio']) * 100 for r in read_csv(os.path.join(cap, 'share_ratio.csv'))
             if int(r['vp']) == vp}
    load = lambda cfg: np.asarray(Image.open(os.path.join(cap, cfg, f'vp{vp:02d}_{eye}.png')).convert('RGB')).astype(np.int16)
    gt = load('m1')
    mask = ~((gt[..., 0] == 255) & (gt[..., 1] == 0) & (gt[..., 2] == 255))
    ys, xs = np.where(mask); pad = int(0.04 * max(gt.shape[:2]))
    crop = (slice(max(ys.min() - pad, 0), ys.max() + pad), slice(max(xs.min() - pad, 0), xs.max() + pad))
    gray = gt.mean(-1) / 255.0
    cmap = plt.get_cmap('YlOrRd')

    h, w = gt[crop].shape[:2]
    fig, axes = plt.subplots(1, 4, figsize=(W2, W2 / 4 * h / w + 0.45))
    show = gt.copy().astype(np.uint8); show[~mask] = 235
    axes[0].imshow(show[crop]); axes[0].set_title(f'{NAME[1]} (정답)', fontsize=7.5)
    for ax, (cfg, meth, sub) in zip(axes[1:], configs):
        d = np.abs(load(cfg) - gt).max(-1)
        img = np.dstack([0.55 + 0.4 * gray] * 3)            # 정답을 밝게 깔고
        img[~mask] = 235 / 255
        err = (d > 1) & mask
        tt = np.clip((d - 1) / (gain_full - 1), 0, 1)
        img[err] = cmap(0.45 + 0.55 * tt[err])[:, :3]        # 틀린 픽셀: 주황(2/255) → 진한 빨강(6/255 이상)
        ax.imshow(img[crop])
        wrong = err.sum() / mask.sum() * 100
        ax.set_title(f'{NAME[meth]} {sub}\n공유 {ratio.get(cfg, np.nan):.1f}% · 틀린 픽셀 {wrong:.2f}%', fontsize=7.5)
    for ax in axes:
        ax.axis('off')
    fig.tight_layout(w_pad=0.3)
    save(fig, 'fig3_error_maps')

# ================================================================ 그림 4: Bistro 공유 지도 (ShareMapCapture.cs 결과)
def fig_share_maps():
    d = os.path.join(CAP, 'figure4')
    if not os.path.exists(os.path.join(d, 'ratio.csv')):
        print('skip fig4: Unity에서 ShareMapCapture를 먼저 실행할 것')
        return
    ratio = {r['anchor']: r for r in read_csv(os.path.join(d, 'ratio.csv'))}
    views = [('ViewSeated', '(a) 앉은 시점'), ('ViewStanding', '(b) 선 시점')]
    imgs = [np.asarray(Image.open(os.path.join(d, f'{a}_share.png')).convert('RGB')) for a, _ in views]
    h, w = imgs[0].shape[:2]
    fig, axes = plt.subplots(1, 2, figsize=(W2, W2 / 2 * h / w + 0.55))
    for ax, (a, title), img in zip(axes, views, imgs):
        r = ratio[a]
        ax.imshow(img); ax.axis('off')
        ax.set_title(f"{title}   ④ {float(r['share4']) * 100:.1f}% · ③ {float(r['share3']) * 100:.1f}% 공유",
                     loc='left', fontsize=7.5)
    # 셰이더(SHVertexColor 모드 3)의 색과 같은 sRGB 값
    legend = [Patch(color='#257de0', label='③·④ 모두 공유'), Patch(color='#f47230', label='④만 공유'),
              Patch(color='#4d4d4d', label='둘 다 눈마다 계산'), Patch(color='#d0d0d0', label='75° 밖')]
    fig.legend(handles=legend, loc='lower center', ncol=4, bbox_to_anchor=(0.5, -0.01), handlelength=1.2)
    fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=0.5)
    save(fig, 'fig4_share_maps')

# ================================================================ 그림 5: 시간과 오라클 (bench.csv)
def fig_bench(cost=1):
    rows = read_csv(os.path.join(ANA, 'bench.csv'))
    for r in rows:
        for k in ('method', 'cost'):
            r[k] = int(r[k])
        for k in ('share', 'total_ms', 'fps'):
            r[k] = float(r[k])
    use_gpu = any(r['total_ms'] > 0 for r in rows)
    if use_gpu:                                   # GPU 시간이 기록된 실행만 사용 (0으로 남은 예전 줄 제외)
        rows = [r for r in rows if r['total_ms'] > 0]
    tval = (lambda r: r['total_ms']) if use_gpu else (lambda r: 1000.0 / r['fps'])
    ylab = 'GPU 시간 (ms, 판정 + 두 눈)' if use_gpu else '프레임 시간 (ms, 에디터)'

    fig, (a, b) = plt.subplots(1, 2, figsize=(W2, 2.5), gridspec_kw=dict(width_ratios=[1.15, 1]))

    # (a) Bistro 시간: 두 시점 × 반복 평균, 아래에 공유율
    R = [r for r in rows if r['scene'] == 'Scene2_Bistro' and r['cost'] == cost]
    methods = [1, 2, 3, 4, 5, 6]
    x = np.arange(len(methods))
    shares = []
    for i, m in enumerate(methods):
        v = np.array([tval(r) for r in R if r['method'] == m])
        sh = np.mean([r['share'] for r in R if r['method'] == m]) * 100
        a.bar(i, v.mean(), 0.66, color=C[m], hatch='////' if m == 6 else None,
              edgecolor='white' if m == 6 else 'none', linewidth=0, zorder=2)
        a.errorbar(i, v.mean(), v.std(ddof=1), color='#333333', lw=0.8, capsize=2, zorder=3)
        a.text(i, v.mean() + v.std(ddof=1) + 0.4, f'{v.mean():.1f}', ha='center', fontsize=7, color='#222222')
        shares.append(sh)
    a.set_xticks(x); a.set_xticklabels([f"{NAME[m].split(' ', 1)[0]}\n{s:.0f}%" for m, s in zip(methods, shares)])
    a.set_xlabel('방식 (아래 숫자: 공유율)')
    a.set_ylabel(ylab)
    a.set_title('(a) Bistro (꼭짓점 48만 개) 시간', loc='left', weight='bold')
    a.grid(axis='x', visible=False)
    a.set_ylim(0, max(tval(r) for r in R) * 1.18)

    # (b) 공유량 분해: ④ | ⑤−④ (상한의 보수성) | ⑥−⑤ (75° 제한)
    cases = [('Bob', 'Scene1_Bob', 'start'), ('Bistro 앉은 시점', 'Scene2_Bistro', 'ViewSeated'),
             ('Bistro 선 시점', 'Scene2_Bistro', 'ViewStanding')]
    for j, (lab, sc, vw) in enumerate(cases):
        s = {m: np.mean([r['share'] for r in rows if r['scene'] == sc and r['view'] == vw and r['method'] == m]) * 100
             for m in (4, 5, 6)}
        y = len(cases) - 1 - j
        segs = [(0, s[4], C[4], None), (s[4], s[5] - s[4], C[5], None), (s[5], s[6] - s[5], '#ffffff', '////')]
        for left, width, col, hat in segs:
            b.barh(y, width, 0.55, left=left, color=col, hatch=hat, edgecolor=C[5] if hat else 'white',
                   linewidth=0.6 if hat else 1.0, zorder=2)
        b.text(s[4] / 2, y, f'{s[4]:.1f}', ha='center', va='center', fontsize=7, color='#222222')
        b.text(s[6] + 1.5, y, f'④/⑤ = {s[4] / s[5] * 100:.0f}%', va='center', fontsize=6.8, color='#222222')
    b.set_yticks(range(len(cases))); b.set_yticklabels([c[0] for c in cases][::-1])
    b.set_xlim(0, 128); b.set_xticks([0, 25, 50, 75, 100])
    b.set_xlabel('앞면 꼭짓점 중 공유 (%)')
    b.grid(axis='y', visible=False)
    b.set_title('(b) 공유량 분해', loc='left', weight='bold')
    handles = [plt.Rectangle((0, 0), 1, 1, color=C[4]), plt.Rectangle((0, 0), 1, 1, color=C[5]),
               plt.Rectangle((0, 0), 1, 1, facecolor='white', edgecolor=C[5], hatch='////')]
    b.legend(handles, ['④ 제안 규칙', '⑤-④ 상한의 보수성', '⑥-⑤ 75° 제한'],
             loc='upper center', bbox_to_anchor=(0.45, -0.3), ncol=3, handlelength=1.2, columnspacing=0.8)
    fig.tight_layout(w_pad=1.5)
    save(fig, f'fig5_bench_cost{cost}')

# ================================================================ 그림 6: 상한 검증 (실험 B)
def fig_bound():
    files = [('Bob (통제 장면)', os.path.join(ANA, 'scene1', 'hist_B.npz')),
             ('Bistro (실내 장면)', os.path.join(ANA, 'scene2', 'hist_B.npz'))]
    if not all(os.path.exists(f) for _, f in files):
        print('skip fig6: analyze_BC.py · analyze_scene2.py에서 hist_B.npz를 먼저 저장할 것')
        return
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.2), sharey=True)
    total = viol_total = 0
    ymax=0
    for ax, (title, path) in zip(axes, files):
        d = np.load(path)
        edges, counts = d['edges'], d['counts']
        centers = 0.5 * (edges[1:] + edges[:-1])
        for g in range(counts.shape[0]):
            frac = counts[g] / max(counts[g].sum(), 1) * 100
            ax.step(centers, frac, where='mid', color=GRADE_SHADE[g], lw=1.4, label=GRADE_NAME[g])
            ymax = max(ymax, frac.max())
        axes[0].set_ylim(0, ymax * 1.4)
        ax.axvline(0, color='#d62728', lw=1.0)
        n, v = int(d['samples'].sum()), int(d['violations'].sum())
        total += n; viol_total += v
        ax.text(0.21, 0.95, f'상한 < 실제 오차: {v}건\n표본 {n:,}개', transform=ax.transAxes, va='top', fontsize=7)
        ax.set_xlim(edges[0], edges[-1])
        tk = [1, 3, 10, 30, 100, 300]
        ax.set_xticks(np.log10(tk)); ax.set_xticklabels([f'{t}×' for t in tk])
        ax.set_xlabel('상한 / 실제 오차')
        ax.set_title(title, loc='left', weight='bold')
    axes[0].set_ylabel('표본 비율 (%)')
    axes[1].legend(loc='center right')
    fig.tight_layout()
    save(fig, 'fig6_bound')
    print(f'  실험 B 전체: 표본 {total:,}개, 위반 {viol_total}건')

if __name__ == '__main__':
    fig_concept()
    fig_quality_share()
    fig_error_maps()
    fig_share_maps()
    fig_bench(cost=1)
    fig_bound()