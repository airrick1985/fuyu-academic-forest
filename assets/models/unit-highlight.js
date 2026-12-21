import * as T from '../vendor/three/three.module.min.js';
import { bearing, exists, floorLevel, roof, storey, topFloor, units } from './units.js';

// Mark whatever is already drawn inside a box, in the stencil buffer. Depth
// from the main pass decides it, so balconies, piers and glass light up with
// their own texture and nothing in the model has to be split by unit.
function volume(box, order) {
    const pass = (side, op) => {
        const mesh = new T.Mesh(box, new T.MeshBasicMaterial({
            side, colorWrite: false, depthWrite: false, transparent: true,
            stencilWrite: true, stencilFunc: T.AlwaysStencilFunc, stencilZFail: op,
        }));
        mesh.renderOrder = order;
        mesh.frustumCulled = false;
        return mesh;
    };
    const group = new T.Group();
    group.add(pass(T.BackSide, T.IncrementWrapStencilOp), pass(T.FrontSide, T.DecrementWrapStencilOp));
    return group;
}
function place(group, [x0, x1, y0, y1, z0, z1]) {
    group.position.set((x0 + x1) / 2, (z0 + z1) / 2, -(y0 + y1) / 2);
    group.scale.set(x1 - x0, z1 - z0, y1 - y0);
}
// A flat tint over every pixel whose stencil count matches.
function wash(order, func, ref, options) {
    const mesh = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({
        uniforms: { tint: { value: new T.Vector4() } },
        vertexShader: 'void main(){gl_Position=vec4(position.xy,0.,1.);}',
        fragmentShader: 'uniform vec4 tint;void main(){gl_FragColor=tint;}',
        transparent: true, depthTest: false, depthWrite: false,
        stencilWrite: true, stencilFunc: func, stencilRef: ref, ...options,
    }));
    mesh.renderOrder = order;
    mesh.frustumCulled = false;
    return mesh;
}
// Lines with a constant width in pixels around the outer walls of one unit.
function frame(order, strokes) {
    const geometry = new T.BufferGeometry();
    const group = new T.Group();
    const view = { value: new T.Vector2(1, 1) };
    const materials = strokes.map(([color, width, opacity], i, { length }) => {
        const material = new T.ShaderMaterial({
            uniforms: {
                view, width: { value: width }, alpha: { value: 1 },
                color: { value: new T.Color(color).convertLinearToSRGB() }, opacity: { value: opacity },
            },
            vertexShader: `
                attribute vec3 other; attribute float side;
                uniform vec2 view; uniform float width;
                void main() {
                    vec4 a = projectionMatrix*modelViewMatrix*vec4(position,1.);
                    vec4 b = projectionMatrix*modelViewMatrix*vec4(other,1.);
                    vec2 d = normalize((b.xy/b.w-a.xy/a.w)*view+1e-6);
                    a.xy += (vec2(-d.y,d.x)*side-d)*width/view*a.w;
                    gl_Position = a;
                }`,
            fragmentShader: 'uniform vec3 color;uniform float alpha,opacity;void main(){gl_FragColor=vec4(color,alpha*opacity);}',
            // The creek is redrawn on its own over the kept frame. Depth on the
            // last stroke stops the water from painting over the lines.
            transparent: true, depthWrite: i === length - 1, side: T.DoubleSide,
        });
        const mesh = new T.Mesh(geometry, material);
        mesh.renderOrder = order + i;
        mesh.frustumCulled = false;
        group.add(mesh);
        return material;
    });
    let current;
    return {
        group, view,
        set(id, floor, alpha) {
            group.visible = Boolean(id) && alpha > 0;
            if (!group.visible) return;
            for (const m of materials) m.uniforms.alpha.value = alpha;
            group.position.y = floorLevel(floor);
            group.scale.y = storey(floor);
            if (current === id) return;
            current = id;
            const position = [], other = [], side = [], index = [];
            const line = (a, b) => {
                const n = side.length;
                position.push(...a, ...a, ...b, ...b);
                other.push(...b, ...b, ...a, ...a);
                side.push(1, -1, -1, 1);
                index.push(n, n + 1, n + 2, n + 2, n + 1, n + 3);
            };
            // Keep the lines just clear of the stone, including round corners.
            const gap = .12, u = units.find((item) => item.id === id);
            const out = ([x, y]) => [
                x + (x === u.x0 ? -gap : x === u.x1 ? gap : 0),
                y + (y === u.y0 ? -gap : y === u.y1 ? gap : 0),
            ];
            const posts = new Map();
            for (const { ends } of u.sides) {
                const [a, b] = ends.map(out);
                for (const z of [0, 1]) line([a[0], z, -a[1]], [b[0], z, -b[1]]);
                for (const p of [a, b]) posts.set(p.join(), p);
            }
            for (const [x, y] of posts.values()) line([x, 0, -y], [x, 1, -y]);
            geometry.setAttribute('position', new T.Float32BufferAttribute(position, 3));
            geometry.setAttribute('other', new T.Float32BufferAttribute(other, 3));
            geometry.setAttribute('side', new T.Float32BufferAttribute(side, 1));
            geometry.setIndex(index);
        },
    };
}

