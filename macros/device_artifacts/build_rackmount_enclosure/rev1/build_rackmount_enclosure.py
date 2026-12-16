import os

from harnice import fileio
from harnice.utils import cad

# Rack enclosure, in inches. Saved with fileio.path("body"), which is the
# device's body.step, not a file in this macro's folder.
#
# The front of the rack is the front of the model: the face at y = 0, which
# is the viewer's front (minimum Y, normal -Y). +Z is up. +X is to the right
# when looking at that front. The shell extends along +Y by `depth`. Width
# is centered on X. Height grows along +Z.
#
# The footprint sketch is on "right". That plane's normal is [0, 0, 1],
# u is [1, 0, 0] (width, +X) and v is [0, 1, 0] (depth, +Y). The sketch
# uuid is "shell". It is 19 inches wide and `depth` deep. The front edge is
# v = 0. extrude grows the solid along +Z by units * 1.75, plus 1 inch of
# wall on the top and the bottom.
#
# The opening sketch is on "front". That plane's normal is [0, 1, 0], u is
# [0, 0, 1] (height, +Z) and v is [1, 0, 0] (width, +X). The sketch uuid is
# "opening". It is exactly units * 1.75 tall and 17 inches wide. The ears
# belong to the rack, so this is 17 inches, not 19. It sits 1 inch above
# z = 0, centered in the 19 inch width. extrude grows that prism along +Y
# through the shell. boolean_subtract cuts it out, so the front and the
# back are both open.
#
# Each rack unit gets two nodes, one on the front and one on the
# back, centered on that unit of the opening. F1 and B1 are the bottom unit.
# Front nodes are at y = 0 with gamma -90, so +X points out the front (-Y)
# and +Z points up. Back nodes are at y = depth with gamma 90, so +X points
# out the back (+Y) and +Z still points up. Each of these nodes has source
# "build", so the next build places them again. A node with source "gui"
# keeps the pose saved in attributes.json. A gui node with the same id
# as one of these stops the build with an error. Other attributes in that file stay.

if "depth" not in globals() or "units" not in globals():
    raise ValueError("depth and units are required")
depth = float(depth)
units = float(units)
if depth <= 0 or units <= 0:
    raise ValueError("depth and units must be greater than 0")

unit = 1.75
opening_height = units * unit
outer_height = opening_height + 2.0
half_outer = 9.5
half_opening = 8.5
z0 = 1.0
z1 = z0 + opening_height

model = cad.new()
cad.sketch(
    model,
    "shell",
    "right",
    {
        "a": (-half_outer, 0.0),
        "b": (half_outer, 0.0),
        "c": (half_outer, depth),
        "d": (-half_outer, depth),
    },
    [("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")],
)
shell = cad.extrude(model, "shell", outer_height)
cad.sketch(
    model,
    "opening",
    "front",
    {
        "a": (z0, -half_opening),
        "b": (z1, -half_opening),
        "c": (z1, half_opening),
        "d": (z0, half_opening),
    },
    [("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")],
)
opening = cad.extrude(model, "opening", depth)
cad.boolean_subtract(opening, shell)

# U numbers on eight strips, two at each vertical corner of the shell. The
# u-side-* strips are in the plane of a side wall, x = -9.5 or 9.5, sticking
# strip_in out past the front (y < 0) or the back (y > depth). The u-face-*
# strips are in the plane of the front (y = 0) or the back (y = depth),
# hanging strip_in off the side, past x = -9.5 or 9.5. Each is
# outer_height tall, top row at z = outer_height. All eight use
# body_images/u_strip.png, drawn again on every build. Each unit band has a
# tick across the strip at its edges and its number in the middle. The
# numbers are black on #EEEEEE, the surface color of the physical drawing.
# The strip is opaque, and the viewers show it from both sides.
from PIL import Image, ImageDraw, ImageFont

strip_in = 1.5
strip_px_per_in = min(48.0, 4096.0 / outer_height)
strip_w = max(1, int(round(strip_in * strip_px_per_in)))
strip_h = max(1, int(round(outer_height * strip_px_per_in)))
strip = Image.new("RGBA", (strip_w, strip_h), (238, 238, 238, 255))
draw = ImageDraw.Draw(strip)
band_start = z0
index = 1
while band_start < z1:
    band = unit if band_start + unit <= z1 else z1 - band_start
    font = ImageFont.load_default(size=max(1, int(round(min(0.8, band * 0.8) * strip_px_per_in))))
    for z in (band_start, band_start + band):
        y = (outer_height - z) * strip_px_per_in
        draw.line([(0, y), (strip_w, y)], fill=(120, 120, 120, 255), width=max(1, int(round(0.05 * strip_px_per_in))))
    draw.text(
        (strip_w / 2, (outer_height - band_start - band / 2) * strip_px_per_in),
        str(index),
        fill=(0, 0, 0, 255),
        font=font,
        anchor="mm",
    )
    band_start += unit
    index += 1
