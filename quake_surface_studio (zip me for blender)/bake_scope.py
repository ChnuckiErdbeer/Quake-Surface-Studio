"""Pure helpers for partial SLOPGATE lightmap bakes.

This module deliberately has no Blender dependency so face filtering and
atlas-region updates can be covered by the standalone Python test suite.
"""

from __future__ import annotations

import math


# Bound edge-coverage reconstruction to at most 32x amplification.
MIN_RGB_COVERAGE = 0.03125


def normalize_coverage_rgb(rgb, coverage, *, minimum_coverage=MIN_RGB_COVERAGE):
    """Undo raster edge coverage from linear RGB captured over a black background.

    Eevee's Combined pass and a constant-white receiver AOV are both antialiased
    at polygon edges. The RGB value therefore contains the same fractional
    coverage as the AOV. Dividing by that coverage reconstructs the surface
    value at a geometry-valid luxel centre. Coverage below 1/32 is rejected,
    bounding the correction to at most 32x instead of amplifying near-empty pixels.
    """
    if len(rgb) != 3:
        raise ValueError("A coverage-corrected RGB sample must contain three channels.")
    try:
        values = tuple(float(channel) for channel in rgb)
        amount = float(coverage)
        minimum = float(minimum_coverage)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("RGB coverage inputs must be numeric.") from exc
    if not all(math.isfinite(channel) for channel in values):
        raise ValueError("RGB coverage sample contains a non-finite channel.")
    if not math.isfinite(amount):
        raise ValueError("Receiver coverage must be finite.")
    if not math.isfinite(minimum) or minimum <= 0.0 or minimum > 1.0:
        raise ValueError("Minimum receiver coverage must be in the range (0, 1].")
    if amount < minimum:
        raise ValueError(
            f"Receiver coverage {amount:.7g} is below the safe minimum {minimum:.7g}."
        )
    if amount > 1.001:
        raise ValueError(
            f"Receiver coverage {amount:.7g} exceeds the expected unit range."
        )
    # Tolerate tiny floating-point overshoot from the AOV buffer.
    amount = min(1.0, amount)
    return tuple(channel / amount for channel in values)


def sample_rgb_alpha_from_buffer(pixels, width, height, channels, x, y):
    """Sample RGB and straight alpha from a packed image pixel buffer.

    Coordinates retain the existing nearest-pixel convention used by the
    Eevee EXR sampler. Returns None for out-of-bounds or malformed buffers.
    """
    try:
        width = int(width)
        height = int(height)
        channels = int(channels)
        ix = int(round(float(x)))
        iy = int(round(float(y)))
    except (TypeError, ValueError, OverflowError):
        return None
    if width <= 0 or height <= 0 or channels < 3:
        return None
    if ix < 0 or iy < 0 or ix >= width or iy >= height:
        return None
    offset = (iy * width + ix) * channels
    if offset + 2 >= len(pixels):
        return None
    rgb = tuple(float(pixels[offset + channel]) for channel in range(3))
    alpha = float(pixels[offset + 3]) if channels >= 4 and offset + 3 < len(pixels) else None
    return rgb, alpha


def resolve_target_faces(
    face_count: int,
    selected_faces=None,
    directly_lit_faces=None,
    *,
    use_selected_faces: bool = False,
    use_selected_lights: bool = False,
) -> list[int]:
    """Return stable mesh-polygon indices after applying active bake filters."""
    count = max(0, int(face_count))
    valid = set(range(count))
    targets = valid
    if use_selected_faces:
        targets &= {int(i) for i in (selected_faces or ()) if 0 <= int(i) < count}
    if use_selected_lights:
        targets &= {int(i) for i in (directly_lit_faces or ()) if 0 <= int(i) < count}
    return sorted(targets)


