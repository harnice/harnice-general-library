import math
import os
import re

from harnice import fileio
from harnice.utils import block_diagram_utils, pdf_drawings_utils, system_symbol_utils, system_utils
from harnice.utils import trace_overlays as drawn_overlays

# ARGS
# artifact_id = unique instance name. The file is {artifact_id}-master.svg.
# scale = drawing scale baked into the master. 1 is the block diagram size.
# The show_* arguments are the old block-diagram sheet checkboxes.
# True leaves that layer visible. False sets display="none". Omitted flags are
# True, except show_harness_traces: harness traces (one trace per harness, as
# in the console's Analyze harnesses view) are drawn only when it is True.
# The channel, circuit and harness traces are the skinny-channels,
# skinny-circuits and skinny-harnesses overlays drawn earlier in the build
# instructions.
# overlays = optional list of trace overlay names (trace_overlays.draw calls
# made earlier in the build instructions). The sheet then draws exactly those
# overlays, first listed at the bottom, instead of the channel, circuit and
# harness traces, and the three show_*_traces flags must be left out. Draw
# them with print_scale equal to this scale so lengths print at the sizes given.
# Under the overlays the diagram shows only its devices: show_harnesses,
# show_mating_connectors and show_harness_labels are False unless set True.
# A subsystem whose Trace overlay is "adopt" shows the sheet's overlays too,
# or its plain wires when it has none of them.
#
# build_utils.run_macro(
#     "block-diagram-svg-exporter",
#     "macros/system_artifacts",
#     "https://github.com/harnice/harnice-general-library",
#     artifact_id="block-diagram-1",
#     scale=1,
#     show_boundary=True,
#     show_devices=True,
#     show_subsystems=True,
#     show_harnesses=True,
#     show_mating_connectors=True,
#     show_external_interface_flags=True,
#     show_harness_labels=True,
#     show_channel_traces=True,
#     show_circuit_traces=True,
#     show_harness_traces=False,
# )
#
# build_utils.run_macro(
#     "block-diagram-svg-exporter",
#     "macros/system_artifacts",
#     "https://github.com/harnice/harnice-general-library",
#     artifact_id="signal-flow-sheet",
#     overlays=["signal-flow"],
# )

artifact_mpn = "block-diagram-svg-exporter"

_SHOW_FLAGS = (
    "show_boundary",
    "show_devices",
    "show_subsystems",
    "show_harnesses",
    "show_mating_connectors",
    "show_external_interface_flags",
    "show_harness_labels",
    "show_channel_traces",
    "show_circuit_traces",
    "show_harness_traces",
)

# Flags that are False when omitted, so existing sheets look the same.
_OFF_UNLESS_SET = ("show_harness_traces",)

# Flags for the skinny- trace layers. They do not apply when overlays is given.
_TRACE_FLAGS = ("show_channel_traces", "show_circuit_traces", "show_harness_traces")

# Flags that are False when omitted under overlays: the diagram shows only its
# devices, with no wires, buses, mating connectors or harness labels.
_OFF_UNDER_OVERLAYS = ("show_harnesses", "show_mating_connectors", "show_harness_labels")


def macro_file_structure():
    return {
        f"{artifact_id}-master.svg": "output svg",
    }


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


