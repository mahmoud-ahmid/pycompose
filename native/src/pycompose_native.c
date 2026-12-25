#include "pycompose_native.h"

#include <SDL.h>
#include <SDL_image.h>
#include <SDL_ttf.h>
#include <SDL_mixer.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_TEXTURES 1024
#define MAX_FONTS    64
#define MAX_SOUNDS   128
#define MAX_MUSIC    32

typedef struct {
    SDL_Texture* tex;
    int w;
    int h;
} tex_slot_t;

static SDL_Window*   g_window   = NULL;
static SDL_Renderer* g_renderer = NULL;
static int           g_win_w    = 0;
static int           g_win_h    = 0;
static int           g_audio_ok = 0;
static char          g_err[512] = {0};

static tex_slot_t g_textures[MAX_TEXTURES];
static TTF_Font*  g_fonts[MAX_FONTS];
static Mix_Chunk* g_sounds[MAX_SOUNDS];
static Mix_Music* g_music[MAX_MUSIC];

static void set_err(const char* msg) {
    if (!msg) {
        g_err[0] = '\0';
        return;
    }
    snprintf(g_err, sizeof(g_err), "%s", msg);
}

const char* pc_last_error(void) {
    return g_err;
}

int pc_init(const char* title, int width, int height, int flags) {
    if (g_renderer) return 0;

    Uint32 sdl_flags = SDL_INIT_VIDEO | SDL_INIT_EVENTS | SDL_INIT_TIMER;
    if (SDL_Init(sdl_flags) != 0) {
        set_err(SDL_GetError());
        return -1;
    }

    int img_flags = IMG_INIT_PNG | IMG_INIT_JPG;
    if ((IMG_Init(img_flags) & img_flags) != img_flags) {
        set_err(IMG_GetError());
    }

    if (TTF_Init() != 0) {
        set_err(TTF_GetError());
    }

    Uint32 win_flags = SDL_WINDOW_SHOWN | SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI;
    if (flags & 1) win_flags |= SDL_WINDOW_FULLSCREEN_DESKTOP;

    g_window = SDL_CreateWindow(
        title ? title : "PyCompose",
        SDL_WINDOWPOS_CENTERED,
        SDL_WINDOWPOS_CENTERED,
        width > 0 ? width : 720,
        height > 0 ? height : 1280,
        win_flags
    );
    if (!g_window) {
        set_err(SDL_GetError());
        SDL_Quit();
        return -2;
    }

    g_renderer = SDL_CreateRenderer(
        g_window,
        -1,
        SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC
    );
    if (!g_renderer) {
        g_renderer = SDL_CreateRenderer(g_window, -1, SDL_RENDERER_ACCELERATED);
    }
    if (!g_renderer) {
        set_err(SDL_GetError());
        SDL_DestroyWindow(g_window);
        g_window = NULL;
        SDL_Quit();
        return -3;
    }

    SDL_SetRenderDrawBlendMode(g_renderer, SDL_BLENDMODE_BLEND);
    SDL_GetRendererOutputSize(g_renderer, &g_win_w, &g_win_h);
    set_err("");
    return 0;
}

void pc_quit(void) {
    for (int i = 0; i < MAX_TEXTURES; i++) {
        if (g_textures[i].tex) {
            SDL_DestroyTexture(g_textures[i].tex);
            g_textures[i].tex = NULL;
            g_textures[i].w = g_textures[i].h = 0;
        }
    }
    for (int i = 0; i < MAX_FONTS; i++) {
        if (g_fonts[i]) {
            TTF_CloseFont(g_fonts[i]);
            g_fonts[i] = NULL;
        }
    }
    for (int i = 0; i < MAX_SOUNDS; i++) {
        if (g_sounds[i]) {
            Mix_FreeChunk(g_sounds[i]);
            g_sounds[i] = NULL;
        }
    }
    for (int i = 0; i < MAX_MUSIC; i++) {
        if (g_music[i]) {
            Mix_FreeMusic(g_music[i]);
            g_music[i] = NULL;
        }
    }
    if (g_audio_ok) {
        Mix_CloseAudio();
        g_audio_ok = 0;
    }
    if (g_renderer) {
        SDL_DestroyRenderer(g_renderer);
        g_renderer = NULL;
    }
    if (g_window) {
        SDL_DestroyWindow(g_window);
        g_window = NULL;
    }
    TTF_Quit();
    IMG_Quit();
    SDL_Quit();
}

void pc_get_size(int* out_w, int* out_h) {
    if (g_renderer) {
        SDL_GetRendererOutputSize(g_renderer, &g_win_w, &g_win_h);
    }
    if (out_w) *out_w = g_win_w;
    if (out_h) *out_h = g_win_h;
}

double pc_get_time_ms(void) {
    static double freq = 0.0;
    if (freq == 0.0) freq = (double)SDL_GetPerformanceFrequency();
    return ((double)SDL_GetPerformanceCounter() * 1000.0) / freq;
}

