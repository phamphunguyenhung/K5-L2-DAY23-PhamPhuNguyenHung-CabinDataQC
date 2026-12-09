# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: human
# @created: 2026-12-09
# @expires: never
"""Comprehensive unit tests for Day 23 Cabin Data QC (TODO-1..7 + 4 Advanced Groups + Boundaries)."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import kiem_cabin as qc


def _base_L():
    return {
        "manifest": [],
        "nguoi": {},
        "phieu": {},
        "chia_tap": {},
        "kich_ban": {},
        "muc_tieu": {"muc_tieu_moi_o": 5, "hang": [], "cot": []},
        "frames": {},
        "events": {},
        "diem": {},
        "coco": {"images": [{"id": 1, "width": 200, "height": 200}], "annotations": []},
        "ten_lop": {1: "person", 2: "child_seat", 3: "item", 4: "seatbelt"},
        "anh": {},
        "pose": {},
        "vung_ghe": {
            "S1": [100, 100, 190, 190],
            "S2": [10, 100, 90, 190],
            "S3": [130, 10, 190, 90],
            "S4": [70, 10, 120, 90],
            "S5": [10, 10, 60, 90],
        },
    }


def _valid_phieu(cid="C001", pid="P001", **overrides):
    p = {
        "consent_id": cid, "person_id": pid, "phien_ban": "v2",
        "muc_dich": "1", "du_lieu": "1", "thoi_han": "1",
        "rut_lai": "1", "lien_he": "1", "don_vi": "1",
        "nguoi_tick": "nguoi_tham_gia", "trang_thai": "hieu_luc", "ngay_rut": "",
    }
    p.update(overrides)
    return p


def _eye_points(ear_val, x0=50.0, y0=50.0, w=20.0):
    """Build 6 points for mattrai (14, 18, 15, 21, 17, 19) with exact EAR = ear_val."""
    h = ear_val * w
    return [
        {"point_id": "14", "skeleton": "mattrai", "group": "F1", "x": str(x0), "y": str(y0), "occluded": "0", "outside": "0"},
        {"point_id": "18", "skeleton": "mattrai", "group": "F1", "x": str(x0 + w), "y": str(y0), "occluded": "0", "outside": "0"},
        {"point_id": "15", "skeleton": "mattrai", "group": "F1", "x": str(x0 + w * 0.3), "y": str(y0 - h / 2), "occluded": "0", "outside": "0"},
        {"point_id": "21", "skeleton": "mattrai", "group": "F1", "x": str(x0 + w * 0.3), "y": str(y0 + h / 2), "occluded": "0", "outside": "0"},
        {"point_id": "17", "skeleton": "mattrai", "group": "F1", "x": str(x0 + w * 0.7), "y": str(y0 - h / 2), "occluded": "0", "outside": "0"},
        {"point_id": "19", "skeleton": "mattrai", "group": "F1", "x": str(x0 + w * 0.7), "y": str(y0 + h / 2), "occluded": "0", "outside": "0"},
    ]


class Todo1ConsentTest(unittest.TestCase):
    def test_consent_cases(self):
        L = _base_L()
        L["phieu"] = {
            "C001": _valid_phieu("C001", "P001"),
            "C002": _valid_phieu("C002", "P002", trang_thai="da_rut"),
            "C003": _valid_phieu("C003", "P003", lien_he="0"),
            "C004": _valid_phieu("C004", "P004", nguoi_tick="nhan_vien"),
        }
        L["manifest"] = [
            {"file": "ok.mp4", "person_id": "P001", "source": "real", "consent_id": "C001"},
            {"file": "syn.png", "person_id": "", "source": "synth", "consent_id": ""},
            {"file": "missing.mp4", "person_id": "P001", "source": "real", "consent_id": ""},
            {"file": "notfound.mp4", "person_id": "P001", "source": "real", "consent_id": "C999"},
            {"file": "wrongperson.mp4", "person_id": "P009", "source": "real", "consent_id": "C001"},
            {"file": "withdrawn.mp4", "person_id": "P002", "source": "real", "consent_id": "C002"},
            {"file": "notick.mp4", "person_id": "P003", "source": "real", "consent_id": "C003"},
            {"file": "wrongticker.mp4", "person_id": "P004", "source": "real", "consent_id": "C004"},
        ]
        with patch.object(qc, "FLAGS", []):
            qc.todo1_hoso_phieu(L)
            got = {(f["doi_tuong"], f["quy_tac"]) for f in qc.FLAGS}
            self.assertEqual(got, {
                ("missing.mp4", "thieu_phieu"),
                ("notfound.mp4", "phieu_khong_ton_tai"),
                ("wrongperson.mp4", "phieu_sai_nguoi"),
                ("withdrawn.mp4", "phieu_khong_hop_le"),
                ("notick.mp4", "phieu_khong_hop_le"),
                ("wrongticker.mp4", "phieu_khong_hop_le"),
            })


class Todo2SplitAndCoverageTest(unittest.TestCase):
    def test_synth_in_test_leakage_and_coverage(self):
        L = _base_L()
        L["nguoi"] = {"P001": {"phu_kien": "kinh"}, "P002": {"phu_kien": "khong"}}
        L["muc_tieu"] = {"muc_tieu_moi_o": 2, "hang": ["kinh", "khong"], "cot": ["ngay", "ham"]}
        L["manifest"] = [
            {"file": "a.mp4", "person_id": "P001", "source": "real", "light": "ngay"},
            {"file": "b.mp4", "person_id": "P001", "source": "real", "light": "ngay"},
            {"file": "c.mp4", "person_id": "P002", "source": "real", "light": "ham"},
            {"file": "s1.png", "person_id": "", "source": "synth", "light": "ngay"},
        ]
        L["chia_tap"] = {"a.mp4": "train", "b.mp4": "test", "c.mp4": "train", "s1.png": "test"}
        with patch.object(qc, "FLAGS", []):
            qc.todo2_hoso_chia_tap_ma_tran(L)
            got = {(f["doi_tuong"], f["vi_tri"], f["quy_tac"]) for f in qc.FLAGS}
            self.assertIn(("s1.png", "split", "synth_trong_test"), got)
            self.assertIn(("P001", "split", "ro_ri_nguoi"), got)
            self.assertIn(("ma_tran", "kinh|ham", "o_thieu"), got)
            self.assertIn(("ma_tran", "khong|ngay", "o_thieu"), got)
            self.assertIn(("ma_tran", "khong|ham", "o_thieu"), got)
            self.assertNotIn(("ma_tran", "kinh|ngay", "o_thieu"), got)


class Todo3DmsTemporalBoundariesTest(unittest.TestCase):
    def _mk_frames(self, n, eye="open", mouth="closed", head="front", gaze="road", skip=()):
        return [
            {"clip": "c1", "frame": str(i), "eye": eye, "mouth": mouth, "head": head, "gaze": gaze}
            for i in range(n) if i not in skip
        ]

    def test_boundaries_15_vs_16_and_29_vs_30(self):
        # 15 closed frames -> no flag; 16 closed frames -> flag
        for n, should_flag in ((15, False), (16, True)):
            L = _base_L()
            L["frames"]["c1"] = self._mk_frames(n, eye="closed")
            L["events"]["c1"] = []
            with patch.object(qc, "FLAGS", []):
                qc.todo3_dms_su_kien_vs_frame(L)
                self.assertEqual(len(qc.FLAGS) > 0, should_flag, f"eye closed n={n}")

        # 29 yawn frames -> no flag; 30 yawn frames -> flag
        for n, should_flag in ((29, False), (30, True)):
            L = _base_L()
            L["frames"]["c1"] = self._mk_frames(n, mouth="yawn")
            L["events"]["c1"] = []
            with patch.object(qc, "FLAGS", []):
                qc.todo3_dms_su_kien_vs_frame(L)
                self.assertEqual(len(qc.FLAGS) > 0, should_flag, f"yawn n={n}")

    def test_coverage_49_vs_50_percent_and_missing_frame_gap(self):
        # 40 yawn frames, event covers 19 (<50%) -> flag; covers 20 (50%) -> no flag
        for cov, should_flag in ((19, True), (20, False)):
            L = _base_L()
            L["frames"]["c1"] = self._mk_frames(40, mouth="yawn")
            L["events"]["c1"] = [{"row": "2", "clip": "c1", "event": "yawn", "start": "0", "end": str(cov - 1)}]
            # Make event long enough (>=30) or test frame->event directly with 60 frames
            L["frames"]["c1"] = self._mk_frames(60, mouth="yawn")
            end_ev = 29 if cov == 19 else 30  # 30/60=50%, 29/60=48.3%
            L["events"]["c1"] = [{"row": "2", "clip": "c1", "event": "yawn", "start": "0", "end": str(end_ev - 1)}]
            with patch.object(qc, "FLAGS", []):
                qc.todo3_dms_su_kien_vs_frame(L)
                f2e = [f for f in qc.FLAGS if f["quy_tac"] == "frame_thieu_su_kien"]
                self.assertEqual(len(f2e) > 0, should_flag)

        # Missing frame at index 10 splits a 20-frame closed sequence into 10 + 9 -> no flag
        L = _base_L()
        L["frames"]["c1"] = self._mk_frames(20, eye="closed", skip=(10,))
        L["events"]["c1"] = []
        with patch.object(qc, "FLAGS", []):
            qc.todo3_dms_su_kien_vs_frame(L)
            self.assertEqual(len(qc.FLAGS), 0)

    def test_invalid_enum_and_overlap(self):
        L = _base_L()
        L["frames"]["c1"] = self._mk_frames(50, mouth="yawn")
        L["frames"]["c1"][5]["eye"] = "squint"
        L["events"]["c1"] = [
            {"row": "2", "clip": "c1", "event": "yawn", "start": "0", "end": "35"},
            {"row": "3", "clip": "c1", "event": "yawn", "start": "20", "end": "49"},
        ]
        with patch.object(qc, "FLAGS", []):
            qc.todo3_dms_su_kien_vs_frame(L)
            rules = {f["quy_tac"] for f in qc.FLAGS}
            self.assertIn("gia_tri_khong_hop_le", rules)
            self.assertIn("chong_lan", rules)


class Todo4AdaptiveEarTest(unittest.TestCase):
    def test_glasses_low_ear_no_false_positive_and_5frame_drop_flagged(self):
        L = _base_L()
        # Glasses driver: open EAR ~ 0.19 (below naive 0.20, but consistent!)
        L["frames"]["c_glass"] = [{"clip": "c_glass", "frame": str(i), "eye": "open"} for i in range(30)]
        for i in range(30):
            L["diem"][("c_glass", i)] = _eye_points(0.19)
        # Drop 4 frames -> no flag; drop 5 frames (10..14) -> flag
        L["frames"]["c_drop"] = [{"clip": "c_drop", "frame": str(i), "eye": "open"} for i in range(30)]
        for i in range(30):
            val = 0.05 if 10 <= i <= 14 else 0.28
            L["diem"][("c_drop", i)] = _eye_points(val)
        with patch.object(qc, "FLAGS", []):
            qc.todo4_dms_ear(L)
            self.assertEqual(len(qc.FLAGS), 1)
            self.assertEqual(qc.FLAGS[0]["doi_tuong"], "c_drop")
            self.assertEqual(qc.FLAGS[0]["vi_tri"], "10-14")
            self.assertEqual(qc.FLAGS[0]["quy_tac"], "ear_vs_nhan")


class Todo5FacialStructureTest(unittest.TestCase):
    def test_duplicate_missing_occ_out_and_lr_swap(self):
        L = _base_L()
        # Build minimal frame with duplicate id 14, occ+out on 15, missing songmui, and swapped eyes
        rows = [
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "longmaytrai", "point_id": "0", "x": "40", "y": "20", "occluded": "0", "outside": "0"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "longmayphai", "point_id": "5", "x": "80", "y": "20", "occluded": "0", "outside": "0"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "mattrai", "point_id": "14", "x": "90", "y": "40", "occluded": "0", "outside": "0"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "mattrai", "point_id": "14", "x": "92", "y": "40", "occluded": "1", "outside": "1"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "matphai", "point_id": "22", "x": "40", "y": "40", "occluded": "0", "outside": "0"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "moingoai", "point_id": "30", "x": "60", "y": "80", "occluded": "0", "outside": "0"},
            {"clip": "c1", "frame": "1", "group": "F1", "skeleton": "moitrong", "point_id": "42", "x": "60", "y": "80", "occluded": "0", "outside": "0"},
        ]
        L["diem"][("c1", 1)] = rows
        with patch.object(qc, "FLAGS", []):
            qc.todo5_bai3_cau_truc(L)
            rules = {f["quy_tac"] for f in qc.FLAGS}
            self.assertEqual(rules, {"trung_point_id", "thieu_skeleton", "occ_va_out", "dao_trai_phai"})


class Todo6SeatbeltMaskTest(unittest.TestCase):
    def test_overlap_exact_30_vs_above_30_and_wrist_cover(self):
        # Two 10x10 squares (area ~121 px inclusive in PIL): test exact boundary
        # Square A: [10,10]..[20,20], Square B: shifted so intersection/min <= 0.30 vs > 0.30
        L = _base_L()
        # 10x10 vs 10x10 with 3px overlap (~25% <= 30%) -> NO flag
        L["anh"][1] = [
            {"id": 1, "category_id": 4, "bbox": [10, 10, 10, 10], "segmentation": [[10, 10, 19, 10, 19, 19, 10, 19]], "attributes": {"part": "diagonal", "seat": "S1"}},
            {"id": 2, "category_id": 4, "bbox": [18, 10, 10, 10], "segmentation": [[18, 10, 27, 10, 27, 19, 18, 19]], "attributes": {"part": "lap", "seat": "S1"}},
        ]
        with patch.object(qc, "FLAGS", []):
            qc.todo6_bai2_mat_na(L)
            self.assertEqual([f for f in qc.FLAGS if f["quy_tac"] == "mat_na_trung"], [])

        # Heavy overlap (~60% > 30%) + wrist inside diagonal mask -> BOTH flags
        L["anh"][1] = [
            {"id": 10, "category_id": 1, "bbox": [5, 5, 40, 40], "segmentation": [], "attributes": {"seat": "S1", "age": "adult", "belt": "fastened"}},
            {"id": 1, "category_id": 4, "bbox": [10, 10, 10, 10], "segmentation": [[10, 10, 19, 10, 19, 19, 10, 19]], "attributes": {"part": "diagonal", "seat": "S1"}},
            {"id": 2, "category_id": 4, "bbox": [14, 10, 10, 10], "segmentation": [[14, 10, 23, 10, 23, 19, 14, 19]], "attributes": {"part": "lap", "seat": "S1"}},
        ]
        L["pose"][10] = {
            6: {"x": "20", "y": "12", "occluded": "0", "outside": "0", "scope": ""},
            10: {"x": "15", "y": "15", "occluded": "0", "outside": "0", "scope": ""},
        }
        with patch.object(qc, "FLAGS", []):
            qc.todo6_bai2_mat_na(L)
            rules = {f["quy_tac"] for f in qc.FLAGS}
            self.assertIn("mat_na_trung", rules)
            self.assertIn("mat_na_phu_tay", rules)


class Todo7PoseAndAdvancedTest(unittest.TestCase):
    def test_pose_checks_and_crossed_wrists_allowed(self):
        L = _base_L()
        L["anh"][1] = [
            {"id": 1, "category_id": 1, "bbox": [10, 10, 50, 50], "attributes": {"seat": "S2", "age": "adult", "belt": "fastened"}},
            {"id": 2, "category_id": 1, "bbox": [100, 100, 50, 50], "attributes": {"seat": "S1", "age": "adult", "belt": "fastened"}},
        ]
        # Person 1: crossed wrists (x11 > x10) ONLY -> valid, NO flag
        L["pose"][1] = {
            pt: {"x": str(30), "y": str(20), "occluded": "0", "outside": "0", "scope": ""}
            for pt in (1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 13)
        }
        L["pose"][1][6]["x"] = "40"; L["pose"][1][7]["x"] = "20"
        L["pose"][1][12]["x"] = "40"; L["pose"][1][13]["x"] = "20"
        L["pose"][1][10]["x"] = "20"; L["pose"][1][11]["x"] = "40"  # crossed wrists!
        # Person 2: no pose -> thieu_pose
        with patch.object(qc, "FLAGS", []):
            qc.todo7_bai4_pose(L)
            self.assertEqual([(f["vi_tri"], f["quy_tac"]) for f in qc.FLAGS], [("ann=2", "thieu_pose")])

    def test_advanced_identity_and_gps_off_trap(self):
        L = _base_L()
        L["manifest"] = [
            {"file": "cab_01.mp4", "ghi_chu": "GPS tắt, không có vị trí"},
            {"file": "tran.thi.binh_dms01.mp4", "ghi_chu": ""},
            {"file": "cab_02.mp4", "ghi_chu": "21.0285, 105.8542"},
            {"file": "cab_03.mp4", "ghi_chu": "xe 30A-512.34"},
        ]
        with patch.object(qc, "FLAGS", []):
            qc.hoso_danh_tinh_co_ban(L)
            qc.tuychon_danh_tinh_nang_cao(L)
            got = {(f["doi_tuong"], f["quy_tac"]) for f in qc.FLAGS}
            self.assertEqual(got, {
                ("tran.thi.binh_dms01.mp4", "danh_tinh_ten_nang_cao"),
                ("cab_02.mp4", "danh_tinh_gps_nang_cao"),
                ("cab_03.mp4", "danh_tinh_bien_so"),
            })

    def test_chay_qc_isolated_across_runs(self):
        r1 = qc.chay_qc("luyen/CAB-L01")
        r2 = qc.chay_qc("luyen/CAB-L01")
        self.assertEqual(r1, r2)


if __name__ == "__main__":
    unittest.main()
