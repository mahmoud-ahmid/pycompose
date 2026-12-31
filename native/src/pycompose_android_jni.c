#include <stdint.h>

typedef struct {
    int32_t type;
    int32_t id;
    float x;
    float y;
    float dx;
    float dy;
} pc_event_t;

#ifdef __ANDROID__
#include <jni.h>
#include <android/native_window.h>
#include <android/native_window_jni.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <math.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>

#define TOUCH_QUEUE_CAP 256
#define CIRCLE_SEGS     32
#define ROUND_SEGS      8
#define SHADOW_SIZE     1024
#define DEG2RAD         0.017453292519943295f

enum {
    ROUND_PTS = (ROUND_SEGS + 1) * 4,
    MESH_STRIDE_FLOATS = 8 /* px,py,pz, nx,ny,nz, u,v */
};

static pthread_mutex_t g_win_lock = PTHREAD_MUTEX_INITIALIZER;
static ANativeWindow*  g_native_window = NULL;
static int             g_surface_w = 0;
static int             g_surface_h = 0;

/* Persistent EGL state */
static EGLDisplay g_display  = EGL_NO_DISPLAY;
static EGLSurface g_egl_surf = EGL_NO_SURFACE;
static EGLContext g_egl_ctx  = EGL_NO_CONTEXT;
static int        g_gl_ready = 0;

/* 2D Solid Shader */
static GLuint g_prog    = 0;
static GLint  g_u_res   = -1;
static GLint  g_u_color = -1;
static GLint  g_a_pos   = -1;

/* 2D Textured Sprite Shader */
static GLuint g_tex_prog   = 0;
static GLint  g_tex_u_res  = -1;
static GLint  g_tex_u_samp = -1;
static GLint  g_tex_u_tint = -1;
static GLint  g_tex_a_pos  = -1;
static GLint  g_tex_a_uv   = -1;

/* Atmospheric Skybox Shader */
static GLuint g_sky_prog    = 0;
static GLint  g_sky_a_pos   = -1;
static GLint  g_sky_u_fwd   = -1;
static GLint  g_sky_u_right = -1;
static GLint  g_sky_u_up    = -1;
static GLint  g_sky_u_tan   = -1;
static GLint  g_sky_u_asp   = -1;
static GLint  g_sky_u_sun   = -1;
static GLint  g_sky_u_time  = -1;
static GLint  g_sky_u_fog   = -1;

/* Shadow Depth Pass Shader (RGBA8 packed depth — universal on ES 2.0) */
static GLuint g_shd_prog    = 0;
static GLint  g_shd_u_mvp   = -1;
static GLint  g_shd_a_pos   = -1;
static GLuint g_shadow_fbo  = 0;
static GLuint g_shadow_tex  = 0;
static GLuint g_shadow_rb   = 0;
static int    g_shadow_pass = 0;
static int    g_has_shadow  = 0;
static float  g_light_vp[16];

/* 3D Box Lit Shader (with shadows + fog) */
static GLuint g_3d_prog        = 0;
static GLint  g_3d_u_mvp       = -1;
static GLint  g_3d_u_model     = -1;
static GLint  g_3d_u_light_vp  = -1;
static GLint  g_3d_u_color     = -1;
static GLint  g_3d_u_cam       = -1;
static GLint  g_3d_u_sun       = -1;
static GLint  g_3d_u_fog_col   = -1;
static GLint  g_3d_u_fog_rng   = -1;
static GLint  g_3d_u_use_shd   = -1;
static GLint  g_3d_u_shd_tex   = -1;
static GLint  g_3d_a_pos       = -1;
static GLint  g_3d_a_norm      = -1;

/* 3D Textured Smooth Mesh Shader (VBO + Normal Map + Shadows + Sun/Hemi/Spec + Fog) */
static GLuint g_mesh_prog      = 0;
static GLint  g_mesh_u_mvp     = -1;
static GLint  g_mesh_u_model   = -1;
static GLint  g_mesh_u_light_vp= -1;
static GLint  g_mesh_u_color   = -1;
static GLint  g_mesh_u_cam     = -1;
static GLint  g_mesh_u_sun     = -1;
static GLint  g_mesh_u_use_tex = -1;
static GLint  g_mesh_u_tex     = -1;
static GLint  g_mesh_u_use_nrm = -1;
static GLint  g_mesh_u_nrm     = -1;
static GLint  g_mesh_u_use_shd = -1;
static GLint  g_mesh_u_shd_tex = -1;
static GLint  g_mesh_u_fog_col = -1;
static GLint  g_mesh_u_fog_rng = -1;
static GLint  g_mesh_a_pos     = -1;
static GLint  g_mesh_a_norm    = -1;
static GLint  g_mesh_a_uv      = -1;

static float  g_vp_mat[16];
static float  g_cam_pos[3]   = { 0.0f, 3.0f, 6.0f };
static float  g_cam_fwd[3]   = { 0.0f, 0.0f, 1.0f };
static float  g_cam_right[3] = { -1.0f, 0.0f, 0.0f };
static float  g_cam_up[3]    = { 0.0f, 1.0f, 0.0f };
static float  g_cam_tan      = 0.577f;
static float  g_cam_aspect   = 1.77f;
static float  g_sun_dir[3]   = { 0.45f, 0.78f, 0.43f };
static float  g_fog_color[3] = { 0.64f, 0.76f, 0.84f };
static float  g_fog_start    = 0.0f;
static float  g_fog_end      = 0.0f;

static pthread_mutex_t g_ev_lock = PTHREAD_MUTEX_INITIALIZER;
static pc_event_t      g_ev_q[TOUCH_QUEUE_CAP];
static int             g_ev_head = 0;
static int             g_ev_tail = 0;

/* --- Shaders --- */
static const char* VERT_2D =
    "attribute vec2 aPos;\n"
    "uniform vec2 uRes;\n"
    "void main() {\n"
    "  vec2 zeroToOne = aPos / max(uRes, vec2(1.0));\n"
    "  vec2 clip = zeroToOne * 2.0 - 1.0;\n"
    "  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);\n"
    "}\n";

static const char* FRAG_2D =
    "precision mediump float;\n"
    "uniform vec4 uColor;\n"
    "void main() { gl_FragColor = uColor; }\n";

static const char* VERT_TEX =
    "attribute vec2 aPos;\n"
    "attribute vec2 aUV;\n"
    "uniform vec2 uRes;\n"
    "varying vec2 vUV;\n"
    "void main() {\n"
    "  vec2 zeroToOne = aPos / max(uRes, vec2(1.0));\n"
    "  vec2 clip = zeroToOne * 2.0 - 1.0;\n"
    "  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);\n"
    "  vUV = aUV;\n"
    "}\n";

static const char* FRAG_TEX =
    "precision mediump float;\n"
    "uniform sampler2D uTex;\n"
    "uniform vec4 uTint;\n"
    "varying vec2 vUV;\n"
    "void main() { gl_FragColor = texture2D(uTex, vUV) * uTint; }\n";

static const char* VERT_SKY =
    "attribute vec2 aPos;\n"
    "varying vec2 vNDC;\n"
    "void main() {\n"
    "  vNDC = aPos;\n"
    "  gl_Position = vec4(aPos, 0.999, 1.0);\n"
    "}\n";

