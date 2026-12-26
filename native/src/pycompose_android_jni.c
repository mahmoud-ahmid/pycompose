#include "pycompose_native.h"

#ifdef __ANDROID__
#include <jni.h>
#include <android/native_window.h>
#include <android/native_window_jni.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <math.h>
#include <pthread.h>
#include <string.h>

#define TOUCH_QUEUE_CAP 256
#define CIRCLE_SEGS     32

static pthread_mutex_t g_win_lock = PTHREAD_MUTEX_INITIALIZER;
static ANativeWindow*  g_native_window = NULL;
static int             g_surface_w = 0;
static int             g_surface_h = 0;

/* Persistent EGL + GLES2 shader state */
static EGLDisplay g_display = EGL_NO_DISPLAY;
static EGLSurface g_egl_surf = EGL_NO_SURFACE;
static EGLContext g_egl_ctx = EGL_NO_CONTEXT;
static GLuint     g_prog = 0;
static GLint      g_u_res = -1;
static GLint      g_u_color = -1;
static GLint      g_a_pos = -1;
static int        g_gl_ready = 0;

static pthread_mutex_t g_ev_lock = PTHREAD_MUTEX_INITIALIZER;
static pc_event_t      g_ev_q[TOUCH_QUEUE_CAP];
static int             g_ev_head = 0;
static int             g_ev_tail = 0;

static const char* VERT_SRC =
    "attribute vec2 aPos;\n"
    "uniform vec2 uRes;\n"
    "void main() {\n"
    "  vec2 zeroToOne = aPos / max(uRes, vec2(1.0));\n"
    "  vec2 clip = zeroToOne * 2.0 - 1.0;\n"
    "  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);\n"
    "}\n";

static const char* FRAG_SRC =
    "precision mediump float;\n"
    "uniform vec4 uColor;\n"
    "void main() {\n"
    "  gl_FragColor = uColor;\n"
    "}\n";

static GLuint compile_shader(GLenum type, const char* src) {
    GLuint sh = glCreateShader(type);
    glShaderSource(sh, 1, &src, NULL);
    glCompileShader(sh);
    GLint ok = 0;
    glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        glDeleteShader(sh);
        return 0;
    }
    return sh;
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

