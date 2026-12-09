# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: human
# @created: 2026-12-09
# @expires: never
"""ap_dung_ket_qua_review.py — Tổng hợp kết quả kiểm đủ 70/70 cờ CAB-B01 vào ket-qua/issue_list.csv và local/review_index.html."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Map theo khóa duy nhất (phan, doi_tuong, vi_tri, quy_tac_script) -> (quyet_dinh, ghi_chu, custom_action_or_None)
VERDICTS_BY_SIG = {
    # --- 9 OMS mức cao ---
    ("oms", "21", "ann=146;145", "mat_na_phu_tay"): ("loi_that", "Tại ghế S1, mặt nạ dây đai chéo #146 chạy đè trực tiếp lên cổ tay phải Visible (PT 10) của person #145.", None),
    ("oms", "19", "ann=131;132", "mat_na_trung"): ("loi_that", "Tại đai ngang (lap belt) của person #129 ghế S1, hai mặt nạ #131 và #132 chồng khít lên nhau 91.6% (>30%).", None),
    ("oms", "23", "ann=160", "pose_dao_lr"): ("loi_that", "Tại person #160 ghế S2, toàn bộ điểm pose lẻ (L) nằm bên phải ảnh còn điểm chẵn (R) nằm bên trái — đảo L/R.", None),
    ("oms", "26", "ann=180", "pose_occ_out"): ("loi_that", "Tại person #180 ghế S3, điểm pose PT 14 nằm ngoài cạnh dưới bbox nhưng bị bật đồng thời occluded=1 và outside=1.", None),
    ("oms", "17", "ann=117", "thieu_mat_na"): ("loi_that", "Tại person #117 ghế S2 (belt=fastened), ảnh thấy rõ dây chéo qua ngực nhưng thiếu hoàn toàn mặt nạ diagonal.", None),
    ("oms", "31", "ann=206", "thieu_pose"): ("loi_that", "Người lớn #206 ở ghế S3 hiện rõ đầu, thân và tay nhưng hoàn toàn không có pose skeleton 17 điểm.", None),
    ("oms", "12", "ann=85", "thieu_thuoc_tinh"): ("loi_that", "Người lớn #85 ở ghế S2 thấy rõ dây an toàn thắt chéo qua ngực nhưng bị bỏ trống thuộc tính belt.", None),
    ("oms", "9", "ann=51", "tre_ghe_lai"): ("loi_that", "Tài xế #51 ngồi ghế lái S1 cầm vô-lăng là người lớn nhưng bị gán nhầm age=child.", None),
    ("oms", "3", "ann=15;18", "trung_ghe"): ("loi_that", "Người lớn #18 ngồi ở ghế giữa S4 nhưng bị gán nhầm seat=S5 gây trùng ghế S5 với person #15.", None),

    # --- 29 Hồ sơ ---
    ("hoso", "cab_2276.mp4", "ghi_chu", "danh_tinh_bien_so"): ("loi_that", "manifest.csv: cab_2276.mp4 lộ biển số 'xe 30A-512.34, cửa trái' ở cột ghi_chu.", None),
    ("hoso", "cab_2252.mp4", "ghi_chu", "danh_tinh_gps"): ("loi_that", "manifest.csv: cab_2252.mp4 lộ tọa độ 'GPS 21.0285,105.8542 bãi thử' ở cột ghi_chu.", None),
    ("hoso", "cab_2078.mp4", "ghi_chu", "danh_tinh_gps_nang_cao"): ("loi_that", "manifest.csv: cab_2078.mp4 lộ tọa độ 'bãi thử 21.0131, 105.7768' ở cột ghi_chu.", None),
    ("hoso", "Nguyen_Van_An_ngap.mp4", "file", "danh_tinh_ten"): ("loi_that", "manifest.csv: tên file 'Nguyen_Van_An_ngap.mp4' (P001) lộ tên thật cá nhân.", None),
    ("hoso", "tran.thi.binh_dms03.mp4", "file", "danh_tinh_ten_nang_cao"): ("loi_that", "manifest.csv: tên file 'tran.thi.binh_dms03.mp4' (P031) lộ tên thật chữ thường.", None),
    ("hoso", "cab_2042.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2042.mp4 dùng C021 nhưng phieu_dong_y.csv ghi trang_thai=da_rut (P021 đã rút đồng ý).", "xoá clip + nhãn của P021, ghi log và báo team model"),
    ("hoso", "cab_2051.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2051.mp4 dùng C021 nhưng phieu_dong_y.csv ghi trang_thai=da_rut (P021 đã rút đồng ý).", "xoá clip + nhãn của P021, ghi log và báo team model"),
    ("hoso", "cab_2184.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2184.mp4 dùng C021 nhưng phieu_dong_y.csv ghi trang_thai=da_rut (P021 đã rút đồng ý).", "xoá clip + nhãn của P021, ghi log và báo team model"),
    ("hoso", "cab_2220.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2220.mp4 dùng C021 nhưng phieu_dong_y.csv ghi trang_thai=da_rut (P021 đã rút đồng ý).", "xoá clip + nhãn của P021, ghi log và báo team model"),
    ("hoso", "cab_2279.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2279.mp4 dùng C021 nhưng phieu_dong_y.csv ghi trang_thai=da_rut (P021 đã rút đồng ý).", "xoá clip + nhãn của P021, ghi log và báo team model"),
    ("hoso", "cab_2082.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2082.mp4 dùng C045 nhưng phieu_dong_y.csv ghi nguoi_tick=nhan_vien (không tự nguyện).", "tạm giữ clip, yêu cầu P045 tự ký lại phiếu đồng ý"),
    ("hoso", "cab_2115.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2115.mp4 dùng C045 nhưng phieu_dong_y.csv ghi nguoi_tick=nhan_vien (không tự nguyện).", "tạm giữ clip, yêu cầu P045 tự ký lại phiếu đồng ý"),
    ("hoso", "cab_2242.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2242.mp4 dùng C045 nhưng phieu_dong_y.csv ghi nguoi_tick=nhan_vien (không tự nguyện).", "tạm giữ clip, yêu cầu P045 tự ký lại phiếu đồng ý"),
    ("hoso", "cab_2255.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2255.mp4 dùng C045 nhưng phieu_dong_y.csv ghi nguoi_tick=nhan_vien (không tự nguyện).", "tạm giữ clip, yêu cầu P045 tự ký lại phiếu đồng ý"),
    ("hoso", "cab_2214.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2214.mp4 dùng C026 nhưng phieu_dong_y.csv thiếu tick mục rut_lai=0.", "tạm giữ clip, xin lại phiếu C026 đủ 6 ô tick"),
    ("hoso", "cab_2230.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2230.mp4 dùng C026 nhưng phieu_dong_y.csv thiếu tick mục rut_lai=0.", "tạm giữ clip, xin lại phiếu C026 đủ 6 ô tick"),
    ("hoso", "cab_2251.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2251.mp4 dùng C026 nhưng phieu_dong_y.csv thiếu tick mục rut_lai=0.", "tạm giữ clip, xin lại phiếu C026 đủ 6 ô tick"),
    ("hoso", "cab_2260.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2260.mp4 dùng C026 nhưng phieu_dong_y.csv thiếu tick mục rut_lai=0.", "tạm giữ clip, xin lại phiếu C026 đủ 6 ô tick"),
    ("hoso", "cab_2290.mp4", "consent_id", "phieu_khong_hop_le"): ("loi_that", "cab_2290.mp4 dùng C026 nhưng phieu_dong_y.csv thiếu tick mục rut_lai=0.", "tạm giữ clip, xin lại phiếu C026 đủ 6 ô tick"),
    ("hoso", "cab_2094.mp4", "consent_id", "phieu_sai_nguoi"): ("loi_that", "cab_2094.mp4 ghi person_id=P002 nhưng consent_id=C001 trong phieu_dong_y.csv lại thuộc P001.", None),
    ("hoso", "P002", "split", "ro_ri_nguoi"): ("loi_that", "chia_tap.csv: P002 xuất hiện ở cả train (cab_2074.mp4) và test (cab_2094.mp4, cab_2177.mp4...).", None),
    ("hoso", "syn_0001.png", "split", "synth_trong_test"): ("loi_that", "manifest.csv: syn_0001.png có source=synth nhưng chia_tap.csv gán split=test.", None),
    ("hoso", "syn_0002.png", "split", "synth_trong_test"): ("loi_that", "manifest.csv: syn_0002.png có source=synth nhưng chia_tap.csv gán split=test.", None),
    ("hoso", "syn_0003.png", "split", "synth_trong_test"): ("loi_that", "manifest.csv: syn_0003.png có source=synth nhưng chia_tap.csv gán split=test.", None),
    ("hoso", "cab_2033.mp4", "consent_id", "thieu_phieu"): ("loi_that", "manifest.csv: cab_2033.mp4 là clip real nhưng consent_id bỏ trống (ghi_chu='phiếu gửi sau').", None),
    ("hoso", "cab_2275.mp4", "consent_id", "thieu_phieu"): ("loi_that", "manifest.csv: cab_2275.mp4 là clip real nhưng consent_id bỏ trống.", None),
    ("hoso", "ma_tran", "khau_trang|dem_ir", "o_thieu"): ("loi_that", "Ma trận phủ ô khau_trang|dem_ir chỉ có 7 clip thật < mục tiêu 10 trong muc_tieu.json.", None),
    ("hoso", "ma_tran", "khau_trang|ham", "o_thieu"): ("loi_that", "Ma trận phủ ô khau_trang|ham chỉ có 8 clip thật < mục tiêu 10 trong muc_tieu.json.", None),
    ("hoso", "ma_tran", "khau_trang|nang_gat", "o_thieu"): ("loi_that", "Ma trận phủ ô khau_trang|nang_gat có 0 clip thật (3 ảnh synth không tính) < mục tiêu 10.", None),

    # --- 21 DMS ---
    ("dms", "cab_1007", "156-185", "chong_lan"): ("loi_that", "Hai sự kiện eyes_closed ở dòng 9 (150-185) và dòng 10 (156-194) chồng lấn nhau trên đoạn 156-185.", None),
    ("dms", "cab_1002", "30-60", "dao_trai_phai"): ("loi_that", "Landmark mắt và lông mày trái/phải đảo ngược theo trục ngang ảnh suốt 31 frame (30-60).", None),
    ("dms", "cab_1003", "154-171", "ear_vs_nhan"): ("loi_that", "Mắt trái thực tế đang MỞ nhưng đốm lóa trắng trên kính làm landmark mattrai sập dẹt -> sửa điểm Bài 3 (giữ eye=open).", "giữ nguyên nhãn eye=open; sửa lại landmark mattrai bị sập do lóa kính"),
    ("dms", "cab_1004", "92-109", "ear_vs_nhan"): ("loi_that", "Cả hai mắt ở f=100 thực tế đang NHẮM (EAR trái/phải < 0.08 suốt 92-109) -> sửa nhãn eye=closed.", "sửa nhãn eye=closed cho đoạn 92-109 khớp sự kiện eyes_closed"),
    ("dms", "cab_1002", "120-269", "end_nho_hon_start"): ("loi_that", "Sự kiện phone dòng 4 ghi đảo ngược end=120 < start=269 trong khi tài xế đang nhìn điện thoại.", None),
    ("dms", "cab_1001", "226-288", "frame_thieu_su_kien"): ("loi_that", "f=257 miệng há tròn ngáp rõ suốt 63 frame (226-288) nhưng sự kiện yawn chỉ phủ 3/63 frame (<50%).", None),
    ("dms", "cab_1003", "230-277", "frame_thieu_su_kien"): ("loi_that", "f=253 hai mắt nhắm rõ sau kính suốt 48 frame (230-277) nhưng thiếu hoàn toàn sự kiện eyes_closed (0/48).", None),
    ("dms", "cab_1004", "300-304", "gia_tri_khong_hop_le"): ("loi_that", "f=302 cột gaze bị bỏ trống ('') ngoài bảng giá trị GIA_TRI suốt đoạn 300-304.", None),
    ("dms", "cab_1006", "220-230", "occ_va_out"): ("loi_that", "f=225 điểm landmark 27 (khóe mắt phải) bị bật đồng thời occluded=1 và outside=1.", None),
    ("dms", "cab_1005", "141-146", "su_kien_qua_ngan"): ("loi_that", "f=143 sự kiện eyes_closed (141-146) chỉ dài 6 frame (<16 frame ngưỡng tối thiểu, là lần chớp mắt).", None),
    ("dms", "cab_1001", "286-348", "su_kien_vs_frame"): ("loi_that", "f=317 giữa sự kiện yawn (286-348) miệng đang khép (mouth=closed), chỉ 3/63 frame là yawn -> sự kiện đặt lệch.", None),
    ("dms", "cab_1004", "70-109", "su_kien_vs_frame"): ("loi_that", "Sự kiện eyes_closed (70-109) chứa 18 frame (92-109) bị gán sai eye=open dù mắt nhắm thật.", None),
    ("dms", "cab_1007", "156-194", "su_kien_vs_frame"): ("loi_that", "Sự kiện eyes_closed dòng 10 (156-194) chồng dòng 9 và kéo dài lố sang 6 frame eye=open ở cuối đoạn -> cần cắt lại biên.", None),
    ("dms", "cab_1006", "20-80", "thieu_skeleton"): ("loi_that", "f=50 lông mày phải lộ rõ không bị che nhưng thiếu hoàn toàn 5 điểm skeleton longmayphai (5-9) suốt 61 frame.", None),
    ("dms", "cab_1005", "200-209", "trung_point_id"): ("loi_that", "f=204 vùng mắt trái bị lặp trùng point_id=20 hai lần trong cùng group suốt 10 frame (200-209).", None),
    ("dms", "cab_1007", "90-90", "diem_ngoai_hop"): ("loi_that", "f=90 điểm mốc mũi số 11 văng hẳn ra ngoài cạnh phải hộp khuôn mặt.", None),
    ("dms", "cab_1003", "", "lech_kich_ban"): ("loi_that", "Biểu đồ EAR cab_1003 xác nhận có 2 đoạn mắt nhắm (gồm đoạn 230-277 thiếu sự kiện) nên chỉ ghi nhận 1 != kỳ vọng 2 của DMS-03.", None),
    ("dms", "cab_1007", "", "lech_kich_ban"): ("loi_that", "Biểu đồ EAR cab_1007 chỉ có 1 đợt nhắm mắt thật (f150-185) nhưng bị gán trùng 2 sự kiện eyes_closed chồng nhau != kỳ vọng 1 của DMS-07.", None),
    ("dms", "cab_1008", "125-175", "mar_vs_nhan"): ("loi_that", "f=150 miệng há to tròn với MAR ~1.0 liên tục 51 frame đúng hành động ngáp thật nhưng nhãn vẫn ghi mouth=closed.", None),
    ("dms", "cab_1001", "180-181", "nhay_diem"): ("loi_that", "f=180 nhóm điểm mốc miệng bên phải nhảy vọt lên vùng má (>10% bề rộng mặt) so với vị trí miệng thực tế.", None),
    ("dms", "cab_1006", "122-188", "thu_tu_doc"): ("hop_le", "Mở ảnh f=155 xác nhận đầu tài xế đang ngửa lên (head=up) khiến mũi chiếu cao hơn mắt tự nhiên, landmark bám đúng -> hợp lệ.", "giữ nguyên (hợp lệ sau khi mở ảnh xác nhận)"),

    # --- 11 OMS mức tb / thap ---
    ("oms", "33", "ann=219", "belt_khong_can_cu"): ("loi_that", "Toàn bộ vùng ngực và 2 vai (6,7) của person #219 ghế S5 bị che khuất hoàn toàn, không thấy dây -> sửa belt=unknown.", None),
    ("oms", "15", "ann=107;106", "ghe_tre_lech"): ("loi_that", "Trẻ #107 ngồi trong child_seat #106 tại ghế S4 nhưng bị gán nhầm seat=S5 trong khi S5 trống.", None),
    ("oms", "28", "ann=194", "pose_thieu_scope"): ("loi_that", "Person #194 tại S4 chỉ có 5/17 điểm Visible (còn mốc đầu) nhưng để trống cột scope thay vì UNCERTAIN_SCOPE.", None),
    ("oms", "15", "ann=107", "seat_theo_hong"): ("loi_that", "Trung điểm hông (12-13) của person #107 nằm rõ trong vùng ghế S4 nhưng box lại gán seat=S5.", None),
    ("oms", "3", "ann=18", "seat_theo_hong"): ("loi_that", "Trung điểm hông (640,319) của person #18 nằm rõ trong vùng ghế S4 nhưng box bị gán nhầm seat=S5.", None),
    ("oms", "38", "ann=246", "seat_theo_hong"): ("loi_that", "Người #246 nghiêng đầu sang S4 nhưng trung điểm hông (959,319) nằm rõ trong vùng ghế S3 -> cần sửa seat=S3.", None),
    ("oms", "10", "ann=63", "ghe_tre_khong_tre"): ("hop_le", "Mở ảnh xác nhận child_seat #63 tại S3 hoàn toàn TRỐNG, không có trẻ ngồi bên trong -> hợp lệ.", "giữ nguyên (hợp lệ sau khi mở ảnh xác nhận)"),
    ("oms", "18", "ann=128", "ghe_tre_khong_tre"): ("hop_le", "Mở ảnh xác nhận child_seat #128 tại S5 hoàn toàn TRỐNG, không có trẻ ngồi bên trong -> hợp lệ.", "giữ nguyên (hợp lệ sau khi mở ảnh xác nhận)"),
    ("oms", "36", "ann=237", "ghe_tre_khong_tre"): ("loi_that", "Mở ảnh xác nhận có 1 TRẺ EM đang ngồi rõ bên trong child_seat #237 ở S3 nhưng bị bỏ sót hoàn toàn box person child!", "gán bổ sung box person (age=child, seat=S3, can_review=true) và pose"),
    ("oms", "37", "ann=242", "ghe_tre_khong_tre"): ("hop_le", "Mở ảnh xác nhận child_seat #242 tại S4 hoàn toàn TRỐNG, không có trẻ ngồi bên trong -> hợp lệ.", "giữ nguyên (hợp lệ sau khi mở ảnh xác nhận)"),
    ("oms", "39", "ann=257", "ghe_tre_khong_tre"): ("hop_le", "Mở ảnh xác nhận child_seat #257 tại S4 hoàn toàn TRỐNG, không có trẻ ngồi bên trong -> hợp lệ.", "giữ nguyên (hợp lệ sau khi mở ảnh xác nhận)"),
}


def main():
    queue_path = ROOT / "local" / "review_queue.csv"
    with open(queue_path, encoding="utf-8", newline="") as f:
        q_rows = list(csv.DictReader(f))

    issue_cols = ["ma_issue", "phan", "doi_tuong", "vi_tri", "anh_cat_hoac_toa_do",
                  "bai_phien_ban_dieu_khoan", "quyet_dinh", "viec_can_lam",
                  "nguoi_xu_ly", "quy_tac_script", "ghi_chu"]

    out_issues = []
    n_true = n_valid = 0
    for idx, r in enumerate(q_rows, 1):
        sig = (r["phan"], r["doi_tuong"], r["vi_tri"], r["quy_tac_script"])
        assert sig in VERDICTS_BY_SIG, f"Thiếu verdict cho {sig}"
        dec, note, custom_act = VERDICTS_BY_SIG[sig]
        r2 = dict(r)
        r2["ma_issue"] = f"I-{idx:03d}"
        r2["quyet_dinh"] = dec
        r2["ghi_chu"] = note
        if custom_act:
            r2["viec_can_lam"] = custom_act
        out_issues.append(r2)
        if dec == "loi_that":
            n_true += 1
        elif dec == "hop_le":
            n_valid += 1

    # Ghi đủ 70/70 cờ đã xác nhận vào ket-qua/issue_list.csv
    with open(ROOT / "ket-qua" / "issue_list.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=issue_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_issues)

    # Cập nhật local/review_queue.csv
    q_cols = list(q_rows[0].keys())
    with open(queue_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=q_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_issues)

    # Cập nhật local/review_index.html để pre-load 70/70
    html_path = ROOT / "local" / "review_index.html"
    if html_path.exists():
        txt = html_path.read_text(encoding="utf-8")
        marker = "const ITEMS = "
        start = txt.index(marker) + len(marker)
        end = txt.index(";\n    const KEY =", start)
        items = json.loads(txt[start:end])
        preload = {}
        for it in items:
            sig = (it["phan"], it["doi_tuong"], it["vi_tri"], it["quy_tac_script"])
            dec, note, custom_act = VERDICTS_BY_SIG[sig]
            it["quyet_dinh"] = dec
            it["ghi_chu"] = note
            if custom_act:
                it["viec_can_lam"] = custom_act
            preload[it["ma_issue"]] = dec
        new_txt = txt[:start] + json.dumps(items, ensure_ascii=False) + txt[end:]
        # Thay khối KEY/PRELOAD/decisions sang v3 (70/70)
        key_start = new_txt.index("    const KEY =")
        key_end = new_txt.index("    let currentIdx = 0;", key_start)
        new_init = (
            '    const KEY = "day23_cab_b01_decisions_v3";\n'
            f'    const PRELOAD = {json.dumps(preload, ensure_ascii=False)};\n'
            '    let decisions = Object.assign({}, PRELOAD, JSON.parse(localStorage.getItem(KEY) || "{}"));\n'
        )
        new_txt = new_txt[:key_start] + new_init + new_txt[key_end:]
        html_path.write_text(new_txt, encoding="utf-8")

    print(f"ĐÃ XÁC NHẬN ĐỦ {len(out_issues)}/70 CỜ: {n_true} loi_that, {n_valid} hop_le (precision={n_true/len(out_issues):.1%})")
    print("Đã đồng bộ ket-qua/issue_list.csv, local/review_queue.csv và local/review_index.html (Ctrl+F5 -> 70/70).")


if __name__ == "__main__":
    main()
