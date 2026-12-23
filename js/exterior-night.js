// 學森 2026-06-03 都審 P3-2-10. Fade across each changeover on the
// minute slider. After midnight retain only the entrance and safety lighting.
export function nightLevels(minute = 1200) {
    const fade = (at) => {
        const x = Math.min(1, Math.max(0, (minute - at + 5) / 10));
        return x * x * (3 - 2 * x);
    };
    const start = fade(18 * 60);
    const late = fade(21 * 60);
    const quiet = fade(23 * 60);
    const end = fade(1440 - 6);
    return {
        balcony: start * (1 - late),
        screen: start * (1 - quiet),
        crown: start * (1 - end),
        // Allow the astronomical dusk gradient even before the 18:00 switch-on.
        sky: fade(4 * 60 + 40) * (1 - 0.66 * late) * (1 - quiet),
    };
}

// All distances in the following masks use the same CAD axes and 1F datum
// as scripts/xuesen/build.py. No dependence on the viewer's orbit or map zoom.
export const nightFunctions = /* glsl */ `
uniform vec3 xsCircuits; // balcony, screens, crown
uniform sampler2D xsGarden; // Path lights, tree lights
float xsPool(float distanceToLight, float radius) {
    float t = distanceToLight / radius;
    return exp(-t*t);
}
float xsFloor(float z) {
    float height = z > 33. ? 3.3 : 3.2;
    return 33. + floor((z-33.)/height+.5)*height;
}
`;

const blades = /* glsl */ `
    // The original GLB has six thin emissive strips. Replace them with the
    // five four-lamp clusters of 01n.jpg, lighting both faces of each fin.
    if (z < 45.35) outgoingLight -= totalEmissiveRadiance * xsNight;
    bool front = p.x > 14.9 && abs(p.y) < 7.6;
    bool side = p.y > 14. && abs(p.x-5.46) < 3.91;
    if (z > 8.5 && z < 45.35 && (front || side)) {
        float u = front ? abs(p.y - (p.y<0. ? -5.665 : 5.95)) : abs(p.x-5.46);
        float dx = front ? min(abs(u-.39),abs(u-1.17)) : abs(u-3.36);
        float dy = abs(mod(z-14.6+3.2,6.4)-3.2);
        if (z < 11.4) dy = abs(z-14.6);
        if (z > 37.) dy = abs(z-40.4);
        float beam = xsPool(dx,.087)*xsPool(dy,.43);
        float spill = xsPool(dx,.152)*xsPool(dy,.87);
        outgoingLight += xsNight*xsCircuits.y*(vec3(1.,.43,.13)*beam*2.7
            + vec3(.36,.095,.031)*spill + vec3(.022,.010,.006));
    }
    if (front && z<7.395 && abs(p.y)>5.1) {
        // 01n.jpg: the three fins either side of the portal are washed from
        // the top, fading towards the planting.
        outgoingLight += xsNight*vec3(.66,.41,.165)*(.1+.9*smoothstep(-.5,7.6,z));
    }
    if (z >= 45.35) {
        float up = max(0.,z-46.2);
        outgoingLight -= totalEmissiveRadiance * xsNight*(1.-xsCircuits.z);
        if ((p.x>14.6 && abs(p.y)<3.5) || (p.y>13.5 && abs(p.x-5.46)<2.6))
            outgoingLight += xsNight*xsCircuits.z*vec3(1.,.78,.55)*.79*exp(-up*.47);
    }
`;

// 01L.jpg and 01n.jpg: the tiled walls round the ramp in the light of the
// lamps in its ceiling, brightest right below them.
const ramp = /* glsl */ `
    if (z < 3.31 && p.x>5.6 && p.x<14.05 && p.y>5.3 && p.y<13.9) {
        float spread = .54+.19*(3.3-z);
        float spot = xsPool(abs(mod(p.y-6.02,2.71)-1.355),spread);
        if (p.x > 5.9) spot = .35;
        outgoingLight += xsNight*diffuseColor.rgb*vec3(2.4,1.55,.92)*(.23+spot)*(.77-.079*z);
    }
`;

