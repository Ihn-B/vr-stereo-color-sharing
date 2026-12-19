#ifndef SH_COMMON_INCLUDED
#define SH_COMMON_INCLUDED

// SHMesh가 물체마다 넣는 버퍼와 같은 이름 (꼭짓점마다 16개, RGB)
StructuredBuffer<float3> _SH;

// SHVertexColor.shader의 EvalSH와 같은 상수·부호·saturate
// d = 눈 → 점 방향 (물체 좌표)
float3 EvalSH3(uint vid, float3 d)
{
    uint b = vid * 16;
    float x = d.x, y = d.y, z = d.z;
    float xx = x * x, yy = y * y, zz = z * z;
    float3 c = 0.28209479177387814 * _SH[b + 0];
    c += -0.4886025119029199 * y * _SH[b + 1]
       +  0.4886025119029199 * z * _SH[b + 2]
       -  0.4886025119029199 * x * _SH[b + 3];
    c +=  1.0925484305920792 * x * y * _SH[b + 4]
       -  1.0925484305920792 * y * z * _SH[b + 5]
       +  0.31539156525252005 * (2 * zz - xx - yy) * _SH[b + 6]
       -  1.0925484305920792 * x * z * _SH[b + 7]
       +  0.5462742152960396 * (xx - yy) * _SH[b + 8];
    c += -0.5900435899266435 * y * (3 * xx - yy) * _SH[b + 9]
       +  2.890611442640554 * x * y * z * _SH[b + 10]
       -  0.4570457994644658 * y * (4 * zz - xx - yy) * _SH[b + 11]
       +  0.3731763325901154 * z * (2 * zz - 3 * xx - 3 * yy) * _SH[b + 12]
       -  0.4570457994644658 * x * (4 * zz - xx - yy) * _SH[b + 13]
       +  1.445305721320277 * z * (xx - yy) * _SH[b + 14]
       -  0.5900435899266435 * x * (xx - 3 * yy) * _SH[b + 15];
    return saturate(c);
}

// 선형 값 → sRGB 화면 값 (프로젝트가 Linear 색 공간이므로 측정 지표와 같은 공간)
float3 ToDisplay(float3 lin)
{
    lin = saturate(lin);
    return lin <= 0.0031308 ? lin * 12.92
                            : 1.055 * pow(lin, 1.0 / 2.4) - 0.055;
}

// 셰이딩 비용 조절: 1 = 원래 비용(SH 1번), K = K번 평가해 평균
int _CostLoops;

float3 ShadeCost(uint vid, float3 d)
{
    int K = max(_CostLoops, 1);
    float3 c = 0;
    for (int k = 0; k < K; k++)
        c += EvalSH3(vid, normalize(d + (float)k * 1e-7));  // 반복이 최적화로 사라지지 않게
    return c / K;
}

#endif