images_dir = fileio.dirpath("body_images")
os.makedirs(images_dir, exist_ok=True)
strip_path = os.path.join(images_dir, "u_strip.png")
strip.save(strip_path)

beside = half_outer + strip_in / 2
for name, x, y, normal in (
    ("u-side-front-left", -half_outer, -strip_in / 2, [-1, 0, 0]),
    ("u-side-front-right", half_outer, -strip_in / 2, [1, 0, 0]),
    ("u-side-back-left", -half_outer, depth + strip_in / 2, [-1, 0, 0]),
    ("u-side-back-right", half_outer, depth + strip_in / 2, [1, 0, 0]),
    ("u-face-front-left", -beside, 0.0, [0, -1, 0]),
    ("u-face-front-right", beside, 0.0, [0, -1, 0]),
    ("u-face-back-left", -beside, depth, [0, 1, 0]),
    ("u-face-back-right", beside, depth, [0, 1, 0]),
):
    cad.decal(
        model,
        name,
        strip_path,
        [x, y, outer_height / 2],
        normal,
        [0, 0, 1],
        strip_in,
        outer_height,
    )

# Front and back picture: body_images/rack_face.png. It covers the whole
# face, 19 inches wide and outer_height tall, top row at z = outer_height.
# The 1 inch wall around the opening is opaque. The two side walls are rails
# with no holes and a tick at the edges of each unit. The numbers are on the
# u-face-* strips beside the rails. The opening, 17 inches by units * 1.75,
# is clear. The face is
# the same mirrored left to right, so one picture reads right from the front
# and from the back. Its edges are opaque, so the viewers do not crop it.
face_px_per_in = min(48.0, 4096.0 / outer_height)
face_w = max(1, int(round(2 * half_outer * face_px_per_in)))
face_h = max(1, int(round(outer_height * face_px_per_in)))
face = Image.new("RGBA", (face_w, face_h), (45, 47, 50, 255))
draw = ImageDraw.Draw(face)


def face_point(x, z):
    return ((x + half_outer) * face_px_per_in, (outer_height - z) * face_px_per_in)


for left, right in ((-half_outer, -half_opening), (half_opening, half_outer)):
    draw.rectangle(
        [face_point(left, z1), face_point(right, z0)],
        fill=(72, 75, 80, 255),
    )
band_start = z0
while band_start < z1:
    band = unit if band_start + unit <= z1 else z1 - band_start
    for sign in (-1, 1):
        for z in (band_start, band_start + band):
            draw.line(
                [face_point(sign * half_opening, z), face_point(sign * half_outer, z)],
                fill=(150, 150, 150, 255),
                width=max(1, int(round(0.03 * face_px_per_in))),
            )
    band_start += unit
draw.rectangle(
    [face_point(-half_opening, z1), face_point(half_opening, z0)],
    fill=(0, 0, 0, 0),
)
face_path = os.path.join(images_dir, "rack_face.png")
face.save(face_path)

# "front" is the shell face at y = 0 and "back" is the face at y = depth.
for name, source in (("front", "shell-a-b"), ("back", "shell-c-d")):
    model.surfaces[name] = {
        "plane": model.surfaces[source]["plane"],
        "png": None,
        "orientation": None,
    }
    cad.attach_png(model, name, face_path, 0)
cad.save_step(model, fileio.path("body"))

band_start = z0
index = 1
while band_start < z1:
    band = unit if band_start + unit <= z1 else z1 - band_start
    center = band_start + band / 2
    cad.node(model, f"F{index}", [0, 0, center], gamma=-90)
    cad.node(model, f"B{index}", [0, depth, center], gamma=90)
    band_start += unit
    index += 1

nodes_path = fileio.path("attributes")
saved_body = None
if os.path.isfile(nodes_path):
    from harnice.utils import physical_body

    saved_body = physical_body.load_body(nodes_path)
if saved_body:
    cad.keep_gui_nodes(model, saved_body["nodes"])
cad.save_nodes(model, nodes_path)
