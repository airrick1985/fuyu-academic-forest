import { reveal } from './reveal.js';
import { turnCompass } from './compass.js';
import { freeCamera } from './free-camera.js?v=3';
import { blendPlan, blendPose, blocked, detour, floorLevel, planPose, unitPose } from './units.js';
import { homePose, longLens } from './home-view.js';
import { cutLevel, interiorPlan } from './interior.js?v=31';
import { roomNotes } from './room-notes.js';
import { unitHighlight } from './unit-highlight.js';
import { unitPicker } from './unit-picker.js';
import { solarControls } from '../../js/solar-controls.js?v=3';
import { finishExterior, setSunlight } from '../../js/exterior-materials.js?v=23';
import * as T from '../vendor/three/three.module.min.js';
import { GLTFLoader } from '../vendor/three/addons/loaders/GLTFLoader.js';
const r = new T.WebGLRenderer({ antialias: true, alpha: true, stencil: true, preserveDrawingBuffer: true });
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
    pond: new T.Plane(new T.Vector3(0, 1, 0), -0.785),
    front: new T.Plane(plan(1, 0, 0), -15.18),
};
let exterior,
    animated = false;
// Looking into one floor. A level plane takes away everything above the cut.
// `open` runs from the closed tower, 0, to the furnished plan, 1.
const layout = interiorPlan(r, sc);
sc.add(layout.root);
const section = { on: false, open: 0, floor: 8, wide: 1, head: 0, foot: 0, home: null, busy: false, tall: 0, rising: null,
    // Seen from straight above like a drawing ('plan'), or at an angle ('doll'). `flat` is how much of a
    // drawing the lens makes of it, `high` whether full walls are asked for, `frame` the space in use.
    view: 'plan', flat: 0, high: false, pad: [0, 0, 0, 0], frame: null };
const cutPlane = new T.Plane(new T.Vector3(0, -1, 0), 60);
function setSection(open, floor) {
    Object.assign(section, { open, floor });
    layout.root.visible = open > 0;
    if (!open) {
        Object.assign(section, { tall: 0, rising: null, high: false, flat: 0, frame: null }); // It opens at the cut again
        if (!section.on) notes.close();
    }
    // The walls are back down before the floor closes over them.
    const raised = layout.raise(section.tall * T.MathUtils.smoothstep(open, .7, 1));
    if (!open) return;
    layout.show(floor);
    cutPlane.constant = T.MathUtils.lerp(56.4, cutLevel(floor), T.MathUtils.smoothstep(open, 0, .6)) + raised;
}
// Materials need another program once a clipping plane is in use. Build them
// before the camera moves, so the flight does not stop for the compiler.
async function prepareSection() {
    layout.adopt(sc);
    r.clippingPlanes = [cutPlane];
    r.autoClear = false;
    r.render(new T.Scene(), cam);
    const compiled = r.compileAsync(sc, cam);
    r.autoClear = true;
    r.clippingPlanes = [];
    await compiled;
}
// What stands wholly behind a mirror cannot show in it. The clipping plane would
// drop it too, but only after it has been drawn. Moving parts stay in.
function behind(plane) {
    const box = new T.Box3(), corner = new T.Vector3(), found = [];
    const { x, y, z } = plane.normal;
    sc.traverse((o) => {
        if (!o.isMesh || o === sky || o === ground || o.position.lengthSq()) return;
        box.setFromObject(o);
        corner.set(x > 0 ? box.max.x : box.min.x, y > 0 ? box.max.y : box.min.y, z > 0 ? box.max.z : box.min.z);
        if (plane.distanceToPoint(corner) < 0) found.push(o);
    });
    return found;
}
// The doors reflect the street. Its low planting is lost in them, so it is left out.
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
        if (section.open || distance <= 0 || !frustum.intersectsObject(mesh)) continue;
        const range = cam.position.distanceTo(mesh.geometry.boundingSphere.center);
        if (stream) {
            // The creek's large bounding sphere encloses the lobby and garden.
            if (!free.active && (focus === 4 || focus === 6 || focus === 7 || focus === garageView)) continue;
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
        mirror.unseen ??= [...behind(plane), ...(water ? [] : [exterior.trim, ...exterior.undergrowth])];
        const left = mirror.unseen.filter((o) => o.visible);
        for (const o of left) o.visible = false;
        r.clippingPlanes = [plane];
        r.setRenderTarget(target);
        exterior.update(reflected, performance.now() * 0.001);
        r.render(sc, reflected);
        r.setRenderTarget(null);
        r.clippingPlanes = [];
        sky.visible = true;
        mesh.visible = true;
        for (const o of left) o.visible = true;
        xsMirror.value = target.texture;
        xsMirrorMix.value = water ? 0.93 : 0.85;
    }
}
function frame(seconds) {
    exterior.update(cam, seconds);
    layout.shade(sc);
    if (section.open) r.clippingPlanes = [cutPlane];
    r.render(sc, cam);
    r.clippingPlanes = [];
}
// Orbit the camera only. True north, solar direction and cached shadows stay fixed.
const orbit = document.querySelector('#orbit');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const photoToggle = document.querySelector('#photo-toggle');
const photoPanel = document.querySelector('#photo-panel');
const focalRange = document.querySelector('#focal-range');
const focalValue = document.querySelector('#focal-value');
const lenses = photoPanel.querySelectorAll('[data-mm]');
let focalLength = Number(focalRange.value);

