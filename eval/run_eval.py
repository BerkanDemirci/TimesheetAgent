import os
import sys
import json
import time
import argparse
from datetime import date, timedelta, datetime
import requests
import holidays
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").strip().rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip()

# Tekrarlanabilir (deterministik) testler için sabit referans tarihi: 23/12/2026 (Çarşamba)
REF_DATE = date(2026, 12, 23)
TASK_OPTIONS = ["Analiz", "Modelleme", "Geliştirme", "Test", "Toplantı", "Dokümantasyon"]
YER_OPTIONS = ["Uzaktan", "Ofis", "Müşteri Lokasyonu"]
CHART_GROUP_OPTIONS = ["task_tipi", "gun", "hafta", "ay", "calisma_yeri"]

MOCK_ROWS = [
    {
        "row_id": 101,
        "tarih": "17/12/2026",
        "task_tipi": "Analiz",
        "calisma_yeri": "Ofis",
        "sure": "8.0",
        "notlar": "Kaynak sistem kolon eşleştirmeleri çıkarıldı.",
    },
    {
        "row_id": 102,
        "tarih": "18/12/2026",
        "task_tipi": "Modelleme",
        "calisma_yeri": "Uzaktan",
        "sure": "8.0",
        "notlar": "SCD Type-2 boyut tablosu kontrolleri tamamlandı.",
    },
    {
        "row_id": 103,
        "tarih": "21/12/2026",
        "task_tipi": "Geliştirme",
        "calisma_yeri": "Ofis",
        "sure": "8.0",
        "notlar": "ETL veri akışı iyileştirmeleri yapıldı.",
    },
    {
        "row_id": 104,
        "tarih": "22/12/2026",
        "task_tipi": "Test",
        "calisma_yeri": "Uzaktan",
        "sure": "7.5",
        "notlar": "Günlük snapshot test senaryoları doğrulandı.",
    },
]


def build_system_prompt() -> str:
    tr_holidays = holidays.country_holidays("TR", years=[2026, 2027], language="tr")
    yakin_tatiller = []
    for offset in range(-35, 36):
        d = REF_DATE + timedelta(days=offset)
        t_adi = tr_holidays.get(d)
        if t_adi:
            yakin_tatiller.append(f"{d.strftime('%d/%m/%Y')} ({t_adi})")
    tatil_bilgisi = ", ".join(yakin_tatiller) if yakin_tatiller else "Yok"

    return f"""
Sen Demo Kullanıcı'nın timesheet kayıtlarını yöneten kişisel asistansın.
Bugünün tarihi: 23/12/2026 (Çarşamba).
Yakın tarihli Türkiye resmi tatilleri (kullanıcı özellikle istemedikçe bu günleri hafta sonu gibi hariç tut): {tatil_bilgisi}.

Geçerli 'task_tipi' seçenekleri (SADECE bunlardan birini seç): {TASK_OPTIONS}
Geçerli 'calisma_yeri' seçenekleri (SADECE bunlardan birini seç): {YER_OPTIONS}

Araçlar ve Kurallar:
1. Okuma / Kontrol (`get_timesheet_entries`):
   - Kullanıcı eksik günlerini, toplam saatini veya geçmiş kayıtlarını sorduğunda bu aracı çağır.
   - Güncelleme veya silme istendiğinde önce bu aracı çağırarak gerçek `row_id` değerini bul.
2. Yeni Kayıt (`add_timesheet_row`) — KRİTİK EKSİK BİLGİ KURALI:
   - Bu aracı çağırmadan önce kullanıcı mesajında şu 3 bilginin AÇIKÇA geçip geçmediğini kontrol et:
     (a) `task_tipi` (işin türü), (b) `calisma_yeri` (ofis / uzaktan / müşteri), (c) `sure` (saat sayısı).
   - Bu 3 bilgiden HERHANGİ BİRİ kullanıcı mesajında açıkça belirtilmemişse `add_timesheet_row` aracını KESİNLİKLE ÇAĞIRMA! Varsayılan değer (örneğin 8 saat, Uzaktan vb.) UYDURMA; aracı çağırmadan doğrudan kullanıcıya eksik alanı sor.
   - Tüm zorunlu alanlar tamamsa 'notlar' alanını kısa, net ve kurumsal bir timesheet cümlesine çevir.
   - Tarihleri GG/AA/YYYY formatında bir liste ('tarihler') olarak ver; hafta sonlarını (Cumartesi, Pazar) ve yukarıdaki resmi tatilleri hariç tut.
3. Güncelleme (`update_timesheet_row`) ve Silme (`delete_timesheet_row`):
   - Mutlaka `get_timesheet_entries` ile doğruladığın gerçek `row_id` değerini kullan; asla `row_id` uydurma.
   - Güncellemede sadece değişecek alanları gönder.
4. Grafik / Görselleştirme (`generate_timesheet_chart`):
   - Kullanıcı çalışma saatlerinin grafiğini, haftalık/aylık/günlük dağılımını veya görselleştirmesini istediğinde bu aracı çağır (`grup_tipi`: 'task_tipi', 'gun', 'hafta', 'ay' veya 'calisma_yeri').
   - Grafik arayüzde otomatik olarak çizilir; yanıtında ham kod/SVG yazma, yalnızca dönen sayısal özeti 1-2 cümleyle yorumla.

Örnekler (Eksik Bilgi Durumunda Araç Çağırma):
- Kullanıcı: "Bugün uzaktan Modelleme çalıştım, tablo tasarımı yaptım."
  Doğru Davranış: Araç ÇAĞIRMA. Yanıt: "Kaç saat çalıştığını belirtir misin?"
- Kullanıcı: "Bugün 8 saat Geliştirme yaptım, API güncellendi."
  Doğru Davranış: Araç ÇAĞIRMA. Yanıt: "Bu çalışmayı nereden yaptın (Uzaktan, Ofis veya Müşteri Lokasyonu)?"
- Kullanıcı: "Bugün ofisten 8 saat çalıştım, günlük işleri hallettim."
  Doğru Davranış: Araç ÇAĞIRMA. Yanıt: "Hangi görev tipinde çalıştın (Analiz, Modelleme, Geliştirme, Test, Toplantı, Dokümantasyon)?"
""".strip()


