import { reveal } from './reveal.js';
import { freeCamera } from './free-camera.js';
import { solarControls } from '../../js/solar-controls.js?v=2';
import { finishExterior, setSunlight } from '../../js/exterior-materials.js?v=7';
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
sc.fog = new T.Fog(0xf1eeea, 145, 360);
// Use the same sky for every view and the reflective finishes.
const atmosphere = {
    uniforms: {
        clouds: { value: null },
        dusk: { value: 0 },
        twilight: { value: 1 },
        sunlight: { value: new T.Vector3() },
        warmth: { value: 0 },
    },
    glsl: /* glsl */ `
    uniform sampler2D clouds;
    uniform float dusk, warmth, twilight;
    uniform vec3 sunlight;

    float wisps(vec2 uv, float blur) {
        return texture2D(clouds, uv, blur).b * .63
             + texture2D(clouds, uv * 2.67 + .73, blur).b * .26
             + texture2D(clouds, uv * 6.7, blur).b * .11;
    }
    vec3 skyRadiance(vec3 d, float blur) {
        // Blend three projections so the wisps stay soft at every viewing angle.
        vec3 p = d * vec3(1.16, 2.18, 1.16);
        vec3 noise = vec3(wisps(p.zy, blur), wisps(p.xz, blur), wisps(p.xy, blur));
        float cloud = smoothstep(.565, .835, dot(noise, d*d));
        float altitude = smoothstep(-.24, .71, d.y);
        vec3 day = mix(vec3(.715,.869,.976), vec3(.086,.334,.725), altitude);
        day = mix(day, vec3(.99,.995,1.), cloud * .40);

        vec2 bearing = sunlight.xz / max(.01, length(sunlight.xz));
        float glow = pow(max(0., dot(d.xz, bearing)), 3.);
        float band = exp(-d.y*d.y*21.);
        float toward = max(0., dot(d, sunlight));
        day = mix(day, vec3(1.,.52,.25), warmth * band * (.22+.58*glow));
        day += vec3(1.,.81,.51) * smoothstep(0.,.035,sunlight.y) *
               (.42*pow(toward,65.)+1.2*smoothstep(.99996,.99999,toward));

        vec3 night = mix(vec3(.016,.038,.085),vec3(.002,.005,.016),altitude);
        float afterglow = smoothstep(-.41, -.035, sunlight.y);
        night += (.11+.89*twilight) * band * (vec3(.05,.104,.23)
               + vec3(.85,.415,.205) * (.12+glow) * band * band * afterglow);
        night += cloud * vec3(.043,.059,.088) * (.17+.83*twilight);
        return mix(day, night, dusk);
    }`,
};
const sky = new T.Mesh(
    new T.SphereGeometry(525, 40, 24),
    new T.ShaderMaterial({
        depthWrite: false,
        side: T.BackSide,
        uniforms: atmosphere.uniforms,
        vertexShader: `
        varying vec3 ray;
        void main() {
            ray = position;
            gl_Position = projectionMatrix * viewMatrix * vec4(cameraPosition + position, 1.);
        }`,
        fragmentShader: `
        varying vec3 ray;
        ${atmosphere.glsl}
        void main() {
            gl_FragColor = vec4(skyRadiance(normalize(ray), 0.), 1.);
            #include <colorspace_fragment>
        }`,
    }),
);
sky.frustumCulled = false;
sky.renderOrder = -10;
sc.add(sky);

// Neutral matte ground receives the building's moving shadow. Fade into the
// same sky at the far plane, leaving the site and surveyed roads in focus.
const ground = new T.Mesh(
    new T.PlaneGeometry(2800, 2800),
    new T.MeshStandardMaterial({ roughness: 1, fog: false }),
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.04;
ground.receiveShadow = true;
ground.material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, atmosphere.uniforms);
    shader.fragmentShader =
        atmosphere.glsl +
        '\n' +
        shader.fragmentShader.replace(
            '#include <opaque_fragment>',
            /* glsl */ `
        vec3 offset = -vViewPosition * mat3(viewMatrix);
        vec2 groundXZ = cameraPosition.xz + offset.xz;
        float grain = texture2D(clouds, groundXZ * .13).b - .5;
        outgoingLight *= 1. + grain * .052;
        float mist = smoothstep(65., 450., length(groundXZ));
        outgoingLight = mix(outgoingLight, skyRadiance(normalize(offset), 3.), mist);
        #include <opaque_fragment>`,
        );
};
sc.add(ground);

