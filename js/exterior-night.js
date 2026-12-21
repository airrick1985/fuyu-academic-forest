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
            effect = flood;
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
            effect = planting;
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
                gl_PointSize = clamp(.47*pixels*scale/gl_Position.w, 5., 96.);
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
                gl_FragColor=vec4(glow,xsNight*xsCircuits.x);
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
