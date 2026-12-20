import array
import ast
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import bake_scope


class EeveeBakeAttemptDiagnosticsContractTests(unittest.TestCase):
    def test_backend_persists_chart_progress_and_stage_timings(self):
        root = Path(__file__).resolve().parent.parent
        source = (root / "eevee_lightmap_bake.py").read_text(encoding="utf-8")
        self.assertIn("class EeveeBakeAttemptDiagnostics:", source)
        self.assertIn("eevee_bake_attempt.txt", source)
        for stage in (
            "shadow_proxy_build",
            "shadow_proxy_update",
            "render_and_write",
            "pixel_readback",
            "sample_validation_and_atlas",
            "capture_scene_cleanup",
        ):
            self.assertIn(f'stage="{stage}"', source)

    def test_bake_operator_records_full_exception_traceback(self):
        root = Path(__file__).resolve().parent.parent
        source = (root / "addon.py").read_text(encoding="utf-8")
        self.assertIn("progress=attempt", source)
        self.assertIn("attempt.fail(exc, traceback.format_exc())", source)
        self.assertIn("attempt.complete(result)", source)



class EeveePersistentShadowProxyContractTests(unittest.TestCase):
    def test_static_policy_mask_and_chart_receiver_mask_combine(self):
        self.assertEqual(
            bake_scope.eevee_shadow_exclusion_mask(
                [True, True, False, True, False],
                [1, 3, 3, -1, 99, "not-an-index"],
            ),
            [False, True, True, True, True],
        )

    def test_backend_builds_one_shadow_proxy_then_updates_per_chart(self):
        root = Path(__file__).resolve().parent.parent
        source = (root / "eevee_lightmap_bake.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        bake_function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bake_world_charts"
        )
        calls = [
            node.func.id for node in ast.walk(bake_function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        self.assertEqual(calls.count("_build_eevee_shadow_proxy"), 1)
        self.assertEqual(calls.count("_update_eevee_shadow_proxy"), 1)
        self.assertIn("GeometryNodeDeleteGeometry", source)
        self.assertIn("GeometryNodeInputNamedAttribute", source)
        self.assertIn('domain="FACE"', source)
        self.assertIn("attribute.data.foreach_set", source)
        self.assertNotIn("bmesh.from_mesh", source)
        self.assertNotIn("cleanup_chart_shadow_proxy", source)

class SelectiveBakeScopeTests(unittest.TestCase):
    def test_bake_luxel_values_are_assigned_before_nonfinite_validation(self):
        addon_path = Path(__file__).resolve().parent.parent / "addon.py"
        tree = ast.parse(addon_path.read_text(encoding="utf-8"))
        bake_functions = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            has_cycles_bake = any(
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and child.func.attr == "bake"
                for child in ast.walk(node)
            )
            names = [
                child for child in ast.walk(node)
                if isinstance(child, ast.Name) and child.id == "bake_values"
            ]
            if has_cycles_bake and names:
                bake_functions.append(names)
        self.assertEqual(len(bake_functions), 1)
        names = bake_functions[0]
        assignments = [
            node.lineno for node in names if isinstance(node.ctx, ast.Store)
        ]
        reads = [
            node.lineno for node in names if isinstance(node.ctx, ast.Load)
        ]
        self.assertEqual(len(assignments), 1)
        self.assertTrue(reads, "Bake luxel data must be validated after sampling")
        self.assertLess(
            assignments[0], min(reads),
            "bake_values must be assigned before any non-finite check or other read",
        )

    def test_full_scope_targets_every_face(self):
        self.assertEqual(
            bake_scope.resolve_target_faces(5),
            [0, 1, 2, 3, 4],
        )

    def test_selected_faces_scope_filters_invalid_indices(self):
        self.assertEqual(
            bake_scope.resolve_target_faces(
                5, [0, 2, 2, 99, -1], use_selected_faces=True
            ),
            [0, 2],
        )

    def test_selected_lights_scope_uses_directly_lit_faces(self):
        self.assertEqual(
            bake_scope.resolve_target_faces(
                5, directly_lit_faces=[1, 3, 4, 7],
                use_selected_lights=True,
            ),
            [1, 3, 4],
        )

    def test_combined_scope_intersects_face_and_light_masks(self):
        self.assertEqual(
            bake_scope.resolve_target_faces(
                6, [0, 1, 2, 4], [1, 2, 3],
                use_selected_faces=True, use_selected_lights=True,
            ),
            [1, 2],
        )

    def test_empty_selection_yields_no_targets(self):
        self.assertEqual(
            bake_scope.resolve_target_faces(
                4, [], [0, 1], use_selected_faces=True
            ),
            [],
        )

    def test_face_rectangles_convert_top_origin_to_blender_pixels(self):
        rects = bake_scope.face_luxel_rectangles(
            [0],
            [10], [20], [4], [3],
            image_width=128, image_height=128,
            resolution=2, lightmap_scale=1, gutter=2, padding=1,
        )
        self.assertEqual(rects, [(21, 79, 31, 87)])

    def test_region_merge_preserves_pixels_outside_target(self):
        original = array.array("f", [0.1, 0.2, 0.3, 1.0] * 16)
        baked = array.array("f", [2.0, 3.0, 4.0, 1.0] * 16)
        changed = bake_scope.merge_rgba_regions(
            original, baked, 4, 4, [(1, 1, 3, 3)], factor=0.5
        )
        self.assertEqual(changed, 4)
        for y in range(4):
            for x in range(4):
                offset = (y * 4 + x) * 4
                inside = 1 <= x < 3 and 1 <= y < 3
                if inside:
                    self.assertEqual(list(original[offset:offset + 4]), [1.0, 1.5, 2.0, 1.0])
                else:
                    self.assertAlmostEqual(original[offset], 0.1, places=6)
                    self.assertAlmostEqual(original[offset + 1], 0.2, places=6)
                    self.assertAlmostEqual(original[offset + 2], 0.3, places=6)
                    self.assertEqual(original[offset + 3], 1.0)

    def test_overlapping_rectangles_are_merged_without_double_scaling(self):
        pixels = array.array("f", [1.0, 1.0, 1.0, 1.0] * 9)
        changed = bake_scope.scale_rgba_regions(
            pixels, 3, 3, [(0, 0, 2, 2), (1, 1, 3, 3)], 2.0
        )
        self.assertEqual(changed, 7)
        self.assertEqual(pixels[(1 * 3 + 1) * 4], 2.0)

    def test_invalid_buffer_length_is_rejected(self):
        with self.assertRaises(ValueError):
            bake_scope.merge_rgba_regions([0.0], [0.0], 2, 2, [(0, 0, 1, 1)], 1.0)


class AtlasGutterDilationTests(unittest.TestCase):
    def test_gutter_copies_nearest_edge_texel_including_corners(self):
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * 25)
        width = height = 5
        colors = {
            (1, 1): (1.0, 0.0, 0.0, 1.0),
            (2, 1): (0.0, 1.0, 0.0, 1.0),
            (1, 2): (0.0, 0.0, 1.0, 1.0),
            (2, 2): (1.0, 1.0, 1.0, 1.0),
        }
        for (x, y), color in colors.items():
            offset = (y * width + x) * 4
            pixels[offset:offset + 4] = array.array("f", color)
        changed = bake_scope.dilate_rgba_gutters(
            pixels, width, height, [(1, 1, 3, 3)], padding=1
        )
        self.assertEqual(changed, 12)
        def color_at(x, y):
            offset = (y * width + x) * 4
            return tuple(pixels[offset:offset + 4])
        self.assertEqual(color_at(0, 0), colors[(1, 1)])
        self.assertEqual(color_at(3, 0), colors[(2, 1)])
        self.assertEqual(color_at(0, 3), colors[(1, 2)])
        self.assertEqual(color_at(3, 3), colors[(2, 2)])
        self.assertEqual(color_at(4, 4), (0.0, 0.0, 0.0, 1.0))

    def test_separate_faces_fill_only_their_own_reserved_gutters(self):
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * 40)
        width, height = 8, 5
        for y in range(1, 3):
            for x in range(1, 3):
                offset = (y * width + x) * 4
                pixels[offset:offset + 4] = array.array("f", (1.0, 0.0, 0.0, 1.0))
            for x in range(5, 7):
                offset = (y * width + x) * 4
                pixels[offset:offset + 4] = array.array("f", (0.0, 0.0, 1.0, 1.0))
        bake_scope.dilate_rgba_gutters(
            pixels, width, height, [(1, 1, 3, 3), (5, 1, 7, 3)], padding=1
        )
        left = pixels[(1 * width + 3) * 4:(1 * width + 3) * 4 + 4]
        right = pixels[(1 * width + 4) * 4:(1 * width + 4) * 4 + 4]
        self.assertEqual(tuple(left), (1.0, 0.0, 0.0, 1.0))
        self.assertEqual(tuple(right), (0.0, 0.0, 1.0, 1.0))

    def test_rejects_overlapping_expanded_gutters(self):
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * 49)
        with self.assertRaisesRegex(ValueError, "gutters overlap"):
            bake_scope.dilate_rgba_gutters(
                pixels, 7, 7, [(1, 1, 3, 3), (4, 1, 6, 3)], padding=1
            )

    def test_zero_padding_is_a_no_op(self):
        pixels = array.array("f", [0.25, 0.5, 0.75, 1.0] * 4)
        self.assertEqual(
            bake_scope.dilate_rgba_gutters(pixels, 2, 2, [(0, 0, 2, 2)], padding=0),
            0,
        )


    def test_luxel_block_canonicalization_uses_centre_and_preserves_gutters(self):
        width = height = 6
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * (width * height))
        # A 2x2 luxel block with different raster values. Its geometric centre
        # is the average of the four pixels, not the average of the whole block.
        values = {
            (1, 1): (0.2, 0.4, 0.6, 1.0),
            (2, 1): (0.4, 0.6, 0.8, 1.0),
            (1, 2): (0.6, 0.8, 1.0, 1.0),
            (2, 2): (0.8, 1.0, 1.2, 1.0),
        }
        for (x, y), rgba in values.items():
            offset = (y * width + x) * 4
            pixels[offset:offset + 4] = array.array("f", rgba)
        changed = bake_scope.collapse_rgba_luxel_blocks(
            pixels, width, height, [(1, 1, 3, 3)], block_size=2
        )
        self.assertEqual(changed, 1)
        expected = (0.5, 0.7, 0.9, 1.0)
        for y in (1, 2):
            for x in (1, 2):
                offset = (y * width + x) * 4
                for actual, target in zip(pixels[offset:offset + 4], expected):
                    self.assertAlmostEqual(actual, target, places=6)
        # Atlas gutter / unrelated pixels remain byte-for-byte untouched.
        self.assertEqual(tuple(pixels[(0 * width + 1) * 4:(0 * width + 1) * 4 + 4]),
                         (0.0, 0.0, 0.0, 1.0))

    def test_luxel_block_canonicalization_supports_1x_2x_and_4x(self):
        for block in (1, 2, 4):
            width = height = block * 2
            pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * (width * height))
            rects = [(0, 0, width, height)]
            count = bake_scope.collapse_rgba_luxel_blocks(
                pixels, width, height, rects, block_size=block
            )
            self.assertEqual(count, 4)
            for by in (0, block):
                for bx in (0, block):
                    first = tuple(pixels[(by * width + bx) * 4:(by * width + bx) * 4 + 4])
                    for y in range(by, by + block):
                        for x in range(bx, bx + block):
                            offset = (y * width + x) * 4
                            self.assertEqual(tuple(pixels[offset:offset + 4]), first)

    def test_luxel_block_quadrature_preserves_light_near_outer_quadrants(self):
        # A narrow spot can hit the outer quarters of a luxel while missing
        # its centre. Centre-only reduction lost this sample on a 4x atlas.
        width = height = 4
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * (width * height))
        for x, y in ((0, 0), (3, 0), (0, 3), (3, 3)):
            offset = (y * width + x) * 4
            pixels[offset:offset + 4] = array.array("f", (1.0, 1.0, 1.0, 1.0))

        count = bake_scope.collapse_rgba_luxel_blocks(
            pixels, width, height, [(0, 0, 4, 4)], block_size=4
        )
        self.assertEqual(count, 1)
        for offset in range(0, len(pixels), 4):
            for channel in range(3):
                self.assertAlmostEqual(pixels[offset + channel], 0.25, places=6)

    def test_luxel_block_canonicalization_rejects_partial_blocks(self):
        pixels = array.array("f", [0.0, 0.0, 0.0, 1.0] * 16)
        with self.assertRaisesRegex(ValueError, "exact multiples"):
            bake_scope.collapse_rgba_luxel_blocks(
                pixels, 4, 4, [(0, 0, 3, 4)], block_size=2
            )