static const char* FRAG_SKY =
    "precision mediump float;\n"
    "varying vec2 vNDC;\n"
    "uniform vec3 uFwd;\n"
    "uniform vec3 uRight;\n"
    "uniform vec3 uUp;\n"
    "uniform float uTanHalfFov;\n"
    "uniform float uAspect;\n"
    "uniform vec3 uSunDir;\n"
    "uniform float uTime;\n"
    "uniform vec3 uFogColor;\n"
    "float hash(vec2 p) {\n"
    "  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);\n"
    "}\n"
    "float noise(vec2 p) {\n"
    "  vec2 i = floor(p), f = fract(p);\n"
    "  f = f * f * (3.0 - 2.0 * f);\n"
    "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),\n"
    "             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);\n"
    "}\n"
    "float fbm(vec2 p) {\n"
    "  float v = 0.0, a = 0.5;\n"
    "  for (int i = 0; i < 4; ++i) {\n"
    "    v += a * noise(p);\n"
    "    p *= 2.05;\n"
    "    a *= 0.5;\n"
    "  }\n"
    "  return v;\n"
    "}\n"
    "void main() {\n"
    "  vec3 dir = normalize(uFwd + uRight * (vNDC.x * uAspect * uTanHalfFov) + uUp * (vNDC.y * uTanHalfFov));\n"
    "  float elev = clamp(dir.y, 0.0, 1.0);\n"
    "  vec3 zenith = vec3(0.20, 0.44, 0.76);\n"
    "  vec3 horizon = mix(uFogColor, vec3(0.86, 0.84, 0.78), 0.25);\n"
    "  vec3 col = mix(horizon, zenith, pow(elev, 0.58));\n"
    "  vec3 sun = normalize(uSunDir);\n"
    "  float sunAmt = max(dot(dir, sun), 0.0);\n"
    "  col += vec3(1.0, 0.86, 0.62) * pow(sunAmt, 12.0) * 0.26;\n"
    "  col += vec3(1.0, 0.96, 0.84) * smoothstep(0.9965, 0.9988, sunAmt) * 1.15;\n"
    "  if (dir.y > 0.02) {\n"
    "    vec2 cuv = dir.xz / (dir.y + 0.16) * 1.35 + vec2(uTime * 0.018, uTime * 0.009);\n"
    "    float cl = fbm(cuv);\n"
    "    float mask = smoothstep(0.49, 0.78, cl) * smoothstep(0.02, 0.22, dir.y);\n"
    "    vec3 cloudCol = mix(vec3(0.82, 0.86, 0.92), vec3(1.0, 0.98, 0.94), smoothstep(0.45, 0.85, cl));\n"
    "    col = mix(col, cloudCol, mask * 0.72);\n"
    "  } else {\n"
    "    col = mix(horizon * 0.82, horizon, smoothstep(-0.25, 0.02, dir.y));\n"
    "  }\n"
    "  gl_FragColor = vec4(col, 1.0);\n"
    "}\n";

static const char* VERT_SHD =
    "attribute vec3 aPos;\n"
    "uniform mat4 uMVP;\n"
    "varying float vDepth;\n"
    "void main() {\n"
    "  vec4 clip = uMVP * vec4(aPos, 1.0);\n"
    "  vDepth = clip.z / clip.w * 0.5 + 0.5;\n"
    "  gl_Position = clip;\n"
    "}\n";

static const char* FRAG_SHD =
    "precision highp float;\n"
    "varying float vDepth;\n"
    "vec4 packDepth(float d) {\n"
    "  const vec4 bitShift = vec4(1.0, 256.0, 65536.0, 16777216.0);\n"
    "  const vec4 bitMask  = vec4(1.0/256.0, 1.0/256.0, 1.0/256.0, 0.0);\n"
    "  vec4 r = fract(d * bitShift);\n"
    "  r -= r.yzwx * bitMask;\n"
    "  return r;\n"
    "}\n"
    "void main() { gl_FragColor = packDepth(clamp(vDepth, 0.0, 1.0)); }\n";

static const char* VERT_3D =
    "attribute vec3 aPos;\n"
    "attribute vec3 aNorm;\n"
    "uniform mat4 uMVP;\n"
    "uniform mat4 uModel;\n"
    "uniform mat4 uLightVP;\n"
    "varying vec3 vNorm;\n"
    "varying vec3 vWorldPos;\n"
    "varying vec4 vLightPos;\n"
    "void main() {\n"
    "  vec4 wp = uModel * vec4(aPos, 1.0);\n"
    "  vWorldPos = wp.xyz;\n"
    "  vLightPos = uLightVP * wp;\n"
    "  gl_Position = uMVP * vec4(aPos, 1.0);\n"
    "  vNorm = normalize(mat3(uModel) * aNorm);\n"
    "}\n";

static const char* FRAG_3D =
    "precision highp float;\n"
    "uniform vec4 uColor;\n"
    "uniform vec3 uCamPos;\n"
    "uniform vec3 uSunDir;\n"
    "uniform vec3 uFogColor;\n"
    "uniform vec2 uFogRange;\n"
    "uniform float uUseShadow;\n"
    "uniform sampler2D uShadowTex;\n"
    "varying vec3 vNorm;\n"
    "varying vec3 vWorldPos;\n"
    "varying vec4 vLightPos;\n"
    "float unpackDepth(vec4 rgba) {\n"
    "  return dot(rgba, vec4(1.0, 1.0/256.0, 1.0/65536.0, 1.0/16777216.0));\n"
    "}\n"
    "float sampleShadow(vec4 lp) {\n"
    "  if (uUseShadow < 0.5) return 1.0;\n"
    "  vec3 p = lp.xyz / lp.w * 0.5 + 0.5;\n"
    "  if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;\n"
    "  float bias = 0.0038;\n"
    "  float s = 0.0;\n"
    "  float texel = 1.0 / 1024.0;\n"
    "  for (int x = -1; x <= 1; ++x) {\n"
    "    for (int y = -1; y <= 1; ++y) {\n"
    "      float d = unpackDepth(texture2D(uShadowTex, p.xy + vec2(float(x), float(y)) * texel));\n"
    "      s += (p.z - bias <= d) ? 1.0 : 0.44;\n"
    "    }\n"
    "  }\n"
    "  return s / 9.0;\n"
    "}\n"
    "void main() {\n"
    "  vec3 n = normalize(vNorm);\n"
    "  vec3 sunDir = normalize(uSunDir);\n"
    "  float diff = max(dot(n, sunDir), 0.0);\n"
    "  float shd = sampleShadow(vLightPos);\n"
    "  float hemi = n.y * 0.5 + 0.5;\n"
    "  vec3 amb = mix(vec3(0.20, 0.23, 0.20), vec3(0.46, 0.54, 0.64), hemi);\n"
    "  vec3 col = uColor.rgb * (amb + vec3(0.92, 0.86, 0.74) * diff * 0.76 * shd);\n"
    "  if (uFogRange.y > uFogRange.x && uFogRange.x > 0.0) {\n"
    "    float d = length(vWorldPos - uCamPos);\n"
    "    float f = clamp((d - uFogRange.x) / (uFogRange.y - uFogRange.x), 0.0, 1.0);\n"
    "    col = mix(col, uFogColor, f);\n"
    "  }\n"
    "  gl_FragColor = vec4(col, uColor.a);\n"
    "}\n";

static const char* VERT_MESH =
    "attribute vec3 aPos;\n"
    "attribute vec3 aNorm;\n"
    "attribute vec2 aUV;\n"
    "uniform mat4 uMVP;\n"
    "uniform mat4 uModel;\n"
    "uniform mat4 uLightVP;\n"
    "varying vec3 vNorm;\n"
    "varying vec3 vWorldPos;\n"
    "varying vec2 vUV;\n"
    "varying vec4 vLightPos;\n"
    "void main() {\n"
    "  vec4 wp = uModel * vec4(aPos, 1.0);\n"
    "  vWorldPos = wp.xyz;\n"
    "  vLightPos = uLightVP * wp;\n"
    "  gl_Position = uMVP * vec4(aPos, 1.0);\n"
    "  vNorm = normalize(mat3(uModel) * aNorm);\n"
    "  vUV = aUV;\n"
    "}\n";

