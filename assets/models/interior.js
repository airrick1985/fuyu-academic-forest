import * as T from '../vendor/three/three.module.min.js';
import { GLTFLoader } from '../vendor/three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from '../vendor/three/addons/loaders/DRACOLoader.js';
import { bearing, exists, floorLevel, storey, units } from './units.js';
import { bays, glazed, groundSize, indoors, indoors1, indoors2, over } from './interior-boxes.js?v=15';

// One furnished storey, cut 1.7 m above its floor, shown on whichever floor is
// open. That is 20 cm over the sills of the bathroom windows. Built by
// scripts/xuesen/interior from the furniture plans. It has baked light for day
// and night and ignores the lights of the exterior, except for the facade tiles.
// The same storey with its walls at full height is a second model, `tall-*`,
// fetched when someone first asks for it. It takes the place of the first.
const version = 'v=24';
// The offline file bundles this module without an address of its own. It has no
// layouts to load, but must still start.
const base = new URL('./interior/', import.meta.url ?? location.href);
const lift = .06; // Clear of the slabs of the exterior model
const cut = 1.7; // CUT in scripts/xuesen/interior/extract.py
const casting = 7; // Layer of everything that can stand between the sun and a room
const full = 3; // TALL in shell.py, the underside of the slab above
const beams = .647; // The exterior model is then cut this much higher, right under its beams, but for what runs past them
const standing = new Set(['Ivory ceramic', 'Lobby marble', 'Champagne bronze', 'Bronze blades', 'Shadow joint']);
export const cutLevel = (floor) => floorLevel(floor) + lift + cut - .012;
// Groups of the model by the floors they show on. The rest is on every floor.
const shown = {
    main: (floor) => floor >= 2, front8: (floor) => floor >= 2, upper: (floor) => floor >= 3, ground: (floor) => floor === 1,
    terrace2: (floor) => floor === 2, void2: (floor) => floor === 2, terrace3: (floor) => floor === 3,
};

