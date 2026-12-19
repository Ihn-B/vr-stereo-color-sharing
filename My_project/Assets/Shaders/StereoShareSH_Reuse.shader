Shader "VR/StereoShareSH_Reuse"
{
    // Properties 없음: StereoBench가 전역 값과 물체별 머티리얼로 넣음
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }

        Pass
        {
            Name "SHReuse"
            ZWrite On
            ZTest LEqual
            Cull Off    // 직접 만든 뷰 행렬에서 앞뒤 판정이 뒤집혀도 보이게 (꼭짓점 비용은 같음)

            HLSLPROGRAM
            #pragma vertex   vert
            #pragma fragment frag
            #pragma target   4.5

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "SHCommon.hlsl"

            StructuredBuffer<uint>   _SharedFlag;
            StructuredBuffer<float3> _SharedColor;

            float3 _CurrentEyePos;   // 지금 그리는 눈
            int    _UseReuse;        // 0 = ① 기준선 (플래그도 읽지 않음)
            float  _DebugShared;

            struct Attributes
            {
                float4 positionOS : POSITION;
                uint   vid        : SV_VertexID;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 color      : TEXCOORD0;
                nointerpolation float isshared : TEXCOORD1;
            };

            Varyings vert(Attributes v)
            {
                Varyings o;
                float3 posWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(posWS);   // 투영은 눈마다
                o.isshared = 0;

                if (_UseReuse != 0 && _SharedFlag[v.vid] != 0)
                {
                    o.color  = _SharedColor[v.vid];             // 공유: 읽기만
                    o.isshared = 1;
                }
                else
                {
                    // SHVertexColor와 같은 규약: 눈 → 점, 물체 좌표
                    float3 dOS = TransformWorldToObjectDir(normalize(posWS - _CurrentEyePos), true);
                    o.color = ShadeCost(v.vid, dOS);
                }
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                if (_DebugShared > 0.5)
                    return i.isshared > 0.5 ? half4(0.1, 0.9, 0.2, 1)   // 공유: 초록
                                          : half4(0.9, 0.1, 0.1, 1);  // 눈마다: 빨강
                return half4(i.color, 1);
            }
            ENDHLSL
        }
    }
}