const box3 = (x0, x1, y0, y1, z0, z1) => new T.Box3(new T.Vector3(x0, z0, -y1), new T.Vector3(x1, z1, -y0));
const stacks = units.map((u) => ({ u, box: box3(u.x0, u.x1, u.y0, u.y1, floorLevel(u.from), roof) }));
// Stairs, shafts, the lobby and the crown belong to nobody, but hide units behind.
const common = [
    box3(-5.4, -2.69, -14.22, -4.47, 0, roof),
    box3(-5.4, 5.46, -4.5, 4.55, 0, roof),
    box3(-15.38, 15.4, -13.45, 5.26, roof, 56.2),
    box3(-4.36, 15.4, 5.26, 14.27, roof, 56.2),
    ...units.map((u) => box3(u.x0, u.x1, u.y0, u.y1, 0, floorLevel(u.from))),
];

export function unitHighlight(renderer) {
    const scene = new T.Scene();
    const root = new T.Group();
    // Local axes become plan X, height and minus plan Y.
    root.rotation.y = Math.PI / 2 - (bearing * Math.PI) / 180;
    scene.add(root);
    const cube = new T.BoxGeometry();
    const chosen = volume(cube, 0);
    // Screen blending opens up the shaded tiles and leaves sunlit stone unclipped.
    const screen = {
        blending: T.CustomBlending, blendSrc: T.OneMinusDstColorFactor, blendDst: T.OneFactor,
        blendSrcAlpha: T.ZeroFactor, blendDstAlpha: T.OneFactor,
    };
    const lift = wash(1, T.NotEqualStencilFunc, 0, screen);
    const warm = wash(2, T.NotEqualStencilFunc, 0);
    // The tower is two boxes that meet without overlapping. After counting
    // them, 1 is the rest of the tower and 2 the chosen unit.
    const wide = volume(cube, 3), wing = volume(cube, 3);
    place(wide, [-4.8, 16.1, -14.9, 14.9, .9, 56.8]);
    place(wing, [-16, -4.8, -14.9, 5.9, .9, 56.8]);
    const dim = wash(4, T.EqualStencilFunc, 1);
    const marked = frame(5, [[0x3a2408, 4.5, .5], [0xffd98a, 2.2, 1]]);
    const hovered = frame(7, [[0x14241f, 3.6, .4], [0xffffff, 1.6, .95]]);
    const washes = new T.Group();
    washes.add(chosen, lift, warm, wide, wing, dim);
    root.add(washes, marked.group, hovered.group);

    let hover = null;
    const state = { id: null, floor: 1, amount: 0 };
    const ray = new T.Raycaster();
    const inverse = new T.Matrix4();
    const local = new T.Ray();
    const point = new T.Vector3();

    return {
        // `floor` may be fractional while the marker slides between storeys.
        show(id, floor, amount) {
            Object.assign(state, { id, floor, amount });
        },
        clear() {
            state.id = null;
            hover = null;
        },
        hover(next) {
            const same = hover?.id === next?.id && hover?.floor === next?.floor;
            hover = next;
            return !same;
        },
        pick(x, y, camera) {
            ray.setFromCamera({ x, y }, camera);
            root.updateMatrixWorld();
            local.copy(ray.ray).applyMatrix4(inverse.copy(root.matrixWorld).invert());
            let near = Infinity, found = null;
            for (const box of common) {
                if (local.intersectBox(box, point)) near = Math.min(near, point.distanceTo(local.origin));
            }
            for (const { u, box } of stacks) {
                if (!local.intersectBox(box, point)) continue;
                const d = point.distanceTo(local.origin);
                if (d > near - .01) continue;
                near = d;
                const gaps = { x1: u.x1 - point.x, x0: point.x - u.x0, y1: u.y1 + point.z, y0: -point.z - u.y0 };
                const side = u.sides.reduce((a, b, i) => (gaps[b.key] < gaps[u.sides[a].key] ? i : a), 0);
                let floor = topFloor;
                while (floor > u.from && point.y < floorLevel(floor)) floor--;
                found = { id: u.id, floor, side };
            }
            return found && exists(found.id, found.floor) ? found : null;
        },
        render(camera, night) {
            const on = Boolean(state.id) && state.amount > .001;
            if (!on && !hover) return;
            washes.visible = on;
            if (on) {
                const u = units.find((item) => item.id === state.id), a = state.amount;
                const out = (key) => (u.sides.some((s) => s.key === key) ? .3 : 0);
                // Stop short of the slab faces so no wall coincides with the box.
                place(chosen, [
                    u.x0 - out('x0'), u.x1 + out('x1'), u.y0 - out('y0'), u.y1 + out('y1'),
                    floorLevel(state.floor) - .065, floorLevel(state.floor + 1) - .065,
                ]);
                const glow = (.17 + night * .03) * a;
                lift.material.uniforms.tint.value.set(glow, glow * .78, glow * .5, 0);
                warm.material.uniforms.tint.value.set(1, .8, .5, .1 * a);
                dim.material.uniforms.tint.value.set(.07, .1, .14, .34 * a);
            }
            marked.set(on ? state.id : null, state.floor, state.amount);
            const same = hover && on && hover.id === state.id && hover.floor === state.floor;
            hovered.set(hover && !same ? hover.id : null, hover?.floor ?? 1, 1);
            renderer.getDrawingBufferSize(marked.view.value).divideScalar(renderer.getPixelRatio());
            hovered.view.value.copy(marked.view.value);
            renderer.autoClear = false;
            renderer.render(scene, camera);
            renderer.autoClear = true;
        },
    };
}