// Parapets and glass of the exterior model that the terrace plans do not show:
// on 2F and 3F each service balcony runs on into the terrace beside it. The
// boxes stop just short of the walls the parapet runs between: behind its ends
// this model has no wall of its own.
const terraces = {
    2: [[11.1, 11.28, -6.55, -4.35]], // A5
    // A1, A2, and on A3's the head of the entrance portal, which the exterior model carries up through the terrace
    3: [[-1.22, -.99, 4.46, 6.64], [11.91, 12.13, 4.46, 6.64], [13.97, 14.8, -2.25, 2.65]],
};
// The exterior materials leave them, and what the exterior model has indoors
// (interior-boxes.js), out of the storey under a level cut. The mirrors clip
// with upright planes and still show everything. The places are looked up in a
// map of the plan, one bit a floor: written out as tests they took a phone
// minutes to compile into every material. A second byte has the windows of the
// facade: the interior model has them with clear panes, so the exterior's go,
// with the wall behind them.
const a = (bearing * Math.PI) / 180, n = (v) => v.toFixed(5);
const reach = 16.5, cells = 1024; // 3.2 cm a cell
const everyFloor = 1, on1F = 2, on2F = 4, on3F = 8, from2F = 16, overParapet = 32;
const parapet = 1.28; // Above the floor of the exterior model, 3 cm over the parapets
const bits = (floor) => (floor === 1 ? on1F : from2F | ({ 2: on2F, 3: on3F }[floor] ?? 0));
const aWindow = 1, hole = 2, door = 4, up2F = 8, up3F = 16;
const cutAway = { value: null };
{
    const map = new Uint8Array(cells * cells * 2);
    const cell = (v) => ((v + reach) / (2 * reach)) * cells - .5; // Cells count by their centres
    const paint = (boxes, bit, byte = 0) => {
        for (const [x0, x1, y0, y1] of boxes)
            for (let j = Math.max(0, Math.ceil(cell(y0))); j <= Math.min(cells - 1, Math.floor(cell(y1))); j++)
                for (let i = Math.max(0, Math.ceil(cell(x0))); i <= Math.min(cells - 1, Math.floor(cell(x1))); i++) map[(j * cells + i) * 2 + byte] |= bit;
    };
    paint(indoors, everyFloor);
    paint(indoors1, on1F);
    paint(indoors2, on2F);
    paint(bays, from2F);
    paint(over, overParapet);
    paint(terraces[2], on2F);
    paint(terraces[3], on3F);
    for (const g of glazed) {
        paint([g.slice(0, 4)], aWindow | (g[9] ? door : 0) | (g[8] === 3 ? up3F : g[8] === 2 ? up2F : 0), 1);
        paint([g.slice(4, 8)], hole, 1);
    }
    cutAway.value = new T.DataTexture(map, cells, cells, T.RGFormat);
    cutAway.value.needsUpdate = true;
}
const lookUp = /* glsl */ `ivec2(texture2D(cutAway, q / ${n(2 * reach)} + .5).rg * 255. + .5)`;
// Whether the open storey, with its floor at 'ground', has a window at a spot 'up' over that floor. 'by' is how much it is taken in.
const windowHere = /* glsl */ `
bool windowHere(int here, float up, float ground, float by) {
    return (here & ${aWindow}) != 0 && up < 2.42 - by && up > ((here & ${door}) != 0 ? .04 : .79) + 2. * by
        && ((here & ${up2F}) == 0 || ground > ${n(floorLevel(2) - .1)}) && ((here & ${up3F}) == 0 || ground > ${n(floorLevel(3) - .1)});
}`;
const onWall = new Set(['Insulated glass', 'Interior glass', 'Aluminium']); // What the windows of the exterior model are made of
const yes = { value: 1 }, no = { value: 0 };
const raised = { value: 0 }; // How much higher the exterior model is cut while the walls are up
const shy = { value: 0 }, flush = { value: 0 }; // What its beams, and the parts that stand past them, are short of that
T.ShaderChunk.clipping_planes_pars_fragment += /* glsl */ `
#if NUM_CLIPPING_PLANES > 0
    uniform sampler2D cutAway;
    uniform float raised, drop, framed;
    ${windowHere}
#endif
`;
T.ShaderChunk.clipping_planes_fragment += /* glsl */ `
#if NUM_CLIPPING_PLANES > 0
{
    mat3 upright = transpose(mat3(viewMatrix));
    float below = clippingPlanes[0].w - dot(vClipPosition, clippingPlanes[0].xyz);
    if ((upright * clippingPlanes[0].xyz).y < -.9) {
        vec3 p = upright * (-vClipPosition - viewMatrix[3].xyz);
        vec2 q = vec2(p.x * ${n(Math.sin(a))} - p.z * ${n(Math.cos(a))}, -p.x * ${n(Math.cos(a))} - p.z * ${n(Math.sin(a))});
        if (below < drop) discard;
        below -= raised; // Counted from the cut at 1.7 m
        ivec2 here = ${lookUp};
        float up = ${n(lift + cut - .012)} - below;
        if (windowHere(here.g, up, p.y - up, 0.) && (framed > .5 || (here.g & ${hole}) != 0 && windowHere(here.g, up, p.y - up, .03))) discard;
        int storey = p.y < ${n(floorLevel(2))} ? ${bits(1)} : p.y < ${n(floorLevel(3))} ? ${bits(2)} : p.y < ${n(floorLevel(4))} ? ${bits(3)} : ${bits(4)};
        // The bays go all the way down. Straight from above, the piers under their floor are edge-on and would show through it as lines.
        if ((here.r & (below < ${n(cut)} ? ${everyFloor} | storey | (below < ${n(lift + cut - .012 - parapet)} ? ${overParapet} : 0) : storey & ${from2F})) != 0) discard;
    }
}
#endif
`;
// Every material that the cut reaches needs the map. Those of the exterior keep
// their own changes to the shader, and the key their programs are filed under.
const adopted = new WeakSet();
function adopt(scene) {
    scene.traverse((o) => {
        for (const m of [o.material ?? []].flat()) {
            if (adopted.has(m)) continue;
            adopted.add(m);
            if (m.isShaderMaterial) {
                m.uniforms.cutAway ??= cutAway;
                m.uniforms.raised ??= raised;
                m.uniforms.drop ??= shy;
                m.uniforms.framed ??= no;
                continue;
            }
            const key = m.customProgramCacheKey(), inner = m.onBeforeCompile;
            m.onBeforeCompile = function (shader, renderer) {
                inner.call(this, shader, renderer);
                Object.assign(shader.uniforms, { cutAway, raised, drop: standing.has(m.name) ? flush : shy, framed: onWall.has(m.name) ? yes : no });
                // Balustrades are close to mirrors. From the rooms behind them they are to be seen through.
                if (m.name === 'Smoked balustrade') shader.fragmentShader = shader.fragmentShader.replace('#include <dithering_fragment>', `
#include <dithering_fragment>
#if NUM_CLIPPING_PLANES > 0
if ((transpose(mat3(viewMatrix)) * clippingPlanes[0].xyz).y < -.9 && clippingPlanes[0].w - dot(vClipPosition, clippingPlanes[0].xyz) - raised < 2.45) gl_FragColor.a *= .45;
#endif`);
            };
            m.customProgramCacheKey = () => key;
        }
    });
}

