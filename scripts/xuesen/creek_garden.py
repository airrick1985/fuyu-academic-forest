"""ANXI 20260414 1F, in site metres. DWG origin (66122.9787, -6025.5282) cm."""

import itertools
import json
import random
from math import ceil, cos, pi, sin
from pathlib import Path

import numpy as np
import shapely
from mesh import face, prism
from shapely import LineString, Point, Polygon, box, union_all
from shapely.affinity import scale
from shapely.ops import substring

cad = json.loads(Path(__file__).with_suffix(".json").read_text())
path = Polygon(cad["path"])
landing = Polygon(cad["upper"])
table_centre = Point(-10.4655, 8.4868)
tree_centre = Point(-7.1875, 9.9749)
terrace = table_centre.buffer(2.1)
tree_well = tree_centre.buffer(1.5)
steps = [Polygon(q) for q in cad["steps"]]
route = LineString([(-16.29,4.8), *(steps[i].centroid for i in (0,1,2,10,3,4,5,6))])
spur = LineString([steps[i].centroid for i in (7,8,9,11,12)])
trail = route.buffer(.48).union(spur.buffer(.46)).union(tree_well.buffer(.30)).difference(path)
clear = union_all([trail, path, landing, terrace, tree_well])


def deck_link(deck, plaza):
    # Extend the two ends to the actual sampled curves, keeping the CAD joints.
    q = cad["link"]
    gross = Polygon([(-26.4,-9.926),*q[:6],(-24.55,-10.43),(-24.65,-11.335),*q[6:],(-26.42,-10.71)])
    link = gross.difference(deck.union(plaza))
    seams = []
    for a,b in cad["seams"]:
        line = scale(LineString([a,b]),1.2,1.2)
        seams.append(line.buffer(.006))
    panels = shapely.get_parts(link.difference(union_all(seams)))
    assert len(panels)==4
    return link, sorted(panels,key=lambda p:p.centroid.x)


def boulder(material, outline, base, rng):
    poly = shapely.orient_polygons(Polygon(outline))
    c = poly.centroid
    h = .62 * poly.area**.5
    prev = None
    # The colour plan draws these as warm ochre boulders, unlike the grey pool bank.
    shade = rng.uniform(.77,1.05)
    def warm(v):
        return [(min(1,v),min(1,v)*.85,min(1,v)*.58)]*4
    for radius, rise in [(.92,-.12),(1,.30),(.72,.81),(.43,1)]:
        ring = [(c.x+(x-c.x)*radius+.09*rise*h,c.y+(y-c.y)*radius,
                 base+h*(rise+rng.uniform(-.075,.075))) for x,y in outline_points(poly)]
        if prev:
            for j,b in enumerate(ring):
                face(material,[prev[j-1],prev[j],b,ring[j-1]],warm(shade*rng.uniform(.79,1.05)))
        prev = ring
    for i,b in enumerate(ring):
        face(material,[ring[i-1],b,(c.x+.08*h,c.y,base+1.06*h)],warm(shade)[:3])


def outline_points(poly):
    return list(poly.exterior.coords)[:-1]


def border(centre,r,n,stone,joint):
    # 30 cm radial edging. Keep the mortar below the cut stones.
    prism(joint,centre.buffer(r).difference(centre.buffer(r-.30)), -.247,-.17, underside=False)
    def point(i,rad):
        a = i*2*pi/n
        return centre.x+rad*cos(a),centre.y+rad*sin(a)
    for i in range(n):
        a,b=i+.025,i+.975
        p=Polygon([point(a,r),point(b,r),point(b,r-.30),point(a,r-.30)])
        prism(stone,p,-.175,-.143,.8+.14*sin(i*4.25)**2,underside=False)


def soft_top(material,shape,height,edge):
    """Stone top with a quarter-round arris of radius `edge`, for a shape with rounded corners."""
    ring = np.array(shapely.orient_polygons(shape).exterior.coords)[:-1]
    ring = ring[np.hypot(*(ring-np.roll(ring,1,0)).T)>1e-4]
    ahead = np.roll(ring,-1,0)-ring
    ahead /= np.hypot(*ahead.T)[:,None]
    before = np.roll(ahead,1,0)
    inward = np.column_stack((-(ahead+before)[:,1],(ahead+before)[:,0]))
    # Mitred, so that the straight sides stay parallel.
    inward /= (1+(ahead*before).sum(1))[:,None]
    def at(turn):
        z = height-edge+edge*sin(turn)
        return [(x,y,z) for x,y in ring+inward*edge*(1-cos(turn))]
    turns = [pi/2*k/4 for k in range(5)]
    for a,b in itertools.pairwise(turns):
        low,high = at(a),at(b)
        for i in range(len(ring)):
            pts = [low[i-1],low[i],high[i],high[i-1]]
            face(material,pts,.85,[(x/2.4,(y+z)/2.4) for x,y,z in pts])
    prism(material,Polygon([q[:2] for q in at(pi/2)]),height-.001,height,.85,walls=False,underside=False)


