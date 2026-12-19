using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using System.Collections.Generic;

// 그림 4용: 기준점마다 두 눈 가운데 위치에서 ③·④ 공유 지도(SHMesh mode 3)와 원래 색(mode 0)을 캡처.
// Inspector에서 Run Now를 체크하면 실행. 결과: captures/figure4/<기준점>_share.png, _color.png, ratio.csv
public class ShareMapCapture : MonoBehaviour
{
    public SHMesh[] targets;                     // 비우면 장면의 SHMesh 전부
    public Transform[] anchors;                  // [ViewSeated, ViewStanding]
    public StereoEyeGlobals globals;             // 캡처 중에는 잠시 끔
    public string outDir = "C:/usr/CSE4330_VR/captures/figure4";
    public int width = 1600, height = 1200;
    public float fovDeg = 75f;                   // 세로 시야각
    public float ipd = 0.063f;
    public float shareMaxDeg = 75f;
    public float tau = 1f / 255f;                // ④ 오차 보장 설정
    public float rStar = 6.15f;                  // ③ 오차 보장 설정 (r* 최대)
    public Color background = Color.white;       // 75° 밖(밝은 회색)과 구분되게 흰색
    public bool runNow = false;

    Camera cap; RenderTexture rt; Texture2D tex; bool running;

    void Update() { if (runNow && !running) { runNow = false; StartCoroutine(Run()); } }

    IEnumerator Run()
    {
        running = true;
        if (targets == null || targets.Length == 0)
            targets = FindObjectsByType<SHMesh>(FindObjectsSortMode.None);
        if (globals) globals.enabled = false;
        SetupCamera();
        // SHMesh가 아닌 것(데모 라벨·도움말, 측정에서 뺀 유리)은 캡처하는 동안 숨김
        var hidden = new List<Renderer>();
        foreach (var r in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
            if (r.enabled && r.GetComponent<SHMesh>() == null) { r.enabled = false; hidden.Add(r); }

        Directory.CreateDirectory(outDir);

        var saved = new int[targets.Length];
        for (int i = 0; i < targets.Length; i++) saved[i] = targets[i].mode;

        var ci = CultureInfo.InvariantCulture;
        var csv = new StringBuilder("anchor,front,share3,share4\n");
        foreach (var a in anchors)
        {
            Count(a.position, out int front, out int s3, out int s4);
            float r3 = (float)s3 / Mathf.Max(front, 1), r4 = (float)s4 / Mathf.Max(front, 1);
            csv.AppendLine(string.Format(ci, "{0},{1},{2:F4},{3:F4}", a.name, front, r3, r4));

            SetMode(3); yield return null;       // SHMesh.Update가 머티리얼에 mode를 넣을 때까지 한 프레임
            Render(a, Path.Combine(outDir, a.name + "_share.png"));
            SetMode(0); yield return null;
            Render(a, Path.Combine(outDir, a.name + "_color.png"));
            Debug.Log($"{a.name}: ③ {r3 * 100f:F1}%, ④ {r4 * 100f:F1}% (앞면 {front}개 중)");
        }
        File.WriteAllText(Path.Combine(outDir, "ratio.csv"), csv.ToString());

        for (int i = 0; i < targets.Length; i++) targets[i].mode = saved[i];
        foreach (var r in hidden) r.enabled = true;
        if (globals) globals.enabled = true;
        Debug.Log($"그림 4 캡처 완료 → {outDir}");
        running = false;
    }

    void SetMode(int m) { foreach (var t in targets) t.mode = m; }

    void SetGlobals(Vector3 center)
    {
        Shader.SetGlobalVector("_EyeCenterWS", center);
        Shader.SetGlobalFloat("_IPD", ipd);
        Shader.SetGlobalFloat("_Tau", tau);
        Shader.SetGlobalFloat("_ShareMaxCos", Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad));
        Shader.SetGlobalFloat("_Method", 3);
        Shader.SetGlobalFloat("_RStar", rStar);
    }

    // 앞면 꼭짓점(N·toEye > 0) 중 ③·④가 공유하는 수. 셰이더·DemoCycle과 같은 규칙
    void Count(Vector3 center, out int front, out int s3, out int s4)
    {
        front = s3 = s4 = 0;
        float cosMax = Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad);
        foreach (var t in targets)
        {
            if (t.PosOS == null) continue;
            var tr = t.transform;
            for (int i = 0; i < t.PosOS.Length; i++)
            {
                Vector3 p = tr.TransformPoint(t.PosOS[i]);
                Vector3 n = tr.TransformDirection(t.NrmOS[i]).normalized;
                Vector3 toEye = center - p;
                float r = toEye.magnitude;
                float c = Vector3.Dot(n, toEye) / r;
                if (c <= 0f) continue;
                front++;
                if (c <= cosMax) continue;
                if (r > rStar) s3++;
                if (t.S[i] * ipd / (2f * r) < tau) s4++;
            }
        }
    }

    void SetupCamera()
    {
        if (cap != null) return;
        var go = new GameObject("ShareMapCam");
        cap = go.AddComponent<Camera>();
        cap.enabled = false;
        cap.fieldOfView = fovDeg;
        cap.aspect = (float)width / height;
        cap.nearClipPlane = 0.03f;
        cap.farClipPlane = 50f;
        cap.clearFlags = CameraClearFlags.SolidColor;
        cap.backgroundColor = background;
        cap.allowHDR = false;
        cap.allowMSAA = false;
        var data = cap.GetUniversalAdditionalCameraData();
        data.renderPostProcessing = false;
        data.antialiasing = AntialiasingMode.None;
        data.dithering = false;

        rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        rt.antiAliasing = 1;
        rt.Create();
        cap.targetTexture = rt;
        tex = new Texture2D(width, height, TextureFormat.RGBA32, false, false);
    }

    void Render(Transform a, string path)
    {
        SetGlobals(a.position);                   // 다른 스크립트가 덮어썼어도 찍기 직전에 다시 설정
        cap.transform.SetPositionAndRotation(a.position, a.rotation);
        var req = new RenderPipeline.StandardRequest { destination = rt };
        RenderPipeline.SubmitRenderRequest(cap, req);
        var prev = RenderTexture.active;
        RenderTexture.active = rt;
        tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
        tex.Apply();
        RenderTexture.active = prev;
        File.WriteAllBytes(path, tex.EncodeToPNG());
    }

    void OnDestroy() { if (rt) rt.Release(); }
}