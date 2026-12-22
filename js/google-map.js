/* js/google-map.js — 基地位置 3D 地圖（google-map.html）
 *
 * Google Maps 向量地圖（可傾斜、旋轉）＋ three.js 疊加建案模型。
 * 功能：周邊設施導航、OSRM 路線、沿路導覽、地點搜尋、點地圖導航、日間／夜間／衛星底圖、備援嵌入地圖。
 *
 * 要調整的東西都在最上面：CONFIG（金鑰、基地、模型、視角）與 POIS（周邊設施）。
 * 這支是 ES module，只會執行一次；SPA 切頁回來時由 js/spa-router.js 呼叫 window.initGoogleMap3D() 重新啟動。
 */
import * as THREE from '../assets/vendor/three/three.module.min.js';
import { finishExterior, setSunlight } from './exterior-materials.js?v=19';
import { solarControls } from './solar-controls.js?v=3';
import { site as solarSite } from './solar.js';
import { GLTFLoader } from '../assets/vendor/three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from '../assets/vendor/three/addons/loaders/DRACOLoader.js';

const qs = new URLSearchParams(location.search);
const num = (key, fallback) => (qs.has(key) && !isNaN(parseFloat(qs.get(key))) ? parseFloat(qs.get(key)) : fallback);

/* =========================================================================
 * ★ 設定
 * ========================================================================= */
const CONFIG = {
    apiKey: 'AIzaSyCIHP_KTHH71AYYygCpNqEI6L5DfTaT9Hs',

    // DEMO_MAP_ID 是 Google 提供的測試用 ID（預設樣式）。
    // 之後在 Google Cloud Console 建立「向量」Map ID 並套用自訂樣式，換到這裡即可隱藏商家圖示、改品牌色。
    mapId: qs.get('mapId') || 'DEMO_MAP_ID',

    site: {
        name: '富宇學森',
        en: 'THE ACADEMIC FOREST',
        address: '新竹市東區長春街',
        ...solarSite
    },

    // ★ 建案 3D 模型
    //   assets/models/xuesen.glb：依平立面圖與外觀透視圖建模，重建方式見 assets/models/README.md。
    //   模型已轉成真北、原點在塔樓中心地面；位置是用 1F 地界線對國土測繪中心圖資算出來的，不是目測。
    //   網址參數：?model=none 改看示意量體、?model=<路徑> 試別的模型、?tune=1 開校正滑桿。
    model: {
        url: qs.get('model') === 'none' ? null : (qs.get('model') || 'assets/models/xuesen.glb?v=31'),  // 換同名模型時把 v 加 1
        headingDeg: num('heading', 0),    // 模型轉向（從正北順時針，度）
        offsetEast: num('east', 4.09),    // 相對 site 座標往東平移（公尺，負值＝往西）
        offsetNorth: num('north', 0.2),   // 往北平移（公尺）
        scale: num('scale', 1),           // 模型單位為公尺時填 1
        altitude: num('alt', 0),          // 抬高（公尺）
        autoCenter: qs.has('autocenter'), // true 會把模型底部中心移到原點；xuesen.glb 的原點已經對好，不需要
        labelHeight: 62                   // 「富宇學森」標籤離地高度（公尺）；建築最高點 56.2 公尺
    },

    // 藏起基地上的舊建物：Google 日間／夜間底圖的立體建物資料還有基地上將拆除的房子，會擋住模型下半部。
    // 這裡在舊建物位置放「只寫深度、不畫顏色」的遮擋體，Google 之後畫建物時就會被擋掉（衛星底圖沒有立體建物，不受影響）。
    // outline：相對 site 座標的 [東, 北]（公尺），已裁到地界內，所以基地外的鄰房照常顯示。網址加 ?hideold=0 可關閉比較。
    // 範圍是從俯視截圖量的（2026-11-30 的 Google 圖資），之後 Google 更新圖資、舊建物消失時可以整段刪掉。
    oldBuildings: qs.get('hideold') === '0' ? [] : [
        {
            note: '基地中段的舊廠房（含東側附屬小棟）', height: 12,
            outline: [[11.93, -8.02], [18.12, -11.12], [18.12, -16.24], [16.85, -18.24], [14.43, -22.04], [11.62, -26.44], [11.72, -26.51],
                [11.39, -27.03], [8.7, -25.3], [5.93, -23.53], [1.27, -20.53], [0.01, -19.73], [-5.9, -15.94], [-10.63, -12.9], [-3.08, 0.74]]
        }
    ],

    camera: {
        intro: { zoom: 15.4, tilt: 0, heading: 0 },      // 進場起點（俯視）
        home: { zoom: 19.2, tilt: 60, heading: 240 },   // 進場後的視角：從東北偏東看，同時看到入口所在的東南立面與東北立面；這個方向前面鄰房最少
        flat: { tilt: 0, heading: 0 }
    },

    osrm: 'https://router.project-osrm.org/route/v1/driving/',

    // 指定路線中途點（依目的地名稱）：強制路線先經過中途點再到目的地
    // 例：'竹科園區': [{ lat: 24.780307, lng: 121.018423 }]
    routeWaypoints: {},

    // Google Maps 載入失敗時的備援嵌入地圖（沿用改版前的嵌入網址）
    fallbackEmbed: 'https://www.google.com/maps/embed?pb=!1m17!1m12!1m3!1d4725.870228763408!2d121.015289!3d24.787786000000004!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m2!1m1!2zMjTCsDQ3JzE2LjAiTiAxMjHCsDAwJzU1LjAiRQ!5e1!3m2!1szh-TW!2stw!4v1775965474053!5m2!1szh-TW!2stw'
};

/* =========================================================================
 * ★ 周邊設施（mode: walk 徒步 / car 開車；min、dist 為銷售說明用的概估值）
 * ========================================================================= */
const CATEGORIES = {
    transport: '交通',
    school: '學區',
    life: '生活'
};

// 名稱、座標、時間與距離沿用改版前 google-map.html 的內容；dist 可留空（竹科實中原本就沒標距離）。
const POIS = [
    { cat: 'transport', icon: 'train', name: '新莊車站', mode: 'walk', min: 11, dist: '800 m', lat: 24.788195949987482, lng: 121.02183023761707 },
    { cat: 'transport', icon: 'road', name: '國道一號', mode: 'car', min: 5, dist: '1.5 km', lat: 24.789336, lng: 121.006690 },
    { cat: 'transport', icon: 'chip', name: '竹科園區', mode: 'car', min: 7, dist: '2 km', lat: 24.77354648796669, lng: 121.01402925107101 },

    { cat: 'school', icon: 'school', name: '紐約國際幼兒園', mode: 'walk', min: 4, dist: '300 m', lat: 24.788271125928155, lng: 121.01368104022522 },
    { cat: 'school', icon: 'school', name: '關埔國小', mode: 'walk', min: 5, dist: '350 m', lat: 24.788679836099256, lng: 121.01340208024266 },
    { cat: 'school', icon: 'school', name: '光武國中', mode: 'walk', min: 6, dist: '450 m', lat: 24.78682952127125, lng: 121.01302339577504 },
    { cat: 'school', icon: 'school', name: '竹科實中', mode: 'car', min: 5, dist: '', lat: 24.776878041631864, lng: 121.01705285556345 },

    { cat: 'life', icon: 'tree', name: '長春公園', mode: 'walk', min: 2, dist: '120 m', lat: 24.787034596901606, lng: 121.01463069948683 },
    { cat: 'life', icon: 'tree', name: '關新公園', mode: 'walk', min: 8, dist: '550 m', lat: 24.786441810086217, lng: 121.01922482935154 },
    { cat: 'life', icon: 'water', name: '靜心湖', mode: 'walk', min: 10, dist: '900 m', lat: 24.779558283885233, lng: 121.01309232363158 },
    { cat: 'life', icon: 'bag', name: '迪卡儂', mode: 'car', min: 4, dist: '1 km', lat: 24.792120382167557, lng: 121.01332025858709 },
    { cat: 'life', icon: 'cup', name: '星巴克', mode: 'walk', min: 8, dist: '650 m', lat: 24.790825467977086, lng: 121.0134409756614 },
    { cat: 'life', icon: 'bag', name: '好市多', mode: 'car', min: 6, dist: '1.3 km', lat: 24.793656806734425, lng: 121.01303647725766 }
];

/* =========================================================================
 * 圖示（24×24 線稿）
 * ========================================================================= */
