import { exists, firstFloor, plate, topFloor, units } from './units.js';

// The panel only keeps the choice. The viewer moves the camera and highlight.
export function unitPicker(choose, cancel, resized) {
    const $ = (id) => document.getElementById(id);
    const button = $('pick'), panel = $('pick-panel'), tag = $('pick-tag');
    const current = button.querySelector('span');
    const title = $('pick-title'), sides = $('pick-sides');
    const clears = document.querySelectorAll('[data-pick-clear]');
    let id = null, floor = 8, side = 0;

    $('pick-plan').innerHTML = `<polygon class="plate" points="${plate}"/>` + units.map((u) =>
        `<g data-unit="${u.id}" role="button" tabindex="0" aria-label="${u.id}"><polygon points="${u.outline}"/><text x="${u.label[0]}" y="${u.label[1]}">${u.id}</text></g>`,
    ).join('') + '<g class="north" transform="translate(480 215)"><path d="M0-62 20 12 0 0-20 12Z" transform="rotate(-32.68)"/><text x="-54" y="-66">北</text></g>';
    const areas = [...panel.querySelectorAll('[data-unit]')];
    const floors = $('pick-floors');
    for (let f = topFloor; f >= firstFloor; f--) {
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.floor = f;
        b.textContent = f + 'F';
        floors.append(b);
    }
    const levels = [...floors.children];

    function render() {
        const label = id ? id + ' · ' + floor + 'F' : '';
        current.textContent = label;
        title.textContent = label || '選戶';
        panel.classList.toggle('chosen', Boolean(id));
        document.body.classList.toggle('unit-chosen', Boolean(id));
        for (const b of clears) b.hidden = !id;
        for (const area of areas) {
            const missing = !exists(area.dataset.unit, floor);
            area.setAttribute('aria-pressed', String(area.dataset.unit === id));
            area.setAttribute('aria-disabled', String(missing));
        }
        for (const b of levels) {
            const f = Number(b.dataset.floor);
            b.setAttribute('aria-pressed', String(f === floor));
            b.disabled = Boolean(id) && !exists(id, f);
        }
        const faces = units.find((u) => u.id === id)?.sides ?? [];
        sides.hidden = faces.length < 2;
        sides.replaceChildren(...faces.map((face, i) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = face.name;
            b.setAttribute('aria-pressed', String(i === side));
            b.onclick = () => {
                select({ side: i });
                sides.children[i].focus({ preventScroll: true });
            };
            return b;
        }));
    }
    function select(next) {
        const unit = next.id ?? id, level = next.floor ?? floor;
        if (unit && !exists(unit, level)) return;
        const face = next.side ?? (unit === id ? side : 0);
        // Choosing a unit again brings the camera back to its starting angle.
        const moved = unit !== id || face !== side || next.id !== undefined || next.side !== undefined;
        const changed = moved || level !== floor;
        id = unit;
        floor = level;
        side = face;
        render();
        if (id && changed) choose({ id, floor, side, moved });
    }
    function show(open) {
        if (panel.hidden === !open) return;
        panel.hidden = !open;
        document.body.classList.toggle('picking', open);
        button.setAttribute('aria-expanded', String(open));
        tag.hidden = true;
        resized(open);
    }
    const areaOf = (e) => e.target.closest('[data-unit]');
    // Pressing the chosen unit on the plan again lets go of it.
    const toggle = (unit) => (unit === id ? cancel() : select({ id: unit }));
    for (const b of clears) {
        b.onclick = () => {
            cancel();
            (panel.hidden ? button : $('pick-close')).focus({ preventScroll: true });
        };
    }
    panel.addEventListener('click', (e) => {
        const area = areaOf(e);
        if (area) toggle(area.dataset.unit);
        else if (e.target.dataset.floor) select({ floor: Number(e.target.dataset.floor) });
    });
    panel.addEventListener('keydown', (e) => {
        const area = areaOf(e);
        if (!area || (e.key !== 'Enter' && e.key !== ' ')) return;
        e.preventDefault();
        toggle(area.dataset.unit);
    });
    button.onclick = () => show(panel.hidden);
    $('pick-close').onclick = () => {
        show(false);
        button.focus({ preventScroll: true });
    };
    render();

    return {
        get open() { return !panel.hidden; },
        get panel() { return panel; },
        get side() { return side; },
        select,
        close: () => show(false),
        step(by) {
            if (id) select({ floor: floor + by });
        },
        reset(keepOpen) {
            id = null;
            side = 0;
            if (!keepOpen) show(false);
            render();
        },
        point(hit, e) {
            tag.hidden = !hit;
            if (!hit) return;
            tag.textContent = hit.id + ' · ' + hit.floor + 'F';
            tag.style.transform = `translate(${Math.min(e.clientX + 16, innerWidth - 90)}px, ${Math.max(8, e.clientY - 38)}px)`;
        },
    };
}