void pc_clear(uint8_t r, uint8_t g, uint8_t b, uint8_t a) {
    if (!g_renderer) return;
    SDL_SetRenderDrawColor(g_renderer, r, g, b, a);
    SDL_RenderClear(g_renderer);
}

void pc_present(void) {
    if (!g_renderer) return;
    SDL_RenderPresent(g_renderer);
}

void pc_set_draw_color(uint8_t r, uint8_t g, uint8_t b, uint8_t a) {
    if (!g_renderer) return;
    SDL_SetRenderDrawColor(g_renderer, r, g, b, a);
}

void pc_fill_rect(float x, float y, float w, float h) {
    if (!g_renderer) return;
    SDL_FRect rc = { x, y, w, h };
    SDL_RenderFillRectF(g_renderer, &rc);
}

void pc_draw_rect(float x, float y, float w, float h) {
    if (!g_renderer) return;
    SDL_FRect rc = { x, y, w, h };
    SDL_RenderDrawRectF(g_renderer, &rc);
}

void pc_draw_line(float x1, float y1, float x2, float y2) {
    if (!g_renderer) return;
    SDL_RenderDrawLineF(g_renderer, x1, y1, x2, y2);
}

void pc_fill_circle(float cx, float cy, float radius) {
    if (!g_renderer || radius <= 0.0f) return;
    int r = (int)radius;
    for (int dy = -r; dy <= r; dy++) {
        int dx = (int)sqrtf((float)(r * r - dy * dy));
        SDL_RenderDrawLineF(g_renderer, cx - dx, cy + dy, cx + dx, cy + dy);
    }
}

int pc_load_texture(const char* path, int* out_w, int* out_h) {
    if (!g_renderer || !path) return -1;
    int slot = -1;
    for (int i = 0; i < MAX_TEXTURES; i++) {
        if (!g_textures[i].tex) { slot = i; break; }
    }
    if (slot < 0) {
        set_err("texture slots full");
        return -2;
    }
    SDL_Surface* surf = IMG_Load(path);
    if (!surf) {
        set_err(IMG_GetError());
        return -3;
    }
    SDL_Texture* tex = SDL_CreateTextureFromSurface(g_renderer, surf);
    int w = surf->w, h = surf->h;
    SDL_FreeSurface(surf);
    if (!tex) {
        set_err(SDL_GetError());
        return -4;
    }
    SDL_SetTextureBlendMode(tex, SDL_BLENDMODE_BLEND);
    g_textures[slot].tex = tex;
    g_textures[slot].w = w;
    g_textures[slot].h = h;
    if (out_w) *out_w = w;
    if (out_h) *out_h = h;
    return slot;
}

void pc_free_texture(int tex_id) {
    if (tex_id < 0 || tex_id >= MAX_TEXTURES) return;
    if (g_textures[tex_id].tex) {
        SDL_DestroyTexture(g_textures[tex_id].tex);
        g_textures[tex_id].tex = NULL;
        g_textures[tex_id].w = g_textures[tex_id].h = 0;
    }
}

void pc_draw_texture(int tex_id, float x, float y, float w, float h, float angle_deg, int flip_x, int flip_y) {
    if (!g_renderer || tex_id < 0 || tex_id >= MAX_TEXTURES || !g_textures[tex_id].tex) return;
    SDL_FRect dst = {
        x, y,
        w > 0.0f ? w : (float)g_textures[tex_id].w,
        h > 0.0f ? h : (float)g_textures[tex_id].h
    };
    SDL_RendererFlip flip = SDL_FLIP_NONE;
    if (flip_x) flip = (SDL_RendererFlip)(flip | SDL_FLIP_HORIZONTAL);
    if (flip_y) flip = (SDL_RendererFlip)(flip | SDL_FLIP_VERTICAL);
    SDL_RenderCopyExF(g_renderer, g_textures[tex_id].tex, NULL, &dst, (double)angle_deg, NULL, flip);
}

void pc_set_texture_alpha(int tex_id, uint8_t alpha) {
    if (tex_id < 0 || tex_id >= MAX_TEXTURES || !g_textures[tex_id].tex) return;
    SDL_SetTextureAlphaMod(g_textures[tex_id].tex, alpha);
}

int pc_load_font(const char* path, int pt_size) {
    if (!path || pt_size <= 0) return -1;
    int slot = -1;
    for (int i = 0; i < MAX_FONTS; i++) {
        if (!g_fonts[i]) { slot = i; break; }
    }
    if (slot < 0) {
        set_err("font slots full");
        return -2;
    }
    TTF_Font* font = TTF_OpenFont(path, pt_size);
    if (!font) {
        set_err(TTF_GetError());
        return -3;
    }
    g_fonts[slot] = font;
    return slot;
}

void pc_free_font(int font_id) {
    if (font_id < 0 || font_id >= MAX_FONTS) return;
    if (g_fonts[font_id]) {
        TTF_CloseFont(g_fonts[font_id]);
        g_fonts[font_id] = NULL;
    }
}

