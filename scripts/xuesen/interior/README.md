# 看格局：剖開樓層的傢俱配置模型

互動模型（`assets/models/viewer.html`）選戶後按「看格局」，鏡頭會升到該戶上方，建物在離地 1.7 m 處剖開，露出整層的隔間與傢俱。這個資料夾是產生那一層模型的全部腳本，做法沿用富宇樂慕（`LAMOUR-Digital-Display-Board/ignore/lamour-3d/interior`），依學森的圖面改寫。

## 產物

| 檔案 | 內容 |
| --- | --- |
| `assets/models/interior/floor.glb` | 一層樓的牆、地板、門窗、傢俱，Draco 壓縮。依群組分層顯示 |
| `assets/models/interior/day.webp`、`night.webp`（及 `-s` 小圖） | 日、夜兩張光照貼圖，共用第二組 UV |
| `assets/models/interior/tall-floor.glb`、`tall-day.webp`、`tall-night.webp`（及 `-s` 小圖） | 同一層的完整牆高版本，按「完整牆高」才下載 |
| `assets/models/interior/mask.webp` | 各戶範圍，供點選切換戶別與壓暗鄰戶 |
| `assets/models/interior/*.webp` | 地板、木皮、大理石、浴室磚（主浴 `tile.webp`、次浴壁磚 `pale.webp`，都是 30×60 cm）、陽台磚、外牆二丁掛 `brick.webp` 與象牙白磁磚 `flute.webp`、傢俱合圖 `asset.webp`、1F 公設配置圖 `ground.webp` |
| `assets/models/interior-boxes.js` | 剖開時要隱藏的外觀模型範圍（室內、1F、外窗） |
| `assets/models/interior.js` | 載入、著色、即時日照、點選 |

GLB 的群組與顯示樓層（`interior.js` 的 `shown`）：

| 群組 | 內容 | 樓層 |
| --- | --- | --- |
| `a8` | A8 室內：牆、地板、門窗、傢俱 | 1F–14F |
| `front8` | A8 的前陽台、工作陽台與外牆面，以及 2F 起才有的柱子、飾柱與短牆 | 2F 以上 |
| `main` | A5、A6、A7、梯廳、電梯、樓梯 | 2F 以上 |
| `upper` | A1、A2、A3 | 3F 以上 |
| `terrace2` | A5、A6、A7 的露臺 | 2F |
| `void2` | A1–A3 位置的挑空、加寬的走道 | 2F |
| `terrace3` | A1、A2、A3 的露臺 | 3F |
| `ground` | 門廳、交誼廳、健身房等公設的牆與地面，A8 在 1F 的外牆面、露臺與矮牆 | 1F |

## 圖面來源

- 傢配圖 DWG（每戶一組圖層）：`ignore/xuesen-interior/kit.yaml` 列出來源、圖層、門窗表與圖塊對照。窗型依寬度配對，同寬的例外寫在 `extract.py`：A5 客廳 W32、A5 主浴 W7（80×155、台度 85，與 80 cm 寬的 W6 不同）。浴室窗依 B601 門窗詳圖：A1、A2、A7、A8 的主浴與次浴各一樘 W6（80×90、台度 150，雙扇拉窗），A5 主浴 W7（台度 85，下方 45 cm 固定窗，上方雙扇拉窗），A5 次浴 W8（60×90、台度 150，單扇推窗，面工作陽台）；A3 與 A6 的浴室在圖面上沒有對外窗。A2、A5 次浴的橢圓面盆在圖上畫在 A6 的傢俱圖層，`extract.py` 的 `stray_basins()` 依最近的馬桶歸回正確的戶別。
- 圖塊本身不帶方向，正面朝哪邊寫在 `kit.yaml` 的 `front`（沒寫就當成 −y）。新增沙發圖塊一定要寫：L 型沙發少了 `front`，不只背對電視，轉 90° 時寬深還會對調，模型被拉變形。
- `底圖_各樓層平面圖.dwg`：1F、2F、3F、4–10F、11–13F、14F 的牆、挑空、樓梯、電梯。
- `assets/images/layout/*.webp`：銷售用平面圖，是核對的依據。露臺位置依 2F、3F 平面圖。
- 座標與 `assets/models/units.js` 相同：原點在塔樓中心，X 朝東南、Y 朝東北，單位公尺。

