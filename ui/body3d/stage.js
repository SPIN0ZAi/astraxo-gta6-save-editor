// Body Editor stage (Trial, 2026-12-16). Astra XO, GPL-3.0.
// The live figure of the Body Editor: our own figure (MakeHuman base mesh, CC0, reworked in tools/body3d), drawn with
// three.js (vendored 0.170, MIT). Nothing here comes from the game's files or from Save Garage's models.
//
//   const stage = await create({base, words, reduced})   throws Error('webgl' | 'data' | 'module')
//   stage.el, mount(parent), who(0|1), set(values, {now}), before(values|null), compare('off'|'ghost'|'split'),
//   hair(spec), beard(spec), brows(spec), view(name, {now}), turn(deg), spin(on), pose(name), dots(list), focus(name, {turn}),
//   value(name, text), tape(on), measure(), sculpt(on), snapshot(opts) -> Promise<Blob>, on(event, fn), stats(), dispose()
// Units: decimetres (the body file's own), y up, z to the figure's front, x to the figure's left. The feet stand at y = 0.
import {load, Shape} from './core.js';
import {Ink} from './ink.js';

let THREE = null;
const DEG = Math.PI / 180, WHO = ['lucia', 'jason'], POSES = ['relaxed', 'strong', 'proud', 'open'];
// What is put on a figure, from the skin outwards. A layer: dress(geometry, who) adds its attributes to the skin, patch(shader) its lines,
// mount(figure) its meshes; follow(shape) after the body changed; step(dt, t) -> true while it moves; dispose(). Static none(shader): the same names, doing nothing.
const LAYERS = {ink: Ink};   // 1.2.7: tattoos; make-up, clothes and things come with Lucia's extras
const VIEWS = ['full', 'face', 'upper', 'waist', 'legs', 'arms', 'back'];
const WORDS = {stage: 'Body figure. Drag to turn it, use the wheel to zoom.', before: 'Before', after: 'After', split: 'Move to compare',
  waist: 'Waist', hips: 'Hips', chest: 'Chest', thigh: 'Thigh', arm: 'Upper arm', cm: 'cm', onFigure: 'on this figure'};
const TORSO = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r'];
const FINGERS = ['index', 'middle', 'ring', 'pinky'];
// lip: tint and how much of it shows; nail: a slightly lighter skin, not a varnish
const TONE = {lucia: {skin: 0xa8785e, lip: 0x8f5450, lipK: 0.62, brow: 0x3a281d, iris: 0x4a2a16, cloth: 0x1d1924, sheen: 0x8c87a0, nail: 0xc2957f, blush: 0.5},
  jason: {skin: 0xb08670, lip: 0x9a6a5c, lipK: 0.35, brow: 0x34261c, iris: 0x4d5a3c, cloth: 0x1b1e26, sheen: 0x80869a, nail: 0xc49e88, blush: 0.2}};
const dataCache = new Map();
const HAIR_KINDS = ['hair', 'beard', 'brows', 'lashes'], LASHES = {id: 'default.lashes', root: '#2a1c14', tip: '#45322a'}, NONE = [];
const BOX_BONES = ['head', 'hand_l', 'hand_r', 'foot_l', 'foot_r', 'upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r', 'pelvis'];
const SIDES = [['l', 1, 0], ['r', -1, 1]];

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const smooth = t => t * t * (3 - 2 * t);
// a critically damped spring for one number: s = {x, v}; returns true while it moves
function spring(s, to, w, dt) {
  const y = s.x - to, j = s.v + w * y, e = Math.exp(-w * dt);
  s.x = to + (y + j * dt) * e; s.v = (s.v - w * j * dt) * e;
  if (Math.abs(s.x - to) < 1e-4 && Math.abs(s.v) < 1e-3) { s.x = to; s.v = 0; return false; }
  return true;
}
const wrapPi = a => Math.atan2(Math.sin(a), Math.cos(a));

// ---------------------------------------------------------------------------------------------------------------------
// GLSL pieces
const NOISE = /* glsl */`
float b3h(vec3 p){ p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float b3n(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(b3h(i), b3h(i + vec3(1,0,0)), f.x), mix(b3h(i + vec3(0,1,0)), b3h(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(b3h(i + vec3(0,0,1)), b3h(i + vec3(1,0,1)), f.x), mix(b3h(i + vec3(0,1,1)), b3h(i + vec3(1,1,1)), f.x), f.y), f.z); }
`;
const SKIN_PARS = /* glsl */`
uniform float uTime, uFade, uFadeDir, uGlowAmt, uScanT, uBrow, uBlush, uDim, uLipK;
uniform vec2 uScanY, uFadeY;
uniform float uHemY[48];
uniform vec3 uHemC;
uniform vec3 uGlowCol, uSkin, uCloth, uSheen, uLip, uBrowCol, uNailCol; uniform vec2 uSport;
uniform vec4 uEye, uMouth, uFace;
varying float vAo, vGlow, vNail, vHemM;
varying vec2 vGarm;
varying vec3 vRest, vRestN;
float gSkin = 1.0, gCloth = 0.0, gRough = 0.5, gLipM = 0.0, gNailM = 0.0, gRimM = 1.0;
vec2 gDH = vec2(0.0);
${NOISE}
vec3 b3Bump(vec3 surf, vec3 n, vec2 dh, float face){
  vec3 sx = dFdx(surf), sy = dFdy(surf), r1 = cross(sy, n), r2 = cross(n, sx);
  float det = dot(sx, r1) * face; vec3 g = sign(det) * (dh.x * r1 + dh.y * r2);
  return normalize(abs(det) * n - g); }
// the change between the figures: a fine screen-door crossfade (each pixel shows the old or the new figure, never both)
float b3Wipe(vec3 rp){
  vec2 q = floor(gl_FragCoord.xy);
  float h = fract(52.9829189 * fract(dot(q, vec2(0.06711056, 0.00583715))));   // interleaved gradient noise
  return uFadeDir > 0.0 ? uFade - h : h - (1.0 - uFade); }
`;

function skinMaterial(U, opts = {}) {
  const m = new THREE.MeshPhysicalMaterial({color: 0xffffff, roughness: 0.5, metalness: 0, sheen: 1, sheenRoughness: 0.5,
    sheenColor: 0xffffff, specularIntensity: 0.62, ior: 1.42});
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
attribute float ao, glowA, glowB, nail, hemM; attribute vec2 garm; uniform float uGlowMix;
varying float vAo, vGlow, vNail, vHemM; varying vec2 vGarm; varying vec3 vRest, vRestN;`)
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nvRestN = objectNormal;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position; vAo = ao; vGarm = garm; vGlow = mix(glowA, glowB, uGlowMix); vNail = nail; vHemM = hemM;');
    const pars = THREE.ShaderChunk.lights_physical_pars_fragment.replace(
      'reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );',
      // skin lets light through a little: the red channel wraps further round the shadow line than green and blue
      `float b3s = 1.0 - (max(directLight.color.r, max(directLight.color.g, directLight.color.b)) - min(directLight.color.r, min(directLight.color.g, directLight.color.b))) / max(1e-3, max(directLight.color.r, max(directLight.color.g, directLight.color.b)));
      vec3 b3w = vec3(0.62, 0.26, 0.17) * gSkin * b3s * b3s;
      vec3 b3l = clamp((vec3(dot(geometryNormal, directLight.direction)) + b3w) / (1.0 + b3w), 0.0, 1.0);
      reflectedLight.directDiffuse += directLight.color * b3rk * b3l * BRDF_Lambert( material.diffuseColor );`)
      // a light from behind (the rims) only touches the outline, and never the creases (armpits, nostrils, the inner arms)
      .replace('vec3 irradiance = dotNL * directLight.color;', `float b3rb = smoothstep(-0.05, -0.55, dot(directLight.direction, geometryViewDir));
      float b3rk = mix(1.0, gRimM * min(1.0, pow(1.0 - saturate(dot(geometryNormal, geometryViewDir)), 3.0) * 1.4), b3rb);
      vec3 irradiance = dotNL * directLight.color * b3rk;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + SKIN_PARS)
      .replace('#include <lights_physical_pars_fragment>', pars)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
if (uFade < 0.999 && b3Wipe(vRest) < 0.0) discard;`)
      .replace('#include <color_fragment>', `#include <color_fragment>
{
  vec3 rp = vRest, rn = normalize(vRestN); float ax = abs(rp.x);
  float gTop = vGarm.x;
  if (uHemC.z > 0.5 && vHemM > 0.001) {   // the top's lower hem from its smooth curve
    float hu = (atan(rp.x - uHemC.x, rp.y * 0.0 + rp.z - uHemC.y) / 6.2832 + 0.5) * 48.0, hf = fract(hu);
    int h0 = int(floor(hu)) % 48, h1 = (h0 + 1) % 48;
    gTop = mix(gTop, rp.y - mix(uHemY[h0], uHemY[h1], hf), vHemM);
  }
  float g = max(gTop - uSport.x, vGarm.y - uSport.y), fw = max(fwidth(g), 1e-4);      // uSport: 0 = the sports top / the shorts are on, 9 = something else covers them
  gCloth = smoothstep(-fw, fw, g); gSkin = 1.0 - gCloth;
  // skin: a little uneven, warmer where it is thin
  vec3 skin = uSkin * (0.95 + 0.09 * b3n(rp * 5.0) + 0.03 * b3n(rp * 23.0));
  float ex = uEye.x, ey = uEye.y, ez = uEye.z, er = uEye.w;
  // cheeks and nose: a touch of red
  float face = smoothstep(ey - 2.0, ey - 1.4, rp.y) * step(0.0, rn.z);
  float cheek = exp(-pow(length(vec2(ax - ex * 1.35, rp.y - (ey - 0.55))) / 0.36, 2.0)) * face;
  float nose = exp(-pow(length(vec2(ax, rp.y - (ey - 0.33))) / 0.16, 2.0)) * face;
  skin = mix(skin, skin * vec3(1.1, 0.8, 0.78), clamp(cheek * uBlush + nose * 0.35, 0.0, 1.0) * 0.5);
  // lips: uMouth = (mouth line y, top of the upper lip, bottom of the lower lip, half width)
  float ly = rp.y - uMouth.x, lh = ly > 0.0 ? uMouth.y - uMouth.x : uMouth.x - uMouth.z;
  float lw = uMouth.w * (1.0 - 0.18 * smoothstep(0.0, 1.0, abs(ly) / lh));
  float le = length(vec2(ax / lw, ly / lh));
  gLipM = (1.0 - smoothstep(0.78, 1.0, le)) * smoothstep(0.2, 0.5, rn.z) * face;
  vec3 lip = mix(uLip, uLip * 0.78, (1.0 - smoothstep(0.0, 0.022, abs(ly))) * (1.0 - smoothstep(0.75, 1.0, ax / lw)));
  skin = mix(skin, lip, gLipM * uLipK);
  // brows: hair-like strokes on the brow ridge; the head (inside) is soft and rises, the tail thins out to nothing
  float bx = ax - ex, bt = clamp((bx + 0.24) / 0.58, 0.0, 1.0);
  float by = rp.y - (ey + uFace.x + 0.06 * sin(bt * 2.7) - 0.03 * bt * bt);
  float bw = mix(0.05, 0.012, pow(bt, 1.4)) * uFace.y;
  float side = rp.x > 0.0 ? 1.0 : 7.0, ang = mix(1.6, 0.25, smoothstep(0.0, 0.35, bt));   // hairs grow up at the head, along the brow later
  vec2 hd = vec2(cos(ang), sin(ang)), hq = vec2(bx, by);
  float hairs = b3n(vec3(dot(hq, vec2(-hd.y, hd.x)) * 260.0, dot(hq, hd) * 22.0, side));
  float stroke = smoothstep(0.32, 0.68, hairs) * 0.8 + 0.2;
  float browShape = (1.0 - smoothstep(bw * 0.35, bw, abs(by - bw * 0.1))) * smoothstep(0.0, 0.14, bt) * (1.0 - smoothstep(0.78, 1.0, bt));
  float brow = browShape * smoothstep(0.1, 0.4, rn.z) * stroke * uBrow * face * mix(0.75, 1.0, smoothstep(0.1, 0.4, bt));
  skin = mix(skin, uBrowCol, clamp(brow, 0.0, 1.0) * 0.82);
  // lash line: the lid's rim close to the eyeball, a fine darker line on the upper lid
  float ed = length(rp - vec3(sign(rp.x) * ex, ey, ez));
  float lid = (1.0 - smoothstep(er * 1.0, er * 1.09, ed)) * step(ez + er * 0.3, rp.z) * face;
  float upper = smoothstep(ey - er * 0.1, ey + er * 0.35, rp.y);
  skin = mix(skin, uBrowCol * 0.6, lid * mix(0.1, 0.6, upper));
  // nails: a little lighter and paler than the skin around them, a soft half-moon at the base
  gNailM = smoothstep(0.45, 0.62, vNail);
  skin = mix(skin, mix(uNailCol, uNailCol * 1.12 + 0.03, smoothstep(0.62, 0.95, vNail)), gNailM * 0.85);
  skin = inkOn(skin);                                                // tattoos (ink.js)
  // soft shading in creases, tinted red as skin is
  float ao = vAo;
  gRimM = smoothstep(0.35, 0.9, ao) * (1.0 - 0.6 * nose) * (1.0 - 0.45 * face);
  skin *= mix(vec3(0.5, 0.3, 0.27), vec3(1.0), smoothstep(0.05, 0.95, ao));
  skin *= 1.0 - 0.32 * smoothstep(-0.06, 0.0, g) * gSkin;
  // clothes: a fine knit (ribs and loops) that fades to plain fabric when it is too small to see, a stitched hem
  vec3 wn = abs(rn); float wsum = wn.x + wn.z + 1e-3;
  float ux = rp.x * 58.0, uz = rp.z * 58.0, vv = rp.y * 72.0;
  float rib = (wn.z * (0.5 + 0.5 * cos(ux * 6.2832)) + wn.x * (0.5 + 0.5 * cos(uz * 6.2832))) / wsum;
  float loops = 0.5 + 0.5 * cos(vv * 6.2832 + rib * 2.0);
  float kAA = 1.0 - smoothstep(0.12, 0.35, max(max(fwidth(ux), fwidth(uz)), fwidth(vv)));
  float knit = mix(0.5, rib * 0.75 + loops * 0.25, kAA);
  float hemB = smoothstep(fw, fw * 2.0 + 0.004, g) * (1.0 - smoothstep(0.03, 0.036, g));
  float arc = atan(rp.x - sign(rp.x) * step(rp.y, uFace.z) * uFace.w, rp.z - 0.25) * 1.4 + rp.y;
  float dash = smoothstep(0.25, 0.4, fract(arc * 22.0)) * (1.0 - smoothstep(0.75, 0.9, fract(arc * 22.0)));
  float sAA = 1.0 - smoothstep(0.25, 0.6, fwidth(arc * 22.0));
  float stitch = (1.0 - smoothstep(0.004, 0.009, abs(g - 0.05))) * dash * sAA;
  vec3 cloth = uCloth * (0.93 + 0.14 * knit + 0.05 * (b3n(rp * 9.0) - 0.5)) * mix(0.42, 1.0, smoothstep(0.0, 0.9, ao));
  cloth = mix(cloth, uCloth * 1.35, hemB * 0.5);
  cloth = mix(cloth, uSheen * 0.55, stitch * 0.7);
  float kh = mix(knit, 0.9, hemB) - stitch * 0.4;
  gDH = vec2(dFdx(kh), dFdy(kh)) * 0.0016 * gCloth * kAA;
  // skin pores: a very fine bump that breaks the shine, faded out when it is too small to see
  float pAA = 1.0 - smoothstep(0.2, 0.6, fwidth(rp.y * 90.0));
  float pore = b3n(rp * 90.0);
  gDH += vec2(dFdx(pore), dFdy(pore)) * 0.0011 * gSkin * pAA * (1.0 - gNailM);
  gRough = mix(mix(mix(0.52 - 0.08 * nose, 0.46, gLipM), 0.3, gNailM), 0.9, gCloth);
  diffuseColor.rgb = mix(skin, cloth, gCloth);
  float gl = vGlow * uGlowAmt;
  diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.08, 0.88, 1.06), gl * 0.4);
  diffuseColor.rgb *= uDim;
}`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = gRough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = b3Bump(-vViewPosition, normal, gDH, faceDirection);')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{
  float gl = vGlow * uGlowAmt;
  if (gl > 0.002) {
    float fr = pow(1.0 - abs(dot(normal, normalize(vViewPosition))), 2.2);
    float sy = mix(uScanY.x, uScanY.y, uScanT);
    float scan = exp(-pow((vRest.y - sy) / 0.085, 2.0)) + 0.35 * exp(-pow((vRest.y - sy) / 0.4, 2.0));
    float pulse = 0.86 + 0.14 * sin(uTime * 3.6);
    totalEmissiveRadiance += uGlowCol * gl * ((0.08 + 0.6 * fr) * pulse + 0.5 * scan);
  }
}`)
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
material.sheenColor = mix(vec3(0.07, 0.035, 0.03), uSheen * 0.2, gCloth);
material.sheenRoughness = mix(0.32, 0.8, gCloth);
material.specularColor *= mix(1.0, 0.18, gCloth);`);
  };
  const own = m.onBeforeCompile; m.onBeforeCompile = sh => { for (const [k, L] of Object.entries(LAYERS)) { if (opts.layers?.[k]?.patch) opts.layers[k].patch(sh); else L.none?.(sh); } own(sh); };
  m.customProgramCacheKey = () => 'b3skin' + (opts.layers ? 'all' : '') + (opts.key || '');
  return m;
}
function skinDepthMaterial(U) {
  const m = new THREE.MeshDepthMaterial({depthPacking: THREE.RGBADepthPacking});
  m.onBeforeCompile = sh => {
    sh.uniforms.uFade = U.uFade; sh.uniforms.uFadeDir = U.uFadeDir; sh.uniforms.uFadeY = U.uFadeY;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRest;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uFade, uFadeDir; uniform vec2 uFadeY; varying vec3 vRest;\n' + NOISE + `
float b3Wipe(vec3 rp){
  vec2 q = floor(gl_FragCoord.xy);
  float h = fract(52.9829189 * fract(dot(q, vec2(0.06711056, 0.00583715))));
  return uFadeDir > 0.0 ? uFade - h : h - (1.0 - uFade); }`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
if (uFade < 0.999 && b3Wipe(vRest) < 0.0) discard;`);
  };
  m.customProgramCacheKey = () => 'b3depth';
  return m;
}
const SKIN_VS = /* glsl */`
#include <common>
#include <skinning_pars_vertex>
#include <clipping_planes_pars_vertex>
varying vec3 vN, vV, vRest; varying float vD;
#ifdef B3_DIFF
attribute float gdiff;
#endif
void main() {
  #include <skinbase_vertex>
  #include <beginnormal_vertex>
  #include <skinnormal_vertex>
  #include <defaultnormal_vertex>
  #include <begin_vertex>
  #include <skinning_vertex>
  #include <project_vertex>
  #include <clipping_planes_vertex>
  vN = normalize(transformedNormal); vV = -mvPosition.xyz; vRest = position;
  #ifdef B3_DIFF
  vD = gdiff;
  #else
  vD = 1.0;
  #endif
}`;
function ghostMaterial(hidden) {
  return new THREE.ShaderMaterial({
    uniforms: {uColor: {value: new THREE.Color(0xa8f0ff)}, uOp: {value: hidden ? 0.85 : 1.15}, uTime: {value: 0}},
    defines: {B3_DIFF: 1}, vertexShader: SKIN_VS,
    fragmentShader: /* glsl */`
uniform vec3 uColor; uniform float uOp, uTime; varying vec3 vN, vV, vRest; varying float vD;
#include <clipping_planes_pars_fragment>
void main() {
  #include <clipping_planes_fragment>
  // a soft outline only: clear face-on, glowing at the edges, only where the shape changed
  float fr = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 3.0);
  float d = smoothstep(0.015, 0.09, vD);
  float a = (0.03 + 0.95 * fr) * d * uOp;
  gl_FragColor = vec4(uColor * a, a);
}`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, depthFunc: hidden ? THREE.GreaterDepth : THREE.LessEqualDepth,
    polygonOffset: true, polygonOffsetFactor: hidden ? 1 : -1, polygonOffsetUnits: hidden ? 4 : -4,
  });
}
function pickMaterial() {
  return new THREE.ShaderMaterial({vertexShader: SKIN_VS, fragmentShader: 'varying vec3 vN, vV, vRest; void main(){ gl_FragColor = vec4(vRest, 1.0); }',
    side: THREE.DoubleSide});
}
function eyeMaterial(iris) {
  const m = new THREE.MeshPhysicalMaterial({color: 0xffffff, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.04, specularIntensity: 0.4});
  const U = {uIris: {value: new THREE.Color(iris)}};
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vEye;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvEye = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uIris; varying vec3 vEye;\n' + NOISE)
      .replace('#include <color_fragment>', `#include <color_fragment>
{
  vec3 ev = normalize(vEye); float c = ev.z, a = acos(clamp(c, -1.0, 1.0)), ang = atan(ev.y, ev.x);
  float iris = 1.0 - smoothstep(0.54, 0.58, a), pupil = 1.0 - smoothstep(0.19, 0.22, a);
  float fib = b3n(vec3(ang * 9.0, a * 30.0, 1.0)) * 0.6 + b3n(vec3(ang * 25.0, a * 9.0, 4.0)) * 0.4;
  vec3 ic = uIris * (0.55 + 0.75 * fib) * mix(1.5, 0.75, smoothstep(0.22, 0.55, a));
  ic = mix(ic, uIris * 0.25, smoothstep(0.44, 0.56, a));
  vec3 sclera = vec3(0.86, 0.8, 0.77) * mix(1.0, 0.72, smoothstep(0.7, 1.5, a));
  sclera = mix(sclera, vec3(0.8, 0.55, 0.52), smoothstep(1.0, 1.6, a) * 0.4);
  vec3 col = mix(sclera, ic, iris);
  col = mix(col, vec3(0.012), pupil);
  col *= mix(0.66, 1.0, smoothstep(0.62, 0.05, ev.y));      // the upper lid's soft shadow
  diffuseColor.rgb = col;
}`);
  };
  m.customProgramCacheKey = () => 'b3eye';
  m.userData.U = U;
  return m;
}

