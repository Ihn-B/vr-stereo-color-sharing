using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.XR;

// Rig(Main Camera의 부모)에 붙임. 바닥 기준 추적 + 시작 위치 맞추기 + 스틱 이동
// 왼손 X = 다음 시작 위치(선 시점 ↔ 앉은 시점), 왼손 스틱 = 이동 (에디터: R, WASD, Q/E 회전)
public class DemoRig : MonoBehaviour
{
    public Transform head;                     // Main Camera
    public Transform[] starts;                 // [ViewStanding, ViewSeated]
    public float floorY = -1.48f;              // Bistro 바닥 높이 (Unity 좌표)
    public float moveSpeed = 1.0f;

    int idx;
    InputAction recenter, move;

    void OnEnable()
    {
        recenter = new InputAction("recenter", binding: "<XRController>{LeftHand}/primaryButton");
        recenter.AddBinding("<Keyboard>/r");
        recenter.performed += _ => { idx = (idx + 1) % starts.Length; Recenter(idx); };
        move = new InputAction("move", InputActionType.Value, "<XRController>{LeftHand}/{Primary2DAxis}");
        move.AddCompositeBinding("2DVector")
            .With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s")
            .With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d");
        recenter.Enable(); move.Enable();
    }

    void OnDisable() { recenter?.Disable(); move?.Disable(); }

       IEnumerator Start()
    {
        // 바닥 기준 요청은 그대로 두되, 되든 안 되든 Recenter가 높이를 맞춤
        var subs = new List<XRInputSubsystem>();
        for (int i = 0; i < 60 && subs.Count == 0; i++) { SubsystemManager.GetSubsystems(subs); yield return null; }
        foreach (var s in subs) s.TrySetTrackingOriginMode(TrackingOriginModeFlags.Floor);

        // 머리 추적이 들어올 때까지 최대 3초 기다림
        float t0 = Time.time;
        while (Time.time - t0 < 3f && head.localPosition.sqrMagnitude < 1e-6f) yield return null;
        yield return new WaitForSeconds(0.3f);
        Recenter(0);
    }

    // 지금 머리 위치와 방향을 기준점(높이 포함)에 맞춤
    void Recenter(int k)
    {
        var a = starts[k];
        Vector3 hl = head.localPosition;
        float headYaw = head.localEulerAngles.y;
        Vector3 f = Vector3.ProjectOnPlane(a.forward, Vector3.up);
        float targetYaw = Quaternion.LookRotation(f).eulerAngles.y;
        transform.rotation = Quaternion.Euler(0f, targetYaw - headYaw, 0f);
        transform.position = a.position - transform.rotation * hl;   // 높이까지 기준점에 맞춤
    }
    
    void Update()
    {
        Vector2 v = move.ReadValue<Vector2>();
        if (v.sqrMagnitude > 0.02f)
        {
            Vector3 f = Vector3.ProjectOnPlane(head.forward, Vector3.up).normalized;
            Vector3 r = Vector3.ProjectOnPlane(head.right, Vector3.up).normalized;
            transform.position += (f * v.y + r * v.x) * moveSpeed * Time.deltaTime;
        }
        var kb = Keyboard.current;                              // 에디터용 회전
        if (kb != null)
        {
            if (kb.qKey.isPressed) transform.RotateAround(head.position, Vector3.up, -60f * Time.deltaTime);
            if (kb.eKey.isPressed) transform.RotateAround(head.position, Vector3.up,  60f * Time.deltaTime);
        }
    }
}