## 重新產生

需要 `~/.venvs/showroom-3d`（ezdxf、shapely、numpy、Pillow、scipy、opencv、oidn）、Blender、showroom-3d 技能的 `extract.py`。

```sh
cd scripts/xuesen/interior
PY=~/.venvs/showroom-3d/bin/python
$PY plans.py        # 各層平面 → ignore/xuesen-interior/cad/plans.json
$PY extract.py      # 各戶牆、門窗、空間、傢俱 → floor.json（約 2 分鐘）
$PY plot.py         # 每戶一張核對圖 check_<戶>.png
$PY shell.py        # 牆面、地板、露臺、1F、遮罩 → shell.json、interior-boxes.js、shell_check.png（會讀 xuesen.glb 比對外牆材質）
$PY holes.py        # 逐公分檢查每面牆，列出格局模型和外觀模型都沒有面的破洞（約 3 秒）
$PY rooms.py rooms.png   # 房間名稱、淨面積、淨寬淨深、各戶範圍 → assets/models/rooms.js，並輸出核對圖
$PY arrange.py      # 每個圖塊配上模型、高度與選項
$PY textures.py     # 表面貼圖、取自外觀模型的外牆磁磚貼圖與 1F 配置圖
blender -b -P scene.py -- preview view=std   # 先看頂視圖：std、3f、2f、1f、a1…a8
$PY facing.py       # 檢查傢俱方向：沙發面向電視、床與衛浴靠牆、椅子面向書桌
blender -b -P scene.py -- uvplot check export        # 匯出 floor.glb（約 15 秒）
blender -b -P scene.py -- tall uvplot check export   # 完整牆高的 tall-floor.glb
$PY relight.py && $PY relight.py tall                # 光照貼圖：從最後一次烘焙對位搬過來（各約 20 秒）
$PY coplanar.py && $PY coplanar.py tall              # 列出會閃爍的重疊面
$PY intrude.py      # 列出外觀模型在露臺上的構件，核對 interior.js 的 terraces
```

`assets.npz`、`fixtures.npz` 已在資料夾內，平常不必重做。要重做淋浴龍頭時執行 `blender -b -P fixtures.py -- <放下載檔的資料夾>`（會從 Objaverse 下載約 50 MB 的原始模型）。

完成後把 `assets/models/interior.js` 的 `version` 加一，`viewer.js` 內 `interior.js?v=` 與 `viewer.html` 內 `viewer.js?v=` 也跟著改。

**不再烘焙光影。** 烘焙一套要 14 分鐘，改版時改用 `relight.py`。最後一次烘焙（2026-12-21）的模型與日夜貼圖留在 `ignore/xuesen-interior/light/`，這個資料夾不可刪。`relight.py` 讓新模型的每一點取用那個模型上同位置、同朝向、同平面的光；新增的面沒有對應位置，取周圍同朝向受光面的亮度。每次匯出後都要跑，因為展開的 UV 會變，貼圖和模型必須成對。

只有要重新打燈、或格局大幅改變時才需要烘焙：`blender -b -P scene.py -- check bake export`，再執行 `post.py`。烘焙與匯出要在同一次 Blender 執行內完成。之後把 `floor.glb`、`day.webp`、`night.webp` 複製到 `light/`，刪掉裡面的 `lit.npz`。

## 做法

