# make_sh_bistro.py (v2) : Bistro 바 카운터 주변(반경 3 m, OBJ) → 꼭짓점 3차 SH와 s → Unity용 .bytes
#   장면 1(make_sh.py)과 같은 조명, PBR, SH 맞춤, s 계산을 그대로 쓴다.
#   v2: 벽·바닥 포함(중심에서 6 m 밖은 자름), 비금속은 성글게 세분화, 투명 유리는 표시 전용 OBJ로 따로 저장
import os, sys, re, json
import numpy as np
import trimesh
from PIL import Image

BASE = r'C:\usr\CSE4330_VR'
sys.path.insert(0, os.path.join(BASE, 'scene1'))
import make_sh as M          # 조명, SH 기저, 각도 제한, 벌점, s 계산을 장면 1과 동일하게 사용

OBJ_PATH   = os.path.join(BASE, 'scene2', 'export', 'bistro_table.obj')
TEX_DIR    = os.path.join(BASE, 'scene2', 'Bistro_v5_2', 'Textures')
OUT_DIR    = os.path.join(BASE, 'scene2', 'out')
UNITY_DATA = os.path.join(BASE, 'My_project', 'Assets', 'Data')

CENTER_BLENDER = (6.444, 3.348, 1.989)   # Blender 내보내기 스크립트의 CENTER와 같아야 함
ROUGH_MIN      = 0.70    # 3차 SH가 표현할 수 있는 거칠기 하한 (장면 1의 강한 광택과 같음)
MAX_EDGE       = 0.12    # 금속(반짝임이 큰 재질)의 세분화 간격 (m)
MAX_EDGE_MATTE = 0.30    # 비금속 재질은 성글게 (s가 작아 촘촘할 필요가 적음)
CROP_RADIUS    = 12.0     # 중심에서 수평 6 m보다 먼 삼각형은 버림 (벽·바닥의 먼 부분)
TEX_SIZE       = 64      # 텍스처를 이 크기로 줄여 평균색을 읽음

GLASS   = [r'TransparentGlass', r'Paintings_Glass', r'Frozen_Glass']   # 투명 → 표시 전용 OBJ로 따로
EXCLUDE = [r'Plates_Details']                                          # 알파로 잘라 쓰는 데칼

# ---------- OBJ 읽기 (재질별로 v/vt/vn 조합을 꼭짓점으로) ----------
def read_obj(path):
    V, T, N = [], [], []
    groups = {}
    cur = None
    with open(path, encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('v '):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith('vt '):
                T.append([float(x) for x in line.split()[1:3]])
            elif line.startswith('vn '):
                N.append([float(x) for x in line.split()[1:4]])
            elif line.startswith('usemtl '):
                cur = line.split(None, 1)[1].strip()
                groups.setdefault(cur, [])
            elif line.startswith('f '):
                idx = []
                for tok in line.split()[1:]:
                    p = tok.split('/')
                    vi = int(p[0]) - 1
                    ti = int(p[1]) - 1 if len(p) > 1 and p[1] else -1
                    ni = int(p[2]) - 1 if len(p) > 2 and p[2] else -1
                    idx.append((vi, ti, ni))
                for k in range(1, len(idx) - 1):
                    groups[cur].append((idx[0], idx[k], idx[k + 1]))
    return np.array(V), np.array(T) if T else np.zeros((1, 2)), np.array(N) if N else np.zeros((1, 3)), groups

def material_mesh(V, T, N, tris):
    keys, faces = {}, []
    for tri in tris:
        face = []
        for key in tri:
            if key not in keys:
                keys[key] = len(keys)
            face.append(keys[key])
        faces.append(face)
    kk = np.array(list(keys.keys()))
    pos = V[kk[:, 0]]
    uv = np.where(kk[:, 1:2] >= 0, T[np.maximum(kk[:, 1], 0)], 0.0)
    nrm = np.where(kk[:, 2:3] >= 0, N[np.maximum(kk[:, 2], 0)], 0.0)
    return pos, uv, nrm, np.array(faces, np.int64)

# ---------- 텍스처 ----------
_tex_cache = {}
def load_tex(material, kind):
    base = re.sub(r'\.DoubleSided$', '', material)
    base = re.sub(r'\.\d{3}$', '', base)                  # Blender가 붙인 .001 같은 꼬리 제거
    key = (base, kind)
    if key in _tex_cache:
        return _tex_cache[key]
    img = None
    for ext in ('.dds', '.DDS', '.tga', '.TGA', '.png'):
        p = os.path.join(TEX_DIR, f'{base}_{kind}{ext}')
        if os.path.exists(p):
            im = Image.open(p).convert('RGBA')
            im = im.resize((TEX_SIZE, TEX_SIZE), Image.BOX)
            img = np.asarray(im, dtype=np.float64) / 255.0
            break
    _tex_cache[key] = img
    return img

def sample(img, uv):
    u = np.mod(uv[:, 0], 1.0); v = np.mod(uv[:, 1], 1.0)
    h, w = img.shape[:2]
    x = np.clip((u * w).astype(int), 0, w - 1)
    y = np.clip(((1.0 - v) * h).astype(int), 0, h - 1)
    return img[y, x]

# ---------- 세분화 (변 길이 기준, UV·법선도 함께 보간) ----------
def subdivide(pos, uv, nrm, faces, max_edge):
    eps = 1e-6
    ext = np.hstack([pos, uv * eps, nrm * eps])
    v2, f2 = trimesh.remesh.subdivide_to_size(ext, faces, max_edge=max_edge, max_iter=12)
    n2 = v2[:, 5:8] / eps
    n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-12)
    return v2[:, :3], v2[:, 3:5] / eps, n2, f2

