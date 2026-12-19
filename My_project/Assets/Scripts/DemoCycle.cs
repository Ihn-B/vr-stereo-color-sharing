using UnityEngine;
using UnityEngine.InputSystem;

// 데모: 오른손 트리거 = 다음 상태, 왼손 트리거 = 이전 상태 (에디터: Space / Backspace)
// 1 ①  2 ②  3 ③  4 ④  5 ③·④ 공유 지도. 시야 아래에 지금 위치의 공유 비율을 표시
public class DemoCycle : MonoBehaviour
{
    public StereoEyeGlobals globals;
    public Transform head;                     // Main Camera
    public SHMesh[] targets;                   // 비우면 장면의 SHMesh 전부
    public float rStar = 6.15f;                // ③의 기준 거리 = r* 최대
    public int verticesPerFrame = 40000;

    struct State { public int method, mode; public string name; }
    static readonly State[] states =
    {
        new State { method = 0, mode = 0, name = "1  Per-eye (ground truth)" },
        new State { method = 1, mode = 0, name = "2  Share all" },
        new State { method = 2, mode = 0, name = "3  Distance rule" },
        new State { method = 3, mode = 0, name = "4  Proposed rule" },
        new State { method = 3, mode = 3, name = "5  Share map" },
    };

    int cur;
    InputAction next, prev;
    TextMesh label;
    public bool showHelp = true;
    TextMesh help;
    InputAction helpToggle;
    Vector3[] wp, wn; float[] ws;
    int cursor, front, shP, shD;
    float ratioP, ratioD;
    public bool showFps = true;
    float fpsTime; int fpsFrames; float fps, frameMs;

    void OnEnable()
    {
        next = new InputAction("next", binding: "<XRController>{RightHand}/{TriggerButton}");
        next.AddBinding("<Keyboard>/space");
        prev = new InputAction("prev", binding: "<XRController>{LeftHand}/{TriggerButton}");
        prev.AddBinding("<Keyboard>/backspace");
        next.performed += _ => Step(+1);
        prev.performed += _ => Step(-1);
        next.Enable(); prev.Enable();
        helpToggle = new InputAction("help", InputActionType.Button);
        helpToggle.AddBinding("<XRController>{RightHand}/{Primary2DAxisClick}");   // 오른손 스틱 누르기
        helpToggle.AddBinding("<Keyboard>/h");
        helpToggle.performed += _ => { showHelp = !showHelp; if (help) help.gameObject.SetActive(showHelp); };
        helpToggle.Enable();
        var fpsToggle = new InputAction("fps", InputActionType.Button);
        fpsToggle.AddBinding("<XRController>{LeftHand}/{Primary2DAxisClick}");
        fpsToggle.AddBinding("<Keyboard>/f");
        fpsToggle.performed += _ => { showFps = !showFps; UpdateLabel(); };
        fpsToggle.Enable();
    }

    void OnDisable() { next?.Disable(); prev?.Disable(); helpToggle?.Disable(); }
    
    void Start()
    {
        if (targets == null || targets.Length == 0)
            targets = FindObjectsByType<SHMesh>(FindObjectsSortMode.None);
        RebuildPositions();
        CreateLabel();
        CreateHelp();
        Apply();
    }

    // 꼭짓점의 월드 위치를 다시 구한다. 장면 1처럼 배치가 나중에 옮겨지면 다시 불러야 한다.
    public void RebuildPositions()
    {
        if (targets == null) return;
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
        cursor = front = shP = shD = 0;
    }

    void Step(int d) { cur = (cur + d + states.Length) % states.Length; Apply(); }

    void Apply()
    {
        var s = states[cur];
        globals.method = s.method;
        globals.rStar = rStar;
        foreach (var t in targets) t.mode = s.mode;
        UpdateLabel();
    }

    void Update()
    {
        // fps: 0.5초 평균 (공유 비율 계산과 별개로 매 프레임 센다)
        fpsTime += Time.unscaledDeltaTime;
        fpsFrames++;
        if (fpsTime >= 0.5f)
        {
            fps = fpsFrames / fpsTime;
            frameMs = 1000f * fpsTime / fpsFrames;
            fpsTime = 0f; fpsFrames = 0;
            UpdateLabel();
        }

        if (wp == null || wp.Length == 0 || head == null) return;
        Vector3 eye = head.position;
        float ipd = Shader.GetGlobalFloat("_IPD"); if (ipd <= 0f) ipd = 0.063f;
        float cosMax = Mathf.Cos(globals.shareMaxDeg * Mathf.Deg2Rad);
        int end = Mathf.Min(cursor + verticesPerFrame, wp.Length);
        for (int i = cursor; i < end; i++)
        {
            Vector3 toEye = eye - wp[i];
            float r = toEye.magnitude;
            float c = Vector3.Dot(wn[i], toEye) / r;
            if (c <= 0f) continue;
            front++;
            if (c > cosMax)
            {
                if (ws[i] * ipd / (2f * r) < globals.tau) shP++;
                if (r > rStar) shD++;
            }
        }
        cursor = end;
        if (cursor >= wp.Length)
        {
            ratioP = (float)shP / Mathf.Max(front, 1);
            ratioD = (float)shD / Mathf.Max(front, 1);
            cursor = front = shP = shD = 0;
            UpdateLabel();
        }
    }

    void CreateLabel()
    {
        var go = new GameObject("DemoLabel");
        label = go.AddComponent<TextMesh>();
        label.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        go.GetComponent<MeshRenderer>().sharedMaterial = label.font.material;
        label.fontSize = 60;
        label.characterSize = 0.007f;
        label.anchor = TextAnchor.MiddleCenter;
        label.alignment = TextAlignment.Center;
        label.color = Color.white;
    }

    void CreateHelp()
    {
        var go = new GameObject("DemoHelp");
        help = go.AddComponent<TextMesh>();
        help.font = label.font;
        help.fontSize = 60;
        help.characterSize = 0.0042f;
        help.anchor = TextAnchor.UpperLeft;
        help.alignment = TextAlignment.Left;
        help.color = new Color(1f, 1f, 1f, 0.8f);
        help.text =
            "R trigger / A : next view\n" +
            "L trigger / B : previous view\n" +
            "X : seated <-> standing\n" +
            "Y : switch scene\n" +
            "R stick press : hide help";
        go.GetComponent<MeshRenderer>().sharedMaterial = label.GetComponent<MeshRenderer>().sharedMaterial;
        go.SetActive(showHelp);
    }

    void UpdateLabel()
    {
        if (!label) return;
        string fpsText = !showFps ? "" : fps > 0f ? $"   |   {fps:0} fps  {frameMs:0.0} ms" : "   |   -- fps";
        string t = $"{states[cur].name}{fpsText}\nshared   proposed {ratioP:P0}   |   distance {ratioD:P0}";
        if (states[cur].mode == 3)
            t += "\nblue both   green proposed only   red neither   yellow >75deg";
        label.text = t;
    }

    void LateUpdate()
    {
        if (!label || !head) return;
        Vector3 p = head.position + head.forward * 1.0f - head.up * 0.45f;
        label.transform.SetPositionAndRotation(p, Quaternion.LookRotation(p - head.position, head.up));
        if (help && help.gameObject.activeSelf)
        {
            Vector3 hp = head.position + head.forward * 0.8f - head.right * 0.40f + head.up * 0.22f;   // 왼쪽 위
            help.transform.SetPositionAndRotation(hp, Quaternion.LookRotation(hp - head.position, head.up));
        }
    }
}