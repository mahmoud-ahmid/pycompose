#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "pycompose_native.h"

static PyObject* py_init(PyObject* self, PyObject* args) {
    const char* title = "PyCompose";
    int w = 720, h = 1280, flags = 1;
    if (!PyArg_ParseTuple(args, "|siii", &title, &w, &h, &flags)) return NULL;
    int rc = pc_init(title, w, h, flags);
    if (rc != 0) {
        PyErr_Format(PyExc_RuntimeError, "pc_init failed (%d): %s", rc, pc_last_error());
        return NULL;
    }
    Py_RETURN_NONE;
}

static PyObject* py_quit(PyObject* self, PyObject* args) {
    pc_quit();
    Py_RETURN_NONE;
}

static PyObject* py_get_size(PyObject* self, PyObject* args) {
    int w = 0, h = 0;
    pc_get_size(&w, &h);
    return Py_BuildValue("(ii)", w, h);
}

static PyObject* py_time_ms(PyObject* self, PyObject* args) {
    return PyFloat_FromDouble(pc_get_time_ms());
}

static PyObject* py_clear(PyObject* self, PyObject* args) {
    int r, g, b, a = 255;
    if (!PyArg_ParseTuple(args, "iii|i", &r, &g, &b, &a)) return NULL;
    pc_clear((uint8_t)r, (uint8_t)g, (uint8_t)b, (uint8_t)a);
    Py_RETURN_NONE;
}

static PyObject* py_present(PyObject* self, PyObject* args) {
    pc_present();
    Py_RETURN_NONE;
}

static PyObject* py_set_color(PyObject* self, PyObject* args) {
    int r, g, b, a = 255;
    if (!PyArg_ParseTuple(args, "iii|i", &r, &g, &b, &a)) return NULL;
    pc_set_draw_color((uint8_t)r, (uint8_t)g, (uint8_t)b, (uint8_t)a);
    Py_RETURN_NONE;
}

static PyObject* py_fill_rect(PyObject* self, PyObject* args) {
    float x, y, w, h;
    if (!PyArg_ParseTuple(args, "ffff", &x, &y, &w, &h)) return NULL;
    pc_fill_rect(x, y, w, h);
    Py_RETURN_NONE;
}

static PyObject* py_draw_rect(PyObject* self, PyObject* args) {
    float x, y, w, h;
    if (!PyArg_ParseTuple(args, "ffff", &x, &y, &w, &h)) return NULL;
    pc_draw_rect(x, y, w, h);
    Py_RETURN_NONE;
}

static PyObject* py_draw_line(PyObject* self, PyObject* args) {
    float x1, y1, x2, y2;
    if (!PyArg_ParseTuple(args, "ffff", &x1, &y1, &x2, &y2)) return NULL;
    pc_draw_line(x1, y1, x2, y2);
    Py_RETURN_NONE;
}

static PyObject* py_fill_circle(PyObject* self, PyObject* args) {
    float cx, cy, r;
    if (!PyArg_ParseTuple(args, "fff", &cx, &cy, &r)) return NULL;
    pc_fill_circle(cx, cy, r);
    Py_RETURN_NONE;
}

static PyObject* py_load_texture(PyObject* self, PyObject* args) {
    const char* path;
    int w = 0, h = 0;
    if (!PyArg_ParseTuple(args, "s", &path)) return NULL;
    int tid = pc_load_texture(path, &w, &h);
    if (tid < 0) {
        PyErr_Format(PyExc_RuntimeError, "load_texture failed (%d): %s", tid, pc_last_error());
        return NULL;
    }
    return Py_BuildValue("(iii)", tid, w, h);
}

static PyObject* py_free_texture(PyObject* self, PyObject* args) {
    int tid;
    if (!PyArg_ParseTuple(args, "i", &tid)) return NULL;
    pc_free_texture(tid);
    Py_RETURN_NONE;
}

static PyObject* py_draw_texture(PyObject* self, PyObject* args) {
    int tid, fx = 0, fy = 0;
    float x, y, w = 0.0f, h = 0.0f, angle = 0.0f;
    if (!PyArg_ParseTuple(args, "iff|fffii", &tid, &x, &y, &w, &h, &angle, &fx, &fy)) return NULL;
    pc_draw_texture(tid, x, y, w, h, angle, fx, fy);
    Py_RETURN_NONE;
}

static PyObject* py_load_font(PyObject* self, PyObject* args) {
    const char* path;
    int size = 28;
    if (!PyArg_ParseTuple(args, "s|i", &path, &size)) return NULL;
    int fid = pc_load_font(path, size);
    if (fid < 0) {
        PyErr_Format(PyExc_RuntimeError, "load_font failed (%d): %s", fid, pc_last_error());
        return NULL;
    }
    return PyLong_FromLong(fid);
}

