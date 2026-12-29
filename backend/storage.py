"""Veri kalıcılığı (butce_verileri.json), kayıpsız kur dönüşümü ve yedekleme."""

from __future__ import annotations

import copy
import csv
import io
import json
import os
import re
import threading
import unicodedata
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from backend.categorizer import (
    is_generic_category,
    normalize_text as _cat_norm,
    suggest_category,
)
from backend.config import (
    BUDGET_EXCEEDED_RATIO,
    BUDGET_WARNING_RATIO,
    DATA_FILE,
    DEFAULT_CATEGORIES,
    FONT_PRESETS,
    REFERENCE_FX_TO_TRY,
    SUPPORTED_CURRENCIES,
    THEME_PRESETS,
    default_data_schema,
)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(" ", "")
    # Hem "10.000,50" (TR) hem "10,000.50" (US) biçimlerini destekle
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        parts = text.split(",")
        if len(parts[-1]) <= 2:
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return default


_TR_FOLD_MAP = str.maketrans(
    {
        "İ": "i",
        "I": "i",
        "ı": "i",
        "Ş": "s",
        "ş": "s",
        "Ğ": "g",
        "ğ": "g",
        "Ü": "u",
        "ü": "u",
        "Ö": "o",
        "ö": "o",
        "Ç": "c",
        "ç": "c",
    }
)

_TR_MONTHS: dict[str, int] = {
    "ocak": 1,
    "oca": 1,
    "jan": 1,
    "january": 1,
    "subat": 2,
    "sub": 2,
    "feb": 2,
    "february": 2,
    "mart": 3,
    "mar": 3,
    "march": 3,
    "nisan": 4,
    "nis": 4,
    "apr": 4,
    "april": 4,
    "mayis": 5,
    "may": 5,
    "haziran": 6,
    "haz": 6,
    "jun": 6,
    "june": 6,
    "temmuz": 7,
    "tem": 7,
    "jul": 7,
    "july": 7,
    "agustos": 8,
    "agu": 8,
    "aug": 8,
    "august": 8,
    "eylul": 9,
    "eyl": 9,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "ekim": 10,
    "eki": 10,
    "oct": 10,
    "october": 10,
    "kasim": 11,
    "kas": 11,
    "nov": 11,
    "november": 11,
    "aralik": 12,
    "ara": 12,
    "dec": 12,
    "december": 12,
}

_CSV_AMOUNT_ALLOWED_WORDS: set[str] = {
    "tl",
    "try",
    "trl",
    "usd",
    "eur",
    "euro",
    "avro",
    "gbp",
    "turk",
    "lirasi",
    "dolar",
    "dolari",
    "sterlin",
    "sterlini",
    "borc",
    "alacak",
    "debit",
    "credit",
    "dr",
    "cr",
    "b",
    "a",
    "cikis",
    "giris",
    "giden",
    "gelen",
    "gider",
    "gelir",
}

_CSV_PRIMARY_TYPE_HEADERS: set[str] = {
    "tur",
    "type",
    "tip",
    "borc alacak",
    "alacak borc",
    "b a",
    "a b",
    "yon",
    "islem yonu",
    "hareket yonu",
    "akis",
    "direction",
    "dr cr",
    "cr dr",
    "debit credit",
    "credit debit",
    "c d",
    "d c",
    "giris cikis",
    "cikis giris",
    "gelir gider",
    "gider gelir",
    "b a gostergesi",
    "borc alacak gostergesi",
}

_CSV_SECONDARY_TYPE_HEADERS: set[str] = {
    "islem turu",
    "islem tipi",
    "hareket turu",
    "hareket tipi",
    "transaction type",
    "tx type",
    "odeme tipi",
    "islem cinsi",
}

_CSV_INCOME_COL_HEADERS: set[str] = {
    "alacak",
    "alacak tutari",
    "alacak tl",
    "alacak try",
    "gelen",
    "gelen tutar",
    "gelen para",
    "giris",
    "giris tutari",
    "para girisi",
    "yatirilan",
    "yatirilan tutar",
    "gelir",
    "gelir tutari",
    "credit",
    "credit amount",
    "money in",
    "in",
    "deposit",
    "paid in",
    "incoming",
}

_CSV_EXPENSE_COL_HEADERS: set[str] = {
    "borc",
    "borc tutari",
    "borc tl",
    "borc try",
    "giden",
    "giden tutar",
    "giden para",
    "cikis",
    "cikis tutari",
    "para cikisi",
    "cekilen",
    "cekilen tutar",
    "gider",
    "gider tutari",
    "harcama",
    "harcama tutari",
    "debit",
    "debit amount",
    "money out",
    "out",
    "withdrawal",
    "paid out",
    "outgoing",
}

_CSV_AMOUNT_HEADERS: set[str] = {
    "tutar",
    "islem tutari",
    "hareket tutari",
    "net tutar",
    "miktar",
    "meblag",
    "tutar tl",
    "tutar try",
    "tutar usd",
    "tutar eur",
    "tutar gbp",
    "islem tutari tl",
    "islem tutari try",
    "tl tutar",
    "try tutar",
    "amount",
    "transaction amount",
    "net amount",
    "value",
    "sum",
    "fiyat",
    "ucret",
    "deger",
}

_CSV_BASE_AMOUNT_HEADERS: set[str] = {
    "temel tutar",
    "temeltutar",
    "base amount",
    "baseamount",
}

_CSV_BALANCE_HEADERS: set[str] = {
    "bakiye",
    "hesap bakiyesi",
    "guncel bakiye",
    "kalan bakiye",
    "islem sonrasi bakiye",
    "son bakiye",
    "bakiye tl",
    "bakiye try",
    "balance",
    "running balance",
    "available balance",
    "closing balance",
}

_CSV_DATE_HEADERS: list[str] = [
    "tarih",
    "islem tarihi",
    "hareket tarihi",
    "tarih saat",
    "date",
    "transaction date",
    "booking date",
    "posting date",
    "completed date",
    "valor tarihi",
    "valor",
    "value date",
    "belge tarihi",
    "odeme tarihi",
    "islem tarih",
    "started date",
    "timestamp",
]

_CSV_DESC_HEADERS: list[str] = [
    "aciklama",
    "islem aciklamasi",
    "hareket aciklamasi",
    "detay",
    "islem detayi",
    "description",
    "memo",
    "narrative",
    "details",
    "not",
    "notlar",
    "note",
    "notes",
    "islem",
    "karsi taraf",
    "karsi hesap",
    "alici gonderen",
    "alici",
    "gonderen",
    "merchant",
    "payee",
    "baslik",
    "title",
    "referans",
    "reference",
]

_CSV_CAT_HEADERS: set[str] = {
    "kategori",
    "category",
    "harcama kategorisi",
    "grup",
    "group",
    "etiket",
    "tag",
}

_CSV_CUR_HEADERS: set[str] = {
    "para birimi",
    "parabirimi",
    "doviz",
    "doviz cinsi",
    "doviz turu",
    "pb",
    "currency",
    "ccy",
    "curr",
}

_CSV_BASE_CUR_HEADERS: set[str] = {
    "temel para birimi",
    "temelparabirimi",
    "base currency",
    "basecurrency",
}

_CSV_SUMMARY_LABELS: set[str] = {
    "toplam",
    "genel toplam",
    "ara toplam",
    "total",
    "subtotal",
    "devir",
    "devir bakiye",
    "donem basi",
    "donem sonu",
    "acilis bakiyesi",
    "kapanis bakiyesi",
    "onceki bakiye",
    "opening balance",
    "closing balance",
}


def _norm_csv_key(value: Any) -> str:
    s = str(value or "").strip().translate(_TR_FOLD_MAP)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def _normalize_currency_code(raw: Any) -> str | None:
    s = str(raw or "").strip()
    if not s:
        return None
    if "₺" in s:
        return "TRY"
    if "$" in s:
        return "USD"
    if "€" in s:
        return "EUR"
    if "£" in s:
        return "GBP"
    norm = _norm_csv_key(s).upper()
    tokens = set(norm.split())
    if norm in ("TRY", "TL", "TRL", "TURK LIRASI") or "TRY" in tokens or "TL" in tokens:
        return "TRY"
    if norm in ("USD", "DOLAR", "ABD DOLARI") or "USD" in tokens:
        return "USD"
    if norm in ("EUR", "EURO", "AVRO") or "EUR" in tokens or "EURO" in tokens:
        return "EUR"
    if norm in ("GBP", "STERLIN", "INGILIZ STERLINI") or "GBP" in tokens:
        return "GBP"
    return None


def _parse_csv_amount(
    raw: Any,
    comma_decimal_hint: bool | None = None,
) -> tuple[float | None, str | None, str | None]:
    """CSV tutar hücresini işareti, para birimi ve varsa satır içi B/A yönü ile çözer."""
    if raw is None:
        return None, None, None
    if isinstance(raw, (int, float)):
        return float(raw), None, None

    s = str(raw).strip()
    if not s:
        return None, None, None

    s = s.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    s = s.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " ").strip()
    if s in ("-", "--", "---", "n/a", "N/A", "null", "NULL", "None"):
        return None, None, None

    norm_tokens = _norm_csv_key(s).split()
    word_tokens = [t for t in norm_tokens if t.isalpha()]
    if any(t not in _CSV_AMOUNT_ALLOWED_WORDS for t in word_tokens):
        return None, None, None

    detected_cur = _normalize_currency_code(s)

    inline_dir: str | None = None
    for tok in word_tokens:
        if tok in ("borc", "debit", "dr", "b", "cikis", "giden", "gider"):
            inline_dir = "expense"
            break
        if tok in ("alacak", "credit", "cr", "a", "giris", "gelen", "gelir"):
            inline_dir = "income"
            break

    is_negative = False
    work = s
    if work.startswith("(") and work.endswith(")"):
        is_negative = True
        work = work[1:-1].strip()

    if re.search(r"(^|[^\d.,])-\s*[₺$€£]?\s*\d", work) or re.search(r"\d\s*-($|[^\d.,])", work):
        is_negative = True

    match = re.search(r"\d[\d.,\s]*\d|\d", work)
    if not match:
        return None, detected_cur, inline_dir

    num = re.sub(r"\s+", "", match.group(0))

    if "," in num and "." in num:
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:
        parts = num.split(",")
        if len(parts) > 2:
            num = num.replace(",", "")
        elif len(parts[1]) == 3 and parts[0] != "0" and comma_decimal_hint is False:
            num = num.replace(",", "")
        else:
            num = num.replace(",", ".")
    elif "." in num:
        parts = num.split(".")
        if len(parts) > 2:
            num = num.replace(".", "")
        elif len(parts[1]) == 3 and parts[0] != "0" and comma_decimal_hint is True:
            num = num.replace(".", "")

    try:
        val = float(num)
    except ValueError:
        return None, detected_cur, inline_dir

    if is_negative and val > 0:
        val = -val
    return val, detected_cur, inline_dir