class PixelBufferSamplingTests(unittest.TestCase):
    def test_reads_rgb_and_straight_alpha_from_packed_rgba(self):
        pixels = array.array("f", [
            0.1, 0.2, 0.3, 0.4,
            1.1, 1.2, 1.3, 0.75,
        ])
        result = bake_scope.sample_rgb_alpha_from_buffer(
            pixels, 2, 1, 4, 1.0, 0.0
        )
        self.assertIsNotNone(result)
        rgb, alpha = result
        for actual, expected in zip(rgb, (1.1, 1.2, 1.3)):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertAlmostEqual(alpha, 0.75, places=6)

    def test_uses_existing_nearest_pixel_rounding(self):
        pixels = array.array("f", [
            0.1, 0.2, 0.3, 0.4,
            1.1, 1.2, 1.3, 0.75,
        ])
        result = bake_scope.sample_rgb_alpha_from_buffer(
            pixels, 2, 1, 4, 0.1, 0.0
        )
        self.assertIsNotNone(result)
        rgb, alpha = result
        for actual, expected in zip(rgb, (0.1, 0.2, 0.3)):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertAlmostEqual(alpha, 0.4, places=6)

    def test_returns_none_outside_image_or_for_malformed_buffer(self):
        pixels = array.array("f", [0.1, 0.2, 0.3, 0.4])
        self.assertIsNone(
            bake_scope.sample_rgb_alpha_from_buffer(pixels, 1, 1, 4, 1.0, 0.0)
        )
        self.assertIsNone(
            bake_scope.sample_rgb_alpha_from_buffer(pixels[:2], 1, 1, 4, 0.0, 0.0)
        )

    def test_rgb_buffers_without_alpha_do_not_fabricate_coverage(self):
        pixels = array.array("f", [0.1, 0.2, 0.3])
        result = bake_scope.sample_rgb_alpha_from_buffer(
            pixels, 1, 1, 3, 0.0, 0.0
        )
        self.assertIsNotNone(result)
        rgb, alpha = result
        for actual, expected in zip(rgb, (0.1, 0.2, 0.3)):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertIsNone(alpha)


