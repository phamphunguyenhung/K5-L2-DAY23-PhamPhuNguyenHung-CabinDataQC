# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: human
# @created: 2026-12-09
# @expires: never
"""tao_bang_chung.py — Sinh bằng chứng ảnh/biểu đồ KHOANH ĐẬM ĐÚNG LỖI (ket-qua/issue/), issue_list.csv, review_queue.csv và Cabin QC Inspector HTML."""

import csv
import html as html_lib
import json
import os
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cabin_chuan as cc
import kiem_cabin as kc
import xem


RULE_GUIDELINE = {
    "danh_tinh_ten": ("Ô 2 · Day23 · ẩn danh tên thật", "đổi tên file/xoá tên thật trong ghi chú", "DataOps"),
    "danh_tinh_ten_nang_cao": ("Ô 2+ · Day23 · ẩn danh tên chữ thường", "đổi tên file thành mã person_id", "DataOps"),
    "danh_tinh_gps": ("Ô 2 · Day23 · không lưu toạ độ GPS", "xoá toạ độ GPS khỏi metadata/ghi chú", "DataOps"),
    "danh_tinh_gps_nang_cao": ("Ô 2+ · Day23 · ẩn danh toạ độ GPS", "xoá toạ độ khỏi ghi chú", "DataOps"),
    "danh_tinh_bien_so": ("Ô 2+ · Day23 · ẩn danh biển số xe", "xoá biển số xe khỏi ghi chú", "DataOps"),
    "thieu_phieu": ("Ô 2 · Day23 · clip real bắt buộc có phiếu đồng ý", "tạm giữ clip, yêu cầu bổ sung phiếu hợp lệ", "DataOps"),
    "phieu_khong_ton_tai": ("Ô 2 · Day23 · mã phiếu phải tồn tại", "kiểm tra đối chiếu bảng phieu_dong_y.csv", "DataOps"),
    "phieu_sai_nguoi": ("Ô 2 · Day23 · phiếu phải khớp person_id", "đối chiếu lại mã phiếu và person_id", "DataOps"),
    "phieu_khong_hop_le": ("Ô 2 · Day23 · phiếu đủ 6 ô tick, tự nguyện, còn hiệu lực", "nếu đã rút: xoá clip+nhãn; nếu thiếu mục: tạm giữ xin lại phiếu", "DataOps"),
    "synth_trong_test": ("Ô 3 · Day23 · tập test chỉ dùng dữ liệu real", "chuyển ảnh synthetic sang tập train", "MLOps"),
    "ro_ri_nguoi": ("Ô 3 · Day23 · 1 person_id không nằm ở cả train và test", "gom toàn bộ clip của person_id về cùng 1 tập", "MLOps"),
    "o_thieu": ("Ô 1 · Day23 · ma trận phủ đạt mục tiêu mỗi ô", "bổ sung thu thập clip thật cho ô còn thiếu", "PM/Thu thập"),
    "end_nho_hon_start": ("DMS · Day21 · start <= end", "kiểm tra video và đổi lại start/end", "Annotator-DMS"),
    "su_kien_qua_ngan": ("DMS · Day21 · eyes_closed>=16f, yawn/phone>=30f", "xác nhận chớp mắt/nhiễu và xoá sự kiện quá ngắn", "Annotator-DMS"),
    "chong_lan": ("DMS · Day21 · không chồng 2 sự kiện cùng loại", "gộp hoặc chỉnh biên 2 sự kiện chồng nhau", "Annotator-DMS"),
    "gia_tri_khong_hop_le": ("DMS · Day21 · nhãn frame thuộc GIA_TRI", "chuẩn hoá lại nhãn frame đúng bảng quy ước", "Annotator-DMS"),
    "su_kien_vs_frame": ("DMS · Day21 · đối chiếu sự kiện và nhãn frame", "mở video đối chiếu, sửa khoảng sự kiện hoặc nhãn frame", "Annotator-DMS"),
    "frame_thieu_su_kien": ("DMS · Day21 · đoạn hành vi đủ dài phải có sự kiện", "mở video xác nhận và thêm sự kiện tương ứng", "Annotator-DMS"),
    "ear_vs_nhan": ("DMS×Bài 3 · Day21 · EAR thích ứng theo clip", "mở video phân biệt nhãn eye sai hay landmark bị loá kính", "QA-DMS"),
    "mar_vs_nhan": ("DMS+ · Day21 · MAR cao >=10f nhưng mouth!=yawn", "mở video kiểm tra ngáp bị bỏ sót hay đang nói chuyện", "QA-DMS"),
    "lech_kich_ban": ("DMS+ · Day23 · đối chiếu su_kien_ky_vong", "kiểm tra thiếu/thừa sự kiện so với kịch bản thu", "QA-DMS"),
    "trung_point_id": ("Bài 3 · Day21 · 50 điểm không trùng point_id", "sửa lại point_id bị lặp trong group", "Annotator-DMS"),
    "thieu_skeleton": ("Bài 3 · Day21 · đủ 7 skeleton trên mặt", "bổ sung skeleton bị thiếu ở các frame cờ", "Annotator-DMS"),
    "occ_va_out": ("Bài 3 · Day21 · không bật đồng thời Occluded và Outside", "mở frame chọn đúng 1 trạng thái", "Annotator-DMS"),
    "dao_trai_phai": ("Bài 3 · Day21 · trái/phải tính theo ảnh", "đổi lại point_id mattrai/matphai và longmaytrai/phai", "Annotator-DMS"),
    "diem_ngoai_hop": ("Bài 3+ · Day21 · điểm landmark nằm trong hộp mặt", "mở frame kiểm tra điểm lệch hoặc mở rộng hộp mặt", "Annotator-DMS"),
    "nhay_diem": ("Bài 3+ · Day21 · skeleton dịch chuyển <=10% bề rộng mặt", "mở frame trước/sau đặt lại điểm bị nhảy", "Annotator-DMS"),
    "thu_tu_doc": ("Bài 3+ · Day21 · thứ tự dọc mắt < mũi < miệng", "mở frame kiểm tra mặt ngửa hợp lệ hay lỗi điểm", "QA-DMS"),
    "trung_ghe": ("Bài 1 · Day22-OMS · mỗi ghế 1 person (trừ 1 lớn bế 1 trẻ)", "mở ảnh kiểm tra và sửa seat đúng vị trí", "Annotator-OMS"),
    "tre_ghe_lai": ("Bài 1 · Day22-OMS · không có trẻ em ngồi ghế lái S1", "mở ảnh xác nhận và sửa age hoặc seat", "Annotator-OMS"),
    "thieu_thuoc_tinh": ("Bài 1 · Day22-OMS · đủ thuộc tính seat, age, belt", "mở ảnh bổ sung thuộc tính bị thiếu", "Annotator-OMS"),
    "thieu_mat_na": ("Bài 2 · Day22-OMS · belt=fastened phải có mask diagonal", "mở ảnh vẽ bổ sung mặt nạ dây chéo", "Annotator-OMS"),
    "mat_na_phu_tay": ("Bài 2 · Day22-OMS · chỉ tô pixel nhìn thấy của dây", "mở ảnh cắt bỏ vùng tay khỏi mặt nạ dây chéo", "Annotator-OMS"),
    "mat_na_trung": ("Bài 2 · Day22-OMS · 2 mặt nạ không chồng >30%", "mở ảnh tách ranh giới hoặc xoá mặt nạ trùng", "Annotator-OMS"),
    "thieu_pose": ("Bài 4 · Day22-OMS · mọi person phải có pose 17 điểm", "mở ảnh gán bổ sung pose skeleton", "Annotator-OMS"),
    "pose_occ_out": ("Bài 4 · Day22-OMS · không bật đồng thời Occluded và Outside", "mở ảnh chọn đúng 1 trạng thái cho điểm pose", "Annotator-OMS"),
    "pose_thieu_scope": ("Bài 4 · Day22-OMS · <6 điểm Visible cần UNCERTAIN_SCOPE", "mở ảnh gắn scope=UNCERTAIN_SCOPE cho người phụ trách chốt", "Annotator-OMS"),
    "pose_dao_lr": ("Bài 4 · Day22-OMS · L=số lẻ bên trái ảnh (x7<x6, x13<x12)", "mở ảnh đổi lại cặp điểm L/R theo ảnh", "Annotator-OMS"),
    "belt_khong_can_cu": ("Bài 1+ · Day22-OMS · ngực bị che không đoán fastened", "mở ảnh xác nhận và sửa belt=unknown nếu không thấy dây", "QA-OMS"),
    "ghe_tre_lech": ("Bài 1+ · Day22-OMS · person trong child_seat phải cùng seat", "mở ảnh đối chiếu và sửa seat cho khớp", "Annotator-OMS"),
    "ghe_tre_khong_tre": ("Bài 1+ · Day22-OMS · kiểm tra child_seat trống hay thiếu nhãn trẻ", "mở ảnh xác nhận: ghế trống (hợp lệ) hay thiếu nhãn person child", "QA-OMS"),
    "seat_theo_hong": ("Bài 1+ · Day22-OMS · seat tính theo vị trí hông (pose 12-13)", "mở ảnh đối chiếu vùng ghế và sửa seat theo hông", "Annotator-OMS"),
}


