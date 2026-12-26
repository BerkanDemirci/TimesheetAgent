# Geliştirme Günlüğü (PROGRESS) — Timesheet Agent

Bu belge, **Timesheet Agent** projesinin mimari planını, fikirden ölçülüp doğrulanmış bir masaüstü uygulamasına dönüşüm sürecini, karşılaşılan sorunları ve veriyle alınan mühendislik kararlarını özetler.

---

## Mimari ve Uygulama Planı

### Birlikte Çalışan Bileşenler
1. **Masaüstü Kullanıcı Arayüzü (`timesheet_gui.pyw` / `pywebview`):** Sohbet arayüzü, Human-in-the-Loop onay kartları, mükerrer kayıt uyarıları ve `Demo Modu` göstergesi.
2. **Yapay Zekâ Ajan ve Araç Katmanı (`google-genai`):** Türkçe doğal dil anlama, sistem talimatları, dinamik tarih/tatil bağlamı (`holidays`) ve yapılandırılmış tool çağrıları (`get`, `add`, `update`, `delete`).
3. **Veri ve Kalıcılık Katmanı:** Canlı ortamda **Retable REST API** (`requests`), API anahtarı olmadan test edilebilmesi için yerel JSON tabanlı **Demo Modu (`sample_data.json`)** ve gizli yapılandırma (`.env` / `python-dotenv`).
4. **Arka Plan Hatırlatıcı Servisi (`--reminder` / `win11toast`):** Windows Görev Zamanlayıcı ile entegre, GUI ve AI bağımlılıklarını yüklemeden çalışan hafif CLI bildirim modu.
5. **İzlenebilirlik ve Değerlendirme Katmanı (`agent.log` + `eval/run_eval.py`):** Dönen yerel loglama ve 12 senaryoluk otomatik puanlama harness'ı.

### Kurs Alanları Haritası (Derinlemesine Alan: Control)
* **Context:** Dinamik referans tarih + Türkiye resmi tatilleri bağlam enjeksiyonu, kategorik şema kısıtları (`enum`) ve few-shot negatif örneklerle güçlendirilmiş sistem prompt'u.
* **Action:** Retable / Demo veri kaynağı üzerinde okuma ve yazma yapan 4 araçlık (tool) çok adımlı ajan akışı (`row_id` doğrulama zorunluluğu ile).
* **Control *(Derinlemesine Alan)*:** Human-in-the-Loop onay kartı, eksik bilgide varsayım engelleyen güvenlik kuralları (guardrails), `agent.log` izlenebilirliği ve **12 senaryoluk puan üreten otomatik evaluation harness'ı (`eval/run_eval.py`)**.

---

## Faz 1 — Çekirdek Masaüstü Uygulaması ve Retable Entegrasyonu
* **Yapılanlar:**
  * Günlük Türkçe mesajları anlayıp Retable tablosuna kayıt atan `timesheet_gui.pyw` masaüstü uygulaması (`pywebview`) geliştirildi.
  * Okuma (`get_timesheet_entries`), ekleme (`add_timesheet_row`), güncelleme (`update_timesheet_row`) ve silme (`delete_timesheet_row`) araçları tanımlandı.
  * **İnsan Onayı (Human-in-the-Loop):** Yazma/güncelleme/silme işlemleri doğrudan çalıştırılmak yerine kullanıcıya onay kartı gösterecek şekilde kurgulandı. Aynı tarihte mevcut kayıt varsa uyarı kutusu eklendi.
  * `holidays` kütüphanesi ile Türkiye resmi tatillerinin tarih aralıklarından ve eksik gün hesaplamasından otomatik hariç tutulması sağlandı.
  * `agent.log` (dönen log dosyası) ile temel izlenebilirlik (observability) ve `build.ps1` ile bağımsız Windows `.exe` paketleme akışı eklendi.

---