const ICON_PATHS = {
    pin: '<path d="M12 21s6.5-6.1 6.5-11.2A6.5 6.5 0 0 0 5.500 9.800C5.500 14.900 12 21 12 21Z"/><circle cx="12" cy="9.800" r="2.300"/>',
    search: '<circle cx="11" cy="11" r="6.500"/><path d="m16 16 4.500 4.500"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    minus: '<path d="M5 12h14"/>',
    chevron: '<path d="m14.500 6-6 6 6 6"/>',
    play: '<path d="M8 5.500v13l10.500-6.500L8 5.500Z"/>',
    stop: '<rect x="7" y="7" width="10" height="10" rx="1.500"/>',
    compass: '<path d="M12 3.500 15 12l-3 8.500L9 12l3-8.500Z" /><path class="g3d-compass-n" d="M12 3.500 15 12H9l3-8.500Z"/>',
    orbit: '<ellipse cx="12" cy="12" rx="9" ry="3.800"/><path d="M12 4.500v15"/><path d="m18.500 13.200 2.500 1-1.200-2.600"/>',
    rotl: '<path d="M4.500 12a7.500 7.500 0 1 1 2.400 5.500"/><path d="M4.500 6.500V12H10"/>',
    rotr: '<path d="M19.500 12a7.500 7.500 0 1 0-2.400 5.500"/><path d="M19.500 6.500V12H14"/>',
    train: '<rect x="5.500" y="3.500" width="13" height="13" rx="3"/><path d="M5.500 11h13M9 20.500l1.200-4M15 20.500l-1.200-4"/><path d="M9 13.800h.01M15 13.800h.01"/>',
    road: '<path d="M7.500 20.500 9.500 3.500M16.500 20.500l-2-17M12 5v2.500M12 10.800v2.500M12 16.500V19"/>',
    chip: '<rect x="7" y="7" width="10" height="10" rx="1.500"/><path d="M10 3.500V7M14 3.500V7M10 17v3.500M14 17v3.500M3.500 10H7M3.500 14H7M17 10h3.500M17 14h3.500"/>',
    school: '<path d="M2.500 9.300 12 5l9.500 4.300L12 13.600 2.500 9.300Z"/><path d="M6.500 11.200v4.600c1.600 1.300 3.400 1.900 5.500 1.900s3.900-.6 5.500-1.900v-4.600M21.500 9.300v5"/>',
    tree: '<path d="M12 21v-6.500"/><path d="M12 3.500c2.800 0 4.800 2 4.800 4.600 1.700.5 2.700 1.900 2.700 3.500 0 2-1.600 3.400-3.700 3.400H8.200c-2.100 0-3.700-1.400-3.700-3.400 0-1.600 1-3 2.700-3.500 0-2.600 2-4.600 4.800-4.600Z"/>',
    water: '<path d="M12 3.500c3 3.600 5.500 6.500 5.500 9.800a5.500 5.500 0 0 1-11 0c0-3.300 2.500-6.200 5.500-9.800Z"/>',
    bag: '<path d="M5.500 8.500h13l-.9 11.500H6.400L5.500 8.500Z"/><path d="M9 8.500V7.300a3 3 0 0 1 6 0v1.200"/>',
    cup: '<path d="M5.500 9.500h11v4.500a5.500 5.500 0 0 1-11 0V9.500Z"/><path d="M16.500 10.500h1.300a2.200 2.200 0 0 1 0 4.400h-1.500"/><path d="M9 3.500v2.800M12.500 3.500v2.800"/>',
    walk: '<circle cx="13" cy="4.700" r="1.500"/><path d="m9.500 20.500 2.300-5.500-.8-4 2-2.200 1.800 3.200 3 1.200"/><path d="m11 11-2.800 1.500L7.500 15M12.200 15.500l2.800 2.300.5 2.700"/>',
    car: '<path d="M4.500 12.500 6.300 8.300a2 2 0 0 1 1.800-1.300h7.800a2 2 0 0 1 1.800 1.300l1.800 4.200v5h-2.300v-1.800H6.800v1.800H4.500v-5Z"/><path d="M4.500 12.500h15M7.500 14.800h.01M16.500 14.800h.01"/>'
};
const icon = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON_PATHS[name] || ''}</svg>`;

/* =========================================================================
 * 小工具
 * ========================================================================= */
const rad = (d) => d * Math.PI / 180;
const deg = (r) => r * 180 / Math.PI;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const norm360 = (h) => ((h % 360) + 360) % 360;
const shortestAngle = (from, to) => ((to - from + 540) % 360) - 180;
const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const M_PER_DEG_LAT = 110574;
const mPerDegLng = (lat) => 111320 * Math.cos(rad(lat));
const metersPerPixel = (lat, zoom) => 156543.03392 * Math.cos(rad(lat)) / Math.pow(2, zoom);

function haversine(a, b) {
    const R = 6371000;
    const dLat = rad(b.lat - a.lat), dLng = rad(b.lng - a.lng);
    const s = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(s));
}
function bearing(a, b) {
    const y = Math.sin(rad(b.lng - a.lng)) * Math.cos(rad(b.lat));
    const x = Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) - Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(rad(b.lng - a.lng));
    return norm360(deg(Math.atan2(y, x)));
}
function cumulative(path) {
    const cum = [0];
    for (let i = 1; i < path.length; i++) cum.push(cum[i - 1] + haversine(path[i - 1], path[i]));
    return cum;
}
function pointAt(path, cum, d) {
    const total = cum[cum.length - 1];
    if (d <= 0) return path[0];
    if (d >= total) return path[path.length - 1];
    let lo = 0, hi = cum.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (cum[mid] <= d) lo = mid; else hi = mid; }
    const seg = cum[hi] - cum[lo] || 1;
    const t = (d - cum[lo]) / seg;
    return { lat: lerp(path[lo].lat, path[hi].lat, t), lng: lerp(path[lo].lng, path[hi].lng, t) };
}
function partialPath(path, cum, d) {
    const out = [];
    for (let i = 0; i < path.length && cum[i] <= d; i++) out.push(path[i]);
    out.push(pointAt(path, cum, d));
    return out;
}
const fmtKm = (m) => (m >= 1000 ? `${(m / 1000).toFixed(m >= 10000 ? 0 : 1)} km` : `${Math.round(m / 10) * 10} m`);

/* =========================================================================
 * 狀態
 * ========================================================================= */
const freshState = () => ({
    root: null,
    map: null,
    builtScheme: null,
    basemap: 'light',
    solar: null,
    solarUI: null,
    overlay: null,
    scene: null,
    filter: 'all',
    route: null,
    routeToken: 0,
    anim: null,
    orbit: null,
    flowTimer: null,
    markers: { pois: new Map(), site: null, dest: null, traveller: null, popover: null },
    lines: null,
    geocoder: null,
    autocomplete: null,
    watcher: null,
    onKey: null,
    onResize: null,
    disposed: false
});
const state = freshState();
const $ = (sel) => state.root.querySelector(sel);

/* =========================================================================
 * Google Maps 載入
 * ========================================================================= */
function loadGoogle() {
    if (window.google?.maps?.importLibrary) return Promise.resolve();
    return new Promise((resolve, reject) => {
        const cb = '__g3dMapsReady';
        const timer = setTimeout(() => reject(new Error('Google Maps 載入逾時')), 12000);
        window[cb] = () => { clearTimeout(timer); resolve(); };
        const s = document.createElement('script');
        s.src = `https://maps.googleapis.com/maps/api/js?key=${CONFIG.apiKey}&loading=async&libraries=places,marker&language=zh-TW&region=TW&callback=${cb}`;
        s.async = true;
        s.onerror = () => { clearTimeout(timer); reject(new Error('Google Maps 無法載入')); };
        document.head.appendChild(s);
    });
}

/* =========================================================================
 * 3D 場景（three.js，座標：x 東、y 北、z 上，單位公尺，原點＝基地）
 * ========================================================================= */
const SITE_GLOW = { light: 0xC9A227, dark: 0xFFD95A };   // 日間底圖 / 夜間與衛星底圖

function buildScene() {
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera();

    // 載入完成後，applySceneTheme 依模型材質和日夜模式設定光強。
    const hemi = new THREE.HemisphereLight(0xffffff, 0x9aa3a6, 1.1);
    hemi.position.set(0, 0, 1);
    const sun = new THREE.DirectionalLight(0xfff1dd, 0.5);
    sun.position.set(0.85, -0.35, 1.1);   // 東南偏東的高處：進場視角看到的東北、東南兩個立面都受光
    scene.add(hemi, sun, sun.target);

    // 基地地面：淡色圓盤 + 呼吸光環（品牌金）
    const ground = new THREE.Group();
    const accent = new THREE.Color(SITE_GLOW.light);
    const disc = new THREE.Mesh(
        new THREE.CircleGeometry(1, 72),
        new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.16, depthWrite: false })
    );
    disc.position.z = 0.25;
    const rim = new THREE.Mesh(
        new THREE.RingGeometry(0.975, 1, 96),
        new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.75, depthWrite: false })
    );
    rim.position.z = 0.3;
    const pulses = [0, 1].map(() => {
        const m = new THREE.Mesh(
            new THREE.RingGeometry(0.94, 1, 96),
            new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0, depthWrite: false })
        );
        m.position.z = 0.35;
        return m;
    });
    ground.add(disc, rim, ...pulses);
    [disc, rim, ...pulses].forEach((m) => { m.material.polygonOffset = true; m.material.polygonOffsetFactor = -4; m.material.polygonOffsetUnits = -4; m.renderOrder = 2; });
    scene.add(ground);

    // 模型掛載點：平移、旋轉、縮放都作用在這裡
    const pivot = new THREE.Group();
    scene.add(pivot);

    const occluders = buildOccluders(CONFIG.oldBuildings);
    occluders?.group.position.set(-CONFIG.model.offsetEast, -CONFIG.model.offsetNorth, 0);

    return { scene, camera, hemi, sun, ground, disc, rim, pulses, pivot, occluders, model: null, isPlaceholder: true };
}