def _parse_csv_date(raw: Any) -> str | None:
    s = str(raw or "").strip()
    if not s:
        return None

    m = re.match(r"^(\d{4})[./-](\d{1,2})[./-](\d{1,2})(?:[\sT].*)?$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None

    m = re.match(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})(?:[\sT].*)?$", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000 if y <= 79 else 1900
        for d, mo in ((a, b), (b, a)):
            try:
                return date(y, mo, d).isoformat()
            except ValueError:
                continue
        return None

    norm = _norm_csv_key(s)
    m = re.match(r"^(\d{1,2})\s+([a-z]+)\s+(\d{4})", norm)
    if m and m.group(2) in _TR_MONTHS:
        d, mo, y = int(m.group(1)), _TR_MONTHS[m.group(2)], int(m.group(3))
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None

    return None


def _classify_csv_type(raw_type: Any) -> str | None:
    """CSV işlem türü/yönü hücresini 'income', 'expense' veya belirsizse None olarak sınıflandırır."""
    raw = str(raw_type or "").strip()
    if not raw:
        return None

    raw_clean = raw.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-").strip()
    if raw_clean in ("+", "(+)"):
        return "income"
    if raw_clean in ("-", "(-)"):
        return "expense"

    norm = _norm_csv_key(raw)
    if not norm:
        return None

    income_exact = {
        "gelir",
        "income",
        "giris",
        "gelen",
        "alacak",
        "alacakli",
        "credit",
        "cr",
        "c",
        "a",
        "arti",
        "in",
        "deposit",
        "yatirilan",
        "para girisi",
        "tahsilat",
        "iade",
        "hakedis",
        "incoming",
        "paid in",
        "money in",
    }
    expense_exact = {
        "gider",
        "expense",
        "cikis",
        "giden",
        "borc",
        "borclu",
        "debit",
        "dr",
        "d",
        "b",
        "eksi",
        "out",
        "withdrawal",
        "cekilen",
        "para cikisi",
        "harcama",
        "odeme",
        "outgoing",
        "paid out",
        "money out",
        "alisveris",
    }

    if norm in income_exact:
        return "income"
    if norm in expense_exact:
        return "expense"

    tokens = set(norm.split())
    inc_words = {"gelen", "giris", "alacak", "alacakli", "gelir", "yatirilan", "credit", "deposit", "income", "incoming"}
    exp_words = {"giden", "cikis", "borc", "borclu", "gider", "cekilen", "debit", "withdrawal", "expense", "outgoing", "harcama"}

    has_inc = bool(tokens & inc_words)
    has_exp = bool(tokens & exp_words)
    if has_inc and not has_exp:
        return "income"
    if has_exp and not has_inc:
        return "expense"

    return None


def _score_csv_header_cells(cells: list[str]) -> int:
    """Bir satırın finansal CSV başlık satırı olma olasılığını puanlar."""
    if len(cells) < 2:
        return 0
    score = 0
    seen_roles: set[str] = set()
    for cell in cells:
        norm = _norm_csv_key(cell)
        if not norm:
            continue
        if norm in _CSV_PRIMARY_TYPE_HEADERS or norm in _CSV_SECONDARY_TYPE_HEADERS:
            if "type" not in seen_roles:
                score += 2
                seen_roles.add("type")
        elif norm in _CSV_INCOME_COL_HEADERS:
            if "in_amt" not in seen_roles:
                score += 4
                seen_roles.add("in_amt")
        elif norm in _CSV_EXPENSE_COL_HEADERS:
            if "out_amt" not in seen_roles:
                score += 4
                seen_roles.add("out_amt")
        elif norm in _CSV_AMOUNT_HEADERS or (
            any(k in norm for k in ("tutar", "amount", "miktar", "meblag"))
            and not any(k in norm for k in ("bakiye", "balance", "temel", "base"))
        ):
            if "amt" not in seen_roles:
                score += 4
                seen_roles.add("amt")
        elif norm in _CSV_DATE_HEADERS or "tarih" in norm or "date" in norm:
            if "date" not in seen_roles:
                score += 3
                seen_roles.add("date")
        elif norm in _CSV_DESC_HEADERS:
            if "desc" not in seen_roles:
                score += 2
                seen_roles.add("desc")
        elif norm in _CSV_BALANCE_HEADERS:
            if "bal" not in seen_roles:
                score += 2
                seen_roles.add("bal")
        elif norm in _CSV_CAT_HEADERS:
            if "cat" not in seen_roles:
                score += 2
                seen_roles.add("cat")
        elif norm in _CSV_CUR_HEADERS or norm in _CSV_BASE_AMOUNT_HEADERS or norm in _CSV_BASE_CUR_HEADERS:
            score += 1
    return score


def _norm_anchor(value: Any) -> dict[str, int] | None:
    """Piyasalar penceresinin ekran sağ-alt köşesine göre konumu (sürüklenerek taşındığında)."""
    if isinstance(value, dict) and "right" in value and "bottom" in value:
        return {
            "right": max(0, min(8000, int(_safe_float(value.get("right"), 16)))),
            "bottom": max(0, min(8000, int(_safe_float(value.get("bottom"), 16)))),
        }
    return None


def convert_lossless(
    base_amount: float,
    base_currency: str,
    target_currency: str,
    rates_to_try: dict[str, float],
) -> float:
    """Kayıpsız kur dönüşümü.

    Aynı para birimine dönüldüğünde kur çarpımı yapılmadan doğrudan baseAmount döner;
    böylece 10.000 TL -> USD -> TL dönüşümünde yuvarlama kaybı sıfır olur.
    """
    b_cur = (base_currency or "TRY").upper()
    t_cur = (target_currency or "TRY").upper()
    amount = float(base_amount or 0.0)

    if b_cur == t_cur:
        return round(amount, 2)

    rate_from = float(rates_to_try.get(b_cur) or REFERENCE_FX_TO_TRY.get(b_cur, 1.0))
    rate_to = float(rates_to_try.get(t_cur) or REFERENCE_FX_TO_TRY.get(t_cur, 1.0))
    if rate_to <= 0:
        rate_to = 1.0
    return round((amount * rate_from) / rate_to, 2)


def convert_delta_to_base(
    delta: float,
    from_currency: str,
    base_currency: str,
    rates_to_try: dict[str, float],
) -> float:
    """Hedef birikim eklemelerini yüksek hassasiyetle hedef para birimine çevirir."""
    f_cur = (from_currency or "TRY").upper()
    b_cur = (base_currency or "TRY").upper()
    if f_cur == b_cur:
        return round(float(delta), 2)
    rate_from = float(rates_to_try.get(f_cur) or REFERENCE_FX_TO_TRY.get(f_cur, 1.0))
    rate_to = float(rates_to_try.get(b_cur) or REFERENCE_FX_TO_TRY.get(b_cur, 1.0))
    if rate_to <= 0:
        rate_to = 1.0
    return round((float(delta) * rate_from) / rate_to, 6)