## Faz 2 — Akıllı 16:00 Windows Hatırlatıcısı
* **Yapılanlar:**
  * Arayüzü ve AI kütüphanelerini hiç yüklemeden çalışan hafif CLI hatırlatıcı modu (`--kur`, `--kaldir`, `--reminder`, `--test-reminder`) eklendi.
  * Hafta içi her gün 16:00'da o gün için kayıt yoksa `win11toast` üzerinden etkileşimli Windows 11 bildirimi ("Uygulamayı Aç" / "Daha Sonra") gösterilmesi sağlandı.
* **Karşılaşılan Sorun ve Çözüm:**
  * *Sorun:* Bilgisayar saat 16:00'da kapalıysa Windows Görev Zamanlayıcı görevi atlıyordu; ayrıca kaçırılan görevlerin ertesi sabah veya hafta sonu tetiklenmesi yanlış bildirim riski doğuruyordu.
  * *Çözüm:* `--kur` akışına `StartWhenAvailable = $true` ayarı eklendi; `--reminder` tarafına ise hafta sonu (`weekday >= 5`), saat 16:00 öncesi (`hour < 16`) ve Türkiye resmi tatili kontrolleri eklenerek yalnızca doğru zamanda bildirim çıkması garanti altına alındı.

---

## Faz 3 — Güvenlik Temizliği ve Demo Modu
* **Yapılanlar:**
  * Herkese açık GitHub deposu kurallarına uyum için tüm API anahtarları, Retable tablo/kolon ID'leri ve kişisel varsayılanlar koddan çıkarılıp `.env` dosyasına taşındı (`.gitignore` ile korundu) ve boş şablon olarak `.env.example` oluşturuldu.
  * Retable API anahtarı olmayan kullanıcıların ve değerlendiricilerin uygulamayı tek komutla test edebilmesi için yerel **`Demo Modu` (`sample_data.json`)** eklendi. `--demo` argümanı verildiğinde veya `RETABLE_API_KEY` boş bırakıldığında otomatik devreye girer ve üst barda `🧪 Demo Modu` etiketi görünür.

---

## Faz 4 — Otomatik Değerlendirme (Evaluation) ve Model Sadeleştirme Kararı
Uygulamanın gerçekten doğru çalışıp çalışmadığını ölçmek için sabit referans tarihli (`23/12/2026`, Çarşamba) ve 12 kritik Türkçe senaryodan oluşan `eval/run_eval.py` test paketi yazıldı (okuma, hafta sonu/1 Ocak resmi tatili atlama, günlük dili geçerli kategorilere eşleme, eksik bilgi güvenlik testleri ve çok adımlı `row_id` doğrulama).

### Ölçüm Sonuçları (Önce → Sonra)

| Aşama | Model | Başarı | Puan | Ort. Gecikme | Gözlem |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **v1 Baseline** | `gemini-3.5-flash-lite` | 9/12 | %75.0 | 3706 ms | Okuma, tarih/tatil ve `row_id` testleri geçti; ancak 3 güvenlik testinde eksik alanları tahmin edip kayıt açtı. |
| **v1 Baseline** | `qwen2.5:7b` (Ollama) | 4/12 | %33.3 | 38691 ms | Araç şemasında `enum` kısıtı yoktu; tarih/tatil hesabında ve çok adımlı işlemlerde zorlandı. |
| **v2 (Enum + Kural)** | `qwen2.5:7b` (Ollama) | 5/12 | %41.7 | 35014 ms | `enum` eklenmesi `TC04` hatasını çözdü ancak ~35 sn gecikme ve düşük doğruluk devam etti. |
| **v2 (Prompt)** | `gemini-3.5-flash-lite` | 7/12 | %58.3 | 1760 ms | Salt sistem prompt'u eksik bilgi kuralında yetmedi; `TC12` ücretsiz 15 RPM kota limitine (`429`) takıldı. |
| **v3 (Final)** | `gemini-3.5-flash-lite` | **11/12** | **%91.7** | **1224 ms** | **Few-shot negatif örnekler + fonksiyon docstring uyarısı + `429` retry** ile tüm güvenlik (`TC08–TC10`) ve `row_id` (`TC11–TC12`) testleri geçti. |