/* 舊建物遮擋體：只寫深度、不寫顏色。
 * Google 的立體建物是在疊加層之後才畫，而且會跟深度比對，所以落在遮擋體後面的舊樓就畫不出來。
 * 座標相對 site；疊加層的原點是模型位置，所以整組往回平移 offsetEast / offsetNorth。 */
function buildOccluders(list) {
    if (!list?.length) return null;
    const scene = new THREE.Scene();
    const group = new THREE.Group();
    const mat = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: true, depthTest: true });
    list.forEach(({ outline, height }) => {
        const shape = new THREE.Shape(outline.map(([e, n]) => new THREE.Vector2(e, n)));
        const geo = new THREE.ExtrudeGeometry(shape, { depth: height + 1, bevelEnabled: false, curveSegments: 1 });
        geo.translate(0, 0, -1);
        const mesh = new THREE.Mesh(geo, mat);
        mesh.frustumCulled = false;
        group.add(mesh);
    });
    scene.add(group);
    return { scene, group };
}

function softShadowTexture() {
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d');
    const grad = g.createRadialGradient(128, 128, 20, 128, 128, 128);
    grad.addColorStop(0, 'rgba(0,0,0,0.55)');
    grad.addColorStop(0.55, 'rgba(0,0,0,0.22)');
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 256);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
}

/* 示意量體：地上 14F 單棟、淺色直向格柵＋深色玻璃。之後由實際 GLB 取代。 */
function buildPlaceholder() {
    const g = new THREE.Group();
    const stone = new THREE.MeshStandardMaterial({ color: 0xF1EADF, roughness: 0.82, metalness: 0 });
    const glass = new THREE.MeshStandardMaterial({ color: 0x55626A, roughness: 0.32, metalness: 0.15 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x3B4144, roughness: 0.65, metalness: 0.05 });
    const warm = new THREE.MeshStandardMaterial({ color: 0xF0D9A0, roughness: 0.6, emissive: 0xE8B95A, emissiveIntensity: 0.35 });

    const box = (w, d, h, x, y, z, mat) => {
        const m = new THREE.Mesh(new THREE.BoxGeometry(w, d, h), mat);
        m.position.set(x, y, z + h / 2);
        g.add(m);
        return m;
    };

    const W = 28, D = 22;            // 塔樓平面（公尺）
    const PODIUM = 7.4;              // 一樓大廳挑高 7.4 米
    const FLOOR = 3.2, FLOORS = 13;  // 2F–14F，住家樓高 3.2 米
    const TOP = PODIUM + FLOOR * FLOORS;  // 約 49 m

    // 柔和接地陰影
    const shadow = new THREE.Mesh(
        new THREE.PlaneGeometry(W * 2.5, D * 2.7),
        new THREE.MeshBasicMaterial({ map: softShadowTexture(), transparent: true, opacity: 0.5, depthWrite: false })
    );
    shadow.position.set(3, -3, 0.4);
    shadow.material.polygonOffset = true;
    shadow.material.polygonOffsetFactor = -6;
    shadow.material.polygonOffsetUnits = -6;
    shadow.renderOrder = 3;
    g.add(shadow);

    box(W + 5, D + 5, 0.6, 0, 0, 0, stone);                 // 基座
    box(W + 2.4, D + 2.4, PODIUM - 0.6, 0, 0, 0.6, dark);     // 大廳層
    box(9, 0.5, 4.6, 0, -(D + 2.4) / 2 - 0.2, 0.6, warm);     // 入口門廳（暖光）
    box(12, 3.2, 0.5, 0, -(D + 2.4) / 2 - 1.4, 5.4, stone);   // 入口雨遮
    box(W, D, TOP - PODIUM, 0, 0, PODIUM, glass);              // 塔樓主體

    for (let i = 0; i <= FLOORS; i++) {                        // 樓板線
        box(W + 0.9, D + 0.9, 0.32, 0, 0, PODIUM + i * FLOOR - 0.16, stone);
    }

    // 直向格柵（高低錯落的頂部）
    const finsX = [-13.4, -9.2, -4.6, 0, 4.6, 9.2, 13.4];
    const finsY = [-10.4, -5.2, 0, 5.2, 10.4];
    finsX.forEach((x, i) => {
        const extra = [3.6, 5.4, 2.4, 6.2, 2.4, 5.4, 3.6][i];
        [-1, 1].forEach((side) => box(1.3, 1.5, TOP + extra, x, side * (D / 2 + 0.55), 0, stone));
    });
    finsY.forEach((y, i) => {
        const extra = [3.6, 4.6, 2.4, 4.6, 3.6][i];
        [-1, 1].forEach((side) => box(1.5, 1.3, TOP + extra, side * (W / 2 + 0.55), y, 0, stone));
    });

    box(W - 7, D - 6, 3.4, 0, 0, TOP, dark);                   // 屋突
    box(W - 15, D - 12, 2.6, 2, 1, TOP + 3.4, stone);

    return g;
}

async function loadSiteModel() {
    const S = state.scene;
    const cfg = CONFIG.model;
    let object = null;
    S.facadeLights = [];
    if (cfg.url) {
        try {
            const loader = new GLTFLoader();
            const draco = new DRACOLoader();
            draco.setDecoderPath(new URL('assets/vendor/three/draco/', document.baseURI).href);
            loader.setDRACOLoader(draco);
            const gltf = await loader.loadAsync(new URL(cfg.url, document.baseURI).href);
            // The map already supplies roads and water. Avoid drawing over its labels
            // or using the extended street bounds to recenter the building.
            for (const child of [...gltf.scene.children]) {
                if (child.material?.name.startsWith('Site ')) child.removeFromParent();
            }
            const wrap = new THREE.Group();
            gltf.scene.rotation.x = Math.PI / 2;   // glTF 是 Y 軸朝上，地圖是 Z 軸朝上
            wrap.add(gltf.scene);
            if (cfg.autoCenter) {
                wrap.updateMatrixWorld(true);
                const box = new THREE.Box3().setFromObject(wrap);
                const c = box.getCenter(new THREE.Vector3());
                gltf.scene.position.sub(new THREE.Vector3(c.x, c.y, box.min.z));
            }
            gltf.scene.traverse(({ material }) => {
                if (material?.map) material.map.anisotropy = 8;
                // GLB 內的燈具、窗光與格柵洗牆光。保留日間初值，切換多次也不會累加。
                const glow = material?.userData?.xuesenGlow;
                if (glow && material.emissive) {
                    S.facadeLights.push({
                        material,
                        day: material.emissive.clone(),
                        night: new THREE.Color().fromArray(glow)
                    });
                }
            });
            if (S.facadeLights.length) {
                S.exterior = finishExterior(gltf.scene, {
                    city: new URL('../assets/models/light/city.jpg', import.meta.url).href,
                    forest: new URL('../assets/models/light/forest.jpg', import.meta.url).href
                });
                S.exterior.ready.catch(err => console.warn('[3D Map] 環境貼圖載入失敗', err));
                S.sun.position.set(74, 15, 89);
                S.sun.target.position.z = 24;
                S.sun.castShadow = true;
                S.sun.shadow.mapSize.set(2048, 2048);
                Object.assign(S.sun.shadow.camera, { left: -55, right: 55, top: 56, bottom: -56, near: 1, far: 475 });
                S.sun.shadow.camera.updateProjectionMatrix();
                S.sun.shadow.normalBias = 0.019;
                S.sun.shadow.bias = -0.00011;
            }
            object = wrap;
            S.isPlaceholder = false;
            console.log('[3D Map] 已載入建案模型:', cfg.url);
        } catch (err) {
            console.warn('[3D Map] 模型載入失敗，改用示意量體:', err);
            toast('建案模型載入失敗，暫時顯示示意量體');
        }
    }
    if (!object) { object = buildPlaceholder(); S.isPlaceholder = true; }
    if (S.model) S.pivot.remove(S.model);
    S.model = object;
    S.pivot.add(object);
    const control = state.root?.querySelector('.xs-solar');
    if (control && S.exterior && !state.solarUI) {
        state.solarUI = solarControls(control, (light) => {
            state.solar = light;
            applySceneTheme();
            state.overlay?.requestRedraw();
        }, true);
    }
    applySceneTheme();
    applyModelTransform();
    state.overlay?.requestRedraw();
}

/* 模型實際落地的位置：site 座標 + 平移量（光環、標籤、進場鏡頭都以這一點為準） */
function modelAnchor() {
    const { site, model } = CONFIG;
    return {
        lat: site.lat + model.offsetNorth / M_PER_DEG_LAT,
        lng: site.lng + model.offsetEast / mPerDegLng(site.lat)
    };
}