const balcony = (metal) => /* glsl */ `
    // Only inside the edge beams: the glass, metal band and tile in front of
    // them face away from the downlights.
    bool east = p.x>11.25 && p.x<14.75 && abs(p.y-.155)<3.94 && z>10.56;
    bool north = p.y>13.1 && p.y<14. && abs(p.x-5.46)<2.76 && z>4.18;
    bool west = p.x< -14.3 && p.x> -15.1 && abs(p.y+4.5)<2.76 && z>4.18;
    if (z<46.21 && (east || north || west)) {
        // N and W lamps sit in the dropped ceiling, 82 cm under the slab, one
        // per unit 35 cm in from the bay's left end seen from outside. The SE
        // ones are in the soffit of the 80 cm edge beam at the same height.
        // The lower part of each storey keeps the floor pool of the old lamps.
        float u = abs(p.y-.15), s = north ? p.x-5.46 : p.y+4.5, f = xsFloor(z+.56);
        float dy = f-(f>z ? .82 : .26)-z;
        float dx = east ? min(abs(u-.965),abs(u-2.8)) : min(abs(s+.85),abs(s-2.35));
        float bounce = xsPool(dx,.63+max(0.,dy)*.34)*xsPool(dy-.42,.94);
        float cone = xsPool(dx,.32)*xsPool(dy,.52);
        outgoingLight += xsNight*xsCircuits.x*vec3(1.,.633,.36)*(.135*bounce+.103*cone)*${metal ? '.11' : '1.'};
    }
`;

const guard = /* glsl */ `
    // The glass runs from 59 cm below the floor to 1.25 m. The SW planter
    // ledge has no downlights.
    float s = p.x< -14. ? p.y+4.5 : p.x-5.46;
    float lamp = p.x>14. ? abs(abs(p.y-.15)-.965) : min(abs(s+.85),abs(s-2.35));
    float reflection = smoothstep(-.55,1.25,z-xsFloor(z));
    vec3 skyTint = p.x>14. ? mix(vec3(.38,.22,.14),vec3(.23,.236,.29),smoothstep(10.,39.,z))
                           : vec3(.076,.107,.17);
    float softbox = p.y< -13. ? 0. : xsPool(lamp,.7);
    outgoingLight += xsNight * (.4+.6*reflection) *
        (skyTint*(.18+.82*xsCircuits.x)+vec3(.097,.069,.05)*softbox*xsCircuits.x);
`;

const entry = /* glsl */ `
    // Light behind the inset fanlight and double doors, retaining the
    // reflection and the gasket at the edge of the glass.
    float light = .4+.65*xsPool(p.y-.15,1.24);
    float falloff = xsPool(xsPosition.y-(xsPosition.y>4.5 ? 6.27 : 2.35),1.38);
    outgoingLight += xsNight*seal*vec3(1.,.48,.23)*light*(.21+.84*falloff)
        *mix(.58,1.,smoothstep(.03,.42,rim))*(.62+.45*smoothstep(3.6,5.,xsPosition.y));
`;

const flood = /* glsl */ `
    if (p.x>13.6 && abs(p.y)<7.8 && z<8.6) {
        float r = abs(p.y-.155);
        float base = xsPool(r-2.13,.85)*xsPool(z-1.,3.6);
        float wash = xsPool(r-5.98,1.95)*xsPool(z-7.92,3.37);
        outgoingLight += xsNight*vec3(1.,.69,.4)*(.35*base+.58*wash);
    }
    if (p.y>13.3 && p.x>3.3 && z<3.3) {
        float wash = xsPool(p.x-5.8,1.57)*xsPool(p.y-14.7,2.4);
        outgoingLight += xsNight*vec3(1.,.76,.56)*wash*.84;
    }
`;

