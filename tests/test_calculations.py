import unittest
from converter_tool.calculations import calculate_design

BASE = {
    "topology": "Buck",
    "vin_min": 22.0, "vin_nom": 28.0, "vin_max": 36.0,
    "vout": 12.0, "pout": 50.0, "efficiency": 0.9,
    "fs": 50000.0, "ripple_pct": 0.3, "vout_ripple_pct": 0.01,
    "turns_ratio": 2.0, "phases": 2, "deadtime": 100e-9,
    "core_area": 100e-6, "primary_turns": 20, "flux_limit": 0.18,
    "resonant_cap": 10e-9, "resonant_freq": 100e3
}

class TestConverterCalculations(unittest.TestCase):
    def test_buck_duty(self):
        p = BASE.copy()
        result = calculate_design(p)
        self.assertAlmostEqual(result["duty"], 12/28, places=6)

    def test_boost_duty(self):
        p = BASE.copy()
        p.update({"topology": "Boost", "vout": 48.0})
        result = calculate_design(p)
        self.assertAlmostEqual(result["duty"], 1-28/48, places=6)

    def test_flyback_duty(self):
        p = BASE.copy()
        p.update({"topology": "Flyback", "vout": 100.0, "turns_ratio": 2.0})
        result = calculate_design(p)
        self.assertAlmostEqual(result["duty"], 100/(100+2*28), places=6)

    def test_range_has_three_points(self):
        result = calculate_design(BASE.copy())
        self.assertEqual(len(result["range_analysis"]), 3)

    def test_llc_resonant_starting_point(self):
        p = BASE.copy()
        p.update({"topology": "LLC Resonant", "vout": 48.0})
        result = calculate_design(p)
        self.assertIsNone(result["duty"])
        self.assertTrue(any(c["Component"] == "Resonant inductor Lr" for c in result["components"]))

    def test_all_topologies_return_results(self):
        from converter_tool.calculations import TOPOLOGIES
        for topology in TOPOLOGIES:
            p = BASE.copy()
            p.update({"topology": topology, "vout": 48.0})
            with self.subTest(topology=topology):
                result = calculate_design(p)
                self.assertIn("components", result)
                self.assertEqual(len(result["range_analysis"]), 3)

if __name__ == "__main__":
    unittest.main()
