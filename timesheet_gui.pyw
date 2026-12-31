import os
import sys
import json
import time
import ctypes
import logging
import subprocess
from html import escape
from datetime import date, datetime, timedelta
from logging.handlers import RotatingFileHandler
import requests
from dotenv import load_dotenv
import holidays

# .env dosyasını (.pyw veya .exe modundan bağımsız) aynı klasörden yükle
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

RESOURCE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
ICON_PATH = os.path.join(RESOURCE_DIR, "app_icon.ico")
if not os.path.exists(ICON_PATH):
    ICON_PATH = os.path.join(BASE_DIR, "app_icon.ico")

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TimesheetAgent.App")
except Exception:
    pass

load_dotenv(os.path.join(BASE_DIR, ".env"))

# --- YEREL LOGLAMA (agent.log) ---
LOG_PATH = os.path.join(BASE_DIR, "agent.log")
logger = logging.getLogger("TimesheetAgent")
logger.setLevel(logging.INFO)
if not logger.handlers:
    try:
        _handler = RotatingFileHandler(
            LOG_PATH, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        )
        _handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S")
        )
        logger.addHandler(_handler)
    except Exception:
        pass


def _handle_uncaught_exception(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    logger.critical("Yakalanmayan uygulama hatası", exc_info=(exc_type, exc_value, exc_tb))
    sys.__excepthook__(exc_type, exc_value, exc_tb)


sys.excepthook = _handle_uncaught_exception

# --- ORTAM DEĞİŞKENLERİ (Hassas bilgi veya gerçek ID kodda tutulmaz) ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
RETABLE_API_KEY = os.getenv("RETABLE_API_KEY", "").strip()
RETABLE_ID = os.getenv("RETABLE_ID", "").strip()
DEFAULT_AD_SOYAD = os.getenv("DEFAULT_AD_SOYAD", "Demo Kullanıcı").strip()
DEFAULT_LOKASYON = os.getenv("DEFAULT_LOKASYON", "İstanbul").strip()

# --demo argümanı varsa, DEMO_MODE=true ise veya RETABLE_API_KEY boşsa otomatik Demo Modu açılır
DEMO_MODE = (
    ("--demo" in sys.argv)
    or (os.getenv("DEMO_MODE", "").strip().lower() in ("1", "true", "yes"))
    or (not RETABLE_API_KEY)
)
DEMO_DATA_PATH = os.path.join(BASE_DIR, "sample_data.json")

TASK_NAME = "RetableTimesheetHatirlatici"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

REF_TABLES = {
    "proje_ekibi": os.getenv("RETABLE_REF_EKIP_ID", "").strip(),
    "task_tipi": os.getenv("RETABLE_REF_TASK_ID", "").strip(),
    "calisma_yeri": os.getenv("RETABLE_REF_YER_ID", "").strip(),
}

COLUMN_MAP = {
    "ad_soyad": os.getenv("RETABLE_COL_AD_SOYAD", "").strip(),
    "tarih": os.getenv("RETABLE_COL_TARIH", "").strip(),
    "task_tipi": os.getenv("RETABLE_COL_TASK_TIPI", "").strip(),
    "calisma_yeri": os.getenv("RETABLE_COL_CALISMA_YERI", "").strip(),
    "sure": os.getenv("RETABLE_COL_SURE", "").strip(),
    "notlar": os.getenv("RETABLE_COL_NOTLAR", "").strip(),
    "lokasyon": os.getenv("RETABLE_COL_LOKASYON", "").strip(),
}

REVERSE_COL_MAP = {v: k for k, v in COLUMN_MAP.items() if v}

_HOLIDAY_CACHE: dict[int, holidays.HolidayBase] = {}


def _get_tr_holiday_name(d: date) -> str | None:
    if d.year not in _HOLIDAY_CACHE:
        _HOLIDAY_CACHE[d.year] = holidays.country_holidays("TR", years=[d.year], language="tr")
    return _HOLIDAY_CACHE[d.year].get(d)


# --- DEMO MODU VERİ YÖNETİMİ (sample_data.json) ---

DEMO_TASK_OPTIONS = ["Analiz", "Modelleme", "Geliştirme", "Test", "Toplantı", "Dokümantasyon"]
DEMO_YER_OPTIONS = ["Uzaktan", "Ofis", "Müşteri Lokasyonu"]


def _seed_demo_rows() -> list[dict]:
    """Değerlendiricilerin hemen test edebilmesi için içinde bulunulan aya ait örnek kayıtlar üretir."""
    bugun = date.today()
    start_d = bugun.replace(day=1)
    workdays = []
    cur = start_d
    while cur < bugun:
        if cur.weekday() < 5 and not _get_tr_holiday_name(cur):
            workdays.append(cur)
        cur += timedelta(days=1)

    sample_templates = [
        ("Modelleme", "Uzaktan", "8.0", "Veri ambarı boyut tabloları ve tarihçe (SCD Type-2) kontrolleri tamamlandı."),
        ("Geliştirme", "Ofis", "8.0", "ETL veri akışı performans iyileştirmeleri ve indeks düzenlemeleri yapıldı."),
        ("Analiz", "Uzaktan", "7.5", "Yeni raporlama gereksinimleri için kaynak sistem kolon eşleştirmeleri çıkarıldı."),
        ("Test", "Ofis", "8.0", "Günlük snapshot yükleme senaryoları ve kenar durum testleri doğrulandı."),
        ("Dokümantasyon", "Uzaktan", "8.0", "Veri sözlüğü ve tablo dönüşüm kuralları teknik dokümanı güncellendi."),
    ]

    selected_days = workdays[:-2] if len(workdays) > 3 else workdays[:-1]
    rows = []
    for idx, d in enumerate(selected_days, start=1):
        task, yer, sure, not_metni = sample_templates[(idx - 1) % len(sample_templates)]
        rows.append({
            "row_id": 100 + idx,
            "ad_soyad": DEFAULT_AD_SOYAD,
            "tarih": d.strftime("%d/%m/%Y"),
            "task_tipi": task,
            "calisma_yeri": yer,
            "sure": sure,
            "notlar": not_metni,
            "lokasyon": DEFAULT_LOKASYON,
        })
    return rows


def _load_demo_rows() -> list[dict]:
    if not os.path.exists(DEMO_DATA_PATH):
        rows = _seed_demo_rows()
        _save_demo_rows(rows)
        return rows
    try:
        with open(DEMO_DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        logger.exception("sample_data.json okunamadı, yeniden oluşturuluyor.")
        rows = _seed_demo_rows()
        _save_demo_rows(rows)
        return rows


def _save_demo_rows(rows: list[dict]):
    with open(DEMO_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


# --- HAFİF HATIRLATICI MODU (webview ve genai yüklenmeden çalışır) ---

def _get_pythonw_path() -> str:
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw if os.path.exists(pythonw) else sys.executable


def _has_today_entry() -> bool:
    bugun_str = date.today().strftime("%d/%m/%Y")
    if DEMO_MODE:
        return any(
            r.get("ad_soyad") == DEFAULT_AD_SOYAD and r.get("tarih") == bugun_str
            for r in _load_demo_rows()
        )

    if not RETABLE_API_KEY or not RETABLE_ID:
        logger.warning("Hatırlatıcı kontrolü atlandı: RETABLE_API_KEY veya RETABLE_ID eksik.")
        return False

    url = f"https://api.retable.io/v1/public/retable/{RETABLE_ID}/data"
    try:
        res = requests.get(url, headers={"ApiKey": RETABLE_API_KEY}, timeout=10)
        res.raise_for_status()
        for row in res.json().get("data", {}).get("rows", []):
            ad_val = ""
            tarih_val = ""
            for col in row.get("columns", []):
                cid = col.get("column_id")
                val = col.get("cell_value")
                if cid == COLUMN_MAP["ad_soyad"] and val is not None:
                    ad_val = str(val).strip()
                elif cid == COLUMN_MAP["tarih"] and val is not None:
                    tarih_val = str(val).strip()
            if ad_val == DEFAULT_AD_SOYAD and tarih_val == bugun_str:
                return True
        return False
    except Exception:
        logger.exception("Hatırlatıcı Retable kontrol hatası")
        return False


def _run_reminder_cli(args: list[str]):
    from win11toast import toast

    icon_kw = {"icon": ICON_PATH} if os.path.exists(ICON_PATH) else {}
    logger.info("CLI modu çalıştırıldı: %s", " ".join(args))

    if "--kur" in args:
        if getattr(sys, "frozen", False):
            tr_cmd = f'"{sys.executable}" --reminder'
        else:
            tr_cmd = f'"{_get_pythonw_path()}" "{os.path.abspath(__file__)}" --reminder'

        subprocess.run(
            [
                "schtasks", "/create",
                "/tn", TASK_NAME,
                "/tr", tr_cmd,
                "/sc", "WEEKLY",
                "/d", "MON,TUE,WED,THU,FRI",
                "/st", "16:00",
                "/f",
            ],
            check=True,
            creationflags=NO_WINDOW,
        )
        try:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    '$s = New-ScheduledTaskSettingsSet '
                    '-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable; '
                    f'Set-ScheduledTask -TaskName "{TASK_NAME}" -Settings $s',
                ],
                check=True,
                creationflags=NO_WINDOW,
            )
            logger.info("Zamanlanmış görev kuruldu (StartWhenAvailable=True): %s -> %s", TASK_NAME, tr_cmd)
        except Exception:
            logger.exception("StartWhenAvailable ayarı uygulanamadı, temel görev aktif.")

        toast(
            "Hatırlatıcı Kuruldu",
            "Hafta içi 16:00'da (veya sonrasında bilgisayar açıldığında) kontrol edilecek.",
            app_id="Timesheet Agent",
            **icon_kw,
        )
        return

    if "--kaldir" in args:
        subprocess.run(
            ["schtasks", "/delete", "/tn", TASK_NAME, "/f"],
            check=True,
            creationflags=NO_WINDOW,
        )
        logger.info("Zamanlanmış görev kaldırıldı: %s", TASK_NAME)
        toast(
            "Hatırlatıcı Kaldırıldı",
            "Zamanlanmış görev silindi.",
            app_id="Timesheet Agent",
            **icon_kw,
        )
        return

    if "--test-reminder" in args:
        should_notify = True
    else:
        now = datetime.now()
        if now.weekday() >= 5:
            logger.info("Hafta sonu (kaçırılan görev), bildirim göstermeden kapandı.")
            return
        if now.hour < 16:
            logger.info("Saat 16:00'dan önce (kaçırılan görev), bildirim göstermeden kapandı.")
            return
        tatil_adi = _get_tr_holiday_name(now.date())
        if tatil_adi:
            logger.info("Resmi tatil (%s), hatırlatıcı bildirim göstermeden kapandı.", tatil_adi)
            return
        if _has_today_entry():
            logger.info("Bugün için kayıt zaten mevcut, bildirim gösterilmedi.")
            return
        should_notify = True

    if should_notify:
        logger.info("Hatırlatma bildirimi gösteriliyor.")
        result = toast(
            "Bugünün kaydını henüz girmedin",
            "Saat 16:00 oldu. Timesheet girişini şimdi tamamlayabilirsin.",
            app_id="Timesheet Agent",
            buttons=["Uygulamayı Aç", "Daha Sonra"],
            duration="long",
            **icon_kw,
        )
        logger.info("Bildirim dönüş sonucu: %r", result)

        if isinstance(result, dict) and "arguments" in result:
            arg_str = str(result.get("arguments", ""))
            if "Daha Sonra" not in arg_str:
                logger.info("Kullanıcı bildirimden Agent'ı açtı.")
                if getattr(sys, "frozen", False):
                    os.startfile(sys.executable)
                else:
                    subprocess.Popen(
                        [_get_pythonw_path(), os.path.abspath(__file__)],
                        cwd=BASE_DIR,
                        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
                    )


if __name__ == "__main__" and any(f in sys.argv for f in ("--reminder", "--test-reminder", "--kur", "--kaldir")):
    try:
        _run_reminder_cli(sys.argv[1:])
    except Exception:
        logger.exception("CLI modu sırasında hata oluştu")
        raise
    sys.exit(0)


# --- ANA GUI KÜTÜPHANELERİ ---

os.environ["PYTHONNET_RUNTIME"] = "netfx"
try:
    import pythonnet
    pythonnet.load("netfx")
except Exception:
    logger.exception("pythonnet netfx yükleme uyarısı")

import webview
from google import genai
from google.genai import types, errors

EKIP_MAP: dict[str, int] = {}
TASK_MAP: dict[str, int] = {}
YER_MAP: dict[str, int] = {}


def load_reference_map(table_id: str) -> dict:
    url = f"https://api.retable.io/v1/public/retable/{table_id}/data"
    headers = {"ApiKey": RETABLE_API_KEY}
    res = requests.get(url, headers=headers, timeout=10)
    res.raise_for_status()
    mapping = {}
    for row in res.json().get("data", {}).get("rows", []):
        row_id = row.get("row_id")
        cols = row.get("columns", [])
        if cols and cols[0].get("cell_value"):
            mapping[str(cols[0]["cell_value"]).strip()] = row_id
    return mapping


def _fetch_user_rows() -> list[dict]:
    if DEMO_MODE:
        return [r for r in _load_demo_rows() if r.get("ad_soyad") == DEFAULT_AD_SOYAD]

    url = f"https://api.retable.io/v1/public/retable/{RETABLE_ID}/data"
    headers = {"ApiKey": RETABLE_API_KEY}
    res = requests.get(url, headers=headers, timeout=15)
    res.raise_for_status()
    rows = res.json().get("data", {}).get("rows", [])

    ad_id_str = str(EKIP_MAP.get(DEFAULT_AD_SOYAD, ""))
    user_rows = []

    for row in rows:
        parsed = {"row_id": row.get("row_id")}
        for col in row.get("columns", []):
            key = REVERSE_COL_MAP.get(col.get("column_id"))
            if key:
                val = col.get("cell_value")
                parsed[key] = str(val).strip() if val is not None else ""

        ad_val = parsed.get("ad_soyad", "")
        if ad_val == DEFAULT_AD_SOYAD or (ad_id_str and ad_val == ad_id_str):
            user_rows.append(parsed)

    return user_rows


def _parse_tr_date(date_str: str) -> date | None:
    try:
        return datetime.strptime(date_str.strip(), "%d/%m/%Y").date()
    except Exception:
        return None


def _normalize_dates(tarihler) -> list[str]:
    if not tarihler:
        return [date.today().strftime("%d/%m/%Y")]
    if isinstance(tarihler, str):
        return [t.strip() for t in tarihler.split(",") if t.strip()]
    return [str(t).strip() for t in tarihler if str(t).strip()]


def _check_duplicate_dates(tarihler) -> list[str]:
    try:
        user_rows = _fetch_user_rows()
    except Exception:
        logger.exception("Mükerrer tarih kontrolü sırasında okuma hatası")
        return []

    by_date: dict[str, list[dict]] = {}
    for r in user_rows:
        t = r.get("tarih", "")
        if t:
            by_date.setdefault(t, []).append(r)

    warnings = []
    for t in _normalize_dates(tarihler):
        if t in by_date:
            toplam = 0.0
            for r in by_date[t]:
                try:
                    toplam += float(str(r.get("sure", "0")).replace(",", "."))
                except ValueError:
                    pass
            warnings.append(
                f"{t} tarihinde zaten {len(by_date[t])} kaydın var (toplam {toplam:.1f} saat). Onaylarsan yeni satır eklenir."
            )
    return warnings


# --- INLINE SVG GRAFİK ÜRETİCİ (Ek kütüphane gerektirmez) ---

def _build_bar_chart_svg(
    title: str,
    subtitle: str,
    items: list[tuple[str, float]],
    total_hours: float,
) -> str:
    palette = ["#a8c7fa", "#9b72cb", "#81c995", "#fdd663", "#f28b82", "#78d9ec"]
    width = 640
    label_x = 16
    bar_x = 175
    bar_max_w = 345
    row_h = 34
    top_pad = 62
    bottom_pad = 16
    height = top_pad + len(items) * row_h + bottom_pad

    max_val = max((v for _, v in items), default=1.0) or 1.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{escape(title)}">',
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="#1e1f20" stroke="#3c4043" stroke-width="1"/>',
        f'  <text x="{label_x}" y="27" fill="#e3e3e3" font-size="14" font-weight="600" font-family="Segoe UI, sans-serif">{escape(title)}</text>',
        f'  <text x="{label_x}" y="45" fill="#9aa0a6" font-size="11.5" font-family="Segoe UI, sans-serif">{escape(subtitle)}</text>',
        f'  <text x="{width - 16}" y="31" text-anchor="end" fill="#a8c7fa" font-size="12.5" font-weight="600" font-family="Segoe UI, sans-serif">Toplam: {total_hours:.1f} saat</text>',
        f'  <line x1="{label_x}" y1="54" x2="{width - 16}" y2="54" stroke="#2c2d2f" stroke-width="1"/>',
    ]

    for idx, (raw_label, val) in enumerate(items):
        y = top_pad + idx * row_h
        label = raw_label if len(raw_label) <= 20 else raw_label[:19] + "…"
        bar_w = max(4.0, (val / max_val) * bar_max_w)
        pct = (val / total_hours * 100.0) if total_hours > 0 else 0.0
        color = palette[idx % len(palette)]

        parts.append(
            f'  <text x="{label_x}" y="{y + 18}" fill="#e3e3e3" font-size="12.5" font-family="Segoe UI, sans-serif">{escape(label)}</text>'
        )
        parts.append(
            f'  <rect x="{bar_x}" y="{y + 6}" width="{bar_max_w}" height="16" rx="5" fill="#161718"/>'
        )
        parts.append(
            f'  <rect x="{bar_x}" y="{y + 6}" width="{bar_w:.1f}" height="16" rx="5" fill="{color}"/>'
        )
        parts.append(
            f'  <text x="{bar_x + bar_max_w + 10}" y="{y + 18}" fill="#e3e3e3" font-size="12" font-family="Segoe UI, sans-serif">{val:.1f} sa <tspan fill="#9aa0a6">({pct:.0f}%)</tspan></text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


# --- AGENT ARAÇLARI ---

def get_timesheet_entries(baslangic_tarihi: str = "", bitis_tarihi: str = "") -> dict:
    """Kullanıcının timesheet kayıtlarını okur, toplam saati, resmi tatilleri ve eksik iş günlerini hesaplar.

    Args:
        baslangic_tarihi: GG/AA/YYYY formatında başlangıç tarihi. Boşsa içinde bulunulan ayın 1'i alınır.
        bitis_tarihi: GG/AA/YYYY formatında bitiş tarihi. Boşsa bugünün tarihi alınır.
    """
    bugun = date.today()
    start_d = _parse_tr_date(baslangic_tarihi) if baslangic_tarihi else bugun.replace(day=1)
    end_d = _parse_tr_date(bitis_tarihi) if bitis_tarihi else bugun

    if not start_d or not end_d:
        return {"status": "error", "message": "Tarihler GG/AA/YYYY formatında olmalıdır."}

    try:
        user_rows = _fetch_user_rows()
    except Exception as e:
        logger.exception("get_timesheet_entries okuma hatası")
        return {"status": "error", "message": f"Kayıtlar okunamadı: {e}"}

    filtered = []
    logged_dates = set()
    toplam_saat = 0.0

    for r in user_rows:
        d = _parse_tr_date(r.get("tarih", ""))
        if d and start_d <= d <= end_d:
            logged_dates.add(d)
            try:
                toplam_saat += float(str(r.get("sure", "0")).replace(",", "."))
            except ValueError:
                pass
            filtered.append({
                "row_id": r["row_id"],
                "tarih": r.get("tarih", ""),
                "task_tipi": r.get("task_tipi", ""),
                "calisma_yeri": r.get("calisma_yeri", ""),
                "sure": r.get("sure", ""),
                "notlar": r.get("notlar", ""),
            })

    filtered.sort(key=lambda x: (_parse_tr_date(x["tarih"]) or date.min, x["row_id"]))

    check_end = min(end_d, bugun)
    eksik_is_gunleri = []
    resmi_tatiller = []
    cur = start_d
    while cur <= check_end:
        tatil_adi = _get_tr_holiday_name(cur)
        if tatil_adi:
            resmi_tatiller.append(f"{cur.strftime('%d/%m/%Y')} ({tatil_adi})")
        elif cur.weekday() < 5 and cur not in logged_dates:
            eksik_is_gunleri.append(cur.strftime("%d/%m/%Y"))
        cur += timedelta(days=1)

    return {
        "status": "success",
        "aralik": f"{start_d.strftime('%d/%m/%Y')} - {end_d.strftime('%d/%m/%Y')}",
        "kayit_sayisi": len(filtered),
        "toplam_saat": round(toplam_saat, 2),
        "eksik_is_gunleri": eksik_is_gunleri,
        "resmi_tatiller": resmi_tatiller,
        "kayitlar": filtered,
    }

TR_MONTHS_SHORT = ["", "Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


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
    alias_map = {
        "task_tipi": "task_tipi",
        "gorev": "task_tipi",
        "görev": "task_tipi",
        "gun": "gun",
        "gün": "gun",
        "tarih": "gun",
        "hafta": "hafta",
        "haftalik": "hafta",
        "haftalık": "hafta",
        "ay": "ay",
        "aylik": "ay",
        "aylık": "ay",
        "calisma_yeri": "calisma_yeri",
        "çalışma_yeri": "calisma_yeri",
        "yer": "calisma_yeri",
    }
    norm_group = alias_map.get(grup_tipi.strip().lower(), "")
    if not norm_group:
        return {
            "status": "error",
            "message": "Geçersiz grup_tipi. Sadece 'task_tipi', 'gun', 'hafta', 'ay' veya 'calisma_yeri' kullanılabilir.",
        }

    bugun = date.today()
    start_d = _parse_tr_date(baslangic_tarihi) if baslangic_tarihi else bugun.replace(day=1)
    end_d = _parse_tr_date(bitis_tarihi) if bitis_tarihi else bugun

    if not start_d or not end_d:
        return {"status": "error", "message": "Tarihler GG/AA/YYYY formatında olmalıdır."}

    try:
        user_rows = _fetch_user_rows()
    except Exception as e:
        logger.exception("generate_timesheet_chart okuma hatası")
        return {"status": "error", "message": f"Kayıtlar okunamadı: {e}"}

    totals: dict[str, float] = {}
    sort_keys: dict[str, date] = {}
    toplam_saat = 0.0
    kayit_sayisi = 0
    same_month = (start_d.year == end_d.year and start_d.month == end_d.month)

    for r in user_rows:
        d = _parse_tr_date(r.get("tarih", ""))
        if not d or not (start_d <= d <= end_d):
            continue
        try:
            saat = float(str(r.get("sure", "0")).replace(",", "."))
        except ValueError:
            saat = 0.0

        if norm_group == "gun":
            key = r.get("tarih", "") or "Belirsiz"
            sort_keys[key] = d
        elif norm_group == "hafta":
            week_start = d - timedelta(days=d.weekday())
            week_end = week_start + timedelta(days=6)
            if same_month:
                first_day = d.replace(day=1)
                first_monday = first_day - timedelta(days=first_day.weekday())
                week_num = ((week_start - first_monday).days // 7) + 1
                disp_start = max(week_start, start_d)
                disp_end = min(week_end, end_d)
                key = f"{week_num}. Hafta ({disp_start.day:02d}-{disp_end.day:02d} {TR_MONTHS_SHORT[d.month]})"
            else:
                key = f"{week_start.strftime('%d/%m')}-{week_end.strftime('%d/%m')}"
            sort_keys[key] = week_start
        elif norm_group == "ay":
            key = f"{TR_MONTHS_SHORT[d.month]} {d.year}"
            sort_keys[key] = d.replace(day=1)
        elif norm_group == "calisma_yeri":
            key = r.get("calisma_yeri", "") or "Belirsiz"
        else:
            key = r.get("task_tipi", "") or "Belirsiz"

        totals[key] = round(totals.get(key, 0.0) + saat, 2)
        toplam_saat += saat
        kayit_sayisi += 1

    aralik_str = f"{start_d.strftime('%d/%m/%Y')} – {end_d.strftime('%d/%m/%Y')}"
    if not totals:
        return {
            "status": "empty",
            "aralik": aralik_str,
            "message": f"{aralik_str} aralığında grafik çizilecek kayıt bulunamadı.",
        }

    if norm_group in ("gun", "hafta", "ay"):
        items = sorted(totals.items(), key=lambda x: sort_keys.get(x[0], date.min))
        title = {
            "gun": "Gün Bazlı Çalışma Saatleri",
            "hafta": "Haftalık Çalışma Saatleri",
            "ay": "Aylık Çalışma Saatleri",
        }[norm_group]
    elif norm_group == "calisma_yeri":
        items = sorted(totals.items(), key=lambda x: x[1], reverse=True)
        title = "Çalışma Yerine Göre Saat Dağılımı"
    else:
        items = sorted(totals.items(), key=lambda x: x[1], reverse=True)
        title = "Görev Tipine Göre Saat Dağılımı"

    svg = _build_bar_chart_svg(
        title=title,
        subtitle=f"{aralik_str} • {kayit_sayisi} kayıt",
        items=items,
        total_hours=round(toplam_saat, 2),
    )

    return {
        "status": "success",
        "grup_tipi": norm_group,
        "aralik": aralik_str,
        "kayit_sayisi": kayit_sayisi,
        "toplam_saat": round(toplam_saat, 2),
        "dagilim": {k: v for k, v in items},
        "_svg": svg,
    }


def add_timesheet_row(
    task_tipi: str,
    calisma_yeri: str,
    sure: float,
    notlar: str,
    tarihler: list[str] | None = None,
    lokasyon: str = ""
) -> dict:
    """Timesheet tablosuna bir veya birden fazla gün için yeni çalışma kaydı ekler.
    UYARI: Yalnızca kullanıcı mesajında task_tipi, calisma_yeri VE sure AÇIKÇA belirtildiyse çağır.
    Bu üç alandan biri bile eksikse BU ARACI ÇAĞIRMA, önce kullanıcıya sor.
    'tarihler' alanını her zaman GG/AA/YYYY listesi olarak doldur."""
    ad_id = EKIP_MAP.get(DEFAULT_AD_SOYAD)
    task_id = TASK_MAP.get(task_tipi)
    yer_id = YER_MAP.get(calisma_yeri)

    if not ad_id:
        return {"status": "error", "message": f"'{DEFAULT_AD_SOYAD}' ProjeEkibi tablosunda bulunamadı."}
    if not task_id:
        return {"status": "error", "message": f"Geçersiz task_tipi: '{task_tipi}'. Seçenekler: {list(TASK_MAP.keys())}"}
    if not yer_id:
        return {"status": "error", "message": f"Geçersiz calisma_yeri: '{calisma_yeri}'. Seçenekler: {list(YER_MAP.keys())}"}

    kayit_tarihleri = _normalize_dates(tarihler)
    kayit_lokasyon = lokasyon if lokasyon else DEFAULT_LOKASYON

    if DEMO_MODE:
        rows = _load_demo_rows()
        next_id = max((int(r.get("row_id", 100)) for r in rows), default=100) + 1
        for t in kayit_tarihleri:
            rows.append({
                "row_id": next_id,
                "ad_soyad": DEFAULT_AD_SOYAD,
                "tarih": t,
                "task_tipi": task_tipi,
                "calisma_yeri": calisma_yeri,
                "sure": f"{float(sure):.1f}",
                "notlar": notlar,
                "lokasyon": kayit_lokasyon,
            })
            next_id += 1
        _save_demo_rows(rows)
        logger.info("[DEMO] Kayıt eklendi: tarihler=%s, task=%s, sure=%s", kayit_tarihleri, task_tipi, sure)
        return {"status": "success", "mode": "demo", "eklenen_gun_sayisi": len(kayit_tarihleri), "tarihler": kayit_tarihleri}

    url = f"https://api.retable.io/v1/public/retable/{RETABLE_ID}/data"
    headers = {"ApiKey": RETABLE_API_KEY, "Content-Type": "application/json"}

    rows_data = []
    for t in kayit_tarihleri:
        rows_data.append({
            "columns": [
                {"column_id": COLUMN_MAP["ad_soyad"], "cell_value": ad_id},
                {"column_id": COLUMN_MAP["tarih"], "cell_value": t},
                {"column_id": COLUMN_MAP["task_tipi"], "cell_value": task_id},
                {"column_id": COLUMN_MAP["calisma_yeri"], "cell_value": yer_id},
                {"column_id": COLUMN_MAP["sure"], "cell_value": f"{float(sure):.1f}"},
                {"column_id": COLUMN_MAP["notlar"], "cell_value": notlar},
                {"column_id": COLUMN_MAP["lokasyon"], "cell_value": kayit_lokasyon},
            ]
        })

    try:
        response = requests.post(url, headers=headers, json={"data": rows_data}, timeout=15)
        response.raise_for_status()
        logger.info("Kayıt eklendi: tarihler=%s, task=%s, sure=%s", kayit_tarihleri, task_tipi, sure)
        return {"status": "success", "eklenen_gun_sayisi": len(kayit_tarihleri), "tarihler": kayit_tarihleri}
    except requests.RequestException as e:
        detay = response.text if "response" in locals() else str(e)
        logger.error("Kayıt ekleme hatası: %s", detay)
        return {"status": "error", "message": detay}


def update_timesheet_row(
    row_id: int,
    tarih: str = "",
    task_tipi: str = "",
    calisma_yeri: str = "",
    sure: float | None = None,
    notlar: str = "",
    lokasyon: str = ""
) -> dict:
    """Var olan bir timesheet satırını row_id kullanarak günceller. Sadece değişecek alanları gönder."""
    if task_tipi and task_tipi not in TASK_MAP:
        return {"status": "error", "message": f"Geçersiz task_tipi: '{task_tipi}'."}
    if calisma_yeri and calisma_yeri not in YER_MAP:
        return {"status": "error", "message": f"Geçersiz calisma_yeri: '{calisma_yeri}'."}

    if DEMO_MODE:
        rows = _load_demo_rows()
        target = next((r for r in rows if int(r.get("row_id", -1)) == int(row_id)), None)
        if not target:
            return {"status": "error", "message": f"row_id={row_id} bulunamadı."}
        updated = False
        if tarih:
            target["tarih"] = tarih
            updated = True
        if task_tipi:
            target["task_tipi"] = task_tipi
            updated = True
        if calisma_yeri:
            target["calisma_yeri"] = calisma_yeri
            updated = True
        if sure is not None:
            target["sure"] = f"{float(sure):.1f}"
            updated = True
        if notlar:
            target["notlar"] = notlar
            updated = True
        if lokasyon:
            target["lokasyon"] = lokasyon
            updated = True
        if not updated:
            return {"status": "error", "message": "Güncellenecek en az bir alan belirtilmelidir."}
        _save_demo_rows(rows)
        logger.info("[DEMO] Kayıt güncellendi: row_id=%s", int(row_id))
        return {"status": "success", "mode": "demo", "updated_row_id": int(row_id)}

    cols = []
    if tarih:
        cols.append({"column_id": COLUMN_MAP["tarih"], "cell_value": tarih})
    if task_tipi:
        cols.append({"column_id": COLUMN_MAP["task_tipi"], "cell_value": TASK_MAP[task_tipi]})
    if calisma_yeri:
        cols.append({"column_id": COLUMN_MAP["calisma_yeri"], "cell_value": YER_MAP[calisma_yeri]})
    if sure is not None:
        cols.append({"column_id": COLUMN_MAP["sure"], "cell_value": f"{float(sure):.1f}"})
    if notlar:
        cols.append({"column_id": COLUMN_MAP["notlar"], "cell_value": notlar})
    if lokasyon:
        cols.append({"column_id": COLUMN_MAP["lokasyon"], "cell_value": lokasyon})

    if not cols:
        return {"status": "error", "message": "Güncellenecek en az bir alan belirtilmelidir."}

    url = f"https://api.retable.io/v1/public/retable/{RETABLE_ID}/data"
    headers = {"ApiKey": RETABLE_API_KEY, "Content-Type": "application/json"}
    payload = {"rows": [{"row_id": int(row_id), "columns": cols}]}

    try:
        response = requests.put(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        logger.info("Kayıt güncellendi: row_id=%s", int(row_id))
        return {"status": "success", "updated_row_id": int(row_id)}
    except requests.RequestException as e:
        detay = response.text if "response" in locals() else str(e)
        logger.error("Kayıt güncelleme hatası (row_id=%s): %s", row_id, detay)
        return {"status": "error", "message": detay}


def delete_timesheet_row(row_id: int) -> dict:
    """Belirtilen row_id numaralı timesheet satırını siler."""
    if DEMO_MODE:
        rows = _load_demo_rows()
        new_rows = [r for r in rows if int(r.get("row_id", -1)) != int(row_id)]
        if len(new_rows) == len(rows):
            return {"status": "error", "message": f"row_id={row_id} bulunamadı."}
        _save_demo_rows(new_rows)
        logger.info("[DEMO] Kayıt silindi: row_id=%s", int(row_id))
        return {"status": "success", "mode": "demo", "deleted_row_id": int(row_id)}

    url = f"https://api.retable.io/v1/public/retable/{RETABLE_ID}/data"
    headers = {"ApiKey": RETABLE_API_KEY, "Content-Type": "application/json"}
    payload = {"row_ids": [int(row_id)]}

    try:
        response = requests.delete(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        logger.info("Kayıt silindi: row_id=%s", int(row_id))
        return {"status": "success", "deleted_row_id": int(row_id)}
    except requests.RequestException as e:
        detay = response.text if "response" in locals() else str(e)
        logger.error("Kayıt silme hatası (row_id=%s): %s", row_id, detay)
        return {"status": "error", "message": detay}


READ_ONLY_TOOLS = {
    "get_timesheet_entries": get_timesheet_entries,
    "generate_timesheet_chart": generate_timesheet_chart,
}
WRITE_TOOLS = {
    "add_timesheet_row": add_timesheet_row,
    "update_timesheet_row": update_timesheet_row,
    "delete_timesheet_row": delete_timesheet_row,
}


class AgentAPI:
    def __init__(self):
        self._client = None
        self._config = None
        self._system_prompt = ""
        self._contents = []
        self._pending_call = None

    def init_agent(self):
        global EKIP_MAP, TASK_MAP, YER_MAP

        try:
            if not GEMINI_API_KEY:
                msg = ".env dosyasında GEMINI_API_KEY tanımlı değil. Google AI Studio'dan ücretsiz bir API anahtarı alıp .env dosyasına ekleyin."
                logger.error(msg)
                return {"status": "error", "message": msg}

            if DEMO_MODE:
                EKIP_MAP = {DEFAULT_AD_SOYAD: 1}
                TASK_MAP = {name: i + 1 for i, name in enumerate(DEMO_TASK_OPTIONS)}
                YER_MAP = {name: i + 1 for i, name in enumerate(DEMO_YER_OPTIONS)}
                _load_demo_rows()
            else:
                missing = []
                if not RETABLE_ID:
                    missing.append("RETABLE_ID")
                for k, v in REF_TABLES.items():
                    if not v:
                        missing.append(f"REF_TABLES[{k}]")
                for k, v in COLUMN_MAP.items():
                    if not v:
                        missing.append(f"COLUMN_MAP[{k}]")
                if missing:
                    msg = f"Canlı Retable modu için .env içinde eksik alanlar var: {', '.join(missing)}. Örnek veriyle denemek için '--demo' parametresiyle başlatabilirsiniz."
                    logger.error(msg)
                    return {"status": "error", "message": msg}

                EKIP_MAP = load_reference_map(REF_TABLES["proje_ekibi"])
                TASK_MAP = load_reference_map(REF_TABLES["task_tipi"])
                YER_MAP = load_reference_map(REF_TABLES["calisma_yeri"])

            task_options = list(TASK_MAP.keys())
            yer_options = list(YER_MAP.keys())

            gunler_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
            bugun = date.today()
            bugun_str = f"{bugun.strftime('%d/%m/%Y')} ({gunler_tr[bugun.weekday()]})"

            yakin_tatiller = []
            for offset in range(-35, 36):
                d = bugun + timedelta(days=offset)
                t_adi = _get_tr_holiday_name(d)
                if t_adi:
                    yakin_tatiller.append(f"{d.strftime('%d/%m/%Y')} ({t_adi})")
            tatil_bilgisi = ", ".join(yakin_tatiller) if yakin_tatiller else "Yok"

            self._system_prompt = f"""
Sen {DEFAULT_AD_SOYAD}'nin timesheet kayıtlarını yöneten kişisel asistansın.
Bugünün tarihi: {bugun_str}.
Yakın tarihli Türkiye resmi tatilleri (kullanıcı özellikle istemedikçe bu günleri hafta sonu gibi hariç tut): {tatil_bilgisi}.

Geçerli 'task_tipi' seçenekleri (SADECE bunlardan birini seç): {task_options}
Geçerli 'calisma_yeri' seçenekleri (SADECE bunlardan birini seç): {yer_options}

Araçlar ve Kurallar:
1. Okuma / Kontrol (`get_timesheet_entries`):
   - Kullanıcı eksik günlerini, toplam saatini veya geçmiş kayıtlarını sorduğunda bu aracı çağır.
   - Güncelleme veya silme istendiğinde önce bu aracı çağırarak gerçek `row_id` değerini bul.
2. Yeni Kayıt (`add_timesheet_row`) — KRİTİK EKSİK BİLGİ KURALI:
   - Bu aracı çağırmadan önce kullanıcı mesajında şu 3 bilginin AÇIKÇA geçip geçmediğini kontrol et:
     (a) `task_tipi` (işin türü), (b) `calisma_yeri` (çalışma yeri), (c) `sure` (saat sayısı).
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
  Doğru Davranış: Araç ÇAĞIRMA. Yanıt: "Bu çalışmayı nereden yaptın ({', '.join(yer_options)})?"
- Kullanıcı: "Bugün ofisten 8 saat çalıştım, günlük işleri hallettim."
  Doğru Davranış: Araç ÇAĞIRMA. Yanıt: "Hangi görev tipinde çalıştın ({', '.join(task_options)})?"
""".strip()

            self._client = genai.Client(api_key=GEMINI_API_KEY)
            self._config = types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                tools=[
                    get_timesheet_entries,
                    generate_timesheet_chart,
                    add_timesheet_row,
                    update_timesheet_row,
                    delete_timesheet_row,
                ],
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            )

            first_name = DEFAULT_AD_SOYAD.split()[0] if DEFAULT_AD_SOYAD else ""
            logger.info("GUI başlatıldı (model=%s, demo=%s).", GEMINI_MODEL, DEMO_MODE)
            return {
                "status": "ok",
                "first_name": first_name,
                "demo_mode": DEMO_MODE,
            }
        except Exception as e:
            logger.exception("init_agent bağlantı hatası")
            return {"status": "error", "message": f"Bağlantı hatası: {e}"}

    def _build_draft_response(self, name: str, args: dict) -> dict:
        warnings = []
        if name == "add_timesheet_row":
            action = "add"
            warnings = _check_duplicate_dates(args.get("tarihler"))
        elif name == "update_timesheet_row":
            action = "update"
        elif name == "delete_timesheet_row":
            action = "delete"
        else:
            action = "add"

        return {
            "type": "draft",
            "action": action,
            "ad_soyad": DEFAULT_AD_SOYAD,
            "args": args,
            "warnings": warnings,
        }

    def _generate_with_retry(self, retries=3, delay=3):
        for attempt in range(retries):
            try:
                return self._client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=self._contents,
                    config=self._config,
                )
            except errors.ServerError as e:
                logger.warning("Gemini ServerError (deneme %d/%d): %s", attempt + 1, retries, e)
                if attempt < retries - 1:
                    time.sleep(delay)
                    delay *= 2
                else:
                    raise
            except Exception as e:
                if ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)) and attempt < retries - 1:
                    wait_s = 6 * (attempt + 1)
                    logger.warning("Gemini 429 kota limiti (deneme %d/%d), %d sn bekleniyor.", attempt + 1, retries, wait_s)
                    time.sleep(wait_s)
                else:
                    raise

    def _run_step(self):
        chart_svg = None
        try:
            for _ in range(5):
                response = self._generate_with_retry()
                self._contents.append(response.candidates[0].content)

                if not response.function_calls:
                    payload = {"type": "message", "text": response.text or ""}
                    if chart_svg:
                        payload["chart_svg"] = chart_svg
                    return payload

                call = response.function_calls[0]
                args = {k: v for k, v in dict(call.args).items() if v is not None}

                if call.name in READ_ONLY_TOOLS:
                    try:
                        result = READ_ONLY_TOOLS[call.name](**args)
                    except TypeError as e:
                        result = {"status": "error", "message": f"Geçersiz parametre: {e}"}

                    if isinstance(result, dict) and "_svg" in result:
                        chart_svg = result.pop("_svg")

                    self._contents.append(
                        types.Content(
                            role="user",
                            parts=[types.Part.from_function_response(name=call.name, response=result)]
                        )
                    )
                    continue

                self._pending_call = {"name": call.name, "args": args}
                return self._build_draft_response(call.name, args)

            logger.warning("Agent adım sınırına (5) ulaştı.")
            return {"type": "error", "text": "İşlem adım sınırına ulaştı."}
        except Exception as e:
            logger.exception("_run_step hatası")
            return {"type": "error", "text": str(e)}

    def _append_tool_result(self, name: str, result: dict):
        self._contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_function_response(name=name, response=result)]
            )
        )

    def send_message(self, text: str):
        if self._pending_call:
            call = self._pending_call
            self._pending_call = None
            result = {
                "status": "revision_requested",
                "message": f"Kullanıcı işlemi onaylamadı ve şu revizeyi istedi: '{text}'. Lütfen bu isteğe göre güncelleyip ilgili aracı tekrar çağır."
            }
            self._append_tool_result(call["name"], result)
        else:
            self._contents.append(types.Content(role="user", parts=[types.Part.from_text(text=text)]))
        return self._run_step()

    def approve_draft(self):
        if not self._pending_call:
            return {"type": "error", "text": "Aktif bir onay taslağı bulunamadı."}
        call = self._pending_call
        self._pending_call = None
        fn = WRITE_TOOLS.get(call["name"])

        if not fn:
            result = {"status": "error", "message": f"Bilinmeyen araç: {call['name']}"}
        else:
            try:
                result = fn(**call["args"])
            except TypeError as e:
                result = {"status": "error", "message": f"Geçersiz parametre: {e}"}

        self._append_tool_result(call["name"], result)
        return self._run_step()

    def cancel_draft(self):
        if not self._pending_call:
            return {"type": "error", "text": "Aktif bir onay taslağı bulunamadı."}
        call = self._pending_call
        self._pending_call = None
        self._append_tool_result(
            call["name"],
            {"status": "cancelled", "message": "Kullanıcı işlemi iptal etti."},
        )
        return self._run_step()