// The garden on the W and S side and the round table towards the creek, in
// plan metres. No drawing has lights for it: these are placed by eye, low along
// the paths, the deck and the pebble walls, and at the foot of the trees. The
// standing stone in the pool has none, and its material takes none of this.
// The third number is the height of the ground.
const pathLights = [
    // Stepping stones from the plaza to the round table, and their W branch
    [-18.6, -4.2, -0.2], [-19.5, -2.3, -0.15], [-18.9, -0.6, -0.23], [-20.2, 0.8, -0.23], [-18.7, 1.9, -0.23], [-18.6, 3.7, -0.23], [-16.7, 3.9, -0.23], [-16.2, 5.6, -0.23],
    [-14.6, 5.6, -0.23], [-13.8, 7.4, -0.23], [-21.7, 0.5, -0.23], [-23.4, 0, -0.23], [-10, 11.3, -0.2], [-8.4, 12.5, -0.23],
    // Path up to the deck, and round the deck
    [-25.3, -1.2, 0.1], [-26.9, -3.1, 0.38], [-28.7, -2.9, 0.38], [-29.1, -5, 0.38], [-30.6, -6.3, 0.38], [-29.2, -7.7, 0.38], [-31.7, -9, 0.38], [-32.7, -10.9, 0.38],
    [-31.8, -12.4, 0.38], [-29.7, -13.1, 0.37], [-28.2, -13.8, 0.38], [-25.8, -13.4, 0.38], [-27, -8.4, 0.38], [-26, -9.7, 0.38], [-25.6, -11.5, 0.38],
    // Pebble walls beside the pool and the plaza
    [-23.8, -2, 0], [-24.1, -4.1, 0.31], [-24.4, -7.2, 0.38], [-24.3, -8.9, -0.23], [-24.6, -12.6, -0.15], [-23.7, -14.6, -0.15], [-22.2, -16.4, -0.23],
    // Plaza and the walk along the S side
    [-20.4, -5.6, -0.23], [-18.5, -8.6, -0.15], [-18.8, -11.6, -0.15], [-17.7, -14.3, -0.12], [-15.6, -15.8, -0.04], [-12, -17.2, -0.07], [-8, -15.9, -0.07], [-4, -17.2, -0.07],
    [0, -15.9, 0.01], [4, -17.2, -0.07], [8, -15.9, 0.01], [12, -17.2, -0.07],
    // Round table, the tree beside it and the walk to the building
    [-12.2, 8.5, -0.16], [-11, 10.1, -0.16], [-9, 9.4, -0.16], [-9.6, 6.9, -0.14], [-8.3, 9.2, -0.14], [-6, 9.6, -0.14], [-7.1, 11.3, -0.14], [-5.5, 7, -0.23], [-5.5, 11.8, -0.2],
];
const treeLights = [
    [-17.7, 2.7], [-21, 1.4], [-18.4, 0], [-19.9, -2.9], [-17.4, -4.7], [-22.3, -1], [-25.1, -3.1], [-31.6, -6.3], [-24.9, -7.4],
    [-30.5, -10.9], [-34.4, -13.6], [-34.5, -9.1], [-25.6, -14.4], [-27.3, -16.4], [-23.7, -16.8], [-16.4, -7.8], [-18.1, -10.8],
    [-17.6, -13.7], [-14.4, 7.6], [-12.4, 10.1], [-9.5, 12.3], [-7.3, 10.4],
    [-14, -14.9], [-10, -14.9], [-6, -14.9], [-2, -14.9], [1.6, -14.1], [6, -14.1], [9.6, -14.1], [13.6, -14.1],
    [-19.9, -17.7], [-15.9, -17.7], [-11.9, -17.7], [-7.9, -17.7], [-3.9, -17.7], [0.1, -17.7], [4.1, -17.7], [8.1, -17.7], [12.1, -17.7],
];
const pathReach = 0.85, treeReach = 1.25;
const site = { x: -38, y: -21, width: 54, height: 37, cell: 0.2 };

// One look-up in a map of the garden instead of a light for each: the number
// of them costs nothing, and the rest of the model is not lit through walls.
export function gardenMap(THREE) {
    const w = Math.round(site.width / site.cell), h = Math.round(site.height / site.cell);
    const light = new Float32Array(w * h * 2);
    const add = (lamps, reach, channel) => {
        for (const [x, y] of lamps) {
            const u = (x - site.x) / site.cell - 0.5, v = (y - site.y) / site.cell - 0.5, r = (2.4 * reach) / site.cell;
            for (let j = Math.max(0, Math.ceil(v - r)); j <= Math.min(h - 1, v + r); j++)
                for (let i = Math.max(0, Math.ceil(u - r)); i <= Math.min(w - 1, u + r); i++)
                    light[(j * w + i) * 2 + channel] += Math.exp(-((i - u) ** 2 + (j - v) ** 2) * (site.cell / reach) ** 2);
        }
    };
    add(pathLights, pathReach, 0);
    add(treeLights, treeReach, 1);
    const map = new THREE.DataTexture(Uint8Array.from(light, (v) => Math.min(1, v) * 255), w, h, THREE.RGFormat);
    map.minFilter = map.magFilter = THREE.LinearFilter;
    map.unpackAlignment = 1;
    map.needsUpdate = true;
    return map;
}

