using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

// 실험 A~C: 고정 시점 × 방식 × 두 눈 이미지를 sRGB 변환 없이 저장하고,
// 공유 비율(share_ratio.csv)과 배치 정보(layout.json)를 함께 기록
public class ExperimentCapture : MonoBehaviour
{
    public Scene1Layout layout;
    public StereoEyeGlobals globals;                 // 캡처 중에는 잠시 끔
    public string outDir = "C:/usr/CSE4330_VR/captures/scene1";
    public int width = 1024, height = 1024;
    public float fovDeg = 90f;
    public float ipd = 0.063f;
    public float shareMaxDeg = 75f;
    public float tau = 1f / 255f;
    public float[] rStarList    = { 0.25f, 0.5f, 0.75f, 1f, 1.5f, 2f, 3f, 4f, 4.73f, 6f };
    public float[] tauScaleList = { 0.5f, 1f, 2f, 4f, 8f, 16f, 32f };   // ④의 τ = tau × 배수
    public bool runNow = false;                      // Play 중에 체크하면 시작

    Camera cap;
    RenderTexture rt;
    Texture2D tex;
    bool running;

    void Update()
    {
        if (runNow && !running) { runNow = false; StartCoroutine(Run()); }
    }

    List<Vector3> Viewpoints()                       // 머리 기준 위치에서의 오프셋 (배치 좌표)
    {
        var list = new List<Vector3>();
        foreach (float y in new[] { -0.05f, 0.05f })
            foreach (float x in new[] { -0.10f, -0.05f, 0f, 0.05f, 0.10f })
                list.Add(new Vector3(x, y, 0f));
        return list;
    }

    IEnumerator Run()
    {
        running = true;
        if (globals) globals.enabled = false;
        SetupCamera();
        Directory.CreateDirectory(outDir);

        var configs = new List<(int m, float p, string name)>();
        configs.Add((0, 0f, "m1"));
        configs.Add((1, 0f, "m2"));
        foreach (var r in rStarList)    configs.Add((2, r, string.Format(CultureInfo.InvariantCulture, "m3_r{0:0.00}", r)));
        foreach (var k in tauScaleList) configs.Add((3, tau * k, string.Format(CultureInfo.InvariantCulture, "m4_t{0:0.##}", k)));

        var csv = new StringBuilder("method,param,config,vp,shared,front,ratio\n");
        var vps = Viewpoints();
        WriteLayout(vps);
        Quaternion rot = layout.transform.rotation;
        Vector3 right = rot * Vector3.right;

        for (int v = 0; v < vps.Count; v++)
        {
            Vector3 center = layout.transform.TransformPoint(vps[v]);
            foreach (var c in configs)
            {
                SetGlobals(center, c.m, c.p);
                CountShared(center, c.m, c.p, out int shared, out int front);
                csv.AppendLine(string.Format(CultureInfo.InvariantCulture, "{0},{1:0.######},{2},{3},{4},{5},{6:F4}",
                    c.m, c.p, c.name, v, shared, front, (float)shared / Mathf.Max(front, 1)));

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

    void SetGlobals(Vector3 center, int m, float p)
    {
        Shader.SetGlobalVector("_EyeCenterWS", center);
        Shader.SetGlobalFloat("_IPD", ipd);
        Shader.SetGlobalFloat("_ShareMaxCos", Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad));
        Shader.SetGlobalFloat("_Method", m);
        Shader.SetGlobalFloat("_RStar", m == 2 ? p : 1e6f);
        Shader.SetGlobalFloat("_Tau", m == 3 ? p : tau);
    }

    // 보는 쪽을 향한 꼭짓점(N·toEye > 0) 중 공유되는 비율. 셰이더와 같은 규칙
    void CountShared(Vector3 center, int m, float p, out int shared, out int front)
    {
        shared = 0; front = 0;
        float cosMax = Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad);
        foreach (var it in layout.Items)
        {
            var tr = it.transform;
            for (int i = 0; i < it.PosOS.Length; i++)
            {
                Vector3 pw = tr.TransformPoint(it.PosOS[i]);
                Vector3 nw = tr.TransformDirection(it.NrmOS[i]);
                Vector3 toEye = center - pw;
                float r = toEye.magnitude;
                float c = Vector3.Dot(nw, toEye / r);
                if (c <= 0f) continue;
                front++;
                bool ok = (m == 1) ||
                          (c > cosMax && ((m == 2 && r > p) || (m == 3 && it.S[i] * ipd / (2f * r) < p)));
                if (ok) shared++;
            }
        }
    }

    void WriteLayout(List<Vector3> vps)
    {
        var ci = CultureInfo.InvariantCulture;
        string V(Vector3 v) => string.Format(ci, "[{0},{1},{2}]", v.x, v.y, v.z);
        string Q(Quaternion q) => string.Format(ci, "[{0},{1},{2},{3}]", q.x, q.y, q.z, q.w);

        var sb = new StringBuilder("{\n");
        sb.AppendFormat(ci, "  \"ipd\": {0},\n  \"share_max_deg\": {1},\n  \"tau\": {2},\n", ipd, shareMaxDeg, tau);
        sb.Append("  \"right\": " + V(layout.transform.right) + ",\n");
        sb.Append("  \"viewpoints\": [");
        for (int v = 0; v < vps.Count; v++)
            sb.Append((v > 0 ? ", " : "") + V(layout.transform.TransformPoint(vps[v])));
        sb.Append("],\n  \"objects\": [\n");
        for (int k = 0; k < layout.Items.Length; k++)
        {
            var tr = layout.Items[k].transform;
            sb.AppendFormat(ci,
                "    {{\"name\": \"{0}\", \"material\": {1}, \"distance\": {2}, \"position\": {3}, \"rotation\": {4}, \"scale\": {5}}}{6}\n",
                tr.name, k / 3, layout.distances[k % 3], V(tr.position), Q(tr.rotation),
                tr.lossyScale.x, k < layout.Items.Length - 1 ? "," : "");
        }
        sb.Append("  ]\n}\n");
        File.WriteAllText(Path.Combine(outDir, "layout.json"), sb.ToString());
        Debug.Log("layout.json saved");
    }

    void SetupCamera()
    {
        if (cap != null) return;
        var go = new GameObject("CaptureCam");
        cap = go.AddComponent<Camera>();
        cap.enabled = false;
        cap.fieldOfView = fovDeg;
        cap.aspect = (float)width / height;
        cap.nearClipPlane = 0.05f;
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

    void OnDestroy()
    {
        if (rt) rt.Release();
    }
}