// Lawn: two greens mixed with noise, darker patches, no texture files.
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 green_a : source_color = vec3(0.23, 0.42, 0.14);
uniform vec3 green_b : source_color = vec3(0.38, 0.55, 0.20);
uniform vec3 dry : source_color = vec3(0.50, 0.50, 0.28);

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float big = fbm(wpos.xz * 0.08);
	float small = fbm(wpos.xz * 2.5);
	float blades = vnoise(wpos.xz * 60.0);
	vec3 c = mix(green_a, green_b, small);
	c = mix(c, dry, smoothstep(0.55, 0.8, big) * 0.5);
	c *= 0.85 + 0.25 * blades;
	ALBEDO = c;
	ROUGHNESS = 0.95;
	SPECULAR = 0.2;
}
