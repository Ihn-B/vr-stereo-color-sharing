# VR에서 광택과 거리로 정하는 두 눈의 색 공유 규칙
Per-vertex stereo color sharing in VR decided by gloss and distance

CSE4330 VR 최종 프로젝트 (서강대학교, 반우인, 1인 팀)

![공유 지도 전환](docs/demo_sharemap.gif)

Quest 3S 데모에서 ④ 제안 규칙에서 공유 지도로 바꾸는 장면이다. 파랑 = 두 규칙 모두 공유, 초록 = 제안 규칙만 공유, 빨강 = 둘 다 눈마다 계산, 노랑 = 75° 밖.

VR은 두 눈의 화면을 따로 그리므로 같은 표면의 색을 두 번 계산한다.
이 프로젝트는 꼭짓점마다 3차 SH의 방향 기울기 최댓값 s를 미리 구하고,
두 눈 색 차이의 상한 s·IPD/(2r)이 1/255보다 작은 꼭짓점만
두 눈의 가운데 방향에서 한 번 계산한 색을 공유한다.

| 결과 | 제안 규칙 | 거리 규칙 |
|---|---|---|
| Bob, 틀린 픽셀 1%의 같은 화질에서 공유율 | 57.2% | 43.5% |
| Bistro, 오차를 1/255 이하로 보장할 때 공유율 | 72.6% | 15.9% |
| 상한 검증 (약 988만 표본, 선형 값) | 위반 0건 | – |
| 노트북 에디터 프레임 시간 (Bistro) | 13.4 ms (눈마다 15.9 ms) | 15.5 ms |

## 폴더 구조
- `My_project/` : Unity 6000.6.8f1 (URP, OpenXR, Single Pass Instanced)
  - `Assets/Shaders/SHVertexColor.shader` : 데모·화질 실험용 셰이더 (방식 ①–④, 공유 지도)
  - `Assets/Shaders/SharedShade.compute`, `StereoShareSH_Reuse.shader`, `SHCommon.hlsl` : 시간 측정용 (공유 색을 한 번만 계산)
  - `Assets/Scripts/SHMesh.cs` : `.bytes`(꼭짓점, SH 계수, s) 읽기
  - `Assets/Scripts/StereoEyeGlobals.cs` : 두 눈 가운데 위치와 IPD를 셰이더에 전달
  - `Assets/Scripts/ExperimentCapture.cs`, `ExperimentCapture2.cs` : 실험 A–C 이미지 캡처 (장면 1, 2)
  - `Assets/Scripts/StereoBench.cs` : 실험 D 시간 측정 → `analysis/bench.csv`
  - `Assets/Scripts/ShareMapCapture.cs` : 그림 5 공유 지도 캡처
  - `Assets/Scripts/DemoCycle.cs` : Quest 3S 데모
- `scene1/make_sh.py` : Bob → 꼭짓점 SH, s → `Assets/Data/bob_*.bytes`
- `scene2/make_sh_bistro.py` : Bistro 바 카운터 → `Assets/Data/bistro.bytes`, `bistro_glass.obj`
- `analysis/` : 실험 분석과 그림 생성

## 필요 환경
- Unity 6000.6.8f1, Meta Quest 3S (데모)
- Python 3.10, `pip install numpy trimesh pillow matplotlib`
- 스크립트의 경로는 `C:\usr\CSE4330_VR` 기준이다. 다른 위치라면 각 파일 위의 `BASE`(또는 `BOB_OBJ`, `UNITY_DATA`)를 고친다.

## 재현 순서
1. **데이터 받기**
   - Bob: Keenan's 3D Model Repository에서 받아 `scene1/bob/bob/bob_tri.obj`에 둔다.
   - Bistro v5.2: NVIDIA ORCA에서 받아 `scene2/Bistro_v5_2/`에 둔다.
   - Bistro 바 카운터 중심 (6.444, 3.348, 1.989)에서 반경 3 m 안의 물체를 Blender에서 OBJ로 내보내 `scene2/export/bistro_table.obj`에 둔다.
2. **SH와 s 계산**
   - `python scene1/make_sh.py`
   - `python scene2/make_sh_bistro.py`  (bistro.bytes는 약 116 MB라 저장소에 없음)
   - **Unity를 열기 전에** 이 단계를 먼저 실행해야 한다. 그래야 저장소의 `bistro.bytes.meta`(장면이 참조하는 GUID)가 유지된다.
3. **Unity**: `My_project`를 열고 `Assets/Scenes/Scene1_Bob.unity`, `Scene2_Bistro.unity`를 연다.
4. **실험 A–C (화질)**: 각 장면에서 ExperimentCapture(2)를 켜고 Play → `captures/scene1`, `captures/scene2`
   - `python analysis/analyze_A.py`, `analyze_BC.py` (장면 1), `analyze_scene2.py` (장면 2)
5. **실험 D (시간)**: StereoBench를 켜고 Play (VSync 끔) → `analysis/bench.csv`
6. **그림**: ShareMapCapture로 공유 지도를 캡처한 뒤 `python analysis/make_figures.py` → `analysis/figures/`

## 데모 (Quest 3S)
Android 빌드 후 실행. 오른손 트리거 = 다음, 왼손 트리거 = 이전 (에디터: Space / Backspace).
상태: ① 눈마다 → ② 모두 공유 → ③ 거리 규칙 → ④ 제안 규칙 → 공유 지도. 시야 아래에 공유 비율을 표시한다.

## 사용한 자산
- Bob: Keenan Crane, CC0 1.0
- Amazon Lumberyard Bistro: NVIDIA ORCA, CC BY 4.0