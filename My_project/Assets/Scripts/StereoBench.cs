using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Profiling;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

// 노트북(에디터)에서 두 눈을 흉내 내 ①–⑥의 GPU 시간을 잰다.
// Play하면 startDelay 뒤 자동으로 [시점 × 반복 × 비용 × 방식]을 모두 재서 CSV에 쓰고,
// nextSceneName이 있으면 그 장면으로 넘어가고, 없으면 Play를 멈춘다.
// 수동 키: 1–6 방식, [ ] 비용, K 공유 지도, L 한 줄 기록, T 자동 측정 시작
public class StereoBench : MonoBehaviour
{
    static readonly string[] methodNames =
        { "① 눈마다", "② 모두 공유", "③ 거리 규칙", "④ 제안 규칙", "⑤ 오라클(75°)", "⑥ 오라클(제한 없음)" };

    [Header("장면")]
    public Camera headCamera;                 // Main Camera (위치·방향만 사용)
    public SHMesh[] targets;                  // 비우면 장면의 SHMesh 전부
    public Shader reuseShader;                // VR/StereoShareSH_Reuse
    public ComputeShader decideCS;            // SharedShade.compute
    public bool hideMainCameraScene = true;   // 측정 중 Main Camera가 장면을 또 그리지 않게

    [Header("판정 (StereoEyeGlobals와 같은 번호 + 4·5 오라클)")]
    [Range(0, 5)] public int method = 3;
    public float ipd = 0.063f;
    public float tau = 1f / 255f;
    public float shareMaxDeg = 75f;
    [Tooltip("장면 1(Bob): 4.73, 장면 2(Bistro): 6.15")]
    public float rStar = 6.15f;
    [Range(1, 64)] public int costLoops = 1;

    [Header("출력")]
    public int eyeWidth  = 1024;
    public int eyeHeight = 1024;
    public int averageFrames = 120;

    [Header("자동 측정")]
    public bool autoRun = true;                          // Play하면 바로 시작
    public float startDelay = 4f;                        // DemoRig·Scene1Layout가 자리 잡을 시간
    public int[] sweepCosts = { 1, 4, 16 };
    public int repeats = 3;
    public int warmupFrames = 30;                        // 설정을 바꾼 뒤 버리는 프레임
    public string csvFile = "../../analysis/bench.csv";  // Assets 폴더 기준
    public string nextSceneName = "";                    // 끝나면 열 장면 (비우면 Play 종료)

    class Item
    {
        public SHMesh sh;
        public Mesh mesh;
        public int count;
        public GraphicsBuffer pos, nrm, flag, color;
        public Material mat;
    }

    readonly List<Item> items = new List<Item>();
    GraphicsBuffer counters;
    readonly uint[] zero = { 0, 0, 0 };

    RenderTexture rtL, rtR;
    CommandBuffer cmd;
    Recorder recDecide, recL, recR;
    int kernel, savedMask, vertexTotal;
    bool initialized, debugMask, sweeping;

    float sumDecide, sumL, sumR, sumTot, sumTotSq, sumDt; int frames;
    float avgDecide, avgL, avgR, sdTotal, avgFps; int avgVersion;
    float shareRatio, coneRatio;
    float fpsTime; int fpsFrames; float fps;

    string status = "", csvPath, runId;

    // ---------------------------------------------------------------
    IEnumerator Start()
    {
        // 측정에 방해되는 데모 스크립트 끄기 (CPU 공유율 계산, 라벨)
        var cyc = FindAnyObjectByType<DemoCycle>();    if (cyc) cyc.enabled = false;
        var ctl = FindAnyObjectByType<DemoControls>(); if (ctl) ctl.enabled = false;

        if (!autoRun) yield break;

        float t0 = Time.time;
        status = "자동 측정 대기 중";
        while (Time.time - t0 < startDelay || !initialized) yield return null;
        yield return Sweep();
    }