1. **一層模型，各層共用。** 標準層只建一次，剖切面與模型一起移到所選樓層。2F、3F、1F 與標準層不同的部分放在各自的群組。
2. **外觀模型如何讓出室內。** 外觀模型的塔樓是實心方塊，剖開後側面會立在房間裡。`interior.js` 在 three.js 的剖切片段著色器加上一段：剖切面往下 1.7 m 內、落在指定範圍的外觀片段直接丟棄。陽台不在範圍內，保留外觀的欄杆與玻璃。範圍畫成一張 1024×1024 的查表貼圖（`cutAway`，每格 3.2 cm，位元分別代表各層、1F、2F、3F、2F 以上的凸窗、女兒牆以上），著色器只取樣一次。不要把幾十個方框判斷直接寫進著色器：53 個方框會讓第一次開啟時的著色器編譯超過兩分鐘，改成查表後約 3 秒。`adopt(scene)` 把這張貼圖接到外觀模型每個材質上，開啟格局前要呼叫。

   A5 主浴凸出標準層外框約 1 m，夾在角柱與古銅飾柱之間。這兩支柱在外觀模型裡是往內延伸的實心方塊，內側面會立在浴室裡。`shell.py` 的 `bays` 依各戶房間自動算出超出外框的範圍（切到牆厚中間，外牆保留，靠室內那側多伸入 12 cm，涵蓋柱體內側面），`interior.js` 只在 2F 以上套用，因為 1F 的角柱獨立立在庭園。這個範圍在樓板以下也一併隱藏，否則從正上方看，樓下柱體的側面會在地板上透出細線。圖面的角柱飾面畫到主浴窗邊，外觀模型的象牙白磚則停在 y −11.76，所以窗洞側面會凸出外牆 3～13 cm，`interior.js` 的著色器把 x 15.2 以外的這一小塊丟棄。日照的深度圖用同一張查表，隱藏高度比天花板低 2 cm，讓上方樓板與屋頂繼續擋光。

   工作陽台四周的牆另有處理：門窗由格局模型畫，外觀模型同一位置的牆面、門窗也要讓開，否則會疊成兩層。`shell.py` 的 `FACES` 照 `build.py` 列出這些牆面（朝向、位置、面向陽台的方向、範圍），每段從牆面往陽台 13 cm、往牆內 20 cm 一起寫進 `interior-boxes.js`，停在女兒牆與欄杆前 2 cm，女兒牆與欄杆保留。A6 的 DW3 格局模型沒有建，`FACES` 在 DW3 兩側斷開，留下外觀模型的門。`build.py` 改動工作陽台的牆線或門窗時，`FACES` 要一起改。A1、A2、A7、A8 天井的牆由格局模型接手（`WELLS`），浴室窗才能從天井側看到同一樘窗框。女兒牆端部立在這道牆前面，所以牆前的範圍另外輸出成 `over`，只隱藏女兒牆頂（1.28 m）以上的部分。只需重寫 `interior-boxes.js` 時，先備份 `ignore/xuesen-interior/shell.json`，執行 `shell.py` 後放回，因為 `arrange.py` 會在這個檔加入傢俱與玻璃的資料，`shell.py` 重寫時會清掉；`mask.png` 不受 `FACES` 影響。改完把 `interior.js` 內 `interior-boxes.js?v=` 加一，連帶 `viewer.js` 的 `interior.js?v=` 和 `viewer.html` 的 `viewer.js?v=`。

   A3 的陽台不同：傢配圖的陽台地坪只畫到側邊女兒牆前 35 cm，而保留範圍是照圖面的陽台外擴 20 cm 算的，外觀模型的側邊女兒牆與欄杆（平面 y −1.10 至 −0.95）會被切掉一半。`shell.py` 的 `PARAPETS` 把這一段加進保留範圍（從柱邊 x 11.72 起，柱子由格局模型畫，柱子靠陽台那側傢配圖沒畫到的 16 cm 由外觀模型補上），同時把 A3 的陽台地坪延伸到側邊與正面女兒牆的內緣，和銷售平面圖一致。戶別外框（`hull`）仍照圖面，2F 挑空與遮罩不受影響。`build.py` 改動這道女兒牆時，`PARAPETS` 與地坪範圍要一起改。
