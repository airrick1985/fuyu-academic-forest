import { reveal } from './reveal.js';
import { solarControls } from '../../js/solar-controls.js';
import { finishExterior, setSunlight } from '../../js/exterior-materials.js?v=4';
import * as T from '../vendor/three/three.module.min.js';
import { GLTFLoader } from '../vendor/three/addons/loaders/GLTFLoader.js';
const r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
const canvas = r.domElement;
document.body.prepend(canvas);
r.shadowMap.enabled = true;
r.shadowMap.type = T.PCFSoftShadowMap;
r.shadowMap.autoUpdate = false;
const sc = new T.Scene();
const cam = new T.PerspectiveCamera(29, 1, 0.14, 700);
const sun = new T.DirectionalLight(0xfff3e0, 2.25);
sun.position.set(0, 100, 0);
sun.target.position.y = 24;
sc.add(sun, sun.target);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 56, bottom: -56, near: 1, far: 475 });
sun.shadow.camera.updateProjectionMatrix();
sun.shadow.normalBias = 0.019;
sun.shadow.bias = -0.00011;
sun.shadow.radius = 2;
const hemi = new T.HemisphereLight(0xfffdff, 0xb3bacd, 2.3);
sc.add(hemi);
const ground = new T.Mesh(
    new T.PlaneGeometry(2800, 2800),
    new T.MeshStandardMaterial({ color: 0xb1b3b4, roughness: 1 }),
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.04;
ground.receiveShadow = true;
sc.add(ground);
sc.fog = new T.Fog(0xf1eeea, 145, 360);
// Match the reflected sky to the horizon. The low garden view borrows a distant
// tree line from the same environment as the lobby glazing.
const sky = new T.Mesh(
    new T.SphereGeometry(525, 40, 24),
    new T.ShaderMaterial({
        depthWrite: false,
        side: T.BackSide,
        uniforms: {
            clouds: { value: null },
            forest: { value: null },
            dusk: { value: 0 },
            sunlight: { value: new T.Vector3() },
            warmth: { value: 0 },
            garden: { value: 0 },
        },
        vertexShader: `
 varying vec3 ray;
 void main(){
   ray=position;
   gl_Position=projectionMatrix*viewMatrix*vec4(cameraPosition+position,1.);
 }`,
        fragmentShader: `
 varying vec3 ray;
 uniform sampler2D clouds,forest;
 uniform float dusk,garden,warmth;
 uniform vec3 sunlight;
 void main(){
   vec3 d=normalize(ray);
   float h=clamp(d.y*1.87,0.,1.);
   float a=atan(d.z,d.x)*.159155+.675;
   vec2 uv=d.xz/(.19+max(d.y,0.))*.34;
   float c=texture2D(clouds,uv).b*.68+texture2D(clouds,uv*3.1).b*.32;
   vec3 blue=mix(vec3(.85,.92,.98),vec3(.14,.41,.74),pow(h,.68));
   vec3 evening=mix(vec3(.155,.102,.167),vec3(.006,.014,.052),pow(h,.48));
   float haze=smoothstep(.52,.81,c)*.39*smoothstep(.0,.17,h);
   vec3 color=mix(mix(blue,vec3(1.),haze),evening*(1.+haze*.55),dusk);
   float toward=max(0.,dot(d,sunlight));
   float horizon=warmth*(1.-dusk)*pow(1.-h,2.);
   color=mix(color,vec3(1.,.47,.20),horizon*(.24+.58*pow(toward,5.)));
   color+=vec3(1.,.81,.51)*smoothstep(0.,.035,sunlight.y)*
          (.42*pow(toward,65.)+1.2*smoothstep(.99996,.99999,toward));
   vec3 trees=texture2D(forest,vec2(a*2.+.033,.72+d.y*1.05),.45).rgb;
   color=mix(color,trees*mix(1.12,.095,dusk),garden*(1.-smoothstep(.03,.23,d.y))*.83);
   gl_FragColor=vec4(color,1.);
   #include <colorspace_fragment>
 }`,
    }),
);
sky.frustumCulled = false;
sky.renderOrder = -10;
sc.add(sky);

const bearing = (122.68 * Math.PI) / 180;
const plan = (x, y, z) =>
    new T.Vector3(
        x * Math.sin(bearing) - y * Math.cos(bearing),
        z,
        -x * Math.cos(bearing) - y * Math.sin(bearing),
    );
const gardenLights = [
    [15.91, -1.985, 4, 7],
    [15.91, 2.295, 4, 7],
    [-23.39, -5.71, 2.1, 7],
    [-20.5, -1.8, 1.7, 4],
    [24, -1.5, 1.45, 8],
].map(([x, y, z, power]) => {
    const lamp = new T.PointLight(0xffc586, 0, 8, 2);
    lamp.position.copy(plan(x, y, z));
    sc.add(lamp);
    return { lamp, power };
});
const reflected = new T.PerspectiveCamera();
const frustum = new T.Frustum();
const mirrorPlanes = {
    pond: new T.Plane(new T.Vector3(0, 1, 0), -0.825),
    front: new T.Plane(plan(1, 0, 0), -15.18),
};
let exterior,
    animated = false;
function mirrors() {
    cam.updateMatrixWorld();
    frustum.setFromProjectionMatrix(
        new T.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse),
    );
    animated = false;
    for (const [name, mirror] of Object.entries(exterior.mirrors)) {
        const { mesh, xsProjection, xsMirror, xsMirrorMix } = mirror;
        const plane = mirrorPlanes[name];
        const distance = plane.distanceToPoint(cam.position);
        const pond = name === 'pond';
        xsMirrorMix.value = 0;
        if (distance <= 0 || !frustum.intersectsObject(mesh)) continue;
        const range = cam.position.distanceTo(mesh.geometry.boundingSphere.center);
        if (range > 68) continue;
        if (pond) animated = true;
        const target = (mirror.target ??= new T.WebGLRenderTarget(1024, 768));
        reflected.position.copy(cam.position).addScaledVector(plane.normal, -2 * distance);
        reflected.up.copy(cam.up).reflect(plane.normal);
        reflected.lookAt(cam.getWorldDirection(new T.Vector3()).reflect(plane.normal).add(reflected.position));
        reflected.projectionMatrix.copy(cam.projectionMatrix);
        reflected.updateMatrixWorld();
        xsProjection.value.multiplyMatrices(reflected.projectionMatrix, reflected.matrixWorldInverse);
        // Keep the plaza and tree reflections, omitting the infinite backdrop at the entrance.
        const showGround = ground.visible;
        if (!pond) ground.visible = false;
        sky.visible = false;
        mesh.visible = false;
        if (!pond) exterior.trim.visible = false;
        r.clippingPlanes = [plane];
        r.setRenderTarget(target);
        exterior.update(reflected, performance.now() * 0.001);
        r.render(sc, reflected);
        r.setRenderTarget(null);
        r.clippingPlanes = [];
        ground.visible = showGround;
        sky.visible = true;
        mesh.visible = true;
        if (!pond) exterior.trim.visible = true;
        xsMirror.value = target.texture;
        xsMirrorMix.value = pond ? 0.93 : 0.85;
    }
}
function frame(seconds) {
    exterior.update(cam, seconds);
    r.render(sc, cam);
}
// Orbit the camera only. True north, solar direction and cached shadows stay fixed.
const orbit = document.querySelector('#orbit');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const degreesPerSecond = 5;
let autoOrbit = !reducedMotion.matches;
let orbitTime = 0;
function setOrbit(enabled) {
    autoOrbit = enabled;
    orbitTime = 0;
    orbit.hidden = focus !== 0;
    orbit.setAttribute('aria-pressed', String(enabled));
    orbit.querySelector('span').textContent = enabled ? '暫停旋轉' : '自動旋轉';
}
function takeControl() {
    if (focus === 0 && autoOrbit) setOrbit(false);
}
orbit.onclick = () => setOrbit(!autoOrbit);
document.addEventListener('visibilitychange', () => {
    orbitTime = 0;
});
reducedMotion.addEventListener('change', () => {
    if (reducedMotion.matches) setOrbit(false);
});

