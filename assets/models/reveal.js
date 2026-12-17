import * as T from '../vendor/three/three.module.min.js';

// Render a hidden-line study from the actual geometry at the opening camera.
// One normal/depth pass keeps triangulation and occluded edges out of the drawing.
function outline(renderer, scene, camera, sky, ground) {
    const { width, height } = renderer.domElement;
    const target = new T.WebGLRenderTarget(width, height, {
        depthTexture: new T.DepthTexture(width, height),
        minFilter: T.NearestFilter,
        magFilter: T.NearestFilter,
    });
    const normals = new T.MeshNormalMaterial();
    const originals = new Map();
    const plane = new T.PlaneGeometry(2, 2);
    const ink = new T.ShaderMaterial({
        uniforms: {
            normals: { value: target.texture },
            depthMap: { value: target.depthTexture },
            pixel: { value: new T.Vector2(1 / width, 1 / height) },
            nearFar: { value: new T.Vector2(camera.near, camera.far) },
            ratio: { value: renderer.getPixelRatio() },
        },
        vertexShader: `
            varying vec2 st;
            void main() { st=uv; gl_Position=vec4(position.xy,0.,1.); }`,
        fragmentShader: `
            varying vec2 st;
            uniform sampler2D normals,depthMap;
            uniform vec2 pixel,nearFar;
            uniform float ratio;
            float distanceAt(vec2 uv) {
                float z=texture2D(depthMap,uv).r;
                return nearFar.x*nearFar.y/(nearFar.y-z*(nearFar.y-nearFar.x));
            }
            float edge(vec2 delta,vec3 n,float z){
                float change=abs(distanceAt(st+delta)-z)/z;
                float turn=length(n-texture2D(normals,st+delta).xyz);
                return max(smoothstep(.002,.013,change),smoothstep(.08,.49,turn));
            }
            void main() {
                vec4 normal=texture2D(normals,st);
                vec2 p=gl_FragCoord.xy/ratio;
                float z=distanceAt(st);
                vec2 h=vec2(pixel.x,0.)*ratio, v=vec2(0.,pixel.y)*ratio;
                float line=max(max(edge(h,normal.rgb,z),edge(v,normal.rgb,z)),
                               max(edge(-h,normal.rgb,z),edge(-v,normal.rgb,z))*.52);
                vec2 cell=abs(mod(p+24.,48.)-24.);
                float grid=1.-smoothstep(.25,1.,min(cell.x,cell.y));
                float dotMark=1.-smoothstep(.65,1.65,length(cell));
                vec3 base=mix(vec3(.019,.061,.084),vec3(.033,.17,.19),1.-length(st-.5));
                base+=vec3(.08,.38,.38)*(grid*.22+dotMark*.7);
                base+=vec3(.02,.11,.13)*normal.a*(normal.g+normal.r*.4);
                vec3 glow=vec3(.39,.94,.95);
                gl_FragColor=vec4(mix(base,glow,line*.94),1.);
            }`,
    });
    const drawing = document.createElement('canvas');
    drawing.width = width;
    drawing.height = height;
    drawing.className = 'model-drawing';
    const previous = { sky: sky.visible, ground: ground.visible };
    try {
        // Keep cut-out foliage perforated instead of drawing the backing quads.
        scene.traverse((mesh) => {
            if (!mesh.isMesh || mesh === sky || mesh === ground) return;
            const material = mesh.material;
            originals.set(mesh, material);
            mesh.material = material.alphaTest
                ? new T.MeshBasicMaterial({
                      map: material.map,
                      alphaTest: material.alphaTest,
                      side: material.side,
                  })
                : normals;
        });
        sky.visible = ground.visible = false;
        renderer.setRenderTarget(target);
        renderer.render(scene, camera);
        renderer.setRenderTarget(null);
        renderer.render(new T.Mesh(plane, ink), new T.Camera());
        drawing.getContext('2d').drawImage(renderer.domElement, 0, 0);
        return drawing;
    } finally {
        for (const [mesh, original] of originals) {
            if (mesh.material !== normals) mesh.material.dispose();
            mesh.material = original;
        }
        sky.visible = previous.sky;
        ground.visible = previous.ground;
        renderer.setRenderTarget(null);
        target.dispose();
        normals.dispose();
        ink.dispose();
        plane.dispose();
    }
}

export async function reveal(renderer, scene, camera, sky, ground, pose) {
    const live = renderer.domElement;
    const drawing = outline(renderer, scene, camera, sky, ground);
    const beam = document.createElement('div');
    beam.className = 'model-beam';
    live.before(drawing);
    live.after(beam);
    pose(1);
    document.body.classList.add('scanning');
    document.body.inert = true;
    const sweep = { duration: 1210, easing: 'cubic-bezier(.38,0,.28,1)', fill: 'both' };
    const wipe = [{ clipPath: 'inset(100% 0 0)' }, { clipPath: 'inset(0% 0 0)' }];
    const lines = drawing.animate(wipe, sweep);
    const ray = beam.animate([{ top: '100%' }, { top: '0%' }], sweep);
    const finish = live.animate(wipe, { ...sweep, delay: 480 });
    const afterglow = beam.cloneNode();
    afterglow.className += ' second';
    beam.after(afterglow);
    afterglow.animate([{ top: '100%' }, { top: '0%' }], { ...sweep, delay: 480 });
    window.frameElement.dispatchEvent(new Event('modelready'));
    try {
        await Promise.all([lines.finished, ray.finished, finish.finished]);
        beam.hidden = afterglow.hidden = true;
        // A brief real camera move hands the scene over to the orbit controls.
        await new Promise((resolve) => {
            const start = performance.now();
            function settle(now) {
                const t = T.MathUtils.clamp((now - start) / 680, 0, 1);
                pose(1 - t * t * (3 - 2 * t));
                if (t < 1) requestAnimationFrame(settle);
                else resolve();
            }
            requestAnimationFrame(settle);
        });
    } finally {
        finish.cancel();
        drawing.remove();
        beam.remove();
        afterglow.remove();
        document.body.classList.remove('scanning');
        document.body.inert = false;
    }
}
