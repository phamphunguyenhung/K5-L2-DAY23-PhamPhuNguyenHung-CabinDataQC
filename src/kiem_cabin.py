# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: human
# @created: 2026-12-09
# @expires: never
"""kiem_cabin.py — script QC lô cabin, Day 23 · GĐ2.

Chạy:   python src/kiem_cabin.py lo/CAB-B01 --out ket-qua/report_CAB-B01.csv
Chấm thử trên lô luyện:  python src/kiem_cabin.py luyen/CAB-L01 --out r.csv
                         python src/cham_report.py r.csv luyen/dap_an_CAB-L01.csv

Mỗi dòng report là MỘT CÂU HỎI cho người kiểm, chưa phải kết luận (Day 21).
Cột report: phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet
  phan      : hoso | dms | oms
  doi_tuong : hoso -> tên file / consent_id / person_id / "ma_tran"
              dms  -> mã clip        oms -> image_id
  vi_tri    : dms  -> "start-end" (frame, tính cả hai đầu), để trống nếu cấp clip
              oms  -> "ann=<id>[;<id>...]"
              hoso -> tên cột liên quan: file | ghi_chu | consent_id | split; ô ma trận: "<phu_kien>|<light>"
  muc       : cao | tb | thap
"""
import argparse, csv, json, math, os, re, statistics
from collections import Counter, defaultdict

import numpy as np
from PIL import Image, ImageDraw

from cabin_chuan import (GIA_TRI, SU_KIEN, SO_FRAME_TOI_THIEU, SKELETON, EAR_DIEM, GHE,
                         THUOC_TINH_PERSON, CAP_POSE, MOC_DAU, NGUONG_POSE_VISIBLE,
                         doc_csv, ear_mat, kc, mar, runs, doc_coco)

FLAGS = []

def flag(phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet):
    FLAGS.append(dict(phan=phan, doi_tuong=str(doi_tuong), vi_tri=vi_tri, quy_tac=quy_tac,
                      muc=muc, bai=bai, chi_tiet=chi_tiet))

def gop_frame(frames, gap=1):
    """[3,4,5,9,10] -> [[3,5],[9,10]]: gộp frame liền nhau để báo theo đoạn."""
    out = []
    for f in sorted(set(frames)):
        if out and f - out[-1][1] <= gap:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out

def _is_pose_visible(pt_row):
    return (pt_row is not None
            and pt_row.get("x", "") != ""
            and pt_row.get("occluded") == "0"
            and pt_row.get("outside") == "0")

def _is_pose_usable(pt_row):
    return (pt_row is not None
            and pt_row.get("x", "") != ""
            and pt_row.get("outside") == "0")

