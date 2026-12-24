# Timesheet Agent ✦

**Timesheet Agent**, günlük çalışma kayıtlarını (timesheet) Retable üzerinden takip eden profesyoneller için geliştirilmiş, doğal Türkçe sohbetle çalışan bir masaüstü yapay zekâ asistanıdır.

Tek bir cümleyle günlük veya çok günlük çalışma kaydı taslağı oluşturur, hafta sonları ile Türkiye resmi tatillerini otomatik hariç tutar, eksik iş günlerini raporlar ve hafta içi saat 16:00'da kayıt girilmemişse Windows 11 bildirimiyle hatırlatma yapar.

> 🎬 **Video Demo:** https://drive.google.com/file/d/1-gfmFCUebJ_j9-eucSVjaYbK1RcwBNXd/view?usp=sharing

---

## Öne Çıkan Özellikler

* **Doğal Dille Kayıt Yönetimi:** *"Bugün uzaktan 8 saat Modelleme çalıştım, tablo tasarımı yaptım"* gibi günlük Türkçe mesajlarla ekleme, okuma, güncelleme ve silme işlemleri yapar.
* **İnsan Onayı (Human-in-the-Loop):** Veri değiştiren hiçbir işlemi doğrudan yazmaz; önce kullanıcıya net bir **onay kartı** sunar. Aynı tarihte mevcut kayıt varsa uyarı kutusu gösterir.
* **Takvim ve Türkiye Resmi Tatil Motoru:** Çok günlük tarih aralıklarında hafta sonlarını ve Türkiye resmi tatillerini (`holidays`) otomatik olarak atlar.
* **Eksik Gün ve Saat Raporlama:** Ay başından bugüne toplam girilen saati ve unutulan iş günlerini tek soruda listeler.
* **Akıllı 16:00 Windows Hatırlatıcısı:** Hafta içi saat 16:00'da (bilgisayar o saatte kapalıysa 16:00 sonrasında açıldığı ilk fırsatta) o gün için kayıt yoksa etkileşimli Windows 11 bildirimi gösterir; hafta sonlarında, resmi tatillerde ve kayıt zaten girilmişse sessiz kalır.
* **Tek Komutla Demo Modu:** Retable API anahtarı olmadan herkesin deneyebilmesi için yerel örnek veriyle (`sample_data.json`) tam işlevsel çalışır.

---

## Mimari: Birlikte Çalışan 3 Temel Parça

1. **Kullanıcı Arayüzü:** `pywebview` tabanlı masaüstü sohbet penceresi, etkileşimli onay kartları ve `win11toast` Windows 11 bildirimleri (`timesheet_gui.pyw`).
2. **Yapay Zekâ Katmanı:** `google-genai` SDK üzerinden çalışan `gemini-3.5-flash-lite` modeli; Türkçe doğal dil anlama, kategori eşleştirme ve araç çağırma (function calling).
3. **Veri Katmanı:** Canlı ortamda Retable REST API entegrasyonu; yerel test ve değerlendirme için otomatik oluşan `sample_data.json` Demo Modu.

---

## Kullanılan Kurs Konuları ve Nerede Kullanıldıkları

Bu proje **Context**, **Action** ve **Control** alanlarının üçünü birden uygulamalı olarak birleştirir:

| Kurs Alanı | Kullanılan Teknik | Projede Nerede Kullanıldı? |
| :--- | :--- | :--- |
| **Context** | Dinamik Sistem Prompt'u & Context Engineering | `timesheet_gui.pyw` (`init_agent`): Bugünün tarihi, yakın Türkiye resmi tatilleri ve geçerli kategori listeleri çalışma anında prompt'a enjekte edilir. |
| **Context** | Few-Shot Negatif Örnekler | `timesheet_gui.pyw` & `eval/run_eval.py`: Eksik bilgi (saat, çalışma yeri veya görev tipi yokken) durumunda modelin tahmin yapmadan soru sorması için somut örnekler eklendi. |
| **Action** | Araç Çağırma (Function Calling / Tools) | `timesheet_gui.pyw`: `get_timesheet_entries`, `add_timesheet_row`, `update_timesheet_row` ve `delete_timesheet_row` araçlarıyla tam okuma/yazma döngüsü kuruldu. |
| **Action** | Çok Adımlı Ajan Döngüsü | Güncelleme ve silme isteklerinde ajan önce okuma aracını çağırır, gerçek `row_id` değerini doğrular ve ardından onay taslağı üretir. |
| **Control** | İnsan Onayı (Human-in-the-Loop) & Guardrails | Yazma araçları (`WRITE_TOOLS`) otomatik çalıştırılmaz; kullanıcı onayı ve mükerrer tarih kontrolü (`_check_duplicate_dates`) zorunludur. |
| **Control** | Observability (İzlenebilirlik) | `agent.log` (dönen dosya logları) ile tüm başlangıç durumları, API hataları, yeniden denemeler ve hatırlatıcı tetiklemeleri kaydedilir. |
| **Control** | Otomatik Değerlendirme (Evaluation) | `eval/run_eval.py`: 12 kritik Türkçe senaryoyla doğruluk ve gecikme ölçümü yapılır; sonuçlar `eval/REPORT.md` dosyasına yazılır. |

---

## Hızlı Başlangıç (Demo Modu — Retable Hesabı Gerekmez)

Uygulama API anahtarlarının güvenliği için yerel bilgisayarda çalışır. Retable hesabı olmadan tüm özellikleri iki yoldan biriyle deneyebilirsiniz:

