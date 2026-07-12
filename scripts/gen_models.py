"""Generate placeholder GLB models for the jewelry demo catalog (PBR materials)."""
import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from pathlib import Path

OUT = Path("/home/claude/product-models")
OUT.mkdir(exist_ok=True)

# --- materials -------------------------------------------------------------
def metal(name):
    colors = {
        "platinum":    [0.83, 0.85, 0.88, 1.0],
        "yellow_gold": [1.00, 0.77, 0.34, 1.0],
        "pink_gold":   [0.91, 0.66, 0.52, 1.0],
    }
    return PBRMaterial(baseColorFactor=colors[name], metallicFactor=1.0, roughnessFactor=0.18,
                       name=f"metal_{name}")

def gem(name):
    colors = {
        "emerald":  [0.05, 0.65, 0.35, 0.72],
        "ruby":     [0.85, 0.05, 0.25, 0.72],
        "sapphire": [0.10, 0.30, 0.85, 0.72],
        "amethyst": [0.55, 0.25, 0.75, 0.72],
        "diamond":  [0.92, 0.96, 1.00, 0.45],
    }
    return PBRMaterial(baseColorFactor=colors[name], metallicFactor=0.0, roughnessFactor=0.03,
                       alphaMode="BLEND", name=f"gem_{name}")

PEARL = PBRMaterial(baseColorFactor=[0.98, 0.95, 0.88, 1.0], metallicFactor=0.25,
                    roughnessFactor=0.28, name="pearl")
RIBBON = PBRMaterial(baseColorFactor=[0.62, 0.45, 0.85, 1.0], metallicFactor=0.0,
                     roughnessFactor=0.6, name="ribbon")
BOXMAT = PBRMaterial(baseColorFactor=[0.42, 0.28, 0.62, 1.0], metallicFactor=0.0,
                     roughnessFactor=0.7, name="box")

def M(mesh, material):
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh

# --- primitives ------------------------------------------------------------
def brilliant_gem(radius=1.0, material=None):
    """Faceted gem: crown (truncated cone) + pavilion (cone), low section count for facet look."""
    sections = 8
    crown = trimesh.creation.cylinder(radius=radius, height=radius * 0.5, sections=sections)
    # taper crown top to a table
    v = crown.vertices.copy()
    top = v[:, 2] > 0
    v[top, 0] *= 0.55
    v[top, 1] *= 0.55
    crown.vertices = v
    crown.apply_translation([0, 0, radius * 0.25])
    pav = trimesh.creation.cone(radius=radius, height=radius * 1.1, sections=sections)
    pav.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    g = trimesh.util.concatenate([crown, pav])
    return M(g, material)

def torus(major, minor, material, mj=64, mn=24):
    t = trimesh.creation.torus(major_radius=major, minor_radius=minor,
                               major_sections=mj, minor_sections=mn)
    return M(t, material)

def prong_set(gem_r, metal_mat, z=0.0):
    parts = []
    for ang in np.linspace(0, 2 * np.pi, 4, endpoint=False):
        p = trimesh.creation.capsule(radius=gem_r * 0.13, height=gem_r * 0.7)
        p.apply_translation([np.cos(ang) * gem_r * 0.85, np.sin(ang) * gem_r * 0.85, z])
        parts.append(M(p, metal_mat))
    return parts

def bail(metal_mat, z, scale=1.0):
    b = torus(0.28 * scale, 0.08 * scale, metal_mat, 32, 16)
    b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    b.apply_translation([0, 0, z])
    return b

def scene(parts, name):
    sc = trimesh.Scene()
    for i, p in enumerate(parts):
        sc.add_geometry(p, node_name=f"n{i}", geom_name=f"g{i}")
    path = OUT / f"{name}.glb"
    sc.export(str(path))
    return path

# --- products ---------------------------------------------------------------
def pendant_glb(stone, metal_name, slug):
    g = brilliant_gem(1.0, gem(stone))
    parts = [g] + prong_set(1.0, metal(metal_name), z=0.35) + [bail(metal(metal_name), 1.35)]
    return scene(parts, slug)

def chain_glb(metal_name, slug, link_style):
    """Necklace as a ring of small interlocking-ish links (visual approximation)."""
    parts = []
    n = 48
    R = 3.0
    for i in range(n):
        ang = 2 * np.pi * i / n
        if link_style == "azuki":
            link = torus(0.16, 0.05, metal(metal_name), 24, 12)
        else:  # venetian: small boxes
            link = M(trimesh.creation.box(extents=[0.22, 0.22, 0.22]), metal(metal_name))
        rot = trimesh.transformations.rotation_matrix(ang + (np.pi / 2 if i % 2 else 0), [0, 0, 1])
        link.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2 * (i % 2), [1, 0, 0]))
        link.apply_translation([R * np.cos(ang), R * np.sin(ang), 0])
        parts.append(link)
    return scene(parts, slug)

