using UnityEngine;
using UnityEngine.Rendering;

// 두 눈의 가운데 위치와 IPD를 매 프레임 렌더링 직전에 셰이더 전역값으로 넘김
public class StereoEyeGlobals : MonoBehaviour
{
    public Camera cam;
    public float tau = 1f / 255f;
    public float shareMaxDeg = 75f;
    public float fallbackIPD = 0.063f;     // 에디터(모노)에서 쓸 값
    public bool logIPD = true;

    [Header("공유 방식")]
    [Range(0, 3)] public int method = 0;   // 0: 눈마다, 1: 모두 공유, 2: 거리 기준, 3: 제안한 규칙
    public float rStar = 4.73f;            // 2번 method 기준 거리 (강한 광택의 r* max)

    float nextLog;

    void OnEnable()  { RenderPipelineManager.beginCameraRendering += OnBegin; }
    void OnDisable() { RenderPipelineManager.beginCameraRendering -= OnBegin; }

    void OnBegin(ScriptableRenderContext ctx, Camera c)
    {
        if (c != cam) return;
        Vector3 center; float ipd;
        if (c.stereoEnabled)
        {
            Vector3 l = c.GetStereoViewMatrix(Camera.StereoscopicEye.Left).inverse.GetColumn(3);
            Vector3 r = c.GetStereoViewMatrix(Camera.StereoscopicEye.Right).inverse.GetColumn(3);
            center = 0.5f * (l + r);
            ipd = Vector3.Distance(l, r);
        }
        else
        {
            center = c.transform.position;
            ipd = fallbackIPD;
        }
        Shader.SetGlobalVector("_EyeCenterWS", center);
        Shader.SetGlobalFloat("_IPD", ipd);
        Shader.SetGlobalFloat("_Tau", tau);
        Shader.SetGlobalFloat("_ShareMaxCos", Mathf.Cos(shareMaxDeg * Mathf.Deg2Rad));
        Shader.SetGlobalFloat("_Method", method);
        Shader.SetGlobalFloat("_RStar", rStar);

        if (logIPD && Time.time > nextLog)
        {
            Debug.Log($"stereo {c.stereoEnabled}, IPD {ipd * 1000f:F1} mm");
            nextLog = Time.time + 5f;
        }
    }
}