### Seçenek 1: Hazır Windows Uygulaması (Önerilen — Python Gerekmez)
1. Sağ menüdeki **Releases** bölümünden `TimesheetAgent-Windows.zip` dosyasını indirip klasöre çıkarın.
2. Klasördeki `.env.example` dosyasının adını `.env` olarak değiştirin ve içine ücretsiz [Google AI Studio](https://aistudio.google.com/) üzerinden aldığınız `GEMINI_API_KEY` anahtarını yapıştırın:
   ```env
   GEMINI_API_KEY=buraya_kendi_gemini_api_anahtarinizi_yazin
   GEMINI_MODEL=gemini-3.5-flash-lite
   DEMO_MODE=true
   ```
3. `TimesheetAgent.exe` dosyasına çift tıklayın. Uygulama üst barda **🧪 Demo Modu** etiketiyle açılır ve yerel örnek kayıtlarla (`sample_data.json`) hemen kullanıma hazır hâle gelir.

### Seçenek 2: Kaynak Koddan Çalıştırma (Geliştiriciler İçin)
```powershell
git clone https://github.com/BerkanDemirci/TimesheetAgent.git
cd TimesheetAgent
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```
Ardından `.env.example` dosyasını `.env` olarak kopyalayıp `GEMINI_API_KEY` alanını doldurun ve başlatın:
```powershell
.\.venv\Scripts\python.exe .\timesheet_gui.pyw --demo
```

---

## Canlı Retable Modu ve Hatırlatıcı Komutları (Opsiyonel)

* **Canlı Retable bağlantısı:** `.env` dosyasında `DEMO_MODE=false` yapıp kendi `RETABLE_API_KEY`, tablo ve kolon ID alanlarınızı doldurmanız yeterlidir.
* **16:00 Windows Hatırlatıcısını Kurma / Kaldırma / Test Etme:**
  ```powershell
  .\.venv\Scripts\python.exe .\timesheet_gui.pyw --kur
  .\.venv\Scripts\python.exe .\timesheet_gui.pyw --test-reminder
  .\.venv\Scripts\python.exe .\timesheet_gui.pyw --kaldir
  ```
* **Bağımsız Windows `.exe` Paketleme:**
  ```powershell
  .\build.ps1
  ```

---

## Ölçüm ve Değerlendirme Sonuçları (Evaluation)

Uygulamanın doğruluğunu ölçmek için sabit referans tarihli (`23/12/2026`, Çarşamba) **12 senaryoluk** otomatik test seti (`eval/run_eval.py`) kullanıldı. Testler; eksik gün okuma, hafta sonu ve 1 Ocak resmi tatilini atlama, günlük ifadeleri geçerli kategorilere eşleme, eksik bilgi güvenlik kuralları (`TC08–TC10`) ve çok adımlı `row_id` doğrulamasını (`TC11–TC12`) kapsar.

Testi kendi bilgisayarınızda çalıştırmak için:
```powershell
.\.venv\Scripts\python.exe .\eval\run_eval.py --provider gemini
```

### Önce → Sonra Gelişim Tablosu

| Aşama | Model | Başarı | Puan | Ort. Gecikme | Kritik Bulgu |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **v1 Baseline** | `gemini-3.5-flash-lite` | 9/12 | %75.0 | 3706 ms | 3 güvenlik testinde eksik bilgiyi tahmin edip araç çağırdı. |
| **v1 Baseline** | `qwen2.5:7b` (Ollama) | 4/12 | %33.3 | 38691 ms | Yüksek gecikme ve tarih/tatil hataları. |
| **v2 (Enum + Kural)** | `qwen2.5:7b` (Ollama) | 5/12 | %41.7 | 35014 ms | ~35 sn gecikme ve düşük doğruluk nedeniyle mimariden çıkarıldı. |
| **v3 (Final)** | `gemini-3.5-flash-lite` | **11/12** | **%91.7** | **1224 ms** | Few-shot örnekler + docstring uyarısı + `429` retry ile tüm güvenlik ve `row_id` testleri geçti. |

* **Not (`TC03_add_today`):** Final testte başarısız görünen tek senaryoda model `tarihler=[]` döndürmüştür. Canlı `timesheet_gui.pyw` içindeki `_normalize_dates([])` fonksiyonu boş tarih listesini otomatik olarak bugüne tamamladığı için gerçek kullanımda hata oluşmamaktadır.
* **Veriyle Alınan Sadeleştirme Kararı:** Yerel Ollama (`qwen2.5:7b`) desteği, ölçüm sonuçlarındaki ~35 saniyelik gecikme ve %41.7 doğruluk nedeniyle çıkarılarak ürün tek model (**Google Gemini**) üzerinde sadeleştirilmiştir.

---

## Proje Yapısı

```text
TimesheetAgent/
├── timesheet_gui.pyw   # Ana masaüstü uygulaması, ajan araçları ve 16:00 hatırlatıcı
├── requirements.txt    # Python bağımlılıkları
├── .env.example        # Boş ortam değişkeni şablonu (gerçek anahtar içermez)
├── .gitignore          # .env, loglar ve yerel örnek veriyi Git dışında tutar
├── build.ps1           # Windows .exe paketleme betiği
├── INTENT.md           # Proje amacı, hedef kitle ve başarı ölçütleri
├── PROGRESS.md         # Faz bazlı geliştirme günlüğü ve alınan kararlar
├── AGENTS.md           # Yapay zekâ ajan çalışma ve güvenlik kuralları
├── README.md           # Bu belge
└── eval/
    ├── run_eval.py     # 12 senaryoluk otomatik değerlendirme betiği
    ├── REPORT.md       # Ayrıntılı değerlendirme raporu
    └── results.json    # Ham test sonuçları
```

---

## Güvenlik ve Gizlilik
* Gerçek API anahtarları ve Retable ID'leri yalnızca commit edilmeyen yerel `.env` dosyasında tutulur.
* Depoda hiçbir şirket, müşteri veya gerçek kişisel çalışma verisi yer almaz; tüm testler ve Demo Modu anonim örnek verilerle çalışır.