function setFocalLength(mm) {
    focalLength = mm;
    focalRange.value = mm;
    focalRange.setAttribute('aria-valuetext', mm + ' 毫米');
    focalValue.value = mm;
    for (const lens of lenses) lens.setAttribute('aria-pressed', Number(lens.dataset.mm) === mm);
    draw();
}
function togglePhoto() {
    photoPanel.hidden = !photoPanel.hidden;
    document.body.classList.toggle('photo', !photoPanel.hidden);
    photoToggle.setAttribute('aria-pressed', !photoPanel.hidden);
    if (!photoPanel.hidden) {
        takeControl();
        if (!document.querySelector('#xs-panel').hidden) document.querySelector('.xs-toggle').click();
        if (innerWidth < 1280) picker.close();
        setFocalLength(focalLength);
    } else {
        photoToggle.focus({ preventScroll: true });
        draw();
    }
}
photoToggle.onclick = togglePhoto;
for (const lens of lenses) lens.onclick = () => setFocalLength(Number(lens.dataset.mm));
focalRange.oninput = () => setFocalLength(focalRange.valueAsNumber);
focalValue.oninput = () => {
    if (focalValue.value && focalValue.validity.valid) setFocalLength(focalValue.valueAsNumber);
};
focalValue.onchange = focalValue.onblur = () => {
    if (!focalValue.value || !focalValue.validity.valid) focalValue.value = focalLength;
};
focalValue.onkeydown = (e) => {
    if (e.key === 'Enter') focalValue.blur();
};
// Canvas contains only the WebGL frame, so controls never appear in a photo.
const shutter = document.querySelector('#shutter');
const shutterLabel = shutter.querySelector('strong');
let shutterFeedback;
shutter.onclick = () => {
    const name = '富宇學森-' + focalLength + 'mm-' + Date.now() + '.png';
    setDetail(true);
    canvas.toBlob((image) => {
        clearTimeout(shutterFeedback);
        shutterLabel.textContent = image ? '已拍' : '失敗';
        shutterFeedback = setTimeout(() => {
            shutterLabel.textContent = '拍照';
        }, 1400);
        if (!image) return;
        const link = document.createElement('a');
        link.href = URL.createObjectURL(image);
        link.download = name;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    }, 'image/png');
};
const uiToggle = document.querySelector('#ui-toggle');
let uiHidden = false;
let restoreTap, restoreTimer;

function toggleInterface() {
    clearTimeout(restoreTimer);
    restoreTimer = restoreTap = null;
    uiHidden = !uiHidden;
    document.body.classList.toggle('ui-hidden', uiHidden);
    window.frameElement?.toggleAttribute('data-ui-hidden', uiHidden);
    const label = uiHidden ? '顯示介面' : '隱藏介面';
    uiToggle.setAttribute('aria-label', label);
    uiToggle.title = label + '（H）';
    uiToggle.querySelector('span').textContent = label;
    uiToggle.focus({ preventScroll: true });
    draw();
}
uiToggle.onclick = toggleInterface;
// Handle Escape before the free camera and the outer dialog.
window.addEventListener(
    'keydown',
    (event) => {
        if (uiToggle.hidden || event.isComposing || event.ctrlKey || event.altKey || event.metaKey) return;
        const editing = event.target.closest?.(
            'input:not([type=range]), textarea, select, [contenteditable]',
        );
        const shortcut = !editing && event.code === 'KeyH';
        const shoot = !editing && !photoPanel.hidden && event.code === 'KeyP';
        const boom = !editing && event.code === 'KeyG';
        const swing = !editing && event.code === 'KeyO';
        const closing =
            event.key === 'Escape' &&
            (uiHidden || !photoPanel.hidden || picker.open || section.on || (chosen && !free.active));
        if (!shortcut && !shoot && !boom && !swing && !closing) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        if (!event.repeat) {
            if (shoot) shutter.click();
            else if (boom) toggleBarrier();
            else if (swing) toggleGate(nearestGate());
            else if (shortcut || uiHidden) toggleInterface();
            else if (!photoPanel.hidden) togglePhoto();
            else if (picker.open) picker.close();
            else if (section.on) leavePlan();
            else cancelUnit();
        }
    },
    true,
);

