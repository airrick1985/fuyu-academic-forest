import { floorLevel } from './units.js';
import { homes } from './rooms.js';
import { edgeOf, terracesOf } from './home-view.js';
import { sizeOf } from './sizes.js';

// Names, areas and clear widths over the chosen home of the open floor, and the
// card with its registered areas. The same file is used for 富宇學森 and 富宇樂慕.
const place = { up: [0, 1], down: [0, -1], left: [-1, 0], right: [1, 0] };
const gap = .42; // Metres from the home to the line of its measures
const make = (tag, name, text) => {
    const el = document.createElement(tag);
    if (name) el.className = name;
    if (text) el.textContent = text;
    return el;
};

// `spot` turns plan metres and a height into a place in the scene.
export function roomNotes(cam, spot) {
    const host = document.querySelector('#room-notes'), card = document.querySelector('#home-size');
    const lines = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    // A dark edge under each line, which runs over other homes and the ground outside
    for (let i = 0; i < 2; i++) lines.append(document.createElementNS('http://www.w3.org/2000/svg', 'path'));
    host.append(lines);
    let names = [], widths = [], level = 0, drawn = '';
    const project = (x, y, z) => {
        const p = spot(x, y, z).project(cam);
        return [((p.x + 1) * innerWidth) / 2, ((1 - p.y) * innerHeight) / 2];
    };
    function fill(id, floor) {
        for (const { el } of [...names, ...widths]) el.remove();
        const home = homes[id];
        level = floorLevel(floor) + .1;
        names = [...home.rooms, ...terracesOf(id, floor).map((at) => ({ name: '露臺', at }))].map(({ name, ping, at }) => {
            const el = make('div', 'room');
            el.append(make('span', '', name));
            if (ping) el.append(make('small', '', ping.toFixed(1) + ' 坪'));
            host.append(el);
            return { el, at, ping: ping ?? 0, w: 0 };
        }).sort((a, b) => b.ping - a.ping);
        const points = edgeOf(id, floor);
        const edge = {
            up: Math.max(...points.map(([, y]) => y)), down: Math.min(...points.map(([, y]) => y)),
            left: Math.min(...points.map(([x]) => x)), right: Math.max(...points.map(([x]) => x)),
        };
        widths = home.widths.map(([side, from, to, row]) => {
            const el = make('div', 'width', (to - from).toFixed(2));
            host.append(el);
            const [dx, dy] = place[side], at = edge[side] + (dx + dy) * gap;
            return { el, side, row, ends: dy ? [[from, at], [to, at]] : [[at, from], [at, to]], w: 0 };
        });
        const size = sizeOf(id, floor);
        card.replaceChildren(...(size ?? []).map(([name, value, strong]) => {
            const row = make('div', strong ? 'total' : '');
            row.append(make('dt', '', name), make('dd', '', value.toFixed(2) + ' 坪'));
            return row;
        }));
        card.hidden = !size;
        drawn = '';
    }
    return {
        fill,
        show(on) {
            host.hidden = !on;
            drawn = '';
        },
        close() {
            host.hidden = card.hidden = true;
        },
        // Sizes on the page have changed.
        rest() {
            for (const note of [...names, ...widths]) note.w = 0;
            drawn = '';
        },
        // `measured`: from straight above, with the widths along the sides. `height` of the names over the
        // floor. Between walls they belong near the top of these, or the wall in front would seem to have them.
        draw(measured, height) {
            if (host.hidden) return;
            cam.updateMatrixWorld();
            const key = [...cam.matrixWorldInverse.elements, ...cam.projectionMatrix.elements].map((v) => v.toFixed(4)) + measured + height;
            if (key === drawn) return;
            drawn = key;
            const taken = [];
            const free = (x, y, w, h) => {
                if (taken.some(([a, b, c, d]) => Math.abs(a - x) < (c + w) / 2 && Math.abs(b - y) < (d + h) / 2)) return false;
                taken.push([x, y, w, h]);
                return true;
            };
            const fit = (note, x, y, room = 2) => {
                if (!note.w) [note.w, note.h] = [note.el.offsetWidth, note.el.offsetHeight];
                const ok = free(x, y, note.w + room, note.h + room);
                note.el.style.visibility = ok ? '' : 'hidden';
                note.el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -50%)`;
                return ok;
            };
            for (const note of names) fit(note, ...project(...note.at, level + height));
            let path = '';
            for (const note of widths) {
                note.el.hidden = !measured;
                if (!measured) continue;
                const [a, b] = note.ends.map((p) => project(...p, level));
                const flat = Math.abs(b[0] - a[0]) > Math.abs(b[1] - a[1]), away = { up: -1, left: -1, down: 1, right: 1 }[note.side];
                if (!note.w) [note.w, note.h] = [note.el.offsetWidth, note.el.offsetHeight];
                // The next line out clears the figures of the first.
                for (const p of [a, b]) p[Number(flat)] += away * note.row * ((flat ? note.h : note.w) + 14);
                const [mx, my] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
                const off = away * ((flat ? note.h : note.w) / 2 + 5);
                const long = Math.hypot(b[0] - a[0], b[1] - a[1]);
                note.el.style.visibility = 'hidden';
                if (long < 26 || !fit(note, flat ? mx : mx + off, flat ? my + off : my)) continue;
                const [tx, ty] = flat ? [0, 5] : [5, 0];
                path += `M${a}L${b}M${a[0] - tx} ${a[1] - ty}l${2 * tx} ${2 * ty}M${b[0] - tx} ${b[1] - ty}l${2 * tx} ${2 * ty}`;
            }
            for (const line of lines.children) line.setAttribute('d', path);
        },
    };
}
