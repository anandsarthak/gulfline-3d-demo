"""Model a screw pin anchor shackle and export it as STEP and STL.

Usage: python src/make_shackle.py [--size 1|3/4] [--shape standard|wide|narrow]

Units are millimetres. The pin runs along X, the bow rises along Z.
Proportions are typical for the nominal size. Sample geometry only: not for
manufacture, inspection or lifting decisions.
"""
import argparse
import math
from dataclasses import dataclass, replace
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Size:
    bar: float            # bow bar diameter
    jaw: float            # inside width at the pin
    inside_length: float  # top of the pin to the inside of the bow
    bow_width: float      # widest inside width of the bow
    pin: float            # pin diameter
    ear: float            # outside diameter of the ears


SIZES = {
    "3/4": Size(bar=19, jaw=32, inside_length=76, bow_width=51, pin=22, ear=45),
    "1": Size(bar=25, jaw=43, inside_length=95, bow_width=68, pin=28, ear=59),
}

# Bow shapes, as multipliers of the inside width and inside length.
SHAPES = {"standard": (1.0, 1.0), "wide": (1.18, 1.14), "narrow": (0.82, 1.0)}


def ear_x(s: Size) -> tuple[float, float]:
    """Inner and outer faces of the +X ear, slightly thicker than the bar."""
    inner = s.jaw / 2
    return inner, inner + s.bar * 1.06


# The forged neck between ear and bar, as cross-sections up the leg. All values
# are multiples of the bar diameter: height, half depth (Y), half thickness (X)
# and corner radius. The last section sits just inside the round bar.
NECK = [
    (0.53, 1.060, 0.525, 0.26),
    (0.80, 0.900, 0.522, 0.30),
    (1.10, 0.690, 0.518, 0.37),
    (1.38, 0.540, 0.510, 0.44),
    (1.65, 0.455, 0.455, 0.45),
]


def make_ear(s: Size) -> cq.Workplane:
    """The +X ear: a rounded disc that narrows smoothly into the round bar."""
    inner, outer = ear_x(s)
    disc = (
        cq.Workplane("YZ", origin=(inner, 0, 0))
        .circle(s.ear / 2)
        .extrude(outer - inner)
        .edges().fillet(s.bar * 0.26)
    )
    sections = [
        cq.Sketch().rect(2 * x * s.bar, 2 * y * s.bar).vertices().fillet(r * s.bar)
        .moved(cq.Location(cq.Vector((inner + outer) / 2, 0, z * s.bar)))
        for z, y, x, r in NECK
    ]
    neck = cq.Workplane("XY").placeSketch(*sections).loft()
    hole = cq.Workplane("YZ").circle(s.pin / 2 + 0.6).extrude(outer * 2)
    return disc.union(neck).cut(hole)


def make_bow(s: Size) -> cq.Workplane:
    inner, outer = ear_x(s)
    leg_x = (inner + outer) / 2
    r = (s.bow_width + s.bar) / 2                          # bow centreline radius
    z_c = s.pin / 2 + s.inside_length + s.bar / 2 - r      # bow centre height
    a = math.radians(-10)                                  # where the legs meet the bow
    px, pz = r * math.cos(a), z_c + r * math.sin(a)
    tx, tz = -math.sin(a), math.cos(a)
    z0, z1 = 1.1 * s.bar, 1.4 * s.bar                      # straight start, inside the neck

    path = (
        cq.Workplane("XZ")
        .moveTo(leg_x, z0)
        .lineTo(leg_x, z1)
        .spline([(px, pz)], tangents=[(0, 1), (tx, tz)], includeCurrent=True)
        .threePointArc((0, z_c + r), (-px, pz))
        .spline([(-leg_x, z1)], tangents=[(tx, -tz), (0, -1)], includeCurrent=True)
        .lineTo(-leg_x, z0)
    )
    bar = cq.Workplane("XY", origin=(leg_x, 0, z0)).circle(s.bar / 2).sweep(path)

    ear = make_ear(s)
    return bar.union(ear).union(ear.mirror("YZ"))


def make_pin(s: Size) -> cq.Workplane:
    _, outer = ear_x(s)
    r = s.pin / 2
    gap, collar_t = 0.4, s.pin * 0.27
    x_collar = outer + gap

    shank = (
        cq.Workplane("YZ", origin=(-outer - 1.5, 0, 0))
        .circle(r)
        .extrude(x_collar + outer + 1.5)
        .faces("<X").chamfer(s.pin * 0.07)
    )
    collar = (
        cq.Workplane("YZ", origin=(x_collar, 0, 0))
        .circle(r * 1.5)
        .extrude(collar_t)
        .edges().fillet(collar_t * 0.25)
    )
    # Flattened eye used to turn the pin by hand or with a bar.
    eye_r, eye_t = r * 1.3, s.pin * 0.5
    x_eye = x_collar + collar_t + eye_r * 0.86
    eye = (
        cq.Workplane("XZ", origin=(x_eye, eye_t / 2, 0))
        .circle(eye_r)
        .circle(eye_r * 0.45)
        .extrude(eye_t)
        .edges().fillet(eye_t * 0.22)
    )
    # Keep the eye out of the shank, so it only grows out of the collar.
    keep = cq.Workplane("XY").box(200, 200, 200).translate((x_collar + collar_t / 2 + 100, 0, 0))
    return shank.union(collar).union(eye.intersect(keep))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--size", choices=SIZES, default="1", help="nominal size in inches")
    ap.add_argument("--shape", choices=SHAPES, default="standard", help="shape of the bow")
    args = ap.parse_args()
    s, (width, length) = SIZES[args.size], SHAPES[args.shape]
    s = replace(s, bow_width=s.bow_width * width, inside_length=s.inside_length * length)

    bow, pin = make_bow(s), make_pin(s)
    for name, part in (("bow", bow), ("pin", pin)):
        assert part.val().isValid() and part.solids().size() == 1, f"{name} is not one valid solid"

    assembly = cq.Assembly(name="screw_pin_anchor_shackle")
    assembly.add(bow, name="bow", color=cq.Color(0.72, 0.74, 0.76))
    assembly.add(pin, name="pin", color=cq.Color(1.0, 0.48, 0.10))

    out = ROOT / "cad"
    out.mkdir(exist_ok=True)
    assembly.export(str(out / "shackle.step"))
    compound = cq.Compound.makeCompound([bow.val(), pin.val()])
    cq.exporters.export(cq.Workplane(compound), str(out / "shackle.stl"),
                        tolerance=0.05, angularTolerance=0.15)

    b = compound.BoundingBox()
    print(f"Overall size: {b.xlen:.1f} x {b.ylen:.1f} x {b.zlen:.1f} mm")
    print(f"Bow and pin overlap: {bow.intersect(pin).val().Volume() if bow.intersect(pin).solids().size() else 0:.3f} mm3")
    for f in ("shackle.step", "shackle.stl"):
        print(f"cad/{f}: {(out / f).stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