def face_luxel_rectangles(
    face_indices,
    atlas_x,
    atlas_y,
    sample_width,
    sample_height,
    *,
    image_width: int,
    image_height: int,
    resolution: int = 1,
    lightmap_scale: int = 1,
    gutter: int = 0,
    padding: int = 0,
):
    """Return clipped atlas pixel rectangles for selected face luxel regions.

    Coordinates use Blender image pixel orientation (UV origin at bottom-left).
    Rectangles include the reserved gutter/padding so bake edge extension can
    update the selected face's own atlas allocation without touching other faces.
    """
    width = max(0, int(image_width))
    height = max(0, int(image_height))
    resolution = max(1, int(resolution))
    scale = max(1, int(lightmap_scale)) * resolution
    gutter = max(0, int(gutter))
    padding = max(0, int(padding))
    if len(atlas_x) != len(atlas_y) or len(atlas_x) != len(sample_width) or len(atlas_x) != len(sample_height):
        raise ValueError("Face atlas attribute arrays must have matching lengths.")

    rectangles = []
    for raw_index in face_indices:
        index = int(raw_index)
        if index < 0 or index >= len(atlas_x):
            continue
        sample_w = max(0, int(sample_width[index]))
        sample_h = max(0, int(sample_height[index]))
        if sample_w <= 0 or sample_h <= 0:
            continue
        x0 = int(atlas_x[index]) * resolution + gutter - padding
        x1 = int(atlas_x[index]) * resolution + gutter + sample_w * scale + padding
        top_y0 = int(atlas_y[index]) * resolution + gutter
        top_y1 = top_y0 + sample_h * scale
        # BSP atlas attributes use top-left rows; Blender image pixels use
        # bottom-left rows. Convert before touching pixel buffers.
        y0 = height - (top_y1 + padding)
        y1 = height - top_y0 + padding
        x0 = max(0, min(width, x0))
        y0 = max(0, min(height, y0))
        x1 = max(0, min(width, x1))
        y1 = max(0, min(height, y1))
        if x1 > x0 and y1 > y0:
            rectangles.append((x0, y0, x1, y1))
    return rectangles


def _merged_row_intervals(rectangles, image_width: int, image_height: int):
    """Yield row intervals with overlaps merged."""
    rows = {}
    for rect in rectangles:
        x0, y0, x1, y1 = (int(value) for value in rect)
        x0 = max(0, min(int(image_width), x0))
        x1 = max(0, min(int(image_width), x1))
        y0 = max(0, min(int(image_height), y0))
        y1 = max(0, min(int(image_height), y1))
        if x1 <= x0 or y1 <= y0:
            continue
        for y in range(y0, y1):
            rows.setdefault(y, []).append((x0, x1))

    for y in sorted(rows):
        intervals = sorted(rows[y])
        if not intervals:
            continue
        start, end = intervals[0]
        for next_start, next_end in intervals[1:]:
            if next_start <= end:
                end = max(end, next_end)
            else:
                yield y, start, end
                start, end = next_start, next_end
        yield y, start, end



def merge_rgba_regions(
    destination,
    source,
    image_width: int,
    image_height: int,
    rectangles,
    factor: float = 1.0,
):
    """Copy and scale source RGBA pixels only inside selected rectangles.

    Pixels outside the requested regions are never modified, so a partial bake
    preserves the rest of the existing lightmap. Overlapping rectangles are
    merged to prevent a pixel being scaled more than once.
    """
    width = int(image_width)
    height = int(image_height)
    expected = width * height * 4
    if width < 0 or height < 0 or len(destination) != expected or len(source) != expected:
        raise ValueError("RGBA pixel buffers do not match the supplied image dimensions.")
    scale = max(0.0, float(factor))
    changed = 0
    for y, x0, x1 in _merged_row_intervals(rectangles, width, height):
        offset = (y * width + x0) * 4
        for _x in range(x0, x1):
            destination[offset] = max(0.0, float(source[offset]) * scale)
            destination[offset + 1] = max(0.0, float(source[offset + 1]) * scale)
            destination[offset + 2] = max(0.0, float(source[offset + 2]) * scale)
            destination[offset + 3] = 1.0
            offset += 4
            changed += 1
    return changed