class ReceiverCoverageNormalizationTests(unittest.TestCase):
    def test_full_coverage_preserves_rgb(self):
        self.assertEqual(
            bake_scope.normalize_coverage_rgb((0.2, 0.4, 0.8), 1.0),
            (0.2, 0.4, 0.8),
        )

    def test_half_coverage_restores_unpremultiplied_rgb(self):
        result = bake_scope.normalize_coverage_rgb((0.01, 0.006, 0.003), 0.5)
        for actual, expected in zip(result, (0.02, 0.012, 0.006)):
            self.assertAlmostEqual(actual, expected, places=9)

    def test_quarter_coverage_restores_corner_sample(self):
        result = bake_scope.normalize_coverage_rgb((0.0025, 0.005, 0.0075), 0.25)
        for actual, expected in zip(result, (0.01, 0.02, 0.03)):
            self.assertAlmostEqual(actual, expected, places=9)

    def test_coverage_correction_preserves_hdr_values(self):
        self.assertEqual(
            bake_scope.normalize_coverage_rgb((2.0, 0.5, 4.0), 0.25),
            (8.0, 2.0, 16.0),
        )

    def test_tiny_coverage_overshoot_is_clamped(self):
        result = bake_scope.normalize_coverage_rgb((0.5, 0.25, 0.75), 1.0005)
        self.assertEqual(result, (0.5, 0.25, 0.75))

    def test_accepts_low_corner_coverages_reported_by_blender_53(self):
        # Full-map E1M1 chart 4 and chart 62 reported these measured AOV
        # coverages at geometry-valid corner luxels. Independent visibility
        # AOVs agreed, and Combined RGB carried the same fractional factor.
        for coverage in (0.05081177, 0.07073975, 0.08215332):
            with self.subTest(coverage=coverage):
                surface_rgb = (0.02, 0.012, 0.006)
                covered_rgb = tuple(channel * coverage for channel in surface_rgb)
                result = bake_scope.normalize_coverage_rgb(covered_rgb, coverage)
                for actual, expected in zip(result, surface_rgb):
                    self.assertAlmostEqual(actual, expected, places=9)

    def test_accepts_exact_safe_floor_with_maximum_thirty_two_x_correction(self):
        result = bake_scope.normalize_coverage_rgb((0.003125, 0.0015625, 0.000625), 0.03125)
        for actual, expected in zip(result, (0.1, 0.05, 0.02)):
            self.assertAlmostEqual(actual, expected, places=9)

    def test_rejects_coverage_below_safe_floor(self):
        with self.assertRaisesRegex(ValueError, "below the safe minimum"):
            bake_scope.normalize_coverage_rgb((0.1, 0.2, 0.3), 0.03124)

    def test_rejects_zero_negative_and_nonfinite_coverage(self):
        for coverage in (0.0, -0.1, float("nan"), float("inf"), 1.01):
            with self.subTest(coverage=coverage):
                with self.assertRaises(ValueError):
                    bake_scope.normalize_coverage_rgb((0.1, 0.2, 0.3), coverage)

    def test_rejects_nonfinite_or_malformed_rgb(self):
        for rgb in (
            (0.1, float("nan"), 0.3),
            (0.1, 0.2, float("inf")),
            (0.1, 0.2),
        ):
            with self.subTest(rgb=rgb):
                with self.assertRaises(ValueError):
                    bake_scope.normalize_coverage_rgb(rgb, 0.5)

    def test_eevee_chart_capture_uses_one_render_with_coverage_alpha(self):
        module_path = Path(__file__).resolve().parent.parent / "eevee_lightmap_bake.py"
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        bake_function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bake_world_charts"
        )
        render_calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_render_pass"
        ]
        self.assertEqual(len(render_calls), 1)
        module_functions = {
            node.name: node for node in tree.body
            if isinstance(node, ast.FunctionDef)
        }
        coverage_builder = module_functions["_make_receiver_coverage_output"]
        node_names = [
            node.func.attr
            for node in ast.walk(coverage_builder)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        ]
        source = module_path.read_text(encoding="utf-8")
        builder_source = ast.get_source_segment(source, coverage_builder)
        self.assertIsNotNone(builder_source)
        self.assertEqual(builder_source.count("tree.nodes.new("), 3)
        self.assertEqual(builder_source.count("tree.links.new("), 4)
        self.assertEqual(
            builder_source.count('tree.nodes.new("CompositorNodeSeparateColor")'), 2
        )
        self.assertIn(
            'tree.nodes.new("CompositorNodeCombineColor")', builder_source
        )
        self.assertIn('combine.mode = "RGB"', builder_source)
        self.assertIn(
            'tree.links.new(render_layers.outputs["Image"], rgb_separate.inputs["Image"])',
            builder_source,
        )
        self.assertIn(
            'tree.links.new(coverage_socket, coverage_separate.inputs["Image"])',
            builder_source,
        )
        self.assertIn('combine.inputs[channel]', builder_source)
        self.assertIn('combine.inputs["Alpha"]', builder_source)
        self.assertNotIn("CompositorNodeSetAlpha", builder_source)
        self.assertNotIn("REPLACE_ALPHA", builder_source)

    def test_eevee_capture_scene_is_cloned_once_outside_chart_loop(self):
        module_path = Path(__file__).resolve().parent.parent / "eevee_lightmap_bake.py"
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        bake_function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bake_world_charts"
        )
        parent = {}
        for node in ast.walk(bake_function):
            for child in ast.iter_child_nodes(node):
                parent[child] = node

        def is_inside_loop(node):
            current = parent.get(node)
            while current is not None and current is not bake_function:
                if isinstance(current, (ast.For, ast.AsyncFor, ast.While)):
                    return True
                current = parent.get(current)
            return False

        clone_calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_clone_map_to_capture_scene"
        ]
        self.assertEqual(len(clone_calls), 1)
        self.assertFalse(is_inside_loop(clone_calls[0]))

        proxy_calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_build_eevee_shadow_proxy"
        ]
        self.assertEqual(len(proxy_calls), 1)
        self.assertFalse(is_inside_loop(proxy_calls[0]))

        update_calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_update_eevee_shadow_proxy"
        ]
        self.assertEqual(len(update_calls), 1)
        self.assertTrue(is_inside_loop(update_calls[0]))

        cleanup_calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "cleanup_chart_shadow_proxy"
        ]
        self.assertEqual(len(cleanup_calls), 0)

    def test_eevee_capture_scene_reuses_compositor_and_camera(self):
        module_path = Path(__file__).resolve().parent.parent / "eevee_lightmap_bake.py"
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        bake_function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bake_world_charts"
        )
        calls = [
            node.func.id for node in ast.walk(bake_function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        self.assertEqual(calls.count("_make_compositor"), 1)
        self.assertEqual(calls.count("_make_receiver_coverage_output"), 1)
        self.assertEqual(calls.count("_setup_camera"), 1)

    def test_eevee_capture_bulk_reads_image_pixels(self):
        module_path = Path(__file__).resolve().parent.parent / "eevee_lightmap_bake.py"
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        reader = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "_read_image_pixel_buffer"
        )
        self.assertTrue(any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "foreach_get"
            for node in ast.walk(reader)
        ))

    def test_eevee_chart_capture_calls_coverage_normalizer(self):
        module_path = Path(__file__).resolve().parent.parent / "eevee_lightmap_bake.py"
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        bake_function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bake_world_charts"
        )
        calls = [
            node for node in ast.walk(bake_function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "normalize_coverage_rgb"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "bake_scope"
        ]
        self.assertEqual(len(calls), 1)




if __name__ == "__main__":
    unittest.main(verbosity=2)
