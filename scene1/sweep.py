# sweep.py : 거칠기 × 금속성 조합별 r* (make_sh.py는 수정하지 않음)
import numpy as np
import make_sh as M

v, f, N = M.load_mesh(M.BOB_OBJ)
dirs = M.fibonacci_sphere(1000)
A = M.sh_basis(dirs)
O = (A[:, :, None] * A[:, None, :]).reshape(len(A), 256)
D2 = M.fibonacci_sphere(4000)
dB1, dB2 = M.tangent_derivs(D2)
Ns = N[np.random.default_rng(0).choice(len(v), 3000, replace=False)]

print(f'LIGHT {M.LIGHT}, s within {M.S_MAX_DEG} deg')
print(' rough  metal |  r* max   p99  | RMS max')

def run(rough, metal, base=0.75):
    mat = dict(base=[base] * 3, rough=rough, metal=metal)
    C, rms = M.fit_sh(Ns, mat, dirs, A, O)
    s = M.compute_s(Ns, C, D2, dB1, dB2)
    r = s * M.IPD / (2 * M.TAU)
    print(f' {rough:4.2f}   {metal:4.2f}  | {r.max():5.2f}  {np.percentile(r, 99):5.2f}  | {rms.max():.4f}')

run(1.0, 0.0)                      # 무광 확인
print('-' * 44)
for metal in (0.0, 0.5, 1.0):
    for rough in (0.6, 0.65, 0.7, 0.75, 0.8, 0.9):
        run(rough, metal)