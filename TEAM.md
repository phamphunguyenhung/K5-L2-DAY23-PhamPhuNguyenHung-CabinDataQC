# Nhóm Day 23 · Cabin Data QC

- Tên nhóm: Cá nhân — Phạm Phú Nguyễn Hưng (`2A202604062`)
- Level/lớp: K5-L2 (Lớp 2A)
- URL fork public: https://github.com/phamphunguyenhung/K5-L2-DAY23-PhamPhuNguyenHung-CabinDataQC

| MSSV | Họ và tên | Phần việc | Người kiểm chéo |
| --- | --- | --- | --- |
| 2A202604062 | Phạm Phú Nguyễn Hưng | Toàn bộ pipeline QC (7 TODO + 4 nhóm nâng cao), bộ unit test (29 test), kiểm bằng chứng 50 cờ + 5 ảnh ngoài cờ, prompt AI, Ô 4 và Ô 5 | Tự kiểm chéo độc lập + chạy tái tạo SHA-256 |

| Việc | Người phụ trách | Bằng chứng |
| --- | --- | --- |
| Setup và tích hợp script | Phạm Phú Nguyễn Hưng (2A202604062) | `src/kiem_cabin.py`, `tests/test_cabin_qc_rules.py`, `tests/test_prompt_ai_10cases.py` (29/29 test pass; CAB-L01 40/40: 100% P / 100% R bắt buộc, 100% R nâng cao) |
| Đối chiếu cờ DMS, OMS và hồ sơ | Phạm Phú Nguyễn Hưng (2A202604062) | `ket-qua/report_CAB-B01.csv` (70 cờ), `ket-qua/issue_list.csv` (50 cờ xác nhận, đủ 9/9 OMS mức `cao`), 47 ảnh/biểu đồ trong `ket-qua/issue/`, `ket-qua/prompt_ai.md` |
| Tổng hợp Ô 4 và quyết định lô | Phạm Phú Nguyễn Hưng (2A202604062) | `report/team/group_report.md` (quyết định `REWORK` kèm mã issue `I-001`..`I-050`) |
| Soát fork và hồ sơ nộp | Phạm Phú Nguyễn Hưng (2A202604062) | `report/team/2A202604062_PhamPhuNguyenHung.md`, `local/tu_cham_2A202604062.csv` (nộp riêng LMS, gitignored) |
