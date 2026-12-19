using UnityEngine;
using UnityEngine.InputSystem;

// 데모 조작: 오른손 A = 다음 방식, 오른손 B = 다음 표시 모드, 왼손 X = 재배치
// 에디터에서는 M / N / R 키
public class DemoControls : MonoBehaviour
{
    public StereoEyeGlobals globals;
    public Scene1Layout layout;
    public Transform head;                 // Main Camera
    public bool showLabel = true;

    InputAction nextMethod, nextMode, recenter;
    TextMesh label;

    static readonly string[] methodNames = { "1 per-eye (truth)", "2 share all", "3 distance rule", "4 proposed rule" };
    static readonly string[] modeNames   = { "color", "s map", "share map" };

    void OnEnable()
    {
        nextMethod = new InputAction("nextMethod", binding: "<XRController>{RightHand}/primaryButton");
        nextMethod.AddBinding("<Keyboard>/m");
        nextMode = new InputAction("nextMode", binding: "<XRController>{RightHand}/secondaryButton");
        nextMode.AddBinding("<Keyboard>/n");
        recenter = new InputAction("recenter", binding: "<XRController>{LeftHand}/primaryButton");
        recenter.AddBinding("<Keyboard>/r");

        nextMethod.performed += _ => { globals.method = (globals.method + 1) % 4; UpdateLabel(); };
        nextMode.performed   += _ => { layout.mode = (layout.mode + 1) % 3; UpdateLabel(); };
        recenter.performed   += _ => layout.Recenter();

        nextMethod.Enable(); nextMode.Enable(); recenter.Enable();

        if (showLabel && label == null) CreateLabel();
        UpdateLabel();
    }

    void OnDisable()
    {
        nextMethod?.Disable(); nextMode?.Disable(); recenter?.Disable();
    }

    void CreateLabel()
    {
        var go = new GameObject("DemoLabel");
        label = go.AddComponent<TextMesh>();
        label.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        go.GetComponent<MeshRenderer>().sharedMaterial = label.font.material;
        label.fontSize = 60;
        label.characterSize = 0.008f;
        label.anchor = TextAnchor.MiddleCenter;
        label.color = Color.white;
    }

    void UpdateLabel()
    {
        if (label) label.text = $"{methodNames[globals.method]}  |  {modeNames[layout.mode]}";
    }

    void LateUpdate()
    {
        if (!label || !head) return;
        // 시야 아래쪽 1 m 앞에 떠 있게
        Vector3 p = head.position + head.forward * 1.0f - head.up * 0.4f;
        label.transform.SetPositionAndRotation(p, Quaternion.LookRotation(p - head.position, head.up));
    }
}