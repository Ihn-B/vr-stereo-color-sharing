using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

// 왼손 Y = 다음 장면 (에디터: Tab). 두 장면에 모두 하나씩 둠
public class SceneSwitcher : MonoBehaviour
{
    public string[] scenes = { "Scene2_Bistro", "Scene1_Bob" };
    InputAction next;

    void OnEnable()
    {
        next = new InputAction("scene", binding: "<XRController>{LeftHand}/secondaryButton");
        next.AddBinding("<Keyboard>/tab");
        next.performed += _ => Go();
        next.Enable();
    }

    void OnDisable() { next?.Disable(); next?.Dispose(); }

    void Go()
    {
        int i = System.Array.IndexOf(scenes, SceneManager.GetActiveScene().name);
        SceneManager.LoadScene(scenes[(i + 1) % scenes.Length]);
    }
}