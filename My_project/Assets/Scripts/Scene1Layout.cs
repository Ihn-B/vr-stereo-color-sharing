using System.Collections;
using UnityEngine;

// 장면 1: 재질 3종 × 거리 3단 = 9칸. 시야 격자에 배치해 가려짐이 없게 하고,
// 크기를 거리에 비례시켜 모두 같은 각도 크기로 보이게 한다.
public class Scene1Layout : MonoBehaviour
{
    [Header("데이터 (순서: 무광, 약한 광택, 강한 광택)")]
    public TextAsset[] materials = new TextAsset[3];
    public string[] materialNames = { "matte", "semi", "gloss" };
    public Shader shader;

    [Header("배치")]
    public float[] distances = { 0.5f, 1.5f, 4.0f };   // 눈 가운데에서 물체 중심까지 (m)
    public float angularSizeDeg = 8f;                   // 물체의 가장 긴 변이 시야에서 차지하는 각도
    public float azimuthStepDeg = 15f;                  // 열(재질) 간격
    public float elevationStepDeg = 12f;                // 행(거리) 간격, 가까울수록 아래
    public bool faceViewer = true;                      // 모두 보는 사람에게 같은 면을 보이게

    [Header("기준 위치")]
    public Transform head;                              // Main Camera
    public bool placeAtHeadOnStart = true;

    [Header("표시 모드 (9개 모두)")]
    [Range(0, 2)] public int mode = 0;      // 0: SH 색(①), 1: s 지도, 2: ④ 공유 여부


    public SHMesh[] Items { get; private set; }         // 9개 (나중에 네 방식 전환에서 사용)

    void Awake() { Build(); }

    IEnumerator Start()
    {
        if (!placeAtHeadOnStart || head == null) yield break;
        // 헤드셋 추적이 시작될 때까지 몇 프레임 기다린 뒤 한 번 맞춘다
        for (int k = 0; k < 10; k++) yield return null;
        Recenter();
    }

    // 배치 전체를 지금 머리 위치와 바라보는 방향(수평 성분만)으로 옮긴다
    public void Recenter()
    {
        Vector3 fwd = head.forward; fwd.y = 0;
        if (fwd.sqrMagnitude < 1e-6f) fwd = Vector3.forward;
        transform.SetPositionAndRotation(head.position, Quaternion.LookRotation(fwd.normalized));
        Debug.Log($"Scene1 recentered at {head.position}");
        var dc = FindFirstObjectByType<DemoCycle>();
        if (dc) dc.RebuildPositions();
    }

    void Build()
    {
        Items = new SHMesh[9];
        float half = 0.5f * angularSizeDeg * Mathf.Deg2Rad;

        for (int i = 0; i < 3; i++)          // 재질 (열)
        for (int j = 0; j < 3; j++)          // 거리 (행)
        {
            float d = distances[j];
            float az = (i - 1) * azimuthStepDeg;
            float el = (j - 1) * elevationStepDeg;
            Vector3 dir = Quaternion.Euler(-el, az, 0f) * Vector3.forward;

            var go = new GameObject($"Bob_{materialNames[i]}_{d:0.0}m");
            go.SetActive(false);             // 데이터를 넣기 전에 Awake가 돌지 않게
            go.transform.SetParent(transform, false);
            go.transform.localPosition = dir * d;
            go.transform.localScale = Vector3.one * (2f * d * Mathf.Tan(half));
            if (faceViewer)
            {
                Vector3 flat = new Vector3(dir.x, 0f, dir.z);
                go.transform.localRotation = Quaternion.LookRotation(flat.normalized);
            }

            var sh = go.AddComponent<SHMesh>();
            sh.data = materials[i];
            sh.shader = shader;
            go.SetActive(true);              // 여기서 SHMesh.Awake가 데이터를 읽음

            Items[i * 3 + j] = sh;
        }
    }

    int lastMode = -1;
    void Update()
    {
        if (Items == null || mode == lastMode) return;   // Inspector에서 mode를 바꿨을 때만 반영
        lastMode = mode;
        foreach (var it in Items) if (it != null) it.mode = mode;
    }
}