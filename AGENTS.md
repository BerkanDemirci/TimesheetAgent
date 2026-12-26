# Yapay Zekâ Ajan Çalışma Kuralları (AGENTS) — Timesheet Agent

Bu dosya, **Timesheet Agent** deposu üzerinde çalışacak yapay zekâ kodlama ajanlarının uyması gereken mimari sınırları, güvenlik ilkelerini ve çalıştırma/test/yayın kurallarını tanımlar.

---

## 1. Proje Özeti ve Mimari Sınırlar
* **Amaç:** Retable tablosundaki günlük timesheet kayıtlarını doğal Türkçe sohbetle yöneten, sohbet içi inline SVG grafikler üreten ve 16:00 Windows hatırlatıcısı sunan masaüstü uygulaması.
* **Temel Bileşenler:**
  * `timesheet_gui.pyw` — `pywebview` tabanlı masaüstü arayüzü, `google-genai` (Gemini) ajan döngüsü, saf Python inline SVG grafik üretici (`generate_timesheet_chart`), Retable API / yerel `sample_data.json` Demo Modu ve hafif CLI hatırlatıcı (`--kur`, `--kaldir`, `--reminder`, `--test-reminder`).
  * `eval/run_eval.py` — Sabit referans tarihli (`23/12/2026`), 14 senaryolu otomatik değerlendirme harness'ı.
  * `build.ps1` — Bağımsız Windows `.exe` paketleme betiği.
* **Tek Model İlkesi (v1):** Mimari yalnızca **Google Gemini** (`gemini-3.5-flash-lite`) üzerinde sadeleştirilmiştir. Yerel Ollama desteği, 12 senaryoluk testteki yüksek gecikme (~35 sn) ve düşük doğruluk (%41.7) nedeniyle bilinçli olarak kaldırılmıştır; açıkça istenmedikçe geri eklenmemelidir.
* **Sıfır Grafik Kütüphanesi İlkesi:** Sohbet içi grafikler saf Python inline `<svg>` ve yan kanal (`_svg` -> `chart_svg`) aktarımı ile üretilir; `.exe` boyutunu şişirecek `matplotlib`/`plotly` bağımlılıkları eklenmemeli ve ham `<svg>` kodu LLM geçmişine gönderilmemelidir.

---

## 2. Güvenlik ve Herkese Açık Depo Kuralları
* **Gizli bilgi yasağı:** API anahtarları (`GEMINI_API_KEY`, `RETABLE_API_KEY`), Retable tablo/kolon ID'leri, parolalar veya kişisel/şirket/müşteri verileri **asla** kaynak kodlara, testlere veya belgelere yazılmamalıdır.
* **Ortam değişkenleri:** Tüm gizli bilgiler `.gitignore` ile korunan yerel `.env` dosyasında tutulur. Yeni bir ayar eklendiğinde `.env.example` dosyasına boş şablon olarak işlenir.
* **Örnek veri zorunluluğu:** Herkese açık testlerde ve Demo Modu'nda (`sample_data.json`) yalnızca anonim ve örnek veriler kullanılır.

---

## 3. Ürün ve Güvenlik Korkulukları (Guardrails)
* **İnsan Onayı (Human-in-the-Loop):** Veri değiştiren hiçbir araç (`add_timesheet_row`, `update_timesheet_row`, `delete_timesheet_row`) kullanıcıya onay kartı göstermeden doğrudan çalıştırılmamalıdır. Okuma araçları (`get_timesheet_entries`, `generate_timesheet_chart`) onay gerektirmeden çalışır.
* **Eksik Bilgi Kuralı:** `task_tipi`, `calisma_yeri` veya `sure` alanlarından herhangi biri kullanıcı mesajında açıkça yoksa ajan varsayım yapmamalı, araç çağırmadan kullanıcıya soru sormalıdır.
* **Doğrulanmış `row_id`:** Güncelleme ve silme işlemlerinde `row_id` asla tahmin edilmemeli, önce `get_timesheet_entries` çağrısıyla doğrulanmalıdır.
* **Demo Modu Sürekliliği:** `RETABLE_API_KEY` boşsa veya `--demo` parametresi verilmişse uygulama yerel `sample_data.json` ile tam işlevsel çalışmaya devam etmelidir.
* **Hatırlatıcı Korumaları:** `--reminder` akışı hafta sonlarını (`weekday >= 5`), Türkiye resmi tatillerini (`holidays`) ve saat 16:00 öncesini (`hour < 16`) daima sessiz geçmelidir.

---

## 4. Mühendislik ve Geliştirme Kuralları
* **Ölçüm odaklı karar alma:** Prompt, araç şeması veya model değişikliği yapıldığında başarı tahmine bırakılmamalı; `eval/run_eval.py` çıktılarıyla önce/sonra karşılaştırması yapılmalıdır.
* **Güncel kütüphane ve belgeler:** Bir kütüphaneyi kullanmadan önce resmî ve güncel dokümantasyonunu doğrula (ör. `google-genai` SDK); eski veya kullanımdan kalkmış API'lere güvenme.
* **Zaman ve kapsam kuralı:** Gün, hafta veya ay cinsinden süre tahmini yapma; zaman gerekçesiyle kapsamı daraltma veya eksik ilk sürüm önerme. Planlanan özelliği eksiksiz uygula ve doğrula.
* **Canlı dokümantasyon:** Yapılan her anlamlı mimari veya ürün değişikliğinden sonra `PROGRESS.md` ve `README.md` dosyalarını, kurallar değiştiğinde ise bu dosyayı (`AGENTS.md`) güncelle.

---

## 5. Çalıştırma, Test ve Yayına Alma (Definition of Done)
Her anlamlı değişiklik sonrasında aşağıdaki kontroller sırayla doğrulanmalıdır:

1. **Çalıştırma (Demo Modu):**
   ```powershell
   .\.venv\Scripts\python.exe .\timesheet_gui.pyw --demo
   ```
2. **Otomatik Değerlendirme (Test):**
   ```powershell
   .\.venv\Scripts\python.exe .\eval\run_eval.py --provider gemini
   ```
   *(Hedef: **%90+ doğruluk**, ortalama yanıt süresi **< 2 sn**, tüm eksik bilgi güvenlik testleri `TC08–TC10`, `row_id` testleri `TC11–TC12` ve grafik testleri `TC13–TC14` `PASS`.)*
3. **Paketleme ve Yayın (Release):**
   ```powershell
   .\build.ps1
   ```
   *(Üretilen `TimesheetAgent-Windows.zip` arşivinin `.env`, `agent.log` ve `sample_data.json` içermediğini doğrulayıp GitHub Releases üzerinden yayımla.)*
4. **Gizli Veri Kontrolü:** Commit öncesinde `.env`, `agent.log` ve `sample_data.json` dosyalarının `.gitignore` kapsamında kaldığından ve takip edilmediğinden emin ol.
