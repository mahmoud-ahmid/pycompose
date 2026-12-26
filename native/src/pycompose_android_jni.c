#include "pycompose_native.h"

#ifdef __ANDROID__
#include <jni.h>
#include <android/native_window.h>
#include <android/native_window_jni.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <pthread.h>
#include <string.h>

#define TOUCH_QUEUE_CAP 256

static pthread_mutex_t g_win_lock = PTHREAD_MUTEX_INITIALIZER;
static ANativeWindow*  g_native_window = NULL;
static int             g_surface_w = 0;
static int             g_surface_h = 0;

static pthread_mutex_t g_ev_lock = PTHREAD_MUTEX_INITIALIZER;
static pc_event_t      g_ev_q[TOUCH_QUEUE_CAP];
static int             g_ev_head = 0;
static int             g_ev_tail = 0;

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

/* Quick hardware GPU sanity clear (proves real EGL + OpenGL ES on ANativeWindow) */
JNIEXPORT jint JNICALL
Java_com_pystudio_app_SdlSurfaceActivity_nativeEglClearTest(
    JNIEnv* env, jobject thiz, jfloat r, jfloat g, jfloat b
) {
    (void)env;
    (void)thiz;
    int w = 0, h = 0;
    ANativeWindow* win = pc_android_get_window(&w, &h);
    if (!win) return -1;

    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (display == EGL_NO_DISPLAY) { ANativeWindow_release(win); return -2; }
    if (!eglInitialize(display, NULL, NULL)) { ANativeWindow_release(win); return -3; }

    const EGLint attribs[] = {
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };
    EGLConfig config;
    EGLint num_configs = 0;
    if (!eglChooseConfig(display, attribs, &config, 1, &num_configs) || num_configs < 1) {
        eglTerminate(display);
        ANativeWindow_release(win);
        return -4;
    }

    EGLSurface surf = eglCreateWindowSurface(display, config, win, NULL);
    const EGLint ctx_attribs[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    EGLContext ctx = eglCreateContext(display, config, EGL_NO_CONTEXT, ctx_attribs);
    if (surf == EGL_NO_SURFACE || ctx == EGL_NO_CONTEXT) {
        if (surf != EGL_NO_SURFACE) eglDestroySurface(display, surf);
        if (ctx != EGL_NO_CONTEXT) eglDestroyContext(display, ctx);
        eglTerminate(display);
        ANativeWindow_release(win);
        return -5;
    }

    eglMakeCurrent(display, surf, surf, ctx);
    glViewport(0, 0, w > 0 ? w : 1, h > 0 ? h : 1);
    glClearColor(r, g, b, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT);
    eglSwapBuffers(display, surf);

    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroyContext(display, ctx);
    eglDestroySurface(display, surf);
    eglTerminate(display);
    ANativeWindow_release(win);
    return 0;
}
#endif
