"""Deterministic copper composition recipes; no rendering, storage or external state.

This sampler makes artist-directed batch comparisons repeatable and records exact
inputs. A standalone renderer can use the same recipes; the agent's additional
role is accumulated visual curation, not a different rendering cost or guarantee.
"""
from __future__ import annotations

import copy
import json
import math
import random

RECIPE_VERSION = "copper300-b004"


REGIMES = [
    "01_eccentric_basin", "02_rounded_rectangular_basin", "03_elongated_racetrack",
    "04_tidal_front", "05_offshore_interference", "06_equal_binary",
    "07_primary_satellite", "08_opposed_saddle", "09_open_triangle",
    "10_diagonal_chain", "11_peripheral_court", "12_cross_scale_weave",
    "13_annular_archipelago", "14_bent_lamination", "15_molten_counterpoint",
    "16_forked_confluence",
]

ROLES = [
    "Displaced elongated basin with a broad quiet shoulder",
    "Rounded rectangular chambers with calm copper corners",
    "Long enclosed channel with rounded ends",
    "Centerless curved ridges with an open sweep, displaced shoulder or crossing front",
    "Two incoming wave fans crossing without a central knot",
    "Two legible basins linked by a narrow interference bridge",
    "Large slow basin balanced by smaller faster satellite fields",
    "Broad opposed crests and a cancellation corridor",
    "Unequal open triangle with quiet space between its sources",
    "Unequal knots arranged as a bowed chain, elbow or separated groups",
    "Quiet central court bordered by separated active regions",
    "Broad field with localized fine centers at a cluster, opposite rims or grazing edge",
    "Active annular chamber surrounding still copper",
    "Bent directional copper strata with one quiet side",
    "Slow molten depressions carrying a few finer groove groups",
    "Two elongated branches converging on an off-center chamber",
]


