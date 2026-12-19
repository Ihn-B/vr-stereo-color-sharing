using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

// 장면 2용 캡처: 기준점(anchors) × 오프셋 10개 × 방식 × 두 눈.
// 장면의 SHMesh를 그대로 대상으로 삼으므로 Scene1Layout이 필요 없음.
public class ExperimentCapture2 : MonoBehaviour
{
    public SHMesh[] targets;                          // 비우면 장면의 SHMesh 전부
    public Transform[] anchors;                       // [ViewSeated, ViewStanding]. 파란 축(z) = 보는 방향
    public StereoEyeGlobals globals;                  // 캡처 중에는 잠시 끔
    public string outDir = "C:/usr/CSE4330_VR/captures/scene2";
    public int width = 1024, height = 1024;
    public float fovDeg = 90f;
    public float ipd = 0.063f;
    public float shareMaxDeg = 75f;
    public float tau = 1f / 255f;
    public float[] rStarList    = { 0.5f, 1f, 1.5f, 2f, 3f, 4f, 5f, 6.15f, 8f };  // 6.15 = r* 최대(오차 0)
    public float[] tauScaleList = { 0.5f, 1f, 2f, 4f, 8f, 16f, 32f };
    public bool runNow = false;

    static readonly float[] OX = { -0.10f, -0.05f, 0f, 0.05f, 0.10f };
    static readonly float[] OY = { -0.05f, 0.05f };

    Camera cap; RenderTexture rt; Texture2D tex; bool running;
    Vector3[] wp, wn; float[] ws;                    // 월드 위치, 법선, s (한 번만 계산)

    void Update() { if (runNow && !running) { runNow = false; StartCoroutine(Run()); } }

    IEnumerator Run()
    {
        running = true;
        if (targets == null || targets.Length == 0)
            targets = FindObjectsByType<SHMesh>(FindObjectsSortMode.None);
        BuildWorldArrays();
        if (globals) globals.enabled = false;
        SetupCamera();
        Directory.CreateDirectory(outDir);

        var ci = CultureInfo.InvariantCulture;
        var configs = new List<(int m, float p, string name)> { (0, 0f, "m1"), (1, 0f, "m2") };
        foreach (var r in rStarList)    configs.Add((2, r, string.Format(ci, "m3_r{0:0.00}", r)));
        foreach (var k in tauScaleList) configs.Add((3, tau * k, string.Format(ci, "m4_t{0:0.##}", k)));

        var vps = new List<(int a, Vector3 c, Quaternion q)>();
        for (int a = 0; a < anchors.Length; a++)
            foreach (float y in OY)
                foreach (float x in OX)
                    vps.Add((a, anchors[a].position + anchors[a].rotation * new Vector3(x, y, 0f), anchors[a].rotation));
        WriteLayout(vps);

        var csv = new StringBuilder("method,param,config,vp,anchor,shared,front,ratio\n");
        for (int v = 0; v < vps.Count; v++)
        {
            var (a, center, rot) = vps[v];
            Vector3 right = rot * Vector3.right;
            foreach (var c in configs)
            {
                SetGlobals(center, c.m, c.p);
                CountShared(center, c.m, c.p, out int shared, out int front);
                csv.AppendLine(string.Format(ci, "{0},{1:0.######},{2},{3},{4},{5},{6},{7:F4}",
                    c.m, c.p, c.name, v, a, shared, front, (float)shared / Mathf.Max(front, 1)));

                string dir = Path.Combine(outDir, c.name);
                Directory.CreateDirectory(dir);
                RenderEye(center - right * (ipd * 0.5f), rot, Path.Combine(dir, $"vp{v:00}_L.png"));
                RenderEye(center + right * (ipd * 0.5f), rot, Path.Combine(dir, $"vp{v:00}_R.png"));
                yield return null;
            }
            Debug.Log($"viewpoint {v + 1}/{vps.Count} done");
        }

        File.WriteAllText(Path.Combine(outDir, "share_ratio.csv"), csv.ToString());
        Debug.Log($"capture done → {outDir}");
        if (globals) globals.enabled = true;
        running = false;
    }

