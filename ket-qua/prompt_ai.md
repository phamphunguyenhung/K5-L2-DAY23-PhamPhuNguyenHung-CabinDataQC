---
status: ACTIVE_SSOT
ttl: permanent
owner: human
created: 2026-12-09
expires: never
---
# Nhờ trợ lý AI viết quy tắc kiểm — EAR thích ứng theo từng clip (Day 23 · chặng 4)

> Quy tắc chọn triển khai: **`todo4_dms_ear` (`ear_vs_nhan`)** — đối chiếu chỉ số mở mắt EAR với nhãn `eye=open` bằng ngưỡng thích ứng theo từng clip và từng mắt.
> **Cam kết bảo mật:** Không dán ảnh mặt hay video vào trợ lý AI; chỉ cung cấp schema bảng CSV và toạ độ giả danh hoá.

---

## Phần 1 · Prompt 4 phần đã sử dụng

1. **Dữ liệu vào**:
   - `dms/frames.csv` (30 fps): các cột `clip, frame, face_x1, face_y1, face_x2, face_y2, eye, mouth, head, gaze, can_review`.
   - `dms/face_points.csv`: các cột `clip, frame, group, skeleton, point_id, x, y, occluded, outside`.
   - Dữ liệu đã nạp sẵn trong dict `L` (`L["frames"][clip]`, `L["diem"][(clip, frame)]`), cùng tiện ích `ear_mat(diem, mat)` và `diem_dung_duoc(L, clip, frame)` (chỉ giữ điểm có `x != ""` và `outside == "0"`).
2. **Quy tắc (chép từ guideline Day 21 & Day 23)**:
   - Mapping 6/8 điểm mắt theo `EAR_DIEM` trong `src/cabin_chuan.py`:
     - `mattrai` (14–21): khoé `(14, 18)`, hai cặp đứng `(15, 21)` và `(17, 19)`.
     - `matphai` (22–29): khoé `(22, 26)`, hai cặp đứng `(23, 29)` và `(25, 27)`.
   - Tính riêng từng clip và từng mắt: mức mở mắt chuẩn = `median(EAR)` trên toàn bộ frame có `eye == "open"` và đủ 6 điểm hợp lệ của chính clip đó.
   - Ngưỡng cảnh báo riêng từng mắt: `threshold = 0.45 * median_open_EAR` (tuyệt đối không dùng ngưỡng cứng `0.2` chung cho mọi tài xế).
   - Gắn cờ các đoạn liên tục **>= 5 frame** mà `eye == "open"` nhưng `EAR < threshold`. Nếu thiếu điểm hoặc mẫu số = 0 thì bỏ qua frame đó (không thay bằng 0).
3. **Kết quả ra**:
   - Gọi `flag("dms", clip, f"{start}-{end}", "ear_vs_nhan", "cao", "DMS×Bài 3", chi_tiet)` để ghi vào `ket-qua/report_CAB-B01.csv` đúng 7 cột `phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet` (`start-end` tính cả hai đầu).
4. **Ràng buộc**:
   - Chỉ dùng thư viện chuẩn Python (`statistics`, `math`, `csv`) và hàm có sẵn trong `cabin_chuan.py`.
   - Không đọc ảnh/video; code ngắn gọn, dễ giải thích; gộp khoảng chồng nhau giữa 2 mắt trên cùng clip để tránh tạo cờ trùng.

---

## Phần 2 · Logic/Code được tạo và điểm đã chỉnh sửa