def export_block_diagram_master_svg(svg_text, master_name, scale, show):
    """Block-diagram markup as a normal ``{master_name}-master.svg`` document."""

    def element_bounds(text, element_id):
        """Open-tag end and matching close start for ``id``, or None."""
        needle = f'id="{element_id}"'
        attr_i = text.find(needle)
        if attr_i < 0:
            return None
        start = text.rfind("<", 0, attr_i)
        if start < 0:
            return None
        name_m = re.match(r"<([A-Za-z_][\w:.-]*)", text[start:])
        if not name_m:
            return None
        tag = name_m.group(1)
        gt = text.find(">", start)
        if gt < 0:
            return None
        open_tag = text[start : gt + 1]
        if open_tag.rstrip().endswith("/>"):
            return (gt + 1, gt + 1, tag)
        open_re = re.compile(rf"<{re.escape(tag)}\b", re.IGNORECASE)
        close_re = re.compile(rf"</{re.escape(tag)}\s*>", re.IGNORECASE)
        depth = 0
        pos = start
        while pos < len(text):
            om = open_re.search(text, pos)
            cm = close_re.search(text, pos)
            if cm is None:
                return None
            if om is not None and om.start() < cm.start():
                ogt = text.find(">", om.start())
                if ogt >= 0 and text[om.start() : ogt + 1].rstrip().endswith("/>"):
                    pos = ogt + 1
                    continue
                depth += 1
                pos = om.end()
                continue
            depth -= 1
            if depth == 0:
                return (gt + 1, cm.start(), tag)
            pos = cm.end()
        return None

    def hide_by_id(text, element_id):
        needle = f'id="{element_id}"'
        attr_i = text.find(needle)
        if attr_i < 0:
            return text
        start = text.rfind("<", 0, attr_i)
        gt = text.find(">", start)
        if start < 0 or gt < 0:
            return text
        tag = text[start : gt + 1]
        if re.search(r"\bdisplay\s*=", tag):
            tag = re.sub(
                r'\bdisplay\s*=\s*"[^"]*"', 'display="none"', tag, count=1
            )
        elif tag.endswith("/>"):
            tag = tag[:-2].rstrip() + ' display="none"/>'
        else:
            tag = tag[:-1].rstrip() + ' display="none">'
        return text[:start] + tag + text[gt + 1 :]

    def hide_placed(text, show_devices, show_subsystems):
        if show_devices and show_subsystems:
            return text
        bounds = element_bounds(text, "devices")
        if bounds is None:
            return text
        inner_start, inner_end, _tag = bounds
        ids = []
        depth = 0
        pos = inner_start
        token_re = re.compile(r"</?g\b[^>]*>", re.IGNORECASE)
        while pos < inner_end:
            match = token_re.search(text, pos, inner_end)
            if match is None:
                break
            token = match.group(0)
            if token.startswith("</"):
                depth -= 1
                pos = match.end()
                continue
            if depth == 0 and not token.rstrip().endswith("/>"):
                class_m = re.search(r'\bclass="([^"]*)"', token)
                classes = set((class_m.group(1) if class_m else "").split())
                if "subsystem" in classes:
                    kind = "subsystem"
                elif "device" in classes:
                    kind = "device"
                else:
                    kind = ""
                id_m = re.search(r'\bid="([^"]*)"', token)
                if kind == "device" and not show_devices and id_m:
                    ids.append(id_m.group(1))
                elif kind == "subsystem" and not show_subsystems and id_m:
                    ids.append(id_m.group(1))
            if not token.rstrip().endswith("/>"):
                depth += 1
            pos = match.end()
        for placed_id in ids:
            text = hide_by_id(text, placed_id)
        return text

    def take_element(text, element_id):
        """Remove the whole element with ``id`` from text.

        Returns (text without it, the element's markup). The markup is ""
        when the id is not there.
        """
        bounds = element_bounds(text, element_id)
        if bounds is None:
            return text, ""
        inner_start, inner_end, _tag = bounds
        start = text.rfind("<", 0, text.find(f'id="{element_id}"'))
        if inner_start == inner_end and text[start:inner_start].rstrip().endswith(
            "/>"
        ):
            end = inner_start
        else:
            end = text.find(">", inner_end) + 1
        return text[:start] + text[end:], text[start:end]

    def stack_layers(inner, traces):
        """Paint order, bottom to top.

        Devices and subsystems (and anything else, like the boundary) first,
        then harness traces, circuit traces, channel traces, harnesses, external interface
        flags, and mating connectors last so they are always on top.
        """
        rest = inner
        if not traces:
            rest, traces = take_element(rest, "applied-traces")
        if traces:
            traces, channel = take_element(traces, "channel_traces")
            traces, circuit = take_element(traces, "circuit_traces")
            traces, harness = take_element(traces, "harness_traces")
            open_end = traces.find(">") + 1
            close_start = traces.rfind("</")
            traces = (
                traces[:open_end]
                + traces[open_end:close_start].rstrip()
                + "\n"
                + "\n".join(part for part in (harness, circuit, channel) if part)
                + "\n"
                + traces[close_start:]
            )
        rest, harnesses = take_element(rest, "harnesses")
        rest, flags = take_element(rest, "external-interface-flags")
        rest, omissions = take_element(rest, "mating-connector-omissions")
        rest, mating = take_element(rest, "mating-connectors")
        layers = (rest.rstrip(), traces, harnesses, flags, omissions, mating)
        return "\n".join(layer for layer in layers if layer.strip())

    def contents_name(text):
        match = re.search(r'id="([^"]+)-contents-start"', text)
        if not match:
            raise ValueError("Block diagram has no contents-start group")
        return match.group(1)

    def root_open_tag(text):
        match = re.search(r"<svg\b[^>]*>", text, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return '<svg xmlns="http://www.w3.org/2000/svg">'
        return match.group(0)

    if not isinstance(scale, (int, float)) or isinstance(scale, bool):
        raise TypeError(f"scale must be a number; got {scale!r}")
    scale = float(scale)
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("scale must be a positive number")

    text = pdf_drawings_utils.strip_configuration_elements(svg_text)
    group_ids = (
        ("boundary", show["show_boundary"]),
        ("harnesses", show["show_harnesses"]),
        ("mating-connectors", show["show_mating_connectors"]),
        ("external-interface-flags", show["show_external_interface_flags"]),
        ("harness-segment-refdes-labels", show["show_harness_labels"]),
        ("channel_traces", show["show_channel_traces"]),
        ("circuit_traces", show["show_circuit_traces"]),
    )
    for element_id, visible in group_ids:
        if not visible:
            text = hide_by_id(text, element_id)
    # Harness traces are saved hidden in the block diagram; show them on request.
    if show["show_harness_traces"]:
        needle = 'id="harness_traces"'
        attr_i = text.find(needle)
        if attr_i >= 0:
            start = text.rfind("<", 0, attr_i)
            gt = text.find(">", start)
            tag = re.sub(r'\s*\bdisplay\s*=\s*"[^"]*"', "", text[start : gt + 1], count=1)
            text = text[:start] + tag + text[gt + 1 :]
    text = hide_placed(text, show["show_devices"], show["show_subsystems"])

    source_name = contents_name(text)
    bounds = element_bounds(text, f"{source_name}-contents-start")
    if bounds is None:
        raise ValueError("Block diagram contents-start group was not found")
    inner_start, inner_end, _tag = bounds
    inner = text[inner_start:inner_end]
    trace_bounds = element_bounds(text, "applied-traces")
    traces = ""
    if trace_bounds is not None:
        trace_open = text.rfind("<", 0, trace_bounds[0])
        trace_close = text.find(">", trace_bounds[1])
        if trace_open >= 0 and trace_close >= 0:
            if not (inner_start <= trace_open and trace_close <= inner_end):
                traces = text[trace_open : trace_close + 1]

    scale_text = str(int(scale)) if scale == int(scale) else format(scale, "g")
    body = stack_layers(inner, traces)
    body = f'<g transform="scale({scale_text})">\n{body}\n</g>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        + root_open_tag(text)
        + "\n"
        + f'  <g id="{master_name}-contents-start">\n'
        + body
        + "\n"
        + "  </g>\n"
        + f'  <g id="{master_name}-contents-end"></g>\n'
        + "</svg>\n"
    )