    void BuildWorldArrays()
    {
        int n = 0;
        foreach (var t in targets) if (t.PosOS != null) n += t.PosOS.Length;
        wp = new Vector3[n]; wn = new Vector3[n]; ws = new float[n];
        int k = 0;
        foreach (var t in targets)
        {
            if (t.PosOS == null) continue;
            var tr = t.transform;
            for (int i = 0; i < t.PosOS.Length; i++, k++)
            {
                wp[k] = tr.TransformPoint(t.PosOS[i]);
                wn[k] = tr.TransformDirection(t.NrmOS[i]).normalized;
                ws[k] = t.S[i];
            }
        }
    }

    void SetGlobals(Vector3 center, int m, float p)
    {
        Shader.SetGlobalVector("_EyeCenterWS", center);
        Shader.SetGlobalFloat("_IPD", ipd);
        Shader.SetGlobalFloat("_ShareMaxCos", Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad));
        Shader.SetGlobalFloat("_Method", m);
        Shader.SetGlobalFloat("_RStar", m == 2 ? p : 1e6f);
        Shader.SetGlobalFloat("_Tau", m == 3 ? p : tau);
    }

    // 보는 쪽을 향한 꼭짓점(N·toEye > 0) 중 공유되는 수. 셰이더와 같은 규칙
    void CountShared(Vector3 center, int m, float p, out int shared, out int front)
    {
        shared = 0; front = 0;
        float cosMax = Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad);
        for (int i = 0; i < wp.Length; i++)
        {
            Vector3 toEye = center - wp[i];
            float r = toEye.magnitude;
            float c = Vector3.Dot(wn[i], toEye) / r;
            if (c <= 0f) continue;
            front++;
            bool ok = (m == 1) ||
                      (c > cosMax && ((m == 2 && r > p) || (m == 3 && ws[i] * ipd / (2f * r) < p)));
            if (ok) shared++;
        }
    }

    void WriteLayout(List<(int a, Vector3 c, Quaternion q)> vps)
    {
        var ci = CultureInfo.InvariantCulture;
        string V(Vector3 v) => string.Format(ci, "[{0},{1},{2}]", v.x, v.y, v.z);
        string Q(Quaternion q) => string.Format(ci, "[{0},{1},{2},{3}]", q.x, q.y, q.z, q.w);

        var sb = new StringBuilder("{\n");
        sb.AppendFormat(ci, "  \"ipd\": {0},\n  \"share_max_deg\": {1},\n  \"tau\": {2},\n", ipd, shareMaxDeg, tau);
        sb.Append("  \"anchors\": [\n");
        for (int a = 0; a < anchors.Length; a++)
            sb.AppendFormat(ci, "    {{\"name\": \"{0}\", \"position\": {1}, \"rotation\": {2}}}{3}\n",
                anchors[a].name, V(anchors[a].position), Q(anchors[a].rotation), a < anchors.Length - 1 ? "," : "");
        sb.Append("  ],\n  \"viewpoints\": [\n");
        for (int v = 0; v < vps.Count; v++)
            sb.AppendFormat(ci, "    {{\"anchor\": {0}, \"center\": {1}, \"right\": {2}}}{3}\n",
                vps[v].a, V(vps[v].c), V(vps[v].q * Vector3.right), v < vps.Count - 1 ? "," : "");
        sb.Append("  ],\n  \"objects\": [\n");
        for (int k = 0; k < targets.Length; k++)
        {
            var tr = targets[k].transform;
            sb.AppendFormat(ci, "    {{\"name\": \"{0}\", \"data\": \"{1}\", \"position\": {2}, \"rotation\": {3}, \"scale\": {4}}}{5}\n",
                tr.name, targets[k].data ? targets[k].data.name : "", V(tr.position), Q(tr.rotation),
                tr.lossyScale.x, k < targets.Length - 1 ? "," : "");
        }
        sb.Append("  ]\n}\n");
        File.WriteAllText(Path.Combine(outDir, "layout.json"), sb.ToString());
    }

    void SetupCamera()
    {
        if (cap != null) return;
        var go = new GameObject("CaptureCam");
        cap = go.AddComponent<Camera>();
        cap.enabled = false;
        cap.fieldOfView = fovDeg;
        cap.aspect = (float)width / height;
        cap.nearClipPlane = 0.03f;
        cap.farClipPlane = 50f;
        cap.clearFlags = CameraClearFlags.SolidColor;
        cap.backgroundColor = new Color(1f, 0f, 1f, 1f);     // 마젠타 = 배경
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

    void RenderEye(Vector3 pos, Quaternion rot, string path)
    {
        cap.transform.SetPositionAndRotation(pos, rot);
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