def _draw_banner(dr, width, text, bg=(185, 28, 28)):
    f = xem.font(20)
    dr.rectangle([0, 0, width, 38], fill=bg)
    dr.text((12, 7), text, fill=(255, 255, 255), font=f)


def _draw_tag(dr, x, y, text, bg=(220, 38, 38), fg=(255, 255, 255), size=16):
    f = xem.font(size)
    bbox = dr.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = 5
    x = max(4, min(x, 1260 - tw - 2 * pad))
    y = max(42, y)
    dr.rectangle([x, y, x + tw + 2 * pad, y + th + 2 * pad], fill=bg, outline=(255, 255, 0), width=2)
    dr.text((x + pad, y + pad - 1), text, fill=fg, font=f)


def _parse_ann_ids(vi_tri):
    if not vi_tri.startswith("ann="):
        return set()
    return {int(x.strip()) for x in vi_tri[4:].split(";") if x.strip().isdigit()}


def render_oms_evidence(lo_dir, L, img_id, fl, out_path):
    """Render ảnh OMS với KHUNG ĐỎ DÀY + VÒNG TRÒN VÀNG chỉ thẳng vào lỗi đang kiểm."""
    img_id = int(img_id)
    target_ids = _parse_ann_ids(fl["vi_tri"])
    qt = fl["quy_tac"]
    d = L["coco"]
    ten = L["ten_lop"]
    im_info = next(i for i in d["images"] if i["id"] == img_id)
    im = Image.open(os.path.join(lo_dir, "oms", "anh", im_info["file_name"])).convert("RGB")
    w_img, h_img = im.size
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    do = ImageDraw.Draw(ov)
    f_sm = xem.font(14)

    # Vùng ghế S1-S5 mờ nhẹ
    for ghe_id, (x1, y1, x2, y2) in L["vung_ghe"].items():
        do.rectangle([x1, y1, x2, y2], outline=(255, 255, 255, 95), width=2)
        do.text((x1 + 6, y1 + 4), ghe_id, fill=(255, 255, 255, 190), font=f_sm)

    anns = L["anh"][img_id]
    # Vẽ mặt nạ seatbelt (mặt nạ bị cờ sẽ tô ĐỎ RỰC đậm hơn hẳn)
    for a in anns:
        if ten[a["category_id"]] == "seatbelt":
            is_target = a["id"] in target_ids
            fill_col = (255, 30, 30, 155) if is_target else xem.MAU["seatbelt"] + (60,)
            out_col = (255, 255, 0, 255) if is_target else xem.MAU["seatbelt"] + (180,)
            for poly in a.get("segmentation", []):
                if len(poly) >= 6:
                    pts = [(poly[i], poly[i + 1]) for i in range(0, len(poly) - 1, 2)]
                    do.polygon(pts, fill=fill_col, outline=out_col)

    # Nếu là mat_na_trung, tô vùng giao nhau bằng màu VÀNG SÁNG
    if qt == "mat_na_trung" and len(target_ids) >= 2:
        t_belts = [a for a in anns if a["id"] in target_ids and ten[a["category_id"]] == "seatbelt"]
        if len(t_belts) >= 2:
            m1 = kc._rasterize_segmentation(t_belts[0].get("segmentation", []), w_img, h_img)
            m2 = kc._rasterize_segmentation(t_belts[1].get("segmentation", []), w_img, h_img)
            inter = np.logical_and(m1, m2)
            if inter.any():
                inter_rgba = np.zeros((h_img, w_img, 4), dtype=np.uint8)
                inter_rgba[inter] = [255, 240, 0, 200]
                ov = Image.alpha_composite(ov, Image.fromarray(inter_rgba, "RGBA"))

    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    dr = ImageDraw.Draw(im)

    # Vẽ tất cả box trước (box không bị cờ vẽ mờ, box bị cờ vẽ VIỀN ĐỎ/VÀNG DÀY 6px)
    for a in anns:
        c = ten[a["category_id"]]
        x, y, bw, bh = a["bbox"]
        at = a.get("attributes", {})
        is_target = a["id"] in target_ids
        if c == "seatbelt":
            if is_target:
                dr.rectangle([x - 4, y - 4, x + bw + 4, y + bh + 4], outline=(255, 255, 0), width=5)
                _draw_tag(dr, x, max(42, y - 28), f"LOI #{a['id']} {at.get('part')} {at.get('seat')}")
            continue
        if is_target:
            dr.rectangle([x - 4, y - 4, x + bw + 4, y + bh + 4], outline=(255, 255, 0), width=8)
            dr.rectangle([x - 1, y - 1, x + bw + 1, y + bh + 1], outline=(220, 38, 38), width=4)
            txt = f"LOI #{a['id']} {c} {at.get('seat', '?')}"
            if c == "person":
                txt += f" | {at.get('age', '?')} | belt={at.get('belt', '?')}"
            _draw_tag(dr, x, max(42, y - 30), txt, size=17)
        else:
            dr.rectangle([x, y, x + bw, y + bh], outline=(160, 175, 195), width=2)
            dr.text((x + 4, y + 4), f"#{a['id']} {c} {at.get('seat', '?')}", fill=(200, 215, 230), font=f_sm)

        # Vẽ pose cho person bị cờ (phóng to điểm lỗi cụ thể!)
        if c == "person" and is_target:
            pose = L["pose"].get(a["id"], {})
            for pt, r in pose.items():
                if r.get("x", "") == "":
                    continue
                px, py = float(r["x"]), float(r["y"])
                col = (60, 255, 120) if pt % 2 else (255, 90, 90)
                if pt == 1:
                    col = (255, 255, 255)
                is_err_pt = False
                if qt == "mat_na_phu_tay" and pt in (10, 11) and kc._is_pose_visible(r):
                    is_err_pt = True
                elif qt == "pose_dao_lr" and pt in (6, 7, 12, 13):
                    is_err_pt = True
                elif qt == "pose_occ_out" and r.get("occluded") == "1" and r.get("outside") == "1":
                    is_err_pt = True
                elif qt == "belt_khong_can_cu" and pt in (6, 7):
                    is_err_pt = True
                elif qt == "seat_theo_hong" and pt in (12, 13):
                    is_err_pt = True

                if is_err_pt:
                    dr.ellipse([px - 18, py - 18, px + 18, py + 18], outline=(255, 255, 0), width=5)
                    dr.ellipse([px - 13, py - 13, px + 13, py + 13], outline=(220, 38, 38), width=3)
                    dr.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(255, 255, 0))
                    _draw_tag(dr, px + 18, py - 14, f"PT {pt}", bg=(220, 38, 38), size=14)
                else:
                    if r.get("occluded") == "1":
                        dr.ellipse([px - 5, py - 5, px + 5, py + 5], outline=col, width=2)
                    else:
                        dr.ellipse([px - 4, py - 4, px + 4, py + 4], fill=col)
                    dr.text((px + 5, py - 7), str(pt), fill=col, font=f_sm)

            # Vẽ trung điểm hông nếu là seat_theo_hong
            if qt == "seat_theo_hong" and 12 in pose and 13 in pose and pose[12]["x"] and pose[13]["x"]:
                hx = (float(pose[12]["x"]) + float(pose[13]["x"])) / 2.0
                hy = (float(pose[12]["y"]) + float(pose[13]["y"])) / 2.0
                dr.ellipse([hx - 14, hy - 14, hx + 14, hy + 14], fill=(255, 255, 0), outline=(220, 38, 38), width=4)
                _draw_tag(dr, hx + 16, hy - 12, "TRUNG DIEM HONG", bg=(180, 83, 9), size=15)

    _draw_banner(dr, w_img, f"OMS #{img_id} | {qt.upper()} ({fl['vi_tri']}) — {fl['chi_tiet']}")
    im.save(out_path)