# =====================================================================
# Nạp lô — giữ nguyên cấu trúc chuẩn
# =====================================================================
def nap_lo(lo):
    L = {}
    hd, dd, od = (os.path.join(lo, x) for x in ("hoso", "dms", "oms"))
    L["manifest"] = doc_csv(os.path.join(hd, "manifest.csv"))
    L["nguoi"] = {r["person_id"]: r for r in doc_csv(os.path.join(hd, "nguoi_tham_gia.csv"))}
    L["phieu"] = {r["consent_id"]: r for r in doc_csv(os.path.join(hd, "phieu_dong_y.csv"))}
    L["chia_tap"] = {r["file"]: r["split"] for r in doc_csv(os.path.join(hd, "chia_tap.csv"))}
    L["kich_ban"] = {r["scenario"]: r for r in doc_csv(os.path.join(hd, "kich_ban.csv"))}
    with open(os.path.join(hd, "muc_tieu.json"), encoding="utf-8") as f:
        L["muc_tieu"] = json.load(f)
    # DMS
    L["frames"] = defaultdict(list)                    # clip -> list dòng frames.csv (đã sắp theo frame)
    for r in doc_csv(os.path.join(dd, "frames.csv")):
        L["frames"][r["clip"]].append(r)
    for c in L["frames"]:
        L["frames"][c].sort(key=lambda r: int(r["frame"]))
    L["events"] = defaultdict(list)                    # clip -> list dòng events.csv
    for r in doc_csv(os.path.join(dd, "events.csv")):
        L["events"][r["clip"]].append(r)
    L["diem"] = defaultdict(list)                      # (clip, frame) -> list dòng face_points.csv
    with open(os.path.join(dd, "face_points.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            L["diem"][(r["clip"], int(r["frame"]))].append(r)
    # OMS
    L["coco"], L["ten_lop"] = doc_coco(os.path.join(od, "instances_default.json"))
    L["anh"] = defaultdict(list)                       # image_id -> list annotation
    for a in L["coco"]["annotations"]:
        L["anh"][a["image_id"]].append(a)
    L["pose"] = defaultdict(dict)                      # person_ann_id -> {point: dòng pose_points.csv}
    for r in doc_csv(os.path.join(od, "pose_points.csv")):
        L["pose"][int(r["person_ann_id"])][int(r["point"])] = r
    with open(os.path.join(od, "so_do_ghe.json"), encoding="utf-8") as f:
        L["vung_ghe"] = json.load(f)["vung"]
    return L

def diem_dung_duoc(L, clip, frame):
    """dict point_id -> (x, y) cho các điểm có toạ độ và không Outside."""
    return {int(p["point_id"]): (float(p["x"]), float(p["y"]))
            for p in L["diem"][(clip, frame)] if p["x"] != "" and p["outside"] == "0"}

# =====================================================================
# ĐÃ CÓ SẴN — bản cơ bản theo video (đã chống cờ nhầm "GPS tắt")
# =====================================================================
_RE_TEN_CO_BAN = re.compile(r"[A-Z][a-z]+_[A-Z][a-z]+")
_RE_GPS_CO_BAN = re.compile(r"(?:GPS|gps)[^0-9\-]{0,10}-?\d{1,2}\.\d{3,}\s*[,;\s]\s*-?\d{1,3}\.\d{3,}")

def hoso_danh_tinh_co_ban(L):
    """Bắt dạng Ho_Ten và toạ độ kèm chữ GPS (không cờ chữ 'GPS tắt' khi không có toạ độ)."""
    for r in L["manifest"]:
        for col in ("file", "ghi_chu"):
            txt = r.get(col, "")
            if not txt:
                continue
            if _RE_TEN_CO_BAN.search(txt):
                flag("hoso", r["file"], col, "danh_tinh_ten", "cao", "Ô 2",
                     f"nghi lộ tên dạng Ho_Ten ở cột {col}: {txt}")
            if _RE_GPS_CO_BAN.search(txt):
                flag("hoso", r["file"], col, "danh_tinh_gps", "cao", "Ô 2",
                     f"nghi lộ toạ độ GPS ở cột {col}: {txt}")

def hoso_thieu_phieu_co_ban(L):
    """Video: ai chưa có mã phiếu thì in THIEU PHIEU. (Đã thay bằng todo1_hoso_phieu trong main().)"""
    for r in L["manifest"]:
        if not r["consent_id"]:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "THIEU PHIEU")

def dms_bang_su_kien(L):
    """Video Day 21 · chặng 5: check_events.py (nhắm mắt <= 15 frame là quá ngắn)."""
    for clip in sorted(L["events"]):
        for e in L["events"][clip]:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if t < s:
                flag("dms", clip, f"{t}-{s}", "end_nho_hon_start", "cao", "DMS",
                     f"dòng {e['row']}: end ({t}) < start ({s})")
                continue
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                flag("dms", clip, f"{s}-{t}", "su_kien_qua_ngan", "cao", "DMS",
                     f"dòng {e['row']}: {ten} chỉ {t - s + 1} frame (< {SO_FRAME_TOI_THIEU.get(ten, 1)})")

def oms_bai1_co_ban(L):
    """Video Day 22 (kiem_oms.py) + Day 23 (chỉ đếm person, trừ 1 người lớn + 1 trẻ)."""
    ten = L["ten_lop"]
    for img in sorted(L["anh"]):
        anns = L["anh"][img]
        ghe = defaultdict(list)
        for a in anns:
            if ten[a["category_id"]] != "person":
                continue
            at = a.get("attributes", {})
            thieu = [k for k in ("seat", "age", "belt") if not at.get(k)]
            if thieu:
                flag("oms", img, f"ann={a['id']}", "thieu_thuoc_tinh", "cao", "Bài 1",
                     "THIEU " + ",".join(thieu))
            if at.get("age") == "child" and at.get("seat") == "S1":
                flag("oms", img, f"ann={a['id']}", "tre_ghe_lai", "cao", "Bài 1", "TRE O GHE LAI")
            if at.get("seat"):
                ghe[at["seat"]].append(a)
        for s in sorted(ghe):
            ps = ghe[s]
            tuoi = [p.get("attributes", {}).get("age") or "chua_gan" for p in ps]
            if len(ps) > 1 and not (len(ps) == 2 and {"adult", "child"} == set(tuoi)):
                flag("oms", img, "ann=" + ";".join(str(p["id"]) for p in ps),
                     "trung_ghe", "cao", "Bài 1", f"ghế {s}: {tuoi}")

# =====================================================================
# TODO — BẮT BUỘC (1 .. 7)
# =====================================================================
_O_TICK_PHIEU = ("muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi")

def todo1_hoso_phieu(L):
    """TODO-1 (Ô 2). Kiểm phiếu đồng ý cho dữ liệu source=real."""
    phieu_map = L["phieu"]
    for r in L["manifest"]:
        if r.get("source") != "real":
            continue
        cid = (r.get("consent_id") or "").strip()
        fname = r["file"]
        if not cid:
            flag("hoso", fname, "consent_id", "thieu_phieu", "cao", "Ô 2",
                 "clip/ảnh real thiếu consent_id")
            continue
        p = phieu_map.get(cid)
        if p is None:
            flag("hoso", fname, "consent_id", "phieu_khong_ton_tai", "cao", "Ô 2",
                 f"consent_id {cid} không tồn tại trong phieu_dong_y.csv")
            continue
        if p.get("person_id") != r.get("person_id"):
            flag("hoso", fname, "consent_id", "phieu_sai_nguoi", "cao", "Ô 2",
                 f"phiếu {cid} của {p.get('person_id')}, manifest ghi {r.get('person_id')}")
        ly_do = []
        if p.get("trang_thai") == "da_rut" or p.get("trang_thai") != "hieu_luc":
            ly_do.append(f"trang_thai={p.get('trang_thai')}")
        thieu_tick = [k for k in _O_TICK_PHIEU if str(p.get(k, "")).strip() != "1"]
        if thieu_tick:
            ly_do.append("thiếu tick: " + ",".join(thieu_tick))
        if p.get("nguoi_tick") != "nguoi_tham_gia":
            ly_do.append(f"nguoi_tick={p.get('nguoi_tick')}")
        if ly_do:
            flag("hoso", fname, "consent_id", "phieu_khong_hop_le", "cao", "Ô 2",
                 f"phiếu {cid} không hợp lệ ({'; '.join(ly_do)})")

def todo2_hoso_chia_tap_ma_tran(L):
    """TODO-2 (Ô 1, Ô 3). Kiểm synthetic trong test, rò rỉ người giữa train/test và ma trận phủ."""
    chia_tap = L["chia_tap"]
    nguoi = L["nguoi"]
    muc_tieu = L["muc_tieu"]

    splits_by_person = defaultdict(set)
    dem_ma_tran = Counter()
    seen_real_files = set()

    for r in L["manifest"]:
        fname = r["file"]
        src = r.get("source", "")
        pid = (r.get("person_id") or "").strip()
        sp = chia_tap.get(fname, "")
        if src in ("synth", "synthetic") and sp == "test":
            flag("hoso", fname, "split", "synth_trong_test", "cao", "Ô 3",
                 "dữ liệu synthetic nằm trong tập test")
        if pid and sp in ("train", "test"):
            splits_by_person[pid].add(sp)
        if src == "real" and fname not in seen_real_files:
            seen_real_files.add(fname)
            pk = nguoi.get(pid, {}).get("phu_kien", "")
            lt = r.get("light", "")
            if pk and lt:
                dem_ma_tran[(pk, lt)] += 1

    for pid in sorted(splits_by_person):
        if {"train", "test"}.issubset(splits_by_person[pid]):
            flag("hoso", pid, "split", "ro_ri_nguoi", "cao", "Ô 3",
                 f"person_id {pid} xuất hiện ở cả train và test")

    target = int(muc_tieu.get("muc_tieu_moi_o", 0))
    for pk in muc_tieu.get("hang", []):
        for lt in muc_tieu.get("cot", []):
            cnt = dem_ma_tran[(pk, lt)]
            if cnt < target:
                flag("hoso", "ma_tran", f"{pk}|{lt}", "o_thieu", "tb", "Ô 1",
                     f"ô {pk}×{lt}: {cnt} clip thật < mục tiêu {target}")

def todo3_dms_su_kien_vs_frame(L):
    """TODO-3 (DMS). Đối chiếu 2 chiều events.csv <-> frames.csv, enum ngoài GIA_TRI, sự kiện chồng nhau."""
    all_clips = sorted(set(L["frames"].keys()) | set(L["events"].keys()))
    for clip in all_clips:
        frs = L["frames"].get(clip, [])
        evs = L["events"].get(clip, [])
        frame_map = {int(r["frame"]): r for r in frs}

        # 1. Kiểm tra giá trị ngoài GIA_TRI
        for col, allowed in GIA_TRI.items():
            allowed_set = set(allowed)
            bad_frames = [int(r["frame"]) for r in frs if r.get(col) not in allowed_set]
            for a, b in gop_frame(bad_frames):
                vals = sorted({frame_map[f].get(col, "") for f in range(a, b + 1) if f in frame_map})
                flag("dms", clip, f"{a}-{b}", "gia_tri_khong_hop_le", "cao", "DMS",
                     f"cột {col} có giá trị ngoài GIA_TRI: {vals}")

        # Lọc sự kiện hợp lệ cho đối chiếu Event->Frame và chồng lấn; giữ cả khoảng đảo đã chuẩn hoá cho kiểm phủ Frame->Event
        valid_evs = []
        cover_by_type = defaultdict(list)
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if ten not in SU_KIEN:
                continue
            lo_f, hi_f = (s, t) if s <= t else (t, s)
            cover_by_type[ten].append((lo_f, hi_f))
            if t < s:
                continue
            valid_evs.append((s, t, ten, e.get("row", "")))

        # 2. Kiểm tra hai sự kiện cùng loại chồng nhau
        by_type = defaultdict(list)
        for s, t, ten, row_id in valid_evs:
            by_type[ten].append((s, t, row_id))
        for ten in sorted(by_type):
            ev_list = sorted(by_type[ten])
            for i in range(1, len(ev_list)):
                ps, pt, prow = ev_list[i - 1]
                cs, ct, crow = ev_list[i]
                if cs <= pt:
                    ov_s, ov_e = cs, min(pt, ct)
                    flag("dms", clip, f"{ov_s}-{ov_e}", "chong_lan", "cao", "DMS",
                         f"hai sự kiện {ten} (dòng {prow} [{ps}-{pt}] và dòng {crow} [{cs}-{ct}]) chồng nhau")

        # 3. Chiều Event -> Frame (bỏ qua sự kiện quá ngắn đã được dms_bang_su_kien bắt)
        for s, t, ten, row_id in valid_evs:
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                continue
            ev_frs = [frame_map[f] for f in range(s, t + 1) if f in frame_map]
            if not ev_frs:
                continue
            n = len(ev_frs)
            if ten == "eyes_closed":
                n_open = sum(1 for r in ev_frs if r.get("eye") == "open")
                if n_open > 0:
                    flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "cao", "DMS",
                         f"dòng {row_id}: eyes_closed có {n_open}/{n} frame eye=open")
            elif ten == "yawn":
                n_yawn = sum(1 for r in ev_frs if r.get("mouth") == "yawn")
                if n_yawn < 0.5 * n:
                    flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "cao", "DMS",
                         f"dòng {row_id}: yawn chỉ có {n_yawn}/{n} frame mouth=yawn (<50%)")
            elif ten == "phone":
                n_phone = sum(1 for r in ev_frs if r.get("gaze") == "phone")
                if n_phone < 0.5 * n:
                    flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "cao", "DMS",
                         f"dòng {row_id}: phone chỉ có {n_phone}/{n} frame gaze=phone (<50%)")

        # 4. Chiều Frame -> Event (không nối qua frame thiếu)
        if not frame_map:
            continue
        min_f, max_f = min(frame_map), max(frame_map)
        span = max_f - min_f + 1
        rules_f2e = (
            ("eye", "closed", "eyes_closed", SO_FRAME_TOI_THIEU["eyes_closed"]),
            ("mouth", "yawn", "yawn", SO_FRAME_TOI_THIEU["yawn"]),
            ("gaze", "phone", "phone", SO_FRAME_TOI_THIEU["phone"]),
        )
        for col, val, ev_type, min_len in rules_f2e:
            mask = [(min_f + idx in frame_map and frame_map[min_f + idx].get(col) == val)
                    for idx in range(span)]
            ev_intervals = cover_by_type.get(ev_type, [])
            for rs_idx, re_idx in runs(mask):
                length = re_idx - rs_idx + 1
                if length < min_len:
                    continue
                rs, re_ = min_f + rs_idx, min_f + re_idx
                covered = sum(1 for f in range(rs, re_ + 1)
                              if any(es <= f <= et for es, et in ev_intervals))
                if covered < 0.5 * length:
                    flag("dms", clip, f"{rs}-{re_}", "frame_thieu_su_kien", "cao", "DMS",
                         f"đoạn {col}={val} ({length} frame) chỉ được sự kiện {ev_type} phủ {covered}/{length} (<50%)")

