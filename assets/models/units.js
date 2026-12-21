// Unit positions in plan metres from the tower centre: X runs south-east,
// Y runs north-east. Party walls meet the facade at the centre of a column.
// Floor outlines for the small plan are pixels of 4-14F.webp at 1500 wide.
export const bearing = 122.68;
export const topFloor = 14;
export const firstFloor = 1;
// Floor levels in the GLB, 1F to 14F and the roof. Storeys are not all equal.
const levels = [1, 5.2, 8.4, 11.6, 14.8, 18, 21.2, 24.4, 27.6, 30.8, 34, 37.3, 40.6, 43.9, 47.2];
export const roof = levels.at(-1);
// Fractional floors are used while the marker slides between storeys.
export function floorLevel(floor) {
    const i = Math.min(levels.length - 2, Math.max(0, Math.floor(floor) - 1));
    return levels[i] + (levels[i + 1] - levels[i]) * (floor - 1 - i);
}
export const storey = (floor) => floorLevel(floor + 1) - floorLevel(floor);

// Outer walls by the plane they sit on.
const walls = {
    x1: { name: '東南側', heading: bearing },
    y1: { name: '東北側', heading: bearing - 90 },
    x0: { name: '西北側', heading: bearing + 180 },
    y0: { name: '西南側', heading: bearing + 90 },
};
// `from` is the lowest floor. The first side faces the living room. Corner
// units are viewed from slightly round the corner, so `turn` points that way.
const unit = (id, from, [x0, x1, y0, y1], sides, label, outline) => ({
    id, from, x0, x1, y0, y1, label, outline,
    sides: sides.map(([key, turn]) => ({
        key,
        name: walls[key].name,
        az: walls[key].heading + turn,
        ends: {
            x1: [[x1, y0], [x1, y1]],
            y1: [[x1, y1], [x0, y1]],
            x0: [[x0, y1], [x0, y0]],
            y0: [[x0, y0], [x1, y0]],
        }[key],
    })),
});
export const units = [
    unit('A1', 3, [-4.36, 5.46, 4.55, 14.27], [['y1', -22], ['x0', 22]], [800, 200],
        '662,110 836,110 836,87 900,87 900,110 913,110 913,336 900,336 900,363 729,363 729,294 662,294'),
    unit('A2', 3, [5.46, 15.36, 4.55, 14.27], [['y1', 22], ['x1', -22]], [1040, 200],
        '917,110 930,110 930,87 992,87 992,110 1167,110 1167,294 1100,294 1100,360 963,360 963,363 930,363 930,336 917,336'),
    unit('A3', 3, [5.46, 15.5, -4.2, 4.55], [['x1', 10]], [1020, 486],
        '966,365 1136,365 1136,515 1083,515 1083,607 914,607 914,434 966,434'),
    unit('A5', 2, [5.46, 15.42, -13.45, -4.2], [['y0', -22], ['x1', 22]], [1030, 750],
        '914,631 950,631 950,612 1076,612 1076,678 1157,678 1157,752 1192,752 1192,841 914,841'),
    unit('A6', 2, [-2.69, 5.46, -13.45, -4.5], [['y0', -10]], [795, 716],
        '668,628 844,628 844,683 911,683 911,841 757,841 757,787 668,787'),
    unit('A7', 2, [-15.38, -5.4, -14.22, -4.47], [['x0', -22], ['y0', 22]], [460, 730],
        '349,618 604,618 604,662 600,662 600,800 533,800 533,868 349,868 349,693 326,693 326,630 349,630'),
    unit('A8', 1, [-15.38, -5.4, -4.47, 5.26], [['x0', 22], ['y1', -22]], [460, 500],
        '349,364 533,364 533,431 600,431 600,570 604,570 604,614 349,614 349,602 326,602 326,539 349,539'),
];
export const plate = '636,82 1197,82 1197,872 681,872 681,895 321,895 321,337 636,337';

// The lobby and the driveway take the place of the units below `from`.
export const exists = (id, floor) =>
    units.some((u) => u.id === id && floor >= u.from) && floor <= topFloor;

// Where the orbit camera settles. `dist` is for a full unobstructed screen.
export function unitPose(id, floor, side = 0) {
    const u = units.find((item) => item.id === id);
    const { ends: [a, b], az } = u.sides[side];
    return {
        x: (a[0] + b[0]) / 2,
        y: (a[1] + b[1]) / 2,
        cy: floorLevel(floor) + storey(floor) / 2,
        az,
        // Look over the garden trees at the lowest floors.
        el: 5 + 11 * Math.max(0, (5 - floor) / 3),
        dist: 33,
    };
}

// Outer limits of each home on the furniture plans, balconies and terraces included.
const rooms = {
    A1: [-3.5, 5.4, 4.4, 14.2], A2: [5.5, 14.4, 4.4, 14.1], A3: [5.5, 14.9, -4.2, 4.3], A5: [5.5, 15.1, -12.3, -4.3],
    A6: [-3.1, 5.3, -12.4, -5], A7: [-15.1, -5.5, -13.5, -4.6], A8: [-15.1, -5.5, -4.4, 4.3],
};
// The open floor from above, turned like the furniture plans. `wide` is the
// width of the home for its depth, which decides how far to step back.
export function planPose(id, floor) {
    const [x0, x1, y0, y1] = rooms[id];
    return {
        x: (x0 + x1) / 2, y: (y0 + y1) / 2, cy: floorLevel(floor) + .9,
        az: bearing + 90, el: 85, dist: (y1 - y0) * 2.05 + 1.9, wide: (x1 - x0) / (y1 - y0),
    };
}