static PyObject* py_draw_text(PyObject* self, PyObject* args) {
    int fid, r = 255, g = 255, b = 255, a = 255;
    const char* text;
    float x, y;
    if (!PyArg_ParseTuple(args, "isff|iiii", &fid, &text, &x, &y, &r, &g, &b, &a)) return NULL;
    int rc = pc_draw_text(fid, text, x, y, (uint8_t)r, (uint8_t)g, (uint8_t)b, (uint8_t)a);
    return PyLong_FromLong(rc);
}

static PyObject* py_load_sound(PyObject* self, PyObject* args) {
    const char* path;
    if (!PyArg_ParseTuple(args, "s", &path)) return NULL;
    int sid = pc_load_sound(path);
    if (sid < 0) {
        PyErr_Format(PyExc_RuntimeError, "load_sound failed (%d): %s", sid, pc_last_error());
        return NULL;
    }
    return PyLong_FromLong(sid);
}

static PyObject* py_play_sound(PyObject* self, PyObject* args) {
    int sid, loops = 0;
    if (!PyArg_ParseTuple(args, "i|i", &sid, &loops)) return NULL;
    return PyLong_FromLong(pc_play_sound(sid, loops));
}

static PyObject* py_poll_events(PyObject* self, PyObject* args) {
    PyObject* list = PyList_New(0);
    if (!list) return NULL;
    pc_event_t ev;
    while (pc_poll_event(&ev)) {
        PyObject* tup = Py_BuildValue("(iiffff)", ev.type, ev.id, ev.x, ev.y, ev.dx, ev.dy);
        if (!tup || PyList_Append(list, tup) < 0) {
            Py_XDECREF(tup);
            Py_DECREF(list);
            return NULL;
        }
        Py_DECREF(tup);
    }
    return list;
}

static PyObject* py_last_error(PyObject* self, PyObject* args) {
    return PyUnicode_FromString(pc_last_error());
}

static PyMethodDef pycompose_methods[] = {
    {"init",         py_init,         METH_VARARGS, "Init SDL2 window and GPU renderer"},
    {"quit",         py_quit,         METH_NOARGS,  "Shutdown engine"},
    {"size",         py_get_size,     METH_NOARGS,  "Get renderer output size"},
    {"time_ms",      py_time_ms,      METH_NOARGS,  "Monotonic time in ms"},
    {"clear",        py_clear,        METH_VARARGS, "Clear screen RGBA"},
    {"present",      py_present,      METH_NOARGS,  "Present frame"},
    {"color",        py_set_color,    METH_VARARGS, "Set draw color RGBA"},
    {"fill_rect",    py_fill_rect,    METH_VARARGS, "Draw filled rect"},
    {"draw_rect",    py_draw_rect,    METH_VARARGS, "Draw outline rect"},
    {"line",         py_draw_line,    METH_VARARGS, "Draw line"},
    {"fill_circle",  py_fill_circle,  METH_VARARGS, "Draw filled circle"},
    {"load_texture", py_load_texture, METH_VARARGS, "Load image texture"},
    {"free_texture", py_free_texture, METH_VARARGS, "Free texture"},
    {"draw_texture", py_draw_texture, METH_VARARGS, "Draw texture"},
    {"load_font",    py_load_font,    METH_VARARGS, "Load TTF font"},
    {"draw_text",    py_draw_text,    METH_VARARGS, "Draw UTF-8 text"},
    {"load_sound",   py_load_sound,   METH_VARARGS, "Load audio chunk"},
    {"play_sound",   py_play_sound,   METH_VARARGS, "Play audio chunk"},
    {"poll_events",  py_poll_events,  METH_NOARGS,  "Poll native events list"},
    {"last_error",   py_last_error,   METH_NOARGS,  "Get last error string"},
    {NULL, NULL, 0, NULL}
};

static int pycompose_exec(PyObject* mod) {
#ifdef Py_MOD_GIL_NOT_USED
    PyUnstable_Module_SetGIL(mod, Py_MOD_GIL_NOT_USED);
#endif
    return 0;
}

static PyModuleDef_Slot pycompose_slots[] = {
    {Py_mod_exec, pycompose_exec},
#ifdef Py_MOD_GIL_NOT_USED
    {Py_mod_gil, Py_MOD_GIL_NOT_USED},
#endif
    {0, NULL}
};

static struct PyModuleDef pycompose_module = {
    PyModuleDef_HEAD_INIT,
    "_pycompose",
    "PyCompose native CPython extension (SDL2/GLES, zero ctypes)",
    0,
    pycompose_methods,
    pycompose_slots
};

PyMODINIT_FUNC PyInit__pycompose(void) {
    return PyModuleDef_Init(&pycompose_module);
}
