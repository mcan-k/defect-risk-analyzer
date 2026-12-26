# Defect Risk Analyzer — v2 yol haritası

**Hedef:** GitHub'dan indirilip 5 dakikada çalışan, bakımlı, güvenilir bir QA aracı.
**Dağıtım:** `pipx install` + `dra` komutu (ana) · Docker (ikincil) · Streamlit Cloud mock demo (vitrin)
**Marketplace hedefi yok.**

Faz sırasını, sahipleri ve süreci belirleyen kullanıcı kararları tek yerde,
tarihleriyle: [Kararlar](DECISIONS.md).

---

## Mimari kurallar

Bu üç kural v2 boyunca ihlal edilmez:

1. **Bağımlılık tek yöne akar.** `ui/`, `server/`, `ci/` → `services/` → `core/` + `adapters/`.
   `core/` içindeki hiçbir dosya streamlit, fastapi, chromadb veya requests import etmez.
2. **Risk skoru Python'da hesaplanır, LLM yorumlar.** Bu projenin özü; değişmez.
3. **Kullanıcıya görünen metin sadece `ui/` katmanında üretilir.** İş mantığı yapısal veri döner:
   `{"code": "stale_module", "params": {"module": "Payment", "days": 21}}`

### Hedef dizin yapısı

```
src/defect_risk_analyzer/
├── __init__.py          # tek __version__ kaynağı
├── cli.py               # dra komutu
├── config.py            # Settings sınıfı, import yan etkisi yok
├── core/                # saf: dict al, dict ver — I/O yok
│   ├── scoring.py
│   ├── anonymizer.py
│   ├── component_classifier.py
│   ├── blind_spot_detector.py
│   └── pattern_detector.py
├── adapters/            # ağ, disk, veritabanı
│   ├── jira_client.py
│   ├── llm_provider.py
│   ├── vector_store.py
│   ├── results_repository.py
│   └── secrets.py       # keyring sarmalayıcı
├── services/
│   └── analysis_service.py
├── ui/
│   ├── app.py
│   ├── pages/           # 4 sayfa
│   └── locales/{tr,en}.json
├── server/              # opsiyonel FastAPI: webhook + dış entegrasyon
└── ci/
tests/
pyproject.toml
```

---

## Fazlar

### Faz 0 — Dürüstlük yaması (1 saat)
Repo şu an public ve yanlış bilgi veriyor. Kod taşımadan:

*6E taraması (2026-11-10):* Faz 0'ın beş maddesi de `2c5c86c`'de
(2026-08-11, "paket yapisina gecis ve dokumantasyon duzeltmeleri") yapılmış;
kutular işaretlenmemişti. Her kutunun kanıtı yanında. README o tarihten sonra
Faz 5'te yeniden yazıldı; aşağıdaki sayılar o günün README'sine aittir.

- [x] `ci_analyzer.py`'daki `Kartall01` GitHub linkini `mcan-k` ile değiştir —
      `2c5c86c`: `Kartall01` ebeveynde 1, sonrasında 0
- [x] README'deki `scripts/*.bat` referanslarını `BASLAT.bat` / `DURDUR.bat` ile hizala —
      `2c5c86c`: README'deki `scripts\` / `scripts/` 3 → 0
- [x] README: 5 sayfa → 7, 9 endpoint → 13, risk formülüne `volume_factor` ekle —
      `2c5c86c`: "7-Page Dashboard", `volume_factor` formülü ve tablosu; uç
      sayısı 13 değil 14 yazıldı (commit mesajı: "14 endpoint")
- [x] README proje yapısına eksik 3 modülü ekle, tamamlanmış roadmap maddelerini işaretle —
      `2c5c86c`: `pattern_detector`, `blind_spot_detector`, `component_classifier`
      eklendi; README'nin yol haritasında üç madde `[x]` oldu
- [x] `api.py`'daki `except (LLMError, Exception)` ifadesini düzelt —
      `2c5c86c`: ifade ebeveynde 1, sonrasında 0

### Faz 1 — Paket iskeleti (yarım gün)
Import satırları burada bir kez değişsin, sonraki fazlarda tekrar dokunulmasın.

*6E taraması (2026-11-10):* Faz 1 de `2c5c86c`'de (2026-08-11) yapılmış;
iki kutu açık kalıyor, gerekçeleri yanlarında.

- [x] Tüm modülleri `src/defect_risk_analyzer/` altına taşı, `__init__.py` ekle —
      `2c5c86c`: 14 modül taşındı, `src/defect_risk_analyzer/__init__.py` eklendi
