using UnityEngine;

// 0.5초마다 평균 fps와 프레임 간격(ms)을 갱신한다.
// 다른 스크립트에서 FpsMeter.Fps, FpsMeter.FrameMs로 읽는다.
public class FpsMeter : MonoBehaviour
{
    public static float Fps { get; private set; }
    public static float FrameMs { get; private set; }

    [SerializeField] float window = 0.5f;
    float elapsed;
    int frames;

    void Update()
    {
        elapsed += Time.unscaledDeltaTime;
        frames++;
        if (elapsed >= window)
        {
            Fps = frames / elapsed;
            FrameMs = 1000f * elapsed / frames;
            elapsed = 0f;
            frames = 0;
        }
    }
}