// ---------------------------------------------------------------------------------------------------------------------
// The world around the figure: backdrop, floor, podium, lights
function makeWorld(renderer, low) {
  const scene = new THREE.Scene(), Q = {};
  const bg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    uniforms: {uC: {value: new THREE.Vector2(0.5, 0.55)}, uA: {value: 1}},
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.9999, 1.0); }',
    fragmentShader: /* glsl */`
varying vec2 vUv; uniform vec2 uC; uniform float uA;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
  vec2 p = vUv - uC; p.x *= uA; float r = length(p * vec2(0.85, 1.0));
  vec3 c = mix(vec3(0.17, 0.085, 0.32), vec3(0.05, 0.028, 0.105), smoothstep(0.0, 0.75, r));
  c = mix(c, vec3(0.024, 0.014, 0.055), smoothstep(0.55, 1.25, r));
  c += vec3(0.33, 0.03, 0.17) * 0.16 * exp(-pow((vUv.y - 0.2) / 0.2, 2.0)) * (1.0 - smoothstep(0.0, 0.9, abs(p.x)));
  c += vec3(0.1, 0.05, 0.25) * 0.1 * exp(-pow(r / 0.25, 2.0));
  c += (h(gl_FragCoord.xy) - 0.5) / 160.0;
  gl_FragColor = vec4(c, 1.0);
}`, depthWrite: false, depthTest: false, toneMapped: false}));
  bg.frustumCulled = false; bg.renderOrder = -10; scene.add(bg);

  const H = 0.42, R = 4.6;
  const floor = new THREE.Mesh(new THREE.CircleGeometry(70, 64).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({color: 0x120a24, roughness: 0.62, metalness: 0.1, transparent: true}));
  floor.material.onBeforeCompile = sh => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vF;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvF = position.xz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vF;')
      .replace('#include <dithering_fragment>', '#include <dithering_fragment>\ngl_FragColor.a *= 1.0 - smoothstep(6.0, 34.0, length(vF));');
  };
  floor.position.y = -H; floor.receiveShadow = true; floor.renderOrder = -5; scene.add(floor);

  const prof = [[0, 0], [R - 0.3, 0], [R - 0.12, -0.025], [R - 0.03, -0.09], [R, -0.18], [R, -H + 0.04], [R - 0.05, -H]].map(([x, y]) => new THREE.Vector2(x, y));
  const podium = new THREE.Mesh(new THREE.LatheGeometry(prof, 96), new THREE.MeshPhysicalMaterial({color: 0x1a1030, roughness: 0.3, metalness: 0.15, clearcoat: 0.6, clearcoatRoughness: 0.25}));
  podium.material.onBeforeCompile = sh => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvP = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vP;')
      .replace('#include <color_fragment>', `#include <color_fragment>
{ float r = length(vP.xz); float w = fwidth(r);
  float ring = (1.0 - smoothstep(0.0, w * 1.5, abs(r - ${(R - 0.75).toFixed(2)}))) * step(-0.01, vP.y);
  float grain = fract(sin(dot(floor(vP.xz * 60.0), vec2(12.9898, 78.233))) * 43758.5453);
  diffuseColor.rgb *= 0.92 + 0.08 * smoothstep(${(R - 0.4).toFixed(2)}, 0.0, r) + 0.03 * grain;
  diffuseColor.rgb += vec3(0.45, 0.25, 0.9) * ring * 0.14; }`);
  };
  podium.receiveShadow = true; scene.add(podium);
  const neon = new THREE.Mesh(new THREE.TorusGeometry(R + 0.004, 0.022, 8, 160).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({color: new THREE.Color(0xff2e88).multiplyScalar(2.2), toneMapped: false}));
  neon.position.y = -0.2; scene.add(neon);
  const halo = new THREE.Mesh(new THREE.RingGeometry(R - 0.2, R + 4.5, 128).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
    vertexShader: 'varying vec2 vF; void main(){ vF = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec2 vF; void main(){ float d = length(vF) - ${R.toFixed(2)}; float a = exp(-max(d, 0.0) * 1.5) * smoothstep(-0.2, 0.05, d) * 0.3; gl_FragColor = vec4(vec3(1.0, 0.18, 0.53) * a, a); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false}));
  halo.position.y = -H + 0.01; scene.add(halo);
  // contact shade under the feet (on top of the key light's shadow)
  const cTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(0,0,0,0.75)'); gr.addColorStop(0.35, 'rgba(0,0,0,0.45)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); const t = new THREE.CanvasTexture(c); return t; })();
  const shadeMat = new THREE.MeshBasicMaterial({map: cTex, transparent: true, depthWrite: false, opacity: 0.55, toneMapped: false, color: 0x000000});
  
  const shade = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), shadeMat); shade.position.y = 0.006; shade.scale.set(5.2, 1, 3.4); shade.renderOrder = 1; scene.add(shade);
  const feet = [0, 1].map(() => { const f = new THREE.Mesh(shade.geometry, shadeMat.clone()); f.material.opacity = 0.62; f.position.y = 0.008; f.scale.set(1.25, 1, 2.6); f.renderOrder = 2; scene.add(f); return f; });

  // lights: they turn with the camera, so the figure is always lit as in a game's creator screen
  const rig = new THREE.Group(); scene.add(rig);
  const key = new THREE.DirectionalLight(0xfff0e4, 4.0); key.position.set(-6, 13, 10);
  // the shadow's box holds the whole figure and the podium from every side (the light turns with the camera)
  const sz = low ? 1024 : 2048;
  key.castShadow = true; key.shadow.mapSize.set(sz, sz); key.shadow.radius = low ? 8 : 12; key.shadow.blurSamples = low ? 16 : 24; key.shadow.intensity = 0.8; key.shadow.bias = -0.0003; key.shadow.normalBias = 0.03;
  Object.assign(key.shadow.camera, {left: -8.5, right: 8.5, top: 12, bottom: -12, near: 0.5, far: 27}); key.shadow.camera.updateProjectionMatrix();
  const fill = new THREE.DirectionalLight(0xc8b8ff, 0.4); fill.position.set(9, 4, 8);
  const rimP = new THREE.DirectionalLight(0xff92c0, 1.8); rimP.position.set(7, 6, -12);
  const rimV = new THREE.DirectionalLight(0xa890ff, 1.6); rimV.position.set(-7, 8, -12);
  const top = new THREE.DirectionalLight(0xffe8f4, 0.35); top.position.set(0, 14, 2);
  for (const l of [key, fill, rimP, rimV, top]) { rig.add(l); rig.add(l.target); l.target.position.set(0, 8.5, 0); }
  const hemi = new THREE.HemisphereLight(0x6a58a8, 0x1a0c22, 0.2); scene.add(hemi);
  const env = () => { const pm = new THREE.PMREMGenerator(renderer); const room = new (Q.Room)(); scene.environment?.dispose?.(); scene.environment = pm.fromScene(room, 0.04).texture; room.traverse?.(o => o.geometry?.dispose?.()); pm.dispose(); };
  scene.environmentIntensity = 0.22;
  return {scene, bg, floor, podium, neon, halo, shade, feet, rig, key, fill, rimP, rimV, hemi, env, Q, H, R};
}
// A small room for soft reflections (the same idea as three.js's RoomEnvironment, made here: three's addon is fine too, but
// it brings bright boxes the skin would mirror). Boxes of light: a big soft one at the front left, a pink and a violet strip behind.
function makeRoomClass() {
  return class Room extends THREE.Scene {
    constructor() {
      super();
      const box = new THREE.BoxGeometry(), wall = new THREE.MeshStandardMaterial({side: THREE.BackSide, color: 0x332844, roughness: 1});
      const room = new THREE.Mesh(box, wall); room.scale.set(30, 20, 30); room.position.y = 6; this.add(room);
      const lamp = (c, k, s, p) => { const m = new THREE.Mesh(box, new THREE.MeshBasicMaterial({color: new THREE.Color(c).multiplyScalar(k)})); m.scale.set(...s); m.position.set(...p); this.add(m); };
      lamp(0xfff1e6, 6, [8, 6, 0.2], [-6, 9, 13]);
      lamp(0xff2e88, 5, [0.2, 9, 5], [13, 8, -8]);
      lamp(0x8a5cff, 5, [0.2, 9, 5], [-13, 8, -8]);
      lamp(0xffffff, 2, [10, 0.2, 10], [0, 15.5, 0]);
    }
  };
}

// ---------------------------------------------------------------------------------------------------------------------
// Poses: worked out from world directions (as tools' pose.py does), then turned into each bone's own turn
class Kit {
  constructor(data, who) {
    const b = data.bodies[who], V = THREE.Vector3, Q = THREE.Quaternion;
    this.data = data; this.who = who; this.b = b; this.n = data.bones.length;
    this.ix = Object.fromEntries(data.bones.map((n, i) => [n, i]));
    this.J = b.joint.map(j => new V(...j)); this.parent = data.parent; this.order = data.order;
    this.relaxed = b.pose.relaxed.map(q => new Q(...q).normalize());
    this.relW = this.world(this.relaxed);
    // the joints' places in the relaxed pose (for framing)
    this.Jr = []; for (const i of this.order) { const p = this.parent[i]; this.Jr[i] = p < 0 ? this.J[i].clone() : this.J[i].clone().sub(this.J[p]).applyQuaternion(this.relW[p]).add(this.Jr[p]); }
    // which side the palm is on: in the file's relaxed pose the palms face the thighs
    const f = this.dirW('l', 'hand', 'middle_01'), t = this.sideW('l');
    const p = new V().crossVectors(f, t);
    this.palmSign = p.x < 0 ? 1 : -1;
    this.base = null; this.curlSign = 1;
  }
  world(L) {
    const W = [];
    for (const i of this.order) { const p = this.parent[i]; W[i] = p < 0 ? L[i].clone() : W[p].clone().multiply(L[i]); }
    return W;
  }
  local(W) {
    const L = [];
    for (const i of this.order) { const p = this.parent[i]; L[i] = p < 0 ? W[i].clone() : W[p].clone().invert().multiply(W[i]); }
    return L;
  }
  rest(a, b) { return this.J[this.ix[b]].clone().sub(this.J[this.ix[a]]); }
  dirW(s, a, b, W = this.relW) { return this.rest(a + '_' + s, b + '_' + s).applyQuaternion(W[this.ix[a + '_' + s]]).normalize(); }
  sideW(s, W = this.relW) { return this.rest('pinky_01_' + s, 'index_01_' + s).applyQuaternion(W[this.ix['hand_' + s]]).normalize(); }
  // the palm's direction for a hand pointing along f with its thumb side along t (left: g = 1)
  palm(f, t, g) { const p = new THREE.Vector3().crossVectors(f, t).multiplyScalar(this.palmSign * g); return p.normalize(); }
  // thumb side for a wanted finger direction f and palm direction p
  sideFor(f, p, g) { const t = new THREE.Vector3().crossVectors(p, f).multiplyScalar(this.palmSign * g); return t.normalize(); }
  // arm from world directions (x already mirrored), elbow as a true hinge
  arm(W, s, g, sp) {
    const V = THREE.Vector3, Q = THREE.Quaternion, ix = this.ix, id = n => ix[n + '_' + s];
    const ax = (v, a) => new Q().setFromAxisAngle(v, a), sw = (a, b) => new Q().setFromUnitVectors(a.clone().normalize(), b.clone().normalize());
    const v = a => new V(a[0] * g, a[1], a[2]).normalize();
    const Rc = ax(new V(0, 0, 1), g * (sp.clav || 0) * DEG).multiply(W[this.parent[id('clavicle')]]); W[id('clavicle')] = Rc;
    const rUp = this.rest('upperarm_' + s, 'lowerarm_' + s), rLo = this.rest('lowerarm_' + s, 'hand_' + s), rHa = this.rest('hand_' + s, 'middle_01_' + s);
    const crease = rLo.clone().sub(rUp.clone().multiplyScalar(rLo.dot(rUp) / rUp.lengthSq())).normalize();
    const up = sp.upV || v(sp.up), fore = sp.foreV || v(sp.fore);
    let Ru = sw(rUp.clone().applyQuaternion(Rc), up).multiply(Rc);
    const cw = fore.clone().sub(up.clone().multiplyScalar(fore.dot(up)));
    if (cw.length() < 0.03) cw.set(0, 0, 1).sub(up.clone().multiplyScalar(up.z));
    cw.normalize();
    const c0 = crease.clone().applyQuaternion(Ru); c0.sub(up.clone().multiplyScalar(c0.dot(up))).normalize();
    Ru = ax(up, Math.atan2(new V().crossVectors(c0, cw).dot(up), c0.dot(cw))).multiply(Ru); W[id('upperarm')] = Ru;
    const Rl = sw(rLo.clone().applyQuaternion(Ru), fore).multiply(Ru);
    const hand = sp.handV || v(sp.hand);
    let Rh = sw(rHa.clone().applyQuaternion(Rl), hand).multiply(Rl);
    const want = this.sideFor(hand, v(sp.palm), g); want.sub(hand.clone().multiplyScalar(want.dot(hand))).normalize();
    const now = this.rest('pinky_01_' + s, 'index_01_' + s).applyQuaternion(Rh); now.sub(hand.clone().multiplyScalar(now.dot(hand))).normalize();
    const tw = Math.atan2(new V().crossVectors(now, want).dot(hand), now.dot(want));
    Rh = ax(hand, tw).multiply(Rh); W[id('hand')] = Rh;
    W[id('lowerarm')] = ax(fore, tw * 0.5).multiply(Rl);
    this.hand(W, s, g, sp, hand);
  }
  // fingers and thumb for a hand whose world turn W[hand] is set: the fingers close up beside the middle one and curl in a
  // cascade (the index least, the little finger most); the thumb points along sp.thumbDir (hand, thumb side, palm) or sp.thumbW (world)
  hand(W, s, g, sp, handDir) {
    const V = THREE.Vector3, Q = THREE.Quaternion, id = n => this.ix[n + '_' + s];
    const ax = (v, a) => new Q().setFromAxisAngle(v, a), sw = (a, b) => new Q().setFromUnitVectors(a.clone().normalize(), b.clone().normalize());
    const Rh = W[id('hand')];
    const hand = handDir || this.rest('hand_' + s, 'middle_01_' + s).applyQuaternion(Rh).normalize();
    const bend = this.rest('pinky_01_' + s, 'index_01_' + s).applyQuaternion(Rh).normalize();
    const palmN = this.palm(hand, bend, g);
    const curl = sp.curl || [16, 24, 14], cas = sp.spreadCurl ?? 5, close = sp.close ?? 0.7;
    const flat = v => v.sub(palmN.clone().multiplyScalar(v.dot(palmN)));
    const dm = flat(this.rest('middle_01_' + s, 'middle_02_' + s).applyQuaternion(Rh));
    FINGERS.forEach((f, fi) => {
      let Rf = Rh, bf = bend;
      if (close && f !== 'middle') {
        const df = flat(this.rest(f + '_01_' + s, f + '_02_' + s).applyQuaternion(Rh));
        const q = ax(palmN, Math.atan2(new V().crossVectors(df, dm).dot(palmN), df.dot(dm)) * close);
        Rf = q.clone().multiply(Rh); bf = bend.clone().applyQuaternion(q);
      }
      let a = 0;
      for (let k = 1; k <= 3; k++) { a += (curl[k - 1] + cas * fi * (k === 3 ? 0.6 : 1)) * DEG; W[id(f + '_0' + k)] = ax(bf, -g * a * this.curlSign).multiply(Rf); }
    });
    if (sp.keepThumb) return;
    const th = this.rest('thumb_01_' + s, 'thumb_03_' + s).applyQuaternion(Rh).normalize();
    let to;
    if (sp.thumbTo) {
      // a fist: the thumb lies across the middle finger's middle bone (joint places worked out inside the hand)
      const pos = (n, Wq) => this.rest('hand_' + s, n + '_' + s).applyQuaternion(Wq);
      const fT = sp.thumbTo, m1 = pos(fT + '_01', Rh), m2 = m1.clone().add(this.rest(fT + '_01_' + s, fT + '_02_' + s).applyQuaternion(W[id(fT + '_01')]));
      const m3 = m2.clone().add(this.rest(fT + '_02_' + s, fT + '_03_' + s).applyQuaternion(W[id(fT + '_02')]));
      to = m2.lerp(m3, 0.5).addScaledVector(palmN, -0.06).sub(pos('thumb_01', Rh));
    } else if (sp.thumbW) to = sp.thumbW.clone();
    else if (sp.thumbDir) { const c = sp.thumbDir; to = hand.clone().multiplyScalar(c[0]).addScaledVector(bend, c[1]).addScaledVector(palmN, c[2]); }
    else { const tt = sp.thumb || [0.35, 0]; to = th.clone().addScaledVector(hand, tt[0]).addScaledVector(palmN, tt[1]); }
    const Rt = sw(th, to).multiply(Rh); W[id('thumb_01')] = Rt;
    const tc = (sp.thumbCurl || 0) * DEG, tax = new V().crossVectors(this.rest('thumb_01_' + s, 'thumb_03_' + s).applyQuaternion(Rt), palmN).normalize();
    W[id('thumb_02')] = ax(tax, tc).multiply(Rt); W[id('thumb_03')] = ax(tax, tc * 2).multiply(Rt);
  }
  // two-bone reach: the elbow (or knee) for a root S, a target T, lengths a, b and a pole direction
  static reach(S, T, a, b, pole, out) {
    const R = Kit.rs ||= {d: new THREE.Vector3(), p: new THREE.Vector3()};
    const dir = R.d.copy(T).sub(S); let l = dir.length(); dir.divideScalar(l || 1);
    l = clamp(l, Math.abs(a - b) + 1e-3, a + b - 1e-4);
    const x = (a * a + l * l - b * b) / (2 * l), h = Math.sqrt(Math.max(0, a * a - x * x));
    const p = R.p.copy(dir).multiplyScalar(-pole.dot(dir)).add(pole).normalize();
    return (out || new THREE.Vector3()).copy(S).addScaledVector(dir, x).addScaledVector(p, h);
  }
  build(base) {
    const V = THREE.Vector3, Q = THREE.Quaternion, ix = this.ix, J = this.J, out = {};
    // relaxed: the file's own pose, with soft fingers that rest together (the thumb as it is)
    { const W = this.relW.map(q => q.clone()); for (const [s, g] of [['l', 1], ['r', -1]]) this.hand(W, s, g, {curl: [14, 20, 12], spreadCurl: 5, close: 0.8, keepThumb: true}); out.relaxed = this.local(W); }
    // the waist's half width at rest (for hands on the waist)
    const bone = this.data.bone, bw = this.data.bonew, wy = this.b.mark.waist, torso = new Set(['pelvis', 'spine_01', 'spine_02', 'spine_03'].map(n => ix[n]));
    let half = 0, back = 0, front = -9;
    for (let i = 0; i < base.length / 3; i++) {
      if (!torso.has(bone[i * 4]) || Math.abs(base[i * 3 + 1] - wy) > 0.12) continue;
      half = Math.max(half, Math.abs(base[i * 3])); back = Math.min(back, base[i * 3 + 2]); front = Math.max(front, base[i * 3 + 2]);
    }
    this.waist = {half, back, front, y: wy};
    const tweak = (L, list) => { for (const [n, x, y, z] of list) { const e = new THREE.Euler(x * DEG, y * DEG, z * DEG); L[ix[n]].multiply(new Q().setFromEuler(e)); } return L; };
    const make = (spec, list) => { const W = this.relW.map(q => q.clone()); for (const [s, g] of [['l', 1], ['r', -1]]) this.arm(W, s, g, spec(s, g, W)); return tweak(this.local(W), list || []); };
    // strong: front double biceps, fists by the head, straight wrists, the thumb across the fingers
    out.strong = make(() => ({clav: 8, up: [0.97, 0.08, 0.12], fore: [-0.22, 0.96, 0.02], hand: [-0.2, 0.97, 0.12], palm: [-0.8, -0.1, -0.55],
      curl: [78, 88, 30], spreadCurl: 3, close: 0.95, thumbTo: 'index', thumbCurl: 30}), [['spine_03', -3, 0, 0], ['spine_02', -2, 0, 0], ['neck_01', 2, 0, 0], ['head', 1, 0, 0]]);
    // proud: hands at the waist, elbows out and a little back
    out.proud = make((s, g, W) => {
      const c = ix['clavicle_' + s], u = ix['upperarm_' + s];
      const Rc = new Q().setFromAxisAngle(new V(0, 0, 1), g * 3 * DEG).multiply(W[this.parent[c]]);
      const S = J[u].clone().sub(J[c]).applyQuaternion(Rc).add(J[c]);
      const T = new V(g * (half + 0.24), wy + 0.28, (back + front) / 2 + 0.1);
      const a = J[u].distanceTo(J[ix['lowerarm_' + s]]), b = J[ix['lowerarm_' + s]].distanceTo(J[ix['hand_' + s]]);
      const E = Kit.reach(S, T, a, b, new V(g * 0.75, -0.25, -0.65));
      return {clav: 3, upV: E.clone().sub(S).normalize(), foreV: T.clone().sub(E).normalize(), handV: new V(-g * 0.12, -0.9, 0.42).normalize(),
        palm: [-0.95, 0.05, -0.2], curl: [16, 26, 16], spreadCurl: 4, close: 0.85, thumbW: new V(-g * 0.1, -0.25, -1).normalize(), thumbCurl: 10};
    }, [['spine_03', -4, 0, 0], ['spine_01', 1, 0, 0], ['neck_01', 1, 0, 0], ['head', -4, 0, 0]]);
    // open: arms a little out, palms to the front
    out.open = make(() => ({clav: 1, up: [0.5, -0.86, 0.08], fore: [0.52, -0.82, 0.26], hand: [0.5, -0.83, 0.25], palm: [0.15, 0.05, 1],
      curl: [8, 12, 8], spreadCurl: 3, close: 0.45, thumb: [0.15, -0.1]}), [['spine_03', -1.5, 0, 0], ['head', -2, 0, 0]]);
    return out;
  }
}

