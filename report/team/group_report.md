---
status: ACTIVE_SSOT
ttl: permanent
owner: human
created: 2026-12-09
expires: never
---
# Hồ sơ gói dữ liệu cabin GĐ2 — Ô 4: QC tự động (lô CAB-B01)

Người lập: Phạm Phú Nguyễn Hưng (2A202604062)   Ngày: 2026-12-09   Guideline: Day21-DMS Gán nhãn và kiểm tra · Day22-OMS và kiểm tra

---

## 1. Máy quét gì

### 1.1. Hiệu năng script trên lô luyện `luyen/CAB-L01` (Baseline → Sau cải tiến)

| Phiên bản | Tổng cờ | Precision bắt buộc | Recall bắt buộc | Điểm script bắt buộc | Recall nâng cao |
|---|---:|---:|---:|---:|---:|
| Baseline starter (`kiem_cabin.py` gốc) | 30 | 26.7% | 30.8% (8/26) | 0/40 | 0.0% (0/5) |
| Phiên bản hoàn thiện (7 TODO + 4 nhóm nâng cao) | 45 | **100.0%** | **100.0%** (26/26) | **40/40** | **100.0%** (5/5) |

- Đã hoàn thiện đủ **7/7 TODO bắt buộc** và **4/4 nhóm nâng cao** trong `src/kiem_cabin.py`, bỏ lời gọi `hoso_thieu_phieu_co_ban` trong `main()` theo README, giữ nguyên dữ liệu đầu vào và `src/cham_report.py`.

### 1.2. Kết quả quét thực tế trên lô chấm `lo/CAB-B01` (`ket-qua/report_CAB-B01.csv`)

| Phần | Số mục quét | Số cờ | Cờ mức cao | Cờ mức tb | Cờ mức thap |
|---|---|---:|---:|---:|---:|
| Hồ sơ (manifest, phiếu, chia tập, ma trận) | 354 dòng manifest | 29 | 26 | 3 | 0 |
| DMS (frame, sự kiện, Bài 3) | 8 clip / 2,880 frame | 21 | 15 | 5 | 1 |
| OMS (Bài 1, 2, 4) | 40 ảnh / 264 nhãn | 20 | 9 | 6 | 5 |
| **Tổng cộng** | **354 dòng · 8 clip · 40 ảnh** | **70** | **50** | **14** | **6** |

- Phân tách phạm vi: **51 cờ bắt buộc** + **19 cờ nâng cao** (tái tạo byte-identical với `SHA-256 = C0ECA171BCCF7CF085C182CA47C948DAF910DF147793621EE033C3D586B6D8F3`).

---

## 2. Người xem gì

- **Đã mở ảnh/video và đối chiếu bảng hồ sơ:** **70/70 cờ** (100% toàn bộ báo cáo `report_CAB-B01.csv`) trong `ket-qua/issue_list.csv`, bao gồm đủ **9/9 cờ OMS mức `cao`**, **15/15 cờ DMS mức `cao`**, toàn bộ 29 cờ Hồ sơ và toàn bộ 17 cờ nâng cao/mức `tb`–`thap` (vượt xa yêu cầu tối thiểu 20 cờ).
- **Trong số 70 cờ đã mở:** **65 lỗi thật (`loi_that`)**, **5 hợp lệ (`hop_le`)** → **precision ước lượng trên toàn bộ 70 cờ = 92.9%** (riêng nhóm bắt buộc đạt 100% lỗi thật; 5 ca hợp lệ đều nằm ở quy tắc ứng viên mức `thap` gồm 4 ghế trẻ em thực sự trống `I-065`, `I-066`, `I-068`, `I-069` và 1 ca ngửa mặt `head=up` hợp lệ `I-070`).
- **Điểm nổi bật qua kiểm ảnh trực quan:**
  - Phân biệt rõ hai cờ `ear_vs_nhan`: `cab_1003` f154-171 mắt trái vẫn **mở** nhưng lóa kính làm sập landmark → **sửa điểm Bài 3, giữ `eye=open`**; ngược lại `cab_1004` f92-109 cả hai mắt **nhắm thật** → **sửa nhãn `eye=closed`**.
  - Kiểm đủ cả 5 cờ `ghe_tre_khong_tre` giúp phát hiện **OMS #36 (`child_seat #237`, S3) thực sự có trẻ em ngồi bên trong nhưng bị bỏ sót hoàn toàn box `person child`** (`I-067` — `loi_that`), trong khi 4 ghế còn lại trống hoàn toàn (`hop_le`).
- **Mẫu kiểm tay ngoài cờ (ảnh/clip KHÔNG bị cờ):** đã mở kiểm trực quan **5 ảnh OMS không bị cờ** (`oms_0001.jpg`, `oms_0002.jpg`, `oms_0004.jpg`, `oms_0005.jpg`, `oms_0006.jpg`) đối chiếu `instances_default.json` → phát hiện **0 lỗi bỏ sót** (ước lượng tỷ lệ lỗi lọt trên mẫu kiểm ≈ 0%, nhưng vẫn còn các giới hạn kỹ thuật nêu ở Mục 3).

---

## 3. Rủi ro đã biết (nói thật phần còn lọt)

- **Loại lỗi script không thấy được:**
  1. **Box lỏng/lệch hoặc thiếu hoàn toàn nhãn đối tượng:** Script không chạy model thị giác nên không phát hiện được người/vật thể bị bỏ sót hoàn toàn (trừ trường hợp có `child_seat` gợi ý `ghe_tre_khong_tre`).
  2. **Nhãn `head`/`gaze` sai khi không gắn với sự kiện `phone`** (ví dụ nhìn gương nhưng gán `road`).
  3. **Mặt nạ dây an toàn vẽ lệch nhẹ hoặc hở đoạn** nhưng không chạm cổ tay và không chồng >30%.
  4. **Sai lệch nhẹ biên sự kiện** (sớm/trễ vài frame nhưng tỷ lệ phủ vẫn ≥50%).