// `brick` and `flute` are the facade tiles of the exterior model, on the walls that face a balcony, a light well or
// the street. The same walls run on in the exterior model beside and below them, so both are drawn with its own
// material: one light, one shadow and one colour at any hour. Light baked for this model never matched it.
const tiles = { brick: 'Graphite tile', flute: 'Ivory ceramic', bronze: 'Champagne bronze' };
const tileShade = .6; // What scripts/xuesen/build.py darkens the walls of light wells and balconies to
// On their way up the walls are cut open at `top`. What shows inside them is
// drawn like the lids at the cut, so that they look solid. Once up, `top` clears
// the lids, which lie at the full height themselves.
const clear = full + .05, top = { value: clear };
const opened = /* glsl */ `
    if (vAt.y > top) discard;
    bool hollow = top < ${n(full - .001)} && !gl_FrontFacing;`;
const inside = 'vec3(.024, .027, .031)';
function tiled(source, high) {
    const m = source.clone();
    m.side = T.DoubleSide;
    m.onBeforeCompile = function (shader, renderer) {
        source.onBeforeCompile.call(source, shader, renderer);
        // The masks of the night light count from the origin of the exterior model, which stands at that of the scene.
        shader.vertexShader = shader.vertexShader.replace('xsPosition=position;', 'xsPosition=(modelMatrix*vec4(position,1.)).xyz;');
        // Its own walls end at the cut, and stand where those of the exterior model give way.
        shader.fragmentShader = shader.fragmentShader.replace('#include <clipping_planes_fragment>', high ? opened : '');
        if (!high) return;
        shader.uniforms.top = top;
        shader.vertexShader = 'varying vec3 vAt;\n' + shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvAt = position;');
        shader.fragmentShader = 'varying vec3 vAt;\nuniform float top;\n' + shader.fragmentShader
            .replace('#include <dithering_fragment>', `#include <dithering_fragment>\nif (hollow) gl_FragColor = linearToOutputTexel(vec4(${inside}, 1.));`);
    };
    m.customProgramCacheKey = () => (high ? 'tall-' : 'plan-') + source.customProgramCacheKey();
    adopted.add(m);
    return m;
}
function tiledWall(geometry, size, high) {
    const g = geometry.index ? geometry.toNonIndexed() : geometry.clone();
    const uv = g.getAttribute('uv'), n = uv.count, at = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) at.set([uv.getX(i) / size[0], uv.getY(i) / size[1]], i * 2);
    g.setAttribute('uv', new T.BufferAttribute(at, 2));
    // At full height the model says how dark the exterior is below each wall.
    const shades = high && g.getAttribute('color'), tone = new Float32Array(n * 3).fill(tileShade);
    if (shades) for (let i = 0; i < n; i++) tone.fill(shades.getX(i), i * 3, i * 3 + 3);
    g.setAttribute('color', new T.BufferAttribute(tone, 3));
    g.deleteAttribute('uv1');
    g.computeVertexNormals();
    return g;
}
const repeat = {
    asset: [1, 1], floor: [1.7, 1.7], oak: [1.3, 1.3], marble: [1.5, 1.5], tile: [1.2, 1.2], pale: [1.2, 1.2], stone: [1.2, 1.2], deck: [1.2, 1.2],
    brick: [1.92, 1.92], flute: [1.92, 1.92], ground: groundSize,
};
const vertex = /* glsl */ `
attribute vec2 uv1;
attribute vec3 color;
varying vec2 vUv, vLight, vPlan;
varying vec3 vTint, vWorld, vAt;
uniform vec2 scale;
void main() {
    vAt = position;
    vUv = uv * scale;
    vLight = uv1;
    vTint = color;
    vPlan = position.xz / 33. + .5;
    vec4 world = modelMatrix * vec4(position, 1.);
    vWorld = world.xyz;
    gl_Position = projectionMatrix * viewMatrix * world;
}`;
// Shares of skylight and of direct sun in the brightest floor.
const SKY = '.9', SUN = '.95';
const fragment = /* glsl */ `
varying vec2 vUv, vLight, vPlan;
varying vec3 vTint, vWorld, vAt;
uniform sampler2D map, dayLight, nightLight, homes;
uniform highp sampler2DShadow shade;
uniform mat4 toShade;
uniform vec3 sunWay;
uniform float dusk, warmth, mixed, fade, sunPower, shadeTexel, commons, third, top;
uniform vec2 picked;
// The share of direct sun that reaches this point. The shadows are drawn once
// for each position of the sun, so a frame only looks them up.
float sunlight() {
    if (sunPower < .004) return 0.;
    vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
    float facing = dot(n, sunWay);
    if (facing < .02) return 0.;
    float slope = min(sqrt(1. - facing * facing) / facing, 7.);
    vec3 p = vWorld + n * shadeTexel * 1.3 + sunWay * shadeTexel * (1.2 + 1.5 * slope);
    vec3 s = (toShade * vec4(p, 1.)).xyz;
    vec2 e = vec2(1.25, .45) / vec2(textureSize(shade, 0));
    float lit = texture(shade, s) * .28 + (texture(shade, s + vec3(e, 0.)) + texture(shade, s - vec3(e, 0.))
        + texture(shade, s + vec3(-e.y, e.x, 0.)) + texture(shade, s + vec3(e.y, -e.x, 0.))) * .18;
    // Low sun still reads on a floor.
    return lit * pow(facing, .7) * smoothstep(.02, .1, facing);
}
void main() {
#ifdef TALL
    ${opened}
#endif
    vec3 color = vTint;
#ifdef MAPPED
    color *= texture2D(map, vUv).rgb;
#endif
#if defined(GLASS)
    // On 3F the end of A3's door glass would stand alone on the terrace.
    vec2 q = (vPlan - .5) * 33.;
    if (third > .5 && abs(q.x - 13.35) < .05 && abs(q.y - .924) < .07) discard;
    // Clear when looked through, and more of a mirror from the side.
    vec3 look = normalize(cameraPosition - vWorld), face = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
    float edge = pow(1. - abs(dot(look, face)), 3.);
    color *= mix(vec3(1.), vec3(.5, .46, .42), dusk);
    float alpha = .16 + .4 * edge;
#elif defined(FLAT)
    color *= mix(vec3(1.), vec3(.42, .44, .52), dusk);
    float alpha = 1.;
#elif defined(GLOW)
    color *= mix(vec3(1.), vec3(1.9, 1.45, .95), dusk);
    float alpha = 1.;
#else
    // The plans carry the corner pier on to A5's bathroom window. The facade stops it short, so the
    // sides of that window would stand out of the wall as white strips.
    vec2 q = (vPlan - .5) * 33.;
    if (q.x > 15.2 && abs(q.y - 10.6) < .5) discard;
    float d = texture2D(dayLight, vLight).r;
    float n = texture2D(nightLight, vLight).r;
    d *= d;
    n *= n;
    // Skylight fills the shadows, so they lean to blue.
    // The baked map holds skylight alone. Shadows lean to blue.
    vec3 day = mix(vec3(.93, .97, 1.06), vec3(1.03, 1.01, .98), smoothstep(.25, .9, d)) * (.07 + d * ${SKY});
    day *= mix(vec3(1.), vec3(1.04, .9, .76), warmth * .7);
    day += mix(vec3(1.06, 1., .9), vec3(1.12, .76, .5), warmth) * (sunlight() * sunPower * ${SUN});
    day = min(day, 1.) + (1. - exp(-max(day - 1., 0.) * 2.2)) * .16; // Sunlit white keeps its detail
    vec3 night = vec3(1.12, .84, .58) * (n * 1.05) + vec3(.035, .045, .075) * (.4 + d);
    color *= mix(day, night, dusk);
    float alpha = 1.;
#endif
    // Hold the neighbours back. The unit number is stored in steps of 32.
    float home = floor(texture2D(homes, vPlan).r * 255. / 32. + .5);
    float on = mix(step(picked.x, .5) + float(abs(home - picked.x) < .5), step(picked.y, .5) + float(abs(home - picked.y) < .5), mixed);
    on = max(on, commons); // 1F has one home, so nothing there is held back
#ifdef OUTSIDE
    on = 1.; // Outer walls run on in those of the exterior model, which are never held back
#endif
#if defined(TALL) && !defined(GLASS)
    if (hollow) color = ${inside} * mix(vec3(1.), vec3(.42, .44, .52), dusk);
#endif
    float grey = dot(color, vec3(.3, .55, .15));
    vec3 quiet = vec3(grey) * mix(.2, .15, dusk);
    color = mix(quiet, color, on);
    gl_FragColor = vec4(color, alpha * fade);
    #include <colorspace_fragment>
}`;

