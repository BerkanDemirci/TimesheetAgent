# Proje Amacı (INTENT) — Timesheet Agent

## 1. Problem: Bu Proje Neden Var?
Her iş günü sonunda Retable tablosuna tek tek tarih, görev tipi, çalışma yeri, süre ve açıklama girmek hem tekrarlayıcı hem de zaman alıcı bir iş. Yoğun günlerde kayıt girmek unutulabiliyor; ay sonuna yaklaşıldığında ise hangi iş günlerinin eksik kaldığını manuel kontrol etmek, toplam saat dağılımını görmek ve toplu bir şekilde timesheet girmek ekstra yük oluşturuyor.

## 2. Kimin İçin?
Günlük çalışma kayıtlarını Retable (veya benzeri tablo araçları) üzerinden tutan profesyoneller ve danışmanlar için geliştirildi. Öncelikli kullanıcı benim; ancak herkese açık örnek veri (Demo Modu) sayesinde aynı ihtiyacı yaşayan herkes kendi bilgisayarında tek komutla deneyebilir.

## 3. Uygulama Ne Yapmalı?
* **Doğal dille kayıt oluşturma:** Günlük Türkçe cümlelerle ("Bugün uzaktan 8 saat Modelleme çalıştım...") tek gün veya birden fazla gün için otomatik timesheet taslağı hazırlamalı.
* **Takvim ve resmi tatil farkındalığı:** Tarih aralıklarında hafta sonlarını ve Türkiye resmi tatillerini (ör. 1 Ocak, 23 Nisan vb.) otomatik olarak hariç tutmalı.
* **Güvenli onay mekanizması (Human-in-the-Loop):** Ekleme, güncelleme veya silme işlemlerini doğrudan tabloya yazmamalı; önce kullanıcıya net bir onay kartı göstermeli ve aynı tarihte mevcut kayıt varsa uyarmalı.
* **Eksik gün ve saat takibi:** "Bu ay hangi günlerim eksik ve toplam kaç saat girmişim?" gibi soruları kayıtları okuyup anında raporlamalı.
* **Sohbet içi görselleştirme (Inline SVG Grafik):** Ek kütüphane bağımlılığı olmadan görev tipine, güne, haftaya, aya veya çalışma yerine göre çalışma saatlerini doğrudan sohbet balonunda çubuk grafik olarak çizmeli.
* **Hatasız güncelleme ve silme:** Değiştirilecek veya silinecek satırın kimliğini (`row_id`) asla tahmin etmemeli, önce mevcut kayıtları okuyup doğrulamalı.
* **Akıllı 16:00 hatırlatıcısı:** Hafta içi her gün saat 16:00'da (bilgisayar o saatte kapalıysa 16:00 sonrasında açıldığı ilk fırsatta) o güne ait kayıt girilmemişse Windows bildirimi göstermeli; hafta sonlarında, resmi tatillerde, saat 16:00 öncesinde veya kayıt zaten girilmişse sessiz kalmalı.
* **Herkes için çalışabilirlik:** Retable API anahtarı olmayan değerlendiriciler ve kullanıcılar için yerel örnek veriyle (`Demo Modu`) tüm özellikleri eksiksiz çalıştırmalı.

## 4. Kapsam Dışında Kalanlar
* Çoklu kullanıcı yönetimi, yönetici onay akışı veya bordro/izin entegrasyonu.
* İnternette herkese açık statik bir web sitesi olarak barındırma (API anahtarlarının güvenliği için uygulama yerel bilgisayarda çalışır).
* Yerel LLM (Ollama) desteği: Geliştirme sürecinde test edildi; ancak 12 senaryoluk ölçümde ortalama ~35 saniye gecikme ve %41.7 doğruluk elde edildiği için günlük kullanıma uygun bulunmayarak kapsam dışına alındı.

## 5. Başarı Ölçütleri (İşe Yaradığını Nasıl Anlarız?)
* Günlük timesheet kaydının tek bir mesaj ve tek onay tıklamasıyla saniyeler içinde tamamlanması.
* Eksik bilgi verildiğinde (saat, çalışma yeri veya görev tipi belirtilmediğinde) asistanın varsayım yapmayıp kullanıcıya soru sorması.
* 14 senaryoluk otomatik değerlendirme test setinde **%90 ve üzeri doğruluk** ile (kota beklemesi hariç) **2 saniyenin altında** ortalama yanıt süresi elde edilmesi.
* Depoyu indiren bir başkasının kendi Retable hesabı olmadan, tek komutla (`--demo`) uygulamayı açıp ekleme, okuma, grafik çizdirme, güncelleme ve silme akışlarının tamamını sorunsuz test edebilmesi.
