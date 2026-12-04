import os

from harnice import fileio
from harnice.utils import physical_drawing

# ARGS
# artifact_id = unique instance name for this run
# scale = drawing scale, same meaning as the formboard. 1 is full size.
# lineweight = stroke on the sheet, in px. It stays this thick when scale changes.
# hidden_instances = device names to leave out. A list, or one name.
# orientation = "front", "back", "left", "right", "top", or "bottom",
#   or the viewport as alpha, beta, gamma: {"alpha": 0, "beta": 0, "gamma": 0}
#   or [alpha, beta, gamma]. (0, 0, 0) is the front view (look along +Y,
#   +X to the right, +Z up). R = Rx(alpha) · Ry(beta) · Rz(gamma).
# bom_bubbles = True draws each device's BOM line number in a circle beside its
#   name. Default True. Call instances.assign_bom_line_numbers() before this
#   macro, or it prints a warning and draws no bubbles. A device with no line number gets no bubble.
#
# Face photos are <image> links to the PNG, relative to the revision.
# pdf_generator embeds those links as raster images in the PDF.
# Each device refdes is drawn at the body center. A face photo is drawn when
# any part of that face can be seen, even if its center is covered. Where
# photos overlap, the body you would actually see there is painted on top,
# so gear seen through an open rack frame covers the frame's face. A refdes
# sits on its own photo and under any closer body. A face with no PNG is
# filled white.
#
# build_utils.run_macro(
#     "physical_model_drawing",
#     "macros/system_artifacts",
#     "https://github.com/harnice/harnice-general-library",
#     artifact_id="physical-1",
#     scale=1,
#     lineweight=1,
#     hidden_instances=[],
#     orientation="front",
#     bom_bubbles=True,
# )

artifact_mpn = "physical_model_drawing"

if "scale" not in globals() or scale is None:
    scale = 1
if "lineweight" not in globals() or lineweight is None:
    lineweight = 1
if "hidden_instances" not in globals() or hidden_instances is None:
    hidden_instances = []
if "orientation" not in globals() or orientation is None:
    orientation = "front"
if "bom_bubbles" not in globals() or bom_bubbles is None:
    bom_bubbles = True


def macro_file_structure():
    return {
        f"{artifact_id}-master.svg": "output svg",
    }


if base_directory is None:
    base_directory = os.path.join("instance_data", "macro", artifact_id)


def path(target_value):
    return fileio.path(
        target_value,
        structure_dict=macro_file_structure(),
        base_directory=base_directory,
    )


def dirpath(target_value):
    return fileio.dirpath(
        target_value,
        structure_dict=macro_file_structure(),
        base_directory=base_directory,
    )


os.makedirs(dirpath(None), exist_ok=True)

# True is the Harnice default. Passed only when it differs, so a Harnice without
# BOM bubbles still draws the rest.
options = {}
if bom_bubbles is not True:
    options["bom_bubbles"] = bom_bubbles

svg_text = physical_drawing.render_system_drawing(
    artifact_id,
    scale=scale,
    lineweight=lineweight,
    orientation=orientation,
    hidden_instances=hidden_instances,
    **options,
)
with open(path("output svg"), "w", encoding="utf-8") as handle:
    handle.write(svg_text)