function applyModelTransform() {
    const { pivot } = state.scene;
    const cfg = CONFIG.model;
    state.scene.shadowDirty = true;
    pivot.position.set(0, 0, cfg.altitude);
    pivot.rotation.z = -rad(cfg.headingDeg);
    pivot.scale.setScalar(cfg.scale);
    state.scene.occluders?.group.position.set(-cfg.offsetEast, -cfg.offsetNorth, 0);
    if (state.markers.site) state.markers.site.position = { ...modelAnchor(), altitude: cfg.labelHeight };
    state.overlay?.requestRedraw();
}

function applySceneTheme() {
    const S = state.scene;
    if (!S) return;
    const dark = state.basemap !== 'light';
    if (S.facadeLights?.length) {
        const night = state.basemap === 'dark';
        const dusk = state.solar?.dusk ?? Number(night);
        if (state.solar) {
            setSunlight(S, state.solar, true);
        } else {
            S.exterior.theme(dusk);
            S.exterior.sun(new THREE.Vector3(74, 65, -15));
            S.sun.color.set(0xfff1dd);
            S.sun.position.set(74, 15, 89);
            S.hemi.color.set(night ? 0xc5d5ff : 0xe6eeff);
            S.hemi.intensity = night ? 0.8 : 2.45;
            S.sun.intensity = night ? 0.65 : 2.7;
        }
        S.shadowDirty = true;
        for (const lamp of S.facadeLights) {
            lamp.material.emissive.lerpColors(lamp.day, lamp.night, dusk);
        }
    } else {
        S.hemi.intensity = dark ? 0.9 : 1.1;
        S.sun.intensity = dark ? 0.4 : 0.5;
    }
    const accent = new THREE.Color(dark ? SITE_GLOW.dark : SITE_GLOW.light);
    [S.disc, S.rim, ...S.pulses].forEach((m) => m.material.color.copy(accent));
    S.disc.material.opacity = dark ? 0.2 : 0.16;
}

function createOverlay(map) {
    const S = state.scene;
    const overlay = new google.maps.WebGLOverlayView();
    let renderer = null;
    let redrawTimer = null;

    // 注意：onAdd / onRemove / onContextLost / onContextRestored / onDraw 五個掛勾都要定義，
    // 少一個 Google 地圖內部就會出錯並退回平面（raster）地圖。
    overlay.onAdd = () => {};
    overlay.onContextRestored = ({ gl }) => {
        renderer = new THREE.WebGLRenderer({ canvas: gl.canvas, context: gl, ...gl.getContextAttributes() });
        renderer.autoClear = false;
        renderer.shadowMap.enabled = true;
        renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        renderer.shadowMap.autoUpdate = false;
        S.shadowDirty = true;
    };
    overlay.onContextLost = () => {
        if (renderer) { renderer.dispose(); renderer = null; }
    };
    overlay.onRemove = () => { clearTimeout(redrawTimer); };
    overlay.onDraw = ({ transformer }) => {
        if (!renderer) return;
        const site = modelAnchor();
        const matrix = transformer.fromLatLngAltitude({ lat: site.lat, lng: site.lng, altitude: 0 });
        S.camera.projectionMatrix.fromArray(matrix);
        S.camera.projectionMatrixInverse.copy(S.camera.projectionMatrix).invert();

        // 光環大小隨縮放調整：拉遠時仍看得到基地位置
        const zoom = map.getZoom() ?? 17;
        const mpp = metersPerPixel(site.lat, zoom);
        const base = Math.max(34, mpp * 46 * uiScale());
        S.disc.scale.setScalar(base);
        S.rim.scale.setScalar(base);
        const t = performance.now() / 1000;
        S.pulses.forEach((ring, i) => {
            const p = (t / 3.2 + i * 0.5) % 1;
            ring.scale.setScalar(base * (1 + p * 1.15));
            ring.material.opacity = 0.6 * Math.pow(1 - p, 1.6);
        });

        S.exterior?.update(S.camera, t, true);
        if (S.shadowDirty) {
            renderer.shadowMap.needsUpdate = true;
            S.shadowDirty = false;
        }
        renderer.render(S.scene, S.camera);
        if (S.occluders) renderer.render(S.occluders.scene, S.camera);
        renderer.resetState();

        // 呼吸光環需要持續重繪；限制在約 30fps，減輕展示電腦負擔
        clearTimeout(redrawTimer);
        redrawTimer = setTimeout(() => { if (!state.disposed) overlay.requestRedraw(); }, 33);
    };
    overlay.setMap(map);
    return overlay;
}

/* =========================================================================
 * 鏡頭
 * ========================================================================= */
function getCam() {
    const m = state.map;
    const c = m.getCenter();
    return { center: { lat: c.lat(), lng: c.lng() }, zoom: m.getZoom(), tilt: m.getTilt() || 0, heading: m.getHeading() || 0 };
}

/* 介面縮放係數（1920 寬 = 1）。面板用 em 自動縮放，地圖上的線寬、光環則靠這個值跟著放大 */
function uiScale() {
    return (parseFloat(getComputedStyle(state.root).fontSize) || 16) / 16;
}

/* 地圖上「不被面板擋住」的可視範圍（px） */
function availRect() {
    const W = state.root.clientWidth, H = state.root.clientHeight;
    const em = parseFloat(getComputedStyle(state.root).fontSize) || 16;
    const panel = $('#g3d-panel');
    const collapsed = state.root.classList.contains('is-collapsed');
    const left = collapsed ? em * 1.5 : panel.getBoundingClientRect().right + em * 1.5;
    const right = W - em * 5.5;
    const top = em * 4.5;
    const bottom = H - (state.route ? em * 9.5 : em * 4);
    return { left, right, top, bottom, W, H, cx: (left + right) / 2, cy: (top + bottom) / 2 };
}

/* 讓指定地面點落在可視範圍中央（略偏下，留空間給建築高度）時，地圖中心應該放哪裡 */
function centerFor(point, zoom, tilt, heading, bias = 0.08) {
    const r = availRect();
    const mpp = metersPerPixel(point.lat, zoom);
    const dx = r.cx - r.W / 2;
    const dy = (r.cy - r.H / 2) + (r.bottom - r.top) * bias;
    const h = rad(heading);
    const right = [Math.cos(h), -Math.sin(h)], up = [Math.sin(h), Math.cos(h)];
    const vScale = mpp / Math.max(0.35, Math.cos(rad(tilt)));
    const east = -right[0] * dx * mpp + up[0] * dy * vScale;
    const north = -right[1] * dx * mpp + up[1] * dy * vScale;
    return { lat: point.lat + north / M_PER_DEG_LAT, lng: point.lng + east / mPerDegLng(point.lat) };
}

function homeCam() {
    const h = CONFIG.camera.home;
    return { center: centerFor(modelAnchor(), h.zoom, h.tilt, h.heading), zoom: h.zoom, tilt: h.tilt, heading: h.heading };
}

/* 把整條路線放進可視範圍的鏡頭 */
function frameRoute(path, opts = {}) {
    const r = availRect();
    const a = path[0], b = path[path.length - 1];
    const span = haversine(a, b);
    const tilt = opts.tilt ?? (span > 15000 ? 30 : 48);
    const heading = opts.heading ?? bearing(a, b);
    const lat0 = (a.lat + b.lat) / 2;
    const kx = mPerDegLng(lat0), ky = M_PER_DEG_LAT;
    const h = rad(heading);
    const right = [Math.cos(h), -Math.sin(h)], up = [Math.sin(h), Math.cos(h)];
    let uMin = Infinity, uMax = -Infinity, vMin = Infinity, vMax = -Infinity;
    for (const p of path) {
        const e = (p.lng - a.lng) * kx, n = (p.lat - a.lat) * ky;
        const u = e * right[0] + n * right[1], v = e * up[0] + n * up[1];
        if (u < uMin) uMin = u; if (u > uMax) uMax = u;
        if (v < vMin) vMin = v; if (v > vMax) vMax = v;
    }
    const availW = Math.max(200, r.right - r.left), availH = Math.max(200, r.bottom - r.top);
    const cosT = Math.cos(rad(tilt));
    const mpp = Math.max((uMax - uMin) / availW, (vMax - vMin) * cosT / availH, 0.2) * 1.42;
    const zoom = clamp(Math.log2(156543.03392 * Math.cos(rad(lat0)) / mpp), 9, 18.4);
    const uc = (uMin + uMax) / 2, vc = (vMin + vMax) / 2;
    const mid = {
        lat: a.lat + (uc * right[1] + vc * up[1]) / ky,
        lng: a.lng + (uc * right[0] + vc * up[0]) / kx
    };
    return { center: centerFor(mid, zoom, tilt, heading, 0), zoom, tilt, heading };
}

function cancelAnim() {
    if (state.anim) { const a = state.anim; state.anim = null; a.cancel(); }
}

