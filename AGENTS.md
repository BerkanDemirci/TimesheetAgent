# Yapay Zekâ Ajan Çalışma Kuralları (AGENTS) — Timesheet Agent

Bu dosya, **Timesheet Agent** deposu üzerinde çalışacak yapay zekâ kodlama ajanlarının (ve asistanlarının) uyması gereken çalışma ilkelerini, mimari sınırları ve güvenlik kurallarını tanımlar.

---

## 1. Proje Özeti ve Mimari Sınırlar
* **Amaç:** Retable tablosundaki günlük timesheet kayıtlarını doğal Türkçe sohbetle yöneten, 16:00 Windows hatırlatıcılı masaüstü uygulaması.
* **Temel Bileşenler:**
  * `timesheet_gui.pyw` — `pywebview` tabanlı masaüstü arayüzü, `google-genai` (Gemini) ajan döngüsü, Retable API / yerel `sample_data.json` Demo Modu ve hafif CLI hatırlatıcı (`--kur`, `--kaldir`, `--reminder`, `--test-reminder`).
  * `eval/run_eval.py` — Sabit referans tarihli (`23/12/2026`), 12 senaryolu otomatik değerlendirme test seti.
  * `build.ps1` — Bağımsız Windows `.exe` paketleme betiği.
* **Tek Model İlkesi:** Mimari yalnızca **Google Gemini** (`gemini-3.5-flash-lite`) üzerinde sadeleştirilmiştir. Yerel Ollama desteği, 12 senaryoluk testteki yüksek gecikme (~35 sn) ve düşük doğruluk (%41.7) nedeniyle bilinçli olarak kaldırılmıştır; açıkça istenmedikçe geri eklenmemelidir.

---

## 2. Güvenlik ve Herkese Açık Depo Kuralları
* **Gizli bilgi yasağı:** API anahtarları (`GEMINI_API_KEY`, `RETABLE_API_KEY`), Retable tablo/kolon ID'leri, parolalar veya kişisel/şirket/müşteri verileri **asla** kaynak kodlara, testlere veya belgelere yazılmamalıdır.
* **Ortam değişkenleri:** Tüm gizli bilgiler `.gitignore` ile korunan yerel `.env` dosyasında tutulur. Yeni bir ayar eklendiğinde `.env.example` dosyasına boş şablon olarak işlenir.
* **Örnek veri zorunluluğu:** Herkese açık testlerde ve Demo Modu'nda (`sample_data.json`) yalnızca anonim ve örnek veriler kullanılır.

---

## 3. Ürün ve Güvenlik Korkulukları (Guardrails)
* **İnsan Onayı (Human-in-the-Loop):** Veri değiştiren hiçbir araç (`add_timesheet_row`, `update_timesheet_row`, `delete_timesheet_row`) kullanıcıya onay kartı göstermeden doğrudan çalıştırılmamalıdır.
* **Eksik Bilgi Kuralı:** `task_tipi`, `calisma_yeri` veya `sure` alanlarından herhangi biri kullanıcı mesajında açıkça yoksa ajan varsayım yapmamalı, araç çağırmadan kullanıcıya soru sormalıdır.
* **Doğrulanmış `row_id`:** Güncelleme ve silme işlemlerinde `row_id` asla tahmin edilmemeli, önce `get_timesheet_entries` çağrısıyla doğrulanmalıdır.
* **Demo Modu Sürekliliği:** `RETABLE_API_KEY` boşsa veya `--demo` parametresi verilmişse uygulama yerel `sample_data.json` ile tam işlevsel çalışmaya devam etmelidir.
* **Hatırlatıcı Korumaları:** `--reminder` akışı hafta sonlarını (`weekday >= 5`), Türkiye resmi tatillerini (`holidays`) ve saat 16:00 öncesini (`hour < 16`) daima sessiz geçmelidir.

---

## 4. İş Birliği ve Geliştirme Kuralları
* **Sade ve adım adım iletişim:** Her adımı sade Türkçe ile, tek tek açıkla. Kullanıcının manuel yapması gereken adımlarda (hesap açma, anahtar yapıştırma, GitHub işlemi) tam olarak nereye tıklayacağını ve ne yapacağını net biçimde belirt.
* **Teknik sorumluluk:** Kurulum, kodlama, bağımlılık yönetimi, çalıştırma ve hata ayıklama işlerini üstlen; kullanıcıya yalnızca ürünün ne yapması gerektiğini sor ve basit, yaygın araçları tercih et.
* **Zaman ve kapsam kuralı:** İnsan ekiplerinin haftalarla ölçtüğü işleri saatler içinde geliştirebilirsin. Gün, hafta veya ay cinsinden süre tahmini yapma; zaman gerekçesiyle kapsamı daraltma veya eksik ilk sürüm önerme.
* **Güncel belgeler:** Bir kütüphaneyi kullanmadan önce güncel dokümantasyonunu doğrula ve yeni sürümünü kullan (ör. `google-genai` SDK); eski veya kullanımdan kalkmış API'lere güvenme.
* **Canlı dokümantasyon:** Yapılan her anlamlı değişiklikten sonra `PROGRESS.md` ve `README.md` dosyalarını güncel tut.

---

## 5. Değişiklik Sonrası Doğrulama (Definition of Done)
Prompt, araç şeması veya tarih/tatil mantığında bir değişiklik yapıldığında şu kontroller tamamlanmalıdır:
1. Demo Modu açılış kontrolü: `.\.venv\Scripts\python.exe .\timesheet_gui.pyw --demo`
2. Otomatik değerlendirme testi: `.\.venv\Scripts\python.exe .\eval\run_eval.py --provider gemini` (hedef: **%90+ doğruluk**, tüm eksik bilgi güvenlik testleri `PASS`).
3. Gizli veri taraması: Commit öncesinde `.env`, `agent.log` ve `sample_data.json` dosyalarının `.gitignore` kapsamında kaldığından emin ol.