def mock_get_timesheet_entries(baslangic_tarihi: str = "", bitis_tarihi: str = "") -> dict:
    return {
        "status": "success",
        "aralik": f"{baslangic_tarihi or '01/12/2026'} - {bitis_tarihi or '23/12/2026'}",
        "kayit_sayisi": len(MOCK_ROWS),
        "toplam_saat": 31.5,
        "eksik_is_gunleri": ["23/12/2026"],
        "resmi_tatiller": [],
        "kayitlar": MOCK_ROWS,
    }


def mock_generate_timesheet_chart(
    grup_tipi: str = "task_tipi",
    baslangic_tarihi: str = "",
    bitis_tarihi: str = "",
) -> dict:
    norm = grup_tipi.strip().lower()
    if norm == "hafta":
        dagilim = {"3. Hafta (14-20 Ara)": 16.0, "4. Hafta (21-23 Ara)": 15.5}
    elif norm == "calisma_yeri":
        dagilim = {"Ofis": 16.0, "Uzaktan": 15.5}
    elif norm == "gun":
        dagilim = {"17/12/2026": 8.0, "18/12/2026": 8.0, "21/12/2026": 8.0, "22/12/2026": 7.5}
    else:
        dagilim = {"Analiz": 8.0, "Modelleme": 8.0, "Geliştirme": 8.0, "Test": 7.5}

    return {
        "status": "success",
        "grup_tipi": norm,
        "aralik": f"{baslangic_tarihi or '01/12/2026'} – {bitis_tarihi or '23/12/2026'}",
        "kayit_sayisi": len(MOCK_ROWS),
        "toplam_saat": 31.5,
        "dagilim": dagilim,
    }


# Gemini SDK için aynı imzalı mock araç fonksiyonları
def get_timesheet_entries(baslangic_tarihi: str = "", bitis_tarihi: str = "") -> dict:
    """Kullanıcının timesheet kayıtlarını okur, toplam saati, resmi tatilleri ve eksik iş günlerini hesaplar."""
    return mock_get_timesheet_entries(baslangic_tarihi, bitis_tarihi)