let lastFrame = 0;
function tick(ms) {
    if (autoOrbit && focus === 0 && !document.hidden) {
        if (orbitTime) {
            const dt = Math.min(100, ms - orbitTime) / 1000;
            az = (az - degreesPerSecond * dt) % 360;
            draw();
        }
        orbitTime = ms;
    } else if (animated && !document.hidden && ms - lastFrame > 32) {
        lastFrame = ms;
        // Retain static colour and depth, drawing only visible fragments of the pond.
        r.autoClear = false;
        cam.layers.set(1);
        frame(ms * 0.001);
        cam.layers.set(0);
        r.autoClear = true;
    }
    requestAnimationFrame(tick);
}
const lights = [];
let intro = 0,
    focus = 0,
    solar,
    ready = false,
    az = 78,
    el = 0,
    dist = 157,
    cy = 27,
    lift = 21;
const presets = [
    [78, 0, 157, 27, 21],
    [51, 34, 173, 23, 0],
    [246, 16, 155, 26, 0],
    [82, -3, 71, 36, 2],
    [124.5, 0, 11.75, 5.08, 2.26],
    [69, 28, 86, 46, 0],
    [66, 12, 7, 1.25, 0],
    [126, 2, 16.9, 2.45, 0],
];
const draw = () => {
    if (!ready) return;
    // setViewOffset changes cam.aspect, so use the viewport for reproducible framing.
    const aspect = innerWidth / innerHeight;
    // Widen the view before backing into the trees on portrait displays.
    const portrait = focus === 6 ? T.MathUtils.clamp((0.89 - aspect) / 0.43, 0, 1) : 0;
    const a = ((az + intro * (focus === 4 ? -1.8 : 6)) * Math.PI) / 180,
        e = (Math.min(88, el + portrait * 14) * Math.PI) / 180;
    const d = dist * (focus === 6 ? 1 + portrait * 0.18 : Math.max(1, (focus === 4 ? 0.415 : 0.665) / aspect));
    const k = Math.min(lift, d * 0.27);
    const [x, y] = { 4: [15.22, 0.155], 6: [-22.17, -3.97], 7: [21.5, -0.38] }[focus] || [0, 0];
    const target = plan(x, y, cy - k + intro * (focus === 4 ? 1.4 : 3.2));
    cam.position
        .set(d * Math.cos(e) * Math.sin(a), d * Math.sin(e), -d * Math.cos(e) * Math.cos(a))
        .add(target);
    cam.position.y = Math.max(1.55, cam.position.y);
    cam.lookAt(target);
    cam.fov =
        focus === 6
            ? 43 + portrait * 25
            : focus === 7
              ? 36
              : focus === 4
                ? 50.5 + intro * 27
                : 29 + intro * 0.35;
    const sy = (k * innerHeight) / (d * 2 * Math.tan((cam.fov * Math.PI) / 360));
    // Keep the building below the sliders on narrow portrait displays.
    const panel = document.querySelector('#xs-panel');
    const inset =
        !panel.hidden && innerWidth <= 630 && innerHeight > innerWidth
            ? Math.max(0, panel.getBoundingClientRect().bottom - 34)
            : 0;
    const viewHeight = innerHeight - inset;
    const scale = viewHeight / innerHeight;
    const offset = focus === 0 ? -intro * 0.038 * viewHeight : 0;
    cam.setViewOffset(innerWidth, viewHeight, offset, -sy * scale - inset, innerWidth, innerHeight);
    const garden = focus === 6 && d < 20 && el < 31;
    sky.material.uniforms.garden.value = garden ? 1 : 0;
    ground.visible = !garden;
    sc.fog.near = d + 22;
    sc.fog.far = d + 135;
    if (r.shadowMap.needsUpdate && d < 75) frame(0);
    mirrors();
    frame(performance.now() * 0.001);
};
function resize() {
    r.setPixelRatio(Math.min(2, devicePixelRatio));
    r.setSize(innerWidth, innerHeight);
    draw();
}
function illuminate(light) {
    solar = light;
    const { dusk, warmth, east, up, north } = light;
    document.body.classList.toggle('night', dusk > 0.5);
    document.querySelector('#time').textContent = dusk > 0.5 ? '☀　日景' : '☾　夜景';
    if (!exterior) return;
    setSunlight({ sun, hemi, exterior }, light);
    for (const [m, day, night] of lights) m.emissive.lerpColors(day, night, dusk);
    const skyParams = sky.material.uniforms;
    skyParams.sunlight.value.set(east, up, -north);
    skyParams.warmth.value = warmth;
    skyParams.dusk.value = dusk;
    for (const { lamp, power } of gardenLights) lamp.intensity = power * dusk;
    sc.fog.color
        .set(0xedf4fd)
        .lerp(new T.Color(0xffd9b3), warmth * 0.63)
        .lerp(new T.Color(0x6e596e), dusk);
    ground.material.color.set(0xb8b9b6).lerp(new T.Color(0x5b6476), dusk);
    r.shadowMap.needsUpdate = true;
    draw();
}
function view(i) {
    focus = i;
    setOrbit(autoOrbit);
    document.body.classList.toggle('close', i === 4 || i === 3 || i >= 6);
    [az, el, dist, cy, lift] = presets[i];
    document.querySelectorAll('nav button').forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    draw();
}
document.querySelectorAll('nav button').forEach((b, i) => (b.onclick = () => view(i)));
const solarHost = document.querySelector('.xs-solar');
const controls = solarControls(solarHost, illuminate);
solarHost.addEventListener('panelresize', draw);
document.querySelector('#time').onclick = () => controls.setMinute(solar.dusk > 0.5 ? 540 : 1200);
window.onresize = resize;
canvas.oncontextmenu = (e) => e.preventDefault();
const drag = new Map();
canvas.onpointerdown = (e) => {
    takeControl();
    canvas.setPointerCapture(e.pointerId);
    drag.set(e.pointerId, e);
};
canvas.onlostpointercapture = canvas.onpointercancel = canvas.onpointerup = (e) => drag.delete(e.pointerId);
const clamp = T.MathUtils.clamp;
canvas.onpointermove = (e) => {
    const last = drag.get(e.pointerId);
    if (!last) return;
    const other = [...drag.values()].find((t) => t !== last);
    if (other) {
        const len = (p) => Math.max(6, Math.hypot(p.clientX - other.clientX, p.clientY - other.clientY));
        dist = clamp((dist * len(last)) / len(e), focus >= 6 ? 2 : focus === 4 ? 4 : 22, 260);
    } else if (e.shiftKey || e.buttons === 2) {
        cy = clamp(cy + (e.clientY - last.clientY) * dist * 0.0006, 1.25, 55);
        lift = 0;
    } else {
        az -= (e.clientX - last.clientX) * 0.32;
        el = clamp(el + (e.clientY - last.clientY) * 0.22, -18, 85);
    }
    drag.set(e.pointerId, e);
    draw();
};
canvas.onwheel = (e) => {
    takeControl();
    e.preventDefault();
    dist = clamp(dist * Math.exp(e.deltaY * 0.0011), focus >= 6 ? 2 : focus === 4 ? 4 : 22, 260);
    draw();
};
canvas.ondblclick = () => view(0);
window.onkeydown = (e) => {
    if (e.key === 'Escape') view(0);
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') takeControl();
    if (e.key === 'ArrowLeft') az -= 8;
    if (e.key === 'ArrowRight') az += 8;
    draw();
};
resize();
// The offline export embeds the same GLB and textures used by the website.
async function loadModel() {
    const loader = new GLTFLoader();
    const data = document.getElementById('data');
    const gl = data
        ? await loader.parseAsync(Uint8Array.from(atob(data.textContent), (c) => c.charCodeAt(0)).buffer, '')
        : await loader.loadAsync('./xuesen.glb?v=6');
    gl.scene.traverse((o) => {
        if (!o.isMesh) return;
        const m = o.material;
        if (m.userData.xuesenGlow)
            lights.push([m, m.emissive.clone(), new T.Color().fromArray(m.userData.xuesenGlow)]);
    });
    sc.add(gl.scene);
    const texture = (name) =>
        data
            ? 'data:image/jpeg;base64,' + document.getElementById(name).textContent
            : './light/' + name + '.jpg';
    exterior = finishExterior(gl.scene, { city: texture('city'), forest: texture('forest') });
    await exterior.ready;
    sky.material.uniforms.clouds.value = exterior.skyMaps.noise;
    sky.material.uniforms.forest.value = exterior.skyMaps.trees.value;
    sc.traverse((o) => {
        if (o.isLight || o === exterior.mirrors.pond.mesh) o.layers.enable(1);
    });
    illuminate(solar);
    ready = true;
    const embedded = window.frameElement?.id === 'ext3dFrame';
    const animate = embedded && !reducedMotion.matches;
    intro = animate ? 1 : 0;
    view(embedded && window.frameElement.dataset.scene === 'entrance' ? 4 : 0);
    document.querySelector('output').hidden = true;
    if (animate) {
        try {
            await reveal(r, sc, cam, sky, ground, (amount) => {
                intro = amount;
                draw();
            });
        } catch (error) {
            console.warn('轉場未完成，直接顯示模型', error);
            intro = 0;
            draw();
        }
    }
    if (embedded) window.frameElement.dispatchEvent(new Event('modelready'));
    window.ready = true;
    requestAnimationFrame(tick);
}
loadModel().catch(showModelError);
