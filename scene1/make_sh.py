# make_sh.py : Bob 메시 → 재질별 꼭짓점 3차 SH와 s → Unity용 .bytes
import os
import numpy as np
import trimesh

# ===== 경로 (본인 환경에 맞게 확인) =====
BOB_OBJ     = r'C:\usr\CSE4330_VR\scene1\bob\bob\bob_tri.obj'     # 압축 푼 OBJ 이름
OUT_DIR     = r'C:\usr\CSE4330_VR\scene1\out'                 # 분석용 .npz
UNITY_DATA  = r'C:\usr\CSE4330_VR\My_project\Assets\Data'         # Unity가 읽을 .bytes

# ===== 상수 =====
IPD, TAU = 0.063, 1.0 / 255.0
LIGHT, AMBIENT = 2.0, 0.03
SAFETY = 1.05                 # s 여유 계수
TARGET_VERTS = 15000          # 물체 하나의 꼭짓점 수 목표
FIT_MAX_DEG = 85.0            # SH 맞춤: 법선에서 85° 이내의 방향만 사용
S_MAX_DEG = 80.0              # s 계산: 법선에서 80° 이내의 방향만 사용
SHARE_MAX_DEG = 75.0          # Unity 공유 판정: 가운데 방향이 75° 이내일 때만 공유
L_PEN = np.diag([0.0] + [2.0] * 3 + [6.0] * 5 + [12.0] * 7)   # 차수 l마다 l(l+1), 상수항은 0

def normalize(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

LIGHT_DIR = normalize(np.array([0.4, 1.0, -0.3]))   # Unity 좌표 (위 = +y)

# Bob이 누워 있으면 아래 줄의 주석을 풀어 돌린다 (z-up → y-up)
ROTATE = np.eye(3)
# ROTATE = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)

MATERIALS = {
    'matte': dict(base=[0.75, 0.75, 0.75], rough=1.00, metal=0.0),
    'semi':  dict(base=[0.75, 0.75, 0.75], rough=0.80, metal=1.0),
    'gloss': dict(base=[0.75, 0.75, 0.75], rough=0.70, metal=1.0),
}

# ===== 방향 표본 =====
def fibonacci_sphere(n):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    theta = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(theta) * np.sin(phi),
                     np.sin(theta) * np.sin(phi),
                     np.cos(phi)], axis=1)

# ===== 3차 SH 기저 (3DGS와 같은 상수·부호, +0.5 오프셋 없음) =====
C0 = 0.28209479177387814
C1 = 0.4886025119029199
C2 = [1.0925484305920792, -1.0925484305920792, 0.31539156525252005,
      -1.0925484305920792, 0.5462742152960396]
C3 = [-0.5900435899266435, 2.890611442640554, -0.4570457994644658,
      0.3731763325901154, -0.4570457994644658, 1.445305721320277,
      -0.5900435899266435]

def sh_basis(d):                      # d: (M,3) 단위 벡터 → (M,16)
    x, y, z = d[:, 0], d[:, 1], d[:, 2]
    xx, yy, zz = x * x, y * y, z * z
    return np.stack([
        np.full_like(x, C0),
        -C1 * y, C1 * z, -C1 * x,
        C2[0] * x * y, C2[1] * y * z, C2[2] * (2 * zz - xx - yy),
        C2[3] * x * z, C2[4] * (xx - yy),
        C3[0] * y * (3 * xx - yy), C3[1] * x * y * z,
        C3[2] * y * (4 * zz - xx - yy), C3[3] * z * (2 * zz - 3 * xx - 3 * yy),
        C3[4] * x * (4 * zz - xx - yy), C3[5] * z * (xx - yy),
        C3[6] * x * (xx - 3 * yy),
    ], axis=1)

# ===== PBR (Cook-Torrance, GGX) : 여러 꼭짓점 × 여러 방향 =====
def pbr_batch(N, Vv, base, rough, metal):
    # N: (B,3) 법선, Vv: (M,3) 점→눈 방향 → (B,M,3) 색
    L = LIGHT_DIR
    base = np.asarray(base, float)
    H = normalize(L[None, :] + Vv)
    NL = np.clip(N @ L, 0.0, None)[:, None]
    NV = np.clip(N @ Vv.T, 1e-4, None)
    NH = np.clip(N @ H.T, 0.0, None)
    VH = np.clip(np.sum(Vv * H, axis=1), 0.0, None)

    a2 = (rough ** 2) ** 2                                   # α = 거칠기², α²
    D = a2 / (np.pi * (NH ** 2 * (a2 - 1) + 1) ** 2)         # GGX 분포
    k = (rough + 1) ** 2 / 8
    G = NV / (NV * (1 - k) + k) * NL / (NL * (1 - k) + k)    # Schlick-GGX
    F0 = 0.04 * (1 - metal) + base * metal
    F = F0[None, :] + (1 - F0[None, :]) * ((1 - VH) ** 5)[:, None]   # Fresnel

    spec = (D * G / (4 * NV * np.maximum(NL, 1e-4)))[..., None] * F[None]
    diff = ((1 - metal) * base / np.pi)[None, None, :]      # Lambert (UE4, URP와 같음)
    col = (diff + spec) * LIGHT * NL[..., None] + AMBIENT * base
    return np.clip(col, 0.0, 1.0)