    bool TryInit()
    {
        if (targets == null || targets.Length == 0)
            targets = FindObjectsByType<SHMesh>(FindObjectsSortMode.None);
        if (targets.Length == 0) return false;

        foreach (var t in targets)
            if (t == null || t.SHBuffer == null || t.PosOS == null) return false;   // SHMesh 로딩 대기

        QualitySettings.vSyncCount  = 0;
        Application.targetFrameRate = -1;

        kernel = decideCS.FindKernel("Decide");

        foreach (var t in targets)
        {
            int n = t.PosOS.Length;
            var it = new Item
            {
                sh    = t,
                mesh  = t.GetComponent<MeshFilter>().sharedMesh,
                count = n,
                pos   = new GraphicsBuffer(GraphicsBuffer.Target.Structured, n, 12),
                nrm   = new GraphicsBuffer(GraphicsBuffer.Target.Structured, n, 12),
                flag  = new GraphicsBuffer(GraphicsBuffer.Target.Structured, n, 4),
                color = new GraphicsBuffer(GraphicsBuffer.Target.Structured, n, 12),
                mat   = new Material(reuseShader)
            };
            it.pos.SetData(t.PosOS);
            it.nrm.SetData(t.NrmOS);
            it.mat.SetBuffer("_SH",          t.SHBuffer);
            it.mat.SetBuffer("_SharedFlag",  it.flag);
            it.mat.SetBuffer("_SharedColor", it.color);
            items.Add(it);
            vertexTotal += n;
        }

        counters = new GraphicsBuffer(GraphicsBuffer.Target.Structured, 3, 4);

        rtL = new RenderTexture(eyeWidth, eyeHeight, 24, RenderTextureFormat.ARGB32);
        rtR = new RenderTexture(eyeWidth, eyeHeight, 24, RenderTextureFormat.ARGB32);
        cmd = new CommandBuffer { name = "StereoBench" };

        recDecide = Recorder.Get("Bench.Decide"); recDecide.enabled = true;
        recL      = Recorder.Get("Bench.EyeL");   recL.enabled      = true;
        recR      = Recorder.Get("Bench.EyeR");   recR.enabled      = true;
        if (!SystemInfo.supportsGpuRecorder)
            Debug.LogWarning("이 GPU/그래픽 API는 GPU 시간 측정을 지원하지 않음");

        if (hideMainCameraScene)
        {
            savedMask = headCamera.cullingMask;
            headCamera.cullingMask = 0;
        }

        Debug.Log($"StereoBench: 물체 {items.Count}개, 꼭짓점 {vertexTotal}개");
        return true;
    }

