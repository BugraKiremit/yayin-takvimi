# Yayın Takvimi

[![CI](https://github.com/BugraKiremit/yayin-takvimi/actions/workflows/ci.yml/badge.svg)](https://github.com/BugraKiremit/yayin-takvimi/actions/workflows/ci.yml)

Sosyal medya içeriklerinin yayın planını yöneten uygulama.

YZM6443 Modern Yazılım Mühendisliği: Bulut ve DevOps dönem projesi, atanan konu: **19. Dijital İçerik Yayın Takvimi** · Buğra Kiremit (2304040295)

## Çözdüğü sorun

Birden çok platforma içerik hazırlayan küçük ekipler planı mesajlarda ve tablolarda tutar. Aynı saate iki gönderi konur, metin platformun sınırını aşar, yayın saati fark edilmeden geçer. Yayın Takvimi içerikleri tek takvimde toplar ve bu hataları yayından önce gösterir.

Uygulama gönderileri platformlara kendisi yüklemez. Editör yayınladığı gönderinin bağlantısını girer.

## Temel fonksiyonlar

| No | Fonksiyon | Ne yapar |
|---|---|---|
| F1 | İçerik ekleme | Başlık, platform, metin ve medya bağlantısıyla içerik ekler, düzenler, siler |
| F2 | Yayın tarihi | Çakışan ya da geçmiş saati engeller, ilk uygun saati önerir |
| F3 | Durum takibi | Fikir, taslak, onayda, planlandı, yayınlandı, iptal; her geçiş kayda geçer |
| F4 | Takvim | Ay görünümü, platform filtresi, geciken içerik uyarısı, .ics dosyası |
| F5 | Liste ve rapor | Arama, filtre, durum sayıları, CSV |

## Fonksiyonel gereksinimler

- **FR-01** Editör içerik ekler, düzenler; fikir, taslak ve iptal durumundakileri siler.
- **FR-02** Metin platformun karakter sınırını aşarsa ya da medya eksikse içerik planlanamaz.
- **FR-03** Aynı platformda iki yayın arasında en az 60 dakika bulunur. Çakışmada ilk uygun saat önerilir.
- **FR-04** Durumlar yalnızca izin verilen sırayla değişir ve tarihçesi görünür.
- **FR-05** Saati geçen, yayınlanmamış içerik “gecikti” diye işaretlenir.
- **FR-06** Ziyaretçi takvimi okur. Değişiklik için editör girişi gerekir.

## Çalıştırma

Python 3.12 veya üstü gerekir.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:create_app --factory --reload
```

Adres: http://127.0.0.1:8000 · API dokümanı: http://127.0.0.1:8000/docs

Docker ile (uygulama 8000, Prometheus 9090): `docker compose up --build`

Yerelde editör parolası `yayin-demo`. Canlı ortamda `EDITOR_PASSWORD` değişkeninden gelir. İlk açılışta kurmaca demo verisi yüklenir.

## Test ve kalite

```bash
ruff format --check . && ruff check .
pytest --cov
pip-audit -r requirements.txt
```

CI her push ve pull request'te bu adımları çalıştırır, Docker imajını derler ve konteyneri dener. main dalında imaj GHCR'ye gider, Render yeni sürümü yayına alır.

## Belgeler

- [Mimari ve veri modeli](docs/architecture.md)
- [Kanban kartları](kanban/tasks.csv)

## Hazırlanışı

Kod, testler ve dokümanlar yapay zekâ aracı Claude'un yardımıyla hazırlandı. Docker, CI ve izleme yapılandırması aynı öğrencinin [perde](https://github.com/BugraKiremit/perde) deposundan uyarlandı.