def render_dms_frame_evidence(lo_dir, L, clip, frame, fl, out_path):
    """Render frame DMS với banner đỏ đậm + khoanh vàng/đỏ trực tiếp vào điểm/vùng lỗi."""
    frame = int(frame)
    qt = fl["quy_tac"]
    im = xem.doc_frame(os.path.join(lo_dir, "dms", "video", f"{clip}.mp4"), frame)
    dr = ImageDraw.Draw(im)
    f_sm = xem.font(13)
    fr = next((r for r in L["frames"][clip] if int(r["frame"]) == frame), None)
    x1 = y1 = x2 = y2 = 0.0
    if fr:
        x1, y1, x2, y2 = float(fr["face_x1"]), float(fr["face_y1"]), float(fr["face_x2"]), float(fr["face_y2"])
        dr.rectangle([x1, y1, x2, y2], outline=(80, 200, 255), width=3)
        _draw_tag(dr, 10, 44, f"eye={fr['eye']} | mouth={fr['mouth']} | head={fr['head']} | gaze={fr['gaze']}",
                  bg=(15, 23, 42), fg=(254, 240, 138), size=16)

    rows = L["diem"][(clip, frame)]
    pid_counts = defaultdict(int)
    for r in rows:
        pid_counts[int(r["point_id"])] += 1

    for r in rows:
        if r.get("x", "") == "":
            continue
        px, py = float(r["x"]), float(r["y"])
        p = int(r["point_id"])
        sk = r["skeleton"]
        col = (60, 255, 120) if sk.endswith("trai") else ((255, 80, 80) if sk.endswith("phai") else (255, 230, 60))

        is_err = False
        if qt == "occ_va_out" and r["occluded"] == "1" and r["outside"] == "1":
            is_err = True
        elif qt == "trung_point_id" and pid_counts[p] > 1:
            is_err = True
        elif qt == "diem_ngoai_hop" and fr and r["outside"] == "0" and (px < x1 - 2 or px > x2 + 2 or py < y1 - 2 or py > y2 + 2):
            is_err = True
        elif qt in ("ear_vs_nhan", "dao_trai_phai") and sk in ("mattrai", "matphai"):
            is_err = True
        elif qt == "mar_vs_nhan" and sk in ("moingoai", "moitrong"):
            is_err = True

        if is_err:
            dr.ellipse([px - 10, py - 10, px + 10, py + 10], outline=(255, 255, 0), width=3)
            dr.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(220, 38, 38))
            if qt in ("occ_va_out", "trung_point_id", "diem_ngoai_hop"):
                _draw_tag(dr, px + 12, py - 12, f"LOI PT {p}", size=14)
        else:
            if r["occluded"] == "1":
                dr.ellipse([px - 4, py - 4, px + 4, py + 4], outline=col, width=2)
            else:
                dr.ellipse([px - 3, py - 3, px + 3, py + 3], fill=col)
            dr.text((px + 4, py - 11), str(p), fill=col, font=f_sm)

    _draw_banner(dr, im.size[0], f"DMS {clip} f={frame} | {qt.upper()} ({fl['vi_tri']}) — {fl['chi_tiet']}")
    im.save(out_path)