def rock_tiles(tile, joint, shape, cells, bottom, top, rng):
    """30 x 60 cm rock-face tiles, cut to `shape`, on a base with tiled edges."""
    prism(tile, shape, bottom, top - 0.012, 0.80, underside=False)
    prism(joint, shape.buffer(-0.004, join_style=2), top - 0.012, top - 0.007, walls=False, underside=False)
    for cell in cells:
        for part in shapely.get_parts(cell.buffer(-0.0025, join_style=2).intersection(shape)):
            if part.geom_type == "Polygon" and part.area > 1e-4:
                prism(tile, part, top - 0.012, top, rng.uniform(0.88, 1.0), underside=False)


def abreast(shape, across):
    """Three tiles side by side, their joints square to the unit vector `across`."""
    (x, y), (u, v) = shape.centroid.coords[0], across

    def at(s, t):
        return x + u * s - v * t, y + v * s + u * t

    return [Polygon([at(a, -2), at(b, -2), at(b, 2), at(a, 2)]) for a, b in [(-2, -.15), (-.15, .15), (.15, 2)]]


def furnish(paver,slab,rock,path_mat,gravel,joint,black,link,panels,tile,lift=0):
    rng, rng_tiles = random.Random(414), random.Random(1223)
    prism(joint,link,-.25,-.165,underside=False)
    # Four treads climb from the plaza to the deck, west panel highest. About 36 cm
    # deep and 90 wide, each takes three rock-face tiles.
    rise = lift/5
    for i,piece in enumerate(panels):
        ring = list(piece.minimum_rotated_rectangle.exterior.coords)
        a,b = max(itertools.pairwise(ring),key=lambda e:Point(e[0]).distance(Point(e[1])))
        d = Point(a).distance(Point(b))
        cells = abreast(piece,((b[0]-a[0])/d,(b[1]-a[1])/d))
        rock_tiles(tile,joint,piece,cells,-.17,-.15+lift-rise*(i+1),rng_tiles)
    for outline in cad["rocks"]:
        # Boulders west of the wall line bed into the top of the terrace.
        on_terrace = Polygon(outline).centroid.x < -25.05
        boulder(rock,outline,lift-.42 if lift and on_terrace else -.214,rng)
    for outline in cad["stools"]:
        prism(path_mat,Polygon(outline),-.17+lift,.28+lift,underside=False)

    # Continuous gravel from the pool to the table and the service path.
    prism(gravel,trail.difference(terrace.union(tree_well)),-.26,-.201,underside=False)
    for p in steps:
        prism(path_mat,p,-.22,-.154,rng.uniform(.88,1.07),underside=False)
    border(table_centre,2.1,108,slab,joint)
    border(tree_centre,1.5,72,slab,joint)
    prism(gravel,table_centre.buffer(1.8),-.25,-.163,1.17,underside=False)
    prism(gravel,tree_centre.buffer(1.2),-.25,-.191,.93,underside=False)
    for outline in cad["treeRocks"]:
        boulder(rock,outline,-.196,rng)
    for i,q in enumerate([cad["table"],*cad["seats"]]):
        # Corners rounded in plan and along the top edge, as asked for by the client.
        top=Polygon(q).buffer(0)
        r,edge,height = (.24,.04,.59) if not i else (.085,.03,.27)
        top=top.buffer(-r).buffer(r,quad_segs=7)
        prism(rock,scale(top,.62,.62),-.19,height-.11,.78,underside=False)
        prism(rock,top,height-.11,height-edge,.96)
        soft_top(slab,top,height,edge)

    # GL+80 at the walkway, 30 x 60 cm stones, DN1 slot drain.
    prism(joint,path,-2.18,-.216,underside=False)
    prism(paver,path,-.216,-.2,underside=False)
    prism(black,box(-5.3875,5.575,-3.9375,5.775),-.21,-.196,underside=False)
    for j in range(24):
        x=-5.38+.06*j
        prism(path_mat,box(x,5.58,x+.027,5.77),-.20,-.191,underside=False)
    # The upper turn is the first step down to the two lower flights.
    prism(paver,landing,-2.18,-.35,.95,underside=False)
    for line in [[(-8.00,12.592),(-6.76,13.605)],[(-6.76,13.605),(-7.6724,14.7207)]]:
        prism(path_mat,LineString(line).buffer(.09,cap_style='flat').intersection(landing),-.36,-.345,underside=False)
    # Handrail returns against the service pier, clear of the garden path.
    rail=[(-6.76,13.51),(-6.036,14.10),(-4.6875,14.10)]
    for p in rail:
        prism(black,Point(p).buffer(.026,quad_segs=3),-.22,.692,underside=False)
    line=LineString(rail)
    prism(black,line.buffer(.022,join_style=2,cap_style='square'),.674,.72)
    # Upright bars on a bottom rail, less than 10 cm apart, as asked for by the client.
    prism(black,line.buffer(.013,join_style=2),-.115,-.085)
    for a,b in itertools.pairwise(rail):
        span=LineString([a,b])
        n=ceil(span.length/.108)
        for i in range(1,n):
            bar=substring(span,span.length*i/n-.008,span.length*i/n+.008)
            prism(black,bar.buffer(.008,cap_style='flat'),-.085,.674,underside=False)
