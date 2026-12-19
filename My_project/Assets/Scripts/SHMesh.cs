using UnityEngine;
using UnityEngine.Rendering;

// .bytes 형식: [V, F] → 위치(V*3) → 법선(V*3) → 삼각형(F*3) → SH(V*16*3) → s(V)
[RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
public class SHMesh : MonoBehaviour
{
    public TextAsset data;                 // bob_matte.bytes 등
    public Shader shader;                  // BinoSH/SHVertexColor
    [Range(0, 3)] public int mode = 0;     // 0: SH 색(①), 1: s 지도, 2: ④ 공유 여부, 3 : ③·④ 비교
    public float sMaxForMap = 0.6f;        // mode 1에서 빨강이 되는 s 값

    GraphicsBuffer shBuf, sBuf;
    public GraphicsBuffer SHBuffer => shBuf;   // StereoBench가 같은 버퍼를 씀
    public GraphicsBuffer SBuffer  => sBuf;
    Material mat;
    public Vector3[] PosOS { get; private set; }
    public Vector3[] NrmOS { get; private set; }
    public float[]   S     { get; private set; }

    void Awake()
    {
        if (data == null || shader == null)
        {
            Debug.LogError($"{name}: Data 또는 Shader가 비어 있음", this);
            enabled = false;
            return;
        }

        byte[] b = data.bytes;
        int V = System.BitConverter.ToInt32(b, 0);
        int F = System.BitConverter.ToInt32(b, 4);
        int off = 8;

        var fl = new float[V * 3];
        var pos = new Vector3[V];
        var nrm = new Vector3[V];
        System.Buffer.BlockCopy(b, off, fl, 0, V * 12); off += V * 12;
        for (int i = 0; i < V; i++) pos[i] = new Vector3(fl[3 * i], fl[3 * i + 1], fl[3 * i + 2]);
        System.Buffer.BlockCopy(b, off, fl, 0, V * 12); off += V * 12;
        for (int i = 0; i < V; i++) nrm[i] = new Vector3(fl[3 * i], fl[3 * i + 1], fl[3 * i + 2]);

        var tri = new int[F * 3];
        System.Buffer.BlockCopy(b, off, tri, 0, F * 12); off += F * 12;
        var sh = new float[V * 48];
        System.Buffer.BlockCopy(b, off, sh, 0, V * 48 * 4); off += V * 48 * 4;
        var s = new float[V];
        System.Buffer.BlockCopy(b, off, s, 0, V * 4); off += V * 4;

        if (off != b.Length)
            Debug.LogError($"{name}: 파일 크기가 맞지 않음 (읽음 {off}, 전체 {b.Length})");
        PosOS = pos; NrmOS = nrm; S = s;
        
        // 꼭짓점 순서를 그대로 유지해야 SV_VertexID로 SH를 찾을 수 있음
        var mesh = new Mesh { indexFormat = IndexFormat.UInt32, name = data.name };
        mesh.vertices = pos;
        mesh.normals = nrm;
        mesh.triangles = tri;
        mesh.RecalculateBounds();
        GetComponent<MeshFilter>().sharedMesh = mesh;

        shBuf = new GraphicsBuffer(GraphicsBuffer.Target.Structured, V * 16, 12); // float3 × 16
        shBuf.SetData(sh);
        sBuf = new GraphicsBuffer(GraphicsBuffer.Target.Structured, V, 4);
        sBuf.SetData(s);

        mat = new Material(shader);
        mat.SetBuffer("_SH", shBuf);
        mat.SetBuffer("_S", sBuf);
        GetComponent<MeshRenderer>().sharedMaterial = mat;

        Debug.Log($"{name}: V={V}, F={F}, s max={Mathf.Max(s):F3}");
    }

    void Update()
    {
        if (mat == null) return;
        mat.SetFloat("_Mode", mode);
        mat.SetFloat("_SMax", sMaxForMap);
    }

    void OnDestroy()
    {
        shBuf?.Release();
        sBuf?.Release();
        if (mat) Destroy(mat);
    }
}