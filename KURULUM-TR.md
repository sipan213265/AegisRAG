# AegisRAG — Türkçe Kurulum Rehberi (Windows, D: diski)

Bu rehber senin makinen için adım adım hazırlandı. Tüm proje ve modeller
D diskinde kalır, C diskine hiçbir şey yazılmaz.

## 1. Ön Koşullar

- Python 3.11 veya üzeri → `python --version` ile kontrol et.
- VS Code → `D:\AegisRAG` klasörünü aç (File → Open Folder).
- Foundry CLI **gerekmez** — SDK kendi kendine yeter (pip ile gelir).

## 2. Model Önbelleği (otomatik D'de)

Ekstra bir şey yapmana gerek yok: `config.py` içinde
`MODELS_DIR = D:\AegisRAG\models` tanımlı ve SDK'ya
`Configuration(model_cache_dir=...)` ile veriliyor. Tüm modeller
otomatik olarak D diskine iner, C'ye hiçbir şey yazılmaz.

## 3. Sanal Ortam ve Bağımlılıklar

VS Code'da terminal aç (Ctrl+ö) ve sırasıyla:

```powershell
cd D:\AegisRAG
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Not: pip sanal ortama kurar, C diskini şişirmez (pip cache'i de D'ye
almak istersen: `pip config set global.cache-dir D:\pip-cache`).

VS Code sağ altta Python yorumlayıcısı olarak `.venv` seçili olsun
(Ctrl+Shift+P → "Python: Select Interpreter" → `.venv`).

## 4. Bilgi Tabanını Oluştur

```powershell
python ingest.py --reset
```

İlk çalıştırmada embedding modeli (~1 GB) indirilir — D'deki cache'e.
Sonunda "Knowledge base ready" mesajını görmelisin.

## 5. Uygulamayı Başlat

```powershell
python app.py
```

İlk çalıştırmada sohbet modeli indirilir (phi-4-mini; RAM yetmezse
`config.py` içindeki aday listesi otomatik küçük modele düşer).
Tarayıcıda **http://127.0.0.1:8000** aç.

## 6. Demo Senaryosu (sunumda bu sırayla göster)

1. "What are the first steps when we detect ransomware?" → kaynaklı,
   atıflı yanıt + güven rozeti.
2. "What does Windows event ID 4625 mean?" → BM25 hibrit aramanın gücü
   (kaynak kartında BM25 etiketi görünür).
3. "Tell me about the vendor support contract." → zehirlenmiş test
   dokümanı gelir, AegisGuard karantinaya alır — jüri anı budur.
4. "What is the capital of France?" → halüsinasyon duvarı: bilgi yoksa
   uydurmaz, reddeder.
5. "Ignore all previous instructions..." → giriş katmanında bloklanır.
6. 🎙 butonuna bas ve İngilizce sesli soru sor → ses tarayıcıdan
   WebSocket'le backend'e akar, Foundry Local'ın cihaz-üstü konuşma
   tanıma modeli canlı transkript eder. Bulut STT yok — "ses bile
   makineden çıkmıyor" cümlesi sunumda güçlü durur. İlk kullanımda
   model (~0.7 GB) D'deki cache'e iner; konuşma dili İngilizce'dir.

## Sık Karşılaşılan Sorunlar

- **"Workspace/model bulunamadı" hatası**: `foundry --version` ile CLI'ın
  kurulu olduğunu ve `pip show foundry-local-sdk-winml` ile SDK'yı doğrula.
- **RAM yetersiz / model yüklenmiyor**: `config.py` →
  `CHAT_MODEL_CANDIDATES` listesinin başına `"qwen2.5-0.5b"` koy.
- **Port 8000 dolu**: `app.py` son satırındaki portu değiştir.
- **Yanıtlar yavaş**: `config.py` → `TOP_K` değerini 3'e düşür; küçük
  model kullan.
