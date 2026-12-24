# Mimari ve veri modeli

## Katmanlar

```mermaid
flowchart LR
  T[Tarayıcı] --> W[web: sayfalar ve API]
  W --> S[services: Planner]
  S --> D[domain: saf iş kuralları]
  S --> M[(SQLite / SQLAlchemy)]
  P[Prometheus] -->|/metrics| W
```

- **domain** iş kurallarını içerir; HTTP ve veritabanı bilmez, bu yüzden tek başına test edilir.
- **services** kuralları veriyle birleştirir.
- **web** giriş, CSRF ve sunumla ilgilenir.

## İçerik durumları

```mermaid
stateDiagram-v2
  [*] --> fikir
  fikir --> taslak
  taslak --> onayda: metin var
  onayda --> planlandi: metin, medya ve saat uygun
  onayda --> taslak
  planlandi --> yayinlandi: bağlantı girildi
  planlandi --> taslak
  fikir --> iptal
  taslak --> iptal
  onayda --> iptal
  planlandi --> iptal
  iptal --> taslak
```

## Veri modeli

```mermaid
erDiagram
  CONTENTS ||--o{ STATUS_CHANGES : gecmis
  CONTENTS { int id string title string platform text text string media_url datetime publish_at string status string published_url datetime created_at }
  STATUS_CHANGES { int id int content_id datetime at string old string new }
```

Saatler Türkiye saatidir. Takvim dosyasına UTC olarak yazılır.

## Yayın saati kuralı

Aynı platformda planlanmış iki yayın arasında en az 60 dakika olmalıdır. İstenen saat doluysa 15 dakikalık adımlarla ilerlenir ve kurala uyan ilk saat önerilir.

| Platform | Metin sınırı | Medya |
|---|---|---|
| Instagram | 2200 | zorunlu |
| YouTube (açıklama) | 5000 | zorunlu |
| TikTok | 4000 | zorunlu |
| X | 280 | isteğe bağlı |
| LinkedIn | 3000 | isteğe bağlı |

Sınırlar `app/domain/platforms.py` dosyasındadır.

## Güvenlik

Tek editör parolası (ortam değişkeni), sabit süreli karşılaştırma, dakikada beş hatalı giriş sınırı, imzalı oturum çerezi (SameSite=Lax, üretimde Secure), CSRF anahtarı, CSP, Jinja2 otomatik kaçış, CSV formül koruması. Konteyner root olmayan kullanıcıyla çalışır.

## Karar kayıtları

| Karar | Neden | Bedeli |
|---|---|---|
| Python ve FastAPI | Konu listesi Node.js öneriyor, ders yönergesi Python'a da izin veriyor | Listedeki önerilen araçtan farklı |
| SQLite | Kurulumsuz, bu kapsam için yeterli | Tek kopya çalışır |
| Kullanıcı yönetimi yok, tek parola | Yönerge bunu istemiyor | Kimin değiştirdiği kaydedilmez |
| Elle “yayınlandı” işaretleme | Platform API'leri hesap ve onay ister | Otomatik gönderim yok |
