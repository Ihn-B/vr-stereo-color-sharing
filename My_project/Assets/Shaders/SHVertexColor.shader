Shader "My_project/SHVertexColor"
{
    Properties
    {
        _Mode ("Mode", Float) = 0
        _SMax ("s max for map", Float) = 0.6
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        Pass
        {
            Name "SHUnlit"
            Tags { "LightMode"="UniversalForward" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma target 4.5
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            StructuredBuffer<float3> _SH;   // 꼭짓점마다 16개 (RGB)
            StructuredBuffer<float>  _S;

            CBUFFER_START(UnityPerMaterial)
                float _Mode;
                float _SMax;
            CBUFFER_END

            // StereoEyeGlobals.cs가 넣는 전역값
            float3 _EyeCenterWS;
            float  _IPD;
            float  _Tau;
            float  _ShareMaxCos;
            float  _Method;         // 0: 눈마다, 1: 모두 공유, 2: 거리, 3:제안 규칙 
            float  _RStar;          // 2번 Method의 기준 거리

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS   : NORMAL;
                uint   vid        : SV_VertexID;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 color      : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            // 3차 SH (3DGS와 같은 상수·부호, +0.5 없음). d = 눈 → 점 방향 (물체 좌표)
            float3 EvalSH(uint vid, float3 d)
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

            Varyings vert(Attributes v)
            {
                Varyings o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);

                float3 posWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(posWS);

                // 공유 판정 (두 눈의 가운데 기준)
                float3 nWS   = normalize(TransformObjectToWorldNormal(v.normalOS));
                float  r     = distance(posWS, _EyeCenterWS);
                float3 toEye = (_EyeCenterWS - posWS) / max(r, 1e-6);
                bool   front = dot(nWS, toEye) > _ShareMaxCos;          // 75° 이내
                int    m     = (int)(_Method + 0.5);
                bool   ruleOK = (m == 1) ? true
                              : (m == 2) ? (r > _RStar)
                              : (m == 3) ? (_S[v.vid] * _IPD / (2 * r) < _Tau)
                              : false;
                bool   share = (m == 1) ? true : (front && ruleOK);    // ②는 각도 조건 없이 전부

                if (_Mode < 0.5)
                {
                    // 공유하면 가운데 방향, 아니면 자기 눈 방향으로 SH 계산
                    float3 eye = share ? _EyeCenterWS : GetCameraPositionWS();
                    float3 dOS = TransformWorldToObjectDir(normalize(posWS - eye), true);
                    o.color = EvalSH(v.vid, dOS);
                }
                else if (_Mode < 1.5)
                {
                    // s 지도: 파랑(0) → 빨강(_SMax 이상)
                    float t = saturate(_S[v.vid] / _SMax);
                    o.color = lerp(float3(0, 0.2, 1), float3(1, 0.1, 0), t);
                }
                else if (_Mode < 2.5)
                {
                    // 공유 여부: 초록 = 공유, 빨강 = 규칙 때문에 눈마다, 노랑 = 75° 조건 때문에 눈마다
                    o.color = share          ? float3(0.1, 0.9, 0.2)
                            : (m >= 2 && ruleOK && !front) ? float3(1.0, 0.85, 0.1)
                            : float3(0.9, 0.1, 0.1);
                }
                else {
                    // ③과 ④ 비교: 파랑 = 둘 다 공유, 초록 = ④만, 빨강 = 둘 다 눈마다, 노랑 = 75° 밖
                    // 보라 = ③만 공유. r*를 r* 최대로 두면 나오면 안 됨 (설정 확인용)
                    bool byDist = r > _RStar;
                    bool byProp = _S[v.vid] * _IPD / (2 * r) < _Tau;
                    o.color = (!front && (byDist || byProp)) ? float3(0.631, 0.631, 0.631)   // 75° 밖: 밝은 회색
                            : (!front)            ? float3(0.074, 0.074, 0.074)              // 둘 다 안 함: 진회색
                            : (byDist && byProp)  ? float3(0.019, 0.205, 0.745)              // 둘 다 공유: ③ 파랑
                            : byProp              ? float3(0.905, 0.168, 0.030)              // ④만 공유: ④ 주황
                            : byDist              ? float3(0.144, 0.072, 0.761)              // ③만: 보라 (나오면 안 됨)
                            : float3(0.074, 0.074, 0.074);                                   // 둘 다 안 함
                }
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                return half4(i.color, 1);
            }
            ENDHLSL
        }
    }
}