def solitaire_ring_glb(slug):
    band = torus(1.5, 0.16, metal("platinum"))
    g = brilliant_gem(0.5, gem("diamond"))
    g.apply_translation([0, 0, 1.85])
    parts = [band, g] + prong_set(0.5, metal("platinum"), z=1.65)
    # rotate so ring stands up
    for p in parts:
        p.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return scene(parts, slug)

def heart_ring_glb(slug):
    from shapely.geometry import Polygon
    t = np.linspace(0, 2 * np.pi, 60)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    heart2d = Polygon(np.c_[x, y] / 22.0)
    heart = trimesh.creation.extrude_polygon(heart2d, height=0.22)
    heart = M(heart, metal("pink_gold"))
    heart.apply_translation([0, 0.15, 1.55])
    band = torus(1.4, 0.13, metal("pink_gold"))
    parts = [band, heart]
    for p in parts:
        p.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return scene(parts, slug)

def pearl_earrings_glb(slug):
    parts = []
    for dx in (-1.2, 1.2):
        pearl = M(trimesh.creation.icosphere(subdivisions=3, radius=0.8), PEARL)
        pearl.apply_translation([dx, 0, 0])
        post = M(trimesh.creation.capsule(radius=0.07, height=0.7), metal("yellow_gold"))
        post.apply_translation([dx, 0, 0.9])
        parts += [pearl, post]
    return scene(parts, slug)

def giftwrap_glb(slug):
    box = M(trimesh.creation.box(extents=[2.4, 1.8, 1.4]), BOXMAT)
    lid = M(trimesh.creation.box(extents=[2.6, 2.0, 0.35]), BOXMAT)
    lid.apply_translation([0, 0, 0.85])
    r1 = M(trimesh.creation.box(extents=[0.4, 2.05, 1.5]), RIBBON)
    r2 = M(trimesh.creation.box(extents=[2.65, 0.4, 1.5]), RIBBON)
    knot = M(trimesh.creation.icosphere(subdivisions=2, radius=0.28), RIBBON)
    knot.apply_translation([0, 0, 1.1])
    loop1 = torus(0.35, 0.1, RIBBON, 32, 12)
    loop1.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    loop1.apply_translation([-0.35, 0, 1.15])
    loop2 = loop1.copy()
    loop2.apply_translation([0.7, 0, 0])
    return scene([box, lid, r1, r2, knot, loop1, loop2], slug)

def snake_pendant_glb(slug):
    """Fallback snake: platinum coil of spheres around an emerald drop."""
    g = brilliant_gem(1.0, gem("emerald"))
    parts = [g, bail(metal("platinum"), 1.35)]
    t = np.linspace(0, 2.6 * np.pi, 90)
    rad = 1.25
    for i, ang in enumerate(t):
        z = -0.9 + 1.5 * i / len(t)
        s = trimesh.creation.icosphere(subdivisions=1, radius=0.16 - 0.05 * i / len(t))
        s.apply_translation([rad * np.cos(ang), rad * np.sin(ang), z])
        parts.append(M(s, metal("platinum")))
    head = M(trimesh.creation.icosphere(subdivisions=2, radius=0.2), metal("platinum"))
    head.apply_translation([rad * np.cos(t[-1]), rad * np.sin(t[-1]), 0.65])
    parts.append(head)
    return scene(parts, slug)

FILES = [
    snake_pendant_glb("snake-pendant-platinum-emerald"),
    pendant_glb("ruby", "yellow_gold", "birthstone-pendant-ruby"),
    pendant_glb("sapphire", "platinum", "birthstone-pendant-sapphire"),
    pendant_glb("amethyst", "yellow_gold", "birthstone-pendant-amethyst"),
    chain_glb("yellow_gold", "k18-azuki-chain", "azuki"),
    chain_glb("yellow_gold", "venetian-chain", "venetian"),
    solitaire_ring_glb("solitaire-diamond-ring-platinum"),
    heart_ring_glb("heart-ring-pinkgold"),
    pearl_earrings_glb("pearl-earrings-yellowgold"),
    giftwrap_glb("gift-wrapping"),
]

for f in FILES:
    # validate round-trip
    trimesh.load(str(f))
    print(f.name, f"{f.stat().st_size/1024:.0f}KB")
