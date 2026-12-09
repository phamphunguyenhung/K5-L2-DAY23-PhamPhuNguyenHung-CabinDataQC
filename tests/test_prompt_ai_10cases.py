# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: human
# @created: 2026-12-09
# @expires: never
"""10-case verification suite (5 intentionally wrong + 5 valid) for ket-qua/prompt_ai.md (Adaptive EAR)."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import kiem_cabin as qc


def _mk_eye_pts(ear_val, mat="mattrai", x0=50.0, y0=50.0, w=20.0, outside="0"):
    ids = (14, 18, 15, 21, 17, 19) if mat == "mattrai" else (22, 26, 23, 29, 25, 27)
    h = ear_val * w
    coords = [
        (x0, y0),
        (x0 + w, y0),
        (x0 + w * 0.3, y0 - h / 2),
        (x0 + w * 0.3, y0 + h / 2),
        (x0 + w * 0.7, y0 - h / 2),
        (x0 + w * 0.7, y0 + h / 2),
    ]
    return [
        {"point_id": str(pid), "skeleton": mat, "group": "F1",
         "x": str(cx), "y": str(cy), "occluded": "0", "outside": outside}
        for pid, (cx, cy) in zip(ids, coords)
    ]


def _run_ear_case(frames_spec):
    """frames_spec: list of (frame_id, eye_label, ear_left_or_None, ear_right_or_None)."""
    L = {"frames": {"c_test": []}, "diem": {}}
    for f, eye_lbl, el, er in frames_spec:
        L["frames"]["c_test"].append({"clip": "c_test", "frame": str(f), "eye": eye_lbl})
        pts = []
        if el is not None:
            pts.extend(_mk_eye_pts(el, "mattrai", x0=50.0))
        if er is not None:
            pts.extend(_mk_eye_pts(er, "matphai", x0=110.0))
        L["diem"][("c_test", f)] = pts
    with patch.object(qc, "FLAGS", []):
        qc.todo4_dms_ear(L)
        return list(qc.FLAGS)


class PromptAi10CasesTest(unittest.TestCase):
    # --- 5 CA SAI CỐ Ý (phải ra đủ 5 cờ) ---
    def test_wrong_1_both_eyes_closed_5_frames_labeled_open(self):
        spec = [(i, "open", 0.05 if 10 <= i <= 14 else 0.28, 0.05 if 10 <= i <= 14 else 0.28) for i in range(30)]
        flags = _run_ear_case(spec)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["vi_tri"], "10-14")

    def test_wrong_2_single_left_eye_glare_drop_8_frames(self):
        spec = [(i, "open", 0.04 if 5 <= i <= 12 else 0.30, 0.30) for i in range(30)]
        flags = _run_ear_case(spec)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["vi_tri"], "5-12")

    def test_wrong_3_single_right_eye_drop_6_frames(self):
        spec = [(i, "open", 0.26, 0.06 if 20 <= i <= 25 else 0.26) for i in range(30)]
        flags = _run_ear_case(spec)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["vi_tri"], "20-25")

    def test_wrong_4_glasses_driver_low_baseline_still_catches_real_drop(self):
        # Median open = 0.20 -> threshold = 0.09; drop to 0.04 for 7 frames must be caught
        spec = [(i, "open", 0.04 if 10 <= i <= 16 else 0.20, 0.20) for i in range(30)]
        flags = _run_ear_case(spec)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["vi_tri"], "10-16")

    def test_wrong_5_two_separate_segments_returns_two_flags(self):
        spec = [(i, "open", 0.05 if (2 <= i <= 6 or 18 <= i <= 23) else 0.28, 0.28) for i in range(30)]
        flags = _run_ear_case(spec)
        self.assertEqual([f["vi_tri"] for f in flags], ["2-6", "18-23"])

    # --- 5 CA ĐÚNG (phải ra 0 cờ) ---
    def test_valid_1_normal_open_eyes(self):
        spec = [(i, "open", 0.28, 0.27) for i in range(30)]
        self.assertEqual(_run_ear_case(spec), [])

    def test_valid_2_glasses_driver_consistently_low_ear_019(self):
        # Below naive 0.20, but adaptive threshold = 0.45 * 0.19 = 0.0855 -> 0 flags!
        spec = [(i, "open", 0.19, 0.185) for i in range(30)]
        self.assertEqual(_run_ear_case(spec), [])

    def test_valid_3_short_blink_4_frames_below_min_5(self):
        spec = [(i, "open", 0.05 if 10 <= i <= 13 else 0.28, 0.28) for i in range(30)]
        self.assertEqual(_run_ear_case(spec), [])

    def test_valid_4_low_ear_correctly_labeled_closed(self):
        spec = [(i, "closed" if 10 <= i <= 20 else "open", 0.05 if 10 <= i <= 20 else 0.28, 0.28) for i in range(30)]
        self.assertEqual(_run_ear_case(spec), [])

    def test_valid_5_missing_landmarks_not_replaced_with_zero(self):
        spec = [(i, "open", None if 10 <= i <= 16 else 0.28, 0.28) for i in range(30)]
        self.assertEqual(_run_ear_case(spec), [])


if __name__ == "__main__":
    unittest.main()
