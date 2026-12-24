// TV picture without video files: each channel is a different animated
// pattern; input CAMERA shows a grainy black & white "door camera" image.
shader_type spatial;
render_mode unshaded;

uniform float power = 0.0;
uniform float channel = 1.0;
uniform float camera = 0.0;

float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void fragment() {
	vec2 uv = UV;
	float t = TIME;
	vec3 c;
	float ch = channel;
	if (camera > 0.5) {
		float g = 0.35 + 0.35 * smoothstep(0.2, 0.8, uv.y) + 0.15 * h(uv * 300.0 + t);
		float door = step(0.35, uv.x) * step(uv.x, 0.65) * step(0.15, uv.y);
		g = mix(g, 0.15, door * 0.7);
		c = vec3(g) * vec3(0.8, 1.0, 0.8);
	} else if (mod(ch, 3.0) < 0.5) {
		c = 0.5 + 0.5 * cos(t * 0.8 + uv.xyx * 3.0 + vec3(0.0, 2.0, 4.0));
	} else if (mod(ch, 3.0) < 1.5) {
		float bars = floor(uv.x * 7.0 + sin(t) * 0.3);
		c = 0.5 + 0.5 * cos(bars * 0.9 + vec3(0.0, 2.1, 4.2));
	} else {
		vec2 p = uv * 2.0 - 1.0;
		float r = length(p + 0.3 * vec2(sin(t * 0.7), cos(t * 0.5)));
		c = mix(vec3(0.1, 0.3, 0.6), vec3(1.0, 0.7, 0.3), smoothstep(0.6, 0.0, r));
	}
	c *= 0.92 + 0.08 * sin(uv.y * 400.0);
	ALBEDO = c * power;
	EMISSION = c * power * 1.4;
}