function flyTo(target, ms = 1600) {
    cancelAnim();
    stopOrbit();
    const from = getCam();
    const dh = shortestAngle(from.heading, target.heading ?? from.heading);
    const to = { center: target.center ?? from.center, zoom: target.zoom ?? from.zoom, tilt: target.tilt ?? from.tilt };
    return new Promise((resolve) => {
        const t0 = performance.now();
        let raf = 0;
        const me = { cancel() { cancelAnimationFrame(raf); resolve(false); } };
        const step = (now) => {
            if (state.disposed || state.anim !== me) return;
            const k = clamp((now - t0) / ms, 0, 1), e = easeInOut(k);
            state.map.moveCamera({
                center: { lat: lerp(from.center.lat, to.center.lat, e), lng: lerp(from.center.lng, to.center.lng, e) },
                zoom: lerp(from.zoom, to.zoom, e),
                tilt: lerp(from.tilt, to.tilt, e),
                heading: norm360(from.heading + dh * e)
            });
            if (k < 1) raf = requestAnimationFrame(step);
            else { state.anim = null; resolve(true); }
        };
        state.anim = me;
        raf = requestAnimationFrame(step);
    });
}

/* 環繞：繞著目前畫面中央的地面點慢速旋轉 */
function startOrbit() {
    cancelAnim();
    stopOrbit();
    const cam = getCam();
    const tilt = Math.max(cam.tilt, 55);
    // 反推目前落在可視範圍中央的地面點
    const probe = centerFor(cam.center, cam.zoom, cam.tilt, cam.heading);
    const pivot = { lat: cam.center.lat * 2 - probe.lat, lng: cam.center.lng * 2 - probe.lng };
    let heading = cam.heading, curTilt = cam.tilt, last = performance.now(), raf = 0;
    const me = { stop() { cancelAnimationFrame(raf); } };
    const step = (now) => {
        if (state.disposed || state.orbit !== me) return;
        const dt = Math.min(0.1, (now - last) / 1000);
        last = now;
        heading = norm360(heading + dt * 7);
        curTilt = lerp(curTilt, tilt, 1 - Math.exp(-dt * 2));
        const zoom = state.map.getZoom();
        state.map.moveCamera({ center: centerFor(pivot, zoom, curTilt, heading), zoom, tilt: curTilt, heading });
        raf = requestAnimationFrame(step);
    };
    state.orbit = me;
    $('#g3d-orbit').classList.add('is-on');
    raf = requestAnimationFrame(step);
}
function stopOrbit() {
    if (!state.orbit) return;
    const o = state.orbit;
    state.orbit = null;
    o.stop();
    $('#g3d-orbit')?.classList.remove('is-on');
}

/* 沿路導覽：鏡頭從基地沿著路線飛到目的地 */
async function flyAlong() {
    const r = state.route;
    if (!r || r.path.length < 2) return;
    const token = state.routeToken;
    const { path, cum } = r;
    const total = cum[cum.length - 1];
    const seconds = clamp(total / 105, 7, 26);
    const speed = total / seconds;
    const zoom = clamp(Math.log2(156543.03392 * Math.cos(rad(path[0].lat)) / (speed / 260)), 13.5, 17.9);
    const tilt = 66;
    const look = Math.max(70, speed * 0.9);
    let heading = bearing(path[0], pointAt(path, cum, Math.min(total, look)));

    setTouring(true);
    const ok = await flyTo({ center: centerFor(path[0], zoom, tilt, heading, 0.16), zoom, tilt, heading }, 1500);
    if (!ok || token !== state.routeToken || !state.route) { setTouring(false); return; }

    const traveller = state.markers.traveller;
    traveller.position = path[0];
    traveller.map = state.map;

    const finished = await new Promise((resolve) => {
        const t0 = performance.now();
        let last = t0, raf = 0;
        const me = { cancel() { cancelAnimationFrame(raf); resolve(false); } };
        const step = (now) => {
            if (state.disposed || state.anim !== me) return;
            const dt = Math.min(0.1, (now - last) / 1000);
            last = now;
            const k = clamp((now - t0) / (seconds * 1000), 0, 1);
            // 起步與抵達時放慢
            const e = k < 0.12 ? (k * k) / 0.24 : k > 0.88 ? 1 - ((1 - k) * (1 - k)) / 0.24 : (k - 0.06) / 0.88;
            const d = total * clamp(e, 0, 1);
            const p = pointAt(path, cum, d);
            if (total - d > 25) {
                const target = bearing(p, pointAt(path, cum, Math.min(total, d + look)));
                heading = norm360(heading + shortestAngle(heading, target) * (1 - Math.exp(-dt * 2.2)));
            }
            state.map.moveCamera({ center: centerFor(p, zoom, tilt, heading, 0.16), zoom, tilt, heading });
            traveller.position = p;
            if (k < 1) raf = requestAnimationFrame(step);
            else { state.anim = null; resolve(true); }
        };
        state.anim = me;
        raf = requestAnimationFrame(step);
    });

    traveller.map = null;
    setTouring(false);
    if (finished && token === state.routeToken && state.route) {
        await sleep(700);
        if (token === state.routeToken && state.route && !state.anim) flyTo(frameRoute(state.route.path), 1800);
    }
}
function setTouring(on) {
    const btn = state.root.querySelector('.g3d-route-tour');
    if (!btn) return;
    btn.classList.toggle('is-on', on);
    btn.innerHTML = on ? `${icon('stop')}<span>停止導覽</span>` : `${icon('play')}<span>沿路導覽</span>`;
}

/* =========================================================================
 * 地圖建立（切換日間 / 夜間需要重建地圖，標記與路線會接回新地圖）
 * ========================================================================= */
function buildMap(cam) {
    const scheme = state.basemap === 'light' ? 'LIGHT' : 'DARK';
    const holder = $('#g3d-map');
    if (state.overlay) { state.overlay.setMap(null); state.overlay = null; }
    if (state.map) google.maps.event.clearInstanceListeners(state.map);
    holder.innerHTML = '';
    const div = document.createElement('div');
    div.className = 'g3d-map-canvas';
    holder.appendChild(div);

    const map = new google.maps.Map(div, {
        center: cam.center,
        zoom: cam.zoom,
        tilt: cam.tilt,
        heading: cam.heading,
        mapId: CONFIG.mapId,
        renderingType: 'VECTOR',
        colorScheme: scheme,
        mapTypeId: state.basemap === 'satellite' ? 'hybrid' : 'roadmap',
        disableDefaultUI: true,
        clickableIcons: false,
        gestureHandling: 'greedy',
        keyboardShortcuts: false,
        tiltInteractionEnabled: true,
        headingInteractionEnabled: true,
        isFractionalZoomEnabled: true,
        minZoom: 9,
        maxZoom: 20.5,
        backgroundColor: scheme === 'LIGHT' ? '#ECEDEA' : '#232B2D'
    });
    state.map = map;
    state.builtScheme = scheme;

    map.addListener('heading_changed', updateCompass);
    map.addListener('tilt_changed', updateTiltButton);
    map.addListener('zoom_changed', updateZoomClass);
    map.addListener('click', onMapClick);

    state.overlay = createOverlay(map);
    applySceneTheme();
    attachMarkers();
    if (state.lines) { Object.values(state.lines).forEach((l) => l.setMap(map)); styleRoute(); }
    updateCompass();
    updateTiltButton();
    updateZoomClass();
    return map;
}

function setBasemap(name, { silent = false } = {}) {
    if (!['light', 'dark', 'satellite'].includes(name)) name = 'light';
    const prev = state.basemap;
    state.basemap = name;
    state.root.dataset.theme = name === 'light' ? 'light' : 'dark';
    state.root.dataset.basemap = name;
    state.root.querySelectorAll('#g3d-basemap button').forEach((b) => b.classList.toggle('is-active', b.dataset.basemap === name));
    try { localStorage.setItem('fuyu-forest-g3d-basemap', name); } catch (e) { /* 忽略 */ }
    if (silent || !state.map || prev === name) return;

    const needScheme = name === 'light' ? 'LIGHT' : 'DARK';
    // 衛星圖不受配色影響，只有日間 / 夜間互換才需要重建
    if (name !== 'satellite' && needScheme !== state.builtScheme) {
        cancelAnim();
        stopOrbit();
        closePopover();
        buildMap(getCam());
    } else {
        state.map.setMapTypeId(name === 'satellite' ? 'hybrid' : 'roadmap');
        applySceneTheme();
        styleRoute();
    }
}

/* =========================================================================
 * 標記
 * ========================================================================= */
function makeMarker(opts) {
    return new google.maps.marker.AdvancedMarkerElement(opts);
}