def todo4_dms_ear(L):
    """TODO-4 (DMS × Bài 3). EAR thích ứng theo từng clip và từng mắt (ngưỡng = 0.45 × median open)."""
    for clip in sorted(L["frames"]):
        frs = L["frames"][clip]
        diem_by_f = {int(r["frame"]): diem_dung_duoc(L, clip, int(r["frame"])) for r in frs}

        eye_bad_frames = {}
        eye_info = {}
        for mat in ("mattrai", "matphai"):
            ears = {}
            open_ears = []
            for r in frs:
                f = int(r["frame"])
                v = ear_mat(diem_by_f[f], mat)
                if v is not None:
                    ears[f] = v
                    if r.get("eye") == "open":
                        open_ears.append(v)
            if not open_ears:
                continue
            med = statistics.median(open_ears)
            thresh = 0.45 * med
            eye_info[mat] = (med, thresh)
            bad = [int(r["frame"]) for r in frs
                   if r.get("eye") == "open" and int(r["frame"]) in ears and ears[int(r["frame"])] < thresh]
            segs = [seg for seg in gop_frame(bad, gap=1) if seg[1] - seg[0] + 1 >= 5]
            eye_bad_frames[mat] = segs

        # Gộp các đoạn chồng nhau giữa 2 mắt để không tạo cờ trùng
        raw_segs = []
        for mat, segs in eye_bad_frames.items():
            for a, b in segs:
                raw_segs.append((a, b, mat))
        raw_segs.sort()
        merged = []
        for a, b, mat in raw_segs:
            if merged and a <= merged[-1][1] + 1:
                pa, pb, pmats = merged[-1]
                merged[-1] = (pa, max(pb, b), pmats | {mat})
            else:
                merged.append((a, b, {mat}))
        for a, b, mats in merged:
            desc = ", ".join(f"{m} (med={eye_info[m][0]:.3f}, thr={eye_info[m][1]:.3f})" for m in sorted(mats))
            flag("dms", clip, f"{a}-{b}", "ear_vs_nhan", "cao", "DMS×Bài 3",
                 f"eye=open nhưng EAR < 45% mức mở ({b - a + 1} frame): {desc}")

