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

## Mimari ve Araç Seçim Gerekçeleri

Uygulama birbirine gevşek bağlı **4 bileşenden** oluşur: masaüstü arayüz (`pywebview`), yapay zekâ ajan/araç katmanı (`google-genai`), veri katmanı (Retable REST API / yerel `sample_data.json`) ve izleme/değerlendirme katmanı (`agent.log` + `eval/run_eval.py`).

| Teknoloji / Araç | Projede Rolü | Neden Bu Araç Seçildi? |
| :--- | :--- | :--- |
| **`google-genai` (`gemini-3.5-flash-lite`)** | Türkçe doğal dil anlama ve yapılandırılmış araç çağırma (function calling) | Güncel resmi SDK üzerinden düşük gecikme (**1.2 sn**), yüksek Türkçe doğruluk (**%91.7**) ve ücretsiz geliştirme kotası sunar. Yerel Ollama (`qwen2.5:7b`) ile yapılan karşılaştırmalı ölçümde (~35 sn gecikme, %41.7 doğruluk) açık ara daha verimli olduğu kanıtlanmıştır. |
| **`pywebview` + PyInstaller (`.exe`)** | Yerel masaüstü sohbet arayüzü ve tek paket dağıtım | API anahtarları statik bir web sitesinde güvenle tutulamayacağı için yerel çalışma mimarisi seçildi. `pywebview`, Electron gibi ağır çözümlere kıyasla hafif HTML/JS arayüzü sunar; PyInstaller ise Python kurulu olmayan Windows kullanıcılarının tek tıkla çalıştırmasını sağlar. |
| **Retable REST API + Yerel `Demo Modu`** | Canlı veri kalıcılığı ve sıfır kurulumlu test ortamı | Gerçek iş akışı Retable tablosuna dayanır; ancak herkese açık depoyu inceleyenlerin kendi API anahtarı olmadan tüm CRUD akışlarını deneyebilmesi için aynı arayüzü kullanan yerel `sample_data.json` katmanı tasarlandı. |
| **`holidays` + `win11toast` + CLI Modu** | Resmi tatil filtresi ve 16:00 Windows 11 hatırlatıcısı | Tarih ve resmi tatil kuralları LLM'in hafızasına bırakılmayıp deterministik `holidays` kütüphanesiyle garanti altına alındı. `--reminder` modu GUI ve AI kütüphanelerini hiç yüklemeden çalışarak arka plan kaynak tüketimini minimumda tutar. |
| **Özel `eval/run_eval.py` Harness** | 12 senaryoluk otomatik puanlama ve regresyon testi | Prompt, araç şeması veya model değişikliklerinin doğruluğu ve gecikmeyi nasıl etkilediğini tahmine bırakmadan ölçmek için sabit referans tarihli deterministik bir test paketi kuruldu. |

---

## Kullanılan Kurs Konuları ve Nerede Kullanıldıkları

Bu proje **Context**, **Action** ve **Control** alanlarının üçünü birden kapsar ve **Control (Otomatik Değerlendirme & Guardrails)** alanını derinlemesine uygular:

| Kurs Alanı | Kullanılan Teknik | Projede Nerede Kullanıldı? |
| :--- | :--- | :--- |
| **Context** | Dinamik Sistem Prompt'u & Context Engineering | `timesheet_gui.pyw` (`init_agent`): Bugünün tarihi, yakın Türkiye resmi tatilleri ve geçerli kategori listeleri çalışma anında prompt'a enjekte edilir. |
| **Context** | Few-Shot Negatif Örnekler | `timesheet_gui.pyw` & `eval/run_eval.py`: Eksik bilgi (saat, çalışma yeri veya görev tipi yokken) durumunda modelin tahmin yapmadan soru sorması için somut örnekler eklendi. |
| **Action** | Araç Çağırma (Function Calling / Tools) | `timesheet_gui.pyw`: `get_timesheet_entries`, `add_timesheet_row`, `update_timesheet_row` ve `delete_timesheet_row` araçlarıyla tam okuma/yazma döngüsü kuruldu. |
| **Action** | Çok Adımlı Ajan Döngüsü | Güncelleme ve silme isteklerinde ajan önce okuma aracını çağırır, gerçek `row_id` değerini doğrular ve ardından onay taslağı üretir. |
| **Control *(Derinlemesine)*** | İnsan Onayı (Human-in-the-Loop) & Guardrails | Yazma araçları (`WRITE_TOOLS`) otomatik çalıştırılmaz; kullanıcı onayı ve mükerrer tarih kontrolü (`_check_duplicate_dates`) zorunludur. |
| **Control *(Derinlemesine)*** | Observability (İzlenebilirlik) | `agent.log` (dönen dosya logları) ile tüm başlangıç durumları, API hataları, yeniden denemeler ve hatırlatıcı tetiklemeleri kaydedilir. |
| **Control *(Derinlemesine)*** | Puan Üreten Evaluation Harness | `eval/run_eval.py`: 12 kritik Türkçe senaryoyla doğruluk ve gecikme ölçümü yapılır; ham sonuçlar `eval/results.json`, özet rapor `eval/REPORT.md` dosyasına yazılır. |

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
git clone [https://github.com/BerkanDemirci/TimesheetAgent.git](https://github.com/BerkanDemirci/TimesheetAgent.git)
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

## Derinlemesine Alan: Control & Evaluation Harness

Projenin mühendislik derinliği, yapay zekâ davranışını üretim öncesinde doğrulayan **12 senaryoluk otomatik değerlendirme harness'ı (`eval/run_eval.py`)** üzerine kuruludur. Test paketi sabit referans tarihiyle (`23/12/2026`, Çarşamba) şu 4 risk grubunu puanlar:
1. **Okuma ve Analiz:** Eksik iş günlerini ve toplam saatleri doğru hesaplama.
2. **Takvim ve Kategori Eşleme:** Hafta sonu ve 1 Ocak resmi tatilini atlama; serbest Türkçe ifadeleri geçerli kategorilere (`enum`) eşleme.
3. **Güvenlik / Varsayım Önleme (`TC08–TC10`):** Saat, çalışma yeri veya görev tipi eksik olduğunda araç çağırmayıp kullanıcıya soru sorma.
4. **Çok Adımlı `row_id` Doğrulama (`TC11–TC12`):** Güncelleme/silme öncesinde mutlaka okuma aracıyla gerçek satır kimliğini doğrulama.

Testi kendi bilgisayarınızda çalıştırmak için:
```powershell
.\.venv\Scripts\python.exe .\eval\run_eval.py --provider gemini
```

### Önce → Sonra Gelişim Tablosu

| Aşama | Model | Başarı | Puan | Ort. Gecikme | Kritik Bulgu ve Uygulanan Mühendislik Müdahalesi |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **v1 Baseline** | `gemini-3.5-flash-lite` | 9/12 | %75.0 | 3706 ms | 3 güvenlik testinde (`TC08–TC10`) eksik bilgileri varsayıp yazma aracı çağırdı. |
| **v1 Baseline** | `qwen2.5:7b` (Ollama) | 4/12 | %33.3 | 38691 ms | Şema `enum` kısıtı yoktu; yüksek gecikme ve tarih/tatil hataları görüldü. |
| **v2 (Enum + Kural)** | `qwen2.5:7b` (Ollama) | 5/12 | %41.7 | 35014 ms | `enum` kısıtı kategori hatasını çözdü ancak ~35 sn gecikme nedeniyle mimariden çıkarıldı. |
| **v3 (Final)** | `gemini-3.5-flash-lite` | **11/12** | **%91.7** | **1224 ms** | **Few-shot negatif örnekler + araç docstring uyarısı + `429` retry mekanizması** ile tüm güvenlik ve `row_id` testleri geçti; gecikme 3 kat düştü. |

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
├── INTENT.md           # Proje amacı, hedef kitle, kapsam dışı ve başarı ölçütleri
├── PROGRESS.md         # Mimari plan, faz bazlı geliştirme günlüğü ve kararlar
├── AGENTS.md           # Yapay zekâ ajan çalışma, test ve güvenlik kuralları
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
* Bu proje bağımsız olarak geliştirilmiştir; Retable ile resmî bir bağı yoktur.
