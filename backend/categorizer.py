"""Banka ekstresi ve CSV işlemleri için akıllı otomatik kategorizasyon motoru."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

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

# "Kategorisiz" kabul edilen genel kategori adları
GENERIC_CATEGORY_NAMES: set[str] = {
    "",
    "diger",
    "diger gider",
    "diger gelir",
    "genel",
    "genel gider",
    "genel gelir",
    "gider",
    "giderler",
    "gelir",
    "gelirler",
    "other",
    "other expense",
    "other income",
    "uncategorized",
    "kategorisiz",
    "belirsiz",
}


def normalize_text(value: Any) -> str:
    """Türkçe karakterleri sadeleştirir, küçük harfe çevirir ve noktalama işaretlerini boşlukla değiştirir."""
    s = str(value or "").strip().translate(_TR_FOLD_MAP)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def is_generic_category(name: Any) -> bool:
    return normalize_text(name) in GENERIC_CATEGORY_NAMES


@dataclass(frozen=True)
class CategoryRule:
    name: str
    tx_type: str  # "expense" | "income"
    color: str
    priority: int  # Yüksek öncelik, genel kuralların (ör. Transfer / Alışveriş) önüne geçer
    aliases: tuple[str, ...] = ()
    exact_words: tuple[str, ...] = ()  # Tam kelime eşleşmesi (\b...\b)
    stem_words: tuple[str, ...] = ()  # Kelime başı eşleşmesi (Türkçe ekler için: market -> marketi/marketler)
    phrases: tuple[str, ...] = ()  # Çok kelimeli ifadeler veya ayırt edici alt dizeler


CATEGORY_RULES: tuple[CategoryRule, ...] = (
    # ============================
    # GİDER KATEGORİLERİ
    # ============================
    CategoryRule(
        name="Market & Gıda",
        tx_type="expense",
        color="#10B981",
        priority=10,
        aliases=("market", "gida", "market gida", "supermarket", "mutfak", "alisveris market"),
        exact_words=(
            "bim",
            "a101",
            "mjet",
            "file",
            "kim",
            "tekel",
            "aldi",
            "lidl",
            "tesco",
        ),
        stem_words=(
            "migros",
            "macrocenter",
            "carrefour",
            "hakmar",
            "mopas",
            "groseri",
            "altunbilek",
            "istegelsin",
            "tazedirekt",
            "banabi",
            "supermarket",
            "hipermarket",
            "market",
            "bakkal",
            "manav",
            "kasap",
            "sarkuteri",
            "kuruyemis",
            "aktar",
            "firin",
            "ekmek",
            "gida",
            "grocery",
            "walmart",
            "costco",
        ),
        phrases=(
            "bim birlesik",
            "a 101",
            "sok market",
            "sok marketler",
            "sok ticaret",
            "macro center",
            "file market",
            "tarim kredi",
            "kooperatif market",
            "metro gross",
            "metro market",
            "kim market",
            "onur market",
            "happy center",
            "cagdas market",
            "seckinler market",
            "getir buyuk",
            "getirbuyuk",
            "getir carsi",
            "getircarsi",
            "migros hemen",
            "migros sanal",
            "migros ticaret",
            "hepsimarket",
            "hepsi market",
            "trendyol market",
            "trendyol hizli market",
            "yemeksepeti market",
            "sut urunleri",
            "peynirci",
            "unlu mamul",
        ),
    ),
    CategoryRule(
        name="Yeme & İçme",
        tx_type="expense",
        color="#F97316",
        priority=10,
        aliases=("yeme icme", "yemek", "restoran", "kafe", "cafe", "disarida yemek"),
        exact_words=(
            "kfc",
            "mado",
            "pub",
            "bar",
            "bistro",
            "waffle",
            "sushi",
            "pizza",
        ),
        stem_words=(
            "yemeksepeti",
            "getiryemek",
            "trendyolyemek",
            "tiklagelsin",
            "dominos",
            "mcdonald",
            "popeyes",
            "arbys",
            "baydoner",
            "komagene",
            "sbarro",
            "subway",
            "starbucks",
            "espressolab",
            "tchibo",
            "caribou",
            "arabica",
            "pelit",
            "ozsut",
            "bigchefs",
            "midpoint",
            "cookshop",
            "numnum",
            "restoran",
            "restaurant",
            "lokanta",
            "kebap",
            "doner",
            "pide",
            "lahmacun",
            "cigkofte",
            "cafe",
            "kafe",
            "kahve",
            "coffee",
            "pastane",
            "patisserie",
            "tatlici",
            "dondurma",
            "bufe",
            "kantin",
            "catering",
            "meyhane",
            "ocakbasi",
            "kokorec",
            "tantuni",
            "burger",
            "kofteci",
            "yemek",
        ),
        phrases=(
            "yemek sepeti",
            "getir yemek",
            "trendyol yemek",
            "migros yemek",
            "tikla gelsin",
            "burger king",
            "mc donalds",
            "usta donerci",
            "tavuk dunyasi",
            "hd iskender",
            "kofteci yusuf",
            "little caesars",
            "pizza hut",
            "kahve dunyasi",
            "espresso lab",
            "gloria jeans",
            "caffe nero",
            "simit sarayi",
            "divan pastane",
            "happy moons",
            "cig kofte",
            "et mangal",
            "fast food",
            "ice cream",
        ),
    ),
    CategoryRule(
        name="Kira & Konut",
        tx_type="expense",
        color="#3B82F6",
        priority=10,
        aliases=("kira", "kira konut", "konut", "ev", "ev esyasi", "aidat"),
        exact_words=(
            "ikea",
            "emlak",
        ),
        stem_words=(
            "kira",
            "aidat",
            "apartman",
            "konut",
            "depozito",
            "koctas",
            "bauhaus",
            "tekzen",
            "bellona",
            "istikbal",
            "mondi",
            "enzahome",
            "vivense",
            "karaca",
            "evidea",
            "pasabahce",
            "korkmaz",
            "tefal",
            "arcelik",
            "beko",
            "vestel",
            "bosch",
            "siemens",
            "dyson",
            "mobilya",
            "dekorasyon",
            "tesisat",
            "tadilat",
            "cilingir",
        ),
        phrases=(
            "ev kirasi",
            "konut kirasi",
            "isyeri kirasi",
            "site aidat",
            "apartman aidat",
            "yonetim aidat",
            "site yonetim",
            "apartman yonetim",
            "ev esyasi",
            "enza home",
            "english home",
            "madame coco",
            "temizlik hizmeti",
            "yapi market",
        ),
    ),
    CategoryRule(
        name="Faturalar",
        tx_type="expense",
        color="#F59E0B",
        priority=10,
        aliases=("fatura", "faturalar", "iletisim", "telefon", "internet", "abonelik fatura"),
        exact_words=(
            "gsm",
            "iski",
            "aski",
            "izsu",
            "buski",
            "kaski",
            "koski",
            "igdas",
            "bedas",
            "ayedas",
            "medas",
            "ttnet",
        ),
        stem_words=(
            "turkcell",
            "superonline",
            "vodafone",
            "turktelekom",
            "turknet",
            "millenicom",
            "kablonet",
            "turksat",
            "netspeed",
            "digiturk",
            "dsmart",
            "tivibu",
            "baskentgaz",
            "izmirgaz",
            "bursagaz",
            "enerjisa",
            "elektrik",
            "elektrig",
            "dogalgaz",
            "fatura",
            "iletisim",
            "telekom",
        ),
        phrases=(
            "turk telekom",
            "d smart",
            "ck bogazici",
            "bogazici elektrik",
            "gediz elektrik",
            "toroslar edas",
            "akdeniz elektrik",
            "dogal gaz",
            "su faturasi",
            "elektrik faturasi",
            "telefon faturasi",
            "internet faturasi",
            "otomatik fatura",
            "fatura odeme",
        ),
    ),
    CategoryRule(
        name="Ulaşım & Yakıt",
        tx_type="expense",
        color="#06B6D4",
        priority=11,
        aliases=("ulasim", "yakit", "ulasim yakit", "akaryakit", "arac", "seyahat"),
        exact_words=(
            "bp",
            "lpg",
            "zes",
            "hgs",
            "ogs",
            "iett",
            "tcdd",
            "thy",
            "ido",
            "budo",
            "uber",
            "avis",
            "sixt",
            "moov",
        ),
        stem_words=(
            "opet",
            "shell",
            "aytemiz",
            "sunpet",
            "kadoil",
            "aygaz",
            "ipragaz",
            "milangaz",
            "totalenergies",
            "akaryakit",
            "benzin",
            "motorin",
            "mazot",
            "esarj",
            "trugo",
            "sharz",
            "otopark",
            "ispark",
            "otoyol",
            "istanbulkart",
            "ankarakart",
            "izmirim",
            "kentkart",
            "marmaray",
            "pegasus",
            "ajet",
            "anadolujet",
            "sunexpress",
            "obilet",
            "enuygun",
            "turna",
            "biletall",
            "bitaksi",
            "marti",
            "binbin",
            "taksi",
            "taxi",
            "dolmus",
            "otobus",
            "vapur",
            "garenta",
            "tiktak",
            "otoyikama",
            "tuvturk",
            "kasko",
        ),
        phrases=(
            "petrol ofisi",
            "turkiye petrolleri",
            "tp petrol",
            "total istasyon",
            "total petrol",
            "total akaryakit",
            "kopru gecis",
            "gecis ucreti",
            "metro istanbul",
            "turk hava yollari",
            "turkish airlines",
            "kamil koc",
            "pamukkale turizm",
            "metro turizm",
            "ucak bileti",
            "otobus bileti",
            "tren bileti",
            "arac kiralama",
            "oto kiralama",
            "rent a car",
            "oto yikama",
            "oto servis",
            "arac bakim",
            "arac muayene",
            "trafik sigortasi",
            "lastik degisim",
            "elektrikli sarj",
        ),
    ),
    CategoryRule(
        name="Sağlık",
        tx_type="expense",
        color="#EF4444",
        priority=10,
        aliases=("saglik", "eczane", "hastane", "doktor", "medikal"),
        exact_words=(
            "tahlil",
        ),
        stem_words=(
            "eczane",
            "hastane",
            "acibadem",
            "memorial",
            "medicalpark",
            "medicana",
            "medipol",
            "klinik",
            "poliklinik",
            "doktor",
            "ortodonti",
            "laboratuvar",
            "radyoloji",
            "optik",
            "atasun",
            "gozluk",
            "saglik",
            "medikal",
            "psikolog",
            "terapi",
            "fizyoterapi",
            "pharmacy",
            "hospital",
            "dental",
        ),
        phrases=(
            "medical park",
            "liv hospital",
            "florence nightingale",
            "amerikan hastane",
            "guven hastane",
            "baskent hastane",
            "tip merkezi",
            "dis hekimi",
            "dis klinigi",
            "dis hastane",
            "goz hastane",
            "saglik sigorta",
        ),
    ),
    CategoryRule(
        name="Giyim & Kişisel",
        tx_type="expense",
        color="#EC4899",
        priority=10,
        aliases=("giyim", "kisisel", "giyim kisisel", "kisisel bakim", "kozmetik", "moda"),
        exact_words=(
            "lcw",
            "flo",
            "hm",
            "ltb",
            "nike",
            "puma",
            "zara",
            "mavi",
            "inci",
            "desa",
        ),
        stem_words=(
            "defacto",
            "koton",
            "pullandbear",
            "bershka",
            "stradivarius",
            "oysho",
            "mango",
            "boyner",
            "beymen",
            "network",
            "ipekyol",
            "twist",
            "vakko",
            "sarar",
            "altinyildiz",
            "kigili",
            "damat",
            "colins",
            "levis",
            "lacoste",
            "penti",
            "suwen",
            "hotic",
            "derimod",
            "superstep",
            "adidas",
            "skechers",
            "decathlon",
            "sporjinal",
            "barcin",
            "interspor",
            "gratis",
            "watsons",
            "rossmann",
            "sephora",
            "flormar",
            "kuafor",
            "berber",
            "guzellik",
            "parfum",
            "kozmetik",
            "giyim",
            "tekstil",
            "ayakkabi",
            "terzi",
        ),
        phrases=(
            "h m",
            "lc waikiki",
            "pull bear",
            "massimo dutti",
            "tommy hilfiger",
            "calvin klein",
            "us polo",
            "ayakkabi dunyasi",
            "sneaks up",
            "new balance",
            "mac cosmetics",
            "yves rocher",
            "the body shop",
            "eve shop",
            "cilt bakim",
            "sac bakim",
            "kuru temizleme",
        ),
    ),
    CategoryRule(
        name="Eğitim & Kitap",
        tx_type="expense",
        color="#14B8A6",
        priority=10,
        aliases=("egitim", "kitap", "egitim kitap", "okul", "kurs", "kirtasiye"),
        exact_words=(
            "osym",
            "edx",
        ),
        stem_words=(
            "idefix",
            "kitapyurdu",
            "bkmkitap",
            "kitapsepeti",
            "kirtasiye",
            "kitap",
            "kitabevi",
            "udemy",
            "coursera",
            "skillshare",
            "duolingo",
            "cambly",
            "preply",
            "dershane",
            "okul",
            "universite",
            "egitim",
            "sinav",
            "akademi",
            "education",
        ),
        phrases=(
            "d r",
            "dr com",
            "dr kitap",
            "bkm kitap",
            "remzi kitabevi",
            "nezih kitap",
            "nezih kirtasiye",
            "dil kursu",
            "ingilizce kursu",
            "okul taksit",
            "okul harc",
            "ogrenim ucreti",
        ),
    ),
    CategoryRule(
        name="Eğlence & Hobi",
        tx_type="expense",
        color="#84CC16",
        priority=10,
        aliases=("eglence", "hobi", "eglence hobi", "abonelik", "abonelikler", "dijital", "tatil", "spor"),
        exact_words=(
            "psn",
            "tod",
            "gain",
            "mubi",
            "bein",
            "lego",
            "xbox",
            "otel",
            "hotel",
        ),
        stem_words=(
            "netflix",
            "spotify",
            "youtube",
            "icloud",
            "disney",
            "blutv",
            "exxen",
            "storytel",
            "audible",
            "chatgpt",
            "openai",
            "claude",
            "anthropic",
            "midjourney",
            "github",
            "notion",
            "canva",
            "adobe",
            "steam",
            "playstation",
            "nintendo",
            "valorant",
            "blizzard",
            "twitch",
            "cineverse",
            "cinemaximum",
            "sinema",
            "tiyatro",
            "konser",
            "biletix",
            "passo",
            "bubilet",
            "biletinial",
            "macfit",
            "pilates",
            "yoga",
            "bowling",
            "airbnb",
            "etstur",
            "tatilsepeti",
            "tatilbudur",
            "hobi",
            "oyuncak",
            "ciceksepeti",
        ),
        phrases=(
            "youtube premium",
            "apple com",
            "apple music",
            "google play",
            "google one",
            "amazon prime",
            "prime video",
            "microsoft 365",
            "epic games",
            "riot games",
            "paribu cineverse",
            "spor salonu",
            "fitness club",
            "booking com",
            "jolly tur",
            "toyzz shop",
            "cicek sepeti",
        ),
    ),
    CategoryRule(
        name="Alışveriş & Teknoloji",
        tx_type="expense",
        color="#8B5CF6",
        priority=6,
        aliases=("alisveris", "teknoloji", "alisveris teknoloji", "elektronik", "e ticaret"),
        exact_words=(
            "n11",
            "temu",
            "troy",
        ),
        stem_words=(
            "trendyol",
            "hepsiburada",
            "amazon",
            "pazarama",
            "pttavm",
            "sahibinden",
            "dolap",
            "gardrops",
            "aliexpress",
            "shein",
            "mediamarkt",
            "teknosa",
            "itopya",
            "incehesap",
            "sinerji",
            "gurgencler",
            "samsung",
            "xiaomi",
            "huawei",
            "elektronik",
            "bilgisayar",
        ),
        phrases=(
            "media markt",
            "vatan bilgisayar",
            "gaming gen",
            "apple store",
            "mi store",
            "telefon aksesuar",
        ),
    ),
    CategoryRule(
        name="Finans & Vergi",
        tx_type="expense",
        color="#6366F1",
        priority=5,
        aliases=("finans", "vergi", "finans vergi", "banka", "kredi", "sigorta", "komisyon"),
        exact_words=(
            "atm",
            "bsmv",
            "kkdf",
            "gib",
            "mtv",
            "sgk",
            "bes",
        ),
        stem_words=(
            "komisyon",
            "vergi",
            "bagkur",
            "noter",
            "sigorta",
            "kredi",
            "taksit",
        ),
        phrases=(
            "kredi karti",
            "kart odeme",
            "kredi taksit",
            "hesap isletim",
            "eft ucreti",
            "havale ucreti",
            "fast ucreti",
            "nakit cekim",
            "para cekme",
            "bireysel emeklilik",
            "gelir idaresi",
        ),
    ),
    CategoryRule(
        name="Transfer & Havale",
        tx_type="expense",
        color="#64748B",
        priority=2,
        aliases=("transfer", "havale", "transfer havale", "eft", "fast"),
        exact_words=(
            "eft",
            "fast",
            "virman",
        ),
        stem_words=(
            "havale",
            "transfer",
        ),
        phrases=(
            "giden eft",
            "giden fast",
            "giden havale",
            "para transferi",
            "hesaba transfer",
        ),
    ),
    # ============================
    # GELİR KATEGORİLERİ
    # ============================
    CategoryRule(
        name="Maaş",
        tx_type="income",
        color="#10B981",
        priority=10,
        aliases=("maas", "ucret", "salary", "payroll"),
        exact_words=(
            "prim",
        ),
        stem_words=(
            "maas",
            "bordro",
            "ikramiye",
            "avans",
            "hakedis",
            "multinet",
            "sodexo",
            "pluxee",
            "setcard",
            "salary",
            "payroll",
            "wage",
            "bonus",
        ),
        phrases=(
            "maas odeme",
            "maas yatir",
            "personel odeme",
            "personel ucret",
            "ucret odeme",
            "yemek karti",
            "yol yardimi",
            "yan hak",
        ),
    ),
    CategoryRule(
        name="Serbest Çalışma",
        tx_type="income",
        color="#0EA5E9",
        priority=10,
        aliases=("serbest calisma", "serbest", "freelance", "ek gelir", "danismanlik"),
        stem_words=(
            "freelance",
            "serbest",
            "danismanlik",
            "telif",
            "upwork",
            "fiverr",
            "toptal",
            "bionluk",
            "consulting",
            "invoice",
        ),
        phrases=(
            "proje odeme",
            "proje bedeli",
            "fatura bedeli",
            "fatura tahsilat",
            "hizmet bedeli",
            "musteri odeme",
            "client payment",
            "ek is",
        ),
    ),
    CategoryRule(
        name="Yatırım & Faiz",
        tx_type="income",
        color="#F59E0B",
        priority=10,
        aliases=("yatirim", "faiz", "yatirim faiz", "temettu", "borsa", "kripto"),
        exact_words=(
            "fon",
            "bist",
            "repo",
        ),
        stem_words=(
            "faiz",
            "mevduat",
            "vadeli",
            "temettu",
            "hisse",
            "borsa",
            "yatirim",
            "tefas",
            "altin",
            "doviz",
            "kripto",
            "binance",
            "btcturk",
            "paribu",
            "midas",
            "dividend",
            "interest",
            "staking",
        ),
        phrases=(
            "kar payi",
            "kur farki",
            "fon satim",
            "hisse satis",
            "faiz getirisi",
            "mevduat faiz",
        ),
    ),
    CategoryRule(
        name="Kira Geliri",
        tx_type="income",
        color="#14B8A6",
        priority=10,
        aliases=("kira geliri", "kira", "rental"),
        stem_words=(
            "kira",
            "kiraci",
            "rental",
        ),
        phrases=(
            "kira bedeli",
            "kira geliri",
            "kira odeme",
            "ev kirasi",
            "isyeri kirasi",
            "rent income",
        ),
    ),
    CategoryRule(
        name="İade & Geri Ödeme",
        tx_type="income",
        color="#06B6D4",
        priority=9,
        aliases=("iade", "geri odeme", "iade geri odeme", "refund", "cashback"),
        stem_words=(
            "iade",
            "iptal",
            "cashback",
            "worldpuan",
            "maxipuan",
            "parapuan",
            "refund",
            "reimbursement",
            "chargeback",
        ),
        phrases=(
            "geri odeme",
            "chip para",
            "bonus puan",
            "vergi iade",
            "pos iade",
            "kart iade",
        ),
    ),
    CategoryRule(
        name="Gelen Transfer",
        tx_type="income",
        color="#8B5CF6",
        priority=2,
        aliases=("gelen transfer", "transfer", "havale", "eft", "fast", "burs", "harclik"),
        exact_words=(
            "eft",
            "fast",
            "burs",
        ),
        stem_words=(
            "havale",
            "harclik",
            "transfer",
        ),
        phrases=(
            "gelen eft",
            "gelen fast",
            "gelen havale",
            "para yatirma",
            "atm yatirma",
            "nakit yatirma",
        ),
    ),
)

_RULES_BY_TYPE: dict[str, tuple[CategoryRule, ...]] = {
    "expense": tuple(r for r in CATEGORY_RULES if r.tx_type == "expense"),
    "income": tuple(r for r in CATEGORY_RULES if r.tx_type == "income"),
}


def _score_rule(rule: CategoryRule, norm_text: str, tokens: set[str]) -> int:
    best = 0

    for phrase in rule.phrases:
        last_word = phrase.rsplit(" ", 1)[-1]
        if len(last_word) >= 4:
            pattern = rf"(?:^|\s){re.escape(phrase)}"
        else:
            pattern = rf"(?:^|\s){re.escape(phrase)}(?:\d+|\s|$)"
        if re.search(pattern, norm_text):
            word_count = len(phrase.split())
            score = rule.priority * 100 + word_count * 45 + len(phrase)
            if score > best:
                best = score

    for stem in rule.stem_words:
        if any(tok.startswith(stem) for tok in tokens):
            score = rule.priority * 100 + 35 + len(stem)
            if score > best:
                best = score

    for word in rule.exact_words:
        if word in tokens or re.search(rf"(?:^|\s){re.escape(word)}\d+(?:\s|$)", norm_text):
            score = rule.priority * 100 + 30 + len(word)
            if score > best:
                best = score

    return best


def match_builtin_rule(description: str, tx_type: str, extra_hint: str = "") -> CategoryRule | None:
    """Açıklama ve ek ipucundan en uygun yerleşik kategori kuralını döndürür."""
    combined = f"{description or ''} {extra_hint or ''}".strip()
    norm_text = normalize_text(combined)
    if not norm_text:
        return None
    tokens = set(norm_text.split())

    rules = _RULES_BY_TYPE.get(tx_type, ())
    best_rule: CategoryRule | None = None
    best_score = 0

    for rule in rules:
        score = _score_rule(rule, norm_text, tokens)
        if score > best_score:
            best_score = score
            best_rule = rule

    return best_rule


def suggest_category(
    description: str,
    tx_type: str,
    existing_categories: list[dict[str, Any]],
    learned_by_desc: dict[tuple[str, str], dict[str, Any]] | None = None,
    extra_hint: str = "",
) -> dict[str, Any]:
    """Bir işlem için en uygun kategoriyi belirler.

    Dönen sözlük:
      - ``existing``: Mevcut bir kullanıcı kategorisi eşleştiyse o kategori dict'i, yoksa ``None``
      - ``name``: Kullanılacak kategori adı
      - ``color``: Yeni kategori oluşturulacaksa önerilen renk
      - ``matched``: Otomatik kural/öğrenme ile eşleşip eşleşmediği (``False`` ise "Diğer ..." yedeğidir)
    """
    norm_desc = normalize_text(description)
    same_type_cats = [c for c in existing_categories if c.get("type") == tx_type]

    # 1) Kullanıcının geçmişte aynı açıklamaya atadığı kategoriden öğren
    if learned_by_desc and norm_desc:
        learned = learned_by_desc.get((tx_type, norm_desc))
        if learned:
            return {
                "existing": learned,
                "name": learned["name"],
                "color": learned.get("color") or ("#10B981" if tx_type == "income" else "#64748B"),
                "matched": True,
            }

    # 2) Yerleşik finansal kurallarla en iyi eşleşmeyi bul
    rule = match_builtin_rule(description, tx_type, extra_hint=extra_hint)
    if rule is not None:
        # Mevcut kullanıcı kategorileri arasında tam ad veya takma ad eşleşmesi ara
        target_norms = {normalize_text(rule.name)} | {normalize_text(a) for a in rule.aliases}
        for cat in same_type_cats:
            cat_norm = normalize_text(cat.get("name"))
            if cat_norm in target_norms and not is_generic_category(cat_norm):
                return {
                    "existing": cat,
                    "name": cat["name"],
                    "color": cat.get("color") or rule.color,
                    "matched": True,
                }
        return {
            "existing": None,
            "name": rule.name,
            "color": rule.color,
            "matched": True,
        }

    # 3) Kullanıcının kendi oluşturduğu özel kategori adlarıyla doğrudan eşleşme (ör. "Evcil Hayvan")
    if norm_desc:
        desc_tokens = set(norm_desc.split())
        best_custom: dict[str, Any] | None = None
        best_custom_len = 0
        for cat in same_type_cats:
            cat_norm = normalize_text(cat.get("name"))
            if not cat_norm or is_generic_category(cat_norm):
                continue
            # Çok kısa veya tek harfli adları atla
            if len(cat_norm) < 4:
                continue
            if re.search(rf"(?:^|\s){re.escape(cat_norm)}(?:\s|$)", norm_desc):
                if len(cat_norm) > best_custom_len:
                    best_custom_len = len(cat_norm)
                    best_custom = cat
            else:
                # Kategori adındaki ayırt edici kelimelerden biri açıklamanın başında/içinde geçiyorsa
                cat_words = [w for w in cat_norm.split() if len(w) >= 4 and not is_generic_category(w)]
                for w in cat_words:
                    if any(tok.startswith(w) for tok in desc_tokens) and len(w) > best_custom_len:
                        best_custom_len = len(w)
                        best_custom = cat
        if best_custom is not None:
            return {
                "existing": best_custom,
                "name": best_custom["name"],
                "color": best_custom.get("color") or ("#10B981" if tx_type == "income" else "#64748B"),
                "matched": True,
            }

    # 4) Yedek: Diğer Gelir / Diğer Gider
    fallback_name = "Diğer Gelir" if tx_type == "income" else "Diğer Gider"
    fallback_color = "#10B981" if tx_type == "income" else "#64748B"
    fallback_norm = normalize_text(fallback_name)
    existing_fallback = next(
        (c for c in same_type_cats if normalize_text(c.get("name")) == fallback_norm),
        None,
    )
    return {
        "existing": existing_fallback,
        "name": existing_fallback["name"] if existing_fallback else fallback_name,
        "color": (existing_fallback.get("color") if existing_fallback else None) or fallback_color,
        "matched": False,
    }