const smooth = (a, b, x) => {
    const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
    return t * t * (3 - 2 * t);
};
const direction = (az) => {
    const r = ((az - bearing) * Math.PI) / 180;
    return [Math.cos(r), -Math.sin(r)];
};
// Some close-ups look away from the tower, with the camera against the wall.
// Circle the subject to its far side first. Backing away would hit the tower.
export function detour({ x, y, cy, az, el, dist }) {
    const half = 17, inside = (v) => Math.abs(v) < half;
    if (inside(x) && inside(y)) return null;
    const [dx, dy] = direction(az);
    let enter = 0, leave = Infinity;
    for (const [p, d] of [[x, dx], [y, dy]]) {
        if (Math.abs(d) < 1e-6) {
            if (!inside(p)) return null;
            continue;
        }
        const a = (-half - p) / d, b = (half - p) / d;
        enter = Math.max(enter, Math.min(a, b));
        leave = Math.min(leave, Math.max(a, b));
    }
    if (enter >= leave) return null;
    const limit = (v) => Math.min(half, Math.max(-half, v));
    const away = bearing - (Math.atan2(y - limit(y), x - limit(x)) * 180) / Math.PI;
    return { x, y, cy, az: away, el: Math.max(el, 12), dist: Math.max(dist, 14) };
}
const shortTurn = (a, b) => ((((b - a) % 360) + 540) % 360) - 180;
function sweep(from, to, t) {
    const pose = { az: from.az + shortTurn(from.az, to.az) * t };
    for (const key of ['x', 'y', 'cy', 'el', 'dist']) pose[key] = from[key] + (to[key] - from[key]) * t;
    return pose;
}
// Orbit between two poses, taking the short way round. The orbit centre cuts
// through the tower, so back away first, then keep clear of the walls.
export function blendPose(from, to, k) {
    if (from.via) {
        const half = 0.4;
        if (k < half) return sweep(from, from.via, smooth(0, half, k));
        return blendPose(from.via, to, smooth(half, 1, k));
    }
    // A close-up starts beside the wall. Pull straight back before turning.
    const near = Math.min(1, Math.max(0, (30 - from.dist) / 12));
    const travel = k + (smooth(.2, 1, k) - k) * near;
    const mix = (key, t = travel) => from[key] + (to[key] - from[key]) * t;
    const turn = shortTurn(from.az, to.az);
    const pose = { x: mix('x'), y: mix('y'), cy: mix('cy'), el: mix('el'), az: from.az + turn * travel };
    const level = Math.cos((pose.el * Math.PI) / 180);
    const [dx, dy] = direction(pose.az);
    // Distance to leave a circle round the tower. Orbit centres beyond it are
    // taken on its rim, which keeps the result continuous as the view turns.
    const radius = 27, reach = Math.min(1, radius / Math.hypot(pose.x, pose.y));
    const along = (pose.x * dx + pose.y * dy) * reach;
    const depth = radius ** 2 - (pose.x ** 2 + pose.y ** 2) * reach ** 2;
    const clear = Math.max(0, Math.sqrt(along ** 2 + Math.max(0, depth)) - along) / level;
    const guard = smooth(0, .22, k) * (1 - smooth(.82, 1, k));
    const distance = mix('dist', k);
    pose.dist = distance + Math.max(0, clear - distance) * guard;
    return pose;
}

// Between the facade and the open floor, or across it. Level moves keep their
// height, with a small step back on the way so both homes stay in the picture.
export function blendPlan(from, to, k) {
    if (from.via) {
        const half = .36;
        return k < half ? sweep(from, from.via, smooth(0, half, k)) : sweep(from.via, to, smooth(half, 1, k));
    }
    const pose = sweep(from, to, k);
    pose.dist += Math.sin(Math.PI * k) * Math.hypot(to.x - from.x, to.y - from.y) * .3;
    return pose;
}

// Visitors can turn a close-up until the tower stands between the camera and
// its subject. No flight from there is clean, so the viewer cuts instead.
const tower = [[-15.4, 15.6, -14.3, 5.3], [-4.4, 15.6, 5.3, 14.3]]; // x0, x1, y0, y1
export function blocked(from, to) {
    for (let i = 1; i < 120; i++) {
        const p = blendPose(from, to, i / 120);
        const [dx, dy] = direction(p.az), e = (p.el * Math.PI) / 180;
        const x = p.x + dx * p.dist * Math.cos(e), y = p.y + dy * p.dist * Math.cos(e);
        if (p.cy + p.dist * Math.sin(e) > 56.2 + 0.6) continue;
        if (tower.some(([x0, x1, y0, y1]) => x > x0 - 0.6 && x < x1 + 0.6 && y > y0 - 0.6 && y < y1 + 0.6)) return true;
    }
    return false;
}
