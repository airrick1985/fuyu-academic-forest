/* js/fireflies.js */
(() => {
    const canvas = document.createElement('canvas');
    const firefliesCanvasContainer = document.querySelector('.fireflies-canvas');
    if (!firefliesCanvasContainer) return;

    firefliesCanvasContainer.appendChild(canvas);
    const ctx = canvas.getContext('2d');

    let width, height;
    let fireflies = [];
    const maxFireflies = 80;

    function resize() {
        width = canvas.width = window.innerWidth;
        height = canvas.height = window.innerHeight;
    }

    window.addEventListener('resize', resize);
    resize();

    // 指尖（或滑鼠）附近的螢火蟲會被吸引過來繞圈；停止移動約 2.5 秒後散開
    const pointer = { x: 0, y: 0, at: 0 };
    const ATTRACT_RADIUS = 300;
    function onPointer(e) {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
        pointer.at = performance.now();
    }
    window.addEventListener('pointermove', onPointer, { passive: true });
    window.addEventListener('pointerdown', onPointer, { passive: true });

    class Firefly {
        constructor() {
            this.reset();
            this.y = Math.random() * height; // initial random spread
        }

        reset() {
            this.x = Math.random() * width;
            this.y = height + Math.random() * 100;
            this.size = Math.random() * 6 + 2; // 2px - 8px
            this.speedX = (Math.random() - 0.5) * 0.5;
            this.pullX = 0;
            this.pullY = 0;
            this.speedY = Math.random() * -0.6 - 0.2;
            this.opacity = Math.random() * 0.5 + 0.2;
            this.fadeSpeed = (Math.random() * 0.02) + 0.005;
            this.fadeDir = Math.random() > 0.5 ? 1 : -1;

            const colors = ['#FFD700', '#F5E6A8', '#A8E6A0']; // Gold, Soft Gold, Pale Green
            this.color = colors[Math.floor(Math.random() * colors.length)];
        }

        update(attracting) {
            if (attracting) {
                const dx = pointer.x - this.x;
                const dy = pointer.y - this.y;
                const dist = Math.hypot(dx, dy);
                if (dist < ATTRACT_RADIUS && dist > 1) {
                    const force = (1 - dist / ATTRACT_RADIUS) * 0.07;
                    // 朝指尖靠近，再加一點切線方向的力，形成環繞
                    this.pullX += (dx / dist) * force - (dy / dist) * force * 0.7;
                    this.pullY += (dy / dist) * force + (dx / dist) * force * 0.7;
                    this.opacity = Math.min(1, this.opacity + 0.03);
                }
            }
            this.pullX *= 0.96;
            this.pullY *= 0.96;
            this.x += this.speedX + this.pullX;
            this.y += this.speedY + this.pullY;

            this.opacity += this.fadeSpeed * this.fadeDir;
            if (this.opacity >= 1) {
                this.opacity = 1;
                this.fadeDir = -1;
            } else if (this.opacity <= 0.2) {
                this.opacity = 0.2;
                this.fadeDir = 1;
            }

            if (this.y < -50 || this.x < -50 || this.x > width + 50) {
                this.reset();
            }
        }

        draw() {
            ctx.beginPath();
            ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
            ctx.fillStyle = this.color;
            ctx.globalAlpha = this.opacity;
            ctx.shadowBlur = this.size * 3;
            ctx.shadowColor = this.color;
            ctx.fill();
            ctx.globalAlpha = 1; // reset alpha
            ctx.shadowBlur = 0; // reset shadow
        }
    }

    for (let i = 0; i < maxFireflies; i++) {
        fireflies.push(new Firefly());
    }

    function animate() {
        // SPA 換頁後首頁被換掉：停止這一輪動畫並解除監聽，避免每回首頁就多跑一份
        if (!canvas.isConnected) {
            window.removeEventListener('resize', resize);
            window.removeEventListener('pointermove', onPointer);
            window.removeEventListener('pointerdown', onPointer);
            return;
        }

        ctx.clearRect(0, 0, width, height);

        const attracting = performance.now() - pointer.at < 2500;
        for (let firefly of fireflies) {
            firefly.update(attracting);
            firefly.draw();
        }

        requestAnimationFrame(animate);
    }

    animate();
})();