int pc_draw_text(int font_id, const char* utf8, float x, float y, uint8_t r, uint8_t g, uint8_t b, uint8_t a) {
    if (!g_renderer || !utf8 || font_id < 0 || font_id >= MAX_FONTS || !g_fonts[font_id]) return -1;
    SDL_Color col = { r, g, b, a };
    SDL_Surface* surf = TTF_RenderUTF8_Blended(g_fonts[font_id], utf8, col);
    if (!surf) {
        set_err(TTF_GetError());
        return -2;
    }
    SDL_Texture* tex = SDL_CreateTextureFromSurface(g_renderer, surf);
    float w = (float)surf->w;
    float h = (float)surf->h;
    SDL_FreeSurface(surf);
    if (!tex) {
        set_err(SDL_GetError());
        return -3;
    }
    SDL_FRect dst = { x, y, w, h };
    SDL_RenderCopyF(g_renderer, tex, NULL, &dst);
    SDL_DestroyTexture(tex);
    return 0;
}

int pc_audio_init(void) {
    if (g_audio_ok) return 0;
    if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) {
        set_err(SDL_GetError());
        return -1;
    }
    if (Mix_OpenAudio(44100, MIX_DEFAULT_FORMAT, 2, 2048) < 0) {
        set_err(Mix_GetError());
        return -2;
    }
    g_audio_ok = 1;
    return 0;
}

int pc_load_sound(const char* path) {
    if (!g_audio_ok && pc_audio_init() != 0) return -1;
    int slot = -1;
    for (int i = 0; i < MAX_SOUNDS; i++) {
        if (!g_sounds[i]) { slot = i; break; }
    }
    if (slot < 0) return -2;
    Mix_Chunk* chunk = Mix_LoadWAV(path);
    if (!chunk) {
        set_err(Mix_GetError());
        return -3;
    }
    g_sounds[slot] = chunk;
    return slot;
}

int pc_play_sound(int sound_id, int loops) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS || !g_sounds[sound_id]) return -1;
    return Mix_PlayChannel(-1, g_sounds[sound_id], loops);
}

int pc_load_music(const char* path) {
    if (!g_audio_ok && pc_audio_init() != 0) return -1;
    int slot = -1;
    for (int i = 0; i < MAX_MUSIC; i++) {
        if (!g_music[i]) { slot = i; break; }
    }
    if (slot < 0) return -2;
    Mix_Music* mus = Mix_LoadMUS(path);
    if (!mus) {
        set_err(Mix_GetError());
        return -3;
    }
    g_music[slot] = mus;
    return slot;
}

int pc_play_music(int music_id, int loops) {
    if (music_id < 0 || music_id >= MAX_MUSIC || !g_music[music_id]) return -1;
    return Mix_PlayMusic(g_music[music_id], loops);
}

void pc_stop_music(void) {
    if (g_audio_ok) Mix_HaltMusic();
}

int pc_poll_event(pc_event_t* out_ev) {
    if (!out_ev) return 0;
    SDL_Event ev;
    while (SDL_PollEvent(&ev)) {
        memset(out_ev, 0, sizeof(*out_ev));
        switch (ev.type) {
            case SDL_QUIT:
                out_ev->type = 1;
                return 1;
            case SDL_FINGERDOWN:
                out_ev->type = 2;
                out_ev->id = (int32_t)ev.tfinger.fingerId;
                out_ev->x = ev.tfinger.x * (float)g_win_w;
                out_ev->y = ev.tfinger.y * (float)g_win_h;
                return 1;
            case SDL_FINGERUP:
                out_ev->type = 3;
                out_ev->id = (int32_t)ev.tfinger.fingerId;
                out_ev->x = ev.tfinger.x * (float)g_win_w;
                out_ev->y = ev.tfinger.y * (float)g_win_h;
                return 1;
            case SDL_FINGERMOTION:
                out_ev->type = 4;
                out_ev->id = (int32_t)ev.tfinger.fingerId;
                out_ev->x = ev.tfinger.x * (float)g_win_w;
                out_ev->y = ev.tfinger.y * (float)g_win_h;
                out_ev->dx = ev.tfinger.dx * (float)g_win_w;
                out_ev->dy = ev.tfinger.dy * (float)g_win_h;
                return 1;
            case SDL_KEYDOWN:
                out_ev->type = 5;
                out_ev->id = (int32_t)ev.key.keysym.sym;
                return 1;
            case SDL_KEYUP:
                out_ev->type = 6;
                out_ev->id = (int32_t)ev.key.keysym.sym;
                return 1;
            case SDL_WINDOWEVENT:
                if (ev.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) {
                    SDL_GetRendererOutputSize(g_renderer, &g_win_w, &g_win_h);
                    out_ev->type = 7;
                    out_ev->x = (float)g_win_w;
                    out_ev->y = (float)g_win_h;
                    return 1;
                }
                break;
            default:
                break;
        }
    }
    return 0;
}