3. **露臺。** 2F（A5、A6、A7）與 3F（A1、A2、A3）的天井底是露臺，和旁邊的工作陽台連成一片。外觀模型在標準層擋天井的矮牆（A1、A2、A5 各一道）以及 A3 露臺上穿出的入口門框頂，在這兩層不該出現，`interior.js` 的 `terraces` 依樓層把它們丟棄；A6、A7 的露臺上外觀模型沒有構件。格局模型 `upper` 群組裡 A3 門玻璃的端頭（約 6 cm 長，平面 x 13.35、y −0.92）在 3F 會單獨立在露臺上，`interior.js` 的玻璃著色器在 3F 把它丟棄（uniform `third`）。露臺磁磚的分割線從相鄰陽台延續。格局模型本身不產生任何欄杆或玻璃。傢配圖在陽台與天井交界處各畫了一段約 65 cm 的牆（實際是矮牆的端部，銷售平面圖畫成矮牆，露臺平面圖上沒有），`shell.py` 的 `STUBS` 把這六段從牆體移除，否則會立在陽台與露臺之間。外觀模型改版後請執行 `intrude.py` 重新核對。陽台與露臺的地磚不可超出矮牆外緣，否則從天井側會看到一條磚縫：A8 工作陽台由 `BEYOND` 裁掉，3F A1、A2 由 `TERRACE` 的範圍控制。
4. **面向陽台與戶外的牆面。** 格局模型的牆比外觀模型同一道牆往外 1.2 cm，會蓋住外觀的磁磚，所以這些牆面要貼和外觀一樣的材質，不能留素色。二丁掛（`brick`）與象牙白磁磚（`flute`）在檢視器中不用烘焙光，直接使用外觀模型的 `Graphite tile`、`Ivory ceramic` 材質（`interior.js` 的 `tiled()`、`tiledWall()`），明暗取 `build.py` 天井與陽台牆的 .6。早期版本用烘焙光，和相連的外觀牆面在任何時間都有色差，天井裡看起來是一段灰、一段深藍。`exterior.py` 讀 `assets/models/xuesen.glb`，沿每段牆面每 5 cm 取樣（離地 0.3、0.75、1.2 m），找出同方向、30 cm 內最近的外觀牆面材質；最近的面前方 6 cm 內若還有別的面，取外側那個。量不到的位置沿用同一段牆 30 cm 內量到的材質，更遠就用深色二丁掛（塔樓與基座的牆面材質），避免長牆借用遠處柱子的白磚。整段都找不到時放寬到 80 cm。`shell.py` 的 `cladded()` 依結果把 `facade` 面切成 `facade`（深色二丁掛，`brick` 貼圖 × #44474f）、`facade_ivory`（柱面象牙白磁磚，`flute` × #dbd9d7）、`facade_dark`（深色鋁板）、`facade_marble`、`facade_stone`、`facade_bronze`，標準層以 8F、1F 以基座量測，執行時會印出各材質的長度。通往陽台的門窗洞，側框靠陽台的一半深度也算外牆。工作陽台上的窗下牆在外觀模型已被讓開（`FACES`），`shell.py` 會在 `sills` 加上 `outer`，由 `scene.py` 補上朝陽台的那一面。貼圖 `brick.webp`、`flute.webp` 由 `textures.py` 直接從外觀模型取出，顏色寫在 `scene.py` 的 `PARTS`，與 `build.py` 的 `Graphite tile`、`Ivory ceramic` 相同。外觀模型改版後要重跑 `shell.py`，再匯出並執行 `relight.py`。`interiorPlan(renderer, scene)` 載入格局時從 `scene` 找外觀材質，所以外觀模型要先載入。
5. **光影。** 日間光照貼圖只烘焙天空光，太陽由檢視器即時計算：以太陽方向畫一張深度圖，牆在剖切面以上補一段只投影不顯示的牆，陽光只從窗戶進來。夜間用另一張貼圖（室內燈）：臥室、客廳與公設每 1.5 m 一盞 24 W，浴室每間固定一盞 32 W，放在離牆 42 cm 以上、最靠近中心的位置。浴室原本用 90 cm 的格點排燈，1.6 m 寬的浴室每個格點都離牆太近，14 間有 11 間沒有燈；現在找不到燈位會直接報錯。烘焙只照面的正面，檢視器卻兩面都畫，所以牆面的繞向一定要朝室內：`scene.py` 的 `wall(a, b)` 朝 a→b 的右手側。窗下牆曾經朝外，被天空光烘成全亮，在房間裡是一塊米色的牆。
6. **傢俱。** 沙發、茶几、餐椅、床使用真實模型（ABO、Objaverse，CC BY 4.0），見 `assets/models/interior/CREDITS.txt`，畫面下方的標示不可移除。櫃體、衛浴、廚具等由 `prims.py`、`furniture.py`、`models.py` 參數化產生。模型素材存在 `assets.npz`，由 `assets.py` 從原始模型簡化、合併貼圖而成。傢配圖與銷售平面圖不同的地方寫在 `arrange.py`：`EXTRA` 補上圖面沒有的櫃體（A3 的電視櫃與電視在玄關門旁的凹處，面對沙發），`PAIRS` 把餐桌換成兩人座（A3，`models.py` 的 `dining_pair`，椅子在桌子兩端），`SHUT` 列出玄關門要關上的戶別（A3 的門扇開著會擋在電視前）。每間浴室的淋浴區都有一片乾濕分離玻璃，從管道間轉角橫跨淋浴區。傢配圖只有 A1、A8 把玻璃畫在底圖圖層，其餘畫在地板圖層（A3 在 `-淋浴`），擷取不到，由 `arrange.py` 的 `SCREENS` 補上（同一圖層上 30 cm 以下的小方塊是窗框端部，不當成玻璃）；淋浴龍頭旁沒有玻璃時 `arrange.py` 會印出 `!! shower without a screen`。

   淋浴龍頭依建材設備的 TOTO 淋浴用控溫龍頭（`assets/images/equipment/TOTO蓮蓬頭.webp`：橫式恆溫龍頭加手持花灑），使用外型相近的真實模型（Objaverse 的「Mitigeur douche」，CC BY 4.0，同樣列在 `CREDITS.txt` 與畫面下方的標示）。`fixtures.py` 把 167 萬面的原始模型拆成零件各自簡化成約 1,400 面，存成 `fixtures.npz`（只有形狀與 `chrome`、`ceramic`、`metal_black` 三種素色，不用貼圖）：去掉皂盤、軟管與滑座的側臂，手持花灑移到滑桿正前方，龍頭、滑桿、花灑都在同一條中線上；滑座沿滑桿降 17 cm，讓花灑留在剖切面以下，滑桿在剖切面截斷。軟管由 `models.py` 的 `shower_set` 沿中線另畫。`arrange.py` 的 `centred()` 把每組龍頭移到淋浴區的正中央（側牆與乾濕分離玻璃之間，傢配圖的圖塊偏了 1～4 cm），並量出背牆磁磚面的位置（`opts['wall']`），龍頭貼在這個面上。