def todo5_bai3_cau_truc(L):
    """TODO-5 (Bài 3, Facial Landmark 50). Trùng Point ID, thiếu skeleton, Occ+Out, đảo trái/phải."""
    by_clip_frames = defaultdict(list)
    for (clip, frame) in sorted(L["diem"].keys()):
        by_clip_frames[clip].append(frame)

    for clip in sorted(by_clip_frames):
        trung_f = []
        thieu_sk_f = defaultdict(list)
        occ_out_f = []
        dao_lr_f = []

        for frame in by_clip_frames[clip]:
            rows = L["diem"][(clip, frame)]
            by_group = defaultdict(list)
            for p in rows:
                by_group[p.get("group", "")].append(p)

            for grp, grp_rows in by_group.items():
                pids = [int(p["point_id"]) for p in grp_rows]
                if len(pids) != len(set(pids)):
                    trung_f.append(frame)

                present_pids = set(pids)
                present_sks = {p.get("skeleton", "") for p in grp_rows}
                for sk, sk_pids in SKELETON.items():
                    if sk not in present_sks and not (present_pids & set(sk_pids)):
                        thieu_sk_f[sk].append(frame)

                if any(p.get("occluded") == "1" and p.get("outside") == "1" for p in grp_rows):
                    occ_out_f.append(frame)

                xs = {int(p["point_id"]): float(p["x"])
                      for p in grp_rows if p.get("x", "") != "" and p.get("outside") == "0"}
                swapped = False
                for left_sk, right_sk in (("mattrai", "matphai"), ("longmaytrai", "longmayphai")):
                    lx = [xs[i] for i in SKELETON[left_sk] if i in xs]
                    rx = [xs[i] for i in SKELETON[right_sk] if i in xs]
                    if lx and rx and (sum(lx) / len(lx) > sum(rx) / len(rx)):
                        swapped = True
                        break
                if swapped:
                    dao_lr_f.append(frame)

        for a, b in gop_frame(trung_f):
            flag("dms", clip, f"{a}-{b}", "trung_point_id", "cao", "Bài 3",
                 f"trùng point_id trong group ({b - a + 1} frame)")
        for sk in sorted(thieu_sk_f):
            for a, b in gop_frame(thieu_sk_f[sk]):
                flag("dms", clip, f"{a}-{b}", "thieu_skeleton", "cao", "Bài 3",
                     f"thiếu hoàn toàn skeleton {sk} ({b - a + 1} frame)")
        for a, b in gop_frame(occ_out_f):
            flag("dms", clip, f"{a}-{b}", "occ_va_out", "cao", "Bài 3",
                 f"có điểm vừa occluded=1 vừa outside=1 ({b - a + 1} frame)")
        for a, b in gop_frame(dao_lr_f):
            flag("dms", clip, f"{a}-{b}", "dao_trai_phai", "cao", "Bài 3",
                 f"đảo trái/phải theo ảnh (mat/longmay trai > phai, {b - a + 1} frame)")