// `scene` holds the exterior model by the time a layout loads. The outer walls share its tiles.
export function interiorPlan(renderer, scene) {
    const root = new T.Group();
    // Local axes are plan X, height and minus plan Y.
    root.rotation.y = Math.PI / 2 - (bearing * Math.PI) / 180;
    root.visible = false;
    const blank = (v) => {
        const t = new T.DataTexture(new Uint8Array([v, v, v, 255]), 1, 1);
        t.needsUpdate = true;
        return t;
    };
    const shared = {
        dayLight: { value: blank(200) }, nightLight: { value: blank(0) }, homes: { value: null },
        dusk: { value: 0 }, warmth: { value: 0 }, mixed: { value: 0 }, fade: { value: 1 }, commons: { value: 0 }, third: { value: 0 }, picked: { value: new T.Vector2(-1, -1) },
        shade: { value: null }, toShade: { value: new T.Matrix4() }, sunWay: { value: new T.Vector3(0, 1, 0) },
        sunPower: { value: 0 }, shadeTexel: { value: .02 }, top,
    };
    // The light of the model at full height
    const sharedTall = { ...shared, dayLight: { value: blank(200) }, nightLight: { value: blank(0) } };
    const number = (id) => units.findIndex((u) => u.id === id) + 1;
    const parts = {}, tallParts = {}, low = new T.Group(), high = new T.Group();
    high.visible = false;
    root.add(low, high);
    let loading = null, night = null, pixels = null, ready = false;
    let loadingTall = null, nightTall = null, readyTall = false, facade = null, made = null, maps = null;

    const image = (name) => new T.ImageLoader().loadAsync(new URL(name + '?' + version, base).href);
    const suffix = renderer.capabilities.maxTextureSize < 4096 || Math.min(screen.width, screen.height) < 700 ? '-s' : '';

    // ---- Direct sun. One depth picture of the tower, seen from the sun and
    // fitted to this storey, is drawn again only when the sun or the storey moves.
    const size = suffix ? 1536 : 2048;
    const depth = new T.DepthTexture(size, size);
    Object.assign(depth, { compareFunction: T.LessEqualCompare, magFilter: T.LinearFilter, minFilter: T.LinearFilter });
    const target = new T.WebGLRenderTarget(size, size, { depthTexture: depth, format: T.RedFormat, generateMipmaps: false });
    shared.shade.value = depth;
    const eye = new T.OrthographicCamera();
    eye.layers.set(casting);
    const caster = new T.ShaderMaterial({
        uniforms: { level: { value: 0 }, height: { value: 3.2 }, storey: { value: 0 }, cutAway },
        vertexShader: /* glsl */ `
varying vec3 vWorld;
void main() {
    vec4 world = modelMatrix * vec4(position, 1.);
    vWorld = world.xyz;
    gl_Position = projectionMatrix * viewMatrix * world;
}`,
        fragmentShader: /* glsl */ `
varying vec3 vWorld;
uniform float level, height;
uniform int storey;
uniform sampler2D cutAway;
${windowHere}
void main() {
    float h = vWorld.y - level;
    if (h > -.3 && h < height - .02) { // The slab above still shuts the sun out
        vec2 q = vec2(vWorld.x * ${n(Math.sin(a))} - vWorld.z * ${n(Math.cos(a))}, -vWorld.x * ${n(Math.cos(a))} - vWorld.z * ${n(Math.sin(a))});
        ivec2 here = ${lookUp};
        if (windowHere(here.g, h, level, 0.)) discard;
        if ((here.r & (${everyFloor} | storey | (h > ${n(parapet)} ? ${overParapet} : 0))) != 0) discard;
    }
    gl_FragColor = vec4(1.);
}`,
        side: T.DoubleSide,
    });
    const sun = { stale: true, at: null, seen: '' };
    const corner = new T.Vector3(), centre = new T.Vector3(), turn = new T.Matrix4();
    // Opaque parts of the tower block the sun. Its panes are drawn as mirrors, so they go by name. Leaves on cards let it through too.
    const blocks = (o) => o.isMesh && o.castShadow && !o.isInstancedMesh && !o.isSkinnedMesh
        && [o.material].flat().every((m) => m.visible && !m.transparent && !m.alphaTest && !/glass|glazing|balustrade/i.test(m.name));
    function mark(o) {
        if (o === root) return;
        if (blocks(o)) o.layers.enable(casting);
        else if (o.isMesh) o.layers.disable(casting);
        for (const child of o.children) mark(child);
    }
    function shade(scene) {
        // The first picture is drawn even at night: a depth texture never drawn to cannot be read as a shadow map,
        // and every surface of the plan would come out black.
        if (!ready || !root.visible || (shared.sunPower.value < .004 && sun.at !== null)) return;
        const seen = Object.entries(parts).map(([name, part]) => name + Number(part.visible)).join();
        if (!sun.stale && sun.at === root.position.y && sun.seen === seen) return;
        Object.assign(sun, { stale: false, at: root.position.y, seen });
        mark(scene);
        root.updateMatrixWorld();
        const way = shared.sunWay.value;
        centre.set(0, cut / 2, 0).applyMatrix4(root.matrixWorld);
        eye.position.copy(centre).addScaledVector(way, 260);
        eye.up.set(0, way.y > .999 ? 0 : 1, way.y > .999 ? -1 : 0);
        eye.lookAt(centre);
        eye.updateMatrixWorld();
        const lo = new T.Vector3(Infinity, Infinity, Infinity), hi = lo.clone().negate();
        for (let k = 0; k < 8; k++) {
            corner.set(k & 1 ? 16.6 : -16.6, k & 2 ? (high.visible ? full : cut) + .1 : -.05, k & 4 ? 16.6 : -16.6).applyMatrix4(root.matrixWorld).applyMatrix4(eye.matrixWorldInverse);
            lo.min(corner);
            hi.max(corner);
        }
        Object.assign(eye, { left: lo.x - .1, right: hi.x + .1, bottom: lo.y - .1, top: hi.y + .1, near: 1, far: 3 - lo.z });
        eye.updateProjectionMatrix();
        shared.toShade.value.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(eye.projectionMatrix).multiply(eye.matrixWorldInverse);
        shared.shadeTexel.value = Math.max(eye.right - eye.left, eye.top - eye.bottom) / size;
        caster.uniforms.level.value = root.position.y - lift;
        caster.uniforms.height.value = height;
        const before = { target: renderer.getRenderTarget(), wait: renderer.shadowMap.needsUpdate, planes: renderer.clippingPlanes, material: scene.overrideMaterial };
        renderer.shadowMap.needsUpdate = false;
        renderer.clippingPlanes = [];
        scene.overrideMaterial = caster;
        renderer.setRenderTarget(target);
        renderer.clear();
        renderer.render(scene, eye);
        renderer.setRenderTarget(before.target);
        scene.overrideMaterial = before.material;
        renderer.clippingPlanes = before.planes;
        renderer.shadowMap.needsUpdate = before.wait;
    }
    // Walls go on above the cut, and at full height up to the slab. Without them the sun would shine over every partition.
    // One unit high from there, then stretched to the storey that is open.
    const risers = [];
    let height = 3.2;
    function upperWalls(group, from) {
        const edges = new Map(), at = new T.Vector3();
        group.traverse((o) => {
            if (!o.isMesh || o.material.name !== 'cap') return;
            const p = o.geometry.getAttribute('position'), index = o.geometry.index;
            o.updateMatrix();
            const point = (i) => at.fromBufferAttribute(p, index ? index.getX(i) : i).applyMatrix4(o.matrix).toArray();
            for (let i = 0; i < (index ?? p).count; i += 3) {
                const tri = [point(i), point(i + 1), point(i + 2)];
                if (tri.some((q) => q[1] < from - .2)) continue; // The floor of the void uses this class too
                tri.forEach((q, k) => {
                    const r = tri[(k + 1) % 3], name = (v) => Math.round(v[0] * 1000) + ',' + Math.round(v[2] * 1000);
                    const key = [name(q), name(r)].sort().join();
                    if (!edges.delete(key)) edges.set(key, [q, r]);
                });
            }
        });
        const points = [];
        for (const [[x0, , z0], [x1, , z1]] of edges.values()) {
            points.push(x0, 0, z0, x1, 0, z1, x1, 1, z1, x0, 0, z0, x1, 1, z1, x0, 1, z0);
        }
        const geometry = new T.BufferGeometry();
        geometry.setAttribute('position', new T.Float32BufferAttribute(points, 3));
        const mesh = new T.Mesh(geometry, caster);
        mesh.position.y = from - .02;
        mesh.layers.set(casting);
        risers.push(mesh);
        return mesh;
    }
    async function light(name) {
        const t = new T.Texture(await image(`${name}${suffix}.webp`));
        Object.assign(t, { format: T.RedFormat, flipY: false, anisotropy: 4, needsUpdate: true });
        renderer.initTexture(t);
        return t;
    }
    async function surface(name) {
        const t = new T.Texture(await image(name + '.webp'));
        Object.assign(t, { colorSpace: T.SRGBColorSpace, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, flipY: false, needsUpdate: true });
        t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
        renderer.initTexture(t);
        return t;
    }
    function needNight(draw) {
        night ??= light('night').then((t) => {
            shared.nightLight.value = t;
            draw?.();
        }).catch((error) => {
            night = null;
            console.warn('夜間室內光影未載入', error);
        });
        return night;
    }
    function needNightTall(draw) {
        nightTall ??= light('tall-night').then((t) => {
            sharedTall.nightLight.value = t;
            draw?.();
        }).catch((error) => {
            nightTall = null;
            console.warn('夜間室內光影未載入', error);
        });
        return nightTall;
    }
    async function geometry(name) {
        const loader = new GLTFLoader();
        const draco = new DRACOLoader();
        draco.setDecoderPath(new URL('../vendor/three/draco/', import.meta.url).href);
        loader.setDRACOLoader(draco);
        try {
            const model = await loader.loadAsync(new URL(name + '?' + version, base).href);
            model.scene.updateMatrixWorld();
            return model.scene;
        } finally {
            draco.dispose();
        }
    }
    const names = Object.keys(repeat);
    const material = (name, high) => made[(high ? 'tall-' : '') + name] ??= new T.ShaderMaterial({
        name,
        uniforms: {
            ...(high ? sharedTall : shared), map: { value: maps[names.indexOf(name)] ?? null },
            scale: { value: new T.Vector2(1 / (repeat[name]?.[0] ?? 1), 1 / (repeat[name]?.[1] ?? 1)) },
        },
        defines: {
            ...(repeat[name] && { MAPPED: '' }), ...(high && { TALL: '' }),
            ...({ glass: { GLASS: '' }, cap: { FLAT: '' }, glow: { GLOW: '' }, brick: { OUTSIDE: '' }, flute: { OUTSIDE: '' }, bronze: { OUTSIDE: '' } }[name]),
        },
        vertexShader: vertex, fragmentShader: fragment, side: T.DoubleSide, transparent: name === 'glass', depthWrite: name !== 'glass',
    });
    // The meshes of a model, sorted into the groups that floors switch on and off.
    function furnish(model, into, high) {
        model.traverse((o) => {
            if (!o.isMesh) return;
            let group = o;
            while (group.parent && group.parent !== model) group = group.parent;
            const name = o.material.name, source = facade[tiles[name]];
            const mesh = source
                ? new T.Mesh(tiledWall(o.geometry, repeat[name] ?? [1, 1], high), made[(high ? 'tall-' : '') + name] ??= tiled(source, high))
                : new T.Mesh(o.geometry, material(name, high));
            mesh.receiveShadow = !!source;
            mesh.applyMatrix4(o.matrixWorld);
            if (!mesh.material.transparent) mesh.layers.enable(casting);
            (into[group.name] ??= new T.Group()).add(mesh);
            // Draco keeps the colours normalised, the shader reads three of them.
            o.material.dispose();
        });
    }
    async function build() {
        facade = {};
        scene.traverse((o) => {
            if (o.isMesh && !facade[o.material.name]) facade[o.material.name] = o.material;
        });
        const [model, day, mask, ...surfaces] = await Promise.all([
            geometry('floor.glb'), light('day'), image('mask.webp'), ...names.map(surface),
            shared.dusk.value > .02 ? needNight() : null,
        ]);
        maps = surfaces;
        made = {};
        shared.dayLight.value = day;
        const homes = new T.Texture(mask);
        Object.assign(homes, { minFilter: T.NearestFilter, magFilter: T.NearestFilter, generateMipmaps: false, flipY: false, needsUpdate: true });
        shared.homes.value = homes;
        const canvas = new OffscreenCanvas(mask.width, mask.height);
        const pen = canvas.getContext('2d', { willReadFrequently: true });
        pen.drawImage(mask, 0, 0);
        pixels = pen.getImageData(0, 0, mask.width, mask.height);
        furnish(model, parts, false);
        for (const part of Object.values(parts)) part.add(upperWalls(part, cut));
        low.add(...Object.values(parts));
        ready = true;
    }
    async function buildTall() {
        const [model, day] = await Promise.all([
            geometry('tall-floor.glb'), light('tall-day'), shared.dusk.value > .02 ? needNightTall() : null,
        ]);
        sharedTall.dayLight.value = day;
        furnish(model, tallParts, true);
        for (const [name, part] of Object.entries(tallParts)) {
            part.add(upperWalls(part, full));
            part.visible = parts[name]?.visible ?? true;
        }
        high.add(...Object.values(tallParts));
        readyTall = true;
    }

    return {
        root,
        adopt,
        get ready() { return ready; },
        load() {
            loading ??= build().catch((error) => {
                loading = null;
                throw error;
            });
            return loading;
        },
        get tallReady() { return readyTall; },
        // The storey at full height, over and above load().
        loadTall() {
            loadingTall ??= buildTall().catch((error) => {
                loadingTall = null;
                throw error;
            });
            return loadingTall;
        },
        // From the cut, 0, to walls at full height, 1. Returns how much higher the exterior model is to be cut.
        raise(amount) {
            const up = readyTall && amount > 0;
            top.value = up && amount < 1 ? T.MathUtils.lerp(cut, full, amount) : clear;
            raised.value = up ? Math.min(full, top.value) - cut : 0;
            shy.value = Math.max(0, raised.value - beams);
            if (high.visible !== up) sun.stale = true;
            high.visible = up;
            low.visible = !up;
            return raised.value;
        },
        // `floor` may be fractional while the cut slides between storeys.
        show(floor) {
            const level = Math.round(floor);
            root.position.y = floorLevel(floor) + lift;
            for (const [name, part] of [...Object.entries(parts), ...Object.entries(tallParts)]) part.visible = shown[name]?.(level) ?? true;
            height = storey(level);
            caster.uniforms.storey.value = bits(level);
            shared.commons.value = Number(level === 1);
            shared.third.value = Number(level === 3);
            for (const riser of risers) riser.scale.y = height - lift - riser.position.y;
        },
        // Cross-fade the emphasis from one home to the next. Null lights the whole floor.
        pick(from, to, amount) {
            shared.picked.value.set(number(from), number(to));
            shared.mixed.value = amount;
        },
        light({ dusk, warmth, east = 0, north = 0, up = 1, strength = 0 }, draw) {
            shared.dusk.value = dusk;
            shared.warmth.value = warmth;
            const way = corner.set(east, up, -north).normalize();
            const power = up > 0 ? Math.min(1, strength / 2.7) : 0;
            if (!way.equals(shared.sunWay.value) || (power > 0) !== (shared.sunPower.value > 0)) sun.stale = true;
            shared.sunWay.value.copy(way);
            shared.sunPower.value = power;
            if (ready && dusk > .02) needNight(draw);
            if (readyTall && dusk > .02) needNightTall(draw);
        },
        // Call before a frame is drawn. `scene` holds the plan and the tower around it.
        shade,
        // The unit under the pointer, read off the floor.
        unitAt(ray, floor) {
            if (!pixels) return null;
            const plane = new T.Plane(new T.Vector3(0, 1, 0), -(floorLevel(floor) + .5));
            const p = ray.intersectPlane(plane, new T.Vector3());
            if (!p) return null;
            root.updateMatrixWorld();
            root.worldToLocal(p);
            const x = Math.floor((p.x / 33 + .5) * pixels.width), y = Math.floor((p.z / 33 + .5) * pixels.height);
            if (x < 0 || y < 0 || x >= pixels.width || y >= pixels.height) return null;
            const u = units[Math.round(pixels.data[(y * pixels.width + x) * 4] / 32) - 1];
            return u && exists(u.id, floor) ? { id: u.id, floor } : null;
        },
    };
}
