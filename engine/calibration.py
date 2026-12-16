"""
calibration.py

Work out a printer's offset from a printed test page instead of guessing.

1. ``generate_test_page`` writes a one-page PDF with a crosshair 10 mm in from
   each paper edge, so every mark has a known nominal position.
2. Print it at 100 % / "actual size" (no fit-to-page), then measure with a
   ruler, in millimetres, from each paper edge to the CENTRE of the nearest mark:
   left (from the left edge), right, top, bottom.
3. ``compute_correction`` turns those four numbers into the horizontal / vertical
   offset (and optional scale) to type into the app. The correction is the
   opposite of the error the printer introduced.

Conventions match the app: +x moves content right, +y moves content up (PDF space).
Pure Python apart from pikepdf (already a runtime dependency).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .geometry import mm_to_points

PAPER_MM = {"A4": (210.0, 297.0), "LETTER": (215.9, 279.4), "A5": (148.0, 210.0)}
DEFAULT_INSET_MM = 10.0


@dataclass(frozen=True)
class Correction:
    horizontal_offset_mm: float
    vertical_offset_mm: float
    scale_percent: float
    printed_shift_x_mm: float      # how far the printer moved the content (+ = right)
    printed_shift_y_mm: float      # (+ = up)


def _content_stream(width_pt: float, height_pt: float, inset_pt: float, arm_pt: float) -> bytes:
    """crosshair at each corner, inset from the edges, plus a hairline frame at the nominal inset lines"""
    marks = []
    for x in (inset_pt, width_pt - inset_pt):
        for y in (inset_pt, height_pt - inset_pt):
            marks.append(f"{x - arm_pt:.3f} {y:.3f} m {x + arm_pt:.3f} {y:.3f} l "
                         f"{x:.3f} {y - arm_pt:.3f} m {x:.3f} {y + arm_pt:.3f} l S")
    return ("0.4 w 0 G\n" + "\n".join(marks) + "\n").encode("ascii")


def generate_test_page(path: str, paper: str = "A4", inset_mm: float = DEFAULT_INSET_MM) -> str:
    import pikepdf

    key = paper.upper()
    if key not in PAPER_MM:
        raise ValueError(f"unknown paper '{paper}' (choose from {', '.join(PAPER_MM)})")
    w_mm, h_mm = PAPER_MM[key]
    w, h = mm_to_points(w_mm), mm_to_points(h_mm)
    pdf = pikepdf.new()
    page = pdf.add_blank_page(page_size=(w, h))
    page.Contents = pdf.make_stream(_content_stream(w, h, mm_to_points(inset_mm), mm_to_points(4.0)))
    pdf.save(path)
    return path


def compute_correction(left_mm: float, right_mm: float, top_mm: float, bottom_mm: float,
                       inset_mm: float = DEFAULT_INSET_MM, paper: str = "A4",
                       span_x_mm: Optional[float] = None) -> Correction:
    """left/right/top/bottom: measured distance from each paper edge to the nearest mark centre.

    span_x_mm (optional): measured distance between the left and right marks; used for the scale.
    """
    for name, val in (("left", left_mm), ("right", right_mm), ("top", top_mm), ("bottom", bottom_mm)):
        if not 0.0 < val < 100.0:
            raise ValueError(f"{name}={val} mm is not a plausible measurement")
    shift_x = (left_mm - right_mm) / 2.0       # marks sit further from the left edge than the right => printed right
    shift_y = (bottom_mm - top_mm) / 2.0       # further from the bottom than the top => printed up
    scale = 100.0
    if span_x_mm:
        nominal = PAPER_MM[paper.upper()][0] - 2 * inset_mm
        if not 0.5 * nominal < span_x_mm < 1.5 * nominal:
            raise ValueError(f"span {span_x_mm} mm is not close to the expected {nominal:.1f} mm")
        scale = nominal / span_x_mm * 100.0
    return Correction(horizontal_offset_mm=round(-shift_x, 2), vertical_offset_mm=round(-shift_y, 2),
                      scale_percent=round(scale, 2), printed_shift_x_mm=round(shift_x, 2),
                      printed_shift_y_mm=round(shift_y, 2))


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="calibration", description="Printer offset calibration helper.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("page", help="write the test page PDF to print")
    g.add_argument("out")
    g.add_argument("--paper", default="A4", help="A4, Letter or A5")
    c = sub.add_parser("compute", help="turn the measured distances (mm) into offsets")
    for n in ("left", "right", "top", "bottom"):
        c.add_argument(f"--{n}", type=float, required=True)
    c.add_argument("--span", type=float, help="measured distance between the left and right marks (for scale)")
    c.add_argument("--paper", default="A4")
    c.add_argument("--inset", type=float, default=DEFAULT_INSET_MM)
    a = ap.parse_args(argv)
    if a.cmd == "page":
        print(generate_test_page(a.out, a.paper))
        print("Print it at 100% / actual size, then measure from each paper edge to the centre of the nearest mark.")
        return 0
    r = compute_correction(a.left, a.right, a.top, a.bottom, a.inset, a.paper, a.span)
    print(f"printer moved the content {r.printed_shift_x_mm:+.2f} mm horizontally, {r.printed_shift_y_mm:+.2f} mm vertically")
    print(f"enter in the app:  horizontal {r.horizontal_offset_mm:+.2f} mm   vertical {r.vertical_offset_mm:+.2f} mm   scale {r.scale_percent:.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