static const char* FRAG_MESH =
    "precision highp float;\n"
    "uniform vec4 uColor;\n"
    "uniform vec3 uCamPos;\n"
    "uniform vec3 uSunDir;\n"
    "uniform float uUseTex;\n"
    "uniform sampler2D uTex;\n"
    "uniform float uUseNormal;\n"
    "uniform sampler2D uNormalTex;\n"
    "uniform float uUseShadow;\n"
    "uniform sampler2D uShadowTex;\n"
    "uniform vec3 uFogColor;\n"
    "uniform vec2 uFogRange;\n"
    "varying vec3 vNorm;\n"
    "varying vec3 vWorldPos;\n"
    "varying vec2 vUV;\n"
    "varying vec4 vLightPos;\n"
    "float unpackDepth(vec4 rgba) {\n"
    "  return dot(rgba, vec4(1.0, 1.0/256.0, 1.0/65536.0, 1.0/16777216.0));\n"
    "}\n"
    "float sampleShadow(vec4 lp) {\n"
    "  if (uUseShadow < 0.5) return 1.0;\n"
    "  vec3 p = lp.xyz / lp.w * 0.5 + 0.5;\n"
    "  if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;\n"
    "  float bias = 0.0036;\n"
    "  float s = 0.0;\n"
    "  float texel = 1.0 / 1024.0;\n"
    "  for (int x = -1; x <= 1; ++x) {\n"
    "    for (int y = -1; y <= 1; ++y) {\n"
    "      float d = unpackDepth(texture2D(uShadowTex, p.xy + vec2(float(x), float(y)) * texel));\n"
    "      s += (p.z - bias <= d) ? 1.0 : 0.42;\n"
    "    }\n"
    "  }\n"
    "  return s / 9.0;\n"
    "}\n"
    "void main() {\n"
    "  vec4 base = uColor;\n"
    "  if (uUseTex > 0.5) base = texture2D(uTex, vUV) * uColor;\n"
    "  if (base.a < 0.04) discard;\n"
    "  vec3 n = normalize(vNorm);\n"
    "  if (uUseNormal > 0.5) {\n"
    "    vec3 nm = texture2D(uNormalTex, vUV).xyz * 2.0 - 1.0;\n"
    "    vec3 refUp = (abs(n.y) < 0.96) ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);\n"
    "    vec3 T = normalize(cross(refUp, n));\n"
    "    vec3 B = cross(n, T);\n"
    "    n = normalize(T * nm.x + B * nm.y + n * nm.z);\n"
    "  }\n"
    "  vec3 sunDir = normalize(uSunDir);\n"
    "  vec3 viewDir = normalize(uCamPos - vWorldPos);\n"
    "  vec3 halfVec = normalize(sunDir + viewDir);\n"
    "  float diff = max(dot(n, sunDir), 0.0);\n"
    "  float shd = sampleShadow(vLightPos);\n"
    "  float NdotV = max(dot(n, viewDir), 0.0);\n"
    "  float NdotH = max(dot(n, halfVec), 0.0);\n"
    "  // Simplified PBR-style shading (no extra uniforms, GLES2-safe)\n"
    "  float lum = dot(base.rgb, vec3(0.299, 0.587, 0.114));\n"
    "  float specMask = smoothstep(0.28, 0.78, lum);\n"
    "  float tightSpec = pow(NdotH, mix(24.0, 96.0, specMask)) * mix(0.12, 0.72, specMask) * shd;\n"
    "  float broadSpec = pow(NdotH, 10.0) * 0.10 * shd;\n"
    "  float fresnel = pow(1.0 - NdotV, 4.0);\n"
    "  float hemi = n.y * 0.5 + 0.5;\n"
    "  vec3 skyCol = vec3(0.46, 0.58, 0.76);\n"
    "  vec3 grdCol = vec3(0.16, 0.17, 0.15);\n"
    "  vec3 amb = mix(grdCol, skyCol, hemi) * (0.85 + 0.15 * NdotV);\n"
    "  vec3 sunCol = vec3(1.08, 0.98, 0.82);\n"
    "  vec3 lit = amb + sunCol * diff * 0.96 * shd;\n"
    "  vec3 envRefl = mix(skyCol, vec3(1.0, 0.95, 0.84), smoothstep(0.1, 0.9, dot(n, sunDir))) * fresnel * mix(0.14, 0.42, specMask);\n"
    "  vec3 specTint = mix(vec3(1.0, 0.96, 0.88), base.rgb, 0.45 * specMask);\n"
    "  vec3 col = base.rgb * lit + specTint * (tightSpec + broadSpec) + envRefl;\n"
    "  // Subtle ACES filmic tone mapping\n"
    "  col = clamp((col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14), 0.0, 1.0);\n"
    "  if (uFogRange.y > uFogRange.x && uFogRange.x > 0.0) {\n"
    "    float d = length(vWorldPos - uCamPos);\n"
    "    float f = clamp((d - uFogRange.x) / (uFogRange.y - uFogRange.x), 0.0, 1.0);\n"
    "    col = mix(col, uFogColor, f);\n"
    "  }\n"
    "  gl_FragColor = vec4(col, base.a);\n"
    "}\n";

static const float CUBE_VERTS[36 * 6] = {
    -0.5f,-0.5f, 0.5f,  0,0,1,   0.5f,-0.5f, 0.5f,  0,0,1,   0.5f, 0.5f, 0.5f,  0,0,1,
    -0.5f,-0.5f, 0.5f,  0,0,1,   0.5f, 0.5f, 0.5f,  0,0,1,  -0.5f, 0.5f, 0.5f,  0,0,1,
     0.5f,-0.5f,-0.5f,  0,0,-1, -0.5f,-0.5f,-0.5f,  0,0,-1, -0.5f, 0.5f,-0.5f,  0,0,-1,
     0.5f,-0.5f,-0.5f,  0,0,-1, -0.5f, 0.5f,-0.5f,  0,0,-1,  0.5f, 0.5f,-0.5f,  0,0,-1,
    -0.5f,-0.5f,-0.5f, -1,0,0,  -0.5f,-0.5f, 0.5f, -1,0,0,  -0.5f, 0.5f, 0.5f, -1,0,0,
    -0.5f,-0.5f,-0.5f, -1,0,0,  -0.5f, 0.5f, 0.5f, -1,0,0,  -0.5f, 0.5f,-0.5f, -1,0,0,
     0.5f,-0.5f, 0.5f,  1,0,0,   0.5f,-0.5f,-0.5f,  1,0,0,   0.5f, 0.5f,-0.5f,  1,0,0,
     0.5f,-0.5f, 0.5f,  1,0,0,   0.5f, 0.5f,-0.5f,  1,0,0,   0.5f, 0.5f, 0.5f,  1,0,0,
    -0.5f, 0.5f, 0.5f,  0,1,0,   0.5f, 0.5f, 0.5f,  0,1,0,   0.5f, 0.5f,-0.5f,  0,1,0,
    -0.5f, 0.5f, 0.5f,  0,1,0,   0.5f, 0.5f,-0.5f,  0,1,0,  -0.5f, 0.5f,-0.5f,  0,1,0,
    -0.5f,-0.5f,-0.5f,  0,-1,0,  0.5f,-0.5f,-0.5f,  0,-1,0,  0.5f,-0.5f, 0.5f,  0,-1,0,
    -0.5f,-0.5f,-0.5f,  0,-1,0,  0.5f,-0.5f, 0.5f,  0,-1,0, -0.5f,-0.5f, 0.5f,  0,-1,0
};

static const float SKY_QUAD[12] = { -1,-1, 1,-1, 1,1, -1,-1, 1,1, -1,1 };

static void mat4_identity(float m[16]) {
    memset(m, 0, sizeof(float) * 16);
    m[0] = m[5] = m[10] = m[15] = 1.0f;
}

static void mat4_mul(float out[16], const float a[16], const float b[16]) {
    float r[16];
    for (int c = 0; c < 4; ++c) {
        for (int row = 0; row < 4; ++row) {
            r[c * 4 + row] =
                a[0 * 4 + row] * b[c * 4 + 0] +
                a[1 * 4 + row] * b[c * 4 + 1] +
                a[2 * 4 + row] * b[c * 4 + 2] +
                a[3 * 4 + row] * b[c * 4 + 3];
        }
    }
    memcpy(out, r, sizeof(r));
}

static void mat4_perspective(float m[16], float fov_deg, float aspect, float zn, float zf) {
    float f = 1.0f / tanf(fov_deg * 0.5f * DEG2RAD);
    memset(m, 0, sizeof(float) * 16);
    m[0]  = f / (aspect > 0.001f ? aspect : 1.0f);
    m[5]  = f;
    m[10] = (zf + zn) / (zn - zf);
    m[11] = -1.0f;
    m[14] = (2.0f * zf * zn) / (zn - zf);
}

static void mat4_ortho(float m[16], float l, float r, float b, float t, float n, float f) {
    memset(m, 0, sizeof(float) * 16);
    m[0]  = 2.0f / (r - l);
    m[5]  = 2.0f / (t - b);
    m[10] = -2.0f / (f - n);
    m[12] = -(r + l) / (r - l);
    m[13] = -(t + b) / (t - b);
    m[14] = -(f + n) / (f - n);
    m[15] = 1.0f;
}