    // ---------------------------------------------------------------
    // 자동 측정
    IEnumerator Sweep()
    {
        sweeping = true;
        PrepareCsv();

        // 시점 목록: DemoRig가 있으면 그 시작 위치들, 없으면 지금 위치 하나
        var rig = FindAnyObjectByType<DemoRig>();
        var viewNames = new List<string>();
        var viewPoints = new List<Transform>();
        if (rig != null && rig.starts != null)
            foreach (var s in rig.starts)
                if (s) { viewNames.Add(s.name); viewPoints.Add(s); }
        if (viewNames.Count == 0) { viewNames.Add("start"); viewPoints.Add(null); }

        int total = viewNames.Count * repeats * sweepCosts.Length * 6;
        int done = 0;
        int savedMethod = method, savedCost = costLoops;

        for (int v = 0; v < viewNames.Count; v++)
        {
            if (viewPoints[v] != null) MoveRigTo(rig, viewPoints[v]);

            for (int rep = 1; rep <= repeats; rep++)
            foreach (int c in sweepCosts)
            for (int m = 0; m < 6; m++)      // ①–⑥을 번갈아 재서 발열 차이를 고르게
            {
                method = m;
                costLoops = c;
                status = $"자동 측정 {++done}/{total}   {viewNames[v]}   반복 {rep}";

                for (int i = 0; i < warmupFrames; i++) yield return null;

                int ver = avgVersion;
                ResetAverage();
                while (avgVersion == ver) yield return null;   // averageFrames만큼 평균이 나올 때까지

                File.AppendAllText(csvPath, MakeRow(viewNames[v], rep) + "\n");
            }
        }

        method = savedMethod; costLoops = savedCost;
        sweeping = false;
        status = $"완료 → {csvPath}";
        Debug.Log($"StereoBench 완료: {SceneManager.GetActiveScene().name}, {done}줄 → {csvPath}");

        yield return new WaitForSeconds(1f);
        if (!string.IsNullOrEmpty(nextSceneName))
        {
            SceneManager.LoadScene(nextSceneName);
        }
        else
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }
    }

    // DemoRig.Recenter와 같은 계산: 머리를 시작 위치(높이·수평 방향 포함)에 맞춤
    void MoveRigTo(DemoRig rig, Transform a)
    {
        Transform head = headCamera.transform;
        Vector3 hl = head.localPosition;
        float headYaw = head.localEulerAngles.y;
        Vector3 f = Vector3.ProjectOnPlane(a.forward, Vector3.up);
        float targetYaw = Quaternion.LookRotation(f).eulerAngles.y;
        rig.transform.rotation = Quaternion.Euler(0f, targetYaw - headYaw, 0f);
        rig.transform.position = a.position - rig.transform.rotation * hl;
    }

    void PrepareCsv()
    {
        csvPath = Path.GetFullPath(Path.Combine(Application.dataPath, csvFile));
        Directory.CreateDirectory(Path.GetDirectoryName(csvPath));
        if (!File.Exists(csvPath))
            File.WriteAllText(csvPath,
                "run,scene,view,rep,method,cost,share,cone,decide_ms,eyeL_ms,eyeR_ms," +
                "total_ms,total_sd_ms,fps,vertices,gpu\n");
        runId = System.DateTime.Now.ToString("yyyyMMdd_HHmmss");
    }

    string MakeRow(string view, int rep)
    {
        var ci = CultureInfo.InvariantCulture;
        float share = method == 0 ? 0f : shareRatio;
        string gpu = SystemInfo.graphicsDeviceName.Replace(",", " ");
        return string.Join(",",
            runId ?? "manual", SceneManager.GetActiveScene().name, view, rep,
            method + 1, costLoops,
            share.ToString("F4", ci), coneRatio.ToString("F4", ci),
            avgDecide.ToString("F4", ci), avgL.ToString("F4", ci), avgR.ToString("F4", ci),
            (avgDecide + avgL + avgR).ToString("F4", ci), sdTotal.ToString("F4", ci),
            avgFps.ToString("F1", ci), vertexTotal, gpu);
    }

    // ---------------------------------------------------------------
    void Update()
    {
        fpsTime += Time.unscaledDeltaTime; fpsFrames++;
        if (fpsTime >= 0.5f) { fps = fpsFrames / fpsTime; fpsTime = 0f; fpsFrames = 0; }

        var kb = Keyboard.current;
        if (kb == null) return;
        if (kb.kKey.wasPressedThisFrame) debugMask = !debugMask;
        if (sweeping) return;                       // 자동 측정 중에는 설정 키 무시

        if (kb.digit1Key.wasPressedThisFrame) SetMethod(0);
        if (kb.digit2Key.wasPressedThisFrame) SetMethod(1);
        if (kb.digit3Key.wasPressedThisFrame) SetMethod(2);
        if (kb.digit4Key.wasPressedThisFrame) SetMethod(3);
        if (kb.digit5Key.wasPressedThisFrame) SetMethod(4);
        if (kb.digit6Key.wasPressedThisFrame) SetMethod(5);
        if (kb.leftBracketKey.wasPressedThisFrame)  { costLoops = Mathf.Max(1,  costLoops / 2); ResetAverage(); }
        if (kb.rightBracketKey.wasPressedThisFrame) { costLoops = Mathf.Min(64, costLoops * 2); ResetAverage(); }
        if (kb.lKey.wasPressedThisFrame) Debug.Log(MakeRow("manual", 0));
        if (kb.tKey.wasPressedThisFrame && initialized) StartCoroutine(Sweep());
    }

    void SetMethod(int m) { method = m; ResetAverage(); }

    void LateUpdate()
    {
        if (!initialized) { initialized = TryInit(); if (!initialized) return; }

        Transform head = headCamera.transform;
        Vector3 half = head.right * (ipd * 0.5f);
        Vector3 eyeL = head.position - half;
        Vector3 eyeR = head.position + half;
        Matrix4x4 proj = Matrix4x4.Perspective(headCamera.fieldOfView, (float)eyeWidth / eyeHeight,
                                               headCamera.nearClipPlane, headCamera.farClipPlane);

        cmd.Clear();
        cmd.SetBufferData(counters, zero);

        // ----- 판정 + 공유 색 1번 계산 (물체마다 dispatch) -----
        cmd.SetComputeIntParam   (decideCS, "_Method",      method);
        cmd.SetComputeIntParam   (decideCS, "_CostLoops",   costLoops);
        cmd.SetComputeFloatParam (decideCS, "_Tau",         tau);
        cmd.SetComputeFloatParam (decideCS, "_IPD",         ipd);
        cmd.SetComputeFloatParam (decideCS, "_RStar",       rStar);
        cmd.SetComputeFloatParam (decideCS, "_ShareMaxCos", Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad));
        cmd.SetComputeVectorParam(decideCS, "_EyeL",        eyeL);
        cmd.SetComputeVectorParam(decideCS, "_EyeR",        eyeR);

        cmd.BeginSample("Bench.Decide");
        if (method != 0)
        {
            foreach (var it in items)
            {
                Transform tr = it.sh.transform;
                cmd.SetComputeBufferParam(decideCS, kernel, "_SH",          it.sh.SHBuffer);
                cmd.SetComputeBufferParam(decideCS, kernel, "_S",           it.sh.SBuffer);
                cmd.SetComputeBufferParam(decideCS, kernel, "_PosOS",       it.pos);
                cmd.SetComputeBufferParam(decideCS, kernel, "_NrmOS",       it.nrm);
                cmd.SetComputeBufferParam(decideCS, kernel, "_SharedFlag",  it.flag);
                cmd.SetComputeBufferParam(decideCS, kernel, "_SharedColor", it.color);
                cmd.SetComputeBufferParam(decideCS, kernel, "_Counters",    counters);
                cmd.SetComputeMatrixParam(decideCS, "_O2W", tr.localToWorldMatrix);
                cmd.SetComputeMatrixParam(decideCS, "_W2O", tr.worldToLocalMatrix);
                cmd.SetComputeIntParam   (decideCS, "_VertexCount", it.count);
                cmd.DispatchCompute(decideCS, kernel, (it.count + 255) / 256, 1, 1);
            }
        }
        cmd.EndSample("Bench.Decide");

        // ----- 두 눈 그리기 -----
        cmd.SetGlobalInt  ("_UseReuse",    method == 0 ? 0 : 1);
        cmd.SetGlobalInt  ("_CostLoops",   costLoops);
        cmd.SetGlobalFloat("_DebugShared", debugMask ? 1f : 0f);

        DrawEye(rtL, eyeL, head.rotation, proj, "Bench.EyeL");
        DrawEye(rtR, eyeR, head.rotation, proj, "Bench.EyeR");

        if (method != 0) cmd.RequestAsyncReadback(counters, OnCounters);
        Graphics.ExecuteCommandBuffer(cmd);

        Accumulate();
    }

    void DrawEye(RenderTexture rt, Vector3 eyePos, Quaternion rot, Matrix4x4 proj, string tag)
    {
        Matrix4x4 view = Matrix4x4.Scale(new Vector3(1, 1, -1)) *
                         Matrix4x4.TRS(eyePos, rot, Vector3.one).inverse;

        cmd.SetRenderTarget(rt);
        cmd.ClearRenderTarget(true, true, Color.black);
        cmd.SetViewProjectionMatrices(view, proj);
        cmd.SetGlobalVector("_CurrentEyePos", eyePos);

        cmd.BeginSample(tag);
        foreach (var it in items)
            cmd.DrawMesh(it.mesh, it.sh.transform.localToWorldMatrix, it.mat, 0, 0);
        cmd.EndSample(tag);
    }

    // ----- 측정값 -----
    void OnCounters(AsyncGPUReadbackRequest req)
    {
        if (req.hasError) return;
        var d = req.GetData<uint>();
        float front = Mathf.Max(d[1], 1u);
        shareRatio = d[0] / front;     // DemoCycle과 같은 분모 (앞면 꼭짓점)
        coneRatio  = d[2] / front;
    }

    void Accumulate()
    {
        float dec = recDecide.gpuElapsedNanoseconds * 1e-6f;
        float l   = recL.gpuElapsedNanoseconds      * 1e-6f;
        float r   = recR.gpuElapsedNanoseconds      * 1e-6f;
        float tot = dec + l + r;

        sumDecide += dec; sumL += l; sumR += r;
        sumTot += tot; sumTotSq += tot * tot;
        sumDt  += Time.unscaledDeltaTime;

        if (++frames >= averageFrames)
        {
            avgDecide = sumDecide / frames;
            avgL      = sumL / frames;
            avgR      = sumR / frames;
            float mean = sumTot / frames;
            sdTotal   = Mathf.Sqrt(Mathf.Max(0f, sumTotSq / frames - mean * mean));
            avgFps    = frames / Mathf.Max(sumDt, 1e-6f);
            avgVersion++;
            ResetAverage();
        }
    }

    void ResetAverage() { sumDecide = sumL = sumR = sumTot = sumTotSq = sumDt = 0; frames = 0; }

    // ----- 화면: 두 눈 나란히 + 수치 -----
    GUIStyle style;
    void OnGUI()
    {
        if (!initialized) return;

        float w = Screen.width * 0.5f;
        float h = w * eyeHeight / eyeWidth;
        GUI.DrawTexture(new Rect(0, 0, w, h), rtL, ScaleMode.ScaleToFit, false);
        GUI.DrawTexture(new Rect(w, 0, w, h), rtR, ScaleMode.ScaleToFit, false);

        if (style == null) style = new GUIStyle(GUI.skin.label) { fontSize = 18 };
        style.normal.textColor = Color.white;

        float share = method == 0 ? 0f : shareRatio;
        GUI.Label(new Rect(10, 10, 1100, 260),
            $"{status}\n" +
            $"{methodNames[method]}   비용 ×{costLoops}   {fps:0} fps\n" +
            $"공유 {share * 100f:F1}%  (75° 안 {coneRatio * 100f:F1}%, 앞면 대비)\n" +
            $"판정 {avgDecide:F3} ms   왼눈 {avgL:F3} ms   오른눈 {avgR:F3} ms\n" +
            $"GPU 합계 {avgDecide + avgL + avgR:F3} ± {sdTotal:F3} ms\n" +
            $"[1–6 방식  [ ] 비용  K 공유 지도  L 기록  T 자동 측정]", style);
    }

    void OnDestroy()
    {
        foreach (var it in items)
        {
            it.pos?.Release(); it.nrm?.Release(); it.flag?.Release(); it.color?.Release();
            if (it.mat) Destroy(it.mat);
        }
        counters?.Release();
        if (rtL) rtL.Release();
        if (rtR) rtR.Release();
        cmd?.Release();
        if (hideMainCameraScene && initialized && headCamera) headCamera.cullingMask = savedMask;
    }
}