function createMarkers() {
    const site = CONFIG.site;
    const { CollisionBehavior } = google.maps;

    // 基地標籤（浮在建築上方）
    const siteEl = document.createElement('div');
    siteEl.className = 'g3d-sitepin';
    siteEl.innerHTML = `<div class="g3d-sitepin-card"><span>${escapeHtml(site.en)}</span><strong>${escapeHtml(site.name)}</strong></div><i></i>`;
    state.markers.site = makeMarker({
        position: { ...modelAnchor(), altitude: CONFIG.model.labelHeight },
        content: siteEl,
        zIndex: 900,
        gmpClickable: true,
        collisionBehavior: CollisionBehavior?.REQUIRED_AND_HIDES_OPTIONAL
    });
    state.markers.site.addEventListener('gmp-click', () => goHome());

    // 周邊設施
    POIS.forEach((poi) => {
        const el = document.createElement('div');
        el.className = 'g3d-poi';
        el.dataset.cat = poi.cat;
        el.innerHTML = `<span class="g3d-poi-dot">${icon(poi.icon)}</span><span class="g3d-poi-name">${escapeHtml(poi.short || poi.name)}</span>`;
        const marker = makeMarker({
            position: { lat: poi.lat, lng: poi.lng },
            content: el,
            title: poi.name,
            zIndex: 100,
            gmpClickable: true,
            collisionBehavior: CollisionBehavior?.REQUIRED_AND_HIDES_OPTIONAL
        });
        marker.addEventListener('gmp-click', () => routeTo({ name: poi.name, lat: poi.lat, lng: poi.lng, poi }));
        state.markers.pois.set(poi.name, { marker, el });
    });

    // 自訂目的地
    const destEl = document.createElement('div');
    destEl.className = 'g3d-poi is-active is-custom';
    destEl.innerHTML = `<span class="g3d-poi-dot">${icon('pin')}</span><span class="g3d-poi-name"></span>`;
    state.markers.dest = makeMarker({ content: destEl, zIndex: 500 });
    state.markers.destEl = destEl;

    // 沿路導覽的移動光點
    const travEl = document.createElement('div');
    travEl.className = 'g3d-traveller';
    state.markers.traveller = makeMarker({ content: travEl, zIndex: 800 });
}

function attachMarkers() {
    const map = state.map;
    const mk = state.markers;
    if (!mk.site) createMarkers();
    mk.site.map = map;
    mk.pois.forEach(({ marker }) => { marker.map = map; });
    if (state.route?.dest && !state.route.dest.poi) mk.dest.map = map;
    refreshMarkers();
}

function refreshMarkers() {
    const active = state.route?.dest?.poi?.name;
    state.markers.pois.forEach(({ el, marker }, name) => {
        const poi = POIS.find((p) => p.name === name);
        const dim = state.filter !== 'all' && poi.cat !== state.filter && name !== active;
        el.classList.toggle('is-dim', dim);
        el.classList.toggle('is-active', name === active);
        marker.zIndex = name === active ? 600 : dim ? 50 : 100;
    });
}

/* =========================================================================
 * 路線
 * ========================================================================= */
async function fetchRoute(dest) {
    const site = CONFIG.site;
    const via = CONFIG.routeWaypoints[dest.name] || [];
    const coords = [site, ...via, dest].map((p) => `${p.lng},${p.lat}`).join(';');
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 9000);
    try {
        const res = await fetch(`${CONFIG.osrm}${coords}?overview=full&geometries=geojson`, { signal: ctrl.signal });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (data.code !== 'Ok' || !data.routes?.length) throw new Error(`OSRM ${data.code}`);
        const route = data.routes[0];
        const path = route.geometry.coordinates.map(([lng, lat]) => ({ lat, lng }));
        return { path, meters: route.distance, seconds: route.duration };
    } finally {
        clearTimeout(timer);
    }
}

function routeStyle() {
    const b = state.basemap;
    if (b === 'light') return { casing: '#FFFFFF', casingOpacity: 0.95, line: '#2D5016', flow: '#F2D772' };
    if (b === 'dark') return { casing: '#0B160B', casingOpacity: 0.85, line: '#8FBF5F', flow: '#FFFFFF' };
    return { casing: '#0A1F0A', casingOpacity: 0.9, line: '#FFD84A', flow: '#FFFFFF' };
}

function flowIcons(offsetPx) {
    const k = uiScale();
    return [{
        icon: { path: 'M 0,-1 0,1', strokeColor: routeStyle().flow, strokeOpacity: 1, scale: 2.4 * k },
        offset: `${offsetPx * k}px`,
        repeat: `${30 * k}px`
    }];
}

function styleRoute() {
    if (!state.lines) return;
    const s = routeStyle();
    const k = uiScale();
    state.lines.casing.setOptions({ strokeColor: s.casing, strokeOpacity: s.casingOpacity, strokeWeight: 11 * k });
    state.lines.line.setOptions({ strokeColor: s.line, strokeWeight: 6 * k });
    state.lines.flow.setOptions({ strokeWeight: 6 * k, icons: state.flowTimer ? flowIcons(0) : [] });
}

function ensureLines() {
    if (state.lines) return;
    const common = { map: state.map, clickable: false, geodesic: false };
    state.lines = {
        casing: new google.maps.Polyline({ ...common, zIndex: 1 }),
        line: new google.maps.Polyline({ ...common, strokeOpacity: 1, zIndex: 2 }),
        flow: new google.maps.Polyline({ ...common, strokeOpacity: 0, zIndex: 3, icons: [] })
    };
    styleRoute();
}

function stopFlow() {
    if (state.flowTimer) { clearInterval(state.flowTimer); state.flowTimer = null; }
}

async function drawRoute(route, token) {
    ensureLines();
    stopFlow();
    const { casing, line, flow } = state.lines;
    [casing, line, flow].forEach((l) => l.setMap(state.map));
    flow.setOptions({ icons: [] });
    flow.setPath(route.path);

    // 路線從基地「長」出去
    const total = route.cum[route.cum.length - 1];
    const ms = clamp(total / 2.2, 700, 1500);
    await new Promise((resolve) => {
        const t0 = performance.now();
        const step = (now) => {
            if (state.disposed || token !== state.routeToken) return resolve();
            const k = clamp((now - t0) / ms, 0, 1);
            const part = partialPath(route.path, route.cum, total * easeInOut(k));
            casing.setPath(part);
            line.setPath(part);
            if (k < 1) requestAnimationFrame(step); else resolve();
        };
        requestAnimationFrame(step);
    });
    if (token !== state.routeToken) return;

    // 流動光點
    let off = 0;
    state.flowTimer = setInterval(() => {
        if (state.disposed || !state.route) return stopFlow();
        off = (off + 1.1) % 30;
        flow.setOptions({ icons: flowIcons(off) });
    }, 40);
}

async function routeTo(dest) {
    const token = ++state.routeToken;
    cancelAnim();
    stopOrbit();
    closePopover();
    hideSuggest();
    clearRouteGraphics();

    const site = CONFIG.site;
    state.route = { dest, path: [site, dest], cum: [0, haversine(site, dest)], pending: true };
    state.root.classList.add('has-route');
    setActiveItem(dest.poi?.name || null);
    refreshMarkers();
    if (!dest.poi) {
        state.markers.destEl.querySelector('.g3d-poi-name').textContent = dest.name;
        state.markers.dest.position = { lat: dest.lat, lng: dest.lng };
        state.markers.dest.map = state.map;
    }
    renderRouteCard();

    let result = null;
    try {
        result = await fetchRoute(dest);
    } catch (err) {
        console.warn('[3D Map] 路線查詢失敗，改用直線示意:', err.message);
    }
    if (token !== state.routeToken) return;

    // 有道路路線時直接用道路幾何（起點在基地旁的道路上，不會畫過建案模型）；查不到時用直線示意
    const path = result && result.path.length > 1
        ? result.path
        : [{ lat: site.lat, lng: site.lng }, { lat: dest.lat, lng: dest.lng }];
    const cum = cumulative(path);
    state.route = {
        dest, path, cum,
        meters: result ? result.meters : cum[cum.length - 1],
        seconds: result ? result.seconds : null,
        approx: !result
    };
    renderRouteCard();
    flyTo(frameRoute(path), 1700);
    drawRoute(state.route, token);
}

function clearRouteGraphics() {
    stopFlow();
    if (state.lines) Object.values(state.lines).forEach((l) => l.setMap(null));
    if (state.markers.dest) state.markers.dest.map = null;
    if (state.markers.traveller) state.markers.traveller.map = null;
}

function clearRoute({ fly = true } = {}) {
    if (!state.route) return;
    state.routeToken++;
    cancelAnim();
    clearRouteGraphics();
    state.route = null;
    state.root.classList.remove('has-route');
    setActiveItem(null);
    refreshMarkers();
    $('#g3d-route').hidden = true;
    if (fly && state.map) flyTo(homeCam(), 1600);
}