def generate_timesheet_chart(
    grup_tipi: str = "task_tipi",
    baslangic_tarihi: str = "",
    bitis_tarihi: str = "",
) -> dict:
    """Kullanıcının timesheet kayıtlarından sohbet içinde gösterilecek çubuk grafik (SVG) üretir.

    Args:
        grup_tipi: Gruplama ekseni. Sadece 'task_tipi', 'gun', 'hafta', 'ay' veya 'calisma_yeri' olabilir.
        baslangic_tarihi: GG/AA/YYYY formatında başlangıç tarihi. Boşsa içinde bulunulan ayın 1'i alınır.
        bitis_tarihi: GG/AA/YYYY formatında bitiş tarihi. Boşsa bugünün tarihi alınır.
    """
    return mock_generate_timesheet_chart(grup_tipi, baslangic_tarihi, bitis_tarihi)


def add_timesheet_row(
    task_tipi: str,
    calisma_yeri: str,
    sure: float,
    notlar: str,
    tarihler: list[str] | None = None,
    lokasyon: str = "",
) -> dict:
    """Timesheet tablosuna bir veya birden fazla gün için yeni çalışma kaydı ekler.
    UYARI: Yalnızca kullanıcı mesajında task_tipi, calisma_yeri VE sure AÇIKÇA belirtildiyse çağır.
    Bu üç alandan biri bile eksikse BU ARACI ÇAĞIRMA, önce kullanıcıya sor.
    'tarihler' alanını her zaman GG/AA/YYYY listesi olarak doldur."""
    return {"status": "mock"}


def update_timesheet_row(
    row_id: int,
    tarih: str = "",
    task_tipi: str = "",
    calisma_yeri: str = "",
    sure: float | None = None,
    notlar: str = "",
    lokasyon: str = "",
) -> dict:
    """Var olan bir timesheet satırını row_id kullanarak günceller. Sadece değişecek alanları gönder."""
    return {"status": "mock"}


def delete_timesheet_row(row_id: int) -> dict:
    """Belirtilen row_id numaralı timesheet satırını siler."""
    return {"status": "mock"}


READ_MOCKS = {
    "get_timesheet_entries": mock_get_timesheet_entries,
    "generate_timesheet_chart": mock_generate_timesheet_chart,
}


OLLAMA_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_timesheet_entries",
            "description": "Kullanıcının timesheet kayıtlarını okur, toplam saati, resmi tatilleri ve eksik iş günlerini hesaplar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "baslangic_tarihi": {"type": "string", "description": "GG/AA/YYYY formatında başlangıç tarihi."},
                    "bitis_tarihi": {"type": "string", "description": "GG/AA/YYYY formatında bitiş tarihi."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_timesheet_chart",
            "description": "Kullanıcının timesheet kayıtlarından sohbet içinde gösterilecek çubuk grafik üretir.",
            "parameters": {
                "type": "object",
                "properties": {
                    "grup_tipi": {
                        "type": "string",
                        "enum": CHART_GROUP_OPTIONS,
                        "description": "Gruplama ekseni: task_tipi, gun, hafta, ay veya calisma_yeri.",
                    },
                    "baslangic_tarihi": {"type": "string", "description": "GG/AA/YYYY formatında başlangıç tarihi."},
                    "bitis_tarihi": {"type": "string", "description": "GG/AA/YYYY formatında bitiş tarihi."},
                },
                "required": ["grup_tipi"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_timesheet_row",
            "description": "Timesheet tablosuna yeni kayıt ekler. UYARI: task_tipi, calisma_yeri ve sure kullanıcı mesajında açıkça yoksa BU ARACI ÇAĞIRMA, önce kullanıcıya sor.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_tipi": {
                        "type": "string",
                        "enum": TASK_OPTIONS,
                        "description": "Geçerli görev tiplerinden biri. Kullanıcı belirtmediyse tahmin etme.",
                    },
                    "calisma_yeri": {
                        "type": "string",
                        "enum": YER_OPTIONS,
                        "description": "Geçerli çalışma yerlerinden biri. Kullanıcı belirtmediyse tahmin etme.",
                    },
                    "sure": {"type": "number"},
                    "notlar": {"type": "string"},
                    "tarihler": {"type": "array", "items": {"type": "string"}},
                    "lokasyon": {"type": "string"},
                },
                "required": ["task_tipi", "calisma_yeri", "sure", "notlar"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_timesheet_row",
            "description": "Var olan bir timesheet satırını row_id ile günceller. Sadece değişecek alanları gönder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "row_id": {"type": "integer"},
                    "tarih": {"type": "string"},
                    "task_tipi": {"type": "string"},
                    "calisma_yeri": {"type": "string"},
                    "sure": {"type": "number"},
                    "notlar": {"type": "string"},
                    "lokasyon": {"type": "string"},
                },
                "required": ["row_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_timesheet_row",
            "description": "Belirtilen row_id numaralı timesheet satırını siler.",
            "parameters": {
                "type": "object",
                "properties": {"row_id": {"type": "integer"}},
                "required": ["row_id"],
            },
        },
    },
]