def render_ear_mar_chart(L, clip, flags_for_clip, out_path):
    """Vẽ biểu đồ EAR/MAR kèm ngưỡng thích ứng 45% median open theo từng mắt và vùng cờ tô đỏ đậm."""
    frs = L["frames"][clip]
    xs = [int(r["frame"]) for r in frs]
    diems = {f: kc.diem_dung_duoc(L, clip, f) for f in xs}
    et = [cc.ear_mat(diems[f], "mattrai") for f in xs]
    ep = [cc.ear_mat(diems[f], "matphai") for f in xs]
    mr = [cc.mar(diems[f]) for f in xs]

    open_t = [v for r, v in zip(frs, et) if r["eye"] == "open" and v is not None]
    open_p = [v for r, v in zip(frs, ep) if r["eye"] == "open" and v is not None]
    thr_t = 0.45 * statistics.median(open_t) if open_t else None
    thr_p = 0.45 * statistics.median(open_p) if open_p else None

    fig, ax = plt.subplots(3, 1, figsize=(12, 6.5), sharex=True, gridspec_kw={"height_ratios": [3, 2, 1.2]})
    ax[0].plot(xs, [v if v is not None else float("nan") for v in et], label="EAR mattrai (14–21)", color="#1d4ed8", lw=1.6)
    ax[0].plot(xs, [v if v is not None else float("nan") for v in ep], label="EAR matphai (22–29)", color="#dc2626", lw=1.6)
    if thr_t is not None:
        ax[0].axhline(thr_t, color="#1d4ed8", ls="--", lw=1.3, alpha=0.85, label=f"Ngưỡng trái (45% med={thr_t:.3f})")
    if thr_p is not None:
        ax[0].axhline(thr_p, color="#dc2626", ls=":", lw=1.3, alpha=0.85, label=f"Ngưỡng phải (45% med={thr_p:.3f})")
    ax[0].legend(loc="upper right", fontsize=8)
    ax[0].set_ylabel("EAR")

    ax[1].plot(xs, [v if v is not None else float("nan") for v in mr], color="#7c3aed", lw=1.6, label="MAR môi trong")
    ax[1].axhline(0.55, color="#7c3aed", ls="--", lw=1.2, alpha=0.75, label="Ngưỡng MAR=0.55")
    ax[1].legend(loc="upper right", fontsize=8)
    ax[1].set_ylabel("MAR")

    mau = {"open": "#bbf7d0", "half": "#fef08a", "closed": "#fecaca", "occluded": "#cbd5e1"}
    for r in frs:
        f_idx = int(r["frame"])
        ax[2].axvspan(f_idx - 0.5, f_idx + 0.5, ymin=0.5, ymax=1, color=mau.get(r["eye"], "#000000"), lw=0)
        ax[2].axvspan(f_idx - 0.5, f_idx + 0.5, ymin=0, ymax=0.5,
                      color={"yawn": "#c4b5fd", "talk": "#bfdbfe"}.get(r["mouth"], "#ffffff"), lw=0)
    ax[2].set_yticks([0.25, 0.75])
    ax[2].set_yticklabels(["mouth", "eye"])

    for e in L["events"].get(clip, []):
        s, t = sorted((int(e["start"]), int(e["end"])))
        for a in ax[:2]:
            a.axvspan(s, t, color="#f97316", alpha=0.14)
        ax[0].text(s, ax[0].get_ylim()[1] * 0.92, f"{e['event']} (r{e['row']})", fontsize=8, fontweight="bold")

    for fl in flags_for_clip:
        if fl["quy_tac"] in ("ear_vs_nhan", "mar_vs_nhan", "su_kien_vs_frame", "frame_thieu_su_kien") and "-" in fl["vi_tri"]:
            a_f, b_f = map(int, fl["vi_tri"].split("-"))
            target_ax = ax[1] if fl["quy_tac"] == "mar_vs_nhan" else ax[0]
            target_ax.axvspan(a_f, b_f, color="#dc2626", alpha=0.28)
            target_ax.text(a_f, target_ax.get_ylim()[1] * 0.80, f"LOI: {fl['quy_tac']} ({a_f}-{b_f})",
                           color="#991b1b", fontsize=8.5, fontweight="bold")

    ax[2].set_xlabel("frame (30 fps)")
    fig.suptitle(f"EAR / MAR Adaptive QC — {clip}", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


def _hoso_evidence_text(row):
    qt, dt, vt = row["quy_tac"], row["doi_tuong"], row["vi_tri"]
    if dt == "ma_tran":
        return f"manifest.csv + nguoi_tham_gia.csv + muc_tieu.json · ma_tran · ô {vt}"
    if qt in ("synth_trong_test", "ro_ri_nguoi"):
        return f"chia_tap.csv + manifest.csv · {dt} · cột {vt}"
    if qt.startswith("phieu") or qt == "thieu_phieu":
        return f"manifest.csv + phieu_dong_y.csv · {dt} · cột {vt}"
    return f"manifest.csv · {dt} · cột {vt}"


def _build_hoso_table_html(L, fl):
    """Tạo bảng HTML trích đúng dòng CSV hồ sơ + tô đỏ đậm ô sai để người kiểm thấy ngay."""
    qt, dt, vt = fl["quy_tac"], fl["doi_tuong"], fl["vi_tri"]
    man_by_file = {r["file"]: r for r in L["manifest"]}

    def render_tbl(title, cols, rows, bad_cols=set()):
        th = "".join(f"<th>{html_lib.escape(c)}</th>" for c in cols)
        trs = []
        for r in rows:
            tds = []
            for c in cols:
                val = html_lib.escape(str(r.get(c, "")))
                cls = ' class="err-cell"' if c in bad_cols else ""
                tds.append(f"<td{cls}>{val or '<em>(trống)</em>'}</td>")
            trs.append("<tr>" + "".join(tds) + "</tr>")
        return f"<div class='tbl-wrap'><div class='tbl-title'>{html_lib.escape(title)}</div><table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"

    if dt == "ma_tran":
        pk, lt = vt.split("|")
        return render_tbl("Ma trận phủ thiếu mẫu (manifest + nguoi_tham_gia + muc_tieu.json)",
                          ["phu_kien", "light", "chi_tiet"],
                          [{"phu_kien": pk, "light": lt, "chi_tiet": fl["chi_tiet"]}],
                          bad_cols={"chi_tiet"})

    if qt == "ro_ri_nguoi":
        rows = [{"file": r["file"], "person_id": r["person_id"], "source": r["source"],
                 "split": L["chia_tap"].get(r["file"], "")}
                for r in L["manifest"] if r["person_id"] == dt]
        return render_tbl(f"Rò rỉ person_id = {dt} (xuất hiện ở cả train và test)",
                          ["file", "person_id", "source", "split"], rows[:12], bad_cols={"person_id", "split"})

    r = man_by_file.get(dt)
    if not r:
        return ""
    blocks = []
    if qt == "synth_trong_test":
        row_view = {**r, "split": L["chia_tap"].get(dt, "")}
        blocks.append(render_tbl("manifest.csv + chia_tap.csv",
                                 ["file", "person_id", "source", "split"], [row_view], bad_cols={"source", "split"}))
    elif qt in ("thieu_phieu", "phieu_khong_ton_tai", "phieu_sai_nguoi", "phieu_khong_hop_le"):
        blocks.append(render_tbl("manifest.csv",
                                 ["file", "person_id", "source", "consent_id", "ghi_chu"],
                                 [r], bad_cols={"consent_id"}))
        cid = r.get("consent_id", "")
        if cid in L["phieu"]:
            p = L["phieu"][cid]
            bad_p = set()
            if p.get("person_id") != r.get("person_id"):
                bad_p.add("person_id")
            if p.get("trang_thai") != "hieu_luc":
                bad_p.add("trang_thai")
            if p.get("nguoi_tick") != "nguoi_tham_gia":
                bad_p.add("nguoi_tick")
            for k in ("muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi"):
                if str(p.get(k, "")).strip() != "1":
                    bad_p.add(k)
            blocks.append(render_tbl("phieu_dong_y.csv (ô tô đỏ là chỗ sai)",
                                     ["consent_id", "person_id", "muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi", "nguoi_tick", "trang_thai"],
                                     [p], bad_cols=bad_p))
    else:
        blocks.append(render_tbl("manifest.csv (ô tô đỏ chứa thông tin nghi lộ danh tính)",
                                 ["file", "person_id", "source", "ghi_chu"],
                                 [r], bad_cols={vt}))
    return "".join(blocks)


def _look_hint(fl):
    qt, dt, vt, ct = fl["quy_tac"], fl["doi_tuong"], fl["vi_tri"], fl["chi_tiet"]
    hints = {
        "trung_ghe": f"Nhìn vào 2 KHUNG ĐỎ-VÀNG DÀY trên ảnh: 2 người lớn đang bị gán cùng 1 ghế ({ct}).",
        "tre_ghe_lai": "Nhìn vào KHUNG ĐỎ-VÀNG ở ghế lái S1 (bên phải ảnh): tài xế đang bị gán nhầm age=child.",
        "thieu_thuoc_tinh": f"Nhìn nhãn trên KHUNG ĐỎ-VÀNG ({vt}): thuộc tính bị khuyết ({ct}).",
        "thieu_mat_na": f"Nhìn vào KHUNG ĐỎ-VÀNG ({vt}): người này ghi belt=fastened nhưng KHÔNG có dải mặt nạ dây chéo nào vẽ trên ngực.",
        "mat_na_trung": f"Nhìn vào VÙNG TÔ VÀNG SÁNG trên dây an toàn ({vt}): 2 mặt nạ đang vẽ đè lên nhau ({ct}).",
        "mat_na_phu_tay": f"Nhìn vào VÒNG TRÒN VÀNG-ĐỎ quanh điểm cổ tay (PT 10/11): mặt nạ dây màu đỏ đang tô đè lên cổ tay nhìn thấy.",
        "pose_dao_lr": "Nhìn các VÒNG TRÒN VÀNG-ĐỎ ở vai (6,7) và hông (12,13): số lẻ (L) phải ở BÊN TRÁI ảnh, số chẵn (R) ở bên phải — hiện đang bị đảo ngược!",
        "pose_occ_out": "Nhìn vào điểm pose khoanh VÒNG TRÒN VÀNG-ĐỎ: điểm này đang bật đồng thời cả Occluded=1 và Outside=1.",
        "thieu_pose": f"Nhìn vào KHUNG ĐỎ-VÀNG ({vt}): người này KHÔNG có bất kỳ điểm pose 17 điểm nào.",
        "pose_thieu_scope": f"Nhìn vào KHUNG ĐỎ-VÀNG ({vt}): dưới 6 điểm Visible (vẫn còn đầu) nhưng chưa ghi scope=UNCERTAIN_SCOPE.",
        "belt_khong_can_cu": "Nhìn vào 2 VÒNG TRÒN VÀNG-ĐỎ ở vai (6,7): cả 2 vai đều bị che khuất (vòng rỗng/không thấy) nhưng vẫn đoán belt=fastened.",
        "seat_theo_hong": "Nhìn vào chấm vàng 'TRUNG DIEM HONG' giữa điểm 12–13: hông nằm ở vùng ghế khác với nhãn seat đang gán!",
        "ghe_tre_lech": "Nhìn vào KHUNG ĐỎ-VÀNG quanh ghế trẻ em và người ngồi trong đó: 2 box gán lệch tên ghế.",
        "ghe_tre_khong_tre": "Nhìn vào KHUNG ĐỎ-VÀNG quanh child_seat: kiểm tra bằng mắt xem ghế này thực sự TRỐNG (Hợp lệ) hay có trẻ mà quên vẽ box person (Lỗi thật).",
        "ear_vs_nhan": "Nhìn vùng tô ĐỎ trên biểu đồ EAR bên dưới và vùng MẮT khoanh vàng trên ảnh: nhãn ghi eye=open nhưng EAR tụt sâu dưới đường ngưỡng đứt nét.",
        "mar_vs_nhan": "Nhìn vùng tô ĐỎ trên biểu đồ MAR và vùng MIỆNG khoanh vàng: miệng mở rộng (MAR >= 0.55) >=10 frame nhưng không gán mouth=yawn.",
        "dao_trai_phai": "Nhìn 2 mắt khoanh vàng trên ảnh: điểm mắt trái ảnh (14–21, xanh) đang nằm bên phải mắt phải ảnh (22–29, đỏ).",
        "diem_ngoai_hop": "Nhìn điểm gắn nhãn 'LOI PT ...' nằm hẳn bên ngoài khung chữ nhật xanh của mặt.",
        "occ_va_out": "Nhìn điểm gắn nhãn 'LOI PT ...': đang bật cùng lúc Occluded=1 và Outside=1.",
        "trung_point_id": "Nhìn điểm gắn nhãn 'LOI PT ...': cùng 1 số point_id xuất hiện 2 lần trong frame.",
    }
    return hints.get(qt, f"Kiểm tra đối tượng {dt} tại vị trí {vt or '(cấp clip)'}: {ct}")


def build_inspector_html(queue_rows, summary_stats, out_path):
    """Tạo giao diện Cabin QC Inspector tĩnh (Light Mode, Fluid Layout, in đậm rõ điểm lỗi)."""
    data_json = json.dumps(queue_rows, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Cabin QC Inspector — CAB-B01 (Day 23)</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #cbd5e1;
      --text: #0f172a;
      --muted: #475569;
      --primary: #1d4ed8;
      --danger: #b91c1c;
      --danger-bg: #fee2e2;
      --warn: #92400e;
      --warn-bg: #fef3c7;
      --ok: #15803d;
      --ok-bg: #dcfce7;
      --low: #334155;
      --low-bg: #e2e8f0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.5;
    }}
    header {{
      background: var(--surface); border-bottom: 2px solid var(--border);
      padding: 14px 28px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    }}
    header h1 {{ margin: 0; font-size: 22px; font-weight: 800; letter-spacing: -0.02em; }}
    header p {{ margin: 2px 0 0; color: var(--muted); font-size: 13px; }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
    select, input, button {{
      height: 40px; padding: 0 12px; border: 1px solid var(--border); border-radius: 8px;
      background: var(--surface); color: var(--text); font-size: 14px;
    }}
    button {{ cursor: pointer; font-weight: 700; }}
    button.primary {{ background: var(--primary); color: #fff; border-color: var(--primary); }}
    button.btn-true {{ background: #dc2626; color: #fff; border-color: #b91c1c; }}
    button.btn-valid {{ background: #16a34a; color: #fff; border-color: #15803d; }}
    button.btn-uncertain {{ background: #d97706; color: #fff; border-color: #b45309; }}
    main {{ width: 100%; padding: 18px 28px; }}
    .kpis {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px; margin-bottom: 16px;
    }}
    .kpi {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px;
    }}
    .kpi .label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; font-weight: 700; }}
    .kpi .val {{ font-size: 24px; font-weight: 800; margin-top: 2px; }}
    .layout {{
      display: grid; grid-template-columns: minmax(340px, 430px) minmax(0, 1fr); gap: 18px; align-items: start;
    }}
    @media (max-width: 1024px) {{ .layout {{ grid-template-columns: 1fr; }} }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden;
    }}
    .queue-list {{ max-height: 76vh; overflow-y: auto; }}
    .q-item {{
      padding: 12px 14px; border-bottom: 1px solid var(--border); cursor: pointer;
      display: flex; flex-direction: column; gap: 4px;
    }}
    .q-item:hover {{ background: #f1f5f9; }}
    .q-item.active {{ background: #eff6ff; border-left: 5px solid var(--primary); }}
    .q-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .badge {{
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 800;
    }}
    .b-cao {{ background: #dc2626; color: #fff; }}
    .b-tb {{ background: #f59e0b; color: #fff; }}
    .b-thap {{ background: var(--low-bg); color: var(--low); }}
    .detail {{ padding: 20px; }}
    .detail h2 {{ margin: 0 0 8px; font-size: 21px; font-weight: 800; }}
    .hint-box {{
      background: #fef2f2; border: 2px solid #dc2626; border-left: 8px solid #dc2626;
      border-radius: 8px; padding: 14px 16px; margin: 12px 0; font-size: 15px; color: #7f1d1d;
    }}
    .hint-box strong {{ color: #991b1b; font-size: 16px; }}
    .meta-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 10px; margin: 12px 0; padding: 12px; background: var(--bg); border-radius: 8px; border: 1px solid var(--border);
    }}
    .evidence-box {{ margin: 14px 0; text-align: center; background: #0f172a; border-radius: 8px; padding: 8px; }}
    .evidence-box img {{ width: 100%; max-height: 620px; object-fit: contain; border-radius: 4px; display: block; margin: 0 auto; }}
    .tbl-wrap {{ margin: 14px 0; overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; }}
    .tbl-title {{ background: #1e293b; color: #fff; padding: 8px 12px; font-weight: 700; font-size: 13px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; background: #fff; }}
    th, td {{ padding: 8px 10px; border: 1px solid #e2e8f0; text-align: left; white-space: nowrap; }}
    th {{ background: #f1f5f9; font-weight: 700; }}
    td.err-cell {{ background: #fee2e2; color: #991b1b; font-weight: 800; border: 2px solid #dc2626; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; align-items: center; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Cabin QC Inspector — Lô CAB-B01</h1>
      <p>Ảnh và bảng đã KHOANH ĐỎ-VÀNG ĐẬM đúng vị trí lỗi · Bấm xác nhận xong bấm Xuất CSV</p>
    </div>
    <div class="toolbar">
      <select id="fPhan">
        <option value="">Tất cả phần</option>
        <option value="oms">OMS</option>
        <option value="dms">DMS</option>
        <option value="hoso">Hồ sơ</option>
      </select>
      <select id="fMuc">
        <option value="">Tất cả mức</option>
        <option value="cao">Cao</option>
        <option value="tb">Trung bình</option>
        <option value="thap">Thấp</option>
      </select>
      <input id="fSearch" placeholder="Lọc theo quy tắc / đối tượng..." />
      <button class="primary" onclick="exportCsv()">Xuất issue_list.csv đã xác nhận</button>
    </div>
  </header>
  <main>
    <div class="kpis">
      <div class="kpi"><div class="label">Tổng cờ CAB-B01</div><div class="val">{summary_stats['total']}</div></div>
      <div class="kpi"><div class="label">OMS mức cao (bắt buộc)</div><div class="val" style="color:#b91c1c;">{summary_stats['oms_cao']}</div></div>
      <div class="kpi"><div class="label">DMS / Hồ sơ</div><div class="val">{summary_stats['dms']} / {summary_stats['hoso']}</div></div>
      <div class="kpi"><div class="label">Đã xác nhận (Local)</div><div class="val" id="kReviewed" style="color:#15803d;">0</div></div>
    </div>
    <div class="layout">
      <div class="panel"><div class="queue-list" id="queueList"></div></div>
      <div class="panel"><div class="detail" id="detailPane">Chọn một cờ ở danh sách bên trái để xem bằng chứng và xác nhận.</div></div>
    </div>
  </main>
  <script>
    const ITEMS = {data_json};
    const KEY = "day23_cab_b01_decisions_v1";
    let decisions = JSON.parse(localStorage.getItem(KEY) || "{{}}");
    let currentIdx = 0;

    function filtered() {{
      const p = document.getElementById("fPhan").value;
      const m = document.getElementById("fMuc").value;
      const q = document.getElementById("fSearch").value.trim().toLowerCase();
      return ITEMS.filter(x => (!p || x.phan === p) && (!m || x.muc === m) && (!q || (x.quy_tac_script + " " + x.doi_tuong + " " + x.chi_tiet).toLowerCase().includes(q)));
    }}

    function saveDecision(id, val) {{
      decisions[id] = val;
      localStorage.setItem(KEY, JSON.stringify(decisions));
      const list = filtered();
      if (currentIdx + 1 < list.length) currentIdx += 1;
      render();
    }}

    function render() {{
      const list = filtered();
      document.getElementById("kReviewed").textContent = Object.keys(decisions).length + " / " + ITEMS.length;
      const qEl = document.getElementById("queueList");
      qEl.innerHTML = "";
      if (currentIdx >= list.length) currentIdx = 0;
      list.forEach((it, idx) => {{
        const div = document.createElement("div");
        div.className = "q-item" + (idx === currentIdx ? " active" : "");
        const dec = decisions[it.ma_issue] || "cho_xac_nhan";
        const decBadge = dec === "loi_that" ? "🔴 LỖI THẬT" : (dec === "hop_le" ? "🟢 HỢP LỆ" : (dec === "chua_du_can_cu" ? "🟡 CHƯA ĐỦ CĂN CỨ" : "⚪ Chờ xác nhận"));
        div.innerHTML = `
          <div class="q-top">
            <strong>${{it.ma_issue}} · ${{it.quy_tac_script}}</strong>
            <span class="badge b-${{it.muc}}">${{it.muc.toUpperCase()}}</span>
          </div>
          <div><strong>${{it.phan.toUpperCase()}}</strong> · ${{it.doi_tuong}} · <code>${{it.vi_tri || "(clip)"}}</code></div>
          <div style="font-size:12px;font-weight:700;">${{decBadge}}</div>
        `;
        div.onclick = () => {{ currentIdx = idx; render(); }};
        qEl.appendChild(div);
      }});
      const it = list[currentIdx];
      const dEl = document.getElementById("detailPane");
      if (!it) {{ dEl.innerHTML = "Không có cờ khớp bộ lọc."; return; }}
      const dec = decisions[it.ma_issue] || "cho_xac_nhan";
      const imgHtml = it.evidence_img
        ? `<div class="evidence-box"><img src="../${{it.evidence_img}}?v=2" alt="${{it.ma_issue}}" /></div>`
        : (it.hoso_table_html || `<div style="padding:14px;background:#f1f5f9;border-radius:8px;margin:14px 0;"><strong>Bằng chứng hồ sơ:</strong><br/><code>${{it.anh_cat_hoac_toa_do}}</code></div>`);
      const chartHtml = it.chart_img
        ? `<div class="evidence-box"><img src="../${{it.chart_img}}?v=2" alt="EAR chart" /></div>` : "";
      dEl.innerHTML = `
        <div class="q-top">
          <h2>${{it.ma_issue}} — ${{it.quy_tac_script}}</h2>
          <span class="badge b-${{it.muc}}">MỨC: ${{it.muc.toUpperCase()}}</span>
        </div>
        <div class="hint-box">
          <strong>NHÌN VÀO ĐÂU ĐỂ KIỂM:</strong><br/>
          ${{it.look_hint}}
        </div>
        <div class="actions" style="margin-top:0;margin-bottom:12px;">
          <button class="btn-true" onclick="saveDecision('${{it.ma_issue}}','loi_that')">✓ Xác nhận: LỖI THẬT</button>
          <button class="btn-valid" onclick="saveDecision('${{it.ma_issue}}','hop_le')">✓ Xác nhận: HỢP LỆ</button>
          <button class="btn-uncertain" onclick="saveDecision('${{it.ma_issue}}','chua_du_can_cu')">? Chưa đủ căn cứ</button>
          <span style="margin-left:auto;font-weight:700;">Trạng thái: <code>${{dec}}</code></span>
        </div>
        ${{imgHtml}}
        ${{chartHtml}}
        <div class="meta-grid">
          <div><strong>Phần:</strong> ${{it.phan}}</div>
          <div><strong>Đối tượng:</strong> ${{it.doi_tuong}}</div>
          <div><strong>Vị trí:</strong> <code>${{it.vi_tri || "(cấp clip)"}}</code></div>
          <div><strong>Guideline:</strong> ${{it.bai_phien_ban_dieu_khoan}}</div>
          <div><strong>Chi tiết script:</strong> ${{it.chi_tiet}}</div>
          <div><strong>Hành động gợi ý:</strong> ${{it.viec_can_lam}}</div>
        </div>
      `;
    }}

    function exportCsv() {{
      const cols = ["ma_issue","phan","doi_tuong","vi_tri","anh_cat_hoac_toa_do","bai_phien_ban_dieu_khoan","quyet_dinh","viec_can_lam","nguoi_xu_ly","quy_tac_script","ghi_chu"];
      const lines = [cols.join(",")];
      ITEMS.forEach(it => {{
        const row = {{...it, quyet_dinh: decisions[it.ma_issue] || it.quyet_dinh}};
        lines.push(cols.map(c => '"' + String(row[c] || "").replace(/"/g, '""') + '"').join(","));
      }});
      const blob = new Blob([lines.join("\\n")], {{type: "text/csv;charset=utf-8;"}});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "issue_list_reviewed.csv";
      a.click();
    }}

    ["fPhan","fMuc","fSearch"].forEach(id => document.getElementById(id).addEventListener("input", render));
    render();
  </script>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    lo_dir = ROOT / "lo" / "CAB-B01"
    report_path = ROOT / "ket-qua" / "report_CAB-B01.csv"
    issue_dir = ROOT / "ket-qua" / "issue"
    issue_dir.mkdir(parents=True, exist_ok=True)
    # Xoá ảnh cũ để tránh dư file thừa
    for old_png in issue_dir.glob("*.png"):
        old_png.unlink()
    (ROOT / "local").mkdir(parents=True, exist_ok=True)

    L = kc.nap_lo(str(lo_dir))
    with open(report_path, encoding="utf-8", newline="") as f:
        flags = list(csv.DictReader(f))

    # 1. Sinh biểu đồ EAR/MAR cho cả 8 clip DMS
    flags_by_clip = defaultdict(list)
    for fl in flags:
        if fl["phan"] == "dms":
            flags_by_clip[fl["doi_tuong"]].append(fl)
    for clip in sorted(L["frames"]):
        chart_path = issue_dir / f"ear_{clip}.png"
        render_ear_mar_chart(L, clip, flags_by_clip[clip], str(chart_path))

    # 2. Sắp xếp hàng đợi review theo ưu tiên
    prio_phan = {"oms": 0, "hoso": 1, "dms": 2}
    prio_muc = {"cao": 0, "tb": 1, "thap": 2}
    ordered = sorted(flags, key=lambda r: (prio_muc.get(r["muc"], 9), prio_phan.get(r["phan"], 9), r["quy_tac"], r["doi_tuong"], r["vi_tri"]))

    queue_rows = []
    for idx, fl in enumerate(ordered, 1):
        ma = f"I-{idx:03d}"
        phan, dt, vt, qt, muc = fl["phan"], fl["doi_tuong"], fl["vi_tri"], fl["quy_tac"], fl["muc"]
        clause, action, owner = RULE_GUIDELINE.get(qt, (fl["bai"], "kiểm tra thủ công theo guideline", "QA"))

        evidence_rel = ""
        chart_rel = ""
        hoso_tbl = ""
        if phan == "oms":
            safe_vt = vt.replace("=", "_").replace(";", "_")
            fname = f"oms_img{dt}_{qt}_{safe_vt}.png"
            out_img = issue_dir / fname
            render_oms_evidence(str(lo_dir), L, dt, fl, str(out_img))
            evidence_rel = f"ket-qua/issue/{fname}"
            ev_cell = evidence_rel
        elif phan == "dms":
            chart_rel = f"ket-qua/issue/ear_{dt}.png"
            if vt:
                parts = vt.split("-")
                mid = (int(parts[0]) + int(parts[-1])) // 2
                fname = f"dms_{dt}_f{mid}_{qt}.png"
                out_img = issue_dir / fname
                render_dms_frame_evidence(str(lo_dir), L, dt, mid, fl, str(out_img))
                evidence_rel = f"ket-qua/issue/{fname}"
                ev_cell = evidence_rel
            else:
                evidence_rel = chart_rel
                ev_cell = chart_rel
        else:
            ev_cell = _hoso_evidence_text(fl)
            hoso_tbl = _build_hoso_table_html(L, fl)

        queue_rows.append({
            "ma_issue": ma,
            "phan": phan,
            "doi_tuong": dt,
            "vi_tri": vt,
            "anh_cat_hoac_toa_do": ev_cell,
            "bai_phien_ban_dieu_khoan": clause,
            "quyet_dinh": "cho_xac_nhan",
            "viec_can_lam": action,
            "nguoi_xu_ly": owner,
            "quy_tac_script": qt,
            "ghi_chu": f"[Chờ người kiểm xác nhận] {fl['chi_tiet']}",
            "muc": muc,
            "chi_tiet": fl["chi_tiet"],
            "evidence_img": evidence_rel,
            "chart_img": chart_rel if phan == "dms" and chart_rel != evidence_rel else "",
            "look_hint": _look_hint(fl),
            "hoso_table_html": hoso_tbl,
        })

    # 3. Lưu toàn bộ 70 cờ vào local/review_queue.csv
    q_cols = ["ma_issue", "phan", "muc", "doi_tuong", "vi_tri", "quy_tac_script",
              "anh_cat_hoac_toa_do", "bai_phien_ban_dieu_khoan", "quyet_dinh",
              "viec_can_lam", "nguoi_xu_ly", "ghi_chu"]
    with open(ROOT / "local" / "review_queue.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=q_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(queue_rows)

    # 4. Chọn bộ đại diện cho ket-qua/issue_list.csv
    selected = []
    seen_hoso_rule_reason = set()
    for row in queue_rows:
        if row["phan"] == "oms" and row["muc"] == "cao":
            selected.append(row)
        elif row["phan"] == "dms" and row["muc"] == "cao":
            selected.append(row)
        elif row["phan"] == "hoso":
            key = (row["quy_tac_script"], row["chi_tiet"].split("(")[0])
            if key not in seen_hoso_rule_reason:
                seen_hoso_rule_reason.add(key)
                selected.append(row)
        elif row["phan"] == "oms" and row["quy_tac_script"] in ("pose_thieu_scope", "belt_khong_can_cu", "ghe_tre_lech", "seat_theo_hong", "ghe_tre_khong_tre"):
            cnt_qt = sum(1 for x in selected if x["quy_tac_script"] == row["quy_tac_script"])
            if cnt_qt < (2 if row["quy_tac_script"] == "ghe_tre_khong_tre" else 1):
                selected.append(row)
        elif row["phan"] == "dms" and row["muc"] in ("tb", "thap"):
            cnt_qt = sum(1 for x in selected if x["quy_tac_script"] == row["quy_tac_script"])
            if cnt_qt < 1:
                selected.append(row)

    issue_cols = ["ma_issue", "phan", "doi_tuong", "vi_tri", "anh_cat_hoac_toa_do",
                  "bai_phien_ban_dieu_khoan", "quyet_dinh", "viec_can_lam",
                  "nguoi_xu_ly", "quy_tac_script", "ghi_chu"]
    out_issues = []
    for i, row in enumerate(selected, 1):
        r2 = dict(row)
        r2["ma_issue"] = f"I-{i:03d}"
        out_issues.append(r2)

    with open(ROOT / "ket-qua" / "issue_list.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=issue_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_issues)

    stats = {
        "total": len(flags),
        "oms_cao": sum(1 for r in flags if r["phan"] == "oms" and r["muc"] == "cao"),
        "dms": sum(1 for r in flags if r["phan"] == "dms"),
        "hoso": sum(1 for r in flags if r["phan"] == "hoso"),
    }
    build_inspector_html(queue_rows, stats, ROOT / "local" / "review_index.html")

    n_png = len(list(issue_dir.glob("*.png")))
    print(f"Đã tạo {n_png} ảnh/biểu đồ KHOANH ĐỎ-VÀNG ĐẬM trong ket-qua/issue/")
    print(f"Đã cập nhật ket-qua/issue_list.csv ({len(out_issues)} dòng) và local/review_index.html")


if __name__ == "__main__":
    main()