def write_glass_obj(path, parts, center):
    # Unity의 OBJ 가져오기가 x를 뒤집으므로, 여기서는 중심만 빼고 뒤집지 않음
    with open(path, 'w') as f:
        off = 1
        for pos, nrm, faces in parts:
            p = pos - center
            for v in p:   f.write(f'v {v[0]:.5f} {v[1]:.5f} {v[2]:.5f}\n')
            for n in nrm: f.write(f'vn {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}\n')
            for a, b, c in faces + off:
                f.write(f'f {a}//{a} {b}//{b} {c}//{c}\n')
            off += len(pos)

# ---------- PBR: 꼭짓점마다 다른 재질 값 ----------
def pbr_vertex(Nn, Vv, base, rough, metal):
    L = M.LIGHT_DIR
    H = M.normalize(L[None, :] + Vv)
    NL = np.clip(Nn @ L, 0.0, None)[:, None]
    NV = np.clip(Nn @ Vv.T, 1e-4, None)
    NH = np.clip(Nn @ H.T, 0.0, None)
    VH = np.clip(np.sum(Vv * H, axis=1), 0.0, None)[None, :, None]
    r = rough[:, None]
    a2 = (r ** 2) ** 2
    D = a2 / (np.pi * (NH ** 2 * (a2 - 1) + 1) ** 2)
    k = (r + 1) ** 2 / 8
    G = NV / (NV * (1 - k) + k) * NL / (NL * (1 - k) + k)
    m = metal[:, None, None]
    F0 = 0.04 * (1 - m) + base[:, None, :] * m
    F = F0 + (1 - F0) * (1 - VH) ** 5
    spec = (D * G / (4 * NV * np.maximum(NL, 1e-4)))[..., None] * F
    diff = ((1 - m) * base[:, None, :] / np.pi)
    col = (diff + spec) * M.LIGHT * NL[..., None] + M.AMBIENT * base[:, None, :]
    return np.clip(col, 0.0, 1.0)

def fit_sh_vertex(Nn, base, rough, metal, dirs, A, O, lam=1e-4, chunk=1500):
    Vv = -dirs
    C = np.empty((len(Nn), 16, 3)); rms = np.empty(len(Nn))
    for i in range(0, len(Nn), chunk):
        sl = slice(i, i + chunk)
        n = Nn[sl]
        Y = pbr_vertex(n, Vv, base[sl], rough[sl], metal[sl])
        W = (n @ Vv.T > np.cos(np.radians(M.FIT_MAX_DEG))).astype(float)
        Gm = (W @ O).reshape(-1, 16, 16) + lam * W.sum(1)[:, None, None] * M.L_PEN
        R = np.einsum('mk,bmc->bkc', A, W[..., None] * Y, optimize=True)
        c = np.linalg.solve(Gm, R)
        pred = np.einsum('mk,bkc->bmc', A, c, optimize=True)
        e2 = (((pred - Y) ** 2).mean(-1) * W).sum(1) / np.maximum(W.sum(1), 1)
        C[sl], rms[sl] = c, np.sqrt(e2)
    return C, rms

