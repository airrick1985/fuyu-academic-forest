import test from 'node:test';
import assert from 'node:assert/strict';
import { nightLevels } from '../../js/exterior-night.js';

test('學森都審 P3-2-10 的三段照明與夜景預設值', () => {
    const circuits = (minute) => {
        const { balcony, screen, crown } = nightLevels(minute);
        return [balcony, screen, crown];
    };
    assert.deepEqual(nightLevels(), nightLevels(1200));
    assert.deepEqual(circuits(17 * 60), [0, 0, 0]);
    assert.deepEqual(circuits(20 * 60), [1, 1, 1]);
    assert.deepEqual(circuits(22 * 60), [0, 1, 1]);
    assert.deepEqual(circuits(23 * 60 + 30), [0, 0, 1]);
    assert.deepEqual(circuits(0), [0, 0, 0]);
});

test('滑動時間時各迴路漸變，午夜相接', () => {
    let prev = nightLevels(1439);
    for (let m = 0; m < 1440; m++) {
        const next = nightLevels(m);
        for (const k of Object.keys(next)) {
            assert.ok(next[k] >= 0 && next[k] <= 1, k);
            assert.ok(Math.abs(prev[k] - next[k]) < 0.15, k);
        }
        prev = next;
    }
});