def dilate_rgba_gutters(pixels, image_width: int, image_height: int, core_rectangles, padding: int = 0):
    """Extend each face's own edge texels into its reserved atlas gutter.

    Coordinates are bottom-up pixel rectangles (x0, y0, x1, y1), with the
    upper bounds exclusive. Padding is in working-image pixels. Core texels
    are never changed, and gutter pixels copy the nearest texel inside the
    same face rectangle; adjacent islands are never blended.
    """
    width, height = int(image_width), int(image_height)
    expected = width * height * 4
    if width <= 0 or height <= 0 or len(pixels) != expected:
        raise ValueError("RGBA pixel buffer does not match the supplied image dimensions.")
    pad = int(padding)
    if pad < 0:
        raise ValueError("Gutter padding cannot be negative.")
    if pad == 0:
        return 0

    regions = []
    for rectangle in core_rectangles:
        if len(rectangle) != 4:
            raise ValueError("Each face core rectangle must contain four coordinates.")
        x0, y0, x1, y1 = (int(value) for value in rectangle)
        x0, x1 = max(0, x0), min(width, x1)
        y0, y1 = max(0, y0), min(height, y1)
        if x1 <= x0 or y1 <= y0:
            continue
        expanded = (
            max(0, x0 - pad), max(0, y0 - pad),
            min(width, x1 + pad), min(height, y1 + pad),
        )
        regions.append(((x0, y0, x1, y1), expanded))

    # A packed layout must reserve enough space for both one-sided gutters.
    # Fail closed rather than allowing one face to overwrite another.
    for index, (_core_a, rect_a) in enumerate(regions):
        ax0, ay0, ax1, ay1 = rect_a
        for _core_b, rect_b in regions[index + 1:]:
            bx0, by0, bx1, by1 = rect_b
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                raise ValueError("Expanded lightmap face gutters overlap; atlas packing needs more padding.")

    changed = 0
    for (x0, y0, x1, y1), (ex0, ey0, ex1, ey1) in regions:
        for y in range(ey0, ey1):
            source_y = min(y1 - 1, max(y0, y))
            for x in range(ex0, ex1):
                if x0 <= x < x1 and y0 <= y < y1:
                    continue
                source_x = min(x1 - 1, max(x0, x))
                source_offset = (source_y * width + source_x) * 4
                target_offset = (y * width + x) * 4
                pixels[target_offset] = pixels[source_offset]
                pixels[target_offset + 1] = pixels[source_offset + 1]
                pixels[target_offset + 2] = pixels[source_offset + 2]
                pixels[target_offset + 3] = pixels[source_offset + 3]
                changed += 1
    return changed



