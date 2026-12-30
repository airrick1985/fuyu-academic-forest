import { bearing, floorLevel } from './units.js';
import { homes } from './rooms.js';

// Where the camera stands over a home of the open floor.
// The same file is used for 富宇學森 and 富宇樂慕.
const { max, min, sin, cos, PI } = Math;
const outlineOf = (id, floor) => homes[id].outlines[floor] ?? homes[id].outlines[0];
export const edgeOf = (id, floor) => outlineOf(id, floor).ring;
export const terracesOf = (id, floor) => outlineOf(id, floor).terraces ?? [];

const half = (29 / 2) * (PI / 180);
const drawing = { az: bearing + 90, el: 89.99 }, model = { az: bearing + 90 - 28, el: 50 };
// From straight above, turned like the furniture plans, or at an angle. `dist`
// is for a home that fills the height of the picture, `wide` its width for that.
export function homePose(id, floor, view, { az, el } = view === 'plan' ? drawing : model) {
    const points = edgeOf(id, floor);
    const xs = points.map(([x]) => x), ys = points.map(([, y]) => y);
    const [x0, x1, y0, y1] = [min(...xs), max(...xs), min(...ys), max(...ys)];
    const cz = view === 'plan' ? .9 : .6;
    const r = ((az - bearing) * PI) / 180, e = (el * PI) / 180;
    const toward = [cos(r) * cos(e), -sin(r) * cos(e), sin(e)];
    const across = [sin(r), cos(r)]; // To the right in the picture
    const upward = [-cos(r) * sin(e), sin(r) * sin(e), cos(e)];
    let [left, right, low, high, near] = [Infinity, -Infinity, Infinity, -Infinity, 0];
    const mid = [(x0 + x1) / 2, (y0 + y1) / 2];
    for (const [x, y] of points) for (const z of view === 'plan' ? [cz] : [0, 1.7]) {
        const p = [x - mid[0], y - mid[1], z - cz];
        const h = p[0] * across[0] + p[1] * across[1], v = p[0] * upward[0] + p[1] * upward[1] + p[2] * upward[2];
        [left, right, low, high] = [min(left, h), max(right, h), min(low, v), max(high, v)];
        near = max(near, p[0] * toward[0] + p[1] * toward[1] + p[2] * toward[2]);
    }
    // Room round the drawing for the lines of its measures, and round the model for its near edge, which looks
    // larger. The figures of the measures keep their size on the screen, so `pad` is in pixels.
    const rows = (side) => max(0, ...homes[id].widths.map(([at, , , row]) => (at === side ? row + 1 : 0)));
    const pad = ['left', 'right', 'up', 'down'].map((side, i) => 10 + rows(side) * (i < 2 ? 72 : 32));
    if (view === 'plan') [left, right, low, high] = [left - .45, right + .45, low - .45, high + .45];
    else [left, right, low, high] = [left - .4, right + .4, low - .45, high + .25];
    const wide = right - left, tall = high - low;
    const shift = (left + right) / 2, rise = (low + high) / 2 / sin(e) ** 2;
    return {
        x: mid[0] + across[0] * shift + upward[0] * rise, y: mid[1] + across[1] * shift + upward[1] * rise, cy: floorLevel(floor) + cz,
        az, el, dist: tall / 2 / Math.tan(half) + near * .5, wide: wide / tall, pad,
    };
}
// The drawing is seen through a very long lens from far away, so that walls
// stand upright in it. `flat` runs from the usual lens, 0, to that one, 1.
export function longLens(flat) {
    const by = 11 ** flat;
    return { by, fov: (2 * Math.atan(Math.tan(half) / by) * 180) / PI };
}