// Only a stationary single tap restores the interface. Keep drag, pinch and
// double-tap available for the camera, even when no controls are visible.
canvas.addEventListener('pointerdown', (event) => {
    const secondTap = !!restoreTimer;
    clearTimeout(restoreTimer);
    restoreTimer = null;
    restoreTap = uiHidden && !secondTap && event.isPrimary && event.button === 0 ? event : null;
});
canvas.addEventListener('pointermove', (event) => {
    if (restoreTap && Math.hypot(event.clientX - restoreTap.clientX, event.clientY - restoreTap.clientY) > 6)
        restoreTap = null;
});
canvas.addEventListener('pointercancel', () => {
    restoreTap = null;
});
canvas.addEventListener('pointerup', (event) => {
    if (restoreTap?.pointerId === event.pointerId && event.timeStamp - restoreTap.timeStamp < 350)
        restoreTimer = setTimeout(toggleInterface, 360);
    restoreTap = null;
});
const free = freeCamera(cam, canvas, () => draw(), reducedMotion);
const degreesPerSecond = 5;
let autoOrbit = !reducedMotion.matches;
let orbitTime = 0;
function setOrbit(enabled) {
    autoOrbit = enabled;
    orbitTime = 0;
    orbit.hidden = focus !== 0;
    showBoomButton();
    showGateButton();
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

// The two arms at the car ramp rise together from the middle.
const boomButton = document.querySelector('#boom');
const barrier = { arms: [], cabinet: null, raised: false, progress: 0, lastMotion: 0 };
let boomTap = null;
function showBoomButton() {
    boomButton.hidden = focus !== garageView || !barrier.arms.length;
    boomButton.textContent = barrier.raised ? '放下欄杆' : '升起欄杆';
}
function toggleBarrier() {
    if (!barrier.arms.length) return;
    barrier.raised = !barrier.raised;
    barrier.lastMotion = performance.now();
    showBoomButton();
}
boomButton.onclick = toggleBarrier;
function moveBarrier(ms) {
    if (barrier.progress === Number(barrier.raised)) return;
    const step = reducedMotion.matches ? 1 : Math.max(0, ms - barrier.lastMotion) / 1150;
    barrier.lastMotion = ms;
    barrier.progress = T.MathUtils.clamp(barrier.progress + (barrier.raised ? step : -step), 0, 1);
    const eased = barrier.progress * barrier.progress * (3 - 2 * barrier.progress);
    for (const { mesh, axis } of barrier.arms) mesh.quaternion.setFromAxisAngle(axis, eased * T.MathUtils.degToRad(88));
    r.shadowMap.needsUpdate = true;
    draw();
}
// Grille gates of the main entrance and of the walk beside the ramp. The model holds
// the leaves open, as in the rendering. `shut` runs from 0 to 1 as they close.
const gateButton = document.querySelector('#gate');
const gates = new Map();
function addLeaf(mesh) {
    const { gate, gateHinge, gateSwing } = mesh.material.userData;
    const hinge = plan(...gateHinge);
    mesh.geometry.translate(-hinge.x, -hinge.y, -hinge.z);
    mesh.geometry.computeBoundingBox();
    mesh.position.copy(hinge);
    if (!gates.has(gate)) gates.set(gate, { leaves: [], closed: false, shut: 0, lastMotion: 0 });
    gates.get(gate).leaves.push({ mesh, swing: T.MathUtils.degToRad(gateSwing) });
}
function showGateButton() {
    const gate = gates.get(gateViews[focus]);
    gateButton.hidden = !gate;
    if (gate) gateButton.textContent = (gate.closed ? '打開' : '關閉') + (focus === garageView ? '步道門' : '格柵門');
}
function toggleGate(gate) {
    if (!gate) return;
    gate.closed = !gate.closed;
    gate.lastMotion = performance.now();
    showGateButton();
}
gateButton.onclick = () => toggleGate(gates.get(gateViews[focus]));
function nearestGate() {
    const range = (gate) => gate.leaves[0].mesh.position.distanceTo(cam.position);
    return section.open ? null : [...gates.values()].sort((a, b) => range(a) - range(b))[0];
}
function moveGates(ms) {
    let moved = false;
    for (const gate of gates.values()) {
        if (gate.shut === Number(gate.closed)) continue;
        const step = reducedMotion.matches ? 1 : Math.max(0, ms - gate.lastMotion) / 1700;
        gate.lastMotion = ms;
        gate.shut = T.MathUtils.clamp(gate.shut + (gate.closed ? step : -step), 0, 1);
        const eased = gate.shut * gate.shut * (3 - 2 * gate.shut);
        for (const { mesh, swing } of gate.leaves) mesh.rotation.y = eased * swing;
        moved = true;
        // The walk is out of frame on the left of the ramp, so back away until it shows.
        if (focus === garageView && !free.active) {
            const wide = Math.tan(T.MathUtils.degToRad(cam.fov / 2)) * Math.max(1.22, innerWidth / innerHeight);
            const pull = 1 - Math.exp(-step * 7);
            dist += Math.max(0, 7.9 / wide - dist) * pull;
        }
    }
    if (!moved) return;
    r.shadowMap.needsUpdate = true;
    draw();
}
// What a tap would move, the car barrier or a gate, if nothing solid stands in front.
function movable(e) {
    if (section.open || !ready) return null;
    const ray = new T.Raycaster();
    ray.setFromCamera({ x: (2 * e.clientX) / innerWidth - 1, y: 1 - (2 * e.clientY) / innerHeight }, cam);
    let toggle = null,
        distance = Infinity,
        model;
    const boom = barrier.cabinet && ray.intersectObjects([barrier.cabinet, ...barrier.arms.map((a) => a.mesh)], false)[0];
    if (boom) {
        toggle = toggleBarrier;
        distance = boom.distance;
        model = boom.object.parent;
    }
    // A grille is mostly gaps, so a leaf answers over its whole outline.
    for (const gate of picker.open ? [] : gates.values()) {
        for (const { mesh } of gate.leaves) {
            const local = ray.ray.clone().applyMatrix4(mesh.matrixWorld.clone().invert());
            const hit = local.intersectBox(mesh.geometry.boundingBox, new T.Vector3());
            const range = hit ? hit.distanceTo(local.origin) : Infinity;
            if (range >= distance) continue;
            toggle = () => toggleGate(gate);
            distance = range;
            model = mesh.parent;
        }
    }
    if (!toggle) return null;
    // Only test the whole model when the ray actually crosses one of them.
    ray.far = distance;
    const solid = model.children.filter((o) => o.isMesh && !o.material.alphaTest);
    const front = ray.intersectObjects(solid, false)[0]?.distance ?? Infinity;
    return front >= distance - 0.01 ? toggle : null;
}

let lastFrame = 0;
function tick(ms) {
    if (!document.hidden) {
        moveBarrier(ms);
        moveGates(ms);
    }
    if (section.rising && !document.hidden) raiseWalls(ms);
    if (trip && !document.hidden) {
        moveToUnit(ms);
    } else if (free.active && !document.hidden && free.update(ms)) {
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
    keepPace(ms);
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
const garageView = 8;
const siteView = 9;
// The gate that each view looks at.
const gateViews = { 4: 'entrance', 7: 'entrance', [garageView]: 'walk' };
const unitView = 10; // 選戶，不在下方的視角列
const targets = {
    4: [15.22, 0.155],
    6: [-22.17, -3.97],
    7: [21.5, -0.38],
    [garageView]: [10.58, 15.25],
    [siteView]: [4, 8],
};
const presets = [
    [78, 0, 157, 27, 21],
    [51, 34, 173, 23, 0],
    [246, 16, 155, 26, 0],
    [82, -3, 71, 36, 2],
    [124.5, 0, 11.75, 5.08, 2.26],
    [69, 28, 86, 46, 0],
    [66, 12, 7, 1.25, 0],
    [126, 2, 16.9, 2.45, 0],
    [40.68, 2, 11.3, 2.60, 0],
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
    siteLabels.hidden = free.active || focus !== siteView || siteDetail !== null || el < 70 || dist < 140;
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
// Keep the short walking range inside the site. At street-level orbit
// distances the old fixed near plane quantised adjacent panes to the
// same depth. Limit the adjustment near the ground for downward views.
function nearPlane({ x, y, z }, minimum) {
    const outside = Math.max(0, Math.hypot(x, z) - 55);
    const horizontal = Math.min(outside * 0.065, Math.max(0.25, y * 0.8));
    return Math.max(minimum, horizontal, (y - 60) * 0.15);
}
const marker = unitHighlight(r);
const notes = roomNotes(cam, plan);
const unitSpot = { x: 0, y: 0 };
let chosen = null, trip = null;
let framing = null; // Framing between the panels. Kept as is once the choice is cancelled.
let lens = null; // The framing last used, where the next flight starts.
// Fit the unit between the open panels. `fit` also steps back on narrow screens.
function unitFrame() {
    let left = 0, right = innerWidth, top = 0, bottom = innerHeight;
    const list = picker.panel.getBoundingClientRect();
    if (list.width > innerWidth * 0.6) bottom = list.top;
    else if (list.width) left = list.right;
    const light = document.querySelector('#xs-panel').getBoundingClientRect();
    if (light.width && innerWidth >= 1024) right = light.left;
    else if (light.width && innerHeight > innerWidth) top = light.bottom;
    const width = Math.max(right - left, innerWidth * 0.3), height = Math.max(bottom - top, innerHeight * 0.3);
    // On the way out the note and the card are gone, but still count.
    if (section.on) section.frame = homeFrame();
    const best = section.frame ?? { plan: 1, x: 0, y: 0 };
    return {
        fit: Math.max(1, innerHeight / height, (1.12 * innerHeight) / width),
        plan: best.plan,
        x: T.MathUtils.lerp((innerWidth - left - right) / 2, best.x, section.open),
        y: T.MathUtils.lerp((innerHeight - top - bottom) / 2, best.y, section.open),
    };
}
// Over an open floor the home keeps clear of every panel, also of the card with
// its areas, and stands in the middle where there is room for that.
function homeFrame() {
    const box = (name) => document.querySelector(name).getBoundingClientRect();
    const list = box('#pick-panel'), card = box('#home-size'), light = box('#xs-panel'), note = box('#plan-note'), bar = box('#pick-bar'), tools = box('#layout-tools'), compass = box('#compass');
    const barTop = tools.height ? tools.top : bar.top, barRight = Math.max(bar.right, tools.right);
    const edge = light.width && innerWidth >= 1024 ? light.left : innerWidth;
    const head = Math.max(box('#time').bottom, light.width && innerWidth < 1024 ? light.bottom : 0, note.top < innerHeight / 2 ? note.bottom : 0);
    const high = note.top < innerHeight / 2, base = note.height && !high ? note.top : innerHeight;
    const [padLeft, padRight, padTop, padBottom] = section.pad.map((p) => p * section.flat * Math.max(1, innerWidth / 1920));
    // Right of all that stands at the left, or right of some of it and between the rest. Left of the compass or above it.
    const space = ([x0, over]) => {
        const right = over ? edge : Math.min(edge, compass.left), foot = over && compass.width && compass.left < edge ? Math.min(base, compass.top) : base;
        const y0 = Math.max(head, ...[list, card].filter((p) => p.right > x0).map((p) => p.bottom)), y1 = bar.height && barRight > x0 ? Math.min(foot, barTop) : foot;
        const x1 = x0 + padLeft, w = Math.max(right - padRight - x1, innerWidth * .2), h = Math.max(y1 - y0 - padTop - padBottom, innerHeight * .2);
        const size = Math.max(innerHeight / h, (section.wide * innerHeight) / w), half = (section.wide * innerHeight) / size / 2;
        const middle = T.MathUtils.clamp(innerWidth / 2, x1 + half, Math.max(x1 + half, x1 + w - half));
        return { plan: size, x: innerWidth / 2 - middle, y: (innerHeight - y0 - padTop - y1 + padBottom) / 2 };
    };
    const [best] = [0, list.right, card.right, barRight].flatMap((x0) => (compass.width ? [[x0, true], [x0, false]] : [[x0, true]])).map(space).sort((p, q) => p.plan - q.plan);
    return best;
}
function orbitUnit(photoFov) {
    if (chosen || !framing) framing = unitFrame();
    const area = framing;
    const k = trip ? trip.ease : 1;
    const a = (az * Math.PI) / 180, e = (el * Math.PI) / 180;
    const { by, fov: usual } = longLens(photoFov ? 0 : section.flat);
    let size = T.MathUtils.lerp(area.fit, area.plan, section.open);
    if (trip?.size) size = T.MathUtils.lerp(trip.size, size, k);
    const d = dist * size * by;
    const target = plan(unitSpot.x, unitSpot.y, cy);
    cam.position
        .set(d * Math.cos(e) * Math.sin(a), d * Math.sin(e), -d * Math.cos(e) * Math.cos(a))
        .add(target);
    cam.position.y = Math.max(1.55, cam.position.y);
    cam.near = Math.max(nearPlane(cam.position, 0.14), section.flat ? d - 40 : 0);
    cam.far = section.flat ? Math.max(700, d + 250) : 700; // The lens of the drawing stands far off
    cam.lookAt(target);
    const from = trip?.lens ?? area;
    const x = T.MathUtils.lerp(from.x, area.x, k), y = T.MathUtils.lerp(from.y, area.y, k);
    const fov = T.MathUtils.lerp(from.fov ?? usual, usual, k);
    cam.fov = photoFov ?? fov;
    cam.setViewOffset(innerWidth, innerHeight, x, y, innerWidth, innerHeight);
    lens = { x, y, fov, d, size, h: cy, at: { ...unitSpot } };
    return d;
}
function moveToUnit(ms) {
    const { from, to, start, duration, previous } = trip;
    const t = duration ? T.MathUtils.clamp((ms - start) / duration, 0, 1) : 1;
    const k = t * t * t * (t * (6 * t - 15) + 10);
    trip.ease = k;
    const { cut } = trip;
    const pose = (cut ? blendPlan : blendPose)(from, to, k);
    ({ az, el, dist, cy } = pose);
    Object.assign(unitSpot, { x: pose.x, y: pose.y });
    // Slide between floors of one unit. Otherwise fade out, fly, then fade in.
    // A choice cancelled on the way leaves nothing to show.
    let shown = null;
    if (!chosen) marker.clear();
    else if (previous?.id === chosen.id)
        shown = { id: chosen.id, floor: T.MathUtils.lerp(previous.floor, chosen.floor, k), amount: T.MathUtils.lerp(previous.amount, 1, k) };
    else if (previous && k < 0.4) shown = { ...previous, amount: previous.amount * (1 - k / 0.4) };
    else shown = { ...chosen, amount: T.MathUtils.smoothstep(k, 0.55, 1) };
    if (cut) {
        section.wide = T.MathUtils.lerp(cut.wide[0], cut.wide[1], k);
        if (cut.flat) {
            const [was, will, start, end] = cut.flat;
            section.flat = T.MathUtils.lerp(was, will, T.MathUtils.smoothstep(k, start, end));
        }
        setSection(T.MathUtils.lerp(cut.open[0], cut.open[1], k), T.MathUtils.lerp(cut.floor[0], cut.floor[1], k));
        layout.pick(cut.home[0], chosen && cut.home[1], T.MathUtils.smoothstep(k, .15, .75));
        // The gold frame gives way to the plan.
        if (shown) shown.amount *= 1 - T.MathUtils.smoothstep(section.open, 0, .25);
    }
    if (shown) marker.show(shown.id, shown.floor, shown.amount);
    trip.shown = shown;
    if (t === 1) {
        trip = null;
        if (section.open && !section.on) setSection(0, section.floor);
        if (section.on && chosen) notes.show(true);
        // Have the plan ready by the time someone asks for it.
        if (chosen && hasLayout) layout.load().catch(() => {});
    }
    draw();
}
function goToUnit({ id, floor, side, moved }) {
    if (section.on) return goToPlan(id, floor, moved);
    const preset = unitPose(id, floor, side);
    const previous = trip ? trip.shown : chosen && { id: chosen.id, floor: chosen.floor, amount: 1 };
    let from, start = null;
    if (chosen) from = { ...unitSpot, cy, az, el, dist };
    else {
        // Pick up exactly where the current view is looking from.
        start = lens;
        from = { ...lens.at, cy: lens.h, az, el, dist: lens.d / unitFrame().fit };
        from.via = detour(from);
    }
    let to = preset;
    if (!moved && focus === unitView) {
        // Another floor of the same unit keeps the angle and zoom in use.
        const base = trip ? trip.to : from;
        const old = unitPose(id, chosen.floor, side);
        to = { ...base, cy: base.cy + preset.cy - old.cy, el: base.el + preset.el - old.el };
    }
    const turn = Math.abs((((to.az - from.az) % 360) + 540) % 360 - 180);
    const climb = Math.abs(to.cy - from.cy);
    chosen = { id, floor };
    if (focus !== unitView) {
        focus = unitView;
        lift = 0;
        siteDetail = null;
        setOrbit(autoOrbit);
        document.body.classList.add('close');
        document.querySelectorAll('nav button').forEach((b) => b.setAttribute('aria-pressed', false));
    }
    trip = {
        from, to, previous, lens: start, ease: 0, shown: previous, start: performance.now(),
        // Chosen while the floor is still closing: finish that on the way.
        cut: section.open ? { open: [section.open, 0], floor: [section.floor, floor], wide: [section.wide, section.wide], home: [id, id], flat: [section.flat, 0, 0, .4] } : null,
        duration: reducedMotion.matches || (start && blocked(from, to)) ? 0 : moved ? T.MathUtils.clamp(900 + turn * 8 + climb * 12, 900, 2600) + (from.via ? 1200 : 0) : 450 + Math.min(climb, 40) * 22,
    };
    moveToUnit(trip.start);
    showLayoutButtons();
}
// The furnished plan of one floor. Enter it from the facade, or move on to
// another home or floor while it is open.
function goToPlan(id, floor, moved) {
    const { view } = section, open = section.open === 1, was = chosen, same = section.home === id;
    // Another home keeps the angle of the model. Another floor of the same home keeps the zoom too.
    const base = trip ? trip.to : { ...unitSpot, cy, az, el, dist };
    const goal = homePose(id, floor, view, open && view === 'doll' ? base : undefined);
    if (!section.open) Object.assign(section, { floor, wide: goal.wide });
    let to = goal;
    if (open && same && !moved)
        to = { ...base, wide: trip?.cut?.wide[1] ?? section.wide, cy: base.cy + floorLevel(floor) - floorLevel(was?.floor ?? Math.round(section.floor)) };
    const travel = Math.hypot(to.x - unitSpot.x, to.y - unitSpot.y) + Math.abs(to.cy - cy);
    chosen = { id, floor };
    section.home = id;
    section.pad = goal.pad;
    notes.fill(id, floor);
    notes.show(false);
    crossPlan(to, floor, [section.open ? was?.id ?? null : id, id], open ? T.MathUtils.clamp(520 + travel * 34, 600, 1500) : 2600, was);
}
// The flight itself, from wherever the camera is. The long lens comes in once it is over the tower.
function crossPlan(to, floor, home, duration, was = chosen) {
    const open = section.open === 1, previous = open ? null : trip ? trip.shown : was && { ...was, amount: 1 };
    trip = {
        from: { ...unitSpot, cy, az, el, dist }, to, previous, shown: previous, lens: lens && { x: lens.x, y: lens.y }, size: lens?.size, ease: 0, start: performance.now(),
        cut: {
            open: [section.open, 1], floor: [section.floor, floor], wide: [section.wide, to.wide], home,
            flat: [section.flat, Number(section.view === 'plan'), open ? 0 : .45, 1],
        },
        duration: reducedMotion.matches ? 0 : duration,
    };
    moveToUnit(trip.start);
    showLayoutButtons();
}
// Between the drawing and the model. With no home chosen the camera turns over the same spot.
function setView(view) {
    if (!section.on || section.busy || section.view === view) return;
    section.view = view;
    settleWalls();
    const floor = chosen?.floor ?? Math.round(section.floor), id = chosen?.id ?? null, pose = homePose(id ?? section.home, floor, view);
    const to = id ? pose : { ...unitSpot, cy, dist, az: pose.az, el: pose.el, wide: section.wide };
    crossPlan(to, floor, [id, id], section.open < 1 ? 1800 : 1100);
}
const viewButtons = document.querySelectorAll('[data-home-view]');
for (const b of viewButtons) b.onclick = () => setView(b.dataset.homeView);
function leavePlan() {
    notes.close();
    // With the choice cancelled, return to the home last looked at.
    const id = section.home, floor = chosen?.floor ?? Math.round(section.floor);
    const from = { ...unitSpot, cy, az, el, dist }, above = planPose(id, floor);
    // Rise over the plan first if the camera is low or close, then swing out.
    if (section.open === 1 && (el < 70 || dist < above.dist * .75)) from.via = { ...above, az };
    section.on = false;
    trip = {
        from, to: unitPose(id, floor, picker.side), previous: { id, floor, amount: 0 }, shown: null, lens: null, ease: 0, start: performance.now(),
        cut: { open: [section.open, 0], floor: [section.floor, floor], wide: [section.wide, section.wide], home: [chosen && id, id], flat: [section.flat, 0, 0, .55] },
        duration: reducedMotion.matches ? 0 : from.via ? 3200 : 2400,
    };
    moveToUnit(trip.start);
    showLayoutButtons();
}
// The offline file carries the exterior only.
const hasLayout = !document.getElementById('data');
const layoutButtons = document.querySelectorAll('[data-layout]');
function showLayoutButtons(message) {
    for (const b of layoutButtons) {
        b.hidden = !(chosen || section.on) || !hasLayout;
        b.disabled = section.busy;
        b.querySelector('span').textContent = message ?? (section.busy ? '載入格局中…' : section.on ? '關閉格局' : '看格局');
    }
    document.body.classList.toggle('plan-open', section.on);
    document.body.classList.toggle('home-plan', section.on && section.view === 'plan');
    document.body.classList.toggle('home-doll', section.on && section.view === 'doll');
    document.body.classList.toggle('home-read', section.on && !!chosen);
    for (const b of viewButtons) {
        b.parentElement.hidden = !section.on;
        b.disabled = section.busy;
        b.setAttribute('aria-pressed', b.dataset.homeView === section.view);
    }
    showWallButtons();
}
async function toggleLayout() {
    if (section.busy) return;
    if (section.on) return leavePlan();
    if (!chosen) return;
    if (!layout.ready || !section.compiled) {
        section.busy = true;
        showLayoutButtons();
        let failed = false;
        try {
            await layout.load();
            await prepareSection();
            section.compiled = true;
        } catch (error) {
            console.warn('格局未載入', error);
            failed = true;
        }
        section.busy = false;
        showLayoutButtons(failed ? '載入失敗，再試一次' : undefined);
        // The visitor may have moved on in the meantime.
        if (failed || !chosen || free.active || section.on) return;
    }
    layout.adopt(sc); // Anything added to the scene since
    Object.assign(section, { on: true, view: 'plan' });
    showLayoutButtons();
    goToPlan(chosen.id, chosen.floor, true);
}
for (const b of layoutButtons) b.onclick = toggleLayout;
// The walls of the open floor: cut at 1.7 m, or up to the ceiling with whole
// doors and windows. The second model is fetched the first time.
const wallButtons = document.querySelectorAll('[data-walls]');
function showWallButtons(message) {
    for (const b of wallButtons) {
        b.parentElement.hidden = !section.on || section.view === 'plan';
        b.disabled = section.busy;
        b.setAttribute('aria-pressed', (b.dataset.walls === 'full') === (section.high || section.busy));
        if (b.dataset.walls === 'full') b.textContent = message ?? (section.on && section.busy ? '載入中…' : '完整牆高');
    }
}
function raiseWalls(ms) {
    const { from, to, start } = section.rising;
    const t = reducedMotion.matches ? 1 : T.MathUtils.clamp((ms - start) / 900, 0, 1);
    section.tall = T.MathUtils.lerp(from, to, t * t * (3 - 2 * t));
    if (t === 1) section.rising = null;
    if (trip?.cut) return; // It sets the section and draws as well
    setSection(section.open, section.floor);
    draw();
}
// A drawing is always cut. The model has its full walls back after it.
function settleWalls() {
    const to = Number(section.high && section.view !== 'plan');
    if ((section.rising?.to ?? section.tall) !== to) section.rising = { from: section.tall, to, start: performance.now() };
}
async function setWalls(high) {
    if (section.busy || !section.on) return;
    if (high && !layout.tallReady) {
        section.busy = true;
        showLayoutButtons();
        let failed = false;
        try {
            await layout.loadTall();
            await prepareSection();
        } catch (error) {
            console.warn('完整牆高未載入', error);
            failed = true;
        }
        section.busy = false;
        showLayoutButtons();
        if (failed) return showWallButtons('再試一次');
        if (!section.on) return;
    }
    section.high = high;
    settleWalls();
    showWallButtons();
}
for (const b of wallButtons) b.onclick = () => setWalls(b.dataset.walls === 'full');
// Plan metres per pixel to the right and away from the camera.
function planStep(dx, dy) {
    const unit = 2 * lens.d * Math.tan((cam.fov * Math.PI) / 360) / innerHeight;
    const a = (az * Math.PI) / 180, up = (-dy * unit) / Math.max(.5, Math.sin((el * Math.PI) / 180)), right = dx * unit;
    const x = -right * Math.cos(a) - up * Math.sin(a), z = -right * Math.sin(a) + up * Math.cos(a);
    return [x * Math.sin(bearing) - z * Math.cos(bearing), -x * Math.cos(bearing) - z * Math.sin(bearing)];
}
function slidePlan([x, y]) {
    const shift = (spot) => {
        spot.x = T.MathUtils.clamp(spot.x + x, -16, 16);
        spot.y = T.MathUtils.clamp(spot.y + y, -16, 16);
    };
    shift(unitSpot);
    nudge(shift);
}
// Only the highlight goes. The camera stays where it is, or finishes its flight.
function cancelUnit() {
    if (!chosen) return;
    // An open floor stays open, with every home lit alike.
    if (section.on) layout.pick(null, null, 1);
    notes.close();
    chosen = null;
    if (trip) trip.previous = trip.shown = null;
    marker.clear();
    picker.reset(true);
    showLayoutButtons();
    draw();
}
// Dragging or zooming during a flight bends the rest of it.
function nudge(change) {
    if (!trip) return;
    for (const pose of [trip.from, trip.from.via, trip.to]) if (pose) change(pose);
}
function presetCamera(photoFov) {
    if (focus === unitView) return orbitUnit(photoFov);
    // setViewOffset changes cam.aspect, so use the viewport for reproducible framing.
    const aspect = innerWidth / innerHeight;
    // Widen the view before backing into the trees on portrait displays.
    const portrait = focus === 6 ? T.MathUtils.clamp((0.89 - aspect) / 0.43, 0, 1) : 0;
    const a = ((az + intro * (focus === 4 ? -1.8 : 6)) * Math.PI) / 180,
        e = (Math.min(88, el + portrait * 14) * Math.PI) / 180;
    // On tall screens widen the lens to keep the driveway in frame and
    // the overview within the far plane without moving the camera.
    const minAspect = focus === garageView ? 1.22 : focus === siteView ? (siteDetail ? 0.85 : 1.27) : 0;
    const fit = Math.max(1, minAspect / aspect);
    const d =
        dist *
        (minAspect > 0
            ? 1
            : focus === 6
              ? 1 + portrait * 0.18
              : Math.max(1, (focus === 4 ? 0.415 : 0.665) / aspect));
    const k = Math.min(lift, d * 0.27);
    const [x, y] = siteDetail?.target || targets[focus] || [0, 0];
    const target = plan(x, y, cy - k + intro * (focus === 4 ? 1.4 : 3.2));
    cam.position
        .set(d * Math.cos(e) * Math.sin(a), d * Math.sin(e), -d * Math.cos(e) * Math.cos(a))
        .add(target);
    cam.position.y = Math.max(1.55, cam.position.y);
    cam.near = nearPlane(cam.position, 0.14);
    cam.far = 700;
    cam.lookAt(target);
    if (focus === 4) cam.fov = 50.5 + intro * 27;
    else if (focus === 6) cam.fov = 43 + portrait * 25;
    else if (focus === 7) cam.fov = 36;
    else if (focus === garageView) {
        // Leave room above the sign for the toolbar on short landscape screens.
        cam.fov = 39 + T.MathUtils.clamp((500 - innerHeight) / 20, 0, 9);
    } else cam.fov = 29 + intro * 0.35;
    if (fit > 1)
        cam.fov = T.MathUtils.radToDeg(2 * Math.atan(fit * Math.tan(T.MathUtils.degToRad(cam.fov / 2))));
    const fov = cam.fov;
    if (photoFov) cam.fov = photoFov;
    const sy = (k * innerHeight) / (d * 2 * Math.tan((cam.fov * Math.PI) / 360));
    // Keep the building below the sliders on narrow portrait displays.
    const panel = document.querySelector('#xs-panel');
    const inset =
        !uiHidden && photoPanel.hidden && !panel.hidden && innerWidth <= 630 && innerHeight > innerWidth
            ? Math.max(0, panel.getBoundingClientRect().bottom - 34)
            : 0;
    const viewHeight = innerHeight - inset;
    const scale = viewHeight / innerHeight;
    const offset = focus === 0 ? -intro * 0.038 * viewHeight : 0;
    cam.setViewOffset(innerWidth, viewHeight, offset, -sy * scale - inset, innerWidth, innerHeight);
    lens = { x: offset, y: -sy * scale - inset, fov, d, h: cy - k + intro * (focus === 4 ? 1.4 : 3.2), at: { x, y } };
    return d;
}
function draw() {
    if (!ready) return;
    // A 36 mm long sensor edge stays consistent across portrait and landscape.
    // Change only the projection, preserving the eye position and off-axis framing.
    const photoFov = photoPanel.hidden
        ? null
        : T.MathUtils.radToDeg(2 * Math.atan(18 / (focalLength * Math.max(1, innerWidth / innerHeight))));
    let d;
    if (free.active) {
        free.apply(photoFov, nearPlane);
        d = cam.position.length();
    } else {
        d = presetCamera(photoFov);
    }
    turnCompass(cam);
    sc.fog.near = d + 22;
    sc.fog.far = d + 135;
    if (r.shadowMap.needsUpdate && d < 75) frame(0);
    mirrors();
    labelSite();
    frame(performance.now() * 0.001);
    if (section.open < .3) marker.render(cam, solar.dusk);
    notes.draw(section.flat === 1 && !trip && !photoFov, (1 - section.flat) * (1.4 + section.tall * 1.1));
    pace.drawn = true;
}
// Moving pictures keep every pixel. Only a dense screen that stays under 25 frames a
// second for over a second drops to 1.5 pixels per point, until the picture rests.
const pace = { drawn: false, last: 0, slow: 0, rest: 0 };
function setDetail(full) {
    const ratio = Math.min(full ? 2 : 1.5, devicePixelRatio);
    if (Math.abs(r.getPixelRatio() - ratio) < 0.01) return;
    r.setPixelRatio(ratio);
    draw();
    pace.drawn = false;
}
function keepPace(ms) {
    const gap = ms - pace.last;
    pace.last = ms;
    if (!pace.drawn) {
        if (pace.rest && ms - pace.rest > 250) {
            pace.rest = pace.slow = 0;
            setDetail(true);
        }
        return;
    }
    pace.drawn = false;
    pace.rest = ms;
    // A single hitch counts for little, and smooth frames wear it off.
    pace.slow = Math.max(0, pace.slow + (gap > 40 ? Math.min(gap, 100) : -2 * gap));
    if (pace.slow > 1200) setDetail(false);
}
function resize() {
    r.setPixelRatio(Math.min(2, devicePixelRatio));
    r.setSize(innerWidth, innerHeight);
    framing = null;
    notes.rest();
    draw();
}
function illuminate(light) {
    solar = light;
    const { dusk, warmth, east, up, north } = light;
    document.body.classList.toggle('night', dusk > 0.5);
    document.querySelector('#time').textContent = dusk > 0.5 ? '☀　日景' : '☾　夜景';
    layout.light(light, draw);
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
    if ((i === siteView || i === garageView) && !document.querySelector('#xs-panel').hidden)
        document.querySelector('.xs-toggle').click();
    siteDetail = null;
    focus = i;
    trip = chosen = null;
    section.on = false;
    setSection(0, section.floor);
    showLayoutButtons();
    marker.clear();
    picker.reset();
    setOrbit(autoOrbit);
    document.body.classList.toggle('close', i === 4 || i === 3 || i >= 6);
    [az, el, dist, cy, lift] = presets[i];
    document.querySelectorAll('nav button').forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    draw();
}
document.querySelectorAll('nav button').forEach((b, i) => (b.onclick = () => view(i)));
const solarHost = document.querySelector('.xs-solar');
const controls = solarControls(solarHost, illuminate);
const solarPanel = document.querySelector('#xs-panel');
const picker = unitPicker(goToUnit, cancelUnit, (open) => {
    if (open) {
        takeControl();
        // Smaller screens only have room for one panel beside the building.
        if (innerWidth < 1280 && !photoPanel.hidden) togglePhoto();
        if (innerWidth < 1280 && !solarPanel.hidden) solarHost.querySelector('.xs-toggle').click();
    } else marker.hover(null);
    draw();
});
solarHost.addEventListener('panelresize', () => {
    if (innerWidth < 1280 && !solarPanel.hidden) picker.close();
    draw();
});
document.querySelector('#time').onclick = () => controls.setMinute(solar.dusk > 0.5 ? 540 : 1200);
window.onresize = resize;
canvas.oncontextmenu = (e) => e.preventDefault();
const drag = new Map();
let pickTap = null;
function unitAt(e) {
    if (section.on) {
        const ray = new T.Raycaster();
        ray.setFromCamera({ x: (2 * e.clientX) / innerWidth - 1, y: 1 - (2 * e.clientY) / innerHeight }, cam);
        return layout.unitAt(ray.ray, Math.round(section.floor));
    }
    return marker.pick((2 * e.clientX) / innerWidth - 1, 1 - (2 * e.clientY) / innerHeight, cam);
}
// With the list open, name the unit under the mouse before it is clicked.
function point(e) {
    let hit = e && (picker.open || section.on) && !uiHidden && !trip ? unitAt(e) : null;
    if (section.on && hit?.id === chosen?.id) hit = null;
    picker.point(hit, e);
    canvas.style.cursor = hit ? 'pointer' : '';
    if (marker.hover(section.on ? null : hit)) draw();
}
canvas.addEventListener('pointermove', (e) => {
    if ((picker.open || section.on) && !drag.size && e.pointerType === 'mouse') point(e);
});
canvas.addEventListener('pointerleave', () => point(null));
canvas.addEventListener('pointerup', (e) => {
    const toggle = boomTap?.pointerId === e.pointerId && movable(e);
    boomTap = null;
    if (toggle) {
        pickTap = null;
        return toggle();
    }
    if (pickTap?.pointerId !== e.pointerId) return;
    pickTap = null;
    const hit = (picker.open || section.on) && unitAt(e);
    if (hit && !(section.on && hit.id === chosen?.id)) picker.select(hit);
});
canvas.onpointerdown = (e) => {
    boomTap = !uiHidden && e.isPrimary && e.button === 0 ? e : null;
    if (free.active) return free.down(e);
    if (!restoreTap) takeControl();
    pickTap = (picker.open || section.on) && !uiHidden && !drag.size && e.button === 0 ? e : null;
    point(null);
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
    if (boomTap && Math.hypot(e.clientX - boomTap.clientX, e.clientY - boomTap.clientY) > 5) boomTap = null;
    if (free.active) return free.drag(e);
    const last = drag.get(e.pointerId);
    if (!last) return;
    if (restoreTap) return;
    if (pickTap && Math.hypot(e.clientX - pickTap.clientX, e.clientY - pickTap.clientY) > 5) pickTap = null;
    takeControl();
    const other = [...drag.values()].find((t) => t !== last);
    if (other) {
        const len = (p) => Math.max(6, Math.hypot(p.clientX - other.clientX, p.clientY - other.clientY));
        zoom(len(last) / len(e));
        // Both fingers report in turn, so each carries half of the movement.
        if (section.on) slidePlan(planStep((last.clientX - e.clientX) / 2, (last.clientY - e.clientY) / 2));
    } else if (section.on && (e.shiftKey || e.buttons === 2 || section.view === 'plan')) { // A drawing does not turn
        slidePlan(planStep(last.clientX - e.clientX, last.clientY - e.clientY));
    } else if (e.shiftKey || e.buttons === 2) {
        const up = (e.clientY - last.clientY) * dist * 0.0006;
        cy = clamp(cy + up, 1.25, 55);
        nudge((pose) => { pose.cy += up; });
        lift = 0;
    } else {
        const turn = (e.clientX - last.clientX) * 0.32,
            tilt = (e.clientY - last.clientY) * 0.22;
        // Stay above the plan while it is open.
        const [low, high] = section.on ? [32, 89] : [-18, 88];
        az -= turn;
        el = clamp(el + tilt, low, high);
        nudge((pose) => {
            pose.az -= turn;
            pose.el = clamp(pose.el + tilt, low, high);
        });
    }
    drag.set(e.pointerId, e);
    draw();
};
function zoom(by) {
    const least = section.on ? 6 : focus === unitView ? 12 : focus >= 6 ? 2 : focus === 4 ? 4 : 22;
    const most = section.on ? 90 : 260; // The whole floor
    dist = clamp(dist * by, least, most);
    nudge((pose) => { pose.dist = clamp(pose.dist * by, least, most); });
}
canvas.onwheel = (e) => {
    e.preventDefault();
    if (free.active) return free.wheel(e);
    takeControl();
    const before = dist;
    zoom(Math.exp(e.deltaY * 0.0011));
    // Over the plan, hold the spot under the pointer.
    if (section.on && lens) {
        const k = 1 - dist / before;
        slidePlan(planStep((e.clientX - innerWidth / 2 + lens.x) * k, (e.clientY - innerHeight / 2 + lens.y) * k));
    }
    draw();
};
canvas.ondblclick = (e) => {
    if (movable(e)) return;
    // A second click on the facade still belongs to choosing a unit.
    if (!free.active && !picker.open && !section.on) view(0);
};
window.onkeydown = (e) => {
    if (photoPanel.contains(e.target) && e.target.matches('input')) return;
    if (free.active) return free.keydown(e);
    if (e.key === 'Escape') view(0);
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        if (section.on && section.view === 'plan') return;
        takeControl();
    }
    if (e.key === 'ArrowLeft') az -= 8;
    if (e.key === 'ArrowRight') az += 8;
    if (focus === unitView && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
        e.preventDefault();
        return picker.step(e.key === 'ArrowUp' ? 1 : -1);
    }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') nudge((pose) => { pose.az += e.key === 'ArrowLeft' ? -8 : 8; });
    draw();
};
resize();
// The offline export embeds the same GLB used by the website.
async function loadModel() {
    const loader = new GLTFLoader();
    const data = document.getElementById('data');
    const gl = data
        ? await loader.parseAsync(Uint8Array.from(atob(data.textContent), (c) => c.charCodeAt(0)).buffer, '')
        : await loader.loadAsync('./xuesen.glb?v=42');
    gl.scene.traverse((o) => {
        if (!o.isMesh) return;
        const m = o.material;
        if (m.userData.xuesenGlow)
            lights.push([m, m.emissive.clone(), new T.Color().fromArray(m.userData.xuesenGlow)]);
        if (m.userData.boomCabinet) barrier.cabinet = o;
        if (m.userData.gate) addLeaf(o);
        if (m.userData.boomPivot) {
            const pivot = plan(...m.userData.boomPivot);
            o.geometry.translate(-pivot.x, -pivot.y, -pivot.z);
            o.position.copy(pivot);
            barrier.arms.push({ mesh: o, axis: plan(...m.userData.boomDirection, 0).cross(cam.up).normalize() });
        }
    });
    // The shadow receiver follows the lane grade and leaves the creek open.
    const groundPoints = gl.scene.userData.gradedGround;
    if (groundPoints) {
        const vertices = [];
        for (let i = 0; i < groundPoints.length; i += 3) {
            const v = plan(groundPoints[i], groundPoints[i + 1], groundPoints[i + 2]);
            vertices.push(v.x, -v.z, v.y);
        }
        ground.geometry.dispose();
        ground.geometry = new T.BufferGeometry();
        ground.geometry.setAttribute('position', new T.Float32BufferAttribute(vertices, 3));
        ground.geometry.computeVertexNormals();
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
        picker.close();
        if (trip) moveToUnit(Infinity);
        // The free camera flies round the whole tower, so the floor closes.
        if (section.open) {
            section.on = false;
            setSection(0, section.floor);
            showLayoutButtons();
        }
        // Keep the original lens available when leaving photography in free mode.
        if (!photoPanel.hidden) presetCamera();
    });
    photoToggle.hidden = false;
    uiToggle.hidden = false;
    document.querySelector('#compass').removeAttribute('hidden');
    document.querySelector('#pick').hidden = false;
    if (embedded) window.frameElement.dispatchEvent(new Event('modelready'));
    window.ready = true;
    requestAnimationFrame(tick);
}
loadModel().catch(showModelError);