def _flag(name, under_overlays=False):
    if name not in globals() or globals()[name] is None:
        if under_overlays and name in _OFF_UNDER_OVERLAYS:
            return False
        return name not in _OFF_UNLESS_SET
    value = globals()[name]
    if isinstance(value, bool):
        return value
    raise TypeError(f"{name} must be True or False; got {value!r}")


if __name__ == "__main__":
    if "base_directory" not in globals() or base_directory is None:
        base_directory = os.path.join("instance_data", "macro", artifact_id)
    if "scale" not in globals() or scale is None:
        scale = 1

    os.makedirs(dirpath(None), exist_ok=True)

    diagram_path = fileio.path("block diagram")
    if not diagram_path or not os.path.isfile(diagram_path):
        raise FileNotFoundError("Block diagram not found")
    with open(diagram_path, encoding="utf-8") as handle:
        diagram_text = handle.read()
    overlays = globals().get("overlays")
    if overlays is not None:
        if not isinstance(overlays, (list, tuple)) or not all(
            isinstance(name, str) for name in overlays
        ):
            raise TypeError(f"overlays must be a list of overlay names; got {overlays!r}")
        for flag in _TRACE_FLAGS:
            if globals().get(flag) is not None:
                raise TypeError(
                    f"{flag} does not apply when overlays is given; "
                    "the sheet draws exactly the overlays listed"
                )
        repeated = sorted({name for name in overlays if overlays.count(name) > 1})
        if repeated:
            raise ValueError(f"overlays lists {repeated} more than once")
        available = [overlay["name"] for overlay in drawn_overlays.drawn()]
        missing = [name for name in overlays if name not in available]
        if missing:
            raise ValueError(
                f"overlays {missing} were not drawn before this macro ran "
                f"(drawn so far: {available or 'none'}). Call trace_overlays.draw "
                "for them earlier in the build instructions."
            )
        layers = "\n".join(
            f'<g id="trace-overlay-{name}">{drawn_overlays.read_markup(name)}</g>'
            for name in overlays
        )
        group = f'<g id="applied-traces">\n{layers}\n</g>\n'
        span = block_diagram_utils.find_svg_element_span(diagram_text, "applied-traces")
        if span is None:
            start = end = diagram_text.rfind("</svg>")
        else:
            start, _open_end, _close_start, end = span
        diagram_text = diagram_text[:start] + group + diagram_text[end:]
        diagram_text = system_symbol_utils.adopt_trace_overlays(diagram_text, overlays)
    else:
        skinny_markup = [drawn_overlays.read_markup(name) for name in drawn_overlays.SKINNY_NAMES]
        if any(markup is not None for markup in skinny_markup):
            diagram_text = block_diagram_utils.replace_block_diagram_applied_traces(
                diagram_text, *[markup or "" for markup in skinny_markup]
            )
            # SKINNY_NAMES and _TRACE_FLAGS are in the same order.
            shown = [
                name
                for name, flag in zip(drawn_overlays.SKINNY_NAMES, _TRACE_FLAGS)
                if _flag(flag)
            ]
            diagram_text = system_symbol_utils.adopt_trace_overlays(diagram_text, shown)
        else:
            # Build instructions written before trace_overlays: draw the traces
            # from svg_utils.trace_overlay_style, as before.
            try:
                diagram_text = system_utils.apply_block_diagram_trace_overlays(diagram_text)
            except ValueError as exc:
                if "No harness wire segments" not in str(exc):
                    raise

    show = {name: _flag(name, overlays is not None) for name in _SHOW_FLAGS}
    master_svg = export_block_diagram_master_svg(
        diagram_text, artifact_id, scale, show
    )
    with open(path("output svg"), "w", encoding="utf-8") as handle:
        handle.write(master_svg)