class BudgetStorage:
    """butce_verileri.json üzerinde iş parçacığı güvenli veri katmanı."""

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path: Path = data_path or DATA_FILE
        self._lock = threading.RLock()
        self._data: dict[str, Any] = self._load_or_init()

    def _load_or_init(self) -> dict[str, Any]:
        if self.data_path.exists():
            try:
                raw = json.loads(self.data_path.read_text(encoding="utf-8"))
                normalized = self._normalize_data(raw)
                return normalized
            except (json.JSONDecodeError, OSError):
                # Bozuk dosya varsa yedekleyip temiz şema başlat
                backup = self.data_path.with_suffix(".corrupt.bak")
                try:
                    if not backup.exists():
                        self.data_path.replace(backup)
                except OSError:
                    pass
        data = default_data_schema()
        self._write_atomic(data)
        return data

    def _write_atomic(self, data: dict[str, Any]) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.data_path.with_suffix(".json.tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, self.data_path)

    def _save(self) -> None:
        self._write_atomic(self._data)

    def _normalize_data(self, raw: Any) -> dict[str, Any]:
        """Eksik alanları tamamlar ve her kayıtta baseAmount/baseCurrency garantiler."""
        base = default_data_schema()
        if not isinstance(raw, dict):
            return base

        settings = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
        currency = str(settings.get("currency", "TRY")).upper()
        if currency not in SUPPORTED_CURRENCIES:
            currency = "TRY"

        rates = dict(REFERENCE_FX_TO_TRY)
        if isinstance(settings.get("lastRatesToTry"), dict):
            for k, v in settings["lastRatesToTry"].items():
                ku = str(k).upper()
                if ku in SUPPORTED_CURRENCIES and _safe_float(v) > 0:
                    rates[ku] = _safe_float(v)
        rates["TRY"] = 1.0

        mb_limit = _safe_float(settings.get("monthlyBudgetLimit"), 40000.0)
        mb_base_limit = _safe_float(settings.get("monthlyBudgetBaseLimit"), mb_limit)
        mb_base_cur = str(settings.get("monthlyBudgetBaseCurrency", currency)).upper()
        if mb_base_cur not in SUPPORTED_CURRENCIES:
            mb_base_cur = currency

        theme_preset = str(settings.get("themePreset", "obsidian"))
        default_theme = THEME_PRESETS.get(theme_preset, THEME_PRESETS["obsidian"])
        raw_theme = settings.get("theme") if isinstance(settings.get("theme"), dict) else {}
        theme = {
            "name": str(raw_theme.get("name", default_theme["name"])),
            "mode": "light" if raw_theme.get("mode") == "light" else "dark",
            "bg": str(raw_theme.get("bg", default_theme["bg"])),
            "card": str(raw_theme.get("card", default_theme["card"])),
            "button": str(raw_theme.get("button", default_theme["button"])),
            "text": str(raw_theme.get("text", default_theme["text"])),
        }

        font = str(settings.get("font", "system"))
        if font not in FONT_PRESETS:
            font = "system"

        raw_markets = settings.get("markets") if isinstance(settings.get("markets"), dict) else {}

        raw_custom_fx = raw_markets.get("customForex") if isinstance(raw_markets.get("customForex"), list) else []
        custom_fx = [str(c).strip().upper() for c in raw_custom_fx if str(c).strip().isalpha() and len(str(c).strip()) == 3]

        raw_custom_cr = raw_markets.get("customCrypto") if isinstance(raw_markets.get("customCrypto"), list) else []
        custom_cr = [str(c).strip().upper() for c in raw_custom_cr if str(c).strip().isalnum() and 2 <= len(str(c).strip()) <= 10]

        raw_custom_st = raw_markets.get("customStocks") if isinstance(raw_markets.get("customStocks"), list) else []
        custom_st: list[dict[str, str]] = []
        seen_st: set[str] = set()
        for item in raw_custom_st:
            if isinstance(item, dict) and item.get("code"):
                code = str(item["code"]).strip().upper().replace(".IS", "")
                name = str(item.get("name") or code).strip()
            elif isinstance(item, str) and item.strip():
                code = item.strip().upper().replace(".IS", "")
                name = code
            else:
                continue
            if code and code not in seen_st:
                seen_st.add(code)
                custom_st.append({"code": code, "name": name})

        markets_pref = {
            "activeTab": raw_markets.get("activeTab") if raw_markets.get("activeTab") in ("fx_gold", "crypto", "bist") else "fx_gold",
            "mode": raw_markets.get("mode") if raw_markets.get("mode") in ("mini", "normal", "expanded") else "mini",
            "width": max(340, min(920, int(_safe_float(raw_markets.get("width"), 470)))),
            "height": max(280, min(780, int(_safe_float(raw_markets.get("height"), 500)))),
            "customForex": list(dict.fromkeys(custom_fx)),
            "customCrypto": list(dict.fromkeys(custom_cr)),
            "customStocks": custom_st,
            "anchor": _norm_anchor(raw_markets.get("anchor")),
        }

        normalized_settings = {
            "currency": currency,
            "monthlyBudgetLimit": convert_lossless(mb_base_limit, mb_base_cur, currency, rates),
            "monthlyBudgetBaseLimit": round(mb_base_limit, 6),
            "monthlyBudgetBaseCurrency": mb_base_cur,
            "font": font,
            "themePreset": theme_preset,
            "theme": theme,
            "lastRatesToTry": rates,
            "markets": markets_pref,
        }

        # Kategoriler
        raw_cats = raw.get("categories")
        categories: list[dict[str, Any]] = []
        if isinstance(raw_cats, list) and len(raw_cats) > 0:
            for item in raw_cats:
                if not isinstance(item, dict) or not item.get("name"):
                    continue
                c_type = "income" if item.get("type") == "income" else "expense"
                lim = max(0.0, _safe_float(item.get("limit"), 0.0))
                b_lim = max(0.0, _safe_float(item.get("baseLimit"), lim))
                b_cur = str(item.get("baseCurrency", currency)).upper()
                if b_cur not in SUPPORTED_CURRENCIES:
                    b_cur = currency
                categories.append(
                    {
                        "id": str(item.get("id") or _new_id("cat")),
                        "name": str(item["name"]).strip(),
                        "type": c_type,
                        "color": str(item.get("color") or "#10B981"),
                        "limit": 0.0 if c_type == "income" else convert_lossless(b_lim, b_cur, currency, rates),
                        "baseLimit": 0.0 if c_type == "income" else round(b_lim, 6),
                        "baseCurrency": b_cur,
                    }
                )
        if not categories:
            categories = [
                {
                    **dict(c),
                    "limit": convert_lossless(c["baseLimit"], c["baseCurrency"], currency, rates),
                }
                for c in DEFAULT_CATEGORIES
            ]

        cat_by_id = {c["id"]: c for c in categories}

        # İşlemler
        transactions: list[dict[str, Any]] = []
        for item in raw.get("transactions", []) if isinstance(raw.get("transactions"), list) else []:
            if not isinstance(item, dict):
                continue
            t_type = "income" if item.get("type") == "income" else "expense"
            amt = max(0.0, _safe_float(item.get("amount"), 0.0))
            b_amt = max(0.0, _safe_float(item.get("baseAmount"), amt))
            b_cur = str(item.get("baseCurrency", item.get("currency", currency))).upper()
            if b_cur not in SUPPORTED_CURRENCIES:
                b_cur = currency
            cat_id = str(item.get("categoryId") or "")
            cat_name = str(item.get("categoryName") or (cat_by_id.get(cat_id, {}).get("name")) or "Diğer")
            desc = str(item.get("description") or "").strip() or cat_name
            tx_date = str(item.get("date") or date.today().isoformat())[:10]
            transactions.append(
                {
                    "id": str(item.get("id") or _new_id("tx")),
                    "type": t_type,
                    "categoryId": cat_id,
                    "categoryName": cat_name,
                    "description": desc,
                    "date": tx_date,
                    "amount": convert_lossless(b_amt, b_cur, currency, rates),
                    "currency": currency,
                    "baseAmount": round(b_amt, 6),
                    "baseCurrency": b_cur,
                    "recurringId": item.get("recurringId"),
                    "createdAt": str(item.get("createdAt") or _now_iso()),
                }
            )

        # Tasarruf hedefleri
        goals: list[dict[str, Any]] = []
        for item in raw.get("goals", []) if isinstance(raw.get("goals"), list) else []:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            t_amt = max(0.0, _safe_float(item.get("targetAmount"), 0.0))
            c_amt = max(0.0, _safe_float(item.get("currentAmount"), 0.0))
            bt_amt = max(0.0, _safe_float(item.get("baseTargetAmount"), t_amt))
            bc_amt = max(0.0, _safe_float(item.get("baseCurrentAmount"), c_amt))
            b_cur = str(item.get("baseCurrency", currency)).upper()
            if b_cur not in SUPPORTED_CURRENCIES:
                b_cur = currency
            goals.append(
                {
                    "id": str(item.get("id") or _new_id("goal")),
                    "name": str(item["name"]).strip(),
                    "targetAmount": convert_lossless(bt_amt, b_cur, currency, rates),
                    "currentAmount": convert_lossless(bc_amt, b_cur, currency, rates),
                    "baseTargetAmount": round(bt_amt, 6),
                    "baseCurrentAmount": round(bc_amt, 6),
                    "baseCurrency": b_cur,
                    "deadline": str(item.get("deadline") or ""),
                    "color": str(item.get("color") or "#10B981"),
                    "note": str(item.get("note") or ""),
                    "createdAt": str(item.get("createdAt") or _now_iso()),
                }
            )

        # Sabit (tekrarlayan) işlemler
        recurring: list[dict[str, Any]] = []
        for item in raw.get("recurring", []) if isinstance(raw.get("recurring"), list) else []:
            if not isinstance(item, dict):
                continue
            r_type = "income" if item.get("type") == "income" else "expense"
            amt = max(0.0, _safe_float(item.get("amount"), 0.0))
            b_amt = max(0.0, _safe_float(item.get("baseAmount"), amt))
            b_cur = str(item.get("baseCurrency", currency)).upper()
            if b_cur not in SUPPORTED_CURRENCIES:
                b_cur = currency
            cat_id = str(item.get("categoryId") or "")
            cat_name = str(item.get("categoryName") or (cat_by_id.get(cat_id, {}).get("name")) or "Diğer")
            desc = str(item.get("description") or "").strip() or cat_name
            day = max(1, min(31, int(_safe_float(item.get("dayOfMonth"), 1))))
            recurring.append(
                {
                    "id": str(item.get("id") or _new_id("rec")),
                    "type": r_type,
                    "categoryId": cat_id,
                    "categoryName": cat_name,
                    "description": desc,
                    "dayOfMonth": day,
                    "amount": convert_lossless(b_amt, b_cur, currency, rates),
                    "baseAmount": round(b_amt, 6),
                    "baseCurrency": b_cur,
                    "active": bool(item.get("active", True)),
                    "createdAt": str(item.get("createdAt") or _now_iso()),
                }
            )

        return {
            "schemaVersion": 1,
            "settings": normalized_settings,
            "categories": categories,
            "transactions": transactions,
            "goals": goals,
            "recurring": recurring,
        }

    # --- Okuma ---

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "data": copy.deepcopy(self._data),
                "meta": {
                    "themePresets": THEME_PRESETS,
                    "fontPresets": FONT_PRESETS,
                    "dataFile": str(self.data_path),
                },
            }

    def get_monthly_summary(self, month: str) -> dict[str, Any]:
        """Seçili ay (YYYY-MM) için özet, bütçe kullanımı, kategori dağılımı ve uyarılar."""
        with self._lock:
            settings = self._data["settings"]
            currency = settings["currency"]
            txs = [t for t in self._data["transactions"] if str(t.get("date", "")).startswith(month)]

            total_income = round(sum(t["amount"] for t in txs if t["type"] == "income"), 2)
            total_expense = round(sum(t["amount"] for t in txs if t["type"] == "expense"), 2)
            net_balance = round(total_income - total_expense, 2)

            monthly_limit = float(settings.get("monthlyBudgetLimit") or 0.0)
            budget_ratio = (total_expense / monthly_limit) if monthly_limit > 0 else 0.0
            budget_status = self._budget_status(budget_ratio, monthly_limit)

            # Kategori bazlı harcama ve gelir toplamları
            spent_by_cat: dict[str, float] = {}
            count_by_cat: dict[str, int] = {}
            income_by_cat: dict[str, float] = {}
            for t in txs:
                cid = t.get("categoryId") or f"name:{t.get('categoryName', 'Diğer')}"
                count_by_cat[cid] = count_by_cat.get(cid, 0) + 1
                if t["type"] == "expense":
                    spent_by_cat[cid] = round(spent_by_cat.get(cid, 0.0) + t["amount"], 2)
                else:
                    income_by_cat[cid] = round(income_by_cat.get(cid, 0.0) + t["amount"], 2)

            category_cards: list[dict[str, Any]] = []
            alerts: list[dict[str, Any]] = []

            if monthly_limit > 0 and budget_status != "ok":
                alerts.append(
                    {
                        "scope": "overall",
                        "level": budget_status,
                        "title": "Genel Aylık Bütçe",
                        "spent": total_expense,
                        "limit": monthly_limit,
                        "percent": round(budget_ratio * 100, 1),
                        "message": (
                            f"Genel aylık gider limitini aştınız (%{round(budget_ratio * 100, 1)})."
                            if budget_status == "exceeded"
                            else f"Genel aylık gider limitinin %{round(budget_ratio * 100, 1)} seviyesine ulaştınız."
                        ),
                    }
                )

            for cat in self._data["categories"]:
                cid = cat["id"]
                if cat["type"] == "expense":
                    spent = spent_by_cat.get(cid, 0.0)
                    lim = float(cat.get("limit") or 0.0)
                    ratio = (spent / lim) if lim > 0 else 0.0
                    status = self._budget_status(ratio, lim)
                    category_cards.append(
                        {
                            "id": cid,
                            "name": cat["name"],
                            "type": "expense",
                            "color": cat["color"],
                            "spent": spent,
                            "limit": lim,
                            "percent": round(ratio * 100, 1) if lim > 0 else 0.0,
                            "status": status,
                            "txCount": count_by_cat.get(cid, 0),
                        }
                    )
                    if lim > 0 and status != "ok":
                        alerts.append(
                            {
                                "scope": "category",
                                "categoryId": cid,
                                "level": status,
                                "title": cat["name"],
                                "spent": spent,
                                "limit": lim,
                                "percent": round(ratio * 100, 1),
                                "message": (
                                    f"{cat['name']} bütçe limiti aşıldı (%{round(ratio * 100, 1)})."
                                    if status == "exceeded"
                                    else f"{cat['name']} bütçe limitinin %{round(ratio * 100, 1)} sınırına ulaştı."
                                ),
                            }
                        )
                else:
                    earned = income_by_cat.get(cid, 0.0)
                    category_cards.append(
                        {
                            "id": cid,
                            "name": cat["name"],
                            "type": "income",
                            "color": cat["color"],
                            "spent": earned,
                            "limit": 0.0,
                            "percent": 0.0,
                            "status": "ok",
                            "txCount": count_by_cat.get(cid, 0),
                        }
                    )

            # Sabit işlemlerden bu aya kaç tanesi uygulanmış
            applied_recurring_ids = {t.get("recurringId") for t in txs if t.get("recurringId")}

            return {
                "month": month,
                "currency": currency,
                "totalIncome": total_income,
                "totalExpense": total_expense,
                "netBalance": net_balance,
                "monthlyBudgetLimit": monthly_limit,
                "budgetUsagePercent": round(budget_ratio * 100, 1) if monthly_limit > 0 else 0.0,
                "budgetStatus": budget_status,
                "transactionCount": len(txs),
                "categoryBreakdown": category_cards,
                "alerts": alerts,
                "appliedRecurringIds": sorted(x for x in applied_recurring_ids if x),
            }

    @staticmethod
    def _budget_status(ratio: float, limit: float) -> str:
        if limit <= 0:
            return "ok"
        if ratio > BUDGET_EXCEEDED_RATIO:
            return "exceeded"
        if ratio >= BUDGET_WARNING_RATIO:
            return "warning"
        return "ok"

    def get_annual_report(self, year: int) -> dict[str, Any]:
        """Seçili yıl için 12 aylık gelir/gider grafiği ve döküm tablosu."""
        with self._lock:
            currency = self._data["settings"]["currency"]
            month_names = [
                "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
                "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
            ]
            months: list[dict[str, Any]] = []
            for m in range(1, 13):
                ym = f"{year:04d}-{m:02d}"
                months.append(
                    {
                        "month": ym,
                        "index": m,
                        "label": month_names[m - 1],
                        "shortLabel": month_names[m - 1][:3],
                        "income": 0.0,
                        "expense": 0.0,
                        "net": 0.0,
                        "txCount": 0,
                    }
                )

            prefix = f"{year:04d}-"

            for tx in self._data["transactions"]:
                d = str(tx.get("date", ""))
                if not d.startswith(prefix) or len(d) < 7:
                    continue
                try:
                    m_idx = int(d[5:7]) - 1
                except ValueError:
                    continue
                if not (0 <= m_idx < 12):
                    continue
                row = months[m_idx]
                row["txCount"] += 1
                if tx["type"] == "income":
                    row["income"] = round(row["income"] + tx["amount"], 2)
                else:
                    row["expense"] = round(row["expense"] + tx["amount"], 2)

            total_income = 0.0
            total_expense = 0.0
            for row in months:
                row["net"] = round(row["income"] - row["expense"], 2)
                row["savingsRate"] = (
                    round((row["net"] / row["income"]) * 100, 1) if row["income"] > 0 else 0.0
                )
                total_income = round(total_income + row["income"], 2)
                total_expense = round(total_expense + row["expense"], 2)

            total_net = round(total_income - total_expense, 2)
            savings_rate = round((total_net / total_income) * 100, 1) if total_income > 0 else 0.0

            return {
                "year": year,
                "currency": currency,
                "months": months,
                "totals": {
                    "income": total_income,
                    "expense": total_expense,
                    "net": total_net,
                    "savingsRate": savings_rate,
                    "avgMonthlyExpense": round(total_expense / 12, 2),
                    "avgMonthlyIncome": round(total_income / 12, 2),
                },
            }

    # --- İşlemler CRUD ---

    def _find_category(self, category_id: str | None, category_name: str | None, tx_type: str) -> dict[str, Any]:
        if category_id:
            for c in self._data["categories"]:
                if c["id"] == category_id:
                    return c
        if category_name:
            target = category_name.strip().lower()
            for c in self._data["categories"]:
                if c["name"].strip().lower() == target and c["type"] == tx_type:
                    return c
            for c in self._data["categories"]:
                if c["name"].strip().lower() == target:
                    return c
        # Varsayılan eşleşen ilk kategori
        for c in self._data["categories"]:
            if c["type"] == tx_type:
                return c
        return self._data["categories"][0]

    def add_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            currency = self._data["settings"]["currency"]
            tx_type = "income" if payload.get("type") == "income" else "expense"
            amount = _safe_float(payload.get("amount"), -1.0)
            if amount <= 0:
                raise ValueError("Tutar sıfırdan büyük olmalıdır.")

            cat = self._find_category(payload.get("categoryId"), payload.get("categoryName"), tx_type)
            # Açıklama isteğe bağlıdır; boş bırakılırsa kategori adı yazılır
            description = str(payload.get("description") or "").strip() or cat["name"]
            tx_date = str(payload.get("date") or date.today().isoformat())[:10]

            tx = {
                "id": _new_id("tx"),
                "type": tx_type,
                "categoryId": cat["id"],
                "categoryName": cat["name"],
                "description": description,
                "date": tx_date,
                "amount": round(amount, 2),
                "currency": currency,
                "baseAmount": round(amount, 2),
                "baseCurrency": currency,
                "recurringId": payload.get("recurringId"),
                "createdAt": _now_iso(),
            }
            self._data["transactions"].append(tx)
            self._save()
            return copy.deepcopy(tx)

    def update_transaction(self, tx_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            currency = self._data["settings"]["currency"]
            for tx in self._data["transactions"]:
                if tx["id"] == tx_id:
                    tx_type = "income" if payload.get("type", tx["type"]) == "income" else "expense"
                    cat = self._find_category(
                        payload.get("categoryId", tx["categoryId"]),
                        payload.get("categoryName", tx["categoryName"]),
                        tx_type,
                    )
                    if "amount" in payload:
                        new_amount = _safe_float(payload.get("amount"), -1.0)
                        if new_amount <= 0:
                            raise ValueError("Tutar sıfırdan büyük olmalıdır.")
                        # Tutar kullanıcı tarafından değiştirildiyse yeni temel değer aktif para biriminden alınır
                        if round(new_amount, 2) != round(tx["amount"], 2):
                            tx["amount"] = round(new_amount, 2)
                            tx["currency"] = currency
                            tx["baseAmount"] = round(new_amount, 2)
                            tx["baseCurrency"] = currency

                    tx["type"] = tx_type
                    tx["categoryId"] = cat["id"]
                    tx["categoryName"] = cat["name"]
                    if "description" in payload:
                        desc = str(payload.get("description") or "").strip()
                        tx["description"] = desc or cat["name"]
                    if "date" in payload and payload["date"]:
                        tx["date"] = str(payload["date"])[:10]
                    self._save()
                    return copy.deepcopy(tx)
            raise KeyError("İşlem bulunamadı.")

    def delete_transaction(self, tx_id: str) -> bool:
        with self._lock:
            before = len(self._data["transactions"])
            self._data["transactions"] = [t for t in self._data["transactions"] if t["id"] != tx_id]
            if len(self._data["transactions"]) == before:
                return False
            self._save()
            return True

    # --- Kategoriler CRUD ---

    def add_category(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            name = str(payload.get("name") or "").strip()
            if not name:
                raise ValueError("Kategori adı boş olamaz.")
            c_type = "income" if payload.get("type") == "income" else "expense"
            for existing in self._data["categories"]:
                if existing["name"].strip().lower() == name.lower() and existing["type"] == c_type:
                    raise ValueError("Bu isimde bir kategori zaten mevcut.")

            currency = self._data["settings"]["currency"]
            limit = 0.0 if c_type == "income" else max(0.0, _safe_float(payload.get("limit"), 0.0))
            color = str(payload.get("color") or "#10B981").strip()
            cat = {
                "id": _new_id("cat"),
                "name": name,
                "type": c_type,
                "color": color,
                "limit": round(limit, 2),
                "baseLimit": round(limit, 2),
                "baseCurrency": currency,
            }
            self._data["categories"].append(cat)
            self._save()
            return copy.deepcopy(cat)

    def update_category(self, cat_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            currency = self._data["settings"]["currency"]
            for cat in self._data["categories"]:
                if cat["id"] == cat_id:
                    if "name" in payload:
                        new_name = str(payload.get("name") or "").strip()
                        if not new_name:
                            raise ValueError("Kategori adı boş olamaz.")
                        cat["name"] = new_name
                        # İlişkili işlemlerin kategori adını güncel tut
                        for tx in self._data["transactions"]:
                            if tx.get("categoryId") == cat_id:
                                tx["categoryName"] = new_name
                        for rec in self._data["recurring"]:
                            if rec.get("categoryId") == cat_id:
                                rec["categoryName"] = new_name
                    if "color" in payload and payload["color"]:
                        cat["color"] = str(payload["color"]).strip()
                    if "limit" in payload and cat["type"] == "expense":
                        new_lim = max(0.0, _safe_float(payload.get("limit"), 0.0))
                        if round(new_lim, 2) != round(cat["limit"], 2):
                            cat["limit"] = round(new_lim, 2)
                            cat["baseLimit"] = round(new_lim, 2)
                            cat["baseCurrency"] = currency
                    self._save()
                    return copy.deepcopy(cat)
            raise KeyError("Kategori bulunamadı.")

    def delete_category(self, cat_id: str) -> bool:
        with self._lock:
            target = next((c for c in self._data["categories"] if c["id"] == cat_id), None)
            if not target:
                return False
            same_type = [c for c in self._data["categories"] if c["type"] == target["type"]]
            if len(same_type) <= 1:
                raise ValueError("Her türde en az bir kategori kalmalıdır.")
            self._data["categories"] = [c for c in self._data["categories"] if c["id"] != cat_id]
            self._save()
            return True

    # --- Tasarruf Hedefleri CRUD ---

    def add_goal(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            name = str(payload.get("name") or "").strip()
            if not name:
                raise ValueError("Hedef adı boş olamaz.")
            target = _safe_float(payload.get("targetAmount"), -1.0)
            if target <= 0:
                raise ValueError("Hedef tutar sıfırdan büyük olmalıdır.")
            current = max(0.0, _safe_float(payload.get("currentAmount"), 0.0))
            currency = self._data["settings"]["currency"]
            goal = {
                "id": _new_id("goal"),
                "name": name,
                "targetAmount": round(target, 2),
                "currentAmount": round(current, 2),
                "baseTargetAmount": round(target, 2),
                "baseCurrentAmount": round(current, 2),
                "baseCurrency": currency,
                "deadline": str(payload.get("deadline") or ""),
                "color": str(payload.get("color") or "#10B981"),
                "note": str(payload.get("note") or "").strip(),
                "createdAt": _now_iso(),
            }
            self._data["goals"].append(goal)
            self._save()
            return copy.deepcopy(goal)

    def update_goal(self, goal_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            currency = self._data["settings"]["currency"]
            for g in self._data["goals"]:
                if g["id"] == goal_id:
                    if "name" in payload and str(payload["name"]).strip():
                        g["name"] = str(payload["name"]).strip()
                    if "targetAmount" in payload:
                        val = _safe_float(payload["targetAmount"], -1.0)
                        if val <= 0:
                            raise ValueError("Hedef tutar sıfırdan büyük olmalıdır.")
                        if round(val, 2) != round(g["targetAmount"], 2):
                            g["targetAmount"] = round(val, 2)
                            g["baseTargetAmount"] = round(val, 2)
                            # Eğer currentAmount da güncellendiyse veya hedef para birimi aynıysa tutarlı kalır
                            if g["baseCurrency"] != currency:
                                rates = self._data["settings"]["lastRatesToTry"]
                                g["baseCurrentAmount"] = convert_lossless(
                                    g["baseCurrentAmount"], g["baseCurrency"], currency, rates
                                )
                                g["currentAmount"] = g["baseCurrentAmount"]
                                g["baseCurrency"] = currency
                    if "currentAmount" in payload:
                        cur_val = max(0.0, _safe_float(payload["currentAmount"], 0.0))
                        if round(cur_val, 2) != round(g["currentAmount"], 2):
                            rates = self._data["settings"]["lastRatesToTry"]
                            g["currentAmount"] = round(cur_val, 2)
                            g["baseCurrentAmount"] = convert_delta_to_base(
                                cur_val, currency, g["baseCurrency"], rates
                            )
                    if "deadline" in payload:
                        g["deadline"] = str(payload.get("deadline") or "")
                    if "color" in payload and payload["color"]:
                        g["color"] = str(payload["color"])
                    if "note" in payload:
                        g["note"] = str(payload.get("note") or "").strip()
                    self._save()
                    return copy.deepcopy(g)
            raise KeyError("Hedef bulunamadı.")

    def contribute_goal(self, goal_id: str, delta_amount: float) -> dict[str, Any]:
        with self._lock:
            delta = _safe_float(delta_amount, 0.0)
            if delta == 0:
                raise ValueError("Birikim tutarı sıfır olamaz.")
            currency = self._data["settings"]["currency"]
            rates = self._data["settings"]["lastRatesToTry"]
            for g in self._data["goals"]:
                if g["id"] == goal_id:
                    base_delta = convert_delta_to_base(delta, currency, g["baseCurrency"], rates)
                    g["baseCurrentAmount"] = max(0.0, round(g["baseCurrentAmount"] + base_delta, 6))
                    g["currentAmount"] = convert_lossless(
                        g["baseCurrentAmount"], g["baseCurrency"], currency, rates
                    )
                    self._save()
                    return copy.deepcopy(g)
            raise KeyError("Hedef bulunamadı.")

    def delete_goal(self, goal_id: str) -> bool:
        with self._lock:
            before = len(self._data["goals"])
            self._data["goals"] = [g for g in self._data["goals"] if g["id"] != goal_id]
            if len(self._data["goals"]) == before:
                return False
            self._save()
            return True

    # --- Sabit (Tekrarlayan) İşlemler ---

    def add_recurring(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            r_type = "income" if payload.get("type") == "income" else "expense"
            amount = _safe_float(payload.get("amount"), -1.0)
            if amount <= 0:
                raise ValueError("Tutar sıfırdan büyük olmalıdır.")
            cat = self._find_category(payload.get("categoryId"), payload.get("categoryName"), r_type)
            description = str(payload.get("description") or "").strip() or cat["name"]
            day = max(1, min(31, int(_safe_float(payload.get("dayOfMonth"), 1))))
            currency = self._data["settings"]["currency"]
            rec = {
                "id": _new_id("rec"),
                "type": r_type,
                "categoryId": cat["id"],
                "categoryName": cat["name"],
                "description": description,
                "dayOfMonth": day,
                "amount": round(amount, 2),
                "baseAmount": round(amount, 2),
                "baseCurrency": currency,
                "active": bool(payload.get("active", True)),
                "createdAt": _now_iso(),
            }
            self._data["recurring"].append(rec)
            self._save()
            return copy.deepcopy(rec)

    def update_recurring(self, rec_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            currency = self._data["settings"]["currency"]
            for rec in self._data["recurring"]:
                if rec["id"] == rec_id:
                    r_type = "income" if payload.get("type", rec["type"]) == "income" else "expense"
                    cat = self._find_category(
                        payload.get("categoryId", rec["categoryId"]),
                        payload.get("categoryName", rec["categoryName"]),
                        r_type,
                    )
                    if "amount" in payload:
                        val = _safe_float(payload["amount"], -1.0)
                        if val <= 0:
                            raise ValueError("Tutar sıfırdan büyük olmalıdır.")
                        if round(val, 2) != round(rec["amount"], 2):
                            rec["amount"] = round(val, 2)
                            rec["baseAmount"] = round(val, 2)
                            rec["baseCurrency"] = currency
                    rec["type"] = r_type
                    rec["categoryId"] = cat["id"]
                    rec["categoryName"] = cat["name"]
                    if "description" in payload:
                        rec["description"] = str(payload.get("description") or "").strip() or cat["name"]
                    if "dayOfMonth" in payload:
                        rec["dayOfMonth"] = max(1, min(31, int(_safe_float(payload["dayOfMonth"], 1))))
                    if "active" in payload:
                        rec["active"] = bool(payload["active"])
                    self._save()
                    return copy.deepcopy(rec)
            raise KeyError("Sabit işlem bulunamadı.")

    def delete_recurring(self, rec_id: str) -> bool:
        with self._lock:
            before = len(self._data["recurring"])
            self._data["recurring"] = [r for r in self._data["recurring"] if r["id"] != rec_id]
            if len(self._data["recurring"]) == before:
                return False
            self._save()
            return True

    def apply_recurring_to_month(self, month: str, recurring_id: str | None = None) -> dict[str, Any]:
        """Aktif sabit işlemleri (veya tek bir sabit işlemi) seçili aya uygular."""
        with self._lock:
            try:
                year_str, mon_str = month.split("-")[:2]
                year_i, mon_i = int(year_str), int(mon_str)
            except ValueError as exc:
                raise ValueError("Geçersiz ay formatı (YYYY-MM olmalı).") from exc

            # Ayın son gününü bul
            if mon_i == 12:
                max_day = 31
            else:
                max_day = (date(year_i, mon_i + 1, 1) - date(year_i, mon_i, 1)).days

            existing_rec_ids = {
                tx.get("recurringId")
                for tx in self._data["transactions"]
                if str(tx.get("date", "")).startswith(month) and tx.get("recurringId")
            }

            currency = self._data["settings"]["currency"]
            rates = self._data["settings"]["lastRatesToTry"]
            created: list[dict[str, Any]] = []
            skipped = 0

            targets = self._data["recurring"]
            if recurring_id:
                targets = [r for r in targets if r["id"] == recurring_id]
            else:
                targets = [r for r in targets if r.get("active", True)]

            for rec in targets:
                if rec["id"] in existing_rec_ids:
                    skipped += 1
                    continue
                day = min(max_day, max(1, int(rec.get("dayOfMonth", 1))))
                tx_date = f"{year_i:04d}-{mon_i:02d}-{day:02d}"
                tx = {
                    "id": _new_id("tx"),
                    "type": rec["type"],
                    "categoryId": rec["categoryId"],
                    "categoryName": rec["categoryName"],
                    "description": rec["description"] or rec["categoryName"],
                    "date": tx_date,
                    "amount": convert_lossless(rec["baseAmount"], rec["baseCurrency"], currency, rates),
                    "currency": currency,
                    "baseAmount": rec["baseAmount"],
                    "baseCurrency": rec["baseCurrency"],
                    "recurringId": rec["id"],
                    "createdAt": _now_iso(),
                }
                self._data["transactions"].append(tx)
                created.append(tx)

            if created:
                self._save()

            return {"created": created, "createdCount": len(created), "skippedCount": skipped}

    # --- Ayarlar & Kayıpsız Kur Dönüşümü ---

    def update_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            settings = self._data["settings"]
            currency = settings["currency"]

            if "monthlyBudgetLimit" in payload:
                val = max(0.0, _safe_float(payload["monthlyBudgetLimit"], 0.0))
                if round(val, 2) != round(settings["monthlyBudgetLimit"], 2):
                    settings["monthlyBudgetLimit"] = round(val, 2)
                    settings["monthlyBudgetBaseLimit"] = round(val, 2)
                    settings["monthlyBudgetBaseCurrency"] = currency

            if "font" in payload and payload["font"] in FONT_PRESETS:
                settings["font"] = payload["font"]

            if "themePreset" in payload:
                preset_key = str(payload["themePreset"])
                settings["themePreset"] = preset_key
                if preset_key in THEME_PRESETS and "theme" not in payload:
                    settings["theme"] = dict(THEME_PRESETS[preset_key])

            if "theme" in payload and isinstance(payload["theme"], dict):
                t = payload["theme"]
                cur_t = settings["theme"]
                for key in ("name", "mode", "bg", "card", "button", "text"):
                    if key in t and t[key]:
                        cur_t[key] = str(t[key])
                cur_t["mode"] = "light" if cur_t.get("mode") == "light" else "dark"

            self._save()
            return copy.deepcopy(settings)

    def update_market_preferences(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._apply_market_prefs(payload)
            self._save()
            return copy.deepcopy(self._data["settings"]["markets"])

    def _apply_market_prefs(self, payload: dict[str, Any]) -> None:
        m = self._data["settings"]["markets"]
        if payload.get("activeTab") in ("fx_gold", "crypto", "bist"):
            m["activeTab"] = payload["activeTab"]
        if "anchor" in payload:
            m["anchor"] = _norm_anchor(payload.get("anchor"))
        if payload.get("mode") in ("mini", "normal", "expanded"):
            m["mode"] = payload["mode"]
        if "width" in payload:
            m["width"] = max(340, min(920, int(_safe_float(payload["width"], m["width"]))))
        if "height" in payload:
            m["height"] = max(280, min(780, int(_safe_float(payload["height"], m["height"]))))

    def add_custom_market(self, category: str, code: str, name: str | None = None) -> dict[str, Any]:
        with self._lock:
            m = self._data["settings"]["markets"]
            clean = str(code or "").strip().upper()
            if category == "forex":
                clean = clean.replace("/TRY", "").replace("TRY", "") if len(clean) > 3 else clean
                if not clean.isalpha() or len(clean) != 3 or clean == "TRY":
                    raise ValueError("Geçerli bir 3 harfli döviz kodu girin (ör. NOK, SEK, AZN, CNY).")
                lst = m.setdefault("customForex", [])
                if clean not in lst:
                    lst.append(clean)
            elif category == "crypto":
                clean = clean.replace("-USD", "").replace("USDT", "").replace("/USD", "")
                if not clean.isalnum() or not (2 <= len(clean) <= 10):
                    raise ValueError("Geçerli bir coin sembolü girin (ör. SUI, PEPE, ARB, DOT).")
                lst = m.setdefault("customCrypto", [])
                if clean not in lst:
                    lst.append(clean)
            elif category == "stock":
                clean = clean.replace(".IS", "")
                if not clean.isalnum() or not (2 <= len(clean) <= 10):
                    raise ValueError("Geçerli bir BIST hisse kodu girin (ör. ASTOR, SASA, PGSUS, TABGD).")
                lst = m.setdefault("customStocks", [])
                if not any(x["code"] == clean for x in lst):
                    lst.append({"code": clean, "name": (name or clean).strip()})
            else:
                raise ValueError("Geçersiz piyasa kategorisi.")
            self._save()
            return copy.deepcopy(m)

    def remove_custom_market(self, category: str, code: str) -> dict[str, Any]:
        with self._lock:
            m = self._data["settings"]["markets"]
            clean = str(code or "").strip().upper().replace(".IS", "")
            if category == "forex":
                m["customForex"] = [x for x in m.get("customForex", []) if x != clean]
            elif category == "crypto":
                m["customCrypto"] = [x for x in m.get("customCrypto", []) if x != clean]
            elif category == "stock":
                m["customStocks"] = [x for x in m.get("customStocks", []) if x.get("code") != clean]
            else:
                raise ValueError("Geçersiz piyasa kategorisi.")
            self._save()
            return copy.deepcopy(m)

    def switch_currency(self, new_currency: str, rates_to_try: dict[str, float]) -> dict[str, Any]:
        """Tüm tutar, limit, hedef ve sabit işlemleri baseAmount/baseCurrency üzerinden kayıpsız dönüştürür."""
        with self._lock:
            target = str(new_currency or "TRY").upper()
            if target not in SUPPORTED_CURRENCIES:
                raise ValueError(f"Desteklenmeyen para birimi: {target}")

            merged_rates = dict(REFERENCE_FX_TO_TRY)
            merged_rates.update(self._data["settings"].get("lastRatesToTry", {}))
            for k, v in (rates_to_try or {}).items():
                ku = str(k).upper()
                if ku in SUPPORTED_CURRENCIES and _safe_float(v) > 0:
                    merged_rates[ku] = float(v)
            merged_rates["TRY"] = 1.0

            settings = self._data["settings"]
            settings["currency"] = target
            settings["lastRatesToTry"] = merged_rates
            settings["monthlyBudgetLimit"] = convert_lossless(
                settings["monthlyBudgetBaseLimit"],
                settings["monthlyBudgetBaseCurrency"],
                target,
                merged_rates,
            )

            for cat in self._data["categories"]:
                if cat["type"] == "expense":
                    cat["limit"] = convert_lossless(
                        cat["baseLimit"], cat["baseCurrency"], target, merged_rates
                    )

            for tx in self._data["transactions"]:
                tx["amount"] = convert_lossless(
                    tx["baseAmount"], tx["baseCurrency"], target, merged_rates
                )
                tx["currency"] = target

            for goal in self._data["goals"]:
                goal["targetAmount"] = convert_lossless(
                    goal["baseTargetAmount"], goal["baseCurrency"], target, merged_rates
                )
                goal["currentAmount"] = convert_lossless(
                    goal["baseCurrentAmount"], goal["baseCurrency"], target, merged_rates
                )

            for rec in self._data["recurring"]:
                rec["amount"] = convert_lossless(
                    rec["baseAmount"], rec["baseCurrency"], target, merged_rates
                )

            self._save()
            return self.get_state()

    def update_cached_rates(self, rates_to_try: dict[str, float]) -> None:
        """Canlı kurlar alındığında çevrimdışı yedek için saklar."""
        with self._lock:
            cur = self._data["settings"].setdefault("lastRatesToTry", dict(REFERENCE_FX_TO_TRY))
            changed = False
            for k, v in (rates_to_try or {}).items():
                ku = str(k).upper()
                if ku in SUPPORTED_CURRENCIES and _safe_float(v) > 0:
                    val = round(float(v), 6)
                    if cur.get(ku) != val:
                        cur[ku] = val
                        changed = True
            cur["TRY"] = 1.0
            if changed:
                self._save()

    # --- JSON & CSV Yedekleme / İçe Aktarma ---

    def export_json(self) -> str:
        with self._lock:
            return json.dumps(self._data, ensure_ascii=False, indent=2)

    def restore_json(self, raw_data: Any) -> dict[str, Any]:
        with self._lock:
            if isinstance(raw_data, str):
                raw_data = json.loads(raw_data)
            if not isinstance(raw_data, dict):
                raise ValueError("Geçersiz JSON yedek dosyası.")
            self._data = self._normalize_data(raw_data)
            self._save()
            return self.get_state()

    def export_csv(self) -> str:
        with self._lock:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                [
                    "Tarih",
                    "Tür",
                    "Kategori",
                    "Açıklama",
                    "Tutar",
                    "ParaBirimi",
                    "TemelTutar",
                    "TemelParaBirimi",
                ]
            )
            sorted_txs = sorted(
                self._data["transactions"], key=lambda x: (x.get("date", ""), x.get("createdAt", "")), reverse=True
            )
            for tx in sorted_txs:
                writer.writerow(
                    [
                        tx.get("date", ""),
                        "Gelir" if tx.get("type") == "income" else "Gider",
                        tx.get("categoryName", ""),
                        tx.get("description", ""),
                        f"{tx.get('amount', 0.0):.2f}",
                        tx.get("currency", self._data["settings"]["currency"]),
                        f"{tx.get('baseAmount', tx.get('amount', 0.0)):.2f}",
                        tx.get("baseCurrency", self._data["settings"]["currency"]),
                    ]
                )
            # Excel uyumlu UTF-8 BOM
            return "\ufeff" + buf.getvalue()

    def import_csv(self, csv_text: str) -> dict[str, Any]:
        with self._lock:
            text = (csv_text or "").lstrip("\ufeff").strip()
            if not text:
                raise ValueError("CSV içeriği boş.")

            raw_lines = text.splitlines()
            explicit_delim: str | None = None
            if raw_lines and re.match(r"^sep\s*=\s*(.{1})\s*$", raw_lines[0].strip(), re.IGNORECASE):
                explicit_delim = raw_lines[0].strip().split("=", 1)[1].strip()
                raw_lines = raw_lines[1:]

            non_empty_indices = [i for i, ln in enumerate(raw_lines) if ln.strip()]
            if not non_empty_indices:
                raise ValueError("CSV içeriği boş.")

            candidate_delims = [explicit_delim] if explicit_delim else [";", ",", "\t"]

            # 1) Başlık satırını ve ayırıcıyı tespit et (banka ekstrelerindeki üst bilgi satırlarını atla)
            best_score = -1
            best_header_line = non_empty_indices[0]
            best_delim = candidate_delims[0]

            scan_indices = non_empty_indices[:30]
            for pos, line_idx in enumerate(scan_indices):
                line = raw_lines[line_idx]
                next_line = raw_lines[scan_indices[pos + 1]] if pos + 1 < len(scan_indices) else None
                for delim in candidate_delims:
                    try:
                        parsed = next(csv.reader([line], delimiter=delim))
                    except Exception:
                        continue
                    score = _score_csv_header_cells(parsed)
                    if score <= 0:
                        continue
                    # Sonraki satırla sütun sayısı tutarlıysa ek puan ver
                    if next_line is not None:
                        try:
                            next_parsed = next(csv.reader([next_line], delimiter=delim))
                            if len(next_parsed) == len(parsed) and len(parsed) >= 2:
                                score += 2
                        except Exception:
                            pass
                    if score > best_score:
                        best_score = score
                        best_header_line = line_idx
                        best_delim = delim

            headerless = False
            if best_score <= 0:
                # Başlık eşleşmediyse en tutarlı sütun sayısını veren ayırıcıyı bul
                best_cols = 1
                for delim in candidate_delims:
                    counts: list[int] = []
                    for line_idx in scan_indices[:10]:
                        try:
                            counts.append(len(next(csv.reader([raw_lines[line_idx]], delimiter=delim))))
                        except Exception:
                            pass
                    if counts and max(counts) > best_cols:
                        best_cols = max(counts)
                        best_delim = delim
                best_header_line = non_empty_indices[0]

            sliced_text = "\n".join(raw_lines[best_header_line:])
            all_rows = [
                r for r in csv.reader(io.StringIO(sliced_text), delimiter=best_delim) if any(c.strip() for c in r)
            ]
            if not all_rows:
                raise ValueError("CSV başlık satırı okunamadı.")

            # Başlıksız CSV kontrolü (ilk satır doğrudan tarih/tutar içeriyorsa)
            if best_score <= 0:
                first_row = all_rows[0]
                has_data_signal = any(
                    _parse_csv_date(c) is not None or _parse_csv_amount(c)[0] is not None for c in first_row
                )
                if has_data_signal:
                    headerless = True

            if headerless:
                raw_headers = [f"col_{i}" for i in range(max(len(r) for r in all_rows))]
                data_rows = all_rows
            else:
                raw_headers = all_rows[0]
                data_rows = all_rows[1:]

            if not raw_headers:
                raise ValueError("CSV başlık satırı okunamadı.")

            norm_headers = [_norm_csv_key(h) for h in raw_headers]

            # 2) Sütun rollerini belirle
            primary_type_cols: list[int] = []
            secondary_type_cols: list[int] = []
            income_amount_col: int | None = None
            expense_amount_col: int | None = None
            base_amount_col: int | None = None
            balance_col: int | None = None
            amount_col: int | None = None
            date_col: int | None = None
            desc_cols: list[int] = []
            cat_col: int | None = None
            cur_col: int | None = None
            base_cur_col: int | None = None

            if not headerless:
                for idx, h in enumerate(norm_headers):
                    if not h:
                        continue
                    if h in _CSV_PRIMARY_TYPE_HEADERS:
                        primary_type_cols.append(idx)
                    elif h in _CSV_SECONDARY_TYPE_HEADERS:
                        secondary_type_cols.append(idx)

                type_col_set = set(primary_type_cols) | set(secondary_type_cols)

                for idx, h in enumerate(norm_headers):
                    if not h or idx in type_col_set:
                        continue
                    if income_amount_col is None and h in _CSV_INCOME_COL_HEADERS:
                        income_amount_col = idx
                    elif expense_amount_col is None and h in _CSV_EXPENSE_COL_HEADERS:
                        expense_amount_col = idx
                    elif base_amount_col is None and h in _CSV_BASE_AMOUNT_HEADERS:
                        base_amount_col = idx
                    elif balance_col is None and (h in _CSV_BALANCE_HEADERS or "bakiye" in h or "balance" in h):
                        balance_col = idx
                    elif cur_col is None and h in _CSV_CUR_HEADERS:
                        cur_col = idx
                    elif base_cur_col is None and h in _CSV_BASE_CUR_HEADERS:
                        base_cur_col = idx
                    elif cat_col is None and h in _CSV_CAT_HEADERS:
                        cat_col = idx

                reserved_cols = {
                    c
                    for c in (income_amount_col, expense_amount_col, base_amount_col, balance_col, cur_col, base_cur_col, cat_col)
                    if c is not None
                } | type_col_set

                # Tek tutar sütunu: önce kesin eşleşme, sonra bulanık eşleşme
                for idx, h in enumerate(norm_headers):
                    if idx in reserved_cols or not h:
                        continue
                    if h in _CSV_AMOUNT_HEADERS:
                        amount_col = idx
                        break
                if amount_col is None:
                    for idx, h in enumerate(norm_headers):
                        if idx in reserved_cols or not h:
                            continue
                        if any(k in h for k in ("tutar", "amount", "miktar", "meblag")) and not any(
                            k in h for k in ("bakiye", "balance", "temel", "base", "komisyon", "masraf", "vergi", "kdv")
                        ):
                            amount_col = idx
                            break

                # Tarih sütunu (öncelik sırasıyla)
                for wanted in _CSV_DATE_HEADERS:
                    for idx, h in enumerate(norm_headers):
                        if h == wanted:
                            date_col = idx
                            break
                    if date_col is not None:
                        break
                if date_col is None:
                    for idx, h in enumerate(norm_headers):
                        if "tarih" in h or "date" in h:
                            date_col = idx
                            break

                # Açıklama sütunları (öncelik sırasıyla)
                for wanted in _CSV_DESC_HEADERS:
                    for idx, h in enumerate(norm_headers):
                        if h == wanted and idx not in desc_cols:
                            desc_cols.append(idx)
            else:
                # Başlıksız CSV: veri satırlarından tarih, tutar ve açıklama sütunlarını çıkar
                num_cols = len(raw_headers)
                sample_rows = data_rows[:25]
                date_hits = [0] * num_cols
                num_hits = [0] * num_cols
                neg_hits = [0] * num_cols
                text_hits = [0] * num_cols
                for r in sample_rows:
                    for idx in range(min(num_cols, len(r))):
                        cell = r[idx].strip()
                        if not cell:
                            continue
                        if _parse_csv_date(cell) is not None:
                            date_hits[idx] += 1
                        else:
                            val, _, _ = _parse_csv_amount(cell)
                            if val is not None:
                                num_hits[idx] += 1
                                if val < 0:
                                    neg_hits[idx] += 1
                            else:
                                text_hits[idx] += 1
                if max(date_hits, default=0) > 0:
                    date_col = date_hits.index(max(date_hits))
                # Negatif sayı içeren sütunu tutar olarak tercih et; yoksa en çok sayı içeren ilk sütun
                if max(neg_hits, default=0) > 0:
                    amount_col = neg_hits.index(max(neg_hits))
                elif max(num_hits, default=0) > 0:
                    amount_col = num_hits.index(max(num_hits))
                for idx in range(num_cols):
                    if idx not in (date_col, amount_col) and text_hits[idx] > 0:
                        desc_cols.append(idx)

            if amount_col is None and income_amount_col is None and expense_amount_col is None:
                raise ValueError(
                    "CSV dosyasında tutar sütunu bulunamadı (Tutar, İşlem Tutarı, Borç/Alacak, Gelen/Giden veya Amount)."
                )

            def cell_at(row: list[str], idx: int | None) -> str:
                if idx is None or idx < 0 or idx >= len(row):
                    return ""
                return str(row[idx]).strip()

            # 3) Dosya genelinde ondalık biçimini (TR virgül vs US nokta) tespit et
            comma_dec_votes = 0
            dot_dec_votes = 0
            amt_check_cols = [c for c in (amount_col, income_amount_col, expense_amount_col, balance_col) if c is not None]
            for r in data_rows[:100]:
                for c_idx in amt_check_cols:
                    val_str = cell_at(r, c_idx)
                    if not val_str:
                        continue
                    if re.search(r"\d,\d{1,2}(?:\D|$)", val_str):
                        comma_dec_votes += 1
                    if re.search(r"\d\.\d{1,2}(?:\D|$)", val_str):
                        dot_dec_votes += 1
            comma_decimal_hint: bool | None = None
            if comma_dec_votes > dot_dec_votes:
                comma_decimal_hint = True
            elif dot_dec_votes > comma_dec_votes:
                comma_decimal_hint = False

            # Başlık metninden varsayılan para birimi (ör. "Tutar (USD)" -> USD)
            header_currency: str | None = None
            for c_idx in (amount_col, income_amount_col, expense_amount_col):
                if c_idx is not None and c_idx < len(raw_headers):
                    header_currency = _normalize_currency_code(raw_headers[c_idx])
                    if header_currency:
                        break

            # 4) Satırları ön-ayrıştır (bakiye farkından yön çıkarımı gerekiyorsa tüm satırları görebilmek için)
            parsed_entries: list[dict[str, Any]] = []
            skipped = 0
            any_negative_amount = False
            any_explicit_type = False

            for row in data_rows:
                # Özet / toplam / devir satırlarını atla
                raw_date_str = cell_at(row, date_col)
                parsed_date = _parse_csv_date(raw_date_str)
                first_cell_norm = _norm_csv_key(row[0]) if row else ""
                date_cell_norm = _norm_csv_key(raw_date_str)
                if (date_col is not None and parsed_date is None and date_cell_norm in _CSV_SUMMARY_LABELS) or (
                    parsed_date is None and first_cell_norm in _CSV_SUMMARY_LABELS
                ):
                    skipped += 1
                    continue

                # Önce ayrı Gelir/Gider (Alacak/Borç, Gelen/Giden, Giriş/Çıkış) sütunlarını dene
                signed_amount: float | None = None
                cell_cur: str | None = None
                inline_dir: str | None = None
                col_forced_type: str | None = None

                if income_amount_col is not None or expense_amount_col is not None:
                    in_val, in_cur, _ = _parse_csv_amount(cell_at(row, income_amount_col), comma_decimal_hint)
                    out_val, out_cur, _ = _parse_csv_amount(cell_at(row, expense_amount_col), comma_decimal_hint)
                    in_abs = abs(in_val) if in_val is not None else 0.0
                    out_abs = abs(out_val) if out_val is not None else 0.0

                    if in_abs > 1e-9 and out_abs <= 1e-9:
                        col_forced_type = "expense" if (in_val is not None and in_val < 0 and expense_amount_col is None) else "income"
                        signed_amount = in_abs
                        cell_cur = in_cur
                    elif out_abs > 1e-9 and in_abs <= 1e-9:
                        col_forced_type = "expense"
                        signed_amount = -out_abs
                        cell_cur = out_cur
                    elif in_abs > 1e-9 and out_abs > 1e-9:
                        net = in_abs - out_abs
                        if abs(net) > 1e-9:
                            col_forced_type = "income" if net > 0 else "expense"
                            signed_amount = net
                            cell_cur = in_cur or out_cur

                # Tek tutar sütunu (veya ayrı sütunlar boşsa yedek)
                if signed_amount is None and amount_col is not None:
                    signed_amount, cell_cur, inline_dir = _parse_csv_amount(cell_at(row, amount_col), comma_decimal_hint)

                if signed_amount is None or abs(signed_amount) <= 1e-9:
                    skipped += 1
                    continue

                if signed_amount < 0:
                    any_negative_amount = True

                # Açık işlem türü / yönü tespiti
                explicit_type: str | None = col_forced_type
                if explicit_type is None:
                    for t_idx in primary_type_cols:
                        explicit_type = _classify_csv_type(cell_at(row, t_idx))
                        if explicit_type:
                            break
                if explicit_type is None and inline_dir is not None:
                    explicit_type = inline_dir
                if explicit_type is None:
                    for t_idx in secondary_type_cols:
                        explicit_type = _classify_csv_type(cell_at(row, t_idx))
                        if explicit_type:
                            break

                if explicit_type is not None:
                    any_explicit_type = True

                bal_val: float | None = None
                if balance_col is not None:
                    bal_val, _, _ = _parse_csv_amount(cell_at(row, balance_col), comma_decimal_hint)

                parsed_entries.append(
                    {
                        "row": row,
                        "signed_amount": signed_amount,
                        "explicit_type": explicit_type,
                        "cell_cur": cell_cur,
                        "parsed_date": parsed_date,
                        "balance": bal_val,
                    }
                )

            # 5) Eğer dosyada hiç negatif tutar ve açık yön sütunu yoksa, ancak Bakiye sütunu varsa
            #    bakiye değişiminden (+gelir / -gider) yönü matematiksel olarak doğrula
            inferred_types: list[str | None] = [None] * len(parsed_entries)
            if (
                not any_negative_amount
                and not any_explicit_type
                and balance_col is not None
                and len(parsed_entries) >= 2
            ):
                asc_matches = 0
                desc_matches = 0
                total_pairs = 0
                for i in range(len(parsed_entries) - 1):
                    b_cur = parsed_entries[i]["balance"]
                    b_nxt = parsed_entries[i + 1]["balance"]
                    if b_cur is None or b_nxt is None:
                        continue
                    total_pairs += 1
                    a_nxt = abs(parsed_entries[i + 1]["signed_amount"])
                    a_cur = abs(parsed_entries[i]["signed_amount"])
                    if abs(abs(b_nxt - b_cur) - a_nxt) <= 0.05:
                        asc_matches += 1
                    if abs(abs(b_cur - b_nxt) - a_cur) <= 0.05:
                        desc_matches += 1

                if total_pairs > 0 and max(asc_matches, desc_matches) / total_pairs >= 0.6:
                    if asc_matches >= desc_matches:
                        for i in range(1, len(parsed_entries)):
                            b_prev = parsed_entries[i - 1]["balance"]
                            b_cur = parsed_entries[i]["balance"]
                            amt = abs(parsed_entries[i]["signed_amount"])
                            if b_prev is not None and b_cur is not None:
                                diff = b_cur - b_prev
                                if abs(diff - amt) <= 0.05:
                                    inferred_types[i] = "income"
                                elif abs(diff + amt) <= 0.05:
                                    inferred_types[i] = "expense"
                    else:
                        for i in range(len(parsed_entries) - 1):
                            b_cur = parsed_entries[i]["balance"]
                            b_prev = parsed_entries[i + 1]["balance"]
                            amt = abs(parsed_entries[i]["signed_amount"])
                            if b_prev is not None and b_cur is not None:
                                diff = b_cur - b_prev
                                if abs(diff - amt) <= 0.05:
                                    inferred_types[i] = "income"
                                elif abs(diff + amt) <= 0.05:
                                    inferred_types[i] = "expense"

            # 6) İşlemleri oluştur ve kaydet
            active_currency = self._data["settings"]["currency"]
            rates = self._data["settings"]["lastRatesToTry"]
            learned_map = self._build_learned_category_map()
            imported = 0
            income_count = 0
            expense_count = 0
            auto_categorized = 0
            imported_months: set[str] = set()

            for idx_entry, entry in enumerate(parsed_entries):
                row = entry["row"]
                signed_amount = float(entry["signed_amount"])
                explicit_type = entry["explicit_type"]

                # Bankadan çıkan para (-) -> gider, bankaya gelen para (+) -> gelir
                if signed_amount < 0:
                    tx_type = "expense"
                elif explicit_type in ("income", "expense"):
                    tx_type = explicit_type
                elif inferred_types[idx_entry] in ("income", "expense"):
                    tx_type = str(inferred_types[idx_entry])
                else:
                    tx_type = "income"

                amount = abs(signed_amount)

                raw_base_amount_str = cell_at(row, base_amount_col)
                parsed_base_amt, base_amt_cur, _ = _parse_csv_amount(raw_base_amount_str, comma_decimal_hint)
                base_amount = abs(parsed_base_amt) if (parsed_base_amt is not None and abs(parsed_base_amt) > 1e-9) else amount

                row_cur = _normalize_currency_code(cell_at(row, cur_col)) or entry["cell_cur"] or header_currency or active_currency
                row_base_cur = _normalize_currency_code(cell_at(row, base_cur_col)) or base_amt_cur or row_cur
                if row_base_cur not in SUPPORTED_CURRENCIES:
                    row_base_cur = active_currency

                desc = ""
                for d_idx in desc_cols:
                    candidate = cell_at(row, d_idx)
                    if candidate:
                        desc = candidate
                        break
                extra_hints: list[str] = []
                for t_idx in secondary_type_cols:
                    candidate = cell_at(row, t_idx)
                    if candidate:
                        extra_hints.append(candidate)
                        if not desc:
                            desc = candidate
                for d_idx in desc_cols:
                    candidate = cell_at(row, d_idx)
                    if candidate and candidate != desc:
                        extra_hints.append(candidate)

                raw_cat_name = cell_at(row, cat_col)
                existing_cat, was_auto = self._resolve_or_create_category(
                    raw_cat_name=raw_cat_name,
                    description=desc,
                    tx_type=tx_type,
                    active_currency=active_currency,
                    learned_map=learned_map,
                    extra_hint=" ".join(extra_hints),
                )
                if was_auto:
                    auto_categorized += 1

                if not desc:
                    desc = existing_cat["name"]

                tx_date = entry["parsed_date"] or date.today().isoformat()
                imported_months.add(tx_date[:7])

                self._data["transactions"].append(
                    {
                        "id": _new_id("tx"),
                        "type": tx_type,
                        "categoryId": existing_cat["id"],
                        "categoryName": existing_cat["name"],
                        "description": desc,
                        "date": tx_date,
                        "amount": convert_lossless(base_amount, row_base_cur, active_currency, rates),
                        "currency": active_currency,
                        "baseAmount": round(base_amount, 6),
                        "baseCurrency": row_base_cur,
                        "recurringId": None,
                        "createdAt": _now_iso(),
                    }
                )
                imported += 1
                if tx_type == "income":
                    income_count += 1
                else:
                    expense_count += 1

            if imported > 0:
                self._save()

            sorted_months = sorted(imported_months)
            return {
                "imported": imported,
                "skipped": skipped,
                "incomeCount": income_count,
                "expenseCount": expense_count,
                "autoCategorized": auto_categorized,
                "months": sorted_months,
                "latestMonth": sorted_months[-1] if sorted_months else None,
            }

    def _build_learned_category_map(self) -> dict[tuple[str, str], dict[str, Any]]:
        """Kullanıcının daha önce kategorize ettiği işlemlerden açıklama -> kategori eşlemesi üretir."""
        cats_by_id = {c["id"]: c for c in self._data["categories"]}
        learned: dict[tuple[str, str], dict[str, Any]] = {}
        for tx in self._data["transactions"]:
            cat = cats_by_id.get(tx.get("categoryId", ""))
            if not cat or cat.get("type") != tx.get("type"):
                continue
            if is_generic_category(cat.get("name")):
                continue
            norm_desc = _cat_norm(tx.get("description", ""))
            if norm_desc and norm_desc != _cat_norm(cat.get("name")):
                learned[(tx["type"], norm_desc)] = cat
        return learned

    def _resolve_or_create_category(
        self,
        raw_cat_name: str,
        description: str,
        tx_type: str,
        active_currency: str,
        learned_map: dict[tuple[str, str], dict[str, Any]],
        extra_hint: str = "",
    ) -> tuple[dict[str, Any], bool]:
        """Açık CSV kategorisi varsa onu kullanır; yoksa açıklamadan akıllı kategori bulur/oluşturur."""
        cleaned_raw = str(raw_cat_name or "").strip()
        if cleaned_raw and not is_generic_category(cleaned_raw):
            cat_norm = _cat_norm(cleaned_raw)
            existing_cat = next(
                (c for c in self._data["categories"] if _cat_norm(c["name"]) == cat_norm and c["type"] == tx_type),
                None,
            )
            if not existing_cat:
                existing_cat = {
                    "id": _new_id("cat"),
                    "name": cleaned_raw,
                    "type": tx_type,
                    "color": "#10B981" if tx_type == "income" else "#64748B",
                    "limit": 0.0,
                    "baseLimit": 0.0,
                    "baseCurrency": active_currency,
                }
                self._data["categories"].append(existing_cat)
            return existing_cat, False

        suggestion = suggest_category(
            description=description,
            tx_type=tx_type,
            existing_categories=self._data["categories"],
            learned_by_desc=learned_map,
            extra_hint=extra_hint,
        )
        if suggestion["existing"] is not None:
            return suggestion["existing"], bool(suggestion["matched"])

        new_cat = {
            "id": _new_id("cat"),
            "name": suggestion["name"],
            "type": tx_type,
            "color": suggestion["color"],
            "limit": 0.0,
            "baseLimit": 0.0,
            "baseCurrency": active_currency,
        }
        self._data["categories"].append(new_cat)
        return new_cat, bool(suggestion["matched"])

    def auto_categorize_transactions(self, only_uncategorized: bool = True) -> dict[str, Any]:
        """Mevcut 'Diğer Gelir / Diğer Gider' (veya kategorisiz) işlemleri açıklamasına göre otomatik ayırır."""
        with self._lock:
            active_currency = self._data["settings"]["currency"]
            learned_map = self._build_learned_category_map()
            valid_cat_ids = {c["id"] for c in self._data["categories"]}
            before_ids = set(valid_cat_ids)

            updated = 0
            unchanged = 0
            for tx in self._data["transactions"]:
                tx_type = "income" if tx.get("type") == "income" else "expense"
                cat_id = str(tx.get("categoryId") or "")
                cat_name = str(tx.get("categoryName") or "")
                is_uncat = is_generic_category(cat_name) or (cat_id not in valid_cat_ids)
                if only_uncategorized and not is_uncat:
                    unchanged += 1
                    continue

                suggestion = suggest_category(
                    description=str(tx.get("description") or ""),
                    tx_type=tx_type,
                    existing_categories=self._data["categories"],
                    learned_by_desc=learned_map,
                )
                if not suggestion["matched"] and cat_id in valid_cat_ids:
                    unchanged += 1
                    continue

                target_cat = suggestion["existing"]
                if target_cat is None:
                    target_cat = {
                        "id": _new_id("cat"),
                        "name": suggestion["name"],
                        "type": tx_type,
                        "color": suggestion["color"],
                        "limit": 0.0,
                        "baseLimit": 0.0,
                        "baseCurrency": active_currency,
                    }
                    self._data["categories"].append(target_cat)
                    valid_cat_ids.add(target_cat["id"])

                if tx.get("categoryId") != target_cat["id"] or tx.get("categoryName") != target_cat["name"]:
                    tx["categoryId"] = target_cat["id"]
                    tx["categoryName"] = target_cat["name"]
                    updated += 1
                else:
                    unchanged += 1

            created_names = [c["name"] for c in self._data["categories"] if c["id"] not in before_ids]
            if updated > 0:
                self._save()

            return {
                "updated": updated,
                "unchanged": unchanged,
                "categoriesCreated": created_names,
            }
