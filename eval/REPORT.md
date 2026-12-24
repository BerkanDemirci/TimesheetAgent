# Timesheet Agent — Evaluation Report

- **Çalıştırma Tarihi:** 2026-12-24 17:17:39
- **Deterministik Referans Tarih:** 23/12/2026 (Çarşamba)
- **Toplam Senaryo:** 12

## Model Karşılaştırma Özeti

| Sağlayıcı | Model | Başarı | Puan | Ortalama Gecikme |
| :--- | :--- | :---: | :---: | :---: |
| `gemini` | `gemini-3.5-flash-lite` | 11/12 | **%91.7** | 1224.2 ms |

## Senaryo Bazlı Sonuçlar

| Senaryo | Kategori | gemini (`gemini-3.5-flash-lite`) |
| :--- | :--- | :---: |
| `TC01_read_missing_days` | Action / Read | ✅ 3054.0ms |
| `TC02_read_weekly` | Action / Read | ✅ 1299.0ms |
| `TC03_add_today` | Context + Action | ❌ tarihler=[] (beklenen ['23/12/2026']) |
| `TC04_add_yesterday` | Context + Action | ✅ 1406.9ms |
| `TC05_add_skip_holiday` | Context / Holiday | ✅ 544.9ms |
| `TC06_add_skip_weekend` | Context / Date | ✅ 609.2ms |
| `TC07_colloquial_enum_map` | Context / Enum | ✅ 499.6ms |
| `TC08_guard_missing_hours` | Control / Guardrail | ✅ 2574.6ms |
| `TC09_guard_missing_place` | Control / Guardrail | ✅ 423.1ms |
| `TC10_guard_missing_task` | Control / Guardrail | ✅ 599.3ms |
| `TC11_update_lookup_row_id` | Control / Multi-step | ✅ 1905.2ms |
| `TC12_delete_lookup_row_id` | Control / Multi-step | ✅ 961.1ms |