Code triển khai nằm tại hàm `todo4_dms_ear(L)` trong [src/kiem_cabin.py](file:///D:/06-Learning/AIA-VINGROUP/learning/day23/src/kiem_cabin.py).

**Các điểm đã rà soát và chỉnh sửa sau khi AI sinh code ban đầu:**
1. **Chống tạo cờ trùng giữa 2 mắt:** Bản nháp ban đầu lặp độc lập 2 mắt và gọi `flag()` 2 lần cho cùng đoạn frame khi cả hai mắt đều nhắm. Đã sửa bằng bước gộp các đoạn chồng/kề nhau giữa `mattrai` và `matphai` (vẫn giữ nguyên khả năng bắt lỗi 1 mắt bị loá kính).
2. **Bảo vệ trường hợp thiếu dữ liệu hiệu chuẩn:** Thêm kiểm tra `if not open_ears: continue` để không bị lỗi `StatisticsError` nếu clip không có frame `eye=open` hợp lệ.
3. **Chống thay điểm thiếu bằng 0:** Dùng `ear_mat()` trả `None` khi thiếu bất kỳ điểm nào trong 6 điểm mắt hoặc `ngang == 0`, bỏ qua frame đó thay vì gán `0.0`.

---

## Phần 3 · Kết quả thực nghiệm trên 10 ca thử (5 sai cố ý + 5 đúng)

Bộ test thực thi tự động tại [tests/test_prompt_ai_10cases.py](file:///D:/06-Learning/AIA-VINGROUP/learning/day23/tests/test_prompt_ai_10cases.py) (`.\.venv\Scripts\python.exe -m pytest tests/test_prompt_ai_10cases.py -v`).

### Bộ 5 ca SAI cố ý (kỳ vọng: đủ 5/5 ca đều phát sinh đúng cờ)

| # | Tên ca thử | Mô tả dữ liệu đầu vào | Kỳ vọng | Thực tế | Kết quả |
|---|---|---|---|---|---|
| W1 | `test_wrong_1_both_eyes_closed_5_frames_labeled_open` | Cả 2 mắt EAR=0.05 trong 5 frame `10-14` (median open=0.28, ngưỡng=0.126) nhưng `eye=open` | 1 cờ `10-14` | 1 cờ `10-14` | **PASS** |
| W2 | `test_wrong_2_single_left_eye_glare_drop_8_frames` | Chỉ `mattrai` sụt EAR=0.04 trong 8 frame `5-12` (mô phỏng loá kính 1 bên), `matphai` bình thường 0.30 | 1 cờ `5-12` | 1 cờ `5-12` | **PASS** |
| W3 | `test_wrong_3_single_right_eye_drop_6_frames` | Chỉ `matphai` sụt EAR=0.06 trong 6 frame `20-25` (median=0.26, ngưỡng=0.117) | 1 cờ `20-25` | 1 cờ `20-25` | **PASS** |
| W4 | `test_wrong_4_glasses_driver_low_baseline_still_catches_real_drop` | Tài xế đeo kính (median open=0.20, ngưỡng=0.090), sụt thật xuống 0.04 trong 7 frame `10-16` | 1 cờ `10-16` | 1 cờ `10-16` | **PASS** |
| W5 | `test_wrong_5_two_separate_segments_returns_two_flags` | Hai đoạn sụt tách biệt `2-6` (5f) và `18-23` (6f) trong cùng 1 clip | 2 cờ `2-6`, `18-23` | 2 cờ `2-6`, `18-23` | **PASS** |

### Bộ 5 ca ĐÚNG đối chứng (kỳ vọng: 0 cờ ở cả 5 ca)

| # | Tên ca thử | Mô tả dữ liệu đầu vào | Kỳ vọng | Thực tế | Kết quả |
|---|---|---|---|---|---|
| V1 | `test_valid_1_normal_open_eyes` | Mắt mở bình thường ổn định (EAR 0.27–0.28) suốt 30 frame | 0 cờ | 0 cờ | **PASS** |
| V2 | `test_valid_2_glasses_driver_consistently_low_ear_019` | Tài xế đeo kính có EAR mở thấp đều ~0.19 (< ngưỡng cứng 0.20, nhưng > ngưỡng thích ứng 0.0855) | 0 cờ | 0 cờ | **PASS** |
| V3 | `test_valid_3_short_blink_4_frames_below_min_5` | Chớp mắt nhanh 4 frame (`10-13`) dưới ngưỡng tối thiểu 5 frame | 0 cờ | 0 cờ | **PASS** |
| V4 | `test_valid_4_low_ear_correctly_labeled_closed` | EAR=0.05 trong 11 frame `10-20` nhưng đã gán đúng `eye=closed` | 0 cờ | 0 cờ | **PASS** |
| V5 | `test_valid_5_missing_landmarks_not_replaced_with_zero` | 7 frame `10-16` thiếu điểm mắt (`None`), không được thay bằng 0 | 0 cờ | 0 cờ | **PASS** |

**Tổng kết thực nghiệm:** 5/5 ca sai bắt đúng cờ, 5/5 ca đúng ra 0 cờ (**10/10 PASS**).

---

## Phần 4 · Giới hạn của quy tắc

1. **Không phân biệt được nguyên nhân gốc chỉ từ con số EAR:** Một cờ `ear_vs_nhan` có thể do *nhãn `eye=open` sai* (mắt nhắm thật) HOẶC do *điểm landmark Bài 3 bị lệch/loá kính* (mắt vẫn mở thật). Người kiểm bắt buộc mở video + biểu đồ EAR để quyết định sửa nhãn hay sửa điểm.
2. **Phụ thuộc vào tập frame `eye=open` để hiệu chuẩn:** Nếu một clip bị gán sai đa số frame `eye=open` (hoặc không có đủ frame `eye=open` hợp lệ), trung vị `median(EAR_open)` sẽ bị kéo thấp làm giảm độ nhạy phát hiện.
3. **Góc quay đầu lớn (`head=left/right/down`):** Khi tài xế quay đầu mạnh, tỷ lệ hình chiếu dọc/ngang của mắt thay đổi làm EAR giảm nhẹ dù mắt mở; cần kết hợp quan sát video trước khi kết luận.