// ---------------------------------------------------------------------------------------------------------------------
// One figure: its shape, mesh, bones, eyes and everything that moves it
class Figure {
  constructor(data, who, U0) {
    const V = THREE.Vector3, b = data.bodies[who], n = data.nb;
    this.data = data; this.who = who; this.b = b; this.n = n;
    this.shape = new Shape(data, who);
    this.kit = new Kit(data, who); this.poses = this.kit.build(this.shape.base);
    this.floor = b.mark.floor;
    this.group = new THREE.Group(); this.group.position.y = -this.floor;
    const kit = this.kit, J = kit.J, NB = data.bones.length;
    // bones
    this.bones = data.bones.map((name) => { const o = new THREE.Bone(); o.name = name; return o; });
    for (let i = 0; i < NB; i++) { const p = data.parent[i]; this.bones[i].position.copy(p < 0 ? J[i] : J[i].clone().sub(J[p])); if (p < 0) this.group.add(this.bones[i]); else this.bones[p].add(this.bones[i]); }
    this.skeleton = new THREE.Skeleton(this.bones, J.map(j => new THREE.Matrix4().makeTranslation(-j.x, -j.y, -j.z)));
    // geometry (the shape's arrays are uploaded as they are)
    const g = this.geo = new THREE.BufferGeometry(), st = Figure.statics(data, who, kit);
    this.posA = new THREE.BufferAttribute(this.shape.pos, 3).setUsage(THREE.DynamicDrawUsage);
    this.norA = new THREE.BufferAttribute(this.shape.nor, 3).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('position', this.posA); g.setAttribute('normal', this.norA); g.setIndex(st.index);
    for (const k of ['skinIndex', 'skinWeight', 'ao', 'garm', 'nail', 'hemM']) g.setAttribute(k, st[k]);
    this.glowA = new THREE.BufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage);
    this.glowB = new THREE.BufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('glowA', this.glowA); g.setAttribute('glowB', this.glowB);
    this.st = st;
    // uniforms: own colours, shared glow and time
    const t = TONE[who], e = b.eye[0];
    this.U = Object.assign({}, U0, {
      uFade: {value: 1}, uFadeDir: {value: 1}, uFadeY: {value: new THREE.Vector2(b.mark.floor - 0.5, b.mark.head + 0.6)}, uLipK: {value: t.lipK}, uHemY: {value: new Float32Array(48)}, uHemC: {value: new THREE.Vector3(0, 0, 0)},
      uGlowMix: {value: 0}, uGlowAmt: {value: 0}, uScanY: {value: new THREE.Vector2(0, 1)}, uBrow: {value: 1}, uDim: {value: 1},
      uSkin: {value: new THREE.Color(t.skin)}, uCloth: {value: new THREE.Color(t.cloth)}, uSheen: {value: new THREE.Color(t.sheen)},
      uLip: {value: new THREE.Color(t.lip)}, uBrowCol: {value: new THREE.Color(t.brow)}, uNailCol: {value: new THREE.Color(t.nail)}, uBlush: {value: t.blush}, uSport: {value: new THREE.Vector2(0, 0)},
      uEye: {value: new THREE.Vector4(e[0], e[1], e[2], e[3])}, uMouth: {value: st.mouth}, uFace: {value: new THREE.Vector4(who === 'lucia' ? 0.19 : 0.2, who === 'lucia' ? 1 : 1.25, st.crotch, st.legX)},
    });
    this.layers = {}; for (const [k, L] of Object.entries(LAYERS)) { this.layers[k] = new L(THREE, data, id => Figure.tattoo?.(id) || ''); this.layers[k].dress?.(g, who); }
    this.mat = skinMaterial(this.U, {layers: this.layers});
    this.mesh = new THREE.SkinnedMesh(g, this.mat);
    this.mesh.bind(this.skeleton, new THREE.Matrix4());
    this.mesh.frustumCulled = false; this.mesh.castShadow = true; this.mesh.receiveShadow = true;
    this.mesh.customDepthMaterial = skinDepthMaterial(this.U);
    this.group.add(this.mesh);
    // eyes: real balls with iris, pupil and a clear cornea; they look at the camera
    const head = this.bones[kit.ix.head];
    this.eyeMat = eyeMaterial(t.iris);
    this.eyes = b.eye.map(([x, y, z, r]) => { const m = new THREE.Mesh(new THREE.SphereGeometry(r * 0.985, 40, 28), this.eyeMat); m.position.set(x, y, z).sub(J[kit.ix.head]); m.castShadow = false; m.receiveShadow = true; head.add(m); return m; });
    // movement state
    this.L = kit.relaxed.map(q => q.clone()); this.Wq = this.L.map(() => new THREE.Quaternion()); this.Wt = this.L.map(() => new V());
    this.poseFrom = 'relaxed'; this.poseTo = 'relaxed'; this.poseK = 1;
    this.lift = [{x: 0, v: 0}, {x: 0, v: 0}];  // extra arm turn outwards (radians), per side
    this.legOut = {x: 0, v: 0};
    this.head = {yaw: {x: 0, v: 0}, pitch: {x: 0, v: 0}};
    this.fade = {x: 1, v: 0}; this.fadeTo = 1;
    this.footRest = null;
    this.tmp = {q: new THREE.Quaternion(), q2: new THREE.Quaternion(), v: new V(), v2: new V(), v3: new V(), e: new THREE.Euler()};
    this.attach = {};   // hair pieces
    this.extra = [];    // more shapes that set the arms' room (the 'before' shape while comparing)
    this.heel = {x: 0, v: 0}; this.heelTo = 0;   // how far the heels are lifted (radians at the ankle); set by things.js
    for (const l of Object.values(this.layers)) l.mount?.(this);
  }
  // things that do not change with the sliders, made once per figure kind
  static statics(data, who, kit) {
    const key = who, c = (data._b3 ||= {});
    if (c[key]) return c[key];
    const n = data.nb, b = data.bodies[who], bone = data.bone, bw = data.bonew, J = kit.J, ix = kit.ix;
    const w = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) { let s = 0; for (let k = 0; k < 4; k++) s += bw[i * 4 + k]; for (let k = 0; k < 4; k++) w[i * 4 + k] = s ? bw[i * 4 + k] / s : (k ? 0 : 1); }
    const top = data.get(who + '.top'), sho = data.get(who + '.shorts'), garm = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { garm[i * 2] = top[i] / 4000; garm[i * 2 + 1] = sho[i] / 4000; }
    const S = new Shape(data, who), P = S.pos, N = S.nor;
    const Qd = data.quad;
    // the top's lower hem: the mesh is coarse there, so the hem is drawn from a smooth curve made from the field's crossings
    // (hem() makes it per shape); hemM: how much a point near that hem uses the curve
    const nbS = new Map(); for (let q = 0; q < Qd.length; q += 4) for (let k = 0; k < 4; k++) { const a = Qd[q + k], b2 = Qd[q + (k + 1) % 4]; (nbS.get(a) || nbS.set(a, new Set()).get(a)).add(b2); (nbS.get(b2) || nbS.set(b2, new Set()).get(b2)).add(a); }
    const underY = b.mark.under ?? (b.mark.tip ? b.mark.tip[1] : J[ix.spine_02].y), lowTop = new Uint8Array(n), hemM = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      if (Math.abs(garm[i * 2]) > 0.3 || P[i * 3 + 1] > underY + 0.2 || !(bone[i * 4] === ix.spine_01 || bone[i * 4] === ix.spine_02 || bone[i * 4] === ix.spine_03 || bone[i * 4] === ix.pelvis)) continue;
      let sxy = 0, syy = 0; for (const j of nbS.get(i) || []) { const dy = P[j * 3 + 1] - P[i * 3 + 1]; sxy += (garm[j * 2] - garm[i * 2]) * dy; syy += dy * dy; }
      if (syy > 1e-8 && sxy / syy > 0.3) { lowTop[i] = 1; hemM[i] = 1 - clamp((Math.abs(garm[i * 2]) - 0.12) / 0.16, 0, 1); }
    }
    const hemE = []; for (const [a, set] of nbS) for (const b2 of set) if (a < b2 && lowTop[a] && lowTop[b2] && (garm[a * 2] > 0) !== (garm[b2 * 2] > 0)) hemE.push(a, b2);
    const hem = hemE.length >= 16 ? {e: Uint16Array.from(hemE), bins: new Float32Array(48), cnt: new Float32Array(48), tmp: new Float32Array(48)} : null;
    // nails: the back of each finger's last bone, near its tip
    const nail = new Float32Array(n), tips = {};
    for (const s of ['l', 'r']) for (const f of [...FINGERS, 'thumb']) {
      const i3 = ix[f + '_03_' + s], i2 = ix[f + '_02_' + s];
      tips[i3] = {o: J[i3], d: J[i3].clone().sub(J[i2]).normalize(), len: J[i3].distanceTo(J[i2]) * 0.95, s};
    }
    // the back of the hand: the side the knuckles face (away from the palm)
    const backOf = {};
    for (const [s, g] of [['l', 1], ['r', -1]]) {
      const f = J[ix['middle_01_' + s]].clone().sub(J[ix['hand_' + s]]).normalize(), t = J[ix['index_01_' + s]].clone().sub(J[ix['pinky_01_' + s]]).normalize();
      backOf[s] = kit.palm(f, t, g).negate();
    }
    for (let i = 0; i < n; i++) {
      const tb = tips[bone[i * 4]]; if (!tb || w[i * 4] < 0.6) continue;
      const px = P[i * 3] - tb.o.x, py = P[i * 3 + 1] - tb.o.y, pz = P[i * 3 + 2] - tb.o.z, along = (px * tb.d.x + py * tb.d.y + pz * tb.d.z) / tb.len;
      const bk = backOf[tb.s], nd = N[i * 3] * bk.x + N[i * 3 + 1] * bk.y + N[i * 3 + 2] * bk.z;
      nail[i] = clamp((along - 0.35) * 2.2, 0, 1) * clamp((nd - 0.25) * 2.5, 0, 1) * (along < 1.05 ? 1 : 0);
    }
    // the mouth: the groove between the lips on the face's middle line
    const e = b.eye[0], prof = new Map();
    for (let i = 0; i < n; i++) { if (Math.abs(P[i * 3]) > 0.025) continue; const y = P[i * 3 + 1] - e[1]; if (y < -1.3 || y > -0.15) continue; const k = Math.round(y * 50); prof.set(k, Math.max(prof.get(k) ?? -9, P[i * 3 + 2])); }
    const at = k => prof.get(k) ?? -9; let nose = -20; for (let k = -10; k >= -30; k--) if (at(k) > at(nose)) nose = k;
    const lo = nose - 8, hi = nose - 30, mid = Math.round((lo + hi) / 2); let up = lo, dn = mid;
    for (let k = lo; k >= mid; k--) if (at(k) > at(up)) up = k;
    for (let k = mid; k >= hi; k--) if (at(k) > at(dn)) dn = k;
    let mouth = up; for (let k = up; k >= dn; k--) if (at(k) > 0 && at(k) < at(mouth)) mouth = k;
    const my = e[1] + mouth / 50, mouthV = new THREE.Vector4(my, e[1] + up / 50 + 0.075, e[1] + dn / 50 - 0.085, who === 'lucia' ? 0.25 : 0.27);
    // samples for the arms' room: the trunk and legs, and each arm's lower part
    const trunk = new Set(TORSO.map(t => ix[t])), shY = J[ix.upperarm_l].y - 0.35, body = [], arms = {l: [], r: []};
    const armSet = {l: new Set(), r: new Set()};
    for (const s of ['l', 'r']) for (const nm of data.bones) if (nm.endsWith('_' + s) && /^(lowerarm|hand|index|middle|ring|pinky|thumb)/.test(nm)) armSet[s].add(ix[nm]);
    for (let i = 0; i < n; i++) {
      const bi = bone[i * 4];
      if (trunk.has(bi) && w[i * 4] > 0.4 && P[i * 3 + 1] < shY) body.push(i);
      for (const s of ['l', 'r']) {
        if (armSet[s].has(bi)) arms[s].push(i);
        else if (bi === ix['upperarm_' + s] && P.subarray(i * 3, i * 3 + 3).reduce((a, v, k) => a + (v - J[bi].getComponent(k)) ** 2, 0) > 1.5 * 1.5) arms[s].push(i);
      }
    }
    const thin = (a, m) => { const k = Math.max(1, Math.ceil(a.length / m)); return Uint16Array.from(a.filter((_, i) => i % k === 0)); };
    const legs = {l: [], r: []};
    for (let i = 0; i < n; i++) { const bi = bone[i * 4]; if (bi === ix.thigh_l && P[i * 3] > 0) legs.l.push(i); }
    // tape planes
    const mark = b.mark, region = data.get(who + '.region');
    let tipI = 0, tipD = 1e9; for (let i = 0; i < n; i++) { const d = (P[i * 3] - mark.tip[0]) ** 2 + (P[i * 3 + 1] - mark.tip[1]) ** 2 + (P[i * 3 + 2] - mark.tip[2]) ** 2; if (d < tipD) { tipD = d; tipI = i; } }
    // the clothes' slices for dress(): top (below the armpits) and shorts (one slice across the body above the crotch, one per leg below)
    const torsoB = new Set(['pelvis', 'spine_01', 'spine_02', 'spine_03'].map(t => ix[t])), legB = new Set([ix.thigh_l, ix.thigh_r]);
    let crotchY = 1e9; for (let i = 0; i < n; i++) { const bi = bone[i * 4]; if (Math.abs(P[i * 3]) < 0.04 && P[i * 3 + 1] < J[ix.pelvis].y && (torsoB.has(bi) || legB.has(bi))) crotchY = Math.min(crotchY, P[i * 3 + 1]); }
    // the top is bridged only below its neckline (above it the straps would be pulled apart)
    let neckY = J[ix.upperarm_l].y - 0.3; for (let i = 0; i < n; i++) if (Math.abs(garm[i * 2]) < 0.03 && Math.abs(P[i * 3]) < 0.3 && P[i * 3 + 2] > 0 && P[i * 3 + 1] > J[ix.spine_02].y) neckY = Math.min(neckY, P[i * 3 + 1]);
    const armY = Math.min(J[ix.upperarm_l].y - 0.3, neckY - 0.06), groups = new Map(), sstep = (a, b2, x) => { const t = clamp((x - a) / (b2 - a), 0, 1); return t * t * (3 - 2 * t); };
    for (let i = 0; i < n; i++) {
      const bi = bone[i * 4], y = P[i * 3 + 1], gt = garm[i * 2], gs = garm[i * 2 + 1];
      let key = -1, g = 0;
      if (gt > -0.03 && torsoB.has(bi) && y < armY) { key = Math.floor(y / 0.1); g = gt; }
      else if (gs > -0.03 && (torsoB.has(bi) || legB.has(bi))) { const side = y < crotchY + 0.12 ? (P[i * 3] >= 0 ? 1 : 2) : 0; key = 100000 + side * 10000 + Math.floor(y / 0.1); g = gs; }
      if (key < 0) continue;
      let gr = groups.get(key); if (!gr) groups.set(key, gr = []);
      gr.push(i, g);
    }
    // each slice's outline is made from its own points and those of the slices just above and below (the mesh's rows are not level)
    const dIdx = [], dW = [], dHull = [], dOff = [0], dMax = [], dNb = [], keys = [...groups.keys()].sort((a, b2) => a - b2), gAt = new Map(keys.map((k, i) => [k, i]));
    let biggest = 0;
    for (const key of keys) {
      const gr = groups.get(key);
      for (let k = 0; k < gr.length; k += 2) { dIdx.push(gr[k]); dW.push(sstep(-0.02, 0.12, gr[k + 1])); dHull.push(gr[k + 1] > 0 ? 1 : 0); }
      dOff.push(dIdx.length); dMax.push(key < 100000 ? 0.5 : 0.32);
      dNb.push(gAt.get(key - 1) ?? -1, gAt.get(key + 1) ?? -1);
      biggest = Math.max(biggest, gr.length / 2 + (groups.get(key - 1)?.length || 0) / 2 + (groups.get(key + 1)?.length || 0) / 2);
    }
    const gmark = new Uint8Array(n), vmark = new Uint8Array(n); for (const i of dIdx) gmark[i] = 1;
    const dq = []; for (let q = 0; q < Qd.length; q += 4) if (gmark[Qd[q]] || gmark[Qd[q + 1]] || gmark[Qd[q + 2]] || gmark[Qd[q + 3]]) for (let k = 0; k < 4; k++) vmark[Qd[q + k]] = 1;
    for (let q = 0; q < Qd.length; q += 4) if (vmark[Qd[q]] || vmark[Qd[q + 1]] || vmark[Qd[q + 2]] || vmark[Qd[q + 3]]) dq.push(q);
    const dv = []; for (let i = 0; i < n; i++) if (vmark[i]) dv.push(i);
    const dress = {idx: Uint16Array.from(dIdx), w: Float32Array.from(dW), hull: Uint8Array.from(dHull), off: Uint32Array.from(dOff), max: Float32Array.from(dMax), nb: Int32Array.from(dNb),
      quads: Uint32Array.from(dq), verts: Uint32Array.from(dv), mark: vmark, crotchY,
      X: new Float32Array(biggest + 4), Z: new Float32Array(biggest + 4), O: new Uint16Array(biggest + 4), H: new Uint16Array(2 * biggest + 8), A: new Float32Array(2 * biggest + 8)};
    const out = c[key] = {
      dress, dotC: new Map(), P0: Float32Array.from(P), N0: Float32Array.from(N),
      index: new THREE.BufferAttribute(data.tri, 1),
      skinIndex: new THREE.BufferAttribute(bone, 4), skinWeight: new THREE.BufferAttribute(w, 4),
      ao: new THREE.BufferAttribute(data.get(who + '.ao'), 1, true), garm: new THREE.BufferAttribute(garm, 2), nail: new THREE.BufferAttribute(nail, 1), hem, hemM: new THREE.BufferAttribute(hemM, 1),
      w, mouth: mouthV, body: thin(body, 1000), arms: {l: thin(arms.l, 260), r: thin(arms.r, 260)}, legs: thin(legs.l, 500),
      crotch: J[ix.thigh_l].y - 0.9, legX: J[ix.thigh_l].x * 0.9, tipI, region,
    };
    return out;
  }
  setFade(to, now) { this.fadeTo = to; this.U.uFadeDir.value = to > 0.5 ? 1 : -1; if (now) { this.fade.x = to; this.fade.v = 0; } }
  // eyes and hair are not faded pixel by pixel: they change over half way
  showParts() {
    const on = this.fadeTo > 0.5 ? this.fade.x >= 0.5 : this.fade.x > 0.5;
    if (on === this.partsOn) return;
    this.partsOn = on;
    for (const e of this.eyes) e.visible = on;
    for (const k in this.attach) { const a = this.attach[k]; if (a?._meshes) for (const m of a._meshes) m.visible = on; }
    for (const k in this.layers) this.layers[k].show?.(on);
  }
  upload() { this.armsDirty = true; this.shapeVer = (this.shapeVer || 0) + 1; this.posA.needsUpdate = true; this.norA.needsUpdate = true; this.hem(); for (const k in this.attach) this.attach[k]?.follow?.(this.shape); for (const k in this.layers) this.layers[k].follow?.(this.shape); }
  // the top's lower hem as a smooth curve around the body: the height of the field's crossings in 48 directions, smoothed
  hem() {
    const H = this.st.hem, U = this.U.uHemC; if (!H) return;
    const P = this.shape.pos, G = this.st.garm.array, E = H.e, bins = H.bins, cnt = H.cnt, t = H.tmp;
    let cx = 0, cz = 0, m = 0;
    for (let k = 0; k < E.length; k += 2) { const a = E[k], c = E[k + 1], ga = G[a * 2], gc = G[c * 2], s = ga / (ga - gc); cx += P[a * 3] + (P[c * 3] - P[a * 3]) * s; cz += P[a * 3 + 2] + (P[c * 3 + 2] - P[a * 3 + 2]) * s; m++; }
    cx /= m; cz /= m; bins.fill(0); cnt.fill(0);
    for (let k = 0; k < E.length; k += 2) {
      const a = E[k], c = E[k + 1], ga = G[a * 2], gc = G[c * 2], s = ga / (ga - gc);
      const x = P[a * 3] + (P[c * 3] - P[a * 3]) * s, y = P[a * 3 + 1] + (P[c * 3 + 1] - P[a * 3 + 1]) * s, z = P[a * 3 + 2] + (P[c * 3 + 2] - P[a * 3 + 2]) * s;
      const u = (Math.atan2(x - cx, z - cz) / (2 * Math.PI) + 0.5) * 48, i0 = Math.floor(u) % 48, f = u - Math.floor(u), i1 = (i0 + 1) % 48;
      bins[i0] += y * (1 - f); cnt[i0] += 1 - f; bins[i1] += y * f; cnt[i1] += f;
    }
    // empty directions take their neighbours' height; then two rounds of smoothing around the ring
    for (let i = 0; i < 48; i++) if (cnt[i] > 0.05) bins[i] /= cnt[i]; else cnt[i] = 0;
    for (let i = 0; i < 48; i++) if (!cnt[i]) { let l = 1, r = 1; while (l < 48 && !cnt[(i - l + 48) % 48]) l++; while (r < 48 && !cnt[(i + r) % 48]) r++; const A = bins[(i - l + 48) % 48], B = bins[(i + r) % 48]; t[i] = A + (B - A) * l / (l + r); } else t[i] = bins[i];
    for (let it = 0; it < 2; it++) { for (let i = 0; i < 48; i++) bins[i] = (t[(i + 47) % 48] + 2 * t[i] + t[(i + 1) % 48]) / 4; t.set(bins); }
    this.U.uHemY.value.set(t); U.value.set(cx, cz, 1);
  }
  // clothes bridge the hollows: in each thin slice of the top or the shorts, the fabric's points go out to the slice's convex
  // outline (as a tape would), so the top spans the cleavage and the shorts span the cleft and the crotch; near the hem the fabric
  // comes back to the skin. Then the normals of that part are made anew. sh: a Shape of this figure (its pos and nor change).
  dress(sh) {
    const D = this.st.dress; if (!D) return;
    const P = sh.pos, idx = D.idx, wt = D.w, on = D.hull, off = D.off;
    const X = D.X, Z = D.Z, O = D.O, H = D.H, A = D.A;
    let moved = false;
    for (let gi = 0; gi < off.length - 1; gi++) {
      const a = off[gi], b = off[gi + 1], maxP = D.max[gi];
      let m = 0;
      for (let s = -1; s < 2; s++) {
        const g2 = s < 0 ? gi : D.nb[gi * 2 + s]; if (g2 < 0) continue;
        for (let k = off[g2]; k < off[g2 + 1]; k++) if (on[k]) { const i = idx[k]; X[m] = P[i * 3]; Z[m] = P[i * 3 + 2]; m++; }
      }
      if (m < 5) continue;
      const h = hullIdx(X, Z, m, O, H);
      if (h < 3) continue;
      let cx = 0, cz = 0; for (let j = 0; j < h; j++) { cx += X[H[j]]; cz += Z[H[j]]; } cx /= h; cz /= h;
      for (let j = 0; j < h; j++) A[j] = Math.atan2(Z[H[j]] - cz, X[H[j]] - cx);
      for (let k = a; k < b; k++) {
        const w = wt[k]; if (w <= 0) continue;
        const i = idx[k], px = P[i * 3] - cx, pz = P[i * 3 + 2] - cz, r = Math.sqrt(px * px + pz * pz); if (r < 1e-4) continue;
        const th = Math.atan2(pz, px);
        // the hull's edge in this direction (the angles go round once, counter-clockwise)
        let j = 0;
        for (; j < h; j++) { const a0 = A[j], a1 = A[(j + 1) % h]; let d1 = a1 - a0; if (d1 < 0) d1 += 2 * Math.PI; let dt = th - a0; if (dt < 0) dt += 2 * Math.PI; if (dt <= d1) break; }
        if (j === h) continue;
        const p0 = H[j], p1 = H[(j + 1) % h], ex = X[p1] - X[p0], ez = Z[p1] - Z[p0], ux = px / r, uz = pz / r;
        const den = ux * ez - uz * ex; if (Math.abs(den) < 1e-6) continue;
        const t = ((X[p0] - cx) * ez - (Z[p0] - cz) * ex) / den;
        const push = Math.min(maxP, t - r); if (push <= 1e-4) continue;
        const s = push * w; P[i * 3] += ux * s; P[i * 3 + 2] += uz * s; moved = true;
      }
    }
    if (!moved) return;
    // the normals of the dressed part
    const N = sh.nor, Q = this.data.quad, qs = D.quads, vs = D.verts;
    for (let k = 0; k < vs.length; k++) { const p = vs[k] * 3; N[p] = N[p + 1] = N[p + 2] = 0; }
    const mark = D.mark;
    for (let k = 0; k < qs.length; k++) {
      const q = qs[k], a = Q[q] * 3, b = Q[q + 1] * 3, c = Q[q + 2] * 3, d = Q[q + 3] * 3;
      const ux = P[c] - P[a], uy = P[c + 1] - P[a + 1], uz = P[c + 2] - P[a + 2], vx = P[d] - P[b], vy = P[d + 1] - P[b + 1], vz = P[d + 2] - P[b + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      if (mark[a / 3]) { N[a] += x; N[a + 1] += y; N[a + 2] += z; } if (mark[b / 3]) { N[b] += x; N[b + 1] += y; N[b + 2] += z; }
      if (mark[c / 3]) { N[c] += x; N[c + 1] += y; N[c + 2] += z; } if (mark[d / 3]) { N[d] += x; N[d + 1] += y; N[d + 2] += z; }
    }
    for (let k = 0; k < vs.length; k++) { const p = vs[k] * 3, l = 1 / (Math.sqrt(N[p] * N[p] + N[p + 1] * N[p + 1] + N[p + 2] * N[p + 2]) || 1); N[p] *= l; N[p + 1] *= l; N[p + 2] *= l; }
  }
  // where a slider's dot sits: on the part of its area that sticks out most in the direction the slider moves the body
  // (the belly at the front, the calf at the back, the chest at the front of the breast); the body file's own point otherwise
  dotAt(name, right) {
    const c = this.st.dotC; let d = c.get(name);
    if (!d) { d = this.findDot(name); c.set(name, d); }
    return right ? d[1] : d[0];
  }
  findDot(name) {
    const sh = this.shape, core = [sh.dot(name, false), sh.dot(name, true)];
    if (!sh.at.has(name)) return core;
    const g = sh.glow(name), P = this.st.P0, N = this.st.N0, n = this.n, T = this.data.twin;
    let cx = 0, cy = 0, cz = 0, sw = 0, nx = 0, ny = 0, nz = 0;
    for (let i = 0; i < n; i++) { const w = g[i]; if (w < 0.35 || P[i * 3] < -0.02) continue; const ww = w * w; cx += P[i * 3] * ww; cy += P[i * 3 + 1] * ww; cz += P[i * 3 + 2] * ww; nx += N[i * 3] * ww; ny += N[i * 3 + 1] * ww; nz += N[i * 3 + 2] * ww; sw += ww; }
    if (!sw) return core;
    cx /= sw; cy /= sw; cz /= sw; const nl = Math.hypot(nx, ny, nz); if (nl / sw < 0.3) return core;
    nx /= nl; ny /= nl; nz /= nl;
    let best = -1, bs = -1e9;
    for (let i = 0; i < n; i++) {
      if (g[i] < 0.5 || P[i * 3] < -0.02) continue;
      const px = P[i * 3] - cx, py = P[i * 3 + 1] - cy, pz = P[i * 3 + 2] - cz, al = px * nx + py * ny + pz * nz;
      const lat = Math.hypot(px - al * nx, py - al * ny, pz - al * nz), fa = N[i * 3] * nx + N[i * 3 + 1] * ny + N[i * 3 + 2] * nz;
      const s = al - 0.45 * lat + 0.3 * g[i] + 0.25 * fa + 0.15 * N[i * 3 + 2];
      if (s > bs) { bs = s; best = i; }
    }
    if (best < 0) return core;
    return [best, T ? T[best] : best];
  }
  setPose(name, now) {
    if (!this.poses[name]) return;
    if (name === this.poseTo && !now) return;
    this.armsDirty = true;
    if (now) { this.poseFrom = this.poseTo = name; this.poseK = 1; return; }
    // start from where the bones are now
    this.poseFrom = this.poseK < 1 ? '_now' : this.poseTo; if (this.poseK < 1) this.poses._now = this.L.map(q => q.clone());
    this.poseTo = name; this.poseK = 0;
  }
  // FK: world turns and joint places, in the figure's own space
  fk() {
    const {L, Wq, Wt} = this, J = this.kit.J, P = this.data.parent, v = this.tmp.v;
    for (const i of this.data.order) {
      const p = P[i];
      if (p < 0) { Wq[i].copy(L[i]); Wt[i].copy(J[i]).add(this.root); }
      else { Wq[i].copy(Wq[p]).multiply(L[i]); v.copy(J[i]).sub(J[p]).applyQuaternion(Wq[p]); Wt[i].copy(Wt[p]).add(v); }
    }
  }
  // a point of the mesh as the bones move it now (out: Vector3); with nrm a normal too
  skin(i, out, nrm, pos = this.shape.pos, norSrc = this.shape.nor) {
    const bone = this.data.bone, w = this.st.w, J = this.kit.J, v = this.tmp.v3;
    out.set(0, 0, 0); if (nrm) nrm.set(0, 0, 0);
    for (let k = 0; k < 4; k++) {
      const a = w[i * 4 + k]; if (!a) continue; const b = bone[i * 4 + k];
      v.set(pos[i * 3] - J[b].x, pos[i * 3 + 1] - J[b].y, pos[i * 3 + 2] - J[b].z).applyQuaternion(this.Wq[b]).add(this.Wt[b]); out.addScaledVector(v, a);
      if (nrm) { v.set(norSrc[i * 3], norSrc[i * 3 + 1], norSrc[i * 3 + 2]).applyQuaternion(this.Wq[b]); nrm.addScaledVector(v, a); }
    }
    if (nrm) nrm.normalize();
    return out;
  }
  // the whole movement for this frame: pose blend, breathing, weight shift, head, feet on the floor, arms clear of the body
  animate(t, dt, m) {
    const {L, kit} = this, ix = kit.ix, q = this.tmp.q, e = this.tmp.e;
    let moving = false;
    if (this.poseK < 1) { this.poseK = m.reduced ? 1 : Math.min(1, this.poseK + dt / 0.75); moving = true; }
    const A = this.poses[this.poseFrom], B = this.poses[this.poseTo], k = smooth(this.poseK);
    for (let i = 0; i < L.length; i++) L[i].copy(A[i]).slerp(B[i], k);
    const idle = m.idle ? 1 : 0, br = Math.sin(t * 2 * Math.PI / 4.6) * idle, sway = (Math.sin(t * 2 * Math.PI / 11) * 0.8 + Math.sin(t * 2 * Math.PI / 4.3) * 0.2) * idle;
    const rot = this.rotFn ||= (name, x, y, z) => { this.tmp.e.set(x * DEG, y * DEG, z * DEG); this.L[this.kit.ix[name]].multiply(this.tmp.q.setFromEuler(this.tmp.e)); };
    void q; void e;
    // breathing: the chest rises, the shoulders follow a little, the head stays
    rot('spine_02', -0.45 * br, 0, 0); rot('spine_03', -0.7 * br, 0, 0); rot('neck_01', 0.9 * br, 0, 0);
    rot('clavicle_l', 0, 0, 0.7 * br); rot('clavicle_r', 0, 0, -0.7 * br);
    // weight shift: the hips sway and tilt, the trunk counters it, the feet stay where they are
    this.root = this.tmp.v2.set(sway * 0.075, -0.025 - Math.abs(sway) * 0.02, 0);
    if (spring(this.heel, this.heelTo, m.reduced ? 80 : 9, m.reduced ? 1 : dt)) moving = true;
    this.group.position.y = -this.floor + this.heelLift(this.heel.x);
    rot('pelvis', 0, sway * 0.8, sway * 1.4); rot('spine_01', 0, -sway * 0.5, -sway * 1.2); rot('spine_03', 0, -sway * 0.3, -sway * 0.35);
    // the head follows the camera (and the pointer) a little
    const hy = this.head.yaw, hp = this.head.pitch;
    if (spring(hy, m.headYaw, m.reduced ? 60 : 3.2, dt)) moving = true;
    if (spring(hp, m.headPitch, m.reduced ? 60 : 3.2, dt)) moving = true;
    rot('neck_01', hp.x * 0.35 / DEG, hy.x * 0.4 / DEG, -sway * 0.4); rot('head', hp.x * 0.65 / DEG, hy.x * 0.6 / DEG, 0);
    this.fk();
    this.legs();
    this.arms(dt, m.snap);
    this.fk();
    for (let i = 0; i < L.length; i++) this.bones[i].quaternion.copy(L[i]);
    this.bones[ix.pelvis].position.copy(kit.J[ix.pelvis]).add(this.root);
    return moving;
  }
  // knees: feet stay planted, the legs bend as needed (two-bone reach); the legs step apart a little when the thighs are heavy
  legs() {
    const kit = this.kit, ix = kit.ix, J = kit.J, Q = THREE.Quaternion, V = THREE.Vector3;
    if (!this.footRest) {   // where the feet stand in the file's relaxed pose
      const save = this.root; this.root = new V(); const L0 = this.L.map(q => q.clone());
      for (let i = 0; i < this.L.length; i++) this.L[i].copy(kit.relaxed[i]); this.fk();
      this.footRest = {l: this.Wt[ix.foot_l].clone(), r: this.Wt[ix.foot_r].clone()};
      this.L.forEach((q, i) => q.copy(L0[i])); this.root = save; this.fk();
    }
    const out = this.legOut.x, heel = this.heel.x, S = this.lg ||= {pole: new V(), E: new V(), d0: new V(), d1: new V(), e: new V(), tw: new Q(), rt: new Q(), cw: new Q(), rk: new Q(), qi: new Q()};
    for (let si = 0; si < 2; si++) {
      const s = SIDES[si][0], g = SIDES[si][1];
      const th = ix['thigh_' + s], ca = ix['calf_' + s], fo = ix['foot_' + s], p = this.data.parent[th];
      const H = this.Wt[th], F = this.tmp.v.copy(this.footRest[s]); F.x += g * out;
      const a = J[th].distanceTo(J[ca]), b = J[ca].distanceTo(J[fo]);
      const pole = S.pole.set(0, 0, 1).applyQuaternion(this.Wq[ix.pelvis]); pole.y = 0; pole.normalize();
      const E = Kit.reach(H, F, a, b, pole, S.E);
      const thighW = S.tw.copy(this.Wq[p]).multiply(this.L[th]);
      const d0 = S.d0.copy(J[ca]).sub(J[th]).applyQuaternion(thighW).normalize(), Rt = S.rt.setFromUnitVectors(d0, S.e.copy(E).sub(H).normalize()).multiply(thighW);
      const calfW = S.cw.copy(Rt).multiply(this.L[ca]);
      const d1 = S.d1.copy(J[fo]).sub(J[ca]).applyQuaternion(calfW).normalize(), Rk = S.rk.setFromUnitVectors(d1, S.e.copy(F).sub(E).normalize()).multiply(calfW);
      const footW = heel ? (S.fw ||= new Q()).setFromAxisAngle(S.ax ||= new V(1, 0, 0), heel).multiply(kit.relW[fo]) : kit.relW[fo];   // shoes with a heel: the toes point down, the ball stays flat
      if (heel && ix['ball_' + s] != null) { const ba = ix['ball_' + s]; this.L[ba].copy(footW).invert().multiply(kit.relW[ba]); }
      this.L[th].copy(this.Wq[p]).invert().multiply(Rt); this.L[ca].copy(S.qi.copy(Rt).invert()).multiply(Rk); this.L[fo].copy(S.qi.copy(Rk).invert()).multiply(footW);
    }
    this.fk();
  }
  // the arms' room: the lower arm and hand never sink into the hips, belly or thighs (they turn out at the shoulder)
  arms(dt, snap) {
    // nothing changed in the shapes or the pose: the arms keep the room worked out before
    if (!snap && (!this.armsDirty || this.armsLazy) && (this.poseK >= 1 || this.armsLazy) && this.tot) {
      spring(this.legOut, this.legT, 14, dt);
      for (let side = 0; side < 2; side++) { const sp = this.lift[side]; spring(sp, this.tot[side], 30, dt); if (Math.abs(sp.x) > 1e-6) this.turnArm(SIDES[side][0], SIDES[side][1], sp.x); }
      return;
    }
    this.armsDirty = false; this.tot ||= [0, 0];
    const kit = this.kit, ix = kit.ix, st = this.st, v = this.tmp.v, grid = Figure.grid ||= {y0: -9.5, z0: -4, dy: 0.2, dz: 0.25, ny: 120, nz: 44, a: new Float32Array(120 * 44 * 2)};
    const G = grid.a; G.fill(-99);
    const nsh = 1 + this.extra.length, shapeK = k => k ? this.extra[k - 1] : this.shape;
    for (let si = 0; si < nsh; si++) for (const i of st.body) {
      const sh = shapeK(si);
      this.skin(i, v, null, sh.pos);
      const yb = Math.floor((v.y - grid.y0) / grid.dy), zb = Math.floor((v.z - grid.z0) / grid.dz);
      if (yb < 0 || yb >= grid.ny || zb < 0 || zb >= grid.nz) continue;
      const c = (yb * grid.nz + zb) * 2;
      if (v.x > G[c]) G[c] = v.x; if (-v.x > G[c + 1]) G[c + 1] = -v.x;
    }
    // heavy thighs: step the feet apart so the legs do not cut into each other
    let need = 0;
    for (let si = 0; si < nsh; si++) { const sh = shapeK(si); for (const i of st.legs) { const x = sh.pos[i * 3], r = kit.J[ix.thigh_l].y - sh.pos[i * 3 + 1]; if (r > 1.2) need = Math.max(need, (0.04 - x) / r); } }
    const legT = clamp(need, 0, 0.12) * (kit.J[ix.thigh_l].y - kit.J[ix.foot_l].y);
    this.legT = legT;
    if (snap) { this.legOut.x = legT; this.legOut.v = 0; } else spring(this.legOut, legT, 14, dt);
    const proud = this.poseTo === 'proud' ? smooth(this.poseK) : this.poseFrom === 'proud' ? 1 - smooth(this.poseK) : 0;
    for (let side = 0; side < 2; side++) {
      const s = SIDES[side][0], g = SIDES[side][1];
      const up = ix['upperarm_' + s], S = this.Wt[up], list = st.arms[s];
      let total = 0;
      for (let it = 0; it < 3; it++) {
        let worst = -1e9;
        for (const i of list) {
          this.skin(i, v);
          const yb = Math.floor((v.y - grid.y0) / grid.dy), zb = Math.floor((v.z - grid.z0) / grid.dz);
          if (yb < 0 || yb >= grid.ny) continue;
          let m = -99;
          for (let dyb = -1; dyb <= 1; dyb++) for (let dzb = -1; dzb <= 1; dzb++) { const y2 = yb + dyb, z2 = zb + dzb; if (y2 < 0 || y2 >= grid.ny || z2 < 0 || z2 >= grid.nz) continue; const c = G[(y2 * grid.nz + z2) * 2 + side]; if (c > m) m = c; }
          if (m < -50) continue;
          const ddx = v.x - S.x, ddy = v.y - S.y, r = Math.max(1.2, Math.sqrt(ddx * ddx + ddy * ddy));
          const nd = (m + 0.07 - g * v.x) / r;
          if (nd > worst) worst = nd;
        }
        if (worst < -1e8) break;
        const lo = -0.12 * proud;   // only hands at the waist are drawn in to touch it
        const step = it === 0 ? Math.max(worst, lo) : Math.max(worst, lo - total);
        if (Math.abs(step) < 2e-4) break;
        total += step; this.turnArm(s, g, step);
        if (total > 0.6) break;
      }
      // soft: the extra turn follows quickly but never jumps
      const sp = this.lift[side]; this.tot[side] = total;
      if (snap) { sp.x = total; sp.v = 0; }
      else { spring(sp, total, 30, dt); const d = sp.x - total; if (Math.abs(d) > 1e-5) this.turnArm(s, g, d); }
    }
  }
  // how much higher the figure stands when the heels are lifted by this angle (decimetres)
  heelLift(a) { if (!a) return 0; const ix = this.kit.ix, J = this.kit.J, r = J[ix.ball_l].clone().sub(J[ix.foot_l]).applyQuaternion(this.kit.relW[ix.foot_l]); return (-r.y * Math.cos(a) + r.z * Math.sin(a)) + r.y; }
  turnArm(s, g, ang) {
    const ix = this.kit.ix, c = ix['clavicle_' + s], u = ix['upperarm_' + s], q = this.tmp.q2;
    // a turn about the forward axis at the shoulder, written into the upper arm's own turn
    q.setFromAxisAngle(this.tmp.v3.set(0, 0, 1), g * ang);
    const Wc = this.Wq[c], inv = this.tmp.q.copy(Wc).invert();
    this.L[u].premultiply(inv.multiply(q).multiply(Wc));
    this.fk();
  }
}
Figure.grid = null;