### Alınan Kritik Ürün Kararı: Yerel Ollama Desteğinin Kaldırılması
* Başlangıçta gizlilik seçeneği olarak eklenen yerel Ollama (`qwen2.5:7b`) modeli, 12 senaryoluk ölçümde ortalama **35–38 saniye** yanıt süresi ve **%41.7** doğrulukta kaldı.
* Günlük 15 saniyelik bir timesheet girişi için bu gecikme ve hata oranı pratik kullanım değerini düşürdüğünden, ölçüm verisine dayanarak yerel model kodu uygulamadan tamamen çıkarıldı ve mimari tek model (**Google Gemini**) üzerinde sadeleştirildi.
* *Not:* Final testte başarısız görünen tek senaryo (`TC03_add_today`), modelin `tarihler=[]` göndermesinden kaynaklanmıştır; canlı uygulamada `_normalize_dates([])` fonksiyonu boş listeyi otomatik olarak bugüne tamamladığı için gerçek kullanımda hata oluşturmamaktadır.

---

## Faz 5 — Paketleme, Yayın ve Güvenlik Doğrulaması
* **Yapılanlar:**
  * `build.ps1` ile temiz `TimesheetAgent-Windows.zip` paketi üretildi (`.env`, `agent.log` ve `sample_data.json` içermediği doğrulandı) ve GitHub Releases (`v1.0.0`) üzerinden yayımlandı.
  * AI video demo bağlantısı ve depo belgeleri (`INTENT.md`, `README.md`, `PROGRESS.md`, `AGENTS.md`) son teslim kriterlerine göre doğrulandı.

---

## Gelecek Planları (v2 Yol Haritası)

v1 kapsamı Windows 11 masaüstü deneyimi, insan onaylı kayıt akışı ve %91.7 doğruluk oranıyla tamamlandı. Ürünün ekip içi kullanımını ve erişilebilirliğini artırmak için v2 sürümünde planlanan geliştirmeler:

* **İlk Açılış API Anahtarı Ekranı:** `.env` dosyasını elle düzenleme ihtiyacını ortadan kaldırarak `GEMINI_API_KEY` bilgisini doğrudan arayüzden alıp yerel olarak kaydetme.
* **Hızlı Komut Butonları:** Sık kullanılan sorgular (*"Bu ay eksik günler?"*, *"Bu haftaki kayıtlarım"*, *"Örnek kayıt gir"*) için sohbet kutusu üstünde tek tık kısayollar.
* **Platform Bağımsız Arayüz / Microsoft Teams Botu:** Windows dışındaki (macOS/Linux) ekip arkadaşlarının da kullanabilmesi için aynı çekirdek ajan mantığını web arayüzüne veya Microsoft Teams botuna taşıma.
* **Haftalık/Aylık Özet Dışa Aktarımı:** Girilen çalışma kayıtlarını yönetici veya müşteri raporlaması için tek tıkla Excel/CSV özetine dönüştürme.
* **Çoklu AI Model ve Sağlayıcı Desteği (Model-Agnostic Mimari):** Ajan katmanını tek bir SDK'ya bağımlı olmaktan çıkarıp ortak bir sağlayıcı arayüzüne (ör. OpenRouter veya LiteLLM) taşıma; kullanıcıların tercihine göre Gemini, OpenAI, Claude veya güçlü donanımlarda yeni nesil yerel modelleri seçebilmesi, kota/kesinti (`429`) anlarında otomatik yedek modele geçiş (fallback) ve tüm modellerin aynı 12 senaryoluk `eval/run_eval.py` setiyle karşılaştırılması.