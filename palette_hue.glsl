// palette_shift: GLSL TOP pixel shader for design 2 (v7).
// 0 = cold (blue) rainbow, 0.5 = original, 1 = warm (orange/gold) rainbow.
// Cross-fades to a cold/warm version, so no green/magenta in between.
// whiteTint also tints the white light slightly (icy / candle-like).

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
    float satBoost  = cold ? 0.30 : 0.60;   // how vivid the colours get
    float whiteTint = 0.0;                  // 0 = white stays pure white, 1 = strong tint (David: 0 for now)
    vec3  tintCol   = cold ? vec3(0.80, 0.90, 1.00) : vec3(1.00, 0.82, 0.62);
    // ----------------------------------------
    float cut = cold ? 0.30 : 0.57;

    float r = fract(hsv.x - cut);
    float t = fract(target - cut);
    float hueFull = fract(target + (r - t) * (1.0 - squeeze));
    float satFull = min(1.0, hsv.y * (1.0 + satBoost));
    vec3 full = hsv2rgb(vec3(hueFull, satFull, hsv.z));

    vec3 outc = mix(rgb, full, k);
    outc *= 1.0 - (1.0 - tintCol) * k * whiteTint;
    col.rgb = outc;
    fragColor = TDOutputSwizzle(col);
}