static void shutdown_gl_locked(void) {
    if (g_display != EGL_NO_DISPLAY) {
        eglMakeCurrent(g_display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (g_prog) { glDeleteProgram(g_prog); g_prog = 0; }
        if (g_egl_ctx != EGL_NO_CONTEXT) { eglDestroyContext(g_display, g_egl_ctx); g_egl_ctx = EGL_NO_CONTEXT; }
        if (g_egl_surf != EGL_NO_SURFACE) { eglDestroySurface(g_display, g_egl_surf); g_egl_surf = EGL_NO_SURFACE; }
        eglTerminate(g_display);
        g_display = EGL_NO_DISPLAY;
    }
    g_gl_ready = 0;
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeSetSurface(
    JNIEnv* env, jobject thiz, jobject surface, jint width, jint height
) {
    (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    if (g_native_window) {
        ANativeWindow_release(g_native_window);
        g_native_window = NULL;
    }
    if (surface) {
        g_native_window = ANativeWindow_fromSurface(env, surface);
        g_surface_w = (int)width;
        g_surface_h = (int)height;
    } else {
        g_surface_w = 0;
        g_surface_h = 0;
    }
    pthread_mutex_unlock(&g_win_lock);
    push_ev(7 /* RESIZE */, 0, (float)width, (float)height);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeSurfaceDestroyed(
    JNIEnv* env, jobject thiz
) {
    (void)env;
    (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    shutdown_gl_locked();
    if (g_native_window) {
        ANativeWindow_release(g_native_window);
        g_native_window = NULL;
    }
    g_surface_w = 0;
    g_surface_h = 0;
    pthread_mutex_unlock(&g_win_lock);
    push_ev(1 /* QUIT */, 0, 0.0f, 0.0f);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeOnTouch(
    JNIEnv* env, jobject thiz, jint type, jint pointer_id, jfloat x, jfloat y
) {
    (void)env;
    (void)thiz;
    push_ev((int32_t)type, (int32_t)pointer_id, (float)x, (float)y);
}

/* Persistent GLES2 init (call on render thread) */
JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlInit(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    pthread_mutex_lock(&g_win_lock);
    if (!g_native_window) { pthread_mutex_unlock(&g_win_lock); return -1; }
    shutdown_gl_locked();

    g_display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (g_display == EGL_NO_DISPLAY || !eglInitialize(g_display, NULL, NULL)) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -2;
    }
    const EGLint attribs[] = {
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };
    EGLConfig cfg;
    EGLint num = 0;
    if (!eglChooseConfig(g_display, attribs, &cfg, 1, &num) || num < 1) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -3;
    }
    g_egl_surf = eglCreateWindowSurface(g_display, cfg, g_native_window, NULL);
    const EGLint ctx_attr[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    g_egl_ctx = eglCreateContext(g_display, cfg, EGL_NO_CONTEXT, ctx_attr);
    if (g_egl_surf == EGL_NO_SURFACE || g_egl_ctx == EGL_NO_CONTEXT) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -4;
    }
    if (!eglMakeCurrent(g_display, g_egl_surf, g_egl_surf, g_egl_ctx)) {
        shutdown_gl_locked(); pthread_mutex_unlock(&g_win_lock); return -5;
    }
    eglSwapInterval(g_display, 1); /* VSync */

    GLuint vs = compile_shader(GL_VERTEX_SHADER, VERT_SRC);
    GLuint fs = compile_shader(GL_FRAGMENT_SHADER, FRAG_SRC);
    g_prog = glCreateProgram();
    glAttachShader(g_prog, vs);
    glAttachShader(g_prog, fs);
    glLinkProgram(g_prog);
    glDeleteShader(vs);
    glDeleteShader(fs);

    g_a_pos   = glGetAttribLocation(g_prog, "aPos");
    g_u_res   = glGetUniformLocation(g_prog, "uRes");
    g_u_color = glGetUniformLocation(g_prog, "uColor");

    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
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
    glViewport(0, 0, g_surface_w > 0 ? g_surface_w : 1, g_surface_h > 0 ? g_surface_h : 1);
    glClearColor(r, g, b, a);
    glClear(GL_COLOR_BUFFER_BIT);
    glUseProgram(g_prog);
    glUniform2f(g_u_res, (float)g_surface_w, (float)g_surface_h);
    glEnableVertexAttribArray(g_a_pos);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillRect(
    JNIEnv* env, jobject thiz, jfloat x, jfloat y, jfloat w, jfloat h,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready) return;
    GLfloat verts[8] = {
        x, y,
        x + w, y,
        x, y + h,
        x + w, y + h
    };
    glUniform4f(g_u_color, r, g, b, a);
    glVertexAttribPointer(g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, verts);
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlFillCircle(
    JNIEnv* env, jobject thiz, jfloat cx, jfloat cy, jfloat radius,
    jfloat r, jfloat g, jfloat b, jfloat a
) {
    (void)env; (void)thiz;
    if (!g_gl_ready || radius <= 0.0f) return;
    GLfloat verts[(CIRCLE_SEGS + 2) * 2];
    verts[0] = cx;
    verts[1] = cy;
    for (int i = 0; i <= CIRCLE_SEGS; i++) {
        float ang = ((float)i / (float)CIRCLE_SEGS) * 6.2831853f;
        verts[(i + 1) * 2 + 0] = cx + cosf(ang) * radius;
        verts[(i + 1) * 2 + 1] = cy + sinf(ang) * radius;
    }
    glUniform4f(g_u_color, r, g, b, a);
    glVertexAttribPointer(g_a_pos, 2, GL_FLOAT, GL_FALSE, 0, verts);
    glDrawArrays(GL_TRIANGLE_FAN, 0, CIRCLE_SEGS + 2);
}

JNIEXPORT void JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeGlEndFrame(JNIEnv* env, jobject thiz) {
    (void)env; (void)thiz;
    if (!g_gl_ready || g_display == EGL_NO_DISPLAY || g_egl_surf == EGL_NO_SURFACE) return;
    eglSwapBuffers(g_display, g_egl_surf);
}

/* Keep old sanity test exported for backwards compatibility */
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