- [x] Tek `__version__` kaynağı; `api.py` ve CLI oradan okusun
      *(6E taraması, 2026-11-10: açık. Tek kaynak var — `__init__.py:10`;
      `api.py` onu okuyor, `pyproject.toml:35` `attr` ile okuyor. Ama
      `cli.py` hiçbir sürüm göstermiyor, yani "CLI oradan okusun" yarısının
      kanıtı yok. ~~Kapatılması ya da `dra --version` olarak sahiplenmesi
      kullanıcı kararı bekliyor.~~ *Karar (kullanıcı, 2026-11-10):*
      `dra --version` **Faz 7**'de eklenir; kutu o zaman kapanır. *2026-12-25:*
      eklendi, `__version__`'ı okuyor (`5e9f4d4`).)*
- [x] `pyproject.toml` (PEP 621): `requires-python = ">=3.11"`, bağımlılıklar requirements.txt'ten —
      `2c5c86c`: `requires-python = ">=3.11"`, `dependencies = { file = ["requirements.txt"] }`
- [x] `[project.scripts]` ile `dra` konsol giriş noktası —
      `2c5c86c`: `dra = "defect_risk_analyzer.cli:main"`
- [x] `requirements-dev.txt`: pytest, pytest-cov, ruff, pip-audit — *pip-audit
      6D-4d-2'de eklendi (`pip-audit==2.10.1`). Kutu işaretlenmedi: bu Faz 1
      listesinin yapılmış öteki maddeleri de işaretsiz, tek başına işaretlemek
      listeyi tutarsız bırakırdı.* Kanıt (6E taraması, 2026-11-10): pytest,
      pytest-cov ve ruff `2c5c86c`'de; pip-audit #48'de (`8b21c79`,
      2026-10-07).
- [x] `BASLAT.bat` ve Dockerfile'ın hâlâ çalıştığını doğrula
      *(6E taraması, 2026-11-10: açık. Dockerfile yarısının kanıtı var —
      `a0d7109` ve `66b270e` (Faz 2, 2026-08-12): `docker build` tam çalıştı,
      container'da dashboard yolu ve API uçları ölçüldü. `BASLAT.bat`'ın
      gerçekten çalıştırıldığına dair kanıt bulunamadı;
      `tests/test_installer_script.py` dosyayı yalnız okuyor. Sahibi **Faz 7**
      (kurulum; temiz makinede "5 dakikada çalıştır" denemesi).)*
      *2026-12-25 (Faz 7a):* `BASLAT.bat` baştan sona çalıştırıldı (KD, "Faz 7a:
      kurulum ve açılış ölçümü"). Kutu açık kaldı: aynı PR Dockerfile'ın
      kurulum satırlarını değiştirdi ve Docker motoru kapalı olduğu için imaj
      yeniden kurulmadı. 4. PR'da kuruldu ve konteynerde denendi, aynı gün.

### Faz 2 — Servis katmanı (1-2 gün)
Projenin en kritik adımı. `ui/` ile `server/` arasındaki HTTP bağımlılığı burada ölür.

*6E taraması (2026-11-10):* Faz 2'nin beş maddesi de Faz 2 merge'ünde
(`2a52585`, 2026-08-12) yapılmış; kanıt her kutunun yanında.

- [x] `risk_analyzer.py`'ı böl: `vector_store` / `scoring` / `results_repository` / `analysis_service` —
      `083576e` (`core/scoring`) ve `a5c3cfe` (servis katmanı, `risk_analyzer.py` silindi)
- [x] `dashboard.py`'daki `api_request()` çağrılarını doğrudan servis çağrısına çevir
      (Faz 5B notu: **ölçülmedi**, muhtemelen bayat — `README.md` dashboard'un
      servisi doğrudan çağırdığını söylüyor ve `api_request` kaynakta yok.
      Kapatmadan önce ayrı bir ölçüm gerekiyor.) **Ölçüldü (6E taraması,
      2026-11-10):** `b541046` ("dashboard'daki HTTP katmanini kaldir");
      bugün `src/` altında `api_request(` yalnız `ui/service.py`'nin bir
      docstring'inde geçiyor ve `ui/` altında `requests`/`httpx`/`urllib`
      import eden dosya 0.
- [x] `config.py`'ın import anındaki yan etkisini kaldır (testler `.env`'i bozmasın) —
      `824de72`
- [x] LLM provider'ı `analysis_service` constructor'ından enjekte et —
      `a5c3cfe`: `AnalysisService(..., llm: LLMProvider | None = None)`
- [x] `docker-compose.yml`'ı tek servise indir; `API_URL` / paylaşılan `API_KEY` sorunu ortadan kalkar —
      `7d614cd`: varsayılan `docker-compose up` yalnız `dashboard`'u başlatıyor;
      `api` servisi `profiles: ["webhook"]` altında

### Faz 3 — Testler (tamamlandı)
Kapsam bu bölümün ilk halinden dardı. Yapılanlar, yapılmayanlar ve nedenleri
aşağıda; ayrıntı `docs/KNOWN-DEBT.md`'de.

Yapıldı:
- [x] `pyproject.toml`'a pytest yapılandırması (`testpaths`, `pythonpath = ["src"]`)
- [x] `tests/test_scoring_regression.py` — silinmiş `risk_analyzer.py`'nin
      çıktısına karşı regresyon; snapshot'lar `tests/data/` altında commit'li
      (`aff55c6`, mode A). Faz 2'nin davranış-koruyan olduğunun tek kanıtı.
- [x] `tests/test_scoring_units.py` — `calculate_risk_score` /
      `calculate_module_stats` (ROADMAP'teki `test_scoring.py` bu ikiye bölündü:
      biri snapshot'a, diğeri elle türetilmiş değerlere dayanıyor)
- [x] `tests/test_llm_provider.py` — 429 → `RateLimitError`, diğer hatalar →
      `LLMError`; iki tipin birbirinin alt sınıfı **olmadığı** da sabitlendi
- [x] `tests/test_analysis_service_breaker.py` — `analyze_bulk` devre kesicisi.
      Asıl sıralama tehlikesi `llm_provider.py`'de değil burada:
      `except RateLimitError` sondaki `except Exception`'ın altına taşınırsa
      kesici sessizce hiç tetiklenmez.
- [x] `tests/test_config_init.py` — `init()` çağrılmadığında sessizce
      default'lara düşen davranışı **belgeliyor** (düzeltme Faz 6)
- [x] `tests/test_core_boundary.py` — `baseline/check_core_boundary.py` buraya
      taşındı; **alt süreçte** koşuyor (aynı süreçte `sys.modules` önbelleği
      yüzünden boşuna geçerdi) ve CI'da koşuyor
- [x] `tests/test_dashboard_pages.py` — `baseline/walk_pages.py` portu, 7 sayfa
      `streamlit.testing.v1.AppTest` ile headless; üretilen geçici `.env` ve
      stub vector store sayesinde ChromaDB/Jira/ağ gerektirmiyor
      (Faz 5B'de dört sayfaya göre yeniden yazıldı ve içerik doğrulaması eklendi)
- [x] CI'a `pytest` + `ruff` adımları (`.github/workflows/tests.yml`)

Yapılmadı — ~~Faz 5'e taşındı~~ **Faz 5 kapandı; bu maddeler Faz 6A'da yeniden
sahiplendirildi** (gerekçeleri `KNOWN-DEBT.md`'de):
- [x] `tests/test_adf_parser.py` — saf fonksiyon, en yüksek getiri → **Faz 6E**
      **Yapıldı (6E-2a, `4aa02bd`, 2026-11-11):** 30 test, fonksiyonun bütün
      dalları; xfail gerektiren kusur bulunmadı. Mutasyonlar commit
      gövdesinde.
- [x] `tests/test_anonymizer.py` — **Faz 6B'de yazıldı**, 21 test; sekizi
      yazıldığı gün kırmızıydı. Telefon regex'i düzeltildi, ama bu maddenin
      parantezi YANLIŞTI ve ölçüm onu yalanladı: sürüm numarası, sipariş kodu
      ve tarih zaten maskelenmiyordu. Gerçek kusur üç sınıftı — yedi ve üzeri
      basamaklı kesintisiz rakam dizileri (build no, trace id), üçlü sayı
      grupları (ölçüm, boyut, adet), ve on altı basamaklı bir dizide son dört
      hanenin token'ın yanında kalması. Düzeltme ölçülen davranışa göre
      yazıldı. Ayrıca `deanonymize_text`'in bir oturumun değerini başka bir
      oturumun çıktısına koyduğu sızıntı kapatıldı (`anon_map.json` ile aynı
      çalışma).
- [x] `pattern_detector` / `component_classifier` testleri
      (`blind_spot_detector` Faz 5A'da karşılandı) → **Faz 6E**
      **Yapıldı (6E-2b, `7193e03`, 2026-11-11):** kalan yarı da kapandı.
      `tests/test_component_classifier.py`'de 38 test var; 9'u bilinen kusur
      olarak xfail(strict=True). Kusurlar `KNOWN-DEBT.md`'de,
      "`component_classifier` kusurları" bölümünde.
      *6E-2 PR4 (2026-11-11):* 9 kusur düzeltildi (`7f47a81`, `6b91f99`);
      dosyada 104 test, xfail yok. Kalan bilinen sınırlar aynı bölümde
      (sahibi v1.1).
      *6E-2 PR4b (2026-11-12):* PR4'ün ölçtüğü fiil biçimi gerilemesi
      (`9af9371`, 17 ölçülmüş kök) ve ASCII kopyası olmayan üç anahtar
      (`3bb8293`) kapandı; dosyada 147 test. Kalan sınırlar aynı bölümde.
      *6E-2 PR4c (2026-11-13):* PR4 gerilemesinin kalanı, fiil olmayan dört
      türetme (`80ddf41`) kapandı; 27e45db'nin doğru bulduğu girdilerden
      yanlışa dönen 0. Dosyada 168 test. İki anlam çakışması bilinen sınır
      (v1.1), aynı bölümde.

  *Not (2026-10-11):* `pattern_detector` yarısı karşılandı —
  `tests/test_pattern_detector.py` 2026-08-22'den beri var (`f7c33f7`)
  ve 6D-6b'de (#52) eşitlik kuralının testleriyle genişledi. Kalan yarı
  `component_classifier`: kendi test dosyası yok; sınıflandırmaya yalnız
  `tests/test_analysis_service_indexing.py`'deki bir test, tek bir
  girdiyle, dolaylı olarak dokunuyor. Sahibi **6E** (aşağıda, "Faz 6E —
  Doğrulama ve test borcu").
- [x] `compare_service.py` emekliye ayrılırken düşen üç **karşılaştırma
      bölümü**: `risk_for_query`, `defect_density`, `blind_spots` — karşılıkları
      **Faz 5A**'da sıfırdan yazıldı. İki ayrı özne, çelişki değil: düşen şey
      izlenmeyen scratch script'in bölümleriydi (Faz 3'te, Faz 2'de değil); bu
      üçünü sınayan bir **test** ise git geçmişinde hiç var olmadı. Ölçüldü:
      `git log --all --diff-filter=D -- 'tests/*'` boş (hiçbir test dosyası
      silinmemiş), üç terim de `tests/` altına ekleme commit'leriyle girmiş ve
      `baseline/` hiç commit'lenmemiş. Ayrıntı: `KNOWN-DEBT.md`.
- [x] CI'a `pip-audit` adımı → **Faz 6D-4d-2**. pip-audit ignore'suz koşar,
      kararı `.github/scripts/pip_audit_gate.py` verir: yeni bulgu ya da bayat
      ignore kırmızı, boş ya da kısmi tarama da. Ignore listesinde üç chromadb
      CVE'si (düzeltmesiz); her birinin gerekçesi `KNOWN-DEBT.md`'de ve bir
      bekçi bunu tutuyor. Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-4d-2 eki".

Reddedildi (ertelenmedi):
- ~~Kapsam rozeti~~ — yüzde hedefi, kapsamı yükseltmek için zayıf test yazma
  baskısı yaratır. Ölçüt testin gerçekten bir şeyi kontrol etmesi.
  `pytest-cov` kurulu, isteyen elle çalıştırır. Bkz. `KNOWN-DEBT.md`.

### Faz 4 — Veri katmanı (yarım gün)
- [x] **Faz 4(a) PR-1** — ChromaDB toptan silme yerine diff-sync
      (`collection.get` → karşılaştır → `delete` + `upsert`),
      `defect_history_mock` / `defect_history_live` ayrı koleksiyonlar,
      boş-liste koruması ve `ci_analyzer`'ın indekslemeyi atlaması.

  `upsert_bugs()` her çağrıda `reset()` ile başlıyordu ve boş-liste
  kontrolü ondan sonra geliyordu. `refresh_data()` eksik `bugs.json`,
  okunamayan dosya ve yapılandırılmamış Jira için aynı `[]`'i döndürdüğü
  için, bozuk kurulumda `POST /refresh` ve dashboard sync butonu indeksi
  siliyordu. `analysis_service.refresh()` `api.py:99` ile
  `ui/service.py`'deki `get_service()`'in guard'ından yoksundu; artık var ve
  hangi okumayı
  seçtiğini `reindexed` ile bildiriyor. Katman "fetch başarısız" ile
  "gerçekten hiç bug yok"u ayırt **edemediği** için her zaman muhafazakâr
  okumayı seçiyor; indeksi kasten boşaltmak açık bir `reset()` işi.

  Diff karşılaştırması doküman metni **ve** metadata üzerinden yapılıyor.
  `updated` alanı yetmezdi: `classify_bugs()` upsert'ten önce `component`'i
  yerinde değiştirdiği için `COMPONENT_KEYWORDS` değişimi `updated`'ı
  kıpırdatmadan embedding'i bayatlatıyor. `created` ise metadata'da var,
  doküman metninde yok.

  `ci_analyzer` yalnız `calculate_module_stats` ve `calculate_risk_score`
  çağırıyor, benzerlik aramasını hiç kullanmıyor; artık
  `load_bugs(..., index=False)` ile yüklüyor. Temiz CI makinesinde her koşu
  "ilk koşu" olduğu için diff-sync orada zaten kazanç sağlamıyordu, ve
  `:720`'de try/except olmadığından ChromaDB init'i patladığında rapor hiç
  üretilmiyordu — artık patlayacak çağrı yok.

  chromadb 0.5.23'ün dayanılan dört sözleşmesi kaynak okunarak doğrulandı
  ve `vector_store.py` başına `file:line` atıflarıyla yazıldı; sürüm
  yükseldiğinde kontrol noktası olacak.

  > **6D-4b güncellemesi (2026-09-11).** O kontrol noktası kullanıldı ve
  > **kaynak okumanın yetmediği ortaya çıktı**: dört sözleşmeden biri yanlış
  > istisna tipini kaydediyordu (`DuplicateIDError`, `ValueError` değil) ve
  > iki tur kaynak okumasından sağ çıkmıştı. Artık
  > `tests/tools/chroma_contract_probe.py` dördünü gerçek bir istemciye
  > karşı ölçüyor — ağsız, elle koşulan bir araç. Aşağıdaki "kaynaktan
  > çözülemedi" cümlesi de artık geçerli değil: o soru ölçüldü, cevabı
  > `vector_store.py`'nin sözleşme bloğunda. Paragrafın kalanı Faz 4
  > anındaki kayıt olarak duruyor.

  Beşincisi (olmayan bir id'yi
  silmek no-op mu) kaynaktan çözülemedi, tasarımla erişilemez kılındı:
  silinecek id'ler her zaman az önce yapılan `get()`'ten gelir ve bu
  değişmez testle sabit.
- [x] **Faz 4(a) PR-2** — `data/chroma_db` disk ve SQLite temizliği:
      `tests/tools/chroma_cleanup.py`. Rapor modu (varsayılan) ölçer ve hiçbir
      şey yazmaz; `--apply` yazılı onayla siler. Otomatik değil, kasıtlı olarak:
      açılışta sessizce silen bir mekanizma, silme mantığı yanlışsa canlı veriyi
      kimse görmeden götürür.

  Bu satır önceden "9 yetim klasör" diyordu. 2026-08-15'te salt okunur
  ölçüldü (`mode=ro&immutable=1`): 47 klasör / 78.964.700 bayt,
  `chroma.sqlite3` 3.158.016 bayt, 46 klasör hiçbir `segments` satırında
  geçmiyor, 956 yetim `embeddings` ve 6.692 yetim `embedding_metadata`
  satırı, ayrıca `segment_metadata` / `collection_metadata` / `max_seq_id`
  tablolarının her birinde 46 yetim satır — bu üçü keşifte hiç sayılmamıştı.
  Keşfin "6.832 yetim `embedding_metadata`" rakamı tablonun tamamıydı,
  yetim olan 6.692.

  Sıralama kasıtlıydı: temizlik diff-sync'ten önce yapılsaydı kova ilk
  yüklemede yeniden dolardı.

  Silme chromadb'nin API'siyle **yapılmıyor**, olamazdı da. Yetim satırlar
  hiçbir koleksiyona ait olmadığı için `list_collections` onları hiç görmez;
  üstelik `delete_collection` yüklenmemiş bir segmenti diskte bırakarak bu
  yetimleri üreten mekanizmanın ta kendisi (`KNOWN-DEBT.md`). Araç SQLite ve
  dosya sistemine doğrudan yazıyor, chroma'nın kendi silme sırasını
  izleyerek (önce FTS, sonra `embedding_metadata`, sonra `embeddings` —
  `segment/impl/metadata/sqlite.py:595-648`) ve `chromadb`'yi hiç import
  etmeden. `chroma utils vacuum` CLI'si kullanılmadı: `automatically_purge`
  ayarını kalıcı olarak değiştiriyor (`cli/cli.py:168`) ve bir temizlik
  aracı kullanıcının yapılandırmasını değiştirmemeli.

  Silme kararı `plan_sync` kalıbında saf bir fonksiyon (`plan_cleanup`):
  envanter girer, silinecekler listesi çıkar, hiçbir şeye dokunmaz. Karar
  her zaman *korunacaklar* kümesinden türetiliyor, bu yüzden şema büyürse
  araç fazla değil az siler.

  Tanınan koleksiyon yoksa `--apply` reddediyor. "Araç bozuk" (adlar
  değişmiş, şema değişmiş) ile "kullanıcı henüz senkronize etmemiş" aynı
  envanteri üretiyor ve biri her şeyi silmeyi meşrulaştırıyor;
  `upsert_bugs()`'ın boş-liste kararının aynısı. Geliştirici makinesinde
  bugün tam olarak bu durum var — `defect_history_mock` ve
  `defect_history_live` PR-1'den beri hiç `refresh` çalışmadığı için diskte
  oluşmamış — dolayısıyla araç kendi deposuna karşı henüz uygulanmadı.
  PR-2 sonrası ölçümler bir `refresh`'ten sonra alınacak ve
  `KNOWN-DEBT.md`'deki boşluğa girecek.
- [x] **Faz 4(b) Bölüm A** — `ci_analyzer` yanlış pozitif modül eşleşmesi.
      `infer_modules_from_files` yol içinde çıplak alt dizgi arıyordu, bu yüzden
      değişmemiş bir modül hakkında geçmiş bug verisinden risk uyduruyordu:
      `auth` ∈ `docs/probe/auth-probe.md` → Authentication `79/100 HIGH RISK`,
      `ui` ∈ `req**ui**rements.txt` → Frontend. Aynı içerikli ikinci probe
      (`docs/probe/notes.md`) `General` + `No Data` + `LOW RISK` veriyordu, yani
      verdict dosya adına bağlıydı. Düzeltme iki katmanlı: kapsam filtresi
      (`docs/`, `.github/`, `*.md`, `*.txt`, `*.toml`, `*.cfg`, asset uzantıları
      modül çıkarımına hiç girmiyor) ve token sınırı eşleşmesi (anahtar bir yol
      token'ına ya da düzenli çoğuluna eşit olmalı). Eşleşme yoksa rapor artık
      `NOT ASSESSED` yazıyor, `LOW RISK` değil; eşleşen her modülün yanında onu
      üreten dosya ve token gösteriliyor. PR #3'te iki probe ile ölçüldü.
- [x] **Faz 4(b) Bölüm B** — eşleme tahminden yapılandırmaya taşındı.
      Ölçüm: takip edilen 34 `.py` dosyasının 8'i modül üretiyordu ve **1'i
      doğruydu** (`api.py` → API). En pahalısı `api_auth.py`: tek satırlık bir
      değişiklik `auth` token'ı üzerinden Authentication'ı ateşleyip
      `79/100 HIGH RISK` veriyordu — bu dosya aracın kendi `X-API-Key` başlığını
      doğruluyor, bug verisindeki Authentication modülüyle ilgisi yok. `api.py`
      ile `api_auth.py`'yi hiçbir token ayarı ayıramaz; fark dosya adında değil,
      dosyanın ne yaptığında. Dolayısıyla bu, token yaklaşımının tamir edilebilir
      bir hatası değil, sınırıydı.

  `MODULE_KEYWORDS`, `_path_tokens`, `_matched_token`, `EXCLUDED_DIRS` ve
  `EXCLUDED_SUFFIXES` silindi. Yerlerine depo kökünde `module-map.json`:
  `modules` (yol deseni → modül adı) ve `exclude` (kapsam dışı desenler).
  Kapsam da dosyaya taşındı çünkü yanlış pozitiflerin tamamı kapsam
  tarafındaydı; haritayı taşıyıp filtreleri kodda bırakmak kullanıcıya asıl
  kolu vermezdi. Gömülü varsayılan yok — görünmeyen bir kural düzeltilemeyen
  bir kuraldır. `tests/` varsayılan olarak kapsam dışı (ölçümde doğru pozitif
  kaybı sıfır: 2/2 tesadüfi). Çoklu eşleşmede hepsi raporlanır. Eşleşme
  kanıtı artık token yerine deseni gösteriyor:
  `Authentication ← pattern src/auth/** matched src/auth/login.py`.

  Harita yoksa, bozuksa ya da `modules` boşsa modül çıkarımı hiç çalışmıyor;
  rapor üç durumu üç ayrı mesajla söylüyor ve `NOT ASSESSED` veriyor. Çıkış
  kodu 0 kalıyor — aksi halde iş adımı düşer ve açıklamayı taşıyan yorum da
  hiç gönderilmez.

  Gönderilen `module-map.json` bu deponun **kendi** bileşenlerini adlandırıyor
  (`CI Analyzer`, `Dashboard UI`, `API Server`, …), ürün modüllerini değil.
  Sonucu bilinçli: bu deponun PR'ları `Matched, no historical data` +
  `NOT ASSESSED` veriyor. `dashboard.py`'yi `Frontend`'e bağlamak risk
  tablosunu doldururdu, ama oradaki `Frontend` kurgusal bir e-ticaret
  ürününün arayüzü — bu, PR #3 hatasının beyan edilmiş, dolayısıyla görünür
  ama yine de yanlış bir kopyası olurdu. Skorlu yolun kanıtı
  `test_ci_analyzer_report.py::test_scored_report_end_to_end_from_a_map_on_disk`
  testinde, snapshot'tan türetilen `79/HIGH` değeriyle.

  B sonrası ölçüm (`tests/tools/module_map_report.py`): 20 dosya eşleşiyor,
  10 modül, hepsi savunulabilir. `docs/**`, `tests/**` ve `.github/**`
  desenleri bugün hiçbir eşleşmeyi engellemiyor çünkü modül desenlerinin
  tamamı `src/defect_risk_analyzer/` altında — savunma derinliği olarak
  duruyorlar ve bu, paragraf değil test olarak kayıtlı
  (`test_shipped_directory_excludes_are_defence_in_depth`).

  > Eski madde ("`ci_analyzer` modül isimlerini `component_classifier` ile
  > hizala — `API`/`Backend API`, `General`/`Genel` uyuşmazlığı, CI çıktısı şu an
  > boş") yanlış teşhisti ve gözleme dayanmıyordu. CI çıktısı boş değildi,
  > uydurmaydı. Hizalama da yapılmadı: `component_classifier.classify_bugs`
  > yalnızca `component` alanı boş ya da `Unknown` olan bug'a yazıyor,
  > `data/sample_bugs.json`'da 20/20 bug'ın component'i dolu — yani
  > `component_classifier` bu kod yolunda hiç çalışmıyor ve isimlerini hizalamak
  > CI raporunu değiştirmezdi.

### Faz 5 — UI + i18n (2 gün)

Faz 5 üçe bölündü ve üçü de kapandı. **5A** sözleşme, **5B** sayfa birleştirme
ve dosya taşıma, **5C** i18n. Sıra zorunluydu: 5B sayfaları taşıdı ve testsiz
bir davranışı taşımak sessiz kayıp demektir; 5C de taşınmış sayfalar üzerinde
çalıştı.

- [x] **Faz 5A** — `blind_spot_detector` yapısal veri dönüyor: her bulgu
      `recommendation` cümlesi yerine `code` + `params` taşıyor, cümleler
      `ui/messages.py`'ye taşındı. Mimari kural 3 artık bu yolda geçerli.

  Kırılma öngörüldüğü gibi `GET /blind-spots`'a ulaştı. Endpoint dict'i ham
  döndürüyordu — `response_model` yok, model yok — yani sözleşme literal
  dict'in kendisiydi. `BlindSpotReport` kırılmanın olduğu commit'te eklendi
  ve alan kaybı olmadığı round-trip testiyle kanıtlandı.

  Sıra tutuldu: üç regresyon testi yeniden yazımdan **önce** yazıldı, ve
  commit'lerin diff'i cümlelerin yalnız yer değiştirdiğini gösteriyor.
  `ui/` paketi şimdiden açıldı, böylece 5B bu dosyayı taşımak yerine
  yanına ekleyecek. `dashboard.py`'ye dokunuş üç render satırı + bir import.

  Karar: `page_setup_wizard` ayrı kalıyor, Ayarlar'a katlanmıyor. Wizard bir
  sayfa değil bir akış — sidebar'dan seçilmiyor, `is_first_run()` ile
  koşullu çalışıyor, işi bitince görünmüyor. "7→4 sayfa" hedefiyle aynı
  kategoride değil. 5B'nin kapsamı için kayda geçti.
- [x] **Faz 5B** — sayfa birleştirme, native `pages/`, dosya taşıma, lint temizliği
- [x] 7 sayfa → 4: Genel Bakış · Buglar · Analiz · Ayarlar

  Gruplama verinin kaynağına göre: Genel Bakış ve Kör Nokta mevcut veriyi
  okuyup raporluyor, LLM çağırmıyor; Canlı Analiz ve Webhook aynı
  `display_analysis_result`'ı paylaşıyor. Her eski sayfa başlığı bir sekme
  etiketi olarak yaşıyor. `page_setup_wizard` 5A kararı gereği ayrı akış
  olarak kaldı ve hedef sayıya dahil değil.

  İki bilinçli davranış değişikliği: Canlı Analiz'in iç sekmeleri üst düzeye
  çıktı (bir tık azaldı, "Canlı Analiz" adı arayüzden kalktı), ve LLM guard'ı
  artık sayfayı değil yalnız iki analiz sekmesini kesiyor — eski hâli merge
  sonrası webhook geçmişini de gizlerdi, oysa o LLM'siz okunabilir.
- [x] Streamlit native `pages/` yapısı; string eşlemeli router'ı sil

  `st.navigation` **değil** `pages/` dizini seçildi. Streamlit 1.41.1'in
  `AppTest`'i `st.navigation`/`st.Page` ile uyumsuz olduğunu kendi
  docstring'inde söylüyor (`testing/v1/app_test.py:129`) ve sebebi yapısal:
  `st.Page` URL yolunu hash'liyor, `AppTest.switch_page` mutlak dosya yolunu.
  `st.navigation` ile dört sayfanın üçü test edilemez olurdu.

  Yerleşik `pages/` navigasyonu kapalı, `shell.render_nav()` dört
  `st.page_link` çiziyor. MPA-v1 giriş dosyasını her zaman listenin başına
  koyduğu için aksi hâlde sidebar'da "app" yazan beşinci bir madde çıkardı;
  ayrıca bu sayede `bootstrap()` wizard yolunda `st.stop()`'u nav'dan önce
  çağırabiliyor ve sidebar eskisi gibi bomboş kalıyor. Bedeli
  `KNOWN-DEBT.md`'de kayıtlı: `st.page_link`'i yalnız kaynak okuyan bir test
  koruyor.
- [~] 110 satırlık gömülü CSS → `.streamlit/config.toml` teması

  **Bu madde yazıldığı gibi tutulamadı; kabul edilmiş sapma.** Streamlit
  1.41.1'de `[theme]` bölümü tam **altı** seçenek sunuyor (`base`,
  `primaryColor`, `backgroundColor`, `secondaryBackgroundColor`, `textColor`,
  `font` — `config.py:958`). Gömülü bloğun **21 kuralının 0'ı** bunlarla
  ifade edilebiliyor: beşi eleman gizliyor, on üçü geometri/tipografi ölçeği,
  üçü element-başına alfa metin rengi ve `textColor` global. `borderColor`,
  `baseRadius`, `headingFont` gibi seçenekler bu sürümde **yok**.

  Yapılan: CSS `ui/theme.py::inject_css()`'e taşındı — import anındaki yan
  etki açık bir çağrıya döndü, ki `st.set_page_config`'in ilk çağrı olma
  zorunluluğu bunu gerektiriyordu. `config.toml`'a giren tek tema ayarı
  `base = "dark"`: blok baştan sona `rgba(255,255,255,a)` bindirmesi, yani
  koyu bir zemin varsayıyordu ama bunu hiçbir yerde sabitlememişti — teması
  açık çözülen kullanıcı beyaz üstüne beyaz görüyordu.

  Kalan iş: kuralların gerçekten temaya çevrilmesi bir tasarım işi, sürüm
  yükseltmesi de gerektirebilir. ~~Sahipli bir faza bağlanmadı.~~
  **Sahibi (2026-10-10, 6D-6b): Faz 7'nin temizlik kuyruğu**, tetikleyici
  "Faz 7 başladığında" — `KNOWN-DEBT.md`, "Faz 6D-6 eki", 6D-6b borç
  tablosundaki gömülü CSS satırı. **2026-12-25: v1.1** (karar 2a).
- [x] **Faz 5C** — `locales/{tr,en}.json`, `t()`, sidebar'da dil seçici

  Ölçüm 5B öncesine aitti ve yenilendi: `ui/` altındaki sekiz dosyada
  **227 çağrı yeri / 207 farklı dize** (288 rakamı `dashboard.py`
  dönemindendi). 251 anahtar, iki locale'de de aynı küme.

  `ui/i18n.py` streamlit import etmiyor: aktif dil bir modül global'i,
  `bootstrap()` her koşuda `session_state`'ten set ediyor. Bedeli budur ki
  locale sözleşmesinin 40+ testi `AppTest` maliyeti olmadan koşuyor;
  çok oturumlu yarış `KNOWN-DEBT.md`'de.

  5A'nın açık bıraktığı fallback sorusu kapandı: bir locale'de eksik
  anahtar kaynak dile düşüyor + uyarı, her ikisinde de eksik anahtar
  `UnknownMessageKey` fırlatıyor. Birinci yol sevk edilen üründe
  erişilemez, çünkü `test_locale_key_sets_match` iki dosyanın anlaşmasını
  zorunlu kılıyor — yani fallback bir mazeret değil güvenlik ağı.

  **Katman 2 çözüldü:** DataFrame kolonları artık İngilizce ve sabit;
  etiket `column_config` ve `labels=` ile render anında veriliyor. Önceden
  kolon adı etiketin kendisiydi (`px.bar(x="Risk Skoru")`), yani dil
  değiştirmek veri çerçevesini değiştirmek demekti. Ölçüm: streamlit
  1.41.1 `column_config`'i DataFrame'e karşı **hiç doğrulamıyor**, yanlış
  anahtar sessizce ham kolon adını başlık bırakıyor — bu yüzden her
  sayfadaki her tablo için anahtarların gerçek kolon olduğunu doğrulayan
  bir test var.

  **Beyan edilmiş metin değişikliği:** risk seviyeleri Türkçe arayüzde
  artık KRİTİK / YÜKSEK / ORTA / DÜŞÜK. Aynı ekranda pattern önemleri
  zaten öyleydi. Değer katmanı (`core/scoring.py`, `BlindSpotReport`,
  API yanıtları, `tests/data/`, `RISK_COLORS` anahtarları) İngilizce
  kaldı; çeviri yalnız render anında. Renk haritası İngilizce
  anahtarlardan **türetiliyor**, tersi değil.

  **İkinci beyan edilmiş değişiklik:** kör nokta cümlesi ve Önerilen
  Aksiyonlar satırı "Canlı Analiz sayfasından" diyordu — 5B o sayfa adını
  kaldırmıştı, yani cümle var olmayan bir sayfaya yönlendiriyordu.
  "Analiz sayfasından" oldu, kendi commit'inde.

  Taşıma üç kusur ortaya çıkardı, ikisi i18n olmadan görünmezdi:
  `"Demo" in mode`, `analysis_type == "Bug Key ile"` (İngilizce arayüzde
  tekli analizi sessizce bozardı) ve ölü `col.rank` anahtarı. Kalıp hatası
  `KNOWN-DEBT.md`'de kayıtlı — bu depoda üçüncü kez.

  `pattern_detector` de 5A muamelesi gördü (`code` + `params`,
  `PatternResponse` + `response_model=`). `component_classifier`
  **bilinçli olarak** görmedi: anahtarları Jira bileşen adlarıyla eşleşmek
  zorunda, listelerdeki Türkçe bug metnine karşı arama anahtarı, ve tek
  çıktısı `"Genel"` bir modül **adı** — cümle değil. Gerekçe commit
  mesajında ve `KNOWN-DEBT.md`'de.

  363 → 440 test.
- [x] Renk sadece risk seviyesini kodlasın → 5B kapsamına alınmadı
      *(6E taraması, 2026-11-10: açık. Yapıldığına dair kanıt yok ~~ve sahibi
      yok; Faz 7 mi, v1.1 mi, kullanıcı kararı bekliyor~~. Sahibi **Faz 7**
      (kullanıcı kararı, 2026-11-10). Kapandı: Faz 7a, `e1cbaf5`,
      2026-12-25.)*
- [x] `data/sample_bugs_en.json` (İngilizce demo için)

  Brifing "demo veri tamamen İngilizce" diyordu; ölçüm tersini gösterdi —
  20 bug'ın 20'sinin `summary`/`description`'ı **Türkçe**, İngilizce olan
  yalnız `component`/`priority`/`status` enum'ları. Yani bu bir çeviri
  işiydi, kopya değil.

  Sadece prose çevrildi (`summary`, `description`, `assignee`, `reporter`);
  `key`, `created`, `updated`, `priority`, `status`, `component`,
  `resolution`, `labels` kaynak dict'ten kopyalandı. Denklik testi bunu
  türeterek doğruluyor: yedi skorlama alanı bug bug eşit, dört prose alanı
  gerçekten değişmiş, `calculate_module_stats` + `calculate_risk_score`
  bit bit aynı, **ve** ikisi de `tests/data/scores-aff55c6-now2026-04-01.json`
  ile hâlâ uyuşuyor. Snapshot yalnız okunuyor.

  Hangi dosyanın yükleneceği `config.LANGUAGE`'ten, canlı oturum dilinden
  değil: canlı dile bağlamak her geçişte servis cache'ini temizlemek, yani
  ChromaDB'ye yeniden indekslemek demekti — Faz 4(a)'nın kaldırdığı sessiz
  yan etkinin yeni tetikleyicisi. Demo veri bir sonraki açık
  senkronizasyonda ya da açılışta değişiyor.

  **Düzeltme (5C sonrası):** bu vaadin senkronizasyon yarısı kapanışta
  **çalışmıyordu**. Seçici `.env`'e `config.set_env_value` ile yazıyordu; o
  çağrı dosyayı ve `os.environ`'ı güncelliyor ama `config.LANGUAGE` modül
  global'ini bırakıyor. `LANGUAGE`'ı yazan tek yer `reload()`, seçici onun
  yolunda değil, `init()` de `_initialized` bayrağıyla korunduğu için asla
  yetişmiyor. Sonuç: `LANGUAGE` sürecin açıldığı değerde donuyor ve
  `sample_bugs_file()` o donmuş değeri okuyor.

  Bu bir EN→TR hatası değildi. Ölçüm iki yönde de aynı sonucu verdi:
  **seçicinin veri seçimine katkısı sıfırdı.** Sürecin açıldığı dile geçmek
  çalışıyormuş gibi görünüyor (`LANGUAGE` zaten o değerde), o dilden çıkmak
  hiçbir zaman çalışmıyor. "Çalışan" durum tesadüftü. Kaza onarım yolu da
  vardı: Ayarlar'da herhangi bir kayıt `save_multiple_env` → `reload()`
  üzerinden global'i sessizce düzeltiyor, bu da hatayı "bazen oluyor" gibi
  gösteriyordu.

  `config.persist_language()` eklendi — `ensure_api_key()` ile aynı şekil:
  dosyayı yaz, sahibi olduğun tek global'i güncelle. `reload()` değil; o on
  yedi ayarı diskten yeniden okur ve bir sunum kontrolünün Jira kimlik
  bilgilerini yeniden okumakta işi yok. LLM sağlayıcısı düşmüyor: `_llm`'i
  düşüren tek şey `reset_llm()` ve bu yolda değil. Faz 4(a) kararı da
  korunuyor — seçici hâlâ hiçbir şey indekslemiyor, servis cache'ini hâlâ
  temizlemiyor; yeniden indeksleme yalnız kullanıcının açık senkronizasyon
  tıklamasında oluyor.

  Ölçüldü: düzeltmeden sonra **senkronizasyon tek başına yetiyor**, yeniden
  açılış gerekmiyor. Seçiciye ayrıca yönlendirici bir `help` metni eklendi
  (moda göre iki cümle); daha önce hiç yoktu, yani vaat hiçbir kullanıcı
  yüzeyinde yazılı değildi. 440 → 445 test.
- [x] N+1 API çağrısı ve her render'daki `config.reload()` düzeltmesi —
      **ölçüldü (6E taraması, 2026-11-10)**, kaynak taramasıyla. `config.reload()`
      `src/` altında yalnız iki yerde çağrılıyor: `ui/service.py:45`
      (`save_multiple_env`) ve `api.py:167` (`/reload-config`). İkisi de render
      yolunda değil. `ui/` altında HTTP istemcisi import eden dosya yok; HTTP
      katmanı `b541046`'da kalktığı için N+1 API çağrısı da kalmadı.
      `config.init()` `ui/shell.py:35`'te bir kez çağrılıyor ve
      `_initialized` ile korunuyor (`config.py:788–790`).

  Faz 5B notu: **ölçülmedi**, muhtemelen bayat. `config.init()`
  `_initialized` bayrağıyla korunuyor (`config.py:295-319`) ve `reload()`
  yalnız `save_multiple_env` içinde çağrılıyor. Kapatmadan önce ayrı bir
  ölçüm gerekiyor.

### Faz 6 — Güven katmanı (yarım gün)
- [x] **Faz 6A — `.env` tekilleştirme ve yapılandırma bütünlüğü.**
      `set_env_value()` artık dotenv'in okuduğu **son** satırı yazıyor; önceki
      mükerrerleri silmiyor, işaretleyip yorumluyor. Yazma atomik (`.env.tmp` +
      `os.replace`), kodlama iki tarafta da açıkça UTF-8, satır sonu ve POSIX
      izin bitleri korunuyor. `BASLAT.bat`'ın her taze kurulumda mükerrer
      `USE_MOCK_DATA` üreten append bloğu kaldırıldı — o satır `is_first_run()`
      üzerinden ilk kurulum sihirbazını da atlatıyordu. Bir AST bekçisi sekiz
      giriş noktasının `config.init()`'e ulaştığını CI'da doğruluyor.
      445 → **473 toplanan test** (biri Windows'ta atlanıyor: POSIX izin testi,
      CI'da koştuğu henüz doğrulanmadı). Kalan borçlar: `KNOWN-DEBT.md`.
- [x] **Kimlik bilgilerini `keyring`'e taşı** — Faz 6B. İki katmanlı: keyring
      varsa ve backend çözülüyorsa orada, aksi hâlde `.env`, ve Ayarlar hangi
      katmanın kullanıldığını yazıyor. `keyring` ayrı bir extra (`desktop`);
      `requirements.txt`'e girmiyor çünkü Linux'ta çalışamayacağı yerlere
      `SecretStorage` + `jeepney` getiriyor.
- [x] `SECURITY.md` — Faz 6B'de ölçümlerden türetildi, önce yazılıp sonra
      doğrulanmadı. Desteklenemeyen on bir iddia kasten dışarıda bırakıldı;
      hangilerinin neden yazılmadığı keşif kaydında duruyor.
- [x] Dependabot etkinleştir — **6D-2** (github-actions) ve **6D-3c** (pip).
      İki ekosistem, `versioning-strategy: increase-if-necessary`, risk-katmanlı
      gruplama, ve bir bekçi: `tests/test_dependabot_config.py`. Kutu 6D-4c'ye
      kadar işaretlenmemişti; kaydın kendisi bayattı.

  > **6D-4 güncellemesi.** Ertelenen dört bump kapandı: **6D-4a** streamlit
  > 1.41.1 → 1.63.0 (45 advisory kaydından 40'ı kapandı, `pillow<12` tavanı
  > kalktı), **6D-4b** chromadb 0.5.23 → 0.6.3 (1.x'e DEĞİL — düzeltmesi
  > olmayan bir CRITICAL yüzünden; `ignore` girdisi silinmedi, `>=1.0.0`'a
  > daraltıldı), **6D-4c** openai 1.58.1 → 3.13.0 ve groq 0.13.0 → 1.7.0.
  >
  > 6D-4c üç şey ölçtü. (1) `tests/test_llm_sdk_contract.py` — bugüne kadar
  > `llm_provider.py` ile kurulu SDK arasındaki sözleşmeyi tutan hiçbir şey
  > yoktu; `test_llm_provider.py` SDK'yı bilerek sahteliyor ve sahte istemcisi
  > `**kwargs` aldığı için kalkmış bir parametreyi de kabul ederdi. (2)
  > httpx2 uyarısı kapandı — openai 3.x `httpx2` istiyor, `starlette` onu
  > tercih ediyor, ve CI'ın uyarı özeti ilk kez **boş**. (3) İki major da
  > çağrı yüzeyini kırmadı, yani `src/` değişmedi — bu bir tahmin değil,
  > wheel'ler statik okunarak önce ölçüldü, sonra runtime'da iki kez
  > doğrulandı.
  >
  > **Ertelenen tek şey `anyio`** (`requirements-dev.txt`, bump PR'ı tasarım
  > gereği kırmızı) ve **chromadb 1.x**. İkisinin de tetikleyicisi
  > `KNOWN-DEBT.md`'de. Yapısal yarı — fastapi'nin `dev` extra'sına geçmesi,
  > `tests.yml`'in webhook dosyasını kurması, −8 paket — **6D-5**.
  >
  > *6D-4d notu (2026-10-07):* `anyio` artık ertelenmiyor. Pin #44'te
  > kalktı (tetikleyicisi starlette 1.7.0 ile ateşlendi), #25'i Dependabot
  > kendisi kapattı, `dependabot.yml`'deki dışlaması #45'te silindi.
  > Ertelenen tek şey chromadb 1.x.
  >
  > *6D-4d-3 notu (2026-10-07):* chromadb 1.x ertelemesinin gerekçesini
  > artık haftalık bir iş akışı tutuyor (`chromadb-1x-watch.yml`):
  > pozitif kontrollü iki tarama; tek yeşil durum "erteleme haklı", 45829
  > hedefte raporlanmayı bıraktığında kırmızı "iş var", bozuk bir tarama
  > kendi başlığıyla kırmızı. Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-4d-3 eki".
  >
  > *6D-5 kararı (kullanıcı, 2026-10-10; depoya 2026-10-11):* chromadb
  > 1.x geçişi — **6D-5** — **v1.1'e** taşındı. v1.0 chromadb 0.6.3 ile
  > çıkar; düzeltmesiz üç açığı (CVE-2026-45830, CVE-2026-45833,
  > CVE-2026-45831) v1.0 sürüm notlarında, bu depoda erişilemez oluşlarının
  > gerekçesiyle açıkça yazılır — o iş Faz 7'nin (aşağıda). Haftalık
  > izleyici 1.x için uyarmaya devam eder. Kod ve testlerdeki "6D-5" adları
  > değişmez: 6D-5 bir faz olarak sürüyor, yalnız sürümü değişti. Ayrıntı:
  > `KNOWN-DEBT.md`, chromadb bölümü.
  >
  > *6D-4e notu (2026-10-10):* `llm_provider.py` 429'u artık hata metninden
  > değil SDK'nın `RateLimitError` tipinden tanıyor; ölçülen iki yanlış
  > pozitif (429. karakterde bozuk JSON, metninde 429 geçen bir 500) ve
  > Groq/OpenAI metin asimetrisi kalktı. 6D-4c'nin kontrat testi bir uçtan
  > uca 429 testi kazandı (gerçek istemci, sahte taşıma). Lint bakiyesi
  > 24 → 22; kalan 22'nin sahibi Faz 7'nin temizlik kuyruğu. Ayrıntı:
  > `KNOWN-DEBT.md`, "Faz 6D-4e eki".
  >
  > *6D-6 notu (2026-10-10):* pandas 3.0.6 (#40) ve plotly 7.1.0 (#41)
  > kendi PR'larımızla gelecek, sırayla 6D-6b plotly, 6D-6c pandas. Önce
  > 6D-6a: `tests/test_dashboard_values.py` beş grafiğin ve beş tablonun
  > içindeki değerleri sabitliyor — bugüne kadar hiçbir test bir değer
  > okumuyordu. Sahte servis, elle türetilmiş beklentiler, Plotly ≥ 6'nın
  > `bdata` dizilerini standart kütüphaneyle çözen bir okuyucu. 655 → 679.
  > Dört ortamda (main, yalnız pandas 3, yalnız plotly 7, ikisi) yeşil.
  > Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-6 eki".
  >
  > *6D-6b notu (2026-10-10):* plotly 5.24.1 → 7.1.0. Tarayıcı kontrolü
  > main'de iki çizim kusuru gösterdi (açık/kapalı çubuklar yığılmak yerine
  > yan yana, risk haritası çubukları satırın dörtte biri); nedeni Plotly
  > 5'in her bar izine koyduğu `offsetgroup` ve streamlit'in paketlediği
  > plotly.js 4.1.1 — bump düzeltiyor, yeni test Plotly 5'te kırmızı.
  > Kapsam genişletmesi (kullanıcı kararı): Pattern Tespiti'nin modül,
  > öncelik ve anahtar kelime beraberlikleri artık bir kurala göre
  > çözülüyor, süreç başına hash sırasına göre değil. 679 → 684. Ayrıntı:
  > `KNOWN-DEBT.md`, "Faz 6D-6 eki", 6D-6b bölümü.
  >
  > *6D-6c notu (2026-10-10):* pandas 2.2.3 → 3.0.6; kod değişmedi, test
  > sayısı 684'te kaldı. Ölçü 6D-6a'nın değer testi: iki taze ortamda
  > (main ve dal) 683 + 1, uyarı özeti yok, değer testi 26/26; Windows
  > freeze 136 → 135 (`−pytz`), kapı 138 → 137 taranan, 3 kayıt. Tarayıcı
  > kontrolünde on üç maddenin hepsi aynı. 6D-6 bu PR'la tamamlanıyor;
  > 6D-3b'nin tetikleyicisi ("6D-6 tamamlandıktan sonra") merge'le
  > ateşlenir. Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-6 eki", 6D-6c bölümü.
  >
  > *6D-3b notu (2026-10-15):* CI'ın dolaylı paketleri artık bir kısıt
  > dosyasında: `.github/constraints/ci-linux-py311.txt`, uv 0.12.19 ile
  > üretiliyor, elle düzenlenmiyor (6D-3b-2a, #58). İki iş akışı onunla
  > kuruyor ve `tests.yml` Pytest'ten sonra kurulan kümenin dosyaya iki
  > yönde eşit olduğunu denetliyor (6D-3b-2b). Önce ölçüldü (6D-3b-1,
  > taslak PR #56): uv'nin çıktısı CI'ın kendi freeze'ine ad ve sürümce
  > eşitti, 26.04'ün kümesi 24.04'ünkiyle aynıydı; CI 24.04'te kalıyor
  > (kullanıcı kararı, 2026-10-12). Tazeleme her sürümden önce ve
  > ihtiyaçta; süreç `CONTRIBUTING.md`'de, "Bağımlılık kısıtları".
  > Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-3b eki".
  >
  > *6D-3b-2c (denetleyici kararı, 2026-10-15):* kısıt dosyasının
  > başlığına `CONTRIBUTING.md` işareti (üreteç değişikliği + bayraksız
  > yeniden üretim) ve `pr-risk-analysis.yml`'deki bayat "no Dependabot
  > pull request has ever existed" yorumu —
  > ~~ayrı PR, 2b'den sonra, #59'dan önce.~~
  > **Yapıldı (2026-10-15, 6D-3b-2c):** ayrı PR'da, 2b'nin merge'ünden
  > (#60) sonra ve #59'dan önce. Bu not öteki notlar gibi boş bir `>`
  > satırıyla ayrıldı ve sarıldı. Bu bölüm GitHub'da kod bloğu olarak
  > görünüyor; ayrım paragraf değil satır ayrımıdır.
- [x] **Faz 6D-7 — gizli bilgi ve e-posta taraması.** 6D-3b'den sonra,
      6E'den önce, ~~küçük bir PR~~ iki PR'da (kullanıcı kararı,
      2026-10-11/12; ikiye bölme K1, 2026-10-16): CI'a
      kalıcı bir gizli bilgi taraması, ve yazar ya da committer e-postası
      GitHub'ın noreply adresi olmayan bir commit'i kırmızı yapan bir
      kontrol.

  Bugünkü durum, kayıt için:
  - GitHub'da depo düzeyinde Secret Protection ve Push protection
    2026-10-11'de açıldı.
  - Hesapta "Keep my email addresses private" ve "Block command line
    pushes that expose my email" açık. Ama engelleme yalnız hesapta
    kayıtlı adresi tanıyor, ve geçmişteki commit'lerin adresi ondan
    farklı. Asıl koruma yerel ayar: depo düzeyinde `user.email` GitHub'ın
    noreply adresi (2026-10-12). Noreply kontrolünün CI'a girmesinin
    nedeni bu.
  - **Karar (kullanıcı, 2026-10-12): geçmiş yeniden yazılmaz.**
    Geçmişteki commit'lerin bir kısmı kişisel bir e-posta adresi
    taşıyor; kontrol yalnız bundan sonraki commit'lere uygulanır.

  **6D-7a yapıldı (2026-10-16):** e-posta kontrolü,
  `.github/workflows/commit-checks.yml`, job "Commit e-mail check".
  Yalnız bir PR'ın ya da `main`'e bir push'un aralığına bakar; kırmızıda
  yalnız commit hash'i ve alan basılır, adres basılmaz. Gizli bilgi
  taraması 6D-7b'de, ayrı bir PR'da (kullanıcı kararı, 2026-10-16).
  Ayrıntı: `KNOWN-DEBT.md`, "Faz 6D-7a eki". PR #62.

  **6D-7b yapıldı (2026-10-18):** gizli bilgi taraması, aynı iş
  akışında job "Secret scan": aynı aralıkta gitleaks (sabit sürüm ve
  sha256), depo kökünde `.gitleaks.toml` (varsayılan kurallar + üç
  yanlış alarm için iki dar izin listesi), taramadan önce çalışma anı
  pozitif kontrolü. Bulguda değer basılmaz. Ayrıntı: `KNOWN-DEBT.md`,
  "Faz 6D-7b eki".

  **K6 (kullanıcı kararı, 2026-11-05):** `main` için kural seti
  "main-koruma" 2026-11-05'te kuruldu — yalnız PR, üç zorunlu kontrol
  ("Lint & Test", "Commit e-mail check", "Secret scan"), silme ve
  force-push kapalı. İlk gerçek kullanım #68. Ayrıntı: `KNOWN-DEBT.md`,
  "Faz 6D-7 eki — K6".
- [x] `CONTRIBUTING.md`, issue şablonları *(şablonlar Faz 7b-2'de yazıldı, `67bf163`, 2026-12-25)*
      *(6E taraması, 2026-11-10: açık. `CONTRIBUTING.md` yarısı yapıldı —
      #19, `354c12d` (2026-09-02). Issue şablonları bilerek yazılmadı; aynı
      commit'in gövdesi: "ISSUE SABLONU YOK: sifir issue acilmis, 18 ogenin
      hepsi PR". ~~Kutunun
      "yapılmayacak" diye mi kapanacağı, yoksa bir sahiple mi açık kalacağı
      kullanıcı kararı bekliyor.~~ Kutu açık kalır; issue şablonlarının
      sahibi **Faz 7** (kullanıcı kararı, 2026-11-10).)*

### Faz 6E — Doğrulama ve test borcu

**Kapandı (2026-12-24), 6E-5'in merge'üyle geçerli.** On doğrulama sorusunun
onu da cevaplı (aşağıda). Kalan bulgular v1.1'de (`KNOWN-DEBT.md`), kalan işler
Faz 7'nin devir envanterinde.

| Paket | PR | Konu |
|---|---|---|
| 6E-1 | #72 | Depo taraması (yalnız belge) |
| 6E-2 | #73–#78, #80, #82–#87, #89, #93, #96, #97, #99–#101; kararların belge PR'ı #88 | Eksik testler; sınıflandırıcı, Jira çekimi, ayar kaydı, sır deposu ve sonuç dosyalarının kusurları |
| 6E-3a | #102 | Deterministik skor (d, e) |
| 6E-3b+3c | #103 | Ağ, maskeleme, yapay zekâ (a, b, c, f, g, h) |
| 6E-4+6E-3d | #104 | Altın set; pattern, benzerlik, serbest sorgu |
| 6E-3e | #105 | Ölçek ve eşzamanlılık (i, j) |
| 6E-5 | bu belge PR'ı | Kapanış ve Faz 7 envanteri |

Testler (Windows): 744 passed, 1 skipped, xfail yok (2026-11-10, #72'nin
gövdesi) → 2012 passed, 1 skipped, 12 xfailed (2026-12-24, `425ad0b`). 12
xfail'in hepsi sahipli bir kusuru belgeliyor: 9'u v1.1, 3'ü Faz 7. Aynı dönemde
giren #81, #94, #95 ve #98 (güvenlik) ile #79 ve #92 (Dependabot) 6E'den değil.

**Sıra: 6D-3b → 6E → Faz 7** (kullanıcı kararı, 2026-10-11). "6E" Faz 6A'dan
beri yukarıdaki iki Faz 3 test maddesinin ve `KNOWN-DEBT.md`'deki birkaç
satırın hedef etiketiydi, ama faz olarak hiç açılmamış, kapsamı yazılmamıştı.
Bu bölüm onu tanımlıyor.

*Not (2026-10-12):* Faz 6D-7 (gizli bilgi ve e-posta taraması) 6D-3b ile 6E
arasına girdi; sıra 6D-3b → 6D-7 → 6E → Faz 7 (kullanıcı kararı).

**İlk iş — depo taraması**, kapsamın geri kalanından önce:
- [x] Bu dosyada işaretlenmemiş `[ ]` / `[~]` kutular — tamamlanmış fazlarda
      kalanlar dahil (2026-10-11'de Faz 0, 1, 2, 3, 5 ve 6'da var).
      **Yeniden tarandı (6E-5, 2026-12-24).** Bitmiş fazlarda 5 açık kutu var:
      Faz 1'de `dra --version` ve `BASLAT.bat`, Faz 5'te gömülü CSS ve risk
      rengi, Faz 6'da issue şablonları. Beşinin de sahibi Faz 7, yanlarında
      yazılı. Öteki açık kutular Faz 7'nin, bitiş kontrol listesinin ve v1.1
      listesinin kendi maddeleri.
- [x] `KNOWN-DEBT.md`'de sahibi ya da tetikleyicisi olmayan satırlar.
      **Yeniden tarandı (6E-5, 2026-12-24).** "Borç / İşaret" tablolarındaki 132
      açık satırın hepsinde sahip ya da tetikleyici var; sahibi 6E olan yok.
      Tablosuz bölümlerde bir sahipsiz kayıt (chromadb'nin yetim bıraktığı
      klasör) ve koşulu gerçekleşmiş bir kayıt (streamlit'in `page_link`
      erişimcisi) bulundu; ikisi de v1.1 (durma kuralı).
- [x] `KNOWN-DEBT.md:1448`'in "ilk Dependabot PR'ı" tetikleyicisi çoktan
      çalışmış — #24'ten beri Dependabot PR'ları var — ama kayıt
      güncellenmemiş; tetikleyicisi çalışmış bir borç olarak ele alınır
      (denetleyici kararı, kullanıcı onaylı, 2026-10-15; 6D-3b-2c'de
      görüldü). **Yapıldı (6E taraması, 2026-11-10).** Satır "ateşlendi
      2026-09-08" notunu aldı. Kanıt: #24'ün head'inde "Analyze PR Risk"
      `skipped`. Taramanın bulduğu öteki ateşlenmiş tetikleyiciler de aynı
      commit'te işlendi: "ilk 'yeni bulgu' kırmızısı" satırı, dolaylı paket
      satırının ikinci ateşleme işaretçisi, `save_multiple_env` `OSError`
      satırı (K-E11) ve 6B'ye bağlı iki kayıt.
- [x] Depo genelinde "sahipsiz", "no phase owns" ve işaretsiz "Trigger:"
      ifadeleri. **Yeniden tarandı (6E-5, 2026-12-24, `git grep`).** İşaretsiz
      tek "Trigger:" hâlâ `.streamlit/config.toml:44`; sahibi `KNOWN-DEBT.md`'nin
      gömülü CSS satırında (Faz 7). Öteki geçişler tarihsel anlatım, kural metni
      ya da arayüzün "Sahipsiz Bug" başlığı.
- [x] Kullanıcının devir belgesindeki Faz 7 kuyruğunun her maddesinin depoda
      bir kaydı olması (belgenin kendisi depoda değil). **Yeniden bakıldı (6E-5,
      2026-12-24):** aşağıdaki kuyruğun her maddesinin kaydı duruyor. chromadb
      telemetrisi 6E'de cevaplandı; öteki açık maddeler Faz 7'nin envanterinde.

  Kuyruk, aynen (kaynak: kullanıcının 2026-10-06 tarihli denetleyici devir
  belgesi; denetleyici 2026-10-11'de aktardı). Tarama her maddenin depoda
  kaydı olup olmadığını ve sahibini belirler.

  *6E-1 taraması (2026-11-10).* Bir kutu "kaydı var" diye işaretlendiyse
  maddenin kendisi bitmiş değildir; iş kayıttaki sahibinde sürer.

  - [x] `.gitattributes` — kaydı: `KNOWN-DEBT.md`, "`.gitattributes` yok"
        satırı; sahibi **Faz 7**
  - [x] `requirements-dev.txt`'in UTF-8 / cp1254 sorunu — kaydı:
        `KNOWN-DEBT.md`, "`requirements-dev.txt` UTF-8 olmayan yerelde"
        satırı; sahibi **Faz 7**
  - [x] README'deki yerinde yükseltme adımı (CVE düzeltmesi getirmiyor) —
        kaydı: `KNOWN-DEBT.md`, "`README.md`'nin Development adımı" satırı;
        sahibi **Faz 7**
  - [x] TLS mekanizmasının ayrışması (openai/httpx2 → işletim sistemi güven
        deposu; groq/httpx → certifi) — kaydı: `KNOWN-DEBT.md`, "httpx2
        TLS'i işletim sistemi güven deposundan doğruluyor" bölümü; sahibi
        **Faz 7**
  - [x] chromadb telemetrisi ("kazara kapalı" — 6E'nin b sorusuyla
        bağlantılı) — kaydı: aşağıda, Doğrulama soruları **b**; ~~sahibi
        **6E**~~ *2026-12-24:* 6E-3b ölçtü (0 bağlantı); açıkça kapatılması
        **v1.1** (`KNOWN-DEBT.md`, "6E-3b+3c")
  - [x] `module-map.json`'un genişliği (PR risk raporlarının çoğu "NOT
        ASSESSED") — kaydı: `KNOWN-DEBT.md`, "Kapsamın iki katmanı var ve
        boşluk ikisinde de" paragrafı ve tablo satırı. Satır kurala uygun:
        tetikleyicisi "`module-map.json` bir daha genişletildiğinde".
  - [x] kullanılmayan doğrudan pinler (numpy, pytest-cov) — iki ayrı kayıt:
        - **numpy:** `src/` ve `tests/` altında import eden dosya 0
          (2026-11-10). Kaydı yeni açıldı: `KNOWN-DEBT.md`, "Doğrudan
          `numpy` pini — 6E-1 taraması" bölümü. Sahibi **Faz 7**
          (temizlik). *2026-12-25:* pin kalktı (`514c756`).
        - **pytest-cov:** kullanılmıyor değil, bilerek elle kullanılıyor.
          Yukarıdaki Faz 3 bölümünde "Kapsam rozeti reddedildi, `pytest-cov`
          kurulu, isteyen elle çalıştırır" kararı var. 6E keşfi 2026-11-09'da
          onunla kapsam ölçtü.
  - [x] `.streamlit/config.toml` yorumu (6D-6b'de: kapanmış 6D-4a işinin
        izi olduğu bulundu — taramada "kapandı" diye işaretlenebilir) —
        kaydı: `KNOWN-DEBT.md`, "Faz 6D-6 eki", gömülü CSS satırı; sahibi
        **Faz 7**. Yoruma bu taramada dokunulmadı (kullanıcı kararı K-E8).
  - [x] masaüstü özelliğinin (`requirements-desktop.txt`, keyring) gerçek
        ortamda doğrulanması — kaydı: Faz 7, "`desktop` extra'sını bu
        makineye kur" maddesi
  - [x] README, CHANGELOG, v1.0.0, demo, temiz makinede "5 dakikada
        çalıştır", KNOWN-DEBT v1.1 gözden geçirmesi (ROADMAP Faz 7'de kaydı
        var mı) — var, hepsi Faz 7'de:
        - "README sıfırdan"
        - "`CHANGELOG.md` + `v1.0.0` git tag + GitHub Release"
        - "Streamlit Cloud demo"
        - Kalite kontrol listesindeki "Temiz bir makinede `pipx install`"
        - v1.1 listesindeki "Faz 7'nin v1.1 değerlendirmesinden çıkacaklar"

  Denetleyici sohbetinde geçen sahipsiz küçük işler (2026-10-06 → 10-11):

  - [x] uzak `fix/secret-layer-i18n` dalı (#15'ten kalan, merge edilmiş) —
        Mustafa 2026-10-16'da sildi. 2026-11-10'da `git ls-remote origin`'de
        yalnız `refs/heads/main` var.
  - [x] Actions listesinde `active` görünen iki silinmiş ölçüm workflow'u
        (`olcum-pip-audit.yml`, `olcum-pip-audit-4d2.yml`) ve 6D-3b-1'in
        ekleyeceği üçüncüsü
        *(6E-1 taraması, 2026-11-10: üçü de hâlâ `active` (GET
        `actions/workflows`). Her birinde bir koşu var, hepsi `pull_request`
        ve `success`:*
        - *`olcum-pip-audit.yml`: 37003478350 (2026-10-02)*
        - *`olcum-pip-audit-4d2.yml`: 37616218735 (2026-10-07)*
        - *`olcum-6d3b-1.yml`: 38241498766 (2026-10-12)*

    *Temizliği Mustafa GitHub arayüzünden yapacak (kullanıcı kararı
    K-E10). Kutu 6E-5'te kapanır.)*

    **Kapandı (2026-12-24, GET ile bakıldı):** üç koşu da silinmiş (404)
    ve üç workflow artık listede yok; listede kalan 5'i deponun 4 iş
    akışı ve Dependabot'unki.
  - [x] `%TEMP%`'teki eski `dra-*` klasörleri (conftest kum havuzu
        temizliği ölçülecek) — **ölçüldü ve temizlendi (6E, 2026-11-10).**
        - 2026-11-09'daki iki tam pytest koşusu yeni bir `dra-*` klasörü
          bırakmadı; conftest kendi kum havuzunu temizliyor.
        - Kalan 7 eski klasör tek tek silindi:
          - `dra-tests-*` × 5 (2026-08-12 → 2026-10-06)
          - `dra-wheel` ve `dra-wheel-control` (2026-08-29)
        - Hepsi boştu; yalnız birinde boş bir `data/` alt klasörü vardı.
        - Silmeden önce hiçbirini kullanan süreç yoktu. Silmeden sonra
          `dra-*` sayısı 0.
  - [x] 6D-6c duman testindeki ayrıştırılamayan "-Infinity" konsol hatası
        (kullanıcıda görülmedi) — kaydı: `KNOWN-DEBT.md`, "Faz 6D-6 eki",
        6D-6c bölümü, "Duman testinde ayrıştırılamayan bir gözlem". Borç
        satırı bilerek açılmadı: hata yeniden üretilemedi.

  *6E-1 taraması (2026-11-10), bu listenin dört üst kutusunun durumu.*
  Hepsi tarandı ama işaretlenmedi:
  - **İşaretsiz kutular.** Bitmiş fazlardaki 22 kutudan 15'i kanıtla
    kapandı. Açık kalan 7'nin gerekçesi kutuların yanında. ~~Üçü kullanıcı
    kararı bekliyor: `__version__` / CLI, risk rengi, issue şablonları.~~
    *2026-11-22:* üçünün sahibi **Faz 7** (kullanıcı kararı, 2026-11-10);
    sahipler kutuların yanında.
  - **Sahipsiz KNOWN-DEBT satırları.**
    - Tablolarda sahibi de tetikleyicisi de olmayan açık satır kalmadı.
    - Düzyazıdaki sahipsiz kayıtlardan kurala uyanlar sahiplendi. ~~Kurala
      uymayan 9 kayda sahip yazılmadı; kullanıcı kararı bekliyor.~~
      *2026-11-22:* kurala uymayan 9 kaydın sahibini kullanıcı
      2026-11-10'da verdi; sahipler `KNOWN-DEBT.md`'de kayıtların
      yanında:
      - **Faz 7:** `calculate_risk_score`'un kullanılmayan parametresi.
      - ~~**6E:**~~ başarısız sonuç yazımının gösterilmemesi (6E-2, karar 1a,
        2026-11-22); sıfır-skor guard'ı ve `_days_since`'in naive saati
        (6E-3a, karar 2a, 2026-11-22). *2026-12-24:* üçü de kapandı
        (`c1ddf9a`, `bf798c2`, `fc08d7c`).
      - **v1.1:** istisna metinlerinin çevrilmemesi, kör nokta tazelik
        penceresi, `/blind-spots` `params`'ı, `classify_bugs` kalıcılığı.
      - ~~**Açık soru Q-A'ya bağlı:**~~ **6E-3e** (Q-A (a), 2026-12-22):
        iki sürecin aynı ChromaDB dizinini paylaşması. *2026-12-24:*
        kapandı, API'nin kendi dizini var (`f6174f5`).
  - **İfade taraması.** Depo genelinde "sahipsiz", "no phase owns" ve
    işaretsiz "Trigger:" arandı. Tek işaretsiz "Trigger:"
    `.streamlit/config.toml`'da; sahibi `KNOWN-DEBT.md`'deki gömülü CSS
    satırında (Faz 7). Yoruma dokunulmadı. Öteki geçişler tarihsel
    anlatım.
  - **Kuyruk.** Her maddenin depoda kaydı var (yukarıda).

  Bu dört kutu, kararlar işlenince en geç 6E-5'te işaretlenir.
  *2026-12-24:* işaretlendi, kanıtları kutuların yanında.

**Kapsam:**
- [x] Aşağıdaki **Doğrulama soruları** — her biri ölçülerek cevaplanır.
      **Kapandı (6E-5, 2026-12-24):** a'dan j'ye on sorunun hepsinde cevap ve
      kanıt var. Kanıt a, d, e ve j'de testler; b'de `SECURITY.md`'nin
      envanteri; h'de ölçüm, kalanları `KNOWN-DEBT.md`'de; i'de aşağıdaki tablo.
      c, f ve g yalnız kullanıcının 15 çağrılık koşusuna dayanıyor; ham çıktısı
      depoda değil, ölçüm arşivinde. Başlıkların durumu aşağıda.
- [x] `parse_adf_to_text` testi (`jira_client.py`; yukarıda, Faz 3 bölümü).
      Yapıldı: 6E-2a, `4aa02bd` (2026-11-11).
- [x] `component_classifier` testleri (yukarıda, Faz 3 maddesinin kalan
      yarısı). Yapıldı: 6E-2b, `7193e03` (2026-11-11). Kusurların düzeltmesi
      6E-2'nin 4. PR'ında, tam süreçle (kullanıcı kararı K-E3).
- [x] `save_multiple_env` yolunda `OSError`'ın UI'a ham traceback olarak
      çıkması (`KNOWN-DEBT.md`, "`.env` yazıcısının 6A sonrası bıraktıkları").
      Yapıldı: 6E-2 PR3, `1b25521` + `228d903` (2026-11-11; kullanıcı kararı
      K-E4). Beş çağrı yeri `call()` sınırından geçiyor; kanıt AppTest ve
      statik bekçi.
- [x] Jira çekiminin sessiz veri kaybı: sayfa hatasında `bugs.json`'un
      kısmi listeyle ya da `[]` ile ezilmesi (K1/K2), 10.000 kayıt tavanının
      sessizliği (K3), yazma hatasının yutulması (K4) (`KNOWN-DEBT.md`,
      "`JiraClient` kusurları"). Yapıldı: 6E-2 PR5, `24fc2a6` + `4f43ffd`
      (2026-11-13; kullanıcı kararları K1/K2(a), K3(a), K4(a)). Yazım atomik;
      kanıt iki xfail'in kalkması, sıkılaştırılmış testler ve AppTest.
- [x] Ayar kaydının hata yolları: çok anahtarlı kaydın bütün olarak
      tutarlılığı ve sır gölgelenmesi (T1), `.env`'e yazılamayan API key'in
      sessizliği (T2), dil seçicinin ham `OSError`'ı, `POST /refresh`'in 500
      `detail`'indeki istisna metni (`KNOWN-DEBT.md`, "`.env` yazıcısının 6A
      sonrası bıraktıkları" ve "`JiraClient` kusurları"). Yapıldı: 6E-2 PR6,
      `a8d0411` + `09452a7` + `b6a690e` + `0ac7e84` (2026-11-17; kullanıcı
      kararları T1(a)/T2(a) 2026-11-11, `/refresh` 2026-11-17). Kanıt: T1'in
      beş testi ve dil seçicinin AppTest'i M10 kodunda kırmızı ölçüldü, bu
      PR'la yeşil. Keşifte ölçülen üç kusur xfail(strict) ile belgelendi
      ("6E-2 PR6 keşfinde belgelenen kusurlar").
- [x] Kullanıcıya görünen mesajlar: `api.py`'nin analiz uçlarındaki altı
      500 dalı (`POST /analyze` `LLMError` ve genel, `POST /webhook/jira`,
      `GET /patterns`, `GET /patterns/{bug_key}/duplicates`,
      `GET /blind-spots`) istisna metnini yanıta koyuyordu; senkronun başarı
      satırı `st.rerun()` ile kayboluyordu (`KNOWN-DEBT.md`, "`api.py`:
      istisna metni yanıta giren öteki uçlar" ve "6E-2 PR6 keşfinde
      belgelenen kusurlar"). Yapıldı: 6E-2 PR7, `e8c61f8` + `8a0b070`
      (2026-11-17; kullanıcı kararları 3a ve K-E3). Kanıt: altı API vakası
      ve iki AppTest M11 kodunda kırmızı ölçüldü, bu PR'la yeşil; PR6'nın
      xfail(strict) testi normal teste döndü. 4xx/429 dalları v1.1 (karar
      4a); sır deposunun iki kusuru 6E, PR8 (kararlar 1a/2a).
- [x] Sır deposunun iki kusuru: API sunucusunun başlangıcı depodaki API
      key'i görmeyip yenisini `.env`'e düz metin yazıyordu (Y1); Ayarlar'da
      silinen bir sır depoda ve kullanımda kalıyordu (Y2) (`KNOWN-DEBT.md`,
      "6E-2 PR6 keşfinde belgelenen kusurlar"). Yapıldı: 6E-2 PR8, `b60337a`
      + `7ef26b4` (2026-11-17; kullanıcı kararları 1a/2a). Kanıt: PR6'nın iki
      xfail(strict) testi normal teste döndü; dört Y1 ve beş Y2 testi 9757edf
      kodunda kırmızı ölçüldü, bu PR'la yeşil. Ayarlar'ın dört başarı satırı
      ölçüldü ve xfail(strict) ile belgelendi (düzeltme 6E, ayrı PR).
- [x] Ayarlar'ın dört başarı satırı (Jira, LLM, Uygulama, API key)
      `time.sleep(1)` + `st.rerun()` ile kayboluyordu (`KNOWN-DEBT.md`, "6E-2
      PR6 keşfinde belgelenen kusurlar"). Yapıldı: 6E-2 PR9, `4716f0c`
      (2026-11-18; K-E3'ün ikinci adımı). Kanıt: PR8'in xfail(strict) testi
      normal teste döndü; dört vakası ve API key sıra testi f639bc5 kodunda
      kırmızı ölçüldü, bu PR'la yeşil. Okunamayan depo ölçüldü ve iki
      xfail(strict) testiyle belgelendi (düzeltme 6E, ayrı PR).
- [x] Okunamayan depo: Ayarlar okunamayan bir sırrın alanını boş ve
      açıklamasız gösteriyordu; o alanla kaydetmek "kaydedildi" diyordu,
      depo bir anda okunabilir olunca kullanıcının hiç görmediği sırrı
      siliyordu (`KNOWN-DEBT.md`, "6E-2 PR6 keşfinde belgelenen kusurlar").
      Yapıldı: 6E-2 PR10, `25143ad` + `de36783` (2026-11-18; kullanıcı
      kararı (a)). Kanıt: PR9'un iki xfail(strict) testi normal teste döndü
      (birinin iddiası değişti); keşifte ölçülen üçüncü yüz (boşaltılan ama
      okunamayan sır) cdb23f2 kodunda "kaydedildi" diyordu, bu PR'la
      `error.os`. Okunamayan depoda API key'in sessizce değişmesi ölçüldü ve
      açık satır oldu (sahip önerisi 6E).
- [x] Okunamayan depoda API key sessizce değişiyordu: sunucu başlangıcı ve
      Ayarlar'ın "Üret" düğmesi okunamayan anahtarın yerine yenisini üretip
      `.env`'e düz metin yazıyor, depodaki eskiyi eziyordu (`KNOWN-DEBT.md`,
      "6E-2 PR6 keşfinde belgelenen kusurlar"). Yapıldı: 6E-2 PR11,
      `05f0b92` + `c4536d0` (2026-11-18; kullanıcı kararları 1 (iii), 2 (a),
      3 (a)). Kanıt: 15 yeni testin 12'si 5b9ed4e kodunda kırmızı ölçüldü
      (biri yalnız yeni katalog anahtarı yüzünden), bu PR'la yeşil; üçü
      regresyon. PR10'un öteki üç açık satırı v1.1 (karar 2a).

*6E-2'nin kalanı (kullanıcı kararı 1a, 2026-11-22).* 6E-2 aşağıdaki altı kutu
(altıncısı 2026-12-22'de eklendi, karar 3a) kanıtla kapanınca kapanır (K-E8). Kaynak: `KNOWN-DEBT.md`, "6E keşfinde
bulunan küçük test boşlukları" ve "Failed result writes are logged, not
surfaced". Sıfır-skor guard'ı ve `_days_since` 6E-3a'da (karar 2a).

- [x] `api.py`'nin kalan HTTP testleri: `/analyze`, webhook, `/patterns`,
      duplicates ve `/blind-spots`'un 500 dışındaki yolları, ve testi
      olmayan sekiz uç. Yapıldı: 6E-2 PR18, `3b65413` + `055eebd` (2026-12-22).
      Kanıt: `tests/test_api_endpoints.py`, 78 durum + 10 `xfail(strict)`;
      `api.py` kapsamı satırda 125/145 → 145/145, dalda 6/10 → 10/10;
      95 mutasyonun 95'i kırmızı (74'ünü önceki HTTP testleri görmüyordu),
      öngörülen iki mutasyon daha hayatta kaldı. Ölçülen dört kusur
      düzeltilmedi (K-E3(a); `KNOWN-DEBT.md`, "6E-2 PR18 HTTP testlerinde
      ölçülen kusurlar").
- [x] `adapters/results_repository.py` testleri: var olan dosyanın
      okunması, karantina, `upsert_result`, `append_webhook_result`,
      `save_defect_density`, `_write_json`. Yapıldı: 6E-2 PR12, `28f2633`
      (2026-11-22). Kanıt: `tests/test_results_repository.py`, 13 test;
      kapsam satırda 32/67 → 67/67, dalda 1/4 → 4/4; 17 mutasyonun 17'si
      hedef testini kırmızıya çevirdi.
- [x] `ui/results.py` testleri (`display_analysis_result`). Yapıldı: 6E-2
      PR16, `8b7b87f` + `cc288d6` (2026-12-22). Kanıt: `tests/test_ui_results.py`,
      16 durum + 2 `xfail(strict)`; kapsam satırda 25/31 → 31/31, dalda
      6/14 → 14/14; 23 mutasyonun 23'ü hedef testini kırmızıya çevirdi
      (ikisi test düzeltmesinden sonra).
- [x] `cli.py` testleri (bugünkü `main()`; `dra --version` Faz 7). Yapıldı:
      6E-2 PR16, `ff71a47` (2026-12-22). Kanıt: `tests/test_cli.py`, 7 durum;
      kapsam satırda 0/10 → 10/10, dalda 0/2 → 2/2; 11 mutasyonun 10'u
      kırmızı, kalan biri eşdeğer.
- [x] Başarısız sonuç yazımının gösterilmemesi: önce `xfail(strict)` ve
      `KNOWN-DEBT.md` kaydı, sonra ayrı PR'da düzeltme (K-E3). Düzeltme bir
      HTTP ucunun yanıtını değiştirirse önce kullanıcı kararı. *İlk adım
      yapıldı (6E-2 PR12, `c141916`): altı `xfail(strict)` ve KNOWN-DEBT
      kaydı.* Yapıldı: 6E-2 PR13, `c1ddf9a` + `13a55b2` + `950d13d`
      (2026-11-22; kullanıcı kararları (a), 1a, 2a). Kanıt: altı
      `xfail(strict)` testi savları değişmeden normal teste döndü; üç ucun
      yanıtında `persisted`, analiz sayfasında uyarı, atomik yazım; tam süit
      1146 passed / 0 xfailed.
- [x] LLM'in yanlış türde verdiği alanlar (`reasoning`, `affected_modules`,
      `test_scenarios`, `recommended_actions`) diske yazılmaz. Yapıldı: 6E-2
      PR17, `8a641c5` (2026-12-22; kullanıcı kararı 3a, 2026-12-22). Kanıt:
      `tests/test_llm_output_validation.py`, 92 durum + 2 sayfa testi (83'ü
      düzeltmeden önce kırmızı); üç ucun durum kodu ve gövdesi aynı;
      22 mutasyonun 22'si kırmızı, 23.'sü eşdeğer.

**6E-2 kapandı (2026-12-22; kullanıcı kararı (a), 2026-11-22) — 6E-2 PR18'in
merge'üyle geçerli.** Yukarıdaki altı kutu ve 6E kapsamının 6E-2 kutuları
kanıtla işaretli (K-E8). PR'lar: PR1 #73, PR2 #74, PR3 #75, PR4 #76, PR4b #77,
PR4c #78 (2026-11-11 – 11-13); PR5 #80, PR6 #82, PR7 #83, PR8 #84, PR9 #85,
PR10 #86, PR11 #87 (2026-11-16 – 11-22); kalanı PR12 #89, PR13 #93, PR14 #96,
PR15 #97, PR16 #99, PR17 #100 (2026-11-22 – 12-22) ve PR18. Kararların belge
PR'ı #88. Kapanış 6E'nin bütününü kapsamıyor: doğrulama soruları (6E-3 ve
sonrası) açık.

#### Doğrulama soruları

Kalıcı bir liste: kullanıcı ekledikçe büyür. Cevaplanan soru silinmez;
kutusu işaretlenir, cevabı ve ölçümü yanına yazılır. 2026-10-11'deki sorular:

- [x] **a. Anonimleştirici gerçekten çalışıyor mu, hangi veri tipleri
      maskeleniyor?** Sağlayıcıya **giden** isteğin gövdesi yakalanarak
      doğrulanır — 6D-4e'nin yöntemi: gerçek SDK istemcisi, sahte taşıma
      (`MockTransport`), `tests/test_llm_sdk_contract.py`.
      **Cevap (6E-3b, 2026-12-23; gerçek SDK istemcisi, yerel sahte sunucu):**
      eksikti. 54 değer türünün 17'si maskeleniyordu; webhook'tan ADF gelen
      açıklamada hiçbiri. Şimdi 44'ü, altı yolda, iki dilde ve ADF'de aynı.
      Kalan 10'u kasıtlı: ad-soyad, kullanıcı adları, Jira hesap kimliği,
      şemasız adres, sunucu adı, dosya yolu, IPv6, MAC. Modül adları hiçbir
      zaman maskelenmiyor. Örnek verinin 80 metni değişmeden geçiyor. Kanıt:
      `tests/test_masking_kinds.py`, `test_webhook_description.py`; tür
      listesi `SECURITY.md`.
- [x] **b. Makineden hangi veriler çıkıyor?** LLM sağlayıcısı, chromadb
      telemetrisi (bugün posthog'un `capture()` imza hatasıyla düşüyor, yani
      kazara kapalı görünüyor — ölçülmedi; `KNOWN-DEBT.md`, "Faz 6D-6 eki"),
      ve başka ne varsa. Çıktı bir envanter.
      **Cevap (6E-3b, 2026-12-23; Python denetim kancası, tarayıcının ağ
      kaydı):** envanter `SECURITY.md`, "What leaves the machine". Bug verisi
      yalnız LLM sağlayıcısına gidiyor. chromadb telemetrisi 0 bağlantı: kazara
      kapalı olduğu ölçüldü. Kancanın sınırı: Python dışı bağlantıyı görmüyor;
      `netstat` örneklemesinde böyle bir bağlantı çıkmadı.
- [x] **c. Yapay zekâ analizi ne kadar tutarlı?** Aynı girdi, tekrarlanan
      çağrılar. Gerçek API kotası harcanacağı için küçük, sabit bir örnekle
      planlanır.
      **Cevap (6E-3c, 2026-12-23; kullanıcının koşusu, Groq
      `openai/gpt-oss-120b`, 15 çağrı, sentetik veri):** sonuç kararlı, ifade
      değil. Skor ve seviye 15/15 doğru aktarıldı, etkilenen modüller her
      tekrarda aynı, skorla çelişen yorum 0/15. Hiçbir iki cevap birebir aynı
      değil: kelime benzerliği yorumda 0,38–0,48, test senaryolarında
      0,18–0,36, önerilerde 0,10–0,25. Örnek küçük; tek model, tek gün.
- [x] **d. Deterministik hesaplamanın kapsamı yeterli mi?** LLM
      çağrılamadığında (anahtar yok, kota, 429) kullanıcı anlamlı bir sonuç
      alıyor mu; LLM'in yorumu deterministik skorla çelişebiliyor mu.
      **Cevap (6E-3a, 2026-12-22; gerçek SDK istemcisi, sahte taşıma):** genel
      bakış, `/risks` ve `/blind-spots` anahtar yokken, kota dolunca, 429, 401
      ve 500'de tam çalışıyor; analiz sayfası ve `/analyze` yalnız hatayı
      söylüyor, hazır skoru göstermiyor (v1.1). LLM skoru ve seviyeyi
      değiştiremiyor, ama yorum metni onlarla çelişebiliyor; ne sıklıkta
      olduğu 6E-3b+3c'de. Formül README'yle aynı: 20.001 rastgele modülde
      bağımsız kesirli hesapla en çok yarım puan fark. Kapsamdaki dört kusur
      (Jira dili, bileşensiz webhook, saat dilimi, sorgu eşlemesi) aynı PR'da
      düzeltildi. Kanıt: `tests/test_scoring_properties.py`,
      `test_without_llm.py`, `test_webhook_scoring.py`,
      `test_jira_status_category.py`, `test_query_module_match.py`;
      `KNOWN-DEBT.md`, "6E-3a: deterministik skorun ölçümü".

2026-10-11 akşamı eklenenler:

- [x] **e. Deterministik hesaplama kararlı mı?** Her çalıştırmada, her
      makinede, her açılışta aynı sonuç; tarihe bağlı hesaplar.
      **Cevap (6E-3a, 2026-12-22):** evet. Hash tohumu, süreç, bug ve alan
      sırası skoru değiştirmiyor. Tarihe bağlı olanlar: 30 günlük trend
      penceresi, `days_open` ve 14 günlük bayatlık; üçü de bilerek zamanla
      değişiyor. Pencere makinenin saat dilimine de bağlıydı (3000 saatin
      30'unda farklı skor), düzeltildi: dört saat diliminde fark 0. Kanıt:
      `tests/test_scoring_properties.py`, `test_trend_window.py`,
      `test_blind_spot_boundaries.py`.
- [x] **f. Yapay zekâ halüsinasyon görüyor mu?** Çıktıdaki bug numarası,
      modül ve sayılar girdide var mı.
      **Cevap (6E-3c, aynı 15 çağrı):** uydurma modül 0, uydurma bug numarası
      0; girdide olmayan iki sayı doğru türetme (5/11 = %45). Uydurma genel
      cümlelerde: "%80'i Ödeme'de" (5/11), "açık bug'lar düşük öncelikli"
      (High ve Highest var), var olan testler hakkında girdide bulunmayan
      iddialar. Yorum okunurken bunlar doğrulanmalı. Açıklamadaki komut
      enjeksiyonuna uyulmadı (1 deneme).
- [x] **g. Yapay zekâ neyi referans alıyor?** Gönderilen bağlam, ve
      iddiaların kaynağa bağlanabilirliği.
      **Cevap (6E-3c, aynı 15 çağrı):** modülün adı 15/15, skoru 14/15 yorumda
      geçiyor; açık oranı, yoğunluk ve trend kullanılıyor, anılan benzer
      bug'ların hepsi gerçek. Serbest sorguda skorun modülü prompt'ta
      yazmıyordu, düzeltildi.
- [x] **h. Bağlam sağlam mı?** Kesilme, sıralama, dil; anonimleştirmenin
      anlama etkisi — a ile birlikte ölçülür.
      **Cevap (6E-3b, 2026-12-23):** 40 örnek bug'da eksik alan 0. Açıklama 500
      karakterde kesiliyor. Dil 14/15 doğru; açıklaması boş tek kelimelik bir
      kayda İngilizce cevap geldi. Maskeli değer yorumda geri geliyor, üç
      listede `[EMAIL_001]` olarak kalıyor. Kalanlar: `KNOWN-DEBT.md`,
      "6E-3b+3c: ağ, maskeleme ve yapay zekâ ölçümü".

Soruların toplandığı başlıklar (aynı gün):

1. **Deterministik doğruluk** — formül ve eşik gerekçesi, sınır durumlar,
   Jira durum eşlemesi, sessizce düşen veri.
2. **Yapay zekâ güvenilirliği** — komut enjeksiyonu, sağlayıcılar arası
   tutarlılık, model sürümü kayması, dil tutarlılığı, bozuk cevaplar.
3. **Anonimleştirme ve veri güvenliği** — serbest metinde e-posta, IP,
   sunucu adı, API anahtarı; tutarlı maskeleme; günlüklere sızma.
4. **Pattern / benzerlik kalitesi** — kümelerin anlamı, 0.35 eşiği
   (`services/analysis_service.py`, `similarity_threshold`), Türkçe metin,
   kopya tespiti.
5. **Ölçek ve dayanıklılık** (kullanıcı kararı Q-A (a), 2026-12-22) — ölçümü
   6E-3e'de, *yapıldı 2026-12-24.*

Başlıkların kapanışı (6E-5, 2026-12-24); açık kalanların hepsi v1.1,
`KNOWN-DEBT.md`'de:

| Başlık | Cevaplayan | Açık kalan |
|---|---|---|
| 1. Deterministik doğruluk | d, e (6E-3a); sessizce düşen Jira verisi 6E-2 PR5 | Eşik ve ağırlıkların gerekçesi yazılı değil; canlı Jira doğrulaması; "6E-3a" tablosunun öteki satırları |
| 2. Yapay zekâ güvenilirliği | c, f, g, h (6E-3b+3c); bozuk cevaplar 6E-2 PR17 | Sağlayıcılar arası tutarlılık ve model sürümü kayması ölçülmedi; komut enjeksiyonu bir kez denendi; cevap şeması istenmiyor |
| 3. Anonimleştirme ve veri güvenliği | a, b, h (6E-3b) | Ad-soyad, sunucu adı gibi 10 tür bilerek maskesiz; `DEBUG` günlüğü prompt'u yazıyor; üç listede token'lar görünüyor |
| 4. Pattern / benzerlik kalitesi | 6E-4+6E-3d (aşağıdaki tablo) | Sınırların çoğu tutmadı; asıl çözüm çok dilli bir gömme modeli |
| 5. Ölçek ve dayanıklılık | i, j (6E-3e) | İlk yükleme ve Buglar sayfası yavaş; aynı programın iki kopyası dizini hâlâ paylaşıyor |

Beşinci başlığın soruları:

- [x] **i. Büyük projede ne oluyor?** 100, 1.000 ve 10.000 bug'da süre ve
      bellek.
      **Cevap (6E-3e, 2026-12-24):** 5.461 bug'dan fazlasında program
      açılmıyordu, düzeltildi (`60a5150`); 10.000 bug uçtan uca çalışıyor, en
      çok 1,0 GB bellekle. Skor, sorgu ve sonuç kaydı 10.000'de de bir
      saniyenin altında. Yavaş kalan iki yer v1.1: ilk yükleme ve pattern'leri
      her açılışta yeniden hesaplayan Buglar sayfası. Tablo aşağıda.
- [x] **j. API ile panel aynı anda yazarsa ne oluyor?** Aynı ChromaDB dizini
      ve aynı sonuç dosyaları (`KNOWN-DEBT.md`, ChromaDB dizininin
      paylaşılması).
      **Cevap (6E-3e, 2026-12-24):** ikisi de veri kaybettiriyordu: sonuç
      kayıtları kayboluyor, arama dizini kalıcı bozuluyordu. Artık sonuç
      dosyaları süreçler arası bir kilitle yazılıyor (`e877d18`), API da kendi
      dizinini kullanıyor (`f6174f5`; kullanıcı kararı (c)). Tablo aşağıda.

**Dördüncü başlığın cevabı (6E-4 + 6E-3d, 2026-12-24).** 80 sentetik kayıt ve
20 serbest sorguyla ölçüldü; etiketleri kullanıcı onayladı
(`tests/data/golden-set.json`, araç `tests/tools/golden_set_eval.py`). Kök
neden: gömme modeli (all-MiniLM-L6-v2) konudan çok **dili** ölçüyor. İlgisiz iki
Türkçe kaydın benzerliği (medyan 0,78), aynı konudaki bir Türkçe–İngilizce
çiftininkinden (0,52) yüksek; 0,35 eşiğini 861 çiftin 861'i geçti.

Test yarısı (38 kayıt), bileşen = onaylı etiket; köşeli parantez %95 aralık.
Sınırlar ölçümden önce yazıldı ve değiştirilmedi. Serbest sorgular bölünmedi ve
ayar için kullanılmadı.

| Ölçüt | Önce | Sonra | Sınır | Sonuç |
|---|---|---|---|---|
| Sınıflandırıcı, doğruluk | 21/38 = %55 [40–70] | 21/38 = %55 [40–70] | %75 | **tutmadı** |
| Sınıflandırıcı, en zayıf modül | Performance 0/4, Security 0/4 | aynı | %50 | **tutmadı** |
| Benzer bug, ilk 1 | 3/15 = %20 [7–45] | aynı | %60 | **tutmadı** |
| Benzer bug, ilk 3 | 4/15 = %27 [11–52] | aynı | %75 | **tutmadı** |
| Benzer bug, ilk 5 | 4/15 = %27 [11–52] | aynı | %85 | **tutmadı** |
| Kopya, kesinlik | 2/89 = %2 [1–8] | 3/34 = %9 [3–23] | %80 | **tutmadı** |
| Kopya, duyarlılık | 2/9 = %22 [6–55] | 3/9 = %33 [12–65] | %50 | **tutmadı** |
| Pattern, kesinlik | 5/109 = %4,6 [2–10] | 31/52 = %59,6 [46–72] | %60 | **tutmadı** |
| Pattern, duyarlılık | 5/37 = %14 [6–28] | 31/37 = %84 [69–92] | %50 | sınırı geçti, *aşağıda* |
| Pattern, F1 | %6,8 [3–15] | %69,7 [58–79] | %55 | sınırı geçti, *aşağıda* |
| *Temel çizgi: aynı modüldekileri grupla* | *31/52, 31/37, F1 %69,7* | *aynı* | | |
| Serbest sorgu, doğru modül | 14/20 = %70 [48–85] | 17/20 = %85 [64–95] | %75 | tuttu, kesin değil |

- **Pattern:** sonuç temel çizgiyle birebir aynı, yani **bu sette modül
  gruplamasından fazlasını göstermedi**; "yeterli" denmiyor. Kazanç
  benzerlikten değil modülden geliyor. Bu sette bir modülde en çok 10 kayıt
  var; modülde yüzlerce kayıt olan bir projede kümeler 8 kişilik ve zayıf
  olabilir (çıkarım, ölçülmedi).
- **Serbest sorgu:** modülü adıyla anan 3/3 → 3/3; anmayan 11/17 → 14/17
  (Türkçe 4/9 → 7/9, İngilizce 7/8 → 7/8).
- **Sınıflandırıcı:** eşitlik kuralı (3a) geliştirme yarısında 28/42 → 30/42
  getirdi, test yarısında hiçbir kaydı değiştirmedi; kazanç doğrulanmadı.
- **Bileşen boşken** (sınıflandırıcı dolduruyor), test yarısı: serbest sorgu
  10/20 → 14/20; pattern F1 %4 → %15; kopya kesinliği 3/90 → 2/43,
  duyarlılığı 3/9 → 2/9, **düştü**.
- **Diller arası:** eşi yalnız öteki dilde olan 13 kaydın (iki yarı) hiçbiri
  ilk 5'te bulunmadı.

Ölçümün sınırları: set küçük ve sentetik; Inventory testte 1 kayıtla
ölçülemedi. Kayıtları yazan, sınıflandırıcının Authentication kelime listesini
bir önizlemede görmüştü, ötekileri görmedi. Yanlış kopya listesinde bazı test
kayıtlarının numaraları göründü. 3a'ya karar verilirken Performance 0/7 ve
Security 0/6 toplamları iki yarıda birden görülmüştü. Kopya kesinliği için bir
ara raporda geçen 5/9, yalnız 42 kayıtlık geliştirme dizinindeydi; asıl ölçümün
80 kayıtlık dizininde aynı yarı 5/95 → 6/37 (duyarlılık 5/8 → 6/8) verir: dizin
büyüdükçe yanlış aday artıyor.

**Beşinci başlığın cevabı (6E-3e, 2026-12-24).** Sentetik bug'larla ölçüldü:
Windows 11 Pro, AMD Ryzen 7 5800H (16 iş parçacığı), 16 GB bellek, gerçek
ChromaDB ve gömme modeli, sahte LLM, ağ bağlantısı yok.

*i. Ölçek.* 100 ve 1.000 bug: düzeltmeden önceki kod, üç koşunun medyanı.
10.000 bug: düzeltmeden sonraki kod, tek koşu; önceki kod 5.461'in üstünü
yükleyemiyordu.

| İş | 100 bug | 1.000 bug | 10.000 bug |
|---|---|---|---|
| İlk yükleme (bütün bug'lar gömülür) | 4,8 s | 32 s | 5,9 dk |
| Yeniden yükleme, değişiklik yok | 10 ms | 0,1 s | 0,9 s |
| 10 bug değişince | 0,3 s | 0,4 s | 1,2 s |
| Bütün modüllerin skoru | 1 ms | 3 ms | 20 ms |
| Serbest sorgu, skor | 26 ms | 27 ms | 46 ms |
| Kopya arama, bir bug | 33 ms | 27 ms | 55 ms |
| Bir sonuç kaydı (dosyada o kadar sonuç varken) | 12 ms | 46 ms | 0,4 s |
| Ana sayfa, yeniden açılış | 0,2 s | 0,6 s | 4,1 s |
| Pattern tespiti | 2,1 s | 24 s | 7,4 dk |
| Buglar sayfası | 2,3 s | 26 s | 7,6 dk |
| En yüksek bellek | 0,8 GB | 0,8 GB | 1,0 GB |

Düzeltmeler bu süreleri değiştirmedi: 100 bug'da iki kod dönüşümlü üçer kez
koşuldu, ilk yükleme 5,6 / 5,6 s, pattern 2,8 / 2,7 s. Makinenin hızı oturumdan
oturuma değişiyor: yeni kodun başka bir saatteki tek 1.000'lik koşusunda ilk
yükleme 39 s, pattern 31 s çıktı. API kendi dizinini ilk açılışta bir kez
kurar: 100 bug'da 5,7 s, 1.000 bug'da 38 s (üç koşunun medyanı).

*j. İki süreç aynı anda.* Senaryo başına 5 tekrar; "kayıp" = kaydedildi denip
dosyada olmayan sonuç.

| Senaryo | Önce | Sonra |
|---|---|---|
| Panel ve API 100'er sonuç, aralıksız | 29–31 kayıp, 76–81 kayıt reddedildi | 0 / 0 |
| Aynısı webhook geçmişinde | 29–32 kayıp, 78–79 ret | 0 / 0 |
| Biri yazarken öteki sürekli okuyor | 100 yazmanın 57–65'i ret; 12–17 okuma boş | 0 / 0 |
| Gerçekçi akış, 30'ar analiz | 0–2 kayıp, 5 tekrarda bir ret | 0 / 0 |
| Panel ve webhook akışı | 0–1 kayıp | 0 / 0 |
| ChromaDB: 1.200 bug + API'den 10 yeni | 10 bug aramadan kalıcı düşüyor, 5/5 | 5/5 sağlam |
| ChromaDB: 300 bug, toplam 1.200 yazma | 10 bug aramadan kalıcı düşüyor, 5/5 | 5/5 sağlam |
| ChromaDB: iki tarafta aynı anda 1.200 değişiklik | 1/5 sorgular hata veriyor | 5/5 sağlam |
| Boş dizinde aynı anda ilk açılış, 1.500 bug | 1/5 yükleme hatası, 2/5'te 1–2 bug düşüyor | 5/5 sağlam |
| Boş dizinde aynı anda ilk açılış, 200 bug | 5/5 sağlam | 5/5 sağlam |

- Kilit bir kayda 0,1 ms ekliyor (medyan).
- ChromaDB senaryoları, süre için sahte gömmeyle ölçüldü; ilki gerçek modelle
  yinelendi (önce 1/1 bozuk, sonra 1/1 sağlam).
- Linux'ta ölçülmedi: kilidin Linux yolunu yalnız CI'daki testler koşuyor.
  *Ek (2026-12-24, denetleyici):* artık ölçüldü. PR #105'in CI'ı 2013 passed,
  12 xfailed. Denetleyici Linux'ta iki süreçle aynı dosyaya 100'er sonuç yazdı;
  5/5 tekrarda 200 sonucun hepsi dosyadaydı.
- Önceden iki programla kullanılmış bir `data/chroma_db` kendiliğinden
  düzelmez; bir kez silinir (`KNOWN-DEBT.md`, "Two processes share one ChromaDB
  directory").

**6E'nin kalanı, kapalı liste (kullanıcı kararı, 2026-12-22):** 6E-3a →
6E-3b+3c → 6E-4+6E-3d → 6E-3e → 6E-5. Keşifte bulunan bir kusur bu listeye PR
eklemez (durma kuralı, `DECISIONS.md`). 6E-3b+3c'deki kullanıcı koşusuna bir
madde eklendi: Jira'nın iki dil başlığıyla İngilizce ad ve `statusCategory.key`
döndürdüğünün canlı doğrulaması (6E-3a, K1). *2026-12-23:* yapılamadı, kullanıcının
Jira sitesi kapalıydı (HTTP 404); v1.1. *2026-12-24:* liste bitti, 6E-5 son
paket.

Bekleyenler:

- [x] "5. Ölçek ve dayanıklılık" başlığı — eklendi (yukarıda; Q-A (a),
      2026-12-22). *2026-11-13:* 6E keşif raporunun bu başlıktaki ilk iki
      maddesi (10.000 kayıt sınırı, sayfa hatası) 6E-2 PR5'le cevaplandı;
      `KNOWN-DEBT.md`, "`JiraClient` kusurları".
- [x] Altın veri seti — **6E-4**, 6E-3d'den önce (kullanıcı kararı Q-B (a),
      2026-12-22): sentetik, yaklaşık 80 kayıt; aday kayıt ve etiketleri
      uygulayıcı üretir, kullanıcı onaylar. *2026-12-24:* yapıldı, 80 kayıt +
      20 sorgu; bütünlüğünü `tests/test_golden_set.py` tutuyor. Modül adları
      `module-map.json`'ınki değil sınıflandırıcınınki (K1, `DECISIONS.md`).
- [x] Pattern ve benzerlik kalitesi — **6E-3d**, 2026-12-24: ölçüldü, üç
      iyileştirme yapıldı (`663ad30`, `cd0d59e`, `b8eadac`); yukarıdaki tablo.
- [x] Ölçek ve dayanıklılık — **6E-3e**, 2026-12-24: ölçüldü, üç kusur
      düzeltildi (`f6174f5`, `e877d18`, `60a5150`); yukarıdaki iki tablo.
      Kalanlar v1.1: `KNOWN-DEBT.md`, "6E-3e: ölçek ve eşzamanlılık".

### Faz 7 — Vitrin (yarım gün)

#### Devir envanteri (6E-5, 2026-12-24)

Depoda sahibi Faz 7 olan her iş, tek listede: başta 58 madde. Ayrıntı ve ölçüm
kaydın kendisinde; bir iş biterse orada kapanır. KD = `KNOWN-DEBT.md`.

*2026-12-24, 7a'nın 1. PR'ı:* Faz 7 ikiye bölündü (karar 1a). **7a**: program
doğru kurulsun ve çalışsın, 4 PR. **7b**: README, demo, sürüm, 3 PR. 1, 2, 16
ve 55 kapandı; 14, 15, 45, 46, 47 ve 51 v1.1 listesine taşındı (karar 2a).
Kurulum ölçümünden 59 ve 60 eklendi. Numaralar değişmedi, kalan 50 madde.
Aynı PR listede olmayan iki kusuru da kapattı: panelin ağa açık olması
(`3e8c204`) ve taze kurulumun çökmesi (`c7127b6`).

*2026-12-24, 7a'nın 2. PR'ı (kurulum):* 3, 4, 7, 9, 10, 11, 59 ve 60 kapandı;
kalan 42 madde. Kararlar `DECISIONS.md`'de, ölçümler KD, "Faz 7a: kurulum ve
açılış ölçümü"nde. 5 ve 8, `install-check.yml` PR'da üç işletim sisteminde yeşil
olunca kapanır.

*2026-12-25, 7a'nın 3. PR'ı (kod temizliği):* 5, 6, 8, 13, 24, 27, 32–35,
38–44 ve 48 kapandı; kalan 24 madde. Listede olmayan bir kusur da kapandı:
parola kutusundan Tab ile çıkınca yazılan anahtar kayboluyor, sayfa yine
"kaydedildi" diyordu (`baca319`).

*2026-12-25, 7a'nın 4. PR'ı (düzen):* 25, 28, 29, 30, 36 ve 37 kapandı; 31 v1.1
listesine taşındı (karar 2a). Kalan 17 madde.

**7a kapandı (2026-12-25).** Dört PR: açılış (#107), kurulum (#109), kod
temizliği (#111), düzen. Program üç işletim sisteminde kurulup açılıyor, Docker
imajı konteynerde denendi, panel varsayılan olarak yalnız bu bilgisayara açık.
#111'in son commit'inde macOS kurulum denetimi hiç başlamadı: GitHub'da boş Mac
makinesi yoktu ("not acquired by Runner"). Kırmızı değil, koşulmamış sayılır;
Windows ve Ubuntu yeşildi. Kalan 17 madde 7b'nin.

*2026-12-25, 7b'nin 1. PR'ı (bağımlılıklar):* 12, 49, 50, 52, 53 ve 54 kapandı;
kalan 11 madde. Ölçümler KD, "Faz 7b-1: bağımlılık tazelemesi"nde. #113
birleşti (`d461840`), `main`'in CI'ı yeşil; Dependabot'un #110'u birleştirilmeden
kapandı. #113'te Windows ve Ubuntu kurulum denetimi yeşildi, macOS'unki hiç
başlamadı: "The job was not acquired by Runner of type hosted even after multiple
attempts", yanında GitHub'ın macOS kapasite uyarısı. Yeni paketler macOS'ta henüz
denenmedi (madde 62).

*2026-12-25, 7b'nin 2. PR'ı (vitrin):* 17–23 ve 26 kapandı; 61, 62 ve 63 eklendi,
kalan 6 madde. İki açık soru karara bağlandı. Ölçümler KD, "Faz 7b-2: herkese
açık demo ve README"de.

*2026-12-26, 7b'nin 3. PR'ı (sürüm hazırlığı):* 57, 58, 61, 62 ve 63 kapandı; yalnız
56 açık. Etiketi ve Release'i kullanıcı, bu PR birleştikten sonra oluşturur;
kapanışı v1.1'in ilk PR'ında işlenir, bunun için ayrı PR açılmaz. Ayrıntı KD, "Faz
7b-3: webhook ve sürüm hazırlığı".

*2026-12-26, sürüm:* 56 kapandı; envanterde açık madde kalmadı. Kapanış, v1.1'in ilk
PR'ı yerine README düzeltmelerinin PR'ında işlendi.

**Güvenlik ve doğru çalışma** (0 açık)

| # | İş | Kaydı |
|---|---|---|
| 1 | ~~`python -m defect_risk_analyzer.api`, `.env`'deki `API_HOST` ve `API_PORT`'u okumuyor ve sunucuyu `0.0.0.0`'da, yani bütün ağ arayüzlerinde açıyor. **İlk sırada**, README'nin başlatma yönergesiyle birlikte~~ — **kapandı** (`576fc84`, 2026-12-24) | KD, "6E-2 PR18 HTTP testlerinde ölçülen kusurlar" |
| 2 | ~~Sayı olmayan `GROQ_SLEEP` ayar yenilemeyi yarıda bırakıyor; sunucu da açılmıyor~~ — **kapandı** (`2408b56`, 2026-12-24) | KD, aynı bölüm |
| 3 | ~~Proje klasörü olmayan kurulumda veri dizini, programın o an çalıştığı klasöre düşüyor~~ — **kapandı** (`4d2946b`, 2026-12-24) | KD, "`_resolve_base_dir()` cwd fallback" |
| 4 | ~~Kurulum yolu kararı (`pip install -e` mi, `pipx` mi); kullanıcının kurulumu CI'ın kısıt dosyasını kullanmıyor~~ — **kapandı** (karar ve `32dbcc3`, 2026-12-24) | Aşağıda, `desktop` kutusu; KD, "Faz 6D-3b eki" |
| 5 | ~~Temiz makinede `pipx install` → `dra` → 5 dakikada çalışan dashboard; dil dosyalarının pakete girdiği de burada görülür~~ — **kapandı** (`install-check.yml`, PR #109: kurulum, demo ve panel birlikte en çok 119 s; yavaş ağda indirme uzar, 2026-12-25) | Kalite kontrol listesi; KD, "Paket verisi wheel'e giriyor mu" |
| 6 | ~~`desktop` eki gerçek makinede: üç sır kimlik deposuna taşınıyor mu~~ — **kapandı** (gerçek Windows deposunda sahte değerlerle; üçü de taşındı, 2026-12-25) | Aşağıda, `desktop` kutusu; Kalite kontrol listesi |
| 7 | ~~`BASLAT.bat`'ın gerçekten çalıştığı (Dockerfile yarısı kanıtlı)~~ — **kapandı** (baştan sona çalıştırıldı; Dockerfile'ın yeni satırları 4. PR'da ölçüldü, 2026-12-25) | Faz 1, açık kutu |
| 8 | ~~Windows, macOS ve Linux'ta çalıştığı~~ — **kapandı** (`install-check.yml` üç işletim sisteminde yeşil, PR #109, 2026-12-25) | Kalite kontrol listesi |
| 9 | ~~Hiçbir `.bat` dosyasına bağımlı olmadığı~~ — **kapandı** (pipx kurulumu `.bat`'sız çalıştı, 2026-12-24) | Kalite kontrol listesi |
| 10 | ~~README'nin Development adımı, eski bir ortamda dolaylı paketlerin güvenlik düzeltmesini getirmiyor~~ — **kapandı** (`32dbcc3`, 2026-12-24) | KD, "Mevcut bir venv'e yükseltme CVE düzeltmesini getirmiyor" |
| 11 | ~~`requirements-dev.txt` UTF-8 olmayan Windows'ta eski pip ile okunamıyor~~ — **kapandı** (`32dbcc3`, 2026-12-24) | KD, "`pip install -r requirements-dev.txt` UTF-8 olmayan yerelde düşüyor" |
| 12 | ~~OpenAI bağlantısı işletim sisteminin, Groq `certifi`'nin sertifikalarına güveniyor; kurumsal ağda ayrışabilir~~ — **kapandı** (ölçüldü ve belgelendi, kod değişmedi; karar 3a, 2026-12-25) | KD, "httpx2 TLS'i…"; `requirements-webhook.txt` yorumu |
| 13 | ~~Çalışma zamanı artıklarında sır ya da ham kullanıcı metni kalmadığı~~ — **kapandı** (sahte sırlarla ölçüldü: `.env` dışında yok, 2026-12-25) | Kalite kontrol listesi |
| 16 | ~~İngilizce veride "Olası Ortak Neden" `and`, `but` gibi bağlaçları öneriyor~~ — **kapandı** (`fc0958c`, 2026-12-24) | KD, "Faz 6D-6 eki", 6D-6b tablosu |
| 59 | ~~Örnek veri wheel'e girmiyor; wheel ve pipx kurulumunda demo boş~~ — **kapandı** (`cca9457`, 2026-12-24) | KD, "Faz 7a: kurulum ve açılış ölçümü" |
| 60 | ~~`dra` ilk açılışta Streamlit'in e-posta sorusunda bekliyor~~ — **kapandı** (`b6f2c71`, 2026-12-24) | KD, aynı bölüm |

**Vitrin** (0 açık)

| # | İş | Kaydı |
|---|---|---|
| 17 | ~~README sıfırdan: tanım, ekran görüntüsü, tek satır kurulum; her rozetin arkasında gerçek bir CI koşusu. Bir cümle de şirket ağı için (madde 12): ağ kendi kök sertifikasını kullanıyorsa `SSL_CERT_FILE` (OpenAI ve Groq) ve `REQUESTS_CA_BUNDLE` (Jira) o kökü de içeren tam bir sertifika dosyasını göstermeli~~ — **kapandı** (`a006d4d`, görüntüler `0e7b9dd`, 2026-12-25) | Aşağıda, kutu; Kalite kontrol listesi |
| 18 | ~~README'deki her komutun çalıştığı~~ — **kapandı** (geçici ortamlarda çalıştırıldı; tablo KD, "Faz 7b-2", 2026-12-25) | Kalite kontrol listesi |
| 19 | ~~README pattern ve kopya tespitini "aynı modül içinde, deneysel" diye anlatır~~ — **kapandı** (`a006d4d`, 2026-12-25) | Aşağıda, kutu |
| 20 | ~~README'nin dizin temizliği `data/chroma_db_api`'yi de anlatır~~ — **kapandı** (`a006d4d`, 2026-12-25) | Aşağıda, kutu |
| 21 | ~~`README.tr.md`~~ — **kapandı** (`a006d4d`, 2026-12-25) | Aşağıda, kutu |
| 22 | ~~Streamlit Cloud demosu: yalnız örnek veri, kimlik bilgisi girişi kapalı. `.streamlit/config.toml`'daki `server.address` Streamlit Cloud'da sorun çıkarıyor mu, ölç~~ — **kapandı** (`6b68f72`, `2232bb5`; yayını 61. madde, 2026-12-25) | Aşağıda, kutu |
| 23 | ~~Demoda iki ziyaretçi birbirinin dilini değiştirebiliyor~~ — **kapandı** (demoda dil sabit, `6b68f72`, 2026-12-25) | KD, "Aktif dil bir modül global'i" |
| 24 | ~~Pattern'in tema cümlesi üretiliyor ama hiçbir sayfa göstermiyor~~ — **kapandı** (karar 2a, `0822129`, 2026-12-25) | KD, "`format_pattern_summary`'nin UI'da çağıranı yok" |
| 25 | ~~Renk yalnız risk seviyesini kodlasın~~ — **kapandı** (`e1cbaf5`, karar 1a, 2026-12-25) | Faz 5, açık kutu |
| 26 | ~~Issue şablonları~~ — **kapandı** (`67bf163`, 2026-12-25) | Faz 6, açık kutu |

**Temizlik** (0 açık)

| # | İş | Kaydı |
|---|---|---|
| 27 | ~~`dra --version`; tek sürüm kaynağı~~ — **kapandı** (`5e9f4d4`, 2026-12-25) | Faz 1, açık kutu |
| 28 | ~~`BASLAT.bat` → `START.bat`, `DURDUR.bat` → `STOP.bat`~~ — **kapandı** (`30df20b`, 2026-12-25) | Aşağıda, kutu |
| 29 | ~~Bu dosyanın 6D notları GitHub'da kod bloğu olarak görünüyor~~ — **kapandı** (`820f25e`, 2026-12-25) | Aşağıda, kutu |
| 30 | ~~Gizli bilgi taramasının "tarayici kor" mesajı eksik yapılandırmayı ayırt etmiyor~~ — **kapandı** (`45794d3`, 2026-12-25) | Aşağıda, kutu |
| 32 | ~~`calculate_risk_score`'un kullanılmayan `module_name` parametresi: sil ya da modül ağırlığı ekle~~ — **kapandı** (karar 1a, `d8d3c90`, 2026-12-25) | KD, aynı adlı bölüm |
| 33 | ~~`chroma_cleanup` ayarları `init()`'siz okuyabilir~~ — **kapandı** (`6047cab`, 2026-12-25) | KD, "`tests/tools/` araçlarının bıraktıkları" |
| 34 | ~~`make_baseline.py`'nin çalışamayan dalı (iki satır)~~ — **kapandı** (`6047cab`, 2026-12-25) | KD, aynı bölüm |
| 35 | ~~`tests/tools/` araçlarının testi yok~~ — **kapandı** (`6047cab`, 2026-12-25) | KD, aynı bölüm |
| 36 | ~~Lint karantinası: 22 ihlal ve `pyproject.toml`'daki istisnaları~~ — **kapandı** (`dc7608e` ve `0c1c176`, 2026-12-25) | KD, "`ruff check .` 70 hatayla düşüyordu" |
| 37 | ~~`.gitattributes` yok; satır sonu her klonun kendi ayarında~~ — **kapandı** (`3b67807`, 2026-12-25) | KD, "Satır sonu normalizasyonu…" |
| 38 | ~~streamlit'in kaldıracağı `use_container_width` parametresi~~ — **kapandı** (`b23ec5c`, 2026-12-25) | KD, "Faz 6D-6 eki" |
| 39 | ~~Hiç kullanılmayan doğrudan `numpy` pini~~ — **kapandı** (`514c756`, 2026-12-25) | KD, "Doğrudan `numpy` pini" |
| 40 | ~~Günlükteki "Narrow the JQL." tavsiyesi~~ — **kapandı** (`49ddd7f`, 2026-12-25) | KD, "Temizlik — Faz 7" |
| 41 | ~~`sidebar.sync.truncated`'a geçirilen, kullanılmayan `count=`~~ — **kapandı** (`1cd6ceb`, 2026-12-25) | KD, "Temizlik — Faz 7" |
| 42 | ~~Aynı metinde eksik "⚠️ " öneki~~ — **kapandı** (`b64953c`, 2026-12-25) | KD, "Temizlik — Faz 7" |
| 43 | ~~"Could not store…" uyarısı, depo yazıp geri okuyamadığında nedeni yanlış söylüyor~~ — **kapandı** (`c095c6d`, 2026-12-25) | KD, "Temizlik — Faz 7"; `DECISIONS.md` |
| 44 | ~~Atomik JSON yazımının iki kopyası~~ — **kapandı** (`9febb16`, 2026-12-25) | KD, "Temizlik — Faz 7"; `DECISIONS.md` |
| 48 | ~~`core/` dış dünyayı import etmiyor: bekçi testi var, kutunun işaretlenmesi kaldı~~ — **kapandı** (bekçi testi genişletildi, `626f0e6`, 2026-12-25) | Kalite kontrol listesi |

**Sürüm** (0 açık)

| # | İş | Kaydı |
|---|---|---|
| 49 | ~~Dolaylı paketlerin tam tazelenmesi (`--upgrade`), üretecin (uv) sürümü de gözden geçirilerek~~ — **kapandı** (`ee05f61`, `1cd012d`, `6c28966`; karar 1a, 2026-12-25) | KD, "Faz 6D-3b eki" (iki satır); `CONTRIBUTING.md` |
| 50 | ~~gitleaks sürümünün elle tazelenmesi~~ — **kapandı** (8.30.1 hâlâ en yeni sürüm, değişiklik yok, 2026-12-25) | KD, "Faz 6D-7b eki" |
| 52 | ~~chromadb'nin düzeltmesiz üç açığı: yeniden bak, kalan sürüm notuna~~ — **kapandı** (düzeltme yok; metin aşağıdaki kutuda, karar 2a, 2026-12-25) | Aşağıda, kutu; KD, "6D-4b: `chromadb` 0.6.3'te durdu" |
| 53 | ~~orjson'un düzeltmesiz dört açığı: aynı iş~~ — **kapandı** (52 gibi, 2026-12-25) | KD, "Tetikleyicinin üçüncü ateşlenmesi" |
| 54 | ~~pillow'un düzeltmesiz açığı: aynı iş~~ — **kapandı** (52 gibi, 2026-12-25) | KD, "Tetikleyicinin dördüncü ateşlenmesi" |
| 55 | ~~† işaretli yedi maddenin v1.0'a ya da v1.1'e ayrılması~~ — **kapandı** (karar 2a, 2026-12-24) | v1.1 listesi, son kutu |
| 56 | ~~`CHANGELOG.md`, `v1.0.0` etiketi, GitHub Release. Sürüm notunda: panel ve API artık varsayılan olarak yalnız bu bilgisayara açık~~ — **kapandı** (`v1.0.0` etiketi ve Release, `8fa68e2`; etiket basit türde, 2026-12-26) | Aşağıda, kutu |
| 57 | ~~Etiketler e-posta bekçisinin dışında; ilk etiket `v1.0.0` olacak~~ — **kapandı** (karar 2a: etiket GitHub'ın Release sayfasından, CI denetimi eklenmez; `24ed0f7`, 2026-12-26) | KD, "Faz 6D-7a eki" |
| 58 | ~~Bağımsız proje sonu denetimi~~ — **kapandı** (yapıldı, yayına engel yok, 2026-12-26) | Aşağıda, son kutu |
| 61 | ~~Demo yayınlanır (kullanıcı, Streamlit Cloud'da) ve adresi iki README'ye eklenir~~ — **kapandı** (<https://defect-risk-analyzer.streamlit.app>; `c296dfc`, 2026-12-26) | KD, "Faz 7b-2: herkese açık demo ve README" |
| 62 | ~~`v1.0.0` etiketinden önce, 7b-1'in paketleriyle macOS'ta en az bir yeşil "Install check"~~ — **kapandı** (`3c5b826`, #114'ün ilk koşusu, 2026-12-25; `main`'deki elle koşuda macOS'a makine verilmedi, Windows ve Ubuntu yeşil) | Yukarıda, 7b'nin 1. PR'ı |
| 63 | ~~GitHub'da "Private vulnerability reporting" açılır (kullanıcı): `SECURITY.md` ve issue şablonları oraya yönlendiriyor, 2026-12-25'te kapalıydı~~ — **kapandı** (kullanıcı açtı, 2026-12-26) | `SECURITY.md`, "Reporting a vulnerability" |

**Karar bekleyen yok.** Ad ve akademi bağlamı 2026-12-25'te karara bağlandı
(`DECISIONS.md`, "Vitrin: 7b'nin 2. PR'ı").

#### Kutular

- [x] README sıfırdan: tek cümlelik tanım, GIF/ekran görüntüsü, tek satır kurulum, gerçek rozetler
- [x] README pattern ve kopya tespitini "aynı modül içinde, deneysel" diye
      anlatsın (6E-3d'nin tablosu, 2026-12-24).
- [x] README'nin dizin temizliği bölümü API'nin dizinini de anlatsın:
      `data/chroma_db_api` (6E-3e, 2026-12-24).
- [x] `README.tr.md`
- [x] Türkçe **dosya adları** İngilizceye — Faz 7'nin temizlik kuyruğu, düşük
      öncelik, README'yle birlikte (kullanıcı kararı, 2026-10-11):
      `BASLAT.bat` → `START.bat`, `DURDUR.bat` → `STOP.bat`. Yalnız dosya
      adları; arayüz ve sayfa dosyaları DEĞİŞMEZ — `ui/pages/analiz.py`,
      `ayarlar.py`, `buglar.py` tarayıcı adresini belirliyor (Streamlit
      adresi `pages/` altındaki dosya adından türetiyor).
      Envanter (2026-10-12, `git ls-files`): ASCII dışı karakterli yol yok;
      yeniden adlandırılacak Türkçe adlı dosya bu ikisi. Başvurular:
      `.streamlit/config.toml`, `DURDUR.bat`, `README.md`,
      `docs/KNOWN-DEBT.md`, bu dosya ve `tests/test_installer_script.py` —
      yeniden adlandırma testi de değiştirir. Yapıldı: Faz 7a, `30df20b`,
      2026-12-25.
- [x] `ROADMAP-v2.md`'nin 6D notları bölümü fazla girinti yüzünden GitHub'da
      kod bloğu olarak görünüyor — Faz 7'nin temizlik kuyruğu, README
      cilasıyla birlikte (denetleyici kararı, kullanıcı onaylı, 2026-10-15).
      6D-3b-2c'de ölçüldü: GitHub sayfası bölümü `<pre><code>` içinde
      gösteriyor, markdown-it-py de aynı sonucu veriyor. Düzeltme tarihli
      notlara dokunduğu için Faz 7'de. Yapıldı: Faz 7a, `820f25e`, 2026-12-25;
      yalnız satır başı boşlukları değişti, 6D dışındaki notlar da düzeldi.
- [x] "Secret scan"in **"tarayici kor"** mesajı `.gitleaks.toml` eksik
      olduğunda da çıkıyor — Faz 7'nin temizlik kuyruğu (denetleyici kararı,
      2026-11-05). 6D-7b'de ölçüldü (2026-10-18, klonda, yapılandırma
      commit'i tek başına geri alınarak): pozitif kontrol "tarayici kor …
      (rc 1)" ile kırmızı; asıl neden yalnız günlükteki gitleaks `FTL`
      satırında ("unable to load gitleaks config, err: open .gitleaks.toml").
      Bozuk bir dosyada da aynı yoldan geçmesi çıkarım, ölçülmedi. Mesaj iki
      durumu ayırt etmeli: tarayıcı gerçekten kör mü, yoksa yapılandırma mı
      yüklenemedi. Yapıldı: Faz 7a, `45794d3`, 2026-12-25; bozuk dosya da
      sahte bir tarayıcıyla denendi.
- [x] `CHANGELOG.md` + `v1.0.0` git tag + GitHub Release (2026-12-26, `8fa68e2`)
- [x] v1.0 sürüm notlarında: panel ve API artık varsayılan olarak yalnız bu
      bilgisayara açık; ağa açmanın yolu README'de (Faz 7a, 2026-12-24).
      İstisna: Docker'ın isteğe bağlı `webhook` servisi (KD, "Faz 7a: kurulum
      ve açılış ölçümü").
- [x] v1.0 sürüm notlarında: `BASLAT.bat` artık `START.bat`, `DURDUR.bat`
      artık `STOP.bat` (Faz 7a, 2026-12-25).
- [x] v1.0 sürüm notlarında: eski sürümde panelden anahtar değiştirmiş ya da
      silmiş olan, Ayarlar'da değeri kontrol etsin; Tab'dan sonra kaydedilen
      değişiklik kaybolmuş olabilir (Faz 7a, 2026-12-25).
- [x] v1.0 sürüm notlarında düzeltmesi olmayan sekiz açık: chromadb 0.6.3'ün
      üçü (6D-5 v1.1'e taşındığı için, karar 2026-10-10), orjson'un dördü ve
      pillow'un biri; v1.0 onları beklemez (karar 2a, 2026-12-25). Yayından
      önce yeniden bakılır, düzelen satır silinir. *2026-12-26:* pip-audit
      yeniden koştu, aynı sekiz kayıt, düzeltme yok. Hazır metin (2026-12-25):

      > **Known vulnerabilities without a fix.** v1.0 ships with three packages
      > that have eight published advisories and no fixed release yet (checked
      > on 2026-12-25). This program does not use the affected code:
      >
      > - chromadb 0.6.3 — CVE-2026-45830, CVE-2026-45831, CVE-2026-45833. All
      >   three are in the chromadb server. This program uses chromadb as a
      >   local library and never starts that server.
      > - orjson 3.13.0 — CVE-2026-111182, CVE-2026-111186, CVE-2026-111189,
      >   CVE-2026-120506. Installed only because chromadb requires it. The
      >   dashboard draws its charts with Python's own JSON module.
      > - pillow 13.0.0 — CVE-2026-137940, in `PIL.ImageMath`. Installed because
      >   Streamlit requires it; the dashboard never loads that module.
- [x] Streamlit Cloud demo — sadece mock data, kimlik bilgisi girişi kapalı.
      Kodu hazır (2026-12-25); yayını ve adresi 61. madde.
- [x] **`desktop` extra'sını bu makineye kur ve 6B'nin taşımasını canlıda
      doğrula.** PR #17 extra'nın beyan edildiğini ve geçici bir venv'de
      kurulduğunu kanıtladı — `keyring` geliyor, backend çözülüyor. Taşımanın
      kendisi bugüne kadar hiç koşmadı: `keyring` kurulamadığı sürece
      `resolve_store()` her zaman `no_keyring` döndü ve `bootstrap()` taşımayı
      hiç denemedi. Ayrı bir iş değil — aşağıdaki kalite kontrol listesinin
      "temiz makinede `pipx install` → `dra` → 5 dakikada çalışan dashboard"
      denemesinin içinde yapılır, ve aynı listenin kimlik bilgileri maddesinin
      prosedürüdür; o maddeyi tekrarlamaz.

  `pip install -e ".[desktop]"` → dashboard → sırayla:

  1. Üç sır kimlik deposuna taşınıyor mu — `JIRA_API_TOKEN`,
     `GROQ_API_KEY`, `API_KEY`.
  2. `.env`'de o üç satırın değeri boşalıyor mu, anahtar kalıyor mu.
  3. Marker taşıyan yorumlanmış `API_KEY` satırının değeri boşalıyor mu —
     satır kalır, değer gitmelidir.
  4. Ayarlar `store_active` katmanını ve çözülen backend adını gösteriyor
     mu.

  **Kurulum yolu Faz 7'de kararlaştırılacak.** Yukarıdaki komut geliştirici
  kurulumu (`pip install -e`); kalite kontrol listesi ise `pipx install` →
  `dra` yolunu tarif ediyor. İkisi farklı kurulum yolları, ve `pipx`
  üzerinden bir extra'nın nasıl kurulacağı bugün ölçülmedi. Hangisinin —
  ya da ikisinin de — deneneceği o zaman kararlaşır; aşağıdaki taşıma
  gözlemleri seçilen yola bağlı değil. *2026-12-24:* ana yol pipx
  oldu; ekin oraya nasıl kurulacağı yine ölçülmedi. *2026-12-25:* dört
  gözlem de doğrulandı. Birinci, ikinci ve dördüncü, `desktop` ekli ayrı bir
  ortamda ve gerçek Windows deposunda; üçüncü sahte bir depoyla. pipx'e ekin
  nasıl kurulacağı README denemesine kalıyor (envanter 18). *Aynı gün:* ölçüldü,
  `pipx inject defect-risk-analyzer keyring`; README'de.

  **Sıra sözleşmedir**: store'a yaz → geri oku ve doğrula → `.env`'i
  boşalt. Bu yüzden ikinci gözlem birincisi olmadan hiçbir şey söylemez —
  boşalmış bir `.env` satırı, değerin başka bir yerde tutulduğunun kanıtı
  değildir; yalnız burada olmadığının kanıtıdır.

  Üçüncü gözlemin beklentisi tahmin değil, koddan okundu:
  `set_env_value`'nun boşaltma dalı (`config.py:353-357`) daha önce
  yorumlanmış satırları da boşaltıyor, ve oradaki yorum bu dalın tam
  olarak keyring taşıması için yazıldığını söylüyor.

  Başlangıç durumu (bu makinenin `.env`'i, gitignore'da): üç anahtarın
  üçü de dolu, `OPENAI_API_KEY` boş olduğu için kapsam dışı, ve marker
  taşıyan yorumlanmış bir `API_KEY` satırı değerini hâlâ tutuyor.
  Ertelemenin ikinci gerekçesi de bu: bu makinenin `.env` katmanında
  kalması 6D-3'ün bağımlılık pinleme ölçümlerine zemin sağlıyor.
- [x] **Proje sonu denetimi** (yapıldı 2026-12-26, yayına engel yok; bulgular
      7b'nin 3. PR'ında ya da KD, "Faz 7b-3"te) — Faz 7'nin sonunda, v1.0'dan önce, bağımsız
      bir Claude Desktop oturumunda (kullanıcı kararı, 2026-10-11). Kapsam:
      - gizli anahtarlar, tüm git geçmişi dahil;
      - commit yazar e-postaları;
      - bilgisayar yolları (`C:\Users\…` gibi);
      - gerçek ad, kurum, Jira adresi — `LICENSE:3` ve `pyproject.toml:23`'teki
        ad (lisanslarda olağan; karar kullanıcının) ve Faz 0'ın ilk kutusundaki
        eski GitHub kullanıcı adı (parola değil; 6E taramasında ele alınır);
      - örnek verinin uydurma olduğu;
      - PR gövdeleri, yorumları ve Actions günlükleri;
      - `.gitignore` kapsamı.

  2026-10-12'de basit `git grep` ile bakıldı — **kapsamlı bir tarama
  değil**: izlenen dosyalarda ve tüm geçmişte bilgisayar yolu, yerel
  kullanıcı adı ya da kişisel e-posta yok; birkaç yaygın anahtar deseni
  yok; Jira adresleri yalnız yer tutucu ya da örnek. Commit kimliklerinin
  bir kısmı kişisel bir e-posta adresi taşıyor — bkz. Faz 6D-7.

---

## Kalite kontrol listesi (bitişte)

- [x] Temiz bir makinede `pipx install` → `dra` → 5 dakikada çalışan dashboard
      *(2026-12-25: GitHub'ın boş makinelerinde kurulum, demo ve panel birlikte
      40–119 s. Süre indirme hızına bağlı: yavaş bir ev ağında README'nin pipx
      komutu 609 s sürdü.)*
- [x] Windows, macOS, Linux üçünde de çalışıyor
      *(2026-12-25: `install-check.yml`, PR #109; Ubuntu 24.04, macOS 15,
      Windows 2025. Intel Mac'te kısıtlı komut kurulmuyor, README söylüyor.)*
- [x] Hiçbir `.bat` dosyasına bağımlılık yok
      *(2026-12-24: pipx, elle kurulum ve Docker yolu hiçbir `.bat` dosyası
      çağırmıyor; `.bat` adları yalnız belgelerde, yorumlarda ve kendi
      testlerinde geçiyor. pipx yolu `.github/scripts/install_check.py` ile
      baştan sona koştu.)*
- [x] README'deki her komut gerçekten çalışıyor
      *(2026-12-25: Windows'ta ve temiz bir Linux konteynerinde; macOS'ta yalnız
      pipx yolu, `install-check.yml` ile. Tablo KD, "Faz 7b-2".)*
- [x] Her rozetin arkasında gerçek bir CI çalışması var
      *(2026-12-25: Tests rozeti `main`'in koşusunu gösterir; Python 3.11 ve
      lisans rozetlerini `tests/test_readme.py` `pyproject.toml` ile tutar.)*
- [x] Yapılandırılmış kimlik bilgileri masaüstü kurulumunda keyring'de; keyring
      backend'i çözülemediğinde `.env`'e düşülüyor ve kullanıcıya hangisinin
      kullanıldığı söyleniyor. Docker ve CI `env_file`/ortam değişkeni yolunu
      kullanır — bu yollarda taahhüt geçerli değil.
      *(2026-12-25: gerçek Windows deposunda ölçüldü; macOS ve Linux depoları
      denenmedi.)*
- [x] Çalışma zamanı artıklarında sır tutulmuyor: `anon_map.json` yazılmıyor,
      loglar ve `analysis_results.json` ham kullanıcı metni saklamıyor.
      *(2026-12-25: sahte sırlarla ölçüldü; `.env` dışında sır yok,
      `anon_map.json` yazılmıyor, `INFO` günlüğünde bug metni yok. Maddenin son
      yarısı sonuç dosyaları için doğru değil: analiz sonucu ve gerekçesi bug'ın
      kendi metninden parçalar taşır, `bugs.json` ve ChromaDB gibi. `DEBUG`
      günlüğü LLM'e giden maskelenmiş metni yazar.)*
- [x] `core/` içindeki hiçbir dosya dış dünyayı import etmiyor
      *(2026-12-25: `test_core_imports_only_the_standard_library_and_itself`,
      `626f0e6`.)*

---

## v1.1 — v1.0'dan sonraya bırakılanlar

v1.0'ın kapsamından bilerek çıkarılan işler. Liste kullanıcı kararıyla büyür;
her maddenin gerekçesi bağlandığı kayıtta.

- [ ] **6D-5 — chromadb 1.x geçişi** (kullanıcı kararı, 2026-10-10). Yapısal
      yarı: `fastapi`'nin `dev` extra'sına geçmesi, `tests.yml`'in webhook
      dosyasını kurması, −8 paket. v1.0 chromadb 0.6.3 ile çıkıyor; ayrıntı
      yukarıda, Faz 6 bölümündeki 6D-5 kararı notu ve `KNOWN-DEBT.md`,
      chromadb bölümü.
- [ ] **Claude'un LLM sağlayıcısı olarak eklenmesi** — yeni özellik
      (kullanıcı kararı, 2026-10-11).
- [x] **Faz 7'nin v1.1 değerlendirmesinden çıkacaklar.** `KNOWN-DEBT.md`'de
      sahibi "Faz 7'nin v1.1 değerlendirmesi" olan yedi satır ayrıldı
      (kullanıcı kararı 2a, 2026-12-24): İngilizce bağlaçlar v1.0'da yapıldı,
      kalan altısı aşağıda. Parantezdeki sayı Faz 7 envanterindeki numarası.
- [ ] (14) İki LLM kitaplığı 429'u kendileri de iki kez deniyor
      (KD, "Faz 6D-4e eki").
- [ ] (15) Groq'un bekleme süresi hata metninden okunuyor (KD, "Faz 6D-4e eki").
- [ ] (31) Gömülü CSS'in `.streamlit/config.toml` temasına taşınması
      (karar 2a, 2026-12-25; KD, "Faz 6D-6 eki", 6D-6b tablosu).
- [ ] (45) Tarayıcı konsolunda streamlit'in geçersiz renk uyarıları
      (KD, "Faz 6D-6 eki", 6D-6b tablosu).
- [ ] (46) `/buglar` yenilenince konsolda iki 404 (KD, aynı tablo).
- [ ] (47) Form alanlarının erişilebilirlik uyarıları (KD, aynı tablo).
- [ ] (51) Kısıt dosyasında hash kilidi (KD, "Faz 6D-3b eki").
- [ ] Eski README'nin "Roadmap" listesinden kalan, hiç karara bağlanmamış
      fikirler: PDF rapor, sprint bazlı risk özeti, bug tahmin modeli, Ollama ve
      Azure OpenAI sağlayıcıları (yeni README'ye alınmadı, 2026-12-25).

Sahibi doğrudan **v1.1** olan `KNOWN-DEBT.md` satırları (ör. dış kaynak
isteklerini durduracak ikinci katman, tetikleyici "dağıtım yoluna bir ters
proxy girdiğinde") orada kalır; bu liste onları kopyalamaz.