7. **1F。** 只有 A8 是住宅，其餘公設的牆依 1F 平面圖蓋上剖面，地面鋪上銷售用 1F 配置圖（已對位，圖例編號已修掉）。車道維持外觀模型的坡道。選 A8 時公設不壓暗（著色器的 `commons`）。

   A8 在 1F 的牆與標準層不同（依 1F 平面圖）：東側外牆沿通道連續到 y 5.78，北側與天井位置是 L 形露臺，外圍為 1.20 m 矮牆（深色二丁掛，頂部同外牆面材）；工作陽台的柱子與短牆、窗外的飾柱從 2F 才開始。`shell.py` 的 `FROM2` 列出 2F 起才有的部分，歸到 `front8`；`EAST1`、`yard1`、`rims` 是 1F 才有的部分，歸到 `ground`。A8 的外牆面在 1F 與 2F 以上各有一份（`outside()`），不要共用：一道牆若由兩個群組拼成，Draco 的座標量化不同，接縫會露出細白線，光照也會不連續。外觀模型同位置的矮牆與牆面由 `interior-boxes.js` 的 `indoors1` 隱藏，由格局模型畫。A8 後陽台四周與沿通道的牆整面由格局模型畫，外觀模型的同一道牆在 `indoors1` 全部隱藏。1F 配置圖只鋪到牆邊（`plan1`）：D9 門前通道露出外觀模型自己的地面，車道旁露在牆外的窄條改成牆頂的深色。A8 大門旁的柱子在 1F 平面圖往室內移約 28 cm，格局模型沿用標準層位置，以配合傢配圖的玄關櫃。