# ===== SH 맞추기 (표면 앞쪽 반구만, 약한 ridge) =====
def fit_sh(N, mat, dirs, A, O, lam=1e-4, chunk=2000):
    Vv = -dirs                          # dirs: 눈→점, Vv: 점→눈
    C = np.empty((len(N), 16, 3))
    rms = np.empty(len(N))
    for i in range(0, len(N), chunk):
        n = N[i:i + chunk]
        Y = pbr_batch(n, Vv, **mat)
        W = (n @ Vv.T > np.cos(np.radians(FIT_MAX_DEG))).astype(float)   # 85° 이내 = 1                   # 앞쪽 반구 = 1
        Gm = (W @ O).reshape(-1, 16, 16) \
             + lam * W.sum(1)[:, None, None] * L_PEN
        R = np.einsum('mk,bmc->bkc', A, W[..., None] * Y, optimize=True)
        c = np.linalg.solve(Gm, R)
        pred = np.einsum('mk,bkc->bmc', A, c, optimize=True)
        e2 = (((pred - Y) ** 2).mean(-1) * W).sum(1) / np.maximum(W.sum(1), 1)
        C[i:i + chunk], rms[i:i + chunk] = c, np.sqrt(e2)
    return C, rms

# ===== s = 앞쪽 반구에서 접선 기울기 크기의 최댓값 =====
def tangent_derivs(D2, h=1e-3):
    a = np.where(np.abs(D2[:, 2:3]) < 0.9, [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])
    t1 = normalize(np.cross(D2, a))
    t2 = np.cross(D2, t1)
    dB1 = (sh_basis(normalize(D2 + h * t1)) - sh_basis(normalize(D2 - h * t1))) / (2 * h)
    dB2 = (sh_basis(normalize(D2 + h * t2)) - sh_basis(normalize(D2 - h * t2))) / (2 * h)
    return dB1, dB2

def compute_s(N, C, D2, dB1, dB2, chunk=500):
    s = np.empty(len(N))
    for i in range(0, len(N), chunk):
        n, c = N[i:i + chunk], C[i:i + chunk]
        g1 = np.einsum('mk,bkc->bmc', dB1, c, optimize=True)
        g2 = np.einsum('mk,bkc->bmc', dB2, c, optimize=True)
        g = np.sqrt(g1 ** 2 + g2 ** 2).max(-1)              # 채널 중 최대
        front = (n @ D2.T) < -np.cos(np.radians(S_MAX_DEG))   # 법선에서 80° 이내                              # 눈→점이 법선과 반대 = 앞쪽
        s[i:i + chunk] = np.where(front, g, 0.0).max(1) * SAFETY
    return s

# ===== Bob 불러오기 + 정리 + 세분화 + Unity 좌표 =====
def load_mesh(path):
    m = trimesh.load(path, force='mesh', process=False)
    m = trimesh.Trimesh(m.vertices, m.faces, process=True)  # UV 이음매 합치기
    m.merge_vertices()
    m.remove_unreferenced_vertices()
    while len(m.vertices) < TARGET_VERTS:
        m = m.subdivide_loop(iterations=1)

    v = (m.vertices - m.bounds.mean(0)) @ ROTATE.T
    v = v / (v.max(0) - v.min(0)).max()                     # 가장 긴 변 = 1
    v[:, 0] *= -1                                           # 오른손 → Unity 왼손
    f = m.faces[:, ::-1].copy()                             # 감김 방향 반전
    m2 = trimesh.Trimesh(v, f, process=False)

    ext = v.max(0) - v.min(0)
    print(f'vertices {len(v)}, faces {len(f)}, '
          f'extents x {ext[0]:.2f} y {ext[1]:.2f} z {ext[2]:.2f}, '
          f'watertight {m2.is_watertight}')
    return m2.vertices.copy(), m2.faces.copy(), m2.vertex_normals.copy()

# ===== 저장: [V, F] → 위치 → 법선 → 삼각형 → SH(V,16,3) → s =====
def save_bytes(path, v, f, N, C, s):
    with open(path, 'wb') as fp:
        np.array([len(v), len(f)], np.int32).tofile(fp)
        v.astype(np.float32).tofile(fp)
        N.astype(np.float32).tofile(fp)
        f.astype(np.int32).tofile(fp)
        C.astype(np.float32).tofile(fp)
        s.astype(np.float32).tofile(fp)

if __name__ == '__main__':
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(UNITY_DATA, exist_ok=True)

    v, f, N = load_mesh(BOB_OBJ)

    dirs = fibonacci_sphere(1000)
    A = sh_basis(dirs)
    O = (A[:, :, None] * A[:, None, :]).reshape(len(A), 256)
    D2 = fibonacci_sphere(4000)
    dB1, dB2 = tangent_derivs(D2)

    for name, mat in MATERIALS.items():
        C, rms = fit_sh(N, mat, dirs, A, O)
        s = compute_s(N, C, D2, dB1, dB2)
        rstar = s * IPD / (2 * TAU)
        print(f'[{name}] fit RMS mean {rms.mean():.4f} max {rms.max():.4f}')
        print(f'        s  median {np.median(s):.3f}  p90 {np.percentile(s, 90):.3f}  max {s.max():.3f}')
        print(f'        r* median {np.median(rstar):.2f} m  p90 {np.percentile(rstar, 90):.2f} m  max {rstar.max():.2f} m')
        for dist in (0.5, 1.5, 4.0):
            print(f'        shared at {dist} m: {np.mean(rstar < dist) * 100:5.1f}%')
        np.savez(os.path.join(OUT_DIR, f'bob_{name}.npz'), v=v, f=f, N=N, sh=C, s=s, rms=rms)
        save_bytes(os.path.join(UNITY_DATA, f'bob_{name}.bytes'), v, f, N, C, s)

    print('done')