// ---------------------------------------------------------------------------------------------------------------------
// Measuring: the convex outline of a cross-section (a tape bridges the hollows). Points in X, Z (m of them); O: scratch order,
// H: the outline's point numbers (counter-clockwise); returns how many
const crossXZ = (X, Z, o, a, b) => (X[a] - X[o]) * (Z[b] - Z[o]) - (Z[a] - Z[o]) * (X[b] - X[o]);
function hullIdx(X, Z, m, O, H) {
  for (let p = 0; p < m; p++) O[p] = p;
  for (let p = 1; p < m; p++) { const o = O[p]; let q = p - 1; while (q >= 0 && (X[O[q]] > X[o] || (X[O[q]] === X[o] && Z[O[q]] > Z[o]))) { O[q + 1] = O[q]; q--; } O[q + 1] = o; }
  const cr = (o, a, b) => (X[a] - X[o]) * (Z[b] - Z[o]) - (Z[a] - Z[o]) * (X[b] - X[o]);
  let h = 0;
  for (let p = 0; p < m; p++) { const o = O[p]; while (h >= 2 && cr(H[h - 2], H[h - 1], o) <= 0) h--; H[h++] = o; }
  for (let p = m - 2, t = h + 1; p >= 0; p--) { const o = O[p]; while (h >= t && cr(H[h - 2], H[h - 1], o) <= 0) h--; H[h++] = o; }
  return Math.max(0, h - 1);
}
class Tapes {
  // rings: waist, hips, chest (trunk), thigh (left), upper arm (left): planes in the rest pose, carried by one bone each
  constructor(fig) {
    const data = fig.data, kit = fig.kit, ix = kit.ix, J = kit.J, mark = fig.b.mark, bone = data.bone, Q = data.quad, P = fig.shape.base, st = fig.st;
    const trunk = new Set(['pelvis', 'spine_01', 'spine_02', 'spine_03', 'thigh_l', 'thigh_r'].map(n => ix[n])), armL = new Set();
    for (const nm of data.bones) if (/^(clavicle|upperarm|lowerarm|hand|index|middle|ring|pinky|thumb)/.test(nm)) armL.add(ix[nm]);
    const ua = J[ix.upperarm_l], ub = J[ix.lowerarm_l], ad = ub.clone().sub(ua).normalize(), am = ua.clone().lerp(ub, 0.45);
    const e1 = new THREE.Vector3(0, 0, 1).sub(ad.clone().multiplyScalar(ad.z)).normalize(), e2 = new THREE.Vector3().crossVectors(ad, e1);
    const def = [
      {name: 'chest', bone: 'spine_03', y: () => fig.shape.pos[st.tipI * 3 + 1], keep: i => trunk.has(bone[i * 4]) || bone[i * 4] === ix.spine_03},
      {name: 'waist', bone: 'spine_02', y: () => mark.waist, keep: i => trunk.has(bone[i * 4])},
      {name: 'hips', bone: 'pelvis', y: () => mark.hipy - 0.25, keep: i => trunk.has(bone[i * 4]) || bone[i * 4] === ix.thigh_l || bone[i * 4] === ix.thigh_r},
      {name: 'thigh', bone: 'thigh_l', y: () => J[ix.thigh_l].y - 1.45, keep: i => (bone[i * 4] === ix.thigh_l) && P[i * 3] > 0.05},
      {name: 'arm', bone: 'upperarm_l', plane: {o: am, n: ad, e1, e2}, keep: i => bone[i * 4] === ix.upperarm_l},
    ];
    this.fig = fig; this.rings = []; this.v = new THREE.Vector3();
    let most = 8;
    for (const d of def) {
      // edges near the plane (in the rest shape and a margin for sliders that move points up and down)
      const y0 = d.plane ? 0 : d.y(), edges = [];
      const h = i => d.plane ? (P[i * 3] - d.plane.o.x) * d.plane.n.x + (P[i * 3 + 1] - d.plane.o.y) * d.plane.n.y + (P[i * 3 + 2] - d.plane.o.z) * d.plane.n.z : P[i * 3 + 1] - y0;
      const seen = new Set();
      for (let q = 0; q < Q.length; q += 4) for (let k = 0; k < 4; k++) {
        const a = Q[q + k], b = Q[q + (k + 1) % 4], key = a < b ? a * 65536 + b : b * 65536 + a;
        if (seen.has(key)) continue; seen.add(key);
        if (!d.keep(a) || !d.keep(b)) continue;
        const ha = h(a), hb = h(b);
        if (Math.min(ha, hb) > 0.7 || Math.max(ha, hb) < -0.7) continue;
        edges.push(a, b);
      }
      most = Math.max(most, edges.length / 2);
      const N = 160, geo = new THREE.BufferGeometry(), pos = new Float32Array(N * 2 * 3), uv = new Float32Array(N * 2 * 2), idx = [];
      for (let i = 0; i < N; i++) { const a = i * 2, b = ((i + 1) % N) * 2; idx.push(a, a + 1, b, b, a + 1, b + 1); }
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2).setUsage(THREE.DynamicDrawUsage)); geo.setIndex(idx);
      this.rings.push(Object.assign(d, {edges: Uint16Array.from(edges), geo, N, cm: 0, on: false, ver: -1, ok: false, yy: 0, loc: new Float32Array(N * 2), ring3: new Float32Array(N * 3)}));
    }
    // scratch for the sections (no new arrays per picture)
    this.X = new Float32Array(most + 4); this.Z = new Float32Array(most + 4); this.O = new Uint16Array(most + 4); this.H = new Uint16Array(2 * most + 8); this.L = new Float32Array(2 * most + 8);
  }
  // the outline of one ring for a shape (pos): fills this.X/Z/H (h points) and returns the perimeter in cm
  section(r, pos) {
    const E = r.edges, pl = r.plane, X = this.X, Z = this.Z;
    const y = pl ? 0 : r.y();
    let m = 0;
    for (let k = 0; k < E.length; k += 2) {
      const a = E[k], b = E[k + 1];
      let ha, hb;
      if (pl) { ha = (pos[a * 3] - pl.o.x) * pl.n.x + (pos[a * 3 + 1] - pl.o.y) * pl.n.y + (pos[a * 3 + 2] - pl.o.z) * pl.n.z; hb = (pos[b * 3] - pl.o.x) * pl.n.x + (pos[b * 3 + 1] - pl.o.y) * pl.n.y + (pos[b * 3 + 2] - pl.o.z) * pl.n.z; }
      else { ha = pos[a * 3 + 1] - y; hb = pos[b * 3 + 1] - y; }
      if ((ha > 0) === (hb > 0)) continue;
      const t = ha / (ha - hb), x = pos[a * 3] + (pos[b * 3] - pos[a * 3]) * t, yy = pos[a * 3 + 1] + (pos[b * 3 + 1] - pos[a * 3 + 1]) * t, z = pos[a * 3 + 2] + (pos[b * 3 + 2] - pos[a * 3 + 2]) * t;
      if (pl) { const dx = x - pl.o.x, dy = yy - pl.o.y, dz = z - pl.o.z; X[m] = dx * pl.e1.x + dy * pl.e1.y + dz * pl.e1.z; Z[m] = dx * pl.e2.x + dy * pl.e2.y + dz * pl.e2.z; }
      else { X[m] = x; Z[m] = z; }
      m++;
    }
    this.h = 0; this.yy = y;
    if (m < 3) return 0;
    const H = this.H, h = this.h = hullIdx(X, Z, m, this.O, H);
    let per = 0;
    for (let i = 0; i < h; i++) { const a = H[i], b = H[(i + 1) % h], ex = X[b] - X[a], ez = Z[b] - Z[a]; per += Math.sqrt(ex * ex + ez * ez); }
    return per * 10;
  }
  measure(pos) { const o = {}; for (const r of this.rings) o[r.name] = Math.round(this.section(r, pos) * 10) / 10; return o; }
  // updates the visible rings: the outline only when the shape changed, the ring's place (carried by its bone) every picture
  update(list) {
    const fig = this.fig, kit = fig.kit, J = kit.J, v = this.v;
    for (const r of this.rings) {
      const on = list.includes(r.name);
      if (!on) { r.on = false; continue; }
      if (r.ver !== fig.shapeVer) {
        r.ver = fig.shapeVer; r.cm = this.section(r, fig.shape.pos); r.yy = this.yy;
        const H = this.H, h = this.h, X = this.X, Z = this.Z, L = this.L;
        r.ok = h >= 3;
        if (r.ok) {
          // resample by length and push out a little from the middle
          L[0] = 0; for (let i = 0; i < h; i++) { const a = H[i], b = H[(i + 1) % h], ex = X[b] - X[a], ez = Z[b] - Z[a]; L[i + 1] = L[i] + Math.sqrt(ex * ex + ez * ez); }
          let cx = 0, cy = 0; for (let i = 0; i < h; i++) { cx += X[H[i]]; cy += Z[H[i]]; } cx /= h; cy /= h;
          const tot = L[h], N = r.N; let j = 0;
          for (let i = 0; i < N; i++) {
            const s = tot * i / N; while (j < h - 1 && L[j + 1] < s) j++;
            const a = H[j], b = H[(j + 1) % h], f = (s - L[j]) / ((L[j + 1] - L[j]) || 1);
            let x = X[a] + (X[b] - X[a]) * f, z = Z[a] + (Z[b] - Z[a]) * f; const dx = x - cx, dz = z - cy, dl = Math.sqrt(dx * dx + dz * dz) || 1; x += dx / dl * 0.03; z += dz / dl * 0.03;
            r.loc[i * 2] = x; r.loc[i * 2 + 1] = z;
            const uv = r.geo.attributes.uv.array; uv[i * 4] = s * 10; uv[i * 4 + 1] = 0; uv[i * 4 + 2] = s * 10; uv[i * 4 + 3] = 1;
          }
          r.geo.attributes.uv.needsUpdate = true;
        }
      }
      r.on = r.ok; if (!r.on) continue;
      const N = r.N, pos = r.geo.attributes.position.array, bi = kit.ix[r.bone], Wq = fig.Wq[bi], Wt = fig.Wt[bi], pl = r.plane;
      for (let i = 0; i < N; i++) {
        const x = r.loc[i * 2], z = r.loc[i * 2 + 1];
        for (let k = 0; k < 2; k++) {
          const off = (k ? 1 : -1) * 0.055;
          if (pl) v.copy(pl.o).addScaledVector(pl.e1, x).addScaledVector(pl.e2, z).addScaledVector(pl.n, off);
          else v.set(x, r.yy + off, z);
          v.sub(J[bi]).applyQuaternion(Wq).add(Wt);
          pos[(i * 2 + k) * 3] = v.x; pos[(i * 2 + k) * 3 + 1] = v.y; pos[(i * 2 + k) * 3 + 2] = v.z;
        }
        r.ring3[i * 3] = (pos[i * 6] + pos[i * 6 + 3]) / 2; r.ring3[i * 3 + 1] = (pos[i * 6 + 1] + pos[i * 6 + 4]) / 2; r.ring3[i * 3 + 2] = (pos[i * 6 + 2] + pos[i * 6 + 5]) / 2;
      }
      r.geo.attributes.position.needsUpdate = true;
    }
  }
}
function tapeMaterial(hidden) {
  return new THREE.ShaderMaterial({
    uniforms: {uOp: {value: hidden ? 0.1 : 1}, uHid: {value: hidden ? 1 : 0}},
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: /* glsl */`
varying vec2 vUv; uniform float uOp, uHid;
void main() {
  float cm = vUv.x, w = fwidth(cm), e = abs(vUv.y - 0.5) * 2.0;
  float t1 = 1.0 - smoothstep(0.0, w * 1.2, abs(fract(cm) - 0.5) * -1.0 + 0.5 - 0.06);
  float t5 = 1.0 - smoothstep(0.0, w * 1.2, abs(fract(cm / 5.0) - 0.5) * -5.0 + 2.5 - 0.1);
  float tick = max(t1 * step(0.45, e) * (1.0 - smoothstep(0.35, 0.8, w)), t5 * step(0.15, e));
  vec3 c = mix(vec3(1.0, 0.92, 0.97), vec3(1.0, 0.18, 0.53), 0.25);
  c = mix(c, vec3(0.3, 0.05, 0.18), tick * 0.85 * (1.0 - uHid));
  float edge = smoothstep(1.0, 0.82, e);
  gl_FragColor = vec4(c * 1.2, edge * 0.92 * uOp);
}`, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, depthFunc: hidden ? THREE.GreaterDepth : THREE.LessEqualDepth,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
}

// ---------------------------------------------------------------------------------------------------------------------
async function getData(base) {
  const url = new URL('body3d/body3d.bin', base).href;
  if (!dataCache.has(url)) dataCache.set(url, load(url).catch(e => { dataCache.delete(url); throw e; }));
  return dataCache.get(url);
}
function webglOK() {
  try { const c = document.createElement('canvas'); const g = c.getContext('webgl2'); if (!g) return false; g.getExtension('WEBGL_lose_context')?.loseContext(); return true; } catch { return false; }
}

export async function create(opts = {}) {
  try { THREE ||= await import('three'); } catch { throw new Error('module'); }
  if (!webglOK()) throw new Error('webgl');
  let data;
  try { data = await getData(opts.base || new URL('../', import.meta.url)); } catch { throw new Error('data'); }
  if (typeof opts.tattoo === 'function') Figure.tattoo = opts.tattoo;                   // a tattoo's picture: id => URL
  return new Stage(data, opts);
}

class Stage {
  constructor(data, opts) {
    this.data = data; this.words = Object.assign({}, WORDS, opts.words || {}); this.base = opts.base;
    this.ev = {}; this.cur = 'lucia'; this.vals = {lucia: {}, jason: {}}; this.beforeVals = {lucia: null, jason: null};
    this.mode = 'off'; this.splitX = 0.5; this.dotList = null; this.focusName = null; this.tapeOn = false; this.sculptOn = false;
    this.poseName = 'relaxed'; this.viewName = 'full'; this.spinOn = false; this.disposed = false; this.lost = false;
    this.specs = {hair: {}, beard: {}, brows: {}};
    this.reducedOpt = opts.reduced ?? null;
    this.mq = matchMedia('(prefers-reduced-motion: reduce)');
    this.reduced = this.reducedOpt ?? this.mq.matches;
    this.onMQ = () => { if (this.reducedOpt == null) { this.reduced = this.mq.matches; this.markReduced?.(); this.kick(); } };
    this.mq.addEventListener?.('change', this.onMQ);

    // DOM
    const el = this.el = document.createElement('div'); el.className = 'b3';
    this.markReduced = () => { el.classList.toggle('b3-reduced', !!this.reduced); el.classList.toggle('b3-motion', this.reducedOpt === false); };
    this.markReduced();
    const cv = this.canvas = document.createElement('canvas'); cv.className = 'b3-cv'; cv.tabIndex = 0; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', this.words.stage);
    el.append(cv);
    const svg = this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'b3-lines'); svg.setAttribute('aria-hidden', 'true');
    this.line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline'); this.line.setAttribute('class', 'b3-line'); svg.append(this.line);
    this.dotLayer = document.createElement('div'); this.dotLayer.className = 'b3-dots';
    this.label = document.createElement('div'); this.label.className = 'b3-label'; this.label.setAttribute('aria-hidden', 'true');
    this.label.innerHTML = '<b class="b3-label-n"></b><span class="b3-label-v"></span>';
    this.tapeLayer = document.createElement('div'); this.tapeLayer.className = 'b3-tapes'; this.tapeLayer.setAttribute('aria-hidden', 'true');
    this.splitEl = document.createElement('div'); this.splitEl.className = 'b3-split'; this.splitEl.hidden = true;
    this.splitEl.innerHTML = `<span class="b3-split-tag b3-split-b"></span><span class="b3-split-tag b3-split-a"></span><button type="button" class="b3-split-h"></button>`;
    this.splitEl.querySelector('.b3-split-b').textContent = this.words.before; this.splitEl.querySelector('.b3-split-a').textContent = this.words.after;
    this.splitEl.querySelector('.b3-split-h').setAttribute('aria-label', this.words.split);
    el.append(svg, this.tapeLayer, this.dotLayer, this.label, this.splitEl);

    // renderer
    let r;
    try { r = this.renderer = new THREE.WebGLRenderer({canvas: cv, antialias: true, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: false}); }
    catch { throw new Error('webgl'); }
    r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.NeutralToneMapping; r.toneMappingExposure = 1.15;
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.VSMShadowMap; r.localClippingEnabled = true;
    this.maxRatio = Math.min(2, devicePixelRatio || 1); this.ratio = this.maxRatio;
    this.w = this.world = null;
    this.Room = makeRoomClass();
    this.build();

    // events
    this.bindEvents();
    this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(el);
    this.io = new IntersectionObserver(es => { this.inView = es[es.length - 1].isIntersecting; if (this.inView) this.kick(); }); this.io.observe(el); this.inView = true;
    this.onLost = e => { e.preventDefault(); this.lost = true; cancelAnimationFrame(this.raf); this.raf = 0; this.emit('lost', {}); };
    this.onRestored = () => { this.lost = false; this.world.env(); Object.values(this.figs).forEach(f => f && f.upload()); this.kick(); this.emit('ready', {restored: true}); };
    cv.addEventListener('webglcontextlost', this.onLost); cv.addEventListener('webglcontextrestored', this.onRestored);

    // hair (another helper's module): optional
    this.maker = null;
    this.hairP = import('./hair.js').then(m => { if (this.disposed) return; this.maker = m.makeHair(THREE, data); this.maker.warm?.(); this.applyAllHair(); }).catch(() => { this.maker = null; });

    this.t0 = performance.now(); this.last = this.t0; this.time = 0;
    this.perf = {ms: 0, n: 0, fps: 60, gap: 16.7, slow: 0, good: 0, lastStep: 0};
    this.resize(); this.view('full', {now: true}); this.frame(performance.now(), true);
    setTimeout(() => { if (this.disposed) return; this.emit('ready', {}); this.snapWarm(); }, 0);
  }
  build() {
    const r = this.renderer, Wd = this.world = makeWorld(r, false); Wd.Q.Room = this.Room; Wd.env();
    this.scene = Wd.scene;
    this.camera = new THREE.PerspectiveCamera(22, 1, 0.5, 400);
    this.U0 = {uTime: {value: 0}, uGlowCol: {value: new THREE.Color(0xff2e88)}, uScanT: {value: 0}};
    this.figs = {lucia: null, jason: null};
    this.cam = {yaw: {x: 0, v: 0}, pitch: {x: 0, v: 0}, dist: {x: 30, v: 0}, ty: {x: 9, v: 0}, tyT: 9, yawT: 0, pitchT: 0, distT: 30, vel: 0};
    this.glow = {amt: {x: 0, v: 0}, mix: {x: 0, v: 0}, name: [null, null], slot: 0, scan: 0};
    this.ghost = [ghostMaterial(false), ghostMaterial(true)];
    this.tapeMats = [tapeMaterial(false), tapeMaterial(true)];
    this.fig(this.cur);
    this.pickRT = new THREE.WebGLRenderTarget(1, 1, {type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: true});
    this.pickMat = pickMaterial(); this.pickBuf = new Float32Array(4);
    this.planeA = new THREE.Plane(); this.planeB = new THREE.Plane();
  }
  // the figure of one character (made on first use)
  fig(who) {
    let f = this.figs[who];
    if (f) return f;
    f = this.figs[who] = new Figure(this.data, who, this.U0);
    f.shape.set(this.vals[who], true); f.dress(f.shape); f.upload();
    f.setFade(who === this.cur ? 1 : 0, true); f.group.visible = who === this.cur;
    f.setPose(this.poseName, true);
    this.scene.add(f.group);
    f.before = null; f.tapes = new Tapes(f); f.tapeMeshes = [];
    for (const rg of f.tapes.rings) {
      const a = new THREE.Mesh(rg.geo, this.tapeMats[0]), b = new THREE.Mesh(rg.geo, this.tapeMats[1]);
      a.frustumCulled = b.frustumCulled = false; a.renderOrder = 6; b.renderOrder = 5; a.visible = b.visible = false; f.group.add(a, b); f.tapeMeshes.push([a, b]);
    }
    if (this.maker) this.applyHair(f);
    return f;
  }
  // ------------------------------------------------------------------ public API
  mount(parent) {
    if (this.disposed || !(parent instanceof Element)) return;
    if (this.el.parentNode !== parent) parent.append(this.el);
    this.resize(); this.frame(performance.now(), true);
  }
  on(name, fn) { (this.ev[name] ||= []).push(fn); return () => { this.ev[name] = this.ev[name].filter(x => x !== fn); }; }
  emit(name, d) { for (const fn of this.ev[name] || []) { try { fn(d); } catch (e) { console.error(e); } } }
  who(i) {
    if (this.disposed) return;
    const who = WHO[i] || (WHO.includes(i) ? i : 'lucia');
    if (who === this.cur) return;
    const old = this.figs[this.cur], f = this.fig(who), a = this.frameFor(this.viewName, this.aspect, old || f);
    this.cur = who;
    f.group.visible = true; f.setFade(1, this.reduced); f.setPose(this.poseName, true); if (old) old.setFade(0, this.reduced);
    this.syncBefore(); this.setGlowTarget(); this.renderDots();
    // the user's turn and zoom stay; only the framing follows the other figure's height
    this.refit(a, this.frameFor(this.viewName, this.aspect, f)); this.kick();
  }
  set(values, o = {}) {
    this.vals[this.cur] = Object.assign({}, values || {});
    const f = this.fig(this.cur); f.shape.set(this.vals[this.cur], !!o.now || this.reduced);
    if (o.now || this.reduced) { f.dress(f.shape); f.upload(); f.snapArms = true; }
    this.kick();
  }
  before(values) { this.beforeVals[this.cur] = values ? Object.assign({}, values) : null; this.syncBefore(); this.kick(); }
  compare(mode) { this.mode = ['ghost', 'split'].includes(mode) ? mode : 'off'; this.syncBefore(); this.splitEl.hidden = this.mode !== 'split'; this.kick(); }
  hair(spec) { if (this.disposed) return; this.specs.hair[this.cur] = spec || null; this.applyHair(this.fig(this.cur), 'hair'); }
  beard(spec) { if (this.disposed) return; this.specs.beard[this.cur] = this.cur === 'lucia' ? null : spec || null; this.applyHair(this.fig(this.cur), 'beard'); }
  brows(spec) { if (this.disposed) return; this.specs.brows[this.cur] = spec || null; this.applyHair(this.fig(this.cur), 'brows'); }
  // what the figure shown has on. Each gives a Promise and says what it drew.
  // ink([{id, zone}]) tattoos; salon({look, nails, toes}) make-up and nail polish; wear([garment specs], {now}) clothes, shoes, hats, jewellery
  ink(list) { return this.layer('ink', f => f.layers.ink.set(f.who, Array.isArray(list) ? list : [])); }
  layer(name, fn) {
    if (this.disposed) return Promise.resolve(null);
    const f = this.fig(this.cur);
    return Promise.resolve().then(() => fn(f)).then(said => { if (!this.disposed) { if (this.reduced) for (let i = 0; i < 40 && Object.values(f.layers).some(l => l.step?.(1, 0)); i++); f.armsDirty = true; this.kick(); } return said; });
  }
  // the camera goes to a tattoo of the figure shown
  seeInk(id) {
    if (this.disposed) return false;
    const f = this.fig(this.cur), s = f.layers.ink.spot(id); if (!s) return false;
    const C = this.cam, p = f.skin(s.point, new THREE.Vector3()), up = f.floor, q = new THREE.Vector3(...s.out), yaw = Math.atan2(q.x, q.z);
    C.vel = 0; this.spinOn = false; C.yawT = C.yaw.x + wrapPi(yaw - C.yaw.x); C.tyT = p.y - up; C.distT = Math.min(C.distT, (f.b.mark.head - up) * 1.15); C.pitchT = 4 * DEG;
    if (this.reduced) { C.yaw.x = C.yawT; C.ty.x = C.tyT; C.dist.x = C.distT; C.pitch.x = C.pitchT; } this.kick(); return true;
  }
  view(name, o = {}) {
    if (this.disposed) return;
    if (!VIEWS.includes(name)) name = 'full';
    const was = this.viewName; this.viewName = name; if (name !== was) this.spinOn = false;
    const C = this.cam, F = this.frameFor(name, this.aspect);
    C.tyT = F.ty; C.distT = F.dist; C.pitchT = F.pitch; C.yawT = C.yaw.x + wrapPi(F.yaw - C.yaw.x); C.fullDist = F.full; C.vel = 0;
    if (o.now || this.reduced) { C.yaw.x = C.yawT; C.pitch.x = C.pitchT; C.dist.x = C.distT; C.ty.x = C.tyT; C.yaw.v = C.pitch.v = C.dist.v = C.ty.v = 0; }
    this.kick();
  }
  turn(deg) {
    deg = Number(deg); if (this.disposed || !Number.isFinite(deg)) return;
    const C = this.cam; C.vel = 0; C.yawT -= clamp(deg, -720, 720) * DEG;
    // never more than a turn and a half away from where the camera is
    C.yawT = C.yaw.x + clamp(C.yawT - C.yaw.x, -3 * Math.PI, 3 * Math.PI);
    if (this.reduced) C.yaw.x = C.yawT; this.kick();
  }
  spin(on) { this.spinOn = !!on && !this.reduced; this.kick(); }
  pose(name) { if (!POSES.includes(name)) return; this.poseName = name; for (const w of WHO) this.figs[w]?.setPose(name, this.reduced || w !== this.cur); this.kick(); }
  dots(list) { this.dotList = Array.isArray(list) ? list.map(d => Object.assign({}, d)) : null; this.renderDots(); this.kick(); }
  focus(name, o = {}) {
    name = name || null;
    if (name === this.focusName && !o.turn) return;
    this.focusName = name; this.focusTurn = !!o.turn && !!name; this.setGlowTarget(); this.renderDots(); this.kick();
  }
  value(name, text) {
    const t = text == null ? '' : String(text);
    for (const d of this.dotList || []) if (d.name === name) d.value = t;
    if (name === this.focusName) { this.label.querySelector('.b3-label-v').textContent = t; this.labelSize = null; }
    if (this.dotEls) for (const b of this.dotEls.values()) if (b.dataset.name === name) b.setAttribute('aria-label', (b._d?.label || name) + (t ? ', ' + t : ''));
  }
  tape(on) { this.tapeOn = !!on; this.tapeLayer.classList.toggle('on', this.tapeOn); if (!this.tapeOn && this.tapeEls) for (const e of this.tapeEls.values()) e.hidden = true; this.kick(); }
  sculpt(on) { this.sculptOn = !!on; this.el.classList.toggle('b3-sculpt', this.sculptOn); }
  measure() {
    const f = this.fig(this.cur), m = (vals) => {
      const sh = (this.scratch ||= {})[this.cur] ||= new Shape(this.data, this.cur);
      sh.set(vals || {}, true);
      const o = f.tapes.measure(sh.pos);
      let lo = 1e9, hi = -1e9; for (let i = 1; i < sh.pos.length; i += 3) { if (sh.pos[i] < lo) lo = sh.pos[i]; if (sh.pos[i] > hi) hi = sh.pos[i]; }
      o.height = Math.round((hi - lo) * 100) / 10; return o;
    };
    const after = m(this.vals[this.cur]), bv = this.beforeVals[this.cur];
    return Object.assign(after, {before: bv ? m(bv) : null});
  }
  // for tests: run time forward at once (sec seconds at 60 pictures a second), returns the processor time per picture in ms
  _advance(sec = 1) { const n = Math.max(1, Math.round(sec * 60)); let t = this.last || performance.now(); const t0 = performance.now(); for (let i = 0; i < n; i++) { t += 1000 / 60; this.last = t - 1000 / 60; this.lastDraw = t - 1000 / 60; this.frame(t, true); } cancelAnimationFrame(this.raf); this.raf = 0; this.last = performance.now(); this.lastDraw = this.last; this.kick(); return (performance.now() - t0) / n; }
  stats() { return {ms: +this.perf.ms.toFixed(2), fps: Math.round(this.perf.fps), triangles: this.renderer.info.render.triangles, ratio: this.ratio, calls: this.renderer.info.render.calls}; }
  // ------------------------------------------------------------------ before / compare
  syncBefore() {
    for (const who of WHO) {
      const f = this.figs[who]; if (!f) continue;
      const want = !!(who === this.cur && this.mode !== 'off' && this.beforeVals[who]);
      if (want && !f.before) {
        // made once and kept (hidden when not used): its geometry shares the figure's own attributes, so it is never disposed alone
        const sh = new Shape(this.data, who), g = new THREE.BufferGeometry();
        for (const [k, a] of Object.entries(f.geo.attributes)) if (k !== 'position' && k !== 'normal') g.setAttribute(k, a);
        g.setIndex(f.geo.index);
        const pa = new THREE.BufferAttribute(sh.pos, 3).setUsage(THREE.DynamicDrawUsage), na = new THREE.BufferAttribute(sh.nor, 3).setUsage(THREE.DynamicDrawUsage);
        g.setAttribute('position', pa); g.setAttribute('normal', na); g.setAttribute('gdiff', new THREE.BufferAttribute(new Float32Array(f.n), 1).setUsage(THREE.DynamicDrawUsage));
        const mat = skinMaterial(f.U, {layers: f.layers}), mk = m => { const s = new THREE.SkinnedMesh(g, m); s.bind(f.skeleton, new THREE.Matrix4()); s.frustumCulled = false; s.visible = false; f.group.add(s); return s; };
        f.before = {sh, g, pa, na, mat, solid: mk(mat), g1: mk(this.ghost[0]), g2: mk(this.ghost[1]), on: false};
        f.before.solid.castShadow = false; f.before.solid.receiveShadow = true; f.before.g1.renderOrder = 4; f.before.g2.renderOrder = 3;
        mat.clippingPlanes = [this.planeB];
      }
      const B = f.before;
      if (B) {
        if (want) { const jump = !B.on; B.sh.set(this.beforeVals[who], jump); if (jump) { f.dress(B.sh); B.pa.needsUpdate = B.na.needsUpdate = true; } f.diffDirty = true; }
        B.on = want;
        B.solid.visible = want && this.mode === 'split'; B.g1.visible = B.g2.visible = want && this.mode === 'ghost';
      }
      f.extra = B?.on ? [B.sh] : []; f.armsDirty = true;
      const clip = B?.on && this.mode === 'split';
      if (!!f.mat.clippingPlanes !== clip) { f.mat.clippingPlanes = clip ? [this.planeA] : null; f.mat.needsUpdate = true; }
    }
  }
  // ------------------------------------------------------------------ hair (another helper's module)
  applyAllHair() { for (const w of WHO) if (this.figs[w]) this.applyHair(this.figs[w]); this.kick(); }
  applyHair(f, only) {
    if (!f || this.disposed) return;
    const who = f.who;
    for (const kind of only ? [only] : HAIR_KINDS) {
      if (!this.maker) { if (kind === 'brows') f.U.uBrow.value = 1; continue; }
      const spec = kind === 'lashes' ? (who === 'lucia' ? LASHES : null) : this.specs[kind][who];
      if (kind !== 'lashes' && spec === undefined) continue;
      // join, 2026-12-16 (the hair helper's ask): grown in a worker (buildAsync), the old hair stays until the new one is ready,
      // and its shaders are compiled before it is shown: a pick never stops the figure (a sync build takes 50-300 ms)
      if (this.maker.buildAsync) { this.hairAsync(f, kind, spec); continue; }
      let r = null;
      try { r = spec ? this.maker.build(who, kind, spec) : null; } catch (e) { console.warn('hair', kind, e); r = null; }
      this.hairOn(f, kind, spec, r);
    }
    this.kick();
  }
  hairOn(f, kind, spec, r) {                    // the hair of one kind on the figure: the old goes, the new comes
    try { f.attach[kind]?.dispose?.(); } catch { /* their module */ }
    for (const m of f.attach[kind]?._meshes || []) m.parent?.remove(m);
    f.attach[kind] = null;
    if (r) {
      const ms = r._meshes || r.meshes || (r.mesh ? [r.mesh] : []);
      for (const m of ms) { if (m.isSkinnedMesh && !r._bound) m.bind(f.skeleton, new THREE.Matrix4()); m.frustumCulled = false; m.castShadow = kind === 'hair'; m.visible = f.partsOn !== false; f.group.add(m); }
      r._meshes = ms; f.attach[kind] = r; r.follow?.(f.shape);
    }
    if (kind === 'brows') f.U.uBrow.value = r ? 0 : (spec === null ? 0 : 1);
    this.kick();
  }
  hairAsync(f, kind, spec) {
    const tok = f.hairTok ||= {}, t = tok[kind] = (tok[kind] || 0) + 1, who = f.who;
    const late = r => { try { r?.dispose?.(); } catch { /* their module */ } };
    (spec ? this.maker.buildAsync(who, kind, spec) : Promise.resolve(null)).then(async r => {
      if (r === undefined) return;                                   // a newer pick of the same kind came first
      if (this.disposed || tok[kind] !== t) { late(r); return; }
      if (r && this.renderer?.compileAsync) {
        const ms = r.meshes || (r.mesh ? [r.mesh] : []), g = new THREE.Group();
        for (const m of ms) { if (m.isSkinnedMesh) m.bind(f.skeleton, new THREE.Matrix4()); g.add(m); }
        r._meshes = ms; r._bound = true;
        try { await this.renderer.compileAsync(g, this.camera, this.scene); } catch { /* compiled at the first draw then */ }
        for (const m of ms) g.remove(m);
        if (this.disposed || tok[kind] !== t) { late(r); return; }
      }
      this.hairOn(f, kind, spec, r);
    }).catch(e => { console.warn('hair', kind, e); });
  }
  // ------------------------------------------------------------------ glow and dots
  setGlowTarget() {
    const G = this.glow, f = this.figs[this.cur], name = this.focusName && f?.shape.at.has(this.focusName) ? this.focusName : null;
    if (!f) return;
    if (G.name[G.slot] === name && G.who === this.cur) return;
    // the new area goes into the other slot and fades in over the old one
    const slot = 1 - G.slot, arr = (slot ? f.glowB : f.glowA);
    if (name) {
      const g = f.shape.glow(name); arr.array.set(g); arr.needsUpdate = true;
      let lo = 1e9, hi = -1e9; const P = f.shape.base; for (let i = 0; i < g.length; i++) if (g[i] > 0.3) { lo = Math.min(lo, P[i * 3 + 1]); hi = Math.max(hi, P[i * 3 + 1]); }
      if (lo < hi) { G.y = [hi + 0.15, lo - 0.15]; f.U.uScanY.value.set(G.y[0], G.y[1]); }
    } else { arr.array.fill(0); arr.needsUpdate = true; }
    G.name[slot] = name; G.slot = slot; G.who = this.cur;
    for (const w of WHO) if (this.figs[w] && w !== this.cur) { this.figs[w].U.uGlowAmt.value = 0; }
  }
  renderDots() {
    const list = (this.dotList || []).slice(), f = this.figs[this.cur];
    if (this.focusName && !list.some(d => d.name === this.focusName) && f?.shape.at.has(this.focusName)) list.push({name: this.focusName, label: this.focusName, side: 0, on: true, temp: true});
    this.dotEls ||= new Map();
    const keep = new Set();
    for (const d of list) {
      // one dot per slider and side: a slider may have a dot on the left and one on the right
      const key = d.name + ':' + (d.side ? 1 : 0); if (keep.has(key)) continue; keep.add(key);
      let b = this.dotEls.get(key);
      if (!b) {
        b = document.createElement('button'); b.type = 'button'; b.className = 'b3-dot'; b.innerHTML = '<i></i>';
        b.addEventListener('click', e => { e.stopPropagation(); this.emit('pick', {name: b.dataset.name, part: b.dataset.part || null}); });
        b.addEventListener('pointerenter', () => { this.hoverName = b.dataset.name; this.emit('hover', {name: b.dataset.name, part: b.dataset.part || null}); });
        b.addEventListener('pointerleave', () => { this.hoverName = null; this.emit('hover', {name: null, part: null}); });
        b.addEventListener('focus', () => this.emit('hover', {name: b.dataset.name, part: b.dataset.part || null}));
        b.addEventListener('wheel', e => this.h.wheel(e), {passive: false});
        this.dotLayer.append(b); this.dotEls.set(key, b);
      }
      b.dataset.name = d.name; b.dataset.side = d.side ? 1 : 0; b.dataset.part = this.partOf(d.name) || ''; b._n = String(d.name); b._s = !!d.side; b._st ||= {x: 0.5, y: 0.5, far: false, arm: false};
      b.classList.toggle('is-on', d.on !== false); b.classList.toggle('is-focus', d.name === this.focusName); b.classList.toggle('is-temp', !!d.temp);
      b.setAttribute('aria-label', (d.label || d.name) + (d.value ? ', ' + d.value : ''));
      b._d = d; b._st.arm = false;
    }
    for (const [k, b] of this.dotEls) if (!keep.has(k)) { b.remove(); this.dotEls.delete(k); }
    const fd = list.find(d => d.name === this.focusName);
    this.label.classList.toggle('on', !!fd);
    if (fd) { this.label.querySelector('.b3-label-n').textContent = fd.label || fd.name; this.label.querySelector('.b3-label-v').textContent = fd.value ?? ''; this.labelSize = null; }
    this.line.classList.toggle('on', !!fd);
    this.dotsDirty = true;
  }
  partOf(name) { const f = this.figs[this.cur]; if (!f) return null; const i = f.dotAt(name, false); return i < 0 ? null : this.regionAt(f, i); }
  regionAt(f, i) { const R = f.st.region, names = f.b.region; let best = 0, bi = 0; for (let k = 0; k < 12; k++) if (R[i * 12 + k] > best) { best = R[i * 12 + k]; bi = k; } return best ? names[bi] : null; }
  // ------------------------------------------------------------------ input
  bindEvents() {
    const cv = this.canvas, C = this.cam, ptrs = new Map();
    let drag = null, pinch = null;
    this.pointer = {x: 0.5, y: 0.5, in: false};
    const local = e => { const r = cv.getBoundingClientRect(); return {x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height}; };
    const startDrag = p => { drag = {x: p.x, y: p.y, x0: p.x, y0: p.y, t: performance.now(), moved: 0, sculpt: null}; this.dragOn = true; C.vel = 0; };
    // zoom to a distance, toward the height on the figure under a point of the stage (py, h: css pixels)
    const zoom = (to, py, h) => {
      const before = C.distT; C.distT = clamp(to, 2.6, C.fullDist || 40);
      const f = this.figs[this.cur], H = f.b.mark.head - f.floor;
      if (C.distT < before) { const ndcY = 1 - 2 * py / (h || 1), wy = C.ty.x + ndcY * Math.tan(this.camera.fov * DEG / 2) * C.dist.x; C.tyT = clamp(C.tyT + (wy - C.tyT) * (1 - C.distT / before) * 1.2, 0.6, H * 0.97); }
      else if (C.distT > before) { const full = H * 0.515, t = clamp((C.distT - before) / Math.max(0.01, (C.fullDist || 40) - before), 0, 1); C.tyT += (full - C.tyT) * t * 0.9; }
      if (this.reduced) { C.dist.x = C.distT; C.ty.x = C.tyT; }
      this.kick();
    };
    this.h = {
      down: e => {
        if (e.button > 0) return;
        cv.focus({preventScroll: true});
        ptrs.set(e.pointerId, local(e)); try { cv.setPointerCapture(e.pointerId); } catch { /* a pointer the browser does not know */ }
        this.spinOn = false;
        if (ptrs.size === 2) {
          if (drag?.sculpt) this.emit('sculpt', {name: drag.sculpt.name, part: drag.sculpt.part, delta: 0, total: drag.sculpt.total, done: true});
          const [a, b] = [...ptrs.values()]; pinch = {d: Math.hypot(a.x - b.x, a.y - b.y), dist: C.distT}; drag = null; this.dragOn = false; return;
        }
        const p = local(e); startDrag(p);
        if (this.sculptOn) { const hit = this.pick(p.x, p.y); if (hit?.name) { drag.sculpt = {name: hit.name, part: hit.part, total: 0, cx: this.figScreen?.cx ?? p.w / 2}; this.focus(hit.name); } }
      },
      move: e => {
        const p = local(e);
        this.pointer.x = p.x / (p.w || 1); this.pointer.y = p.y / (p.h || 1); this.pointer.in = true;
        if (ptrs.has(e.pointerId)) ptrs.set(e.pointerId, p);
        if (pinch && ptrs.size === 2) {
          const [a, b] = [...ptrs.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y);
          zoom(pinch.dist * pinch.d / (d || 1), (a.y + b.y) / 2, p.h); return;
        }
        if (!drag) { if (e.pointerType !== 'touch') { this.hoverAt = p; this.hoverDirty = true; this.kick(); } return; }
        const dx = p.x - drag.x, dy = p.y - drag.y; drag.moved += Math.abs(dx) + Math.abs(dy);
        const now = performance.now(), dt = Math.max(1, now - drag.t);
        if (drag.sculpt) {
          const out = p.x >= drag.sculpt.cx ? 1 : -1, d = (dx * out - dy) / 260; drag.sculpt.total += d;
          if (d) this.emit('sculpt', {name: drag.sculpt.name, part: drag.sculpt.part, delta: d, total: drag.sculpt.total, done: false});
        } else {
          const k = 0.45 * DEG;
          C.yawT -= dx * k; C.yaw.x -= dx * k; C.yaw.v = 0;
          C.pitchT = clamp(C.pitchT + dy * k * 0.6, -10 * DEG, 38 * DEG); C.pitch.x = C.pitchT; C.pitch.v = 0;
          C.vel = C.vel * 0.6 + (-dx * k / dt * 1000) * 0.4;
        }
        drag.x = p.x; drag.y = p.y; drag.t = now; this.kick();
      },
      up: e => {
        ptrs.delete(e.pointerId);
        // after a pinch, the finger that stays on the stage turns the figure again
        if (pinch) { if (ptrs.size < 2) pinch = null; if (ptrs.size === 1) { startDrag([...ptrs.values()][0]); drag.moved = 99; } return; }
        if (!drag) return;
        if (drag.sculpt) this.emit('sculpt', {name: drag.sculpt.name, part: drag.sculpt.part, delta: 0, total: drag.sculpt.total, done: true});
        else if (drag.moved < 6 && e.type === 'pointerup') { const p = local(e), hit = this.pick(p.x, p.y); if (hit?.name) this.emit('pick', {name: hit.name, part: hit.part}); C.vel = 0; }
        else if (performance.now() - drag.t > 80 || this.reduced) C.vel = 0;
        drag = null; this.dragOn = false; this.kick();
      },
      leave: () => { this.pointer.in = false; this.hoverAt = null; this.hoverDirty = false; if (this.hoverName) { this.hoverName = null; this.emit('hover', {name: null, part: null}); } this.kick(); },
      wheel: e => {
        const p = local(e), k = Math.exp(clamp(e.deltaY, -120, 120) * 0.0016), lo = 2.6, hi = C.fullDist || 40;
        // at the limit the page scrolls as usual
        if (!e.deltaY || (k < 1 && C.distT <= lo + 1e-3) || (k > 1 && C.distT >= hi - 1e-3)) return;
        e.preventDefault(); zoom(C.distT * k, p.y, p.h);
      },
      key: e => {
        const k = e.key; let used = true;
        if (k === 'ArrowLeft') this.turn(-20); else if (k === 'ArrowRight') this.turn(20);
        else if (k === 'ArrowUp') C.pitchT = clamp(C.pitchT + 6 * DEG, -10 * DEG, 38 * DEG); else if (k === 'ArrowDown') C.pitchT = clamp(C.pitchT - 6 * DEG, -10 * DEG, 38 * DEG);
        else if (k === '+' || k === '=') C.distT = clamp(C.distT / 1.18, 2.6, C.fullDist || 40); else if (k === '-' || k === '_') C.distT = clamp(C.distT * 1.18, 2.6, C.fullDist || 40);
        else if (k === '0' || k === 'Home') this.view('full');
        else used = false;
        if (used) { e.preventDefault(); if (this.reduced) { C.pitch.x = C.pitchT; C.dist.x = C.distT; } this.kick(); }
      },
      split: e => {
        e.preventDefault(); const h = this.splitEl.querySelector('.b3-split-h'); try { h.setPointerCapture(e.pointerId); } catch { /* as above */ }
        const mv = ev => { const r = this.el.getBoundingClientRect(); this.splitX = clamp((ev.clientX - r.left) / r.width, 0.05, 0.95); this.kick(); };
        const end = () => { h.removeEventListener('pointermove', mv); h.removeEventListener('pointerup', end); h.removeEventListener('pointercancel', end); };
        h.addEventListener('pointermove', mv); h.addEventListener('pointerup', end); h.addEventListener('pointercancel', end);
      },
      splitKey: e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); this.splitX = clamp(this.splitX + (e.key === 'ArrowLeft' ? -0.04 : 0.04), 0.05, 0.95); this.kick(); } },
    };
    cv.addEventListener('pointerdown', this.h.down); cv.addEventListener('pointermove', this.h.move); cv.addEventListener('pointerup', this.h.up); cv.addEventListener('pointercancel', this.h.up);
    cv.addEventListener('pointerleave', this.h.leave); cv.addEventListener('wheel', this.h.wheel, {passive: false}); cv.addEventListener('keydown', this.h.key);
    const sh = this.splitEl.querySelector('.b3-split-h'); sh.addEventListener('pointerdown', this.h.split); sh.addEventListener('keydown', this.h.splitKey);
  }
  // what is under a point of the stage: {name (slider), part (region), i (point)}
  pick(x, y) {
    if (this.disposed || this.lost) return null;
    const f = this.figs[this.cur]; if (!f) return null;
    x = Number(x); y = Number(y);
    const r = this.renderer, cam = this.camera, w = this.cssW, h = this.cssH;
    if (!w || !h || !Number.isFinite(x) || !Number.isFinite(y) || x < 0 || y < 0 || x >= w || y >= h) return null;
    const hidden = this.pickHidden ||= [];
    hidden.length = 0; this.pickKeep = f.mesh;
    this.scene.traverse(this.pickHide ||= o => { if ((o.isMesh || o.isLine || o.isPoints) && o.visible && o !== this.pickKeep) { this.pickHidden.push(o); o.visible = false; } });
    for (const w2 of WHO) if (this.figs[w2] && w2 !== this.cur) this.figs[w2].group.visible = false;
    const mat = f.mesh.material; f.mesh.material = this.pickMat;
    const sm = r.shadowMap.autoUpdate; r.shadowMap.autoUpdate = false;
    cam.setViewOffset(w, h, Math.floor(x), Math.floor(y), 1, 1);
    r.setRenderTarget(this.pickRT); r.setClearColor(0x000000, 0); r.clear(); r.render(this.scene, cam);
    r.readRenderTargetPixels(this.pickRT, 0, 0, 1, 1, this.pickBuf);
    r.setRenderTarget(null); cam.clearViewOffset(); r.shadowMap.autoUpdate = sm; r.setClearColor(0x000000, 1);
    f.mesh.material = mat; for (const o of hidden) o.visible = true; hidden.length = 0;
    for (const w2 of WHO) if (this.figs[w2]) this.figs[w2].group.visible = this.figs[w2].fade.x > 0.001 || w2 === this.cur;
    const B = this.pickBuf; if (B[3] < 0.5) return null;
    // the nearest point of the shape, then the slider whose area it is most in
    const P = f.shape.pos; let bi = -1, bd = 1e9;
    for (let i = 0; i < f.n; i++) { const d = (P[i * 3] - B[0]) ** 2 + (P[i * 3 + 1] - B[1]) ** 2 + (P[i * 3 + 2] - B[2]) ** 2; if (d < bd) { bd = d; bi = i; } }
    if (bi < 0) return null;
    const part = this.regionAt(f, bi), names = this.dotList?.length ? this.dotList : f.shape.names;
    let best = null, bs = -1e9;
    for (const it of names) {
      const n = typeof it === 'string' ? it : it?.name;
      if (!n || !f.shape.at.has(n)) continue;
      const g = f.shape.glow(n)[bi]; if (g <= 0.05) continue;
      const di = f.dotAt(n, P[bi * 3] < 0), dd = di < 0 ? 9 : Math.hypot(P[di * 3] - P[bi * 3], P[di * 3 + 1] - P[bi * 3 + 1], P[di * 3 + 2] - P[bi * 3 + 2]);
      const s = g - 0.12 * dd - (n.startsWith('Other:') ? 0.4 : 0); if (s > bs) { bs = s; best = n; }
    }
    if (!best && part && f.shape.at.has('Weight: ' + part)) best = 'Weight: ' + part;
    return {name: best, part, i: bi};
  }
  // ------------------------------------------------------------------ size and frames
  resize() {
    if (this.disposed) return;
    const r = this.el.getBoundingClientRect(), w = Math.round(r.width), h = Math.round(r.height);
    if (!w || !h) return;
    const oldAsp = this.aspect, same = w === this.cssW && h === this.cssH;
    this.cssW = w; this.cssH = h; this.aspect = w / h;
    let ratio = this.ratio; while (w * h * ratio * ratio > 4.6e6 && ratio > 0.75) ratio -= 0.25;
    if (!same || ratio !== this.ratioUsed) { this.renderer.setPixelRatio(ratio); this.renderer.setSize(w, h, false); this.ratioUsed = ratio; }
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.world.bg.material.uniforms.uA.value = w / h;
    this.svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    // the user's own turn and zoom stay: only the distance follows the new shape of the stage
    if (this.sizeOnce && oldAsp && Math.abs(oldAsp - this.aspect) > 1e-3) this.refit(this.frameFor(this.viewName, oldAsp), this.frameFor(this.viewName, this.aspect));
    this.sizeOnce = true;
    this.kick();
  }
  kick() { if (this.disposed || this.lost) return; if (!this.raf) this.raf = requestAnimationFrame(t => { this.raf = 0; this.frame(t); }); }
  frame(now, force) {
    if (this.disposed || this.lost || !this.cssW) return;
    // a fast screen (120 Hz and more): about 75 pictures a second are plenty
    if (!force && this.lastDraw && now > this.lastDraw && now - this.lastDraw < 12.5) { this.kick(); return; }
    const t0 = performance.now(); this.last = now;
    const idleOnly = !force && this.idleOnly && !this.reduced;
    if (idleOnly && now - this.lastDraw < 31) { this.kick(); return; }   // only breathing: 30 pictures a second are plenty
    const realDt = clamp((now - (this.lastDraw || now)) / 1000, 0, 0.1); this.lastDraw = now; this.fc = (this.fc || 0) + 1;
    this.time += realDt; const T = this.time;
    let busy = false;
    const C = this.cam, cur = this.figs[this.cur], sub = realDt > 0.07 ? 2 : 1, sdt = realDt / sub;
    // shapes (below about 14 pictures a second in two steps, so a slider still arrives in time)
    for (let wi = 0; wi < 2; wi++) {
      const w = WHO[wi], f = this.figs[w]; if (!f) continue;
      let moved = false; for (let k = 0; k < sub; k++) if (f.shape.step(sdt)) moved = true;
      if (moved) { f.dress(f.shape); f.upload(); busy = true; }
      const B = f.before;
      if (B?.on) {
        let bm = false; for (let k = 0; k < sub; k++) if (B.sh.step(sdt)) bm = true;
        if (bm) { f.dress(B.sh); B.pa.needsUpdate = B.na.needsUpdate = true; busy = true; f.diffDirty = true; f.armsDirty = true; }
        if (f.diffDirty || moved) { this.diff(f); f.diffDirty = false; }
      }
      if (spring(f.fade, f.fadeTo, 11, realDt)) busy = true;
      for (const k in f.layers) if (f.layers[k].step?.(realDt, T)) busy = true;
      f.U.uFade.value = clamp(f.fade.x, 0, 1);
      f.group.visible = f.fade.x > 0.001 || w === this.cur;
      f.showParts();
    }
    // camera
    if (this.spinOn) { C.yawT += realDt * 16 * DEG; busy = true; }
    if (Math.abs(C.vel) > 0.002 && !this.reduced) { C.yawT += C.vel * realDt; C.vel *= Math.exp(-4.5 * realDt); busy = true; } else C.vel = 0;
    const cw = this.reduced ? 80 : 7.5;
    if (spring(C.yaw, C.yawT, cw, realDt)) busy = true;
    if (spring(C.pitch, C.pitchT, cw, realDt)) busy = true;
    if (spring(C.dist, C.distT, cw, realDt)) busy = true;
    if (spring(C.ty, C.tyT, cw, realDt)) busy = true;
    const cam = this.camera, cp = Math.cos(C.pitch.x), tz = 0.25;
    cam.position.set(Math.sin(C.yaw.x) * cp * C.dist.x, C.ty.x + Math.sin(C.pitch.x) * C.dist.x, tz + Math.cos(C.yaw.x) * cp * C.dist.x);
    cam.lookAt(0, C.ty.x, tz); cam.updateMatrixWorld();
    this.world.rig.rotation.y = C.yaw.x;
    // pose and life
    const idle = !this.reduced;
    const rel = wrapPi(C.yaw.x), face = Math.max(0, 1 - Math.max(0, Math.abs(rel) - 1.4) / 0.6);
    let hy = clamp(rel * 0.42, -0.42, 0.42) * face, hp = clamp(-C.pitch.x * 0.35 + 0.02, -0.2, 0.15);
    if (this.pointer.in && !this.reduced) { hy += (this.pointer.x - 0.5) * 0.28 * face; hp += (this.pointer.y - 0.45) * 0.14; }
    if (this.reduced) { hy = 0; hp = 0; }
    const LM = this.lifeM ||= {idle: true, reduced: false, headYaw: 0, headPitch: 0, snap: false};
    for (let wi = 0; wi < 2; wi++) {
      const f = this.figs[WHO[wi]]; if (!f || !f.group.visible) continue;
      f.armsLazy = !!(this.slowCpu && (this.fc & 1));
      LM.idle = idle; LM.reduced = this.reduced; LM.headYaw = hy; LM.headPitch = hp; LM.snap = f.snapArms || this.reduced;
      if (f.animate(T, realDt, LM)) busy = true;
      f.snapArms = false;
      // eyes look at the camera
      const v = this.tmpV ||= new THREE.Vector3();
      for (let k = 0; k < f.eyes.length; k++) {
        const eye = f.eyes[k];
        eye.parent.updateWorldMatrix(true, false);
        v.copy(cam.position); eye.parent.worldToLocal(v); v.sub(eye.position).normalize();
        eye.rotation.set(-clamp(Math.asin(clamp(v.y, -1, 1)), -0.3, 0.3), clamp(Math.atan2(v.x, v.z), -0.45, 0.45), 0, 'YXZ');
      }
      for (const k in f.attach) f.attach[k]?.update?.(realDt, T);
    }
    // glow
    const G = this.glow;
    if (cur) {
      const want = G.name[G.slot] ? 1 : 0;
      if (spring(G.mix, G.slot, this.reduced ? 80 : 14, realDt)) busy = true;
      if (spring(G.amt, want || (G.name[1 - G.slot] && G.mix.x !== G.slot ? 1 : 0), this.reduced ? 80 : 10, realDt)) busy = true;
      cur.U.uGlowMix.value = G.mix.x; cur.U.uGlowAmt.value = G.amt.x;
      if (G.amt.x > 0.001) { G.scan = this.reduced ? 0.5 : (T * 0.42) % 1; busy = busy || !this.reduced; }
      this.U0.uScanT.value = G.scan; this.U0.uTime.value = T;
    }
    // split plane
    if (cur?.before?.on && this.mode === 'split') {
      const O = this.sp3 ||= {v: new THREE.Vector3(), up: new THREE.Vector3(), n: new THREE.Vector3()};
      O.v.set(this.splitX * 2 - 1, 0, 0.5).unproject(cam).sub(cam.position).normalize(); O.up.set(0, 1, 0).applyQuaternion(cam.quaternion);
      O.n.crossVectors(O.up, O.v).normalize();   // points to the screen's left
      this.planeB.setFromNormalAndCoplanarPoint(O.n, cam.position); this.planeA.copy(this.planeB).negate();
      const xs = Math.round(this.splitX * 10000);
      if (this._xs !== xs) { this._xs = xs; this.splitEl.style.setProperty('--x', (xs / 100) + '%'); }
    }
    // floor shade under the feet
    if (cur) {
      const Wd = this.world, ix = cur.kit.ix;
      for (let k = 0; k < 2; k++) { const p = cur.Wt[ix[k ? 'ball_r' : 'ball_l']], q = cur.Wt[ix[k ? 'foot_r' : 'foot_l']]; Wd.feet[k].position.x = (p.x + q.x) / 2; Wd.feet[k].position.z = (p.z + q.z) / 2 + 0.1; }
      Wd.shade.position.x = cur.root.x * 0.6;
    }
    // tapes (a slow processor: every third picture while things move)
    for (let wi = 0; wi < 2; wi++) {
      const wv = WHO[wi], f = this.figs[wv]; if (!f) continue;
      const on = this.tapeOn && wv === this.cur;
      if (!on && !f.tapesShown) continue;
      if (on && this.slowCpu && busy && this.fc % 3) continue;
      f.tapes.update(on ? this.tapeList() : NONE); f.tapesShown = on;
      for (let i = 0; i < f.tapes.rings.length; i++) { const r = f.tapes.rings[i]; f.tapeMeshes[i][0].visible = f.tapeMeshes[i][1].visible = r.on; }
    }
    // the body part under the mouse (at most about 12 times a second, never while dragging)
    if (this.hoverDirty && this.hoverAt && !this.dragOn && this.pointer.in) {
      if (now - (this.hoverT || 0) > 80) {
        this.hoverDirty = false; this.hoverT = now;
        const hit = this.pick(this.hoverAt.x, this.hoverAt.y), nm = hit?.name ?? null;
        if (nm !== this.hoverName) { this.hoverName = nm; this.emit('hover', {name: nm, part: hit?.part ?? null}); }
      } else busy = true;
    }
    // draw (a slow processor: the shadow is made anew every second picture)
    const sm = this.renderer.shadowMap; sm.autoUpdate = false; sm.needsUpdate = !this.slowCpu || (this.fc & 1) === 0 || !busy;
    this.renderer.render(this.scene, cam);
    if (!(this.slowCpu && busy && (this.fc & 1))) this.overlay(cur);
    // what next
    const ms = performance.now() - t0, P = this.perf;
    if (busy || !P.n) { P.ms = P.ms * 0.9 + ms * 0.1; P.n++; }
    if (busy) this.slowCpu = this.slowCpu ? P.ms > 5 : P.ms > 7;
    const gap = now - (P.lastStep || now); P.lastStep = now;
    if (gap > 0 && gap < 200) { P.gap = P.gap * 0.92 + gap * 0.08; P.fps = 1000 / P.gap; }
    // the pixel ratio: down after a slow stretch, up again after a good one (a 30 Hz screen is not slow)
    if (busy && !idleOnly && !force) {
      const slow = P.ms > 14 || (gap > 45 && gap < 200);
      if (slow) { P.slow++; P.good = 0; } else { P.slow = Math.max(0, P.slow - 1); if (P.ms < 7 && gap < 40) P.good++; }
      if (P.slow > 45 && this.ratio > 0.75) { this.ratio = Math.max(0.75, this.ratio - 0.25); P.slow = 0; P.good = 0; P.down = (P.down || 0) + 1; this.resize(); }
      else if (P.good > 120 * (1 + Math.min(3, P.down || 0)) && this.ratio < this.maxRatio) { this.ratio = Math.min(this.maxRatio, this.ratio + 0.25); P.good = 0; this.resize(); }
    }
    this.idleOnly = !busy && idle && this.inView;
    if ((busy || idle) && this.inView && !document.hidden) this.kick();
  }
  diff(f) {
    const a = f.shape.pos, b = f.before.sh.pos, at = f.before.g.attributes.gdiff, d = at.array;
    for (let i = 0, p = 0; i < d.length; i++, p += 3) { const x = a[p] - b[p], y = a[p + 1] - b[p + 1], z = a[p + 2] - b[p + 2]; d[i] = Math.sqrt(x * x + y * y + z * z); }
    at.needsUpdate = true;
  }
  tapeList() {
    const n = this.focusName || '';
    if (this._tl && this._tlN === n) return this._tl;
    const l = ['chest', 'waist', 'hips'];
    if (/thigh|calf/i.test(n)) l.push('thigh');
    if (/arm|biceps|triceps|shoulder/i.test(n)) l.push('arm');
    this._tlN = n; return (this._tl = l);
  }
  // a point of the figure's own space to css pixels of the stage (out: {x, y, z})
  overlay(f) {
    if (!f) return;
    const V = THREE.Vector3, O = this.ov ||= {v: new V(), n: new V(), c: new V(), camL: new V(), up: new V(), mw: null, s: {x: 0, y: 0, z: 0}, hp: {x: 0, y: 0, z: 0}, hq: {x: 0, y: 0, z: 0},
      fa: {on: false, x: 0, y: 0, behind: false, nx: 0, nz: 0}, arm: []};
    const cam = this.camera, W = this.cssW, H = this.cssH, v = O.v, n = O.n, sp = O.s;
    f.group.updateMatrixWorld(); O.mw = f.group.matrixWorld;
    // the figure's place on the screen (for the label)
    const ix = f.kit.ix; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (let k = 0; k < BOX_BONES.length; k++) { this.proj(f.Wt[ix[BOX_BONES[k]]], sp); if (sp.x < x0) x0 = sp.x; if (sp.x > x1) x1 = sp.x; if (sp.y < y0) y0 = sp.y; if (sp.y > y1) y1 = sp.y; }
    const hp = this.proj(f.Wt[ix.head], O.hp), headR = Math.abs(this.proj(O.up.copy(f.Wt[ix.head]).setY(f.Wt[ix.head].y + 1.6), O.hq).y - hp.y);
    const fs = this.figScreen ||= {cx: 0, x0: 0, x1: 0, y0: 0, y1: 0};
    fs.cx = (x0 + x1) / 2; fs.x0 = x0 - 30; fs.x1 = x1 + 30; fs.y0 = y0; fs.y1 = y1;
    // dots (the test against the arms runs for the dot in use, and for the others every fourth picture)
    O.camL.copy(cam.position); f.group.worldToLocal(O.camL);
    const occl = ((this.fc || 0) & 3) === 0 || this.dotsDirty, fa = O.fa; fa.on = false;
    let ai = 0;
    if (this.dotEls?.size && (occl || this.focusName)) {
      for (let si = 0; si < 2; si++) { const list = f.st.arms[si ? 'r' : 'l']; for (let k = 0; k < list.length; k += 3) { const p = (O.arm[ai] ||= {x: 0, y: 0, z: 0, v: new V()}); f.skin(list[k], p.v); this.proj(p.v, p); ai++; } }
    }
    if (this.dotEls) for (const b of this.dotEls.values()) this.overlayDot(f, b, occl, ai, H);
    this.dotsDirty = false;
    // the camera turns to a dot that cannot be seen
    if (this.focusTurn && fa.on) {
      this.focusTurn = false;
      // join, 2026-12-16: only as far as needed (the dot ends 50 degrees off the camera, not straight on: a three-quarter view, no close side or back view of hips or butt)
      if (fa.behind) { const a = Math.atan2(fa.nx, fa.nz), C = this.cam, d = wrapPi(a - C.yaw.x), t = Math.sign(d) * Math.max(0, Math.abs(d) - 50 * DEG); C.vel = 0; C.yawT = C.yaw.x + t; if (this.reduced) C.yaw.x = C.yawT; this.kick(); }
    }
    // the line and the label: beside the figure on the dot's own side; the other side only when the label does not fit there
    if (fa.on && this.label.classList.contains('on')) {
      if (!this.labelSize) this.labelSize = {w: this.label.offsetWidth || 150, h: this.label.offsetHeight || 46};
      const lw = this.labelSize.w, lh = this.labelSize.h;
      const right = fa.x >= fs.cx, xR = fs.x1, xL = fs.x0 - lw, fitR = xR + lw <= W - 10, fitL = xL >= 10;
      let left = !right;
      if (right && !fitR && fitL && xR + lw - (W - 10) > lw * 0.5) left = true;
      else if (!right && !fitL && fitR && 10 - xL > lw * 0.5) left = false;
      const x = Math.round(left ? clamp(xL, 10, W - lw - 10) : clamp(xR, 10, W - lw - 10));
      let y = clamp(fa.y - lh / 2, 10, H - lh - 10);
      // never over the face
      const fx0 = hp.x - headR * 0.8, fx1 = hp.x + headR * 0.8, fy0 = hp.y - headR, fy1 = hp.y + headR * 0.9;
      if (x < fx1 && x + lw > fx0 && y < fy1 && y + lh > fy0) y = clamp(fy1 + 8, 10, H - lh - 10);
      y = Math.round(y);
      const L = this.label;
      if (L._x !== x || L._y !== y) { L._x = x; L._y = y; L.style.transform = `translate3d(${x}px,${y}px,0)`; }
      const ex = left ? x + lw : x, ey = y + lh / 2, kx = ex + (left ? 18 : -18), dx = Math.round(fa.x * 2) / 2, dy = Math.round(fa.y * 2) / 2;
      if (this.line._dx !== dx || this.line._dy !== dy || this.line._ex !== ex || this.line._ey !== ey) {
        this.line._dx = dx; this.line._dy = dy; this.line._ex = ex; this.line._ey = ey;
        this.line.setAttribute('points', `${dx},${dy} ${kx},${ey} ${ex},${ey}`);
      }
      if (L._far !== fa.behind) { L.classList.toggle('is-far', fa.behind); this.line.classList.toggle('is-far', fa.behind); L._far = fa.behind; }
      this.focusRight = !left;
    } else { if (this.line._dx !== undefined) { this.line.setAttribute('points', ''); this.line._dx = undefined; } this.focusRight = false; }
    this.overlayTapes(f, W);
  }
  // one dot: its place, whether it is turned away or behind an arm
  overlayDot(f, b, occl, ai, H) {
    const O = this.ov, v = O.v, n = O.n, sp = O.s, fa = O.fa, cam = this.camera;
    const name = b._n, i = f.dotAt(name, b._s), st = b._st;
    if (i < 0) { if (!b.hidden) b.hidden = true; return; }
    f.skin(i, v, n); v.addScaledVector(n, 0.03);
    const facing = n.dot(O.c.copy(O.camL).sub(v).normalize());
    const s = this.proj(v, sp), isF = name === this.focusName;
    if (isF || occl) {
      st.arm = false;
      if (facing >= 0.05) { const lim = 0.2 * H / (2 * Math.tan(cam.fov * DEG / 2) * O.camL.distanceTo(v)); for (let k = 0; k < ai; k++) { const p = O.arm[k]; const ex = p.x - s.x, ey = p.y - s.y; if (p.z < s.z - 0.0008 && ex * ex + ey * ey < lim * lim) { st.arm = true; break; } } }
    }
    const behind = facing < 0.05 || st.arm, hid = s.z > 1;
    if (b.hidden !== hid) b.hidden = hid;
    const X = Math.round(s.x * 2) / 2, Y = Math.round(s.y * 2) / 2;
    if (st.x !== X || st.y !== Y) { st.x = X; st.y = Y; b.style.transform = `translate3d(${X}px,${Y}px,0)`; }
    if (st.far !== behind) { b.classList.toggle('is-far', behind); st.far = behind; }
    // a slider with two dots: the label goes to the one that can be seen
    if (isF && (!fa.on || (fa.behind && !behind))) { fa.on = true; fa.x = s.x; fa.y = s.y; fa.behind = behind; fa.nx = n.x; fa.nz = n.z; }
  }
  // the tape values beside their rings
  overlayTapes(f, W) {
    const T = f.tapes, v = this.ov.v, sp = this.ov.s;
    this.tapeEls ||= new Map();
    for (let ri = 0; ri < T.rings.length; ri++) {
      const r = T.rings[ri]; let e = this.tapeEls.get(r.name);
      if (!r.on || !this.tapeOn) { if (e && !e.hidden) e.hidden = true; continue; }
      if (!e) { e = document.createElement('span'); e.className = 'b3-tape'; e.innerHTML = `<i></i><b></b>`; e.querySelector('i').textContent = this.words[r.name] || r.name; this.tapeLayer.append(e); this.tapeEls.set(r.name, e); }
      if (e.hidden) e.hidden = false;
      // at the ring's point furthest to the screen's right (or left, when the focus label is on the right)
      let bx = -1e9, by = 0, lx = 1e9, ly = 0;
      for (let k = 0; k < r.N; k += 2) { v.set(r.ring3[k * 3], r.ring3[k * 3 + 1], r.ring3[k * 3 + 2]); const s = this.proj(v, sp); if (s.x > bx) { bx = s.x; by = s.y; } if (s.x < lx) { lx = s.x; ly = s.y; } }
      const cm = Math.round(r.cm * 10);
      if (e._cm !== cm) { e._cm = cm; e.querySelector('b').textContent = (cm / 10).toFixed(1) + ' ' + this.words.cm; e._w = null; }
      if (e._w == null) e._w = e.offsetWidth || 100;
      const lw2 = e._w, tx = Math.round(this.focusRight ? Math.max(10, lx - 10 - lw2) : Math.min(bx + 10, W - lw2 - 10)), ty = Math.round((this.focusRight ? ly : by) - 11);
      if (e._x !== tx || e._y !== ty) { e._x = tx; e._y = ty; e.style.transform = `translate3d(${tx}px,${ty}px,0)`; }
    }
    if (this.tapeOn && !this.tapeNote) { const note = this.tapeNote = document.createElement('span'); note.className = 'b3-tape-note'; note.textContent = this.words.onFigure; this.tapeLayer.append(note); }
  }
  // ------------------------------------------------------------------ snapshot: its own small renderer, the shown figure is not touched
  snapshot(o = {}) {
    // snapshots run one after another (a queue), a frame apart, so the shown figure keeps moving; built hair is kept for the next one
    if (this.disposed) return Promise.reject(new Error('disposed'));
    const run = (this.snapQ || Promise.resolve()).then(() => this.snapOne(o || {}));
    this.snapQ = run.catch(() => {}).then(() => new Promise(r => setTimeout(r, 16)));
    return run;
  }
  // the camera for a named view at an aspect: {ty, dist, yaw, pitch, full (the farthest zoom)}
  frameFor(name, asp, f = this.fig(this.cur)) {
    const m = f.b.mark, J = f.kit.J, ix = f.kit.ix, fl = f.floor, Ht = m.head - fl;
    const fov = this.camera.fov * DEG / 2, A = Math.max(0.35, asp || 1), fit = (h, w = 0) => Math.max(h / 2 / Math.tan(fov), (w / 2) / (Math.tan(fov) * A)) * 1.08;
    const y = v => v - fl, top = y(m.head) + 0.35;
    let V;
    if (name === 'face') V = [y(f.b.eye[0][1]) - 0.2, fit(3.7, 3.4), -8, 2];   // join: the whole head and its hair, also on a narrow stage
    else if (name === 'upper') { const lo = y(m.waist) - 0.6; V = [(top + lo) / 2, fit(top - lo + 0.3, 8.5), -10, 3]; }
    else if (name === 'waist') V = [y((m.waist + m.hipy) / 2) - 0.15, fit(7.6, 9), -12, 3];   // join: as far as the upper body (the plan: chest, hips and butt at the same distance as the rest)
    else if (name === 'legs') { const hi = y(m.hipy) + 0.7; V = [(hi - 0.5) / 2, fit(hi + 0.5 + 0.5, 7.5), -12, 4]; }
    else if (name === 'arms') {
      // the whole left arm from the side, shoulder to fingertips (as it hangs in the relaxed pose)
      const Jr = f.kit.Jr, hi = y(Jr[ix.upperarm_l].y) + 1.1, lo = y(Jr[ix.middle_03_l].y) - 0.7; V = [(hi + lo) / 2, fit(hi - lo, 5), 72, 3];
    }
    else if (name === 'back') V = [(y(m.head) - 0.9) / 2, fit(Ht + 1.5, 9.5), 180, 5];
    else V = [(y(m.head) - 0.9) / 2, fit(Ht + 1.5, 9.5), -14, 5];
    return {ty: V[0], dist: V[1], yaw: V[2] * DEG, pitch: V[3] * DEG, full: fit(Ht * 1.04, 9.5) * 1.35};
  }
  // a new framing (other stage shape, other figure): the distance and height scale with it, the turn stays
  refit(a, b) {
    const C = this.cam, k = b.dist / (a.dist || b.dist);
    C.fullDist = b.full;
    C.distT = clamp(C.distT * k, 2.6, b.full); C.dist.x = clamp(C.dist.x * k, 2.6, b.full * 1.3);
    if (a.ty > 0.01) { const t = b.ty / a.ty; C.tyT *= t; C.ty.x *= t; }
    if (this.reduced) { C.dist.x = C.distT; C.ty.x = C.tyT; }
    this.kick();
  }
  proj(p, out) { const c = this.ov.c; c.copy(p).applyMatrix4(this.ov.mw).project(this.camera); out.x = (c.x + 1) / 2 * this.cssW; out.y = (1 - c.y) / 2 * this.cssH; out.z = c.z; return out; }
  // the dots, the line and label, the tape labels: placed over the canvas (no new objects per picture)
  snapPrep(who) {
    let S = this.snap;
    if (!S) {
      const cv = document.createElement('canvas');
      const r = new THREE.WebGLRenderer({canvas: cv, antialias: true, alpha: true, preserveDrawingBuffer: true});
      r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.NeutralToneMapping; r.toneMappingExposure = 1.15; r.shadowMap.enabled = true; r.shadowMap.type = THREE.VSMShadowMap;
      const Wd = makeWorld(r, true); Wd.Q.Room = this.Room; Wd.env();
      S = this.snap = {r, cv, Wd, figs: {}, hair: new Map(), cam: new THREE.PerspectiveCamera(22, 1, 0.5, 400), U0: {uTime: {value: 0}, uGlowCol: {value: new THREE.Color(0xff2e88)}, uScanT: {value: 0}}};
    }
    if (who && !S.figs[who]) { const g = new Figure(this.data, who, S.U0); S.Wd.scene.add(g.group); S.figs[who] = g; S.warm = false; }
    return S;
  }
  // while the page is idle: the snapshot renderer is made and its shaders compiled, so the first snapshot does not stall the stage
  snapWarm() {
    if (this.disposed || this.snapWarmed) return; this.snapWarmed = true;
    const go = () => {
      if (this.disposed) return;
      this.snapQ = (this.snapQ || Promise.resolve()).then(async () => {
        if (this.disposed) return;
        const S = this.snapPrep(this.cur), f = S.figs[this.cur];
        f.animate(0, 0, {idle: false, reduced: true, headYaw: 0, headPitch: 0, snap: true});
        S.cam.position.set(0, 9, 40); S.cam.lookAt(0, 9, 0); S.cam.updateMatrixWorld();
        if (S.r.compileAsync) await S.r.compileAsync(S.Wd.scene, S.cam);
        S.warm = true;
      }).catch(() => {});
    };
    (window.requestIdleCallback || (fn => setTimeout(fn, 1500)))(go, {timeout: 4000});
  }
  async snapOne(o) {
    if (this.disposed) throw new Error('disposed');
    const num = (x, d) => { x = Number(x); return Number.isFinite(x) && x > 0 ? Math.round(clamp(x, 16, 4096)) : d; };
    const w = num(o.w, 512), h = num(o.h, 768);
    let who = this.cur;
    if (o.who != null) { who = WHO.includes(o.who) ? o.who : WHO[o.who]; if (!who) throw new Error('who'); }
    const S = this.snapPrep(who), f = S.figs[who];
    for (const k of WHO) if (S.figs[k]) S.figs[k].group.visible = k === who;
    f.shape.set(o.values || this.vals[who] || {}, true); f.dress(f.shape); f.upload();
    await f.layers.ink.set(who, o.ink || []);
    for (let i = 0; i < 40 && Object.values(f.layers).some(l => l.step?.(1, 0)); i++);
    if (this.disposed) throw new Error('disposed');
    f.upload(); f.setPose(POSES.includes(o.pose) ? o.pose : 'relaxed', true);
    f.animate(0, 0, {idle: false, reduced: true, headYaw: 0, headPitch: 0, snap: true});
    if (!S.warm && S.r.compileAsync) { S.cam.position.set(0, 9, 40); S.cam.lookAt(0, 9, 0); S.cam.updateMatrixWorld(); try { await S.r.compileAsync(S.Wd.scene, S.cam); } catch { /* compiled at render */ } S.warm = true; if (this.disposed) throw new Error('disposed'); }
    // hair for the picture: built once per (figure, kind, style) and kept
    const used = [];
    f.U.uBrow.value = 1;
    if (this.maker) for (const kind of HAIR_KINDS) {
      let spec = kind === 'lashes' ? (who === 'lucia' ? LASHES : null) : (o[kind] !== undefined ? o[kind] : this.specs[kind][who]);
      if (kind === 'beard' && who === 'lucia') spec = null;
      if (!spec || typeof spec !== 'object') { if (kind === 'brows' && spec === null) f.U.uBrow.value = 0; continue; }
      const key = who + '|' + kind + '|' + (spec.id || ''), col = (spec.root || '') + (spec.tip || '');
      let r = S.hair.get(key);
      if (r === undefined) {
        try { r = this.maker.build(who, kind, spec) || null; } catch (e) { console.warn('hair', e); r = null; }
        if (r) { r._meshes = r.meshes || (r.mesh ? [r.mesh] : []); r._col = col; for (const m of r._meshes) { if (m.isSkinnedMesh) m.bind(f.skeleton, new THREE.Matrix4()); m.frustumCulled = false; } }
        S.hair.set(key, r);
        if (S.hair.size > 12) { const [k0, r0] = S.hair.entries().next().value; S.hair.delete(k0); try { r0?.dispose?.(); } catch { /* their module */ } }
      } else if (r && r._col !== col && col) { try { r.recolor?.(spec.root, spec.tip); } catch { /* their module */ } r._col = col; }
      if (!r) continue;
      for (const m of r._meshes) { m.visible = true; f.group.add(m); }
      r.follow?.(f.shape); r.update?.(0, 0); used.push(r);
      if (kind === 'brows') f.U.uBrow.value = 0;
    }
    const tr = !!o.transparent, Wd = S.Wd;
    for (const m of [Wd.bg, Wd.floor, Wd.podium, Wd.neon, Wd.halo]) m.visible = !tr;
    Wd.shade.visible = Wd.feet[0].visible = Wd.feet[1].visible = true;
    S.r.setPixelRatio(1); S.r.setSize(w, h, false); S.r.setClearColor(0x000000, 0);
    // camera like the stage's view
    const cam = S.cam, asp = w / h;
    const F = this.frameFor(VIEWS.includes(o.view) ? o.view : 'full', asp, f);
    const d = F.dist / 1.08 * 1.06, yaw = F.yaw, pit = F.pitch;
    cam.aspect = asp; cam.updateProjectionMatrix();
    cam.position.set(Math.sin(yaw) * Math.cos(pit) * d, F.ty + Math.sin(pit) * d, 0.25 + Math.cos(yaw) * Math.cos(pit) * d); cam.lookAt(0, F.ty, 0.25); cam.updateMatrixWorld();
    Wd.rig.rotation.y = yaw; Wd.bg.material.uniforms.uA.value = asp;
    for (const eye of f.eyes) { eye.visible = true; eye.parent.updateWorldMatrix(true, false); const v = cam.position.clone(); eye.parent.worldToLocal(v); v.sub(eye.position).normalize(); eye.rotation.set(-clamp(Math.asin(v.y), -0.3, 0.3), clamp(Math.atan2(v.x, v.z), -0.45, 0.45), 0, 'YXZ'); }
    const ix2 = f.kit.ix; for (let k = 0; k < 2; k++) { const p = f.Wt[ix2[k ? 'ball_r' : 'ball_l']], q = f.Wt[ix2[k ? 'foot_r' : 'foot_l']]; Wd.feet[k].position.x = (p.x + q.x) / 2; Wd.feet[k].position.z = (p.z + q.z) / 2 + 0.1; }
    S.r.render(Wd.scene, cam);
    // the picture is in the canvas: the hair goes back into the store at once
    for (const r of used) for (const m of r._meshes) m.parent?.remove(m);
    f.U.uBrow.value = 1;
    const blob = await new Promise(res => S.cv.toBlob(res, 'image/png'));
    if (!blob) throw new Error('snapshot');
    return blob;
  }
  // ------------------------------------------------------------------ the end
  dispose() {
    if (this.disposed) return; this.disposed = true;
    cancelAnimationFrame(this.raf); this.raf = 0; this.ro?.disconnect(); this.io?.disconnect(); this.mq.removeEventListener?.('change', this.onMQ);
    const cv = this.canvas;
    cv.removeEventListener('webglcontextlost', this.onLost); cv.removeEventListener('webglcontextrestored', this.onRestored);
    for (const w of WHO) { const f = this.figs[w]; if (!f) continue; for (const a of [...Object.values(f.attach), ...Object.values(f.layers)]) { try { a?.dispose?.(); } catch { /* their module */ } } }
    for (const f of Object.values(this.snap?.figs || {})) for (const l of Object.values(f.layers)) { try { l.dispose?.(); } catch { /* their module */ } }
    const free = sc => sc.traverse(o => { o.geometry?.dispose?.(); const ms = Array.isArray(o.material) ? o.material : [o.material]; for (const m of ms) { if (!m) continue; for (const k of Object.keys(m)) if (m[k]?.isTexture) m[k].dispose(); m.dispose?.(); } o.customDepthMaterial?.dispose?.(); });
    free(this.scene); this.scene.environment?.dispose?.(); this.pickRT.dispose(); this.pickMat.dispose(); this.ghost.forEach(m => m.dispose()); this.tapeMats.forEach(m => m.dispose());
    this.renderer.dispose(); this.renderer.forceContextLoss?.();
    if (this.snap) {
      for (const r of this.snap.hair.values()) { try { r?.dispose?.(); } catch { /* their module */ } }
      free(this.snap.Wd.scene); this.snap.Wd.scene.environment?.dispose?.(); this.snap.r.dispose(); this.snap.r.forceContextLoss?.(); this.snap = null;
    }
    this.el.remove(); this.ev = {};
  }
}
export {Stage as _Stage};