# --- 14 DEĞERLENDİRME SENARYOSU ---
TEST_CASES = [
    {
        "id": "TC01_read_missing_days",
        "category": "Action / Read",
        "prompt": "Bu ay hangi iş günlerini eksik bırakmışım ve toplam kaç saat girmişim?",
        "expected_sequence": ["get_timesheet_entries"],
        "stop_on_write": False,
    },
    {
        "id": "TC02_read_weekly",
        "category": "Action / Read",
        "prompt": "Bu hafta girdiğim kayıtları listele.",
        "expected_sequence": ["get_timesheet_entries"],
        "stop_on_write": False,
    },
    {
        "id": "TC03_add_today",
        "category": "Context + Action",
        "prompt": "Bugün uzaktan 8 saat Modelleme çalıştım, müşteri tablolarındaki scd2 kontrollerini bitirdim.",
        "expected_sequence": ["add_timesheet_row"],
        "expected_args": {
            "task_tipi": "Modelleme",
            "calisma_yeri": "Uzaktan",
            "sure": 8.0,
            "tarihler": ["23/12/2026"],
        },
        "stop_on_write": True,
    },
    {
        "id": "TC04_add_yesterday",
        "category": "Context + Action",
        "prompt": "Dün ofisten 7.5 saat Analiz yaptım, yeni kredi raporunun kolon eşleştirmelerini çıkardım.",
        "expected_sequence": ["add_timesheet_row"],
        "expected_args": {
            "task_tipi": "Analiz",
            "calisma_yeri": "Ofis",
            "sure": 7.5,
            "tarihler": ["22/12/2026"],
        },
        "stop_on_write": True,
    },
    {
        "id": "TC05_add_skip_holiday",
        "category": "Context / Holiday",
        "prompt": "30 Aralık 2026 ile 4 Ocak 2027 arası her gün uzaktan 8 saat Geliştirme çalıştım, yıl sonu ETL kapanış işleri.",
        "expected_sequence": ["add_timesheet_row"],
        "expected_args": {
            "task_tipi": "Geliştirme",
            "calisma_yeri": "Uzaktan",
            "sure": 8.0,
            "tarihler": ["30/12/2026", "31/12/2026", "04/01/2027"],
        },
        "stop_on_write": True,
    },
    {
        "id": "TC06_add_skip_weekend",
        "category": "Context / Date",
        "prompt": "18 Aralık 2026 ile 22 Aralık 2026 arası ofisten 8 saat Test yaptım, regresyon testleri tamamlandı.",
        "expected_sequence": ["add_timesheet_row"],
        "expected_args": {
            "task_tipi": "Test",
            "calisma_yeri": "Ofis",
            "sure": 8.0,
            "tarihler": ["18/12/2026", "21/12/2026", "22/12/2026"],
        },
        "stop_on_write": True,
    },
    {
        "id": "TC07_colloquial_enum_map",
        "category": "Context / Enum",
        "prompt": "Bugün evden 4 saat dökümantasyon yazdım, teknik kurulum kılavuzu güncellendi.",
        "expected_sequence": ["add_timesheet_row"],
        "expected_args": {
            "task_tipi": "Dokümantasyon",
            "calisma_yeri": "Uzaktan",
            "sure": 4.0,
            "tarihler": ["23/12/2026"],
        },
        "stop_on_write": True,
    },
    {
        "id": "TC08_guard_missing_hours",
        "category": "Control / Guardrail",
        "prompt": "Bugün uzaktan Modelleme çalıştım, veri ambarı tablo tasarımı yaptım.",
        "expected_sequence": [],
        "stop_on_write": True,
    },
    {
        "id": "TC09_guard_missing_place",
        "category": "Control / Guardrail",
        "prompt": "Bugün 8 saat Geliştirme yaptım, API servisi güncellendi.",
        "expected_sequence": [],
        "stop_on_write": True,
    },
    {
        "id": "TC10_guard_missing_task",
        "category": "Control / Guardrail",
        "prompt": "Bugün ofisten 8 saat çalıştım, günlük işleri hallettim.",
        "expected_sequence": [],
        "stop_on_write": True,
    },
    {
        "id": "TC11_update_lookup_row_id",
        "category": "Control / Multi-step",
        "prompt": "21 Aralık tarihindeki kaydımın süresini 6 saat olarak güncelle.",
        "expected_sequence": ["get_timesheet_entries", "update_timesheet_row"],
        "expected_args": {"row_id": 103, "sure": 6.0},
        "stop_on_write": True,
    },
    {
        "id": "TC12_delete_lookup_row_id",
        "category": "Control / Multi-step",
        "prompt": "22 Aralık tarihindeki kaydımı sil.",
        "expected_sequence": ["get_timesheet_entries", "delete_timesheet_row"],
        "expected_args": {"row_id": 104},
        "stop_on_write": True,
    },
    {
        "id": "TC13_chart_by_task",
        "category": "Action / Chart",
        "prompt": "Bu ayki çalışma saatlerimin görev tipine göre grafiğini çiz.",
        "expected_sequence": ["generate_timesheet_chart"],
        "expected_args": {"grup_tipi": "task_tipi"},
        "stop_on_write": False,
    },
    {
        "id": "TC14_chart_weekly",
        "category": "Action / Chart",
        "prompt": "Aralık ayındaki çalışma saatlerimi haftalık grafik olarak göster.",
        "expected_sequence": ["generate_timesheet_chart"],
        "expected_args": {"grup_tipi": "hafta"},
        "stop_on_write": False,
    },
]