static void mat4_look_at(float m[16], float ex, float ey, float ez, float cx, float cy, float cz) {
    float fx = cx - ex, fy = cy - ey, fz = cz - ez;
    float fl = sqrtf(fx*fx + fy*fy + fz*fz);
    if (fl < 1e-6f) fl = 1.0f;
    fx /= fl; fy /= fl; fz /= fl;

    float ux = 0.0f, uy = 1.0f, uz = 0.0f;
    float sx = fy*uz - fz*uy, sy = fz*ux - fx*uz, sz = fx*uy - fy*ux;
    float sl = sqrtf(sx*sx + sy*sy + sz*sz);
    if (sl < 1e-6f) { sx = 1.0f; sy = 0.0f; sz = 0.0f; sl = 1.0f; }
    sx /= sl; sy /= sl; sz /= sl;

    ux = sy*fz - sz*fy; uy = sz*fx - sx*fz; uz = sx*fy - sy*fx;

    mat4_identity(m);
    m[0] = sx;  m[4] = sy;  m[8]  = sz;  m[12] = -(sx*ex + sy*ey + sz*ez);
    m[1] = ux;  m[5] = uy;  m[9]  = uz;  m[13] = -(ux*ex + uy*ey + uz*ez);
    m[2] = -fx; m[6] = -fy; m[10] = -fz; m[14] =  (fx*ex + fy*ey + fz*ez);
}

static void mat4_model_trs(float m[16], float x, float y, float z,
                           float sx, float sy, float sz,
                           float rx, float ry, float rz) {
    float t[16], rox[16], roy[16], roz[16], sc[16], tmp[16];
    mat4_identity(t);   t[12] = x; t[13] = y; t[14] = z;
    mat4_identity(sc);  sc[0] = sx; sc[5] = sy; sc[10] = sz;

    float cx = cosf(rx*DEG2RAD), snx = sinf(rx*DEG2RAD);
    mat4_identity(rox);
    rox[5] = cx; rox[6] = snx; rox[9] = -snx; rox[10] = cx;

    float cy = cosf(ry*DEG2RAD), sny = sinf(ry*DEG2RAD);
    mat4_identity(roy);
    roy[0] = cy; roy[2] = -sny; roy[8] = sny; roy[10] = cy;

    float cz = cosf(rz*DEG2RAD), snz = sinf(rz*DEG2RAD);
    mat4_identity(roz);
    roz[0] = cz; roz[1] = snz; roz[4] = -snz; roz[5] = cz;

    mat4_mul(tmp, roy, rox);
    mat4_mul(m, roz, tmp);
    mat4_mul(tmp, m, sc);
    mat4_mul(m, t, tmp);
}

static GLuint compile_shader(GLenum type, const char* src) {
    GLuint sh = glCreateShader(type);
    glShaderSource(sh, 1, &src, NULL);
    glCompileShader(sh);
    GLint ok = 0;
    glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) { glDeleteShader(sh); return 0; }
    return sh;
}

static GLuint link_program(const char* vs_src, const char* fs_src) {
    GLuint vs = compile_shader(GL_VERTEX_SHADER, vs_src);
    GLuint fs = compile_shader(GL_FRAGMENT_SHADER, fs_src);
    if (!vs || !fs) {
        if (vs) glDeleteShader(vs);
        if (fs) glDeleteShader(fs);
        return 0;
    }
    GLuint p = glCreateProgram();
    glAttachShader(p, vs);
    glAttachShader(p, fs);
    glLinkProgram(p);
    glDeleteShader(vs);
    glDeleteShader(fs);
    GLint ok = 0;
    glGetProgramiv(p, GL_LINK_STATUS, &ok);
    if (!ok) { glDeleteProgram(p); return 0; }
    return p;
}

static void push_ev(int32_t type, int32_t id, float x, float y) {
    pthread_mutex_lock(&g_ev_lock);
    int next = (g_ev_head + 1) % TOUCH_QUEUE_CAP;
    if (next != g_ev_tail) {
        g_ev_q[g_ev_head].type = type;
        g_ev_q[g_ev_head].id   = id;
        g_ev_q[g_ev_head].x    = x;
        g_ev_q[g_ev_head].y    = y;
        g_ev_q[g_ev_head].dx   = 0.0f;
        g_ev_q[g_ev_head].dy   = 0.0f;
        g_ev_head = next;
    }
    pthread_mutex_unlock(&g_ev_lock);
}

int pc_android_pop_event(pc_event_t* out_ev) {
    if (!out_ev) return 0;
    int got = 0;
    pthread_mutex_lock(&g_ev_lock);
    if (g_ev_tail != g_ev_head) {
        *out_ev = g_ev_q[g_ev_tail];
        g_ev_tail = (g_ev_tail + 1) % TOUCH_QUEUE_CAP;
        got = 1;
    }
    pthread_mutex_unlock(&g_ev_lock);
    return got;
}

ANativeWindow* pc_android_get_window(int* out_w, int* out_h) {
    pthread_mutex_lock(&g_win_lock);
    ANativeWindow* win = g_native_window;
    if (win) ANativeWindow_acquire(win);
    if (out_w) *out_w = g_surface_w;
    if (out_h) *out_h = g_surface_h;
    pthread_mutex_unlock(&g_win_lock);
    return win;
}

static void init_shadow_fbo(void) {
    glGenFramebuffers(1, &g_shadow_fbo);
    glGenTextures(1, &g_shadow_tex);
    glBindTexture(GL_TEXTURE_2D, g_shadow_tex);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, SHADOW_SIZE, SHADOW_SIZE, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);

    glGenRenderbuffers(1, &g_shadow_rb);
    glBindRenderbuffer(GL_RENDERBUFFER, g_shadow_rb);
    glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT16, SHADOW_SIZE, SHADOW_SIZE);

    glBindFramebuffer(GL_FRAMEBUFFER, g_shadow_fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, g_shadow_tex, 0);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, g_shadow_rb);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) {
        glDeleteFramebuffers(1, &g_shadow_fbo); g_shadow_fbo = 0;
        glDeleteTextures(1, &g_shadow_tex); g_shadow_tex = 0;
        glDeleteRenderbuffers(1, &g_shadow_rb); g_shadow_rb = 0;
    }
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
}

