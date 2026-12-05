(() => {
    const journey = document.querySelector('.journey');
    const q = selector => journey.querySelector(selector);
    const svg = q('.pipeline');
    const mainPaths = [...svg.querySelectorAll('[data-pipe]')];
    const branchPaths = [...svg.querySelectorAll('[data-branch]')];
    const pulse = q('.pipe-pulse');
    const sheen = q('.sheen-band');
    const motion = document.getElementById('motion');

    const probe = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    probe.setAttribute('visibility', 'hidden');
    svg.appendChild(probe);

    const SPEED = 280;      // 水流脈衝速度 px/s
    const SUPPLY = 2600;    // 屋頂往下供應各戶的時間 ms
    const REST = 900;
    const DRAW = 1500;      // 首次進場時管線描繪時間 ms
    const RADIUS = 14;

    let paused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let firstRun = true;
    let anims = [];
    setTimeout(() => { firstRun = false; }, DRAW);

    // 以 offset 計算位置（不受卡片進場位移動畫影響），座標相對於 .journey
    function box(el) {
        let x = 0, y = 0;
        for (let node = el; node && node !== journey; node = node.offsetParent) {
            x += node.offsetLeft; y += node.offsetTop;
        }
        const w = el.offsetWidth, h = el.offsetHeight;
        return { l: x, t: y, r: x + w, b: y + h, w, h, cx: x + w / 2, cy: y + h / 2 };
    }

    // 折線轉圓角路徑
    function rounded(pts, radius) {
        let d = `M${pts[0].x} ${pts[0].y}`;
        for (let i = 1; i < pts.length - 1; i++) {
            const [a, p, c] = [pts[i - 1], pts[i], pts[i + 1]];
            const l1 = Math.hypot(p.x - a.x, p.y - a.y), l2 = Math.hypot(c.x - p.x, c.y - p.y);
            if (!l1 || !l2) continue;
            const r = Math.min(radius, l1 / 2, l2 / 2);
            const s = { x: p.x - (p.x - a.x) / l1 * r, y: p.y - (p.y - a.y) / l1 * r };
            const e = { x: p.x + (c.x - p.x) / l2 * r, y: p.y + (c.y - p.y) / l2 * r };
            d += ` L${s.x} ${s.y} Q${p.x} ${p.y} ${e.x} ${e.y}`;
        }
        const last = pts[pts.length - 1];
        return d + ` L${last.x} ${last.y}`;
    }

    function measure(d) {
        probe.setAttribute('d', d);
        return probe.getTotalLength();
    }

    function layout() {
        anims.forEach(a => a.cancel());
        anims = [];

        const src = box(q('.source-dot'));
        const filter = box(q('#stage-filter'));
        const soft = box(q('#stage-soft'));
        const cistern = box(q('.cistern'));
        const tank = box(q('.roof-tank'));
        const building = box(q('.building'));
        if (!filter.w || !building.w) return;

        const lane = src.cx;
        const riser = tank.cx;
        const underground = cistern.t + cistern.h * 0.42;
        const pts = [
            { x: lane, y: src.cy },
            { x: lane, y: filter.cy },
            { x: filter.l, y: filter.cy },          // 2 進入 ①
            { x: filter.cx, y: filter.cy },
            { x: filter.cx, y: soft.t },            // 4 進入 ②
            { x: filter.cx, y: soft.cy },
            { x: lane, y: soft.cy },
            { x: lane, y: underground },
            { x: cistern.l, y: underground },       // 8 進入蓄水池
            { x: riser, y: underground },
            { x: riser, y: tank.b - 4 }             // 10 屋頂水塔
        ];
        const d = rounded(pts, RADIUS);
        mainPaths.forEach(p => p.setAttribute('d', d));
        const branch = `M${tank.r - 4} ${tank.cy + 3} H${building.l + 10}`;
        branchPaths.forEach(p => p.setAttribute('d', branch));

        const total = measure(d);
        const reach = i => measure(rounded(pts.slice(0, i + 1), RADIUS));
        const travel = Math.max(3500, total / SPEED * 1000);
        const T = travel + SUPPLY + REST;
        const at = len => len / total * travel;
        const k = ms => Math.min(1, Math.max(0, ms / T));
        const intro = firstRun && !paused;
        const timing = { duration: T, iterations: Infinity, delay: intro ? DRAW : 0 };

        // 管線描繪進場
        if (intro) {
            mainPaths.slice(0, 2).forEach(p => anims.push(p.animate([
                { strokeDasharray: `${total} ${total}`, strokeDashoffset: total },
                { strokeDasharray: `${total} ${total}`, strokeDashoffset: 0 }
            ], { duration: DRAW, easing: 'cubic-bezier(.45, 0, .2, 1)' })));
            anims.push(mainPaths[2].animate([{ opacity: 0 }, { opacity: 1 }],
                { duration: 500, delay: DRAW * 0.8, fill: 'backwards' }));
            branchPaths.forEach(p => anims.push(p.animate([{ opacity: 0 }, { opacity: 1 }],
                { duration: 400, delay: DRAW, fill: 'backwards' })));
        }

        // 一道水流脈衝沿管線前進
        const P = 90;
        pulse.setAttribute('stroke-dasharray', `${P} ${total + P}`);
        anims.push(pulse.animate([
            { strokeDashoffset: P, opacity: 1, offset: 0 },
            { strokeDashoffset: -total, opacity: 1, offset: k(travel) },
            { strokeDashoffset: -total, opacity: 1, offset: 1 }
        ], timing));

        // 脈衝經過時各站亮起
        const glow = (el, ms, hold = 1500) => anims.push(el.animate([
            { opacity: 0, offset: 0 },
            { opacity: 0, offset: k(ms) },
            { opacity: 1, offset: k(ms + 260) },
            { opacity: 0, offset: k(ms + hold) },
            { opacity: 0, offset: 1 }
        ], timing));
        glow(q('.source-dot .glow'), 0, 900);
        glow(q('#stage-filter > .glow'), at(reach(2)), 1800);
        glow(q('#stage-soft > .glow'), at(reach(4)), 1800);
        glow(q('.cistern .glow'), at(reach(8)), 1600);
        glow(q('.roof-tank .glow'), travel - 150, 1700);

        // 屋頂往下供應：水光沿建物往下掃
        anims.push(sheen.animate([
            { transform: 'translateY(-100%)', opacity: 0, offset: 0 },
            { transform: 'translateY(-100%)', opacity: 0, offset: k(travel) },
            { transform: 'translateY(-100%)', opacity: 1, offset: k(travel + 1), easing: 'cubic-bezier(.4, 0, .6, 1)' },
            { transform: 'translateY(263%)', opacity: 1, offset: k(travel + SUPPLY) },
            { transform: 'translateY(263%)', opacity: 0, offset: k(travel + SUPPLY + 1) },
            { transform: 'translateY(263%)', opacity: 0, offset: 1 }
        ], timing));

        if (paused) anims.forEach(a => a.pause());
    }

    function updateMotion() {
        journey.classList.toggle('paused', paused);
        motion.classList.toggle('paused', paused);
        motion.setAttribute('aria-pressed', String(paused));
        motion.querySelector('.motion-text').textContent = paused ? '播放水流動畫' : '暫停水流動畫';
        document.getAnimations()
            .filter(a => a.animationName !== 'rise')
            .forEach(a => (paused ? a.pause() : a.play()));
    }

    motion.addEventListener('click', () => { paused = !paused; updateMotion(); });

    let frame = 0;
    const schedule = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(layout); };
    new ResizeObserver(schedule).observe(journey);
    new ResizeObserver(schedule).observe(q('.stations'));
    if (document.fonts) document.fonts.ready.then(schedule);

    updateMotion();
})();
