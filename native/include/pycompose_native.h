#ifndef PYCOMPOSE_NATIVE_H
#define PYCOMPOSE_NATIVE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int32_t type;      /* 0=none, 1=quit, 2=touch_down, 3=touch_up, 4=touch_move, 5=key_down, 6=key_up, 7=resize */
    int32_t id;        /* pointer/finger id or keycode */
    float x;
    float y;
    float dx;
    float dy;
} pc_event_t;

/* Lifecycle */
int pc_init(const char* title, int width, int height, int flags);
void pc_quit(void);
void pc_get_size(int* out_w, int* out_h);
double pc_get_time_ms(void);

/* Frame / Renderer (GPU accelerated) */
void pc_clear(uint8_t r, uint8_t g, uint8_t b, uint8_t a);
void pc_present(void);
void pc_set_draw_color(uint8_t r, uint8_t g, uint8_t b, uint8_t a);
void pc_fill_rect(float x, float y, float w, float h);
void pc_draw_rect(float x, float y, float w, float h);
void pc_draw_line(float x1, float y1, float x2, float y2);
void pc_fill_circle(float cx, float cy, float radius);

/* Textures / Sprites */
int pc_load_texture(const char* path, int* out_w, int* out_h);
void pc_free_texture(int tex_id);
void pc_draw_texture(int tex_id, float x, float y, float w, float h, float angle_deg, int flip_x, int flip_y);
void pc_set_texture_alpha(int tex_id, uint8_t alpha);

/* Text (TTF + UTF-8/Arabic ready via SDL2_ttf) */
int pc_load_font(const char* path, int pt_size);
void pc_free_font(int font_id);
int pc_draw_text(int font_id, const char* utf8, float x, float y, uint8_t r, uint8_t g, uint8_t b, uint8_t a);

/* Audio (SDL2_mixer) */
int pc_audio_init(void);
int pc_load_sound(const char* path);
int pc_play_sound(int sound_id, int loops);
int pc_load_music(const char* path);
int pc_play_music(int music_id, int loops);
void pc_stop_music(void);

/* Input / Events */
int pc_poll_event(pc_event_t* out_ev);

/* Error */
const char* pc_last_error(void);

#ifdef __cplusplus
}
#endif

#endif /* PYCOMPOSE_NATIVE_H */