8. **沒有鄰接空間的牆面。** 牆面依「面向哪個空間」產生，面向天井、庭院或街道的牆沒有對應空間，原本只有剖面頂蓋、沒有牆身，要靠外觀模型同一位置的牆補上。1F 的外觀模型在這些位置沒有牆，廚房外牆等處又因剖開而隱藏，看起來就像牆消失了。`shell.py` 的 `close()` 在最後沿牆體外框逐段檢查，既沒有格局牆面、也看不到外觀牆面的地方就補上外牆面（材質同第 4 點；1F 面向公設的一側用門廳牆面），並印出 `walls closed at …` 的長度。2F 挑空的範圍不算有鄰接空間：3F 以上那裡是露天，曾經因此漏掉 A3 陽台旁的柱面和 A2 天井的一段牆。窗戶不在牆體外框上，窗下牆由 `under()` 另外檢查，高度到窗台。格局牆面接到外觀牆面的地方，會再往外觀牆前方多搭 12 cm（`lap()`；轉角或材質不同的地方只搭 4 cm），因為隱藏範圍以 3 cm 的格子計算，兩面牆又前後差 2 cm，剛好接齊會漏縫，搭太短斜看會看穿。牆頂蓋板比外觀牆的剖切面高 1.2 cm，由外觀牆擔任牆身的地方（`trims`）在蓋板下補一圈 2 cm 高、同色的收邊，否則是一條亮線。標準層以 8F、A8 的 1F 以基座檢查，2F、3F 露臺上 `terraces` 的隱藏範圍兩端都要停在牆面前，不可蓋到牆：矮牆端部後面約 10 cm 寬沒有格局牆面，外觀的牆一起藏掉就會破洞。牆面錯開只有幾 mm 的地方也要產生側面（`faces_of()` 只略過 1 mm 以下），否則會透出一條白線。窗洞與門洞的側框原本比外觀模型的外牆凸出約 1 cm，在牆面上是一條細白線，`tucked()` 把這些側框的外端縮到外牆後面；由格局模型畫外牆的地方，外端 4 cm 改用外牆面材。外牆磁磚（`brick`、`flute`）在檢視器中不隨鄰戶壓暗（`interior.js` 的 `OUTSIDE`），因為相連的外觀模型牆面不會壓暗，否則會變成一塊黑牆。

   改牆之後執行 `holes.py`。它用和檢視器相同的隱藏範圍，沿每面牆每公分查一次，兩個模型都沒有面的地方就列出來。目前剩 3 處：1F 一處在 A8 落地窗側邊，寬 4 cm；3F 兩處在入口門廊的大理石柱後方，從外面看不到。中空柱只有 2F 起才有的，不可算進 1F 的牆（`enclosed1`），否則 A8 浴室外牆轉角會破一個洞。2F 的牆體另外檢查（`faces2`）：挑空依 2F 平面圖延伸到外牆與大門上方，範圍寫進 `interior-boxes.js` 的 `indoors2`，外觀模型在 3F 工作陽台下方的牆面在這個範圍內不顯示。完整牆高時，象牙白磚、大理石柱與古銅飾條由外觀模型一路畫到牆頂（`interior.js` 的 `standing`）。

   門窗周邊另有三處要注意。通工作陽台的門（A1、A2、A5、A7、A8）上方是二丁掛，外觀模型在門旁量到的是門洞底的深色素面，`upper()` 會改回磁磚。浴室磁磚只貼到窗框，窗框外側的側面是外牆磚，窗框到牆面之間的窗台由 `scene.py` 的 `window()` 補上深灰鋁料（圖面沒有畫，是推估）。每個群組是獨立的網格，輸出時座標各自取整約 2 mm，相鄰牆面剛好接齊會透出白色虛線，所以 `lapped()` 讓同一平面的外牆在接縫處多搭 4 mm，牆頂蓋板外擴 3 mm（`covers`）。
