(() => {
    // 沿用富宇首馥表板 0101「經典業績」的圖號及順序，首張為外觀。
    const projects = [
        { name: '大宅天景', photos: [[60, '建築外觀'], [71, '夜間外觀'], [77, '入口立面'], [82, '迎賓大廳']] },
        { name: '大宅天第', photos: [[87, '建築外觀'], [93, '建築立面'], [97, '入口雨庇'], [101, '迎賓大廳']] },
        { name: '富宇權峰', photos: [[105, '建築外觀'], [110, '夜間外觀'], [114, '街角夜景'], [118, '迎賓大廳']] },
        { name: '富宇敦峰', photos: [[122, '建築外觀'], [127, '門廳'], [131, '迎賓大廳'], [135, '交誼空間']] },
        { name: '富宇悅峰', photos: [[139, '建築外觀'], [144, '夜間外觀'], [148, '門廳'], [152, '會客空間']] },
        { name: '富宇御琚', photos: [[156, '建築外觀'], [161, '庭園景觀'], [165, '迎賓大廳'], [169, '會客空間']] },
        { name: '富宇淳瀞', photos: [[173, '建築外觀'], [178, '接待櫃檯'], [182, '會客空間']] },
        { name: '富宇上城', photos: [[186, '建築外觀'], [191, '中庭景觀'], [195, '迎賓大廳'], [199, '交誼空間']] },
        { name: '富宇天匯', photos: [[203, '建築外觀'], [208, '夜間外觀'], [212, '迎賓大廳'], [216, '交誼空間']] },
        { name: '富宇擎天', photos: [[220, '建築外觀'], [225, '入口景觀'], [229, '迎賓大廳'], [233, '交誼空間']] },
        { name: '富宇哈佛苑', photos: [[237, '建築外觀'], [242, '迎賓大廳'], [246, '閱讀空間'], [250, '兒童遊戲室']] },
        { name: '富宇富春居', photos: [[254, '建築外觀'], [259, '迎賓大廳'], [263, '交誼空間'], [267, '露臺夜景']] }
    ];

    const grid = document.querySelector('.classics-grid');
    const cardTemplate = document.querySelector('#classic-card');
    const viewer = document.querySelector('.project-viewer');
    const stage = viewer.querySelector('.viewer-stage');
    const shade = viewer.querySelector('.viewer-shade');
    const controls = viewer.querySelectorAll('.viewer-header, .viewer-prev, .viewer-next, .viewer-thumbs');
    const thumbs = viewer.querySelector('.viewer-thumbs');
    const caption = viewer.querySelector('.viewer-caption');
    const count = viewer.querySelector('.viewer-count');
    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const imageUrl = id => new URL('assets/images/classics/b' + id + '.webp', document.baseURI).href;
    const pad = n => String(n).padStart(2, '0');

    let opener;
    let selected = 0;
    let closing = false;
    let motion = [];

    for (const project of projects) {
        const card = cardTemplate.content.firstElementChild.cloneNode(true);
        card.querySelector('img').src = imageUrl(project.photos[0][0] + '-cover');
        card.querySelector('.classic-name').textContent = project.name;
        card.querySelector('.classic-count').append(project.photos.length);
        card.setAttribute('aria-label', `瀏覽${project.name}相簿，共 ${project.photos.length} 張`);
        card.addEventListener('click', () => openProject(card, project));
        grid.append(card);
    }

    const featuredPhotos = {
        senzhishu: [
            ['01', '迎賓大廳'], ['02', '咖啡廳'], ['03', '會議交誼廳'],
            ['04', '羽球館'], ['05', '健身房'], ['09', 'B2F 第二門廳'],
            ['0a', '景觀大門'], ['0b', '遊戲景觀區']
        ],
        shoufu: [
            ['261308428', '街角外觀'], ['261308422', '入口景觀'],
            ['261660696', '迎賓大廳・正面'], ['261660694', '迎賓大廳・側面'],
            ['261308430', '會議交誼空間'], ['261308427', '宴會空間'],
            ['261308425', '瑜珈教室'], ['261308435', '健身房'],
            ['261308426', '影音室'], ['261308433', '棋藝室'], ['261308429', '景觀庭園']
        ],
        tianjun: [
            ['01', '大廳・視角一'], ['02', '大廳・視角二'], ['03', '樓梯'],
            ['04', 'Gallery Sofa'], ['05', 'Cafe Bar'], ['06', '多功能室'],
            ['07', '健身房'], ['08', '空中茶屋'], ['09', 'Sky Bar'], ['10-02', '第二門廳・視角一'],
            ['10-03', '第二門廳・視角二'], ['a', '中庭景觀'], ['b', '大門入口'], ['c', 'BBQ 區']
        ]
    };

    for (const card of document.querySelectorAll('.featured-project')) {
        const album = card.dataset.album;
        const cover = card.querySelector('img');
        const project = {
            name: cover.alt,
            photos: [
                [cover.src, '建築外觀'],
                ...featuredPhotos[album].map(([file, label]) => [
                    new URL('assets/images/' + album + '/' + file + '.webp', document.baseURI).href,
                    label
                ])
            ]
        };
        card.addEventListener('click', () => openProject(card, project, url => url));
    }

    function openProject(card, project, photoUrl = imageUrl) {
        opener = card;
        const cover = card.querySelector('img');
        viewer.querySelector('#viewer-title').textContent = project.name;
        caption.textContent = count.textContent = '';
        project.photos.forEach(([id, label], i) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.setAttribute('aria-label', `第 ${i + 1} 張，${label}`);
            button.addEventListener('click', () => selectPhoto(i));

            const thumb = new Image();
            thumb.alt = '';
            thumb.src = photoUrl(id);
            button.append(thumb);
            thumbs.append(button);

            const photo = new Image();
            photo.alt = project.name + ' ' + label;
            photo.draggable = false;
            photo.setAttribute('aria-hidden', 'true');
            photo.dataset.caption = label;
            if (i === 0 && cover.naturalWidth) {
                // 先用已顯示的封面做轉場，原圖就緒後在同一位置換上。
                photo.src = cover.src;
                photo.style.setProperty('--ratio', cover.naturalWidth / cover.naturalHeight);
                photo.classList.add('is-current');
                thumb.onload = () => { photo.src = thumb.src; };
            } else {
                photo.src = thumb.src;
            }
            stage.append(photo);
        });

        viewer.showModal();
        selectPhoto(0);
        motion = animateViewer(true);
    }

    async function selectPhoto(index) {
        if (closing) return;
        const total = stage.children.length;
        selected = (index + total) % total;
        const next = stage.children[selected];
        try {
            if (!next.classList.contains('is-current')) await next.decode();
        } catch {
            if (stage.children[selected] === next) caption.textContent = '圖片載入失敗';
            return;
        }
        // 快速連按、關閉或切換建案後，忽略較晚才解碼完成的舊圖。
        if (closing || stage.children[selected] !== next) return;

        if (next.naturalWidth) next.style.setProperty('--ratio', next.naturalWidth / next.naturalHeight);
        const current = stage.querySelector('.is-current');
        current?.classList.remove('is-current');
        current?.setAttribute('aria-hidden', 'true');
        next.removeAttribute('aria-hidden');
        next.classList.add('is-current');
        thumbs.querySelector('[aria-current]')?.removeAttribute('aria-current');
        thumbs.children[selected].setAttribute('aria-current', 'true');
        if (thumbs.scrollWidth > thumbs.clientWidth) {
            const target = thumbs.children[selected];
            thumbs.scrollTo({
                left: target.offsetLeft - thumbs.clientWidth / 2 + target.offsetWidth / 2,
                behavior: reducedMotion.matches ? 'instant' : 'smooth'
            });
        }
        caption.textContent = next.dataset.caption;
        count.textContent = `${pad(selected + 1)} / ${pad(total)}`;
    }

    // 由封面的位置與裁切範圍放大到完整照片，收合時重新量測，適應橫直圖與視窗變化。
    function animateViewer(entering) {
        if (reducedMotion.matches) return [];
        const photo = stage.querySelector('.is-current');
        const rect = opener.getBoundingClientRect();
        const box = stage.getBoundingClientRect();
        const scale = photo?.offsetWidth && photo.offsetHeight
            ? Math.max(rect.width / photo.offsetWidth, rect.height / photo.offsetHeight) : 1;
        const crop = getComputedStyle(opener.querySelector('img')).objectPosition.split(' ')[1];
        const shiftY = photo ? (photo.offsetHeight * scale - rect.height) * (.5 - parseFloat(crop) / 100) : 0;
        const x = rect.left + rect.width / 2 - box.left - box.width / 2;
        const y = rect.top + rect.height / 2 - box.top - box.height / 2 + shiftY;
        const insetX = (box.width - rect.width / scale) / 2;
        const insetY = (box.height - rect.height / scale) / 2;
        const timing = { duration: entering ? 540 : 420, direction: entering ? 'normal' : 'reverse' };

        // 讓相片本身保持清晰，背景先變暗，操作按鈕再淡入。
        return [
            stage.animate([
                { transform: `translate(${x}px, ${y}px) scale(${scale})`,
                  clipPath: `inset(${insetY - shiftY / scale}px ${insetX}px ${insetY + shiftY / scale}px round ${12 / scale}px)`,
                  opacity: entering ? 1 : 0 },
                { opacity: 1, offset: .32 },
                { transform: 'none', clipPath: 'inset(0px round 0px)', opacity: 1 }
            ], { ...timing, easing: 'cubic-bezier(.35,.08,.16,1)' }),
            shade.animate([{ opacity: 0 }, { opacity: 1, offset: .8 }, { opacity: 1 }],
                { ...timing, easing: 'ease-out' }),
            ...Array.from(controls, el => el.animate([
                { opacity: 0 }, { opacity: 0, offset: .42 }, { opacity: 1 }
            ], timing))
        ];
    }

    async function closeViewer() {
        if (closing || !viewer.open) return;
        closing = true;
        if (motion.some(animation => animation.playState === 'running')) {
            motion.forEach(animation => animation.reverse());
        } else {
            motion = animateViewer(false);
        }
        await Promise.allSettled(motion.map(animation => animation.finished));
        viewer.close();
        opener.focus({ preventScroll: true });
        stage.replaceChildren();
        thumbs.replaceChildren();
        motion = [];
        closing = false;
    }

    viewer.querySelector('.viewer-close').addEventListener('click', closeViewer);
    viewer.querySelector('.viewer-prev').addEventListener('click', () => selectPhoto(selected - 1));
    viewer.querySelector('.viewer-next').addEventListener('click', () => selectPhoto(selected + 1));
    viewer.addEventListener('click', event => {
        if (event.target === viewer || event.target === shade) closeViewer();
    });
    viewer.addEventListener('cancel', event => {
        event.preventDefault();
        closeViewer();
    });
    viewer.addEventListener('keydown', event => {
        if (!['Escape', 'ArrowLeft', 'ArrowRight'].includes(event.key)) return;
        event.preventDefault();
        event.stopPropagation();
        if (event.key === 'Escape') closeViewer();
        else selectPhoto(selected + (event.key === 'ArrowRight' ? 1 : -1));
    });

    let start;
    stage.addEventListener('pointerdown', event => {
        if (event.isPrimary && event.button === 0) {
            start = event;
            stage.setPointerCapture(event.pointerId);
        }
    });
    stage.addEventListener('pointerup', event => {
        if (event.pointerId !== start?.pointerId) return;
        const dx = event.clientX - start.clientX;
        const dy = event.clientY - start.clientY;
        if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) {
            selectPhoto(selected + (dx < 0 ? 1 : -1));
        } else if (start.target === stage && Math.hypot(dx, dy) < 8) {
            closeViewer();
        }
        start = null;
    });
    stage.addEventListener('pointercancel', () => { start = null; });
})();
