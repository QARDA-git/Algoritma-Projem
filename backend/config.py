"""BütçeTakip yapılandırma sabitleri, yollar ve varsayılan şemalar."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def get_base_dir() -> Path:
    """Uygulamanın çalıştığı ana proje klasörünü döndürür."""
    return Path(__file__).resolve().parent.parent


BASE_DIR: Path = get_base_dir()
DATA_FILE: Path = BASE_DIR / "butce_verileri.json"
FRONTEND_DIR: Path = BASE_DIR / "frontend"
ASSETS_DIR: Path = BASE_DIR / "assets"

SUPPORTED_CURRENCIES: dict[str, dict[str, str]] = {
    "TRY": {"code": "TRY", "symbol": "₺", "name": "Türk Lirası", "locale": "tr-TR"},
    "USD": {"code": "USD", "symbol": "$", "name": "ABD Doları", "locale": "en-US"},
    "EUR": {"code": "EUR", "symbol": "€", "name": "Euro", "locale": "de-DE"},
    "GBP": {"code": "GBP", "symbol": "£", "name": "İngiliz Sterlini", "locale": "en-GB"},
}

# Çevrimdışı durumda kullanılan referans kurlar (1 birim para = X TRY)
REFERENCE_FX_TO_TRY: dict[str, float] = {
    "TRY": 1.0,
    "USD": 38.50,
    "EUR": 41.80,
    "GBP": 49.60,
}

# Bütçe uyarı eşikleri
BUDGET_WARNING_RATIO = 0.80  # %80 - %100 arası dikkat uyarısı
BUDGET_EXCEEDED_RATIO = 1.00  # %100 üzeri bütçe aşımı

THEME_PRESETS: dict[str, dict[str, str]] = {
    "obsidian": {
        "name": "Obsidyen & Zümrüt (Koyu)",
        "mode": "dark",
        "bg": "#0B0F14",
        "card": "#121821",
        "button": "#10B981",
        "text": "#E6EDF3",
    },
    "slate": {
        "name": "Çelik & Mavi (Koyu)",
        "mode": "dark",
        "bg": "#0D131A",
        "card": "#151E29",
        "button": "#3B82F6",
        "text": "#EDF2F7",
    },
    "carbon": {
        "name": "Karbon & Kehribar (Koyu)",
        "mode": "dark",
        "bg": "#0F1012",
        "card": "#181A1E",
        "button": "#D97706",
        "text": "#F3F4F6",
    },
    "nordic": {
        "name": "Gece Petrol & Turkuaz (Koyu)",
        "mode": "dark",
        "bg": "#091318",
        "card": "#102028",
        "button": "#06B6D4",
        "text": "#E4F1F7",
    },
    "paper": {
        "name": "Temiz Kağıt (Açık)",
        "mode": "light",
        "bg": "#F4F6F8",
        "card": "#FFFFFF",
        "button": "#0F766E",
        "text": "#111827",
    },
    "ivory": {
        "name": "Sıcak Fildişi (Açık)",
        "mode": "light",
        "bg": "#F9F7F4",
        "card": "#FFFFFF",
        "button": "#B45309",
        "text": "#1C1917",
    },
}

FONT_PRESETS: dict[str, dict[str, str]] = {
    "system": {
        "name": "Modern Sistem (Segoe UI)",
        "stack": '"Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
    },
    "inter": {
        "name": "Inter / Temiz Sans",
        "stack": '"Inter", "Segoe UI", system-ui, sans-serif',
    },
    "ibm": {
        "name": "IBM Plex / Finansal",
        "stack": '"IBM Plex Sans", "Segoe UI", Tahoma, sans-serif',
    },
    "jakarta": {
        "name": "Plus Jakarta / Geometrik",
        "stack": '"Plus Jakarta Sans", "Segoe UI", Verdana, sans-serif',
    },
    "mono": {
        "name": "Monospace / Teknik",
        "stack": '"Cascadia Mono", "JetBrains Mono", Consolas, monospace',
    },
    "serif": {
        "name": "Klasik Editoryal (Georgia)",
        "stack": 'Georgia, Cambria, "Times New Roman", serif',
    },
}

DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    # Gider kategorileri
    {"id": "cat-market", "name": "Market & Gıda", "type": "expense", "color": "#10B981", "limit": 8000.0, "baseLimit": 8000.0, "baseCurrency": "TRY"},
    {"id": "cat-kira", "name": "Kira & Konut", "type": "expense", "color": "#3B82F6", "limit": 18000.0, "baseLimit": 18000.0, "baseCurrency": "TRY"},
    {"id": "cat-fatura", "name": "Faturalar", "type": "expense", "color": "#F59E0B", "limit": 3500.0, "baseLimit": 3500.0, "baseCurrency": "TRY"},
    {"id": "cat-ulasim", "name": "Ulaşım & Yakıt", "type": "expense", "color": "#06B6D4", "limit": 4000.0, "baseLimit": 4000.0, "baseCurrency": "TRY"},
    {"id": "cat-yemeicme", "name": "Yeme & İçme", "type": "expense", "color": "#F97316", "limit": 4500.0, "baseLimit": 4500.0, "baseCurrency": "TRY"},
    {"id": "cat-saglik", "name": "Sağlık", "type": "expense", "color": "#EF4444", "limit": 2000.0, "baseLimit": 2000.0, "baseCurrency": "TRY"},
    {"id": "cat-giyim", "name": "Giyim & Kişisel", "type": "expense", "color": "#EC4899", "limit": 3000.0, "baseLimit": 3000.0, "baseCurrency": "TRY"},
    {"id": "cat-egitim", "name": "Eğitim & Kitap", "type": "expense", "color": "#14B8A6", "limit": 1500.0, "baseLimit": 1500.0, "baseCurrency": "TRY"},
    {"id": "cat-eglence", "name": "Eğlence & Hobi", "type": "expense", "color": "#84CC16", "limit": 2500.0, "baseLimit": 2500.0, "baseCurrency": "TRY"},
    {"id": "cat-diger-gider", "name": "Diğer Gider", "type": "expense", "color": "#64748B", "limit": 2000.0, "baseLimit": 2000.0, "baseCurrency": "TRY"},
    # Gelir kategorileri
    {"id": "cat-maas", "name": "Maaş", "type": "income", "color": "#10B981", "limit": 0.0, "baseLimit": 0.0, "baseCurrency": "TRY"},
    {"id": "cat-serbest", "name": "Serbest Çalışma", "type": "income", "color": "#0EA5E9", "limit": 0.0, "baseLimit": 0.0, "baseCurrency": "TRY"},
    {"id": "cat-yatirim", "name": "Yatırım & Faiz", "type": "income", "color": "#F59E0B", "limit": 0.0, "baseLimit": 0.0, "baseCurrency": "TRY"},
    {"id": "cat-kira-gelir", "name": "Kira Geliri", "type": "income", "color": "#14B8A6", "limit": 0.0, "baseLimit": 0.0, "baseCurrency": "TRY"},
    {"id": "cat-diger-gelir", "name": "Diğer Gelir", "type": "income", "color": "#64748B", "limit": 0.0, "baseLimit": 0.0, "baseCurrency": "TRY"},
]

# 1. Sekme: TL ile ilişkili hazır döviz kurları ve adları
CURRENCY_NAMES_TR: dict[str, str] = {
    "USD": "ABD Doları",
    "EUR": "Euro",
    "GBP": "İngiliz Sterlini",
    "CHF": "İsviçre Frangı",
    "CAD": "Kanada Doları",
    "AUD": "Avustralya Doları",
    "JPY": "Japon Yeni",
    "SAR": "Suudi Riyali",
    "AED": "BAE Dirhemi",
    "NOK": "Norveç Kronu",
    "SEK": "İsveç Kronu",
    "DKK": "Danimarka Kronu",
    "CNY": "Çin Yuanı",
    "RUB": "Rus Rublesi",
    "QAR": "Katar Riyali",
    "KWD": "Kuveyt Dinarı",
    "AZN": "Azerbaycan Manatı",
    "PLN": "Polonya Zlotisi",
    "BGN": "Bulgar Levası",
    "RON": "Rumen Leyi",
    "KRW": "Güney Kore Wonu",
    "INR": "Hindistan Rupisi",
    "BRL": "Brezilya Reali",
    "CZK": "Çek Korunası",
}

# Arama için genişletilmiş dünya para birimleri (Türkçe adlarıyla)
CURRENCY_NAMES_TR.update({
    "NZD": "Yeni Zelanda Doları",
    "HKD": "Hong Kong Doları",
    "SGD": "Singapur Doları",
    "IDR": "Endonezya Rupiahı",
    "MYR": "Malezya Ringgiti",
    "THB": "Tayland Bahtı",
    "PHP": "Filipin Pesosu",
    "VND": "Vietnam Dongu",
    "PKR": "Pakistan Rupisi",
    "BDT": "Bangladeş Takası",
    "BHD": "Bahreyn Dinarı",
    "OMR": "Umman Riyali",
    "JOD": "Ürdün Dinarı",
    "ILS": "İsrail Şekeli",
    "EGP": "Mısır Lirası",
    "IQD": "Irak Dinarı",
    "IRR": "İran Riyali",
    "LBP": "Lübnan Lirası",
    "MAD": "Fas Dirhemi",
    "TND": "Tunus Dinarı",
    "DZD": "Cezayir Dinarı",
    "LYD": "Libya Dinarı",
    "ZAR": "Güney Afrika Randı",
    "NGN": "Nijerya Nairası",
    "KES": "Kenya Şilini",
    "ISK": "İzlanda Kronu",
    "HUF": "Macar Forinti",
    "RSD": "Sırp Dinarı",
    "MKD": "Makedon Dinarı",
    "ALL": "Arnavut Leki",
    "BAM": "Bosna-Hersek Markı",
    "MDL": "Moldova Leyi",
    "UAH": "Ukrayna Grivnası",
    "BYN": "Belarus Rublesi",
    "GEL": "Gürcü Larisi",
    "AMD": "Ermeni Dramı",
    "KZT": "Kazak Tengesi",
    "UZS": "Özbek Somu",
    "KGS": "Kırgız Somu",
    "TMT": "Türkmen Manatı",
    "TJS": "Tacik Somonisi",
    "AFN": "Afgan Afganisi",
    "MNT": "Moğol Tugriki",
    "MXN": "Meksika Pesosu",
    "ARS": "Arjantin Pesosu",
    "CLP": "Şili Pesosu",
    "COP": "Kolombiya Pesosu",
    "PEN": "Peru Solü",
    "UYU": "Uruguay Pesosu",
    "VES": "Venezuela Bolivarı",
})

# İngilizce adlar ve yaygın kısaltmalar (ör. "dollar", "pound", "avro") ile arama
CURRENCY_SEARCH_ALIASES: dict[str, str] = {
    "USD": "dolar dollar amerikan us",
    "EUR": "avro euro avrupa",
    "GBP": "pound sterlin ingiltere birlesik krallik",
    "CHF": "frank franc isvicre",
    "JPY": "yen japonya",
    "CNY": "yuan renminbi cin",
    "RUB": "ruble rusya",
    "SAR": "riyal suudi arabistan",
    "AED": "dirhem dubai emirlikler",
    "KWD": "dinar kuveyt",
    "QAR": "riyal katar",
    "AZN": "manat azerbaycan",
    "CAD": "dollar kanada",
    "AUD": "dollar avustralya",
    "INR": "rupi rupee hindistan",
    "KRW": "won kore",
    "NOK": "kron krone norvec",
    "SEK": "kron krona isvec",
    "DKK": "kron krone danimarka",
    "PLN": "zloti polonya",
    "BGN": "leva bulgaristan",
    "RON": "ley romanya",
}

DEFAULT_FOREX_CODES: list[str] = ["USD", "EUR", "GBP", "CHF", "CAD", "AUD", "JPY", "SAR", "AED"]

# 2. Sekme: Popüler kripto paralar
DEFAULT_CRYPTO_LIST: list[dict[str, Any]] = [
    {"code": "BTC", "name": "Bitcoin", "refUsd": 86500.0},
    {"code": "ETH", "name": "Ethereum", "refUsd": 2180.0},
    {"code": "SOL", "name": "Solana", "refUsd": 142.0},
    {"code": "BNB", "name": "BNB", "refUsd": 610.0},
    {"code": "XRP", "name": "Ripple", "refUsd": 2.35},
    {"code": "ADA", "name": "Cardano", "refUsd": 0.72},
    {"code": "DOGE", "name": "Dogecoin", "refUsd": 0.19},
    {"code": "AVAX", "name": "Avalanche", "refUsd": 21.5},
    {"code": "LINK", "name": "Chainlink", "refUsd": 14.8},
    {"code": "TON", "name": "Toncoin", "refUsd": 3.45},
]

# 3. Sekme: Türkiye Borsa endeksleri & halka açık popüler büyük şirketler
BIST_INDICES_LIST: list[dict[str, Any]] = [
    {"id": "BIST_100", "yahoo": "XU100.IS", "label": "BIST 100", "subtitle": "Borsa İstanbul 100", "refPrice": 9650.40},
    {"id": "BIST_30", "yahoo": "XU030.IS", "label": "BIST 30", "subtitle": "Borsa İstanbul 30", "refPrice": 10680.25},
    {"id": "BIST_BANKA", "yahoo": "XBANK.IS", "label": "BIST Banka", "subtitle": "Bankacılık Endeksi", "refPrice": 14250.00},
    {"id": "BIST_SINAI", "yahoo": "XUSIN.IS", "label": "BIST Sınai", "subtitle": "Sınai Endeksi", "refPrice": 12980.00},
]

DEFAULT_BIST_STOCKS: list[dict[str, Any]] = [
    {"code": "THYAO", "name": "Türk Hava Yolları", "sector": "Havacılık", "refPrice": 310.0},
    {"code": "ASELS", "name": "Aselsan", "sector": "Savunma", "refPrice": 115.0},
    {"code": "TUPRS", "name": "Tüpraş", "sector": "Enerji", "refPrice": 145.0},
    {"code": "KCHOL", "name": "Koç Holding", "sector": "Holding", "refPrice": 175.0},
    {"code": "BIMAS", "name": "BİM Mağazalar", "sector": "Perakende", "refPrice": 510.0},
    {"code": "GARAN", "name": "Garanti BBVA", "sector": "Bankacılık", "refPrice": 128.0},
    {"code": "AKBNK", "name": "Akbank", "sector": "Bankacılık", "refPrice": 62.0},
    {"code": "SISE", "name": "Şişecam", "sector": "Sanayi", "refPrice": 39.5},
    {"code": "EREGL", "name": "Ereğli Demir Çelik", "sector": "Metal", "refPrice": 24.8},
    {"code": "FROTO", "name": "Ford Otosan", "sector": "Otomotiv", "refPrice": 965.0},
    {"code": "TCELL", "name": "Turkcell", "sector": "Telekom", "refPrice": 98.0},
    {"code": "SAHOL", "name": "Sabancı Holding", "sector": "Holding", "refPrice": 96.0},
]

# Kripto arama dizini (isimle arama için; diğer tüm coinler canlı Yahoo aramasıyla bulunur)
POPULAR_CRYPTO_DIRECTORY: list[tuple[str, str]] = [
    ("BTC", "Bitcoin"), ("ETH", "Ethereum"), ("USDT", "Tether"), ("BNB", "BNB"),
    ("SOL", "Solana"), ("XRP", "Ripple XRP"), ("USDC", "USD Coin"), ("ADA", "Cardano"),
    ("DOGE", "Dogecoin"), ("TRX", "TRON"), ("TON", "Toncoin"), ("AVAX", "Avalanche"),
    ("SHIB", "Shiba Inu"), ("DOT", "Polkadot"), ("LINK", "Chainlink"), ("BCH", "Bitcoin Cash"),
    ("LTC", "Litecoin"), ("NEAR", "NEAR Protocol"), ("POL", "Polygon"), ("UNI", "Uniswap"),
    ("ICP", "Internet Computer"), ("APT", "Aptos"), ("SUI", "Sui"), ("PEPE", "Pepe"),
    ("ETC", "Ethereum Classic"), ("XLM", "Stellar"), ("ATOM", "Cosmos"), ("FIL", "Filecoin"),
    ("ARB", "Arbitrum"), ("OP", "Optimism"), ("HBAR", "Hedera"), ("VET", "VeChain"),
    ("INJ", "Injective"), ("RENDER", "Render"), ("GRT", "The Graph"), ("AAVE", "Aave"),
    ("ALGO", "Algorand"), ("SAND", "The Sandbox"), ("MANA", "Decentraland"), ("AXS", "Axie Infinity"),
    ("CHZ", "Chiliz"), ("FET", "Fetch.ai"), ("WIF", "dogwifhat"), ("BONK", "Bonk"),
    ("FLOKI", "Floki"), ("XMR", "Monero"), ("KAS", "Kaspa"), ("TIA", "Celestia"),
    ("SEI", "Sei"), ("STX", "Stacks"), ("IMX", "Immutable"), ("JUP", "Jupiter"),
]

# BIST şirket arama dizini (isimle arama için; yeni halka arzlar canlı Yahoo aramasıyla bulunur)
BIST_COMPANY_DIRECTORY: list[tuple[str, str, str]] = [
    ("THYAO", "Türk Hava Yolları", "Havacılık"), ("PGSUS", "Pegasus Hava Taşımacılığı", "Havacılık"),
    ("TAVHL", "TAV Havalimanları", "Havacılık"), ("ASELS", "Aselsan", "Savunma"),
    ("OTKAR", "Otokar", "Savunma"), ("ALTNY", "Altınay Savunma", "Savunma"),
    ("TUPRS", "Tüpraş", "Enerji"), ("PETKM", "Petkim", "Kimya"),
    ("KCHOL", "Koç Holding", "Holding"), ("SAHOL", "Sabancı Holding", "Holding"),
    ("DOHOL", "Doğan Holding", "Holding"), ("ALARK", "Alarko Holding", "Holding"),
    ("AGHOL", "Anadolu Grubu Holding", "Holding"), ("TKFEN", "Tekfen Holding", "Holding"),
    ("BIMAS", "BİM Birleşik Mağazalar", "Perakende"), ("MGROS", "Migros", "Perakende"),
    ("SOKM", "Şok Marketler", "Perakende"), ("MAVI", "Mavi Giyim", "Perakende"),
    ("GARAN", "Garanti BBVA", "Bankacılık"), ("AKBNK", "Akbank", "Bankacılık"),
    ("YKBNK", "Yapı Kredi Bankası", "Bankacılık"), ("ISCTR", "Türkiye İş Bankası", "Bankacılık"),
    ("HALKB", "Halkbank", "Bankacılık"), ("VAKBN", "VakıfBank", "Bankacılık"),
    ("TSKB", "Türkiye Sınai Kalkınma Bankası", "Bankacılık"), ("SKBNK", "Şekerbank", "Bankacılık"),
    ("ISMEN", "İş Yatırım", "Aracı Kurum"), ("SISE", "Şişecam", "Sanayi"),
    ("EREGL", "Ereğli Demir Çelik", "Metal"), ("KRDMD", "Kardemir", "Metal"),
    ("BRSAN", "Borusan Boru", "Metal"), ("FROTO", "Ford Otosan", "Otomotiv"),
    ("TOASO", "Tofaş", "Otomotiv"), ("DOAS", "Doğuş Otomotiv", "Otomotiv"),
    ("TTRAK", "Türk Traktör", "Otomotiv"), ("TCELL", "Turkcell", "Telekom"),
    ("TTKOM", "Türk Telekom", "Telekom"), ("ASTOR", "Astor Enerji", "Enerji"),
    ("ENJSA", "Enerjisa Enerji", "Enerji"), ("AKSEN", "Aksa Enerji", "Enerji"),
    ("ODAS", "Odaş Elektrik", "Enerji"), ("ZOREN", "Zorlu Enerji", "Enerji"),
    ("GESAN", "Girişim Elektrik", "Enerji"), ("SMRTG", "Smart Güneş Enerjisi", "Enerji"),
    ("EUPWR", "Europower Enerji", "Enerji"), ("KONTR", "Kontrolmatik", "Enerji"),
    ("ALFAS", "Alfa Solar Enerji", "Enerji"), ("CWENE", "CW Enerji", "Enerji"),
    ("SASA", "SASA Polyester", "Kimya"), ("HEKTS", "Hektaş", "Kimya"),
    ("AKSA", "Aksa Akrilik", "Kimya"), ("GUBRF", "Gübre Fabrikaları", "Kimya"),
    ("ENKAI", "Enka İnşaat", "İnşaat"), ("EKGYO", "Emlak Konut GYO", "Gayrimenkul"),
    ("OYAKC", "Oyak Çimento", "Çimento"), ("CIMSA", "Çimsa", "Çimento"),
    ("ULKER", "Ülker Büsküvi", "Gıda"), ("CCOLA", "Coca-Cola İçecek", "İçecek"),
    ("AEFES", "Anadolu Efes", "İçecek"), ("TABGD", "TAB Gıda", "Gıda"),
    ("ARCLK", "Arçelik", "Dayanıklı Tüketim"), ("VESTL", "Vestel", "Dayanıklı Tüketim"),
    ("VESBE", "Vestel Beyaz Eşya", "Dayanıklı Tüketim"), ("KOZAL", "Koza Altın", "Madencilik"),
    ("KOZAA", "Koza Anadolu Metal", "Madencilik"), ("MIATK", "Mia Teknoloji", "Teknoloji"),
    ("REEDR", "Reeder Teknoloji", "Teknoloji"), ("LOGO", "Logo Yazılım", "Teknoloji"),
    ("KAREL", "Karel Elektronik", "Teknoloji"), ("INDES", "İndeks Bilgisayar", "Teknoloji"),
    ("YEOTK", "Yeo Teknoloji", "Teknoloji"), ("ECILC", "Eczacıbaşı İlaç", "Sağlık"),
    ("SELEC", "Selçuk Ecza Deposu", "Sağlık"), ("MPARK", "MLP Sağlık", "Sağlık"),
    ("KLSER", "Kaleseramik", "Sanayi"), ("BRYAT", "Borusan Yatırım", "Holding"),
]


def default_data_schema() -> dict[str, Any]:
    """İlk çalıştırmada oluşturulacak varsayılan veri şeması."""
    return {
        "schemaVersion": 1,
        "settings": {
            "currency": "TRY",
            "monthlyBudgetLimit": 40000.0,
            "monthlyBudgetBaseLimit": 40000.0,
            "monthlyBudgetBaseCurrency": "TRY",
            "font": "system",
            "themePreset": "obsidian",
            "theme": dict(THEME_PRESETS["obsidian"]),
            "lastRatesToTry": dict(REFERENCE_FX_TO_TRY),
            "markets": {
                "activeTab": "fx_gold",
                "mode": "mini",
                "width": 470,
                "height": 500,
                "customForex": [],
                "customCrypto": [],
                "customStocks": [],
                "anchor": None,
            },
        },
        "categories": [dict(c) for c in DEFAULT_CATEGORIES],
        "transactions": [],
        "goals": [],
        "recurring": [],
    }
