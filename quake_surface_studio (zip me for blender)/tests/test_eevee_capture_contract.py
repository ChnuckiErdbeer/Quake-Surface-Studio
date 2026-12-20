import os
import unittest


PACKAGE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def read_source(name):
    with open(os.path.join(PACKAGE, name), "r", encoding="utf-8") as handle:
        return handle.read()


class EeveeIlluminationCaptureContractTests(unittest.TestCase):
    def test_production_receiver_material_is_neutral_white_diffuse(self):
        source = read_source("eevee_lightmap_bake.py")
        start = source.index("def _make_neutral_illumination_aov_material(")
        end = source.index("\ndef ", start + 5)
        helper = source[start:end]
        self.assertIn('principled.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)', helper)
        self.assertIn('principled.inputs["Roughness"].default_value = 1.0', helper)
        self.assertIn('principled.inputs["Metallic"].default_value = 0.0', helper)
        self.assertIn('aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)', helper)
        self.assertIn('material.surface_render_method = "OPAQUE"', helper)

    def test_production_capture_does_not_bake_base_texture_into_lightmap(self):
        source = read_source("eevee_lightmap_bake.py")
        start = source.index("def bake_world_charts(")
        end = source.index("\ndef ", start + 5)
        bake = source[start:end]
        self.assertIn('_make_neutral_illumination_aov_material(state["materials"])', bake)
        self.assertIn("capture_mesh.materials.append(receiver_material)", bake)
        self.assertIn("material_index = 1", bake)
        self.assertNotIn("_make_realtime_material_aov_copy(", bake)

    def test_legacy_texture_material_probe_remains_diagnostic_only(self):
        source = read_source("eevee_lightmap_bake.py")
        self.assertIn("def _make_realtime_material_aov_copy(", source)
        start = source.index("def _make_realtime_material_aov_copy(")
        end = source.index("\ndef ", start + 5)
        diagnostic_helper = source[start:end]
        self.assertIn("Base Color", diagnostic_helper)
        self.assertIn("Emission Strength", diagnostic_helper)


if __name__ == "__main__":
    unittest.main()