const garden = (leaf) => /* glsl */ `
    if (p.x<15. && z<9.) {
        vec2 lit = texture2D(xsGarden, (p-vec2(${site.x}.,${site.y}.))/vec2(${site.width}.,${site.height}.)).rg;
        float low = lit.r*xsPool(z-.1,${leaf ? '1.1' : '.8'});
        // The beam of a tree light opens on its way up, and fades in the crown.
        float up = max(0.,z), beam = pow(lit.g,1./(1.+.42*up))/(1.+.055*up*up);
        outgoingLight += xsNight*diffuseColor.rgb*(${
            leaf
                ? 'vec3(1.5,1.08,.52)*(low*.31+beam*.29)+vec3(.04,.047,.046)'
                : 'vec3(1.3,.84,.42)*(low*.95+lit.g*xsPool(z,1.)*.1)+vec3(.012,.014,.017)'
        });
    }
`;

const planting = /* glsl */ `
    if (p.x>14.) {
        float d = length(vec2((p.x-17.7)*.76,mod(p.y-4.29,4.)-2.));
        float front = xsPool(d,1.85)*xsPool(z-1.15,2.55);
        float path = xsPool(abs(p.y)-2.73,1.18)*xsPool(mod(p.x-21.21,4.)-2.,1.54);
        outgoingLight += xsNight*diffuseColor.rgb*vec3(1.82,1.39,.57)*(front+path*xsPool(z,2.2));
    }
`;

export function nightShader(name) {
    let effect = '';
    switch (name) {
        case 'Interior glass':
            effect = 'outgoingLight -= totalEmissiveRadiance*.73*(1.-coat)*seal*xsNight;';
            break;
        case 'Lobby glazing':
            effect = entry;
            break;
        case 'Smoked balustrade':
            effect = guard;
            break;
        case 'Bronze blades':
        case 'Crown uplight':
            effect = blades;
            break;
        case 'Recessed lamps':
        case 'Soffit splash':
            effect = 'if (z>4.2) outgoingLight *= mix(1.,.035+.965*xsCircuits.x,xsNight);';
            break;
        case 'Champagne bronze':
            effect =
                flood +
                `
                if (z>4.2 && z<46.2 && (p.x>13.9 || p.y>13.25)) {
                    float edge = p.y>13.25 ? abs(abs(p.x-5.46)-6.05) : abs(abs(p.y)-9.24);
                    outgoingLight += xsNight*xsCircuits.y*vec3(.51,.215,.071)*
                        xsPool(edge,.24)*(.06+.9*exp(-(z-(p.x>13.9 ? 6.9 : 4.2))*.103));
                }
            `;
            break;
        case 'Ivory ceramic':
            effect = `
                // Warm ambient bounce only on the sunset-facing tile.
                vec3 surface = normalize(cross(dFdx(xsPosition),dFdy(xsPosition)));
                float sunset = max(0.,dot(surface,vec3(.84170,0.,.53995)));
                outgoingLight += xsNight*xsCircuits.x*vec3(.134,.071,.038)*sunset*diffuseColor.rgb;
            `;
            break;
        case 'Honed stone':
            effect = flood + garden(false);
            break;
        case 'Banded granite':
        case 'Entrance stone':
        case 'Stone pavers':
        case 'Garden stepping stones':
        case 'Garden gravel':
        case 'Garden cut stone':
        case 'Rock-face tile':
        case 'Drain covers':
        case 'Garden rock':
        case 'Rubble wall':
        case 'Pool coping':
        case 'Deck boards':
            effect = garden(false);
            break;
        case 'Lawn':
        case 'Hedges':
            effect = garden(true);
            break;
        case 'Lobby marble':
            // The piers stay grey beside the lit fins.
            effect = flood.replace('.58*wash', '.16*wash');
            break;
        case 'Site asphalt':
            // Soft reflected light where the pedestrian walk and driveway
            // meet the street. Other areas retain the blue ambient light.
            effect = `
                float foot = xsPool(p.x-41.,4.7)*xsPool(p.y+1.,3.8);
                float drive = xsPool(p.x-14.,5.)*xsPool(p.y-24.,3.6);
                outgoingLight += xsNight*(vec3(.016,.021,.027)+vec3(.068,.042,.019)*(foot+drive));
            `;
            break;
        case 'Basalt':
            effect = `
                if (p.x>5.6 && p.y>5.3) outgoingLight += xsNight*vec3(.18,.115,.072)*
                    xsPool(p.x-10.,4.5)*xsPool(p.y-12.,4.2);
            `;
            break;
        case 'Graphite tile':
            effect = ramp;
            break;
        case 'Insulated glass':
        case 'Graphite flute':
        case 'Reveals':
        case 'Aluminium':
            break;
        default:
            if (name !== 'Bark' && !/^(T\d+ |Planting )/.test(name)) return '';
            effect = planting + garden(true);
    }
    if (['Interior glass', 'Insulated glass', 'Graphite tile', 'Graphite flute', 'Reveals', 'Aluminium'].includes(name))
        effect += balcony(name === 'Aluminium');
    return `
    if (xsNight > 0.) {
        vec2 p = mat2(.84170,.53995,.53995,-.84170)*xsPosition.xz;
        float z = xsPosition.y-1.;
        ${effect}
    }`;
}

