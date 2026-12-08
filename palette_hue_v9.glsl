// palette_shift: GLSL TOP pixel shader for design 2 (v8).
// 0 = dark, cool (negative valence), 0.5 = original, 1 = light, warm (positive valence).
// v8 follows the literature decisions (notes/conditionA_literature.md):
//   valence -> mainly LIGHTNESS (Ibanez 2013, Wilms & Oberfeld 2018, Palmer 2013),
//   hue: full v7 colours kept (artist choice; hue lives only in the rainbow edges, core stays white),
//   saturation kept STABLE (saturation itself raises arousal).
// Changes from v7 are marked "v8". v8.1: hueAmt 1.0; bright side uses a gamma lift (no white blowout).

uniform float uPalette;

vec3 rgb2hsv(vec3 c)
{
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    float e = 1.0e-10;
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}

vec3 hsv2rgb(vec3 c)
{
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

out vec4 fragColor;

void main()
{
    vec4 col = texture(sTD2DInputs[0], vUV.st);
    vec3 rgb = max(col.rgb, 0.0);
    vec3 hsv = rgb2hsv(rgb);

    float pal = clamp(uPalette, 0.0, 1.0);
    float k = abs(pal - 0.5) * 2.0;
    bool cold = pal < 0.5;

    // ---- artist settings (cold : warm) ----
    float target    = cold ? 0.57 : 0.06;   // hue of each side (cold: up = violet; warm: up = gold)
    float squeeze   = cold ? 0.88 : 0.90;   // 1 = one single hue, lower = more variety
    float satBoost  = 0.0;                  // v8: saturation kept stable (was 0.30 : 0.60)
    float whiteTint = 0.0;                  // 0 = white stays pure white, 1 = strong tint (David: 0 for now)
    vec3  tintCol   = cold ? vec3(0.80, 0.90, 1.00) : vec3(1.00, 0.82, 0.62);
    float hueAmt    = 1.0;                  // v8.1: share of the v7 hue shift kept (0 = none, 1 = full v7)
    float light     = cold ? 0.45 : 0.30;   // v8: how much darker (cold) / lighter (warm) at the extreme
    // ----------------------------------------
    float cut = cold ? 0.30 : 0.57;

    float r = fract(hsv.x - cut);
    float t = fract(target - cut);
    float hueFull = fract(target + (r - t) * (1.0 - squeeze));
    float satFull = min(1.0, hsv.y * (1.0 + satBoost));
    vec3 full = hsv2rgb(vec3(hueFull, satFull, hsv.z));

    float kh = smoothstep(0.1, 0.8, k);    // halo hue grows faster where the controllers work
    vec3 outc = mix(rgb, full, kh * hueAmt);                          // v8: hue shift (scaled by hueAmt)
    outc *= 1.0 - (1.0 - tintCol) * k * whiteTint;
    // v8.1: valence -> lightness. Black stays black on both sides.
    if (cold) outc *= 1.0 - light * kh;                               // darker
    else      outc = pow(outc, vec3(1.0 / (1.0 + light * kh)));       // lighter mid-tones, whites don't blow out
    col.rgb = outc;
    fragColor = TDOutputSwizzle(col);
}
