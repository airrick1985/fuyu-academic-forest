// Run with node --test scripts/xuesen/solar.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { sunPosition, daylight, skylight, sunlight, taipeiNow } from '../../js/solar.js';

test('Taiwan civil time across leap day and year rollover', () => {
    assert.deepEqual(taipeiNow(Date.UTC(2028, 1, 28, 16)), { date: Date.UTC(2028, 1, 29), minute: 0 });
    assert.deepEqual(taipeiNow(Date.UTC(2026, 11, 31, 16)), { date: Date.UTC(2027, 0, 1), minute: 0 });
});

test('Hsinchu solstices at 12:00 UTC+8, checked against PyEphem without refraction', () => {
    for (const [month, az, el, rise, set] of [
        [5, 201.5051, 88.5502, 307, 1128],
        [11, 181.8944, 41.7517, 396, 1032],
    ]) {
        const date = Date.UTC(2026, month, 21);
        const p = sunPosition(date, 720);
        assert.ok(Math.abs(p.azimuth - az) < 0.1);
        assert.ok(Math.abs(p.elevation - el) < 0.02);
        const events = daylight(date);
        assert.ok(Math.abs(events[0] - rise) <= 1 && Math.abs(events[1] - set) <= 1);
        assert.ok(sunPosition(date, 480).east > 0 && sunPosition(date, 960).east < 0);
    }
});

test('Continuous unit direction, no direct light below horizon, even at midnight', () => {
    const date = Date.UTC(2026, 5, 21);
    let prev = sunlight(date, 0);
    for (let m = 1; m <= 1440; m++) {
        const p = sunlight(date, m);
        assert.ok(Math.abs(Math.hypot(p.east, p.north, p.up) - 1) < 1e-9);
        assert.ok(Math.hypot(p.east - prev.east, p.north - prev.north, p.up - prev.up) < 0.0045);
        if (p.up <= 0) assert.equal(p.strength, 0);
        else assert.ok(p.strength > 0);
        prev = p;
    }
    const next = sunlight(Date.UTC(2026, 5, 22), 0);
    for (const k of ['east', 'north', 'up']) assert.ok(Math.abs(prev[k] - next[k]) < 1e-12);
});

test('Simulation off: no direct sun or warmth, only plain day or night', () => {
    const date = Date.UTC(2026, 5, 21);
    for (const [minute, dusk] of [[540, 0], [1080, 0], [1200, 1]]) {
        const p = skylight(sunlight(date, minute));
        assert.deepEqual([p.strength, p.warmth, p.dusk, p.fill], [0, 0, dusk, 1 - dusk]);
        assert.ok(p.up < 0);
    }
});
