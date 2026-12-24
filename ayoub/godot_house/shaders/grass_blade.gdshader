// Grass blade: darker at the root, lighter at the tip, swaying in the wind.
shader_type spatial;
render_mode cull_disabled;

uniform vec3 root_color : source_color = vec3(0.12, 0.25, 0.07);
uniform vec3 tip_color : source_color = vec3(0.45, 0.65, 0.22);
uniform float wind = 0.12;
varying float variation;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	variation = fract(sin(dot(floor(world.xz * 3.0), vec2(12.9, 78.2))) * 43758.5);
	float bend = (1.0 - UV.y);
	bend *= bend;
	float sway = sin(TIME * 1.7 + world.x * 0.6 + world.z * 0.4) + 0.4 * sin(TIME * 3.1 + world.z);
	VERTEX.x += sway * wind * bend;
	VERTEX.z += cos(TIME * 1.3 + world.x) * wind * 0.5 * bend;
}

void fragment() {
	ALBEDO = mix(root_color, tip_color, 1.0 - UV.y) * (0.85 + 0.3 * variation);
	ROUGHNESS = 0.9;
	BACKLIGHT = vec3(0.25, 0.35, 0.1);
}
