"""Canlı piyasa verileri:
1. TL Döviz Kurları (160+ dünya para birimi destekli) + Altın & Gümüş
2. Popüler ve özel Kripto Paralar (USD + TRY)
3. BIST Endeksleri ve Halka Açık / Halka Arz Şirketleri + Yatırım bağlantıları
"""

from __future__ import annotations

import json
import re
import ssl
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

from backend.config import (
    BIST_COMPANY_DIRECTORY,
    BIST_INDICES_LIST,
    CURRENCY_NAMES_TR,
    CURRENCY_SEARCH_ALIASES,
    POPULAR_CRYPTO_DIRECTORY,
    DEFAULT_BIST_STOCKS,
    DEFAULT_CRYPTO_LIST,
    DEFAULT_FOREX_CODES,
    REFERENCE_FX_TO_TRY,
)

TROY_OUNCE_GRAMS = 31.1034768
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ButceTakip/1.0"
CACHE_TTL_SECONDS = 45.0


def _http_get_json(url: str, timeout: float = 4.5) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/plain,*/*",
        },
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def _fetch_yahoo_quote(symbol: str) -> dict[str, Any] | None:
    """Yahoo Finance chart API üzerinden güncel fiyat, günlük % değişim ve şirket adını döndürür."""
    encoded = urllib.parse.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval=1d&range=5d"
    try:
        data = _http_get_json(url, timeout=4.5)
        results = data.get("chart", {}).get("result")
        if not results:
            return None
        result = results[0]
        meta = result.get("meta", {})
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        valid = [float(c) for c in closes if c is not None and float(c) > 0]

        price = meta.get("regularMarketPrice")
        if price is None and valid:
            price = valid[-1]
        if price is None or float(price) <= 0:
            return None

        prev = meta.get("previousClose")
        if prev is None and len(valid) >= 2:
            prev = valid[-2]
        if prev is None:
            prev = meta.get("chartPreviousClose")

        price_f = float(price)
        change_pct = 0.0
        if prev and float(prev) > 0:
            change_pct = round(((price_f - float(prev)) / float(prev)) * 100.0, 2)

        name = meta.get("shortName") or meta.get("longName") or symbol
        return {
            "price": price_f,
            "changePercent": change_pct,
            "name": str(name).strip(),
        }
    except Exception:
        return None


def _fetch_all_fx_to_try() -> dict[str, float]:
    """open.er-api.com üzerinden 160+ dünya para biriminin TRY karşılığını tek istekte çeker."""
    try:
        data = _http_get_json("https://open.er-api.com/v6/latest/USD", timeout=4.5)
        rates = data.get("rates", {})
        usd_try = float(rates.get("TRY", 0))
        if usd_try > 0:
            out: dict[str, float] = {"TRY": 1.0, "USD": round(usd_try, 4)}
            for code, per_usd in rates.items():
                val = float(per_usd or 0)
                if val > 0 and code != "TRY":
                    out[str(code).upper()] = round(usd_try / val, 4)
            return out
    except Exception:
        pass

    try:
        data = _http_get_json("https://api.frankfurter.app/latest?from=USD", timeout=4.5)
        rates = data.get("rates", {})
        usd_try = float(rates.get("TRY", 0))
        if usd_try > 0:
            out = {"TRY": 1.0, "USD": round(usd_try, 4)}
            for code, per_usd in rates.items():
                val = float(per_usd or 0)
                if val > 0 and code != "TRY":
                    out[str(code).upper()] = round(usd_try / val, 4)
            return out
    except Exception:
        pass

    return {}


# Yahoo Finance'ta sayısal sonekli bilinen kripto sembolleri
KNOWN_CRYPTO_YAHOO_SYMBOLS: dict[str, str] = {
    "TON": "TON11419-USD",
    "SUI": "SUI20947-USD",
    "PEPE": "PEPE24478-USD",
    "ARB": "ARB11841-USD",
    "APT": "APT21794-USD",
    "WIF": "WIF28752-USD",
    "RENDER": "RENDER-USD",
}
_CRYPTO_SYMBOL_CACHE: dict[str, str] = dict(KNOWN_CRYPTO_YAHOO_SYMBOLS)


def _resolve_crypto_quote(code: str) -> dict[str, Any] | None:
    """Önce doğrudan <CODE>-USD / bilinen sembolü dener; bulamazsa Yahoo Search ile kripto sembolünü çözer."""
    c_up = code.upper()
    cached_sym = _CRYPTO_SYMBOL_CACHE.get(c_up)
    if cached_sym:
        q = _fetch_yahoo_quote(cached_sym)
        if q:
            return q

    q = _fetch_yahoo_quote(f"{c_up}-USD")
    if q:
        _CRYPTO_SYMBOL_CACHE[c_up] = f"{c_up}-USD"
        return q

    # Yahoo Search üzerinden kripto sembolünü bul (ör. SUI20947-USD, PEPE24478-USD)
    try:
        query = urllib.parse.quote(f"{c_up}-USD")
        data = _http_get_json(f"https://query1.finance.yahoo.com/v1/finance/search?q={query}&quotesCount=6", timeout=4.5)
        for item in data.get("quotes", []):
            sym = str(item.get("symbol") or "")
            qtype = str(item.get("quoteType") or "").upper()
            if qtype == "CRYPTOCURRENCY" and sym.endswith("-USD") and sym.upper().startswith(c_up):
                q2 = _fetch_yahoo_quote(sym)
                if q2:
                    _CRYPTO_SYMBOL_CACHE[c_up] = sym
                    return q2
    except Exception:
        pass
    return None


def _resolve_bist_stock_quote(code_or_query: str) -> tuple[str, dict[str, Any]] | None:
    """Önce <CODE>.IS dener; bulunamazsa Yahoo Search ile BIST (.IS) hissesini bulur."""
    clean = str(code_or_query or "").strip().upper().replace(".IS", "")
    if clean.isalnum():
        q = _fetch_yahoo_quote(f"{clean}.IS")
        if q:
            return clean, q

    try:
        query = urllib.parse.quote(code_or_query.strip())
        data = _http_get_json(f"https://query1.finance.yahoo.com/v1/finance/search?q={query}&quotesCount=8", timeout=4.5)
        for item in data.get("quotes", []):
            sym = str(item.get("symbol") or "").upper()
            if sym.endswith(".IS") and not sym.startswith("XU") and not sym.startswith("X"):
                q2 = _fetch_yahoo_quote(sym)
                if q2:
                    return sym.replace(".IS", ""), q2
    except Exception:
        pass
    return None


def _fetch_gold_ons_fallback() -> float | None:
    try:
        data = _http_get_json("https://api.gold-api.com/price/XAU", timeout=4.0)
        price = float(data.get("price", 0))
        return price if price > 0 else None
    except Exception:
        return None


def _norm_tr(text: Any) -> str:
    """Türkçe karakter duyarsız arama normalleştirmesi (ör. 'Norveç' == 'norvec')."""
    s = str(text or "").replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _match_score(query: str, code: str, name: str, extra: str = "") -> int:
    nq = _norm_tr(query)
    if not nq:
        return 0
    nc = _norm_tr(code)
    nn = _norm_tr(name)
    ne = _norm_tr(extra)
    if nc == nq:
        return 100
    if nn == nq:
        return 96
    if ne and nq in ne.split():
        return 92
    if nc.startswith(nq):
        return 88
    if nn.startswith(nq):
        return 80
    if any(w.startswith(nq) for w in nn.split() + ne.split()):
        return 70
    if nq in nn:
        return 55
    if ne and nq in ne:
        return 45
    if len(nq) >= 2 and nq in nc:
        return 35
    return 0


def _yahoo_search(query: str, count: int = 10) -> list[dict[str, Any]]:
    q = urllib.parse.quote(str(query or "").strip())
    if not q:
        return []
    for host in ("query2", "query1"):
        try:
            data = _http_get_json(
                f"https://{host}.finance.yahoo.com/v1/finance/search?q={q}"
                f"&quotesCount={count}&newsCount=0&listsCount=0&enableFuzzyQuery=true",
                timeout=4.0,
            )
            quotes = data.get("quotes")
            if isinstance(quotes, list):
                return quotes
        except Exception:
            continue
    return []


def _stock_links(code: str) -> dict[str, str]:
    c_up = code.upper()
    c_lo = code.lower()
    return {
        "investUrl": f"https://www.getmidas.com/canli-borsa/{c_lo}-hisse",
        "chartUrl": f"https://tr.tradingview.com/symbols/BIST-{c_up}/",
        "kapUrl": "https://www.kap.org.tr/tr/bist-sirketler",
    }


def _crypto_links(code: str) -> dict[str, str]:
    c_up = code.upper()
    return {
        "investUrl": f"https://www.binance.com/tr/trade/{c_up}_USDT",
        "chartUrl": f"https://tr.tradingview.com/symbols/{c_up}USD/",
    }


class MarketService:
    """Önbellekli, paralel ve çevrimdışı güvenli piyasa servisi."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[str, Any] | None = None
        self._cache_key: str = ""
        self._cache_ts: float = 0.0
        self._last_all_fx: dict[str, float] = {}
        self._search_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    def invalidate_cache(self) -> None:
        with self._lock:
            self._cache = None
            self._cache_ts = 0.0

    def lookup_symbol(self, category: str, code: str) -> dict[str, Any]:
        """Kullanıcının eklemek istediği yeni kur, coin veya BIST hissesini canlı doğrular."""
        clean = str(code or "").strip().upper()
        if category == "forex":
            clean = clean.replace("/TRY", "")
            rates = _fetch_all_fx_to_try()
            if rates:
                if clean not in rates:
                    raise ValueError(f"'{clean}' geçerli bir döviz kodu olarak bulunamadı.")
                return {
                    "code": clean,
                    "name": CURRENCY_NAMES_TR.get(clean, clean),
                    "price": rates[clean],
                    "isLive": True,
                }
            # Çevrimdışıysa format geçerliyse izin ver
            return {"code": clean, "name": CURRENCY_NAMES_TR.get(clean, clean), "price": 0.0, "isLive": False}

        if category == "crypto":
            clean = clean.replace("-USD", "").replace("USDT", "").replace("/USD", "")
            q = _resolve_crypto_quote(clean)
            if q:
                return {"code": clean, "name": q["name"].replace(" USD", ""), "price": q["price"], "isLive": True}
            # İnternet bağlantısını kontrol et (BTC-USD açılıyorsa girilen coin kodu hatalı)
            btc_test = _fetch_yahoo_quote("BTC-USD")
            if btc_test:
                raise ValueError(f"'{clean}' için kripto verisi bulunamadı. Coin kodunu kontrol edin (ör. SUI, PEPE, ARB, DOT).")
            return {"code": clean, "name": clean, "price": 0.0, "isLive": False}

        if category == "stock":
            resolved = _resolve_bist_stock_quote(clean)
            if resolved:
                real_code, q = resolved
                return {"code": real_code, "name": q["name"], "price": q["price"], "isLive": True}
            bist_test = _fetch_yahoo_quote("XU100.IS")
            if bist_test:
                raise ValueError(f"'{clean}' kodlu BIST hissesi bulunamadı. Borsa İstanbul kodunu girin (ör. ASTOR, SASA, PGSUS, TABGD).")
            return {"code": clean.replace(".IS", ""), "name": clean.replace(".IS", ""), "price": 0.0, "isLive": False}

        raise ValueError("Geçersiz kategori.")

    # --- İsimle canlı arama (döviz, coin, BIST şirketi) ---

    def search_symbols(self, category: str, query: str, limit: int = 12) -> list[dict[str, Any]]:
        q = str(query or "").strip()[:60]
        if not q:
            return []
        key = f"{category}:{_norm_tr(q)}"
        now = time.monotonic()
        cached = self._search_cache.get(key)
        if cached and now - cached[0] < 300:
            return cached[1]

        if category == "forex":
            results = self._search_forex(q, limit)
        elif category == "crypto":
            results = self._search_crypto(q, limit)
        elif category == "stock":
            results = self._search_stocks(q, limit)
        else:
            raise ValueError("Geçersiz arama kategorisi.")

        if results:
            if len(self._search_cache) > 400:
                self._search_cache.clear()
            self._search_cache[key] = (now, results)
        return results

    def _search_forex(self, q: str, limit: int) -> list[dict[str, Any]]:
        rates = self._last_all_fx
        if not rates:
            rates = _fetch_all_fx_to_try()
            if rates:
                self._last_all_fx = rates
        codes = set(CURRENCY_NAMES_TR.keys()) | {c for c in rates.keys() if len(c) == 3 and c.isalpha()}
        codes.discard("TRY")

        scored: list[tuple[int, str, str]] = []
        for code in codes:
            name = CURRENCY_NAMES_TR.get(code, code)
            score = _match_score(q, code, name, CURRENCY_SEARCH_ALIASES.get(code, ""))
            if score > 0:
                scored.append((score, code, name))
        scored.sort(key=lambda x: (-x[0], x[1] not in CURRENCY_NAMES_TR, x[1]))

        out: list[dict[str, Any]] = []
        for _score, code, name in scored[:limit]:
            price = rates.get(code)
            out.append(
                {
                    "code": code,
                    "name": name,
                    "subtitle": f"{code} / TRY",
                    "price": round(price, 4) if price else None,
                    "unit": "₺",
                    "decimals": 4 if (price or 0) < 100 else 2,
                }
            )
        return out

    def _search_crypto(self, q: str, limit: int) -> list[dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        for code, name in POPULAR_CRYPTO_DIRECTORY:
            score = _match_score(q, code, name)
            if score > 0:
                merged[code] = {"score": score + 5, "code": code, "name": name, "subtitle": f"{code} / USD • Popüler"}

        if len(_norm_tr(q)) >= 2:
            for item in _yahoo_search(q, 12):
                if str(item.get("quoteType") or "").upper() != "CRYPTOCURRENCY":
                    continue
                sym = str(item.get("symbol") or "").upper()
                if not sym.endswith("-USD"):
                    continue
                base = sym[:-4]
                code = re.sub(r"\d{3,}$", "", base) or base
                if not code.isalnum():
                    continue
                _CRYPTO_SYMBOL_CACHE.setdefault(code, sym)
                if code in merged:
                    continue
                name = str(item.get("shortname") or item.get("longname") or code).replace(" USD", "").strip()
                merged[code] = {
                    "score": max(_match_score(q, code, name), 50),
                    "code": code,
                    "name": name,
                    "subtitle": f"{code} / USD",
                }

        price_map = {c["code"]: c for c in (self._cache or {}).get("crypto", [])}
        results = sorted(merged.values(), key=lambda x: (-x["score"], x["code"]))[:limit]
        for r in results:
            r.pop("score", None)
            p = price_map.get(r["code"])
            r["price"] = p["priceUsd"] if p else None
            r["unit"] = "$"
            r["decimals"] = p["decimals"] if p else 2
        return results

    def _search_stocks(self, q: str, limit: int) -> list[dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        for code, name, sector in BIST_COMPANY_DIRECTORY:
            score = _match_score(q, code, name, sector)
            if score > 0:
                merged[code] = {"score": score + 5, "code": code, "name": name, "subtitle": f"{sector} • BIST"}

        if len(_norm_tr(q)) >= 2:
            for item in _yahoo_search(q, 12):
                sym = str(item.get("symbol") or "").upper()
                qtype = str(item.get("quoteType") or "").upper()
                if not sym.endswith(".IS") or qtype not in ("EQUITY", "ETF"):
                    continue
                code = sym[:-3]
                if code in merged or not code.isalnum():
                    continue
                name = str(item.get("longname") or item.get("shortname") or code).strip()
                merged[code] = {
                    "score": max(_match_score(q, code, name), 50),
                    "code": code,
                    "name": name,
                    "subtitle": "BIST • Halka açık şirket",
                }

            # Kod gibi görünen sorgu (ör. yeni halka arz) hiçbir sonuçta yoksa doğrudan dene
            clean = q.strip().upper().replace(".IS", "")
            if clean.isalnum() and 3 <= len(clean) <= 6 and clean not in merged:
                resolved = _resolve_bist_stock_quote(clean)
                if resolved:
                    real_code, quote = resolved
                    merged[real_code] = {
                        "score": 90,
                        "code": real_code,
                        "name": quote["name"],
                        "subtitle": "BIST • Halka açık şirket",
                        "livePrice": quote["price"],
                    }

        price_map = {s["code"]: s for s in (self._cache or {}).get("bistStocks", [])}
        results = sorted(merged.values(), key=lambda x: (-x["score"], x["code"]))[:limit]
        for r in results:
            r.pop("score", None)
            live = r.pop("livePrice", None)
            p = price_map.get(r["code"])
            r["price"] = p["price"] if p else live
            r["unit"] = "₺"
            r["decimals"] = 2
        return results

    def get_fx_rates(self, fallback_fx: dict[str, float] | None = None) -> tuple[dict[str, float], bool]:
        """Para birimi dönüşümü için TRY/USD/EUR/GBP kurlarını döndürür."""
        snap = self.get_markets(force_refresh=False, fallback_fx=fallback_fx)
        return snap.get("fxRatesToTry", dict(REFERENCE_FX_TO_TRY)), bool(snap.get("fxIsLive", False))

    def get_markets(
        self,
        force_refresh: bool = False,
        fallback_fx: dict[str, float] | None = None,
        custom_forex: list[str] | None = None,
        custom_crypto: list[str] | None = None,
        custom_stocks: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        c_fx = [str(x).upper() for x in (custom_forex or [])]
        c_cr = [str(x).upper() for x in (custom_crypto or [])]
        c_st = [{"code": str(x["code"]).upper(), "name": str(x.get("name") or x["code"])} for x in (custom_stocks or []) if isinstance(x, dict) and x.get("code")]

        cache_key = json.dumps({"fx": c_fx, "cr": c_cr, "st": [x["code"] for x in c_st]}, sort_keys=True)
        with self._lock:
            now = time.monotonic()
            if not force_refresh and self._cache and self._cache_key == cache_key and (now - self._cache_ts) < CACHE_TTL_SECONDS:
                return self._cache

        snapshot = self._fetch_all(
            fallback_fx=fallback_fx,
            custom_forex=c_fx,
            custom_crypto=c_cr,
            custom_stocks=c_st,
        )
        with self._lock:
            self._cache = snapshot
            self._cache_key = cache_key
            self._cache_ts = time.monotonic()
        return snapshot

    def _fetch_all(
        self,
        fallback_fx: dict[str, float] | None,
        custom_forex: list[str],
        custom_crypto: list[str],
        custom_stocks: list[dict[str, str]],
    ) -> dict[str, Any]:
        base_fx = dict(REFERENCE_FX_TO_TRY)
        if fallback_fx:
            for k, v in fallback_fx.items():
                if k in base_fx and v and float(v) > 0:
                    base_fx[k] = float(v)
        base_fx["TRY"] = 1.0

        # Tüm benzersiz kodları hazırla
        fx_codes = list(dict.fromkeys(DEFAULT_FOREX_CODES + custom_forex))
        default_fx_set = set(DEFAULT_FOREX_CODES)

        crypto_defs = list(DEFAULT_CRYPTO_LIST)
        default_crypto_codes = {c["code"] for c in crypto_defs}
        for code in custom_crypto:
            if code not in default_crypto_codes:
                crypto_defs.append({"code": code, "name": code, "refUsd": 0.0, "isCustom": True})

        stock_defs = list(DEFAULT_BIST_STOCKS)
        default_stock_codes = {s["code"] for s in stock_defs}
        for item in custom_stocks:
            if item["code"] not in default_stock_codes:
                stock_defs.append(
                    {"code": item["code"], "name": item["name"], "sector": "Özel / Halka Arz", "refPrice": 0.0, "isCustom": True}
                )

        # Paralel canlı veri çekimi
        with ThreadPoolExecutor(max_workers=14) as pool:
            f_all_fx = pool.submit(_fetch_all_fx_to_try)
            f_gold = pool.submit(_fetch_yahoo_quote, "GC=F")
            f_silver = pool.submit(_fetch_yahoo_quote, "SI=F")

            # Ana döviz paritelerinin günlük % değişimi
            f_fx_quotes = {
                code: pool.submit(_fetch_yahoo_quote, f"{code}TRY=X")
                for code in ("USD", "EUR", "GBP", "CHF", "CAD", "AUD", "JPY")
            }
            f_indices = {idx["id"]: pool.submit(_fetch_yahoo_quote, idx["yahoo"]) for idx in BIST_INDICES_LIST}
            f_crypto = {c["code"]: pool.submit(_resolve_crypto_quote, c["code"]) for c in crypto_defs}
            f_stocks = {s["code"]: pool.submit(_fetch_yahoo_quote, f"{s['code']}.IS") for s in stock_defs}

            all_fx_map = f_all_fx.result()
            if all_fx_map:
                self._last_all_fx = all_fx_map
            y_gold = f_gold.result()
            y_silver = f_silver.result()
            fx_quotes = {k: fut.result() for k, fut in f_fx_quotes.items()}
            idx_quotes = {k: fut.result() for k, fut in f_indices.items()}
            crypto_quotes = {k: fut.result() for k, fut in f_crypto.items()}
            stock_quotes = {k: fut.result() for k, fut in f_stocks.items()}

        # --- 1. Döviz (TL) ---
        live_count = 0

        # Temel dönüşüm kurları (TRY, USD, EUR, GBP)
        fx_rates_core = dict(base_fx)
        fx_core_live = False
        for core_code in ("USD", "EUR", "GBP"):
            if fx_quotes.get(core_code):
                fx_rates_core[core_code] = round(fx_quotes[core_code]["price"], 4)
                fx_core_live = True
            elif core_code in all_fx_map:
                fx_rates_core[core_code] = round(all_fx_map[core_code], 4)
                fx_core_live = True

        usd_try = fx_rates_core["USD"]

        # Referans ekstra kurlar (çevrimdışı yedek)
        extra_ref_fx = {
            "CHF": 43.20, "CAD": 27.10, "AUD": 24.40, "JPY": 0.258,
            "SAR": 10.26, "AED": 10.48, "NOK": 3.55, "SEK": 3.72,
            "CNY": 5.31, "AZN": 22.65, "QAR": 10.57, "KWD": 124.80,
        }

        fx_items: list[dict[str, Any]] = []
        for code in fx_codes:
            q = fx_quotes.get(code)
            price = None
            chg = 0.0
            is_live = False
            if q:
                price = round(q["price"], 4)
                chg = q["changePercent"]
                is_live = True
            elif code in all_fx_map:
                price = round(all_fx_map[code], 4)
                is_live = True
            else:
                price = fx_rates_core.get(code) or extra_ref_fx.get(code, 0.0)

            if is_live:
                live_count += 1

            fx_items.append(
                {
                    "id": f"{code}_TRY",
                    "code": code,
                    "label": f"{code} / TRY",
                    "name": CURRENCY_NAMES_TR.get(code, code),
                    "price": price,
                    "unit": "₺",
                    "decimals": 4 if price < 100 else 2,
                    "changePercent": chg,
                    "isLive": is_live,
                    "isCustom": code not in default_fx_set,
                }
            )

        # --- 1B. Altın & Gümüş ---
        gold_ons = y_gold["price"] if y_gold else _fetch_gold_ons_fallback()
        gold_chg = y_gold["changePercent"] if y_gold else 0.0
        gold_live = gold_ons is not None
        if gold_ons is None:
            gold_ons = 3058.0
        usd_chg = fx_quotes["USD"]["changePercent"] if fx_quotes.get("USD") else 0.0
        gram_gold = round((gold_ons / TROY_OUNCE_GRAMS) * usd_try, 2)
        gram_chg = round(gold_chg + usd_chg, 2) if gold_live else 0.0

        silver_ons = y_silver["price"] if y_silver else 33.5
        silver_live = y_silver is not None
        gram_silver = round((silver_ons / TROY_OUNCE_GRAMS) * usd_try, 2)
        silver_chg = round((y_silver["changePercent"] if y_silver else 0.0) + usd_chg, 2) if silver_live else 0.0

        gold_items: list[dict[str, Any]] = [
            {"id": "GOLD_GRAM", "label": "Gram Altın", "subtitle": "Has Altın (24K)", "price": gram_gold, "unit": "₺", "decimals": 2, "changePercent": gram_chg, "isLive": gold_live},
            {"id": "GOLD_QUARTER", "label": "Çeyrek Altın", "subtitle": "22 Ayar (TRY)", "price": round(gram_gold * 1.635, 2), "unit": "₺", "decimals": 2, "changePercent": gram_chg, "isLive": gold_live},
            {"id": "GOLD_HALF", "label": "Yarım Altın", "subtitle": "22 Ayar (TRY)", "price": round(gram_gold * 3.27, 2), "unit": "₺", "decimals": 2, "changePercent": gram_chg, "isLive": gold_live},
            {"id": "GOLD_FULL", "label": "Tam Altın", "subtitle": "22 Ayar (TRY)", "price": round(gram_gold * 6.54, 2), "unit": "₺", "decimals": 2, "changePercent": gram_chg, "isLive": gold_live},
            {"id": "GOLD_CUMHURIYET", "label": "Cumhuriyet Altını", "subtitle": "Ata Lira (TRY)", "price": round(gram_gold * 6.72, 2), "unit": "₺", "decimals": 2, "changePercent": gram_chg, "isLive": gold_live},
            {"id": "GOLD_ONS", "label": "Ons Altın", "subtitle": "XAU / USD", "price": round(gold_ons, 2), "unit": "$", "decimals": 2, "changePercent": gold_chg, "isLive": gold_live},
            {"id": "SILVER_GRAM", "label": "Gram Gümüş", "subtitle": "Has Gümüş (TRY)", "price": gram_silver, "unit": "₺", "decimals": 2, "changePercent": silver_chg, "isLive": silver_live},
        ]
        for g in gold_items:
            if g["isLive"]:
                live_count += 1

        # --- 2. Kripto Paralar ---
        crypto_items: list[dict[str, Any]] = []
        for c in crypto_defs:
            code = c["code"]
            q = crypto_quotes.get(code)
            is_live = q is not None
            price_usd = q["price"] if q else float(c.get("refUsd", 0.0))
            chg = q["changePercent"] if q else 0.0
            display_name = c["name"]
            if q and c.get("isCustom") and q.get("name"):
                display_name = q["name"].replace(" USD", "")
            decimals = 2 if price_usd >= 1 else (4 if price_usd >= 0.01 else 6)

            if is_live:
                live_count += 1

            crypto_items.append(
                {
                    "id": f"{code}_USD",
                    "code": code,
                    "label": f"{code} / USD",
                    "name": display_name,
                    "priceUsd": round(price_usd, decimals),
                    "priceTry": round(price_usd * usd_try, 2 if (price_usd * usd_try) < 10000 else 0),
                    "decimals": decimals,
                    "changePercent": chg,
                    "isLive": is_live,
                    "isCustom": bool(c.get("isCustom")),
                    **_crypto_links(code),
                }
            )

        # --- 3. BIST Endeksleri ve Şirketler ---
        bist_indices: list[dict[str, Any]] = []
        for idx in BIST_INDICES_LIST:
            q = idx_quotes.get(idx["id"])
            is_live = q is not None
            price = round(q["price"], 2) if q else float(idx["refPrice"])
            chg = q["changePercent"] if q else 0.0
            if is_live:
                live_count += 1
            bist_indices.append(
                {
                    "id": idx["id"],
                    "label": idx["label"],
                    "subtitle": idx["subtitle"],
                    "price": price,
                    "changePercent": chg,
                    "isLive": is_live,
                    "chartUrl": f"https://tr.tradingview.com/symbols/BIST-{idx['yahoo'].replace('.IS', '')}/",
                }
            )

        bist_stocks: list[dict[str, Any]] = []
        for s in stock_defs:
            code = s["code"]
            q = stock_quotes.get(code)
            is_live = q is not None
            price = round(q["price"], 2) if q else float(s.get("refPrice", 0.0))
            chg = q["changePercent"] if q else 0.0
            comp_name = s["name"]
            if q and s.get("isCustom") and q.get("name") and comp_name == code:
                comp_name = q["name"]
            if is_live:
                live_count += 1
            bist_stocks.append(
                {
                    "code": code,
                    "name": comp_name,
                    "sector": s.get("sector", "BIST"),
                    "price": price,
                    "changePercent": chg,
                    "isLive": is_live,
                    "isCustom": bool(s.get("isCustom")),
                    **_stock_links(code),
                }
            )

        # Özet kısa değerler (3 sembollü alt çubuk için)
        usd_item = next((x for x in fx_items if x["code"] == "USD"), None)
        btc_item = next((x for x in crypto_items if x["code"] == "BTC"), None)
        bist100_item = next((x for x in bist_indices if x["id"] == "BIST_100"), None)

        return {
            "fx": fx_items,
            "gold": gold_items,
            "crypto": crypto_items,
            "bistIndices": bist_indices,
            "bistStocks": bist_stocks,
            "quickBar": {
                "usdTry": usd_item,
                "btc": btc_item,
                "bist100": bist100_item,
            },
            "fxRatesToTry": fx_rates_core,
            "fxIsLive": fx_core_live,
            "isLive": live_count > 0,
            "sourceLabel": "Canlı Piyasa" if live_count > 0 else "Referans (Çevrimdışı)",
            "updatedAt": datetime.now().strftime("%H:%M:%S"),
        }
