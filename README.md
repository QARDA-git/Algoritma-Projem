# BütçeTakip

Yerel olarak çalışan, hafif bir kişisel finans ve bütçe takip uygulaması. Python standart kütüphanesiyle çalışan yerel HTTP API + vanilla HTML/CSS/JS arayüzü kullanır; `pywebview` kuruluysa masaüstü uygulaması olarak, kurulu değilse varsayılan web tarayıcısında açılır.

## Özellikler

- **Aylık Özet & İşlemler:** Net bakiye, toplam gelir/gider kartları, harcama dağılım grafiği, arama, sıralama ve kategori bazlı filtreleme.
- **Bütçe Limitleri & Kategoriler:** Genel aylık gider limiti ve kategori bazlı bütçeler (%80 dikkat, %100+ aşım uyarıları).
- **Otomatik Kategorizasyon:** İşlem açıklamalarına göre akıllı kategori önerisi ve toplu kategorize etme.
- **Yıllık Rapor:** Yıl boyunca gelir, gider ve nakit akışı özeti.
- **Hedefler & Sabit İşlemler:** Tasarruf hedefleri takibi ve tekrarlayan gelir/giderleri tek tıkla seçili aya uygulama.
- **Çoklu Para Birimi:** `TRY`, `USD`, `EUR`, `GBP` desteği ve kayıpsız kur dönüşümü.
- **Canlı Piyasa Widget'ı:** Döviz kurları, altın/gümüş, kripto paralar ve BIST endeks/hisse takibi + canlı sembol arama.
- **Yedekleme & Aktarım:** JSON yedekleme/geri yükleme ve CSV içe/dışa aktarma.
- **Kişiselleştirme:** Hazır koyu/açık temalar, özel renk seçimi ve yazı tipi ayarları.

## Gereksinimler

- **Python 3.10+**
- *(İsteğe bağlı — masaüstü penceresi için)* `pywebview>=5.0`

> `pywebview` kurulu olmasa bile uygulama otomatik olarak varsayılan tarayıcınızda çalışır.

## Kurulum ve Çalıştırma

1. Bağımlılıkları yükleyin (masaüstü penceresi için):

```bash
pip install -r requirements.txt
```

2. Uygulamayı başlatın:

- **Windows (Masaüstü penceresi):** `baslat.bat` dosyasına çift tıklayın veya:
  ```bash
  py -3 launcher.py
  ```
- **Windows (Tarayıcıda):** `tarayicida_baslat.bat` dosyasına çift tıklayın veya:
  ```bash
  py -3 launcher.py --web
  ```
- **Diğer seçenekler:**
  ```bash
  python launcher.py --web --port 8765
  python launcher.py --web --no-browser
  ```

## Proje Yapısı

```text
.
├── assets/                 # Uygulama ikonları ve logo katmanları
├── backend/
│   ├── categorizer.py      # İşlem açıklamasına göre otomatik kategorizasyon
│   ├── config.py           # Sabitler, tema/yazı tipi ön ayarları ve varsayılan şema
│   ├── markets.py          # Döviz, altın, kripto ve BIST piyasa verileri servisi
│   ├── server.py           # Yerel HTTP REST API ve statik dosya sunucusu
│   └── storage.py          # JSON veri kalıcılığı, kur dönüşümü ve CSV/JSON aktarım
├── frontend/
│   ├── css/app.css         # Arayüz stilleri ve tema değişkenleri
│   ├── js/                 # API istemcisi, grafikler, piyasa widget'ı ve uygulama mantığı
│   └── index.html          # Tek sayfa arayüz iskeleti
├── baslat.bat              # Windows masaüstü başlatıcısı
├── tarayicida_baslat.bat   # Windows tarayıcı başlatıcısı
├── launcher.py             # Masaüstü (pywebview) / tarayıcı başlatıcısı
└── requirements.txt        # Python bağımlılıkları
```

## Veri Saklama

Uygulama tüm kişisel kayıtları kök dizinde yerel olarak oluşturduğu `butce_verileri.json` dosyasında saklar. Bu dosya ilk çalıştırmada otomatik oluşturulur ve gizlilik amacıyla `.gitignore` içinde yer alır.