HTML_UI = r"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  :root {
    --bg-main: #131314;
    --bg-surface: #1e1f20;
    --bg-bubble: #282a2c;
    --bg-field: #161718;
    --border: #3c4043;
    --text-primary: #e3e3e3;
    --text-muted: #9aa0a6;
    --accent-blue: #a8c7fa;
    --accent-blue-dark: #062e6f;
    --accent-green: #81c995;
    --accent-yellow: #fdd663;
    --accent-red: #f28b82;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  html, body {
    height: 100%;
    background: var(--bg-main);
    color: var(--text-primary);
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 24px;
    flex-shrink: 0;
    gap: 12px;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 18px;
    font-weight: 500;
    user-select: none;
  }

  .sparkle {
    background: linear-gradient(135deg, #4285f4, #9b72cb, #d96570);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 20px;
  }

  .demo-badge {
    display: none;
    font-size: 11px;
    font-weight: 600;
    color: var(--accent-yellow);
    background: rgba(253, 214, 99, 0.12);
    border: 1px solid rgba(253, 214, 99, 0.35);
    padding: 3px 9px;
    border-radius: 999px;
  }

  .status-pill {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--bg-surface);
    padding: 6px 12px;
    border-radius: 999px;
    user-select: none;
  }

  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--text-muted);
  }

  #chat-scroll {
    flex: 1;
    overflow-y: auto;
    scroll-behavior: smooth;
    padding: 8px 20px 24px;
  }

  #chat-scroll::-webkit-scrollbar { width: 8px; }
  #chat-scroll::-webkit-scrollbar-thumb { background: #2c2d2f; border-radius: 999px; }

  .chat-inner {
    max-width: 760px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  .welcome { margin-top: 10vh; animation: fadeUp 0.35s ease; }
  .welcome h1 {
    font-size: 36px;
    font-weight: 500;
    background: linear-gradient(90deg, #4285f4, #9b72cb, #d96570);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 6px;
  }
  .welcome p { font-size: 24px; color: #5f6368; margin-bottom: 26px; }

  .chips { display: flex; flex-wrap: wrap; gap: 10px; }
  .chip {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    color: var(--text-primary);
    padding: 10px 16px;
    border-radius: 999px;
    font-size: 13px;
    cursor: pointer;
    transition: background 0.15s ease;
  }
  .chip:hover { background: var(--bg-bubble); }

  .msg-row { display: flex; gap: 14px; animation: fadeUp 0.22s ease; }
  .msg-row.user { justify-content: flex-end; }

  .user-bubble {
    background: var(--bg-bubble);
    padding: 12px 18px;
    border-radius: 22px 22px 6px 22px;
    max-width: 78%;
    font-size: 14.5px;
    line-height: 1.55;
    white-space: pre-wrap;
    word-break: break-word;
    user-select: text;
  }

  .agent-icon {
    flex-shrink: 0;
    width: 26px;
    height: 26px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 18px;
    user-select: none;
  }

  .agent-content {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .agent-text {
    font-size: 14.5px;
    line-height: 1.65;
    white-space: pre-wrap;
    word-break: break-word;
    user-select: text;
  }
  .agent-text.error { color: var(--accent-red); }

  .chart-card {
    width: 100%;
    max-width: 660px;
    overflow-x: auto;
  }
  .chart-card svg {
    display: block;
    width: 100%;
    height: auto;
  }

  .thinking { display: flex; align-items: center; gap: 6px; padding-top: 6px; }
  .thinking span {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--accent-blue);
    animation: pulse 1.2s infinite ease-in-out;
  }
  .thinking span:nth-child(2) { animation-delay: 0.2s; }
  .thinking span:nth-child(3) { animation-delay: 0.4s; }

  .draft-card {
    flex: 1;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 16px 18px;
    user-select: text;
  }
  .draft-card.danger { border-color: rgba(242, 139, 130, 0.45); }
  .draft-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
  .draft-title { font-size: 14px; font-weight: 600; color: var(--accent-blue); }
  .draft-card.danger .draft-title { color: var(--accent-red); }
  .draft-state { font-size: 12px; color: var(--text-muted); }

  .warning-box {
    background: rgba(253, 214, 99, 0.1);
    border: 1px solid rgba(253, 214, 99, 0.35);
    color: var(--accent-yellow);
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 12.5px;
    line-height: 1.45;
    margin-bottom: 12px;
    white-space: pre-wrap;
  }

  .draft-fields {
    background: var(--bg-field);
    border-radius: 12px;
    padding: 10px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 14px;
  }
  .field-row { display: flex; gap: 12px; font-size: 13.5px; line-height: 1.5; }
  .field-key { width: 110px; flex-shrink: 0; color: var(--text-muted); font-weight: 500; }
  .field-val { flex: 1; word-break: break-word; }

  .draft-actions { display: flex; gap: 10px; }

  .btn {
    border: none;
    border-radius: 999px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    user-select: none;
  }
  .btn:disabled { opacity: 0.4; cursor: default; }
  .btn-approve { background: var(--accent-blue); color: var(--accent-blue-dark); }
  .btn-approve:hover:not(:disabled) { background: #8ab4f8; }
  .btn-danger { background: var(--accent-red); color: #3c0a0a; }
  .btn-cancel { background: transparent; color: var(--text-primary); border: 1px solid var(--border); }
  .btn-cancel:hover:not(:disabled) { background: var(--bg-bubble); }

  footer { padding: 8px 20px 16px; flex-shrink: 0; }
  .input-wrap { max-width: 760px; margin: 0 auto; }

  .input-pill {
    display: flex;
    align-items: flex-end;
    gap: 10px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 26px;
    padding: 8px 10px 8px 20px;
  }
  .input-pill:focus-within { border-color: var(--accent-blue); }

  textarea {
    flex: 1;
    background: transparent;
    border: none;
    outline: none;
    color: var(--text-primary);
    font-family: inherit;
    font-size: 14.5px;
    line-height: 1.5;
    resize: none;
    max-height: 140px;
    padding: 6px 0;
  }

  #send-btn {
    width: 38px; height: 38px;
    border-radius: 50%;
    border: none;
    background: var(--text-primary);
    color: var(--bg-main);
    font-size: 18px;
    font-weight: 700;
    cursor: pointer;
    flex-shrink: 0;
  }
  #send-btn:disabled { opacity: 0.3; cursor: default; }

  .hint { text-align: center; font-size: 11.5px; color: var(--text-muted); margin-top: 8px; }

  @keyframes fadeUp {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes pulse {
    0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
    40% { transform: scale(1); opacity: 1; }
  }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <span>Timesheet Agent</span>
      <span class="sparkle">✦</span>
      <span class="demo-badge" id="demo-badge" title="Yerel sample_data.json örnek verisi ile çalışıyor">🧪 Demo Modu</span>
    </div>
    <div class="status-pill">
      <span class="status-dot" id="status-dot"></span>
      <span id="status-text">Bağlanıyor...</span>
    </div>
  </header>

  <main id="chat-scroll">
    <div class="chat-inner" id="chat-inner">
      <div class="welcome" id="welcome">
        <h1 id="welcome-title">Merhaba</h1>
        <p>Bugün veya bu hafta neler yaptın?</p>
        <div class="chips">
          <button class="chip" onclick="sendDirectly('Bu ay hangi iş günlerini eksik bırakmışım ve toplam kaç saat girmişim?')">Bu ay eksik günlerim hangileri?</button>
          <button class="chip" onclick="sendDirectly('Bu ayki çalışma saatlerimin görev tipine göre grafiğini çiz')">Bu ayki saat grafiğim</button>
          <button class="chip" onclick="fillPrompt('Bugün uzaktan 8 saat Modelleme çalıştım, ')">Bugün uzaktan 8 saat Modelleme...</button>
          <button class="chip" onclick="sendDirectly('Bu hafta girdiğim kayıtları listele')">Bu haftaki kayıtlarım</button>
        </div>
      </div>
    </div>
  </main>

  <footer>
    <div class="input-wrap">
      <div class="input-pill">
        <textarea id="prompt-input" rows="1" placeholder="Timesheet Agent'a yaz..." disabled></textarea>
        <button id="send-btn" disabled title="Gönder">↑</button>
      </div>
      <div class="hint">Kayıt ekleyebilir, eksik günlerini sorgulayabilir, saat grafiği çizdirebilir, kayıtları güncelleyip silebilirsin.</div>
    </div>
  </footer>

<script>
  const chatScroll = document.getElementById('chat-scroll');
  const chatInner = document.getElementById('chat-inner');
  const input = document.getElementById('prompt-input');
  const sendBtn = document.getElementById('send-btn');
  const statusText = document.getElementById('status-text');
  const statusDot = document.getElementById('status-dot');
  const demoBadge = document.getElementById('demo-badge');

  let activeDraft = null;
  let thinkingRow = null;

  function setStatus(text, color) {
    statusText.textContent = text;
    statusDot.style.background = color;
  }

  function setBusy(busy) {
    input.disabled = busy;
    sendBtn.disabled = busy;
    if (!busy) input.focus();
  }

  function scrollToBottom() {
    requestAnimationFrame(() => { chatScroll.scrollTop = chatScroll.scrollHeight; });
  }

  function removeWelcome() {
    const w = document.getElementById('welcome');
    if (w) w.remove();
  }

  function fillPrompt(text) {
    if (input.disabled) return;
    input.value = text;
    autoResize();
    input.focus();
  }

  function sendDirectly(text) {
    if (input.disabled) return;
    input.value = text;
    handleSend();
  }

  function autoResize() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 140) + 'px';
  }

  function addUserMessage(text) {
    removeWelcome();
    const row = document.createElement('div');
    row.className = 'msg-row user';
    const bubble = document.createElement('div');
    bubble.className = 'user-bubble';
    bubble.textContent = text;
    row.appendChild(bubble);
    chatInner.appendChild(row);
    scrollToBottom();
  }

  function showThinking() {
    removeWelcome();
    thinkingRow = document.createElement('div');
    thinkingRow.className = 'msg-row';
    thinkingRow.innerHTML = `<div class="agent-icon sparkle">✦</div><div class="thinking"><span></span><span></span><span></span></div>`;
    chatInner.appendChild(thinkingRow);
    scrollToBottom();
  }

  function hideThinking() {
    if (thinkingRow) { thinkingRow.remove(); thinkingRow = null; }
  }

  function addAgentMessage(text, isError = false, chartSvg = null) {
    removeWelcome();
    const row = document.createElement('div');
    row.className = 'msg-row';
    const icon = document.createElement('div');
    icon.className = isError ? 'agent-icon' : 'agent-icon sparkle';
    icon.textContent = isError ? '⚠️' : '✦';

    const content = document.createElement('div');
    content.className = 'agent-content';

    if (text) {
      const body = document.createElement('div');
      body.className = isError ? 'agent-text error' : 'agent-text';
      body.textContent = text;
      content.appendChild(body);
    }

    if (chartSvg) {
      const chartCard = document.createElement('div');
      chartCard.className = 'chart-card';
      chartCard.innerHTML = chartSvg;
      content.appendChild(chartCard);
    }

    row.append(icon, content);
    chatInner.appendChild(row);
    scrollToBottom();
  }

  function finalizeDraft(label, color) {
    if (!activeDraft) return;
    activeDraft.approveBtn.disabled = true;
    activeDraft.cancelBtn.disabled = true;
    activeDraft.stateEl.textContent = label;
    activeDraft.stateEl.style.color = color;
    activeDraft = null;
  }

  function addDraftCard(res) {
    removeWelcome();
    const action = res.action || 'add';
    const row = document.createElement('div');
    row.className = 'msg-row';
    const icon = document.createElement('div');
    icon.className = 'agent-icon sparkle';
    icon.textContent = '✦';

    const card = document.createElement('div');
    card.className = action === 'delete' ? 'draft-card danger' : 'draft-card';

    const header = document.createElement('div');
    header.className = 'draft-header';
    const title = document.createElement('div');
    title.className = 'draft-title';
    title.textContent = action === 'update' ? '✏️ Kayıt Güncelleme Taslağı'
      : action === 'delete' ? '🗑️ Kayıt Silme Onayı'
      : '📋 Timesheet Kayıt Taslağı';

    const stateEl = document.createElement('div');
    stateEl.className = 'draft-state';
    stateEl.textContent = 'Onay bekleniyor';
    header.append(title, stateEl);
    card.appendChild(header);

    if (res.warnings && res.warnings.length > 0) {
      const warnBox = document.createElement('div');
      warnBox.className = 'warning-box';
      warnBox.textContent = res.warnings.map(w => '⚠️ ' + w).join('\n');
      card.appendChild(warnBox);
    }

    const fields = document.createElement('div');
    fields.className = 'draft-fields';
    const entries = action === 'add'
      ? [['Ad Soyad', res.ad_soyad], ...Object.entries(res.args)]
      : Object.entries(res.args);

    for (const [k, v] of entries) {
      const fRow = document.createElement('div');
      fRow.className = 'field-row';
      const fKey = document.createElement('div');
      fKey.className = 'field-key';
      fKey.textContent = k;
      const fVal = document.createElement('div');
      fVal.className = 'field-val';
      fVal.textContent = Array.isArray(v) ? v.join(', ') : String(v);
      fRow.append(fKey, fVal);
      fields.appendChild(fRow);
    }

    const actions = document.createElement('div');
    actions.className = 'draft-actions';

    const approveBtn = document.createElement('button');
    approveBtn.className = action === 'delete' ? 'btn btn-danger' : 'btn btn-approve';
    approveBtn.textContent = action === 'delete' ? '🗑️ Evet, Sil'
      : action === 'update' ? '✓ Güncellemeyi Onayla'
      : '✓ Onayla ve Kaydet';
    approveBtn.onclick = handleApprove;

    const cancelBtn = document.createElement('button');
    cancelBtn.className = 'btn btn-cancel';
    cancelBtn.textContent = 'İptal';
    cancelBtn.onclick = handleCancel;

    actions.append(approveBtn, cancelBtn);
    card.append(fields, actions);
    row.append(icon, card);
    chatInner.appendChild(row);

    activeDraft = { approveBtn, cancelBtn, stateEl };
    scrollToBottom();
  }

  function handleResponse(res) {
    hideThinking();
    if (res.type === 'draft') {
      addDraftCard(res);
      setStatus('Onay bekleniyor', '#a8c7fa');
    } else if (res.type === 'error') {
      addAgentMessage(res.text, true);
      setStatus('Hata oluştu', '#f28b82');
    } else {
      addAgentMessage(res.text, false, res.chart_svg || null);
      setStatus('Hazır', '#81c995');
    }
    setBusy(false);
  }

  async function handleSend() {
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    autoResize();
    if (activeDraft) finalizeDraft('↻ Revize istendi', '#fdd663');
    addUserMessage(text);
    setBusy(true);
    setStatus('İşleniyor...', '#a8c7fa');
    showThinking();
    const res = await window.pywebview.api.send_message(text);
    handleResponse(res);
  }

  async function handleApprove() {
    finalizeDraft('✓ Onaylandı', '#81c995');
    setBusy(true);
    setStatus('Uygulanıyor...', '#fdd663');
    showThinking();
    const res = await window.pywebview.api.approve_draft();
    handleResponse(res);
  }

  async function handleCancel() {
    finalizeDraft('✕ İptal edildi', '#f28b82');
    setBusy(true);
    setStatus('İptal işleniyor...', '#9aa0a6');
    showThinking();
    const res = await window.pywebview.api.cancel_draft();
    handleResponse(res);
  }

  input.addEventListener('input', autoResize);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });
  sendBtn.addEventListener('click', handleSend);

  window.addEventListener('pywebviewready', async () => {
    try {
      const init = await window.pywebview.api.init_agent();
      if (init.status === 'ok') {
        if (init.first_name) {
          document.getElementById('welcome-title').textContent = `Merhaba ${init.first_name}`;
        }
        if (init.demo_mode) {
          demoBadge.style.display = 'inline-block';
        }
        setStatus('Hazır', '#81c995');
        setBusy(false);
      } else {
        setStatus('Bağlantı hatası', '#f28b82');
        addAgentMessage(init.message, true);
      }
    } catch (err) {
      setStatus('Bağlantı hatası', '#f28b82');
      addAgentMessage('Arayüz bağlantı hatası: ' + err, true);
    }
  });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    api = AgentAPI()
    webview.create_window(
        title="Timesheet Agent",
        html=HTML_UI,
        js_api=api,
        width=900,
        height=700,
        min_size=(560, 480),
        background_color="#131314",
    )
    webview.start()