9. **窗。** 剖切高度是 1.7 m（`extract.py` 的 `CUT`，`interior.js` 的 `cut` 與 `intrude.py` 的 `high` 要一致）。浴室窗 W6、W8 的台度是 1.5 m，早期版本剛好剖在 1.5 m，窗洞全部變成實牆；`shell.py` 現在會檢查每樘窗的台度都低於剖切面。`shell.py` 的 `windows` 列出由格局模型畫窗框的窗（W5、W6、W7、W8，共 14 樘），`scene.py` 的 `window()` 依門窗詳圖畫鋁框、分割與玻璃，框深 10 cm。同一道牆上的臥室窗 W5 一起畫。其他臥室與客廳的 26 樘外窗（`glazing`）由 `scene.py` 的 `facade_window()` 建窗框、中梃與透明玻璃，分割直接讀外觀模型同一扇窗的玻璃（`exterior.py` 的 `panes()`），所以開啟格局前後窗型一致。外觀模型的窗是貼在實牆上的，玻璃後面有一片黑色襯板，從室內看不到窗框，太陽也照不進來。開啟的那一層，`interior.js` 依 `interior-boxes.js` 的 `glazed` 把外觀模型的窗連同後面的牆丟棄（`cutAway` 貼圖的第二個位元組），日照的深度圖也一樣，陽光才會穿過窗戶。A1–A3 從 3F、A5–A7 從 2F、A8 從 1F 起套用。陽台玻璃欄杆只在開啟的那一層變透明。
10. **完整牆高。** `scene.py` 加 `tall` 產生第二個模型：牆到樓板底（`shell.py` 的 `TALL`，本地高度 3.0 m，以 3.2 m 的樓層計；11F 以上與 1F 的實際樓高更高），門、窗、淋浴玻璃完整，衣櫃為關門的 2.4 m 高櫃，廚房有吊櫃（圖面沒有這些立面，是推估）。整層固定同一高度，不隨視角或選戶改變。檢視器以它取代剖切模型（`raise()`），切換時從 1.7 m 升到頂。外觀模型在這時切到梁底（`BEAM`、`beams`），梁位以上的外牆由 `shell.py` 的 `upper()` 接續，材質與明暗取自下方同一道牆；連續到頂的白色柱板、香檳金飾條、木色格柵與磚縫（`standing`）則由外觀模型切到同一高度。
11. **浴室磚。** 地磚與壁磚都是 30×60 cm 橫貼。`from_bath()` 以每間浴室的牆角與地面為起點排磚，牆縫接地縫。
12. **Blender 的兩個陷阱。** 物件名稱不可與群組名稱相同，否則合併後群組會被改名成 `terrace3.001`，檢視器找不到就會每層都顯示。有洞的多邊形先用 `shell.py` 的 `whole()` 切開再交給 Blender，否則三角化會漏面（`scene.py` 會比對面積並印出 `TESSELLATION`）。烘焙的 `margin` 設 0，縫隙由 `post.py` 在降噪前補上，否則各物件會互相蓋過邊緣。
13. **閃爍。** 兩個同方向的面相距不到 5 mm，拉遠看會輪流蓋過對方：`floor.glb` 的座標只有 14 位元（約 2 mm 一格），深度緩衝在遠處也分不開。圖面上傢俱背面和牆面常差 1–6 cm，貼牆的飾板要從實際牆面起算，不可從傢俱背面起算：`arrange.py` 的 `behind()` 量出兩者的差，存成 `opts['off']`，電視牆飾板、廚房牆板、衣櫃背板依它定位。門框凸出牆面 8 mm，電視螢幕凸出機身 6 mm。`shell.py` 的 `apart()` 把同一平面上重疊的牆面切開。匯出時加 `check`，再執行 `coplanar.py`；剩下的只有同色的 1–2 cm 接縫和藏在櫃內的面。