- **Quy tắc còn báo nhầm có chủ đích (hàng chờ kiểm tay mức `thap`/`tb`):**
  - `ghe_tre_khong_tre` (5 cờ trên CAB-B01): không phân biệt được ghế trẻ em trống (`I-065`, `I-066`, `I-068`, `I-069` — hợp lệ) với ghế có trẻ bị quên gán nhãn (`I-067` OMS #36 — lỗi thật) nếu không mở ảnh → giữ mức `thap`.
  - `thu_tu_doc` (`I-070`): tư thế mặt ngửa (`head=up`) có thể làm mũi chiếu cao hơn mắt hợp lệ → giữ mức `thap`.
- **Rủi ro nếu đưa thẳng lô `CAB-B01` vào train/test chưa sửa:**
  - **Pháp lý & quyền riêng tư:** Phiếu đã rút (`I-015` — C021), phiếu do nhân viên tự tick (`I-016` — C045), thiếu tick `rut_lai` (`I-017` — C026), sai người (`I-018`), thiếu phiếu (`I-021`) và 5 dòng lộ danh tính (`I-010`..`I-014`: tên thật, GPS, biển số).
  - **Rò rỉ tập đánh giá (Data Leakage):** 3 ảnh `synth` lọt vào tập `test` (`I-020`) và `P002` xuất hiện ở cả `train` lẫn `test` (`I-019`) làm sai lệch kết quả đánh giá mô hình.
  - **Chất lượng học model DMS/OMS:** Lỗi đảo L/R (`I-003`, `I-023`), mặt nạ phủ tay (`I-001`), mặt nạ chồng 91.6% (`I-002`), thiếu mask/pose/thuộc tính (`I-005`..`I-007`), đoán `belt=fastened` khi ngực bị che (`I-037`), thiếu/lệch sự kiện và nhãn mắt (`I-022`, `I-024`..`I-036`, `I-046`).

---

## 4. Quyết định lô: Release / Hold / Rework

- **Quyết định:** **REWORK** *(không bàn giao / không đưa vào train-test cho tới khi khắc phục toàn bộ lỗi mức `cao` đã xác nhận)*.
- **Lý do (dẫn mã issue đã xác nhận trong `ket-qua/issue_list.csv`):**
  1. **Vi phạm pháp lý, quyền riêng tư và chia tập (bắt buộc chặn ngay):** `I-010`..`I-014` (lộ biển số, tọa độ GPS, tên thật), `I-015`..`I-018` & `I-021` (phiếu đã rút, nhân viên tick hộ, thiếu ô tick, sai người, thiếu phiếu), `I-019` (rò rỉ `P002` giữa train/test), `I-020` (ảnh `synth` nằm trong `test`), `I-041`..`I-043` (3 ô ma trận phủ thiếu mục tiêu).
  2. **9/9 lỗi OMS mức `cao` đều xác nhận là lỗi thật:** `I-001` (`mat_na_phu_tay`), `I-002` (`mat_na_trung` 91.6%), `I-003` (`pose_dao_lr`), `I-004` (`pose_occ_out`), `I-005` (`thieu_mat_na`), `I-006` (`thieu_pose`), `I-007` (`thieu_thuoc_tinh`), `I-008` (`tre_ghe_lai`), `I-009` (`trung_ghe`), cùng các lỗi OMS nâng cao đã xác nhận `I-037`..`I-040`.
  3. **15/15 lỗi DMS mức `cao` đều xác nhận là lỗi thật:** `I-022`..`I-036` (chồng sự kiện, đảo L/R mặt, EAR lệch do lóa kính vs nhãn mắt sai, `end < start`, thiếu sự kiện yawn/eyes_closed, giá trị `gaze` trống, `occ+out`, sự kiện 6 frame quá ngắn, thiếu skeleton `longmayphai`, trùng `point_id=20`), cùng `I-044`..`I-047` (điểm ngoài hộp, lệch kịch bản, ngáp bỏ sót MAR, nhảy điểm).
- **Việc phải xong trước khi gửi khách / bàn giao:**
  1. **DataOps (`I-010`..`I-018`, `I-021`):** Xoá toàn bộ clip + nhãn của người đã rút đồng ý (`C021`), tạm giữ clip thiếu phiếu/phiếu không hợp lệ để xin lại phiếu chuẩn, ẩn danh toàn bộ tên thật, tọa độ GPS và biển số xe.
  2. **MLOps & PM (`I-019`, `I-020`, `I-041`..`I-043`):** Chuyển toàn bộ ảnh `synth` về `train`, gom toàn bộ clip của `P002` về cùng 1 tập, lên kế hoạch thu bổ sung 3 ô `khau_trang` còn thiếu.
  3. **Annotator OMS & DMS (`I-001`..`I-009`, `I-022`..`I-040`, `I-044`..`I-047`):** Sửa toàn bộ nhãn/mask/pose/landmark/sự kiện đã xác nhận `loi_that` (giữ nguyên 3 ca `hop_le`: `I-048`, `I-049`, `I-050`), sau đó chạy lại `python src/kiem_cabin.py lo/CAB-B01 --out ket-qua/report_CAB-B01.csv` để xác nhận **0 cờ mức `cao`** trước khi chuyển trạng thái sang **RELEASE**.
