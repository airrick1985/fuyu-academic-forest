# 建案 3D 模型（基地位置 3D 地圖用）

`google-map.html` 會把這裡的 `xuesen.glb` 放到地圖上的基地位置。

- 由建築師的平立面圖（DWG）產生：幾何是各樓層外輪廓擠出，外觀是四向立面依材料上色後的貼圖。
- 已轉成真北、原點在塔樓中心地面；位置是用 1F 地界線對國土測繪中心圖資算出來的。
- 5,871 個三角面、0.94 MB，高 56.2 m。
- 產生腳本與重跑步驟在 `ignore/gmap3d-model/README.md`（不進版控，只在本機）。

## 換模型

1. 同名覆蓋 `xuesen.glb`，再把 `js/google-map.js` 裡 `CONFIG.model.url` 的 `?v=` 加 1，瀏覽器才會重新下載。
2. 換成別的模型時，可以先用網址參數試，不用改程式：

   ```
   google-map.html?model=assets/models/xxx.glb&autocenter&tune=1
   ```

   - `autocenter`：把模型底部中心對到基地點。
   - `tune=1`：右上角出現校正滑桿，調好後把數值抄回 `CONFIG.model`。
   - `?model=none`：改看示意量體。

## 模型建議

- 單位用公尺、glTF Y 軸朝上；檔案盡量在 5 MB 以內、面數 10 萬以下。
- 可用 Draco 壓縮，解碼器已放在 `assets/vendor/three/draco/`。
- `labelHeight` 是「富宇學森」標籤的離地高度，設成建築高度再加 6 公尺左右。