def collapse_rgba_luxel_blocks(
    pixels,
    image_width: int,
    image_height: int,
    core_rectangles,
    block_size: int,
):
    """Reduce each supersampled luxel with a 2x2 sub-luxel quadrature.

    A Quake lightmap stores one value per luxel. When the editable atlas stores
    multiple pixels per luxel, sample the four quarter/three-quarter positions
    across the block and average them into that one value. This preserves
    sub-luxel coverage from Cycles (especially narrow spot-light cones) instead
    of sampling only the block centre, which can miss illumination near an edge.
    For a 2x block the four quadrature points coincide with its four pixels.
    For larger blocks each point is bilinearly interpolated.

    Rectangles are bottom-up core pixel bounds with exclusive upper limits.
    Gutters and pixels outside the supplied face cores are never modified.
    Returns the number of luxel blocks processed.
    """
    width, height = int(image_width), int(image_height)
    block = int(block_size)
    expected = width * height * 4
    if width <= 0 or height <= 0 or len(pixels) != expected:
        raise ValueError("RGBA pixel buffer does not match the supplied image dimensions.")
    if block < 1:
        raise ValueError("Luxel block size must be at least one pixel.")

    regions = []
    for rectangle in core_rectangles:
        if len(rectangle) != 4:
            raise ValueError("Each face core rectangle must contain four coordinates.")
        x0, y0, x1, y1 = (int(value) for value in rectangle)
        if x0 < 0 or y0 < 0 or x1 > width or y1 > height or x1 <= x0 or y1 <= y0:
            raise ValueError("A face core rectangle lies outside the image or is empty.")
        if (x1 - x0) % block or (y1 - y0) % block:
            raise ValueError("Face core dimensions must be exact multiples of the luxel block size.")
        regions.append((x0, y0, x1, y1))

    for index, rect_a in enumerate(regions):
        ax0, ay0, ax1, ay1 = rect_a
        for rect_b in regions[index + 1:]:
            bx0, by0, bx1, by1 = rect_b
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                raise ValueError("Face core rectangles overlap; atlas metadata is inconsistent.")

    # Pixel indices denote pixel centres. These coordinates therefore land at
    # the centres of the four quarter-block quadrants, not at the block centre.
    sample_positions = (
        (0.0,) if block == 1
        else (block * 0.25 - 0.5, block * 0.75 - 0.5)
    )
    processed = 0
    for x0, y0, x1, y1 in regions:
        for by in range(y0, y1, block):
            for bx in range(x0, x1, block):
                sample = [0.0, 0.0, 0.0, 0.0]
                sample_count = 0
                for sample_y in sample_positions:
                    sy0 = max(0, min(block - 1, int(math.floor(sample_y))))
                    sy1 = min(sy0 + 1, block - 1)
                    fy = max(0.0, min(1.0, sample_y - sy0))
                    for sample_x in sample_positions:
                        sx0 = max(0, min(block - 1, int(math.floor(sample_x))))
                        sx1 = min(sx0 + 1, block - 1)
                        fx = max(0.0, min(1.0, sample_x - sx0))
                        offsets = (
                            ((by + sy0) * width + bx + sx0) * 4,
                            ((by + sy0) * width + bx + sx1) * 4,
                            ((by + sy1) * width + bx + sx0) * 4,
                            ((by + sy1) * width + bx + sx1) * 4,
                        )
                        for channel in range(4):
                            top = (
                                float(pixels[offsets[0] + channel]) * (1.0 - fx)
                                + float(pixels[offsets[1] + channel]) * fx
                            )
                            bottom = (
                                float(pixels[offsets[2] + channel]) * (1.0 - fx)
                                + float(pixels[offsets[3] + channel]) * fx
                            )
                            sample[channel] += top * (1.0 - fy) + bottom * fy
                        sample_count += 1
                inverse_count = 1.0 / sample_count
                sample = [value * inverse_count for value in sample]
                for py in range(by, by + block):
                    offset = (py * width + bx) * 4
                    for _px in range(bx, bx + block):
                        pixels[offset] = sample[0]
                        pixels[offset + 1] = sample[1]
                        pixels[offset + 2] = sample[2]
                        pixels[offset + 3] = sample[3]
                        offset += 4
                processed += 1
    return processed


def scale_rgba_regions(pixels, image_width: int, image_height: int, rectangles, factor: float):
    """Scale RGB only within selected atlas rectangles; leave other pixels intact.

    pixels is a mutable flat RGBA sequence (for example array('f')). Returns
    the number of pixels modified. Alpha is kept at 1.0 for touched lightmap
    pixels, matching the full-atlas SLOPGATE bake path.
    """
    width = int(image_width)
    height = int(image_height)
    expected = width * height * 4
    if width < 0 or height < 0 or len(pixels) != expected:
        raise ValueError("RGBA pixel buffer does not match the supplied image dimensions.")
    scale = max(0.0, float(factor))
    changed = 0
    for y, x0, x1 in _merged_row_intervals(rectangles, width, height):
        index = (y * width + x0) * 4
        for _x in range(x0, x1):
            pixels[index] = max(0.0, float(pixels[index]) * scale)
            pixels[index + 1] = max(0.0, float(pixels[index + 1]) * scale)
            pixels[index + 2] = max(0.0, float(pixels[index + 2]) * scale)
            pixels[index + 3] = 1.0
            index += 4
            changed += 1
    return changed



def eevee_shadow_exclusion_mask(keep_mask, excluded_receiver_face_indices=()):
    """Combine static shadow-policy inclusion with per-chart receiver exclusions.

    keep_mask is computed once from Quake model and surface policy. The
    returned face-domain mask is True for geometry removed from the shadow
    proxy, either by that static policy or by the active receiver chart.
    """
    exclusion_mask = [not bool(keep) for keep in keep_mask]
    for raw_index in excluded_receiver_face_indices:
        try:
            index = int(raw_index)
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(exclusion_mask):
            exclusion_mask[index] = True
    return exclusion_mask

__all__ = [
    "resolve_target_faces",
    "face_luxel_rectangles",
    "scale_rgba_regions",
    "merge_rgba_regions",
    "dilate_rgba_gutters",
    "collapse_rgba_luxel_blocks",
    "eevee_shadow_exclusion_mask",
]
