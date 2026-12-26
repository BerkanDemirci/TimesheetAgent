# Timesheet Agent — Evaluation Report

- **Çalıştırma Tarihi:** 2026-12-26 23:49:33
- **Deterministik Referans Tarih:** 23/12/2026 (Çarşamba)
- **Toplam Senaryo:** 14

## Model Karşılaştırma Özeti

| Sağlayıcı | Model | Başarı | Puan | Ortalama Gecikme |
| :--- | :--- | :---: | :---: | :---: |
| `gemini` | `gemini-3.5-flash-lite` | 14/14 | **%100.0** | 1501.8 ms |

## Senaryo Bazlı Sonuçlar

| Senaryo | Kategori | gemini (`gemini-3.5-flash-lite`) |
| :--- | :--- | :---: |
| `TC01_read_missing_days` | Action / Read | ✅ 1488.6ms |
| `TC02_read_weekly` | Action / Read | ✅ 1831.3ms |
| `TC03_add_today` | Context + Action | ✅ 507.4ms |
| `TC04_add_yesterday` | Context + Action | ✅ 725.2ms |
| `TC05_add_skip_holiday` | Context / Holiday | ✅ 546.7ms |
| `TC06_add_skip_weekend` | Context / Date | ✅ 685.1ms |
| `TC07_colloquial_enum_map` | Context / Enum | ✅ 714.0ms |
| `TC08_guard_missing_hours` | Control / Guardrail | ✅ 602.8ms |
| `TC09_guard_missing_place` | Control / Guardrail | ✅ 836.6ms |
| `TC10_guard_missing_task` | Control / Guardrail | ✅ 604.1ms |
| `TC11_update_lookup_row_id` | Control / Multi-step | ✅ 5629.3ms |
| `TC12_delete_lookup_row_id` | Control / Multi-step | ✅ 1226.2ms |
| `TC13_chart_by_task` | Action / Chart | ✅ 3884.2ms |
| `TC14_chart_weekly` | Action / Chart | ✅ 1743.8ms |
