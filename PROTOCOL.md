# PyCompose Binary Wire Protocol (`v4`)

`pycompose.native.NativeEngine` communicates with the **PyStudio** Android host over a local TCP socket using **big-endian (`!`)** packed binary messages (`struct.pack`).

## Discovery

The host writes a UTF-8 comma-separated file at:

```text
${PYSTUDIO_ENV_DIR}/pycompose_gpu.info
```

Format: `<port>,<width_px>,<height_px>` (for example, `43210,1080,2179`).  
If `PYSTUDIO_ENV_DIR` is unset, `NativeEngine._info_path()` falls back to `../pycompose_gpu.info` relative to `PYTHONHOME` (or `cwd`).

The client connects to `127.0.0.1:<port>` (falling back to `::1:<port>`) with `TCP_NODELAY`.

## Client → Host Opcodes

All multi-byte values are network byte order (big-endian, `!`). Colors are normalized floats in `[0.0, 1.0]`.

| Opcode | Name | `struct` format | Fields (after `uint8` opcode) |
|---:|---|---|---|
| `1` | `clear` | `!B4f` | `r, g, b, a` |
| `2` | `fill_rect` | `!B8f` | `x, y, w, h, r, g, b, a` |
| `3` | `fill_circle` | `!B7f` | `cx, cy, radius, r, g, b, a` |
| `4` | `present` | `!B` | *(flushes buffered frame and triggers host reply)* |
| `5` | `quit` | `!B` | *(sent directly on socket close)* |
| `6` | `line` | `!B9f` | `x1, y1, x2, y2, thickness, r, g, b, a` |
| `7` | `fill_triangle` | `!B10f` | `x1, y1, x2, y2, x3, y3, r, g, b, a` |
| `8` | `fill_round_rect` | `!B9f` | `x, y, w, h, radius, r, g, b, a` |
| `9` | `load_texture` | `!B3i` + raw bytes | `tex_id, width, height`, followed by `width * height * 4` RGBA bytes |
| `10` | `draw_texture` | `!Bi6f` | `tex_id, x, y, w, h, angle_deg, alpha` |
| `11` | `delete_texture` | `!Bi` | `tex_id` |
| `12` | `draw_text` | `!B7fi` + UTF-8 bytes | `x, y, size_px, r, g, b, a, byte_len`, followed by `byte_len` UTF-8 bytes (max 4096) |
| `13` | `begin_3d` | `!B7f` | `fov_deg, cam_x, cam_y, cam_z, tx, ty, tz` |
| `14` | `draw_box_3d` | `!B13f` | `x, y, z, sx, sy, sz, rx, ry, rz, r, g, b, a` |
| `15` | `end_3d` | `!B` | *(none)* |
| `16` | `set_fog` | `!B5f` | `r, g, b, start, end` (`0,0,0,0,0` disables fog) |
| `17` | `upload_mesh` | `!B2i` + `!{n}f` | `mesh_id, float_count`, followed by `float_count` floats (stride 8: `px,py,pz,nx,ny,nz,u,v`) |
| `18` | `draw_mesh` | `!B2i13f` | `mesh_id, tex_id, x, y, z, sx, sy, sz, rx, ry, rz, r, g, b, a` |
| `19` | `delete_mesh` | `!Bi` | `mesh_id` |
| `20` | `set_orientation` | `!Bi` | `mode` (`0=auto`, `1=portrait`, `2=landscape`) |
| `21` | `load_texture_repeat` | `!B3i` + raw bytes | `tex_id, width, height`, followed by `width * height * 4` RGBA bytes |
| `22` | `load_sound` | `!B2i` + UTF-8 bytes | `sound_id, byte_len`, followed by `byte_len` UTF-8 path bytes (max 2048) |
| `23` | `play_sound` | `!Bi2fi` | `sound_id, volume, rate, loop` |
| `24` | `stop_sound` | `!Bi` | `sound_id` |
| `25` | `unload_sound` | `!Bi` | `sound_id` |
| `26` | `set_sun` | `!B3f` | `x, y, z` |
| `27` | `draw_sky` | `!Bf` | `time_sec` |
| `28` | `begin_shadow` | `!B4f` | `cx, cy, cz, half_extent` |
| `29` | `end_shadow` | `!B` | *(none)* |
| `30` | `draw_mesh_normal` | `!B3i13f` | `mesh_id, tex_id, normal_tex_id, x, y, z, sx, sy, sz, rx, ry, rz, r, g, b, a` |

## Host → Client Reply (after opcode `4` / `present`)

1. **Frame Header** (`!3i`, 12 bytes):
   - `width` (`int32`)
   - `height` (`int32`)
   - `event_count` (`int32`)
2. **Events** (`event_count` × `!2i2f`, 16 bytes each):
   - `type` (`int32`): `0=NONE`, `1=QUIT`, `2=TOUCH_DOWN`, `3=TOUCH_UP`, `4=TOUCH_MOVE`, `5=KEY_DOWN`, `6=KEY_UP`, `7=RESIZE`
   - `id` (`int32`): pointer/finger ID or keycode
   - `x` (`float32`)
   - `y` (`float32`)
