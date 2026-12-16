import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import calibration as cal


class Calibration(unittest.TestCase):
    def test_matches_the_samsung_profile(self):
        # the Samsung profile corrects +4.3 / -6.0 mm: it prints 4.3 mm left and 6.0 mm high
        r = cal.compute_correction(left_mm=5.7, right_mm=14.3, top_mm=4.0, bottom_mm=16.0)
        self.assertAlmostEqual(r.horizontal_offset_mm, 4.3)
        self.assertAlmostEqual(r.vertical_offset_mm, -6.0)
        self.assertAlmostEqual(r.scale_percent, 100.0)

    def test_perfect_printer_needs_nothing(self):
        r = cal.compute_correction(10, 10, 10, 10)
        self.assertEqual((r.horizontal_offset_mm, r.vertical_offset_mm), (0.0, 0.0))

    def test_scale_from_span(self):
        r = cal.compute_correction(10, 10, 10, 10, span_x_mm=190 * 0.98)      # printer shrank to 98 %
        self.assertAlmostEqual(r.scale_percent, 102.04, places=1)

    def test_rejects_nonsense(self):
        with self.assertRaises(ValueError):
            cal.compute_correction(-1, 10, 10, 10)
        with self.assertRaises(ValueError):
            cal.compute_correction(10, 10, 10, 10, span_x_mm=50)

    def test_test_page_is_one_page_of_the_right_size(self):
        import pikepdf
        with tempfile.TemporaryDirectory(dir=r"D:\ai\temp") as d:
            out = cal.generate_test_page(os.path.join(d, "t.pdf"), "A4")
            with pikepdf.open(out) as pdf:
                self.assertEqual(len(pdf.pages), 1)
                w, h = [float(x) for x in pdf.pages[0].MediaBox[2:]]
            self.assertAlmostEqual(w * 25.4 / 72, 210.0, places=1)
            self.assertAlmostEqual(h * 25.4 / 72, 297.0, places=1)


if __name__ == "__main__":
    unittest.main()
