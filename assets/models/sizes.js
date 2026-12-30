import { exists } from './units.js';

// 正式坪數，與 floor-plan.html 的 areaData 相同，改動時兩處一起改。
// 只有 4–14F 標準層有資料，1–3F 不顯示面積卡。
const standard = {
    A1: [20.58, 2.29, 12.21, 35.08],
    A2: [20.58, 2.29, 12.21, 35.08],
    A3: [15.64, 1.57, 9.18, 26.39],
    A5: [18.83, 1.59, 10.90, 31.31],
    A6: [14.82, 1.63, 8.78, 25.22],
    A7: [20.58, 2.29, 12.21, 35.08],
    A8: [20.58, 2.29, 12.21, 35.08],
};
// Rows of the card: name, 坪, whether it is the total.
export function sizeOf(id, floor) {
    if (floor < 4 || !exists(id, floor)) return null;
    const [main, balcony, shared, total] = standard[id];
    return [['主建物', main], ['陽台', balcony], ['公設', shared], ['權狀坪數', total, true]];
}