def _rasterize_segmentation(segmentation, width, height):
    """Chuyển COCO polygon segmentation thành mảng bool (height, width)."""
    if not segmentation or width <= 0 or height <= 0:
        return np.zeros((max(height, 1), max(width, 1)), dtype=bool)
    canvas = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(canvas)
    drawn = False
    for poly in segmentation:
        if not isinstance(poly, (list, tuple)) or len(poly) < 6:
            continue
        pts = [(float(poly[i]), float(poly[i + 1])) for i in range(0, len(poly) - 1, 2)]
        if len(pts) >= 3:
            draw.polygon(pts, fill=1)
            drawn = True
    if not drawn:
        return np.zeros((height, width), dtype=bool)
    return np.asarray(canvas, dtype=bool)

def todo6_bai2_mat_na(L):
    """TODO-6 (Bài 2, mặt nạ dây an toàn). Thiếu mask diagonal, phủ cổ tay Visible, hai mask trùng >30%."""
    ten = L["ten_lop"]
    img_sizes = {im["id"]: (int(im["width"]), int(im["height"])) for im in L["coco"]["images"]}
    mask_cache = {}

    def get_mask(ann, w, h):
        aid = ann["id"]
        if aid not in mask_cache:
            mask_cache[aid] = _rasterize_segmentation(ann.get("segmentation", []), w, h)
        return mask_cache[aid]

    for img_id in sorted(L["anh"]):
        anns = L["anh"][img_id]
        w, h = img_sizes.get(img_id, (1280, 800))
        persons = [a for a in anns if ten[a["category_id"]] == "person"]
        belts = [a for a in anns if ten[a["category_id"]] == "seatbelt"]
        diag_belts = [b for b in belts if b.get("attributes", {}).get("part") == "diagonal"]
        diag_by_seat = defaultdict(list)
        for b in diag_belts:
            diag_by_seat[b.get("attributes", {}).get("seat", "")].append(b)

        # A. Person belt=fastened thiếu mặt nạ diagonal
        for p in persons:
            at = p.get("attributes", {})
            if at.get("belt") != "fastened":
                continue
            seat = at.get("seat", "")
            if seat and diag_by_seat.get(seat):
                continue
            # Nếu hai vai 6 & 7 đều không Visible (ngực bị che hoàn toàn), đó là lỗi belt_khong_can_cu (đoán belt),
            # không cờ nhầm thành thiếu mask của dây nhìn thấy.
            pose = L["pose"].get(p["id"], {})
            if pose and (not _is_pose_visible(pose.get(6)) and not _is_pose_visible(pose.get(7))):
                continue
            # Nếu có mask diagonal nằm gọn trong bbox của person (do person bị gán nhầm seat theo đầu),
            # không cờ nhầm thành thiếu mask (sẽ do seat_theo_hong bắt).
            px, py, pw, ph = p["bbox"]
            has_overlapping_diag = False
            for b in diag_belts:
                bx, by, bw, bh = b["bbox"]
                cx, cy = bx + bw / 2.0, by + bh / 2.0
                if px <= cx <= px + pw and py <= cy <= py + ph:
                    has_overlapping_diag = True
                    break
            if has_overlapping_diag:
                continue
            flag("oms", img_id, f"ann={p['id']}", "thieu_mat_na", "cao", "Bài 2",
                 f"person #{p['id']} ghế {seat} belt=fastened nhưng không có mặt nạ diagonal")

        # B. Cổ tay Visible (pose 10, 11) nằm trong mặt nạ dây chéo
        for p in persons:
            seat = p.get("attributes", {}).get("seat", "")
            pose = L["pose"].get(p["id"], {})
            if not pose:
                continue
            cand_belts = diag_by_seat.get(seat, [])
            if not cand_belts:
                continue
            for b in cand_belts:
                m = get_mask(b, w, h)
                hit_wrists = []
                for wrist_id in (10, 11):
                    r = pose.get(wrist_id)
                    if not _is_pose_visible(r):
                        continue
                    wx, wy = int(round(float(r["x"]))), int(round(float(r["y"])))
                    if 0 <= wx < w and 0 <= wy < h and m[wy, wx]:
                        hit_wrists.append(wrist_id)
                if hit_wrists:
                    flag("oms", img_id, f"ann={b['id']};{p['id']}", "mat_na_phu_tay", "cao", "Bài 2",
                         f"mặt nạ #{b['id']} phủ cổ tay Visible {hit_wrists} của person #{p['id']}")

        # C. Hai mặt nạ dây an toàn trùng nhau > 30% diện tích mặt nạ nhỏ hơn
        for i in range(len(belts)):
            m1 = get_mask(belts[i], w, h)
            a1 = int(m1.sum())
            if a1 == 0:
                continue
            for j in range(i + 1, len(belts)):
                m2 = get_mask(belts[j], w, h)
                a2 = int(m2.sum())
                min_area = min(a1, a2)
                if min_area == 0:
                    continue
                inter = int(np.logical_and(m1, m2).sum())
                ratio = inter / min_area
                if ratio > 0.30:
                    flag("oms", img_id, f"ann={belts[i]['id']};{belts[j]['id']}",
                         "mat_na_trung", "cao", "Bài 2",
                         f"mặt nạ #{belts[i]['id']} và #{belts[j]['id']} chồng {ratio:.1%} (>30%)")

