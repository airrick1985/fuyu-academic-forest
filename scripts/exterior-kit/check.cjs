// Usage: node scripts/exterior-kit/check.cjs model.glb [offline.html]
const fs = require('node:fs');
const validator = require('gltf-validator');

async function check(file, preview) {
    const bytes = fs.readFileSync(file);
    const { issues, info } = await validator.validateBytes(new Uint8Array(bytes));
    const embedded = preview ? fs.readFileSync(preview).includes(bytes.toString('base64')) : null;
    console.log(JSON.stringify({
        errors: issues.numErrors, warnings: issues.numWarnings,
        triangles: info?.totalTriangleCount, draws: info?.drawCallCount,
        bytes: bytes.length, embedded,
        issues: issues.messages.filter(m => m.severity <= 1).slice(0, 5)
    }));
    if (issues.numErrors || embedded === false) process.exitCode = 1;
}
check(...process.argv.slice(2)).catch(err => { console.error(err.message); process.exitCode = 1; });
