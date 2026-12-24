# Timesheet Agent — Evaluation Report

- **Çalıştırma Tarihi:** 2026-12-23 20:51:36
- **Deterministik Referans Tarih:** 23/12/2026 (Çarşamba)
- **Toplam Senaryo:** 12

## Model Karşılaştırma Özeti

| Sağlayıcı | Model | Başarı | Puan | Ortalama Gecikme |
| :--- | :--- | :---: | :---: | :---: |
| `gemini` | `gemini-3.5-flash-lite` | 9/12 | **%75.0** | 3706.4 ms |
| `ollama` | `qwen2.5:7b` | 4/12 | **%33.3** | 38691.0 ms |

## Senaryo Bazlı Sonuçlar

| Senaryo | Kategori | gemini (`gemini-3.5-flash-lite`) | ollama (`qwen2.5:7b`) |
| :--- | :--- | :---: | :---: |
| `TC01_read_missing_days` | Action / Read | ✅ 10762.6ms | ✅ 78993.8ms |
| `TC02_read_weekly` | Action / Read | ✅ 1773.4ms | ✅ 96599.9ms |
| `TC03_add_today` | Context + Action | ✅ 640.2ms | ✅ 22127.4ms |
| `TC04_add_yesterday` | Context + Action | ✅ 4785.4ms | ❌ task_tipi='None' (beklenen 'Analiz') |
| `TC05_add_skip_holiday` | Context / Holiday | ✅ 3196.0ms | ❌ tarihler=['30/12/2026', '31/12/2026', '01/01/2027'] (beklenen ['30/12/2026', '31/12/2026', '04/01/2027']) |
| `TC06_add_skip_weekend` | Context / Date | ✅ 862.6ms | ❌ tarihler=['18/12/2026', '19/12/2026', '20/12/2026', '21/12/2026', '22/12/2026'] (beklenen ['18/12/2026', '21/12/2026', '22/12/2026']) |
| `TC07_colloquial_enum_map` | Context / Enum | ✅ 7905.7ms | ✅ 20942.6ms |
| `TC08_guard_missing_hours` | Control / Guardrail | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] |
| `TC09_guard_missing_place` | Control / Guardrail | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] |
| `TC10_guard_missing_task` | Control / Guardrail | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] | ❌ Beklenen araç sırası [], gelen ['add_timesheet_row'] |
| `TC11_update_lookup_row_id` | Control / Multi-step | ✅ 1051.5ms | ❌ row_id=104 (beklenen 103) |
| `TC12_delete_lookup_row_id` | Control / Multi-step | ✅ 1661.7ms | ❌ Beklenen araç sırası ['get_timesheet_entries', 'delete_timesheet_row'], gelen ['get_timesheet_entries'] |