def todo7_bai4_pose(L):
    """TODO-7 (Bài 4, pose 17 điểm, L = trái ảnh = số lẻ)."""
    ten = L["ten_lop"]
    for img_id in sorted(L["anh"]):
        for a in L["anh"][img_id]:
            if ten[a["category_id"]] != "person":
                continue
            pid = a["id"]
            pose = L["pose"].get(pid, {})
            if not pose:
                flag("oms", img_id, f"ann={pid}", "thieu_pose", "cao", "Bài 4",
                     f"person #{pid} không có pose skeleton")
                continue

            # 1. Occluded + Outside đồng thời
            occ_out_pts = sorted(pt for pt, r in pose.items()
                                 if r.get("occluded") == "1" and r.get("outside") == "1")
            if occ_out_pts:
                flag("oms", img_id, f"ann={pid}", "pose_occ_out", "cao", "Bài 4",
                     f"điểm pose {occ_out_pts} vừa occluded=1 vừa outside=1")

            # 2. Dưới 6 điểm Visible mà scope != UNCERTAIN_SCOPE (khi còn mốc đầu 1–5)
            vis_pts = [pt for pt, r in pose.items() if _is_pose_visible(r)]
            has_head = any(pt in vis_pts for pt in MOC_DAU)
            scope = next((r.get("scope", "").strip() for r in pose.values() if r.get("scope", "").strip()), "")
            if len(vis_pts) < NGUONG_POSE_VISIBLE and has_head and scope != "UNCERTAIN_SCOPE":
                flag("oms", img_id, f"ann={pid}", "pose_thieu_scope", "tb", "Bài 4",
                     f"chỉ có {len(vis_pts)}/{NGUONG_POSE_VISIBLE} điểm Visible (còn mốc đầu) nhưng scope={scope!r}")

            # 3. Đảo trái/phải ở vai (6, 7) và hông (12, 13): L (số lẻ) phải bên trái ảnh -> x(L) < x(R)
            lr_errors = []
            for r_pt, l_pt, label in ((6, 7, "vai"), (12, 13, "hông")):
                rr, lr = pose.get(r_pt), pose.get(l_pt)
                if _is_pose_usable(rr) and _is_pose_usable(lr):
                    if float(lr["x"]) > float(rr["x"]):
                        lr_errors.append(f"{label} x({l_pt})={float(lr['x']):.1f} > x({r_pt})={float(rr['x']):.1f}")
            if lr_errors:
                flag("oms", img_id, f"ann={pid}", "pose_dao_lr", "cao", "Bài 4",
                     "đảo L/R theo ảnh: " + "; ".join(lr_errors))

# =====================================================================
# TUỲ CHỌN (+) — 4 NHÓM QUY TẮC NÂNG CAO
# =====================================================================
_HO_VN = r"(?:nguyen|tran|le|pham|hoang|huynh|phan|vu|vo|dang|bui|do|ho|ngo|duong|ly|truong|dinh|trinh|mai|dao|luu|ta|cao)"
_RE_TEN_NANG_CAO = re.compile(rf"(?<![a-z0-9]){_HO_VN}[._-][a-z]{{2,}}[._-][a-z]{{2,}}(?![a-z])")
_RE_GPS_KHONG_CHU = re.compile(r"(?<![\d.\-])(?:[1-2]?\d\.\d{4,})\s*[,;\s]\s*(?:10\d\.\d{4,}|1[1-7]\d\.\d{4,}|-?\d{1,3}\.\d{4,})")
_RE_BIEN_SO = re.compile(r"\b\d{2}[A-Z]\d?[-.\s]?\d{3}\.\d{2}\b|\b\d{2}[A-Z]\d?-\d{4,5}\b")

def tuychon_danh_tinh_nang_cao(L):
    """(+) Nhóm A: tên chữ thường dạng tran.thi.binh, toạ độ không có chữ GPS, biển số kiểu 30A-512.34."""
    for r in L["manifest"]:
        fname = r["file"]
        for col in ("file", "ghi_chu"):
            txt = r.get(col, "")
            if not txt:
                continue
            if not _RE_TEN_CO_BAN.search(txt) and _RE_TEN_NANG_CAO.search(txt):
                flag("hoso", fname, col, "danh_tinh_ten_nang_cao", "cao", "Ô 2+",
                     f"nghi lộ tên chữ thường ở cột {col}: {txt}")
            if not _RE_GPS_CO_BAN.search(txt) and _RE_GPS_KHONG_CHU.search(txt):
                flag("hoso", fname, col, "danh_tinh_gps_nang_cao", "cao", "Ô 2+",
                     f"nghi lộ toạ độ GPS (không có chữ GPS) ở cột {col}: {txt}")
            if _RE_BIEN_SO.search(txt):
                flag("hoso", fname, col, "danh_tinh_bien_so", "cao", "Ô 2+",
                     f"nghi lộ biển số xe ở cột {col}: {txt}")

def _parse_expected_events(spec):
    out = {}
    if not spec:
        return out
    for part in re.split(r"[,;]+", spec):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            k = k.strip()
            try:
                out[k] = int(v.strip())
            except ValueError:
                pass
    return out