def make_recipe(regime: str, seed: int) -> dict:
    """Return a JSON-serializable recipe without changing files or global RNG."""
    if regime not in REGIMES:
        raise ValueError(f"Unknown copper regime: {regime}")
    r = random.Random(seed)
    ix = REGIMES.index(regime)
    # These categorical choices change whole-image rhythm and occupation.
    rhythm = r.choice(["single_burst", "unequal_pair", "three_intervals", "continuous"])
    occupation = r.choice(["compact", "middle", "spreading"])
    scale = {"compact": .82, "middle": 1.0, "spreading": 1.18}[occupation]
    turn = r.choice([-.80, -.35, .20, .70, 1.15]) + r.uniform(-.09, .09)
    channels = []
    warp = [0.0, 0.0, 1.0, 0.0, 0.0]

    def point(x, y, angle=turn, shift=(0.0, 0.0)):
        return [x*math.cos(angle)-y*math.sin(angle)+shift[0],
                x*math.sin(angle)+y*math.cos(angle)+shift[1]]

    def pulses(style=rhythm):
        # All widths/centers are normalized four-second source time.
        phase = r.uniform(.04, .18)
        if style == "single_burst":
            return [[phase+.18, r.choice([.055, .085, .12]), r.uniform(.8, 1.1)]]
        if style == "unequal_pair":
            return [[phase+.10, r.uniform(.045, .085), 1.0],
                    [phase+r.choice([.44, .58, .70]), r.uniform(.09, .15), r.uniform(.4, .75)]]
        if style == "three_intervals":
            return [[phase+.05, .045, .6], [phase+.32, .085, 1.0],
                    [phase+.67, .055, .35]]
        return []

    def signal(band="mid", group=None, style=rhythm):
        freqs = {"low": [1.0, 1.5, 2.0, 2.5],
                 "mid": [2.75, 3.5, 4.25, 5.0],
                 "high": [4.75, 5.75, 6.75, 7.5]}
        f = r.choice(freqs[band])
        mode = "sustained" if style == "continuous" else "packets"
        if style == "continuous":
            mode = r.choice(["sustained", "beating", "chirp"])
        q = {"mode": mode, "frequency_hz": f,
             "secondary_hz": f+r.choice([.5, 1.25, 2.0]),
             "phase": r.uniform(0, 2*math.pi), "pulses": pulses(style),
             "natural_hz": f+r.choice([-.25, .25, .75]),
             "damping": r.choice([.25, .40, .65]),
             "gain": r.choice([.28, .36, .46]), "delay_periods": 0.0}
        if band == "low":
            q["lowpass_hz"] = r.choice([2.5, 3.0, 3.75])
        elif band == "high":
            q.update(band_center_hz=f, band_sigma_hz=r.choice([1.0, 1.5, 2.0]))
        else:
            q["lowpass_hz"] = r.choice([5.0, 6.5, 8.0])
        if group is not None:
            q["source_group"] = group
        return q

    def channel(center, geometry="circle", weight=1.0, band="mid", **kw):
        c = {"center": list(center), "geometry": geometry, "aspect": 1.0,
             "rotation": turn, "p": 3.4, "length": 1.0, "curvature": .3,
             "offset": 1.6, "weight": weight, "L": r.choice([1.4, 1.75, 2.15]),
             "readout_phase": r.choice([0.0, .15, .35]), "beta": 0.0,
             "angular_amplitude": 0.0, "angular_order": 3, "angular_phase": 0.0,
             "envelope": {"sigma": .9*scale, "floor": .12}, "signal": signal(band)}
        c.update(kw)
        channels.append(c)
        return c

    def share(dst, src, delay, band=None):
        dst["signal"] = copy.deepcopy(src["signal"])
        src["signal"]["source_group"] = dst["signal"]["source_group"] = "shared_main"
        dst["signal"]["delay_periods"] = delay
        if band is not None:
            dst["signal"].pop("lowpass_hz", None)
            dst["signal"].update(band_center_hz=band, band_sigma_hz=1.5)

    if ix == 0:
        center = r.choice([(-.40, .18), (.45, -.32), (-.68, -.45),
                           (.10, .58), (-.18, -.62)])
        c = channel(point(*center), "ellipse", band="low",
                    aspect=r.choice([1.5, 1.95, 2.4]), L=r.choice([1.5, 1.9, 2.2]))
        c["signal"]["damping"] = r.choice([.4, .65, .8])
        if occupation == "spreading":
            channel(c["center"], "ellipse", .22, "mid", aspect=c["aspect"],
                    L=c["L"]*.70, envelope={"sigma": 1.05, "floor": .05})
    elif ix == 1:
        # Move the main chamber and stretch its footprint, rather than varying
        # only the count of bands in the nearly centered B001 square target.
        cx, cy = r.choice([(-.65, .35), (.50, -.55), (-.35, -.65), (.65, .15)])
        channel(point(cx, cy), "superellipse", band="low",
                p=r.choice([2.8, 3.4, 4.2]), aspect=r.choice([1.35, 1.7, 2.1]),
                L=r.choice([1.6, 2.0, 2.4]), envelope={"sigma": 1.05*scale, "floor": .12})
    elif ix == 2:
        c = channel(point(.22, -.18), "capsule", band="low",
                    length=r.choice([.65, 1.05, 1.4]), L=r.choice([1.45, 1.8, 2.2]),
                    envelope={"sigma": .8*scale, "floor": .05})
        if rhythm == "three_intervals":
            channel(point(.30, .12), "capsule", .20, "mid", length=c["length"]*.65,
                    L=1.4, envelope={"sigma": .65, "floor": .02})
    elif ix == 3:
        c = channel([0, 0], "front", band="low", curvature=r.choice([.15, .35, .55]),
                    offset=r.choice([1.2, 1.7, 2.1]), L=r.choice([1.3, 1.7, 2.1]),
                    envelope={"sigma": 2.2, "floor": .3})
        # Packet gaps provide broad rests. A quieter secondary front preserves
        # the directional shape instead of filling the square with black mesh.
        c["signal"] = signal("low", style=r.choice(["single_burst", "unequal_pair", "three_intervals"]))
        if r.choice([False, False, True]):
            channel([0, 0], "front", r.choice([.15, .18, .25]), "mid", curvature=c["curvature"]*.5,
                    rotation=turn+r.choice([.45, -.5]), offset=1.8, L=1.8,
                    envelope={"sigma": 2.4, "floor": .25})
    elif ix == 4:
        # Adjacent-edge repetition was visible in C0005/C0037/C0069.
        # Keep that possibility, plus opposed and strongly unequal entrances.
        edge_layout = r.choice(["adjacent", "opposed", "diagonal", "corner"])
        if edge_layout == "adjacent":
            ca = [-r.uniform(1.55, 1.95), r.uniform(-.6, .5)]
            cb = [r.uniform(-.7, .7), -r.uniform(1.55, 1.95)]
        elif edge_layout == "opposed":
            ca = [-r.uniform(1.5, 1.9), r.uniform(-.65, .25)]
            cb = [r.uniform(1.5, 2.0), r.uniform(.2, 1.0)]
        elif edge_layout == "diagonal":
            ca = [r.uniform(-.8, .2), -r.uniform(1.5, 1.9)]
            cb = [r.uniform(.3, 1.2), r.uniform(1.5, 1.9)]
        else:
            ca = [-r.uniform(1.45, 1.8), -r.uniform(1.0, 1.6)]
            cb = [r.uniform(1.5, 2.0), r.uniform(-.3, .7)]
        channel(ca, "ellipse", band="low",
                aspect=r.choice([1.0, 1.5, 2.0]), L=2.1,
                envelope={"sigma": 1.5, "floor": .3})
        channel(cb, r.choice(["circle", "ellipse"]), r.choice([.4, .6, .8]), "mid",
                aspect=r.choice([1.0, 1.5, 1.9]),
                L=r.choice([1.4, 1.75, 2.2]), envelope={"sigma": 1.5, "floor": .28})
    elif ix == 5:
        sep = r.choice([1.0, 1.35, 1.7])
        a = channel(point(-sep/2, -.12), "ellipse", aspect=r.choice([1.0, 1.4, 1.8]),
                    L=r.choice([1.4, 1.8, 2.2]), envelope={"sigma": .75*scale, "floor": .06})
        b = channel(point(sep/2, .12), "ellipse", r.choice([.8, 1.0]),
                    aspect=a["aspect"], L=a["L"], envelope={"sigma": .75*scale, "floor": .06})
        share(b, a, r.choice([.06, .13, .22]))
        b["signal"]["natural_hz"] += 1.0
    elif ix == 6:
        # B002 repeated the same large oval and upper satellite. Vary relative
        # source arrangement and source geometry, not just angle or phase.
        layout = r.choice(["near", "separated", "cross_axis", "twins"])
        main, moon = {
            "near": ((-.35, .10), (.75, -.35)),
            "separated": ((-.55, -.25), (.95, .75)),
            "cross_axis": ((.05, .35), (-.75, -.65)),
            "twins": ((-.40, .0), (.65, -.65)),
        }[layout]
        channel(point(*main), r.choice(["ellipse", "ellipse", "capsule"]), band="low",
                aspect=r.choice([1.4, 1.9, 2.4]), length=r.choice([.55, .85, 1.15]),
                L=r.choice([1.8, 2.2, 2.5]), envelope={"sigma": 1.0*scale, "floor": .1})
        channel(point(*moon), r.choice(["circle", "ellipse", "superellipse"]),
                r.choice([.3, .4, .5]), "high", aspect=r.choice([1.0, 1.4, 1.8]),
                p=r.choice([2.8, 3.4]), L=r.choice([.85, 1.05, 1.25]),
                envelope={"sigma": .48*scale, "floor": .01})
        if layout == "twins":
            channel(point(.95, .60), "circle", r.choice([.18, .25]), "mid",
                    L=r.choice([1.0, 1.3]), envelope={"sigma": .4, "floor": .01})
    elif ix == 7:
        sep = r.choice([1.1, 1.5, 1.9])
        a = channel(point(-sep/2, -.15), "ellipse", band="low", aspect=1.8,
                    L=r.choice([1.8, 2.1, 2.3]), envelope={"sigma": 1.25, "floor": .2})
        b = channel(point(sep/2, .15), "ellipse", -.65, "low", aspect=1.8,
                    L=a["L"], envelope={"sigma": 1.25, "floor": .2})
        share(b, a, r.choice([0.0, .07, .16]))
        a["signal"]["gain"] = b["signal"]["gain"] = .32
    elif ix == 8:
        vertices = r.choice([
            [(-.65, -.35), (.55, -.20), (.10, 1.6)],
            [(-.9, -.6), (.8, -.2), (-.25, 1.5)],
            [(-.5, -.85), (.65, .25), (-1.6, .45)],
            [(-.85, .55), (.35, -.75), (1.6, .70)],
            [(.10, -.40), (-1.15, .50), (.90, 1.55)],
            [(-.65, -.85), (.75, .80), (-1.5, 1.0)]])
        for j, (x, y) in enumerate(vertices):
            channel(point(x, y), r.choice(["circle", "ellipse"]), [1, .65, .4][j],
                    ["mid", "low", "high"][j], aspect=r.choice([1.2, 1.6]),
                    envelope={"sigma": .68*scale, "floor": .04})
    elif ix == 9:
        n = r.choice([3, 4]); span = r.choice([1.65, 2.0, 2.4])
        first = None
        for j in range(n):
            x = (j/(n-1)-.5)*span
            c = channel(point(x, .18*(x*x-.4)), "ellipse", [ .5, 1, .65, .3 ][j],
                        aspect=r.choice([1.0, 1.5]), L=r.choice([1.2, 1.6, 2.0]),
                        envelope={"sigma": .55*scale, "floor": .025})
            if first is None:
                first = c
            else:
                share(c, first, j*r.choice([.07, .11, .15]))
                c["signal"]["damping"] = .25 if j%2 else .65
    elif ix == 10:
        n = r.choice([3, 4]); radius = r.choice([.95, 1.2, 1.45])
        arc = r.choice([3.35, 3.8, 4.3])
        for j in range(n):
            angle = turn+arc*(j/(n-1)-.5)
            c = channel([radius*math.cos(angle), radius*math.sin(angle)], "ellipse",
                        [.8, 1, .55, .4][j], aspect=r.choice([1.0, 1.5]),
                        rotation=angle, envelope={"sigma": .5*scale, "floor": .015})
            c["signal"] = signal("mid", style=r.choice(["single_burst", "unequal_pair"]))
            if j < 2:
                c["signal"]["gain"] = r.choice([.36, .42, .48])
                c["signal"]["damping"] = r.choice([.25, .35, .4])
                c["readout_phase"] = r.choice([0.0, .10, .20])
    elif ix == 11:
        channel(point(-1.15, .25), "ellipse", band="low", aspect=1.8,
                L=r.choice([2.0, 2.3, 2.5]), envelope={"sigma": 1.5, "floor": .2})
        n = r.choice([2, 2, 3])
        spacing = r.choice([.6, .7, .8])
        origin = r.choice([(-.15, -.50), (.10, -.65), (-.20, -.25)])
        for j in range(n):
            channel(point(origin[0]+j*spacing*.8, origin[1]+j*spacing*.6),
                    "circle", [.35, .22, .18][j], "high",
                    L=r.choice([.95, 1.15, 1.3]), envelope={"sigma": .48*scale, "floor": .025})
    elif ix == 12:
        channel(point(-.35, .2), r.choice(["ellipse", "superellipse"]),
                aspect=r.choice([1.35, 1.8, 2.2]), p=r.choice([2.8, 3.6]),
                L=r.choice([1.3, 1.6, 2.0]), beta=r.choice([.06, .14, .24]),
                envelope={"sigma": 1.3, "floor": 0.0,
                          "annulus_radius": r.choice([.65, .90, 1.15]),
                          "annulus_width": r.choice([.18, .25, .32])})
    elif ix == 13:
        warp = [r.choice([.10, .17]), r.choice([.08, .15]), r.choice([1.2, 1.7, 2.0]),
                r.uniform(0, 2*math.pi), r.uniform(0, 2*math.pi)]
        c = channel(point(-.85, .10), r.choice(["ellipse", "front"]), band="low",
                    aspect=r.choice([1.8, 2.2, 2.5]), curvature=.22,
                    L=r.choice([1.5, 1.9, 2.3]), envelope={"sigma": 1.5, "floor": .2})
        if occupation != "compact":
            channel(point(.45, -.55), "ellipse", .35, "mid", aspect=2.1,
                    L=1.35, envelope={"sigma": .65, "floor": .025})
    elif ix == 14:
        n = r.choice([2, 3])
        soft_extreme = r.choice([False, False, True])
        for j, (x, y) in enumerate([(-.5, -.15), (.45, .3), (.2, -.8)][:n]):
            c = channel(point(x, y), "ellipse", [1, .7, .3][j], "low",
                        aspect=r.choice([1.2, 1.7, 2.0]), L=r.choice([1.6, 2.0, 2.4]),
                        angular_amplitude=r.choice([.03, .06, .09]),
                        angular_order=r.choice([2, 3, 4]), angular_phase=r.uniform(0, 2*math.pi),
                        envelope={"sigma": .9*scale, "floor": .12})
            c["signal"]["damping"] = r.choice([.8, 1.0, 1.3])
            c["signal"]["gain"] = r.choice([.4, .5, .6])
            if not soft_extreme:
                c["signal"]["frequency_hz"] = r.choice([1.5, 2.0, 2.5])
                c["signal"]["secondary_hz"] = c["signal"]["frequency_hz"]+r.choice([.5, 1.25, 2.0])
                c["signal"]["natural_hz"] = r.choice([1.75, 2.25, 3.0])
                c["signal"]["damping"] = r.choice([.8, 1.0])
        if soft_extreme:
            # Retain some broad molten experiments but vary their spatial
            # relation; do not repeatedly cast the same isolated soft capsule.
            shift = r.choice([(-.35, .30), (.40, -.25), (-.15, -.45)])
            for j, c in enumerate(channels):
                c["center"][0] += shift[0]*(1 if j == 0 else -.5)
                c["center"][1] += shift[1]*(1 if j == 0 else -.5)
    elif ix == 15:
        junction = channel(point(.1, .45), "ellipse", band="mid", aspect=1.25,
                           L=r.choice([1.5, 1.9, 2.3]), envelope={"sigma": .78*scale, "floor": .06})
        for j, (x, y) in enumerate([(-.65, -.6), (.65, -.5)]):
            c = channel(point(x, y), r.choice(["ellipse", "capsule"]), [.65, .4][j],
                        aspect=r.choice([1.7, 2.1, 2.4]), length=r.choice([.55, .85, 1.1]),
                        rotation=turn+[-.6, .7][j], L=r.choice([1.3, 1.65, 2.0]),
                        envelope={"sigma": .62*scale, "floor": .025})
            share(c, junction, [.10, .24][j], band=[3.5, 5.0][j])

    # B004 uses a separate deterministic layout stream so an established branch
    # and every untouched regime preserve their B003 channel/response samples.
    # Layout labels describe recipe choices, not automatic public Pattern traits.
    layout_rng = random.Random(seed ^ 0xC0B004)
    layout = "established"
    if ix == 3:
        layout = layout_rng.choice(["open_sweep", "edge_shoulder", "cross_current"])
        if layout != "open_sweep":
            c = channels[0]
            channels[:] = [c]
            if layout == "edge_shoulder":
                # Move the bend toward an edge and shorten its occupied width;
                # this changes the repeated centered U-band footprint.
                c.update(center=point(-1.20, .55), curvature=.15, offset=1.2,
                         L=2.1, envelope={"sigma": 1.25, "floor": .08})
            else:
                c.update(center=point(-.55, .45), curvature=.22, offset=1.7,
                         L=1.7, envelope={"sigma": 1.5, "floor": .10})
                channel(point(.60, -.55), "front", .25, "low",
                        rotation=turn+.70, curvature=.15, offset=1.2, L=2.1,
                        envelope={"sigma": 1.05, "floor": .05})
    elif ix == 9:
        layout = layout_rng.choice(["bowed_chain", "elbow", "two_islands"])
        if layout != "bowed_chain":
            n = len(channels)
            if layout == "elbow":
                vertices = ([(-.95, .55), (-.25, .10), (.05, -.75)] if n == 3
                            else [(-1.05, .55), (-.35, .10), (.05, -.65), (.75, -.85)])
                widths = [.52, .70, .48, .48]
                weights = [.45, 1.0, .60, .30]
            else:
                vertices = ([(-1.10, -.55), (-.50, -.30), (.95, .65)] if n == 3
                            else [(-1.10, -.55), (-.50, -.30), (.65, .60), (1.20, .85)])
                widths = [.48, .56, .56, .48]
                weights = [.45, 1.0, .80, .35]
            for j, c in enumerate(channels):
                c.update(center=point(*vertices[j]), weight=weights[j],
                         rotation=turn+([-.35, .15, .65, .25][j]),
                         envelope={"sigma": widths[j]*scale, "floor": .015})
    elif ix == 11:
        layout = layout_rng.choice(["bowl_cluster", "opposite_rims", "grazing_fan", "capsule_crossbar"])
        if layout != "bowl_cluster":
            main = channels[0]
            fine = channels[1:3]
            channels[:] = [main, *fine]
            if layout == "opposite_rims":
                main.update(center=point(-.10, .05), aspect=1.8,
                            envelope={"sigma": 1.05*scale, "floor": .10})
                vertices = [(-.90, -.65), (.85, .70)]
            elif layout == "grazing_fan":
                main.update(center=point(-1.65, .20), aspect=2.1,
                            envelope={"sigma": 1.5, "floor": .15})
                vertices = [(-.20, -.75), (.80, .55)]
            else:
                main.update(center=point(.0, -.10), geometry="capsule", aspect=1.0,
                            length=1.05, envelope={"sigma": .9*scale, "floor": .06})
                vertices = [(-.85, .70), (.75, -.75)]
            # Localize both fine centers instead of extending another chain of
            # equal fine rings over the same broad oval. Their response samples
            # remain distinct, while their occupied area stays subordinate.
            for j, c in enumerate(fine):
                c.update(center=point(*vertices[j]), weight=[.30, .20][j],
                         envelope={"sigma": [.45, .40][j], "floor": .01})
    elif ix == 12:
        c = channels[0]
        e = c["envelope"]
        if (rhythm == "single_burst" and e["annulus_radius"] > 1.0
                and e["annulus_width"] < .25):
            # C0093 combined one short packet with a narrow outer annulus and
            # became almost blank. A sustained source avoids a packet/window
            # miss without guessing oscillator lag or normalizing the output.
            # Preserve the resolved multi-packet C0125/C0141 settings.
            c["signal"]["mode"] = "sustained"
            c["signal"]["pulses"] = []
            rhythm = "continuous"
            layout = "sustained_outer_annulus"

    recipe = {"regime": regime, "seed": seed, "recipe_version": RECIPE_VERSION,
              "warp": warp, "channels": channels,
              "intended_visual_role": ROLES[ix],
              "composition_choices": {"rhythm": rhythm, "occupation": occupation, "layout": layout},
              "source_provenance": "Synthetic periodic signals, authored topology and exact sampled recipe; shared groups are derived channels, not independent measurements"}
    assert channels
    assert abs(warp[0]*warp[1]*warp[2]**2) < 1.0
    for c in channels:
        assert all(math.isfinite(v) for v in c["center"])
        assert c["L"] > 0 and c["aspect"] > 0 and c["beta"] >= 0
        assert c["signal"]["natural_hz"] > 0
        assert c["envelope"]["sigma"] > 0
    # Also catches accidental NaN and non-serializable values at API boundary.
    json.dumps(recipe, allow_nan=False)
    return recipe


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regime", choices=REGIMES, default=REGIMES[0])
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(make_recipe(args.regime, args.seed), indent=2, allow_nan=False))