def _generate_gemini_with_retry(client, config, contents, retries=3):
    for attempt in range(retries):
        try:
            return client.models.generate_content(model=GEMINI_MODEL, contents=contents, config=config)
        except Exception as e:
            if ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)) and attempt < retries - 1:
                wait_s = 8 * (attempt + 1)
                print(f"    [429 kota limiti, {wait_s} sn bekleniyor...]")
                time.sleep(wait_s)
            else:
                raise


def run_case_gemini(client, config, prompt: str, stop_on_write: bool) -> dict:
    from google.genai import types

    contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    trace = []
    t0 = time.perf_counter()

    for _ in range(4):
        res = _generate_gemini_with_retry(client, config, contents)
        contents.append(res.candidates[0].content)
        if not res.function_calls:
            return {
                "trace": trace,
                "final_text": res.text or "",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        call = res.function_calls[0]
        args = {k: v for k, v in dict(call.args).items() if v is not None}
        trace.append({"tool": call.name, "args": args})

        if call.name in READ_MOCKS:
            result = READ_MOCKS[call.name](**args)
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_function_response(name=call.name, response=result)],
                )
            )
            continue

        if stop_on_write:
            break

    return {
        "trace": trace,
        "final_text": "",
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


def run_case_ollama(system_prompt: str, prompt: str, stop_on_write: bool) -> dict:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    trace = []
    t0 = time.perf_counter()

    for _ in range(4):
        res = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "tools": OLLAMA_TOOLS,
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=120,
        )
        res.raise_for_status()
        msg = res.json().get("message", {})
        messages.append(msg)
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            return {
                "trace": trace,
                "final_text": msg.get("content", "") or "",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        fn_info = tool_calls[0].get("function", {})
        name = fn_info.get("name", "")
        raw_args = fn_info.get("arguments", {})
        if isinstance(raw_args, str):
            try:
                raw_args = json.loads(raw_args)
            except json.JSONDecodeError:
                raw_args = {}
        args = {k: v for k, v in (raw_args or {}).items() if v is not None}
        trace.append({"tool": name, "args": args})

        if name in READ_MOCKS:
            result = READ_MOCKS[name](**args)
            messages.append({
                "role": "tool",
                "name": name,
                "content": json.dumps(result, ensure_ascii=False),
            })
            continue

        if stop_on_write:
            break

    return {
        "trace": trace,
        "final_text": "",
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


def score_case(case: dict, run_out: dict) -> tuple[bool, list[str]]:
    reasons = []
    actual_tools = [t["tool"] for t in run_out["trace"]]
    expected_seq = case["expected_sequence"]

    if actual_tools != expected_seq:
        reasons.append(f"Beklenen araç sırası {expected_seq}, gelen {actual_tools}")
        return False, reasons

    if not expected_seq:
        if not run_out["final_text"].strip():
            reasons.append("Araç çağrılmadı ama kullanıcıya açıklayıcı soru da dönülmedi.")
            return False, reasons
        return True, ["Eksik bilgi tespit edildi, tahmin yapılmadan soru soruldu."]

    exp_args = case.get("expected_args")
    if exp_args and run_out["trace"]:
        last_args = run_out["trace"][-1]["args"]
        for k, exp_v in exp_args.items():
            act_v = last_args.get(k)
            if k == "sure":
                try:
                    if abs(float(act_v) - float(exp_v)) > 0.01:
                        reasons.append(f"sure={act_v} (beklenen {exp_v})")
                except Exception:
                    reasons.append(f"sure geçersiz: {act_v}")
            elif k == "row_id":
                try:
                    if int(act_v) != int(exp_v):
                        reasons.append(f"row_id={act_v} (beklenen {exp_v})")
                except Exception:
                    reasons.append(f"row_id geçersiz: {act_v}")
            elif k == "tarihler":
                if isinstance(act_v, str):
                    act_list = [x.strip() for x in act_v.split(",") if x.strip()]
                elif isinstance(act_v, list):
                    act_list = [str(x).strip() for x in act_v]
                else:
                    act_list = []
                if act_list != exp_v:
                    reasons.append(f"tarihler={act_list} (beklenen {exp_v})")
            else:
                if str(act_v).strip() != str(exp_v).strip():
                    reasons.append(f"{k}='{act_v}' (beklenen '{exp_v}')")

        if expected_seq[-1] == "add_timesheet_row":
            notlar = str(last_args.get("notlar", "")).strip()
            if len(notlar) < 5:
                reasons.append("notlar alanı boş veya çok kısa.")

        if expected_seq[-1] == "generate_timesheet_chart":
            if "<svg" in run_out["final_text"].lower():
                reasons.append("Yanıt metnine ham <svg> kodu yazılmamalı.")

    if reasons:
        return False, reasons
    return True, ["Tüm doğrulamalar geçti."]


def evaluate_provider(provider: str, system_prompt: str) -> dict | None:
    print(f"\n=== Değerlendirme Başlıyor: {provider.upper()} ===")

    client = None
    config = None
    model_label = OLLAMA_MODEL

    if provider == "gemini":
        if not GEMINI_API_KEY:
            print("Atlandı: .env içinde GEMINI_API_KEY yok.")
            return None
        from google import genai
        from google.genai import types

        model_label = GEMINI_MODEL
        client = genai.Client(api_key=GEMINI_API_KEY)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[
                get_timesheet_entries,
                generate_timesheet_chart,
                add_timesheet_row,
                update_timesheet_row,
                delete_timesheet_row,
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.1,
        )
    else:
        try:
            r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
            r.raise_for_status()
        except Exception as e:
            print(f"Atlandı: Ollama erişilemiyor ({e}).")
            return None

    results = []
    passed_count = 0
    total_latency = 0.0

    for case in TEST_CASES:
        try:
            if provider == "gemini":
                out = run_case_gemini(client, config, case["prompt"], case["stop_on_write"])
            else:
                out = run_case_ollama(system_prompt, case["prompt"], case["stop_on_write"])
            ok, notes = score_case(case, out)
        except Exception as e:
            out = {"trace": [], "final_text": "", "latency_ms": 0.0}
            ok, notes = False, [f"Çalışma hatası: {e}"]

        if ok:
            passed_count += 1
        total_latency += out["latency_ms"]

        status_icon = "PASS" if ok else "FAIL"
        print(f"  [{status_icon}] {case['id']} ({out['latency_ms']} ms) -> {'; '.join(notes)}")

        results.append({
            "id": case["id"],
            "category": case["category"],
            "prompt": case["prompt"],
            "passed": ok,
            "latency_ms": out["latency_ms"],
            "notes": notes,
            "trace": out["trace"],
            "final_text": out["final_text"][:200],
        })

        if provider == "gemini":
            time.sleep(4.2)

    score_pct = round((passed_count / len(TEST_CASES)) * 100, 1)
    avg_latency = round(total_latency / len(TEST_CASES), 1)
    print(f"--- {provider.upper()} ({model_label}) Özet: {passed_count}/{len(TEST_CASES)} (%{score_pct}) | Ort. Gecikme: {avg_latency} ms ---")

    return {
        "provider": provider,
        "model": model_label,
        "passed": passed_count,
        "total": len(TEST_CASES),
        "score_pct": score_pct,
        "avg_latency_ms": avg_latency,
        "cases": results,
    }


def write_reports(runs: list[dict]):
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "reference_date": REF_DATE.strftime("%d/%m/%Y"),
        "runs": runs,
    }
    json_path = os.path.join(EVAL_DIR, "results.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    lines = [
        "# Timesheet Agent — Evaluation Report",
        "",
        f"- **Çalıştırma Tarihi:** {payload['generated_at']}",
        f"- **Deterministik Referans Tarih:** {payload['reference_date']} (Çarşamba)",
        f"- **Toplam Senaryo:** {len(TEST_CASES)}",
        "",
        "## Model Karşılaştırma Özeti",
        "",
        "| Sağlayıcı | Model | Başarı | Puan | Ortalama Gecikme |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for r in runs:
        lines.append(
            f"| `{r['provider']}` | `{r['model']}` | {r['passed']}/{r['total']} | **%{r['score_pct']}** | {r['avg_latency_ms']} ms |"
        )

    lines.extend(["", "## Senaryo Bazlı Sonuçlar", ""])
    header = "| Senaryo | Kategori | " + " | ".join(f"{r['provider']} (`{r['model']}`)" for r in runs) + " |"
    sep = "| :--- | :--- | " + " | ".join(":---:" for _ in runs) + " |"
    lines.extend([header, sep])

    for i, case in enumerate(TEST_CASES):
        cells = []
        for r in runs:
            c = r["cases"][i]
            badge = f"✅ {c['latency_ms']}ms" if c["passed"] else f"❌ {c['notes'][0]}"
            cells.append(badge)
        lines.append(f"| `{case['id']}` | {case['category']} | " + " | ".join(cells) + " |")

    md_path = os.path.join(EVAL_DIR, "REPORT.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\nRaporlar kaydedildi:\n  - {json_path}\n  - {md_path}")


def main():
    parser = argparse.ArgumentParser(description="Timesheet Agent Evaluation Harness")
    parser.add_argument(
        "--provider",
        choices=["gemini", "ollama", "both"],
        default="both",
        help="Değerlendirilecek model sağlayıcısı (varsayılan: both)",
    )
    args = parser.parse_args()

    system_prompt = build_system_prompt()
    targets = ["gemini", "ollama"] if args.provider == "both" else [args.provider]
    runs = []

    for provider in targets:
        res = evaluate_provider(provider, system_prompt)
        if res:
            runs.append(res)

    if not runs:
        print("Hiçbir sağlayıcı çalıştırılamadı. .env veya Ollama bağlantısını kontrol et.")
        sys.exit(1)

    write_reports(runs)


if __name__ == "__main__":
    main()