const bearing = (122.68 * Math.PI) / 180;
const plan = (x, y, z) =>
    new T.Vector3(
        x * Math.sin(bearing) - y * Math.cos(bearing),
        z,
        -x * Math.cos(bearing) - y * Math.sin(bearing),
    );
const gardenLights = [
    [15.91, -1.985, 4, 4.5],
    [15.91, 2.295, 4, 4.5],
    [-23.39, -5.71, 2.1, 7],
    [-20.5, -1.8, 1.7, 4],
    [23.6, -2.17, 1.36, 4.6],
].map(([x, y, z, power]) => {
    const lamp = new T.PointLight(0xffc586, 0, 8, 2);
    lamp.position.copy(plan(x, y, z));
    sc.add(lamp);
    return { lamp, power };
});
const reflected = new T.PerspectiveCamera();
const frustum = new T.Frustum();
const mirrorPlanes = {
    creek: new T.Plane(new T.Vector3(0, 1, 0), 2.8),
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
        const water = name !== 'front';
        const stream = name === 'creek';
        xsMirrorMix.value = 0;
        if (distance <= 0 || !frustum.intersectsObject(mesh)) continue;
        const range = cam.position.distanceTo(mesh.geometry.boundingSphere.center);
        if (stream) {
            // The creek's large bounding sphere encloses the lobby and garden.
            if (!free.active && (focus === 4 || focus === 6 || focus === 7)) continue;
            animated = true;
        }
        if (range > (stream ? 86 : 68)) continue;
        if (water) animated = true;
        const target = (mirror.target ??= new T.WebGLRenderTarget(1024, 768));
        reflected.position.copy(cam.position).addScaledVector(plane.normal, -2 * distance);
        reflected.up.copy(cam.up).reflect(plane.normal);
        reflected.lookAt(
            cam.getWorldDirection(new T.Vector3()).reflect(plane.normal).add(reflected.position),
        );
        reflected.projectionMatrix.copy(cam.projectionMatrix);
        reflected.updateMatrixWorld();
        xsProjection.value.multiplyMatrices(reflected.projectionMatrix, reflected.matrixWorldInverse);
        // Where no local geometry is reflected, the surface shader supplies the sky.
        sky.visible = false;
        mesh.visible = false;
        if (!water) exterior.trim.visible = false;
        r.clippingPlanes = [plane];
        r.setRenderTarget(target);
        exterior.update(reflected, performance.now() * 0.001);
        r.render(sc, reflected);
        r.setRenderTarget(null);
        r.clippingPlanes = [];
        sky.visible = true;
        mesh.visible = true;
        if (!water) exterior.trim.visible = true;
        xsMirror.value = target.texture;
        xsMirrorMix.value = water ? 0.93 : 0.85;
    }
}
function frame(seconds) {
    exterior.update(cam, seconds);
    r.render(sc, cam);
}
// Orbit the camera only. True north, solar direction and cached shadows stay fixed.
const orbit = document.querySelector('#orbit');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const free = freeCamera(cam, canvas, () => draw(), reducedMotion);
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
    if (free.active && !document.hidden && free.update(ms)) {
        draw();
    } else if (!free.active && autoOrbit && focus === 0 && !document.hidden) {
        if (orbitTime) {
            const dt = Math.min(100, ms - orbitTime) / 1000;
            az = (az - degreesPerSecond * dt) % 360;
            draw();
        }
        orbitTime = ms;
    } else if (animated && !document.hidden && ms - lastFrame > 32) {
        lastFrame = ms;
        // Retain static colour and depth, drawing only visible fragments of the two water surfaces.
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
    [212.68, 88, 227, 2.5, 0],
];
const siteLabels = document.querySelector('.site-labels');
const sites = [
    { pin: plan(28, 27.75, 0.15), target: [10, 23], view: [27, 42, 66, 1.5, 0] },
    { pin: plan(46.7, -7, 0.15), target: [41, 1], view: [95, 49, 78, 1.4, 0] },
    { pin: plan(-28, 6.45, -2.8), target: [-16, 14], view: [318, 24, 45, 0.1, 0] },
];
let siteDetail = null;
sites.forEach((site, i) => {
    siteLabels.children[i].onclick = () => {
        siteDetail = site;
        [az, el, dist, cy, lift] = site.view;
        draw();
    };
});
function labelSite() {
    siteLabels.hidden = free.active || focus !== 8 || siteDetail !== null || el < 70 || dist < 140;
    if (siteLabels.hidden) return;
    sites.forEach(({ pin }, i) => {
        const screen = pin.clone().project(cam);
        const label = siteLabels.children[i];
        const x = ((screen.x + 1) * innerWidth) / 2;
        const y = ((1 - screen.y) * innerHeight) / 2;
        label.style.left =
            T.MathUtils.clamp(x, label.offsetWidth / 2 + 4, innerWidth - label.offsetWidth / 2 - 4) + 'px';
        label.style.top = y + 'px';
        label.style.visibility =
            x < 0 || x > innerWidth || y < 38 || y > innerHeight - 92 ? 'hidden' : 'visible';
    });
}
function presetCamera() {
    // setViewOffset changes cam.aspect, so use the viewport for reproducible framing.
    const aspect = innerWidth / innerHeight;
    // Widen the view before backing into the trees on portrait displays.
    const portrait = focus === 6 ? T.MathUtils.clamp((0.89 - aspect) / 0.43, 0, 1) : 0;
    const a = ((az + intro * (focus === 4 ? -1.8 : 6)) * Math.PI) / 180,
        e = (Math.min(88, el + portrait * 14) * Math.PI) / 180;
    // Fit a tall screen by increasing the lens angle rather than moving past
    // the far plane. Preserve depth precision for markings on the asphalt.
    const siteFit = focus === 8 ? Math.max(1, (siteDetail ? 0.85 : 1.27) / aspect) : 1;
    const d =
        dist *
        (focus === 8
            ? 1
            : focus === 6
              ? 1 + portrait * 0.18
              : Math.max(1, (focus === 4 ? 0.415 : 0.665) / aspect));
    const k = Math.min(lift, d * 0.27);
    const [x, y] = siteDetail?.target ||
        { 4: [15.22, 0.155], 6: [-22.17, -3.97], 7: [21.5, -0.38], 8: [4, 8] }[focus] || [0, 0];
    const target = plan(x, y, cy - k + intro * (focus === 4 ? 1.4 : 3.2));
    cam.position
        .set(d * Math.cos(e) * Math.sin(a), d * Math.sin(e), -d * Math.cos(e) * Math.cos(a))
        .add(target);
    cam.position.y = Math.max(1.55, cam.position.y);
    cam.near = Math.max(0.14, (cam.position.y - 60) * 0.15);
    cam.lookAt(target);
    cam.fov =
        focus === 6
            ? 43 + portrait * 25
            : focus === 7
              ? 36
              : focus === 4
                ? 50.5 + intro * 27
                : 29 + intro * 0.35;
    if (siteFit > 1)
        cam.fov = T.MathUtils.radToDeg(2 * Math.atan(siteFit * Math.tan(T.MathUtils.degToRad(cam.fov / 2))));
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
    return d;
}
function draw() {
    if (!ready) return;
    let d;
    if (free.active) {
        free.apply();
        d = cam.position.length();
    } else {
        d = presetCamera();
    }
    sc.fog.near = d + 22;
    sc.fog.far = d + 135;
    if (r.shadowMap.needsUpdate && d < 75) frame(0);
    mirrors();
    labelSite();
    frame(performance.now() * 0.001);
}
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
    const levels = setSunlight({ sun, hemi, exterior }, light);
    for (const [m, day, night] of lights) m.emissive.lerpColors(day, night, dusk);
    const skyParams = sky.material.uniforms;
    skyParams.sunlight.value.set(east, up, -north);
    skyParams.warmth.value = warmth;
    skyParams.dusk.value = dusk;
    skyParams.twilight.value = levels.sky;
    for (const { lamp, power } of gardenLights) lamp.intensity = power * dusk;
    sc.fog.color
        .set(0xedf4fd)
        .lerp(new T.Color(0xffd9b3), warmth * 0.63)
        .lerp(new T.Color(0x222934), dusk);
    ground.material.color.set(0xbcbab4).lerp(new T.Color(0x555e6b), dusk);
    r.shadowMap.needsUpdate = true;
    draw();
}
function view(i) {
    if (i === 8 && !document.querySelector('#xs-panel').hidden) document.querySelector('.xs-toggle').click();
    siteDetail = null;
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
    if (free.active) return free.down(e);
    takeControl();
    canvas.setPointerCapture(e.pointerId);
    drag.set(e.pointerId, e);
};
canvas.onlostpointercapture =
    canvas.onpointercancel =
    canvas.onpointerup =
        (e) => {
            if (free.active) return free.up(e);
            drag.delete(e.pointerId);
        };