function renderRouteCard() {
    const r = state.route;
    const card = $('#g3d-route');
    if (!r) { card.hidden = true; return; }
    const poi = r.dest.poi;
    let modeIcon, primary, secondary;
    if (poi) {
        modeIcon = poi.mode;
        primary = `${poi.mode === 'walk' ? '徒步' : '開車'} <b>${poi.min}</b> 分鐘`;
        secondary = poi.dist ? `約 ${poi.dist}` : '';
    } else if (r.pending) {
        modeIcon = 'car';
        primary = '路線計算中…';
        secondary = '';
    } else if (r.approx) {
        modeIcon = 'car';
        primary = `直線距離 <b>${fmtKm(r.meters).replace(' ', '</b> ')}`;
        secondary = '暫時無法取得道路路線';
    } else {
        modeIcon = 'car';
        const mins = Math.max(1, Math.round(r.seconds / 60));
        primary = mins >= 60 ? `開車約 <b>${Math.floor(mins / 60)}</b> 小時 <b>${mins % 60}</b> 分` : `開車約 <b>${mins}</b> 分鐘`;
        secondary = fmtKm(r.meters);
    }
    card.innerHTML = `
        <div class="g3d-route-mode">${icon(modeIcon)}</div>
        <div class="g3d-route-body">
            <p class="g3d-route-from">從 ${escapeHtml(CONFIG.site.name)} 出發</p>
            <h2 class="g3d-route-name">${escapeHtml(r.dest.name)}</h2>
        </div>
        <div class="g3d-route-stat">
            <p class="g3d-route-time">${primary}</p>
            <p class="g3d-route-dist">${escapeHtml(secondary)}</p>
        </div>
        <button type="button" class="g3d-route-tour" ${r.pending ? 'disabled' : ''}>${icon('play')}<span>沿路導覽</span></button>
        <button type="button" class="g3d-route-close" title="清除路線">${icon('close')}</button>`;
    card.hidden = false;
    card.querySelector('.g3d-route-close').addEventListener('click', () => clearRoute());
    card.querySelector('.g3d-route-tour').addEventListener('click', (e) => {
        if (e.currentTarget.classList.contains('is-on')) { cancelAnim(); flyTo(frameRoute(state.route.path), 1400); }
        else flyAlong();
    });
}

/* =========================================================================
 * 點地圖 → 顯示地點卡片 → 導航至此處
 * ========================================================================= */
function closePopover() {
    const p = state.markers.popover;
    if (p) { p.map = null; state.markers.popover = null; }
}

function onMapClick(event) {
    if (!event.latLng) return;
    const hadPopover = !!state.markers.popover;
    closePopover();
    hideSuggest();
    if (hadPopover) return;   // 第一次點擊只關閉卡片
    const lat = event.latLng.lat(), lng = event.latLng.lng();

    const el = document.createElement('div');
    el.className = 'g3d-pop';
    el.innerHTML = `
        <div class="g3d-pop-card">
            <p class="g3d-pop-eyebrow">選取的位置</p>
            <h3 class="g3d-pop-name">查詢地址中…</h3>
            <div class="g3d-pop-actions">
                <button type="button" class="g3d-pop-go">${icon('car')}<span>導航至此處</span></button>
                <button type="button" class="g3d-pop-close" title="關閉">${icon('close')}</button>
            </div>
        </div><i></i>`;
    const marker = makeMarker({ map: state.map, position: { lat, lng }, content: el, zIndex: 1000, gmpClickable: true });
    state.markers.popover = marker;

    let name = '自訂位置';
    el.querySelector('.g3d-pop-go').addEventListener('click', (e) => {
        e.stopPropagation();
        routeTo({ name, lat, lng });
    });
    el.querySelector('.g3d-pop-close').addEventListener('click', (e) => {
        e.stopPropagation();
        closePopover();
    });

    state.geocoder.geocode({ location: { lat, lng } }, (results, status) => {
        if (status === 'OK' && results?.[0]) name = results[0].formatted_address.replace(/^\d{3,6}\s?台灣/, '').replace(/^台灣/, '');
        const h = el.querySelector('.g3d-pop-name');
        if (h) h.textContent = name;
    });
}

/* =========================================================================
 * 搜尋（Places 自動完成 + Geocoder）
 * ========================================================================= */
let suggestTimer = null;
let suggestIndex = -1;

function hideSuggest() {
    const ul = $('#g3d-suggest');
    if (ul) { ul.hidden = true; ul.innerHTML = ''; }
    suggestIndex = -1;
}

function showSuggest(predictions) {
    const ul = $('#g3d-suggest');
    ul.innerHTML = '';
    predictions.slice(0, 5).forEach((p) => {
        const li = document.createElement('li');
        const main = p.structured_formatting?.main_text || p.description;
        const sub = p.structured_formatting?.secondary_text || '';
        li.innerHTML = `${icon('pin')}<span><b>${escapeHtml(main)}</b><small>${escapeHtml(sub)}</small></span>`;
        li.addEventListener('mousedown', (e) => {
            e.preventDefault();
            $('#g3d-search-input').value = main;
            hideSuggest();
            geocodeAndRoute({ placeId: p.place_id }, main);
        });
        ul.appendChild(li);
    });
    ul.hidden = predictions.length === 0;
    suggestIndex = -1;
}

function onSearchInput(e) {
    clearTimeout(suggestTimer);
    const query = e.target.value.trim();
    if (query.length < 2 || !state.autocomplete) { hideSuggest(); return; }
    suggestTimer = setTimeout(() => {
        try {
            state.autocomplete.getPlacePredictions(
                { input: query, componentRestrictions: { country: 'tw' }, types: ['geocode', 'establishment'] },
                (predictions, status) => {
                    if ($('#g3d-search-input').value.trim() !== query) return;
                    if (status === 'OK' && predictions) showSuggest(predictions); else hideSuggest();
                }
            );
        } catch (err) {
            console.warn('[3D Map] 搜尋建議無法使用:', err);
        }
    }, 280);
}

function onSearchKey(e) {
    const ul = $('#g3d-suggest');
    const items = ul.hidden ? [] : Array.from(ul.children);
    if (e.key === 'Escape') { hideSuggest(); return; }
    if (!items.length || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp' && e.key !== 'Enter')) return;
    if (e.key === 'Enter') {
        if (suggestIndex >= 0) { e.preventDefault(); items[suggestIndex].dispatchEvent(new MouseEvent('mousedown')); }
        return;
    }
    e.preventDefault();
    suggestIndex = (suggestIndex + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
    items.forEach((li, i) => li.classList.toggle('is-focus', i === suggestIndex));
}

function geocodeAndRoute(request, label) {
    if (!state.geocoder) return;
    const req = request.placeId ? request : { ...request, componentRestrictions: { country: 'tw' } };
    state.geocoder.geocode(req, (results, status) => {
        if (status === 'OK' && results?.[0]) {
            const loc = results[0].geometry.location;
            const name = label || results[0].formatted_address.replace(/^\d{3,6}\s?台灣/, '').replace(/^台灣/, '');
            $('#g3d-search-input').value = '';
            $('#g3d-search-input').blur();
            routeTo({ name, lat: loc.lat(), lng: loc.lng() });
        } else {
            toast('找不到這個地點，請試試更完整的地址或地標名稱');
        }
    });
}

function onSearchSubmit(e) {
    e.preventDefault();
    const value = $('#g3d-search-input').value.trim();
    hideSuggest();
    if (!value) { toast('請輸入地點或地址'); return; }
    const preset = POIS.find((p) => p.name === value || p.short === value);
    if (preset) { routeTo({ name: preset.name, lat: preset.lat, lng: preset.lng, poi: preset }); $('#g3d-search-input').value = ''; return; }
    geocodeAndRoute({ address: value }, value);
}

/* =========================================================================
 * 介面
 * ========================================================================= */
let toastTimer = null;
function toast(message) {
    const t = $('#g3d-toast');
    if (!t) return;
    t.textContent = message;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 3600);
}

function renderList() {
    const list = $('#g3d-list');
    list.innerHTML = '';
    Object.entries(CATEGORIES).forEach(([cat, label]) => {
        const group = document.createElement('section');
        group.className = 'g3d-group';
        group.dataset.cat = cat;
        group.innerHTML = `<h2 class="g3d-group-title">${label}</h2>`;
        POIS.filter((p) => p.cat === cat).forEach((poi) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'g3d-item';
            btn.dataset.name = poi.name;
            btn.innerHTML = `
                <span class="g3d-item-icon">${icon(poi.icon)}</span>
                <span class="g3d-item-name">${escapeHtml(poi.name)}</span>
                <span class="g3d-item-meta">
                    <span class="g3d-item-time">${icon(poi.mode)}<b>${poi.min}</b><small>分</small></span>
                    <span class="g3d-item-dist">${poi.dist}</span>
                </span>`;
            btn.addEventListener('click', () => {
                if (state.route?.dest?.poi?.name === poi.name) { clearRoute(); return; }
                if (!state.map) { toast('地圖尚未載入'); return; }
                routeTo({ name: poi.name, lat: poi.lat, lng: poi.lng, poi });
            });
            group.appendChild(btn);
        });
        list.appendChild(group);
    });
}

function setFilter(filter) {
    state.filter = filter;
    state.root.querySelectorAll('#g3d-tabs button').forEach((b) => b.classList.toggle('is-active', b.dataset.filter === filter));
    state.root.querySelectorAll('.g3d-group').forEach((g) => { g.hidden = filter !== 'all' && g.dataset.cat !== filter; });
    refreshMarkers();
}

