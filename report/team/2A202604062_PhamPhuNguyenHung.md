# Báo cáo cá nhân · Day 23

- MSSV: 2A202604062
- Họ và tên: Phạm Phú Nguyễn Hưng
- Tên nhóm: Cá nhân — Phạm Phú Nguyễn Hưng (K5-L2 / Lớp 2A)

## Phần việc và bằng chứng

- **Triển khai và tối ưu script QC (`src/kiem_cabin.py`):**
  - Hoàn thiện đầy đủ **7/7 TODO bắt buộc** (kiểm phiếu đồng ý `source=real`, chia tập/rò rỉ người/ma trận phủ, đối chiếu 2 chiều DMS sự kiện ↔ frame + enum + chồng lấn, EAR thích ứng 45% trung vị theo từng clip & từng mắt, cấu trúc 50 điểm mặt Bài 3, mặt nạ dây an toàn Bài 2 bằng rasterize polygon + phủ cổ tay + chồng >30%, và Pose 17 điểm Bài 4 gồm scope & đảo L/R vai/hông).
  - Hoàn thiện **4/4 nhóm quy tắc nâng cao** (danh tính nâng cao chống cờ nhầm `"GPS tắt"`, MAR & đối chiếu `kich_ban.csv`, OMS nâng cao theo trung điểm hông/che ngực/ghế trẻ em, và vị trí Bài 3 gồm điểm ngoài hộp/nhảy điểm/thứ tự dọc).
  - Bỏ lời gọi `hoso_thieu_phieu_co_ban` trong `main()` theo README, giữ nguyên dữ liệu đầu vào và `src/cham_report.py`.
  - **Kết quả kiểm chứng trên `luyen/CAB-L01`:** tăng từ baseline 30 cờ (Precision 26.7%, Recall 30.8%, 0/40) lên **45 cờ — Precision bắt buộc 100.0%, Recall bắt buộc 100.0% (26/26 — 40/40 điểm) và Recall nâng cao 100.0% (5/5)**.
  - Viết bộ unit test `tests/test_cabin_qc_rules.py` và `tests/test_prompt_ai_10cases.py` (**29/29 test pass**, bao gồm 5 ca sai + 5 ca đúng thực thi thật cho `ket-qua/prompt_ai.md`).
- **Quét lô chấm `lo/CAB-B01` và xác nhận trực quan:**
  - Xuất `ket-qua/report_CAB-B01.csv` (**70 cờ**: Hồ sơ 29, DMS 21, OMS 20; 50 cờ mức `cao`; tái tạo khớp tuyệt đối `SHA-256`).
  - Sinh **47 ảnh/biểu đồ bằng chứng** khoanh rõ vị trí lỗi trong `ket-qua/issue/` và giao diện kiểm duyệt cục bộ `local/review_index.html`.
  - Xác nhận trực tiếp **70/70 cờ** trong `ket-qua/issue_list.csv` (gồm đủ **9/9 cờ OMS mức `cao`**, **15/15 DMS mức `cao`**, toàn bộ 29 cờ Hồ sơ và 17 cờ nâng cao/mức `tb`–`thap`) đạt **65 lỗi thật / 5 hợp lệ (92.9%)**, đặc biệt phát hiện thêm **OMS #36 (`child_seat #237`) có trẻ em ngồi trong ghế nhưng quên gán nhãn `person child`**, đồng thời kiểm thêm **5 ảnh OMS không bị cờ** (`oms_0001, 0002, 0004, 0005, 0006` — 0 lỗi bỏ sót).
  - Hoàn thiện Ô 4 trong `report/team/group_report.md` với quyết định **REWORK** dẫn đầy đủ mã issue `I-001`..`I-050`.

## Điều rút ra

1. **Một cờ đúng chưa chắc sửa cùng một chỗ — bắt buộc mở ảnh mới quyết định:**
   - Trên `CAB-B01`, quy tắc `ear_vs_nhan` cùng gắn cờ ở `I-024` (`cab_1003`, f154-171) và `I-025` (`cab_1004`, f92-109). Khi mở ảnh và biểu đồ EAR:
     - Ở `I-024`, mắt trái thực tế **đang mở** (EAR mắt phải vẫn ~0.22), nhưng đốm lóa trắng trên kính làm cụm landmark `mattrai` bị sập dẹt -> **giữ nguyên nhãn `eye=open` và chỉ sửa lại điểm landmark Bài 3**.
     - Ở `I-025`, cả hai mắt thực tế **đang nhắm hẳn** (EAR hai mắt đều < 0.08) -> **sửa nhãn frame thành `eye=closed`**.
   - Tương tự, các cờ ứng viên mức thấp như `I-048`, `I-049` (`ghe_tre_khong_tre`) và `I-050` (`thu_tu_doc`) sau khi mở ảnh đều là **ca hợp lệ** (ghế trẻ em thực sự trống; đầu tài xế ngửa lên `head=up` làm mũi chiếu cao hơn mắt tự nhiên) nên được giữ nguyên thay vì sửa hàng loạt.
2. **Lỗi script có thể bỏ lọt và cách xử lý:**
   - Script rule-based không thấy được bounding box lỏng, đối tượng bị bỏ sót hoàn toàn (khi không có `child_seat` làm neo), hay nhãn `head`/`gaze` sai khi không nằm trong sự kiện `phone`.
   - Cách xử lý: luôn kết hợp **mẫu kiểm tay ngoài cờ** (random audit các ảnh/clip không bị cờ) song song với hàng chờ kiểm cờ tự động, và chỉ chuyển lô sang `RELEASE` sau khi đội Annotator/DataOps/MLOps khắc phục toàn bộ lỗi mức `cao` và chạy lại `kiem_cabin.py` xác nhận sạch lỗi.