# ---------- 메인 ----------
if __name__ == '__main__':
    os.makedirs(OUT_DIR, exist_ok=True); os.makedirs(UNITY_DATA, exist_ok=True)
    V, T, N, groups = read_obj(OBJ_PATH)
    cx, cy, cz = CENTER_BLENDER
    center = np.array([cx, cz, -cy])        # Blender(Z 위) → OBJ(Y 위, -Z 앞)

    parts, report, glass_parts = [], [], []
    for mi, (mat, tris) in enumerate(sorted(groups.items())):
        # 중심에서 먼 삼각형 버리기 (수평 거리, OBJ 좌표에서 x와 z가 수평)
        tris = [t for t in tris
                if np.hypot(*(V[[t[0][0], t[1][0], t[2][0]]].mean(0) - center)[[0, 2]]) < CROP_RADIUS]
        if not tris:
            continue
        if any(re.search(p, mat) for p in GLASS):
            pos, uv, nrm, faces = material_mesh(V, T, N, tris)
            glass_parts.append((pos, nrm, faces))
            report.append((mat, len(tris), 'GLASS (display only)')); continue
        if any(re.search(p, mat) for p in EXCLUDE):
            report.append((mat, len(tris), 'EXCLUDED')); continue

        pos, uv, nrm, faces = material_mesh(V, T, N, tris)
        bad = np.linalg.norm(nrm, axis=1) < 0.5
        if bad.any():
            nrm = trimesh.Trimesh(pos, faces, process=False).vertex_normals.copy()

        # 금속이면 촘촘하게, 비금속이면 성글게
        sp = load_tex(mat, 'Specular')
        metal0 = sample(sp, uv)[:, 2].mean() if sp is not None else 0.0
        edge = MAX_EDGE if metal0 > 0.5 else MAX_EDGE_MATTE
        pos, uv, nrm, faces = subdivide(pos, uv, nrm, faces, edge)

        bc = load_tex(mat, 'BaseColor')
        base = sample(bc, uv)[:, :3] if bc is not None else np.full((len(pos), 3), 0.5)
        if sp is not None:
            s_ = sample(sp, uv); rough = s_[:, 1]; metal = s_[:, 2]
        else:
            rough = np.full(len(pos), 0.74); metal = np.zeros(len(pos))
        rough = np.maximum(rough, ROUGH_MIN)
        parts.append(dict(mat=mat, mi=mi, pos=pos, nrm=nrm, faces=faces, base=base, rough=rough, metal=metal))
        report.append((mat, len(faces), f'verts {len(pos)}, edge {edge:.2f}, rough {rough.mean():.2f}, metal {metal.mean():.2f}'
                                        + ('' if bc is not None else '  (no BaseColor → 0.5)')))

    print('재질별 처리 결과')
    for r in report:
        print(f'  {r[0]:52s} tris {r[1]:7d}  {r[2]}')

    off = 0; Vs, Ns, Fs, Bs, Rs, Ms, IDs = [], [], [], [], [], [], []
    for k, p in enumerate(parts):
        Vs.append(p['pos']); Ns.append(p['nrm']); Fs.append(p['faces'] + off)
        Bs.append(p['base']); Rs.append(p['rough']); Ms.append(p['metal'])
        IDs.append(np.full(len(p['pos']), k)); off += len(p['pos'])
    v = np.vstack(Vs) - center; n = np.vstack(Ns); f = np.vstack(Fs)
    base = np.vstack(Bs); rough = np.concatenate(Rs); metal = np.concatenate(Ms); mid = np.concatenate(IDs)
    v[:, 0] *= -1; n[:, 0] *= -1; f = f[:, ::-1].copy()        # 오른손 → Unity 왼손
    print(f'\n합계: vertices {len(v):,}, faces {len(f):,}')

    dirs = M.fibonacci_sphere(1000); A = M.sh_basis(dirs)
    O = (A[:, :, None] * A[:, None, :]).reshape(len(A), 256)
    D2 = M.fibonacci_sphere(4000); dB1, dB2 = M.tangent_derivs(D2)

    C, rms = fit_sh_vertex(n, base, rough, metal, dirs, A, O)
    s = M.compute_s(n, C, D2, dB1, dB2)
    rstar = s * M.IPD / (2 * M.TAU)

    print(f'fit RMS mean {rms.mean():.4f}  max {rms.max():.4f}')
    print(f'r*  median {np.median(rstar):.2f} m  p90 {np.percentile(rstar, 90):.2f} m  max {rstar.max():.2f} m')
    print('\n재질별 r* (중앙값 / 최대)')
    for k, p in enumerate(parts):
        sel = mid == k
        print(f'  {p["mat"]:52s} {np.median(rstar[sel]):5.2f} / {rstar[sel].max():5.2f} m   RMS max {rms[sel].max():.4f}')

    names = [p['mat'] for p in parts]
    np.savez(os.path.join(OUT_DIR, 'bistro.npz'), v=v, f=f, N=n, sh=C, s=s, rms=rms,
             base=base, rough=rough, metal=metal, mat_id=mid, mat_names=np.array(names))
    M.save_bytes(os.path.join(UNITY_DATA, 'bistro.bytes'), v, f, n, C, s)
    write_glass_obj(os.path.join(UNITY_DATA, 'bistro_glass.obj'), glass_parts, center)
    json.dump(dict(center_blender=CENTER_BLENDER, rough_min=ROUGH_MIN, max_edge=MAX_EDGE, max_edge_matte=MAX_EDGE_MATTE,
                   crop_radius=CROP_RADIUS, tex_size=TEX_SIZE, glass=GLASS, exclude=EXCLUDE,
                   vertices=int(len(v)), faces=int(len(f)), materials=names),
              open(os.path.join(OUT_DIR, 'bistro_params.json'), 'w'), indent=2)
    print(f'\nglass (display only): {len(glass_parts)} materials → bistro_glass.obj')
    print('done')