const clamp = T.MathUtils.clamp;
canvas.onpointermove = (e) => {
    if (free.active) return free.drag(e);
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
        el = clamp(el + (e.clientY - last.clientY) * 0.22, -18, 88);
    }
    drag.set(e.pointerId, e);
    draw();
};
canvas.onwheel = (e) => {
    e.preventDefault();
    if (free.active) return free.wheel(e);
    takeControl();
    dist = clamp(dist * Math.exp(e.deltaY * 0.0011), focus >= 6 ? 2 : focus === 4 ? 4 : 22, 260);
    draw();
};
canvas.ondblclick = () => {
    if (!free.active) view(0);
};
window.onkeydown = (e) => {
    if (free.active) return free.keydown(e);
    if (e.key === 'Escape') view(0);
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') takeControl();
    if (e.key === 'ArrowLeft') az -= 8;
    if (e.key === 'ArrowRight') az += 8;
    draw();
};
resize();
// The offline export embeds the same GLB used by the website.
async function loadModel() {
    const loader = new GLTFLoader();
    const data = document.getElementById('data');
    const gl = data
        ? await loader.parseAsync(Uint8Array.from(atob(data.textContent), (c) => c.charCodeAt(0)).buffer, '')
        : await loader.loadAsync('./xuesen.glb?v=7');
    gl.scene.traverse((o) => {
        if (!o.isMesh) return;
        const m = o.material;
        if (m.userData.xuesenGlow)
            lights.push([m, m.emissive.clone(), new T.Color().fromArray(m.userData.xuesenGlow)]);
    });
    // Ground lies in XY before the -90° rotation. Cut out the surveyed
    // watercourse so it can sit below street level, including under the bridge.
    if (gl.scene.userData.creekBank) {
        const field = new T.Shape(
            [
                [-1400, -1400],
                [-1400, 1400],
                [1400, 1400],
                [1400, -1400],
            ].map(([x, y]) => new T.Vector2(x, y)),
        );
        field.holes.push(
            new T.Path(
                gl.scene.userData.creekBank.map(([x, y]) => {
                    const v = plan(x, y, 0);
                    return new T.Vector2(v.x, -v.z);
                }),
            ),
        );
        ground.geometry.dispose();
        ground.geometry = new T.ShapeGeometry(field);
    }
    sc.add(gl.scene);
    exterior = finishExterior(gl.scene, { atmosphere });
    await exterior.ready;
    atmosphere.uniforms.clouds.value = exterior.skyMaps.noise;
    sc.traverse((o) => {
        if (o.isLight || o === exterior.mirrors.pond.mesh || o === exterior.mirrors.creek?.mesh)
            o.layers.enable(1);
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
    free.enable(gl.scene, () => {
        drag.clear();
        takeControl();
    });
    if (embedded) window.frameElement.dispatchEvent(new Event('modelready'));
    window.ready = true;
    requestAnimationFrame(tick);
}
loadModel().catch(showModelError);