// The 13 cm downlights become subpixel at the whole-building distance.
// One depth-tested batch adds a soft corona, anchored under the actual edge
// beams (A3) and dropped ceilings (N and W living room balconies).
export function balconyLamps(THREE, uniforms) {
    const positions = [];
    const lamp = (x, y, z, drop = 0.83) =>
        positions.push(0.8417 * x + 0.53995 * y, z + 1 - drop, 0.53995 * x - 0.8417 * y);
    for (let floor = 1; floor <= 13; floor++) {
        const h = floor <= 9 ? 4.2 + 3.2 * floor : 33 + (floor - 9) * 3.3;
        for (const s of [-0.85, 2.35]) {
            lamp(-14.95, -4.5 + s, h);
            if (floor >= 2) lamp(5.46 + s, 13.84, h);
        }
        for (const sign of [-1, 1]) if (floor >= 3) lamp(14.465, 0.15 + sign * 0.965, h);
    }
    return coronas(THREE, uniforms, positions, 0.47, 5, 'xsCircuits.x');
}

// The path lights of the garden are set in the ground. By day there is nothing to see of them: no drawing shows them.
export function gardenLamps(THREE, uniforms) {
    const positions = pathLights.flatMap(([x, y, z]) => [0.8417 * x + 0.53995 * y, z + 1.08, 0.53995 * x - 0.8417 * y]);
    return coronas(THREE, uniforms, positions, 0.34, 2, '.7');
}

function coronas(THREE, uniforms, positions, width, least, strength) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    const material = new THREE.ShaderMaterial({
        uniforms: { xsNight: uniforms.xsNight, xsCircuits: uniforms.xsCircuits, pixels: { value: 1 } },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        clipping: true, // The lamps over an open floor go with its ceiling
        vertexShader: `
            #include <clipping_planes_pars_vertex>
            uniform float pixels;
            void main() {
                vec4 mvPosition = modelViewMatrix*vec4(position,1.);
                #include <clipping_planes_vertex>
                mat4 vp = projectionMatrix*modelViewMatrix;
                gl_Position = vp*vec4(position,1.);
                float scale = length(vec3(vp[0].y,vp[1].y,vp[2].y));
                gl_PointSize = clamp(${width.toFixed(2)}*pixels*scale/gl_Position.w, ${least}., 96.);
            }`,
        fragmentShader: `
            #include <clipping_planes_pars_fragment>
            uniform float xsNight;
            uniform vec3 xsCircuits;
            void main() {
                #if NUM_CLIPPING_PLANES > 0
                    // Its corona hangs under the ceiling, so under a level cut the open floor loses its own as well.
                    bool level = (transpose(mat3(viewMatrix))*clippingPlanes[0].xyz).y < -.9;
                    if (clippingPlanes[0].w-dot(vClipPosition, clippingPlanes[0].xyz) < (level ? 1. : 0.)) discard;
                #endif
                vec2 p=gl_PointCoord-.5;
                float r=dot(p,p);
                vec3 glow=vec3(1.,.93,.81)*exp(-205.*r)+vec3(.48,.236,.086)*exp(-23.*r);
                gl_FragColor=vec4(glow,xsNight*${strength});
            }`,
    });
    const lights = new THREE.Points(geometry, material);
    const size = new THREE.Vector2();
    lights.onBeforeRender = (renderer) => {
        material.uniforms.pixels.value = renderer.getDrawingBufferSize(size).y;
    };
    lights.visible = false;
    lights.renderOrder = 2;
    return lights;
}