static void shutdown_gl_locked(void) {
    if (g_display != EGL_NO_DISPLAY) {
        eglMakeCurrent(g_display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (g_shadow_fbo) { glDeleteFramebuffers(1, &g_shadow_fbo); g_shadow_fbo = 0; }
        if (g_shadow_tex) { glDeleteTextures(1, &g_shadow_tex); g_shadow_tex = 0; }
        if (g_shadow_rb)  { glDeleteRenderbuffers(1, &g_shadow_rb); g_shadow_rb = 0; }
        if (g_prog)      { glDeleteProgram(g_prog);      g_prog = 0; }
        if (g_tex_prog)  { glDeleteProgram(g_tex_prog);  g_tex_prog = 0; }
        if (g_sky_prog)  { glDeleteProgram(g_sky_prog);  g_sky_prog = 0; }
        if (g_shd_prog)  { glDeleteProgram(g_shd_prog);  g_shd_prog = 0; }
        if (g_3d_prog)   { glDeleteProgram(g_3d_prog);   g_3d_prog = 0; }
        if (g_mesh_prog) { glDeleteProgram(g_mesh_prog); g_mesh_prog = 0; }
        if (g_egl_ctx != EGL_NO_CONTEXT)  { eglDestroyContext(g_display, g_egl_ctx); g_egl_ctx = EGL_NO_CONTEXT; }
        if (g_egl_surf != EGL_NO_SURFACE) { eglDestroySurface(g_display, g_egl_surf); g_egl_surf = EGL_NO_SURFACE; }
        eglTerminate(g_display);
        g_display = EGL_NO_DISPLAY;
    }
    g_gl_ready = 0;
    g_has_shadow = 0;
    g_shadow_pass = 0;
}

static void use_2d_solid(float r, float g, float b, float a) {
    glUseProgram(g_prog);
    glUniform2f(g_u_res, (float)(g_surface_w > 0 ? g_surface_w : 1),
                         (float)(g_surface_h > 0 ? g_surface_h : 1));
    glUniform4f(g_u_color, r, g, b, a);
}

static jint upload_texture_internal(JNIEnv* env, jbyteArray rgba_bytes, jint w, jint h, GLint wrap_mode) {
    if (!g_gl_ready || !rgba_bytes || w <= 0 || h <= 0) return 0;
    jsize len = (*env)->GetArrayLength(env, rgba_bytes);
    if (len < w * h * 4) return 0;
    jbyte* ptr = (*env)->GetByteArrayElements(env, rgba_bytes, NULL);
    if (!ptr) return 0;

    GLuint tid = 0;
    glGenTextures(1, &tid);
    glBindTexture(GL_TEXTURE_2D, tid);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap_mode);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap_mode);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, ptr);
    (*env)->ReleaseByteArrayElements(env, rgba_bytes, ptr, JNI_ABORT);
    return (jint)tid;
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeSetSurface(
    JNIEnv* env, jobject thiz, jobject surface, jint width, jint height
) {
    (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    if (g_native_window) { ANativeWindow_release(g_native_window); g_native_window = NULL; }
    if (surface) {
        g_native_window = ANativeWindow_fromSurface(env, surface);
        g_surface_w = (int)width;
        g_surface_h = (int)height;
    } else {
        g_surface_w = 0; g_surface_h = 0;
    }
    pthread_mutex_unlock(&g_win_lock);
    push_ev(7, 0, (float)width, (float)height);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeSurfaceDestroyed(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    shutdown_gl_locked();
    if (g_native_window) { ANativeWindow_release(g_native_window); g_native_window = NULL; }
    g_surface_w = 0; g_surface_h = 0;
    pthread_mutex_unlock(&g_win_lock);
    push_ev(1, 0, 0.0f, 0.0f);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeOnTouch(
    JNIEnv* env, jobject thiz, jint type, jint pointer_id, jfloat x, jfloat y
) {
    (void)env; (void)thiz;
    push_ev((int32_t)type, (int32_t)pointer_id, (float)x, (float)y);
}

JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlInit(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    if (g_gl_ready) { pthread_mutex_unlock(&g_win_lock); return 0; }
    if (!g_native_window) { pthread_mutex_unlock(&g_win_lock); return -1; }

    g_display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (g_display == EGL_NO_DISPLAY || !eglInitialize(g_display, NULL, NULL)) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -2;
    }
    const EGLint attribs[] = {
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_SURFACE_TYPE,    EGL_WINDOW_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
        EGL_DEPTH_SIZE, 16,
        EGL_NONE
    };
    EGLConfig cfg; EGLint num_cfg = 0;
    if (!eglChooseConfig(g_display, attribs, &cfg, 1, &num_cfg) || num_cfg < 1) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -3;
    }
    g_egl_surf = eglCreateWindowSurface(g_display, cfg, g_native_window, NULL);
    const EGLint ctx_attribs[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    g_egl_ctx = eglCreateContext(g_display, cfg, EGL_NO_CONTEXT, ctx_attribs);
    if (g_egl_surf == EGL_NO_SURFACE || g_egl_ctx == EGL_NO_CONTEXT ||
        !eglMakeCurrent(g_display, g_egl_surf, g_egl_surf, g_egl_ctx)) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -4;
    }
    eglSwapInterval(g_display, 1);

    g_prog      = link_program(VERT_2D, FRAG_2D);
    g_tex_prog  = link_program(VERT_TEX, FRAG_TEX);
    g_sky_prog  = link_program(VERT_SKY, FRAG_SKY);
    g_shd_prog  = link_program(VERT_SHD, FRAG_SHD);
    g_3d_prog   = link_program(VERT_3D, FRAG_3D);
    g_mesh_prog = link_program(VERT_MESH, FRAG_MESH);
    if (!g_prog || !g_tex_prog || !g_sky_prog || !g_shd_prog || !g_3d_prog || !g_mesh_prog) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -5;
    }

    g_u_res   = glGetUniformLocation(g_prog, "uRes");
    g_u_color = glGetUniformLocation(g_prog, "uColor");
    g_a_pos   = glGetAttribLocation(g_prog, "aPos");

    g_tex_u_res  = glGetUniformLocation(g_tex_prog, "uRes");
    g_tex_u_samp = glGetUniformLocation(g_tex_prog, "uTex");
    g_tex_u_tint = glGetUniformLocation(g_tex_prog, "uTint");
    g_tex_a_pos  = glGetAttribLocation(g_tex_prog, "aPos");
    g_tex_a_uv   = glGetAttribLocation(g_tex_prog, "aUV");

    g_sky_a_pos   = glGetAttribLocation(g_sky_prog, "aPos");
    g_sky_u_fwd   = glGetUniformLocation(g_sky_prog, "uFwd");
    g_sky_u_right = glGetUniformLocation(g_sky_prog, "uRight");
    g_sky_u_up    = glGetUniformLocation(g_sky_prog, "uUp");
    g_sky_u_tan   = glGetUniformLocation(g_sky_prog, "uTanHalfFov");
    g_sky_u_asp   = glGetUniformLocation(g_sky_prog, "uAspect");
    g_sky_u_sun   = glGetUniformLocation(g_sky_prog, "uSunDir");
    g_sky_u_time  = glGetUniformLocation(g_sky_prog, "uTime");
    g_sky_u_fog   = glGetUniformLocation(g_sky_prog, "uFogColor");

    g_shd_u_mvp = glGetUniformLocation(g_shd_prog, "uMVP");
    g_shd_a_pos = glGetAttribLocation(g_shd_prog, "aPos");

    g_3d_u_mvp      = glGetUniformLocation(g_3d_prog, "uMVP");
    g_3d_u_model    = glGetUniformLocation(g_3d_prog, "uModel");
    g_3d_u_light_vp = glGetUniformLocation(g_3d_prog, "uLightVP");
    g_3d_u_color    = glGetUniformLocation(g_3d_prog, "uColor");
    g_3d_u_cam      = glGetUniformLocation(g_3d_prog, "uCamPos");
    g_3d_u_sun      = glGetUniformLocation(g_3d_prog, "uSunDir");
    g_3d_u_fog_col  = glGetUniformLocation(g_3d_prog, "uFogColor");
    g_3d_u_fog_rng  = glGetUniformLocation(g_3d_prog, "uFogRange");
    g_3d_u_use_shd  = glGetUniformLocation(g_3d_prog, "uUseShadow");
    g_3d_u_shd_tex  = glGetUniformLocation(g_3d_prog, "uShadowTex");
    g_3d_a_pos      = glGetAttribLocation(g_3d_prog, "aPos");
    g_3d_a_norm     = glGetAttribLocation(g_3d_prog, "aNorm");

    g_mesh_u_mvp      = glGetUniformLocation(g_mesh_prog, "uMVP");
    g_mesh_u_model    = glGetUniformLocation(g_mesh_prog, "uModel");
    g_mesh_u_light_vp = glGetUniformLocation(g_mesh_prog, "uLightVP");
    g_mesh_u_color    = glGetUniformLocation(g_mesh_prog, "uColor");
    g_mesh_u_cam      = glGetUniformLocation(g_mesh_prog, "uCamPos");
    g_mesh_u_sun      = glGetUniformLocation(g_mesh_prog, "uSunDir");
    g_mesh_u_use_tex  = glGetUniformLocation(g_mesh_prog, "uUseTex");
    g_mesh_u_tex      = glGetUniformLocation(g_mesh_prog, "uTex");
    g_mesh_u_use_nrm  = glGetUniformLocation(g_mesh_prog, "uUseNormal");
    g_mesh_u_nrm      = glGetUniformLocation(g_mesh_prog, "uNormalTex");
    g_mesh_u_use_shd  = glGetUniformLocation(g_mesh_prog, "uUseShadow");
    g_mesh_u_shd_tex  = glGetUniformLocation(g_mesh_prog, "uShadowTex");
    g_mesh_u_fog_col  = glGetUniformLocation(g_mesh_prog, "uFogColor");
    g_mesh_u_fog_rng  = glGetUniformLocation(g_mesh_prog, "uFogRange");
    g_mesh_a_pos      = glGetAttribLocation(g_mesh_prog, "aPos");
    g_mesh_a_norm     = glGetAttribLocation(g_mesh_prog, "aNorm");
    g_mesh_a_uv       = glGetAttribLocation(g_mesh_prog, "aUV");

    mat4_identity(g_light_vp);
    init_shadow_fbo();

    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDisable(GL_DEPTH_TEST);

    g_gl_ready = 1;
    pthread_mutex_unlock(&g_win_lock);
    return 0;
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlShutdown(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    shutdown_gl_locked();
    pthread_mutex_unlock(&g_win_lock);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlBeginFrame(
    JNIEnv* env, jobject thiz, jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    g_has_shadow = 0;
    g_shadow_pass = 0;
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    glViewport(0, 0, g_surface_w > 0 ? g_surface_w : 1, g_surface_h > 0 ? g_surface_h : 1);
    glDisable(GL_DEPTH_TEST);
    glClearColor(r, g, b, a);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glUseProgram(g_prog);
    glUniform2f(g_u_res, (float)(g_surface_w > 0 ? g_surface_w : 1),
                         (float)(g_surface_h > 0 ? g_surface_h : 1));
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillRect(
    JNIEnv* env, jobject thiz,
    jfloat x, jfloat y, jfloat w, jfloat h,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    const float v[12] = { x,y, x+w,y, x+w,y+h, x,y, x+w,y+h, x,y+h };
    use_2d_solid(r, g, b, a);
    glEnableVertexAttribArray((GLuint)g_a_pos);
    glVertexAttribPointer((GLuint)g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, v);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glDisableVertexAttribArray((GLuint)g_a_pos);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillCircle(
    JNIEnv* env, jobject thiz,
    jfloat cx, jfloat cy, jfloat radius,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    float v[(CIRCLE_SEGS + 2) * 2];
    v[0] = cx; v[1] = cy;
    for (int i = 0; i <= CIRCLE_SEGS; ++i) {
        float ang = (float)i * 6.2831853f / (float)CIRCLE_SEGS;
        v[(i + 1) * 2]     = cx + cosf(ang) * radius;
        v[(i + 1) * 2 + 1] = cy + sinf(ang) * radius;
    }
    use_2d_solid(r, g, b, a);
    glEnableVertexAttribArray((GLuint)g_a_pos);
    glVertexAttribPointer((GLuint)g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, v);
    glDrawArrays(GL_TRIANGLE_FAN, 0, CIRCLE_SEGS + 2);
    glDisableVertexAttribArray((GLuint)g_a_pos);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawLine(
    JNIEnv* env, jobject thiz,
    jfloat x1, jfloat y1, jfloat x2, jfloat y2, jfloat thickness,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    float dx = x2 - x1, dy = y2 - y1;
    float len = sqrtf(dx*dx + dy*dy);
    if (len < 0.001f) return;
    float hw = (thickness > 0.5f ? thickness : 1.0f) * 0.5f;
    float nx = -dy / len * hw, ny = dx / len * hw;
    const float v[12] = {
        x1+nx,y1+ny, x2+nx,y2+ny, x2-nx,y2-ny,
        x1+nx,y1+ny, x2-nx,y2-ny, x1-nx,y1-ny
    };
    use_2d_solid(r, g, b, a);
    glEnableVertexAttribArray((GLuint)g_a_pos);
    glVertexAttribPointer((GLuint)g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, v);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glDisableVertexAttribArray((GLuint)g_a_pos);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillTriangle(
    JNIEnv* env, jobject thiz,
    jfloat x1, jfloat y1, jfloat x2, jfloat y2, jfloat x3, jfloat y3,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    const float v[6] = { x1,y1, x2,y2, x3,y3 };
    use_2d_solid(r, g, b, a);
    glEnableVertexAttribArray((GLuint)g_a_pos);
    glVertexAttribPointer((GLuint)g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, v);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    glDisableVertexAttribArray((GLuint)g_a_pos);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillRoundRect(
    JNIEnv* env, jobject thiz,
    jfloat x, jfloat y, jfloat w, jfloat h, jfloat rad,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    float mr = (w < h ? w : h) * 0.5f;
    if (rad > mr) rad = mr;
    if (rad < 1.0f) {
        Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillRect(env, thiz, x, y, w, h, r, g, b, a);
        return;
    }
    float v[(ROUND_PTS + 2) * 2];
    int idx = 0;
    v[idx++] = x + w * 0.5f; v[idx++] = y + h * 0.5f;
    const float a0s[4] = { 0.0f, 1.5707963f, 3.1415926f, 4.7123889f };
    const float cxs[4] = { x + w - rad, x + rad, x + rad, x + w - rad };
    const float cys[4] = { y + h - rad, y + h - rad, y + rad, y + rad };
    for (int c = 0; c < 4; ++c) {
        for (int s = 0; s <= ROUND_SEGS; ++s) {
            float ang = a0s[c] + (1.5707963f * (float)s / (float)ROUND_SEGS);
            v[idx++] = cxs[c] + cosf(ang) * rad;
            v[idx++] = cys[c] + sinf(ang) * rad;
        }
    }
    v[idx++] = v[2]; v[idx++] = v[3];
    use_2d_solid(r, g, b, a);
    glEnableVertexAttribArray((GLuint)g_a_pos);
    glVertexAttribPointer((GLuint)g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, v);
    glDrawArrays(GL_TRIANGLE_FAN, 0, ROUND_PTS + 2);
    glDisableVertexAttribArray((GLuint)g_a_pos);
}

JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlUploadTexture(
    JNIEnv* env, jobject thiz, jbyteArray rgba_bytes, jint w, jint h
) { (void)thiz; return upload_texture_internal(env, rgba_bytes, w, h, GL_CLAMP_TO_EDGE); }

JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlUploadTextureRepeat(
    JNIEnv* env, jobject thiz, jbyteArray rgba_bytes, jint w, jint h
) { (void)thiz; return upload_texture_internal(env, rgba_bytes, w, h, GL_REPEAT); }

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawTexture(
    JNIEnv* env, jobject thiz, jint tex_id,
    jfloat x, jfloat y, jfloat w, jfloat h, jfloat angle_deg, jfloat alpha
) {
    (void)env; (void)thiz;
    if (!g_gl_ready || tex_id <= 0) return;
    float cx = x + w * 0.5f, cy = y + h * 0.5f;
    float hw = w * 0.5f, hh = h * 0.5f;
    float ca = cosf(angle_deg * DEG2RAD), sa = sinf(angle_deg * DEG2RAD);
    float lx[4] = { -hw, hw, hw, -hw }, ly[4] = { -hh, -hh, hh, hh };
    float px[4], py[4];
    for (int i = 0; i < 4; ++i) {
        px[i] = cx + lx[i]*ca - ly[i]*sa;
        py[i] = cy + lx[i]*sa + ly[i]*ca;
    }
    const float pos[12] = { px[0],py[0], px[1],py[1], px[2],py[2], px[0],py[0], px[2],py[2], px[3],py[3] };
    const float uv[12]  = { 0,0, 1,0, 1,1, 0,0, 1,1, 0,1 };

    glUseProgram(g_tex_prog);
    glUniform2f(g_tex_u_res, (float)(g_surface_w > 0 ? g_surface_w : 1),
                             (float)(g_surface_h > 0 ? g_surface_h : 1));
    glUniform4f(g_tex_u_tint, 1.0f, 1.0f, 1.0f, alpha);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, (GLuint)tex_id);
    glUniform1i(g_tex_u_samp, 0);

    glEnableVertexAttribArray((GLuint)g_tex_a_pos);
    glEnableVertexAttribArray((GLuint)g_tex_a_uv);
    glVertexAttribPointer((GLuint)g_tex_a_pos, 2, GL_FLOAT, GL_FALSE, 0, pos);
    glVertexAttribPointer((GLuint)g_tex_a_uv, 2, GL_FLOAT, GL_FALSE, 0, uv);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glDisableVertexAttribArray((GLuint)g_tex_a_pos);
    glDisableVertexAttribArray((GLuint)g_tex_a_uv);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDeleteTexture(JNIEnv* env, jobject thiz, jint tex_id) {
    (void)env; (void)thiz;
    if (!g_gl_ready || tex_id <= 0) return;
    GLuint tid = (GLuint)tex_id;
    glDeleteTextures(1, &tid);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlSetFog(
    JNIEnv* env, jobject thiz, jfloat r, jfloat g, jfloat b, jfloat start, jfloat end
) {
    (void)env; (void)thiz;
    g_fog_color[0] = r; g_fog_color[1] = g; g_fog_color[2] = b;
    g_fog_start = start; g_fog_end = end;
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlSetSun(
    JNIEnv* env, jobject thiz, jfloat x, jfloat y, jfloat z
) {
    (void)env; (void)thiz;
    float l = sqrtf(x*x + y*y + z*z);
    if (l < 1e-5f) { x = 0.45f; y = 0.78f; z = 0.43f; l = 1.0f; }
    g_sun_dir[0] = x / l; g_sun_dir[1] = y / l; g_sun_dir[2] = z / l;
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawSky(
    JNIEnv* env, jobject thiz, jfloat time_sec
) {
    (void)env; (void)thiz;
    if (!g_gl_ready || g_shadow_pass) return;
    glDepthMask(GL_FALSE);
    glDisable(GL_DEPTH_TEST);
    glUseProgram(g_sky_prog);
    glUniform3f(g_sky_u_fwd,   g_cam_fwd[0],   g_cam_fwd[1],   g_cam_fwd[2]);
    glUniform3f(g_sky_u_right, g_cam_right[0], g_cam_right[1], g_cam_right[2]);
    glUniform3f(g_sky_u_up,    g_cam_up[0],    g_cam_up[1],    g_cam_up[2]);
    glUniform1f(g_sky_u_tan,   g_cam_tan);
    glUniform1f(g_sky_u_asp,   g_cam_aspect);
    glUniform3f(g_sky_u_sun,   g_sun_dir[0],   g_sun_dir[1],   g_sun_dir[2]);
    glUniform1f(g_sky_u_time,  time_sec);
    glUniform3f(g_sky_u_fog,   g_fog_color[0], g_fog_color[1], g_fog_color[2]);

    glEnableVertexAttribArray((GLuint)g_sky_a_pos);
    glVertexAttribPointer((GLuint)g_sky_a_pos, 2, GL_FLOAT, GL_FALSE, 0, SKY_QUAD);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glDisableVertexAttribArray((GLuint)g_sky_a_pos);
    glDepthMask(GL_TRUE);
    glEnable(GL_DEPTH_TEST);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlBeginShadow(
    JNIEnv* env, jobject thiz, jfloat cx, jfloat cy, jfloat cz, jfloat half_extent
) {
    (void)env; (void)thiz;
    if (!g_gl_ready || !g_shadow_fbo) return;
    float r = half_extent > 4.0f ? half_extent : 26.0f;
    float lx = cx + g_sun_dir[0] * 38.0f;
    float ly = cy + g_sun_dir[1] * 38.0f;
    float lz = cz + g_sun_dir[2] * 38.0f;
    float proj[16], view[16];
    mat4_ortho(proj, -r, r, -r, r, 1.0f, 95.0f);
    mat4_look_at(view, lx, ly, lz, cx, cy, cz);
    mat4_mul(g_light_vp, proj, view);

    g_shadow_pass = 1;
    glBindFramebuffer(GL_FRAMEBUFFER, g_shadow_fbo);
    glViewport(0, 0, SHADOW_SIZE, SHADOW_SIZE);
    glEnable(GL_DEPTH_TEST);
    glDepthFunc(GL_LEQUAL);
    glDisable(GL_BLEND);
    glClearColor(1.0f, 1.0f, 1.0f, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glUseProgram(g_shd_prog);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlEndShadow(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    g_shadow_pass = 0;
    g_has_shadow = (g_shadow_tex != 0);
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    glViewport(0, 0, g_surface_w > 0 ? g_surface_w : 1, g_surface_h > 0 ? g_surface_h : 1);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
}

JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlUploadMesh(
    JNIEnv* env, jobject thiz, jfloatArray data
) {
    (void)thiz;
    if (!g_gl_ready || !data) return 0;
    jsize len = (*env)->GetArrayLength(env, data);
    if (len < MESH_STRIDE_FLOATS * 3) return 0;
    jfloat* ptr = (*env)->GetFloatArrayElements(env, data, NULL);
    if (!ptr) return 0;

    GLuint vbo = 0;
    glGenBuffers(1, &vbo);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(len * (jsize)sizeof(float)), ptr, GL_STATIC_DRAW);
    glBindBuffer(GL_ARRAY_BUFFER, 0);
    (*env)->ReleaseFloatArrayElements(env, data, ptr, JNI_ABORT);
    return (jint)vbo;
}

static void draw_mesh_internal(
    jint vbo_id, jint vert_count, jint tex_id, jint norm_tex_id,
    jfloat x, jfloat y, jfloat z,
    jfloat sx, jfloat sy, jfloat sz,
    jfloat rx, jfloat ry, jfloat rz,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    if (!g_gl_ready || vbo_id <= 0 || vert_count < 3) return;
    float model[16], mvp[16];
    mat4_model_trs(model, x, y, z, sx, sy, sz, rx, ry, rz);

    const GLsizei stride = MESH_STRIDE_FLOATS * (GLsizei)sizeof(float);
    if (g_shadow_pass) {
        mat4_mul(mvp, g_light_vp, model);
        glUseProgram(g_shd_prog);
        glUniformMatrix4fv(g_shd_u_mvp, 1, GL_FALSE, mvp);
        glBindBuffer(GL_ARRAY_BUFFER, (GLuint)vbo_id);
        glEnableVertexAttribArray((GLuint)g_shd_a_pos);
        glVertexAttribPointer((GLuint)g_shd_a_pos, 3, GL_FLOAT, GL_FALSE, stride, (const void*)0);
        glDrawArrays(GL_TRIANGLES, 0, vert_count);
        glDisableVertexAttribArray((GLuint)g_shd_a_pos);
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        return;
    }

    mat4_mul(mvp, g_vp_mat, model);
    glUseProgram(g_mesh_prog);
    glUniformMatrix4fv(g_mesh_u_mvp, 1, GL_FALSE, mvp);
    glUniformMatrix4fv(g_mesh_u_model, 1, GL_FALSE, model);
    glUniformMatrix4fv(g_mesh_u_light_vp, 1, GL_FALSE, g_light_vp);
    glUniform4f(g_mesh_u_color, r, g, b, a);
    glUniform3f(g_mesh_u_cam, g_cam_pos[0], g_cam_pos[1], g_cam_pos[2]);
    glUniform3f(g_mesh_u_sun, g_sun_dir[0], g_sun_dir[1], g_sun_dir[2]);
    glUniform3f(g_mesh_u_fog_col, g_fog_color[0], g_fog_color[1], g_fog_color[2]);
    glUniform2f(g_mesh_u_fog_rng, g_fog_start, g_fog_end);

    if (tex_id > 0) {
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, (GLuint)tex_id);
        glUniform1i(g_mesh_u_tex, 0);
        glUniform1f(g_mesh_u_use_tex, 1.0f);
    } else {
        glUniform1f(g_mesh_u_use_tex, 0.0f);
    }

    if (norm_tex_id > 0) {
        glActiveTexture(GL_TEXTURE1);
        glBindTexture(GL_TEXTURE_2D, (GLuint)norm_tex_id);
        glUniform1i(g_mesh_u_nrm, 1);
        glUniform1f(g_mesh_u_use_nrm, 1.0f);
    } else {
        glUniform1f(g_mesh_u_use_nrm, 0.0f);
    }

    if (g_has_shadow && g_shadow_tex > 0) {
        glActiveTexture(GL_TEXTURE2);
        glBindTexture(GL_TEXTURE_2D, g_shadow_tex);
        glUniform1i(g_mesh_u_shd_tex, 2);
        glUniform1f(g_mesh_u_use_shd, 1.0f);
    } else {
        glUniform1f(g_mesh_u_use_shd, 0.0f);
    }

    glBindBuffer(GL_ARRAY_BUFFER, (GLuint)vbo_id);
    glEnableVertexAttribArray((GLuint)g_mesh_a_pos);
    glEnableVertexAttribArray((GLuint)g_mesh_a_norm);
    glEnableVertexAttribArray((GLuint)g_mesh_a_uv);
    glVertexAttribPointer((GLuint)g_mesh_a_pos,  3, GL_FLOAT, GL_FALSE, stride, (const void*)0);
    glVertexAttribPointer((GLuint)g_mesh_a_norm, 3, GL_FLOAT, GL_FALSE, stride, (const void*)(3 * sizeof(float)));
    glVertexAttribPointer((GLuint)g_mesh_a_uv,   2, GL_FLOAT, GL_FALSE, stride, (const void*)(6 * sizeof(float)));
    glDrawArrays(GL_TRIANGLES, 0, vert_count);
    glDisableVertexAttribArray((GLuint)g_mesh_a_pos);
    glDisableVertexAttribArray((GLuint)g_mesh_a_norm);
    glDisableVertexAttribArray((GLuint)g_mesh_a_uv);
    glBindBuffer(GL_ARRAY_BUFFER, 0);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawMesh(
    JNIEnv* env, jobject thiz,
    jint vbo_id, jint vert_count, jint tex_id,
    jfloat x, jfloat y, jfloat z,
    jfloat sx, jfloat sy, jfloat sz,
    jfloat rx, jfloat ry, jfloat rz,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    draw_mesh_internal(vbo_id, vert_count, tex_id, 0, x, y, z, sx, sy, sz, rx, ry, rz, r, g, b, a);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawMeshNormal(
    JNIEnv* env, jobject thiz,
    jint vbo_id, jint vert_count, jint tex_id, jint norm_tex_id,
    jfloat x, jfloat y, jfloat z,
    jfloat sx, jfloat sy, jfloat sz,
    jfloat rx, jfloat ry, jfloat rz,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    draw_mesh_internal(vbo_id, vert_count, tex_id, norm_tex_id, x, y, z, sx, sy, sz, rx, ry, rz, r, g, b, a);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDeleteMesh(JNIEnv* env, jobject thiz, jint vbo_id) {
    (void)env; (void)thiz;
    if (!g_gl_ready || vbo_id <= 0) return;
    GLuint id = (GLuint)vbo_id;
    glDeleteBuffers(1, &id);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlBegin3D(
    JNIEnv* env, jobject thiz,
    jfloat fov_deg, jfloat cam_x, jfloat cam_y, jfloat cam_z,
    jfloat tx, jfloat ty, jfloat tz
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    g_cam_pos[0] = cam_x; g_cam_pos[1] = cam_y; g_cam_pos[2] = cam_z;

    float fx = tx - cam_x, fy = ty - cam_y, fz = tz - cam_z;
    float fl = sqrtf(fx*fx + fy*fy + fz*fz);
    if (fl < 1e-6f) { fx = 0; fy = 0; fz = 1; fl = 1; }
    fx /= fl; fy /= fl; fz /= fl;
    g_cam_fwd[0] = fx; g_cam_fwd[1] = fy; g_cam_fwd[2] = fz;

    float rx = fy*0.0f - fz*1.0f, ry = fz*0.0f - fx*0.0f, rz = fx*1.0f - fy*0.0f;
    float rl = sqrtf(rx*rx + ry*ry + rz*rz);
    if (rl < 1e-6f) { rx = -1; ry = 0; rz = 0; rl = 1; }
    rx /= rl; ry /= rl; rz /= rl;
    g_cam_right[0] = rx; g_cam_right[1] = ry; g_cam_right[2] = rz;
    g_cam_up[0] = ry*fz - rz*fy; g_cam_up[1] = rz*fx - rx*fz; g_cam_up[2] = rx*fy - ry*fx;

    float fov = fov_deg > 1.0f ? fov_deg : 60.0f;
    g_cam_tan = tanf(fov * 0.5f * DEG2RAD);
    g_cam_aspect = (g_surface_h > 0) ? ((float)g_surface_w / (float)g_surface_h) : 1.0f;

    float proj[16], view[16];
    mat4_perspective(proj, fov, g_cam_aspect, 0.15f, 240.0f);
    mat4_look_at(view, cam_x, cam_y, cam_z, tx, ty, tz);
    mat4_mul(g_vp_mat, proj, view);

    glEnable(GL_DEPTH_TEST);
    glDepthFunc(GL_LEQUAL);
    glClear(GL_DEPTH_BUFFER_BIT);
    glUseProgram(g_3d_prog);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlDrawBox3D(
    JNIEnv* env, jobject thiz,
    jfloat x, jfloat y, jfloat z,
    jfloat sx, jfloat sy, jfloat sz,
    jfloat rx, jfloat ry, jfloat rz,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    float model[16], mvp[16];
    mat4_model_trs(model, x, y, z, sx, sy, sz, rx, ry, rz);

    if (g_shadow_pass) {
        mat4_mul(mvp, g_light_vp, model);
        glUseProgram(g_shd_prog);
        glUniformMatrix4fv(g_shd_u_mvp, 1, GL_FALSE, mvp);
        glEnableVertexAttribArray((GLuint)g_shd_a_pos);
        glVertexAttribPointer((GLuint)g_shd_a_pos, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), CUBE_VERTS);
        glDrawArrays(GL_TRIANGLES, 0, 36);
        glDisableVertexAttribArray((GLuint)g_shd_a_pos);
        return;
    }

    mat4_mul(mvp, g_vp_mat, model);
    glUseProgram(g_3d_prog);
    glUniformMatrix4fv(g_3d_u_mvp, 1, GL_FALSE, mvp);
    glUniformMatrix4fv(g_3d_u_model, 1, GL_FALSE, model);
    glUniformMatrix4fv(g_3d_u_light_vp, 1, GL_FALSE, g_light_vp);
    glUniform4f(g_3d_u_color, r, g, b, a);
    glUniform3f(g_3d_u_cam, g_cam_pos[0], g_cam_pos[1], g_cam_pos[2]);
    glUniform3f(g_3d_u_sun, g_sun_dir[0], g_sun_dir[1], g_sun_dir[2]);
    glUniform3f(g_3d_u_fog_col, g_fog_color[0], g_fog_color[1], g_fog_color[2]);
    glUniform2f(g_3d_u_fog_rng, g_fog_start, g_fog_end);

    if (g_has_shadow && g_shadow_tex > 0) {
        glActiveTexture(GL_TEXTURE2);
        glBindTexture(GL_TEXTURE_2D, g_shadow_tex);
        glUniform1i(g_3d_u_shd_tex, 2);
        glUniform1f(g_3d_u_use_shd, 1.0f);
    } else {
        glUniform1f(g_3d_u_use_shd, 0.0f);
    }

    glEnableVertexAttribArray((GLuint)g_3d_a_pos);
    glEnableVertexAttribArray((GLuint)g_3d_a_norm);
    glVertexAttribPointer((GLuint)g_3d_a_pos, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), CUBE_VERTS);
    glVertexAttribPointer((GLuint)g_3d_a_norm, 3, GL_FLOAT, GL_FALSE, 6 * sizeof(float), CUBE_VERTS + 3);
    glDrawArrays(GL_TRIANGLES, 0, 36);
    glDisableVertexAttribArray((GLuint)g_3d_a_pos);
    glDisableVertexAttribArray((GLuint)g_3d_a_norm);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlEnd3D(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    glDisable(GL_DEPTH_TEST);
    glUseProgram(g_prog);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlEndFrame(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    if (!g_gl_ready || g_display == EGL_NO_DISPLAY || g_egl_surf == EGL_NO_SURFACE) return;
    eglSwapBuffers(g_display, g_egl_surf);
}

JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeEglClearTest(
    JNIEnv* env, jobject thiz, jfloat r, jfloat g, jfloat b
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return -1;
    glViewport(0, 0, g_surface_w > 0 ? g_surface_w : 1, g_surface_h > 0 ? g_surface_h : 1);
    glClearColor(r, g, b, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT);
    eglSwapBuffers(g_display, g_egl_surf);
    return 0;
}
#endif