## 檢視器流程（`assets/models/viewer.js`）

- `section = { on, open, floor, wide, … }`：`open` 由 0（完整外觀）到 1（格局）。`setSection()` 移動剖切面並顯示該層模型。
- `toggleLayout()`：第一次先載入 `floor.glb` 並預先編譯著色器，再呼叫 `goToPlan()`。
- `setWalls(high)`：剖切／完整牆高切換，第一次載入 `tall-*`。重新開啟格局時回到剖切。
- `goToPlan()`：2.6 秒飛到該戶正上方（位置與距離由 `home-view.js` 的 `homePose()` 算出），途中剖切面下降、金框淡出、鄰戶壓暗。格局開啟時換戶或換樓層只平移；換樓層保留位置與縮放，鳥瞰換戶保留角度。
- `setView()`：在平面與鳥瞰之間移動。平面用 11 倍遠的長焦鏡頭（`longLens()`），看起來沒有透視變形；鳥瞰用一般鏡頭。所有移動都走 `crossPlan()`。
- `room-notes.js`：鏡頭到位後顯示標示，每格畫面投影到螢幕上，重疊時先隱藏面積較小的房間。尺寸線只在平面且鏡頭停下時顯示。
- `leavePlan()`：關閉格局，先升高再繞回外牆視角。取消選戶不移動鏡頭，樓層維持開啟。
- 格局中：平面拖曳平移，鳥瞰拖曳旋轉（仰角 32°–89°）、右鍵或雙指平移，滾輪縮放（6–90 m）、點其他戶切換。自由模式與水面倒影在格局開啟時停用。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `plans.py`、`extract.py`、`plot.py` | 圖面 → 資料 |
| `shell.py`、`arrange.py` | 資料 → 建模清單 `shell.json` |
| `rooms.py`、`rooms_config.py` | 平面與鳥瞰用的房間標示。面積量到牆面；`rooms_config.py` 填各戶廚房範圍，開放空間才能分成客餐廳與廚房。`rooms.py` 和富宇樂慕共用同一份內容，不同處都寫在 `rooms_config.py` |
| `exterior.py` | 比對外觀模型，決定面向陽台與戶外的牆面材質 |
| `scene.py` | Blender 建模、預覽、烘焙、匯出 |
| `prims.py`、`furniture.py`、`models.py`、`assets.py`、`assets.npz` | 傢俱 |
| `fixtures.py`、`fixtures.npz` | 淋浴龍頭（下載的模型簡化成素色網格） |
| `relight.py` | 不烘焙，從最後一次烘焙搬移光影 |
| `textures.py`、`post.py` | 貼圖；烘焙後的光照貼圖後製 |
| `intrude.py` | 核對外觀模型在露臺上的構件 |
| `facing.py` | 檢查傢俱方向，列出背對電視的沙發、背後沒有牆的傢俱、背對書桌的椅子 |
| `holes.py` | 找出牆面破洞：1F、2F、3F、8F、14F，剖切與完整牆高各查一次 |
| `coplanar.py` | 找出同方向、相距不到 5 mm 的重疊面（遠看會閃爍） |