def tuychon_dms_mar_kich_ban(L):
    """(+) Nhóm B: MAR cao >= 10 frame mà mouth != yawn; số sự kiện lệch kich_ban.csv."""
    # 1. MAR vs mouth
    MAR_THRESHOLD = 0.55
    for clip in sorted(L["frames"]):
        frs = L["frames"][clip]
        bad = []
        for r in frs:
            f = int(r["frame"])
            mouth = r.get("mouth", "")
            if mouth in ("yawn", "occluded"):
                continue
            m = mar(diem_dung_duoc(L, clip, f))
            if m is not None and m >= MAR_THRESHOLD:
                bad.append(f)
        for a, b in gop_frame(bad, gap=1):
            if b - a + 1 >= 10:
                flag("dms", clip, f"{a}-{b}", "mar_vs_nhan", "tb", "DMS+",
                     f"MAR >= {MAR_THRESHOLD} liên tục {b - a + 1} frame nhưng mouth != yawn")

    # 2. Lệch số sự kiện kỳ vọng theo kich_ban.csv
    scenario_by_clip = {}
    for r in L["manifest"]:
        fname = r["file"]
        if fname.endswith(".mp4"):
            scenario_by_clip[fname[:-4]] = r.get("scenario", "")

    for clip in sorted(L["frames"]):
        sc = scenario_by_clip.get(clip, "")
        kb = L["kich_ban"].get(sc)
        if not kb:
            continue
        expected = _parse_expected_events(kb.get("su_kien_ky_vong", ""))
        if not expected:
            continue
        actual = Counter(
            e["event"] for e in L["events"].get(clip, [])
            if abs(int(e["end"]) - int(e["start"])) + 1 >= SO_FRAME_TOI_THIEU.get(e["event"], 1)
        )
        diffs = []
        for ev_name, exp_cnt in sorted(expected.items()):
            act_cnt = actual.get(ev_name, 0)
            if act_cnt != exp_cnt:
                diffs.append(f"{ev_name}: thực tế {act_cnt} != kỳ vọng {exp_cnt}")
        if diffs:
            flag("dms", clip, "", "lech_kich_ban", "tb", "DMS+",
                 f"kịch bản {sc} lệch sự kiện ({'; '.join(diffs)})")

def tuychon_oms_nang_cao(L):
    """(+) Nhóm C: seat theo hông 12-13, belt không căn cứ, person trong child_seat lệch seat, child_seat không trẻ."""
    ten = L["ten_lop"]
    vung_ghe = L["vung_ghe"]

    for img_id in sorted(L["anh"]):
        anns = L["anh"][img_id]
        persons = [a for a in anns if ten[a["category_id"]] == "person"]
        child_seats = [a for a in anns if ten[a["category_id"]] == "child_seat"]

        for p in persons:
            pid = p["id"]
            at = p.get("attributes", {})
            seat = at.get("seat", "")
            pose = L["pose"].get(pid, {})

            # 1. seat_theo_hong: trung điểm hông 12-13
            r12, r13 = pose.get(12), pose.get(13)
            if _is_pose_usable(r12) and _is_pose_usable(r13):
                hx = (float(r12["x"]) + float(r13["x"])) / 2.0
                hy = (float(r12["y"]) + float(r13["y"])) / 2.0
                seat_hong = None
                for ghe_id, (x1, y1, x2, y2) in vung_ghe.items():
                    if x1 <= hx <= x2 and y1 <= hy <= y2:
                        seat_hong = ghe_id
                        break
                if seat_hong and seat and seat_hong != seat:
                    flag("oms", img_id, f"ann={pid}", "seat_theo_hong", "tb", "Bài 1+",
                         f"trung điểm hông ({hx:.0f},{hy:.0f}) ở {seat_hong} nhưng box gán seat={seat}")

            # 2. belt_khong_can_cu: belt=fastened nhưng hai vai 6, 7 không Visible
            if at.get("belt") == "fastened" and pose:
                if not _is_pose_visible(pose.get(6)) and not _is_pose_visible(pose.get(7)):
                    flag("oms", img_id, f"ann={pid}", "belt_khong_can_cu", "tb", "Bài 1+",
                         f"person #{pid} belt=fastened nhưng cả hai vai (6, 7) không Visible")

        # 3. ghe_tre_lech & 4. ghe_tre_khong_tre
        for cs in child_seats:
            cs_seat = cs.get("attributes", {}).get("seat", "")
            cx1, cy1, cw, ch = cs["bbox"]
            cx2, cy2 = cx1 + cw, cy1 + ch
            has_child = False
            for p in persons:
                pat = p.get("attributes", {})
                p_seat = pat.get("seat", "")
                px, py, pw, ph = p["bbox"]
                pcx, pcy = px + pw / 2.0, py + ph / 2.0
                inside_cs = (cx1 <= pcx <= cx2 and cy1 <= pcy <= cy2)
                if inside_cs and cs_seat and p_seat and p_seat != cs_seat:
                    flag("oms", img_id, f"ann={p['id']};{cs['id']}", "ghe_tre_lech", "tb", "Bài 1+",
                         f"person #{p['id']} (seat={p_seat}) nằm trong child_seat #{cs['id']} (seat={cs_seat})")
                if pat.get("age") == "child" and (p_seat == cs_seat or inside_cs):
                    has_child = True
            if not has_child:
                flag("oms", img_id, f"ann={cs['id']}", "ghe_tre_khong_tre", "thap", "Bài 1+",
                     f"child_seat #{cs['id']} ghế {cs_seat} không có nhãn person child (kiểm ảnh: trống hay thiếu nhãn trẻ)")

