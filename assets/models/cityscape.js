import * as T from '../vendor/three/three.module.min.js';

// One instanced silhouette layer in world space. The seed and window addresses
// stay fixed while the viewer orbits and the date/time sliders move.
export function addCityscape(sky, ground) {
    const { dusk, sunlight, warmth, twilight } = sky.material.uniforms;
    const uniforms = { dusk, sunlight, warmth, twilight };
    const blocks = [];
    let seed = 721;
    const random = () => (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296;
    for (let i = -19; i <= 19; i++) {
        for (let j = -19; j <= 19; j++) {
            const x = i * 38,
                z = j * 38;
            const radius = Math.hypot(x, z);
            if (radius < 114 || radius > 710 || random() < 0.21) continue;
            const district = 0.64 + 0.36 * Math.sin(i * 0.74 + j * 0.38) * Math.cos(j * 0.65);
            const h = Math.round(2 + radius * 0.049 * district * (0.32 + random() ** 2 * 1.1)) * 3.2;
            const w = 10 + random() * 14,
                d = 10 + random() * 14;
            const tint = random();
            function tier(width, depth, base, height) {
                blocks.push({ x, z, width, depth, base, height, tint });
            }
            tier(w, d, 0, h);
            if (random() < 0.74) {
                const step = h > 48 ? 4 + 8 * tint : 1.7;
                tier(w * (0.4 + 0.48 * tint), d * (0.86 - 0.42 * tint), h, step);
                if (h > 48 && tint < 0.52) {
                    tier(w * 0.38, d * 0.43, h + step, 4.3);
                    if (random() < 0.46) tier(0.85, 0.85, h + step + 4.3, 8 + random() * 9);
                }
            }
        }
    }
    const city = new T.InstancedMesh(
        new T.BoxGeometry(),
        new T.ShaderMaterial({
            uniforms,
            vertexShader: /* glsl */ `
        varying vec3 face, spot, size;
        varying vec2 st;
        varying float tone;
        void main() {
            vec3 center = instanceMatrix[3].xyz;
            size=vec3(instanceMatrix[0].x,instanceMatrix[1].y,instanceMatrix[2].z);
            vec3 p=center+position*size;
            // Sink the foreground into the ground as a low camera passes it.
            // The same envelope applies to every tier of a building.
            float range=length(center.xz-cameraPosition.xz);
            float clear=mix(length(cameraPosition.xz),0.,smoothstep(12.,90.,cameraPosition.y));
            p.y = mix(-1.,p.y,smoothstep(max(26.,clear-26.),max(90.,clear+72.),range));
            gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
            st=uv;
            spot=p;
            face=normal;
            tone=instanceColor.r;
        }`,
            fragmentShader: /* glsl */ `
        uniform vec3 sunlight;
        uniform float dusk, warmth, twilight;
        varying vec3 face, spot, size;
        varying vec2 st;
        varying float tone;
        float noiseAt(vec2 p) {
            vec3 v=fract(p.xyx*vec3(.1031,.1030,.0973));
            v+=dot(v,v.yzx+33.33);
            return fract((v.x+v.y)*v.z);
        }
        void main(){
            float range=distance(cameraPosition,spot);
            float farMix=smoothstep(125.,870.,range);
            float sun=max(0.,dot(face,sunlight));
            float base=smoothstep(0.,24.,spot.y);
            float facing=abs(face.z);
            vec3 paint=mix(vec3(.093,.193,.284),vec3(.41,.482,.49),tone);
            paint*=.65+.24*base+.15*facing;
            vec3 daylight=paint+mix(vec3(.26,.25,.215),vec3(.54,.247,.088),warmth)*sun;
            vec3 night=mix(vec3(.009,.018,.037),vec3(.043,.089,.166),.18*tone+.28*base+.14*facing);
            float span=mix(size.z,size.x,facing);
            float glazed=step(.66,tone);
            vec2 cell=st*vec2(max(1.,floor(span/(1.85+.55*tone))),max(1.,floor(size.y/2.9)));
            cell.x*=mix(1.,2.,glazed);
            vec2 aa=max(vec2(.015),.58*fwidth(cell));
            vec2 aperture=mix(vec2(.19+tone*.19,.224),vec2(.365,.38),glazed);
            vec2 pane=1.-smoothstep(aperture-aa,aperture+aa,abs(fract(cell)-.5));
            float windowMask=pane.x*pane.y*(1.-smoothstep(.58,1.25,max(aa.x,aa.y)));
            float mullion=smoothstep(.3-aa.x,.3+aa.x,abs(fract(cell.x)-.5));
            vec2 address=floor(cell)+floor(tone*932.);
            float lamp=noiseAt(address);
            float floorLight=noiseAt(vec2(address.y,tone));
            if(face.y>.5){
                float edge=min(min(st.x,1.-st.x)*size.x,min(st.y,1.-st.y)*size.z);
                daylight*=.85+.21*(1.-smoothstep(.28,.63,edge));
                night+=vec3(.011,.018,.023);
            } else if(size.y>3. && span>3.){
                daylight*=1.-windowMask*(.14+.21*lamp);
                daylight*=1.-glazed*(.14+.18*(1.-mullion));
                float side=min(st.x,1.-st.x)*span;
                float trim=1.-smoothstep(.17,.39,side);
                daylight+=vec3(.056,.059,.061)*trim;
                // Warm apartment lights and cooler offices switch on in small groups.
                float occupancy=.045+.28*twilight+.12*floorLight;
                occupancy+=glazed*(.48*floorLight-.28)*(1.4-twilight*.4);
                float lit=1.-smoothstep(occupancy-.06,occupancy+.06,lamp);
                float onAt=.07+.47*noiseAt(address.yx+17.);
                lit*=smoothstep(onAt,onAt+.38,dusk);
                vec3 glow=mix(vec3(.39,.66,1.),vec3(1.,.605,.246),smoothstep(.18,.62,floorLight));
                night+=glow*lit*(.024+.75*windowMask)*(.32+.59*floorLight)*(.65+.35*twilight);
                if(tone>.86) night+=vec3(.145,.259,.39)*trim*(.38+.62*twilight);
                float cornice=1.-smoothstep(.16,.62,(1.-st.y)*size.y);
                if(tone>.68 && size.y>30.) night+=vec3(.4,.247,.1)*cornice;
            }
            vec3 mist=mix(vec3(.675,.795,.864),vec3(.982,.623,.41),warmth*.72);
            vec3 darkMist=mix(vec3(.011,.026,.06),vec3(.091,.14,.244),twilight);
            daylight=mix(daylight,mist,.102+.70*farMix+.08*(1.-base));
            night=mix(night,darkMist,.026+.58*farMix);
            gl_FragColor=vec4(mix(daylight,night,dusk),1.);
            #include <colorspace_fragment>
        }`,
        }),
        blocks.length,
    );
    const matrix = new T.Matrix4(),
        color = new T.Color();
    blocks.forEach(({ x, z, width, depth, base, height, tint }, i) => {
        matrix.makeScale(width, height, depth).setPosition(x, base + height / 2, z);
        city.setMatrixAt(i, matrix);
        city.setColorAt(i, color.setScalar(tint));
    });
    city.name = '城市意象';
    // The introduction hides the sky group to isolate the architectural linework.
    sky.add(city);

    // A band of stylised park canopies softens the bases of the skyline.
    const groves = new T.InstancedMesh(
        new T.PlaneGeometry(2, 2),
        new T.ShaderMaterial({
            uniforms: { ...uniforms, foliage: sky.material.uniforms.clouds },
            vertexShader: /* glsl */ `
        varying vec2 leafUV;
        varying float tone, farMix;
        void main(){
            vec3 center=instanceMatrix[3].xyz;
            float range=length(center.xz-cameraPosition.xz);
            float clear=mix(length(cameraPosition.xz),0.,smoothstep(12.,90.,cameraPosition.y));
            float reveal=smoothstep(max(20.,clear-18.),max(65.,clear+45.),range);
            vec2 span=vec2(instanceMatrix[0].x,instanceMatrix[1].y);
            center.y*=reveal;
            vec4 v=viewMatrix*vec4(center,1.);
            v.xy+=position.xy*span*reveal;
            leafUV=position.xy;
            tone=instanceColor.r;
            farMix=smoothstep(60.,480.,distance(center,cameraPosition));
            gl_Position=projectionMatrix*v;
        }`,
            fragmentShader: /* glsl */ `
        uniform vec3 sunlight;
        uniform float dusk, warmth;
        uniform sampler2D foliage;
        varying vec2 leafUV;
        varying float tone, farMix;
        void main(){
            vec2 uv=leafUV*.5+tone*26.;
            vec3 detail=texture2D(foliage,uv).rgb-.5;
            float leaf=texture2D(foliage,uv*3.).b-.5;
            float radius=length(leafUV)+detail.b*.33+detail.g*.24+leaf*.21;
            if(radius>.775) discard;
            float light=dot(leafUV,(viewMatrix*vec4(sunlight,0.)).xy);
            vec3 paint=mix(vec3(.035,.104,.089),vec3(.211,.301,.136),tone);
            vec3 day=paint*(.72+.22*light+.38*leafUV.y-.41*radius+.47*detail.b+.36*leaf);
            day=mix(day,vec3(.54,.685,.767),.06+farMix*.73);
            day*=mix(vec3(1.),vec3(1.12,.9,.72),warmth);
            vec3 night=mix(vec3(.004,.011,.021),vec3(.041,.084,.14),farMix+.09*leafUV.y+.09*tone+detail.b*.07);
            gl_FragColor=vec4(mix(day,night,dusk),1.);
            #include <colorspace_fragment>
        }`,
        }),
        1500,
    );
    for (let i = 0; i < groves.count; i++) {
        const angle = random() * 2 * Math.PI;
        const radius = 82 + random() ** 1.55 * 76;
        const size = 2.6 + random() * 5;
        const height = size * (0.84 + random() * 0.65);
        matrix
            .makeScale(size, height, 1)
            .setPosition(radius * Math.cos(angle), height * 0.31, radius * Math.sin(angle));
        groves.setMatrixAt(i, matrix);
        groves.setColorAt(i, color.setScalar(random()));
    }
    sky.add(groves);
    // Keep real lighting, shadows and the cut-out for the creek on the existing
    // ground. Street grids and light pools fade in beyond the surveyed roads.
    ground.material.fog = false;
    ground.material.onBeforeCompile = (shader) => {
        Object.assign(shader.uniforms, { dusk, twilight, warmth, parkNoise: sky.material.uniforms.clouds });
        shader.vertexShader =
            'varying vec2 park;\n' +
            shader.vertexShader.replace(
                '#include <begin_vertex>',
                '#include <begin_vertex>\npark=vec2(position.x,-position.y);',
            );
        shader.fragmentShader =
            'varying vec2 park; uniform float dusk, twilight, warmth; uniform sampler2D parkNoise;\n' +
            shader.fragmentShader.replace(
                '#include <opaque_fragment>',
                /* glsl */ `
            float radius=length(park);
            vec2 local=abs(mod(park+19.,38.)-19.);
            float street=19.-max(local.x,local.y);
            float rim=smoothstep(80.,116.,radius);
            float lane=rim*(1.-smoothstep(2.5,3.1,street));
            float shade=sin(park.x*.27+park.y*.19)*cos(park.y*.17)*.04;
            shade+=sin(park.y*.077-park.x*.10)*.058;
            shade+=(texture2D(parkNoise,park*.025).b-.5)*.21;
            shade+=(texture2D(parkNoise,park*.24).b-.5)*.13;
            vec3 lawn=mix(vec3(.605,.787,.635),vec3(.465,.592,.589),rim);
            shade-=.16*rim*smoothstep(4.,13.,street);
            shade-=.155*smoothstep(70.,87.,radius)*(1.-smoothstep(105.,135.,radius));
            outgoingLight*=mix(lawn+shade,vec3(.46,.53,.58),lane);
            float lamps=length(vec2(street-3.5,mod(min(local.x,local.y)+4.75,9.5)-4.75));
            outgoingLight+=dusk*rim*vec3(1.,.53,.16)*(.46+.54*twilight)
                *(.035*exp(-lamps*.48)+.65*exp(-lamps*lamps*5.));
            float fade=smoothstep(80.,650.,distance(vec3(park.x,0.,park.y),cameraPosition));
            vec3 air=mix(vec3(.675,.795,.864),vec3(.982,.623,.41),warmth*.72);
            vec3 evening=mix(vec3(.011,.026,.06),vec3(.091,.14,.244),twilight);
            outgoingLight=mix(outgoingLight,mix(air,evening,dusk),fade*.75);
            #include <opaque_fragment>`,
            );
    };
}
