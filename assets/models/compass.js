// The needle keeps to true north while the camera turns. The scene is laid out
// with +X east and -Z north, so the heading comes from the camera itself and
// holds in every mode, also when it looks straight down.
const R = 32;
const ring = document.querySelector('#compass');
const needle = ring.querySelector('g');
const letters = [...ring.querySelectorAll('text')];
const names = ['北', '東北', '東', '東南', '南', '西南', '西', '西北'];
let shown = null;

// Degrees clockwise from true north. The camera never rolls, so its right hand
// side is level and points a quarter turn past the heading.
export function heading({ x, y, z, w }) {
    const right = { x: 1 - 2 * (y * y + z * z), z: 2 * (x * z - w * y) };
    return ((Math.atan2(right.z, right.x) * 180) / Math.PI + 360) % 360;
}
export function turnCompass(camera) {
    const facing = heading(camera.quaternion);
    if (shown !== null && Math.abs(facing - shown) < 0.02) return;
    shown = facing;
    needle.setAttribute('transform', `rotate(${(-facing).toFixed(2)})`);
    letters.forEach((letter, i) => {
        const a = ((i * 90 - facing) * Math.PI) / 180;
        letter.setAttribute('x', (R * Math.sin(a)).toFixed(2));
        letter.setAttribute('y', (-R * Math.cos(a)).toFixed(2));
    });
    ring.setAttribute('aria-label', `指北針，畫面朝${names[Math.round(facing / 45) % 8]}`);
}
