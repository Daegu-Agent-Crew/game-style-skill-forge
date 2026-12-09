// Animal Crossing: New Horizons — Isabelle cel-shading tokens
// Generated from measured reference frames. Feed these into your own shader.

const vec3 SKIN_LIT          = vec3(0.9961, 0.7765, 0.1137);
const vec3 SKIN_SHADOW       = vec3(1.0000, 0.2784, 0.3843);
const vec3 HAIR              = vec3(1.0000, 0.9137, 0.1490);
const vec3 OUTFIT_PRIMARY    = vec3(0.9608, 0.9490, 0.7922);
const vec3 OUTFIT_SECONDARY  = vec3(1.0000, 0.9961, 0.5529);
const vec3 TRIM_ACCENT       = vec3(1.0000, 0.8863, 0.1451);
const vec3 EYE_ACCENT        = vec3(0.5725, 0.1725, 0.2275);
const vec3 OUTLINE_COLOR     = vec3(0.2471, 0.2157, 0.1961);
const vec3 RIM_COLOR         = vec3(0.9529, 0.9412, 0.9059);

const float CEL_BANDS        = 2.0;   // measured steps
const float SHADOW_LIFT      = 0.71; // shadow L* / lit L*
const float RIM_STRENGTH     = 1.00;
const float OUTLINE_WIDTH    = 0.0139; // fraction of figure width

// Stepped ramp: t = dot(N, L) remapped, then quantised to CEL_BANDS steps.
vec3 celShade(vec3 base, vec3 shadowTint, float ndl, float bands) {
    float t = ndl * 0.5 + 0.5;
    float q = floor(t * bands) / max(bands - 1.0, 1.0);
    vec3 shadow = mix(base, shadowTint, 0.55) * 0.82;
    return mix(shadow, base, clamp(q, 0.0, 1.0));
}

// Rim: thin, only on the side that turns away from camera.
float rimTerm(vec3 N, vec3 V, vec3 rimDir) {
    float fres = pow(1.0 - max(dot(N, V), 0.0), 2.0);
    return fres * smoothstep(0.0, 0.45, dot(N, normalize(rimDir))) * RIM_STRENGTH;
}