def tuychon_bai3_vi_tri(L):
    """(+) Nhóm D: điểm ngoài hộp mặt, skeleton nhảy >10% bề rộng mặt, thứ tự dọc mắt < mũi < miệng."""
    for clip in sorted(L["frames"]):
        frs = L["frames"][clip]
        ngoai_hop_f = []
        nhay_diem_f = []
        thu_tu_doc_f = []

        prev_f = None
        prev_centroids = {}
        prev_structural_bad = False

        for r in frs:
            f = int(r["frame"])
            x1, y1, x2, y2 = float(r["face_x1"]), float(r["face_y1"]), float(r["face_x2"]), float(r["face_y2"])
            fw = max(x2 - x1, 1.0)
            diem = diem_dung_duoc(L, clip, f)

            # 1. Điểm ngoài hộp mặt (dung sai 2px cho làm tròn biên)
            tol = 2.0
            out_pts = [pid for pid, (px, py) in diem.items()
                       if px < x1 - tol or px > x2 + tol or py < y1 - tol or py > y2 + tol]
            if out_pts:
                ngoai_hop_f.append(f)

            # Kiểm tra đảo trái/phải để không cờ nhầm bước chuyển trạng thái đảo thành nhảy điểm
            swapped = False
            for left_sk, right_sk in (("mattrai", "matphai"), ("longmaytrai", "longmayphai")):
                lx = [diem[i][0] for i in SKELETON[left_sk] if i in diem]
                rx = [diem[i][0] for i in SKELETON[right_sk] if i in diem]
                if lx and rx and (sum(lx) / len(lx) > sum(rx) / len(rx)):
                    swapped = True
                    break
            structural_bad = bool(out_pts) or swapped

            # 2. Nhảy điểm giữa 2 frame liên tiếp (> 10% bề rộng mặt)
            curr_centroids = {}
            for sk, sk_pids in SKELETON.items():
                pts = [diem[pid] for pid in sk_pids if pid in diem]
                if pts:
                    curr_centroids[sk] = (sum(p[0] for p in pts) / len(pts),
                                          sum(p[1] for p in pts) / len(pts))
            if prev_f is not None and f == prev_f + 1 and not structural_bad and not prev_structural_bad:
                for sk, c_curr in curr_centroids.items():
                    if sk in prev_centroids and kc(c_curr, prev_centroids[sk]) > 0.10 * fw:
                        nhay_diem_f.append(f)
                        break
            prev_f = f
            prev_centroids = curr_centroids
            prev_structural_bad = structural_bad

            # 3. Thứ tự dọc: y_mat < y_mui < y_mieng (mức thấp: mặt ngửa có thể hợp lệ)
            eye_ys = [diem[i][1] for i in (SKELETON["mattrai"] + SKELETON["matphai"]) if i in diem]
            nose_ys = [diem[i][1] for i in SKELETON["songmui"] if i in diem]
            mouth_ys = [diem[i][1] for i in (SKELETON["moingoai"] + SKELETON["moitrong"]) if i in diem]
            if eye_ys and nose_ys and mouth_ys:
                ymat = sum(eye_ys) / len(eye_ys)
                ymui = sum(nose_ys) / len(nose_ys)
                ymieng = sum(mouth_ys) / len(mouth_ys)
                if not (ymat < ymui < ymieng):
                    thu_tu_doc_f.append(f)

        for a, b in gop_frame(ngoai_hop_f):
            flag("dms", clip, f"{a}-{b}", "diem_ngoai_hop", "tb", "Bài 3+",
                 f"có điểm Facial Landmark nằm ngoài hộp mặt ({b - a + 1} frame)")
        for a, b in gop_frame(nhay_diem_f):
            flag("dms", clip, f"{a}-{b}", "nhay_diem", "tb", "Bài 3+",
                 f"skeleton dịch chuyển >10% bề rộng mặt giữa 2 frame liên tiếp ({b - a + 1} frame)")
        for a, b in gop_frame(thu_tu_doc_f):
            flag("dms", clip, f"{a}-{b}", "thu_tu_doc", "thap", "Bài 3+",
                 f"thứ tự dọc mắt < mũi < miệng không thỏa (kiểm ảnh: mặt ngửa hay lỗi điểm, {b - a + 1} frame)")

# =====================================================================
# Pipeline chính
# =====================================================================
PIPELINE = (
    hoso_danh_tinh_co_ban,
    dms_bang_su_kien,
    oms_bai1_co_ban,
    todo1_hoso_phieu,
    todo2_hoso_chia_tap_ma_tran,
    todo3_dms_su_kien_vs_frame,
    todo4_dms_ear,
    todo5_bai3_cau_truc,
    todo6_bai2_mat_na,
    todo7_bai4_pose,
    tuychon_danh_tinh_nang_cao,
    tuychon_dms_mar_kich_ban,
    tuychon_oms_nang_cao,
    tuychon_bai3_vi_tri,
)

def chay_qc(lo):
    """Chạy toàn bộ pipeline QC trên thư mục lô, trả về list cờ mới (không giữ trạng thái cũ)."""
    FLAGS.clear()
    L = nap_lo(lo)
    for fn in PIPELINE:
        fn(L)
    return list(FLAGS)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lo")
    ap.add_argument("--out", default="report.csv")
    a = ap.parse_args()
    flags = chay_qc(a.lo)
    out_dir = os.path.dirname(os.path.abspath(a.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["phan", "doi_tuong", "vi_tri", "quy_tac", "muc", "bai", "chi_tiet"])
        w.writeheader()
        w.writerows(flags)
    c = Counter((x["phan"], x["quy_tac"]) for x in flags)
    print(f"{len(flags)} cờ -> {a.out}")
    for (p, q), n in sorted(c.items()):
        print(f"  {p:5s} {q:22s} {n}")

if __name__ == "__main__":
    main()
