struct Uniforms {
    viewport: vec2<f32>,
    _pad: vec2<f32>,
};

@group(0) @binding(0)
var<uniform> uniforms: Uniforms;

struct InstanceIn {
    @location(0) rect: vec4<f32>,   // x, y, width, height
    @location(1) color: vec4<f32>,  // r, g, b, a
    @location(2) radius: f32,
};

struct VertexOut {
    @builtin(position) clip_pos: vec4<f32>,
    @location(0) local_pos: vec2<f32>,
    @location(1) size: vec2<f32>,
    @location(2) color: vec4<f32>,
    @location(3) radius: f32,
};

@vertex
fn vs_main(@builtin(vertex_index) vid: u32, inst: InstanceIn) -> VertexOut {
    var quad = array<vec2<f32>, 6>(
        vec2<f32>(0.0, 0.0), vec2<f32>(1.0, 0.0), vec2<f32>(0.0, 1.0),
        vec2<f32>(1.0, 0.0), vec2<f32>(1.0, 1.0), vec2<f32>(0.0, 1.0)
    );
    let uv = quad[vid];
    let px = inst.rect.xy + uv * inst.rect.zw;
    let ndc = vec2<f32>(
        (px.x / uniforms.viewport.x) * 2.0 - 1.0,
        1.0 - (px.y / uniforms.viewport.y) * 2.0
    );

    var out: VertexOut;
    out.clip_pos = vec4<f32>(ndc, 0.0, 1.0);
    out.local_pos = uv * inst.rect.zw;
    out.size = inst.rect.zw;
    out.color = inst.color;
    out.radius = inst.radius;
    return out;
}

fn sdf_rounded_box(p: vec2<f32>, b: vec2<f32>, r: f32) -> f32 {
    let q = abs(p) - b + vec2<f32>(r);
    return length(max(q, vec2<f32>(0.0))) + min(max(q.x, q.y), 0.0) - r;
}

@fragment
fn fs_main(in: VertexOut) -> @location(0) vec4<f32> {
    let half_size = in.size * 0.5;
    let p = in.local_pos - half_size;
    let r = min(in.radius, min(half_size.x, half_size.y));
    let d = sdf_rounded_box(p, half_size, r);
    let aa = 1.0 - smoothstep(-0.75, 0.75, d);
    return vec4<f32>(in.color.rgb, in.color.a * aa);
}
