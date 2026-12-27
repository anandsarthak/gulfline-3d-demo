"""Convert cad/shackle.step into a small web model, dist/shackle.glb.

Usage: python src/cad_to_glb.py [--look NAME] [--tolerance MM] [--angle RAD]

Steps: read the STEP file, turn it into triangles, assign the materials, centre
it, scale it to metres, stand it upright, then compress it with gltf-transform.
"""
import argparse
import json
import struct
import subprocess
import tempfile
import time
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh
from OCP.BRep import BRep_Tool
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopLoc import TopLoc_Location
from trimesh.visual.material import PBRMaterial

ROOT = Path(__file__).resolve().parent.parent
GLTF = ROOT / "node_modules" / ".bin" / "gltf-transform"
MAX_TRIANGLES, MAX_KB = 50_000, 300


def linear(hex_colour: str) -> list[float]:
    """glTF stores base colours in linear light, not sRGB."""
    c = np.array([int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return [*np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4), 1.0]


MATERIALS = {
    "galvanized": dict(colour="#C9CED2", metallicFactor=0.9, roughnessFactor=0.45),
    "black": dict(colour="#24282C", metallicFactor=0.5, roughnessFactor=0.45),
    "orange": dict(colour="#FF7A1A", metallicFactor=0.0, roughnessFactor=0.4),
    "red": dict(colour="#C8201C", metallicFactor=0.0, roughnessFactor=0.4),
}
# Finish of each part of the shackle: bow, pin shank, pin head.
LOOKS = {
    "orange-head": ("galvanized", "galvanized", "orange"),
    "orange-pin": ("galvanized", "orange", "orange"),
    "red-head": ("galvanized", "galvanized", "red"),
    "red-pin": ("galvanized", "red", "red"),
    "all-galvanized": ("galvanized", "galvanized", "galvanized"),
    "black-orange-pin": ("black", "orange", "orange"),
}
PARTS = ("bow", "pin_shank", "pin_head")


def face_mesh(face: cq.Face):
    """Triangles of one CAD face, with normals taken from the exact surface."""
    loc = TopLoc_Location()
    tri = BRep_Tool.Triangulation_s(face.wrapped, loc)
    trsf = loc.Transformation()
    surface = BRepGProp_Face(face.wrapped)  # its normals already follow the face's orientation
    points, normals = [], []
    for i in range(1, tri.NbNodes() + 1):
        p = tri.Node(i).Transformed(trsf)
        uv, at, n = tri.UVNode(i), gp_Pnt(), gp_Vec()
        surface.Normal(uv.X(), uv.Y(), at, n)
        points.append((p.X(), p.Y(), p.Z()))
        normals.append((n.X(), n.Y(), n.Z()))
    tris = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
    points, normals = np.array(points), np.array(normals)
    # Make the winding agree with the normals, so front faces point outwards.
    a, b, c = (points[tris[:, k]] for k in range(3))
    flip = np.einsum("ij,ij->i", np.cross(b - a, c - a), normals[tris].mean(axis=1)) < 0
    tris[flip] = tris[flip][:, ::-1]
    lengths = np.linalg.norm(normals, axis=1)
    assert lengths.min() > 1e-9, "a CAD surface has no normal at one of its points"
    return points, normals / lengths[:, None], tris


def part_name(solid: str, face: cq.Face, collar_x: float) -> str:
    """Split the pin into its shank and its head (collar and eye)."""
    if solid == "bow":
        return "bow"
    return "pin_head" if face.Center().x > collar_x else "pin_shank"


def glb_stats(path: Path) -> tuple[int, float]:
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + length])
    count = sum(doc["accessors"][p["indices"]]["count"] // 3
                for m in doc["meshes"] for p in m["primitives"])
    return count, len(data) / 1024


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--look", choices=LOOKS, default="orange-pin", help="finish of the bow and pin")
    ap.add_argument("--tolerance", type=float, default=0.06, help="largest gap from the CAD surface, mm")
    ap.add_argument("--angle", type=float, default=0.22, help="largest turn between triangles, radians")
    args = ap.parse_args()
    times: list[tuple[str, float]] = []
    mark = time.perf_counter()

    def lap(step: str) -> None:
        nonlocal mark
        now = time.perf_counter()
        times.append((step, now - mark))
        mark = now

    step_file = ROOT / "cad" / "shackle.step"
    assembly = cq.Assembly.importStep(str(step_file))
    parts = {child.name: child.toCompound() for child in assembly.children}
    assert set(parts) == {"bow", "pin"}, f"unexpected parts in the STEP file: {sorted(parts)}"
    # The head starts where the shank, the pin's longest cylinder, ends.
    cylinders = [f.BoundingBox() for f in parts["pin"].Faces() if f.geomType() == "CYLINDER"]
    collar_x = max(cylinders, key=lambda box: box.xlen).xmax - 0.01
    lap("Read STEP")

    groups: dict[str, list] = {name: [] for name in PARTS}
    for name, shape in parts.items():
        BRepMesh_IncrementalMesh(shape.wrapped, args.tolerance, False, args.angle, True)
        for face in shape.Faces():
            groups[part_name(name, face, collar_x)].append(face_mesh(face))
    lap("Make triangles")

    everything = np.vstack([p for faces in groups.values() for p, _, _ in faces])
    centre = (everything.min(axis=0) + everything.max(axis=0)) / 2
    upright = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])  # CAD is Z-up, glTF is Y-up
    scene = trimesh.Scene()
    for (name, faces), finish in zip(groups.items(), LOOKS[args.look]):
        offsets = np.cumsum([0] + [len(p) for p, _, _ in faces[:-1]])
        spec = dict(MATERIALS[finish])
        material = PBRMaterial(name=name, baseColorFactor=linear(spec.pop("colour")), **spec)
        mesh = trimesh.Trimesh(
            vertices=(np.vstack([p for p, _, _ in faces]) - centre) @ upright.T / 1000,
            vertex_normals=np.vstack([n for _, n, _ in faces]) @ upright.T,
            faces=np.vstack([t + o for (_, _, t), o in zip(faces, offsets)]),
            visual=trimesh.visual.TextureVisuals(material=material),
            process=False,
        )
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    out = ROOT / "dist" / "shackle.glb"
    out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw, work = Path(tmp) / "raw.glb", Path(tmp) / "work.glb"
        raw.write_bytes(scene.export(file_type="glb", include_normals=True))
        lap("Write GLB")
        before = glb_stats(raw)

        def gltf(command: str, src: Path, dst: Path, *options: str) -> None:
            subprocess.run([GLTF, command, src, dst, *options], check=True, capture_output=True)

        gltf("weld", raw, work)
        if before[0] > MAX_TRIANGLES:
            gltf("simplify", work, work, "--ratio", str(MAX_TRIANGLES * 0.95 / before[0]), "--error", "0.0005")
        gltf("prune", work, work)
        gltf("meshopt", work, out, "--level", "medium")
        lap("Optimize")

    after = glb_stats(out)
    print(f"{'':12}{'Triangles':>10}{'Size':>10}")
    print(f"{'STEP input':12}{'-':>10}{step_file.stat().st_size / 1024:>7.0f} KB")
    print(f"{'Before':12}{before[0]:>10,}{before[1]:>7.0f} KB")
    print(f"{'After':12}{after[0]:>10,}{after[1]:>7.0f} KB")
    print("\n" + "\n".join(f"{step:16}{seconds:6.2f} s" for step, seconds in times))
    assert after[0] < MAX_TRIANGLES and after[1] < MAX_KB, "over the size budget"


if __name__ == "__main__":
    main()
