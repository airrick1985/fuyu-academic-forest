/* js/surprises.js — 驚喜包
 *
 * 1. 節慶換裝：首頁依日期自動換上節慶氛圍（聖誕飄雪、跨年煙火、春節天燈、中秋桂花）。
 *    農曆節日用瀏覽器內建的農曆換算，不必每年維護日期表。
 * 2. 待機展演：首頁靜止數分鐘後，自動輪播外觀與公設 3D 圖；碰一下螢幕即回到首頁。
 *    也可按首頁左下角「形象展演」手動播放。
 * 3. 成交祝賀：長按首頁中央 LOGO 約 1.2 秒，輸入貴賓稱謂後播放祝賀畫面，
 *    每位貴賓會長出一棵專屬的金色森之樹，可下載成紀念卡。稱謂不會儲存或上傳。
 *
 * 由 js/topbar.js 載入一次；SPA 換頁後 topbar.js 會呼叫 FYSurprises.refresh()。
 * 預覽：index.html?festival=xmas|newyear|spring|lantern|moon、?attract=1、?celebrate=王先生
 */
(() => {
  if (window.FYSurprises) return;

  // ===== 開關 =====
  const CONFIG = {
    seasonal: true,          // 首頁節慶換裝
    attract: true,           // 待機展演
    attractIdleMinutes: 3,   // 首頁靜止幾分鐘後開始展演
    celebrate: true          // 成交祝賀（長按首頁 LOGO）
  };

  const LOGO = 'assets/images/xuesen_logo.webp';
  const FOREST = 'assets/images/hero-forest.webp';
  const SLOGAN = '學境寓所．校園共森';

  // 展演內容：名稱與 public-3d.html、exterior-3d.html 一致
  const SLIDES = [
    { zh: '建築外觀', en: 'ARCHITECTURE', img: 'assets/images/3D-01.webp' },
    { zh: '迎賓門廳', en: 'ENTRANCE', img: 'assets/images/3D-02.webp' },
    { zh: '學森大廳', en: 'GRAND LOBBY', img: 'assets/images/3D-03.webp' },
    { zh: '雅森會客區', en: 'ELEGANT LOUNGE', img: 'assets/images/3D-04.webp' },
    { zh: '知森家教室', en: 'STUDY ROOM', img: 'assets/images/3D-05.webp' },
    { zh: '氧森健身房', en: 'FITNESS CENTER', img: 'assets/images/3D-06.webp' },
    { zh: '悅森 Lounge', en: 'JOYFUL LOUNGE', img: 'assets/images/3D-07.webp' },
    { zh: '沐森景觀庭園', en: 'LANDSCAPE GARDEN', img: 'assets/images/3D-08.webp' }
  ];

  // 各戶起始樓層（同 assets/models/units.js；本案沒有 A4）
  const UNITS = { A1: 3, A2: 3, A3: 3, A5: 2, A6: 2, A7: 2, A8: 1 };
  const TOP_FLOOR = 14;

  const state = { attract: null, celebrate: null, lastActive: Date.now() };
  const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isHome = () => !!document.querySelector('.hero');
  const busy = () => !!(state.attract || state.celebrate);
  const param = (key) => new URLSearchParams(window.location.search).get(key);
  const clamp01 = (x) => Math.min(1, Math.max(0, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const easeOut = (x) => 1 - Math.pow(1 - clamp01(x), 3);
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  // 樣式檔放在 head，SPA 換頁不會被清掉
  const cssReady = new Promise((resolve) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = 'css/surprises.css?v=1.0.0';
    link.onload = link.onerror = resolve;
    document.head.appendChild(link);
  });

  function el(tag, className, html) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (html != null) node.innerHTML = html;
    return node;
  }

  // 柔邊光點，供雪花、螢火蟲、煙火共用
  function glowSprite([r, g, b], core = 0.25) {
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const g2 = c.getContext('2d');
    const grad = g2.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, `rgba(${r},${g},${b},1)`);
    grad.addColorStop(core, `rgba(${r},${g},${b},0.8)`);
    grad.addColorStop(1, `rgba(${r},${g},${b},0)`);
    g2.fillStyle = grad;
    g2.fillRect(0, 0, 64, 64);
    return c;
  }

  // ====================================================================
  // 1. 節慶換裝
  // ====================================================================
  const STEMS = '甲乙丙丁戊己庚辛壬癸';
  const BRANCHES = '子丑寅卯辰巳午未申酉戌亥';
  const ZODIAC = '鼠牛虎兔龍蛇馬羊猴雞狗豬';

  function lunarDate(date) {
    try {
      const parts = new Intl.DateTimeFormat('en-u-ca-chinese', {
        year: 'numeric', month: 'numeric', day: 'numeric'
      }).formatToParts(date);
      const get = (type) => (parts.find((p) => p.type === type) || {}).value || '';
      const month = get('month');
      return {
        year: parseInt(get('relatedYear'), 10),
        month: parseInt(month, 10),
        day: parseInt(get('day'), 10),
        leap: /bis/.test(month)
      };
    } catch (err) {
      return null;
    }
  }

  function festivalFor(date) {
    const m = date.getMonth() + 1;
    const d = date.getDate();
    const y = date.getFullYear();

    const lunar = lunarDate(date);
    if (lunar && !lunar.leap && lunar.year) {
      // 小年夜前後到元宵
      if ((lunar.month === 12 && lunar.day >= 24) || (lunar.month === 1 && lunar.day <= 15)) {
        if (lunar.month === 1 && lunar.day >= 13) {
          return { id: 'lantern', fx: 'lanterns', en: 'Lantern Festival', zh: '元宵佳節　花好月圓' };
        }
        const ly = lunar.month === 12 ? lunar.year + 1 : lunar.year;
        const name = STEMS[(ly + 6) % 10] + BRANCHES[(ly + 8) % 12] + ZODIAC[(ly + 8) % 12] + '年';
        return { id: 'spring', fx: 'lanterns', en: 'Happy Lunar New Year', zh: `${name}　新春大吉` };
      }
      if (lunar.month === 8 && lunar.day >= 10 && lunar.day <= 16) {
        return { id: 'moon', fx: 'osmanthus', en: 'Happy Mid-Autumn', zh: '月圓人團圓　中秋愉快' };
      }
    }
    if ((m === 12 && d >= 27) || (m === 1 && d <= 3)) {
      return { id: 'newyear', fx: 'fireworks', en: 'Happy New Year', zh: `${m === 12 ? y + 1 : y}　新年快樂` };
    }
    if (m === 12 && d <= 26) {
      return { id: 'xmas', fx: 'snow', en: 'Merry Christmas', zh: '聖誕佳節　平安喜樂' };
    }
    return null;
  }

  // 預覽用：?festival=xmas 之類，挑一個會落在該節日的日期
  function previewFestival(id) {
    const samples = { xmas: [2026, 11, 20], newyear: [2026, 11, 31], spring: [2027, 1, 8], lantern: [2027, 1, 20], moon: [2027, 8, 15] };
    const s = samples[id];
    return s ? festivalFor(new Date(s[0], s[1], s[2], 12)) : null;
  }

  const EFFECTS = {
    // 聖誕：三層景深的雪
    snow() {
      const sprite = glowSprite([255, 255, 255], 0.3);
      let flakes = [];
      const make = (w, h, s, anywhere) => {
        const z = Math.random();
        return {
          x: Math.random() * w,
          y: anywhere ? Math.random() * h : -20,
          r: (2 + z * z * 9) * s,
          vy: (16 + z * 52) * s,
          vx: (-6 + Math.random() * 4) * s,
          amp: (6 + Math.random() * 16) * s,
          sw: 0.4 + Math.random() * 0.9,
          ph: Math.random() * 6.28,
          a: 0.3 + z * 0.55
        };
      };
      return {
        init(w, h, s) {
          const n = Math.round(Math.min(240, (w * h) / 14000));
          flakes = Array.from({ length: n }, () => make(w, h, s, true));
        },
        frame(ctx, w, h, s, dt, t) {
          for (let i = 0; i < flakes.length; i++) {
            const f = flakes[i];
            f.y += f.vy * dt;
            f.x += (f.vx + Math.cos(t * f.sw + f.ph) * f.amp * f.sw) * dt;
            if (f.y > h + 20 || f.x < -30 || f.x > w + 30) flakes[i] = make(w, h, s, false);
            ctx.globalAlpha = f.a;
            ctx.drawImage(sprite, f.x - f.r, f.y - f.r, f.r * 2, f.r * 2);
          }
        }
      };
    },

    // 跨年：金色煙火，落在 LOGO 上方與兩側
    fireworks() {
      const sprites = [[255, 215, 0], [245, 230, 168], [255, 244, 214], [168, 230, 160]].map((c) => glowSprite(c, 0.2));
      let sparks = [];
      let next = 0.6;
      return {
        init() {},
        frame(ctx, w, h, s, dt, t) {
          if (t >= next) {
            next = t + 1.1 + Math.random() * 1.9;
            const cx = w * (0.1 + Math.random() * 0.8);
            const cy = h * (0.12 + Math.random() * 0.22);
            const sprite = sprites[Math.floor(Math.random() * sprites.length)];
            const count = 70 + Math.floor(Math.random() * 40);
            const power = (150 + Math.random() * 130) * s;
            for (let i = 0; i < count; i++) {
              const ang = Math.random() * 6.283;
              const speed = power * (0.35 + Math.random() * 0.65);
              sparks.push({
                x: cx, y: cy, px: cx, py: cy,
                vx: Math.cos(ang) * speed, vy: Math.sin(ang) * speed,
                life: 0, max: 1.6 + Math.random() * 1.1,
                r: (1.6 + Math.random() * 2.2) * s, sprite
              });
            }
          }
          ctx.globalCompositeOperation = 'lighter';
          ctx.lineCap = 'round';
          const drag = Math.pow(0.24, dt);
          sparks = sparks.filter((p) => p.life < p.max);
          for (const p of sparks) {
            p.life += dt;
            p.px = p.x; p.py = p.y;
            p.vx *= drag; p.vy = p.vy * drag + 46 * s * dt;
            p.x += p.vx * dt; p.y += p.vy * dt;
            const k = 1 - p.life / p.max;
            ctx.globalAlpha = k * 0.9;
            ctx.drawImage(p.sprite, p.x - p.r * 2, p.y - p.r * 2, p.r * 4, p.r * 4);
            ctx.globalAlpha = k * 0.5;
            ctx.strokeStyle = '#f5e6a8';
            ctx.lineWidth = p.r * 0.6;
            ctx.beginPath();
            ctx.moveTo(p.px - p.vx * dt * 2, p.py - p.vy * dt * 2);
            ctx.lineTo(p.x, p.y);
            ctx.stroke();
          }
          ctx.globalCompositeOperation = 'source-over';
        }
      };
    },

    // 春節、元宵：緩緩升空的天燈
    lanterns() {
      const body = document.createElement('canvas');
      body.width = 120; body.height = 160;
      {
        const g = body.getContext('2d');
        const grad = g.createLinearGradient(0, 8, 0, 150);
        grad.addColorStop(0, '#f0782e');
        grad.addColorStop(0.55, '#ffab4a');
        grad.addColorStop(1, '#ffe7a8');
        g.fillStyle = grad;
        g.beginPath();
        g.moveTo(22, 26);
        g.quadraticCurveTo(60, -4, 98, 26);
        g.bezierCurveTo(112, 70, 96, 116, 84, 140);
        g.lineTo(36, 140);
        g.bezierCurveTo(24, 116, 8, 70, 22, 26);
        g.fill();
        // 竹骨與底部火光
        g.strokeStyle = 'rgba(150, 60, 10, 0.35)';
        g.lineWidth = 1.5;
        [44, 60, 76].forEach((x) => {
          g.beginPath();
          g.moveTo(60, 8);
          g.quadraticCurveTo(x + (x - 60) * 0.9, 70, x, 140);
          g.stroke();
        });
        const fire = g.createRadialGradient(60, 138, 0, 60, 138, 38);
        fire.addColorStop(0, 'rgba(255,255,235,0.95)');
        fire.addColorStop(1, 'rgba(255,240,180,0)');
        g.fillStyle = fire;
        g.fillRect(20, 96, 80, 60);
      }
      const halo = glowSprite([255, 170, 80], 0.12);
      let items = [];
      const make = (w, h, s, anywhere) => {
        const z = Math.random();
        const size = (26 + z * z * 66) * s;
        return {
          x: Math.random() * w,
          y: anywhere ? Math.random() * (h + size) : h + size,
          size, z,
          vy: (7 + z * 16) * s,
          amp: (5 + Math.random() * 12) * s,
          sw: 0.25 + Math.random() * 0.4,
          ph: Math.random() * 6.28
        };
      };
      return {
        init(w, h, s) {
          const n = Math.round(Math.min(22, Math.max(10, w / 110)));
          items = Array.from({ length: n }, () => make(w, h, s, true)).sort((a, b) => a.z - b.z);
        },
        frame(ctx, w, h, s, dt, t) {
          for (let i = 0; i < items.length; i++) {
            const L = items[i];
            L.y -= L.vy * dt;
            if (L.y < -L.size * 1.5) { items[i] = Object.assign(make(w, h, s, false), { z: L.z, size: L.size, vy: L.vy }); continue; }
            const x = L.x + Math.sin(t * L.sw + L.ph) * L.amp;
            const flicker = 0.86 + Math.sin(t * 5.1 + L.ph * 3) * 0.07 + Math.sin(t * 2.3 + L.ph) * 0.07;
            const a = (0.5 + L.z * 0.45) * flicker;
            ctx.globalCompositeOperation = 'lighter';
            ctx.globalAlpha = a * 0.55;
            ctx.drawImage(halo, x - L.size * 1.6, L.y - L.size * 1.5, L.size * 3.2, L.size * 3.2);
            ctx.globalCompositeOperation = 'source-over';
            ctx.globalAlpha = a;
            ctx.drawImage(body, x - L.size * 0.375, L.y - L.size * 0.5, L.size * 0.75, L.size);
          }
        }
      };
    },

    // 中秋：隨風飄落的桂花
    osmanthus() {
      const sprite = document.createElement('canvas');
      sprite.width = sprite.height = 48;
      {
        const g = sprite.getContext('2d');
        g.translate(24, 24);
        for (let i = 0; i < 4; i++) {
          g.rotate(Math.PI / 2);
          const grad = g.createLinearGradient(0, 0, 0, -22);
          grad.addColorStop(0, '#f2b63a');
          grad.addColorStop(1, '#ffe9a6');
          g.fillStyle = grad;
          g.beginPath();
          g.moveTo(0, 0);
          g.quadraticCurveTo(11, -11, 0, -22);
          g.quadraticCurveTo(-11, -11, 0, 0);
          g.fill();
        }
        g.fillStyle = '#c98a1e';
        g.beginPath();
        g.arc(0, 0, 3, 0, 6.283);
        g.fill();
      }
      let items = [];
      const make = (w, h, s, anywhere) => {
        const z = Math.random();
        return {
          x: Math.random() * (w + 200 * s),
          y: anywhere ? Math.random() * h : -30,
          r: (5 + z * 11) * s,
          vy: (14 + z * 30) * s,
          vx: -(8 + z * 22) * s,
          rot: Math.random() * 6.28,
          vr: (Math.random() - 0.5) * 1.6,
          amp: (8 + Math.random() * 14) * s,
          sw: 0.5 + Math.random() * 0.8,
          ph: Math.random() * 6.28,
          a: 0.45 + z * 0.5
        };
      };
      return {
        init(w, h, s) {
          const n = Math.round(Math.min(110, (w * h) / 26000));
          items = Array.from({ length: n }, () => make(w, h, s, true));
        },
        frame(ctx, w, h, s, dt, t) {
          for (let i = 0; i < items.length; i++) {
            const p = items[i];
            p.y += p.vy * dt;
            p.x += (p.vx + Math.cos(t * p.sw + p.ph) * p.amp * p.sw) * dt;
            p.rot += p.vr * dt;
            if (p.y > h + 30 || p.x < -40) { items[i] = make(w, h, s, false); continue; }
            ctx.globalAlpha = p.a;
            ctx.setTransform(Math.cos(p.rot), Math.sin(p.rot), -Math.sin(p.rot), Math.cos(p.rot), p.x, p.y);
            ctx.drawImage(sprite, -p.r, -p.r, p.r * 2, p.r * 2);
          }
          ctx.setTransform(1, 0, 0, 1, 0, 0);
        }
      };
    }
  };

  function setupSeason() {
    const hero = document.querySelector('.hero');
    if (!hero || hero.querySelector('.fy-greeting')) return;
    if (!CONFIG.seasonal || param('festival') === 'off') return;
    const fest = previewFestival(param('festival')) || (param('festival') ? null : festivalFor(new Date()));
    if (!fest) return;

    const content = hero.querySelector('.hero-content');
    if (content) {
      const greeting = el('div', 'fy-greeting');
      const en = el('span', 'fy-greeting-en');
      const zh = el('span', 'fy-greeting-zh');
      en.textContent = fest.en;
      zh.textContent = fest.zh;
      greeting.append(en, zh);
      content.appendChild(greeting);
    }
    if (reducedMotion()) return;

    const canvas = el('canvas', 'fy-season-canvas');
    const anchor = hero.querySelector('.fireflies-canvas');
    if (anchor) anchor.after(canvas); else hero.appendChild(canvas);
    const ctx = canvas.getContext('2d');
    const fx = EFFECTS[fest.fx]();
    let w = 0, h = 0, s = 1;
    const resize = () => {
      w = canvas.width = hero.clientWidth;
      h = canvas.height = hero.clientHeight;
      s = Math.max(0.6, h / 1080);
      fx.init(w, h, s);
    };
    resize();
    window.addEventListener('resize', resize);
    requestAnimationFrame(() => canvas.classList.add('on'));

    let last = performance.now();
    const t0 = last;
    const tick = (now) => {
      if (!canvas.isConnected) {   // SPA 換頁後首頁被換掉，停止繪製
        window.removeEventListener('resize', resize);
        return;
      }
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      if (!busy() && !document.hidden) {
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.globalAlpha = 1;
        ctx.clearRect(0, 0, w, h);
        fx.frame(ctx, w, h, s, dt, (now - t0) / 1000);
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  // ====================================================================
  // 2. 待機展演
  // ====================================================================
  const SLIDE_MS = 9000;
  const FADE_MS = 2200;
  const TITLE_MS = 7000;

  function preload(src) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => (img.decode ? img.decode().catch(() => {}).then(() => resolve(img)) : resolve(img));
      img.onerror = () => resolve(null);
      img.src = src;
    });
  }

  const KEN_BURNS = [
    ['scale(1.04)', 'scale(1.15)'],
    ['scale(1.13) translateX(-2.2%)', 'scale(1.13) translateX(2.2%)'],
    ['scale(1.16)', 'scale(1.05)'],
    ['scale(1.13) translateY(2%)', 'scale(1.13) translateY(-2%)']
  ];

  function startAttract() {
    if (busy() || !CONFIG.attract) return;
    const root = el('div', 'fy-attract');
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-label', '形象展演');
    root.innerHTML = `
      <div class="fy-at-slide"><img alt="" draggable="false"></div>
      <div class="fy-at-slide"><img alt="" draggable="false"></div>
      <div class="fy-at-shade"></div>
      <div class="fy-at-title">
        <img src="${LOGO}" alt="富宇學森" draggable="false">
        <div class="slogan">${SLOGAN}</div>
        <div class="place"></div>
      </div>
      <div class="fy-at-brand"><img src="${LOGO}" alt="" draggable="false"></div>
      <div class="fy-at-caption">
        <span class="fy-at-no"></span>
        <span class="fy-at-name"><span class="fy-at-zh"></span><span class="fy-at-en"></span></span>
      </div>
      <div class="fy-at-hint">輕觸螢幕　開始導覽</div>
      <div class="fy-at-progress">${SLIDES.map(() => '<span><i></i></span>').join('')}</div>`;
    const place = (window.FY_BASIC_INFO || []).find((r) => r.label === '基地位置');
    root.querySelector('.place').textContent = place ? place.value : '';
    document.body.appendChild(root);

    const layers = Array.from(root.querySelectorAll('.fy-at-slide'));
    const title = root.querySelector('.fy-at-title');
    const brand = root.querySelector('.fy-at-brand');
    const caption = root.querySelector('.fy-at-caption');
    const bars = Array.from(root.querySelectorAll('.fy-at-progress span'));
    let alive = true;
    let front = 0;
    let shot = 0;
    let wakeLock = null;
    const startedAt = Date.now();

    const show = async (src) => {
      const img = await preload(src);
      if (!alive) return;
      front = 1 - front;
      const layer = layers[front];
      const node = layer.querySelector('img');
      node.src = img ? img.src : src;
      if (!reducedMotion() && node.animate) {
        const [from, to] = KEN_BURNS[shot++ % KEN_BURNS.length];
        node.animate([{ transform: from }, { transform: to }], {
          duration: SLIDE_MS + FADE_MS * 2, easing: 'linear', fill: 'forwards'
        });
      }
      layer.classList.add('show');
      layers[1 - front].classList.remove('show');
    };

    const run = async () => {
      requestAnimationFrame(() => root.classList.add('on'));
      while (alive) {
        // 片頭
        bars.forEach((bar) => { bar.classList.remove('done'); bar.firstChild.getAnimations?.().forEach((a) => a.cancel()); });
        caption.classList.remove('show');
        brand.classList.remove('show');
        await show(FOREST);
        if (!alive) return;
        title.classList.add('show');
        await sleep(TITLE_MS);
        if (!alive) return;
        title.classList.remove('show');
        brand.classList.add('show');

        for (let i = 0; i < SLIDES.length && alive; i++) {
          const slide = SLIDES[i];
          caption.classList.remove('show');
          await show(slide.img);
          if (!alive) return;
          preload(SLIDES[(i + 1) % SLIDES.length].img);
          await sleep(700);
          if (!alive) return;
          caption.querySelector('.fy-at-no').textContent = String(i + 1).padStart(2, '0');
          caption.querySelector('.fy-at-zh').textContent = slide.zh;
          caption.querySelector('.fy-at-en').textContent = slide.en;
          caption.classList.add('show');
          const fill = bars[i].firstChild;
          if (fill.animate) {
            fill.animate([{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], {
              duration: SLIDE_MS - 700, easing: 'linear', fill: 'forwards'
            });
          }
          await sleep(SLIDE_MS - 700);
          bars[i].classList.add('done');
        }
      }
    };

    // 任何操作都結束展演；滑鼠要移動一段距離才算，避免桌面震動誤觸
    let travel = 0;
    const onMove = (e) => {
      if (Date.now() - startedAt < 1500) return;
      travel += Math.abs(e.movementX || 0) + Math.abs(e.movementY || 0);
      if (travel > 80) stop();
    };
    const onAny = (e) => {
      if (e.type === 'keydown') { e.preventDefault(); e.stopImmediatePropagation(); }
      stop();
    };
    const events = ['pointerdown', 'touchstart', 'wheel', 'keydown'];

    function stop(immediate) {
      if (!alive) return;
      alive = false;
      state.attract = null;
      state.lastActive = Date.now();
      events.forEach((evt) => window.removeEventListener(evt, onAny, true));
      window.removeEventListener('mousemove', onMove, true);
      if (wakeLock) { wakeLock.release().catch(() => {}); wakeLock = null; }
      if (immediate) { root.remove(); return; }
      root.classList.remove('on');
      setTimeout(() => root.remove(), 1200);
    }

    events.forEach((evt) => window.addEventListener(evt, onAny, { capture: true, passive: evt !== 'keydown' }));
    window.addEventListener('mousemove', onMove, true);
    // 展演期間不讓螢幕休眠
    if (navigator.wakeLock) {
      navigator.wakeLock.request('screen').then((lock) => {
        if (alive) wakeLock = lock; else lock.release().catch(() => {});
      }).catch(() => {});
    }

    state.attract = { el: root, stop };
    run();
  }

  function setupPill() {
    const hero = document.querySelector('.hero');
    if (!hero || !CONFIG.attract || hero.querySelector('.fy-attract-pill')) return;
    const pill = el('button', 'fy-attract-pill',
      '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4.5v15l12.5-7.5z"/></svg><span>形象展演</span>');
    pill.type = 'button';
    pill.title = '播放外觀與公設形象展演';
    pill.addEventListener('click', (e) => {
      e.stopPropagation();
      startAttract();
    });
    hero.appendChild(pill);
  }

  // 閒置偵測：只在首頁啟動；其他頁面由 topbar.js 的 20 分鐘返回首頁接手
  ['mousemove', 'mousedown', 'pointerdown', 'keydown', 'touchstart', 'wheel', 'scroll', 'modelactivity'].forEach((evt) => {
    document.addEventListener(evt, () => { state.lastActive = Date.now(); }, { capture: true, passive: true });
  });
  setInterval(() => {
    if (!CONFIG.attract || busy() || document.hidden || !isHome()) return;
    if (document.querySelector('.fy-cb-setup')) return;
    if (Date.now() - state.lastActive >= CONFIG.attractIdleMinutes * 60000) startAttract();
  }, 5000);

  // ====================================================================
  // 3. 成交祝賀
  // ====================================================================
  const GOLD = '#e9cf8a';
  const SERIF = '"Noto Serif TC", "Songti TC", "PMingLiU", serif';
  const SANS = 'Inter, "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif';
  const LATIN_SERIF = '"Playfair Display", "Noto Serif TC", serif';

  // 由稱謂與戶別產生固定的亂數種子：同一位貴賓每次都是同一棵樹
  function seededRandom(text) {
    let h = 1779033703 ^ text.length;
    for (let i = 0; i < text.length; i++) {
      h = Math.imul(h ^ text.charCodeAt(i), 3432918353);
      h = (h << 13) | (h >>> 19);
    }
    let a = h >>> 0;
    return () => {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const LEAF_COLORS = ['#f3cf6b', '#f5e6a8', '#ffd700', '#9ccf6a', '#c9e6a0', '#7fb352', '#e8b84a'];
  const BARK = ['#9c7a3c', '#b08c46', '#c39f55', '#d3b268', '#e0c47e', '#ead392', '#f1dea4'];

  // 樹的座標以畫面高度為 1：原點在樹根，y 向上
  function growTree(rand) {
    const branches = [];
    const leaves = [];
    const lights = [];
    const MAX_DEPTH = 6;

    const addLeaves = (x, y, ang, t, count, spread) => {
      for (let i = 0; i < count; i++) {
        leaves.push({
          x: x + (rand() - 0.5) * spread,
          y: y + (rand() - 0.5) * spread,
          rot: ang + (rand() - 0.5) * 2.4,
          size: 0.013 + rand() * 0.014,
          color: LEAF_COLORS[Math.floor(rand() * LEAF_COLORS.length)],
          a: 0.72 + rand() * 0.28,
          t0: t + rand() * 1.4,
          ph: rand() * 6.28
        });
      }
    };

    const branch = (x, y, ang, len, width, depth, t0) => {
      const dur = 0.45 + len * 2.4;
      const ex = x + Math.sin(ang) * len;
      const ey = y + Math.cos(ang) * len;
      const bend = (rand() - 0.5) * 0.36 * len;
      const mx = (x + ex) / 2 + Math.cos(ang) * bend;
      const my = (y + ey) / 2 - Math.sin(ang) * bend;
      branches.push({ x, y, mx, my, ex, ey, width, depth, t0, dur });
      const t1 = t0 + dur * 0.82;

      if (depth >= 2) addLeaves(mx, my, ang, t1, depth >= 5 ? 2 : 1, 0.03);
      // 部分枝條提早收尾，樹冠才有高低層次
      if (depth >= MAX_DEPTH || (depth >= 4 && rand() < 0.22)) {
        addLeaves(ex, ey, ang, t1 + 0.2, 3, 0.035);
        if (rand() < 0.14) lights.push({ x: ex, y: ey, t0: t1 + 0.8 + rand() * 2, ph: rand() * 6.28, size: 0.008 + rand() * 0.008 });
        return;
      }
      const count = depth === 0 ? 3 : (rand() < 0.3 ? 3 : 2);
      const spread = depth === 0 ? 0.5 : 0.46 + rand() * 0.24;
      for (let i = 0; i < count; i++) {
        let next = ang + (i - (count - 1) / 2) * spread + (rand() - 0.5) * 0.3;
        next *= 0.84;   // 往上收，樹冠比較挺、不會垂到畫面外
        // 主幹中央那一枝留長一點，撐出樹冠高度
        const scale = depth === 0 && i === 1 ? 0.86 : 0.6 + rand() * 0.2;
        branch(ex, ey, next, len * scale, width * 0.66, depth + 1, t1);
      }
    };

    branch(0, 0, (rand() - 0.5) * 0.1, 0.2, 0.021, 0, 0.5);
    return { branches, leaves, lights };
  }

  function makeScene({ name, unit, floor }) {
    const rand = seededRandom(`${name}|${unit || ''}|${floor || ''}`);
    const tree = growTree(rand);
    const drift = Array.from({ length: 34 }, () => ({
      x: rand(), y: rand(), vy: 0.018 + rand() * 0.03, vx: -0.004 - rand() * 0.012,
      size: 0.009 + rand() * 0.012, rot: rand() * 6.28, vr: (rand() - 0.5) * 1.8,
      color: LEAF_COLORS[Math.floor(rand() * 3)], ph: rand() * 6.28, a: 0.35 + rand() * 0.45
    }));
    const flies = Array.from({ length: 36 }, () => ({
      x: rand(), y: rand(), vy: 0.012 + rand() * 0.022, amp: 0.004 + rand() * 0.012,
      size: 0.005 + rand() * 0.009, ph: rand() * 6.28, sw: 0.5 + rand()
    }));
    const now = new Date();
    return {
      name, unit, floor, tree, drift, flies,
      date: `${now.getFullYear()} . ${String(now.getMonth() + 1).padStart(2, '0')} . ${String(now.getDate()).padStart(2, '0')}`
    };
  }

  function cardLayout(W, H) {
    return W / H >= 1.25
      ? { treeX: 0.215 * W, unit: H, treeAlpha: 1, textX: 0.665 * W, maxText: 0.48 * W }
      : { treeX: 0.5 * W, unit: Math.min(H, W * 1.3) * 0.9, treeAlpha: 0.28, textX: 0.5 * W, maxText: 0.84 * W };
  }

  // 靜態背景只畫一次：森林圖壓暗、樹後的暖光、暗角與金色細框
  function buildBackdrop(W, H, forest) {
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const g = c.getContext('2d');
    g.fillStyle = '#07140a';
    g.fillRect(0, 0, W, H);
    if (forest) {
      const k = Math.max(W / forest.naturalWidth, H / forest.naturalHeight);
      const w = forest.naturalWidth * k, h = forest.naturalHeight * k;
      g.drawImage(forest, (W - w) / 2, (H - h) / 2, w, h);
    }
    g.fillStyle = 'rgba(5, 17, 8, 0.8)';
    g.fillRect(0, 0, W, H);

    const L = cardLayout(W, H);
    let rg = g.createRadialGradient(L.treeX, H * 0.44, 0, L.treeX, H * 0.44, L.unit * 0.6);
    rg.addColorStop(0, 'rgba(255, 214, 120, 0.2)');
    rg.addColorStop(0.5, 'rgba(200, 175, 80, 0.07)');
    rg.addColorStop(1, 'rgba(0, 0, 0, 0)');
    g.fillStyle = rg;
    g.fillRect(0, 0, W, H);

    const far = Math.hypot(W, H) / 2;
    rg = g.createRadialGradient(W / 2, H / 2, far * 0.45, W / 2, H / 2, far);
    rg.addColorStop(0, 'rgba(0, 0, 0, 0)');
    rg.addColorStop(1, 'rgba(0, 0, 0, 0.62)');
    g.fillStyle = rg;
    g.fillRect(0, 0, W, H);

    const m = Math.round(Math.min(W, H) * 0.035);
    g.strokeStyle = 'rgba(233, 207, 138, 0.42)';
    g.lineWidth = Math.max(1, H / 1080);
    g.strokeRect(m, m, W - m * 2, H - m * 2);
    g.strokeStyle = 'rgba(233, 207, 138, 0.16)';
    g.strokeRect(m + m * 0.22, m + m * 0.22, W - (m + m * 0.22) * 2, H - (m + m * 0.22) * 2);
    return c;
  }

  // 逐字繪製，才能在各瀏覽器的 canvas 上加字距
  function spacedText(ctx, text, x, y, spacing) {
    const chars = Array.from(text);
    const widths = chars.map((ch) => ctx.measureText(ch).width);
    const total = widths.reduce((sum, w) => sum + w, 0) + spacing * (chars.length - 1);
    let cx = x - total / 2;
    ctx.textAlign = 'left';
    chars.forEach((ch, i) => {
      ctx.fillText(ch, cx, y);
      cx += widths[i] + spacing;
    });
    return total;
  }

  const fireflySprite = glowSprite([255, 226, 130], 0.18);

  function drawCard(ctx, W, H, t, scene, backdrop, logo) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(backdrop, 0, 0, W, H);

    const L = cardLayout(W, H);
    const U = L.unit;
    const baseY = H * 0.875;
    const X = (v) => L.treeX + v * U;
    const Y = (v) => baseY - v * U;

    // ---- 地面光暈 ----
    const groundIn = easeOut(t / 1.6) * L.treeAlpha;
    ctx.save();
    ctx.translate(L.treeX, baseY);
    ctx.scale(1, 0.1);
    const ground = ctx.createRadialGradient(0, 0, 0, 0, 0, U * 0.34);
    ground.addColorStop(0, `rgba(255, 220, 130, ${0.3 * groundIn})`);
    ground.addColorStop(1, 'rgba(255, 220, 130, 0)');
    ctx.fillStyle = ground;
    ctx.beginPath();
    ctx.arc(0, 0, U * 0.34, 0, 6.283);
    ctx.fill();
    ctx.restore();

    // ---- 樹枝 ----
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.globalAlpha = L.treeAlpha;
    for (const b of scene.tree.branches) {
      const p = easeOut((t - b.t0) / b.dur);
      if (p <= 0) continue;
      const qx = lerp(b.x, b.mx, p), qy = lerp(b.y, b.my, p);
      const rx = lerp(b.mx, b.ex, p), ry = lerp(b.my, b.ey, p);
      ctx.beginPath();
      ctx.moveTo(X(b.x), Y(b.y));
      ctx.quadraticCurveTo(X(qx), Y(qy), X(lerp(qx, rx, p)), Y(lerp(qy, ry, p)));
      ctx.lineWidth = Math.max(1, b.width * U);
      ctx.strokeStyle = BARK[b.depth];
      ctx.stroke();
    }

    // ---- 枝頭的小燈（畫在樹葉後面，像逆光） ----
    ctx.globalCompositeOperation = 'lighter';
    for (const lt of scene.tree.lights) {
      const p = clamp01((t - lt.t0) / 1.2);
      if (p <= 0) continue;
      const r = lt.size * U * (1.6 + Math.sin(t * 1.7 + lt.ph) * 0.35);
      ctx.globalAlpha = p * (0.5 + Math.sin(t * 1.7 + lt.ph) * 0.25) * L.treeAlpha;
      ctx.drawImage(fireflySprite, X(lt.x) - r, Y(lt.y) - r, r * 2, r * 2);
    }
    ctx.globalCompositeOperation = 'source-over';

    // ---- 樹葉 ----
    for (const lf of scene.tree.leaves) {
      const p = clamp01((t - lf.t0) / 0.7);
      if (p <= 0) continue;
      const pop = 1 + 2.7 * Math.pow(p - 1, 3) + 1.7 * Math.pow(p - 1, 2);   // 稍微彈一下
      const len = lf.size * U * pop;
      ctx.save();
      ctx.translate(X(lf.x), Y(lf.y));
      ctx.rotate(lf.rot + Math.sin(t * 1.1 + lf.ph) * 0.14);
      ctx.globalAlpha = lf.a * L.treeAlpha;
      ctx.fillStyle = lf.color;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.quadraticCurveTo(len * 0.56, -len * 0.5, 0, -len);
      ctx.quadraticCurveTo(-len * 0.56, -len * 0.5, 0, 0);
      ctx.fill();
      ctx.restore();
    }

    ctx.globalCompositeOperation = 'lighter';
    // ---- 螢火蟲 ----
    const fliesIn = clamp01((t - 1) / 3);
    for (const f of scene.flies) {
      const y = 1.05 - ((f.y + t * f.vy) % 1.1);
      const x = f.x + Math.sin(t * f.sw + f.ph) * f.amp;
      const r = f.size * H * 2;
      ctx.globalAlpha = fliesIn * (0.35 + 0.3 * Math.sin(t * 1.3 + f.ph));
      ctx.drawImage(fireflySprite, x * W - r, y * H - r, r * 2, r * 2);
    }
    ctx.globalCompositeOperation = 'source-over';

    // ---- 飄落的葉子 ----
    const driftIn = clamp01((t - 3.5) / 3);
    if (driftIn > 0) {
      for (const d of scene.drift) {
        const y = ((d.y + t * d.vy) % 1.1) - 0.05;
        const x = ((((d.x + t * d.vx + Math.sin(t * 0.6 + d.ph) * 0.012) % 1.1) + 1.1) % 1.1) - 0.05;
        const len = d.size * H;
        ctx.save();
        ctx.translate(x * W, y * H);
        ctx.rotate(d.rot + t * d.vr);
        ctx.globalAlpha = d.a * driftIn;
        ctx.fillStyle = d.color;
        ctx.beginPath();
        ctx.moveTo(0, len * 0.5);
        ctx.quadraticCurveTo(len * 0.56, 0, 0, -len * 0.5);
        ctx.quadraticCurveTo(-len * 0.56, 0, 0, len * 0.5);
        ctx.fill();
        ctx.restore();
      }
    }

    // ---- 文字 ----
    const cx = L.textX;
    ctx.textBaseline = 'middle';
    // 每一行依序淡入並上移
    const line = (at, y, draw) => {
      const p = easeOut((t - at) / 1.3);
      if (p <= 0) return;
      ctx.save();
      ctx.globalAlpha = p;
      ctx.translate(0, (1 - p) * H * 0.014);
      draw(y * H);
      ctx.restore();
    };

    // 設定字型；整行超過可用寬度時等比例縮小（長稱謂、直式螢幕）
    const fit = (text, weight, size, family, spacingRatio) => {
      ctx.font = `${weight} ${size}px ${family}`;
      let spacing = size * spacingRatio;
      const width = Array.from(text).reduce((sum, ch) => sum + ctx.measureText(ch).width + spacing, -spacing);
      if (width > L.maxText) {
        size *= L.maxText / width;
        spacing = size * spacingRatio;
        ctx.font = `${weight} ${size}px ${family}`;
      }
      return { size, spacing };
    };

    line(0.9, 0.17, (y) => {
      if (!logo) return;
      const w = Math.min(H * 0.3, L.maxText * 0.8);
      const h = w * logo.naturalHeight / logo.naturalWidth;
      ctx.drawImage(logo, cx - w / 2, y - h / 2, w, h);
    });

    line(1.7, 0.335, (y) => {
      ctx.fillStyle = GOLD;
      const { spacing } = fit('CONGRATULATIONS', 500, H * 0.0185, SANS, 0.68);
      const w = Math.min(spacedText(ctx, 'CONGRATULATIONS', cx, y, spacing), L.maxText / 2);
      const rule = ctx.createLinearGradient(cx - w, 0, cx + w, 0);
      rule.addColorStop(0, 'rgba(233, 207, 138, 0)');
      rule.addColorStop(0.5, 'rgba(233, 207, 138, 0.8)');
      rule.addColorStop(1, 'rgba(233, 207, 138, 0)');
      ctx.fillStyle = rule;
      ctx.fillRect(cx - w, y + H * 0.03, w * 2, Math.max(1, H / 1080));
    });

    line(2.3, 0.415, (y) => {
      ctx.fillStyle = GOLD;
      const { spacing } = fit('恭喜', 500, H * 0.034, SERIF, 1);
      spacedText(ctx, '恭喜', cx, y, spacing);
    });

    line(2.9, 0.525, (y) => {
      const { size, spacing } = fit(scene.name, 900, H * 0.112, SERIF, 0.12);
      const fill = ctx.createLinearGradient(0, y - size * 0.5, 0, y + size * 0.55);
      fill.addColorStop(0, '#fffdf0');
      fill.addColorStop(1, '#efd58a');
      ctx.fillStyle = fill;
      ctx.shadowColor = 'rgba(0, 0, 0, 0.55)';
      ctx.shadowBlur = H * 0.02;
      ctx.shadowOffsetY = H * 0.006;
      spacedText(ctx, scene.name, cx, y, spacing);
    });

    line(3.6, 0.645, (y) => {
      ctx.fillStyle = '#fbf6e6';
      const text = '歡迎成為 富宇學森 的家人';
      const { spacing } = fit(text, 500, H * 0.036, SERIF, 0.39);
      spacedText(ctx, text, cx, y, spacing);
    });

    const hasUnit = !!scene.unit;
    if (hasUnit) {
      line(4.3, 0.745, (y) => {
        const label = scene.floor ? `${scene.unit}  ·  ${scene.floor}F` : scene.unit;
        const { spacing } = fit(label, 700, H * 0.04, LATIN_SERIF, 0.15);
        const w = Array.from(label).reduce((sum, ch) => sum + ctx.measureText(ch).width + spacing, -spacing);
        const bw = w + H * 0.09, bh = H * 0.074;
        ctx.strokeStyle = 'rgba(233, 207, 138, 0.75)';
        ctx.lineWidth = Math.max(1, H / 900);
        ctx.fillStyle = 'rgba(233, 207, 138, 0.08)';
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(cx - bw / 2, y - bh / 2, bw, bh, bh / 2);
        else ctx.rect(cx - bw / 2, y - bh / 2, bw, bh);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = '#f5e6a8';
        spacedText(ctx, label, cx, y + H * 0.002, spacing);
      });
    }

    line(hasUnit ? 4.9 : 4.3, hasUnit ? 0.835 : 0.745, (y) => {
      ctx.fillStyle = 'rgba(250, 250, 245, 0.72)';
      const { spacing } = fit(scene.date, 500, H * 0.019, SANS, 0.37);
      spacedText(ctx, scene.date, cx, y, spacing);
    });

    line(hasUnit ? 5.4 : 4.8, hasUnit ? 0.895 : 0.82, (y) => {
      ctx.fillStyle = 'rgba(233, 207, 138, 0.7)';
      const { spacing } = fit(SLOGAN, 500, H * 0.0175, SERIF, 0.91);
      spacedText(ctx, SLOGAN, cx, y, spacing);
    });
  }

  // 柔和的鐘聲琶音（即時合成，不需音檔）；背景音樂靜音時不出聲
  function chime() {
    const bgm = window._globalBGM;
    if (bgm && (bgm.paused || bgm.volume === 0)) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      const ac = new AC();
      const master = ac.createGain();
      master.gain.value = 0.11;
      master.connect(ac.destination);
      [523.25, 659.25, 783.99, 1046.5, 1318.51, 1567.98, 2093].forEach((freq, i) => {
        const at = ac.currentTime + 0.5 + i * 0.17;
        [[1, 1], [2.76, 0.22], [5.4, 0.08]].forEach(([ratio, level]) => {
          const osc = ac.createOscillator();
          const gain = ac.createGain();
          osc.type = 'sine';
          osc.frequency.value = freq * ratio;
          gain.gain.setValueAtTime(0.0001, at);
          gain.gain.exponentialRampToValueAtTime(level, at + 0.012);
          gain.gain.exponentialRampToValueAtTime(0.0001, at + 2.6 / ratio + 0.4);
          osc.connect(gain).connect(master);
          osc.start(at);
          osc.stop(at + 3.2);
        });
      });
      setTimeout(() => ac.close().catch(() => {}), 7000);
    } catch (err) { /* 沒有音訊裝置時略過 */ }
  }

  function startCelebrate(guest) {
    if (busy()) return;
    const scene = makeScene(guest);
    const stage = el('div', 'fy-cb-stage');
    stage.innerHTML = `
      <canvas></canvas>
      <div class="fy-cb-tools">
        <button type="button" data-act="replay" title="重新播放"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg><span>重播</span></button>
        <button type="button" data-act="save" title="下載紀念卡圖片"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><path d="M7 11l5 5 5-5"/><path d="M4 20h16"/></svg><span>下載紀念卡</span></button>
        <button type="button" data-act="close" title="關閉"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg><span>關閉</span></button>
      </div>`;
    document.body.appendChild(stage);
    const canvas = stage.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    let alive = true;
    let W = 0, H = 0;
    let forest = null, logo = null, backdrop = null;
    let t0 = performance.now();
    const still = reducedMotion();

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = canvas.width = Math.round(window.innerWidth * dpr);
      H = canvas.height = Math.round(window.innerHeight * dpr);
      backdrop = buildBackdrop(W, H, forest);
    };
    resize();
    preload(FOREST).then((img) => { forest = img; if (alive) resize(); });
    preload(LOGO).then((img) => { logo = img; });

    // 先觸發字型下載；到齊後下一格就會用上
    if (document.fonts && document.fonts.load) {
      const text = `${scene.name}恭喜歡迎成為富宇學森的家人${SLOGAN}`;
      [`900 64px ${SERIF}`, `500 32px ${SERIF}`, `700 40px ${LATIN_SERIF}`, `500 20px ${SANS}`].forEach((font) => {
        document.fonts.load(font, text + 'CONGRATULATIONS0123456789AF').catch(() => {});
      });
    }

    const elapsed = () => (still ? 60 : (performance.now() - t0) / 1000);
    const tick = () => {
      if (!alive || !stage.isConnected) return;
      drawCard(ctx, W, H, elapsed(), scene, backdrop, logo);
      requestAnimationFrame(tick);
    };

    // 工具列在沒有操作時隱藏，方便合照
    let idleTimer = null;
    const wake = () => {
      stage.classList.remove('idle');
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => stage.classList.add('idle'), 3500);
    };

    const save = () => {
      const land = W >= H;
      const outW = land ? 3840 : 2160;
      const outH = Math.round(outW * H / W);
      const out = document.createElement('canvas');
      out.width = outW; out.height = outH;
      drawCard(out.getContext('2d'), outW, outH, Math.max(elapsed(), 30), scene, buildBackdrop(outW, outH, forest), logo);
      out.toBlob((blob) => {
        if (!blob) return;
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = `富宇學森-祝賀紀念卡-${scene.name.replace(/[\\/:*?"<>|\s]+/g, '')}.jpg`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 10000);
      }, 'image/jpeg', 0.93);   // 4K JPEG 約 2 MB，方便用通訊軟體傳給貴賓
    };

    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      e.stopImmediatePropagation();
      stop();
    };

    function stop(immediate) {
      if (!alive) return;
      alive = false;
      state.celebrate = null;
      state.lastActive = Date.now();
      clearTimeout(idleTimer);
      window.removeEventListener('resize', resize);
      window.removeEventListener('keydown', onKey, true);
      if (immediate) { stage.remove(); return; }
      stage.classList.remove('on');
      setTimeout(() => stage.remove(), 1000);
    }

    stage.addEventListener('pointermove', wake);
    stage.addEventListener('pointerdown', wake);
    stage.querySelector('.fy-cb-tools').addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;
      if (btn.dataset.act === 'close') stop();
      if (btn.dataset.act === 'save') save();
      if (btn.dataset.act === 'replay') { t0 = performance.now(); chime(); }
    });
    window.addEventListener('resize', resize);
    window.addEventListener('keydown', onKey, true);

    state.celebrate = { el: stage, stop };
    requestAnimationFrame(() => stage.classList.add('on'));
    wake();
    chime();
    tick();
  }

  function openCelebrateSetup() {
    if (busy() || !CONFIG.celebrate || document.querySelector('.fy-cb-setup')) return;
    const unitChips = ['不顯示', ...Object.keys(UNITS)].map((id, i) =>
      `<button type="button" data-unit="${i ? id : ''}"${i ? '' : ' class="on"'}>${id}</button>`).join('');
    const floorChips = Array.from({ length: TOP_FLOOR }, (_, i) =>
      `<button type="button" data-floor="${i + 1}">${i + 1}F</button>`).join('');
    const modal = el('div', 'fy-cb-setup', `
      <form class="fy-cb-card" autocomplete="off">
        <span class="eyebrow">富宇學森</span>
        <h3>成交祝賀</h3>
        <span class="rule" aria-hidden="true"></span>
        <div class="fy-cb-field">
          <label for="fyCbName">貴賓稱謂</label>
          <input id="fyCbName" type="text" maxlength="18" placeholder="例：王先生・王太太" enterkeyhint="done">
        </div>
        <div class="fy-cb-field">
          <span class="label">戶別</span>
          <div class="fy-cb-chips" data-group="unit">${unitChips}</div>
        </div>
        <div class="fy-cb-field" data-field="floor" hidden>
          <span class="label">樓層</span>
          <div class="fy-cb-chips" data-group="floor">${floorChips}</div>
        </div>
        <p class="fy-cb-note">畫面可作為簽約合照背景，也能下載成紀念卡。稱謂只用於本次畫面，不會儲存或上傳。</p>
        <div class="fy-cb-actions">
          <button type="button" class="cancel">取消</button>
          <button type="submit" class="go" disabled>開始祝賀</button>
        </div>
      </form>`);
    document.body.appendChild(modal);

    const input = modal.querySelector('#fyCbName');
    const go = modal.querySelector('.go');
    const floorField = modal.querySelector('[data-field="floor"]');
    let unit = '';
    let floor = 0;

    const close = () => {
      window.removeEventListener('keydown', onKey, true);
      modal.classList.remove('open');
      setTimeout(() => modal.remove(), 350);
    };
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      e.stopImmediatePropagation();
      close();
    };
    const sync = () => {
      go.disabled = !input.value.trim() || (unit && !floor);
      floorField.hidden = !unit;
      modal.querySelectorAll('[data-floor]').forEach((btn) => {
        const n = Number(btn.dataset.floor);
        btn.disabled = !unit || n < UNITS[unit];
        btn.classList.toggle('on', n === floor);
      });
      modal.querySelectorAll('[data-unit]').forEach((btn) => btn.classList.toggle('on', btn.dataset.unit === unit));
    };

    modal.addEventListener('click', (e) => {
      if (e.target === modal || e.target.closest('.cancel')) { close(); return; }
      const unitBtn = e.target.closest('[data-unit]');
      if (unitBtn) {
        unit = unitBtn.dataset.unit;
        if (unit && floor < UNITS[unit]) floor = 0;
        if (!unit) floor = 0;
        sync();
        return;
      }
      const floorBtn = e.target.closest('[data-floor]');
      if (floorBtn && !floorBtn.disabled) {
        floor = Number(floorBtn.dataset.floor);
        sync();
      }
    });
    input.addEventListener('input', sync);
    modal.querySelector('form').addEventListener('submit', (e) => {
      e.preventDefault();
      if (go.disabled) return;
      const guest = { name: input.value.trim(), unit, floor };
      close();
      startCelebrate(guest);
    });
    window.addEventListener('keydown', onKey, true);
    requestAnimationFrame(() => modal.classList.add('open'));
    setTimeout(() => input.focus(), 380);
  }

  // 長按首頁 LOGO 約 1.2 秒開啟（不放明顯按鈕，避免客戶誤觸）
  function setupLogoHold() {
    const logo = document.querySelector('.hero .hero-logo');
    if (!logo || !CONFIG.celebrate || logo.dataset.fyHold) return;
    logo.dataset.fyHold = '1';
    logo.querySelectorAll('img').forEach((img) => { img.draggable = false; });
    let timer = null;
    const cancel = () => {
      clearTimeout(timer);
      timer = null;
      logo.classList.remove('fy-hold');
    };
    logo.addEventListener('pointerdown', (e) => {
      if (e.button > 0 || busy()) return;
      logo.classList.add('fy-hold');
      timer = setTimeout(() => {
        cancel();
        openCelebrateSetup();
      }, 1200);
    });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach((evt) => logo.addEventListener(evt, cancel));
    logo.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  // ====================================================================
  function refresh() {
    // SPA 換頁會整個換掉 body，遺留的狀態要收掉
    if (state.attract && !state.attract.el.isConnected) state.attract.stop(true);
    if (state.celebrate && !state.celebrate.el.isConnected) state.celebrate.stop(true);
    cssReady.then(() => {
      setupSeason();
      setupPill();
      setupLogoHold();
    });
  }

  window.FYSurprises = {
    config: CONFIG,
    refresh,
    attract: startAttract,
    celebrate: (guest) => (guest && guest.name ? startCelebrate(guest) : openCelebrateSetup()),
    festivalFor
  };

  refresh();

  // 預覽參數
  cssReady.then(() => {
    if (param('attract')) startAttract();
    const guest = param('celebrate');
    if (guest) startCelebrate({ name: guest, unit: param('unit') || '', floor: Number(param('floor')) || 0 });
  });
})();
