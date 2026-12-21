# 富宇學森 The Academic Forest

> 建案電子銷售表板 — 學境寓所．校園共森

## 簡介

專為銷售人員設計的建案數位展示工具，以 50 吋以上大電視（4K、16:9）為主要展示載體，透過高質感視覺設計與流暢動畫，輔助銷售人員向客戶介紹「富宇學森」建案。

## 技術

- 純 HTML5 + CSS3 + Vanilla JavaScript
- GitHub Pages 部署
- Canvas API 螢火蟲粒子特效

## 頁面

| 頁面 | 檔案 | 狀態 |
|------|------|------|
| 首頁 Hero | `index.html` | ✅ |
| 品牌介紹 — 富宇機構 | `brand-fuyu.html` | ✅ |
| 品牌介紹 — 建築團隊 | `brand-team.html` | ✅ |
| 地段環境 | `coming-soon.html` | 🔜 |
| 建築規劃 | `coming-soon.html` | 🔜 |
| 建材設備 | `coming-soon.html` | 🔜 |
| 工法介紹 | `coming-soon.html` | 🔜 |

## 驚喜包

程式在 `js/surprises.js` 和 `css/surprises.css`，由 `js/topbar.js` 載入一次。開關與閒置分鐘數在 `js/surprises.js` 開頭的 `CONFIG`。

| 功能 | 怎麼出現 | 預覽網址 |
|------|----------|----------|
| 節慶換裝 | 首頁依日期自動顯示：聖誕（12/1–12/26）飄雪、跨年（12/27–1/3）煙火、春節與元宵（農曆 12/24–1/15）天燈、中秋（農曆 8/10–8/16）桂花 | `index.html?festival=xmas`、`newyear`、`spring`、`lantern`、`moon`，`off` 為關閉 |
| 待機展演 | 首頁靜止 3 分鐘後自動輪播外觀與公設 3D 圖，碰一下螢幕結束。也可按首頁左下角「形象展演」 | `index.html?attract=1` |
| 成交祝賀 | 長按首頁中央 LOGO 約 1.2 秒，輸入貴賓稱謂、選戶別樓層。畫面可當合照背景，也可下載 4K 紀念卡 | `index.html?celebrate=王先生&unit=A3&floor=12` |
| 螢火蟲追指尖 | 首頁的螢火蟲會朝手指或滑鼠聚集 | — |

農曆日期用瀏覽器內建的 `Intl` 農曆換算，個別年份可能差一天，節慶以多日區間判斷不受影響。成交祝賀的稱謂不會儲存或上傳，每位貴賓的樹形由稱謂和戶別決定。

## 資料夾結構

```
fuyu-academic-forest/
├── index.html
├── brand-fuyu.html
├── brand-team.html
├── coming-soon.html
├── css/
│   ├── variables.css
│   ├── global.css
│   ├── topbar.css
│   ├── hero.css
│   ├── brand.css
│   └── coming-soon.css
├── js/
│   ├── topbar.js
│   ├── fireflies.js
│   └── animations.js
├── assets/
│   └── images/
├── docs/
│   └── PRD.md
└── README.md
```

## 授權

Private — 富宇建設
