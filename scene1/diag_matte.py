# diag_matte.py : 무광의 s가 어디서 오는지 확인 (make_sh.py는 수정하지 않음)
import numpy as np
import make_sh as M

v, f, N = M.load_mesh(M.BOB_OBJ)
dirs = M.fibonacci_sphere(1000)
A = M.sh_basis(dirs)
O = (A[:, :, None] * A[:, None, :]).reshape(len(A), 256)
D2 = M.fibonacci_sphere(4000)
dB1, dB2 = M.tangent_derivs(D2)

idx = np.random.default_rng(0).choice(len(v), 3000, replace=False)
Ns = N[idx]
lit = (Ns @ M.LIGHT_DIR) > 0
print(f'lit vertices: {lit.mean() * 100:.1f}%')

def run(label, mat, s_deg=80.0, light=3.0):
    M.S_MAX_DEG, M.LIGHT = s_deg, light
    C, rms = M.fit_sh(Ns, mat, dirs, A, O)
    s = M.compute_s(Ns, C, D2, dB1, dB2)
    r = s * M.IPD / (2 * M.TAU)
    print(f'{label:34s} r* max {r.max():5.2f} m  p99 {np.percentile(r, 99):5.2f} m  '
          f'p90 {np.percentile(r, 90):5.2f} m  | RMS max {rms.max():.4f}')

matte = dict(base=[0.75, 0.75, 0.75], rough=1.0, metal=0.0)

print('--- 기준')
run('matte (now)', matte)
print('--- 원인 1: 정반사만 남기기 (기본 색 0)')
run('matte, base 0 (spec only)', dict(matte, base=[0, 0, 0]))
print('--- 원인 2: 확산광 줄이기 (기본 색 어둡게)')
run('matte, base 0.4', dict(matte, base=[0.4, 0.4, 0.4]))
print('--- 각도 제한 좁히기')
run('matte, s within 70 deg', matte, s_deg=70.0)
run('matte, s within 60 deg', matte, s_deg=60.0)
print('--- 빛 세기 줄이기')
run('matte, light 1.5', matte, light=1.5)