function setActiveItem(name) {
    state.root.querySelectorAll('.g3d-item').forEach((b) => b.classList.toggle('is-active', b.dataset.name === name));
    const active = name && state.root.querySelector(`.g3d-item.is-active`);
    if (active && active.closest('.g3d-group').hidden) setFilter('all');
    active?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

function updateCompass() {
    const needle = state.root?.querySelector('.g3d-compass-needle');
    if (needle && state.map) needle.style.transform = `rotate(${-(state.map.getHeading() || 0)}deg)`;
}
function updateZoomClass() {
    if (state.map) state.root.classList.toggle('is-far', (state.map.getZoom() || 17) < 14.9);
}
function updateTiltButton() {
    const btn = $('#g3d-tilt');
    if (!btn || !state.map) return;
    const is3D = (state.map.getTilt() || 0) > 8;
    btn.classList.toggle('is-on', is3D);
    btn.title = is3D ? '切換為平面檢視' : '切換為 3D 檢視';
}

function goHome() {
    if (!state.map) return;
    if (state.route) clearRoute({ fly: false });
    closePopover();
    flyTo(homeCam(), 1600);
}

function bindUI() {
    const root = state.root;
    root.querySelectorAll('[data-icon]').forEach((el) => { el.innerHTML = icon(el.dataset.icon) + el.innerHTML; });

    $('#g3d-site-btn').addEventListener('click', goHome);
    $('#g3d-tabs').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setFilter(b.dataset.filter); });
    $('#g3d-basemap').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setBasemap(b.dataset.basemap); });
    $('#g3d-collapse').addEventListener('click', () => root.classList.toggle('is-collapsed'));

    $('#g3d-search').addEventListener('submit', onSearchSubmit);
    $('#g3d-search-input').addEventListener('input', onSearchInput);
    $('#g3d-search-input').addEventListener('keydown', onSearchKey);
    $('#g3d-search-input').addEventListener('blur', () => setTimeout(hideSuggest, 150));

    const needMap = (fn) => () => { if (state.map) fn(); };
    $('#g3d-compass').addEventListener('click', needMap(() => flyTo({ heading: 0 }, 700)));
    $('#g3d-tilt').addEventListener('click', needMap(() => {
        const cam = getCam();
        flyTo(cam.tilt > 8 ? { tilt: 0, heading: 0 } : { tilt: CONFIG.camera.home.tilt }, 900);
    }));
    $('#g3d-orbit').addEventListener('click', needMap(() => (state.orbit ? stopOrbit() : startOrbit())));
    $('#g3d-rot-l').addEventListener('click', needMap(() => flyTo({ heading: getCam().heading - 45 }, 650)));
    $('#g3d-rot-r').addEventListener('click', needMap(() => flyTo({ heading: getCam().heading + 45 }, 650)));
    $('#g3d-zoom-in').addEventListener('click', needMap(() => flyTo({ zoom: Math.min(20.5, getCam().zoom + 0.8) }, 420)));
    $('#g3d-zoom-out').addEventListener('click', needMap(() => flyTo({ zoom: Math.max(9, getCam().zoom - 0.8) }, 420)));

    // 使用者自己拖曳 / 滾動地圖時，停止自動鏡頭
    const holder = $('#g3d-map');
    const interrupt = () => { cancelAnim(); stopOrbit(); };
    ['pointerdown', 'wheel', 'touchstart'].forEach((evt) => holder.addEventListener(evt, interrupt, { passive: true, capture: true }));

    state.onResize = () => styleRoute();
    window.addEventListener('resize', state.onResize);

    state.onKey = (e) => {
        if (e.key !== 'Escape' || !document.body.contains(root)) return;
        if (state.markers.popover) closePopover();
        else if (state.anim) cancelAnim();
        else if (state.route) clearRoute();
    };
    document.addEventListener('keydown', state.onKey);
}

/* 模型校正面板（網址加 ?tune=1 才出現）：調好後把數值抄回 CONFIG.model */
function buildTuner() {
    const cfg = CONFIG.model;
    const box = document.createElement('div');
    box.className = 'g3d-tuner';
    const fields = [
        ['headingDeg', '方位角', -180, 180, 0.5],
        ['offsetEast', '往東 (m)', -60, 60, 0.5],
        ['offsetNorth', '往北 (m)', -60, 60, 0.5],
        ['altitude', '抬高 (m)', -10, 30, 0.1],
        ['scale', '縮放', 0.1, 3, 0.01]
    ];
    box.innerHTML = `<h3>模型校正</h3>${fields.map(([k, label, min, max, step]) => `
        <label><span>${label}</span><input type="range" data-k="${k}" min="${min}" max="${max}" step="${step}" value="${cfg[k]}"><output>${cfg[k]}</output></label>`).join('')}
        <pre></pre>`;
    const pre = box.querySelector('pre');
    const dump = () => { pre.textContent = fields.map(([k]) => `${k}: ${cfg[k]},`).join('\n'); };
    box.addEventListener('input', (e) => {
        const k = e.target.dataset.k;
        if (!k) return;
        cfg[k] = parseFloat(e.target.value);
        e.target.nextElementSibling.textContent = cfg[k];
        applyModelTransform();
        dump();
    });
    dump();
    state.root.appendChild(box);
}

function loadFallback(reason) {
    console.warn('[3D Map] 改用備援嵌入地圖:', reason);
    state.root.classList.add('is-fallback');
    $('#g3d-map').innerHTML = `<iframe src="${CONFIG.fallbackEmbed}" width="100%" height="100%" style="border:0" allowfullscreen loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>`;
    toast('3D 地圖無法載入，已切換為一般地圖');
}

/* =========================================================================
 * 啟動
 * ========================================================================= */
/* 收掉目前這一次的地圖：停動畫、解除全域事件。離開頁面（SPA 切頁）或重新啟動前呼叫 */
function dispose() {
    if (!state.root || state.disposed) return;
    state.disposed = true;
    state.solarUI?.dispose();
    state.scene?.exterior?.dispose();
    state.scene?.sun?.shadow?.dispose();
    clearInterval(state.watcher);
    clearTimeout(toastTimer);
    clearTimeout(suggestTimer);
    cancelAnim();
    stopOrbit();
    stopFlow();
    document.removeEventListener('keydown', state.onKey);
    window.removeEventListener('resize', state.onResize);
    if (state.map && window.google?.maps) google.maps.event.clearInstanceListeners(state.map);
    state.overlay?.setMap(null);
}

async function init() {
    const root = document.getElementById('g3d');
    if (!root || root.dataset.ready) return;
    root.dataset.ready = '1';

    // SPA 切頁回來時 DOM 是全新的：先收掉上一次的地圖，再把狀態整組換新。
    // routeToken 只增不減，避免上一次還沒回來的路線查詢被當成這一次的結果。
    dispose();
    Object.assign(state, freshState(), { routeToken: state.routeToken + 1, root });

    renderList();
    bindUI();
    let saved = null;
    try { saved = localStorage.getItem('fuyu-forest-g3d-basemap'); } catch (e) { /* 忽略 */ }
    setBasemap(qs.get('basemap') || saved || 'light', { silent: true });
    if (qs.get('tune')) buildTuner();

    // 離開頁面（SPA 切頁）時停止所有動畫
    state.watcher = setInterval(() => { if (!document.body.contains(root)) dispose(); }, 1000);

    try {
        await loadGoogle();
        await Promise.all(['maps', 'marker', 'places', 'geocoding'].map((lib) => google.maps.importLibrary(lib)));
    } catch (err) {
        if (state.root === root && !state.disposed) loadFallback(err.message);
        return;
    }
    if (state.root !== root || state.disposed) return;   // 載入期間已離開頁面
    window.gm_authFailure = () => { if (!state.disposed) loadFallback('金鑰驗證失敗'); };

    state.geocoder = new google.maps.Geocoder();
    try { state.autocomplete = new google.maps.places.AutocompleteService(); } catch (e) { state.autocomplete = null; }
    state.scene = buildScene();

    const intro = CONFIG.camera.intro;
    const skipIntro = qs.has('nointro');
    const start = skipIntro ? homeCam() : { center: centerFor(modelAnchor(), intro.zoom, intro.tilt, intro.heading, 0), ...intro };
    const map = buildMap(start);
    loadSiteModel();

    if (!skipIntro) {
        await new Promise((resolve) => {
            google.maps.event.addListenerOnce(map, 'tilesloaded', resolve);
            setTimeout(resolve, 2500);
        });
        await sleep(350);
        if (!state.disposed && !state.route && !state.anim && state.map === map) flyTo(homeCam(), 3400);
    }
}

window.initGoogleMap3D = init;
// 測試 / 除錯用
window.__g3d = { state, CONFIG, POIS, routeTo, clearRoute, flyTo, flyAlong, homeCam, setBasemap, startOrbit, stopOrbit, getCam, dispose };

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();
