# Known Technical Debt

Deliberate trade-offs accepted during refactoring, recorded so they are not
mistaken for oversights. Each entry names the phase that will address it.

Sahipleri ve öncelikleri belirleyen kullanıcı kararları tek yerde,
tarihleriyle: [Kararlar](DECISIONS.md).

---

## De-anonimleştirme yalnız `reasoning` alanına uygulanıyor

**Where:** [`services/analysis_service.py`](../src/defect_risk_analyzer/services/analysis_service.py) (`:388`, `:445`)

`affected_modules`, `test_scenarios` ve `recommended_actions` LLM'den anonim
token'larla gelip öyle saklanıyor ve öyle gösteriliyor; yalnız `reasoning` geri
çevriliyor. 6B'nin çağrı-başına eşleme kararı bunu kalıcı hâle getiriyor —
çağrı bittikten sonra geri çevirmek artık mümkün değil. Bugün de mümkün değildi
(eşleme diskteydi ama hiçbir kod okumuyordu), yani regresyon değil.

| Borç | İşaret |
|---|---|
| Üç alanda ham `[EMAIL_001]` biçimli token'lar kullanıcıya görünebiliyor. *2026-12-23:* tetikleyici ateşlendi; gerçek bir cevapta dört token da üç listede göründü (6E-3c). `SECURITY.md` söylüyor | **v1.1** (kullanıcı kararı, 2026-12-23) |

---

## Sır yüzeyinin 6B sonrası bıraktıkları

**Where:** [`config.py`](../src/defect_risk_analyzer/config.py)
(`_get_secret`, `migrate_secrets_to_store`, `save_secret`),
[`ui/shell.py`](../src/defect_risk_analyzer/ui/shell.py) (`bootstrap`),
[`anonymizer.py`](../src/defect_risk_analyzer/anonymizer.py),
[`tests/tools/make_baseline.py`](../tests/tools/make_baseline.py)

Hiçbiri bugün bir kullanıcıyı vurmuyor; hepsi 6B'nin kapsamı dışında bırakılmış
bilinçli sınırlar.

| Borç | İşaret |
|---|---|
| **`.env` gölgelemesi.** `_get_secret` dolu bir `.env` değerini kazandırıyor, yani kullanıcı elle eski bir anahtar yazarsa keyring'deki yenisi sessizce gölgelenir. Sıra kasıtlı (yarıda kalmış bir taşıma çalışmaya devam etsin, elle yapıştırılan anahtar etkili olsun) ve Ayarlar hangi katmanın kullanıldığını yazıyor — ama hangi *değerin* kazandığını yazmıyor | Tetikleyici: **bir kullanıcı "anahtarı değiştirdim ama eskisi kullanılıyor" diye bildirdiğinde**; aksi hâlde **v1.1** |
| **Geri dönüş yolu yok.** Keyring'e taşınan bir kimlik bilgisini `.env`'e geri almanın yolu yok. Kullanıcı `.env`'e elle yazarak fiilen geri dönebilir (yukarıdaki gölgeleme sayesinde), ama bu belgelenmiş bir yol değil ve store'daki kopya kalır | Tetikleyici: **kullanıcı keyring'den çıkmak istediğini bildirdiğinde**; aksi hâlde **v1.1** |
| **Fallback yolunda kalan ölü sır.** Keyring kullanılamadığında taşıma hiç çalışmıyor (doğru karar), ama o kullanıcıda 6A'nın markerıyla yorumlanmış ölü bir sır satırı kalabiliyor. Etkin satırın gerekçesi var — uygulama onu okuyor; ölü satırın hiçbir işlevi yok. 6B'de düzeltilmedi çünkü o yolda `.env` zaten düz metin sır tutuyor ve kazanç marjinal. **Aşağıdaki satırdan farklı: bu, taşınan anahtarın fallback'te kalan ölü kopyası** | Tetikleyici: **keyring fallback yolu bir daha ele alındığında**; aksi hâlde **v1.1** |
| **Marker taşıyan ama taşınmayan anahtarlar.** `set_env_value`'nun boşaltma dalı yalnız boşaltılan anahtarın yorumlanmış satırlarını temizliyor. Başka bir anahtara ait marker'lı bir satır — kullanıcı elle yazmış olabilir — dokunulmadan kalıyor. Kapsam kasten dar tutuldu: patlama yarıçapı işlemin amacına eşit | Tetikleyici: **`.env`'e sır tutan yeni bir anahtar eklendiğinde**; aksi hâlde **v1.1** |
| **`bootstrap()` büyüyor.** Artık dil, ilk kurulum kapısı, `anon_map` bildirimi ve kimlik bilgisi taşıması + üç bildirimi yapıyor. `config.init()`'e ikinci bir yıkıcı iş yüklememe gerekçesi burada geçerli değil — `bootstrap()` zaten kurulum akışının sahibi ve bunlar aynı sınıftan iş — ama fonksiyon bölünme sınırına yaklaşıyor | Tetikleyici: **`bootstrap()`'a dördüncü bir sorumluluk eklendiğinde** |
| **`make_baseline.py` migration tetikliyor.** Araç `config.init()` çağırıyor ve pytest dışında elle çalıştırıldığında `DRA_BASE_DIR` set değil, yani `anon_map.json` silme işlemi gerçek dosyayı hedefliyor. Gerçek bir çalıştırma için doğru davranış, ama "skor anlık görüntüsü al" diyen bir araçtan beklenmiyor. Docstring'ine yazıldı | Tetikleyici: **`tests/tools/` altına `init()` çağıran ikinci bir araç eklendiğinde** |
| **Sipariş kodu biçimi.** Yeni telefon deseni son grubu 3-4 haneye zorlayarak sayısal referansları (`100-2003-77`) dışarıda bıraktı, ama 3-4-4 biçimli bir sipariş kodu hâlâ telefon sanılıyor. Şekil tek başına ayırt edemiyor | Tetikleyici: **sipariş kodu biçimi olan bir alan bug metnine girdiğinde**; aksi hâlde **v1.1** |

---

## `_resolve_base_dir()` cwd fallback

> **Kapandı (Faz 7a, `4d2946b`, 2026-12-24).** Üçüncü kural artık kullanıcı
> klasöründeki `.defect-risk-analyzer`; `platformdirs` alınmadı (karar 2a).
> `dra` hangi klasörden açılırsa açılsın aynı veriyi kullanır. Eski kurulumun
> çalıştırılan klasörde bıraktığı `.env` ve `data/` taşınmaz, bir uyarı yerini
> söyler. `module-map.json` orada da yok; hata mesajı `DRA_BASE_DIR`'i söylüyor.
> Aşağısı kapanmadan önceki kayıt.

**Where:** [`src/defect_risk_analyzer/config.py`](../src/defect_risk_analyzer/config.py)

`_resolve_base_dir()` cwd fallback'i, ileride pipx/wheel kurulumunda veri
dizinini çalışma dizinine bağlıyor. Kalıcı çözüm platformdirs ile kullanıcı
veri dizini. Faz 2'de ele alınacak.

**Detail:** resolution order is `DRA_BASE_DIR` → nearest ancestor containing
`pyproject.toml` → `Path.cwd()`. The first two are stable; the third is not.
In a source checkout, editable install, or the Docker image (`WORKDIR /app`,
`pyproject.toml` present) the second rule wins and the root is correct. Only a
wheel/pipx install with no project tree reaches the cwd fallback — there,
running `dra` from two different directories yields two different `data/`
directories, and neither is discoverable by the user.

**Faz 4(b) Bölüm B genişletmesi:** artık `data/` ve `.env` yalnız değil —
`module-map.json` da `BASE_DIR`'den çözülüyor (`config.MODULE_MAP_FILE`). Dosya
`src/` dışında, depo kökünde durduğu için wheel'e paket verisi olarak **girmiyor**;
bu kasıtlı, çünkü kullanıcı yapılandırması, paket varlığı değil. Sonuç: proje ağacı
olmayan bir `pip install .` kurulumunda harita bulunamaz ve `ci_analyzer` modül
çıkarımı yapmadan `NOT ASSESSED` raporlar. Sessiz değil — `ModuleMapMissing`
mesajı hem beklenen yolu hem `DRA_BASE_DIR`'i adlandırıyor. Kaynak checkout'ta,
editable kurulumda ve Docker imajında ikinci kural kazandığı için sorun görünmez;
`pr-risk-analysis.yml` de `actions/checkout` + `pip install -e .` kullandığı için
CI etkilenmiyor.

**Workaround until then:** set `DRA_BASE_DIR` explicitly.

**Planned fix (Phase 2):** resolve the data directory via `platformdirs`
(`user_data_dir("defect-risk-analyzer")`) when no project root is found, and
migrate any existing `./data` contents on first run.

*6E taraması (2026-11-10):* Faz 2 kapandı ve bu düzeltme yapılmadı;
`platformdirs` `src/`, `pyproject.toml` ve `requirements.txt`'te 0 kez geçiyor.
**Sahibi Faz 7** (kurulum; K-E9 kuralı). Pipx/wheel kurulumu Faz 7'nin
"kurulum yolu" kararına bağlı (ROADMAP, Faz 7). *2026-12-24:* 7a'nın 2. PR'ı
(denetleyici).

---

## ~~`calculate_risk_score()`'s unused `module_name` parameter~~ — Faz 7a'da kapatıldı

> **Kapandı (Faz 7a, `d8d3c90`, 2026-12-25; kullanıcı kararı 1a).** Parametre
> ve bütün çağrı yerleri birlikte temizlendi, modül ağırlığı eklenmedi. Örnek
> verinin iki dilinde ve altın sette bütün modül skorları önce/sonra aynı.
> Aşağısı kapanmadan önceki kayıt.

**Where:** [`src/defect_risk_analyzer/core/scoring.py`](../src/defect_risk_analyzer/core/scoring.py)

`calculate_risk_score(module_name, module_stats)` imzasındaki `module_name`
gövdede hiç kullanılmıyor. Faz 2 Adım 1a bu fonksiyonu `risk_analyzer.py`'den
saf bir modüle taşırken imzayı bilerek korudu — parametreyi düşürmek, taşımanın
davranış-koruyan olduğunu kanıtlayan baseline diff'ine karışacak ayrı bir karar.

**Detail:** iki olasılık var ve hangisi olduğu koddan anlaşılmıyor. Ya parametre
baştan gereksizdi ve sadece çağrı yerlerinde taşınıyor, ya da formülde modüle
özgü bir ağırlık katsayısı düşünülmüş ama hiç uygulanmamış. İkincisi doğruysa
parametreyi silmek, tasarımın kaybolan tek izini de siler.

**Impact:** yok — davranışsal etkisi olmayan, yalnız kafa karıştıran bir imza.
`RiskAnalyzer.calculate_risk_score`'un 9 çağrı yeri parametreyi geçiyor, artı
sarmalayıcının `core.scoring`'e yaptığı delegasyon.

**Planned fix (Phase 4):** karar ver. Modül ağırlığı isteniyorsa formüle ekle,
istenmiyorsa parametreyi ve tüm çağrı yerlerini birlikte temizle.

*Sahip (kullanıcı kararı, 2026-11-10; depoya 2026-11-22'de yazıldı):* **Faz 7**
(temizlik). Faz 4 kapandı ve karar verilmedi; yukarıdaki iki seçenek Faz 7'de
seçilir.

---

## ~~Failed result writes are logged, not surfaced~~ — 6E-2 PR13'te kapatıldı

**Where:** [`src/defect_risk_analyzer/adapters/results_repository.py`](../src/defect_risk_analyzer/adapters/results_repository.py)

`_write_json()` bir `OSError` yakaladığında hatayı logluyor ve `False` dönüyor.
`AnalysisService` bu dönüşü kontrol edip uyarı basıyor, ama **çağırana bir şey
söylemiyor**: analiz sonucu normal şekilde dönüyor, HTTP 200 çıkıyor, dashboard
sonucu gösteriyor. Disk doluysa ya da dosya sistemi salt-okunursa kullanıcı
LLM kotasını harcamış ama sonucu kaybetmiş olur ve bunu ancak sayfayı
yenilediğinde fark eder.

**Detail:** Faz 2 Adım 1b bu davranışı bilerek korudu. Fırlatmaya çevirmek
`/analyze` ve `/webhook/jira` uçlarının sözleşmesini değiştirirdi — bugün 200
dönen bir çağrı 500 dönmeye başlardı — ve bu değişikliği yakalayacak bir test
yok. Refactor'ün davranış-koruyan kalması önceliklendirildi.

**Impact:** sessiz veri kaybı, yalnız disk hatası durumunda. Log'da `ERROR`
kaydı kalıyor.

**Planned fix (Phase 3):** testler geldikten sonra sonuç sözlüğüne `persisted`
alanı ekle ya da yazma hatasını fırlat; UI kullanıcıya "sonuç kaydedilemedi"
uyarısı göstersin.

*Sahip:* ~~**6E-2**~~ *kapandı, aşağıda* (kullanıcı kararı 1a, 2026-11-22;
2026-11-10'da 6E'ye alınmıştı: ölç ve düzelt). Önce K-E3(a) kalıbıyla
`xfail(strict)` testi ve bu kayıt, sonra ayrı PR'da düzeltme. Düzeltme
`/analyze` ya da webhook'un yanıtını değiştirirse kalıcı api.py kuralı
geçerli: önce kullanıcı kararı. Aynı yolun test boşluğu: aşağıda, "6E keşfinde bulunan küçük test
boşlukları", `results_repository` satırı (6E-2 PR12'de kapandı).

*Ölçüldü ve belgelendi (6E-2 PR12, 2026-11-22, `b7713e0` koduyla; dosyaları
yazılamayan bir depoyla — üst dizin bir dosya, `mkdir` `OSError` verir):*
`POST /analyze`, `POST /analyze/bulk` ve `POST /webhook/jira` 200 ve tam
sonuç dönüyor; yanıtta kaydedilmiş bir sonuçtan hiçbir fark yok (bulk
kaydedilemeyen sonucu `analyzed` sayıyor). Analiz sayfası (tekli ve toplu)
sonucu gösteriyor; ne `st.error` ne `st.warning` var. Sonuç diskte yok,
yalnız günlükte bir `ERROR` ve bir `WARNING` var. `save_defect_density`'nin
dönüşü hiç denetlenmiyor (yalnız `ERROR`).

Aynı ölçümde ikinci bir yüz (PLAN DIŞI): `_write_json` hedef dosyayı
doğrudan `"w"` ile açıyor. Yazım yarıda kalırsa (disk dolu) dosya kesik
kalıyor; sonraki okuma kesik dosyayı karantinaya alıyor ve karantinadaki
kopya da kesik. Yani yazımdan önce diskte olan geçmiş **kalıcı olarak**
kayboluyor — "Impact"teki "sessiz veri kaybı" yalnız yeni sonucu değil, eski
geçmişi de kapsıyor. `jira_client._write_json_atomically` (6E-2 PR5) aynı
sorunu `bugs.json` için geçici dosya + `os.replace` ile çözmüştü.

`xfail(strict)` testleri (K-E3(a)); savlar tasarımdan bağımsız:

- `tests/test_failed_result_writes.py::test_a_caller_can_tell_an_unsaved_result_from_a_saved_one`
  — `[analyze]`, `[analyze-bulk]`, `[webhook]`: çağıran kaydedilmemiş sonucu
  kaydedilmişten durum, gövde ya da başlıkla ayırabilmeli;
- `tests/test_dashboard_pages.py::test_a_single_analysis_that_was_not_saved_says_so`
  ve `::test_a_bulk_analysis_whose_results_were_not_saved_says_so`: sayfa bir
  hata ya da uyarı göstermeli;
- `tests/test_failed_result_writes.py::test_a_write_that_fails_part_way_keeps_the_history_it_replaces`:
  yarıda kalan yazım önceki geçmişi korumalı.

Düzeltme **6E-2'nin ikinci PR'ı** (kullanıcı kararı (a), 2026-11-22).
Başarısızlığın kullanıcıya hangi biçimde gösterileceği o PR'dan önce
kullanıcı kararıdır; HTTP yanıtına dokunan her seçenek kalıcı api.py
kuralına bağlı.

**Kapandı (6E-2 PR13, 2026-11-22; kullanıcı kararı (a), 2026-11-22).**
Kaydedilemeyen sonuç yine döner ve bunu söyler:

- `POST /analyze`, `POST /analyze/bulk` ve `POST /webhook/jira` yanıtlarına
  eklemeli `persisted` (bool). Durum kodları ve mevcut alanların adı ve
  anlamı aynı; bulk kaydedilemeyen sonucu yine `analyzed` sayıyor.
  `/analyze`: sonuç `analysis_results.json`'a yazıldıysa true. Bulk: her
  öğede aynı anlam, üst düzeyde "yanıttaki her sonuç kaydedildi" (boş
  listede true). Webhook: iki geçmiş de (analiz + webhook) yazıldıysa true;
  ikisi de her durumda denenir, yanıt 200 kalır (500, Jira'nın yeniden
  denemesiyle LLM kotasını yeniden harcatabilirdi — tahmin). Webhook'un "bug
  değil" dalında hiçbir şey yazılmaz ve `persisted` false: "kaydedilemedi"
  değil, "kayıt yok". Bayrak yazımlardan sonra eklenir, diske girmez.
- Analiz sayfası (tekli ve toplu): sonuç ekranda kalır, altında
  `analysis.not_saved` / `analysis.bulk.not_saved` uyarısı (tr/en).
- `_write_json` atomik (geçici dosya + flush/fsync + `os.replace`,
  `jira_client._write_json_atomically` kalıbı; iki kopya aşağıda Faz 7
  tablosunda). Yarıda kalan yazım, son `os.replace` hatası ve
  serileştirilemeyen değer önceki dosyayı bayt bayt bırakır, geçici dosya
  silinir. Serileştirilemeyen değer (`TypeError`) eskisi gibi yükselir —
  gerçek bir yolda oluşmuyor; yakalamak bugün 500 dönen `/analyze`'ı 200'e
  çevirirdi.
- `save_defect_density`'nin dönüşü denetleniyor: başarısızlık `WARNING`
  "Defect density map was not persisted."; `persisted`'a girmez (türetilmiş
  veri, her analizde yeniden hesaplanıyor).

Kanıt: PR12'nin altı `xfail(strict)` testi savları değişmeden normal teste
döndü (XR'ye bir sıkılaştırma: başarısız yazımdan sonra geçici dosya
kalmıyor); 34 yeni test `tests/test_results_repository.py` (11),
`tests/test_failed_result_writes.py` (19) ve `tests/test_dashboard_pages.py`
(4) içinde. Bu 40 testin 36'sı `f9fb47a` kodunda kırmızı; yeşil kalan 4'ü
regresyon testi (kaydedilmiş sonuçta uyarı yok ×2, başarılı yazım geçici dosya
bırakmıyor, bayrak diske girmiyor). Tam süit `f9fb47a`'da 1106 passed / 6
xfailed, bu PR'la 1146 passed / 0 xfailed. 27 mutasyonun 27'si hedef testini
kırmızıya çevirdi. `fsync`'in kaldırılması ölçülemedi (çöküş benzetimi yok).

Aynı PR'da iki komşu kusur da kapandı (ölçümler `f9fb47a` koduyla):

- *Geçersiz UTF-8 baytlı sonuç dosyası* (6E-2 PR12'nin PLAN DIŞI bulgusu,
  K-E9 uygulaması, denetleyici; kullanıcı kararı 1a, 2026-11-22).
  `UnicodeDecodeError` bir `ValueError`, `JSONDecodeError` değil;
  yakalanmıyordu. `POST /analyze` 400 ve `detail`'de codec metni, `POST
  /webhook/jira` ile `GET /results`, `/results/webhook`, `/risks` 500
  dönüyordu; bulk her bugu atlıyordu. Artık bozuk JSON gibi bayt bayt
  karantinaya alınıyor. Bu durum kodu değişiklikleri, yalnız bozuk dosya
  durumunda, kullanıcı kararı 1a'dır.
- *Okunamayan dosyanın üzerine yazılması* (6E-2 PR13 keşfinin PLAN DIŞI
  bulgusu; kullanıcı kararı 2a, 2026-11-22). Okuma `OSError` verdiğinde ya da
  bozuk dosya kenara taşınamadığında `upsert_result` ve
  `append_webhook_result` geçmişi boş sayıp tek kayıtla üzerine yazıyor ve
  `True` dönüyordu. Artık yazmıyor, `False` dönüyor (`persisted` false), dosya
  bayt bayt aynı kalıyor; günlüğe değer içermeyen bir `ERROR` satırı: "Did not
  write <yol>: its current contents could not be read, and writing would
  replace them."

*Kapsam dışı:* aşağıda 6E-2 PR13 satırları.

---

## Duplicate `API_KEY` lines in `.env`

**Where:** `.env` (kullanıcı dosyası) ve
[`src/defect_risk_analyzer/config.py`](../src/defect_risk_analyzer/config.py)

**Durum: yazma tarafı Faz 6A'da kapandı.** `set_env_value()` artık bir anahtarın
**son** eşleşen satırını — dotenv'in zaten okuduğu satırı — güncelliyor ve
önceki eşleşmeleri `# [duplicate removed by set_env_value]` işaretiyle
yorumluyor. Silmiyor: `.env` kimlik bilgisi tutuyor ve satır silmek kullanıcının
geri alamayacağı bir işlem. Yazma atomik (aynı dizinde `.env.tmp` +
`os.replace`), kodlama iki tarafta da açıkça UTF-8, satır sonu ve izin bitleri
korunuyor.

**Tarihsel kayıt (6A öncesi):** `set_env_value()` **ilk** eşleşen satırı
güncelliyordu, `python-dotenv` ise **sonuncusunu** kazandırıyor. Mükerrer satırı
olan bir dosyada yeni değer üstteki satıra yazılıyor, alttaki eski satır olduğu
yerde kalıyor ve `reload()` sonrasında yine o kazanıyordu. Ayarlar'daki "API Key
Yenile" butonu başarılı görünüyor ama bir sonraki `reload()`'da eski anahtara
dönüyordu. Sessiz geri alma.

Bu depodaki geliştirici makinesinin canlı `.env`'i tam olarak bu şekildeydi: iki
`API_KEY=` satırı, ikisi de dolu ve birbirinden farklı (ölçüldü — ham değerler
değil, uzunluk ve SHA-256 öneki karşılaştırıldı). **Satır numaraları o dosyaya
özgüdür, genel bir olgu değildir**; başka bir kurulumda mükerrer satırlar başka
yerlerde olur ya da hiç olmaz.

**Mükerrer üreteci de kapandı:** `BASLAT.bat` her taze kurulumda `.env` sonuna
bir `USE_MOCK_DATA=True` satırı ekliyordu. Kontrol hiç tutmuyordu çünkü
`.env.example` `USE_MOCK_DATA=False` gönderiyor ve `findstr /C:` harfe duyarlı
(ölçüldü). O satır ayrıca `is_first_run()`'ı False yapıp ilk kurulum sihirbazını
atlatıyordu (ölçüldü). Append bloğu kaldırıldı.

**Kalan iş:** kullanıcının mevcut `.env`'i kendiliğinden düzelmiyor —
implementasyon kullanıcı dosyasına dokunmuyor. İlk kayıtta (ör. API anahtarı
yenileme) tekilleşir; o ana kadar bugünkü davranış sürer, son satır etkin.
*6E-5 (2026-12-24):* depoda yapılacak iş yok, bu yüzden sahip yazılmadı.

~~**Planned fix (Faz 6B):** kimlik bilgileri `keyring`'e taşınırken `API_KEY` de
`.env`'den çıkacak; yorumlanmış eski sır satırları da o sırada temizlenecek.~~
**Yapıldı (6B, #14; 6E taramasında işaretlendi, 2026-11-10).**
- `API_KEY` taşınan anahtarlar arasında: `STORED_SECRET_KEYS`,
  `config.py:115`.
- Taşıma bir anahtarı boşaltırken, o anahtarın daha önce emekliye ayrılmış
  yorum satırlarını da değersiz bırakıyor (`config.py:342–357`,
  `1f6665e`, 2026-08-27).
- Kalan tek yol keyring'in olmadığı fallback. Kaydı "Sır yüzeyinin 6B
  sonrası bıraktıkları" tablosunda ("Fallback yolunda kalan ölü sır").

---

## `.env` yazıcısının 6A sonrası bıraktıkları

**Where:** [`config.py`](../src/defect_risk_analyzer/config.py)
(`set_env_value`, `_atomic_write_lines`),
[`ui/service.py`](../src/defect_risk_analyzer/ui/service.py), `BASLAT.bat`

Hiçbiri bugün bir kullanıcıyı vurmuyor; hepsi 6A'nın kapsamı dışında bırakılmış
bilinçli sınırlar.

| Borç | İşaret |
|---|---|
| ~~Yorumlanmış eski sır satırları `.env`'de düz metin kalıyor~~ — **Kapandı (6B, #14; 6E taramasında işaretlendi, 2026-11-10):** taşınan anahtarın emekliye ayrılmış yorum satırları boşaltmada değersiz bırakılıyor (`1f6665e`, `config.py:342–357`). Keyring'siz fallback'te kalan kopya ayrı bir satırda: "Sır yüzeyinin 6B sonrası bıraktıkları", "Fallback yolunda kalan ölü sır" | ~~**6B** — keyring taşımasıyla birlikte temizlenecek~~ |
| `export KEY=v` ve `KEY = v` biçimleri yazıcı tarafından görülmüyor (dotenv okuyor). Yazma bunları eşleştiremez, sona yeni satır ekler; etkin değer doğru olur ama bayat satır kalır | Tetikleyici: **`.env`'e üçüncü parti bir araç yazmaya başladığında**; aksi hâlde **v1.1** |
| Tırnaklama: boşluk ya da `#` içeren bir değer tırnaksız yazılıyor | Tetikleyici: **6B sonrası `.env`'de kalan bir ayar tırnak gerektiren değer aldığında**; aksi hâlde **v1.1** |
| ~~`save_multiple_env` her anahtar için ayrı atomik yazma yapıyor — tek tek atomik, bütün olarak değil; yarıda çökerse anahtarların bir kısmı kaydedilmiş olur~~ | **Kapandı (6E-2 PR6, `0ac7e84`, 2026-11-17;** kullanıcı kararı T1(a), 2026-11-11: düzeltme 6E-2'de ayrı PR'la, sahibi 6E). M10 kodunda kırmızı testle ölçüldü: üçüncü anahtar yazılamayınca ilk ikisi `.env`'deydi; sır depoya yazılıp `.env` yazılamayınca depo yeni değeri tutuyordu. Şimdi `config.save_settings`: önce depo (yazım + geri okuma), sonra **tek** `.env` değişimi (`set_env_values`; depoya giden sırların satırı aynı yazımda boşaltılıyor), `os.environ` yalnız başarılı yazımdan sonra; yazım başarısızsa depo önceki değerine dönüyor (yoksa siliniyor), geri koyma başarısızsa anahtar adıyla `ERROR`. Testler: `test_a_save_that_fails_part_way_writes_none_of_it`, `test_a_secret_stored_before_the_file_failed_is_put_back` (iki durum), `test_a_failed_put_back_is_logged_and_the_save_error_still_raised`, `test_several_keys_are_written_with_one_replace`. Kapsamadığı: süreç depo yazımıyla dosya değişimi arasında ölürse depo dosyanın önünde kalır (ortak işlem yok; docstring'de). Önceki kayıt: Tetikleyici **Ayarlar kaydetme yolu bir daha değiştiğinde**; aksi hâlde **v1.1**. **Ateşlendi 2026-11-11:** 6E-2 PR3 Ayarlar ve kurulum kayıtlarını `call()` sınırından geçirdi (`228d903`). Düzeltilmedi, çünkü K-E4'ün kapsamı yalnız `OSError`. O PR'dan sonra yarıda kalan bir kayıt ekranda bir hata mesajıyla bitiyor (önceden traceback); diskte kalan durum aynı (kaynaktan çıkarım, ölçülmedi): hatadan önceki anahtarlar yazılmış, `config.reload()` ve `reset_llm()` çağrılmamış. Bir sır depoya yazılıp ardından `.env` satırı boşaltılamazsa eski düz metin `.env`'de kalıyor ve `_get_secret` dolu `.env`'i öne aldığı için yeni değeri gölgeliyor. Sahip değişmedi; öne alınıp alınmayacağı kullanıcı kararı |
| ~~`save_multiple_env` yolunda `OSError` UI'da ham traceback olarak yüzeye çıkıyor (`ui.service.call()` ile sarmalı değil)~~ — **Kapandı (6E-2 PR3, 2026-11-11):** `call()`'ın yeni `OSError` dalı `error.os` mesajını (tr/en) gösteriyor ve istisnanın metnini göstermiyor, çünkü o metin çoğunlukla yolu, yol da hesap adını içeriyor; ayrıntı günlüğe gidiyor (`1b25521`). Beş çağrı yeri `call()` üzerinden çağırıyor ve kayıt başarısızsa başarı mesajı ile rerun çalışmıyor (`228d903`). Kanıt: `tests/test_dashboard_pages.py`'de beş yerin her biri için AppTest (`PermissionError` → sayfada mesaj, istisna yok, `.env` bayt bayt aynı) ve statik bekçi; `tests/test_ui_service_call.py`. Dal bütün `call()` çağıranlarına ait: başka bir sayfanın servis çağrısından çıkan `OSError` da (`requests.RequestException` dahil, o da bir `OSError`) artık bu mesajla görünüyor | ~~**6E** ("Doğrulama ve test borcu", ROADMAP), tetikleyici: **6E başladığında** (2026-10-11'de eklendi). **Ateşlendi 2026-11-10:** kullanıcı kararıyla (K-E11) 6E, 6E-1'in ilk commit'i `15642f7` ile başlamış sayılıyor. İş 6E-2c'de~~ |
| ~~Dil seçici `.env`'e `call()` sınırının dışından yazıyor: `ui/language.py` `_persist` → `config.persist_language` → `set_env_value`. Bir widget callback'i olduğu için `.env` yazılamazsa `OSError` ham traceback olarak çıkar (kaynaktan çıkarım, ölçülmedi). 6E-2 PR3'ün statik bekçisi yalnız `save_multiple_env`'i izliyor, bu yolu görmüyor~~ | **Kapandı (6E-2 PR6, `b6a690e`, 2026-11-17;** T2(a) ilkesi). Önce ölçüldü (M10): AppTest'te ham `PermissionError`, mesajında `.env`'in tam yolu. Şimdi `persist_language` `bool` döndürüyor; `config.LANGUAGE` her durumda güncelleniyor (seçim bu süreçte geçerli), `OSError` günlüğe `WARNING` (exc_info), seçici aynı koşuda `sidebar.language.not_saved` uyarısını çiziyor (tr/en). Testler: `test_a_language_env_cannot_take_still_applies_and_is_reported`, `test_a_language_env_cannot_take_applies_now_and_says_it_was_not_saved`. Sınır (kaynaktan çıkarım, ölçülmedi): sonraki bir `reload()` `.env`'deki eski dili geri yükler — `reload()` dosyayı okur. Önceki sahip: **6E** (K-E9; 6E-2 PR3 keşfi, 2026-11-11) |
| ~~`ensure_api_key` `.env` yazılamayınca `OSError`'ı yutup anahtarı yalnız `os.environ`'a koyuyor; Ayarlar yine "✅ API key kaydedildi" diyor, günlükte satır yok~~ | **Kapandı (6E-2 PR6, `09452a7`, 2026-11-17;** kullanıcı kararı T2(a), 2026-11-11: kullanıcı uyarılır, tasarım korunur). 6E-2 PR3 raporunda tartışmalı madde olarak açılmıştı, depoya yazılmamıştı. `ensure_api_key` artık `ApiKeyResult(key, saved)` döndürüyor ve `OSError`'ı `WARNING` (exc_info) olarak günlüğe yazıyor; Ayarlar `saved` False'ta başarı satırı çizmiyor, `settings.apikey.not_saved` uyarısını `st.rerun()`'dan sonraki koşuda gösteriyor. API sunucusu (`init(generate_api_key=True)`) dönüş değerini kullanmıyor; orada kanal günlük satırı. Testler: `test_an_api_key_env_cannot_take_is_kept_for_the_process_and_reported`, `test_an_api_key_env_takes_is_reported_as_saved`, `test_an_api_key_env_cannot_take_is_reported_after_the_rerun`, `test_an_api_key_env_takes_is_still_confirmed` |
| `BASLAT.bat` fallback'i (`.env.example` yokken) 19 anahtardan 1'ini üretiyor. İşlevsel kayıp yok — 19'unun da modül default'u var ve yazılan tek değer default'una eşit — ama `.env.example`'ın 49 satırlık dokümantasyonu kayboluyor | Tetikleyici: **`.env.example` olmadan dağıtılan bir paket üretildiğinde**; aksi hâlde **v1.1** |

---

## `config.init()` çağrılmadan okuma hâlâ sessiz

**Where:** [`config.py`](../src/defect_risk_analyzer/config.py),
[`tests/test_entry_points.py`](../tests/test_entry_points.py)

Faz 6A bir AST bekçisi ekledi: sevk edilen sekiz giriş noktası `config.init()`'e
ulaşmak zorunda — doğrudan, ya da tek sıçramada (`bootstrap()`, ve sıçramanın
kendisi de AST ile doğrulanıyor, sabit bir isim listesine güvenilmiyor). Bu,
tehdidi **sevk öncesi** yakalıyor.

Çalışma zamanında hâlâ hiçbir şey tutmuyor: `init()` çağrılmadan okunan her
değer sessizce modül default'una düşüyor. `tests/test_config_init.py` bu
davranışı belgeliyor ve 6A'da değiştirilmedi.

| Borç | İşaret |
|---|---|
| `init()` çağrılmadan değer okumaları sessizce default dönüyor; bekçi bunu yalnız sevk öncesi yakalıyor | Tetikleyici: **config erişim yoluna bir daha dokunulduğunda** (`_initialized` etrafındaki her dokunuş 5C'de hata üretti) |
| `is_first_run()` semantiği denetlenmedi. Ölçüldü: `USE_MOCK_DATA=True` → `is_first_run()` False → sihirbaz atlanıyor. Kusur `is_first_run()`'da değildi, kullanıcı adına yapılandırma yazan kurulumdaydı; 6A onu kapattı | Tetikleyici: **ilk kurulum akışı bir daha değiştiğinde**; aksi hâlde **v1.1** |
| Bekçinin beyan edilmiş kör noktaları: dolaylı config kullanıcıları, koşullu `init()` (çağrıyı görür, yolu görmez), dinamik dispatch, `__main__`'sız `python -m`, repo dışı tüketici | Tetikleyici: **`src/` dışına yeni bir çalıştırılabilir araç eklendiğinde**. **Ateşlendi 2026-12-24 (6E-5'te işaretlendi):** `tests/tools/golden_set_eval.py` (`fdb3b8a`, 6E-4) `config`'i dolaylı kullanıyor, bekçi görmüyor. Kaynaktan bakıldı: `DRA_BASE_DIR`'i `config` yüklenmeden önce geçici bir dizine veriyor, gerçek veriye dokunmuyor. Kör nokta aynı; tetikleyici sıradaki araç için duruyor |

---

## `tests/tools/` araçlarının bıraktıkları

**Where:** [`tests/tools/chroma_cleanup.py`](../tests/tools/chroma_cleanup.py),
[`tests/tools/make_baseline.py`](../tests/tools/make_baseline.py)

Faz 6A'nın giriş noktası bekçisi bu iki aracı incelemiyor: `chroma_cleanup`
`config`'i doğrudan import etmiyor, `make_baseline` ise zaten `init()`
çağırıyor. Aşağıdakiler bekçinin konusu değil, araçların kendi borçları.

| Borç | İşaret |
|---|---|
| ~~`chroma_cleanup` bugün zararsız ama yapısal olarak değil: `vector_store`'dan yalnız iki modül sabiti alıyor ve iki koleksiyonu da koruyor. "Şu anki koleksiyon"u sormaya başlarsa `USE_MOCK_DATA`'yı `init()`'siz okur ve default `False` → `COLLECTION_LIVE` görür. ChromaDB yolu (`CHROMA_DB_DIR`) import sabiti olduğu için yanlış yol riski yok — ölçüldü~~ | **Kapandı (Faz 7a, `6047cab`, 2026-12-25).** Araç paketten yalnız iki koleksiyon adını alıyor; başka bir şey almaya başlarsa `test_chroma_cleanup_takes_only_the_two_collection_names_from_the_package` kırmızı olur |
| ~~`make_baseline.py:120` `config.get_risk_level` çağırıyor; `config.py`'de böyle bir fonksiyon yok (`core/scoring.py`'de var). Dosya kendi docstring'inde (20-23) dalın çalışamaz olduğunu yazıyor — belgelenmiş ölü dal, ama yine de mayın~~ | **Kapandı (Faz 7a, `6047cab`, 2026-12-25).** Çalışamayan dal silindi; aracın çıktısı iki saatte de önceki sürümle aynı |
| ~~Aynı ölü dalın ikinci kusuru: `make_baseline.py:120` `from defect_risk_analyzer.risk_analyzer import RiskAnalyzer` — modül Faz 2'de silindi (`2a52585`). Dal `_run_mode_a` (:113); dosyanın docstring'i (:30–33) dalın bugünkü ağaçta çalışamayacağını yazıyor ve `_find_scoring_module()` (:91) her zaman `core.scoring`'i bulduğu için dala girilmiyor. Bu kusur 2026-10-11'e kadar depoda değil, yalnız oturum hafızasında kayıtlıydı. Yan not, ölçüldü: üstteki satır 2026-08-26'da (`603ac50`) yazıldığında `config.get_risk_level` :120'deydi ve docstring cümlesi :20–23'teydi; bugün :136 ve :30–33 — hücre tarihli olduğu için düzeltilmedi~~ | **Kapandı (Faz 7a, `6047cab`, 2026-12-25)**, üstteki satırla birlikte |
| ~~`tests/tools/` araçlarının testi yok. 6E keşfinin kapsam ölçümünde (2026-11-09, `0d4e3c6`) `chroma_contract_probe.py`, `make_baseline.py` ve `module_map_report.py` %0. Aynı ölçümde `core_boundary_check.py` de %0 göründü, ama o alt süreçte koşuyor; ölçümün kör noktası~~ | **Kapandı (Faz 7a, `6047cab`, 2026-12-25).** Üçünün de `tests/test_developer_tools.py`'de kısa testi var; `chroma_contract_probe` sahte bir istemciyle koşuyor, gerçek chromadb'ye karşı yine elle çalıştırılır |

---

## Sidebar connection indicators show presence, not validity

**Where:** [`src/defect_risk_analyzer/ui/shell.py`](../src/defect_risk_analyzer/ui/shell.py)

Sidebar'daki "✅ Jira: Bağlı" ve "✅ LLM: Groq" göstergeleri
`config.is_jira_configured()` / `config.is_llm_configured()` sonucunu
gösteriyor. Bu iki fonksiyon yalnızca **anahtarın dolu olup olmadığına**
bakıyor, geçerli olup olmadığına değil.

**Detail:** doğrulandı — ölü bir Jira token'ı ve ölü bir Groq anahtarıyla,
ikisi de 401 dönerken sidebar her ikisini de yeşil gösteriyordu. Kullanıcı
sistemi çalışır sanıp analiz başlatıyor ve hatayı ancak LLM çağrısı
başarısız olduğunda görüyor. Ayarlar sayfasındaki "Bağlantıyı Test Et"
butonları gerçek doğrulamayı yapıyor, ama sonucu hiçbir yerde saklamıyor.

**Impact:** yanlış güven. Fonksiyonel bir hata değil, ama arıza teşhisini
zorlaştırıyor.

**Planned fix (Phase 5):** UI bölünürken dört durum ayrılacak —
*yapılandırılmamış* / *kontrol edilmedi* / *geçersiz* / *doğrulanmış*. Ağ
doğrulaması `core/` katmanına giremez (bağımlılık kuralı), bu yüzden bir
adapter üzerinden ve her render'da değil; açık bir tetikleyiciyle ya da
önbelleğe alınmış sonuçla çalışmalı.

*6E taraması (2026-11-10):* Faz 5 kapandı ve dört durum yapılmadı;
`ui/shell.py:180` ve `:185` hâlâ `is_jira_configured()` /
`is_llm_configured()` gösteriyor. **Sahibi v1.1** (yeni yetenek: doğrulama
durumu ve onu tutan adapter; K-E9 kuralı).

---

## The webhook extra is a declaration, not a physical separation

**Where:** [`requirements.txt`](../requirements.txt),
[`requirements-webhook.txt`](../requirements-webhook.txt)

Faz 2 Adım 4 `fastapi`, `uvicorn`, `pydantic` ve `httpx`'i `requirements.txt`
dışına, opsiyonel `webhook` ekstrasına taşıdı. Ama `chromadb` bu paketlerin
**dördünü de kendi bağımlılığı olarak** çekiyor, dolayısıyla ekstra
kurulmasa bile ortamda bulunuyorlar. Kurulum boyutu azalmadı.

**Detail:** `pip show chromadb` → `Requires: fastapi, httpx, pydantic,
uvicorn, opentelemetry-instrumentation-fastapi, ...`. Yalnız `requirements.txt`
ile kurulan temiz bir sanal ortamda dördü de mevcut.

**Impact:** ayrım gerçek ama **kod düzeyinde**, paket düzeyinde değil. Değeri
şurada: niyet açıkça yazılı, `pip install -e ".[webhook]"` çalışıyor, ve
çekirdek kod yolu bu modüllere hiç dokunmuyor —
`baseline/check_core_boundary.py` importları loader seviyesinde engelleyip
bunu doğruluyor. "Çekirdek ortamda fastapi yok" iddiası ise **yanlış olur**.

**Follow-up (Faz 2 kapanışı):** ilk halinde `requirements-webhook.txt` bu dört
paketi `==` ile sabitliyordu ve Docker build'i onları iki kez kuruyordu:
`chromadb` en güncelini çekiyor (fastapi 0.141.1, pydantic 2.13.4,
starlette 1.6.0, uvicorn 0.52.1), ardından ikinci `pip install` bunları
kaldırıp eski pinleri geri koyuyordu. Tesadüfen çalışıyordu çünkü
0.115.6 ≥ 0.95.2; `chromadb` tabanını yükseltseydi sessizce uyumsuz hale
gelirdi. Düzeltildi: pinler alt sınıra çevrildi ve iki dosya **tek bir pip
çağrısında** kuruluyor, böylece çözümleme bir kez yapılıyor ve gerçek bir
çakışma build'i sessizce geçmek yerine düşürüyor.

**Planned fix:** yok — `chromadb` bağımlılığı sürdükçe paket düzeyinde ayrım
çözülemez. Faz 4'te vektör katmanı ele alınırken daha hafif bir istemci
değerlendirilirse bu da kendiliğinden düzelir. Alt sınırlar sabitleme
sağlamadığı için, yeni bir fastapi sürümünün `api.py`'yi bozmasına karşı asıl
koruma Faz 3'teki testler olacak.

*6E taraması (2026-11-10):* Faz 4 kapandı ve ayrım gerçekleşmedi; kaydın
dayandığı faz bayat.
- Ayrımın yolu artık chromadb 1.x geçişi: 1.x, `fastapi`yi runtime'dan
  `dev` extra'sına taşıyor (bu dosyada "`chromadb` 1.x `fastapi`yi
  runtime'dan `dev` extra'sına taşıyor" satırı). Geçiş 6D-5 → v1.1.
- **Sahibi v1.1** (büyük bağımlılık değişikliği; K-E9 kuralı).
- Cümlenin son yarısı da bayat: ~~`api.py`'nin HTTP davranışını test eden bir
  test yok.~~ Kaydı "`GET /blind-spots` sözleşmesi" bölümünde; ~~sahibi 6E~~
  6E-2 PR18'de kapandı (2026-12-22), 14 ucun HTTP testleri var.

---

## ~~Two processes share one ChromaDB directory~~ — 6E-3e'de kapatıldı

**Where:** [`docker-compose.yml`](../docker-compose.yml),
[`src/defect_risk_analyzer/adapters/vector_store.py`](../src/defect_risk_analyzer/adapters/vector_store.py)

`docker-compose --profile webhook up` çalıştırıldığında dashboard ve API
servisleri `app-data` volume'ünü paylaşıyor, yani ikisi de aynı
`data/chroma_db` dizinine bağlanıyor.

**Detail:** Faz 2 Adım 2 doğrulaması sırasında gerçek bir arıza olarak
görüldü: ikinci bir process veri yükleyince canlı dashboard'un Pattern
sayfası `Collection ... does not exist` verdi ve o oturum boyunca bozuk
kaldı. Sebebi, bir tam veri yüklemesinin (`load_bugs` → `VectorStore.reset()`)
koleksiyonu silip yeniden yaratması, o sırada yükleme yapmayan tarafın
elindeki tanıtıcıyı geçersiz bırakmasıydı. `VectorStore._run()` bu hatayı
tanıyıp istemciyi ve tanıtıcıyı düşürerek bir kez yeniden deniyor, dolayısıyla
kullanıcıya yansıyan kalıcı bozulma giderildi.

**Faz 4(a) PR-1 sonrası:** olağan bir yükleme artık hiçbir şeyi toptan
silmiyor. Diff-sync yalnız değişen id'leri `upsert`, gelen listede olmayanları
`delete` ediyor; mock ve canlı veri de ayrı koleksiyonlarda. Tanıtıcıyı
geçersiz kılan silme-yeniden-yaratma yalnız açık bir `reset()` çağrısında
kaldı ve `reset()`'in `src/` içinde çağıranı yok. Yani yukarıdaki arızayı
üretmek için birinin `reset()`'i kasten çağırması gerekiyor.

**Impact:** yarış daraldı, bitmedi. İki process aynı anda senkronize ederse
`get()` ile `upsert`/`delete` arasına girmek hâlâ mümkün: A tarafı mevcut
durumu okur, B tarafı yazar, A eskimiş bir plana göre siler. Kaybedilen kayıt
bir sonraki senkronizasyonda geri gelir — eskisi gibi oturum boyu süren
bozulma değil, tek turluk bayatlama. SQLite kilit çakışması da teorik olarak
mümkün. Varsayılan `docker-compose up` tek servis çalıştırdığı için normal
kullanımda görülmez; yalnız `webhook` profili açıkken geçerli.

`_run()`'ın stale-handle kurtarma dalı bu yüzden korunuyor: tam olarak
`reset()` yaşadığı sürece yük taşıyor. `reset()` bir gün silinirse kurtarma
dalı aynı commit'te silinmeli — not `_run()`'ın docstring'inde duruyor.

**Workaround until then:** iki profil birlikte çalışıyorken veri
senkronizasyonunu tek taraftan yapın.

**Planned fix:** kalan yarış için tek yazar kilidi ya da tek yönlü
senkronizasyon gerekir. Varsayılan kurulum tek servis çalıştırdığı ve kalan
etki tek turluk bayatlamaya indiği için önceliklendirilmedi; bir faza
bağlanmadı.

*Sahip:* ~~**6E-3e**~~ *kapandı, aşağıda* (Q-A (a), kullanıcı kararı,
2026-12-22: "5. Ölçek ve dayanıklılık" başlığı eklendi; API ile panelin aynı
dizine eşzamanlı yazması orada ölçülür).

**Düzeltme (2026-12-24, ölçüldü):** yukarıdaki "tek turluk bayatlama" yanlıştı,
bozulma **kalıcıydı**. chromadb 0.6.3 arama dizinini 1.000 yazmada bir, yalnız
yazan sürecin belleğindeki görünümle diske yazıyor. Ötekinin eklediği bug'lar
listede kalıyor ama benzerlik aramasında bulunmuyor; senkron onları
"değişmemiş" saydığı için yeniden başlatma da senkron da düzeltmiyor. Yalnız
büyük projede değil: 300 bug'da, toplam 1.200 yazmadan sonra da 5/5. Eşiğin
altında ise açık süreç, ötekinin yazdığını yeniden başlayana dek aramada
görmüyordu. "database is locked" hiç görülmedi.

**Kapandı (6E-3e, `f6174f5`, 2026-12-24; kullanıcı kararı (c)):** API kendi
dizinini kullanıyor (`config.API_CHROMA_DB_DIR`, `data/chroma_db_api`), panelin
yolu aynı. Gerçek panel ve API yollarıyla beş senaryoda 5'er tekrar: iki dizin
de 25/25 sağlam. Tablo `ROADMAP-v2.md`'de, soru j. İki tarafın senkronunu tek
yerden yapma tavsiyesi artık gerekmiyor. Kalan: aynı programın iki kopyası
("6E-3e: ölçek ve eşzamanlılık").

**Önceden iki programla kullanılmış dizin** bozulmuş olabilir ve düzeltme onu
onarmaz. İki programı da kapatıp `data/chroma_db` klasörünü bir kez silin; panel
sonraki açılışta `bugs.json`'dan yeniden kurar. Başka hiçbir veri o klasörde
durmuyor. Belirtisi: Buglar sayfasında var olan bir bug'ın benzer bug, kopya ya
da pattern sonuçlarında hiç çıkmaması.

---

## `delete_collection` yüklenmemiş segmenti diskte bırakıyor

**Where:** `data/chroma_db` (izlenmiyor, `.gitignore`'da), chromadb 0.5.23

Bir koleksiyon silindiğinde HNSW segment klasörü ve `embeddings` satırları
diskte kalabiliyor. `SegmentAPI.delete_collection` (`api/segment.py:376-390`)
önce `sysdb.delete_collection` ile defter kaydını siliyor, sonra
`manager.delete_segments` çağırıyor; ama `LocalSegmentManager.delete_segments`
asıl silmeyi `if segment["id"] in self._instances` koşulunun içinde yapıyor —
yani segment o süreçte daha önce **yüklendiyse**. Koleksiyonu hiç okumamış taze
bir istemci sildiğinde `_instances` boştur: `collections` ve `segments` satırları
gider, klasör ve `embeddings` satırları yetim kalır.

Faz 4(a) PR-1 öncesi her yükleme koleksiyonu silip yeniden yarattığı için bu
mekanizma yükleme başına bir klasör biriktirdi.

**Detail:** 2026-08-15'te geliştirici makinesinde (PR-2 öncesi) ölçüldü:
47 segment klasörü / 78.964.700 bayt, `chroma.sqlite3` 3.158.016 bayt
(771 sayfa, `auto_vacuum` 0, `freelist_count` 0). 46 klasör hiçbir `segments`
satırında geçmiyordu; 976 `embeddings` satırının 956'sı, 6.832
`embedding_metadata` satırının 6.692'si yetimdi; `segment_metadata`,
`collection_metadata` ve `max_seq_id` tablolarının her birinde 46 yetim satır
vardı. ROADMAP bu klasör sayısını önce 9 olarak kaydetmişti; arada büyümüş.
Sayılar geliştirici makinesine özgüdür — dizin izlenmiyor.

Cascade'e güvenilemiyor: `collection_metadata.collection_id` DDL'de
`ON DELETE CASCADE` taşıdığı ve chroma `PRAGMA foreign_keys = ON` yaptığı
(`db/impl/sqlite.py:102`) hâlde 46 yetim satır ölçüldü. Nedeni araştırılmadı —
`segments.collection` var olmayan bir tabloya işaret ediyor
(`REFERENCES collection(id)`, tablo adı `collections`), pragma bağlantı başına
ve satırlar pragma'sız bir bağlantıdan silinmiş olabilir. Araç bu yüzden hiçbir
cascade'e güvenmiyor, her yan tabloyu açıkça siliyor ve sonrasında doğruluyor.

**Impact:** yalnız disk; okunan hiçbir şey etkilenmiyor. Artık araçla
temizlenebiliyor ama **tekrar birikiyor**: `reset()` ya da elle bir
`delete_collection` her çağrıldığında aynı mekanizma bir klasör daha bırakır.
Faz 4(a) PR-1 sonrası olağan yüklemeler diff-sync yaptığı için birikme hızı
yükleme başına birden sıfıra indi, ama sıfırlanmadı.

**Workaround:** [`tests/tools/chroma_cleanup.py`](../tests/tools/chroma_cleanup.py).
Varsayılan mod ölçer ve yazmaz; `--apply` açık onayla siler. Tanınan koleksiyon
bulunmazsa uygulamayı reddeder — "araç bozuk" ile "kullanıcı henüz senkronize
etmemiş" aynı envanteri ürettiği için. Dizin `.gitignore`'lu ve tek bir
`refresh` ile yeniden üretilebilir, geri dönüş güvencesi budur.

**Kapandı (Faz 4(a) PR-2):** terk edilmiş `defect_history` koleksiyonunun
kendisi. Araç onu siliyor; ayrı bir borç olarak izlenmesi gerekmiyor.

**PR-2 sonrası ölçüm (2026-08-15, geliştirici makinesi):** araç bir `refresh`
sonrası gerçek dizine karşı uygulandı. `refresh` `defect_history_mock`
koleksiyonunu oluşturdu, böylece araç artık tanıdığı bir koleksiyon buldu ve
reddetmeyi bıraktı.

| | Temizlik öncesi | Sonrası |
|---|---|---|
| Segment klasörü | 48 (47 yetim + 1 canlı) | 1 (`defect_history_mock`) |
| `chroma.sqlite3` | 3.321.856 bayt / 811 sayfa | 1.241.088 bayt / 303 sayfa |

Silinen: 47 klasör / 78.964.700 bayt. Satırlar — `embedding_fulltext_search`
976, `embedding_metadata` 6.832, `embeddings` 976, `embeddings_queue` 20,
`max_seq_id` 47, `segment_metadata` 47, `segments` 2, `collection_metadata` 47,
`collections` 1.

`chroma.sqlite3` VACUUM ile 2.080.768 bayt (508 sayfa) küçüldü; klasörlerle
birlikte toplam 81.045.468 bayt geri alındı. Yeniden koşturulan rapor modu
`DROP 0` diyor ve tüm satır sayaçları sıfır.

Silme doğrulandı: dashboard 20 bug gösteriyor, örüntü tespiti çalışıyor,
AP-104 için benzerlik araması %75-78 skorlarla 5 sonuç döndürüyor — yani VACUUM
sonrası HNSW indeksi sağlam ve canlı koleksiyon zarar görmemiş.

Ayrıca canlıda doğrulandı: **kova artık dolmuyor.** İki ardışık yükleme arasında
klasör sayısı 1'de kaldı. Faz 4(a) PR-1'in diff-sync iddiası ölçümle tutuyor —
yukarıdaki "tekrar birikiyor" uyarısı olağan yüklemeler için değil, yalnız
`reset()` ya da elle bir `delete_collection` çağrıldığı durumlar için geçerli.

**Küçük çıktı tutarsızlığı:** temizlik sonrası raporda `embeddings_queue` ve
`collections` satırları hiç listelenmiyor, önceki raporda vardı. Sebebi
`deletion_statements`: bu iki yüklem yalnız düşecek koleksiyon varken listeye
ekleniyor, düşecek koleksiyon kalmayınca satırları da kayboluyor. İşlevsel bir
sorun değil — her iki durumda da silinecek satır sıfır — ama tablonun şekli
koşudan koşuya değişiyor.

*6E-5 taraması (2026-12-24):* kalan yarının (kitaplığın yetim bıraktığı klasör)
sahibi yazılmamıştı. **v1.1** (durma kuralı): yalnız disk, veri etkilenmiyor,
araç temizliyor. Araç varsayılan olarak yalnız `data/chroma_db`'ye bakıyor;
API'nin `data/chroma_db_api` dizini (6E-3e) yol verilerek temizlenir.

---

## ~~Retiring `compare_service.py` drops three regression checks~~ — Faz 5A'da kapatıldı

**Where:** [`tests/test_blind_spots.py`](../tests/test_blind_spots.py),
[`tests/test_analysis_service_query.py`](../tests/test_analysis_service_query.py),
[`tests/test_risk_summary_contract.py`](../tests/test_risk_summary_contract.py)

Faz 3, `baseline/compare_service.py`'yi emekli etti. O script beş bölümü
refactor öncesi `RiskAnalyzer` ile karşılaştırıyordu; yeni test paketi bunların
ikisini devraldı, biri kısmen karşılandı, **üçü karşılıksız kaldı**:
`risk_for_query`, `defect_density`, `blind_spots`.

Emekli etmek yine de doğruydu: script eski `RiskAnalyzer`'ı
`git show <ref>:...` ile git geçmişinden yüklüyordu, yani geçmiş yaşlandıkça
çürüyor ve CI'da hiç koşamıyordu.

**Faz 5A kapanışı.** Üçü de karşılandı, `blind_spot_detector` yeniden
yazımından **önce** — sıra tutuldu. Kapanırken iki şey düzeltildi:

- **Bu testler "geri getirilmedi", sıfırdan yazıldı.** Bu kayıt "geri getir"
  diyordu ve bu yanıltıcıydı: `baseline/` dizini hiçbir commit'te, hiçbir
  branch'te, hiçbir dangling object'te yok (`git log --diff-filter=D -- "tests/*"`
  boş; deponun tamamındaki tek dosya silmesi `risk_analyzer.py` ve üç `scripts/*.bat`).
  `compare_service.py` versiyon kontrolü dışında yaşayan bir scratch script'ti.
  Kurtarılacak bir referans yoktu.
- **Kayıp Faz 3'te oldu, Faz 2'de değil.** Faz 2 (`2a52585`) `risk_analyzer.py`'yi
  sildi; üç kontrolü düşüren, `compare_service.py`'yi emekliye ayıran Faz 3.

**Beklenen değerler nereden geldi:** `blind_spots` testi `module_stats` ve
`risk_scores` girdilerini `tests/data/scores-aff55c6-now2026-04-01.json`'dan
okuyor — dosya `trend`, `total_bugs`, `open_bugs`, `recent_bug_count`,
`risk_score` ve `risk_level`'ı zaten taşıyor. Beklenen `risk_level` dizgileri de
oradan okunuyor, yazılmıyor; böylece `_score_to_level`'in özel 80/60/35 kopyası
commit edilmiş kanıta karşı denetleniyor. `days_open` değerleri sabit saate karşı
tarih çıkarması, türetmesi assert'in üstünde yazılı. `tests/data/` altına yeni
dosya eklenmedi.

Not: `rising_unattended` örnek veriyle **hiç** üretilemiyor — `increasing`
trendli tek iki modül (Authentication, Payment) örnekteki tek iki
"üzerinde çalışılan" bug'ı taşıyan modüller. Boş sonuç gerekçesiyle pinlendi,
dolu hâli sentetik girdiyle.

---

## `GET /blind-spots` sözleşmesi Faz 5A'da kırıldı

**Where:** [`src/defect_risk_analyzer/api.py`](../src/defect_risk_analyzer/api.py),
[`src/defect_risk_analyzer/api_models.py`](../src/defect_risk_analyzer/api_models.py)

Her bulgu artık hazır cümle taşıyan `recommendation` alanı yerine `code` ve
`params` döndürüyor. Bu **kırıcı** bir değişiklik ve ROADMAP:268 onu
"API kontratını kıran adım" olarak zaten öngörmüştü.

**Detail:** endpoint dict'i ham döndürüyordu — `response_model` yok,
`api_models.py`'de model yok. Yani sözleşme yalnızca fonksiyonun literal
dict'iydi, ve kırılmanın tek bir test tarafından bile fark edilmemesinin sebebi
buydu. Faz 5A kırılmanın olduğu commit'te `BlindSpotReport`'u ekledi ve
`response_model=` bağladı.

`response_model` ters riski getiriyor: model payload ile uyuşmazsa FastAPI
alanları sessizce düşürür ve gürültülü bir kırılma sessizleşir. Bu yüzden model
alan alan assert edilmiyor, gerçek bir detector çıktısına karşı round-trip
ediliyor (`BlindSpotReport(**payload).model_dump() == payload`); Pydantic
bilinmeyen anahtarları attığı için modelin unuttuğu her alan karşılaştırmayı
düşürür.

**Kalan borç:** `params` `dict[str, Any]`, `code` başına ayrımlı birlik değil.
Daha kesin olurdu ama 5C'nin genişleteceği dört şekli çivilerdi. Ayrıca bu
endpoint'in HTTP davranışı hâlâ test edilmiyor — pakette API test altyapısı yok
(`TestClient` yok, `api.py` modül seviyesinde `analyzer` singleton'ı kuruyor,
route API anahtarı bağımlılığı taşıyor). Sözleşme servis seviyesinde pinlendi.

*6E taraması (2026-11-10):* bu "kalan borç"un sahibi yazılmamıştı.
- **HTTP davranışının testi:** ~~sahibi 6E~~ (test borcu; K-E9 kuralı). 6E
  keşfinin kapsam ölçümünde (2026-11-09) `api.py`'nin hiçbir satırı
  çalışmıyordu. ~~6E-2'ye mi alınacağı K-E5 kararına bağlı.~~ *Bayat
  (2026-11-22):* K-E5(a) 2026-11-11'de verildi, api.py "küçük boşluklar"
  arasında sahipli kaldı; kalan HTTP testleri ~~**6E-2**'de~~ (kullanıcı kararı
  1a, 2026-11-22). Satırı: "6E keşfinde bulunan küçük test boşlukları".
  **Kapandı (6E-2 PR18, 2026-12-22):** `tests/test_api_endpoints.py`.
- `TestClient` artık pakette kullanılıyor (`tests/test_api_auth.py`), ~~ama
  `api.py`'nin kendisine değil~~ 6E-2 PR5'ten beri `api.py` için de.
- ~~`params`'ın ayrımlı birliğe çevrilmesine sahip yazılmadı. Kurala tek
  başına uymuyor; kullanıcı kararı bekliyor.~~ *Sahip (kullanıcı kararı,
  2026-11-10; depoya 2026-11-22'de yazıldı):* `params`'ın ayrımlı birliğe
  çevrilmesi **v1.1**.

**Faz 5C eki:** aynı boşluk `GET /patterns`'te de vardı ve aynı şekilde
kapatıldı — `PatternResponse` + `response_model=`, dolu payload'la round-trip
(`tests/test_pattern_contract.py`). 5C `summary` alanını `code`/`params` ile
değiştirdiği için kırılma yine olacaktı; bu kez model kırılmadan önce eklendi.
5A'nın bıraktığı fallback sorusu — "çalışma zamanı locale dosyalarına geçerken
eksik anahtar çökme mi hak eder" — `ui/i18n.py::UnknownMessageKey`'de
kapandı: bir locale'de eksik anahtar kaynak dile düşüyor ve log'a uyarı
yazıyor, her iki locale'de de eksik anahtar fırlıyor. Birinci yol sevk edilen
üründe erişilemez, çünkü `test_locale_key_sets_match` iki dosyanın anlaşmasını
zorunlu kılıyor.

---

## Görünen metinle karşılaştırma — üçüncü kez çıkan kalıp hatası

**Where:** [`src/defect_risk_analyzer/ui/setup_wizard.py`](../src/defect_risk_analyzer/ui/setup_wizard.py),
[`src/defect_risk_analyzer/ui/pages/analiz.py`](../src/defect_risk_analyzer/ui/pages/analiz.py),
[`src/defect_risk_analyzer/ci_analyzer.py`](../src/defect_risk_analyzer/ci_analyzer.py)

Bu depoda üç kez aynı hata yapıldı: bir dalın kararı, kullanıcıya **gösterilen**
dizeye bağlandı. Gösterilen dize sunum katmanının çıktısıdır — dile,
biçimlendirmeye, emoji'ye, kısaltmaya göre değişir. Karar her zaman sabit bir
anahtara bağlanmalı. Üçü de düzeltildi; kayıt düzeltme için değil, **nasıl
bulundukları** için.

| nerede | ne yapıyordu | nasıl bulundu |
|---|---|---|
| `ci_analyzer.infer_modules_from_files` (Faz 4(b) A) | yol içinde çıplak alt dizge: `auth` ∈ `docs/probe/auth-probe.md` | iki probe PR'ıyla ölçülerek |
| `setup_wizard.py` — `if "Demo" in mode:` | görünen radio etiketinde alt dizge arıyordu | i18n taşıması |
| `pages/analiz.py` — `if analysis_type == "Bug Key ile":` | Türkçe literal ile karşılaştırma | i18n taşıması |

**Impact:** ikincisi İngilizce'de **tesadüfen** çalışmaya devam ediyordu —
"Demo Mode" da "Demo" içeriyor — yani bir sonraki locale bütün dalı kazara
belirlerdi. Üçüncüsü İngilizce arayüzde **her zaman** `False` verirdi: tekli
analiz sekmesi sessizce serbest metin moduna düşer, kullanıcı Bug Key alanını
hiç göremezdi. Hiçbiri istisna atmıyor, hiçbiri loglamıyor.

**İkisi de i18n taşıması olmadan görünmezdi.** Türkçe tek dil olduğu sürece
literal her zaman eşleşiyordu; hatayı ortaya çıkaran şey testler değil, ikinci
bir dilin var olmasıydı. Bu, fazın beklenmedik kazancı ve kaydın asıl sebebi.

**Planned fix:** yok — üçü de kapalı. Kural ileriye dönük: `if <widget değeri>
== <literal>` görüldüğünde literalin bir locale değeri olup olmadığına
bakılmalı. Öyleyse ya sabit anahtarlı `options` + `format_func` kullanılmalı, ya
da karşılaştırma `t(...)` çağrısının kendisiyle yapılmalı. 5C ikincisini seçti,
çünkü birincisi `at.radio.set_value()` ile sürülen 5B testlerini kırardı.

---

## ~~`common_keywords` sırası her süreçte değişiyor — kullanıcı iki farklı kök neden görüyor~~ — 6D-6b'de kapatıldı

**Where:** [`src/defect_risk_analyzer/pattern_detector.py`](../src/defect_risk_analyzer/pattern_detector.py)

`_extract_common_keywords` kelimeleri `set(words)` üzerinden sayıyor ve
`Counter.most_common` eşit sayıdaki kelimeleri **ekleme sırasına** göre
sıralıyor. Ekleme sırası set yineleme sırasıdır, o da string hash
randomizasyonuna bağlıdır. Yani eşit sıklıktaki anahtar kelimeler her süreçte
farklı sırada çıkıyor.

**Ölçüm** (aynı girdi, altı ayrı süreç, `tests/test_pattern_detector.py`
fixture'larıyla aynı bug kümesi):

```
'3 bug — ortak tema: ödeme, timeout, bağlantı, checkout'
'3 bug — ortak tema: checkout, bağlantı, timeout, ödeme'
'3 bug — ortak tema: bağlantı, ödeme, checkout, timeout'
'3 bug — ortak tema: timeout, ödeme, checkout, bağlantı'
'3 bug — ortak tema: bağlantı, timeout, checkout, ödeme'
'3 bug — ortak tema: ödeme, checkout, bağlantı, timeout'
```

**Impact:** bu bir ürün hatası, test rahatsızlığı değil. Buglar sayfasındaki
"💡 Olası Ortak Neden" önerisi `keywords[0]` ve `keywords[1]`'i adlandırıyor
(`ui/pages/buglar.py`). Kullanıcı aynı bug kümesine iki kez baktığında —
uygulamayı kapatıp açmak yeter — **iki farklı kök neden** öneriliyor. Anahtar
kelime etiketleri de aynı şekilde karışıyor. Hiçbir şey hata vermiyor; öneri
her seferinde makul görünüyor, sadece aynı değil.

**Neden 5C kapsamı dışı:** düzeltme `_extract_common_keywords`'ün sıralamasını
değiştirmek demek — iş mantığı davranışı, ve kullanıcının gördüğü çıktıyı
değiştirir. 5C bir çeviri fazı; taşıdığı cümleyi aynı bırakmakla yükümlü.
Kararsızlık taşımadan önce de vardı.

**Planned fix:** `most_common`'a kararlı bir ikincil ölçüt eklemek —
`sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))` — eşitlikleri
alfabetik olarak çözer ve süreçler arası kararlı hâle getirir. `pattern_detector`
testleriyle birlikte, Faz 6. Testler bunu gizlemiyor: birebir cümle pin'i tek
ortak anahtar kelimesi olan bir kümede kurulu, anahtar kelime listesi ise küme
karşılaştırmasıyla doğrulanıyor.

**Kapandı (6D-6b, 2026-10-10) — planlanandan geniş.** Bu kayıt yalnız anahtar
kelimeleri anıyordu. 6D-6b'nin tarayıcı kontrolünde kullanıcı aynı mekanizmanın
**modülü** de değiştirdiğini gördü: TR örnek verisinde bir pattern'in modülü
yeniden başlatmalarda Frontend → Inventory → Reporting → Inventory oldu, bug
listesi aynı kaldı. Kaynakta üç yer vardı: küme bir `set` olarak yineleniyordu
(`cluster_bugs`), kelimeler `set(words)` üzerinden sayılıyordu, ve
`Counter.most_common` beraberliği ekleme sırasıyla çözüyordu — modülde,
öncelikte ve kelimelerde. Şimdi:
- küme anahtar sırasıyla yineleniyor (`sorted(cluster_keys)`);
- modül ve kelime beraberliği kod noktası sırasıyla çözülüyor. ç ğ ı ö ş ü
  z'den sonra gelir; yerele duyarlı sıralama cevabı makineye bağlardı
  (kullanıcı kararı);
- öncelik beraberliği `core/scoring.py`'nin `PRIORITY_WEIGHTS` sırasıyla, ağır
  olan önce; tablonun bilmediği öncelikler bilinenlerden sonra ve kendi
  aralarında ada göre (kullanıcı kararı). `DEFAULT_PRIORITY_WEIGHT` bilerek
  kullanılmıyor, bilinmeyeni Medium ile Low arasına koyardı.

Testler `tests/test_pattern_detector.py`'nin sonunda. Biri aynı beraberlikli
girdiyi sabit sekiz `PYTHONHASHSEED` ile sekiz alt süreçte koşuyor; eski kodda
sekiz seed'in sekizi de farklı cevap veriyor, yani kırmızısı şansa bağlı değil.
Mutasyonlar ve mock verideki yeni çıktı: "Faz 6D-6 eki", 6D-6b bölümü. Bir
plotly bump PR'ına kullanıcı kararıyla, ayrı bir commit olarak girdi.

---

## Paket verisi wheel'e giriyor mu — testle görülemeyen sınıf

**Where:** [`pyproject.toml`](../pyproject.toml),
[`src/defect_risk_analyzer/ui/locales/`](../src/defect_risk_analyzer/ui/locales/)

`ui/locales/*.json` bir paket değil (`__init__.py` yok), yani
`packages.find` onları görmüyor ve wheel'e yalnız paket verisi olarak
girebiliyorlar. Faz 5C planı bunu "girdi olmadan wheel locale'siz çıkar" diye
öngörmüştü. **Öncül ölçümle çürüdü.**

**Ölçüm:** setuptools 84.0.0 (izole build ortamının çektiği sürüm) `pyproject.toml`
ile yapılandırılmış projelerde `include_package_data`'yı zaten `True` yapıyor.
Her iki locale dosyası `[tool.setuptools.package-data]` girdisi **olmadan da**
wheel'e giriyor — temiz bir `build/` ile iki kez doğrulandı. İlk ölçüm
geçersizdi: bayat bir `build/` ağacı ikinci build'i bedavaya geçiriyordu.

Girdi yine de duruyor, çünkü kural "paket dizinindeki her şey" değil: aynı
build'de `ui/` altına konan bir `.txt` probe wheel'e **girmedi**. Yani dahil
etme kuralı uzantıya ya da desene bağlı ve bu projenin denetiminde değil.
**Probe deneyi kirliydi** — hem uzantı hem dizin değişti, dolayısıyla kuralın
tam olarak ne olduğu belirlenmedi.

**Impact:** bu sınıfın tamamı testle görülemez. Kaynak checkout'ta dosyalar
zaten oradadır; eksiklik yalnız kurulmuş bir wheel'de ortaya çıkar ve orada
`dra` açılır, sayfa yapılandırmasını çizer, ilk `t()` çağrısında
`FileNotFoundError` fırlatır. Aynı sınıfta iki komşu daha var: `module-map.json`
ve `data/sample_bugs*.json` — ikisi de `src/` dışında, wheel'e **hiç** girmiyor,
`config` onları `BASE_DIR` üzerinden diskten okuyor. Bu bilinçli
(`_resolve_base_dir()` girdisine bakınız) ama aynı görünmezliği paylaşıyor.
*2026-12-24 (Faz 7a, `cca9457`):* örnek veri artık paketin içinde
(`sample_data/`) ve wheel'e giriyor. Sınıfı artık `install-check.yml` görüyor:
kurulmuş programı depo dışından çalıştırıyor. `module-map.json` dışarıda kaldı.

**Planned fix:** yok. Doğrulama yöntemi kayıt altında: wheel kurup içeriğini
listelemek, ve **önce `build/` silmek** — bayat bir ağaç kontrolü bedavaya
geçirir. Faz 7'nin "temiz makinede `pipx install`" maddesi bunu doğal olarak
kapsıyor.

---

## ~~`format_pattern_summary`'nin UI'da çağıranı yok~~ — Faz 7a'da kapatıldı

> **Kapandı (Faz 7a, `0822129`, 2026-12-25; kullanıcı kararı 2a).** Fonksiyon
> ve iki dil anahtarı silindi. `GET /patterns` yanıtı iki dilde de aynı.
> Aşağısı kapanmadan önceki kayıt; önerisi seçilmedi.

**Where:** [`src/defect_risk_analyzer/ui/messages.py`](../src/defect_risk_analyzer/ui/messages.py)

Faz 5C `pattern_detector`'ın ürettiği cümleyi `ui/messages.py`'ye taşıdı, ama
hiçbir sayfa onu render etmiyor. Bugün yalnız testler çağırıyor.

**Detail:** bu 5C'nin yarattığı bir durum değil, devraldığı bir durum. Taşınan
`summary` alanını da hiçbir UI sayfası okumuyordu — `ui/pages/buglar.py`
`pattern_id`, `bug_count`, `common_component`, `common_keywords`,
`common_priority`, `severity` ve `bug_keys` kullanıyor. Alan yalnızca
`GET /patterns` tarafından dönüyordu ve dönmeye devam ediyor.

Fonksiyon yine de doğru yerde: mimari kural 3 kullanıcıya görünen metnin `ui/`
katmanında üretilmesini istiyor, cümlenin bir sahibi olmak zorunda, ve
`GET /patterns` tüketicisi için referans render bu. Silinseydi locale
anahtarları Python'dan erişilemez kalırdı — ki `test_every_message_is_actually_used`
bunu zaten yakalardı.

**Planned fix:** karar, silmek değil kullanmak yönünde olmalı: pattern
expander'ının içinde tema cümlesini göstermek bugün gösterilmeyen gerçek bir
bilgi eklerdi. Bir UI kararı olduğu için 5C'de yapılmadı (faz metni taşıyor,
eklemiyor). Faz 7'nin vitrin çalışmasıyla birlikte değerlendirilsin.

---

## İstisna metinleri çevrilmiyor — i18n'in sınırı `ui/` katmanında bitiyor

**Where:** [`src/defect_risk_analyzer/ui/service.py`](../src/defect_risk_analyzer/ui/service.py)

Hata sınırı (`call()`) beş `st.error` üretiyor ve hepsi locale'den geliyor —
ama içindeki `{detail}` istisnanın kendi mesajı ve o **İngilizce**. İngilizce
arayüzde fark edilmiyor; Türkçe arayüzde "⚠️ LLM hatası: Rate limit exceeded"
gibi karışık bir cümle çıkıyor.

**Impact:** düşük ama gerçek. Kullanıcı hatayı Türkçe bir çerçeve içinde
İngilizce okuyor. Ayrıca `services/analysis_service.py` ve `adapters/`
katmanlarındaki istisna mesajları da mimari kural 3'ün kapsamına girer:
kullanıcıya ulaşan metin oradan geliyor.

**Neden 5C'de yapılmadı:** düzeltmek istisnaları da yapısal veriye çevirmek
demek — her `raise ValueError("...")`'ın bir `code` + `params` taşıması, yani
5A'nın kalıbının üç modüle daha uygulanması. Kapsam olarak 5C'nin iki katı ve
`core/` saflığına da dokunur. 5C sınırı bilinçli olarak `ui/` katmanının kendi
ürettiği metinde çizdi.

**Planned fix:** 5A/5C kalıbının `services/` ve `adapters/` istisnalarına
uygulanması. Faz 6, `keyring` ve `SECURITY.md` işiyle birlikte —
`llm_provider.py`'nin sağlayıcıya göre değişen hata eşleşmesi
(`per-file-ignores` girdisinde kayıtlı) zaten aynı kodu açıyor.

*6D-4e notu (2026-10-10):* o eşleşme artık yok. İki sağlayıcı da 429'u
SDK'nın `RateLimitError` tipinden tanıyor; Groq'un "rate_limit" ile
OpenAI'nin "rate limit" asimetrisi metin eşleşmesiyle birlikte kalktı (bkz.
"Faz 6D-4e eki"). Bu bölümün asıl borcu — istisna metinlerinin
çevrilmemesi — değişmedi.

*6E-2 PR3 notu (2026-11-11):* `call()` artık altı `st.error` üretiyor. Yeni
`OSError` dalının mesajı (`error.os`) `{detail}` taşımıyor: istisnanın metni
çoğunlukla yolu, yol da hesap adını içeriyor; ayrıntı günlüğe gidiyor. Bu dal
bölümün borcunu ne küçültüyor ne büyütüyor — öteki beş dalın `{detail}`'i hâlâ
çevrilmemiş.

*Sahip (kullanıcı kararı, 2026-11-10; depoya 2026-11-22'de yazıldı):*
**v1.1**. Yukarıdaki "Faz 6" planı gerçekleşmedi; Faz 6 bu iş yapılmadan
kapandı.

---

## Aktif dil bir modül global'i — çok oturumlu kullanımda yarışıyor

**Where:** [`src/defect_risk_analyzer/ui/i18n.py`](../src/defect_risk_analyzer/ui/i18n.py),
[`src/defect_risk_analyzer/ui/language.py`](../src/defect_risk_analyzer/ui/language.py)

`i18n._active` bir modül global'i ve `shell.bootstrap()` her script koşusunda
onu o oturumun `session_state`'inden set ediyor. Streamlit ise eşzamanlı tarayıcı
oturumlarını **aynı süreçte ayrı thread'lerde** koşturuyor. İki oturum farklı
dil seçerse son yazan kazanır ve öteki oturum bir sonraki yeniden çiziminde
yanlış dilde render olabilir.

**Neden böyle:** alternatifi `t()`'nin her çağrıda `st.session_state` okuması.
O da `i18n.py`'yi streamlit'e bağlardı, ki bugün bağlı değil — ve
`tests/test_i18n_locales.py`'nin 40+ testi (anahtar kümeleri, fallback, çıplak
literal taraması) `AppTest` maliyeti olmadan, script bağlamı olmadan koşuyor.
Ayrıca `t()` bir yeniden çizimde birkaç yüz kez çağrılıyor.

**Impact:** yerel, tek kullanıcılı bir masaüstü aracı için sıfır. `dra` tek
kullanıcının makinesinde tek tarayıcı sekmesi açıyor. Streamlit Cloud demosunda
(Faz 7) ise gerçek: aynı anda iki ziyaretçi farklı dil seçerse birbirlerini
etkiler.

**Demoda kapandı (Faz 7b-2, `6b68f72`, 2026-12-25).** Demo İngilizce'ye sabit,
seçici yok; eşzamanlı iki tarayıcı oturumunda, biri adresle Türkçe istese de,
üç sayfa da İngilizce kaldı. Global aynen duruyor: normal programda, aynı panele
iki kişi bağlanırsa yarış sürer (tek kullanıcılı kullanımda etkisi yok).

**Planned fix:** Faz 7 Streamlit Cloud demosunu kurarken yeniden
değerlendirilmeli. Demo tek dile sabitlenirse (dil seçici gizlenir) sorun
ortadan kalkar; seçici kalacaksa `t()` `session_state`'e taşınmalı ve locale
testleri `AppTest`'e devredilmeli — o takas o zaman ölçülsün.

---

## `DRA_LANGUAGE` test izolasyonu dolaylı — `_CONFIG_KEYS` değil, `.env` içeriği koruyor

**Where:** [`tests/test_dashboard_pages.py`](../tests/test_dashboard_pages.py)
(`_CONFIG_KEYS`, `_rewrite_env`, `restorable_env`, `unconfigured`)

`config.set_env_value` `.env`'in yanında `os.environ`'a da yazıyor, dolayısıyla
`.env`'e yazan bir test süreç ortamını da kirletiyor. `_rewrite_env` bunu
`_CONFIG_KEYS` listesindeki anahtarları teardown'da `os.environ`'dan silerek
çözüyor — ama `DRA_LANGUAGE` o listede **yok**, hâlbuki dil seçicisini süren
iki test tam olarak o anahtarı yazıyor.

**Ölçüm:** bir pytest eklentisiyle, izlenen testlerin teardown'ı *bittikten*
sonra durum okundu (`pytest_runtest_logreport(when="teardown")`; ilk denemede
kullanılan `pytest_runtest_teardown` hook'u fixture finalizer'larını sarmaladığı
için onlardan **önce** çalışıyor ve yanıltıcı bir `'en'` gösteriyordu):

```
before test_choosing_a_lan os.environ='tr'  config.LANGUAGE='tr'  sample=sample_bugs.json
after  test_choosing_a_lan os.environ='tr'  config.LANGUAGE='tr'  sample=sample_bugs.json
session end                os.environ='tr'  config.LANGUAGE='tr'  sample=sample_bugs.json
```

Yani **bugün sızıntı yok.** Anahtar `_CONFIG_KEYS`'e eklenmedi, çünkü ölçüm
gerekmediğini gösterdi.

**Neden çalışıyor:** `_CONFIG_KEYS` sayesinde değil. Teardown'daki
`config.reload()` → `load_dotenv(ENV_FILE, override=True)`, geri yazılan
`CONFIGURED_ENV` bloğu `DRA_LANGUAGE=tr` satırını **içerdiği** için değeri
`os.environ`'a geri basıyor. Koruma, silme listesinden değil, dosya
içeriğinden geliyor.

**Impact:** bugün sıfır; latent. `load_dotenv` yalnız dosyada adı geçen
anahtarları override ettiği için, boş `.env` yazan bir fixture (`unconfigured`
→ `_rewrite_env("")`) ile `DRA_LANGUAGE` yazan bir test birleşirse anahtar
`os.environ`'da hayatta kalır ve sonraki testler yanlış dilde koşar. Bugünkü
`unconfigured` testleri dil yazmıyor, o yüzden birleşim hiç oluşmuyor —
ölçüldü, o yol da `'tr'` gösteriyor.

**Planned fix:** bir faza bağlanmadı. Tetikleyicisi net: `unconfigured` (ya da
boş `.env` yazan başka bir fixture) kullanan bir teste dil yazımı eklenirse,
aynı commit'te `DRA_LANGUAGE` `_CONFIG_KEYS`'e girmeli. Asıl kalıcı çözüm
`_CONFIG_KEYS`'i elle bakımdan çıkarmak — silinecek anahtarları
`CONFIGURED_ENV`'den türetmek — ama bu, listenin bugünkü ikinci işini (ilk
çalıştırma denetiminin baktığı anahtarları temizlemek) de kapsayacak şekilde
ayrıca ölçülmeli.

---

## ~~`calculate_risk_for_query`'nin sıfır-skor guard'ı — latent, canlı değil~~ — 6E-3a'da kapatıldı

**Where:** [`src/defect_risk_analyzer/services/analysis_service.py:226-232`](../src/defect_risk_analyzer/services/analysis_service.py)

Anahtar eşleme döngüsü `best_score = 0`'dan başlayıp `score > best_score` ile
koruyor. Yani adı sorguda geçen ama skoru 0 olan bir modül `best_module`'ü hiç
atamıyor; sorgu, modül hiç adlandırılmamış gibi vektör yoluna düşüyor ve bambaşka
bir modüle atfedilerek dönebiliyor.

**Bu kusur bugün tetiklenemiyor, ve bunu ölçmek önemliydi.** Faz 5A planı bunu
"canlı hata" diye kaydediyordu; test yazılınca kırmızı verdi ve varsayım yanlış
çıktı. `module_stats`'tan gelen hiçbir modül 0 alamıyor:
tanınmayan öncelik bile `DEFAULT_PRIORITY_WEIGHT` 2.5 ağırlığında, en düşük
gerçek ağırlık Low 2.0, yani `priority_factor` tabanı 0.4. Mümkün olan en sessiz
modül — tek kapalı Low bug, azalan trend, ihmal edilebilir yoğunluk — yine de
**11** alıyor:

    (0.4 × 60 + 0.0 × 40) × 1.0 × 0.8 × 0.55 = 10.56 -> 11

Hiç bug'ı olmayan bir modül 0 alırdı ama `module_stats` bug'ları gruplayarak
kurulduğu için oraya giremez.

**Impact:** bugün yok. Yarın olabilir — bir öncelik ağırlığı eklemek, hacim
çarpanını değiştirmek ya da `bug_density`'yi yeniden tanımlamak gerçek bir
modülü 0'a indirdiği anda kusur sessizce canlanır.

**Neden burada:** hem tabanı (gerçek bug'lardan üretilen hiçbir modül 0 almaz)
hem guard'ın kendisini (enjekte edilmiş 0 atılır) `test_analysis_service_query.py`
pinliyor. İkinci test bugün varsayımsal; skorlama değişirse kimse fark etmeden
varsayımsal olmaktan çıkar.

**Planned fix:** guard `score > best_score` yerine "modül adlandırıldı mı"
sorusunu ayrı tutmalı — `best_module is None or score > best_score`. Faz 6.

**Kapandı (6E-3a, `bf798c2`, 2026-12-22; kullanıcı kararı (a)):** döngü tam bu
koşulu kullanıyor. Gerçek veride hiçbir skor değişmiyor (10.505 sentetik
modülde 0 skor yok); 0'ı enjekte eden test M28 kodunda kırmızıydı. *Düzeltme:*
yukarıdaki "en düşük skor 11" yanlıştı, `Lowest` (ağırlık 1.0) unutulmuş:
`(0.2 × 60) × 0.8 × 0.55 = 5.28 -> 5`.

---

## ~~`_days_since` naive bir referans saatini sessizce 0'a çeviriyor~~ — 6E-3a'da kapatıldı

**Where:** [`src/defect_risk_analyzer/blind_spot_detector.py`](../src/defect_risk_analyzer/blind_spot_detector.py)

`detect_blind_spots` Faz 5A'da keyword-only `now` parametresi aldı. Naive bir
`now` geçilirse ve bug'lar aware ise (gerçek Jira verisinin tamamı `+0300`
taşıyor), çıkarma `TypeError` fırlatıyor — ve `_days_since`'in
`except (ValueError, TypeError): return 0` bloğu bunu yutuyor.

**Impact:** her `days_open` sıfır olur. `stale_bugs` tamamen boşalır,
`neglected_critical_bugs` her bug'ı "bugün açılmış" gösterir. Hata **yeşil
tarafta** başarısız oluyor: hiçbir şey fırlatmıyor, hiçbir şey loglamıyor, rapor
yalnızca sessizce boşalıyor.

Bu teorik değil: `tests/data/` snapshot'larının `_baseline_now` alanı naive
(`"2026-04-01T12:00:00"`), yani pinleme testinin doğal olarak yapacağı ilk şey
tam olarak bu hataydı. Test aware bir saat kuruyor ve tuzağı ayrıca pinliyor
(`test_a_naive_now_is_swallowed_into_zero_days`).

**Planned fix:** `_days_since`'in `except` bloğu ayrıştırma hatasıyla
karşılaştırma hatasını ayırmalı; ikincisi yutulmamalı. Faz 5A davranış
değiştirmediği için yalnızca görünür kılındı. Faz 6.

**Kapandı (6E-3a, `fc08d7c`, 2026-12-22; kullanıcı kararı (a)):**
`detect_blind_spots` saat dilimsiz bir `now`'ı girişte `ValueError` ile
reddediyor; "yerel saat say" seçeneği sonucu makineye bağlardı. Üretim hep
`datetime.now(UTC)` kullandığı için hiçbir ekran ya da HTTP yanıtı değişmedi.
Test: `test_a_naive_now_is_refused`.

---

## Kör nokta analizi "analiz edilmiş" sayarken tarihe bakmıyor

**Where:** [`src/defect_risk_analyzer/blind_spot_detector.py`](../src/defect_risk_analyzer/blind_spot_detector.py)
(`_find_unanalyzed_risky_modules`)

Fonksiyon kendisine verilen her `analysis_results` kaydının `affected_modules`
listesini birleştiriyor — **hiçbir zaman penceresi yok**. Tek bir analiz, kaç
yıl önce yapılmış olursa olsun, o modülü rapordan kalıcı olarak siliyor.
Eşleşme ayrıca tam ve büyük/küçük harfe duyarlı bir dizgi karşılaştırması, ve
`affected_modules` ham LLM çıktısından geliyor.

**Impact:** bugün geliştirici makinesinde tam olarak bu durum var.
`data/analysis_results.json` 16 kayıt taşıyor, hepsi `2026-03-23` tarihli, ve bu
kayıtlar bugünün riskli modüllerini "analiz edilmiş" sayarak listeden eliyor.
Sayfa daha temiz görünüyor çünkü veri bayat, çünkü kapsam iyi değil.

**Neden 5A'da düzeltilmedi:** üç sebep. (1) Bir recency penceresi eklemek
pencere uzunluğuna dair bir tasarım kararı ve 5A'nın davranış-koruyucu iddiasını
kirletirdi. (2) İlgili veri dosyaları `.gitignore`'da ve takip edilmiyor
(`git ls-files data/` yalnız `.gitkeep` ve `sample_bugs.json` döndürüyor), yani
bir PR'ın düzeltebileceği bir depo içeriği yok. (3) Kusur artık
`test_an_ancient_analysis_still_counts_a_module_as_analyzed` ile pinli, yani
değiştirildiğinde görünür bir diff üretecek.

**Planned fix:** `analyzed_at` üzerinden bir tazelik penceresi; ayrıca modül adı
eşleşmesi normalize edilmeli. Faz 6.

*Sahip (kullanıcı kararı, 2026-11-10; depoya 2026-11-22'de yazıldı):*
**v1.1**. Yukarıdaki "Faz 6" bayat: Faz 6 bu iş yapılmadan kapandı.

---

## `classify_bugs` diske hiç yazmıyor

**Where:** [`src/defect_risk_analyzer/component_classifier.py`](../src/defect_risk_analyzer/component_classifier.py),
[`src/defect_risk_analyzer/jira_client.py`](../src/defect_risk_analyzer/jira_client.py)

`classify_bugs` yalnızca bellekteki dict'leri yerinde değiştiriyor
(`bug["component"] = new_component`) ve aynı listeyi döndürüyor. Modülde hiçbir
kalıcılık yok — ne `open`, ne `json`, ne `config` importu.

**Detail:** `jira_client.fetch_and_save()` `bugs.json`'u `_normalize_issue()`
çıktısından doğrudan yazıyor ve eksik component'leri `"Unknown"` yapıyor. Bu
yazma, `AnalysisService.load_bugs()` veriyi görmeden **önce** oluyor. Sınıflandırma
sonrasında hiçbir şey sonucu geri yazmıyor.

**Sonuç:** `data/bugs.json` diskte kalıcı olarak 24/24 `"Unknown"`, buna karşın
her süreç açılışında 24'ü de bellekte yeniden sınıflandırılıyor. Sınıflandırıcı
bozuk değil; kalıcılık hiç bağlanmamış. `data/defect_density.json`'daki tek
`"Unknown"` modülü de bunun fosili — sınıflandırma `load_bugs`'a bağlanmadan
önceki bir kod yolundan kalma, `risk_score: 100 / CRITICAL` ile.

Mock ile canlı arasındaki fark girdide, kodda değil: `classify_bugs` her iki
modda da koşuyor (`analysis_service.py:98-108`, mock/live ayrımının üstünde),
ama `sample_bugs.json`'da 20/20 component dolu olduğu için orada no-op.

**Test durumu:** ~~`component_classifier`'ın anahtar mantığının hâlâ testi yok.~~
*Bayat (2026-11-12, 6E-2 PR4b'de düzeltildi):* anahtar mantığının kendi test
dosyası var, `tests/test_component_classifier.py` (6E-2b `7193e03`, PR4, PR4b);
ayrıntı aşağıda, "`component_classifier` kusurları" bölümünde. Kalıcılık
kararı bu kaydın asıl konusu ve hâlâ açık. Kaydın ilk hâli:
`test_analysis_service_indexing.py:189-213` yalnızca çağrı noktasını pinliyor
(boş component'li bir bug `Authentication`'a düşüyor). Faz 5A'ya alınmadı:
asıl bulgu bir test boşluğu değil, bir veri katmanı kararı, ve ROADMAP:115
`pattern_detector` / `component_classifier` testlerini zaten tek kalem olarak
listeliyor.

**Planned fix:** kalıcılık kararı (sınıflandırılmış component'ler `bugs.json`'a
geri yazılsın mı, yoksa türetilmiş veri olarak mı kalsın) Faz 6; anahtar mantığı
testleri `pattern_detector` ile birlikte.

*6E taraması (2026-11-10):*
- ~~**Anahtar mantığı testlerinin sahibi 6E (6E-2b)** (test borcu; K-E9
  kuralı).~~ `pattern_detector`'ın testi 5C'den beri var. **Kapandı (6E-2b,
  `7193e03`, 2026-11-11).**
- ~~Kalıcılık kararına sahip yazılmadı. Bir tasarım kararı ve kurala tek
  başına uymuyor; kullanıcı kararı bekliyor.~~ *Sahip (kullanıcı kararı,
  2026-11-10; depoya 2026-11-22'de yazıldı):* kalıcılık kararı **v1.1**.

---

## Sidebar navigasyonunu yalnız kaynak okuyan bir test koruyor

**Where:** [`src/defect_risk_analyzer/ui/shell.py`](../src/defect_risk_analyzer/ui/shell.py),
[`tests/test_dashboard_pages.py`](../tests/test_dashboard_pages.py)

Faz 5B navigasyonu `st.page_link` ile çiziyor. Streamlit 1.41.1'in `AppTest`'i bu
elemanı tanımıyor: `testing/v1/element_tree.py`'de karşılığı yok, `UnknownElement`
olarak düşüyor. Yani render edilmiş sayfaya bakan hiçbir iddia sidebar'da dört
bağlantı mı, üç mü, hiç mi olduğunu söyleyemez. Biri yanlışlıkla silinirse o sayfa
erişilemez hâle gelir ve süit yeşil kalır.

`test_nav_declares_all_four_pages` bu boşluğu kaynağı `ast` ile okuyarak kapatıyor:
`page_link` çağrılarını topluyor, tam dördü olduğunu, hedeflerin sırasıyla
`app.py`, `pages/buglar.py`, `pages/analiz.py`, `pages/ayarlar.py` olduğunu ve her
birinin diskte var olduğunu doğruluyor. Mutasyonla sınandı: bir `page_link`
silinince kırmızıya dönüyor.

**Impact:** test çağrının **varlığını** görüyor, **çalıştığını** değil. Bir
`page_link` koşullu bir dalın içine taşınırsa — `if config.is_llm_configured():`
gibi — AST hâlâ dört çağrı sayar ve test yeşil kalır, ama kullanıcı üç bağlantı
görür. Aynı şekilde `render_nav()` hiç çağrılmaz olursa da fark etmez; onu tutan
tek şey `bootstrap()`'ın kendisi.

**Planned fix:** yok, ve bilinçli. Doğru çözüm yukarı akışta — `AppTest`'in
`page_link` için bir erişimci kazanması. Streamlit sürümü yükseltildiğinde
`element_tree.py`'de `page_link` var mı diye bakılsın; varsa bu test render
edilmiş ağaca karşı yeniden yazılabilir ve AST sürümü silinir.

*6E-5 taraması (2026-12-24): bu koşul gerçekleşti.* Pinli streamlit 1.68.0'ın
(`b82804e`, #92) `AppTest`'inde `page_link` erişimcisi var; hangi sürümde
geldiği ve bu depodaki dört bağlantıyı görüp görmediği ölçülmedi. Testin
yeniden yazılması **v1.1** (durma kuralı); bugünkü AST testi yerinde.

---

## ROADMAP Faz 3'te olup Faz 3'e alınmayanlar

**Where:** [`docs/ROADMAP-v2.md`](ROADMAP-v2.md), [`tests/`](../tests/)

Faz 3'ün kapsamı, ROADMAP-v2'nin "Faz 3 — Testler" başlığından dardı. Aşağıdakiler
teknik bir engelden değil, faz kapsamında olmadıkları için yapılmadı. Belge ile
gerçeğin sessizce ayrışmaması için buraya yazıldı.

**Detail:**

- **`tests/test_adf_parser.py`** — `parse_adf_to_text`
  ([`jira_client.py:25`](../src/defect_risk_analyzer/jira_client.py)) saf ve
  özyinelemeli; ROADMAP'in kendi deyimiyle "en yüksek getiri". Buradaki en ucuz
  gerçek boşluk. ~~**Hâlâ açık; sahibi 6E (6E-2a).**~~ 6E keşfinin kapsam
  ölçümünde (2026-11-09) fonksiyonun hiçbir satırı çalışmıyordu.
  **Kapandı (6E-2a, `4aa02bd`, 2026-11-11):** `tests/test_adf_parser.py`'de
  30 test; xfail gerektiren kusur yok.
- ~~**`tests/test_anonymizer.py`** — round-trip **ve telefon regex'i düzeltmesi**
  (sürüm numarası, sipariş kodu ve tarih maskelenmemeli). Dikkat: bu eksik bir
  test değil, **yaşayan bir hata**; test yazmak tek başına yetmez.~~
  **Kapandı (6B, #14; 6E taramasında işaretlendi, 2026-11-10):** `efefa11`
  (21 test, sekizi yazıldığı gün kırmızı) ve aynı PR'daki düzeltme. Ayrıntı:
  ROADMAP, Faz 3 bölümü.
- **`pattern_detector.py`, `component_classifier.py`** — hiç testleri yok.
  `blind_spot_detector.py` Faz 5A'da karşılandı (`tests/test_blind_spots.py`);
  `component_classifier` için ayrıca yukarıdaki "`classify_bugs` diske hiç
  yazmıyor" kaydına bakın.
  *6E taraması (2026-11-10):* "hiç testleri yok" yarı yarıya bayat.
  - `pattern_detector`'ın testi var: `tests/test_pattern_detector.py`,
    `f7c33f7` (ilk PR #11, 2026-08-23), 6D-6b'de (#52) genişledi.
  - ~~`component_classifier`'ın kendi testi hâlâ yok. Sahibi 6E (6E-2b).~~
    **Kapandı (6E-2b, `7193e03`, 2026-11-11):**
    `tests/test_component_classifier.py`'de 38 test, 9'u xfail. Kusurlar
    aşağıdaki "`component_classifier` kusurları" bölümünde.
    *6E-2 PR4 (2026-11-11):* 104 test, xfail yok; 9 kusur düzeltildi.
    *6E-2 PR4b (2026-11-12):* 147 test; fiil kökleri (+38) ve son üç ASCII
    kopyası (+5).
    *6E-2 PR4c (2026-11-13):* 168 test; fiil olmayan dört türetme (+21).
- ~~**`pip-audit`** — ROADMAP hem `requirements-dev.txt` hem CI için istiyor;
  ikisinde de yok. Faz 3 CI'a `pytest` + `ruff` ekledi, bunu eklemedi.~~
  **Kapandı (6D-4d-2, 2026-10-07):** `pip-audit==2.10.1`
  `requirements-dev.txt`'te, CI'da ignore'suz rapor ve iki yönlü bir kapı.
  Aşağıdaki "Faz 6D-4d-2 eki".
- **Kapsam rozeti / `pytest-cov` eşiği** — **bilerek reddedildi**, ertelenmedi.
  Yüzde hedefi, kapsamı yükseltmek için zayıf test yazma baskısı yaratır; ölçüt
  testin gerçekten bir şeyi kontrol etmesidir. `pytest-cov` kurulu kalıyor,
  isteyen elle çalıştırabilir. Sonradan gözden kaçmış bir eksik sanılmasın diye
  buraya yazıldı.

~~**Planned fix (Phase 5):** `test_adf_parser.py` ve `test_anonymizer.py`
(regex düzeltmesiyle birlikte) önce; detektör testleri `blind_spot_detector`
yeniden yazımıyla aynı fazda.~~ *6E taraması (2026-11-10):* Faz 5 kapandı,
plan bayattı. Bugünkü sahipler yukarıda, maddelerin yanında:
- `test_anonymizer` 6B'de yapıldı.
- `test_adf_parser` ve `component_classifier` testlerinin ~~sahibi 6E
  (6E-2a, 6E-2b)~~: ikisi de kapandı, `4aa02bd` ve `7193e03` (2026-11-11).

---

## `ruff check .` 70 hatayla düşüyordu; per-file-ignores ile karantinada

**Where:** [`pyproject.toml`](../pyproject.toml)

Faz 3 CI'a `ruff check .` eklerken, deponun bu komutu **hiç geçmediği** ortaya
çıktı: 70 ihlal. README (`### Development`) komutu geçiyormuş gibi belgeliyordu.

**Detail:** dağılım — 54 `E501` (uzun satır), 15 `B904`
(`raise ... from` yok), 1 `F841` (kullanılmayan yerel):

| dosya | kural | adet |
|---|---|---|
| `dashboard.py` — Faz 5B'de temizlendi | E501 / F841 | 37 / 1 |
| `api.py` | B904 | 9 |
| `llm_provider.py` | B904 | 6 |
| `ci_analyzer.py` — Faz 4(b)'de temizlendi | E501 | 5 |
| `api_models.py` | E501 | 4 |
| `prompt_templates.py` | E501 | 3 |
| `blind_spot_detector.py`, `pattern_detector.py` | E501 | 2 + 2 |
| `anonymizer.py` | E501 | 1 |

Genel bir `ignore` listesi yerine `[tool.ruff.lint.per-file-ignores]` kullanıldı:
kurallar depo genelinde açık kalıyor, yani `src/` altına eklenen **yeni** kod —
aynı paketteki diğer dosyalar dahil — hâlâ denetleniyor. Doğrulandı: karantinada
olmayan bir dosyaya eklenen E501 ve yalnız E501 için karantinaya alınmış bir
dosyaya eklenen B904 hâlâ yakalanıyor.

**Impact:** ödünleşim gerçek — karantinaya alınmış bir dosyada, karantinaya
alınmış kuralın **yeni** bir ihlali de gözden kaçar. Girdiler bunu sınırlamak
için olabildiğince dar tutuldu.

**Planned fix:** girdiler dosya bazında ve fazı yazılı olarak konuldu;
`pyproject.toml`'daki her satırın üstünde hangi fazda kalkacağı yazıyor.
Faz 3'te api.py → Faz 6, llm_provider.py → Faz 6, kalanlar sahipsizdi; Faz
6D-4e'den beri hepsinin sahibi **Faz 7'nin temizlik kuyruğu**, tetikleyici
**Faz 7 başladığında** (aşağıdaki bakiye cümlesi). Silinmek için konuldular,
büyütülmek için değil.

**Kapanan:** `dashboard.py` → Faz 5B'de temizlendi (37 E501 + 1 F841).
Taşımadan **önce** yapıldı: 37 uzun satırın yalnız biri yeniden yazımla ölüyordu
(sidebar radio'sunun yedi etiketlik satır içi listesi), kalan 36'sı olduğu gibi
`ui/` altına taşınacaktı ve orada hiçbir karantina yok — yani taşıma commit'i
CI'da kırmızı olurdu. Sarmaların çoğu örtük dize birleştirmesi, yani yanlış
konan bir boşluk kullanıcının okuduğu metni sessizce değiştirir; bir önceki
commit'in içerik testleri değişmeden yeşil kaldığı için bu iddia denetlenebilir.
F841 gerçek bir ölü atamaydı: `page_webhook_results` hiç kullanmadığı bir renk
hesaplıyordu, `display_analysis_result` zaten kendi rengini üretiyor.
`api.py`'nin `B904` girdisi Faz 5'i işaret ediyordu; beklediği sözleşme
yeniden yazımı 5A'da chaining'e dokunulmadan yapıldı, girdi Faz 6'ya taşındı.

**Kapanan:** `ci_analyzer.py` → Faz 4(b) Bölüm A'da temizlendi (5 E501). Satır
sarma gerekmedi: rapor gövdesi yanlış pozitif düzeltmesi sırasında yeniden
yazıldığı için uzun satırlar zaten kalmamıştı, `pyproject.toml` girdisi silindi.
Girdinin üstündeki yorum da yanlış teşhisi tekrar ediyordu ("Faz 4 aligns this
module's component names with component_classifier"); bkz. `ROADMAP-v2.md` Faz 4.

Yukarıdaki 70 / 54 / 5 sayıları Faz 3 anındaki ölçümdür ve geriye dönük
düzeltilmiyor — tarihsel kayıt. Bugünkü bakiye ayrı bir sayıdır: **0 açık**
(0 E501 + 0 B904).

**Kapandı (Faz 7a, `dc7608e` ve `0c1c176`, 2026-12-25).** 22 ihlal düzeldi,
`pyproject.toml`'da istisna kalmadı. LLM'e giden istem metinleri ve OpenAPI
şeması önce/sonra bayt bayt aynı; HTTP kodları, gövdeler ve hata mesajları da.
Sahte bir anahtarı yanıtında geri söyleyen yerel sunucuyla ölçüldü: anahtar
günlüğe ve traceback'e öncekinden fazla düşmüyor.

Aşağısı kapanmadan önceki kayıt; komut hâlâ geçerli.

Ölçüm karantinasız alınır — bakiye, karantinada *duran* ihlallerin sayısıdır,
CI'ın gördüğü değil (`ruff check .` bugün temiz):

```
ruff check . --config "lint.per-file-ignores={}" --statistics
```

Döküm: `api.py` 9 + `llm_provider.py` 4 → 13 `B904`; `api_models.py` 4,
`prompt_templates.py` 3, `pattern_detector.py` 2 → 9 `E501`.
`llm_provider.py`'nin iki 429 dalı Faz 6D-4e'de `raise … from e` ile
zincirlendi (6 → 4); kalan 22'nin hepsi yukarıdaki sahibe, Faz 7'ye bağlı.

`anonymizer.py` bu dökümden düştü: dosya Faz 6B'de yeniden yazıldığında uzun
satır ortadan kalktı ve arkasında hiçbir şey kalmayan karantina girdisi aynı
PR'da silindi (`53bb845`, PR #14). Faz 5B'nin `--isolated --line-length 100
--select E501,F841 src` komutu artık bu sayıyı vermiyor, o yüzden yukarıdaki
komutla değiştirildi.

Bu cümlenin doğruluğunu artık `tests/test_known_debt_tally.py` tutuyor: sayı
ölçümden ayrıldığında paket kırmızıya döner. Bekçi yalnız bu bakiye cümlesini
denetler — yukarıdaki tarihsel sayılara ve dosya bazındaki döküme dokunmaz.

---

## `risk_level_label` tanınmayan seviyeyi ham HTML'e geçiriyor

**Where:** [`ui/theme.py`](../src/defect_risk_analyzer/ui/theme.py) (`:38-47`),
[`ui/results.py`](../src/defect_risk_analyzer/ui/results.py) (`:19-25`)

`risk_level_label()` tanımadığı bir seviyeyi olduğu gibi geri veriyor — kasıtlı,
docstring'i söylüyor: "it is data from outside, and a stored analysis result
carrying something unexpected should still render". O değer `results.py`'de
`unsafe_allow_html=True` taşıyan bir `st.markdown`'a giriyor ve kaçırılmıyor.

Bugün ulaşılabilir değil: `risk_level` `core/scoring.py::get_risk_level()`'den
geliyor ve dört sabitten biri oluyor, `api_models.py:74` de yoldan geçerken
`Field(ge=0, le=100)` ile skoru sabitliyor. Tek savunma **`data/analysis_results.json`
dosyasının güvenilir olduğu varsayımı** — dosyaya yazan her şey bugün bu depodan.

Faz 6C kapsamı dışında bırakıldı. Kapsam `buglar.py` ve `app.py`'deki üç ham
Jira alanıydı; `results.py`'yi açmak farklı bir dosyayı ve farklı bir güven
sınırını ele almak demekti. Sonuç görünür bir asimetri: `app.py` `color`
ifadesini kaçırıyor, `results.py` aynı ifadeyi kaçırmıyor. Asimetri
`tests/test_html_escaping.py`'nin beyaz listesinde gerekçesiyle duruyor —
"tutarlı olsun" diye `results.py`'yi sarmak bir kapsam genişletmesidir, düzeltme
değil.

*6E-2 PR16 (2026-12-22, `01cd4b2` kodu, ölçüldü):* aynı başlığa `risk_score`
da kaçırılmadan giriyor; dosyada dize olarak duran bir skor sayfaya HTML
olarak basılır. `results.py`'de HTML'e giren başka dosya alanı yok: başlığın
öteki parçaları katalog metni ve sabit renk; gerekçe, listeler ve altbilgi
düz markdown. İki değerin diske hangi yollardan ulaşabildiği sahte LLM ve
gerçek uçlarla ölçüldü: LLM yanıtı, `POST /analyze`, `POST /analyze/bulk` ve
`POST /webhook/jira` yükü bu alanları HTML ile verse de diske yazılan skor
tamsayı, seviye dört sabitten biri. Bunu pydantic değil, servisin ikisini de
kendisinin hesaplaması sağlıyor (`BugRiskResult` kayıttan sonra kuruluyor).
**Tek yol dosyayı elle ya da başka bir araçla düzenlemek**; PR15'in denetimi
böyle bir kaydı durdurmuyor (yalnız eleman türüne bakıyor). Dosyadan okunan
sonucu çizen tek yer webhook sekmesi, yani ilgili dosya
`webhook_results.json`; `analysis_results.json` bu fonksiyona gitmiyor.
Düzeltilmedi (K-E3): `tests/test_ui_results.py`'de iki `xfail(strict)`
(`cc288d6`).

| Borç | İşaret |
|---|---|
| Dosyadan gelen tanınmayan bir risk seviyesi ya da dize bir `risk_score` `results.py:19-25`'te kaçırılmadan HTML'e giriyor | Tetikleyici: **`webhook_results.json` ya da `analysis_results.json`'a dışarıdan yazan bir yol açıldığında**; aksi hâlde **v1.1** (skor ve seviye; kullanıcı kararı 2a, 2026-12-22: elle düzenleme dışında yol yok) |

---

## Markdown-link yüzeyi — `transformLinkUri` ezilmiş, LLM çıktısı düz `st.markdown`'da

**Where:** [`ui/results.py`](../src/defect_risk_analyzer/ui/results.py)
(`:30`, `:39`, `:45`, `:52`)

`reasoning`, `affected_modules`, `test_scenarios` ve `recommended_actions` LLM'den
gelip düz `st.markdown` ile basılıyor — `unsafe_allow_html` yok, yani ham HTML
parse edilmiyor. Ama markdown'ın kendisi render oluyor: `[metin](javascript:…)`
ve `![](https://…)` çalışır durumda.

Sebep bundle'da ölçüldü (streamlit 1.41.1, `static/static/js/index.Phesr84n.js`):
Streamlit, react-markdown'ın `javascript:` URI'lerini temizleyen varsayılan
dönüşümünü kimlik fonksiyonuyla eziyor — `function transformLinkUri(tt){return tt}`.
React 18.3.1 prod build'i `javascript:` href'lerini bloklamıyor. Ayrıca hiçbir
katmanda `Content-Security-Policy` yok.

**Bir yanlış çıkarım burada düzeltiliyor:** Faz 6 keşfi "bundle'da DOMPurify 3.1.7
var, yani script çalıştırma muhtemelen engelli" demişti. DOMPurify gerçekten
gömülü ama yalnız `stHtml` chunk'ında (`index.CbuYSrVP.js`), yani `st.html()`
API'sinde — bu proje onu hiç çağırmıyor. `st.markdown` yolunda sanitizer yok;
script'in çalışmaması React 18.3.1'den geliyor (`<script>` parser-inserted olarak
üretiliyor, `on*` nitelikleri attribute yazıcısında düşüyor). Koruma var ama
kaynağı başka, ve link yüzeyini kapsamıyor.

Faz 6C'ye çekilmedi: kapsamı iki katına çıkarır ve içerik olarak farklı bir konu
— HTML kaçışı değil, prompt injection yüzeyi.

| Borç | İşaret |
|---|---|
| LLM çıktısı `javascript:` bağlantısı ya da dış kaynaklı bir görsel üretirse render oluyor | Tetikleyici: **LLM çıktısının render yolu bir daha değiştiğinde**; aksi hâlde **v1.1** |

---

## `Content-Security-Policy` hiçbir katmanda ayarlanmıyor

**Where:** dağıtım yüzeyi — [`Dockerfile`](../Dockerfile),
[`docker-compose.yml`](../docker-compose.yml), streamlit'in kendi sunucusu

Ölçüldü: `Content-Security-Policy` ne streamlit 1.41.1'in Python sunucusunda, ne
servis edilen `static/index.html`'de, ne de `src/` altında geçiyor. CSP olmadan,
`unsafe_allow_html` taşıyan bir gövdeye giren `<img src="https://…">` sayfa
render olur olmaz dış istek atar — Faz 6C'nin kaçış çalışması bunu üretecek yolu
kapattı, ama katman savunması olarak CSP yine yok.

Faz 6C kapsamı dışında: uygulama kodu değil, dağıtım hijyeni.

**6D'de de yapılmadı, ve nedeni ölçüldü.** Streamlit 1.41.1'de CSP başlığı
eklemenin desteklenen bir yolu yok: 55 yapılandırma seçeneğinin hiçbiri
başlıklara dokunmuyor (`server.headless` yalnız ad benzerliği), `_create_app`
sabit bir Tornado route listesi kuruyor ve middleware kancası sunmuyor, ve
servis edilen `static/index.html`'in tek `<meta>`'sı `charset`. Başlığı
uygulayabilecek tek yer bir ters proxy — bugünkü `docker-compose.yml` ise iki
servisi doğrudan yayınlıyor, araya hiçbir şey girmiyor. Proxy eklemek yeni bir
servis, imaj ve sağlık kontrolü demek, ve masaüstü yolunda (`BASLAT.bat`,
`streamlit run`) hiç uygulanmayacağı için korumanın yalnız Docker'da var olduğu
bir güvenlik iddiası üretirdi. Yani bu bir hijyen kalemi değil, altyapı kararı;
6D'nin kapsamından bu yüzden çıkarıldı.

| Borç | İşaret |
|---|---|
| Enjekte edilen bir dış kaynak isteğini durduracak ikinci bir katman yok | **v1.1**, tetikleyici: **dağıtım yoluna bir ters proxy girdiğinde** |
---

## `config.py` ve `__init__.py` kasten `module-map.json`'da yok

**Where:** [`module-map.json`](../module-map.json),
[`ci_analyzer.py`](../src/defect_risk_analyzer/ci_analyzer.py)

Ölçüm — 2026-08-30, `python tests/tools/module_map_report.py`:

| | |
|---|---|
| izlenen dosya | 109 |
| `exclude` ile elenen | 59 |
| kapsamda kalan | 50 |
| bir modüle eşleşen | 36 |
| kapsamda ama eşleşmeyen | 14 |
| `src/**/*.py` kapsamı | 34/36 = **%94,4** |

Araç aynı ölçümü `36 of 50 analyzable (34 of 77 tracked .py)` diye de yazıyor;
77, `tests/` altındakiler dahil bütün `.py` dosyaları. Yukarıdaki %94,4 yalnız
`src/` paketinin kapsamı.

Bu sayılar anlık fotoğraf ve dosya eklendikçe bayatlıyor: **bu kaydı ekleyen PR**
izlenen sayısını 106'dan 109'a, elenen sayısını 56'dan 59'a taşıdı — üç yeni
dosyanın üçü de `exclude`'a düştüğü için `analyzable` 50'de kaldı. Onun için sayı
değil komut yazılı: araç salt okunur, dökümü de basar, ve okuyan kişi güncel
hâlini kendisi üretebilir. Bir bekçiyle tutulmuyor: lint
bakiyesi tek bir cümleydi, bu tablo altı satır ve kapsamı belgenin çoğunu
ilgilendiriyor; her dosya eklemesinde kırmızıya dönen bir bekçi belgeyi
güncellemeyi değil belgeden kaçınmayı öğretir.

Haritasız kalan iki `src` dosyası: `__init__.py` (paket işaretçisi) ve
`config.py`.

**Karar.** `config.py` her modülü besliyor ve tek bir Jira bileşenine ait
değil. Onu bir modüle bağlamak, Faz 4(b)'nin kaldırdığı dosya-adı tahmininin
elle yapılmış hâli olurdu: harita "şu yol şu bileşene aittir" diye bir cümle
kurar, `config.py` için ise böyle bir cümle yok. `module-map.json`'un kendi
`_comment`'i "eşleme yok" cevabının dürüst bir cevap olduğunu zaten söylüyor;
burası o kuralın uygulandığı yer. Bu bir borç değil, kalıcı bir karar.

**Karşı okuma, kayda geçiyor.** %94,4 kapsam ve boşluğun tam olarak bu iki
dosyaya düşmesi, bir kararın sonucu değil desen dokumasından kalan bir delik
gibi de okunur — hele `config.py` deponun en çok dokunulan dosyalarından
biriyken. Bu kaydın yazılması o okumanın dayanağını kaldırmıyor; yalnız
"karar hiçbir yerde yazılı değil" argümanını kaldırıyor.

**Kapsamın iki katmanı var ve boşluk ikisinde de.** Katman 1 `exclude`,
katman 2 `modules`. Dört PR ölçüldü:

```
PR #17  fix/desktop-extra   3 dosya -> kapsamda 0                 Katman 1
PR #18  docs/roadmap        1 dosya -> kapsamda 0                 Katman 1
PR #13  Faz 6A              8 dosya -> kapsamda 3 -> eşleşme 0    Katman 2
6D-1    bu PR               5 dosya -> kapsamda 1 -> eşleşme 0    Katman 2
```

Dördü de `NOT ASSESSED`. Katman 1'dekiler uzantıyla eleniyor (`**/*.toml`,
`**/*.txt`, `docs/**`, `tests/**`). Katman 2'dekiler ise kapsama **giriyor** ve
hiçbir desene uymuyor: 6A'da `.gitignore`, `BASLAT.bat` ve `config.py`; bu PR'da
`module-map.json`'un kendisi. `exclude` listesi uzantıya göre yazıldığı için
uzantısız ve tekil dosyalar birinci ağdan geçiyor, `modules` deseni de onları
tutmuyor — 14 UNMATCHED tam olarak bu artık.

Her iki eleme de tek tek doğru davranış. Bedeli şu: PR #17 gerçek bir paketleme
hatasını düzeltti ve risk raporunda hiç görünmedi, **ve bu kaydı ekleyen PR da
görünmüyor.**

**Neden yeniden ölçülemez bir sayı burada duruyor.** Faz 4(b), token
yaklaşımının en pahalı yanlış pozitifini `api_auth.py` üzerinden ölçmüştü: tek
satırlık bir değişiklik `auth` token'ı üzerinden Authentication'ı ateşleyip
`79/100 HIGH RISK` veriyordu (ölçüm: `ROADMAP-v2.md:237-239`, PR #3). Bugün
yeniden ölçülemez — onu üreten kod (`MODULE_KEYWORDS`, `_path_tokens`,
`_matched_token`) 4(b) Bölüm B'de silindi ve `module-map.json` kasten
`sample_bugs.json` ile örtüşmüyor. Kaynağıyla birlikte duruyor; kaynaksız
yazılsaydı doğrulanamaz bir iddia olurdu.

| Borç | İşaret |
|---|---|
| `config.py` ve `__init__.py`'nin haritasız kalması kalıcı karar — ama kapsam ağının ikinci katmanında 14 dosyalık bir artık var ve bunların hangisinin karar, hangisinin gözden kaçma olduğu dosya bazında yazılı değil | Tetikleyici: **`module-map.json` bir daha genişletildiğinde** |

---

## `anyio==4.14.2` — bir uyarıyı kaldırmak için konmuş transitif pin

**Where:** [`requirements-dev.txt`](../requirements-dev.txt),
bekçi: [`tests/test_dependency_pins.py`](../tests/test_dependency_pins.py)

Faz 6D-3a. `anyio` bu projede hiçbir yerde doğrudan istenmiyor; `chromadb →
fastapi → starlette` zincirinden ve ayrıca `groq`, `openai`, `httpx`,
`watchfiles`'tan geliyor — altısı da üst sınır koymuyor (en dar tavan `<5`).
2026-09-05'te CI'ın çözdüğü sürüm `anyio==4.15.1` idi.

4.15.0 `anyio` ve `anyio.abc` modüllerini tembel importa çevirdi ve geriye-uyum
re-export'larını uyaran alias'lara dönüştürdü. `starlette 1.6.0`
`testclient.py:53`'te modül düzeyinde `anyio.abc.BlockingPortal`'a dokunuyor, ve
CI'ın `pytest` çıktısında `The anyio.abc.BlockingPortal alias is deprecated`
beliriyordu. 4.14.2'de aynı ad düz bir re-export, uyarı orada imkânsız.

**Ölçümler (2026-09-05).** Geçici bir venv'de, `starlette` 1.6.0'da sabit,
yalnız `anyio` değiştirilerek:

| | yakalanan uyarı | bekçi testi |
|---|---|---|
| `anyio==4.15.1` | 2 (httpx→httpx2 **ve** anyio alias) | **kırmızı** |
| `anyio==4.14.2` | 1 (yalnız httpx→httpx2) | yeşil |

`pip install --dry-run -r requirements-dev.txt anyio==4.14.2` → exit 0,
**118 paket** (pinsiz de 118), 13 doğrudan; `starlette`, `fastapi`, `uvicorn`,
`httpx`, `chromadb` kıpırdamadı. Pin paket eklemiyor, hiçbir paketi geri
çekmiyor.

**Uyarı yalnız test yolunda — ölçüldü, varsayılmadı.** `anyio.abc`'nin uyaran
alias'larını (`BlockingPortal`, `CapacityLimiter`, `Condition`, `Event`, `Lock`,
`Semaphore`, `CancelScope`) izleyen bir probe modülü altında import edildiğinde
yalnız `starlette.testclient` `BlockingPortal`'a dokunuyor; paketin **35
modülünün tamamı**, `uvicorn.main`, `defect_risk_analyzer.api`, `cli`,
`ci_analyzer`, `fastapi` ve `chromadb` dokunmuyor. Bu yüzden pin
`requirements.txt`'te değil `requirements-dev.txt`'te: uvicorn ile çalışan
webhook, dashboard ve CLI bu uyarıyı üretmiyor, ve son kullanıcının çözüm
uzayını daraltmak için sebep yok.

**Kabul edilen sonuç:** `pr-risk-analysis.yml` yalnız `requirements.txt` kuruyor
ve `anyio 4.15.x` çözmeye devam edecek — orada uyarı yok, çünkü o yol
`ci_analyzer`'ı çalıştırıyor. `Dockerfile` da bu dosyayı hiç `pip install`
etmiyor. İki iş akışının farklı çözünürlük test etmesi zaten **6D-3b**'nin
maddesi; bu, o listeye bir paket daha ekliyor. (Bu cümle 6D-4d-1'e kadar
depoda olmayan bir maddeye atıf yapıyordu; madde artık aşağıda, "Transitif
sürüklenme — 6D-3b'nin kısıt dosyası ertelendi" bölümünde.)

**İkinci uyarı bu fazın değil.** `StarletteDeprecationWarning: Using 'httpx'
with 'starlette.testclient' is deprecated; install 'httpx2' instead.`
(`testclient.py:40-51`) 6D-3a'dan sonra da duruyor ve durması bekleniyor.
Sahibi **6D-4**. Yukarıdaki tablo bunu gösteriyor: 4.14.2'de bile bir uyarı
kalıyor, yani bekçi testi "hiç uyarı yok" diye boş yere geçmiyor.

**İki bekçi, iki ayrı iş — ve biri ötekinin yerini tutmuyor.**

- `test_requirements_dev_still_carries_the_expected_anyio_pin` = **mutasyon
  bekçisi**. İki mutasyon denendi, ikisi de kırmızı: satırın silinmesi (M1) ve
  satırın `anyio==4.15.1` yapılması (M2). M2 ayrıca testin "satır var mı"
  testine indirgenmediğini gösteriyor.
- `test_starlette_testclient_emits_no_anyio_alias_deprecation` = **gerekçe
  bekçisi**. Uyarının yokluğunu tutar; elemesi mesaj bazında dar tutuldu, geniş
  bir "DeprecationWarning'leri yok say" filtresi 6D-4 httpx2'yi çözdüğünde ya
  da üçüncü bir uyarı çıktığında testi sessizce izin verici yapardı.
- **Gerekçe bekçisi geliştirici makinesinde mutasyon-geçirmez.** "Pini sil"
  mutasyonu yalnız bir metin dosyasını değiştirir; kurulu `anyio` yerinde kalır
  ve 4.15 öncesiyse kırmızı fiziksel olarak imkânsızdır. Kırmızısı bu yüzden
  yukarıdaki geçici venv'de gözlendi. Birleşik takım mutasyon protokolünü
  **yalnız birinci test sayesinde** geçiyor; gizlenirse "iki testimiz var,
  korunuyoruz" yanılgısı üretir.

| Borç | İşaret |
|---|---|
| ~~Bir üst-akış uyarısını susturmak için tutulan transitif pin; `anyio` bu pin durdukça 4.14.2'de donuyor~~ — **Kapandı (6D-4d, 2026-10-06):** tetikleyici ateşlendi (starlette 1.7.0, aşağıdaki 6D-4d-1 eki); pin kaldırıldı, literal bekçi silindi, gerekçe bekçisi kaldı ve artık starlette'in 1.7.0 altına inmesini bekliyor (aşağıdaki 6D-4d eki) | — |
| `chromadb` 1.x `fastapi`yi runtime'dan `dev` extra'sına taşıyor (1.5.9'da ölçüldü); 6D-4b 0.6.3'te durdu ve `starlette` kapanışta kaldı (6D-4b'de kontrol edildi, tetiklenmedi). 1.x'e geçişte `starlette` `requirements-dev.txt`'in kapanışından düşerse gerekçe bekçisi **kırmızıya döner**: 6D-4d'den beri ölçemeyen bekçi skip değil kırmızı (kullanıcı kararı 2026-10-06). Kırmızı bir kusur değil, sinyal: testin koruyacağı şey kalmamıştır | Tetikleyici: ~~**6D-5**~~ **6D-5 (v1.1)**, chromadb 1.x geçişiyle. O PR testi bilerek siler ya da `starlette`'in yeni kaynağına göre günceller; skip'e çevirmez |
| `tests/test_dependency_pins.py` adı genel; dosya bir yığınak değil | Tetikleyici: **dosyaya yeniden bir pin eklendiğinde** (6D-4d'den beri dosyada pin yok, yalnız bir gerekçe bekçisi var) — her yeni pin kendi mutasyonunu gerektirir |

**Faz 6D-3c eki — anyio'nun bump PR'ı tasarım gereği kırmızıdır.** pip
ekosistemi açıldığına göre Dependabot bu pini 4.15.x'e yükseltmek için PR
açacak, ve yukarıdaki iki bekçi o PR'ı kırmızıya çevirecek: mutasyon bekçisi
literal değiştiği için, gerekçe bekçisi uyarı geri geldiği için. **Bu istenen
sinyaldir, yanlış yapılandırma değil** — ilk gelişinde öyle sanılmasın diye
buraya yazıldı. `dependabot.yml`'de `exclude-patterns: ["anyio"]` ile gruptan
çıkarıldı, çünkü grup içinde bu kırmızı, birleştirilemeyecek bir PR'a bağlı
olarak bütün patch/minor bump'ları rehin alırdı. PR kapatılırsa Dependabot onu
aynı sürüm için yeniden açmaz; bir sonraki `anyio` sürümünde yeni bir PR gelir.

**DAMGASIZ — ve 6D-4c'de kısmen bile kapanmadı.** Yukarıdaki son cümle
ölçülmedi. 6D-4c'de üç PR'ın kapanışı API'den tek tek çekildi
(`merged`, `closed_by`, kapanış yorumu) ve **iki kip ölçüldü**:

| kip | gözlem | yorum |
|---|---|---|
| (i) main'in pini hedefe ulaştı | #24, 2026-09-09 17:18:09Z, `closed_by=dependabot[bot]`, `merged=false` | *"Looks like these dependencies are no longer updatable, so this is no longer needed."* |
| (ii) supersede — PR açıkken daha yeni sürüm çıktı | #26, 2026-09-12 14:47:59Z, aynı alanlar | *"Superseded by #35."* — ve #35 aynı sürüm için değil, **daha yenisi** için açıldı (3.8.0 → 3.10.0) |
| (iii) **insanın düz `Close`'u** | **hiç gözlenmedi** | — |
| (iv) **yerinde yeniden yazma** — 2026-09-24'te eklendi | #35, 20:55:38Z `renamed` + 20:55:39Z `head_ref_force_pushed` (`30fc1ae → 501adf9`); #33 aynı dakikada | **yorum yok, kapanış yok.** Başlık "1.58.1 to 3.10.0" → "3.13.0 to 3.16.2"; PR numarası ve dal adı (`openai-3.10.0`) aynı kaldı |

Yukarıdaki cümlenin **her iki yarısının da öncülü "PR kapatılırsa"**. Ölçülen
iki kipte de PR'ı kapatan insan değil botun kendisiydi, ve #26 kapalı değil
**açıkken** ezildi. Yani gözlem (ii) cümlenin ikinci yarısını *makul* kılıyor
ama ölçmüyor; birinci yarısına hiç dokunmuyor.

**Damga (iii) için duruyor.** Deney #25 üzerinde yapılmadı, çünkü #25 kasıtlı
kırmızı sinyalin taşıyıcısı ve harcanmak istenmedi. Tetikleyici: **bir sonraki
gereksiz Dependabot PR'ı** — düz `Close`, sonra bir sonraki taramada aynı
sürümün geri gelip gelmediği gözlenir.

**Yan ölçüm — supersede limite tabi değil.** #35 14:47:58Z'de açıldı, #26
14:48:01Z'de kapandı. O üç saniye boyunca açık pip PR sayısı **6**, yani
`open-pull-requests-limit: 5`'in üstünde. Sıra: önce yeni PR, sonra yorum,
sonra kapatma — yuva boşaltılıp doldurulmuyor.

**Kip (iv), ve (ii) ile (iv)'ü ayıran şey hâlâ bilinmiyor.** #36 (6D-4c)
2026-09-24 20:53:26Z'de merge edildi; 84 saniye sonra `pip in / for openai` ve
`pip in / for plotly` işleri koştu, ikisi de `success`. #35 kapatılmadı, supersede
edilmedi — **aynı numarayla yeniden yazıldı**. #33 de öyle (plotly 7.0.0 →
7.1.0). Açık PR sayısı hiç 6'ya çıkmadı.

Sınanmamış bir hipotez kuruldu ve aynı olayda çürüdü: "09-12'de yalnız hedef
sürüm değişti → supersede; 09-24'te başlangıç sürümü de değişti (main'in pini
1.58.1 → 3.13.0) → yerinde yazma." **#33 buna doğrudan karşı örnek:** #26 ile
aynı biçimdeydi — başlangıç 5.24.1 sabit, yalnız hedef 7.0.0 → 7.1.0 — ama
yerinde yazıldı. Yani başlangıç sürümünün değişmesi belirleyici değişken değil, ya
da tek değişken değil. Açık adaylar, hiçbiri sınanmadı: 09-12'deki yenileme bir
config push'unun tam taramasının hemen ardından geldi, 09-24'teki config'siz bir
push'tan; ya da Dependabot'un davranışı iki tarih arasında değişti.

**Pratik sonuç: dal adı bir PR'ın hedefinin kanıtı değil.** Yerinde yazmada dal
adı eskisi gibi kalıyor — #35 `openai-3.10.0` dalında 3.16.2 taşıyor, #33
`plotly-7.0.0` dalında 7.1.0. Hedefi PR başlığından ya da dosya farkından oku.

---

## Satır sonu normalizasyonu depoda değil, her klonun kendi ayarında

**Where:** deponun kökü — `.gitattributes` **yok**

Faz 6D-3a sırasında yol üstünde görüldü, kapsam kuralı gereği kaydedildi ve
düzeltilmedi.

**Ölçüm — 2026-09-05, `git cat-file -p HEAD:<dosya>` ile blob, ayrıca disk:**

| dosya | HEAD blob | çalışma kopyası (bu makine) |
|---|---|---|
| `requirements.txt` | LF=30 | CRLF=30 |
| `requirements-dev.txt` | LF=17 | **LF=53** |
| `requirements-webhook.txt` | LF=29 | CRLF=29 |
| `docs/KNOWN-DEBT.md` | LF=1197 | **CRLF=1197 + LF=76** |
| `pyproject.toml`, `CONTRIBUTING.md`, `tests.yml` | LF | CRLF |

**Deponun içeriği bugün temiz: her blob LF.** Sorun kaydedilmiş içerikte değil,
onu üreten mekanizmanın nerede durduğunda. Karışıklık yalnız çalışma
kopyasında, ve `core.autocrlf=true` onu diff'te tamamen maskeledi — 6D-3a'nın
`requirements-dev.txt` değişikliği **36 ekleme, 0 silme** olarak göründü, oysa
dosya diskte tamamen LF'e dönmüştü.

**Borç maskenin kendisi.** `core.autocrlf` **makine ayarıdır, depo ayarı
değil**; depoda `.gitattributes` olmadığı için normalizasyonun yapılıp
yapılmayacağına her klon kendi başına karar veriyor. `autocrlf=false` ile
klonlayan biri (git'in Linux/macOS varsayılanı) CRLF yazan bir editörle tek
satır değiştirdiğinde **tam dosya farkı** üretir; inceleme o PR'da imkânsız
hale gelir ve `git blame` tarihi kopar. Bu makinede görünmüyor olması, olmadığı
anlamına gelmiyor — tam tersi, görünmemesi tanımın kendisi.

Aynı PR'da düzeltilmedi: `.gitattributes` eklemek deponun tamamına dokunan bir
normalizasyon commit'i demek, ve 6D-3a tek satırlık bir pin fazı.

| Borç | İşaret |
|---|---|
| ~~`.gitattributes` yok; satır sonu normalizasyonu her klonun `core.autocrlf` ayarına bırakılmış, yani depo kendi biçim sözleşmesini taşımıyor~~ — **Kapandı (Faz 7a, `3b67807` ve `801a7a5`, 2026-12-25).** `* text=auto` ve `*.bat text eol=crlf`. Depodaki 172 metin dosyasının hepsi zaten LF'ti, hiçbirinin içeriği değişmedi. `git archive` GitHub'ın sunucusu gibi çalıştırıldı: yalnız iki `.bat` CRLF çıkıyor, öncesinde LF'ti | ~~**Faz 7**, tetikleyici: **depoda `.gitattributes` yok VE bir PR'da tek satırlık bir değişiklik tam-dosya farkı üretiyor** — hangisi önce gelirse. Faz 7'nin temiz makine denemesi ("indir, 5 dakikada çalıştır") bunu yüzeye çıkaracak doğal yer~~ |

---

## Bot PR'larında risk analizi bilerek koşmuyor

**Where:** [`.github/workflows/pr-risk-analysis.yml`](../.github/workflows/pr-risk-analysis.yml)

Faz 6D-3c'nin keşfinde yol üstünde bulundu ve **ayrı, tek satırlık bir PR
olarak** düzeltildi — 6D-3c'nin kendisinden önce, çünkü kusur 6D-3c olmadan da
var: `dependabot.yml`'nin `github-actions` ekosistemi 2026-09-03'ten beri açık
ve ilk aksiyon bump'ında aynı şey olurdu.

**İki gerekçe, biri belgeden biri ölçümden.**

- **İş kırılırdı.** GitHub Docs, *Troubleshooting Dependabot on GitHub Actions*:
  bot tetiklediğinde workflow'lar *"receive a read-only `GITHUB_TOKEN` and do
  not have access to any secrets"*. Dosyadaki `permissions: pull-requests:
  write` bunu değiştirmiyor, yani "Post report as PR comment" adımı 403 alırdı.
- **İş zaten hiçbir şey söylemezdi.** Dependabot yalnız manifest dosyalarına
  dokunuyor; `module-map.json`'un `exclude` listesi `**/*.txt` ve `**/*.toml`
  taşıyor, dolayısıyla `select_analyzable_files()`
  (`ci_analyzer.py:335-357`) boş liste döndürür ve rapor `NOT ASSESSED —
  changed files did not map to any known module` olur.

**Adım değil job atlanıyor.** Yalnız yorum adımını atlamak analizi koşturmaya
devam ederdi; bu workflow'da `cache: pip` **yok** (`tests.yml`'de var), yani her
bot PR'ında 112 paketlik tam bir çözümleme okunmayacak bir rapor için ödenirdi.
Ölçülen kayıp sıfır.

**GÖZLENMEDİ — çıkarımla düzeltildi.** 403'ün alındığı görülmedi, çünkü bu
depoda hiç Dependabot PR'ı olmadı. Actions API'sinde `dependabot[bot]` aktörlü
tek çalışma 2026-09-03'teki `github_actions in /.` taraması
(`event: dynamic`, success); `pull_request` olayıyla tetiklenmiş bir bot
çalışması yok ve son 50 çalışmanın hiçbiri başarısız değil. `pulls?state=all`
de tek bir bot PR'ı göstermiyor. Negatif kontrol bu yüzden beklemede: ilk
Dependabot PR'ında job'ın atlandığı Actions'ta görülecek.

| Borç | İşaret |
|---|---|
| Bot PR'larında bu iş akışı hiç koşmuyor; bugün kaybı sıfır ama bu, raporun bugün boş olmasına bağlı | Tetikleyici: **`module-map.json`'un `exclude` listesinden `**/*.txt` çıkarıldığında** — o an bot PR'ının analiz edilecek içeriği olur ve `if` gerekçesinin yarısını kaybeder |
| `if` koşulu belgeden okunan bir davranışa dayanıyor, gözlenen bir 403'e değil | Tetikleyici: **ilk Dependabot PR'ı** — job'ın atlandığı görüldüğünde bu satır ölçüme dönüşür. Ayrıca depo ayarı bot workflow'larına yükseltilmiş izin verirse koşul kalkabilir. **Ateşlendi 2026-09-08 (6E taramasında işaretlendi, 2026-11-10).** İlk Dependabot PR'ı #24 2026-09-08T19:21:47Z'de açıldı ve head'inde (`841e47f`) "Analyze PR Risk" `conclusion: skipped` (GET `commits/<sha>/check-runs`, 2026-11-10). Bunun sonraki PR'larda da sürdüğü "Sonuçlar — tahminler merge'den önce…" bölümünde kayıtlı (#39–#41, 2026-10-05). Satırın yalnız yarısı ölçüme döndü: atlamanın çalıştığı gözlendi, 403'ün kendisi gözlenmedi ve tasarım gereği gözlenemez — job hiç koşmuyor. Satır açık kalıyor; kalan tetikleyici ikinci cümledeki depo ayarı |

---

## `chromadb` 1.x Dependabot'ta ertelendi — düzeltmesi olmayan bir CRITICAL yüzünden

**Where:** [`.github/dependabot.yml`](../.github/dependabot.yml),
bekçi: [`tests/test_dependabot_config.py`](../tests/test_dependabot_config.py)

Faz 6D-3c pip ekosistemini açtı ama iki paketi `ignore` ile 6D-4'e erteledi.
**Faz 6D-4a `streamlit` yarısını kapattı; `chromadb` duruyor.** Gerekçe
ölçüldü: `chromadb` 0.5.23 → 1.5.9 `fastapi`yi runtime'dan `dev` extra'sına
taşıyor ve `tests.yml` `requirements-webhook.txt`'i kurmuyor, yani mekanik bir
bump CI'da hiçbir botun çözemeyeceği bir nedenle kırmızı olur — ölçüldü, ve
görünüşü "8 test kırmızı" değil: `tests/test_api_auth.py` import edilemediği
için `pytest` **bütün koşuyu** bir collection error'la durduruyor.

**Ad bazlı, semver seviyesi bazlı değil.** `streamlit`'in sıçraması semver'e
göre **minor**; `update-types: [version-update:semver-major]` filtresi onu
yakalamazdı. `chromadb`'nin sıradaki adımı da minor, yani gerekçe duruyor.

**KABUL EDİLEN BEDEL, ÖLÇÜLDÜ.** `ignore` yalnız sürüm güncellemelerini değil
güvenlik güncellemelerini de kesiyor — GitHub Docs, *Controlling which
dependencies are updated by Dependabot*: *"You can configure Dependabot to
ignore those dependencies when it opens pull requests for version updates and
security updates."* `applies-to: security-updates` grubu bunu telafi etmez:
grup yalnız PR'ların nasıl paketlendiğini belirler, `ignore` güncellemenin
kendisini engeller.

**BEDEL TEORİK DEĞİLDİ — 6D-4a'da ölçüldü.** `ignore: streamlit` durduğu sürece
`streamlit 1.41.1`'in **iki gerçek advisory'sini** susturuyordu:
CVE-2026-33682 (Windows'ta kimliksiz SSRF / NTLM sızıntısı, MODERATE, düzeltme
1.54.0) ve CVE-2026-10804 (`st.cache_data` hash çakışması, LOW, düzeltme
1.53.1). Yani bu madde "olabilir" değil "oluyordu" diyordu.

**VE ÖNCEKİ RİSK DEĞERLENDİRMESİ YANLIŞTI, DÜZELTİLİYOR.** Bu madde daha önce
şöyle diyordu: *"`pillow`'un 18 CVE'si bu maddeden etkilenmiyor … Risk
`streamlit`'in ya da `chromadb`'nin kendi olası bir CVE'si."* Mekanizma kısmı
doğruydu — `pillow` hiçbir manifest'te beyan edilmiyor, lock dosyası yok, yani
`pillow` için zaten güvenlik PR'ı üretilemezdi. **Ama risk okuması yanlıştı.**
`streamlit 1.41.1`'in `pillow<12` tavanı, `pillow`'u 11.3.0'da tutan **tek**
kısıttı; `ignore: streamlit` o tavanı dondurduğu için 18 CVE'yi de dolaylı
olarak donduruyordu. 1.63.0 tavanı `pillow<13` yapıyor ve çözüm `pillow 12.3.0`
veriyor: **18 CVE'nin hepsi kapandı.** "Dependabot PR açamaz" ile "risk
etkilenmiyor" iki ayrı iddiaydı; ikincisi ölçülmemişti ve yanlıştı.

Ölçümün tamamı (OSV, 2026-09-09, çözülmüş kümenin tamamı taranarak): bugünkü
kümede 118 paketten 4'ü açıklı, **45 advisory kaydı**. `streamlit` bump'ı
bunların **40'ını** kapatıyor — 36 kayıt `pillow` (= 18 ayrı CVE, GHSA ve PYSEC
ad uzaylarında aynı zafiyetler) ve 4 kayıt `streamlit`. Kalan 5: `chromadb` ×3,
`pytest` ×2.

**Tetikleyici bir yorum değil, bir test — ve ateşlendi.** `.yml` yorumu kendini
hatırlatmıyor; `tests/test_dependabot_config.py` pin oynadığı an kırmızıya
dönüyor ve hata mesajı ne yapılacağını yazıyor. 6D-4a'da tam olarak bu oldu:
`streamlit==1.63.0` yazıldığı an `:121` kırmızı verdi, mesaj `streamlit` adını
ve *"dependabot.yml'deki girdisini de SILIN"* talimatını içeriyordu. Kırmızı
**önce gözlendi**, girdi ve tablo satırı **sonra** silindi. Testin beyan edilmiş
kör noktası da orada: tutulan şey tutarlılık, varlık değil — bir ad `ignore`
listesinden silinirse bekçi görmez (M3 mutasyonu, hayatta kalması beklenen).

### 6D-4b: `chromadb` 0.6.3'te durdu, `ignore` daraltıldı

**Pin 1.5.9'a değil 0.6.3'e taşındı** ve `ignore` girdisi silinmek yerine
`versions: [">=1.0.0"]` ile daraltıldı. Gerekçe tek kalem ve ölçüldü:
**CVE-2026-45829** (GHSA-f4j7-r4q5-qw2c), CRITICAL, exploit kanıtı mevcut —
kimlik doğrulama **öncesi** kod enjeksiyonu, `>=1.0.0`'ı etkiliyor ve
`last_affected` değeri en son yayınlanan sürüm olan 1.5.9, yani gidilecek bir
yer yok.

**`>=1.0.0` sınırı gerçek, tarama artefaktı değil — ölçüldü,** çünkü "eski
sürümler taranmamıştır" bariz alternatifti. Saldırının ihtiyaç duyduğu makine
yapılandırmadan embedding function kuran kayıt: `build_from_config` 1.5.9'da
**42 dosya / 36 EF sınıfında**, 0.5.23'te **0 dosyada**; `known_embedding_functions`
bir koleksiyon yapılandırması JSON'dan çözülürken okunuyor
(`api/collection_configuration.py:93,316,630`, `api/types.py:2917,2967`).
`/api/v2` yolları 0.5.23'te de var (22 v1 + 23 v2), yani sınırı açıklayan şey
API sürümü değil bu kayıt.

**Sunucu iki hatta da kaldırılabiliyor.** `chroma run` 0.5.23'te de (Python/
FastAPI) 1.5.9'da da (fastapi hiç gerektirmeyen bir Rust CLI) var — ilk okumam
"1.x'te fastapi dev extra'sına gittiği için sunucu kalkamaz" demeye
meyilliydi ve **yanlıştı**. Fark "sunucu açılabilir mi" değil, "açılan sunucu
kimliksiz RCE taşıyor mu". Bu depo yalnız `PersistentClient` kuruyor
(`sys.modules`'te server/web modülü yok, ölçüldü), ama paket sunucuyu kuran
herkese sevk ediyor ve bu depo public.

**Kazanılan:** `tokenizers<=0.20.3` tavanı kalktı (0.23.2). **Değişmeyen:**
`fastapi` runtime'da kaldı, yani `tests.yml` bu fazda değişmedi ve
`requirements-webhook.txt` no-op kalmaya devam ediyor. Yapısal yarı — fastapi'nin
`dev` extra'sına geçmesi, `tests.yml`'in webhook dosyasını kurması, −8 paket —
**6D-5**.

**Tetikleyici ikinci kez ateşlendi.** `tests/test_dependabot_config.py` pin
oynadığı an kırmızı verdi ve `chromadb` adını söyledi; kırmızı **önce
gözlendi**, `EXPECTED_IGNORED_PINS` ve `ignore` girdisi **sonra** güncellendi.
6D-4a'da `streamlit` için aynısı olmuştu. Bekçinin çalıştığı artık iki kez
gözlendi.

| Borç | İşaret |
|---|---|
| ~~`streamlit` donmuş durumda~~ — **6D-4a'da kapandı**: pin 1.63.0, `ignore` girdisi ve bekçi tablosu satırı silindi, 40 advisory kaydı kapandı | — |
| ~~`chromadb` tümüyle donmuş durumda~~ — **6D-4b'de daraltıldı**: pin 0.6.3, `ignore` artık yalnız `>=1.0.0`, yani 0.6.x yama güncellemeleri akmaya devam ediyor | — |
| `chromadb` **1.x hattı** ertelenmiş durumda ve o hattaki bir CVE için PR açılmaz | Tetikleyici: **CVE-2026-45829 için bir düzeltme yayınlandığında.** ~~mekanik biçimi 6D-4d'nin haftalık workflow'u: `pip-audit -r` ile `chromadb>=1.0.0` taranır ve GHSA-f4j7-r4q5-qw2c raporlanmayı bıraktığında **öteki üçü hâlâ raporlanıyorsa** kırmızı verir. İki koşul birlikte, çünkü boş sonuç iyi haber değil bozuk taramadır~~ — **6D-4d-3'te değişti (2026-10-07):** "öteki üçü" şartı asıl olayı sessizce "sonuçsuz"a çevirecekti. Dört advisory'nin dördü de kapalı aralıklı, `last_affected: 1.5.9` (OSV, 2026-10-07; 45829 `introduced 1.0.0`, 45830 ve 45833 `0.4.17`, 45831 `0.5.0`); yeni bir 1.x sürümünde dördü birden görünmeyebilir. Yerine pozitif kontrol: [`chromadb-1x-watch.yml`](../.github/workflows/chromadb-1x-watch.yml) her Çarşamba iki tarama yapar, kontrol (`chromadb==` sabit bir sürüm; tek yeri izleyici betiği) ve hedef (`chromadb>=1.0.0`). **Kırmızı "iş var"** = kontrol 45829'u raporluyor, hedef raporlamıyor → bu girdi silinir, ~~6D-5 başlar~~ **6D-5 (v1.1)** başlar. Bozuk tarama kendi başlığıyla kırmızı ("izleyici bozuk"). Ayrıntı: "Faz 6D-4d-3 eki". **6D-5 v1.1'e taşındı (kullanıcı kararı, 2026-10-10):** v1.0 chromadb 0.6.3 ile çıkar; izleyici 1.x için uyarmaya devam eder, kırmızı "iş var" 6D-5'i v1.1 kapsamında başlatır. **`tokenizers` pini de bu geçişe bağlı (Faz 7a, 2026-12-24):** 1.x'e geçerken `requirements.txt`'teki `tokenizers==0.23.3`, `dependabot.yml`'deki `tokenizers` girdisi ve `tests/test_dependency_pins.py`'deki iki testi birlikte kalkar. **Python 3.12 ve sonrası da bu geçişle, v1.1'de (kullanıcı kararı 1a, 2026-12-24):** chromadb 0.6.3 `chroma-hnswlib==0.7.6` istiyor ve onun hazır paketi Windows'ta en çok 3.11, Linux ve macOS'ta 3.12 için var; `requires-python` bu yüzden `>=3.11,<3.12` |
| **CVE-2026-45830** (GHSA-2wm9-hf6c-p5cr), HIGH — tenant yetkilendirme doğrulaması yok; kimlikli her kullanıcı her tenant'ın koleksiyonunu okuyup yazabiliyor. 0.5.23, 0.6.3 ve 1.5.9'un **üçünde de açık**, düzeltme yayınlanmamış. Bu depoda erişilemez: sunucu hiç ayağa kalkmıyor, yalnız `PersistentClient` var | Tetikleyici: **advisory'de bir `fixed` sürümü belirdiğinde** — `last_affected` bugün 1.5.9 |
| **CVE-2026-45833** (GHSA-36p7-vc44-83pf), CRITICAL — kimlikli kod enjeksiyonu, `trust_remote_code` taşıyan bir koleksiyon güncellemesiyle, UPDATE_COLLECTION izni gerekiyor. Üç sürümde de açık, düzeltme yok. 45829'dan farkı kimlik gerektirmesi. Bu depoda erişilemez (2026-10-11'de eklendi): istek koleksiyon güncellemesini alan bir chromadb sunucusuna gelmeli, ve bu depo sunucu çalıştırmıyor — chromadb'ye tek bağlantı `adapters/vector_store.py:274`'teki `chromadb.PersistentClient`; `Dockerfile` ve `docker-compose.yml` yalnız dashboard'u ve `defect_risk_analyzer.api`'yi başlatıyor; `sys.modules`'te server/web modülü yok (6D-4b'de ölçüldü, yukarıdaki bölüm) | Tetikleyici: **advisory'de bir `fixed` sürümü belirdiğinde** |
| **CVE-2026-45831** (GHSA-xph7-9rjv-w5fr), HIGH — `SimpleRBACAuthorizationProvider` izni doğruluyor ama hangi tenant/db/koleksiyona ait olduğunu kontrol etmiyor. `>=0.5.0`, düzeltme yok. Bu depo hiçbir auth provider yapılandırmıyor | Tetikleyici: **advisory'de bir `fixed` sürümü belirdiğinde** |
| ~~v1.0 chromadb 0.6.3 ile çıkıyor (6D-5 v1.1'e taşındı, kullanıcı kararı 2026-10-10); yukarıdaki üç düzeltmesiz açık bu sürümde kalıyor. Sürüm notları üçünü de açıkça yazmalı, her birinin bu depoda neden erişilemez olduğuyla birlikte (gerekçeler yukarıdaki üç satırda)~~ — **Kapandı (Faz 7b-3, `2285a19`, 2026-12-26):** `CHANGELOG.md` ve sürüm notu yazıldı, o gün düzeltme hâlâ yoktu | ~~**Faz 7**, tetikleyici: **v1.0'ın `CHANGELOG.md`'si ve GitHub Release notu yazıldığında** (ROADMAP, Faz 7)~~ |
| ~~`open-pull-requests-limit: 5`, gruplanmış bir PR'ın limite karşı nasıl sayıldığı **belgede yazmıyor** (options reference ve gruplama sayfası arandı); iki okuma iki farklı sonuç veriyor~~ — **Cevaplandı (6D-3c'nin kapanış ölçümü); satır 6D-4d-2'de kapatıldı (2026-10-07).** Grup PR'ı limite karşı **tek PR** sayılıyor: ilk turda beş yuvanın biri grup #24, öteki dördü ayrı PR'lar (aşağıda, "Faz 6D-4c eki"nin yuva tablosu, tur 1). Cevap o gün ölçülmüştü ama bu satır çizilmemişti | ~~Tetikleyici: **6D-3c'nin kapanış ölçümü** — ilk taramadan sonra açılan PR kümesi grup + major'ları içeriyorsa okuma doğrudur; grup tek başına limiti doldurup major'ların hiçbiri açılmıyorsa limit yükseltilir~~ |

---

## Lint bakiyesi bekçisi yalnız iki kuralı sayıyor — üçüncüsü sessizce girebilir

**Where:** [`tests/test_known_debt_tally.py`](../tests/test_known_debt_tally.py),
tuttuğu cümle bu belgede (yukarıda, "Bugünkü bakiye ayrı bir sayıdır")

Kör nokta testin kendi docstring'inde beyan edilmişti ("yalnız toplamlar").
**Ruff 0.8.4 → 0.16.6 bump'ı onu ilk kez gerçek bir sayı değişimiyle
karşılaştırdı, ve ölçüm beyanı doğruladı.**

`ruff check . --config "lint.per-file-ignores={}" --statistics` ile üç durum:

| durum | B904 | E501 | I001 | gerçek izole toplam | bekçi |
|---|---|---|---|---|---|
| ruff 0.8.4 (bump öncesi) | 15 | 9 | — | 24 | yeşil |
| ruff 0.16.6, I001 düzeltilmemiş | 15 | 9 | **1** | **25** | **yeşil** |
| ruff 0.16.6, I001 düzeltilmiş (bu PR) | 15 | 9 | 0 | 24 | yeşil |

**Ortadaki satır borcun kendisi.** Bump düzeltmesiz merge edilseydi belgedeki
cümle "24 açık" derken gerçek izole bakiye 25 olurdu ve **bekçi yine yeşil
kalırdı** — çünkü yalnız `measured.get("E501")` ve `measured.get("B904")`
karşılaştırılıyor, üçüncü bir kural görülmüyor.

Bu PR'da cümle **değiştirilmedi ve değiştirilmemeliydi**: düzeltme bakiyeyi tam
olarak yazılı olduğu yere geri getiriyor. Cümle doğru — ama bunu bekçi değil,
düzeltme sağladı.

| Borç | İşaret |
|---|---|
| Bakiye bekçisi yeni bir kural sınıfını görmüyor; belge eksik kalabilir ve kırmızı vermez | Tetikleyici: **`ruff check . --config "lint.per-file-ignores={}" --statistics` çıktısında E501 ve B904 dışında bir satır belirdiğinde** — o an ya cümle o kuralı da saymalı ya da bekçi ölçülen tüm kuralları karşılaştırmalı |

---

## `pip install -r requirements-dev.txt` UTF-8 olmayan yerelde düşüyor

> **Kapandı (Faz 7a, `32dbcc3`, 2026-12-24).** Yeniden ölçüldü (pip 24.0,
> cp1254): `requirements-dev.txt` artık okunuyordu, düşen dosya
> `requirements-webhook.txt`'ti. Dört dosya da ASCII'ye çevrildi; aşağıdaki
> tetikleyici 0 dönüyor ve `tests/test_install_commands.py` tutuyor.

**Where:** [`requirements-dev.txt`](../requirements-dev.txt) — Faz 6D-3a'nın
Türkçe gerekçe yorumu

Faz 6D-3c'nin grup bump'ı araştırılırken yol üstünde bulundu, bu PR'da
**düzeltilmedi**.

**Ölçüm.** Bu makinede (Windows, `locale.getpreferredencoding()` = `cp1254`,
Python 3.11'in getirdiği `pip 24.0`):

    ERROR: Exception:
    UnicodeDecodeError: 'charmap' codec can't decode byte 0x9e in position 1557

Dosya **geçerli UTF-8**; pip onu yerel kod sayfasıyla okuyor. `PYTHONUTF8=1`
ile aynı komut sorunsuz çalışıyor.

**Tam olarak atfedildi.** `git cat-file -p <rev>:requirements-dev.txt` ile
blob'lar cp1254 ile çözülmeye çalışıldı: `6044157^` (6D-3a öncesi) **okunuyor**,
`6044157` ve sonrası **1521. bayttan düşüyor**. Yani kırılmayı 6D-3a'nın kendi
gerekçe yorumu getirdi — doğru şey, kurulumu bozdu. Diğer üç `requirements*.txt`
bugün hâlâ cp1254 ile okunabiliyor (yalnız `—` gibi cp1254'te tanımlı baytlar
taşıyorlar).

**Kim etkileniyor.** `pip 26.2.1` düşmüyor, `pip 24.0` düşüyor. CI etkilenmiyor:
Linux + UTF-8, üstelik `tests.yml` önce `python -m pip install --upgrade pip`
koşuyor. Etkilenen kitle **UTF-8 olmayan yerelli Windows katkıcısı** — ve
`README.md`'nin Development adımları pip yükseltmesi içermiyor, yani yeni bir
venv'de doğrudan bu hataya çarpar.

**Neden Faz 7.** O fazın hedefi "GitHub'dan indir, 5 dakikada çalıştır" ve bu
hata tam o yolun ilk adımında.

| Borç | İşaret |
|---|---|
| ~~`requirements-dev.txt` UTF-8 olmayan yerelde eski pip ile okunamıyor; README'nin kurulum adımı o makinelerde çalışmıyor~~ — **Kapandı (Faz 7a, `32dbcc3`, 2026-12-24);** bölümün başındaki not | ~~**Faz 7**, mekanik tetikleyici: `python -c "import glob,sys; sys.exit(any(any(c>127 for c in open(f,'rb').read()) for f in glob.glob('requirements*.txt')))"` **sıfırdan farklı dönerse** borç duruyor demektir. Çözüm seçenekleri: yorumları ASCII'ye çevirmek, ya da README'ye `python -m pip install --upgrade pip` adımını eklemek~~ |

---

## Sözleşme bloğu elle koşulan bir araca bağlı — koşulmazsa yine bayatlar

**Where:** [`src/defect_risk_analyzer/adapters/vector_store.py`](../src/defect_risk_analyzer/adapters/vector_store.py)
sözleşme bloğu, araç:
[`tests/tools/chroma_contract_probe.py`](../tests/tools/chroma_contract_probe.py)

**KAYNAK OKUMA YETMEDİ, DAVRANIŞSAL ÖLÇÜM GEREKTİ.** Blok dört chromadb
davranışını 0.5.23'ün kaynağından elle kopyalayarak kaydediyordu. Sözleşme 3
"yinelenen id'de `ValueError` atar" diyordu; gerçek istisna `DuplicateIDError`
ve MRO'su `DuplicateIDError <- ChromaError <- Exception` — **`ValueError`
değil**. Cümle yazıldığı günden beri yanlıştı, **iki tur kaynak okumasından sağ
çıktı**, ve ilk davranışsal probe onu **ilk koşuda** yakaladı. Bu, bloğun kendi
yönteminin sınırıdır; blok metni artık bunu söylüyor.

Davranışsal sonucu yoktu — `vector_store.py`'deki her sarmalayıcı
`except Exception` yakalıyor, hiçbir yerde `except ValueError` yok — ama
sonucu olmaması şans, ölçüm değildi.

**6D-4b ARACI EKLEDİ, TAKIMA TEST OLARAK EKLEMEDİ.** `tests/tools/` altında,
`test_` öneki yok, `chroma_cleanup.py`'nin komşusu. Takıma eklemek gerçek
istemci koşmayı zorunlu kılardı; bu depoda hiç ağ testi yok ve chroma'nın
varsayılan embedding function'ı runner'a bir ONNX modeli indirirdi — yeni bir
CI bağımlılık sınıfı, ve 6D-4'ün kararı değil. Araç bunu sayaçlı bir yapay
embedding function ile aşıyor: **ağ yok, 3.5 saniye, herhangi bir makinede
koşar.** Çıktısı bloğa doğrudan yapıştırılabilir ve 100 kolon sınırına kendisi
sarıyor (`vector_store.py` `E501` karantinasında **değil**, sarmasız çıktı 150+
kolona çıkıyordu ve yapıştırma `ruff check .`'i kırmızıya çevirirdi — ölçüldü).

**KALAN BORÇ, BEYAN EDİLMİŞ.** Araç elle koşuluyor. Pin oynatıldığında kimse
koşmazsa blok yine bayatlar, ve bu sefer `LAST PROBED: chromadb==0.6.3` satırı
da yanlış olur. Bloğun bayatlamasını yakalayan mekanik bir bekçi **yok** —
`tests/test_dependabot_config.py` yalnız `ignore`-pin tutarlılığını tutuyor,
blok metnini görmüyor.

| Borç | İşaret |
|---|---|
| Sözleşme bloğunun tazeliği elle koşulan bir araca bağlı; bloğun `LAST PROBED` sürümü `requirements.txt`'teki pinden ayrılabilir ve hiçbir şey kırmızıya dönmez | Tetikleyici: **chromadb pini her oynadığında** aracı koş ve bloğu güncelle. Mekanikleştirmenin ucuz biçimi önerildi: bloğun `LAST PROBED: chromadb==X` literalini `requirements.txt`'in pini ile karşılaştıran, ağsız, `test_dependabot_config.py` deyimindeki bir bekçi — 6D-4b'nin kapsamı dışında bırakıldı, kararı kullanıcının |
| Araç bir kez koşuldu (0.6.3 ve 0.5.23, bulgular birebir aynı); üçüncü bir sürümde ne olacağı ölçülmedi | Tetikleyici: **1.x'e geçiş** — ~~6D-5~~ 6D-5 (v1.1), aracı orada koşmak zorunlu |

---

## Mevcut bir venv'e yükseltme CVE düzeltmesini getirmiyor — README'nin adımı yetersiz

> **Kapandı (Faz 7a, `32dbcc3`, 2026-12-24).** README'nin komutları kısıt
> dosyasıyla kuruyor, dosya da dolaylı paketleri tam sürüme sabitliyor. Ölçüldü:
> `pillow` 12.3.0 kurulu bir ortamda kısıtsız komut `pillow`'a dokunmuyor,
> kısıtlı komut 13.0.0'a yükseltiyor.

**Where:** [`README.md`](../README.md) Development bölümü (`pip install -r
requirements-dev.txt`), bekçisi **yok**

Faz 6D-4a `streamlit`'i 1.63.0'a taşıdı ve bunun asıl kazancı `pillow`'un 18
CVE'sinin kapanmasıydı: `streamlit 1.41.1`'in `pillow<12` tavanı, `pillow`'u
11.3.0'da tutan tek kısıttı. **Ama o kazanç yalnız taze çözünürlükte geliyor.**

**Ölçüldü.** İki `pip install --dry-run --report` koşusu, aynı pinler:

| kurulum yolu | `pillow` | 18 CVE |
|---|---|---|
| taze venv, tek `pip install -r requirements-dev.txt` (CI'ın yaptığı) | **12.3.0** | kapandı |
| mevcut venv'e `pip install -r requirements-dev.txt` | **11.3.0** | **açık kaldı** |

Yerinde yükseltme planı yalnız dört pakete dokunuyor — `streamlit`,
`itsdangerous`, `python-multipart`, `websockets` — ve `pillow` planda **hiç
yok**: 11.3.0 zaten `pillow<13`'ü sağlıyor, pip onu yükseltmek için bir sebep
görmüyor. Aynı sınıf ikinci bir örnek de ölçüldü: mevcut bir venv'de `chromadb`
1.x'e yükseltilirse `fastapi` **kaldırılmıyor**, çünkü pip artık gereksiz olan
transitif bağımlılıkları temizlemiyor — o yüzden CI'ın taze çözünürlükte
gördüğü kırmızı geliştirici makinesinde hiç görünmüyor.

**Neden sessiz.** Yerinde yükseltmeden sonra takım yeşil, `ruff` temiz, hiçbir
şey uyarmıyor. Katkıcı düzeltmeyi almadığını gösteren tek işaret yok.

**Neden Faz 7.** O fazın hedefi "GitHub'dan indir, 5 dakikada çalıştır".
Yukarıdaki UTF-8 maddesiyle aynı bölge ve aynı satırlar: `README.md`'nin
Development adımları ne `--upgrade` ne taze venv adımı içeriyor.

**Neden pytest bekçisi yok.** Ölçüm ortamın kendisine bağlı: aynı depo, aynı
pinler, iki farklı venv, iki farklı sonuç. Bir takım testi yalnız kendi
çalıştığı ortamı görebilir, dolayısıyla bu iddiayı tutamaz. Yeri doğrulama
protokolü.

| Borç | İşaret |
|---|---|
| ~~`README.md`'nin Development adımı mevcut bir venv'de transitif bir CVE düzeltmesini getirmiyor; 6D-4a'da `pillow` üzerinde ölçüldü~~ — **Kapandı (Faz 7a, `32dbcc3`, 2026-12-24);** bölümün başındaki not | ~~**Faz 7**, mekanik tetikleyici: `pip install --dry-run --report` **`--ignore-installed` ile** ve **onsuz** koşulur, çözülen sürümler karşılaştırılır; tek pakette bile ayrışıyorsa README'nin adımı yetersizdir. Çözüm seçenekleri: taze venv adımı eklemek, ya da `pip install --upgrade -r requirements-dev.txt` yazmak~~ |

---

## httpx2 TLS'i işletim sistemi güven deposundan doğruluyor — groq hâlâ `certifi`'den

**Where:** `openai 3.13.0` → `httpx2 2.12.0` → `truststore 0.10.4`; karşısında
`groq 1.7.0` → `httpx 0.28.1` → `certifi`

Faz 6D-4c'de openai 1.58.1 → 3.13.0 taşınırken yol üstünde görüldü, kapsam
kuralı gereği kaydedildi ve düzeltilmedi.

**Ölçüm — 2026-09-12, iki kütüphanenin kaynağı okundu. Aynı satır numarası,
farklı varsayılan:**

| | `httpx 0.28.1` `_config.py:40` | `httpx2 2.12.0` `_config.py:40` |
|---|---|---|
| `verify=True` (varsayılan) | `ssl.create_default_context(cafile=certifi.where())` | `truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)` |

Üç ek ölçüm, çünkü "truststore yalnız kurulu duruyor olabilir" makul alternatifti:

- **`httpx2` `certifi`ye hiç referans vermiyor.** `grep -rn certifi httpx2/`
  yalnız docstring ve CLI sertifika yazdırma satırlarına düşüyor; `import
  certifi` yok.
- **Ne `openai` ne `groq` `verify=` geçiyor.** İkisinin de `_base_client.py`'sinde
  `verify=` / `SSLContext` eşleşmesi yok — ikisi de kütüphane varsayılanını alıyor.
- **Kaçış yolu var ve mekanik.** `httpx2/_config.py:33-38`: `trust_env` açıkken
  `SSL_CERT_FILE` ya da `SSL_CERT_DIR` ortam değişkeni varsa dosya tabanlı
  bağlama dönülüyor.

**Sonuç: bu uygulamada artık iki ayrı TLS güven mekanizması yan yana çalışıyor.**
`openai` işletim sistemi güven deposuna, `groq` `certifi` paketine bakıyor.
`certifi` kümeden düşmedi (chromadb ve groq istiyor), yani kaybolan bir şey yok;
ayrışan şey hangi yolun hangi kök sertifika kümesine baktığı.

**Neden önemli.** `openai` bu aracın üretimdeki **tek gerçek dış HTTP yolu** —
chromadb `PersistentClient` kullanıyor ve dışarı çıkmıyor. Kurumsal proxy veya
özel CA olan bir ortamda `certifi`ye eklenmiş bir kök OS deposunda olmayabilir,
ya da tersi. Davranış sessizce değişir ve iki sağlayıcı farklı davranır.

**Neden düzeltilmedi.** Düzeltmek `verify=` ile bir tarafı zorlamak demek, ve
hangi tarafın doğru olduğu ölçülmedi. Bu depo yalnız geliştirici makinesinde ve
CI runner'ında koştu; ikisinde de iki mekanizma aynı sonucu veriyor, yani
ayrışmanın bedeli burada gözlenemez.

**Neden pytest bekçisi yok.** İddia ortamın kök sertifika kümesi hakkında; bir
takım testi yalnız kendi koştuğu makineyi görebilir.

**Ölçüldü (Faz 7b-1, 2026-12-25; Windows, httpx 0.29.0, httpx2 2.18.1).** Yerel
sahte bir HTTPS sunucusu ve sahte bir kök sertifikayla, üç gerçek istemciyle.
İşletim sisteminin deposuna bir şey eklenmedi.

| Ortam | openai | groq | Jira (`requests`) |
|---|---|---|---|
| Ayar yok | ret, Windows'un kendi hata metniyle | ret | ret |
| Sahte kök yalnız `certifi`'nin listesinde | ret | bağlandı | bağlandı |
| `SSL_CERT_FILE` = sahte kök | bağlandı | bağlandı | ret |
| `REQUESTS_CA_BUNDLE` = sahte kök | ret | ret | bağlandı |
| İkisi birlikte | bağlandı | bağlandı | bağlandı |

- Ayar verilmemişken openai işletim sisteminin deposuna, groq ve Jira
  `certifi`'nin listesine bakıyor. Kökü yalnız Windows'a eklenmiş bir şirket
  ağında OpenAI çalışır, Groq ve Jira çalışmaz (çıkarım: gerçek depoya kök
  eklenerek ölçülmedi).
- Verilen dosya varsayılan listenin yerine geçiyor, ona eklenmiyor: yalnız sahte
  kökü içeren dosyayla `pypi.org` da reddedildi. Dosya gereken bütün kökleri
  içermeli.
- macOS'ta httpx2 yine `truststore`, Linux'ta OpenSSL'in sistem yolunu kullanıyor
  (kod okuması, `httpcore2.default_ssl_context`; ölçülmedi).

Karar 3a: belgelendi, kod değişmedi. Kullanıcıya söylenecek cümle ROADMAP'in Faz
7 envanterinde, 17. madde.

| Borç | İşaret |
|---|---|
| ~~`openai` OS güven deposundan, `groq` `certifi`den doğruluyor; kurumsal CA olan ortamda ikisi ayrışabilir~~ — **Kapandı (Faz 7b-1, 2026-12-25; karar 3a):** ölçüldü ve belgelendi, yukarıdaki tablo | ~~**Faz 7**, "temiz makinede çalıştır" denemesi~~ |
| Mekanik tetikleyici | httpx2'nin varsayılan yolunda (2.18.1'den beri `httpcore2.default_ssl_context`) `truststore` adı **geçmez olduğunda** **ve** `certifi` kümeden düştüğünde. İki koşul birlikte: tek başına "truststore gitti", httpx2'nin kümeden düşmesiyle de doğrudur ve tetikleyiciyi yanlışlıkla ateşlenmiş gösterir |

---

## Faz 6D-4c eki — Dependabot yuva kuyruğu, ve ölçümden önce yazılmış üç tahmin

**Where:** `.github/dependabot.yml:171` (`open-pull-requests-limit: 5`)

6D-4c'de `openai` ve `groq` **elle** taşındı, Dependabot PR'ı beklenmedi. Karar
ölçüme dayanıyor.

**Ölçüm — 2026-09-12, GitHub API.** Açık pip PR'ı tam **5**: #25 (anyio), #31
(pytest), #32 (pandas), #33 (plotly), #35 (openai). Limit doygun, `groq` için
PR yok ve olamaz. Ve **#25 tasarım gereği kırmızı** (yukarıdaki `anyio` maddesi),
yani asla merge edilmeyecek bir PR beş yuvanın birini kalıcı işgal ediyor —
**etkin limit 4**.

**Yuva dağıtımı iki kez gözlendi:**

| tur | yuva | açılan PR'lar, sırasıyla |
|---|---|---|
| 1 (09-08 22:21) | 5 | grup (#24) → anyio (#25) → openai (#26) → pytest-cov (#27) → numpy (#28) |
| 2 (09-10 21:49) | 3 | pytest (#31) → pandas (#32) → plotly (#33) |

Sekiz yuva dağıtıldı, **`groq` hiçbirini almadı**. Tur 2'de dört aday bekliyordu
(pytest, pandas, plotly, groq) ve `groq` dördüncü sıraya düştü. Sıralama
`dependabot.yml`'den, dosya sırasından ve alfabeden **türetilemiyor** — üçü de
gözlenen sırayla uyuşmuyor.

**Tetikleyici de öngörülemez.** Şema `weekly / monday`, ama üç PR turu Salı,
Perşembe ve Cumartesi'de geldi; **hiçbiri Pazartesi değil**. Üçü de main'e bir
merge'ün 1-3 dakika ardından geldi. Karşı örnek 09-09: #29 17:15Z'de merge
edildi, üç yuva açıldı ve 25 saat boyunca hiçbir PR gelmedi. **Ve o gün iş
koştu** — #24'ü 17:18:09Z'de o iş kapattı. Yani istisna "tetiklenmedi" değil:
**iş koştu, bir PR kapattı ve üç boş yuvaya rağmen sıfır PR açtı.**

> **Güncelleme (2026-09-24, ölçüldü) — tetikleyici öngörülebilir çıktı, ve
> 09-09 bir istisna değildi.** Dependabot'un koşuları Actions'ta
> `event=dynamic` olarak görünüyor ve public API'den okunuyor
> (`GET /actions/runs`). Koşu adları iki iş türünü ayırıyor: **`pip in /.`**
> (tam tarama, yeni PR açabilen) ve **`pip in / for <paket>`** (tek bir açık
> PR'ı yenileyen). main'e giren altı push'un altısında:
>
> | push (UTC) | `dependabot.yml` | pip işi |
> |---|---|---|
> | 09-08 19:20:25 #23 | **değişti** | 19:20:32 **`pip in /.`** |
> | 09-09 08:45:27 #27 | — | 08:46:50 `for requests, python-dotenv, ruff` |
> | 09-09 08:58:58 #28 | — | 09:00:20 `for requests, python-dotenv, ruff` |
> | 09-09 17:15:32 #29 | — | 17:16:56 `for requests…` (#24'ü kapattı) + 17:16:58 `for openai` |
> | 09-10 18:47:52 #30 | **değişti** | 18:48:00 **`pip in /.`** |
> | 09-12 14:46:35 #34 | **değişti** | 14:46:41 **`pip in /.`** + 14:47:57 `for openai` (#35'i açtı) |
>
> **Tam tarama yalnız `dependabot.yml`'e dokunan push'larda koştu.** 09-09'da
> koşan işler yenileme işleriydi ve yapıları gereği başka paketler için PR
> açmazlar — "iş koştu ama doldurmadı"nın açıklaması bu. Yukarıdaki "merge →
> dolum" kuralı yanlış kurulmuştu; gözlenen kural **config değişikliği → tam
> tarama → dolum**. 6D-4c'nin merge'ü (09-24, config'siz) bunu bir kez daha
> tuttu: 24 saat içinde 0 tam tarama (aşağıda D1′).
>
> **Hedef sürüm seçimi de belgelenmiş bir kurala bağlı: 3 günlük varsayılan
> bekleme.** GitHub Docs, *Dependabot options reference*, `cooldown`: *"Apply a
> default cooldown period of 3 days to version updates, even when `cooldown` is
> not configured … This default cooldown does not apply to security updates."*
> GitHub Changelog 2026-07-14'ten beri github.com'da tüm ekosistemlerde. Önce
> davranıştan ölçülmüştü: yedi tekil PR'da atlanan en yaşlı sürüm 2,97 gün,
> seçilen en genç hedef 3,36 gün; belgelenen 3,00 bu aralığın içinde. Changelog
> pip'i adıyla anmıyor; bu depodaki pip veri noktalarının hepsi 3 günle tutarlı.
> `dependabot.yml`'de `cooldown` yok, varsayılan uygulanıyor.

### Üç tahmin — sonuç görülmeden, 2026-09-12'de yazıldı

- **D1 (yuvayı kim alır).** Bu dal merge edilip #35 kapandığında açılan yuvayı
  **`groq` değil, `python-patch-minor` grup PR'ı** alır. Gerekçe: Tur 1'de grup
  PR'ı sırayı açtı; bugün grupta iki bump bekliyor (numpy 2.4.6 → 2.5.3, ruff
  0.16.6 → 0.16.7); ve `groq` sekiz dağıtımın hiçbirini alamadı.
  **Sayılacak üç sonuç:** grup açılır (doğrulanır) / `groq` açılır (yanlışlanır)
  / **hiçbiri açılmaz** — bu da bir sonuçtur ve 09-09 karşı örneğiyle tutarlı
  olur, o zaman pencere Pazartesi'ye kayar.
- **D2b (#35 nasıl kapanır).** Merge'den sonra Dependabot #35'i kendisi
  kapatacak, `merged=false`, `closed_by=dependabot[bot]`, yorumu **#24 ile aynı
  kalıpta** (*"no longer updatable ... no longer needed"*), merge'den ~1-3 dakika
  sonra. #35 **elle kapatılmıyor** — bilerek, çünkü bu kip (i)'nin ikinci
  ölçümü olacak.
- **D3 (haftalık şema).** 2026-09-14, `dependabot.yml` yerleştiğinden beri ilk
  Pazartesi. Zamanlanmış taramanın PR açıp açmadığı ilk kez gözlenecek.

**Ölçüm pencereleri.** D2b: merge'den sonra ~5 dk (`GET /pulls/35` +
`/issues/35/comments`). D1: merge'den sonra, ilk taramaya kadar
(`git ls-remote --heads origin`). D3: 09-14 gün boyu. D1 ile D3'ü ayırmak için
**09-13 Pazar akşamı bir ara ölçüm** alınır: o an ne varsa D1'in merge-tetikli
cevabıdır, Pazartesi'de değişen her şey D3'ündür.

> **Bayat (2026-10-02).** Bu pencereler aynı gün merge varsayımıyla yazılmıştı.
> 6D-4c 09-12'de değil **09-24**'te merge edildi (#36); 09-13 ara ölçümü hiç
> alınmadı ve 09-14 penceresi merge olmadan geçti. Merge'den önce öncüller
> yeniden ölçüldü, D1 ve D2b yeniden yazıldı — aşağıda.

**Kabul edilen bedel.** numpy 2.4.6 → 2.5.3 ve ruff 0.16.6 → 0.16.7 bu dala
**bilerek alınmadı** ve bu deney için birkaç gün bekletiliyor. Grup PR'ının
konusunu tüketmek D1'i ölçülemez kılardı. Ölçülen sürüklenme ≈1 paket/gün; bu
bilinçli bir gecikmedir, unutulmuş bir kuyruk değil.

> **İki düzeltme (2026-09-24).** (1) **numpy iddiası yanlıştı.** numpy 2.5.x
> `Requires-Python >=3.12`, depo 3.11'de; `pip install --dry-run` 2.5.3'ü
> reddetti. 2.4.6 kurulabilen son sürüm, numpy sürüklenmiyor — PyPI'nin son
> sürümü okunmuştu, çözülebilirlik değil. Dependabot #28'de 2.5.x'i aynı
> sebepten atlamıştı. (2) **"Birkaç gün" yanlıştı.** Yukarıdaki mekanizmaya göre
> tam tarama yalnız config push'unda koşuyor ve pip'in zamanlanmış taraması
> limit doluyken hiç gözlenmedi (aşağıda D3/D4), yani bekleme kendiliğinden
> bitmezdi. Ve tek gerekçesi grup deneyiydi; D1′ bu merge'ün o deneyi
> ölçemeyeceğini gösterdi. **Bekleme hiçbir şey satın almıyordu → `ruff`'ın
> sahibi 6D-4d** (2026-09-24 kararı): 6D-4d zaten `requirements-dev.txt`'e
> dokunuyor (pytest 9.1.1), ruff oraya elle eklenir.

### Sonuçlar — tahminler merge'den önce yazıldı, sonuçlar sonra ölçüldü

**Merge öncesi yeniden ölçüm (2026-09-24).** Açık pip PR'ları 09-12'dekiyle aynı
beşiydi; o günden beri hiçbiri açılmamış, kapanmamış, güncellenmemişti. openai
PyPI'de 3.19.2'ye çıkmıştı. Bu, iki tahminin öncülünü düşürdü:

- **D1 geçersizdi.** Bu PR `groq`'u en son sürüme çıkarıyordu, yani merge sonrası
  `groq` için PR açılması **imkânsızdı** — "groq açılır" dalı 09-12'de de boştu.
  Ve yuvanın açılması #35'in kapanmasına dayanıyordu. Yeniden yazıldı:
  **D1′** — merge sonrası `pip in /.` koşmaz (PR config'e dokunmuyor), grup PR'ı
  açılmaz, açık pip PR sayısı 5'te kalır. Pencere 24 saat.
- **D2b geçersizdi.** Kip (i)'yi öngörmüştü, çünkü 09-12'de merge sonrası main'in
  pini (3.13.0) PyPI'nin sonuncusuydu; artık değildi. Yeniden yazıldı:
  **D2b′** — bir `for openai` işi #35'i supersede eder (kip ii); yeni PR
  `3.13.0 → X`, X = merge anında 3 günlük beklemeyi geçmiş en yeni sürüm
  (merge saatine göre tablolanmıştı; ilk satır X = **3.16.2**). Pencere 30 dk.

| tahmin | yazıldığı an | sonuç | ölçüm |
|---|---|---|---|
| **D1′** | 09-24, merge öncesi | ✅ **doğrulandı** | pencere 09-24 20:53:26Z – 09-25 20:53:26Z: **0** `pip in /.` koşusu, yeni PR numarası yok, pencere sonunda 5 açık pip PR (#25 #31 #32 #33 #35), main'e #36 dışında push yok. Penceredeki 7 koşunun hepsi ilk ~2,5 dakikada |
| **D2b′** | 09-24, merge öncesi | ❌ **yanlışlandı — tahminde olmayan bir sonuç** | merge 20:53:26Z (tablonun 1. satırı). 84 sn sonra `for openai` işi koştu (`success`) ✅; **X = 3.16.2** ✅ (3.17.0 o an 2,76 günlüktü, atlandı). Ama #35 supersede edilmedi, **yerinde yeniden yazıldı** — kip (iv), yukarıda. Sayı 6'ya çıkmadı. Önceden yazılan dört sonuç satırının hiçbiri değil; birine sığdırılmadı |
| **D3** | 09-12 (yönsüz) | ölçüldü | pip'in haftalık taraması **09-14 ve 09-21'de hiç koşmadı**; aynı dosyadaki `github_actions` taraması her Pazartesi ~00:55Z'de koştu. main o günlerde hareketsizdi, yani koşu olsaydı merge-tetikli olamazdı |
| **D4** | 10-02, **09-28 takvimde geçmişken ama hiçbir veriye bakmadan**; iki dal da önceden | ◯ **merge edilmeme dalı: yanlışlanmadı (tutarlı)** — bu dal hipotezi doğrulayamaz, yalnız yanlışlayabilirdi; aşağıdaki paragraf | koşul önce yalnız PR ve git verisinden ölçüldü: #35 09-28T00:55Z anında açıktı, 5/5 dolu, aradaki sürede PR açılıp kapanmadı, main'e push yok. Dal buna göre seçildi, **sonra** Actions okundu: `github_actions` 00:55:15Z'de koştu, **0** `pip in /.` |
| **D5** | 10-02 08:36Z, #37'nin merge'ünden önce (PR gövdesinde) | ✅ **doğrulandı** (önceden yazılan tablonun 1. satırı) | #37 (yalnız docs) 08:55:15Z'de merge edildi. Pencere 08:55:15–09:25:15Z, 120 sn'de bir canlı izlendi: #35'in `title`, `head.sha`, `updated_at`, `state` alanları, olay geçmişi ve `event=dynamic` koşuları. **0** Dependabot koşusu (tek koşu #37'nin kendi `push` Tests'i), #35 değişmedi (`501adf9`), sayı 5. Yoklama son ~23 saniyeyi canlı okuyamadı (arka plan süre sınırı), o aralık zaman damgalarından geriye dönük kapatıldı. Docs'a dokunan bir push yenileme tetiklemedi: tek gözlem, "yenileme manifest değişikliğini izler" okumasıyla tutarlı, mekanizmayı kanıtlamıyor |
| **D6** | 10-02, #35'in merge'ünden önce; D5'ten sonra hiçbir API/PyPI çağrısı yapılmadan | ✅ **her öğede doğrulandı** | Aday kural, aynı verinin üzerine kurulmuş (post-hoc): config'e dokunmayan bir push'tan sonra Dependabot, diff hunk bağlamı (±3 satır) push'un değiştirdiği satırların bağlamıyla örtüşen açık PR'ları yeniler. #35 10:02:25Z'de merge edildi (`requirements.txt:17`, bağlam 14–20), pencere 30 dk canlı izlendi. `pip in /.` yok ✅. Tek Dependabot koşusu `pip in / for plotly`, 10:03:51Z ✅ (#33, satır 13, bağlam 10–16). **#32 pandas yenilenmedi ✅ — ayırıcı öğe**: "aynı dosyaya dokunan her PR yenilenir" kuralı #32'nin yenilenmesini öngörürdü. #31 ve #25 de yenilenmedi ✅. openai koşusu ve yeni PR numarası yok ✅. #33: 7.1.0'dan yeni plotly yoktu, yani **rebase dalı** geçerliydi: bot `head_ref_force_pushed` 10:04:45Z (0857b56→91f9613), `renamed` yok, başlık aynı ✅. Sayı 4 ✅. Aday kural ilk örneklem-dışı testini geçti: bu tek bir test, kanıt değil |
| **D7** | 10-02, #35'in merge'ünden önce; koşul ve dal 10-05'te **Actions okunmadan** sabitlendi | ✅ **doğrulandı — ilk kez yanlışlanabilir dalda**; alt iddia "en fazla 1 yeni PR" ❌ (aşağıda) | Koşul yalnız PR ve git verisinden ölçüldü: 10-05T00:55Z anında 4 açık pip PR (#25 #31 #32 #33); 10-02T10:02:26Z ile 10-05T01:30Z arasında main'e merge yok (HEAD `dc53431`), yani config push'u da yok. Dal (koşu bekleniyor) önce yazıldı, **sonra** Actions okundu: `github_actions in /.` 00:54:22Z, **`pip in /.` 00:54:26Z** (`success`) |

**D3 ve D4'ün gücü sınırlı, ve bu açıkça yazılmalı.** Üç Pazartesi üst üste
(09-14, 09-21, 09-28) zamanlayıcı `github_actions`'ı koşturdu, pip'i atladı.
Görünen tek fark pip limitinin dolu (5/5), `github_actions`'ınkinin boş (0/3)
olması. Ama "dolu limit zamanlanmış taramayı bastırıyor" ile "pip'in zamanlanmış
taraması başka bir sebepten koşmuyor" **aynı sonucu öngörüyor** — D4'ün bu dalı
hipotezi yanlışlayabilirdi, doğrulayamaz. İkisini ayıran ölçüm, açık pip PR
sayısı 5'in altındayken ve arada config push'u yokken bir Pazartesi.

**Sıradaki ayırıcı ölçüm (tahmin, şimdi yazıldı) — bir PR'a değil, bir olaya
bağlı.** Koşul: **açık pip PR sayısı ilk kez 5'in altına düştükten sonra, arada
`dependabot.yml`'e dokunan bir push olmadan gelen ilk Pazartesi.** Hipotez
doğruysa o Pazartesi ~00:55Z'de bir `pip in /.` koşusu görülür; görülmezse
hipotez yanlışlanır. Sayıyı düşürmeye bugün iki aday var: **#35'in merge'ü**
(karar açık) ve **6D-4d'nin pytest merge'ü** (#31 kapanır) — hangisi önce
gelirse. Karıştırıcılar: sayıyı düşüren push'un kendisi config'e dokunursa tam
tarama oradan gelir ve o Pazartesi temiz okunamaz; 6D-4d'nin `pip-audit` işi de
sayıyı değiştirebilir.

> **Sonuç (2026-10-05) — D7: hipotez desteklendi.** Sayıyı ilk düşüren #35'in
> merge'ü oldu (10-02, 5 → 4). Arada config push'u olmadan gelen ilk Pazartesi
> 10-05'te `pip in /.` 00:54:26Z'de koştu. Üç Pazartesi 5/5'te 0 koşu, bir
> Pazartesi 4/5'te 1 koşu: **dolu limit, zamanlanmış taramayı bastırıyor.**
> Tahminin yanlışlanabildiği ilk durumdu ve yanlışlanmadı. Tek gözlem; ama artık
> iki dal da gözlendi.
>
> Taramanın açtığı PR'lar (üçünün de Tests'i `success`, PR Risk Analysis bot
> bekçisiyle `skipped`):
>
> | PR | açıldı | içerik | eski PR |
> |---|---|---|---|
> | #39 | 00:56:17Z | `python-patch-minor` grubu, 4 güncelleme: ruff 0.16.6→0.16.10, streamlit 1.63.0→1.64.0, openai 3.16.2→3.23.0, python-dotenv 1.2.3→1.2.4 | — (yeni) |
> | #40 | 00:56:24Z | pandas 2.2.3→**3.0.6** | #32 (3.0.5), 00:56:27Z'de kapandı: *"Superseded by #40."* |
> | #41 | 00:56:32Z | plotly 5.24.1→7.1.0, **hedef değişmeden** | #33 (7.1.0), 00:56:35Z'de kapandı: *"Superseded by #41."* |
>
> Açık pip PR sayısı 4 → **5** (#25 #31 #39 #40 #41): net +1, tahmindeki gibi.
> **Ama "en fazla 1 yeni PR" alt iddiası numara olarak yanlış**: üç yeni numara
> açıldı. Tahmin, tam taramanın açık PR'ları supersede edebileceğini hesaba
> katmamıştı. Limit yeniden dolu, yani bu mekanizmaya göre bir sonraki Pazartesi
> yine bastırılır.
>
> **Kapanma kipleri, birlikte okununca.** Altı gözlemin hepsine uyan aday
> değişken **turda tam tarama olup olmadığı**. Sürüm değişimi bu değişken
> değil:
>
> | gözlem | turda `pip in /.` var mı | hedef / kaynak değişti mi | kip |
> |---|---|---|---|
> | 09-12 #26→#35 | evet (config push, ardından `for openai`) | hedef evet, kaynak hayır | (ii) supersede |
> | 09-24 #35 | hayır (yalnız `for openai`) | ikisi de evet | (iv) yerinde |
> | 09-24 #33 | hayır (yalnız `for plotly`) | hedef evet | (iv) yerinde |
> | 10-02 #33 | hayır (yalnız `for plotly`) | hiçbiri | rebase |
> | 10-05 #32→#40 | evet (zamanlanmış) | hedef evet | (ii) supersede |
> | 10-05 #33→#41 | evet (zamanlanmış) | **hiçbiri** | (ii) supersede |
>
> En temiz karşıtlık #33'ün son iki satırı: sürüm durumu birebir aynıyken bir
> yenileme işi rebase etti, tam tarama ise supersede etti. Aday post-hoc: aynı
> veriye uydurulmuş, hiçbir zaman önceden tahmin olarak yazılmadı.

**Kontrat testi ilk gerçek girdisini gördü.** Yeniden yazılan #35'in CI'ında
(Tests, 09-24 20:55:43Z → 20:57:02Z, `success`) `tests/test_llm_sdk_contract.py`
**openai 3.16.2**'ye karşı koştu — mutasyon dışında gördüğü ilk gerçek bump.
6D-4c'nin BEYAN'ı geçerli: yeşil, bugüne kadar hiçbir kırılmayı yakalamadı; ama
artık yalnız yazıldığı sürümlere karşı koşmuş bir test değil.

**Ölçüm aracının kendi gürültüsü — bu turun yöntem dersi.** D2b′ penceresi
boyunca bir yoklama betiği 90 saniyede bir #35'in yalnız `state` ve yorum
sayısını okudu. Yerinde yeniden yazma ikisini de değiştirmiyor; betik 30 dakika
"açık, 0 yorum" yazdı ve 20:58Z'de "#35 değişmedi" diye ara rapor verildi —
yanlıştı, #35 20:55:39Z'de değişmişti. `CONTRIBUTING.md:133`'ün kalıbının
üçüncü örneği: ölçüm aracının kendi gürültüsü, ölçümün sonucu sanıldı. Kural:
bir izleyicinin olumsuzu yalnız "okuduğum alanlarda değişiklik yok" demektir; bir
PR için `title`, `head.sha`, `updated_at` ve olay geçmişi (`renamed`,
`head_ref_force_pushed`) izlenir, ara rapor hangi alanların izlendiğini söyler.

| Borç | İşaret |
|---|---|
| ~~pip'in zamanlanmış taramasının dolu limitte koşmaması bir hipotez~~ — **10-05'te tetikleyici ateşlendi, hipotez desteklendi** (D7). Yuva sıralaması hâlâ dışarıdan türetilemiyor; `groq` sekiz dağıtımın hiçbirini alamamıştı | — |
| Limit 5 (#25 kalıcı olarak bir yuvayı tuttuğu için etkin 4) doluyken pip'in zamanlanmış taraması koşmuyor: üç Pazartesi 5/5'te 0 koşu, 10-05'te 4/5'te 1 koşu. O tarama sayıyı yeniden 5'e çıkardı, yani kuyruk kendiliğinden boşalmıyor. **Karar verildi (6D-4d-1'in planı, 2026-10-05): limit 5 kalıyor, `anyio` pini kaldırılıyor.** Pinin tetikleyicisi ateşlendi (aşağıda, 6D-4d-1 eki), yani #25'in kalıcı yuvası kendiliğinden kalkar. Pin kendi PR'ında kaldırılır, 6D-4d-1'den sonra; `dependabot.yml` temizliği (anyio'nun `exclude-patterns`'ı ve yorumu) ayrı ve tek dosyalık bir PR'da, çünkü config push'u tam tarama tetikliyor. Reddedilen seçenekler: limiti yükseltmek (kalıcı kırmızı PR'ı gizler); #25'i elle kapatmak (kip iii belgelenmemiş ve gözlenmemiş); `versions` aralıklı `ignore` (gerekçesi kalmamış bir pini erteler, anyio'nun güvenlik güncellemelerini de susturur). **Doyma kökten çözülmüyor:** #40/#41 6D-6'ya kadar açık, ve tam taramalar boşalan yuvaları dolduruyor. **Sonuç (6D-4d-2'de kaydedildi):** #44'ün merge'ünden sonra #25'i dependabot[bot] 2026-10-06T21:41:39Z'de kapattı, yorumu: *"Looks like anyio is no longer a dependency, so this is no longer needed."* (merge edilmedi). `dependabot.yml` temizliği #45'te (`c0efd4d`, 2026-10-07T08:25:19Z) merge edildi; tam tarama `pip in /.` 08:25:27Z'de koştu ve config hatası olmadan `success` bitti, `github_actions in /.` de koştu, yenileme işi yoktu; yeni grup PR'ı #46 08:27:11Z'de açıldı, açık pip PR sayısı 2 → 3 (#40, #41, #46). #46 11:17:21Z'de merge edildi (`58c2c39`), sayı yeniden 2 | Tetikleyici: **açık `dependabot/pip/` PR sayısı 5'e çıkar ve bir Pazartesi doymuş geçerse** limit kararı yeniden açılır |
| ~~numpy ve ruff bump'ları deney için bekletiliyor~~ — numpy hiç beklemiyordu (`Requires-Python >=3.12`); yalnız `ruff` (0.16.6 → 0.16.8, 09-24 itibarıyla) | **Sahibi 6D-4d** (2026-09-24 kararı). Bekletmenin tek gerekçesi grup deneyiydi ve D1′ ile düştü; bump kendiliğinden de gelmeyecekti. 6D-4d `requirements-dev.txt`'e elle ekler, o anki son sürümü yeniden ölçerek. **10-05:** D7'nin taraması ruff 0.16.10'u grup PR'ı #39'a koydu; #39'un kaderi 6D-4d-1'in planında ele alınır. **Kapandı (2026-10-06):** #39 bütün olarak merge edildi (`ec197ae`); ruff 0.16.10 main'de. Merge'den önce #39'un head'i taze bir venv'de yerelde ölçüldü: `ruff check .` temiz, izole bakiye 24, pytest 592 + 1 |
| ~~Kapanma kipleri (ii) ile (iv)'ü ayıran değişken kanıtlanmadı. Aday (post-hoc): **turda tam tarama olup olmadığı**, altı gözlemin altısına da uyuyor (yukarıdaki tablo). Sürüm değişimi değişken değil; #33 aynı sürüm durumunda bir kez rebase, bir kez supersede gördü~~ — **Sınanmadan kapatıldı (2026-10-06):** deney dizisi D7 ile kapandı (kullanıcı kararı 2026-10-05); tetikleyici 10-06'da ateşlendi ama aday önceden tahmin olarak yazılmamıştı. 10-06 gözlemleri aşağıdaki 6D-4d ekinde | ~~Tetikleyici: **bir sonraki tam tarama ya da yenileme işi** — aday önceden tahmin olarak yazılır ve o işte sınanır. Yanlışlayıcılar: yerinde yeniden yazan bir tam tarama, ya da supersede eden yalın bir yenileme işi~~ |

---

## Transitif sürüklenme — 6D-3b'nin kısıt dosyası ertelendi

**Where:** `requirements.txt`, `requirements-dev.txt`,
[`.github/workflows/tests.yml`](../.github/workflows/tests.yml) (`pip freeze`
adımı), [`.github/workflows/pr-risk-analysis.yml`](../.github/workflows/pr-risk-analysis.yml)

12 doğrudan `==` pinin üstünde 107 transitif paket alt sınırla, üst sınırsız
çözülüyor ve koşudan koşuya sürükleniyor (6D-4d'ye kadar 13 / 106; `anyio`
pini kalktı, paket transitif olarak kümede kaldı). **6D-4d-2'den beri, ölçüm
2026-10-07 (CI, #47): 13 doğrudan, 136 paket, 123 transitif** — aşağıdaki
ikinci örnek. 6D-2 bunu görünür kıldı
(`pip freeze` adımı), ama dondurmadı. Dondurma mekanizması **6D-3b**: bir
kısıt dosyası (`-c constraints.txt`).

**Bu bölüm 6D-4d-1'de yazıldı, faz 2026-09-03'te ertelendiği hâlde.** O günden
beri tasarımı ve ölçülmüş ön koşulları yalnız oturum hafızasında duruyordu;
depodaki tek iz yukarıdaki `anyio` bölümünde, var olmayan bir maddeye atıf
yapan bir cümleydi. Bir fazın bütün tasarımının depo dışında durması sahipsiz
borç sayıldı. Aşağıdaki ölçümler oradan **olduğu gibi** taşındı; yeni bir şey
eklenmedi.

**Neden ertelendi — sıra, evet/hayır değil (2026-09-03).** O gün 13 doğrudan
pinin 12'si gerideydi, çoğu bir major sürüm. Bayat bir tabanın üstüne 106
transitif paketi dondurmak bayatlığı kilitler ve 6D-4'ü tek bir büyük adıma
çevirirdi. **Önce taban güncellenir, sonra dondurulur.**

**Ölçülmüş ön koşullar (6D-3 keşfi, 2026-09-03 ve 09-06; Windows, `pip 26.2.1`):**

- **Mekanizma çalışıyor — kanıtı küme eşitliği değil.** Geçici bir venv'de
  `pip install -c constraints.txt -r requirements.txt`: exit 0, 112 paket.
  Kısıtlar kurulumu zorlamaz, sürümleri sınırlar; `requirements.txt`'in
  kapanışı zaten 112 idi, yani eşitlik beklenen sonuçtu, doğrulama değil.
  Asıl kanıt, kısıtlı kurulumun aynı günün kısıtsız çözümünden ayrıştığı dört
  nokta — kısıtlar sürümleri **geri çekti**: `anyio` 4.15.0 → 4.14.2,
  `uvicorn` 0.52.4 → 0.52.1, `pydantic` 2.13.5 → 2.13.4, `gitpython` 3.1.61 →
  3.1.59.
- **SINIR — bilinçli bir daraltma değil, bir sapma.** Onaylanan plan
  `-r requirements-dev.txt` diyordu; `-r requirements.txt` koşuldu. Dev
  katmanı (pytest, pytest-cov, ruff, coverage ve transitifleri) kısıt altında
  **hiç kurulmadı**. Ölçüm Windows'ta alındı. 6D-3b dev katmanını ölçülmüş
  saymamalı.
- **`--exclude-editable` zorunlu.** Düz `pip freeze > constraints.txt` bu
  depoda düşüyor: `ERROR: Editable requirements are not allowed as
  constraints`, çünkü CI `pip install -e . --no-deps` koşuyor ve freeze bir
  `-e git+https://...#egg=defect_risk_analyzer` satırı üretiyor (113 → 112
  satır).
- **Dosya Linux'ta üretilmeli — CI'da gözlendi.** CI'ın kendi `pip freeze`'i
  (2026-09-06, PR #21): `uvloop==0.22.1` var, `colorama` yok — Windows
  çözümünün tam tersi. Windows'ta üretilen bir dosya CI'a giremez. 6D-4d-1'den
  beri CI `ubuntu-24.04`'e sabit (aşağıdaki ek); dosya o imajda üretilmeli.
- **Dosya `pr-risk-analysis.yml`'e de ulaşmalı.** O iş akışı yalnız
  `requirements.txt` kuruyor ve `cache: pip` taşımıyor; iki iş akışı farklı
  çözünürlük test ediyor. 6D-3a'dan beri `anyio`'da da ayrışıyorlar
  (`tests.yml` pinli 4.14.2, `pr-risk-analysis.yml` o gün `groq` üzerinden
  4.15.1 çözüyordu).

**Mekanizma seçenekleri (malzeme, seçim değil):**

| | yeni bağımlılık | Dependabot |
|---|---|---|
| `pip freeze --exclude-editable` + `-c` | yok | **ölçülmedi** — `constraints.txt` desteklenen manifest listesinde değil |
| pip-tools (`pip-compile`) | pip-tools | **belgelenmiş** |
| `uv pip compile` | uv | iki GitHub Docs sayfası çelişiyor; çözülmedi |

**Ölçülmedi — tahmin edilmez:** Dependabot'un çıplak bir `constraints.txt`'i
okuyup okumadığı; `pip-compile`'ı yeniden koşturup koşturmadığı; `-c`
satırının setuptools'un dinamik okuduğu bir dosyada ne yaptığı.

*Cevap (6D-3b-2b, 2026-10-15) — kod okuması, ölçüm değil; bir gözlem
hariç:* (1) Dependabot'un pip toplayıcısı kökün bir alt dizinindeki `.txt`
dosyalarını da alıyor (dependabot-core `4725d25`, `shared_file_fetcher.rb`,
`req_files_for_dir`): dışlanmasaydı kısıt dosyası okunurdu. Dosya bu yüzden
`dependabot.yml`'de `exclude-paths` ile dışarıda (6D-3b-2a, #58). **Tek
gözlem:** #58'in merge'ünden sonraki ilk `pip in /.` koşusunun kaydında
(denetleyicinin okuması, 2026-10-15) openai için 42 sonuç, starlette ve
posthog için 0 — kısıt dosyasının dolaylı adları okunmadı; koşunun açtığı
#59 yalnız `requirements.txt` ve `requirements-dev.txt`'e dokunuyor. (2)
`pip-compile` kullanılmıyor: dosyayı uv 0.12.19 üretiyor ve bir `.in`
dosyası yok — soru düştü. (3) `-c` hiçbir requirements dosyasında yok,
yalnız iş akışlarının komut satırında; setuptools'un dinamik okuduğu
`requirements.txt`'e girmiyor — soru düştü. Dışlanmış bir dosyaya başvuran
bir requirements dosyasında Dependabot hata ile duruyor (aynı kaynak);
`-c`'nin komut satırında kalmasının nedeni bu.

**Sürüklenmenin somut bir örneği — 6D-4d-1'de ölçüldü.** 2026-09-25'te
`opentelemetry-exporter-otlp-proto-grpc` 1.45.0 yayımlandı ve yeni bir
bağımlılık getirdi: `opentelemetry-exporter-otlp-common==0.66b0`. Zincir:
`chromadb 0.6.3 → opentelemetry-exporter-otlp-proto-grpc>=1.2.0`. Kimse
istemeden çözünürlük 118'den 119'a çıktı — 6D-4c'nin 09-24 ölçümünden bir
gün sonra. CI'da (2026-10-02, ölçüm dalı) ve yerelde birebir aynı 119;
`tests.yml`'in yorumu bu yüzden 6D-4d-1'e kadar yanlış sayıyı söylüyordu.
Bu, kısıt dosyasının gerekçesinin ta kendisi: bir manifest değişmeden küme
değişti.

**İkinci örnek, ve kümeye bilerek eklenen 16 paket — 6D-4d-2'de ölçüldü
(2026-10-07, CI, PR #47, `ubuntu-24.04`).** İki ayrı şey, ikisi de aynı
ölçümde:

- **Sürüklenme.** `kubernetes` 37.0.0 2026-10-07T00:51Z'de yayımlandı ve yeni
  bir bağımlılık getirdi: `aiohttp-retry>=2.9.1` (36.0.3'te yoktu). Zincir:
  `chromadb 0.6.3 → kubernetes>=28.1.0`. pip-audit'siz çözünürlük 119'dan
  120'ye çıktı — aynı gün, hiçbir manifest değişmeden. Ad bazında fark, yerel
  `.venv`'e (119) karşı: yalnız `+aiohttp-retry` (artı bilinen
  `uvloop`/`colorama` platform takası).
- **pip-audit'in getirdiği 16 transitif paket** (`pip-audit==2.10.1`,
  `requirements-dev.txt`, 6D-4d-2): boolean.py, cachecontrol,
  cyclonedx-python-lib, defusedxml, license-expression, msgpack,
  packageurl-python, pip-api, pip-audit, pip-requirements-parser,
  platformdirs, py-serializable, pyparsing, sortedcontainers, tomli, tomli-w.
  Ölçüm: aynı job'da pip-audit'siz bir `--dry-run` çözümüne (120 paket)
  karşı ad farkı; 136 − 16 = 120, yani çıkan ad yok. Sürüm farkı bu ölçümde
  karşılaştırılmadı (2026-10-02'de 0'dı). 2026-10-02'deki ölçümle adları ve
  sayısı aynı. pip-audit ayrıca kendi kurulduğu ortamı da tarıyor, yani bu 16 paket
  denetlenen kümede; hiçbirinde kayıt yok.

Toplam: `pip freeze` 137 satır = 136 `==` satırı + 1 `-e` satırı; 13 doğrudan
pin, 123 transitif. `tests.yml`'in yorumu bu yüzden artık tarihli: sayı bir
ölçümdür, bugün için bir iddia değil.

| Borç | İşaret |
|---|---|
| ~~123 transitif paket (2026-10-07, #47) dondurulmamış; çözünürlük manifest değişmeden değişebiliyor (09-25'te otlp-common, 10-07'de aiohttp-retry). pip-audit'in 16 transitifi de bu kümede~~ — **Kapandı (6D-3b-2b, 2026-10-15):** dolaylı paketler `.github/constraints/ci-linux-py311.txt`'te kısıt altında (121 paket; 6D-3b-2a, #58). İki iş akışı `-c` ile kuruyor ve `tests.yml`'in eşitlik adımı kurulan kümeyi dosyaya iki yönde eşit tutuyor. 123 bu satırın 2026-10-07 ölçümü; 121, 6D-3b-1'in 2026-10-12 ölçümü. Ayrıntı: "Faz 6D-3b eki" | ~~**6D-6 tamamlandıktan sonra, Faz 7'den önce.** Gerekçe: 6D-6 de tabanı oynatıyor (pandas, plotly majorları); kısıt dosyası ondan önce üretilirse dondurulan küme hemen yeniden açılır — "önce taban güncellensin, sonra dondurulsun" ilkesinin aynısı. **Bu tetikleyici 6D-6c'nin merge'üyle ateşlenir:** 6D-6 o PR'la tamamlanıyor ("Faz 6D-6 eki", 6D-6c bölümü). Satır açık kalır; kapatmak 6D-3b'nin işi~~ |

---

## Faz 6D-4d-1 eki — runner sabitlemesi, pytest 9.1.1

**Where:** [`.github/workflows/tests.yml`](../.github/workflows/tests.yml),
[`.github/workflows/pr-risk-analysis.yml`](../.github/workflows/pr-risk-analysis.yml),
[`tests/test_workflow_runners.py`](../tests/test_workflow_runners.py),
`requirements-dev.txt`

**Runner sabitlemesi.** İki iş akışı `ubuntu-latest`'ten `ubuntu-24.04`'e
alındı. GitHub `ubuntu-latest` etiketini 2026-10-19'dan itibaren Ubuntu 26'ya
taşıyor (actions/runner-images#14748); geçiş kademeli olduğu için bir süre
koşular iki imaj arasında düşebilir. Çözülen paket kümesi platforma bağlı
(yukarıdaki 6D-3b bölümü), yani duyurulmamış bir imaj değişikliği freeze
diff'ine gürültü olarak girerdi. Ölçüldü (2026-10-02):
`actions/python-versions` manifest'inde 3.11.15–3.11.17 için 26.04 derlemesi
var — geçiş sert bir kırılma getirmezdi; karar atıf ve gürültü üzerinden
verildi. Sabitleme Python'un yama sürümünü sabitlemiyor: `setup-python`
`3.11` için imajdaki en yeni 3.11.x'i kullanıyor.

**Bekçi: `tests/test_workflow_runners.py`.** "İki iş akışının platformu
ayrışmasın" iddiasını bir yorum söylüyordu ama tutmuyordu. İki test: her
`runs-on:` değeri `ubuntu-24.04` olmalı (`.github/workflows/` altındaki her
dosya, sonradan eklenenler dahil); ve tarama boş dönmemeli — bilinen iki
dosya bulunmalı, her birinde en az bir `runs-on:` yakalanmalı. YAML
ayrıştırıcısı kullanılmıyor: `PyYAML` doğrudan bağımlılık değil.

| Mutasyon | Kırılan iddia | Gözlenen |
|---|---|---|
| (doğal) iki dosya da `ubuntu-latest` — sabitlemeden önce | her `runs-on` sabit değerde | birinci test **kırmızı**, iki dosyayı da adıyla gösterdi |
| M1 `tests.yml` → `ubuntu-latest` | aynı | birinci test **kırmızı** |
| M2 yalnız `pr-risk-analysis.yml` → `ubuntu-26.04` | iki dosya ayrışmaz | birinci test **kırmızı** |
| M3 test deseni `runs_on:` (hiçbir satırı yakalamaz) | tarama boş değil | birinci test **boşuna yeşil**, ikinci test **kırmızı** — ikinci testin varlık sebebi |

**pytest 8.3.4 → 9.1.1, elle.** Dependabot'un #31'i 09-10 tabanlıydı ve o
günden beri hiç güncellenmedi; bump bu PR'da elle yazıldı. Kod değişikliği
gerekmedi. **CVE-2025-71176 kapandı** (pip-audit kimliği PYSEC-2026-1845,
GHSA-6w46-j5rx-g56g; `tmpdir` izinleri; düzeltme 9.0.3). CI'daki pip-audit
ölçümünde (2026-10-02, ölçüm dalı, iki ayrı job) pytest 9.1.1'li ortamda hem
`-s pypi` hem `-s osv` bu kaydı artık raporlamadı; tekil açık sayısı 5'ten
4'e indi. Yukarıdaki "ROADMAP Faz 3'te olup Faz 3'e alınmayanlar"
bölümündeki `pip-audit` maddesi 6D-4d-2'nin işi; burada kapanmadı.

**`anyio` pininin kaldırma tetikleyicisi ateşlendi — bu PR'da değil,
ölçüldü.** `starlette` 1.7.0 (2026-09-23, CI'ın bugün çözdüğü sürüm)
`testclient.py:53`'ü `anyio.from_thread.BlockingPortal`'a çevirdi;
yukarıdaki tetikleyicinin iki koşulu da sağlanıyor. Geçici bir venv'de,
`TestClient` ile, bütün DeprecationWarning'ler kaydedilerek: starlette
1.7.0 + anyio 4.15.1 → **0** uyarı; **kontrol** starlette 1.6.0 + anyio
4.15.1 → **1** uyarı (alias mesajı — prob uyarıyı görebiliyor); starlette
1.7.0 + anyio 4.14.2 → 0. Pin kendi PR'ında kaldırılır, 6D-4d-1'den hemen
sonra ve 6D-4d-2'den önce: pip-audit'in ignore listesi son ortamda
hesaplanır ve anyio'nun sürümü ortamı değiştiriyor.

| Borç | İşaret |
|---|---|
| CI `ubuntu-24.04`'e sabit; Ubuntu 26'ya geçiş bilerek ertelendi | ~~Tetikleyici: **GitHub 24.04 için kullanımdan kaldırma duyurduğunda ya da 6D-3b'nin kısıt dosyası üretilmeden önce — hangisi önce gelirse.**~~ Tetikleyici (kullanıcı kararı 6D-3b-0, 2026-10-12): **GitHub 24.04'ün kullanımdan kaldırılacağını duyurduğunda ya da CI'daki kısıt eşitlik kontrolü bir imaj değişikliğinde kırmızıya döndüğünde.** Gerekçe 6D-3b-1 (taslak PR #56): 26.04'ün kümesi 24.04'ünkiyle ad ve sürümce aynıydı, ve 26.04 daha eski bir Python yaması taşıyordu (3.11.16; 24.04'te 3.11.17). Geçiş kendi PR'ında, freeze diff'i gözlenerek yapılır; `tests/test_workflow_runners.py`'deki `EXPECTED_RUNNER` orada değişir. Aynı PR `tests/test_env_writer.py:335`'in docstring'indeki `ubuntu-latest`'i de günceller (6D-4d-1'den beri bayat; 6D-4d'de kaydedildi, düzeltilmedi) |
| ~~`anyio==4.14.2` pininin gerekçesi starlette 1.7.0 ile kalktı~~ | **Kapandı (6D-4d, 2026-10-06)** — aşağıdaki 6D-4d eki |

---

## Faz 6D-4d eki — `anyio` pini kaldırıldı

**Where:** `requirements-dev.txt`,
[`tests/test_dependency_pins.py`](../tests/test_dependency_pins.py),
[`.github/workflows/tests.yml`](../.github/workflows/tests.yml) (yorum),
[`tests/test_dependabot_config.py`](../tests/test_dependabot_config.py) (mesaj)

**Pin ve literal bekçisi birlikte kalktı.** Yukarıdaki 6D-4d-1 ekinde ölçülen
tetikleyici üzerine `anyio==4.14.2` ve gerekçe bloğu `requirements-dev.txt`'ten
çıktı; `anyio` transitif olarak kümede kalıyor ve serbest çözülüyor.
`test_requirements_dev_still_carries_the_expected_anyio_pin` tutacağı satırı
kaybettiği için silindi. Gerekçe bekçisi
(`test_starlette_testclient_emits_no_anyio_alias_deprecation`) kaldı: aynı
uyarının yokluğunu artık `starlette`'in 1.7.0 altına inmemesi üzerinden
tutuyor; filtresi değişmedi. Bayatlayan sayılar düzeltildi: `tests.yml`'in
yorumu 13 / 106 → 12 / 107, `test_dependabot_config.py`'nin mesajı
Dependabot'un gördüğü `==` pinleri için 14 → 13 (birim: kökteki bütün
`requirements*.txt`, `requirements-desktop.txt`'in `keyring`'i dahil).
`.github/dependabot.yml:68`'deki "14" ve anyio'nun `exclude-patterns`'ı
sıradaki tek dosyalık PR'ın işi. **Yapıldı: #45** (`c0efd4d`, 2026-10-07);
6D-4d-2 `pip-audit`'i eklediği için aynı sayı orada yeniden 13 → 14 oldu.

**Ölçemeyen bekçi geçmez (kullanıcı kararı, 2026-10-06).** Gerekçe bekçisinin
üç dalı skip'ten kırmızıya döndü: alt süreç sıfırdan farklı döner, çıktısı
JSON değildir, `starlette.testclient` import edilemez. Skip'li hâlinde
`starlette` kapanıştan düştüğünde test sessizce atlanır ve CI yeşil kalırdı.
Beklenen tek gerçek durum 6D-5 (yukarıdaki anyio bölümünün borç tablosu): o
PR testi bilerek siler ya da günceller. Pozitif kontrol testi eklenmedi;
filtrenin kör noktası — anyio uyarının metnini "anyio.abc" ve "deprecat"
içermeyecek biçimde değiştirirse test boşuna yeşil geçer — testin modül
docstring'inde beyan edildi. Filtrenin bugünkü mesajı gördüğünü aşağıdaki
M1 bir kez kanıtlıyor.

| Mutasyon | Kırılan iddia | Gözlenen |
|---|---|---|
| M0 (kontrol) taze venv, starlette 1.7.0 + anyio 4.15.1 | — | yeşil |
| M1 depo dışı taze venv, `starlette==1.6.0` + `anyio==4.15.1` (`pip check` temiz) | starlette geri giderse uyarı görünür | **kırmızı**, `:151`: `DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.` |
| M2 aynı venv, `pip uninstall starlette` | hedef yoksa geçmez | **kırmızı**, `:138` (`import_error` assert'i): `starlette.testclient import edilemedi (ModuleNotFoundError: No module named 'starlette').` |
| M3 yerel `.venv`, alt süreç komutu `import sys; sys.exit(3)` | alt süreç hatası geçmez | **kırmızı**, `:116`: `olcum alt sureci 3 ile dondu; uyari olculemedi.` |
| M4a aynı, komut `print('not json')` | JSON olmayan çıktı geçmez | **kırmızı**, `:127`: `olcum alt sureci JSON cikti vermedi; uyari olculemedi.` (stdout `not json`) |
| M4b aynı, komut `pass` (boş stdout) | boş çıktı geçmez | **kırmızı**, `:127`, aynı mesaj, stdout boş |

M1–M4b, commit `d2136f4` üzerinde koştu. M3–M4b test dosyasının kendi kodunu
değiştirdi; her biri dosya kopyasıyla geri alındı ve `cmp` ile `HEAD`'e karşı
doğrulandı. Alt süreç ve JSON dallarının doğal bir kırmızısı yok: alt süreci
bozacak bir ortam değişkeni üst pytest sürecini de bozar.

**Taze kurulum (2026-10-06, Windows, depo dışı venv, CI ile aynı adımlar:
`pip install -r requirements-dev.txt`, `pip install -e . --no-deps`).** Python
3.11.9 (`tests.yml`: `python-version: "3.11"`; CI yama sürümü imajdaki en
yeni 3.11.x). Çözülen `anyio` 4.15.1, `starlette` 1.7.0. Paket sayısı **119**
(`pip freeze --exclude-editable` satırı); mevcut `.venv`'den fark iki satır:
`anyio` 4.14.2 → 4.15.1 ve `posthog` 7.63.0 → 7.64.0 (transitif sürüklenme,
bu değişiklikle ilgisiz). `pytest`: 593 passed, 1 skipped
(`test_env_writer.py:333`), uyarı özeti bölümü yok.

**"Kapanma kipleri" tetikleyicisi 2026-10-06'da ateşlendi — gözlem, sınama
değil.** "Faz 6D-4c eki"nin borç tablosundaki "Kapanma kipleri (ii) ile
(iv)" satırının tetikleyicisi "bir sonraki tam tarama ya da yenileme işi" idi. #39'un merge'ünden (08:17:36Z)
sonra `pip in / for plotly` (08:19:01Z) ve `pip in / for pytest` (08:19:02Z)
yenileme işleri koştu; `pip in /.` yoktu. #41 (08:19:50Z) ve #31 (08:19:57Z)
`head_ref_force_pushed` gördü — rebase, supersede yok. **#40 (pandas) hiç olay
görmedi**, oysa #39 `requirements.txt:26`'yı değiştirdi (bağlam 23–29) ve
pandas :30'da (bağlam 27–33): D6'nın post-hoc bağlam kuralıyla çelişiyor;
kaydedildi, analiz edilmedi. #43'ün merge'ünden (10:15:27Z) sonra `pip in /
for pytest` 10:16:49Z'de koştu; dependabot[bot] #31'e 10:17:35Z'de *"Looks
like pytest is up-to-date now, so this is no longer needed."* yazdı ve
10:17:37Z'de kapattı — kip (i). Aday değişken önceden tahmin olarak
yazılmadığı için bu bir sınama sayılmaz; satır bu yüzden sınanmadan kapatıldı.
Kapatılış biçimi aynı tablodaki pip taraması satırından farklı: orada yalnız
ilk hücre çizilip ikincisi "—" yapılmıştı; burada iki hücrenin de metni
korunarak üstü çizildi, tetikleyici metni silinmesin diye.

Bu ek yeni bir borç açmıyor; kapanışları yukarıdaki anyio bölümünde ve
6D-4d-1 ekinin tablosunda.

---

## Faz 6D-4d-2 eki — pip-audit kapısı

**Where:** [`.github/workflows/tests.yml`](../.github/workflows/tests.yml)
(kurulum adımı ve son iki adım),
[`.github/scripts/pip_audit_gate.py`](../.github/scripts/pip_audit_gate.py),
[`.github/pip-audit-ignore.toml`](../.github/pip-audit-ignore.toml),
[`tests/test_pip_audit_gate.py`](../tests/test_pip_audit_gate.py),
`requirements-dev.txt`

**Tasarım — kullanıcının dört koşulu (2026-10-02) ve kararları (10-07).**
pip-audit CI'da Pytest'ten sonra, ignore'suz koşar ve yalnız JSON yazar; adım
düşmez. Kararı doğrulayıcı verir, iki yönde: listede olmayan bir bulgu
("yeni bulgu") ya da listede olup raporlanmayan bir kimlik ("bayat ignore" —
koşul b'nin mekanik tetikleyicisi). Rapor yoksa, boşsa, JSON değilse,
`dependencies` taşımıyorsa, hiç paket taranmamışsa ya da projenin kendisinden
başka bir paket atlanmışsa da kırmızı: boş ya da kısmi bir tarama iyi haber
değil, bozuk taramadır. Kaynak varsayılan (`pypi`), `--skip-editable` yok;
projenin editable kurulumu pypi'de `skip_reason` ile atlanıyor ve atlanmasına
izin verilen tek paket o. Eşleşme kimlik ∪ alias üzerinden (pip-audit kaydı
PYSEC kimliğiyle verir, liste CVE'yi tutar) ve aynı kaydın tekrarları tek
bulguya katlanır. Dağılım her koşuda bir notice annotation'ı olarak basılıyor:
koşul (d) her koşuda yeniden ölçülür. Her iki denetim adımı `!cancelled()`
taşıyor — Ruff ya da Pytest düşse de denetim koşar, ve denetim Pytest'ten
sonra olduğu için gece yayımlanan bir advisory bir PR'ın test kanıtını
silemez (6D-3c'nin dersi).

**Gerekçe bağlantısı — koşul (a) ve (c).** Ignore listesindeki her kimliğin
yukarıdaki chromadb bölümünde kendi satırı var (`| **CVE-…** (GHSA-…) … |
Tetikleyici: … |`); yeni bir gerekçe bölümü açılmadı. Bekçi
(`test_every_ignored_id_has_its_own_known_debt_row`) her kimlik için tam bir
satır, satırda başka ignore kimliği olmamasını ve bir tetikleyiciyi istiyor;
`test_ignore_ids_and_known_debt_rows_are_found` liste ya da desen boş
dönerse kırmızı. Beyan edilmiş kör nokta, testin docstring'inde: bekçi
listede bulunan kimlikler üzerinde döner, silinen bir satırı göremez — ama
sistem kapalı, çünkü silinen satır kapıyı "yeni bulgu" ile kırmızıya çevirir
(aşağıda M1).

**setuptools — ignore değil, yükseltme (kullanıcı kararı, 2026-10-02).**
CI'daki setuptools setup-python'un yorumlayıcısıyla geliyor, bizim pinimiz
değil, ve derleme onu kullanmıyor (`pip install -e .` izole ortamda kendi
`setuptools>=77`'sini kuruyor). `tests.yml` kurulumda `--upgrade pip
setuptools` koşuyor.

**Ölçüm — PR #47, 2026-10-07 (taslak, merge edilmedi, kapatıldı, dal
silindi).** `58c2c39` üstünde iki ayrı job, bu PR'daki kurulum sırasının
aynısı; tek fark setuptools yükseltmesi. Sonuçlar check-run annotation'ı
olarak, kimliksiz API'den okundu. Geçerlilik kontrolü tuttu: önekli
annotation sayısı beklenenle eşit (16, 12), kayıt indeksleri eksiksiz,
kapasite hatası yok, iki rapor da okunabildi, öneksiz annotation yok. Ortak:
Python 3.11.16, pip 26.2.1, websockets 17.2, streamlit 1.65.0, openai 3.24.0,
pip-audit 2.10.1. Birimler: **kayıt** = JSON'daki ham `vulns[]` girdisi
(tekrarlar dahil), **tekil** = bir paket içinde kimlik ∪ alias bileşeni.

| job | setuptools | pypi kayıt | osv kayıt | tekil |
|---|---|---|---|---|
| yükseltmesiz | 79.0.1 | 5 (chromadb 3, setuptools 2) | 8 (chromadb 6, setuptools 2) | 4 |
| `--upgrade pip setuptools` | 84.0.0 | 3 | 6 | **3** |

**Dağılım — koşul (d):**

| pip-audit kimliği | CVE (öteki alias'lar) | paket | düzeltme | nasıl kapanır |
|---|---|---|---|---|
| PYSEC-2026-3813 | CVE-2026-45830 (GHSA-2wm9-hf6c-p5cr) | chromadb 0.6.3 | yok | advisory'de `fixed` sürümü belirdiğinde — ignore'da |
| PYSEC-2026-3814 | CVE-2026-45833 (GHSA-36p7-vc44-83pf) | chromadb 0.6.3 | yok | aynı — ignore'da |
| PYSEC-2026-3815 | CVE-2026-45831 (GHSA-xph7-9rjv-w5fr) | chromadb 0.6.3 | yok | aynı — ignore'da |
| PYSEC-2026-3447 | CVE-2026-59890 (GHSA-h35f-9h28-mq5c, BIT-setuptools-2026-59890) | setuptools 79.0.1 | 83.0.0 | `tests.yml`'in yükseltmesiyle kapandı — ignore'da değil |
| PYSEC-2026-1845 | CVE-2025-71176 (GHSA-6w46-j5rx-g56g) | pytest 8.3.4 | 9.0.3 | 6D-4d-1'in pytest 9.1.1'iyle kapandı |

**Yerel Windows CI'ın yerine geçmiyor.** Python 3.11.9'un `venv`'i
setuptools 65.5.0 kuruyor; depo dışı taze bir venv'de kapı dört setuptools
CVE'si için (CVE-2022-40897, CVE-2024-6345, CVE-2025-47273, CVE-2026-59890;
11 kayıt / 7 tekil) kırmızı. Yerelde kapıyı koşturmak için önce
`python -m pip install --upgrade setuptools`.

**Mutasyonlar.** Rapor ve ignore mutasyonları depo dışı taze bir venv'de
(`py -3.11`, setuptools 84.0.0'a yükseltilmiş, `requirements-dev.txt`
kurulu) gerçek bir pip-audit raporuyla koştu; kod ve belge mutasyonları aynı
venv'in pytest'iyle. Her biri dosya kopyasıyla geri alındı ve `cmp` ile hem
kopyaya hem `git cat-file --filters` çıktısına karşı doğrulandı.

| Mutasyon | Kırılan iddia | Gözlenen |
|---|---|---|
| (doğal) taze venv, setuptools 65.5.0 (yükseltmesiz) | yükseltme olmadan kapı geçmez | **kırmızı**, "yeni bulgu": dört setuptools CVE'si |
| M0 (kontrol) aynı venv, setuptools 84.0.0 | — | **yeşil**: 138 paket, 3 kayıt, 3 tekil, üçü listede |
| M1 ignore'dan CVE-2026-45830 silindi | listede olmayan bulgu geçmez | kapı **kırmızı**, "yeni bulgu: chromadb==0.6.3 CVE-2026-45830"; bekçi **yeşil** (beyan edilmiş kör nokta) |
| M2 ignore'a CVE-2099-00001 eklendi | bayat ignore geçmez | kapı **kırmızı**, "bayat ignore: CVE-2099-00001"; bekçi de **kırmızı** (gerekçe satırı yok) |
| M3a rapor dosyası yok | çöken pip-audit geçmez | **kırmızı**, "rapor yok: …" |
| M3b rapor 0 bayt | boş rapor geçmez | **kırmızı**, "rapor bos" |
| M3c rapor JSON değil | bozuk rapor geçmez | **kırmızı**, "rapor JSON degil (Expecting value …)" |
| M4 rapor `{}` | `dependencies` yoksa geçmez | **kırmızı**, "raporda `dependencies` listesi yok" |
| M5a `dependencies: []` | hiç paket taranmadıysa geçmez | **kırmızı**, "hic paket taranmamis" |
| M5b yalnız proje atlanmış | aynı | **kırmızı**, "hic paket taranmamis" |
| M11a gerçek rapor, `numpy` `skip_reason` ile | kısmi tarama geçmez | **kırmızı**, "tarama eksik: projeden baska atlanan paket(ler): numpy" |
| M11b kodda yabancı-skip kontrolü kaldırıldı | aynı | `test_a_skipped_package_other_than_the_project_fails` **kırmızı** ("DID NOT RAISE") |
| M6 kodda tekilleştirme kaldırıldı | tekrarlar tek bulgu | `test_duplicate_records_fold_into_one_finding` **kırmızı** (`assert 2 == 1`) |
| M7 kodda alias'lar kimliğe katılmıyor | CVE, PYSEC kaydını alias'tan bulur | **6 test kırmızı**: eşleşme, yeni bulgu, bayat, CVE↔PYSEC, GHSA, tekrar |
| M8 KNOWN-DEBT'te CVE-2026-45833 satırı silindi (ayrıca: yalnız kalın kimliği bozuldu) | her kimliğin satırı var | iki biçimde de bekçi **kırmızı**, "CVE-2026-45833: 0 gerekce satiri (tam 1 olmali)" |
| M9 45833 satırı 45831'i de taşıyor | toplu satır yok | bekçi **kırmızı**, "CVE-2026-45833: satir baska ignore kimligi de tasiyor: ['CVE-2026-45831']" |
| M10 bekçinin deseni hiçbir satırı yakalamıyor | bekçi boşuna geçmez | **iki test kırmızı**: üç kimlik için "0 gerekce satiri", ve "hic gerekce satiri bulunamadi" |

**Gözlenmedi — CI'da:** kapının kırmızısı yalnız yerelde gözlendi; CI'da
yalnız yeşil hâli gözlenecek (bu PR'ın kendi koşusu). CI'ın yükseltmesiz
durumu #47'de ölçüldü (setuptools 79.0.1 kaydı), ama kapının kendisi o koşuda
yoktu.

| Borç | İşaret |
|---|---|
| Kapı ağa bağlı: pip-audit PyPI'ye ulaşamazsa rapor yazılmaz ya da bozuk çıkar, kapı kırmızı — ilgisiz bir PR da kırmızı görünür. Bu bilinçli: "sonuçsuz"u yeşil saymak, boş taramayı iyi haber saymak olurdu | Tetikleyici: **ağ kaynaklı ilk kırmızı.** O zaman yeniden deneme mi, ayrı bir "sonuçsuz" durumu mu — karar o gün, gözlenen hata metniyle verilir |
| Gece yayımlanan bir advisory, açık her PR'ı (Dependabot'unkiler dahil) kırmızıya çevirir. Tasarım gereği; yol: aynı PR'da ya bump, ya da kimlik ignore'a ve gerekçesi bu dosyaya | Tetikleyici: **ilk "yeni bulgu" kırmızısı** — yol o gün izlenir ve buraya bir satır yazılır. **Ateşlendi 2026-10-22 (6E taramasında işaretlendi, 2026-11-10).** İki kez yaşandı:<br>• 2026-10-22: 6D-7b'nin PR'ı #64 kapıda kırmızı (certifi, pillow).<br>• 2026-11-09: #70 ve Dependabot'un #69'u aynı yeni kayıtla (oauthlib) aynı anda kırmızı. Bu satırın tarif ettiği durumun ta kendisi: açık her PR, Dependabot'unkiler dahil.<br>İki seferde de yol "bump"tı: düzeltmeli bir sürüm vardı, ignore'a gidilmedi. Satır buraya değil, dolaylı paket satırına ("Faz 6D-3b eki") ve iki alt başlığa yazıldı: "Tetikleyicinin ilk ateşlenmesi — certifi, pillow, filelock" ve "Tetikleyicinin ikinci ateşlenmesi — oauthlib". Davranış tasarım gereği sürüyor; satır bir tasarım kaydı olarak açık kalıyor |
| ~~setuptools sabitlenmedi, yükseltiliyor: her koşu o günün en yeni sürümünü alıyor (2026-10-07'de 84.0.0)~~ — **Kapandı (6D-3b-2b, 2026-10-15):** setuptools ve pip bilerek kısıtın dışında (kullanıcı kararları 2026-10-11 ve 2026-10-12): CI ikisini `--upgrade` ile yükseltiyor, `pip freeze` ikisini de listelemiyor (6D-3b-1), üreteç `--no-emit-package` ile dışarıda bırakıyor ve `tests/test_constraints_file.py` bunu tutuyor. Her koşunun o günün sürümünü alması bilinçli kalıyor | ~~Tetikleyici: **6D-3b'nin kısıt dosyası üretildiğinde** — setuptools'un da kısıt altına girip girmeyeceği orada karara bağlanır~~ |
| ~~`pr-risk-analysis.yml` denetlenmiyor. Kurduğu küme `tests.yml`'inkinin alt kümesi, ama çözünürlüğü ayrı (6D-3b'nin bilinen ayrışması)~~ — **Kapandı (6D-3b-2b, 2026-10-15):** iki iş akışı aynı kısıt dosyasıyla kuruyor; `tests/test_workflow_constraints.py` tutuyor. pr-risk'in kendi çözümlemesi ayrıca denetlenmiyor — beyan edilmiş kör nokta, "Faz 6D-3b eki" | ~~Tetikleyici: **6D-3b** — iki iş akışı aynı kısıt dosyasını kullandığında bu satır kapanır~~ |
| ~~`tests.yml:56–57`'deki yorum ("installs the runtime deps plus pytest and the pinned ruff") eksik: `pip-audit`'i de, zaten 6D-4d-2'den önce `pytest-cov`'u da saymıyor. Bilerek dokunulmadı: satır C1'in değiştirdiği `--upgrade pip setuptools` satırına bitişik; C2 burayı da değiştirseydi iki hunk arasında değişmemiş satır kalmaz, C1 tek başına temiz revert edilemezdi (bugün aralarında 5 satır var)~~ — **Kapandı (6D-3b-2b, 2026-10-15):** yorum artık pytest, pytest-cov, ruff ve pip-audit'i sayıyor; kısıt satırıyla aynı commit'te | ~~Tetikleyici: **`tests.yml`'e dokunan bir sonraki PR** — yorum orada iki paketi de sayacak biçimde düzeltilir~~ |

---

## Faz 6D-4d-3 eki — chromadb 1.x izleyicisi

**Where:** [`.github/workflows/chromadb-1x-watch.yml`](../.github/workflows/chromadb-1x-watch.yml),
[`.github/scripts/chromadb_1x_watch.py`](../.github/scripts/chromadb_1x_watch.py),
[`tests/test_chromadb_1x_watch.py`](../tests/test_chromadb_1x_watch.py),
`tests/test_workflow_runners.py` (`KNOWN_WORKFLOWS`), `.github/dependabot.yml`
(kaldırma tetikleyicisinin yorumu)

**Ne tutuyor.** `dependabot.yml` chromadb'yi `>=1.0.0` için erteliyor, tek
gerekçe CVE-2026-45829 (GHSA-f4j7-r4q5-qw2c): her 1.x'te açık, düzeltmesi
yok. Bu iş akışı haftada bir, en yeni 1.x'in hâlâ taşıyıp taşımadığını sorar.
Yukarıdaki chromadb bölümünün 1.x satırının mekanik tetikleyicisi budur.

**Tasarım değişti — kullanıcı kararları, 2026-10-07.** 6D-4b'nin tarifi
(10-02'de iki ek hücreyle kabul edilmişti) tek tarama, üç durum ve "sonuçsuz
kırmızı değil" idi; kırmızı için 45829'un yokluğu **ve öteki üç kaydın
varlığı** gerekiyordu. 4d-3'ün keşfi bunu ölçtü ve iki kararla değişti:

- **K6 — "öteki üçü" şartı kalktı, yerine pozitif kontrol.** Dört advisory'nin
  dördü de kapalı aralıklı: OSV kayıtlarında 45829 `introduced 1.0.0`,
  45830 ve 45833 `introduced 0.4.17`, 45831 `introduced 0.5.0`, hepsi
  `last_affected: 1.5.9` (OSV'nin `vulns` uç noktası, GET, 2026-10-07). PyPI'de son
  sürüm hâlâ 1.5.9 (2026-05-05). Yeni bir 1.x sürümü — 45829'u düzeltse de
  düzeltmese de — advisory'ler güncellenene kadar dördünün de aralığı
  dışında kalır. Eski şart tam o olayı, yani bu ertelemenin beklediği şeyi,
  sessizce "sonuçsuz"a çevirirdi. Yerine her koşuda iki tarama: **kontrol**
  `chromadb==1.5.9` (45829'un kesin raporlandığı sürüm) tarayıcının ve
  verisinin sağlam olduğunu kanıtlar; **hedef** `chromadb>=1.0.0` asıl
  soruyu sorar. Öteki üç kayıt yalnız dağılım notice'inde yazılır.
- **K1 — "izleyici bozuk" kırmızı, kendi başlığıyla.** "Sonuçsuz kırmızı
  değil" kararının yerine geçer. GitHub yalnız başarısız zamanlanmış koşuyu
  bildirir; yeşil bir haftalık işe kimse bakmaz, yani sessiz bir bozukluk
  alarmın yokluğudur.

**Durumlar — yalnız biri yeşil.**

| durum | koşul | sonuç ve çıkış | annotation başlığı |
|---|---|---|---|
| erteleme haklı | kontrol geçerli, chromadb `1.5.9`, 45829 var; hedef geçerli, chromadb ≥1.0.0, 45829 var | yeşil, 0 | `chromadb 1x izleyici - erteleme hakli` (notice) |
| iş var | kontrol sağlam; hedef ≥1.0.0 ve 45829 yok (öteki üçünün durumu önemsiz) | kırmızı, 1 | `chromadb 1x izleyici - is var` |
| izleyici bozuk | raporlardan biri yok, boş, JSON değil ya da eksik tarama (kapının `ReportError`'ı); bir raporda chromadb yok ya da atlanmış; kontrolün sürümü yanlış ya da 45829'u taşımıyor; hedefin sürümü ayrıştırılamıyor ya da <1.0.0; beklenmedik istisna | kırmızı, 2 | `chromadb 1x izleyici - izleyici bozuk` |

45829 her yerde kimlik ∪ alias üzerinden ve yalnız chromadb'nin bulgularında
aranır. Hedefin <1.0.0 çözülmesi "bozuk" sayılıyor, çünkü pip `>=1.0.0`'ı 0.x'e
çözemez; rapor bunu diyorsa okuma ya da çözümleme bozuktur. Ayrıca 0.6.3'ün
verisi (45829 yok, üçü var) aksi hâlde "iş var" diye okunurdu. Bozukluk
nedenleri iki rapor için ayrı ayrı toplanır ve hepsi tek mesajda yazılır.
`main` beklenmedik bir istisnayı da yakalar; yakalanmasa Python 1 ile çıkardı,
bu da "iş var"ın kodu.

**Yapı.** Kontrol sürümü yalnız betikte (`CONTROL_VERSION`); iş akışı iki
requirements dosyasını betiğe `$RUNNER_TEMP`'te yazdırır, çünkü Dependabot
depodaki her requirements dosyasını toplar
(`test_no_requirements_file_names_chromadb_1x` bunu tutuyor). pip-audit'in
sürümü `requirements-dev.txt`'teki satırdan okunur, yani tek pin iki iş
akışını birlikte taşır. Rapor doğrulaması, mükerrer kayıtların katlanması ve
annotation biçimi `pip_audit_gate.py`'den **değiştirilmeden** import edilir
(kullanıcı kararı K3 A); aynı `ReportError` kapıda kırmızı bir kapı, burada
"izleyici bozuk" demek. `parse_report` açığı olmayan paketleri döndürmediği
için chromadb'nin sürümü JSON'dan ayrıca okunur. Tetikleyiciler: haftalık
`schedule` (Çarşamba 06:00 UTC, Dependabot'un Pazartesi koşusundan ayrı),
`workflow_dispatch`, ve `pull_request` yalnız dört yol için — iş akışı,
izleyici betiği, import ettiği kapı ve pip-audit sürümünü taşıyan
`requirements-dev.txt` (`test_watch_workflow_triggers` dördünü de istiyor).
Runner: `ubuntu-24.04`; `test_workflow_runners.py` her workflow'u tarıyordu,
yeni dosya kod değişikliği olmadan kapsama girdi ve `KNOWN_WORKFLOWS`'a
eklendi.

**İlk gerçek ölçüm — yerel, Windows, 2026-10-07.** Depo dışında taze bir venv
(`py -3.11`, Python 3.11.9), `pip-audit==2.10.1`, iki `pip-audit -r` raporu:

| tarama | süre | çıkış | paket | chromadb | açık taşıyan paket | chromadb kayıtları |
|---|---|---|---|---|---|---|
| kontrol `chromadb==1.5.9` | 67 s | 1 | 80 | 1.5.9 | yalnız chromadb | 5 kayıt / 4 tekil |
| hedef `chromadb>=1.0.0` | 30 s | 1 | 80 | 1.5.9 | yalnız chromadb | 5 kayıt / 4 tekil |

İki raporun paket kümesi ad ve sürüm olarak aynı (80); fark yalnız bir
alias listesinin sırası. 45829 **iki özdeş kayıt** olarak geliyor
(`PYSEC-2026-311`, alias'lar CVE-2026-45829 ve GHSA-f4j7-r4q5-qw2c); öteki
üçü PYSEC-2026-3813/3814/3815, hiçbirinin `fix_versions`'ı yok. GHSA kimlikli
kayıt görülmedi. İzleyicinin bu iki rapora kararı: **erteleme haklı, çıkış
0**. Windows ile Linux farkı: Windows çözümlemesinde `colorama` var, yani
CI'ın ağacı birebir aynı değil; chromadb 1.5.9'un Linux wheel'i
`cp39-abi3-manylinux_2_17_x86_64`. 1.5.9'un ağacında `fastapi` yok (1.x onu
runtime'dan çıkarıyor, 6D-4b'nin ölçümüyle tutarlı). CI'daki ilk ölçüm bu
PR'ın kendi `pull_request` koşusu olacak.

**Mutasyonlar.** Rapor mutasyonları bu iki gerçek rapordan türetildi ve
betiğin komut satırıyla koştu. Kod mutasyonları dosya kopyasıyla yapıldı ve
kopyadan geri alındı; her geri alma `cmp` ile hem kopyaya hem
`git cat-file --filters` çıktısına karşı doğrulandı, `__pycache__` her
seferinde temizlendi.

| Mutasyon | Gözlenen |
|---|---|
| R0 gerçek iki rapor | **yeşil**, erteleme haklı, 0 |
| R1 kontrolden 45829'un iki kaydı silindi | **kırmızı**, izleyici bozuk, 2: "kontrol: chromadb==1.5.9 CVE-2026-45829 raporlamiyor (pozitif kontrol dustu - tarayici ya da verisi bozuk)" |
| R2 hedeften 45829'un iki kaydı silindi | **kırmızı**, iş var, 1 |
| R3 hedeften bütün chromadb kayıtları silindi | **kırmızı**, iş var, 1 (K6'nın hücresi; eski tasarımda sonuçsuz) |
| R4a hedef sürümü 0.6.3, 45829 duruyor | **kırmızı**, izleyici bozuk, 2: "hedef: chromadb>=1.0.0 0.6.3 olarak cozulmus …" |
| R4b hedef 0.6.3, 45829 silindi, üçü kaldı | **kırmızı**, izleyici bozuk, 2 (iş var DEĞİL) |
| R5 her rapor için ayrı: yok / 0 bayt / JSON değil / `{}` / `dependencies: []` / chromadb `skip_reason` (12) | **12'si de kırmızı**, izleyici bozuk, 2; mesajlar kapınınki ("rapor yok", "rapor bos", "rapor JSON degil …", "raporda `dependencies` listesi yok", "hic paket taranmamis", "tarama eksik: projeden baska atlanan paket(ler): chromadb"), önlerinde rapor adı |
| R6 kontrol sürümü 1.5.8 | **kırmızı**, izleyici bozuk, 2: "kontrol: chromadb 1.5.8 cozulmus, beklenen 1.5.9" |
| R7a hedefte 45829'un iki özdeş kaydından biri silindi | **yeşil**, 0 |
| R7b kalan kayıt GHSA kimlikli biçime çevrildi | **yeşil**, 0 |
| K-M1a pozitif kontrol (45829 şartı) kaldırıldı | `test_control_without_45829_is_broken` **kırmızı** |
| K-M1b kontrol raporu tümüyle yok sayılıyor | **10 test kırmızı**: 8'in altı kontrol parametresi, 9'un kontrol parametresi, kontrol sürümü, kontrolde 45829 yok, bütün nedenler |
| K-M2 alias'lar kimliğe katılmıyor (kapının `_fold`'unda, geçici) | **9 test kırmızı** — iş var testleri de, çünkü kontrol 45829'u bulamayıp bozuk diyor |
| K-M3 ≥1.0.0 koşulu kaldırıldı | `test_target_below_1_0_is_broken` iki parametresi **kırmızı** |
| K-M4 kontrol sürümü eşitliği kaldırıldı | `test_control_on_another_version_is_broken` **kırmızı** |
| K-M5 bozukta çıkış 0 | `test_main_exit_code_and_title[dosyalar-yok]` **kırmızı** |
| K-M6 `main`'in istisna yakalaması kaldırıldı | `test_main_unexpected_error_is_broken` **kırmızı** |
| K-M7 yeni workflow `runs-on: ubuntu-latest` | `test_every_workflow_job_runs_on_the_pinned_runner` **kırmızı** |
| K-M8 yeni workflow dosyası silindi | `test_runner_scan_is_not_vacuous` ve `test_watch_workflow_triggers` **kırmızı** |
| K-M9 `paths:`'ten `pip_audit_gate.py` silindi | `test_watch_workflow_triggers` **kırmızı** |
| K-M11 `paths:`'ten `requirements-dev.txt` silindi | `test_watch_workflow_triggers` **kırmızı** |
| K-M10 köke `chromadb>=1.0.0` içeren bir `requirements-x.txt` | `test_no_requirements_file_names_chromadb_1x` **kırmızı**: "chromadb 1.x satiri depodaki bir requirements dosyasinda: ['requirements-x.txt']" |

Planla iki ayrışma. R7, planda "yalnız PYSEC-311 girdisi silinir, GHSA kalır"
diye tanımlanmıştı; gerçek raporda GHSA kimlikli kayıt yok, 45829'un iki
kaydı da PYSEC-311. Aynı iddia (mükerrer ve alias) R7a/R7b olarak sınandı.
K-M2, alias birleştirmesi kapıda olduğu için kapı dosyası üzerinde yapıldı;
geri alındıktan sonra `HEAD` ile bayt bayt aynı.

**Testler: 608 → 643.** `test_chromadb_1x_watch.py`'de 18 fonksiyon, 35 öğe:
haklı 1, iş var 2 (üçü varken, hiç kayıt yokken), yalnız 45829 → haklı 1,
alias biçimleri 3, kontrolde 45829 yok 1, kontrol sürümü 1, bozuk rapor
{kontrol, hedef} × 6 = 12, chromadb eksik 2, ayrıştırılamayan sürüm 1,
<1.0.0 2, bütün nedenler 1, `main` çıkış kodu ve başlık 3, beklenmedik
istisna 1, `write-requirements` 1, başlık biçimi 1, Dependabot toplama
bekçisi 1, iş akışı tetikleyicileri 1. `test_workflow_runners.py`'ye yalnız
`KNOWN_WORKFLOWS` eklendi (+0).

**#48 sonrası Dependabot gözlemi (6D-4d-2'nin açık kalan sorusu).** #48
`dependabot.yml`'i değiştirmişti (`==` sayısı 13 → 14), yani tam bir
`pip in /.` taraması bekleniyordu. Koşu 37647269455 (Dependabot işi
1615530511, 15:50:48Z) `failure` ile bitti; GitHub'ın 2026-10-07
15:06–15:16Z kesintisinin artçısında hiç runner alamadı ("Job is waiting for
a hosted runner to come online") ve "Dependabot encountered an unknown error"
ile kapandı — yapılandırma hiç okunmadı. Ardından koşu 37649949058 (iş
1615562569, 16:10:19Z, `8b21c79` üstünde) `success`, "No PRs affected":
yapılandırma #48'den sonra sağlam. Kaynak: koşu adları ve sonuçları API'den
(GET); günlük metinleri oturum istediği için kullanıcı tarafından okundu.

**Gözlenmedi — CI'da:** kırmızı durumlar yalnız yerelde, mutasyonla gözlendi.
CI'da gözlenecek olan bu PR'ın `pull_request` koşusu (beklenen: erteleme
haklı) ve merge sonrası main'de bir `workflow_dispatch` koşusu. C2'nin
(`dependabot.yml` yorumu) tetikleyeceği tam `pip in /.` taraması da merge
sonrası gözlenir; tahmin yazılmadı.

| Borç | İşaret |
|---|---|
| Kontrol sürümü (1.5.9) PyPI'den silinirse ya da 45829'un advisory'si 1.5.9'u dışlayacak biçimde değişirse kontrol düşer. Yank yetmez: `==` ile sabitlenmiş yanked sürüm yine kurulur (PEP 592; pip-audit'in çözücüsünde ölçülmedi) | Tetikleyici: **izleyicinin "kontrol" nedenli ilk kırmızısı** — `CONTROL_VERSION`, 45829'u taşıyan başka bir sürüme ([1.0.0, 1.5.9]) taşınır |
| İzleyici ağa bağlı: PyPI ya da pip-audit'in veri kaynağına ulaşılamazsa rapor çıkmaz ve zamanlanmış koşu "izleyici bozuk" ile kırmızı olur. Bilinçli (K1); kapının aynı borcu yukarıda, 6D-4d-2 ekinde | Tetikleyici: **ağ kaynaklı ilk "izleyici bozuk" kırmızısı** — yeniden deneme kararı o gün, kapının satırıyla birlikte verilir |
| `pull_request.paths` `requirements-dev.txt`'i içeriyor: o dosyaya dokunan her PR — Dependabot'un grup ve tekil bump'ları dahil — iki tam chromadb 1.x çözümlemesi koşturur (yerelde 67 s + 30 s). Bedeli bilerek kabul edildi (kullanıcı kararı): pip-audit sürüm değişikliği izleyiciyi PR'da sınasın | Tetikleyici: **bir Dependabot PR'ında izleyicinin ilgisiz bir kırmızısı** — o zaman yol daraltılır ya da bot için koşul eklenir |
| İzleyici kapının alt çizgili yardımcılarını (`_fold`, `_annotate`, `_normalize`) import ediyor; kapıdaki bir değişiklik izleyiciyi de değiştirir. `paths:` kapıyı içerdiği için böyle bir PR izleyiciyi de koşturur, ama kapının testleri izleyiciyi sınamaz | Tetikleyici: **kapının imzasını değiştiren ilk PR** — ortak kısım o zaman ayrı bir modüle çıkarılır |
| Zamanlanmış koşunun hiç olmaması hiçbir durumda görünmez. Public bir depoda 60 gün etkinlik olmazsa zamanlanmış iş akışları kapatılıyor (GitHub belgesi; bu depoda doğrulanmadı) | Tetikleyici: **beklenen bir Çarşamba koşusunun Actions'ta görünmemesi** |
| Başarısız zamanlanmış koşunun bildiriminin kime gittiği ölçülmedi (belgeye göre cron satırını en son değiştiren kullanıcıya) | Tetikleyici: **ilk zamanlanmış kırmızı** — e-postayı kimin aldığı o gün yazılır |

`tests.yml:56–57` satırının tetikleyicisi ("`tests.yml`'e dokunan bir sonraki
PR") bu PR'da ateşlenmedi: `tests.yml` değişmedi.

---

## Faz 6D-4e eki — 429, hata metninden değil SDK'nın tipinden

**Where:** [`src/defect_risk_analyzer/llm_provider.py`](../src/defect_risk_analyzer/llm_provider.py),
[`tests/test_llm_provider.py`](../tests/test_llm_provider.py),
[`tests/test_llm_sdk_contract.py`](../tests/test_llm_sdk_contract.py),
`pyproject.toml` (`per-file-ignores` yorumları)

**Ne değişti.** İki sağlayıcı da SDK çağrısını tek bir `except Exception` ile
sarıyor ve `RateLimitError` ile `LLMError` arasında hata metnine bakarak
seçiyordu: `"429"`, Groq'ta `"rate_limit"`, OpenAI'de `"rate limit"`. Artık
`analyze`, SDK'nın kendi sınıfını (`groq.RateLimitError`,
`openai.RateLimitError`) `try`'dan önce import edip tipine göre yakalıyor ve
`raise … from e` ile zincirliyor. İki sınıf da `APIStatusError` alt sınıfı,
`status_code: Literal[429]`; SDK'lar onu yalnız HTTP 429 için kuruyor
(`openai/_client.py:877`, `groq/_client.py:254`; openai 3.24.0, groq 1.7.0).
İkisinin `Exception`'ın altında ortak bir tabanı yok, ve istisnalarını farklı
HTTP kütüphanelerinin yanıtıyla kuruyorlar: openai `httpx2`, groq `httpx`.

Import `__init__`'te değil (kullanıcı kararı): dört yapıcı testi
`sys.modules`'a yalnız `Groq` / `OpenAI` taşıyan bir sahte koyuyor, ve
`__init__`'te bir `RateLimitError` importu onları `LLMError`'a düşürürdü.
Bedeli: `test_llm_provider.py` artık kurulu SDK'lara ve onların HTTP
kütüphanelerine bağlı; docstring'i bunu yazıyor. Groq'un bekleme süresi hâlâ
metinden okunuyor — değişen yalnız tespit.

**Ölçüm — P1–P4, değişiklikten önce ve sonra.** Çevrimdışı bir prob; sahte
istemci `object.__new__` ile kurulan sağlayıcıya veriliyor, P3'te ise gerçek
SDK istemcisi `MockTransport` ve `max_retries=0` ile koşuyor. Yerel `.venv`
(2026-10-10, groq 1.7.0, openai 3.24.0).

| | girdi | önce | sonra |
|---|---|---|---|
| P1 | içerik 429. karakterde bozuk JSON — `Expecting value: line 1 column 430 (char 429)` | `RateLimitError`, iki sağlayıcıda (yanlış pozitif) | `LLMError` |
| P2 | gerçek SDK `RateLimitError("quota gone")` | `LLMError` (yanlış negatif) | `RateLimitError`, `__cause__` SDK hatası |
| P3 | SDK'nın kendi 429 eşlemesi; `str(e)` = `Error code: 429 - {...}` | `RateLimitError`, Groq bekleme 90.5 s | `RateLimitError`, `__cause__` SDK hatası, 90.5 s |
| P4 | `groq.InternalServerError` (500), metninde "429" | `RateLimitError` (yanlış pozitif) | `LLMError` |

Dürüst çerçeve: SDK'nın ürettiği gerçek 429'lar önce de yakalanıyordu (P3),
çünkü SDK'nın mesajı "Error code: 429" ile başlıyor. Değişikliğin kazancı
yanlış pozitiflerin (P1, P4) ve sağlayıcılar arası metin asimetrisinin
kalkması; P2 yalnız elle kurulmuş bir durum.

**Beklenen değerler koddan önce yazıldı** (2026-10-10T09:35:06Z, depo dışı
bir dosyada), ölçülenle:

| | beklenen | ölçülen |
|---|---|---|
| `test_llm_provider.py` | 21 → 31 | 31 |
| `test_llm_sdk_contract.py` | 9 → 11 | 11 |
| C1 / C2 / C3 ağacı, toplanan | 653 / 655 / 655 | 653 / 655 / 655 |
| yerel passed + skipped | 652+1 / 654+1 / 654+1 | 652+1 / 654+1 / 654+1 |
| izole bakiye | 22 (13 B904 + 9 E501) | 22 |

Bir sapma ölçümden önce beyan edildi: plan M1'i "M0 ile aynı küme" diye
tahmin etmişti; koddan önceki dosya bunu 15'e (M0'ın 14'ü + bakiye bekçisi)
düzeltti. Bir sapma da ölçümde çıktı: C1'in ilk ölçümünde `ruff check .`
kırmızıydı — kontrat docstring'ini düzenlerken bir satır birleşmiş, 102
karakter olmuştu (E501; bakiye 23, bekçi kırmızı). Düzeltilmeden durduruldu;
satır sarması kullanıcı onayıyla yapıldı, C1 baştan ölçüldü (653, 652 + 1,
ruff temiz, 22).

**Mutasyonlar** — her biri dosya kopyasıyla; geri yükleme `cmp` ile doğrulandı,
`__pycache__` temizlendi. Koşulan: `test_llm_provider.py` +
`test_llm_sdk_contract.py` + `test_known_debt_tally.py` (43 öğe).

| | mutasyon | beklenen | gözlenen | mesaj |
|---|---|---|---|---|
| M0 | yeni testler eski kodda (doğal kırmızı) | 14 | 14 / 31 | `LLMError: Groq API error: quota gone`; `RateLimitError: … (char 429)`; `RateLimitError: … upstream said 429` |
| M1 | `llm_provider.py` 67d5dd0'daki metin eşleşmesine geri | 15 | 15 | M0'ınkiler + bekçi: `belge: 9 E501 + 13 B904. olculen: 9 E501 + 15 B904`; kontrat testi yeşil |
| M2 | iki `except <SDK>RateLimitError` dalı silindi | 8 | 8 | `LLMError: … Error code: 429 - {...}` (kontrat ×2), `quota gone` ×5, `Please try again in 1m 30s.`; ruff ayrıca 2 F401 |
| M3 | `RateLimitError` yerine `APIStatusError` import edildi | 2 | 2 | `RateLimitError: … upstream said 429`; düz `Exception("500 …")` testi yeşil |
| M4 | iki `from e` silindi | 3 | 3 | `assert None is RateLimitError('quota gone')` ×2 + bekçi (`15 B904`); **`ruff check .` yeşil** — karantina |
| M5 | Groq dalı `openai.RateLimitError` yakaladı | 4 | 4 | yalnız Groq öğeleri, kontrat `[groq]` dahil |
| M6 | `QUIET_MESSAGE`'e "Error code: 429" eklendi | 2 | 2 | `assert '429' not in 'error code: 429 quota gone'` (fabrika bekçisi) |
| M7 | kontrat testinde `max_retries=0` kaldırıldı | 2 | 2 | `groq: 6 istek gitti, 2 bekleniyordu` (openai aynı); 7.35 s |
| M8 | kod değişti, belge 24'te | 1 | 1 | `belge: 9 E501 + 15 B904. olculen: 9 E501 + 13 B904` |

M4 bu turun asıl dersi: `from e`'nin silinmesini `ruff check .` göremez,
çünkü `llm_provider.py` B904 için karantinada. Onu `__cause__` testi ve
bakiye bekçisi görüyor.

**Kapsam genişlemesi (kullanıcı kararı, 2026-10-10).** Kalan 22 lint
bulgusunun sahibi Faz 7'nin temizlik kuyruğu oldu; bu, `pyproject.toml`'un
`api.py` ve E501 yorumlarındaki "no phase of its own yet" / "No phase owns
these" ile bu dosyanın lint bölümündeki "kalanlar sahipsiz" ifadesini
bayatlattı. Üçü de bu PR'da (C1) düzeltildi.

**Gözlenmedi — CI'da:** 655 passed ve boş uyarı özeti bu PR'ın koşusunda
gözlenecek. Sağlayıcıların gerçek bir API'ye karşı 429 alması hiç ölçülmedi;
kontrat testi SDK'nın eşlemesini sahte taşımayla ölçüyor, ağla değil.

| Borç | İşaret |
|---|---|
| İki SDK da 429'u varsayılan olarak iki kez kendisi, bekleyerek yeniden deniyor (`DEFAULT_MAX_RETRIES = 2`; `_base_client.py` "Retry on rate limits", openai :916, groq :797). Sağlayıcılar `max_retries` vermiyor, yani devre kesici 429'u ancak üç istekten sonra görüyor. Bu PR'da değiştirilmedi: tespit değişti, çağrı davranışı değil | **v1.1** (davranış değişikliği, temizlik değil; kullanıcı kararı 2a, 2026-12-24) — `max_retries` kararı orada verilir |
| Groq'un bekleme süresi hâlâ hata metninden regex'le okunuyor (`_parse_retry_after`); SDK'nın kendisi `retry-after-ms` / `retry-after` başlıklarını okuyabiliyor (`groq/_base_client.py:717`). Metin biçimi değişirse süre sessizce 60 s'ye düşer | **v1.1** (yukarıdaki satırla aynı gerekçe; kullanıcı kararı 2a, 2026-12-24) |
| `test_llm_provider.py` ve kontrat testi `httpx` / `httpx2`'yi doğrudan import ediyor; ikisi de transitif. Bir SDK HTTP kütüphanesini değiştirirse (openai 3.x'in httpx'ten httpx2'ye geçtiği gibi) testler import ya da kurulum hatasıyla kırmızı olur — görünür, sessiz değil | Tetikleyici: **groq ya da openai'nin `_exceptions.py`'sindeki HTTP importu değiştiğinde** — `SDKS` ve `HTTP_LIBRARY` güncellenir |

---

## Faz 6D-6 eki — pandas 3 / Plotly 7 öncesi değer testi (6D-6a)

**Where:** [`tests/test_dashboard_values.py`](../tests/test_dashboard_values.py)
(yeni), [`ui/app.py`](../src/defect_risk_analyzer/ui/app.py) ve
[`ui/pages/buglar.py`](../src/defect_risk_analyzer/ui/pages/buglar.py) (sınanan,
değişmedi)

6D-6 iki Dependabot majörünü kapsıyor: **#40** pandas 2.2.3 → 3.0.6 ve **#41**
plotly 5.24.1 → 7.1.0. Kullanıcı kararı (2026-10-10): önce kalıcı bir değer
testi (6D-6a), sonra kendi bump PR'larımız, sırayla 6D-6b plotly, 6D-6c pandas.
#40 ve #41'in bizim PR'larımızdan sonra kendiliğinden kapanması bekleniyor;
gözlenecek, tahmin yazılmadı.

**Keşif (2026-10-10, depo dışı taze venv'ler, CI kurulum sırası, py 3.11.9).**
İki PR'ın da tabanı bayat: #40 `dc53431` (main'in 31 commit gerisinde), #41
`58c2c39` (15). İkisinin CI'ı da pip-audit kapısından önce koşmuştu. Her biri
`requirements.txt`'te tek satır.

| | toplanan | pytest | uyarı özeti | freeze (Windows) | kapı |
|---|---|---|---|---|---|
| main | 655 | 654 + 1 | yok | 136 | 138 taranan, 3 tekil |
| yalnız pandas 3.0.6 | 655 | 654 + 1 | yok | 135 (−pytz) | 137, 3 |
| yalnız plotly 7.1.0 | 655 | 654 + 1 | yok | 136 | 138, 3 |

plotly 7 yeni paket getirmiyor: `narwhals` altair üzerinden, `tenacity`
chromadb üzerinden zaten kümede. pandas 3 `pytz`'yi bırakıyor, `tzdata`'yı
yalnız win32/emscripten'de istiyor. **Linux için 134 (çıkarım):** kurulu
metadata üzerinde Linux işaretleriyle yürüyüş, main için CI'ın 136'sını
yeniden üretiyor; pandas 3 ile −pytz −tzdata → 134, kapının taradığı 138 →
136. CI'da gözlenecek. **Ölçüm aracının kendi gürültüsü:** `pip install
--dry-run --platform manylinux…` bir Linux ölçümü DEĞİL — işaretleri hâlâ
çalışan yorumlayıcıya göre değerlendiriyor (Linux kümesinde `colorama` kaldı,
`uvloop` yoktu). O sonuç kullanılmadı.

Keşfin asıl bulgusu: pandas ve plotly'yi kullanan tek yer `ui/app.py` (beş
grafik, üç tablo) ve `ui/pages/buglar.py` (iki tablo), ve onları sınayan
AppTest yürüyüşü hiçbir değer okumuyor. `buglar.py`'nin `render_patterns`'ı
(:128–250) hiç çalışmıyordu. Yeşil bir bump bu yüzden "hata fırlatmadı"dan
fazlasını söylemezdi.

**Test tasarımı.** `tests/test_dashboard_values.py` streamlit'in tarayıcıya
gönderdiği Plotly JSON'unu (`proto.spec`) ve `st.dataframe` satırlarını okuyor:
iz sırası, iz adı, x/y/labels/values/text, satırlar. Veri sahte bir servis
(`ui.service.AnalysisService` yerine); beklenen değerler fikstürden elle
türetildi ve literal yazıldı. Saat yok (`days_open` fikstürden), VectorStore
kurulmuyor. Plotly ≥ 6'nın `{"dtype", "bdata"}` dizileri yalnız standart
kütüphaneyle çözülüyor (numpy bu depoda hiç import edilmiyor); gece yarısı
damgası güne indiriliyor, gerçek bir saat reddediliyor. Bekçiler: sayfa başına
grafik/tablo kümesi birebir; `bdata` varlığı kurulu Plotly majörüne bağlı;
uyarı denetimi ayrı render'da. 655 → 679 (10 okuyucu birim testi + 9 değer
testi + 5 bekçi öğesi).

**Bilerek okunmayan ve kör noktalar:**
- Renk, şablon, hovertemplate, kenar boşluğu, dtype. pandas 3'ün `str`'i
  kullanıcıya görünen bir değişiklik değil.
- Gerçek servisin çıktı ŞEKLİ. O tarafı `test_dashboard_pages.py` (gerçek
  servis) ve skor snapshot'ları tutuyor.
- Tarayıcıda çizim. ~~streamlit 1.65.0'ın paketlediği plotly.js'in 3.8.2 olduğu
  paketteki bir dizgiden çıkarım; plotly.py 7.1 plotly.js 4.1.1'i hedefliyor.~~
  **Düzeltme (6D-6b, 2026-10-10): yanlıştı.** O dizgi aynı paketteki
  `node_modules/@plotly/d3/d3.js`'in sürümü (`version:\`3.8.2\``). plotly.js'in
  kendi sürümü `"src/version.js"(e){e.version=\`4.1.1\`}` — streamlit 1.65.0
  plotly.js **4.1.1** paketliyor (`streamlit/static/static/js/PlotlyChart.Dv4dc5oY.js`;
  repo `.venv` ile venv-6d6b'deki dosya bayt bayt aynı), yani plotly.py 7.1'in
  hedeflediğiyle aynı sürüm. AppTest JavaScript çalıştırmıyor; çizim 6D-6b'nin
  gözle kontrolünde görüldü (aşağıda).
- Pastanın ekrandaki dilim sırası (plotly.js sıralıyor; JSON veri sırasında).
- Uyarı denetimi streamlit'in log tabanlı kullanımdan kaldırma uyarılarını ve
  import anında atılmış uyarıları göremez.

**Uyarılar — ölçüldü (2026-10-10, depo dışı deneme).** AppTest'in betik
iş parçacığında atılan bir FutureWarning/DeprecationWarning pytest'in uyarı
özetine ve `recwarn`'a ulaşıyor. `simplefilter("error")` altında testte
fırlatılmıyor: betiği durduruyor ve AppTest onu `at.exception` olarak
topluyor. Değer testleri bu yüzden ayrı render ediliyor — tek bir uyarı bütün
değer kanıtını silmesin. Önceki turdaki "uyarı özeti boş" ölçümleri de böylece
gerçekten "uyarı yok" anlamına geliyor.

**Doğal kırmızı yok.** 6D-6a davranış değiştirmiyor; dosya main'de yapısı
gereği yeşil. Kırmızısı yalnız mutasyonla gözlendi. Görevi bump'larla başlıyor.

**Beklenen değerler koddan önce yazıldı** (2026-10-10T12:03:59Z, depo dışı bir
dosyada; ikinci koşunun beklentisi 12:27:51Z'de eklendi), ölçülenle:

| | beklenen | ölçülen |
|---|---|---|
| toplanan (repo `.venv`, C1 ağacı) | 679 | 679 |
| düz pytest | 678 + 1, uyarı özeti yok | 678 + 1, uyarı özeti yok |
| `ruff check .` / izole bakiye | temiz / 22 | temiz / 22 |
| M1–M12 | aşağıdaki tablo | 14 koşunun 14'ü tahminle aynı |
| bump ortamları, tam takım | 678 + 1 | ilk koşu **677 + 2**, ikinci koşu 678 + 1 (aşağıda) |

**Mutasyonlar** — repo `.venv`'inde (pandas 2.2.3, plotly 5.24.1), her biri
dosya kopyasıyla; geri yükleme `git cat-file --filters :<yol>` ile `cmp`,
`__pycache__` temizlendi. Koşulan: `tests/test_dashboard_values.py` (24 öğe).

| | mutasyon | beklenen | gözlenen | mesaj |
|---|---|---|---|---|
| M1 | `app.py:86` `sort_values` silindi | `test_risk_map_bars` | aynı (1/24) | `At index 1 diff: ('KRİTİK', ['Ödeme'], …) != ('ORTA', ['Rapor'], …)` |
| M2 | `app.py:123` `reverse=False` | `test_risk_ranking_table` | aynı | `At index 0 diff: {'module': 'Auth', …} != {'module': 'Ödeme', …}` |
| M3 | `app.py:181` hafta başı bir gün kaydı | `test_weekly_trend_lines` | aynı | `('Arama', ['2026-03-01'], [1]) != ('Arama', ['2026-03-02'], [1])` |
| M4a | risk çubuğu verisinden ilk modül düştü | `test_risk_map_bars` | aynı | `('ORTA', ['Rapor'], …) != ('DÜŞÜK', ['Auth'], …)` |
| M4b | pasta verisinden ilk modül düştü | `test_bug_distribution_pie` | aynı | `['Ödeme', 'Rapor', 'Arama'] != ['Auth', 'Ödeme', 'Rapor', 'Arama']` |
| M5 | `app.py:212` açık/kapalı yer değiştirdi | `test_open_closed_stacked_bars` | aynı | `('Kapalı', …) != ('Açık', …)` |
| M6 | `app.py:82` etiket yerine İngilizce seviye | `test_risk_map_bars` | aynı | `('LOW', ['Auth'], …) != ('DÜŞÜK', ['Auth'], …)` |
| M7a | `buglar.py:196` `[:80]` → `[:70]` | `test_pattern_tab` | aynı | özet `…ve mü` ile bitiyor |
| M7b | `buglar.py:197–198` priority/status yer değiştirdi | `test_pattern_tab` | aynı | `'priority': 'In Progress', 'status': 'Medium'` |
| M8 | `_values` `bdata`'yı çözmeden döndürüyor | `test_bdata_is_decoded` ×2 | aynı (2/24) | `assert {'dtype': 'f8', …} == [20.5]` |
| M9 | `_day` her saati kabul ediyor | `test_a_time_of_day_is_refused` | aynı | `DID NOT RAISE ValueError` |
| M10 | `app.py:116` pasta çizilmiyor | pasta + kümeler bekçisi [app] | aynı (2/24) | `expected one pie chart, found 0` |
| M11 | `app.py:172` `if False:` | haftalık, açık/kapalı, kümülatif + kümeler bekçisi [app] | aynı (4/24) | `expected one weekly chart, found 0` |
| M12 | `render_risk_overview` başında `FutureWarning` | uyarı bekçisi [app] | aynı (1/24, değer testleri yeşil) | `AssertionError: ['M12']` |

M8 main'de yalnız çözücünün kendi testlerini kırıyor, çünkü Plotly 5 hiç
`bdata` yazmıyor — iki yardımcının neden ayrıca sınandığının gerekçesi bu.

**Bump ölçümü** — C1'in `git archive` görüntüsünden ortam başına bir kopya,
kopyanın kendi `requirements.txt`'i değiştirildi (editable metadata CI'daki
gibi bump'ı taşıyor), taze venv, CI sırası.

| | pandas / plotly | toplanan | tam takım, 1. koşu | tam takım, 2. koşu | yeni dosya | uyarı özeti | freeze | `pip check` | kapı |
|---|---|---|---|---|---|---|---|---|---|
| (a) | 2.2.3 / 5.24.1 | 679 | 677 + 2 | 678 + 1 | 24/24 | yok | 136 | temiz | rc 0; 138, 3 tekil |
| (b) | 3.0.6 / 5.24.1 | 679 | 677 + 2 | 678 + 1 | 24/24 | yok | 135 (−pytz) | temiz | rc 0; 137, 3 |
| (c) | 2.2.3 / 7.1.0 | 679 | 677 + 2 | 678 + 1 | 24/24 | yok | 136 | temiz | rc 0; 138, 3 |
| (d) | 3.0.6 / 7.1.0 | 679 | 677 + 2 | 678 + 1 | 24/24 | yok | 135 (−pytz) | temiz | rc 0; 137, 3 |

İlk koşunun fazladan atlaması `test_ci_analyzer_inference.py:508` ("git
ls-files unavailable … exit status 128"): `git archive` görüntüsü bir git
deposu değil. Dördünde de aynıydı, yani bump'tan değil yöntemden. Beklenti
bunu öngörmediği için durduruldu; kullanıcı kararıyla görüntülerde depo
dışında `git init` + `git add -A` yapıldı (commit yok; `ls-files` index'i
okur, dosya kümesi C1 ağacıyla aynı, 122), beklenti koşmadan yazıldı ve tuttu.
Tek gerçek belirsizlik — plotly 5.24.1'in pandas 3'ün s/us çözünürlüklü tarih
sütunlarını serileştirmesi — (b)'de çözüldü: haftalık ve kümülatif testler
yeşil.

**Bir sapma daha, araçta:** depo dışındaki mutasyon uygulayıcısı M4a'da durdu
— aradığı alt dizgi `app.py`'de 3 kez geçiyordu (:64 da eşleşiyor), 2
bekliyordu. Assert dosyaya yazmadan önce çalıştı (`app.py` index ile `cmp`
eşit); geçiş sırası araçta düzeltildi, M4a'dan devam edildi.

**Gözlenmedi:** CI'da 679 passed ve boş uyarı özeti bu PR'ın koşusunda
gözlenecek; Linux'taki 134 de 6D-6c'nin CI freeze'inde.

| Borç | İşaret |
|---|---|
| ~~streamlit'in `use_container_width` kullanımdan kaldırma uyarısı her render'da düşüyor; mesaj aynen *"`use_container_width` will be removed after 2025-12-31"* diyor ve **o tarih geçti** — parametre streamlit 1.65.0'da hâlâ çalışıyor. Uyarı Python `warnings` değil, bir log kaydı (`streamlit.deprecation_util`), bu yüzden pytest'in uyarı özetinde hiç görünmüyor; 6D-6a'nın denetimi sırasında görüldü. Depoda 19 çağrı yeri, 5 dosyada (`ui/app.py` 8, `ui/pages/ayarlar.py` 6, `ui/pages/buglar.py` 2, `ui/setup_wizard.py` 2, `ui/shell.py` 1); yerine `width="stretch"`~~ | **Kapandı (Faz 7a, `b23ec5c`, 2026-12-25).** 19 yerin hepsi `width="stretch"`; günlükteki uyarı 0. Sayfalar iki dilde ekran görüntüsüyle karşılaştırıldı, görünür fark yok |

### 6D-6b: Plotly 5.24.1 → 7.1.0 (2026-10-10)

Kendi bump PR'ımız; ölçü 6D-6a'nın değer testi. Dört commit: C1
`chore(deps)` yalnız `requirements.txt:13`; C2 `test(dashboard)` yığılmış
çubuk testi; C3 `fix(patterns)` — **kapsam genişletmesi**, aşağıda; C4 bu
kayıt. Beklentiler her turda koddan önce, depo dışı zaman damgalı dosyalara
yazıldı (13:23:52Z, 14:34:28Z, 14:42:33Z).

**Ölçüm ortamı.** Depo dışında taze `venv-6d6b` (py 3.11.9, CI sırası, dal
checkout'undan; plotly 7.1.0, narwhals 2.27.1). Her commit ağacı orada
ölçüldü. Repo `.venv` plotly 5.24.1'de kaldı; C2'den itibaren orada tam iki
kırmızı **doğal**, sapma değil.

| | venv-6d6b | repo `.venv` (plotly 5) |
|---|---|---|
| C1 | 679 / 678 + 1, uyarı özeti yok | 679 / 678 + 1 |
| C2 | 681 / 680 + 1 | 2 kırmızı: yığılmış çubuk testi `[risk_map]`, `[open_closed]` |
| C3, C4 | 684 / 683 + 1 | 2 kırmızı, aynı iki test |

Ruff her ağaçta temiz, bakiye 22. venv-6d6b: freeze 136 (Windows), main
ortamına göre tek fark `plotly==5.24.1` → `7.1.0`; `pip check` temiz; kapı rc
0, 138 taranan, 3 kayıt / 3 tekil (chromadb 0.6.3). Bdata bekçisi `>= 6`
dalında: `app.py`'de grafik başına `[8, 1, 3, 2, 1]` = 15 kodlu dizi (Plotly
5'te 0); dosya genelinde 17 dizi gerçekten çözüldü (15 + birim testlerdeki 2
literal).

**Tarayıcı kontrolü (kullanıcı).** İki venv aynı depo `src`'sini çalıştırıyor
(editable); dal main'den yalnız `requirements.txt` ile ayrılıyor ve o dosya
çalışma anında okunmuyor. ÖNCE = repo `.venv` (8501), SONRA = venv-6d6b
(8502); her biri kendi geçici `DRA_BASE_DIR`'ında (örnek bug'lar,
`.streamlit/config.toml`, yalnız `USE_MOCK_DATA=True` içeren bir `.env`),
çalışma dizini o klasör (chromadb ayarları `.env`'i çalışma dizininden
okuyor), `--server.address localhost` (yoksa streamlit dış IP'yi öğrenmek için
dışarı istek atıyor). Kullanıcının gözlemi, madde madde:
- Değerler, tablolar, fareyle üzerine gelme, Kör Nokta sekmesi, dil (TR/EN):
  ÖNCE = SONRA.
- Konsol: SONRA 0 kırmızı hata. ÖNCE 2 kırmızı: `buglar/_stcore/health` ve
  `buglar/_stcore/host-config` 404 — sayfa `/buglar` adresinden doğrudan
  yenilenince; plotly'den bağımsız. İki sekmede yüzlerce sarı
  "Invalid color passed for primaryColor/textColor in theme.sidebar" uyarısı
  (streamlit teması). Plotly ya da trace geçen satır yok. Issues panelinde
  "autocomplete" ve "No label associated with a form field" (streamlit form
  alanları).
- **Görsel fark 1:** "Açık vs Kapalı" ÖNCE yan yana (gruplu), SONRA yığılmış —
  kodun istediği `barmode="stack"`.
- **Görsel fark 2:** "Modül Risk Haritası" ÖNCE ince ve satırın üst kısmına
  kaymış çubuklar, SONRA satırı dolduruyor.
- **Plotly'den bağımsız:** Pattern Tespiti kararsız — aynı ortamda yeniden
  başlatmalarda bir pattern'in modülü Frontend → Inventory → Reporting →
  Inventory; anahtar kelime sırası ve "Olası Ortak Neden" de değişiyor; bug
  listesi aynı.

**İki görsel farkın nedeni — main'deki bir kusur, bump düzeltiyor.** Sahte
servisle her iki ortamda JSON okundu:

| Grafik | Alan | Plotly 5.24.1 | Plotly 7.1.0 |
|---|---|---|---|
| Açık/Kapalı | `barmode` | `stack` | `stack` |
| | `offsetgroup` | `Açık`, `Kapalı` | yok, yok |
| Risk haritası | `barmode` | `relative` | `relative` |
| | `offsetgroup` | `DÜŞÜK`, `ORTA`, `YÜKSEK`, `KRİTİK` | dördü de yok |

Kaynaklar: Plotly 5.24.1'in px'i her bar izine `offsetgroup=trace_name`
koyuyor, barmode ne olursa olsun (`plotly/express/_core.py:2197-2198`); Plotly
7.1.0 yalnız barmode `group` ya da boşken (`_core.py:2616-2621`, yorumu: "Set
'offsetgroup' only in group barmode"). plotly.js 3.0.0'ın #7009'u offsetgroup'u
stack/relative modunda da uyguluyor (plotly.py 6.0.0 CHANGELOG'u aktarıyor);
streamlit 1.65.0 plotly.js 4.1.1 paketliyor (yukarıdaki düzeltme). Yani main'de
plotly.py 5'in JSON'u plotly.js 4'te gruplu çiziliyor; risk haritasında dört
seviye her satırda dört yuva açıyor, biri dolu. Tarayıcıdaki kısım sürüm notu ve
gözlemle tutarlı bir **çıkarım** — plotly.js kodunda izi sürülmedi. plotly.py
CHANGELOG'unda px tarafındaki değişiklik için ayrı bir madde **bulunamadı**.
main'in bu görünüme ne zaman geçtiği **ölçülmedi** (büyük olasılıkla
streamlit'in paketlediği plotly.js 3'e geçtiğinde).

C2'nin testi (`test_bars_in_a_stack_share_one_offset_group`, iki öğe): barmode
stack ya da relative, ve bütün izler tek offset grubunda. Plotly 5'te kırmızı,
7'de yeşil — **bump'ın doğal kırmızısı**. Bu yüzden C1 ile C2 çift olarak
revert edilir, önce C2.

**Kapsam genişletmesi — Pattern beraberlikleri (kullanıcı kararı,
2026-10-10).** Plotly'den bağımsız; bu PR'a ayrı bir commit (C3) olarak girdi,
tek başına geri alınabilir. Kayıt: yukarıdaki `common_keywords` girdisi,
**Kapandı** paragrafı. Ölçüm, gerçek `detect_patterns` ve ChromaDB ile, TR
örnek verisi, `PYTHONHASHSEED` 0–5: kümeler altısında da aynı; eski kodda
Pattern #2'nin modülü 0–3'te Frontend, 4–5'te Reporting (Frontend, Inventory,
Reporting 2'şer — beraberlik), Pattern #1'in kelime **kümesi** değişiyor
(`ödeme`, `sms`, `posta`, `ürün`, `şifre` girip çıkıyor). EN setinde de
Pattern #2 ve #3'ün modülü değişiyordu. Yeni kodda altı seed'in çıktısı TR'de
de EN'de de tek:

| | Modül | Öncelik | Anahtar kelimeler | Olası Ortak Neden |
|---|---|---|---|---|
| TR #1 (8 bug, critical) | Authentication | High | eksik, yanlış, aktif, dönüyor, etkiliyor, posta, sms, ödeme | `eksik` ve `yanlış` |
| TR #2 (8, critical) | Frontend | Medium | görünüyor, işlemi, miktarı, sorunu, stok | `görünüyor` ve `işlemi` |
| TR #3 (3, high) | Authentication | Highest | — | — |
| EN #1 (8, critical) | Authentication | Highest | sign, but, never, active, back, cannot, email, every | `sign` ve `but` |
| EN #2 (8, critical) | Frontend | Medium | and, product, quantity, cart, customer, database, incorrectly, never | `and` ve `product` |
| EN #3 (4, medium) | Frontend | Low | and, cannot, notification, notifications | `and` ve `cannot` |

**Mutasyonlar** — venv-6d6b, dosya kopyası, `cmp` ile geri dönüş,
`__pycache__` temizliği; tahminler koddan önce yazıldı. T1 = sekiz seed'li
alt süreç testi, T2 = modül/öncelik beraberliği, T3 = kelime beraberliği.

| # | Mutasyon | Tahmin | Gözlenen |
|---|---|---|---|
| M1 | ortam: repo `.venv` (plotly 5) | C2'nin 2 öğesi | aynı: `4 offset groups ['DÜŞÜK', 'KRİTİK', 'ORTA', 'YÜKSEK']`, `2 offset groups ['Açık', 'Kapalı']` |
| M2 | Açık/Kapalı izlerine `offsetgroup=ad` | `[open_closed]` | aynı (1/26) |
| M3 | risk haritası izlerine `offsetgroup=ad` | `[risk_map]` | aynı (1/26) |
| M4 | `barmode="stack"` → `"group"` | 3 test | aynı: `expected one open_closed chart, found 0` ×2 + kümeler bekçisi `[app.py]` |
| M5 | `pattern_detector.py` eski hali | T1 deterministik, T2 (gövdede ImportError), T3 rastgele | aynı, üç koşu: T1 hep aynı cevaplar, T2 `cannot import name '_most_common_priority'`, T3 üçünde de kırmızı ama her seferinde başka kelime sırası |
| M6 | kelimelerde `most_common()` | T1, T3 | aynı |
| M7 | modülde `most_common(1)` | T1, T2 | aynı: `Reporting`; `('Rapor', 'Medium')` |
| M8 | öncelikte `most_common(1)` | T1, T2 | aynı: `Low`; `('Arama', 'Low')` |
| M9 | `sorted(cluster_keys)` yok | T1 | aynı: bug sırası `['T-3', 'T-2', 'T-6', …]` |
| M10 | ikincil ölçüt ad azalan | T1, T2, T3 | aynı: `juliet, india, …`; `('Ödeme', 'Medium')` |
| M11 | öncelikte ağırlık yerine ad | T1, T2 | aynı: `Low`; `('Arama', 'Blocker')` |
| M12 | bilinmeyen öncelik önce | T2 | aynı: `('Arama', 'Blocker')` |

**Bir sapma, testin kendisinde.** M5'in ilk koşusunda T1'in kırmızısı hiç
görülmedi: T2 yeni yardımcıyı modül düzeyinde import ediyordu, eski kodda o ad
olmadığı için **bütün dosya toplanamadı** (`ImportError` toplama sırasında, 9
testin hiçbiri koşmadı). Durduruldu; T1'in çocuk betiği eski koda doğrudan
verildi: sekiz seed'in sekizi farklı, iki koşu satır satır aynı. Kullanıcı
kararıyla import T2'nin gövdesine taşındı ve ilke dosyaya yazıldı: modül
düzeyinde yalnız eski kodda da var olan adlar; eksik bir ad tek testi
düşürmeli, bütün dosyayı değil. M5 ve M6–M12 son dosyayla yeniden koşuldu.

**Yan gözlemler.**
- `%TEMP%`'teki `dra-*` klasörleri bu oturumdaki birçok tam koşudan sonra 7'de
  kaldı (6D-6a'da sayılan sayı); normal bitişte conftest temizliği sağlıklı
  görünüyor — çıkarım.
- Tarayıcı kontrolünde her iki sunucunun stderr'i aynı iki gürültüyü taşıyor:
  chromadb 0.6.3'ün posthog telemetrisi ("capture() takes 1 positional argument
  but 3 were given", 6D-5'in konusu) ve yukarıdaki `use_container_width` log
  satırları.
- `analysis_service.py`'deki `most_common(1)` (sorgu için modül tahmini) bu
  sınıftan **değil**: girdi sırası ChromaDB'nin benzerlik sırası, hash sırası
  değil.

| Borç | İşaret |
|---|---|
| ~~EN `STOP_WORDS`'te `and` ve `but` yok (`pattern_detector.py:25–53`; liste "the", "a", "of" gibi edatları içeriyor, bağlaçları içermiyor). EN örnek verisinde "Olası Ortak Neden" `and` ve `product`, `and` ve `cannot`, `sign` ve `but` diyor — anlamsız bir kök neden önerisi. 6D-6b'nin deterministik sıralaması bunu görünür kıldı (artık her seferinde aynı anlamsız kelime); düzeltme bir davranış değişikliği ve bu PR'ın kapsamında değil~~ — **Kapandı (Faz 7a, `fc0958c`, 2026-12-24, karar 2a):** anlam taşımayan İngilizce bağlaç, zamir, belirteç ve edatlar eklendi. Örnek verinin sınırsız kelime listesinde Türkçe'de fark yok; İngilizce'den yalnız `and`, `but`, `every`, `their`, `they` gitti. `cannot` ve `never` bilerek duruyor: hata kaydında asıl anlamı taşıyorlar | ~~**Faz 7'nin v1.1 değerlendirmesi** (kullanıcı kararı, 2026-10-10), tetikleyici: **Faz 7 başladığında**~~ |
| Tarayıcı konsolunda, iki sekmede de yüzlerce sarı "Invalid color passed for primaryColor/textColor in theme.sidebar" uyarısı (6D-6b tarayıcı kontrolü). Mesaj streamlit 1.65.0'ın önyüzündeki renk doğrulayıcısından geliyor (`streamlit/static/static/js/utils.kfPWLNv5.js`: anahtarında "color" geçen ve renk olarak çözülemeyen her değerde, boş dizgi dahil, uyarıyor). Bizim `.streamlit/config.toml`'umuz bu anahtarların hiçbirini ayarlamıyor (yalnız `base = "dark"`), bu makinede kullanıcı düzeyinde bir `~/.streamlit/config.toml` da yok — **çıkarım:** boş değerleri streamlit'in kendisi gönderiyor. Tema işinin kendisi için aşağıdaki gömülü CSS satırına bakın | **v1.1** ("bizim mi, upstream mı" kararı orada; kullanıcı kararı 2a, 2026-12-24) |
| `/buglar` adresinden doğrudan yenilemede `buglar/_stcore/health` ve `buglar/_stcore/host-config` 404 (ÖNCE sekmesinde iki kırmızı konsol hatası; plotly'den bağımsız; 6D-6b tarayıcı kontrolü) — **çıkarım:** streamlit'in çok sayfalı yönlendirmesi alt yoldan yenilemede bu uç noktaları göreli çözüyor | **v1.1** ("bizim mi, upstream mı" kararı orada; kullanıcı kararı 2a, 2026-12-24) |
| Tarayıcının Issues panelinde form alanı erişilebilirlik uyarıları: "autocomplete" ve "No label associated with a form field" (6D-6b tarayıcı kontrolü) — **çıkarım:** alanları streamlit'in kendi bileşenleri üretiyor | **v1.1** ("bizim mi, upstream mı" kararı orada; kullanıcı kararı 2a, 2026-12-24) |
| `ui/theme.py`'deki gömülü CSS kurallarının `.streamlit/config.toml` temasına taşınması sahipsizdi. `ROADMAP-v2.md` Faz 5'teki "[~] 110 satırlık gömülü CSS → `.streamlit/config.toml` teması" maddesi "Sahipli bir faza bağlanmadı" diyordu; `config.toml`'un kendi yorumu da işaretsiz bir tetikleyici taşıyor ("Trigger: go through ui/theme.py's 21 rules against the 1.63.0 option list"). streamlit 1.63.0'da `[theme]` seçenek sayısı 6'dan 277'ye çıktı (`config.toml`'daki 6D-4a ölçümü); hangi kuralın taşınabileceği ölçülmedi. Yorum bir yapılandırma dosyasında; bu satır onu anıyor, ona dokunmuyor. Faz 7 kuyruğunda bu konuda önceden bir kayıt bulunamadı — 6D-4a'nın "config.toml yorumu" iş maddesi yorumu ölçümle güncellemekti ve kapandı | **v1.1** (kullanıcı kararı 2a, 2026-12-25; ~~Faz 7'nin temizlik kuyruğu~~) |

### 6D-6c: pandas 2.2.3 → 3.0.6 (2026-10-10)

Kendi bump PR'ımız; ölçü 6D-6a'nın değer testi. İki commit: C1 `chore(deps)`
yalnız `requirements.txt:30`; C2 bu kayıt. Kod değişmiyor, yeni test yok,
doğal kırmızı yok. Beklentiler her turda koddan önce, depo dışı zaman damgalı
bir dosyaya yazıldı (16:50:39Z, 19:00:17Z); hepsi tuttu.

**Ölçüm ortamları.** Depo dışında iki taze venv, aynı anda, CI sırasıyla (py
3.11.9, pip 26.2.1): `venv-6d6c` dal ağacından (pandas 3.0.6, plotly 7.1.0)
ve taban olarak `venv-6d6c-once` main'in `requirements*.txt`'inden (pandas
2.2.3, plotly 7.1.0). Taban repo `.venv` olamazdı: plotly 5.24.1'de kaldı, gün
içi kayma da farka karışırdı.

| | `venv-6d6c-once` (main) | `venv-6d6c` (C1) |
|---|---|---|
| toplanan | 684 | 684 |
| düz pytest | 683 + 1, uyarı özeti yok | 683 + 1, uyarı özeti yok |
| değer testi | 26/26 | 26/26 |
| freeze (Windows, `==` satırı) | 136 | 135 |
| `pip check` | rc 1 (aşağıda) | temiz |
| kapı | rc 0; 138 taranan, 3 kayıt / 3 tekil | rc 0; 137 taranan, 3 kayıt / 3 tekil |

Atlanan tek test `test_env_writer.py:333` (Windows). Ruff temiz, bakiye 22.
Uyarı özeti yok — FutureWarning ve DeprecationWarning dahil hiçbir uyarı.
Freeze farkı ad=sürüm olarak tam iki satır: `pandas==2.2.3` → `3.0.6` ve
`pytz==2026.5` gidiyor; `tzdata==2026.5` kalıyor (pandas 3.0.6 `pytz`
istemiyor, `tzdata`'yı yalnız `sys_platform == "win32"` ve `"emscripten"`
işaretiyle istiyor). Kapının kayıtları değişmedi: chromadb 0.6.3,
45830/45831/45833.

**Linux — çıkarım, CI'da gözlenecek.** freeze 134 (`−pytz`, `−tzdata`), kapı
136 / 3. Dayanak 6D-6 keşfindeki kurulu metadata işaret taraması (main için
CI'ın 136'sını yeniden üretmişti). Yerelde ölçülmedi.

**Yöntemden iki iz.**
- Tabanın `pip check`'i rc 1: "defect-risk-analyzer 1.0.0 has requirement
  pandas==3.0.6, but you have pandas 2.2.3". İki venv'in editable kurulumu da
  C1 checkout'undan yapıldı ve paket metadata'sı `requirements.txt`'i okuyor.
  `src` iki ortamda aynı; bu tabanın yöntem izi, ortamın kusuru değil. 6D-6a
  bunu kopyanın kendi `requirements.txt`'ini değiştirerek önlemişti.
- Ölçüm aracının kendi gürültüsü: ilk koşu `pytest -q` ile yapıldı.
  `pyproject.toml`'un `addopts`'u zaten `-q` taşıdığı için bu `-qq` oldu ve
  özet satırı düştü. Düz `pytest` ile yeniden koşuldu; tablodaki sayılar o
  koşudan.

**Tarayıcı kontrolü (kullanıcı).** 6D-6b'nin tarifi; ÖNCE = `venv-6d6c-once`
(8501), SONRA = `venv-6d6c` (8502), her biri kendi geçici `DRA_BASE_DIR`'ında.
On üç maddenin hepsi ÖNCE = SONRA:
1. Kenar çubuğu ("Mock Data Modu Aktif", 20 bug).
2. Modül Risk Haritası: değerler, sıra, çubuk kalınlığı, fareyle üzerine gelme.
3. Bug Dağılımı (pasta).
4. Haftalık trend: hafta tarihleri eksende ve üzerine gelmede. pandas 3'te bu
   tarih sütunu saniye çözünürlüğünde (pandas 2'de nanosaniye).
5. Açık/Kapalı: iki sekmede de yığılmış (6D-6b'den beri beklenen görünüm).
6. Kümülatif (alan): tarih ekseni ve üzerine gelmedeki biçim.
7. Risk sıralaması tablosu.
8. Kör Nokta tabloları.
9. Buglar listesi ve tarih sütununun biçimi (`created[:10]`, metin sütunu).
10. Buglar filtreleri.
11. Pattern Tespiti.
12. TR/EN geçişi.
13. Konsol: iki sekmede 0 kırmızı hata. Sarı uyarılar yalnız bilinen
    `theme.sidebar` uyarıları (6D-6b borç satırı). 8502'de tarayıcının bir
    bilgi notu ("[Intervention] Slow network is detected", yedek yazı tipi,
    `SourceCodeVF-Upright.ttf`) — pandas'tan bağımsız.

Sunucu günlükleri iki ortamda aynı: chromadb posthog `capture()` ve
`use_container_width` satırları; traceback yok.

**Duman testinde ayrıştırılamayan bir gözlem.** Talimatı doğrulamak için iki
sunucu ajanın kendi gömülü tarayıcısında açıldı (dizinleri sonra silindi).
İlk sekmede 9× `Error: <text> attribute y: Expected length, "-Infinity".`
göründü. O sekme 800×450'lik bir bölmede açılmıştı ve konsol arabelleği iki
adres arasındaki gezinmede taşındı; hatanın ÖNCE'ye mi SONRA'ya mı ait olduğu
ayrıştırılamadı. Taze sekmelerde (1280×720) ikisinde de 0 hata ve 5 grafik.
Kullanıcının tarayıcısında görülmedi. Borç satırı açılmadı: yeniden
üretilemedi.

**Revert.** C1'in tek başına revert'i (C2'den önce, atılan bir dalda): ağaç
main ağacına eşit. C2 eklendikten sonraki revert ölçümleri PR gövdesinde.

**6D-6 bu PR'la tamamlanıyor** — 6D-6a (#51), 6D-6b (#52), 6D-6c. Bu yüzden
"Transitif sürüklenme — 6D-3b'nin kısıt dosyası ertelendi" bölümündeki
tetikleyici ("6D-6 tamamlandıktan sonra, Faz 7'den önce") bu PR'ın merge'üyle
ateşlenir; o hücre buraya bağlandı. Satır açık kalır, kapatmak 6D-3b'nin işi.
#40'ın (Dependabot, pandas 3.0.6) nasıl kapanacağı gözlenecek; tahmin
yazılmadı.

---

## Faz 6D-3b eki — CI kısıt dosyası

**Where:** [`.github/constraints/ci-linux-py311.txt`](../.github/constraints/ci-linux-py311.txt),
[`.github/scripts/constraints_generate.py`](../.github/scripts/constraints_generate.py),
[`.github/scripts/constraints_check.py`](../.github/scripts/constraints_check.py),
[`.github/workflows/tests.yml`](../.github/workflows/tests.yml),
[`.github/workflows/pr-risk-analysis.yml`](../.github/workflows/pr-risk-analysis.yml),
[`.github/dependabot.yml`](../.github/dependabot.yml) (`exclude-paths`),
[`CONTRIBUTING.md`](../CONTRIBUTING.md) ("Bağımlılık kısıtları")

**Ne yapıldı.** "Transitif sürüklenme" bölümünün dondurma işi üç adımda:
6D-3b-1 ölçüm dalı (taslak PR #56, merge edilmedi), 6D-3b-2a üretim betiği,
kısıt dosyası ve Dependabot dışlaması (#58), 6D-3b-2b CI bağlantısı, eşitlik
adımı ve bu kayıtlar. Dosyada yalnız dolaylı paketler var (121); doğrudan
pinlerin tek yeri `requirements*.txt`; pip, setuptools ve wheel dışarıda.

**6D-3b-1 ölçümü (2026-10-12, CI, taslak PR #56).** `ubuntu-24.04`: freeze
134 `==` satırı (13 doğrudan + 121 dolaylı) + 1 `-e` satırı; `pip list` 137
(pip ve setuptools freeze'de görünmüyor); wheel kurulu değil. Windows'a karşı
ad farkı tam olarak −colorama −tzdata +uvloop, sürüm farkı 0. `ubuntu-26.04`:
küme 24.04'ünkiyle ad ve sürümce aynı; Python 3.11.16 (24.04'te 3.11.17).
uv 0.12.19, `--python-platform x86_64-manylinux_2_39 --python-version 3.11`:
çıktı CI'ın freeze'ine eşit (24.04 ve 26.04; eksik/fazla/sürüm 0/0/0);
windows-2025'ten aynı komut aynı çıktıyı verdi, artı bir `pip` satırı. uv
26.04'ün yerel hedefini (`x86_64-manylinux_2_43`) kabul etmedi.

**Kararlar.** 2026-10-11: dosya yalnız dolaylı paketleri tutar; setuptools
kısıtın dışında. 2026-10-12: (A) CI 24.04'te kalır, 26.04'e geçişin
tetikleyicisi yeniden yazıldı (6D-4d-1 ekindeki satır); (B) üreteç uv 0.12.19,
hedef `x86_64-manylinux_2_39`, Python 3.11, pip/setuptools/wheel çıktıdan
çıkarılır; tam tazeleme her sürümden önce, ihtiyaçta tek paket; kurulum
düşerse eşitlik ve pip-audit adımları atlanır; kırmızı bir Dependabot PR'ında
varsayılan kendi PR'ımız; hash kilidinin sahibi Faz 7'nin v1.1 değerlendirmesi;
iş 2a/2b olarak iki PR'a bölündü.

**6D-3b-2a'dan sonraki gözlem (2026-10-15).** #58'in merge'ünden sonraki ilk
`pip in /.` koşusu başarılı; kaydında openai için 42 sonuç, starlette ve
posthog için 0 (denetleyicinin okuması). Koşunun açtığı #59 (openai 3.26.1 →
3.29.0, ruff 0.16.10 → 0.17.0) yalnız iki requirements dosyasına dokunuyor.
Dışlama tuttu — tek gözlem.

**6D-3b-2b ölçümleri (2026-10-15, yerel Windows).**

- `-c` ile taze bir venv (depo dışında, CI'ın sırasıyla; kurulum commit'in
  `git archive` kopyasından): kurulum ve `pip check` temiz; freeze 135 `==`
  satırı + 1 `-e` satırı (24.04'ün 134'ü − uvloop + colorama + tzdata).
  Testler `.git`'li bir klonda, editable kurulum klona yönlendirilerek: 703
  + 1. `.git`'siz kopyada `test_ci_analyzer_inference.py:508` atlanıyor
  (`git ls-files`), 702 + 2 — ölçüm düzeneğinin farkı, kodun değil.
- Eşitlik betiğinin pozitif kontrolü aynı venv'de: rc 1, "FARKLI - kurulu
  135 paket; 121 kisit + 13 dogrudan bekleniyordu"; kısıtsız kurulan tam
  olarak colorama ve tzdata, kurulmayan kısıt tam olarak uvloop, sürüm ve
  doğrudan pin farkı 0. Kısıt dosyasının kopyasından bir satır (certifi)
  silinince `kisitsiz kurulan: certifi`, sahte bir satır eklenince
  `kurulmayan kisit: zzz-sahte`, boş bir kopyada 122 kısıtsız paket; üçü de
  rc 1.
- Kurulum düşerse (kısıt kopyasında starlette 0.45.3; streamlit 1.65.0
  `starlette<2,>=0.46.0` istiyor): kurulum `ResolutionImpossible` ile düştü,
  ortamda paket kalmadı, pip-audit kurulu değildi ve kapı o ortamda "rapor
  yok" ile kırmızı verdi. Var olmayan bir sürüm (`certifi==999.0.0`) aynı
  biçimde düştü. Eşitlik ve pip-audit adımlarının yalnız kurulum başarılıysa
  koşmasının gerekçesi bu ikinci, yanıltıcı kırmızı.
- `pr-risk-analysis.yml`'in "112-package" yorumu: CI hedefi için uv 0.12.19
  ve kısıt dosyasıyla `requirements.txt` yeniden sayıldı, yine 112.

**Beyan edilmiş kör noktalar.** (1) Eşitlik adımı "kurulan = dosya"yı tutar,
"dosyadaki sürüm doğru"yu değil: bir satırı kurulabilen başka bir sürüme
çevirmek yeşil kalır. (2) `pr-risk-analysis.yml` ayrı bir eşitlik adımı
taşımıyor; kurduğu küme `tests.yml`'inkinin alt kümesi ve `-c` her paketi aynı
sürüme zorluyor — kendi çözümlemesi ayrıca denetlenmiyor.

**Bilinmiyor.** `exclude-paths`'in güvenlik güncellemelerine de uygulanıp
uygulanmadığı belgede yazmıyor. Bir grup PR'ının (`python-patch-minor`)
kırmızı geldiğinde kendi PR'ımız merge edilince kendini kapatıp kapatmadığı
ölçülmedi; tek paketlik PR'larda üç kez görüldü (#31, #40, #41). İlk seferde
gözlenir.

| Borç | İşaret |
|---|---|
| ~~Yerel kurulum kısıt kullanmıyor: `Dockerfile`, `BASLAT.bat` ve README'nin komutları dolaylı paketleri serbest çözüyor; CI'ın denetlediği küme kullanıcının kurduğu küme değil. Bedeli ilk kez 2026-12-15'te ödendi (`tokenizers` 1.0.0; aşağıda, "Faz 7a: kurulum ve açılış ölçümü")~~ — **Kapandı (Faz 7a, `32dbcc3`, 2026-12-24):** üçü de `-c` ile kuruyor, `tests/test_install_commands.py` tutuyor | ~~**Faz 7**~~ |
| Hash kilidi yok (`--require-hashes`); pip'in kısıt dosyalarındaki hash desteği ölçülmedi | **v1.1** (kullanıcı kararı 2a, 2026-12-24) |
| Dolaylı paketlerin güvenlik düzeltmeleri artık bir sonraki CI çözümlemesiyle kendiliğinden gelmiyor | Tetikleyici: **kapının dolaylı bir paketteki ilk kırmızısı.** Yol `CONTRIBUTING.md`'de: düzeltme varsa kendi PR'ımızda `--upgrade-package`, yoksa ignore listesi ve gerekçe satırı. **Ateşlendi 2026-10-22** (certifi + pillow), PR sürerken 2026-10-23'te ikinci kez (filelock); yol ilk kez kullanıldı — aşağıdaki "Tetikleyicinin ilk ateşlenmesi". 2026-11-09'da ayrı bir PR'la yeniden ateşlendi (oauthlib) — aşağıdaki "Tetikleyicinin ikinci ateşlenmesi — oauthlib" (işaretçi 6E taramasında eklendi, 2026-11-10). 2026-12-20'de üçüncü kez (filelock 4.3.0 ve orjson 3.13.0); orjson'da düzeltme yok, yolun ikinci kolu (ignore listesi ve gerekçe satırı) ilk kez kullanıldı — aşağıdaki "Tetikleyicinin üçüncü ateşlenmesi". 2026-12-22'de dördüncü kez (pillow 13.0.0, düzeltme yok; yine ikinci kol) — aşağıdaki "Tetikleyicinin dördüncü ateşlenmesi" |
| Üreteç tek bir uv sürümüne sabit ve Dependabot uv'yi görmüyor (`requirements-dev.txt`'te değil, bilerek). 0.12.19'dan 0.14.0'a Faz 7b-1'de geçildi (`6c28966`, 2026-12-25): aynı üç girdiyle aynı paketler | Tetikleyici: **yeniden üretim uv yüzünden başarısız olduğunda ya da bir sonraki tam tazelemede** |
| Kısıt dosyası tazelenmedikçe bayatlar: dolaylı paketlerin yeni sürümleri gelmiyor | Tetikleyici: **her sürümden önce tam tazeleme** (`--upgrade`; kullanıcı kararı, 2026-10-12). İlki Faz 7b-1'de yapıldı (`ee05f61`, 2026-12-25); yolu `CONTRIBUTING.md`'de |

### Tetikleyicinin ilk ateşlenmesi — certifi, pillow, filelock (2026-10-24)

**Ne oldu.** 6D-7b'nin PR'ında (#64) pip-audit kapısı kırmızıya döndü; kod
değişikliği yüzünden değil, 20–22 Ekim arasında yayımlanan kayıtlar yüzünden
(OSV'nin yayım tarihleri).
İkinci ateşleme bu düzeltmenin PR'ı sürerken geldi. Üç dolaylı paket, 42
kayıt:

| Paket | Kayıt | Önem | Düzelten en küçük sürüm | Yayım |
|---|---|---|---|---|
| certifi 2026.7.22 | 1 (GHSA-6q48-6c7w-9gw2) | CRITICAL | 2026.10.19 | ilk ateşleme, 2026-10-22'de görüldü |
| pillow 12.3.0 | 35 | 3 CRITICAL / 22 HIGH / 10 MODERATE | 13.0.0 | ilk ateşleme |
| filelock 4.1.1 | 6 | 1 HIGH / 3 MODERATE / 2 LOW | 4.2.1 | 2026-10-23 21:59–22:28Z, PR sürerken |

Kayıt sayıları tekil kayıt (kapının "tekil bulgu"su); önemler OSV'den.

**Neden bir doğrudan pin de değişti.** pillow 13'ü streamlit 1.65.0'ın
`pillow<13` kısıtı engelliyordu: yalnız `--upgrade-package pillow` hata
vermeden 12.3.0'da kalıyor (keşif, 2026-10-22). streamlit 1.66.1
(2026-10-21) kısıtı `pillow<14,>=9.2.0`'a gevşetti. Bu yüzden
`requirements.txt`'de tek doğrudan değişiklik `streamlit==1.66.1`; başka
doğrudan pin değişmedi (kullanıcı kararı K-G1, 2026-10-23). streamlit 1.66
`toml`'u artık istemiyor, kısıt satırı 121 → 120.

**İki üretim komutu** (üreteç `--upgrade-package` bayraklarını dosyanın
başlığına yazmıyor; tam komut yalnız burada ve commit mesajlarında):

    python .github/scripts/constraints_generate.py --uv <uv 0.12.19> --upgrade-package certifi==2026.10.19 --upgrade-package pillow
    python .github/scripts/constraints_generate.py --uv <uv 0.12.19> --upgrade-package filelock==4.2.1

İlki `requirements.txt`'deki streamlit değişikliğinden sonra koşuldu. Sürüm
yazılan iki paket bilerek yazıldı: PyPI'da certifi 2026.10.23 (2026-10-23) ve
filelock 4.2.4 de var; sürümsüz `--upgrade-package` onları seçerdi.
Toptan tazeleme (`--upgrade`) yapılmadı. İkinci üretimden sonra bayraksız
bir üretim dosyayı değiştirmedi (blob aynı): bir sonraki bayraksız üretim bu
düzeltmeyi geri almaz.

**Genç sürüm istisnası (kullanıcı kararı K-G2, 2026-10-23; "en küçük
düzelten sürüm" yorumu denetleyicinin, 2026-10-24).** Bu PR'daki sürümler
PR anında birkaç günlüktü: streamlit 1.66.1 ≈2,9 gün, certifi 2026.10.19
≈4,5 gün, filelock 4.2.1 ≈6,9 gün, pillow 13.0.0 ≈7,7 gün. Depoda yazılı bir
yaş kuralı yok; Dependabot'un sürüm güncellemelerine uyguladığı 3 günlük
varsayılan bekleme yukarıda (6D-4c eki, "3 günlük varsayılan bekleme"). İstisna **yalnız
güvenlik düzeltmeleri** için ve dört şartın hepsiyle geçerli:

1. kayıt CRITICAL ya da HIGH;
2. alınan sürüm yank'li değil ve bilinen bir açık kaydı yok — PR anında
   yeniden bakılır (2026-10-24: PyPI ve OSV, dört sürümün dördü de temiz);
3. üst paketin kendi beyan ettiği aralık o sürüme izin veriyor (certifi:
   kubernetes `>=2026.7.22`, requests `>=2023.5.7`; pillow: streamlit 1.66.1
   `<14`; filelock: huggingface-hub `>=3.10.0`; hiçbirinde üst sınır engeli
   yok);
4. tam CI yeşil.

Açığı kapatan **en küçük** sürüm alınır, daha yenisi alınmaz: daha yeni bir
sürüm güvenlik düzeltmesi değildir ve istisnanın kapsamı dışındadır. certifi
2026.10.23 ve sonrası, filelock 4.2.2 ve sonrası, her sürümden önceki toptan
tazelemeyle gelir (yukarıdaki son satır).

**Ölçüldü (yerel, Windows, depo dışında taze venv, CI'ın kurulum yolu).**
`pip check` temiz; yerel pip-audit kapısı rc 0, yalnız chromadb 0.6.3'ün
ignore listesindeki üç kaydı; certifi, pillow ve filelock kaydı 0. Testler
733 + 1 atlanan. Uygulama headless başladı, `/_stcore/health` "ok" döndü, API
anahtarı istemedi. CI'ın sonucu PR'da.

**Beyan edilmiş kör nokta.** Uygulama PIL'i doğrudan import etmiyor;
pillow'u `import streamlit` yüklüyor ve kullanıcıdan görsel alınmıyor. Yani
pillow kayıtlarının bu uygulamada erişilebilirliği ölçülmedi; düzeltme
erişilebilirlikten bağımsız alındı.

### Tetikleyicinin ikinci ateşlenmesi — oauthlib (2026-11-09)

Yukarıdaki alt başlığın "ikinci ateşleme"si (filelock) aynı düzeltme PR'ının
içindeydi; bu, o düzeltme birleştirildikten sonra ayrı bir PR'la gelen
ilkidir.

**Ne oldu.** 2026-11-09'da açılan iki PR'da — Dependabot'un #69'u ve belge
PR'ı #70 — pip-audit kapısı aynı yeni kayıtla kırmızıydı: oauthlib 4.0.0,
CVE-2026-49272 (GHSA-3jp2-3mrg-2vxc). **HIGH** (CVSS 3.1: 8.5). Cihaz
akışında (RFC 8628) token uç noktası `device_code`'u doğrulamıyor; cihaz
akışına açık geçerli bir istemci kimliğini bilen biri uydurma bir kodla
bearer token alabiliyor. Etkilenen aralık `>=3.3.0,<4.0.1`. GHSA kaydı
2026-10-27, CVE kaydı 2026-11-05 tarihli (OSV).

**Kim istiyor.** Yalnız requests-oauthlib 2.0.0 (`oauthlib>=3.0.0`, üst sınır
yok); o da kubernetes üzerinden chromadb'den geliyor. Uygulama oauthlib'i
doğrudan içe aktarmıyor (`src/` ve `tests/`'te eşleşme yok); düzeltme,
yukarıdaki pillow gibi, erişilebilirlikten bağımsız alındı.

**Komut** (tek dolaylı paket, doğrudan pin değişmedi):

    python .github/scripts/constraints_generate.py --uv <uv 0.12.19> --upgrade-package oauthlib==4.0.1

Kısıt dosyasında fark yalnız `oauthlib==4.0.0 → 4.0.1` ve başlıktaki tarih
satırı; 120 kısıt. Ardından bayraksız bir üretim dosyayı değiştirmedi.

**Hangi şartla alındı.** 4.0.1 açığı kapatan en küçük sürüm (aynı zamanda en
yenisi). 2026-10-31'de yayımlandı, PR anında ≈9 günlük; 14 günden genç olduğu
için yukarıdaki genç sürüm istisnasıyla (K-G2) alındı: kayıt HIGH; 4.0.1
yank'li değil ve PyPI ile OSV'de bilinen kaydı yok (PR anında, 2026-11-09);
üst paketin aralığı izin veriyor; tam CI yeşil şartı PR'da.

**Kural seti ilk kez kilitledi.** `main`'in kural seti `main-koruma`
(2026-11-05) #70'in birleştirilmesini zorunlu "Lint & Test" kontrolü kırmızı
olduğu için engelledi: kural setinin ilk gerçek kilidi. Kod değişikliği
yüzünden değil, yayımlanan bir kayıt yüzünden; yani bir belge PR'ı da bu
yolla kilitlenebilir.
Bypass kullanılmadı. Bu düzeltme birleştirilince #70 kapatılıp yeniden
açılır (#64'ün emsali).

**Ölçüldü (yerel, Windows, depo dışında taze venv, CI'ın kurulum yolu).**
`pip check` temiz; yerel pip-audit kapısı rc 0, yalnız chromadb 0.6.3'ün
ignore listesindeki üç kaydı; oauthlib kaydı 0. Testler 744 + 1 atlanan.
Uygulama headless başladı, `/_stcore/health` "ok" döndü, API anahtarı
istemedi. CI'ın sonucu PR'da.

### Tetikleyicinin üçüncü ateşlenmesi — filelock 4.3.0 ve düzeltmesi olmayan orjson (2026-12-20)

**Ne oldu.** 6E-2 PR13'ün (#93) pip-audit kapısı kod değişikliği yüzünden
değil, yeni yayımlanan kayıtlar yüzünden kırmızıydı (CI notu, doğrulandı):
"taranan 135 paket; 37 kayit, 37 tekil bulgu". Üçü chromadb 0.6.3'ün ignore
listesindeki kayıtları, 30'u filelock 4.2.1'in, 4'ü orjson 3.13.0'ın. Yolun
iki kolu da işledi: filelock'ta düzeltme var, orjson'da yok.

**filelock — hedefli tazeleme.** 30 kayıt, GitHub şiddeti 25 LOW /
5 MODERATE, GHSA yayımı 2026-12-04. 29'u 4.3.0'da, biri (GHSA-386w-3w6q-9c53)
4.2.12'de düzeliyor; hepsini kapatan en küçük sürüm 4.3.0. İki üst paket
istiyor: huggingface-hub 2.2.0 (`filelock>=3.10.0`, tokenizers üzerinden
chromadb) ve cachecontrol 0.14.4'ün `filecache` extra'sı (`filelock>=3.8.0`,
pip-audit üzerinden); üst sınır yok. Komut:

    python .github/scripts/constraints_generate.py --uv <uv 0.12.19> --upgrade-package filelock==4.3.0

Fark yalnız `filelock==4.2.1 → 4.3.0` ve tarih satırı; 120 kısıt. Ardından
bayraksız bir üretim dosyayı değiştirmedi. 4.3.0 2026-11-22'de yayımlandı, PR
anında ≈28 günlük: 14 günlük emsalin üstünde, genç sürüm istisnası
gerekmedi. Yank'li değil; PyPI ve OSV'de kaydı yok (2026-12-20).

**orjson — düzeltme yok, ignore listesi ve gerekçe satırı.** orjson'u
yalnız chromadb istiyor: 0.6.3'te `orjson>=3.9.12`, extra işaretsiz, yani
zorunlu; en yeni chromadb (1.5.9) de aynısını istiyor. Kaldırılamaz, chromadb
yükseltmesi de bir yol değil. Dört kaydın hiçbirinde düzeltme sürümü yok
(GHSA "patched versions" boş, OSV `last_affected: 3.13.0`) ve PyPI'da
3.13.0'dan yeni sürüm yok. Dördü de GitHub'da "unreviewed": şiddet ve CVSS
yok, OSV'nin şiddet alanı da boş.

**Erişilebilirlik — chromadb'nin üçünden farklı, ölçüldü.** chromadb orjson'u
yalnız HTTP istemcisinde (`api/fastapi.py`, `api/async_fastapi.py`,
`api/base_http_client.py`) ve sunucusunda (`server/fastapi`) kullanıyor; bu
depo yalnız `PersistentClient` kuruyor. Ama kurulu kümede orjson'u başka iki
paket içe aktarıyor. fastapi yalnız `ORJSONResponse` için (`src/`'de
kullanılmıyor). **plotly ise varsayılan `"auto"` motoruyla orjson kuruluysa
`orjson.dumps`'ı seçiyor**, ve streamlit'in `st.plotly_chart`'ı figürü
`plotly.io.to_json(figure, validate=False)` ile serileştiriyor
(streamlit 1.67.0, `elements/plotly_chart.py:899`). Dashboard grafikleri
(`ui/app.py`'de beş `st.plotly_chart`) bu yoldan geçiyor. Ölçüldü:
`plotly.io.to_json` bir `px.bar` figüründe `orjson.dumps`'ı iki kez çağırdı,
`option=20` (`OPT_NON_STR_KEYS | OPT_SERIALIZE_NUMPY`, girintisiz, yani
kayıtların sözünü ettiği kompakt serileştirici). Grafiklere giren dizeler
(modül ve durum adları) Jira verisinden türüyor. Yani `dumps` tarafındaki iki
kayıt bu uygulamada erişilebilir; istismar edilebilirlikleri ölçülmedi.
`loads` tarafındaki ikisi için bu depoda yol yok (kaynaktan; çalışma anında
ölçülmedi).

**Azaltma ayrı PR'da (kullanıcı kararı (c), 2026-12-20).**
`plotly.io.json.config.default_engine = "json"` plotly'yi stdlib `json`'a
çevirir ve `orjson.dumps`'ı bu yoldan çıkarır. Kurulu paket değişmez:
pip-audit kayıtları yine raporlar, ignore satırları kalır; değişen gerekçedir
("erişilemez, ölçüldü"). Davranış değişikliği olduğu için kendi testi ve
mutasyonuyla ayrı bir PR'da gelir.

**Azaltma uygulandı (2026-12-21, `guvenlik/orjson-azaltma`; sırası kullanıcı
kararı (a), 2026-12-21).** `ui/app.py` importlardan sonra
`pio.json.config.default_engine = "json"` diyor. plotly'yi `src/` altında
yalnız `ui/app.py` içe aktarıyor (öteki üç sayfa, API, CLI ve servisler hiç);
ayar süreç geneli olduğu için grafiklerin tek yolu kapanıyor. Ölçüldü (plotly
7.2.0, streamlit 1.68.0; `plotly_chart.py:899` yine `plotly.io.to_json`):
genel bakış çizilirken `orjson.dumps` ayarsız 10 çağrı (sahte veride beş grafik
× 2; plotly önce ham nesneyi verir, `TypeError`'da temizleyip yeniden çağırır,
yani grafik başına 1–2 ve veriye bağlı — mock verili Streamlit'te 8), ayarla 0.
Kurulu paket değişmedi; plotly orjson **modülünü** motor ne olursa olsun yine
yüklüyor (`plotly/io/_json.py:107`), yalnız `dumps` çağrısı bu yoldan çıktı.
Bu yüzden ignore satırları kalıyor; değişen, iki `dumps` kaydının gerekçesi.

İki motorun çıktısı bir yerde farklı (ölçüldü): `"json"` motoru tarih
değerlerini sıfır mikrosaniyesiyle yazıyor (`2026-03-02T00:00:00.000000`),
orjson yazmıyor (`2026-03-02T00:00:00`). Aynı an; yalnız haftalık trend
grafiğinin x değerlerinde. Öteki dört grafik anlamca birebir. Kullanıcı kararı
(A), 2026-12-21: fark kabul edildi, grafik kodu değişmedi. Tarayıcıda iki sürüm
yan yana açıldı: plotly.js'in çözdüğü değerler, eksen aralıkları ve eksen
etiketleri aynı. Testleri `tests/test_dashboard_values.py`'nin JSON motoru
bölümünde: motor `"json"`; çizimde `dumps` 0 ve beş grafik; her grafik orjson
motoruyla anlamca aynı, tek adlı istisna sıfır mikrosaniye eki ve yeri
(`{"weekly": 4}`) sabit; plotly'yi içe aktaran `src` modülleri tam olarak
`{ui/app.py}` — başka bir sayfaya grafik eklenirse bu bekçi kırmızıya döner ve
ayarın yeri yeniden düşünülür. Mutasyonlar 11/11.

**Ölçüldü (yerel, Windows, Python 3.11.9, depo dışında taze venv, CI'ın
kurulum yolu).** `pip check` temiz; filelock 4.3.0, orjson 3.13.0. Yerel
pip-audit kapısı rc 0: "taranan 136 paket; 7 kayit, 7 tekil bulgu", yani
chromadb'nin üçü ve orjson'un dördü, hepsi ignore listesinde; filelock kaydı
0. Eşitlik bilinen Windows farkıyla (kısıtsız colorama ve tzdata, kurulmayan
uvloop). Yukarıdaki `orjson.dumps` ölçümü bu venv'de de aynı (iki çağrı,
`option=20`). Testler 1106 + 1 atlanan + 6 xfail. CI'ın sonucu PR'da.

| Borç | İşaret |
|---|---|
| **CVE-2026-111182** (GHSA-8w9h-qcf8-jg86, PYSEC-2026-4403), şiddet yok (GitHub "unreviewed") — `orjson.loads()` nesne anahtarlarını 64-bit hash'le önbelleğe alıyor ve çakışmada dizeleri karşılaştırmıyor; çakışan bir anahtar değeri yanlış alana yazdırabilir (CWE-328). 2.0.10–3.13.0, düzeltme yok. orjson'u chromadb 0.6.3 zorunlu olarak istiyor. Bu depoda `loads` yolu yok (kaynaktan) | Tetikleyici: **düzeltme yayımlanınca hedefli tazelemeyle (`--upgrade-package orjson==<sürüm>`) kaldırılır; her sürümden önce kontrol edilir** |
| **CVE-2026-111186** (GHSA-gxwc-9pfr-x84p, PYSEC-2026-4404), şiddet yok (GitHub "unreviewed") — `orjson.dumps()` bir listeyi ya da tuple'ı varsayılan kompakt biçimde yazarken dizeler sonraki sayılara ayrılan yeri tüketebiliyor ve sayılar sınır denetimi olmadan yazılıyor (CWE-122). 3.12.0 ve 3.13.0, düzeltme yok. orjson'u chromadb 0.6.3 zorunlu olarak istiyor. Bu depoda **erişilemez (ölçüldü, 2026-12-21)**: dashboard grafikleri plotly'nin `"json"` motoruyla yazılıyor, çizimde `orjson.dumps` çağrısı 0 (`ui/app.py`; testi `tests/test_dashboard_values.py`). 2026-12-20'de erişilebilirdi (ölçüldü: grafikler `orjson.dumps`'ı kompakt biçimde çağırıyordu) | Tetikleyici: **düzeltme yayımlanınca hedefli tazelemeyle (`--upgrade-package orjson==<sürüm>`) kaldırılır; her sürümden önce kontrol edilir** |
| **CVE-2026-111189** (GHSA-xx49-6mph-j9xm, PYSEC-2026-4405), şiddet yok (GitHub "unreviewed") — `orjson.loads()` C-bitişik bir `memoryview`'un bırakılıp bırakılmadığına bakmıyor; bırakılmış bir görünüm serbest belleği okutuyor (CWE-416). 3.5.0–3.13.0, düzeltme yok. orjson'u chromadb 0.6.3 zorunlu olarak istiyor. Bu depoda `loads` yolu yok (kaynaktan) | Tetikleyici: **düzeltme yayımlanınca hedefli tazelemeyle (`--upgrade-package orjson==<sürüm>`) kaldırılır; her sürümden önce kontrol edilir** |
| **CVE-2026-120506** (GHSA-x24x-6cph-g679, PYSEC-2026-4406), şiddet yok (GitHub "unreviewed") — `orjson.dumps()` iç içe dizileri kompakt biçimde yazarken kapanış parantezleri çıktı tamponunun dışına yazılabiliyor (heap bozulması). 3.8.4–3.8.9 ve 3.10.6–3.13.0, düzeltme yok. orjson'u chromadb 0.6.3 zorunlu olarak istiyor. Bu depoda **erişilemez (ölçüldü, 2026-12-21)**, yukarıdaki dumps kaydıyla aynı yol ve aynı azaltma. 2026-12-20'de erişilebilirdi (ölçüldü) | Tetikleyici: **düzeltme yayımlanınca hedefli tazelemeyle (`--upgrade-package orjson==<sürüm>`) kaldırılır; her sürümden önce kontrol edilir** |
| ~~orjson'un `dumps` yolu dashboard'da açık: plotly'nin `"auto"` motoru orjson'u seçiyor. Azaltma: uygulama girişinde `plotly.io.json.config.default_engine = "json"`, testi ve mutasyonuyla; ignore satırları kalır, gerekçe "erişilemez (ölçüldü)"ye döner~~ | **Kapandı (`guvenlik/orjson-azaltma`, 2026-12-21;** kullanıcı kararları (c) 2026-12-20, sıra (a) ve tarih farkı (A) 2026-12-21). Ayar `ui/app.py`'de, dört testi ve 11 mutasyonuyla; çizimde `orjson.dumps` 0 (ölçüldü). Ignore satırları kaldı; iki `dumps` kaydının gerekçesi "erişilemez (ölçüldü)" |
| ~~v1.0 orjson 3.13.0 ile çıkarsa düzeltmesiz dört kayıt sürüm notlarına girer, her birinin bu depodaki erişilebilirliğiyle (chromadb'nin üç kaydı gibi, 6D-5 emsali)~~ — **Kapandı (Faz 7b-3, `2285a19`, 2026-12-26):** `CHANGELOG.md` ve sürüm notu yazıldı, o gün düzeltme hâlâ yoktu | ~~**Faz 7**, tetikleyici: **v1.0'ın `CHANGELOG.md`'si ve GitHub Release notu yazıldığında**; kayıtlar o güne kadar kapandıysa satır silinir~~ |

### Tetikleyicinin dördüncü ateşlenmesi — düzeltmesi olmayan pillow (2026-12-22)

**Ne oldu.** 6E-2 PR16'nın push öncesi yerel kapısı, bağımlılığa dokunmayan
bir dalda kırmızıya döndü: yeni bulgu `pillow==13.0.0`, CVE-2026-137940
(GHSA-rr9w-vmjp-9cg9). Kayıt GitHub'da 2026-12-22T00:26Z'de yayımlandı; aynı
kapı kayıttan önce yeşildi. pillow `main`'in kısıt dosyasında da olduğu için
açık her PR'ı etkiler; bu yüzden ayrı ve önce gelen bir PR (kullanıcı kararı
1a, 2026-12-22).

**Kayıt.** "reviewed", MODERATE (CVSS 4.0: 5.7), CWE-190. `PIL.ImageMath`'in
tamsayı bölme ve mod işlemleri sıfıra bölmeyi denetliyor, `INT32_MIN / -1`'i
denetlemiyor; işlem donanım istisnası veriyor ve süreç çöküyor. Etkilenen
sürümler 13.0.0 ve öncesi. Düzeltme sürümü yok, PyPI'da 13.0.0'dan yeni sürüm
yok (2026-12-22).

**Kim istiyor.** Yalnız streamlit (1.68.0: `pillow<14,>=9.2.0`, extra
işaretsiz, yani zorunlu). Kaldırılamaz. Üst sınır `<14` olduğu için 13.x'te
gelecek bir düzeltme streamlit yükseltmesi gerektirmez.

**Erişilebilirlik — erişilemez (ölçüldü, 2026-12-22).** `src/` PIL'i içe
aktarmıyor ve kullanıcıdan görsel almıyor. Kurulu Python kodunda
`ImageMath`'i içe aktaran modül yok, PIL'in kendisi dahil (metin araması,
taze venv). Çalışma anı: Streamlit 127.0.0.1'de, depo dışı mock veriyle,
`PIL.ImageMath` ve C modülü `PIL._imagingmath`'in içe aktarımını, `lambda_eval`,
`unsafe_eval`, `binop` ve `unop` çağrılarını sayan bir casusla açıldı.
Genel bakış (beş grafik), Analiz, Buglar ve Ayarlar gezildi: `PIL.Image`
yüklü, iki modülün içe aktarımı **0**, çağrı **0**. Pozitif kontrol: aynı
casus, `ImageMath.lambda_eval`'i bilerek çağıran bir süreçte içe aktarımı ve
çağrıları saydı. LLM ve Jira çağrısı yapılmadı.

| Borç | İşaret |
|---|---|
| **CVE-2026-137940** (GHSA-rr9w-vmjp-9cg9), MODERATE — `PIL.ImageMath`'in tamsayı bölme ve mod işlemleri `INT32_MIN / -1`'de donanım istisnası veriyor; hazırlanmış bir TIFF'ten gelen `I` kipli görüntü süreci çökertebilir (CWE-190). 13.0.0 ve öncesi, düzeltme yok. pillow'u streamlit zorunlu olarak istiyor (`<14,>=9.2.0`). Bu depoda **erişilemez (ölçüldü, 2026-12-22)**: dört sayfa açılırken `ImageMath` hiç içe aktarılmıyor, çağrı 0 | Tetikleyici: **düzeltme yayımlanınca hedefli tazelemeyle (`--upgrade-package pillow==<sürüm>`) kaldırılır; her sürümden önce kontrol edilir** |
| ~~v1.0 pillow 13.0.0 ile çıkarsa düzeltmesiz kayıt sürüm notlarına girer, bu depodaki erişilebilirliğiyle (chromadb ve orjson gibi, 6D-5 emsali)~~ — **Kapandı (Faz 7b-3, `2285a19`, 2026-12-26):** `CHANGELOG.md` ve sürüm notu yazıldı, o gün düzeltme hâlâ yoktu | ~~**Faz 7**, tetikleyici: **v1.0'ın `CHANGELOG.md`'si ve GitHub Release notu yazıldığında**; kayıt o güne kadar kapandıysa satır silinir~~ |

---

## Faz 6D-7a eki — commit e-posta bekçisi

**Where:** [`.github/scripts/commit_email_check.py`](../.github/scripts/commit_email_check.py),
[`.github/workflows/commit-checks.yml`](../.github/workflows/commit-checks.yml),
[`tests/test_commit_email_check.py`](../tests/test_commit_email_check.py),
[`tests/test_commit_checks_workflow.py`](../tests/test_commit_checks_workflow.py),
[`CONTRIBUTING.md`](../CONTRIBUTING.md) ("Commit e-postası")

**Ne yapıldı.** ROADMAP'teki 6D-7 maddesinin e-posta yarısı. Yeni iş akışı
her PR'da ve `main`'e her push'ta, olayın aralığındaki commit'lerin yazar ve
committer adresini denetliyor: PR'da `base.sha..head.sha`, push'ta
`before..after`. Kırmızıda yalnız commit hash'i ve alan basılır. Gizli bilgi
taraması 6D-7b'de, ayrı bir PR'da.

**Kararlar (kullanıcı, 2026-10-16).** İki PR, önce e-posta (K1). İzin verilen
adresler: genel noreply deseni ve tam olarak `noreply@github.com`; depoda
kullanıcı ID'si sabitlenmiyor (K2). Yer: yeni `commit-checks.yml`, bu PR'da
tek job (K4). 40 sıfırlı uç, depoda olmayan uç ve boş aralık kırmızı (K5).
Kırmızı CI'da gözlenmedi: yerelde test verisiyle ve mutasyonlarla gösterildi,
taslak ölçüm PR'ı açılmadı (K8).

**Neden yalnız aralık.** 6D-7 keşfi (2026-10-16, depo dışında) bekçinin
kuralını `main`'in bütün geçmişine uyguladı: 247 commit (48 merge), 176'sı
kırmızı, hepsi "yazar+committer"; en eskisi kök commit `d13e067`, en yenisi
`d20391c` (2026-10-11). Yalnız PR ref'lerinde duran 19 commit'ten 10'u daha
kırmızı (#1, #2, #3, #38, #47). Aralıksız bir bekçi ilk koşuda kırmızı verir
ve geçmiş yeniden yazılmadıkça hiç yeşile dönemez. Genel desen ile tam bir
adres listesi bu geçmişte aynı sonucu veriyor; seçim yalnız gelecek için.

**Bulgu: `--no-mailmap` ikinci kat.** git 2.51.2'de `.mailmap`, `%ae`/`%ce`'yi
değiştirmiyor — ne varsayılanda ne `--use-mailmap` ile; yalnız `%aE`/`%cE`'yi
(izole yapılandırmayla ölçüldü). Bayrağı kaldıran mutasyon bu yüzden hayatta
kalıyor; asıl güvence biçim, ve `.mailmap` testi biçimi `%aE`/`%cE`'ye çeviren
mutasyonda kırmızı. Bayrak, biçim bir gün değişirse diye duruyor.

**Beyan edilmiş kör noktalar.** (1) PR açılmayan bir dal hiç denetlenmez:
iş akışı yalnız PR'da ve `main` push'unda koşuyor, ve dalın ilk push'unda
commit zaten herkese açık. (2) Kimlik denetimi yok: başka birinin noreply
adresi de geçer; amaç gizlilik.

| Borç | İşaret |
|---|---|
| ~~Etiketler denetlenmiyor: etiket push'u iş akışını tetiklemiyor, tagger adresine bakılmıyor. Depoda bugün etiket yok~~ — **Kapandı (karar 2a, Faz 7b-3, 2026-12-26):** denetim eklenmez; etiketi kullanıcı GitHub'ın Release sayfasından oluşturur, `CONTRIBUTING.md` yerelden `git tag -a`'yı yasaklar | ~~Tetikleyici: **ilk etiket** — Faz 7'nin `v1.0.0`'ı (ROADMAP Faz 7)~~ |
| Bekçi tespit eder, önlemez: commit GitHub'a ulaştıktan sonra koşuyor, ve `refs/pull/*` kapatılan ya da merge edilmeyen PR'ların commit'lerini de kalıcı tutuyor; kırmızıyı düzeltmek eski commit'i silmez | Karar kaydı (kullanıcı, 2026-10-12: geçmiş yeniden yazılmaz); önleme yerel `user.email`'de. Tetikleyici: **bekçinin GitHub'daki ilk gerçek kırmızısı** — önlemenin yeterliliği o gün yeniden tartılır |

---

## Faz 6D-7b eki — gizli bilgi taraması

**Where:** [`.github/workflows/commit-checks.yml`](../.github/workflows/commit-checks.yml)
(job "Secret scan"), [`.gitleaks.toml`](../.gitleaks.toml),
[`.github/scripts/scan_range.py`](../.github/scripts/scan_range.py),
[`tests/test_gitleaks_config.py`](../tests/test_gitleaks_config.py),
[`tests/test_secret_scan_workflow.py`](../tests/test_secret_scan_workflow.py),
[`tests/test_scan_range.py`](../tests/test_scan_range.py),
[`CONTRIBUTING.md`](../CONTRIBUTING.md) ("Gizli bilgi taraması")

**Ne yapıldı.** ROADMAP'teki 6D-7 maddesinin ikinci yarısı. Her PR'da ve
`main`'e her push'ta, olayın aralığındaki commit'ler gitleaks ile taranıyor;
aralık 6D-7a'nın bekçisinin işlevleriyle hesaplanıyor (aynı aralık, aynı
kenar durumlar, ve boş ya da hesaplanamayan aralık burada da kırmızı). Bulguda
yalnız kural, dosya:satır ve commit basılır. Taramadan önce bir pozitif
kontrol, çalışma anında üretilen sahte bir token'ı geçici bir depoda bulmak
zorunda.

**Kararlar.** Kullanıcı, 2026-10-18: gitleaks ikilisi, sürüm 8.30.1, linux_x64
arşivinin sha256'sı iş akışında sabit — yayıncının `checksums.txt`'si ve
release API digest'iyle aynı; gitleaks-action ve trufflehog kullanılmıyor
(K3). Mevcut üç yanlış alarm için `.gitleaks.toml`'da dar izin listesi;
README'ye ve testlere dokunulmadı (K7). Kullanıcı, 2026-10-16: iki PR (K1),
`commit-checks.yml`'de ikinci job (K4), boş ya da hesaplanamayan aralık
kırmızı (K5), kırmızı CI'da değil yerelde gösterilir ve CI'da her koşuda
pozitif kontrol var (K8).

**Bulgu: keşifteki izin listesi "dar" değildi.** 6D-7 keşfinin denediği
dosyada (2026-10-16, depo dışında) her `[[allowlists]]` kural, yol ve biçim
regex'i taşıyordu, ama `condition` yoktu — ve gitleaks'in varsayılanı
**"OR"**. O dosyayla bir bulgu yol ya da biçimden **biri** tutunca susuyordu:
yol tek başına bütün dosyayı, biçim tek başına bütün depoyu kör ederdi. Bu
PR'da her izin listesi `condition = "AND"` taşıyor; üçü birden tutmadıkça
bulgu susmuyor. Ölçüm (gitleaks 8.30.1, 2026-10-18, geçici depo, çalışma
anında üretilen iki sahte değer — biri izinli yolda ama biçimsiz, öteki
biçimli ama başka bir yolda): keşif dosyasıyla **0** bulgu, `AND`'li
dosyayla **2**, varsayılan yapılandırmayla **2**. Geçmişte (`main`, bu dal ve
62 PR ref'i): yeni yapılandırmayla **0**,
yapılandırmasız **3** — keşfin bulduğu aynı üç (`generic-api-key` iki test
dosyasında, `curl-auth-header` README'de). `tests/test_gitleaks_config.py`
`AND`'i ve yalnız `paths` taşıyan bir listenin yokluğunu tutuyor.
*2026-12-26:* `curl-auth-header` listesinin yolu `README.tr.md`'yi de kapsıyor;
ayrıntı "Faz 7b-2"de.

**Neden `-v` ve SARIF yok.** Keşif, gitleaks'in `-v` çıktısının ve SARIF
raporunun yazar e-postasını bastığını ölçtü; geçmişteki commit'lerin bir
kısmı kişisel bir adres taşıyor (6D-7a eki). Rapor bu yüzden yalnız dört
alanı basan bir şablonla yazılıyor, ve iş akışı testi `-v`'yi, JSON/SARIF/CSV
raporunu, artifact'ı ve PR yorumunu kırmızı sayıyor.

**Beyan edilmiş kör noktalar.** (1) Satır içi `gitleaks:allow` yorumu ve bir
`.gitleaksignore` dosyası gitleaks'te varsayılan olarak geçerli: bir commit
kendi bulgusunu `.gitleaks.toml`'a dokunmadan susturabilir. Bugün depoda
ikisi de yok; tarama `--ignore-gitleaks-allow` ile koşmuyor. (2) PR açılmayan
bir dal hiç taranmaz (6D-7a ekiyle aynı). (3) Tarama tespit eder, önlemez:
koştuğunda commit zaten GitHub'da; gerçek bir bulguda tek düzeltme anahtarı
iptal edip yenilemek (`CONTRIBUTING.md`). GitHub'ın Push protection'ı
(2026-10-11'de açıldı) bilinen sağlayıcı biçimlerinde push'u önceden
durdurur; bu tarama onun yerine geçmiyor.

| Borç | İşaret |
|---|---|
| gitleaks pini (sürüm + sha256) elle güncelleniyor: Dependabot iş akışındaki bir indirme URL'sini görmüyor. *2026-12-25:* 8.30.1 hâlâ en yeni sürüm | Tetikleyici: **her sürümden önceki tazeleme** (kısıt dosyasıyla aynı kadans) ya da **bir gitleaks güvenlik bildirimi**. Güncelleme: yeni sürümün `checksums.txt` satırı ve release API digest'i karşılaştırılır, ikisi tek satırda değişir |

---

## Faz 6D-7 eki — K6: `main` kural seti

**Where:** GitHub'da depo ayarı, Settings → Rules → Rulesets → "main-koruma"
(depoda dosyası yok); [`CONTRIBUTING.md`](../CONTRIBUTING.md) ("main koruması")

**Ne yapıldı.** 6D-7'nin iki bekçisi ve "Lint & Test" artık merge'ü
kilitliyor: `main`'e yalnız PR'la girilir ve üç kontrol yeşil olmadan PR
merge edilemez. Karar K6(a), kullanıcı, 2026-11-05; kural setini kullanıcı
GitHub arayüzünde kurdu.

**Ayarlar.** 2026-11-05'te kimlik doğrulamasız API ile okundu
(`GET /repos/mcan-k/defect-risk-analyzer/rules/branches/main` ve
`GET /repos/mcan-k/defect-risk-analyzer/rulesets/26599287`):

- ad "main-koruma", id 26599287, oluşturma 2026-11-05T08:57:20Z, enforcement
  `active`, hedef varsayılan dal (`~DEFAULT_BRANCH`);
- `deletion` ve `non_fast_forward`: `main` silinemez, force-push edilemez;
- `pull_request`: gerekli onay 0; merge, squash ve rebase açık. Yanıtta
  `require_extra_approval_for_unattributed_changes: true` da görünüyor
  (arayüzün varsayılanı); #68'in merge'ünde onay istenmedi;
- `required_status_checks`: "Lint & Test", "Commit e-mail check", "Secret
  scan"; üçünde de `integration_id` 15368 — GitHub Actions
  (`GET /apps/github-actions` ile doğrulandı); `strict` kapalı, yani PR
  dalının `main`'e göre güncel olması gerekmiyor;
- bypass: Repository admin, yalnız PR'da ("Allow for pull requests only").
  Kaynak: arayüzde kullanıcıyla birlikte görüldü; kimlik doğrulamasız API
  `bypass_actors` alanını döndürmüyor.

**Neden yalnız bu üçü.** "chromadb 1.x watch" yalnız belirli yollara dokunan
PR'larda koşar (`paths`), ve "Analyze PR Risk" bir karar değil bilgi raporudur
— bot PR'larında `if` ile atlanır. Zorunlu tutulsalar, koşmadıkları PR'larda
merge sonsuza dek beklerdi.

**İlk gerçek kullanım: #68** (Dependabot, 2026-11-05T09:22:55Z, "Create a
merge commit"). Merge kutusunda üç kontrol "Required" ve yeşildi (kullanıcının
gözlemi). Merge'ün `main` push'unda üçü de yeşil; annotation'lar: "2 commit,
hepsi noreply (push da9a43d..36b9adb)" ve "0 bulgu, 2 commit tarandi (push
da9a43d..36b9adb)".

**Beyan edilmiş kör nokta.** Kural seti depoda değil, GitHub'ın ayarlarında:
değişikliği PR'dan geçmez ve hiçbir test onu görmez. Bu kayıt 2026-11-05'teki
durumu tutar.

| Borç | İşaret |
|---|---|
| Zorunlu kontrollerin adları kural setinde yazılı (iş akışlarındaki job `name:` alanları). Bir job'un adı değişirse eski ad bir daha raporlanmaz ve merge kilitlenir (GitHub'ın davranışı; bu depoda ölçülmedi) | Tetikleyici: **zorunlu üç job'dan birinin adının değişmesi** — kural seti aynı PR'da güncellenir ve PR gövdesine yazılır |
| Bypass'ın kullanımı hiçbir yerde kendiliğinden kaydedilmiyor | Kural: her kullanım PR'da gerekçesiyle yazılır. Tetikleyici: **bypass'ın ilk kullanımı** |

---

## Doğrudan `numpy` pini — 6E-1 taraması

**Where:** [`requirements.txt`](../requirements.txt) (`numpy==2.4.6`)

Kullanıcının devir belgesindeki Faz 7 kuyruğunda "kullanılmayan doğrudan
pinler (numpy, pytest-cov)" maddesi vardı. 6E-1 taramasına kadar bu
maddenin depoda kaydı yoktu.

**Ölçüldü (2026-11-10):**
- **`src/` ve `tests/` altında `numpy` import eden dosya 0.**
- numpy dolaylı olarak yine de kuruluyor. Kurulu paketlerin bildirdiği
  gereksinimler: `chromadb` (`numpy>=1.22.5`), `pandas` (`numpy>=2.0.2`,
  Python < 3.14) ve `onnxruntime` (`numpy>=1.21.6`).
- Doğrudan pin olduğu için `.github/constraints/ci-linux-py311.txt`'te yok;
  üreteç doğrudan pinleri dışarıda bırakıyor.

**pytest-cov bu kayda girmiyor.** Kullanılmıyor değil, bilerek elle
kullanılıyor ("ROADMAP Faz 3'te olup Faz 3'e alınmayanlar", kapsam rozeti
maddesi). 6E keşfi 2026-11-09'da onunla ölçüm yaptı.

| Borç | İşaret |
|---|---|
| ~~`numpy` doğrudan pinli ama depo onu hiç import etmiyor. Pin, aslında dolaylı olan bir paketin sürümünü elle tutuyor ve Dependabot onu ayrıca güncelliyor (#28, `numpy-2.4.6`). Kaldırılırsa numpy'nin kısıt dosyasına dolaylı paket olarak gireceği bir çıkarım, ölçülmedi; dosya yeniden üretilmeli ve eşitlik kontrolü yeniden ölçülmeli~~ | **Kapandı (Faz 7a, `514c756`, 2026-12-25).** Çıkarım doğrulandı: pin kalkınca numpy kısıt dosyasına aynı sürümle (2.4.6) girdi, başka sürüm değişmedi; 133 = 120 kısıt + 13 doğrudan pin |

---

## `component_classifier` kusurları — 6E-2b testleriyle belgelendi

**Where:** [`component_classifier.py`](../src/defect_risk_analyzer/component_classifier.py)
(`classify_component`),
testler: [`tests/test_component_classifier.py`](../tests/test_component_classifier.py)

`classify_component`, Jira'nın bileşen alanını boş bıraktığı bug'a anahtar
kelimelerle bir bileşen tahmin ediyor. `core/scoring.py` her bug'ı bu alana
göre grupluyor. Yanlış tahmin, bug'ı başka bir modülün risk skoruna taşır.

Aşağıdaki kusurlar 6E keşfinde (2026-11-09) ve 6E-2b'de (2026-11-11) ölçüldü.
Hepsi testlerde `xfail(strict=True)` olarak duruyor. Beklenen değer doğru
bileşen; düzeltme geldiğinde test XPASS verir ve strict onu kırmızıya
çevirir. Düzeltme ayrı bir PR'da, tam süreçle (K-E3); docstring'e o PR'a
kadar dokunulmuyor.

*6E-2 PR4 (2026-11-11):* ilk üç satır kapandı, 9 xfail işareti kalktı.
- Kural: kelime + en çok bir çekim eki, İ/I/ı katlaması (`7f47a81`).
- Türetme biçimleri için ölçülmüş altı kelime (`6b91f99`).
- Kullanıcı kararları S1–S6.
- Son üç satır yeni kuralın bilinen sınırları.

*6E-2 PR4b (2026-11-12):* PR4'ün ölçtüğü fiil biçimi gerilemesi ve ASCII
kopyası olmayan üç anahtar bu PR'da kapandı (kullanıcı kararları, 2026-11-11).
- `VERB_STEMS`: 17 dar kök, kelime başında önek; yalnız anahtarın eşleşmediği
  kelimede sayılıyor (`9af9371`). Her kök tek başına ölçüldü.
- `iki faktor`, `baglanti havuzu`, `tarih araligi` (`3bb8293`).
- Kabul ölçütü: 27e45db'nin doğru bulduğu hiçbir fiil biçimi yanlış
  kalmadı; eklenen kök ve kelimeler yeni yanlış eşleşme getirmedi (bozulan
  0). Ölçüt dışında kalan 15 denetim fiil değil; aşağıda, "türetme" satırında.

*6E-2 PR4c (2026-11-13):* PR4 gerilemesinin kalanı kapandı (kullanıcı kararı,
2026-11-12: gerilemenin tamamı düzelir, yalnız fiil biçimleri değil).
- Fiil olmayan dört türetme anahtar oldu: `bankacılık`, `bankacilik`,
  `ödemeli`, `odemeli`, `grafiksel`, `slowly` (`80ddf41`). Her biri tek
  başına ölçüldü.
- Kalıcı kabul ölçütü (kullanıcı, 2026-11-12): eski kuralın (27e45db) doğru
  bulduğu hiçbir girdi yanlışa dönmez. Ölçüldü: 0.
- İki bilinçli istisna (kullanıcı kararı, 2026-11-13): `ödemeli` ve `slowly`
  aynı kelimenin başka anlamını da yakalıyor. Aşağıda, "anlam çakışması"
  satırında.
- Not, 1. aşama raporunun bir iddiası: E'nin K-e'de `"Authorization fails…"`,
  `"User cannot authenticate"`, `"Slower after update"`i kaybettirdiği. Bu,
  kural commit'i `7f47a81` için doğruydu (K-e 20/25). PR4'ün son commit'i
  `6b91f99` bu üç biçimi anahtar olarak ekledi (S2(b)); K-e 23/25, kayıp 0.
  Ölçüm farklı değildi, PR4'ün son hâli farklıydı.

| Borç | İşaret |
|---|---|
| ~~**Büyük harfli Türkçe İ eşleşmiyor.** Metin `str.lower()` ile küçültülüyor ve `"İ".lower()` `"i"` + U+0307 (birleştirici üst nokta) veriyor. Bu yüzden `"GİRİŞ YAPILAMIYOR"` ve `"ŞİFRE sıfırlanamıyor"` `"giriş"` / `"şifre"` ile eşleşmiyor ve "Genel" dönüyor; doğrusu Authentication. `casefold()` da aynı sonucu veriyor. Türkçe arayüzün birincil dili ve büyük harfli başlık yazmak Jira'da yaygın — bu son cümle bir çıkarım~~ | **Kapandı (6E-2 PR4, `7f47a81`, 2026-11-11).** Metin ve anahtar aynı fonksiyonla küçülüyor; İ, I, ı, i hepsi "i". Aynı kökten bir kusur daha kapandı, keşifte ölçülmüştü, xfail'i yoktu: noktasız büyük I. `"ÇIKIŞ"` → `"çikiş"`, ne `"çıkış"` ne `"cikis"` ile eşleşiyordu. `"İADE"` de düşüyordu. Testler: `test_turkish_uppercase_is_recognised` (2), `test_turkish_capitals_with_suffixes_are_recognised` (10; ÇIKIŞ ve İADE dahil) |
| ~~**Kelime parçası eşleşmesi.** Üç karakterden uzun anahtar kelimeler kelimenin içinde de eşleşiyor (`text.count(keyword)`). Ölçülen yanlış sonuçlar: `"Author …"` → Authentication (`auth`), `"Parameter …"` → Payment (`para`), `"Restart …"` → Backend API (`rest`); üçünün de doğrusu "Genel". 218 anahtar kelimenin 4'ü tek başına verildiğinde de başka bileşene düşüyor (yoklama, 2026-11-11): `performans` ve `performance` → Frontend (`form`); `şifreleme` ve `sifreleme` → Authentication (`şifre`/`sifre`). Bunlar 1–1 eşitlik ve sözlük sırası önce gelen bileşeni seçiyor~~ | **Kapandı (6E-2 PR4, `7f47a81`, 2026-11-11).** Anahtar tam kelime olarak eşleşiyor; ardından en çok bir Türkçe çekim zinciri ya da İngilizce -s/-es/-d/-ed/-ing gelebiliyor. Başka bir bileşenin daha uzun eşleşmesinin içindeki eşleşme sayılmıyor. Bu, `"SQL injection in search query"`yi de Database'ten Security'ye taşıdı. Eski kuralın tesadüfen doğru bulduğu ekli biçimler, kural değişmeden önce yazılan bekçilerle korunuyor (`063fd0e`). Testler: önceki 7 xfail, Türkçe ve İngilizce kelime parçaları (10), bekçiler (37) |
| ~~**Docstring koddan farklı.** Modül yorumu "First match wins (ordered by specificity)", `classify_component` docstring'i "Returns the first matching component" diyor. Kod ise en yüksek skoru seçiyor (`max(scores, key=scores.get)`); eşitlikte `COMPONENT_KEYWORDS`'te önce gelen kazanıyor. Testler kodun bugünkü kuralını sabitliyor: `test_highest_score_wins_over_first_match`, `test_a_tie_goes_to_the_component_listed_first`; bileşen sırası da sabitlendi. Sözlük sırası eşitlikleri belirlediği için yukarıdaki dört çakışmanın da nedeni~~ | **Kapandı (6E-2 PR4, `7f47a81`, 2026-11-11).** Kodun kuralı korundu (kullanıcı kararı S3(a)); modül yorumu ve docstring artık "en yüksek skor, eşitlikte sözlük sırası" diyor. Keşifte ölçüldü: docstring'in tarif ettiği ilk-eşleşme kuralı, bugün geçen 29 testten 3'ünü ve örnek verideki 40 kayıttan 8'ini bozuyordu |
| **Yeni kuralın bilinen yanlışı: "Formula".** Çekim zinciri ek sırasını biliyor, hangi kökün hangi eki aldığını (ünlü uyumu) bilmiyor. Bu yüzden `"Formula returns wrong value"`yı `form` + iyelik `u` + hâl `la` diye okuyor ve Frontend veriyor; doğrusu "Genel". Eski kural da Frontend veriyordu (`form` alt dizisi), yani bu bir gerileme değil, düzelmeyen bir yanlış. Aynı mekanizma `"filtrele"` + `m` + `e` biçimini de çekim sayıyor (S2(b) ölçümü). *6E-2 PR4b keşfi (2026-11-12):* aynı aileden bir yanlış daha: ASCII yazılmış `"Animasyon yavasca kayboluyor"` → Performance; kural `"yavasca"`yı `yavas` + hâl eki `ca` diye okuyor (Türkçe yazımda `"ça"` hâl listesinde yok, özgün başlık Genel). Eski kural da Performance veriyordu. Testi yok: bilinen bir yanlışı doğruymuş gibi sabitlememek için | **v1.1** — bilinen sınır (kullanıcı kararı, 2026-11-11). Tetikleyici: sınıflandırıcıya ünlü uyumu ya da sözlük tabanlı bir köke ayırma girdiğinde |
| *Yine daraldı (6E-2 PR4c, `80ddf41`, 2026-11-13): gerileme olan türetmeler de kapandı; satır artık yalnız gerileme olmayanları tutuyor.* `"Bankacılık"`, `"Grafiksel"`, `"Ödemeli"`, `"slowly"` ayrı anahtar oldu (`bankacılık`, `bankacilik`, `grafiksel`, `ödemeli`, `odemeli`, `slowly`). Kanıt, keşif korpuslarında ölçüldü: K-f 214 → 230 (/260; 15 gerileme denetiminin hepsi ve eski kuralda da yanlış olan `"GRAFİKSEL"`), 27e45db'nin doğru bulduğu girdilerden HEAD'de yanlış olan 0. **Kalan, gerileme olmayanlar:** yumuşama `"Önbelleğe alınmıyor"`, `"Hesabım kilitlendi"` (eski kuralda da Genel) ve eski kuralın da yakalamadığı fiil kökleri `şifrelen-`, `tıkla-`, `doğrula-`, `hatırlat-`. *Daraldı (6E-2 PR4b, `9af9371`, 2026-11-12): fiil biçimleri kapandı, satır artık yalnız fiil olmayan türetmeleri ve yumuşamayı tutuyor.* Fiil biçimleri: `VERB_STEMS`'teki 17 kök (`yavaşl`, `filtrele`, `filtreliyor`, `raporla`, `raporluyor`, `faturala`, `mesajlaş`, `stokla`, `sayfala`, `uyarıl`, `önbellekl`, `authoriz`, `transferre`, `transferring` ve ASCII kopyaları) 27e45db'nin doğru bulduğu her fiil biçimini (keşif korpusu K-f, 100 denetim) geri getirdi; bozulan girdi 0. Ölçülüp reddedilenler (yeni yanlış getirir): `filtrel` (`"Filtreli kahve"` → Reporting), `raporl` (`"Raporlu personel"`), `transferr` (`"Transferrin"`). Gerileme olmadığı için eklenmeyenler (eski kural da yakalamıyordu ya da yanlış bileşen veriyordu; tek başına ölçüldü, bozduğu 0): `şifrelen-` (`"şifrelenmemiş"` → Security; eski kural Authentication), `tıkla-`, `doğrula-`, `hatırlat-`. ~~**Kalan, ölçüldü (HEAD `3bb8293`):** fiil olmayan türetmeler `"Bankacılık"` (Payment), `"Grafiksel"` (Reporting), `"Ödemeli"` (Payment), `"slowly"` (Performance) eski kuralda doğru, şimdi Genel (K-f'de 15 denetim);~~ (PR4c'de kapandı, yukarıda) yumuşama `"Önbelleğe"`, `"Hesabım kilitlendi"` eski kuralda da Genel. Satırın ilk hâli: **Türetme ve fiil biçimleri anahtara ulaşmıyor.** Kural yalnız çekim ekini kabul ediyor; türetme ve fiil ekleri (-leme, -la-, -dı, -lık, -ıyor) bilerek dışarıda. Dışarıda tutulmalarının nedeni şu: kabul edilseler `"tutarsız"` → Payment, `"Depolama"` → Inventory gibi kelime parçası yanlışları geri gelir. Eski alt dizi kuralı bu biçimleri tesadüfen yakalıyordu. Ölçülüp kelime olarak eklenenler (S2(b), `6b91f99`): `filtreleme`, `yavaşladı`, `yavasladi`, `authorization`, `authenticate`, `slower`; her biri tek başına ölçüldü, bozduğu girdi 0. Eklenmeyenler: `"yavaşla"` hiçbir girdiyi kurtarmıyor; `"filtrele"` yalnız yukarıdaki sahte ayrıştırmayla kurtarıyor; İngilizce `-er` genel olarak eklenmedi, `"Reporter"`ı Reporting'e geri götürürdü. Hâlâ "Genel"e düşenler (ölçüldü, HEAD `6b91f99`): `"Uygulama yavaşlıyor"` ve `"Liste filtrelenmiyor"` (eski kuralda Performance ve Reporting), `"Hesabım kilitlendi"` (p→b yumuşaması; eski kuralda da Genel) | Fiil biçimleri: **kapandı (6E-2 PR4b, `9af9371`, 2026-11-12;** kullanıcı kararı 2026-11-11: v1.1'e bırakılmaz). Gerileme olan fiil olmayan türetmeler: **kapandı (6E-2 PR4c, `80ddf41`, 2026-11-13;** kullanıcı kararı 2026-11-12: gerilemenin tamamı). Kalan gerileme olmayanlar (yumuşama, dört fiil kökü): **v1.1** — bilinen sınır (kullanıcı kararı S2(b), 2026-11-11; PR4b'nin kapsamı fiil biçimleriydi). Tetikleyici: bir kullanıcı ya da örnek veri, "Genel"e düşen bir türetme ya da yumuşama biçimi gösterdiğinde |
| **Anlam çakışması: anahtar kelime aynı kelimenin iki anlamını ayıramaz.** Sınıflandırıcı kelimeye bakıyor, anlamına değil. 6E-2 PR4c'nin iki anahtarı bunu ölçülmüş iki başlıkta gösteriyor (keşif tuzakları, `Desktop\olcum-6e2f`): `"Ödemeli arama başlatılamıyor"` (karşı ödemeli telefon araması; ödeme işlemi değil, doğrusu Genel) → Payment (`ödemeli`/`odemeli`; özgün, büyük harf ve iki ASCII yazımının dördünde); `"Slowly changing dimension load fails"` (veri ambarı terimi; doğrusu Database) → Performance (`slowly`). Eski kural (27e45db) ikisine de aynı cevabı veriyordu (`ödeme` ve `slow` alt dizileri); PR4'ün kelime kuralı onları tesadüfen Genel'e çekmişti. Kullanıcı kararı (2026-11-13): anahtarlar eklenir, çakışma bilinen sınır. Testi yok: yanlış cevabı sabitleyen bir test olmaz, xfail de bir düzeltme sözü verirdi | **v1.1** — bilinen sınır (kullanıcı kararı, 2026-11-13). Tetikleyici: gerçek bir bug başlığında bu tür bir yanlış sınıflama görüldüğünde |
| ~~**ASCII kopyası olmayan üç anahtar.** Türkçe harfli (ı/İ dışında) her anahtarın listesinde ASCII kopyası var; `"iki faktör"`, `"bağlantı havuzu"` ve `"tarih aralığı"`nın yoktu (6E-2 PR4 keşfi). Türkçe harfsiz yazılan başlık (`"Baglanti havuzu doldu"`) Genel'e düşüyordu. PR4'te sahibi belirsiz kaldı (tartışmalı), depoya yazılmamıştı~~ | **Kapandı (6E-2 PR4b, `3bb8293`, 2026-11-12;** kullanıcı kararı 2026-11-11). `iki faktor`, `baglanti havuzu`, `tarih araligi` eklendi; her biri tek başına ölçüldü, bozduğu girdi 0. Test: `test_the_last_three_ascii_spellings` (3 başlık, 2 yarım öbek) |
| **Örnek verideki eşitlik: `sample_bugs_en.json` AP-501.** Database 3 (database, race condition, transaction) ile Inventory 3 (stock ×2, quantity) berabere; sözlükte önce gelen Database kazanıyor, etiket Inventory. Türkçe ikizi Inventory'ye düşüyor (stok, miktar, ürün). Eski kuralda da aynıydı; keşifteki bütün adaylar bu kaydı yanlış buldu. Bekçi `test_sample_data_classifies_as_labelled` uyuşmazlığı adıyla sabitliyor (`{"AP-501": "Database"}`) | **v1.1** — bilinen sınır (kullanıcı kararı S5(a), 2026-11-11). Tetikleyici: eşitlik kuralı ya da bileşen sırası değiştiğinde; bekçi o anda kırmızı olur. *2026-12-24:* eşitlik kuralı değişti (6E-3d, 3a), bu kayıt etkilenmedi: ne Database ne Inventory öne geçenlerden; bekçi yeşil |

---

## `JiraClient` kusurları — 6E-2 PR2 testleriyle belgelendi

**Where:** [`jira_client.py`](../src/defect_risk_analyzer/jira_client.py)
(`JiraClient.fetch_bugs`, `fetch_and_save`),
testler: [`tests/test_jira_client.py`](../tests/test_jira_client.py)

Canlı Jira yolunun ilk testleri 6E-2'nin 2. PR'ında yazıldı (`faa0901`,
2026-11-11). Kapsam, tam pakette ve pytest-cov 7.1.0 ile ölçüldü:

| `jira_client.py` | Satır | Dal |
|---|---|---|
| Önce (`c762a3d`, bu test dosyası hariç) | 101/171 (%59.1) | 48/66 (%72.7) |
| Sonra | 171/171 (%100) | 66/66 (%100) |

6E keşfinde (`0d4e3c6`) bu oran %17.5'ti. %59.1'in büyük kısmı 6E-2a'nın ADF
testlerinden geliyor.

**Nasıl sayfalıyor (kaynaktan).**
- `POST /rest/api/3/search/jql`, gövdede `maxResults` (varsayılan 200) ve
  ikinci sayfadan itibaren `nextPageToken`.
- Döngü şu durumlarda biter: yanıt `isLast` diyorsa (alan yoksa doğru
  sayılır), sonraki token yoksa, sayfa boşsa ya da `max_pages = 50`
  dolduysa.
- Sonuç: en çok 10.000 kayıt.
- Bir sayfada `RequestException` (`raise_for_status`'un `HTTPError`'ı dahil)
  döngüyü kırıyor ve o ana kadar gelen sayfalar dönüyor. Tekrar deneme yok,
  çağırana sinyal yok.
  *Bayat (2026-11-13, 6E-2 PR5):* artık `JiraFetchError` yükseliyor; aşağıda.

Testler K1 ve K2 için yalnız her düzeltmenin sağlaması gereken en küçük şartı
doğruluyor: önceki `bugs.json` bayt bayt korunur. Çağrının dönmesi de
fırlatması da kabul; yani düzeltmenin tasarımı dayatılmıyor.
*Bayat (2026-11-13, 6E-2 PR5):* xfail'ler kalktı, testler seçilen tasarımı
tam doğruluyor; aşağıda.

**6E-2 PR5 (2026-11-13; `24fc2a6` çekirdek, `4f43ffd` arayüz) bölümün dört
kusurunu kapattı.** Kullanıcı kararları (2026-11-13): K1/K2(a), K3(a), K4(a);
ortak ilke "kullanıcı başarısız bir işlemi başarılı sanmamalı".
- **K1/K2:** herhangi bir sayfada `RequestException` → `JiraFetchError(page)`;
  istek hatası `__cause__`, `ERROR` satırı günlükte. `fetch_and_save` dosyaya
  dokunmadan önce yükseliyor. `JiraFetchError` bilerek `OSError` alt sınıfı
  değil: `requests.RequestException` öyle (requests 2.34.2'de ölçüldü) ve
  `call()` `OSError`'ı dosya/disk hatası diye bildiriyor. Arayüz:
  `error.jira_fetch` ("Jira'dan veri çekilemedi; mevcut veriler korundu").
- **K3:** `FetchResult(bugs, truncated)`; tavan `JiraClient.MAX_PAGES = 50`
  (sınıf sabiti, ayar değil). Tavana ulaşınca çekilenler kaydediliyor,
  `truncated` True, bir `WARNING` satırı. Servis sözlüğüne `"truncated"`;
  yan çubukta `sidebar.sync.truncated` uyarısı, `st.rerun()`'dan sonraki
  koşuda. Kullanıcı notu: bu kadar kayıt beklenmiyor, bu yüzden en küçük
  uygulama.
- **K4:** `fetch_and_save`'deki `except OSError` kalktı; hata `call()`'ın
  `OSError` dalına (`error.os`, #75) ulaşıyor.
- **Atomik yazım:** aynı dizinde benzersiz geçici dosya, `fsync`,
  `os.replace`. Yarıda kalan yazım eski dosyayı bozmuyor.
- **`POST /refresh`:** `api.py`'nin kodu değişmedi. Başarısız sayfa artık 200
  "ok" değil, mevcut 500 biçimi; kesik çekimde ek `"truncated"` alanı. Webhook
  Jira'dan çekmiyor, etkilenmedi.

| Borç | İşaret |
|---|---|
| ~~**K1 — Sonraki bir sayfa hata verince `bugs.json` kısmi listeyle eziliyor.** `fetch_bugs` hatayı yutup o ana kadarki sayfaları döndürüyor; `fetch_and_save` bunu tam bir sonuçtan ayıramıyor ve dosyanın üzerine yazıyor. Önceki tam veri kayboluyor. Kullanıcı yalnız log'da bir `ERROR` satırı görebilir~~ | **Kapandı (6E-2 PR5, `24fc2a6`, 2026-11-13;** kullanıcı kararı K1/K2(a)). `JiraFetchError(2)`, dosya bayt bayt aynı, geçici dosya yok. Test: `test_a_failed_later_page_keeps_the_previous_bugs_file` (xfail kalktı) ve `test_an_http_error_on_a_later_page_raises_jira_fetch_error`; arayüz `test_a_sync_that_fails_says_so_and_raises_nothing` |
| ~~**K2 — İlk sayfa hata verince `bugs.json` `[]` oluyor.** Aynı yol: boş liste de "sonuç" sayılıyor ve yazılıyor. Ağ kesintisinde, süresi dolmuş bir token'da ya da 401'de önceki bütün veri siliniyor~~ | **Kapandı (6E-2 PR5, `24fc2a6`, 2026-11-13;** K1/K2(a)). `JiraFetchError(1)`, dosya `[]` olmuyor. Test: `test_a_failed_first_page_keeps_the_previous_bugs_file` (xfail kalktı), `test_a_request_exception_on_the_first_page_raises_jira_fetch_error`, `test_a_page_that_is_not_json_raises_jira_fetch_error` |
| ~~**K3 — 10.000 kayıt tavanına ulaşmak sessiz.** 50. sayfadan sonra döngü durur; yalnız "Fetched N bugs" INFO satırı yazılır. 10.000'den fazla bug'ı olan bir projede eski kayıtlar (sıra `created DESC`) uyarısız dışarıda kalır. Tavanın kendisi `test_paging_stops_after_fifty_pages` ile sabitlendi. **Sinyali test eden bir test YOK:** "çağırana ya da kullanıcıya bildirilir" şartı bir kanal seçmeden (uyarı log'u, dönüş değeri, istisna ya da arayüz uyarısı) test edilemiyor. Kanal 5. PR'ın tasarım sorusu~~ | **Kapandı (6E-2 PR5, `24fc2a6` + `4f43ffd`, 2026-11-13;** kullanıcı kararı K3(a): kaydedilir + arayüz uyarısı + günlük satırı + çağırana işaret). Testler (tavan `MAX_PAGES = 2`'ye indirilerek): `test_hitting_the_page_cap_is_flagged_and_logged`, `test_a_last_page_exactly_at_the_cap_is_not_flagged`, `test_a_fetch_cut_by_the_cap_is_saved_and_flagged`, servis ve `POST /refresh` testleri, `test_a_sync_cut_by_the_page_cap_warns_after_the_rerun` |
| ~~**K4 — `bugs.json` yazılamayınca hata yutuluyor.** `fetch_and_save` `OSError`'ı günlüğe yazıp bug'ları döndürüyordu; arayüz "✅ N bug yüklendi!" diyordu, disk eskisinde kalıyordu. 6E-2 PR2'nin `test_fetch_and_save_survives_a_write_error`'ı bunu doğru diye sabitliyordu. Bu bölüme PR2'de yazılmamıştı (denetleyici notu, 2026-11-11)~~ | **Kapandı (6E-2 PR5, `24fc2a6`, 2026-11-13;** kullanıcı kararı K4(a)). `OSError` çağırana ulaşıyor, arayüzde `error.os`. Test: `test_fetch_and_save_raises_when_the_file_cannot_be_written` (eski testin yerine), `test_a_failed_replace_keeps_the_previous_file_and_raises`, `test_a_write_that_fails_part_way_leaves_the_old_file_whole` |
| ~~**Başarılı senkronun "✅ N bug yüklendi!" satırı `st.rerun()`'dan önce çiziliyor; kullanıcı görmüyor olabilir.** Aynı yoldaki K3 uyarısı bu yüzden `session_state` ile rerun'dan sonraya taşındı (6E-2 PR5; MG mutasyonu: rerun'dan önce çizilen uyarı son ağaçta yok). Başarı satırının kendisi ölçülmedi~~ | **Ölçüldü (6E-2 PR6, 2026-11-17): kusur VAR.** Satır aşağıdaki "6E-2 PR6 keşfinde belgelenen kusurlar" bölümüne taşındı (xfail(strict) testiyle) |
| ~~**`POST /refresh`'in 500 `detail`'i `OSError`'da `bugs.json`'un tam yolunu taşır** (Windows'ta kullanıcı adını içerebilir). Uç her istisnada `detail=f"Refresh failed: {e}"` yazıyor; K4 (yazma hatası artık yutulmuyor) bu yolu açtı~~ | **Kapandı (6E-2 PR6, `a8d0411`, 2026-11-17;** kullanıcı kararı 2026-11-17). Durum kodu yine 500; `detail` her istisnada sabit "Refresh failed; see server log.", ayrıntı `logger.exception` ile günlüğe. Testler: `test_a_failed_jira_page_is_a_500_not_an_ok` (sabit metne güncellendi), `test_a_failure_keeps_its_details_in_the_log_not_the_response` (yol yanıtta yok, günlükte var). Öteki uçların aynı sınıftaki yanıtları aşağıdaki bölümde listelendi, değişmedi |

**Q-A ("5. Ölçek ve dayanıklılık") için not (2026-11-13):**
6E keşif raporunun bu başlık altında topladığı ilk iki madde, 10.000 kayıt
sınırı ve sayfa hatası, bu PR'la cevaplandı (K3 ve K1/K2). *2026-12-22:*
başlık doğrulama sorularına eklendi (Q-A (a)); ölçümü ~~6E-3e'de~~
*2026-12-24:* yapıldı (6E-3e; ROADMAP, i ve j soruları).

---

## 6E keşfinde bulunan küçük test boşlukları

**Where:** aşağıdaki modüller. Kaynak: 6E keşfinin kapsam ölçümü
(2026-11-09, `0d4e3c6`, pytest-cov 7.1.0, dal kapsamı açık). O tarihten bu
yana `src/` değişmedi.

Kullanıcı kararıyla (K-E5, 2026-11-11) JiraClient testleri 6E-2'nin 2.
PR'ına alındı ve yazıldı (`faa0901`; `jira_client.py` satır ve dalda %100;
yukarıdaki "`JiraClient` kusurları" bölümü). Aşağıdakiler ise o PR'ların
dışında kalan boşluklar; her biri
bir test borcu. Sahipler K-E9 kuralıyla yazıldı (test borcu → 6E). ~~Hangi
6E paketinde kapanacakları 6E-5'e kadar belirlenir.~~ *Paket (kullanıcı
kararı 1a, 2026-11-22):* aşağıdaki dört açık satır ~~**6E-2**'de kapanır~~;
6E-2, bunlar ve "Failed result writes are logged, not surfaced" kaydı
bitince kapanır (ROADMAP, 6E kapsamının açık kutuları). *6E-2 PR18
(2026-12-22):* dördü de kapandı.

| Borç | İşaret |
|---|---|
| ~~`api.py`'nin HTTP davranışı test edilmiyor. Kapsam ölçümünde %0'dı: 137 satırın hiçbiri çalışmadı, çünkü testler modülü hiç import etmiyor. fastapi .venv'de kurulu (0.143.0) ve `TestClient` `tests/test_api_auth.py`'de kullanılıyor; engel, `api.py`'nin modül seviyesinde servis kurması. Ayrıntı: "`GET /blind-spots` sözleşmesi" bölümünün "Kalan borç"u. *Kısmen (2026-11-13, 6E-2 PR5):* ilk HTTP testi `tests/test_api_refresh.py`, yalnız `POST /refresh` (2 test; 6E-2 PR6'da 3); engel `monkeypatch` ile `api.analyzer` ve `dependency_overrides` ile aşıldı. Öteki 13 uç açık. *6E-2 PR7 (2026-11-17):* `POST /analyze`, `POST /webhook/jira`, `GET /patterns`, `GET /patterns/{bug_key}/duplicates` ve `GET /blind-spots`'un yalnız 500 dalları `tests/test_api_error_responses.py`'de (6 vaka). Bu beş ucun öteki yolları ve kalan sekiz uç açık~~ — **Kapandı (6E-2 PR18, `3b65413` + `055eebd`, 2026-12-22):** `tests/test_api_endpoints.py` (78 durum + 10 `xfail(strict)`) 14 ucun hepsini `TestClient` ile sınıyor ve bugünkü yanıtları sabitliyor. "Kalan sekiz uç" sayısı bu PR'a kadar bayatlamıştı: PR12–PR17 `/health`, `/analyze/bulk`, `/risks`, `/results` ve `/results/webhook`'u dolaylı çalıştırıyordu. Hiç çalışmayan yollar `/analyze` 404 ve 429, webhook 400 ve 429, `/reload-config`, `/rate-limit`, `/bugs`, duplicates 200 ve 404, başlangıçta bug yükleme ve `python -m defect_risk_analyzer.api` idi. Asıl boşluk anahtardaydı: gövde testleri `require_api_key`'i override ettiği için bir uçtan anahtar şartı kalksa eski HTTP testleri 13 ucun 12'sinde yeşil kalıyordu; artık her uç gerçek bağımlılıkla sınanıyor ve uç listesi kapalı. Kapsam (tam süit, dal açık): `api.py` `a0828c3`'te satır 125/145, dal 6/10; bu PR'la 145/145 ve 10/10. `api_auth.py` iki ölçümde de 17/17 ve 8/8. Mutasyonlar (depo dışı klon): 95 kod mutasyonunun 95'i hedefini kırmızıya çevirdi, 74'ünü önceki HTTP testleri görmüyordu; öngörülen ikisi hayatta kaldı: `llm_semaphore`'un genişliği (servisin `_llm_lock`'u LLM çağrılarını zaten sıralıyor) ve kapanış günlük satırı. Yazarken ölçülen dört kusur aşağıda, "6E-2 PR18 HTTP testlerinde ölçülen kusurlar" | ~~**6E-2** (test borcu; K-E9 kuralı; K-E5; paket: kullanıcı kararı 1a, 2026-11-22)~~ |
| ~~`ui/service.call()`'ın hata dalları (`RateLimitError`, `LLMError`, `BugNotFoundError`, `ValueError`, genel `Exception`) hiç çalışmıyor: `ui/service.py:81–92`, 12 satır. 6E-2'nin 3. PR'ı (`OSError` hata sınırı, K-E4) bu fonksiyona bir dal ekleyecek~~ — **Kapandı (6E-2 PR3, 2026-11-11):** `tests/test_ui_service_call.py` her dalı ayrı sınıyor (`1b25521`): başarı, `RateLimitError`, `LLMError`, `BugNotFoundError`, `ValueError`, genel `Exception` ve yeni `OSError` dalı (iki istisnayla); hangi mesaj anahtarının gösterildiğini, dönüşün `None` olduğunu ve günlüğe yazan iki dalda ayrıntının günlükte kaldığını | ~~**6E** (test borcu; en geç 6E-2'nin 3. PR'ıyla birlikte değerlendirilir)~~ |
| ~~`adapters/results_repository.py`'nin satır kapsamı %47.8, dal kapsamı %25'ti. Çalışmayan kısımlar:<br>• var olan bir dosyanın okunması: `_read_json`'ın `try` bloğu, bozuk JSON'da `_quarantine` ve `OSError` dalı;<br>• `upsert_result`, `append_webhook_result` ve `save_defect_density`;<br>• `_write_json`'ın tamamı.<br>Testler yalnız "dosya yok" yolundan geçiyor. "Failed result writes are logged, not surfaced" kaydının davranışı bu yolda~~ — **Kapandı (6E-2 PR12, 2026-11-22):** `tests/test_results_repository.py` (13 test, `28f2633`) her okuma ve yazma yolunu sınıyor: eksik ve biçimi yanlış dosya, bozuk JSON'un bayt bayt karantinası, taşınamayan karantina, okunamayan dosya, `upsert_result`'ın değiştirme ve ekleme kuralı, webhook geçmişi, yoğunluk haritası, eksik üst dizin, UTF-8 biçimi, başarısız yazımın `False` dönüşü, varsayılan yollar. Kapsam (tam süit, dal açık): `b7713e0`'da satır 32/67 (%47.8), dal 1/4 (%25); bu PR'la 67/67 ve 4/4 (%100). 17 mutasyonun 17'si hedef testini kırmızıya çevirdi. Başarısız yazımın kendisi yukarıdaki kayıtta `xfail(strict)` | ~~**6E-2** (test borcu; K-E9 kuralı; paket: kullanıcı kararı 1a, 2026-11-22)~~ |
| ~~`ui/results.py`'nin satır kapsamı %12.9'du (`display_analysis_result`: 31 satırdan 27'si, 14 dalın hepsi çalışmıyor)~~ — **Kapandı (6E-2 PR16, `8b7b87f` + `cc288d6`, 2026-12-22):** `tests/test_ui_results.py` bugünkü çıktıyı sabitliyor: çağrı sırası ve sütunlar, dört seviyenin rengi ve etiketi, tanınmayan seviye, eksik ve boş alanlar, altbilginin saniyeye kesilmesi, yalnız başlığın HTML taşıması, dil, girdinin değişmemesi (16 durum; ayrıca "`risk_level_label` tanınmayan seviyeyi ham HTML'e geçiriyor" kusuru için 2 `xfail(strict)`). Kapsam (tam süit, dal açık): `01cd4b2`'de satır 25/31, dal 6/14 — 11-09'daki %12.9'dan yüksek, çünkü PR13'ün altı sayfa testi fonksiyonu yan etki olarak çalıştırıyordu ve çizilenden yalnız bir gerekçe satırını denetliyordu; bu PR'la 31/31 ve 14/14. 23 mutasyonun 23'ü hedefini kırmızıya çevirdi; ikisi ilk koşuda hayatta kalmıştı (tek aksiyonlu örnek ve testler arasında paylaşılan sözlük), testler düzeltildi | ~~**6E-2** (test borcu; K-E9 kuralı; paket: kullanıcı kararı 1a, 2026-11-22)~~ |
| ~~`cli.py` %0'dı: `main()` hiç çağrılmıyor; `tests/test_entry_points.py` dosyayı yalnız statik okuyor. `dra --version` Faz 7'de eklenecek (kullanıcı kararı, 2026-11-10); bu satır bugünkü `main()`'in testi~~ — **Kapandı (6E-2 PR16, `ff71a47`, 2026-12-22):** `tests/test_cli.py` (7 durum): `config.init()` bir kez ve port okunmadan önce, Streamlit'in tam komut satırı, çalışma dizininden bağımsız mutlak yol, çıkış kodunun geri verilmesi, init hatasında başlatma olmaması, `python -m` yolu. Hiçbir süreç başlamıyor (`subprocess.call` sahte, `Popen` testi düşürür). Kapsam (tam süit, dal açık): `01cd4b2`'de satır 0/10, dal 0/2; bu PR'la 10/10 ve 2/2. 11 mutasyonun 10'u hedefini kırmızıya çevirdi; hayatta kalan (`.resolve()`'un kaldırılması) eşdeğer: içe aktarılan modülün `__file__`'ı zaten mutlak | ~~**6E-2** (test borcu; K-E9 kuralı; paket: kullanıcı kararı 1a, 2026-11-22)~~ |

---

## 6E-3a: deterministik skorun ölçümü

**Where:** [`core/scoring.py`](../src/defect_risk_analyzer/core/scoring.py),
[`services/analysis_service.py`](../src/defect_risk_analyzer/services/analysis_service.py),
[`jira_client.py`](../src/defect_risk_analyzer/jira_client.py).

6E-3a (2026-12-22) doğrulama soruları d ve e'yi `3b66aa0` kodunda ölçtü. Normal
kullanımda yanlış skor veren dört kusur ve README'deki bir yanlış cümle aynı
PR'da düzeltildi (durma kuralı, [Kararlar](DECISIONS.md)); eski→yeni skor
tablosu PR gövdesinde. Örnek veride hiçbir modülün skoru değişmedi.

| Kusur | Kapanış |
|---|---|
| ~~**K1 — Jira'nın dili skoru değiştiriyordu.** Jira Cloud durum ve öncelik adlarını API kullanıcısının profil dilinde veriyor (Atlassian belgesi); skorlama yalnız İngilizce adları tanıyordu. Örnek veri Türkçe adlarla 6 modülün 6'sında farklı skor, 2'sinde farklı seviye aldı; "Won't Do" gibi özel kapalı durumlar açık sayılıyordu~~ | **Kapandı (`f0def5c`).** İstemci İngilizce yanıt istiyor, açık/kapalı Jira'nın durum kategorisinden; kategori yoksa ad eşlemesi. **Canlı Jira ile doğrulanmadı:** 2026-12-23'te yapılamadı, aşağıda |
| ~~**K2 — Bileşensiz webhook bug'ı 0 LOW alıyordu.** Bug ne sınıflandırılıyor ne de hesaba katılıyordu; yeni bir modülün ilk bug'ı da 0 alıyordu~~ | **Kapandı (`b9d66c9`).** Senkrondan sonra alacağı skoru alıyor; yüklü kopyası varsa onun yerine sayılıyor. Hesap bellekte. 488 gövdede durum kodu ve alanlar aynı |
| ~~**K3 — 30 günlük pencere makinenin saat dilimine bağlıydı.** İki tarih metin olarak karşılaştırılıyordu; UTC'deki konteyner ile Türkiye saatindeki makine 3000 saatin 30'unda farklı skor verdi~~ | **Kapandı (`097023e`).** An karşılaştırması; dört saat diliminde fark 0 |
| ~~**K4 — Serbest metin sorgusu modül adını kelime içinde buluyordu** ("Capital" → API, "genellikle" → Genel), "ödeme işlemleri" ise "Ödeme İşlemleri"ni bulamıyordu~~ | **Kapandı (`3aed6fc`).** Sınıflandırıcının kuralı: tam kelime, en çok bir ek |
| ~~**K5 — README "bir iki bug'lı modül CRITICAL'e çıkamaz" diyordu;** iki yeni, açık Highest bug 82 alıyor~~ | **Kapandı (`d1386f4`).** Cümle düzeltildi, formül aynı |

Aynı ölçümde görülen, yanlış skor vermeyen ya da yeni yetenek isteyenler:

| Borç | İşaret |
|---|---|
| Skor tam .5 sınırındaysa kayan nokta 1 puan oynatabiliyor (59.5 → 59; 20.001 rastgele modülün 7'si) | **v1.1** |
| Özel öncelik adları ("Blocker", "Critical", "Major") bilinmeyen sayılıp 2.5 ağırlık alıyor; eşleme yeni bir yetenek | **v1.1** |
| Kör nokta listeleri özel "açık" durumları görmüyor; Açık/Kapalı grafiği `Backlog`'u kapalı sayıyor; pattern önemi kapalıyı yalnız addan okuyor. Üçü de `status_category`'yi kullanmıyor | **v1.1** |
| Okunamayan ya da eksik `created` kör noktalarda sessizce "0 gün" görünüyor | **v1.1** |
| LLM hata verdiğinde analiz sayfası ve `/analyze` hazır skoru göstermiyor, yalnız hatayı söylüyor | **v1.1** |
| Hiç bug yüklü değilken gelen webhook, tek bug'lık bir projenin skorunu alıyor (High, açık, yeni → 94); K2'den önce 0'dı | **v1.1** |
| Seviye eşiklerinin (80/60/35), öncelik ağırlıklarının ve çarpanların neden bu değerler olduğu hiçbir yerde yazmıyor; `core/scoring.py` yalnız "sabit ürün kuralı" diyor. Formülün doğru hesaplandığı ölçüldü, değerlerin gerekçesi değil (6E-5, birinci başlık) | **v1.1** (durma kuralı, 2026-12-24) |

---

## 6E-3b+3c: ağ, maskeleme ve yapay zekâ ölçümü

**Where:** [`anonymizer.py`](../src/defect_risk_analyzer/anonymizer.py),
[`llm_provider.py`](../src/defect_risk_analyzer/llm_provider.py),
[`prompt_templates.py`](../src/defect_risk_analyzer/prompt_templates.py),
[`jira_client.py`](../src/defect_risk_analyzer/jira_client.py),
[`config.py`](../src/defect_risk_analyzer/config.py).

Doğrulama soruları a, b, c, f, g ve h `b9ba9dd` kodunda ölçüldü (2026-12-23);
cevapları `ROADMAP-v2.md`'de. Normal kullanımda veri sızdıran ya da analizi
durduran kusurlar aynı PR'da düzeltildi.

| Kusur | Kapanış |
|---|---|
| ~~**K1, K2 — Sırların ve Türkiye'ye özgü kişisel verinin çoğu maskelenmiyordu:** 54 değer türünün 37'si~~ | **Kapandı (`0b31f65`).** 44'ü maskeleniyor; TCKN, IBAN ve kartta kontrol haneleri de aranıyor. E-posta deseninin karesel süresi de gitti (100.000 harf: 9 sn → 0,1 sn altı) |
| ~~**Webhook'tan ADF gelen açıklama maskesiz ve kesilmeden gidiyordu**~~ | **Kapandı (`44a5c99`).** Metne çevriliyor. HTTP farkı 0 (104 istek) |
| ~~**K3 — `ANONYMIZE_DATA` boş, "on" ya da yanlış yazılmışsa maskeleme sessizce kapanıyordu**~~ | **Kapandı (`0d0b621`)** |
| ~~**K4 — Serbest sorguda LLM, skorun hangi modüle ait olduğunu bilmiyordu**~~ | **Kapandı (`861f619`).** Yalnız prompt; modül seçiminin niteliği 6E-3d'de |
| ~~**MODEL — Varsayılan Groq modeli 2026-08-16'da kapandı, her analiz 404 alıyordu**~~ | **Kapandı (`0739b0d`).** `openai/gpt-oss-120b` |
| ~~**Geçersiz anahtar ve kapanmış model "bağlantı başarısız" görünüyordu; düşünen modelde geçerli anahtar da**~~ | **Kapandı (`f931d7a`)** |

Kalanlar, hepsi **v1.1** (kullanıcı kararı, 2026-12-23):

| Borç | İşaret |
|---|---|
| 6E-3a'nın canlı Jira doğrulaması yapılamadı: kullanıcının sitesi kapalı (HTTP 404). Kullanılan iki uç Atlassian'ın güncel belgesinde var ve kullanımdan kalkmıyor | **v1.1** |
| Kenar çubuğundaki "Jira: Connected" ve "LLM: Groq" yalnız ayarın dolu olduğunu gösteriyor; site kapalıyken ve anahtarın süresi dolmuşken de yeşildi (kullanıcı gözlemi, 2026-12-23) | **v1.1** |
| Ad-soyad, kullanıcı adı, Jira hesap kimliği, sunucu adı, şemasız adres, IPv6, MAC ve dosya yolu maskelenmiyor; iki noktadan sonra yalnız harften oluşan parola da | **v1.1** |
| Modül adları maskelenmiyor; bileşen adında kişisel veri varsa gidiyor | **v1.1** |
| 500 karakter kesimi maskeden sonra: sınıra denk gelen `[EMAIL_001]` yarıda kalabiliyor | **v1.1** |
| Kullanıcı metninde harfiyen `[EMAIL_001]` varsa gerçek token'la karışıyor; LLM'in değiştirdiği token (`EMAIL_001`) geri çevrilmiyor | **v1.1** |
| Webhook prompt'u hiç arama yapmadan "No similar bugs found in history" diyor | **v1.1** |
| Çözümlenen bug kendi benzer listesinde (40/40); beş yerden biri boşa gidiyor | **v1.1** |
| Prompt'taki modül sayısının sınırı yok; 200 modül yaklaşık 8.300 token, Groq'un ücretsiz dakikalık sınırının üstü | **v1.1** |
| `LOG_LEVEL=DEBUG` iken SDK'lar prompt'u log'a yazıyor; `INFO`'da yazmıyor | **v1.1** |
| Streamlit kullanım istatistiği ve dış IP sorgusu açık; `/docs` varlıklarını CDN'den alıyor; chromadb telemetrisi açıkça kapatılmadı, yalnız hata verdiği için sessiz | **v1.1** |
| Açıklaması boş, özeti tek kelime olan Türkçe bir kayda İngilizce cevap geldi (1/15) | **v1.1** |
| LLM cevabının şeması istenmiyor (`json_schema`), yalnız JSON olması; bir cevap bütün senaryoları tek öğede verdi. gpt-oss `strict` şemayı destekliyor (Groq belgesi) | **v1.1** |
| OpenAI'ın varsayılan modeli `gpt-4o-mini`'nin güncelliği denetlenmedi | **v1.1** |
| Yapay zekâ ölçümü tek sağlayıcı, tek model ve tek günle yapıldı: sağlayıcılar arası tutarlılık ve model sürümünün zamanla değişmesi ölçülmedi, komut enjeksiyonu bir kez denendi (6E-5, ikinci başlık) | **v1.1** (durma kuralı, 2026-12-24) |

---

## 6E-4+6E-3d: pattern, benzerlik ve serbest sorgu

**Where:** [`pattern_detector.py`](../src/defect_risk_analyzer/pattern_detector.py),
[`component_classifier.py`](../src/defect_risk_analyzer/component_classifier.py),
[`analysis_service.py`](../src/defect_risk_analyzer/services/analysis_service.py)
(`calculate_risk_for_query`).

Altın sette ölçüldü (2026-12-24); önce/sonra tablosu `ROADMAP-v2.md`'de,
dördüncü başlığın cevabı.

| Kusur | Kapanış |
|---|---|
| ~~**1a — Modül adı geçmeyen serbest sorgu yanlış modülün skorunu alabiliyordu:** 17 sorgunun 6'sı~~ | **Daraldı (`663ad30`).** Önce sınıflandırıcıya soruluyor; 17'nin 3'ü hâlâ yanlış |
| ~~**2a — Pattern kümeleri rastgele düzeydeydi, kopya listesinin %98'i yanlıştı**~~ | **Daraldı (`cd0d59e`).** Yalnız aynı modül karşılaştırılıyor; pattern bu sette modül gruplamasından fazlasını göstermiyor |
| ~~**3a — Performance ve Security eşitliklerin hepsini kaybediyordu**~~ | **Kapandı (`b8eadac`).** Kazanç yalnız geliştirme yarısında görüldü (28 → 30/42) |

Kalanlar, hepsi **v1.1** (kullanıcı kararı, 2026-12-24):

| Borç | İşaret |
|---|---|
| Gömme modeli konudan çok dili ölçüyor; asıl çözüm çok dilli bir model. İndirme ve bütün dizinin yeniden kurulmasını gerektirir | **v1.1** |
| Benzer bug listesi zayıf: aynı sorunun eşi ilk 5'te 15 kaydın 4'ünde, eşi öteki dildeyse hiç (0/13). LLM'e bağlam olarak gidiyor | **v1.1** |
| Farklı modüllerin ortak nedenli kayıtları artık hiç pattern olmuyor; altın sette 18 grubun 4'ü birden çok modülden | **v1.1** |
| Bileşen boşken kopya duyarlılığı düştü: sınıflandırıcı eşleri farklı modüllere koyarsa bulunamıyorlar (geliştirme 5/8 → 3/8, test 3/9 → 2/9) | **v1.1** |
| Pattern eşiği 0,35 pratikte hiçbir çifti elemiyor (kosinüs −0,3; 861/861 geçti); çok dilli modelle birlikte yeniden ayarlanır | **v1.1** |
| Sınıflandırıcı altın sette yetersiz (test 21/38); Security iki yarıda 0/6, 12 geliştirme hatasının 5'inde eşleşen kelime yok | **v1.1** |
| Serbest sorguda sınıflandırıcının yalnız ilk adayı deneniyor: örnek veride Performance modülü olmadığı için "Ödeme sayfası çok yavaş" Payment'a değil benzerlik oyuna (Reporting) düşüyor; 6E-3d'den önce de öyleydi | **v1.1** |

---

## 6E-3e: ölçek ve eşzamanlılık

**Where:** [`results_repository.py`](../src/defect_risk_analyzer/adapters/results_repository.py),
[`file_lock.py`](../src/defect_risk_analyzer/adapters/file_lock.py),
[`vector_store.py`](../src/defect_risk_analyzer/adapters/vector_store.py),
[`config.py`](../src/defect_risk_analyzer/config.py) (`API_CHROMA_DB_DIR`).

Sentetik veriyle, iki gerçek süreçle ölçüldü (2026-12-24); önce/sonra tabloları
`ROADMAP-v2.md`'de, i ve j sorularının cevabı.

| Kusur | Kapanış |
|---|---|
| ~~**A — Panel ile API aynı anda kaydederse sonuç kayboluyordu:** `upsert_result` ve `append_webhook_result` dosyayı okuyup tamamını yeniden yazıyor, süreçler arasında kilit yoktu; `True` dönen kayıt dosyada yoktu. Windows'ta okuyan bir süreç de yazmayı düşürüyordu~~ | **Kapandı (`e877d18`).** Üç dosyanın her okuması ve yazması `data/results.lock` altında |
| ~~**B — ChromaDB'nin yazma sınırını (ölçülen makinede 5.461) aşan yükleme hata veriyordu:** panel ve API açılmıyordu~~ | **Kapandı (`60a5150`).** Yazma ve silme, istemcinin bildirdiği sınıra göre parçalanıyor |
| ~~**C — Ortak ChromaDB dizini kalıcı bozuluyordu**~~ | **Kapandı (`f6174f5`).** API'nin kendi dizini var; yukarıda "Two processes share one ChromaDB directory" |

Kalanlar, hepsi **v1.1** (durma kuralı ve kullanıcı kararı, 2026-12-24):

| Borç | İşaret |
|---|---|
| Aynı programın iki kopyası (iki panel ya da `uvicorn --workers`) ChromaDB dizinini hâlâ paylaşıyor; dizin kalıcı bozulabilir. Bugünkü kurulumların hiçbiri iki kopya başlatmıyor | **v1.1** |
| Buglar sayfası her açılışta ve her süzgeç değişikliğinde bütün pattern'leri yeniden hesaplıyor: 1.000 bug'da 26 s (pattern 24 s), 10.000 bug'da dakikalar (tablo `ROADMAP-v2.md`'de) | **v1.1** |
| İlk yükleme bütün bug'ları gömüyor: 1.000 bug'da 32 s, 10.000 bug'da 5,9 dk. API kendi dizinini ayrıca kurar; `docker-compose.yml`'in 180 saniyelik `start_period`'ını yaklaşık 5.000 bug'da aşar (çıkarım) ve servis dizin bitene dek "unhealthy" görünür | **v1.1** |
| `bugs.json` yazımı Windows'ta dosyayı o anda okuyan bir süreç yüzünden `PermissionError` verebiliyor; eski dosya yerinde kalıyor, senkron hata gösteriyor. *2026-12-25 (`9febb16`):* yazım artık en çok 0,38 s boyunca yeniden deniyor. 1.000 kayıtla ölçüldü: dosyayı hiç durmadan okuyan ikinci süreçte 271 yazımın 257'si düşüyordu, şimdi 34'te 22; 20 ms arayla okuyanda 277'de 67'ydi, şimdi 260'ta 0; 200 ms arayla okuyanda 277'de 16'ydı, şimdi 269'da 0. Okuyan süreç dosyayı değiştirme anında açamazsa boş liste görüyor (sürekli okumada yaklaşık 2.100 okumada 12–14; önce de öyleydi) | **v1.1** |
| `.env`'de `MAX_DAILY_REQUESTS` 500'ün üstündeyse Ayarlar sayfası `StreamlitValueAboveMaxError` ile düşüyor; sayfanın kendi alanı 500'ü geçirmiyor, yalnız elle yazılan değerle oluyor. 30'un üstündeki `GROQ_SLEEP` de aynı hatayı veriyor (`GROQ_SLEEP=60` ile ölçüldü, 2026-12-24) | **v1.1** |

---

## 6E-2 PR18 HTTP testlerinde ölçülen kusurlar

**Where:** [`api.py`](../src/defect_risk_analyzer/api.py) (`jira_webhook`,
`reload_config`, `__main__`), [`jira_client.py`](../src/defect_risk_analyzer/jira_client.py)
(`normalize_webhook_issue`, `get_webhook_issue_type`),
[`config.py`](../src/defect_risk_analyzer/config.py) (`reload`).

6E-2 PR18 (2026-12-22) `api.py`'nin kalan HTTP testlerini yazarken ölçüldü:
`a0828c3` kodu, sahte LLM, depo dışı klon ve geçici `DRA_BASE_DIR`. K-E3(a)
gereği yalnız belgelendi: her satırın bir `xfail(strict=True)` testi var,
`tests/test_api_endpoints.py`'nin sonunda; savlar düzeltmenin biçiminden
bağımsız. İlk üçünün düzeltmesi bir HTTP yanıtını değiştirebilir, yani önce
kullanıcı kararı (kalıcı `api.py` kuralı). Sahipler kullanıcı kararları 2a ve
3a (2026-12-22). *2026-12-24:* son ikisi Faz 7a'da kapandı, `xfail`'leri normal
test oldu.

| Borç | İşaret |
|---|---|
| **Biçimi bozuk bir webhook issue'su düz metin 500 alıyor.** `issue.fields`, `issuetype` ya da `issuetype.name` `null` ise, ya da `components`'in ilk elemanı nesne değilse `AttributeError` uçtaki `try` bloğundan önce çıkıyor: yanıt JSON değil, "Internal Server Error" metni; sabit `detail` yok, `api` günlüğüne satır düşmüyor. Dosya yazılmıyor. `issue` `{}` ise sorun yok: "bug değil" diye atlanıyor. Gerçek Jira'nın böyle bir gövde gönderip göndermediği ölçülmedi. Test: `test_a_malformed_webhook_issue_gets_an_answer_the_api_wrote` (4 durum) | **v1.1** (kullanıcı kararı 2a, 2026-12-22: gelen yükün şema doğrulaması, 3a (2026-12-21) ailesi) |
| **500 ile yanıtlanan bir webhook yine de kaydediliyor.** `summary` `null` ya da sayıysa, ya da `key` sayıysa `BugRiskResult` türü iki geçmiş yazıldıktan SONRA reddediyor: yanıt 500 "Webhook analysis failed; see server log.", kayıt `analysis_results.json`'da da `webhook_results.json`'da da kalıyor ve bir LLM isteği harcanıyor. 6E-2 PR17 yalnız LLM'in doldurduğu alanları yazımdan önce denetliyor, webhook'un getirdiklerini değil. `summary` `null` kaydından sonra `GET /results`, `/results/webhook`, `/risks` ve `/blind-spots` 200 dönüyor. Gerçek Jira'nın bu alanları başka türde gönderip göndermediği ölçülmedi. 500 yanıtı Jira'nın yeniden denemesine yol açabilir; her denemede kayıt yeniden yazılır ve LLM kotası harcanır (tahmin, ölçülmedi). Test: `test_a_webhook_that_is_answered_with_an_error_leaves_no_record` (3 durum) | **v1.1** (kullanıcı kararı 2a, 2026-12-22; yukarıdaki satırla birlikte) |
| ~~**`.env`'de sayı olmayan `GROQ_SLEEP` yeniden yüklemeyi yarıda bırakıyor.** `config.reload()` değerleri sırayla atıyor ve `float()` ortada `ValueError` veriyor. `GROQ_SLEEP=` (boş) ya da `abc` ile `POST /reload-config` düz metin 500 dönüyor; sağlayıcı ve günlük sınır yeni, `USE_MOCK_DATA` ve sonrası eski, LLM sağlayıcısı sıfırlanmamış. Aynı değerlerle, ve `1,5` ile, `config.init()` de `ValueError` veriyor, yani API sunucusu açılmıyor. Tam sayı ayarları (`MAX_DAILY_REQUESTS` …) bozuk değerde varsayılana dönüyor. Ayarlar sayfası sayı alanı kullanıyor; değer elle düzenlemeyle oluşur. Test: `test_a_reload_that_fails_changes_no_setting` (2 durum)~~ — **Kapandı (Faz 7a, `2408b56`, 2026-12-24, karar 4a):** `time.sleep`'in kabul etmediği her değer varsayılan 2'ye döner ve değeri yazmayan bir `WARNING` düşer; `/reload-config` 200 döner. `reload()`'ın öteki atamaları 19 ayar × 18 değerle tarandı: önce 10 istisna, hepsi `GROQ_SLEEP`; sonra 0. Test: `test_a_groq_sleep_nobody_can_use_does_not_stop_the_reload` ve `tests/test_config_init.py`'nin sonundaki ikisi | ~~**Faz 7** (kullanıcı kararı 3a, 2026-12-22: kurulum/yapılandırma, K-E9)~~ |
| ~~**`python -m defect_risk_analyzer.api` `.env`'deki `API_HOST` ve `API_PORT`'u okumuyor.** `__main__` bloğu ikisini `config.init()`'ten önce okuyor ve varsayılanlarla (`0.0.0.0:8000`) başlıyor. `API_HOST=127.0.0.1` yazan biri sunucuyu yine bütün arayüzlerde açmış olur. README, `docker-compose.yml` ve `Dockerfile` bu yolu değil, adresi kendisi veren `uvicorn` komutunu kullanıyor. Test: `test_running_the_module_reads_the_address_from_the_env_file`~~ — **Kapandı (Faz 7a, `576fc84`, 2026-12-24, karar 3a):** `init()` adres okunmadan önce çalışıyor, varsayılan `127.0.0.1`. Boş `API_HOST=` de varsayılana döner, çünkü uvicorn boş adresi bütün arayüzler sayıyor. Dinlenen adres işletim sisteminden doğrulandı. `.env.example`'ın eski hâlini kopyalamış bir `.env`'de `API_HOST=0.0.0.0` yazılı kalır | ~~**Faz 7** (kullanıcı kararı 3a, 2026-12-22: kurulum/yapılandırma, K-E9). `0.0.0.0`'a bağlanıyor — Faz 7'de README'deki başlatma yönergesi yazılırken öncelikli~~ |
| **UTF-8 olmayan bir `.env` programı açtırmıyor.** `config.reload()` `UnicodeDecodeError` veriyor (UTF-16 ve cp1254 ile kaydedilmiş dosyayla ölçüldü, 2026-12-24). İstisna ilk atamadan önce geldiği için ayarlar yarım kalmıyor. Dosyayı eski kodlamayla kaydeden bir düzenleyici gerektirir | **v1.1** (durma kuralı) |

Kusur sayılmayan, yalnız sabitlenen ya da görülen davranışlar: FastAPI'nin
`/docs`, `/redoc` ve `/openapi.json`'u anahtarsız açık; CORS her kökene açık ve
gelen `Origin`'i yankılıyor (kimlik çerezde değil `X-API-Key` başlığında);
ayrıştırılamayan bir JSON gövdesi anahtar denetiminden önce 422 alıyor; yalnız
boşluktan oluşan bir `query` LLM'i çağırıyor.

---

## 6E-2 PR6 keşfinde belgelenen kusurlar

**Where:** [`config.py`](../src/defect_risk_analyzer/config.py)
(`ensure_api_key`, `save_settings`), [`ui/shell.py`](../src/defect_risk_analyzer/ui/shell.py)
(senkron düğmesi), [`api.py`](../src/defect_risk_analyzer/api.py).

6E-2 PR6 (ayar kaydı ve hata yolları, 2026-11-17) keşfinde ölçüldü. K-E3(a)
gereği önce belgelendi: her kusurun bir `xfail(strict=True)` testi var,
`reason`'ı bu bölümü gösteriyor; düzeltme ayrı PR'da. İkinci ve üçüncü satır
önce depo dışında, M10 (`1020914`) koduyla geçici bir `DRA_BASE_DIR` ve sahte
bir depoyla ölçüldü, sonra test yazıldı. Üç test de `--runxfail` ile hedef
assert'te kırmızı.

*6E-2 PR7 (2026-11-17):* ilk satır kapandı, testi normal teste döndü.
İkinci ve üçüncü satırın sahibi kullanıcı kararıyla ~~6E, PR8~~ (kararlar 1a ve
2a, 2026-11-17; hemen aşağıda kapandı). Son satır T1'in bilinen sınırı; yeni.

*6E-2 PR8 (2026-11-17):* ikinci ve üçüncü satır kapandı, iki xfail(strict)
testi normal teste döndü ve sıkılaştırıldı. Ölçümler 9757edf koduyla, depo
dışında, geçici bir `DRA_BASE_DIR` ve dosya tabanlı sahte bir depoyla yapıldı
(keyring içe aktarımı engelli). İlk satırın açık notu (Ayarlar'ın dört başarı
satırı) aynı PR'da ölçüldü: kusur var, aşağıda yeni satır.

*6E-2 PR9 (2026-11-18):* Ayarlar'ın dört başarı satırı kapandı, xfail(strict)
testi normal teste döndü ve sıkılaştırıldı. Üçüncü satırın "Kapsamadığı" notu
(okunamayan depo) sahipsizdi; f639bc5 koduyla, depo dışı bir klonda ve sahte
bir depoyla ölçüldü: kusur, iki yüzüyle aşağıda yeni açık satır.

*6E-2 PR10 (2026-11-18):* "Okunamayan depo" satırı kapandı (kullanıcı kararı
(a), 2026-11-18: iki yüz birlikte; PR9'un iki xfail(strict) testi normal teste
döndü). Ölçümler cdb23f2 koduyla, depo dışı bir klonda, sahte bir depoyla
yapıldı. Keşifte ölçülen üçüncü yüz (U3: açılışta okunabilen, kayıtta
okunamayan bir sırrı kullanıcı açıkça boşaltıyor — "kaydedildi", sır siliniyor
gibi görünüp kalıyordu) aynı PR'da düzeltildi. Okunamayan depoyu okuyan öteki
yollar keşifte listelendi; dördü aşağıda yeni satır, ~~sahipleri öneri~~
(sahipler 2026-11-18'de karara bağlandı, aşağıda).

*6E-2 PR11 (2026-11-18):* "Okunamayan depoda API key" satırı kapandı
(kullanıcı kararları 1 (iii), 2 (a), 3 (a), 2026-11-18). Ölçümler 5b9ed4e
koduyla, depo dışında geçici bir `DRA_BASE_DIR` ve sahte bir depoyla yapıldı.
PR10'un öteki üç açık satırı v1.1'e bağlandı (kullanıcı kararı 2a, 2026-11-18).

| Borç | İşaret |
|---|---|
| ~~**Başarılı senkronun "✅ N bug yüklendi!" satırı `st.rerun()` ile kayboluyor.** `ui/shell.py` satırı çizip hemen `st.rerun()` çağırıyor (arada bekleme yok). Ölçüldü: satır ÇİZİLİYOR (`DeltaGenerator.success` kaydı), rerun sonrası son ağaçta yok — kenar çubuğunda yalnız iki bağlantı satırı. 6E-2 PR5'in açık satırıydı (yukarıda). Test: `test_a_successful_sync_shows_its_success_line_after_the_rerun`. Ayarlar'ın dört başarı satırı aynı biçimde ama `time.sleep(1)` ile; o bekleme kasıtlı (`ayarlar.py` yorumu), ölçülmedi~~ | **Kapandı (6E-2 PR7, `8a0b070`, 2026-11-17;** K-E3'ün ikinci adımı). Sayı `session_state` ile `st.rerun()`'dan sonraki koşuya taşınıyor ve orada çiziliyor — PR5'in kesik çekim uyarısıyla aynı yöntem; iki satır `pop` ile okunuyor, bir kez gösteriliyor. Testler: `test_a_successful_sync_shows_its_success_line_after_the_rerun` (xfail(strict) kalktı), `test_a_sync_cut_by_the_page_cap_shows_both_lines_after_the_rerun` (iki satır birlikte son ağaçta), `test_the_sync_lines_are_shown_once`. Ayarlar'ın `time.sleep(1)`'li dört satırı bu PR'ın dışında, ölçülmedi — *6E-2 PR8'de ölçüldü, kusur var: aşağıdaki "Ayarlar'ın dört başarı satırı" satırı* |
| ~~**`ensure_api_key` depodaki API key'i görmüyor.** Var olan anahtarı yalnız `.env`/`os.environ`'dan (`_get_env`) okuyor. Göçten sonra `API_KEY` depoda ve `.env` satırı boş; API sunucusunun başlangıcı (`config.init(generate_api_key=True)`) anahtarı bulamıyor, YENİ bir anahtar üretip `.env`'e düz metin yazıyor. Depodaki gölgeleniyor (ölçüldü: reload sonrası `API_KEY` depodakinden farklı). Kaynaktan çıkarım, ölçülmedi: masaüstü kurulumda Ayarlar açılışındaki göçten sonraki her sunucu başlangıcı webhook anahtarını sessizce döndürür ve Jira webhook'undaki başlık geçersiz kalır. Test: `test_the_api_server_start_keeps_a_key_that_lives_in_the_store`~~ | **Kapandı (6E-2 PR8, `b60337a`, 2026-11-17;** kullanıcı kararı 1a). *Önce ölçüldü (9757edf, sahte depo):* dört başlangıç durumunun dördünde de arayüz başlangıcından (göç) sonraki her sunucu başlangıcı anahtarı döndürüyor — yukarıdaki çıkarım doğruymuş. `ensure_api_key` artık var olan anahtarı `_get_secret` ile (`reload()` ile aynı kural: `.env` doluysa o, boşsa depo) okuyor, ürettiğini `save_secret` ile kaydediyor (depo varsa depoya ve `.env` satırı boş; depo reddederse ya da yoksa `.env`). Kayıt başarısızsa T2(a) aynen: anahtar bu süreçte geçerli, `saved` False, `WARNING`; `save_settings` depoyu geri koyuyor. *Durma sorusu (denetleyici, depo ile `.env`'de farklı iki anahtar):* ölçüldü — o durumda iki süreç de okuduktan sonra aynı anahtarı (`.env`'dekini) kullanıyor; farklı anahtar yalnız hatanın kendisinin ürettiği yeni anahtarla ve arayüz yeniden okumadan önce oluşuyordu. Düzeltme kuralı değiştirmiyor, bugün çalışan sunucunun anahtarını koruyor; `api.py`'ye dokunulmadı. Docker'da depo yok, yol değişmedi. Testler: `test_the_api_server_start_keeps_a_key_that_lives_in_the_store` (xfail(strict) kalktı, dönüş değeriyle sıkılaştı), `test_the_api_server_start_uses_the_stored_key`, `test_a_generated_key_goes_to_the_store_not_to_env`, `test_rotating_puts_the_new_key_in_the_store`, `test_a_generated_key_the_store_refuses_falls_back_to_env`, `test_a_generated_key_that_cannot_be_saved_is_kept_for_the_process`, `test_a_key_in_env_still_wins_over_a_different_stored_key` |
| ~~**Depodaki bir sırrı boşaltmak işe yaramıyor.** Ayarlar'da token alanını silip kaydetmek `""` gönderiyor; boş değer depoya hiç gitmiyor, yalnız `.env` boşaltılıyor (zaten boştu) ve `_get_secret` depodaki eski değere düşüyor — alan kayıttan sonra yine dolu. Ölçüldü: `save_secret("JIRA_API_TOKEN", "")` + `reload()` sonrası eski değer. 6E-2 PR6'nın T1 yeniden yazımı (`save_settings`) bu davranışı bilerek koruyor. Test: `test_emptying_a_stored_secret_empties_it`~~ | **Kapandı (6E-2 PR8, `7ef26b4`, 2026-11-17;** kullanıcı kararı 2a). *Önce ölçüldü (9757edf, AppTest, sahte depo):* Ayarlar'ın sır alanları kullanımdaki değerle dolu başlıyor (token ve Groq alanı depodaki değere eşit) — yani boş alan kullanıcının sildiği alan, "boş = değiştirme" anlamı yok; kurulum sihirbazı boş sırla kaydetmiyor. Satırdaki "alan kayıttan sonra yine dolu" ölçülmemişti ve aynı oturumda yanlış: alan boş görünüyor (Streamlit yazılan `""`yi tutuyor), sır depoda ve kullanımda kalıyor; taze oturumda alan yine dolu. `save_settings` artık boş bir sırrın depodaki kopyasını siliyor ve geri okuyor; depo silmeyi reddederse kayıt geri alınıyor ve `CredentialStoreError` (`OSError`) yükseliyor — `call()` bunu `error.os` olarak gösteriyor, yeni metin yok. `.env` yazımı sonra başarısız olursa silinen sır geri konuyor. *Kapsamadığı:* depo bir değeri okuyamıyorsa (`KeyringStore.get` istisnada `None`) silme yapılmıyor — okunamayan geri konamaz ve sayfa alanı zaten boş gösterdi; depo yeniden okunabilir olunca sır geri gelir (kaynaktan çıkarım, ölçülmedi — *6E-2 PR9'da ölçüldü, doğru ve kusur: aşağıdaki "Okunamayan depo" satırı; 6E-2 PR10'da kapandı, okunamayan ama boşaltılan sır artık kaydı geri alıyor*). Testler: `test_emptying_a_stored_secret_empties_it` (xfail(strict) kalktı, depo sorgusuyla sıkılaştı), `test_emptying_removes_a_stored_copy_that_env_was_shadowing`, `test_a_delete_the_store_refuses_undoes_the_whole_save`, `test_a_deleted_credential_is_put_back_when_env_cannot_be_written`, `test_a_credential_the_store_cannot_read_is_not_deleted`, `test_clearing_a_stored_token_deletes_it`, `test_a_delete_the_store_refuses_is_reported_and_nothing_is_saved`; regresyon `test_saving_a_section_leaves_the_stored_credentials_alone` (Jira, Uygulama, LLM: başka bir bölümü kaydetmek depodaki sırları silmiyor) |
| ~~**Ayarlar'ın dört başarı satırı `st.rerun()` ile kayboluyor.** Jira, LLM ve Uygulama kayıtlarının "✅ … kaydedildi ve uygulandı!" satırı ile API key düğmesinin "✅ API key kaydedildi" satırı çiziliyor, ardından `time.sleep(1)` ve `st.rerun()` geliyor. Ölçüldü (6E-2 PR8, 9757edf, AppTest): dördü de çiziliyor (`st.success` kaydı), rerun sonrası son ağaçta yok. Senkron satırı aynı biçimdeydi (beklemesiz) ve 6E-2 PR7'de `session_state` ile düzeltildi. Kaynaktan çıkarım, ölçülmedi: gerçek tarayıcıda satır yaklaşık bir saniye görünüp kayboluyor. Test: `test_a_settings_save_shows_its_success_line_after_the_rerun` (dört vaka, xfail(strict); `--runxfail` ile dördü son ağaç assert'inde kırmızı)~~ | **Kapandı (6E-2 PR9, `4716f0c`, 2026-11-18;** K-E3'ün ikinci adımı). Hangi kaydın başarılı olduğu `session_state` ile `st.rerun()`'dan sonraki koşuya taşınıyor, sayfanın başında bir kez `pop` ediliyor ve satır o koşuda çiziliyor — PR5 ve PR7 ile aynı yöntem; `time.sleep(1)` kalktı. Keşifte ölçüldü (f639bc5): API key'in yeniden başlatma uyarısı da aynı biçimde kayboluyordu; o da taşındı. API key satırının öneki taşınmıyor, sonraki koşuda kullanımdaki anahtardan (`st.code`'un gösterdiği) okunuyor. Testler: `test_a_settings_save_shows_its_success_line_after_the_rerun` (xfail(strict) kalktı; son ağaçta tam bir kez, API key'de yeniden başlatma uyarısı, sonraki koşuda yok), `test_a_failed_settings_save_shows_no_success_line_now_or_later` (dört vaka), `test_the_api_key_lines_follow_each_click` |
| **Bilinen sınır — T1'in kaydı ile depo arasında ortak işlem yok.** `config.save_settings` (6E-2 PR6, `0ac7e84`) önce sırları depoya yazıyor, sonra `.env`'i bir kez değiştiriyor; değişim başarısız olursa depoyu geri koyuyor. Süreç bu iki adımın arasında ölürse geri koyma çalışmaz ve depo dosyanın önünde kalır: depoda yeni sır, `.env`'de eski ayarlar. Docstring bunu söylüyor ("WHAT THIS CANNOT COVER", `config.py`). Kaynaktan çıkarım, ölçülmedi: `.env` satırı boşsa yeni sır geçerli olur, aynı kayıttaki düz ayarlar yazılmamış kalır; satır doluysa `_get_secret` dolu `.env`'i öne aldığı için eski değer geçerli kalır | **v1.1** (K-E9: depo ile dosyaya ortak işlem yeni bir yetenek; K-E9 uygulaması (denetleyici), 2026-11-17) |
| ~~**Okunamayan depo: kayıt "kaydedildi" diyor, ekrandakini yapmıyor.** `KeyringStore.get` depo hata verince `None` döndürüyor (anahtar adıyla `WARNING`); `reload()` sırrı boş okuyor, Ayarlar'daki alan boş başlıyor ve sayfada deponun okunamadığını söyleyen bir satır yok — katman satırı depoyu "kullanımda" gösteriyor; Jira/LLM durum satırları "eksik" diyor, ama kayıttan önce de. Ölçüldü (6E-2 PR9, f639bc5, AppTest, sahte depo), iki yüz. **(1)** Depo okunamıyor, Jira bölümü alan boşken kaydediliyor: "✅ Jira ayarları kaydedildi ve uygulandı!" (`st.success` kaydı), hata ya da uyarı yok; sır silinmiyor (PR8: okunamayan silinmez), `.env` satırı boş; depo okunabilir olunca `reload()` sırrı geri getiriyor, taze oturumda alan yine dolu. **(2)** Depo sayfa açılırken okunamıyor, kayıt anında okunabiliyor (geçici hata): kullanıcı yalnız proje anahtarını değiştirip kaydediyor; `save_settings` boş alanı görüyor, sırrı artık okuyabiliyor ve siliyor; "kaydedildi", uyarı yok — kullanıcının hiç görmediği ve silmediği bir sır gitti. Bir düzeltme iki yüzü birlikte tutmalı: (1)'de "kaydedildi" denmemeli ya da sır gerçekten silinmeli; (2)'de görülmemiş bir değer silinmemeli. Testler: `test_a_save_over_an_unreadable_token_is_not_reported_as_done`, `test_a_token_the_page_could_not_read_survives_an_unrelated_save` (ikisi de xfail(strict); `--runxfail` ile son assert'te kırmızı)~~ | **Kapandı (6E-2 PR10, `25143ad` + `de36783`, 2026-11-18;** kullanıcı kararı (a): iki yüz birlikte). *Önce ölçüldü (cdb23f2):* hata adaptörde yutuluyordu — `KeyringStore.get` "okunamadı" için de `None` döndürüyordu, yani config okunamayanı yoktan ayıramıyordu; (1) ve (2) `--runxfail` ile son assert'te kırmızı; üçüncü yüz (U3) — açılışta alan dolu, kullanıcı boşaltıyor, kayıtta depo okunamıyor: "kaydedildi", `error.os` yok, sır depoda kalıyor, depo düzelince geri geliyor; `KeyringStore.delete` silemeyip okuyamayınca da True ("silindi") döndürüyordu. *Düzeltme:* `get` okuyamayınca `SecretReadError` yükseltiyor, `None` yalnız "yok"; `delete` cevap alamazsa False. `reload()` okunamayan sırları `config.UNREADABLE_SECRETS`'a yazıyor (öteki okuyucular yine `""` alıyor). Ayarlar o alanın altında "⚠️ Kimlik bilgisi deposu bu değeri okuyamadı; alan bu yüzden boş görünüyor. Alanı boş bırakıp kaydetmek kayıtlı değeri silmez; yeni bir değer yazarsanız o kaydedilir." diyor ve alan boşsa sırrı kayda koymuyor — depodaki değere dokunulmuyor; yazılan yeni değer normal kaydediliyor. `save_settings` boşaltılan bir sırrı okuyamıyorsa ya da silme sonrası geri okuyamıyorsa kaydı bütünüyle geri alıyor, `CredentialStoreError` → `error.os` (PR8'in reddedilen silme kuralı). (1)'in PR9 iddiası ("kaydedildi" + geri gelen sır = kusur) uyarıyla birlikte doğru davranış oldu; test yeni iddiayla döndü: uyarı kayıttan önce alanın altında, "kaydedildi", sır duruyor, depo düzelince geri geliyor. Ölçüldü: başka bir oturumun `reload()`'u kümeyi boşaltsa da alan değerle yeniden çiziliyor, silme yok. Testler: `test_a_save_over_an_unreadable_token_does_what_the_page_says` (eski adı `…_is_not_reported_as_done`; xfail(strict) kalktı, iddia değişti), `test_a_token_the_page_could_not_read_survives_an_unrelated_save` (xfail(strict) kalktı, iddia aynen), `test_the_unreadable_warning_is_shown_only_under_an_unreadable_field` (üç vaka), `test_a_new_value_typed_over_an_unreadable_field_is_saved`, `test_clearing_a_token_the_store_can_no_longer_read_is_reported_and_nothing_is_saved`, `test_an_unreadable_llm_key_survives_the_llm_save`, `test_a_reload_from_another_session_does_not_turn_a_hidden_token_into_a_cleared_one`, `test_a_credential_the_store_cannot_read_is_not_deleted` (artık kaydı geri alıyor), `test_an_unreadable_credential_cleared_in_a_batch_puts_the_others_back`, `test_a_delete_that_cannot_be_read_back_undoes_the_save`, `test_a_value_typed_over_an_unreadable_credential_is_still_saved`, `test_a_read_back_the_store_cannot_do_leaves_the_credential_in_env`, `test_reload_names_the_credentials_the_store_could_not_read`, `test_the_unreadable_mark_clears_once_the_store_reads_again`, `test_a_filled_env_value_is_never_marked_unreadable`, `test_a_backend_failure_is_reported_not_swallowed`, `test_a_read_error_names_the_key_and_drops_the_backend_message`, `test_a_delete_that_cannot_be_read_back_is_not_reported_as_done` |
| ~~**Okunamayan depoda API key sessizce değişiyor.** `ensure_api_key` var olan anahtarı `_get_secret` ile okuyor; depo okunamazsa `""` alıp yeni bir anahtar üretiyor ve `save_secret` ile kaydediyor. Çağıranlar API sunucusunun başlangıcı (`config.init(generate_api_key=True)`) ve Ayarlar'ın düğmesi (anahtar `""` görününce etiket "Üret"). Ölçüldü (6E-2 PR10, de36783, sahte depo, `.env` satırı boş, depoda anahtar): depo yazmayı kabul etse de etmese de yeni anahtar `saved=True` ile döndü, okunamayan geri okuma yüzünden `.env`'e düz metin düştü ve `reload()` sonrası geçerli anahtar o; depo yazmayı kabul ettiğinde depodaki eski anahtar da ezildi. Kaynaktan çıkarım: Jira webhook'undaki başlık geçersiz kalır. `SECURITY.md`'nin "an existing key … is reused, not replaced" cümlesi bu durumu kapsamıyor (aynı PR'da sınırı yazıldı)~~ | **Kapandı (6E-2 PR11, `05f0b92` + `c4536d0`, 2026-11-18;** kullanıcı kararları 1 (iii), 2 (a), 3 (a)). *Önce ölçüldü (5b9ed4e, sahte depo):* sunucu başlangıcı (lifespan) okunamayan anahtarın yerine yenisini üretti; depo yazmayı kabul edince eski anahtar ezildi, geri okuma başarısız olduğu için yeni anahtar `.env`'e düz metin düştü (`saved=True`, `WARNING` "falling back to .env"); eski anahtarla `GET /results` ve `POST /webhook/jira` 403 — satırdaki webhook çıkarımı doğruymuş. Ayarlar (AppTest): "henüz üretilmemiş" + "Üret", tek tıkla aynı akış ve "✅ API key kaydedildi". Keşifteki "boş anahtar kimlik doğrulamayı kapatıyor olabilir" çıkarımı ölçüldü ve yanlış: `API_KEY` "" iken her istek 503 (fail-closed, `api_auth.py`). *Düzeltme:* `ensure_api_key(rotate=False)` okunamayan anahtarda hiçbir şey üretmiyor ve yazmıyor; `API_KEY` "" kalıyor, `UNREADABLE_SECRETS`'a `API_KEY` giriyor, günlüğe değer içermeyen bir `ERROR`. Kimlik doğrulamalı uçlar mevcut 503 dalından geçiyor; `detail` yalnız bu durumda "API key could not be read from the credential store; see server log.", hiç ayarlanmamış anahtarın metni aynen; `/health` 200. Bu durumda eski anahtarla gelen istek 403 yerine 503 (HTTP yanıt değişikliği, karar 1 ile onaylı). Depo düzelince yeniden başlatma yeterli. Ayarlar: okunamayan anahtar uyarısı; düğme yalnız onay kutusu işaretliyken etkin, tıklama kodda da denetleniyor; onaylı üretim rotate gibi; depo doğrulayamayıp anahtar `.env`'e düz metin düşerse "kaydedildi" yerine bunu söyleyen uyarı ve yeniden başlatma satırı (`config.api_key_in_plain_text()`). Docker/CI'da keyring yok, yol değişmedi; okunabilir depoda PR8 davranışı aynen. Testler: `test_the_server_start_leaves_an_unreadable_key_alone`, `test_ensure_api_key_names_the_unreadable_key_on_its_own`, `test_the_server_answers_503_with_the_unreadable_text_and_stays_healthy`, `test_the_two_503s_say_different_things` (üç vaka), `test_an_unreadable_api_key_is_named_and_not_offered_freely`, `test_the_button_does_nothing_without_the_tick`, `test_a_ticked_generation_over_an_unreadable_key_says_plain_text`, `test_a_ticked_generation_the_store_confirms_is_reported_saved`, `test_a_key_that_went_unreadable_after_the_page_was_drawn_is_not_saved` (5b9ed4e'de kırmızı); regresyon `test_another_unreadable_credential_does_not_change_the_503`, `test_the_server_start_without_a_store_still_generates_into_env`, `test_the_server_start_keeps_a_readable_stored_key_after_pr11`, `test_a_readable_store_keeps_the_pr8_button` |
| **Okunamayan depoda kurulum sihirbazı çıkıyor.** `is_first_run()` Jira ve LLM "yapılandırılmamış" ve mock kapalıysa True; depo okunamazsa (mock kapalı) bütün sayfaların yerine sihirbaz "ilk kurulum" diye çıkıyor. Sihirbaz boş sır kaydetmiyor; kullanıcı değerleri yeniden girerse depodakilerin üzerine yazılır. Kaynaktan çıkarım, ölçülmedi (6E-2 PR10 keşfi) | **v1.1** (kullanıcı kararı 2a, 2026-11-18; gerekçe: yanıltıcı ekran, sessiz kayıp yok) |
| **Okunamayan depoda Ayarlar'ın durum satırları "eksik" diyor.** Ölçüldü (6E-2 PR10 keşfi, cdb23f2): Jira ve LLM durum satırları `settings.status.jira_missing` / `settings.status.llm_missing`. PR10'dan sonra alanın altındaki uyarı nedeni söylüyor; durum satırı ayrıca söylemiyor | **v1.1** (kullanıcı kararı 2a, 2026-11-18) |
| **Okunamayan bir sırrın üzerine yazarken geri koyma eski değeri bilmiyor.** `save_settings` yeni değeri yazmadan önce önceki değeri okuyamıyorsa "yok" sayıyor; `.env` yazımı sonra başarısız olursa geri koyma depodaki yeni değeri siliyor — okunamayan eski değer `set` ile zaten ezilmişti. Kaynaktan çıkarım, ölçülmedi (6E-2 PR10 keşfi). T1'in "ortak işlem yok" sınırıyla aynı aile | **v1.1** (kullanıcı kararı 2a, 2026-11-18) |

*6E-2 PR13 (2026-11-22):* "Failed result writes are logged, not surfaced"
kaydı kapandı (yukarıda). Kapsam dışı kalanlar:

| Borç | İşaret |
|---|---|
| **Webhook'la gelen bir sonucun kaydedilemediğini arayüz göstermiyor.** Bunu yalnız Jira'nın aldığı yanıt (`persisted: false`) ve sunucu günlüğü (`WARNING`/`ERROR`) biliyor; Analiz > Webhook sekmesi yalnız kaydedilmiş sonuçları okuyor. Göstermek, başarısızlığın kendisini bir yerde saklamayı gerektirir — kaydedilemeyen sonucun yazılamadığı dizinde | **v1.1** (K-E9: yeni yetenek; ~~öneri, kullanıcı onayı bekliyor~~ K-E9 uygulaması, denetleyici, 2026-12-20) |
| ~~**Biçimi yanlış (liste olmayan) geçerli JSON sonuç dosyası sessizce eziliyor.** `analysis_results.json` ya da `webhook_results.json` geçerli JSON ama dizi değilse (ör. bir nesne) okuma onu boş liste sayıyor; `upsert_result` / `append_webhook_result` tek kayıtla üzerine yazıyor ve `True` dönüyor, günlükte hiçbir satır yok. Ölçüldü (6E-2 PR13 keşfi, `950d13d` kodu, PLAN DIŞI): nesne ve düz metin içeren iki dosya da yalnız yeni kaydı taşıyor. Kullanıcı kararı 2a okuma hatasını ve taşınamayan bozuk dosyayı kapsıyor, bu üçüncü koşulu değil. Böyle bir dosya yalnız elle ya da başka bir araçla oluşur~~ — **Kapandı (6E-2 PR14, `b37b39b`, 2026-12-21; kullanıcı kararı (a), 2026-12-20):** biçimi yanlış geçerli JSON — iki sonuç dosyasında dizi olmayan, yoğunluk haritasında nesne olmayan — bozuk JSON gibi okuma anında `<ad>.corrupt-<damga>` adıyla bayt bayt kenara alınıyor; günlükte yol ve iki JSON tür adı olan bir `WARNING` (dosyadan değer yok); okuma boş dönüyor, sonraki yazım yeni bir dosyaya. Kenara alınamazsa 2a: yazıcı yazmıyor, `False`. Biçim denetleyicinin önerisi (UTF-8 kararı 1a'nın emsali). Ölçüldü (`074a87f` kodu): altı içerik (nesne, dize, sayı, `true`, `null`, `{}`) × iki sonuç dosyası ve dört içerik × yoğunluk haritası okumada sessizce boş, dosya yerinde; yazıcı tek kayıtla eziyordu. Yedi HTTP ucunun (`POST /analyze`, `/analyze/bulk`, `/webhook/jira`; `GET /results`, `/results/webhook`, `/risks`, `/blind-spots`) yanıtı dosya yokkenkiyle aynıydı ve aynı kalıyor (durum kodu ve gövde, test). 32 yeni test durumunun 32'si `074a87f` kodunda kırmızı; PR12'nin "biçimi yanlış dosyaya dokunulmaz" testi bu davranışı sabitlediği için tersine çevrildi. 18 mutasyonun 18'i hedefini kırmızıya çevirdi (biri ek bir test durumuyla). `save_defect_density` okumadan yazmaya devam ediyor (yoğunluk türetilmiş veri; bozuk JSON'da da öyle) | ~~**6E** önerisi (2a'nın üçüncü koşulu; K-E9'a açıkça uymuyor — kullanıcı kararı bekliyor)~~ **6E-2 PR14** |

*6E-2 PR14 (2026-12-21):* yukarıdaki satır kapandı. Keşifte ölçülen, kapsam
dışı kalan:

| Borç | İşaret |
|---|---|
| ~~**Dizi geçerli ama elemanları nesne değil.** `analysis_results.json` `[1, "x"]` gibi bir dizi taşıyorsa `upsert_result` `AttributeError` yükseltiyor (dosya aynı kalıyor); `POST /analyze`, `POST /webhook/jira`, `GET /risks` ve `GET /blind-spots` 500 dönüyor, `GET /results` diziyi olduğu gibi veriyor. `webhook_results.json`'da `append_webhook_result` yeni kaydı ekleyip `True` dönüyor, `GET /results/webhook` diziyi veriyor. Ölçüldü (6E-2 PR14 keşfi, `074a87f` kodu, PLAN DIŞI). Düzeltmek HTTP durum kodlarını değiştirir (500 → 200), önce kullanıcı kararı gerekir. Böyle bir dosya yalnız elle ya da başka bir araçla oluşur~~ — **Kapandı (6E-2 PR15, `21c6b78`, 2026-12-21; kullanıcı kararları (a), 1a ve 2a, 2026-12-21):** iki sonuç dosyasında elemanlarından biri nesne olmayan bir dizi ve yoğunluk haritasında değeri nesne olmayan bir modül de "biçimi yanlış": dosya BÜTÜNÜYLE — karışık dizinin geçerli kayıtları dahil, ayıklama yok — okuma anında `<ad>.corrupt-<damga>` adıyla bayt bayt kenara alınıyor; günlükte yol ve JSON tür adları olan bir `WARNING` ("expected array of objects, found array containing number, string."; dosyadan değer ya da anahtar yok); kenara alınamazsa 2a. Yalnız eleman türü denetleniyor, nesnelerin içi değil (aşağıda, v1.1). Ölçüldü (`d03a320` kodu, altı içerik × iki sonuç dosyası × yedi uç = 84 yanıt, yoğunluk ayrı): PR14 keşfinin ölçümü tuttu, ek olarak `POST /analyze/bulk` iki anahtarı da atlıyordu (servis `AttributeError`'ı yutuyordu) ve yoğunlukta değeri `1`, `null` ya da `[1]` olan modül `GET /risks`'i 500'e düşürüyordu. Kullanıcının onayladığı değişiklikler, yalnız bu durumlarda: analiz dosyasında `POST /analyze`, `POST /webhook/jira`, `GET /risks`, `GET /blind-spots` 500 → 200, `POST /analyze/bulk` "atlandı" gövdesi → dosya yokkenki gövde, `GET /results` bozuk dizi → `[]`; webhook dosyasında `GET /results/webhook` → `[]`; yoğunlukta `GET /risks` 500 → 200. Değişen her yanıt dosya yokkenki yanıtın aynısı, öteki yanıtlar aynı (test; keşif betikleri `21c6b78`'de yeniden koşuldu: 126 yanıttan 42'si değişti, 42'si onaylı listede). 46 yeni test durumunun 33'ü `d03a320` kodunda kırmızı, 13'ü bekçi. 15 mutasyonun 15'i hedefini kırmızıya çevirdi. `save_defect_density` okumadan yazmaya devam ediyor | ~~**6E** önerisi (K-E9'a açıkça uymuyor — HTTP değişikliği; kullanıcı kararı bekliyor)~~ **6E-2 PR15** |

*6E-2 PR15 (2026-12-21):* yukarıdaki satır kapandı; yoğunluk haritasının
değeri nesne olmayan modülü de aynı PR'da (karar 2a). Keşifte ölçülen, kapsam
dışı kalan:

| Borç | İşaret |
|---|---|
| **Sonuç kayıtlarının ve yoğunluk haritasının alanları doğrulanmıyor.** PR15'ten beri elemanların türü denetleniyor, nesnelerin içi değil. Ölçüldü (6E-2 PR15 keşfi, `d03a320` kodu; `21c6b78`'de yeniden koşuldu, hiçbiri değişmedi): `analyzed_at` karışık türdeyse (sayı ile dize, ya da `null` ile dize) `GET /risks` 500 (`TypeError`), hepsi sayıysa 500 (`RiskSummary` doğrulaması); `affected_modules` `null` ya da sayıysa `GET /blind-spots` 500; **`affected_modules` dize olunca (ör. `"Payment"`) sonuç sessizce yanlış, 200: dize karakter karakter dolaşılıyor ve modül "analiz edilmemiş riskli modül" listesinde kalıyor**; yoğunlukta `bug_density` dize ya da `null` ise `GET /risks` 500 (doğrulama; sonraki analiz haritayı okumadan yeniden yazdığı için kendiliğinden düzeliyor). `bug_key` sayı ve boş nesne sorun çıkarmıyor. Webhook sekmesinde `query` dize değilse `[:60]` kesmesi `TypeError` verir (kaynak okuması, ölçülmedi). ~~Böyle bir dosya yalnız elle ya da başka bir araçla oluşur~~ *Öncül düzeltmesi (6E-2 PR16, PLAN DIŞI, `01cd4b2` kodu, sahte LLM ile ölçüldü):* `analyzed_at`, `bug_key` ve yoğunluk alanları için öyle, **LLM'den gelen alanlar için değil**. ~~`affected_modules`, `test_scenarios`, `recommended_actions` (dize, `null`, sayı, nesne) yanıttan doğrulanmadan diske yazılıyor, webhook'ta iki dosyaya birden; `reasoning` (`null`, sayı, nesne) de öyle, ama metinde maskelenen bir değer varsa kayıttan önce düşüyor (`POST /analyze` 500, kayıt yok); `BugRiskResult` doğrulaması kayıttan sonra: `POST /analyze` 400, `/analyze/bulk` ve `/webhook/jira` 500 dönüyor ama kayıt diskte kalıyor. `affected_modules` `null` ya da sayıysa sonraki her `GET /blind-spots` 500.~~ — **Bu yarı kapandı (6E-2 PR17, `8a641c5`, 2026-12-22;** kullanıcı kararı 3a, 2026-12-22): servis dört alanın türünü yazımdan önce denetliyor (`_llm_fields_are_valid`). Yanlış tür varsa sonuç dosyaları da yoğunluk haritası da bayt bayt aynı kalıyor, tek bir `WARNING` alan adını, beklenen ve bulunan türü yazıyor, değer taşımıyor; dönüştürme yok. Üç ucun durum kodu ve gövdesi değişmedi (sahte LLM, 118 durum, `0e53cf6` ile `8a641c5` karşılaştırıldı: fark 0; dosyalar yalnız yanlış türlü 91 durumda farklı). Kanıt: `tests/test_llm_output_validation.py`, 92 durum, ve iki sayfa testi; 83'ü `0e53cf6`'da kırmızıydı; 22 mutasyonun 22'si kırmızı (23.'sü eşdeğer, öngörüldü). Arayüzde (`ui/results.py`) dize olan bir liste harf harf madde oluyor; sayı olan bir liste ve sayı ya da `null` olan bir `analyzed_at` `TypeError` veriyor. Gerçek bir modelin bunu ne sıklıkla yaptığı ölçülmedi | Dosyadan okunan alanlar: **v1.1** (kullanıcı kararı 3a, 2026-12-21; K-E9: şema doğrulaması yeni yetenek). ~~LLM'in yanlış türde verdiği alanların doğrulanmadan yazılması: 6E-2 PR17~~ kapandı (`8a641c5`) |
| **Bilinen sınır — karantina adındaki damga saniye çözünürlüklü.** `_quarantine` dosyayı `<ad>.corrupt-%Y%m%d-%H%M%S` adına taşıyor; aynı dosya aynı saniyede ikinci kez kenara alınırsa hedef ad zaten var. Windows'ta ölçüldü (6E-2 PR15, `21c6b78` kodu, saat sabitlenerek): ikinci taşıma `FileExistsError` veriyor, `_quarantine` `False` dönüyor; okuma boş, yazıcı 2a ile yazmıyor; ilk kopya ve dosya bayt bayt yerinde (güvenli taraf). Linux'ta (`os.rename` hedefin üzerine yazar) aynı saniyedeki ikinci karantina ilk kopyayı ezebilir; pratikte aynı dosyanın bir saniye içinde iki kez bozulmasını gerektirir (eşzamanlı iki okuyucu bunu doğurmaz: ikinci rename kaynağı bulamaz). Python belgesi; Linux'ta ölçülmedi | **v1.1** bilinen sınır (kullanıcı kararı (a), 2026-12-22; önce K-E9 uygulaması, denetleyici, 2026-12-21 — "güvenli taraf" öncülü yalnız Windows'ta geçerli) |

*6E-2 PR17 (2026-12-22):* yukarıdaki ilk satırın LLM yarısı kapandı; dosyadan
okunan alanlar v1.1'de kalıyor. Keşifte ölçülen, kapsam dışı kalan:

| Borç | İşaret |
|---|---|
| **Analiz sayfası, LLM'in liste yerine sayı verdiği bir sonucu çizerken düşüyor.** `affected_modules` sayıysa `display_analysis_result` `TypeError` veriyor (`'int' object is not iterable`); sayfanın kalanı, "kaydedilemedi" uyarısı da içinde, çizilmiyor. Toplu sekmede o bug'dan sonraki sonuçlar da görünmüyor. Ölçüldü (sahte LLM, `0e53cf6` ve `8a641c5`, davranış aynı). PR17'den beri böyle bir kayıt diske yazılmıyor, yani hata yalnız o anki ekranda. `null`, dize, nesne ve karışık listede sayfa çiziliyor ve uyarı görünüyor. Gerçek bir modelin bunu ne sıklıkla yaptığı ölçülmedi | **v1.1** (kullanıcı kararı (a), 2026-12-22) |

### `api.py`: istisna metni yanıta giren öteki uçlar

`POST /refresh`'in `detail`'i 2026-11-17 kararıyla sabitlendi (yukarıda,
"`JiraClient` kusurları"). Aynı karar başka bir ucun yanıtını değiştirmiyor
(kalıcı kural: bir HTTP ucunun yanıtı değişecekse önce karar). Bu PR'da
yalnız listelendi; ~~sahipler K-E9 önerisi, kullanıcı onayı bekliyor.~~
*Bayat (2026-11-22):* sahipleri hemen aşağıdaki 2026-11-17 kararları verdi.

*Kararlar (kullanıcı, 2026-11-17):* 3a — `LLMError` ve genel `Exception`
dalları `/refresh` kararının genişletilmesiyle düzeltilir (durum kodu aynı,
sabit `detail`, ayrıntı `logger.exception` ile günlüğe); 6E-2 PR7'de yapıldı.
4a — 4xx ve 429 dalları v1.1.

| Borç | İşaret |
|---|---|
| `POST /analyze`: `ValueError` (400), `BugNotFoundError` (404), `RateLimitError` (429) `detail=str(e)`; `POST /webhook/jira`: `RateLimitError` (429) `str(e)`. Metinleri uygulama yazıyor ve çağıranın işine yarıyor. *6E-2 PR7 keşfi (ölçüldü, pydantic 2.14.1):* `ValidationError` bir `ValueError` alt sınıfı; `/analyze`'ın `try` bloğundaki `BugRiskResult(**result)` bozuk bir analiz sonucunda doğrulama hatası verirse yanıt 400 ve pydantic'in metni olur — sunucu hatası istemci hatası gibi görünür. Ölçülmedi: servisin böyle bir sonuç döndürüp döndürmediği | **v1.1** (kullanıcı kararı 4a, 2026-11-17; "istisna metinleri çevrilmiyor" satırıyla aynı aile) |
| ~~`POST /analyze`: `LLMError` (500) `"LLM analysis failed: {e}"` — sağlayıcı SDK'sının metni; yol taşımaz ama sağlayıcı yanıtından parça taşıyabilir (kaynaktan çıkarım)~~ | **Kapandı (6E-2 PR7, `e8c61f8`, 2026-11-17;** kullanıcı kararı 3a). 500, `detail` "LLM analysis failed; see server log.", istisna `logger.exception` ile günlüğe — bu dal önceden hiç günlüğe yazmıyordu. Test: `test_a_failed_endpoint_answers_a_fixed_sentence_and_logs_the_error[analyze-llm-error]` |
| ~~Genel `Exception` dalları, hepsi 500 ve `{e}` ile: `POST /analyze` "Analysis failed", `POST /webhook/jira` "Webhook analysis failed", `GET /patterns` "Pattern detection failed", `GET /duplicates/{bug_key}` "Duplicate search failed" (bu dal günlüğe `exc_info` da yazmıyor), `GET /blind-spots` "Blind spot detection failed". `/refresh`'teki sınıf: bir `OSError` yolu, yani hesap adını taşıyabilir~~ | **Kapandı (6E-2 PR7, `e8c61f8`, 2026-11-17;** kullanıcı kararı 3a). Hepsi yine 500; `detail` sırasıyla "Analysis failed; see server log.", "Webhook analysis failed; see server log.", "Pattern detection failed; see server log.", "Duplicate search failed; see server log.", "Blind spot detection failed; see server log."; istisna `logger.exception` ile günlüğe (duplicates artık traceback'li). Uç adı düzeltmesi: gerçek yol `GET /patterns/{bug_key}/duplicates`. M11 kodunda beş vakanın beşi `detail`'de kırmızıydı, yanıtta hesap adlı yol vardı. Test: aynı parametreli testin `analyze-other-error`, `webhook`, `patterns`, `duplicates`, `blind-spots` vakaları |

İstisna olmayan iki yankı listeye alınmadı: webhook'un "Unsupported webhook
event: {event}" ve duplicates'in "Bug '{bug_key}' not found." metinleri isteğin
kendi girdisini geri veriyor.

### Temizlik — Faz 7 (K-E9 sahiplikleri, 2026-11-17)

| Borç | İşaret |
|---|---|
| ~~`jira_client.py`'nin tavan `WARNING` satırı hâlâ "Narrow the JQL." diyor; arayüz metni 6E-2 PR5 EK-1'de (B(a), 2026-11-13) JQL tavsiyesinden arındırıldı, çünkü JQL kullanıcıya açık değil~~ | **Kapandı (Faz 7a, `49ddd7f`, 2026-12-25).** Tavsiye kalktı, sayılar duruyor |
| ~~`ui/shell.py` `sidebar.sync.truncated`'a `count=` geçiriyor; metinde yer tutucu yok, değer kullanılmıyor~~ | **Kapandı (Faz 7a, `1cd6ceb`, 2026-12-25).** Her `t()` çağrısının mesajdaki yer tutucuları tam olarak geçirdiği testle tutuluyor |
| ~~`sidebar.sync.truncated` metninde öteki kenar çubuğu uyarılarındaki "⚠️ " öneki yok (ör. `sidebar.no_bugs`, `sidebar.jira.unconfigured`)~~ | **Kapandı (Faz 7a, `b64953c`, 2026-12-25; testi `06f6ff7`)** |
| ~~`config.py`'nin `save_settings`'i (`ensure_api_key` de `save_secret` üzerinden bu yoldan kaydediyor) depo yazmayı kabul edip değeri geri okuyamadığında "Could not store %s in the credential store; falling back to .env." `WARNING`'ini yazıyor (`config.py:593–599`; `%s` anahtar adı). Bu durumda depo yazmayı reddetmedi; metin nedeni yanlış söylüyor. API key için Ayarlar'daki düz metin uyarısı 6E-2 PR11'de eklendi; bu satır yalnız günlük metni~~ | **Kapandı (Faz 7a, `c095c6d`, 2026-12-25).** Reddedilen yazma ile geri okunamayan yazmanın ayrı cümlesi var; ikisi de yalnız anahtarın adını yazıyor |
| ~~Atomik JSON yazımı iki kopya: `jira_client._write_json_atomically` (6E-2 PR5) ve `ResultsRepository._write_json` (6E-2 PR13). Ortak yardımcıya taşınmadı, çünkü PR12'nin yarıda-kalan-yazım testi `results_repository.open`'ı modül düzeyinde yamalıyor ve `jira_client.py`'ye dokunmamak PR5'in testlerini kendiliğinden koruyordu. Birleştirmede iki modülün testleri yamayı yeni yere taşımalı~~ | **Kapandı (Faz 7a, `9febb16`, 2026-12-25).** Tek yardımcı `adapters/json_file.py`; sonuç dosyalarının kilidi ve sınırlı yeniden denemesi duruyor, `bugs.json` de yeniden denemeyi kazandı |

---

## Faz 7a: kurulum ve açılış ölçümü

*2026-12-24, 7a'nın 1. PR'ı.* Üç kurulum yolu depo dışında, geçici ortamlarda ve
geçici kullanıcı klasörüyle ölçüldü (Python 3.11.9, Windows, pip önbelleği
boş). İşletim sisteminin kimlik deposu kapatıldı, gerçek anahtar kullanılmadı.

| | `pip install -e ".[desktop]"` | wheel | `pipx install` |
|---|---|---|---|
| Süre | 409 s | 387 s | 395 s |
| `data/` ve `.env` | proje klasörü | çalıştırılan klasör | çalıştırılan klasör |
| İki farklı klasörden | aynı veri | ayrı veri | ayrı veri |
| `module-map.json` | var | yok | yok |
| Dil dosyaları | var | var | var |
| Demo | çöküyordu; pinle 20 kayıt | boş, 0 kayıt | boş, 0 kayıt |

Pin eklendikten sonra README'nin komutlarıyla kurulan taze ortamda `tokenizers`
dışında elliden fazla dolaylı paket CI'ın kısıtından yeniydi. Üç sayfa, arama,
pattern ve kopya tespiti kısıtlı ortamla aynı sonucu verdi; `[webhook]` ekiyle
API de açıldı. Gerçek LLM ve Jira çağrısı yapılmadı.

*2026-12-24, 7a'nın 2. PR'ı.* Kurulum değişikliklerinden sonra, aynı makinede ve
aynı koşullarda. `BASLAT.bat` tek başına koştu (2026-12-25). pipx süreleri başka
indirmelerle aynı anda, kısıtsız olan ayrıca dolu pip önbelleğiyle ölçüldü;
süreler birbiriyle karşılaştırılmaz.

| | `BASLAT.bat` | README'nin pipx komutu | pipx, depo kopyasından, kısıtsız |
|---|---|---|---|
| Süre | 476 s; ikinci açılış 14 s | 609 s | 211 s ve 265 s |
| `data/` ve `.env` | proje klasörü | ölçülmedi (komut `main`'i kurar, o gün eski kod) | `~/.defect-risk-analyzer` |
| Demo | ölçülmedi, ilk kurulum sihirbazı açılıyor | ölçülmedi (aynı neden) | 20 kayıt (TR ve EN); 5 ve 3 pattern |
| Dinlenen adres | 127.0.0.1 | ölçülmedi | 127.0.0.1 |

- Kısıtlı kurulum Windows'ta 112 paket: 110'u dosyadaki ya da doğrudan
  pinlerdeki sürümde, farklı sürüm yok. Dosyada olmayan ikisi `colorama` ve
  `tzdata`; `uvloop` Windows'ta kurulmuyor.
- `dra` hiç Streamlit kullanmamış bir kullanıcıda: önce "Email:" sorusunda
  bekliyordu, sonra 3,4 saniyede açıldı. Tarayıcı açılıyor, adres 127.0.0.1.
- Ölçülmedi: Docker imajı (motor kapalı), Python 3.12 ve 3.13, macOS ve Linux
  (ilk koşu `install-check.yml`).

*2026-12-25, 7a'nın 3. PR'ı.* Kod temizliği ve iki doğrulama:

- **Kurulum denetimi** (`install-check.yml`, PR #109'daki koşu 51669363790) üç
  işletim sisteminde yeşil. pipx kurulumu, iki dilde demo ve panelin açılışı
  birlikte: Ubuntu 24.04'te 40 s, macOS 15'te 73 s, Windows 2025'te 119 s. Yavaş
  bir ağda yalnız indirme 5 dakikayı aşabiliyor (yukarıdaki tablo).
- **Sır izi.** Panel ve API, sahte sırlar ve kişisel metinle, sahte Jira ve LLM'e
  karşı koştu; bağlantıların reddedildiği yol da denendi. Sırlar `.env` dışında
  hiçbir dosyada yok (günlükler, JSON'lar, ChromaDB). Bug metni `bugs.json`,
  sonuç dosyaları ve ChromaDB'de; `INFO` günlüğünde yok. `anon_map.json`
  yazılmadı.
- **Kimlik deposu.** `desktop` ekiyle, gerçek Windows deposunda, üç sahte
  değerle: üçü de taşındı, `.env`'deki satırlar kaldı ve boşaldı, panel yeniden
  başlatılınca değerleri depodan okudu. Kayıtlar programın kendi yoluyla
  silindi, deponun kayıt listesi önceki haline döndü. macOS ve Linux depoları
  denenmedi.

| Borç | İşaret |
|---|---|
| ~~**Panel ağa açıktı.** `dra`, `BASLAT.bat` ve README'nin `streamlit run` komutu adres vermiyordu, Streamlit bütün arayüzleri dinliyordu ve panelde giriş yok. Ayarlar sayfası kayıtlı anahtarları tarayıcıya gönderdiği için aynı ağdan sayfayı açabilen biri onları okuyabilirdi. `docker-compose.yml` de portu bütün arayüzlerde yayınlıyordu~~ — **Kapandı (Faz 7a, `3e8c204`, 2026-12-24):** varsayılan `127.0.0.1`; dinlenen adres üç başlatma yolunda işletim sisteminden doğrulandı. Docker'da yalnız `docker compose config` çıktısı ölçüldü, konteyner çalıştırılmadı (*2026-12-25:* çalıştırıldı, port yalnız `127.0.0.1`'de). Bilinen sınır: depo kökündeki `.streamlit/config.toml`, kullanıcının ev klasöründeki Streamlit ayarını ezer; ağa açmanın yolu `STREAMLIT_SERVER_ADDRESS` | ~~durma kuralı: güvenlik, normal kullanım~~ |
| ~~**Taze kurulum ilk bug'da çöküyordu.** chromadb 0.6.3 `tokenizers>=0.13.2` istiyor ama 1.0.0'ın (2026-12-15) kaldırdığı `enable_truncation` ve `enable_padding`'i çağırıyor. CI kısıtla 0.23.3 kurduğu, testler de ChromaDB'ye dokunmadığı için görünmedi~~ — **Kapandı (Faz 7a, `c7127b6` ve `2181993`, 2026-12-24):** `tokenizers==0.23.3` doğrudan pin, iki test tutuyor. 15 Aralık ile bu düzeltme arasında kurulmuş bir ortam kendiliğinden düzelmez: `BASLAT.bat` paketleri yalnız ilk açılışta kurar; `pip install -r requirements.txt` yeniden çalıştırılır | ~~durma kuralı: ana işlev çalışmıyor~~ |
| **Ayarlar sayfası kayıtlı sırları tarayıcıya gönderiyor.** Jira token'ı ve LLM anahtarı, parola alanının değeri olarak sayfayla birlikte gidiyor (sahte değerlerle ölçüldü). Panel artık yalnız bu bilgisayara açık; ağa bilerek açan kullanıcı için `.env.example` ve README uyarıyor | **v1.1** (kullanıcı kararı, 2026-12-24) |
| ~~Örnek veri (`data/sample_bugs*.json`) wheel'e girmiyor: wheel ve pipx kurulumunda demo modu boş açılıyor~~ — **Kapandı (Faz 7a, `cca9457`, 2026-12-24)** | ~~**Faz 7**~~ |
| ~~`dra` ilk açılışta Streamlit'in "Email:" sorusunda bekliyor; Enter'a basınca açılıyor~~ — **Kapandı (Faz 7a, `b6f2c71`, 2026-12-24)** | ~~**Faz 7**~~ |
| `BASLAT.bat`'ın ilk paket kurulumu yarıda kalırsa `.venv` geride kalıyor ve sonraki açılış paket kurulumunu atlıyor. Ölçüldü (ağ zaman aşımı): ilk açılış `[HATA] Bagimliliklar yuklenemedi.` deyip duruyor, ikincisi Streamlit kurulu olmadığı hâlde "Uygulama hazir!" diyor ve panel açılmıyor. Çözümü `.venv` klasörünü silip yeniden çalıştırmak | **v1.1** (durma kuralı) |
| Kısıtlı pipx komutu Intel Mac'te ve macOS 13'te kurulmuyor: `onnxruntime` 1.31.0'ın macOS paketi yalnız Apple işlemci ve macOS 14+ için (uv ile çözüldü, Mac'te denenmedi; 1.32.0'da da öyle, 2026-12-25). Kısıtsız kurulum orada 1.23.2'ye çözülüyor; README söylüyor | **v1.1** (durma kuralı) |
| `constraints_check.py --help` Türkçe Windows'ta çıktısı dosyaya ya da boruya verilince `UnicodeEncodeError` veriyor (docstring'deki `∪`). CI'ı etkilemiyor | **v1.1** (durma kuralı) |
| ~~**Parola kutusundan Tab ile çıkınca yazılan kayboluyordu.** Streamlit 1.68, Tab'da odağı kutunun kendi "göster" düğmesine taşıyor ve yazılanı sunucuya göndermiyor. Ayarlar'da Jira token'ı, Groq ve OpenAI anahtarı için: eski değer kaydedilip "kaydedildi" deniyordu, silinen anahtar kullanılmaya devam ediyordu, "Test Et" eski anahtarı sınıyordu. Sihirbazda yazılan anahtar "girilmedi" sayılıyor, girilip sonra silinen anahtar kaydediliyordu~~ — **Kapandı (Faz 7a, `baca319`, 2026-12-25):** alanlar ve düğmeleri aynı formda. Gerçek tarayıcıda (Edge 159) ölçüldü: Ayarlar'ın üç kutusu yedi yolda, hem `.env` hem sahte bir depoyla; sihirbazın üç kutusu altı yolda. "Kaydedildi" görünen her durumda yeni değer diskte | ~~durma kuralı: güvenlik, normal kullanım~~ |
| Parola kutularının formda olması Streamlit 1.68.0'ın yukarıdaki davranışı için. Sayfa testleri tarayıcı kullanmadığından davranış değişse de görmez; `test_every_password_field_is_in_a_form_that_enter_does_not_submit` yalnız formu tutar | Tetikleyici: **streamlit yükseltildiğinde** — form hâlâ gerekli mi, gerçek tarayıcıda bak. *2026-12-25, 1.69.0:* gerekli; formsuz denemede Tab yazılanı yine kaybettiriyor. Formlu 60 yolun hepsi doğru |
| `BASLAT.bat` paneli `2>&1 > data\dashboard.log` ile başlatıyor. Bu sırayla hata çıkışı dosyaya değil pencereye gider (aynı sıra küçük bir komutla ölçüldü), Python'un uyarı ve hataları da oraya yazılır; ekrandaki "ayrıntı uygulama günlüğünde" diyen mesajların karşılığı `dashboard.log`'da bulunmaz. Doğru sıra `> dosya 2>&1`. *2026-12-25:* bilerek v1.1'de: bugün hata pencerede görünüyor, yönlendirme düzeltilirse kullanıcı hatayı göremez. İkisi birlikte ele alınmalı. Dosyanın yeni adı `START.bat` | **v1.1** (denetleyici kararı, 2026-12-25) |
| `docker-compose.yml`'ın isteğe bağlı `webhook` servisi portunu bütün ağ arayüzlerinde yayınlıyor (`${API_PORT:-8000}:8000`); panel ise yalnız `127.0.0.1`'de. API anahtarı zorunlu: anahtarsız istek 401, yanlış anahtar 403 (konteynerde ölçüldü). Yalnız bu bilgisayara açmak için bugün compose dosyasındaki satırı değiştirmek gerekiyor | **v1.1** (durma kuralı) |
| Aynı modül pasta ve haftalık grafikte farklı renkte: renkler modüle değil, grafikteki sıraya veriliyor. Örnek veride Authentication birinde mor, ötekinde koyu pembe. Önceden de böyleydi | **v1.1** (durma kuralı) |
| `START.bat` ve `STOP.bat`, 8501'i (`STOP.bat` 8000'i de) kullanan süreci kime ait olduğuna bakmadan zorla kapatıyor; portu Docker yayınlıyorsa Docker'ın kendi süreci kapanabilir (çıkarım, denenmedi) | **v1.1** (kullanıcı kararı, 2026-12-25) |

*2026-12-25, 7a'nın 4. PR'ı.* Docker, geçici bir depo kopyasında ve ayrı bir
compose projesiyle ölçüldü; `Dockerfile`'ın 2. PR'da eklenen kısıt satırlarının
ilk denemesi:

- İmaj kuruldu (Python 3.11.15, 112 paket, `pip check` temiz). Panel ve API
  sağlıklı duruma geçti, yeniden başlama yok, günlükte traceback yok.
- Panelde 20 örnek bug, beş grafik, liste araması, 6 pattern ve kopya araması
  (AP-101 için 3 sonuç) gerçek tarayıcıda çalıştı. Panel portu bilgisayarda
  yalnız `127.0.0.1`'e bağlı.
- `webhook` profili: `/health` 20 bug bildiriyor, anahtarsız üç istek 401,
  anahtarla pattern ve kopya araması 200.
- Ölçülmedi: gerçek LLM ve Jira; macOS ve Linux'ta Docker.

`START.bat` ve `STOP.bat` yeni adlarıyla baştan sona **çalıştırılmadı**: 8501'i
ölçüm sırasında başka bir süreç kullanıyordu ve iki dosya da portu tutan süreci
zorla kapatıyor. İçlerinde yalnız dosya adı ve bir yorum değişti; eski adla
baştan sona deneme yukarıda. `START` cmd'nin iç komutu olduğu için ad ayrıca
denendi: PowerShell, cmd ve çift tıkta doğru dosya çalışıyor.

## Faz 7b-1: bağımlılık tazelemesi

*2026-12-25.* Dolaylı paketler, en geç 2026-12-22'de yayımlanmış sürümlere
tazelendi; doğrudan paketlerde yalnız openai 3.74.1 ve streamlit 1.69.0. Kısıt
dosyası 120 paketten 119'a indi: 66'sının sürümü değişti, 52'si aynı.

- **Giren:** `tzdata` (python-dateutil 4 onu her sistemde istiyor). **Çıkan:**
  `six` (python-dateutil 4 ve kubernetes 37.0.3 bıraktı), `backoff` (posthog 8
  bıraktı).
- **Büyük sürüm atlayan:** posthog 7.68.0 → 8.20.1, pyarrow 25.0.1 → 26.0.1,
  python-dateutil 2.9.0 → 4.0.0, flatbuffers 25.12.19 → 26.12.11.
- **Eski sürümde tutulan:** watchdog 6.0.0 (aşağıdaki satır).

Eski ve yeni sürümler aynı makinede karşılaştırıldı:

| | Eski | Yeni |
|---|---|---|
| Skorlar (iki dil, iki tarih, altın set) | — | aynı |
| 90 API yanıtı (200 ve sekiz hata kodu) ve OpenAPI şeması | — | aynı |
| 140 metnin vektörü; pattern, kopya ve sorgu sonuçları | — | aynı, fark 0 |
| Dört sayfa ve sihirbaz, TR ve EN, ekran görüntüsü | — | görünür fark yok |
| 1.000 kayıtta ilk yükleme (ikişer koşu) | 35,2 ve 33,9 s | 33,8 ve 35,3 s |
| Aynı yüklemede tepe bellek | 720 MB | 723 MB |
| Ayarlar sayfasının açılışı | 0,9 s | 0,9 s (watchdog 7 ile 3,4–5,4 s) |

Günlüklerde yeni uyarı yok; chromadb'nin posthog'la verdiği "capture() takes 1
positional argument" satırları iki tarafta da aynı. pip-audit kapısı yeşil:
aynı sekiz bulgu, yeni yok. Sekizinin de düzeltmesi hâlâ yok (PyPI ve OSV,
2026-12-25) ve gerekçeleri yeni sürümlerle de geçerli: dört sayfa açılırken
`orjson.dumps` ve `orjson.loads` çağrısı 0, `PIL.ImageMath` yüklenmiyor.

Streamlit 1.69.0 yeni bir "Agent API" getiriyor (`/_stcore/agent/…`). Varsayılan
olarak kapalı; çalışan panelde istekler 403 ve 400 döndü.

Taze kurulum, Windows'ta yalıtılmış kopyalarda ve hepsi aynı anda (süreler ağ
hızına bağlı, birbiriyle karşılaştırılmaz):

- `START.bat`: ilk kurulum 708 s, ikinci açılış 14 s; adres yalnız `127.0.0.1`,
  `pip check` temiz. `STOP.bat` paneli kapattı ve portu boşalttı. İkisinin yeni
  adlarıyla baştan sona ilk denemesi.
- pipx, kısıtla 416 s ve kısıtsız 415 s: iki dilde 20 örnek bug, arama, pattern
  ve panel çalışıyor.
- Docker: imaj kuruldu, panel ve `webhook` API'si sağlıklı, dolaylı paketler
  dosyadaki sürümlerde, günlükte traceback yok.

Ölçülmedi: gerçek LLM ve Jira çağrısı; macOS ve Linux masaüstü.

| Borç | İşaret |
|---|---|
| **watchdog 6.0.0'da tutuluyor.** Windows'ta watchdog 7 (7.0.0, 7.1.0 ve 7.1.1 ölçüldü) bir klasörü izlemeyi bırakırken klasör başına yaklaşık 1 saniye bekliyor, 6.0.0'da bekleme yok; Streamlit bunu sayfa açılırken yapıyor. Linux'ta fark yok. Kısıtsız bir Windows kurulumu 7.1.1'i alır ve sayfaları yavaş açar; belgelenen Windows komutlarının hepsi kısıtlı. Ölçüm yolu: üç klasör için `Observer.schedule`, sonra `unschedule` süresi (6.0.0'da 0,001 s, 7'de 2–3 s) | Tetikleyici: **watchdog 7.1.1'den yeni bir sürüm çıktığında ya da streamlit 6'yı kabul etmediğinde** (bugün `<8,>=2.2.0`); düzelmişse `tests/test_constraints_file.py`'deki `HELD_BACK` satırı ve `CONTRIBUTING.md`'deki komut birlikte değişir |

## Faz 7b-2: herkese açık demo ve README

**Where:** [`demo/`](../demo/app.py),
[`config.py`](../src/defect_risk_analyzer/config.py) (`DEMO`),
[`demo_index.py`](../src/defect_risk_analyzer/adapters/demo_index.py),
[`README.md`](../README.md), [`README.tr.md`](../README.tr.md)

*2026-12-25.* `DRA_DEMO=1` programı herkese açılabilecek hâle getirir (karar 3a):
yalnız İngilizce örnek veri; `.env`, kimlik deposu ve Jira okunmaz, LLM çağrısı
yapılamaz, diske yazılmaz. Anahtar yokken TR ve EN'de 24 sayfa durumunun öğe
ağacı (1.020 öğe) önceki sürümle birebir aynı.

**Streamlit Cloud, belgeye göre** (`streamlit/docs`, 2026-12-25):

| Soru | Cevap |
|---|---|
| Yalnız bağımlılık dosyası mı kuruluyor? | Evet; paketin kendisi kurulmaz. `demo/app.py` bu yüzden `src/`'yi yola ekler |
| Dosyayı önce nerede arıyor? | Giriş dosyasının klasöründe, sonra kökte. `demo/requirements.txt` bu yüzden var |
| `server.address = 127.0.0.1` yayını engelliyor mu? | Belgeden kesinleşmiyor: Cloud'un değiştirdiği ayarlar listesinde yok. `demo/.streamlit/config.toml` adresi yalnız demo için `0.0.0.0` yapar; konteynerde ölçüldü. Cloud'da **ölçülmedi, ilk yayında görülecek** |
| Bellek | En az 690 MB, en çok 2,7 GB (belge "Şubat 2024" diyor) |

**Yerelde taklit** (Debian 11, Python 3.11, yalnız `demo/requirements.txt`, 690 MB
sınır, Cloud'un seçenekleri, depo kökünde tuzak `.env` ve `data/`, ortamda tuzak
anahtarlar):

- 36 paket; `pip` ile 96 s, `uv` ile 16 s. Hepsi kısıt dosyasındaki ve
  `requirements.txt`'teki sürümde. ChromaDB, groq ve openai kurulmuyor.
- Tepe bellek 197 MB. İlk sayfa 2,3 saniyede, ilk grafik 4,4 saniyede geldi.
- Tuzakların hiçbiri açılmadı ve ekranda ya da günlükte görünmedi; ziyaretçinin
  yazdığı metin de. Dışarı giden tek bağlantı Streamlit'in kendi IP sorgusu.
- Anahtar unutulursa ya da `true` diye tırnaksız yazılırsa üç sayfa da yalnız bir
  uyarı gösterir. Cloud, sır dosyasındaki tırnaksız `true`'yu ortama aktarmıyor
  (Streamlit'in kodu); doğrusu `DRA_DEMO = "1"`.

**ChromaDB neden yok:** Debian 11'in sqlite'ı 3.34.1, ChromaDB 3.35 istiyor. Bilinen
çözüm yeni bir bağımlılıktı. Pattern ve kopya uzaklıkları bunun yerine önceden
ölçülüp dosyaya yazıldı; sonuç gerçek ChromaDB ile birebir aynı (6 pattern, 0
kopya). Örnek bug'lar değişip dosya değişmezse `test_demo_mode.py` kırmızı.

**README'nin komutları** çalıştırıldı (envanter 18):

| Komut | Ortam | Sonuç |
|---|---|---|
| `pipx install …` (harfiyen, GitHub `main`), `dra` | Windows, boş kullanıcı klasörü | 502 s (yavaş ağ, üç kurulum aynı anda); panel 4 s'de açıldı |
| `pipx inject defect-risk-analyzer keyring` | aynı kurulum | 145 s; Windows kimlik deposu bulundu |
| `git clone`, `START.bat`, `STOP.bat` | Windows, temiz kopya | ilk açılış 505 s, ikincisi 16 s; yalnız `127.0.0.1`; `STOP.bat` portu boşalttı |
| "From source" bloğu | temiz Linux konteyneri; Windows (PowerShell) | 160 s; 518 s. `dra` ve `streamlit run` açıldı |
| `.[webhook]`, `uvicorn`, `curl` | temiz Linux konteyneri | 14 uçtan 12'si denendi (toplu analiz ve webhook dışında); anahtarsız istek 401; `/analyze` LLM anahtarı olmadığı için hata iletisi verdi |
| `.[desktop]` | Windows | kuruldu |
| `docker compose up --build`, `--profile webhook` | Docker Desktop, ayrı ad ve birim | ikisi de sağlıklı; panel `127.0.0.1`, API `0.0.0.0` |
| "Development" bloğu | temiz Linux konteyneri | `ruff` temiz; 2259 passed, 9 xfailed |
| `module_map_report.py`, `chroma_cleanup.py`, `golden_set_eval.py`, `screenshots.py` | Windows | çalıştı; altın set sonuçları README'deki tabloyla aynı |
| `chroma_db` klasörünü silmek | geçici veri klasörü | sonraki açılışta 20 bug yeniden dizinlendi |

Ölçülmedi: gerçek Streamlit Cloud; macOS'ta pipx dışındaki yollar; Intel Mac;
gerçek Jira ve LLM çağrısı; şirket ağı satırı (7b-1'de sahte kökle ölçüldü).

**Kesilen skor etiketi** (2026-12-26, `8a3448c`). Modül Risk Haritası'nda etiket
çizim alanında kırpılıyor, yandaki gösterge de üstüne biniyordu. Gösterge grafiğin
üstüne çıktı, kırpma kapandı, sağda 48 piksel boş; skor hesabı değişmedi. Gerçek
tarayıcıda 1024, 1280, 1440 ve 1920 piksel ile 0-100 arası yedi skor kümesi:

| | Ölçüm | Etiket | Kesik ya da göstergeyle çakışan |
|---|---|---|---|
| Önce (EN) | 28 | 176 | 77 sorun, 19 ölçümde |
| Sonra (TR, EN, demo) | 84 | 528 | 0 |

Öteki çubuk grafiği (açık/kapalı) çubuklara değer yazmıyor. Bir grafik değer
yazmaya başlarsa `test_a_score_written_past_a_bar_has_room` kırmızı.

**Yerel sır taraması bir bulguyu kaçırdı** (2026-12-26). #114'te "Secret scan"
kırmızıydı: `curl-auth-header`, `README.tr.md:191`; değer `YOUR_API_KEY` yer
tutucusu, gerçek sır yok. Push'tan önceki yerel tarama gitleaks'in kendisi değil,
kurallarını Python'a çeviren bir betikti. Bu kuralın düzenli ifadesini çevirememiş
ve bunu yazmıştı, ama dalın sonucu "0" diye okundu. Artık yerelde de gerçek ikili
koşuyor: 8.30.1, SHA-256'sı sürümün `checksums.txt`'iyle doğrulanmış. Aynı aralıkta
CI'ın bulgusunu birebir verdi. İzin listesi yalnız `README.tr.md`'ye genişledi
(`1aaf8fa`); depo dışı geçici depoda yer tutucu başka dosyalarda yakalanıyor,
`README.tr.md`'ye konan 20 rastgele değerin 20'si de.

| Borç | İşaret |
|---|---|
| Panel ilk kez yüklenirken görünen "Analiz servisi hazırlanıyor..." İngilizce kullanıcıya da Türkçe; metin artık dil dosyasında, ama dil henüz belli değilken seçiliyor | **v1.1** |
| ~~1280 piksel genişlikte Genel Bakış'ın risk grafiğinde en uzun çubuğun etiketi göstergenin altında kesiliyor: 79 yerine "7" okunuyor. Skor doğru; aynı sayfadaki tablo 79 yazıyor. 1500 pikselde görünüyor~~ — **Kapandı (Faz 7b-2, `8a3448c`, 2026-12-26)** | ~~**v1.1**~~ |
| Sihirbazın Jira alanı "Cloud or Server" diyor; program Jira'nın 3. sürüm API'sini kullanıyor, Server ve Data Center hiç denenmedi. README bunu söylüyor | **v1.1** |
| PR raporu Jira'dan veri almıyor: örnek veriyi ya da elde bulunan bir `bugs.json`'ı okuyor. Kendi projesinde kullanacak kişi dosyayı kendisi sağlamalı. README bunu söylüyor | **v1.1** |

---

## Faz 7b-3: webhook ve sürüm hazırlığı

**Where:** [`api.py`](../src/defect_risk_analyzer/api.py) (`jira_webhook`),
[`api_models.py`](../src/defect_risk_analyzer/api_models.py) (`WebhookPayload`),
[`jira_client.py`](../src/defect_risk_analyzer/jira_client.py) (`_webhook_date`),
[`CHANGELOG.md`](../CHANGELOG.md)

**Panelin webhook tarifi çalışamazdı** (2026-12-26, `6af5cf4`). Tarif Jira'nın
yönetici webhook ekranını anlatıyordu; o ekran özel başlık gönderemiyor
(JRACLOUD-77079, "Won't Fix"), yani `X-API-Key` taşıyamıyor. Başlığın değeri olarak
da anahtarın ilk 8 karakterini veriyordu. Gönderebilen yol Automation'daki "Send web
request"; onun Jira biçimindeki gövdesinde `webhookEvent` yok. Atlassian'ın örnek
yükünün üst düzey anahtarları `issue`, `comment`, `user`, `timestamp`.

| İstek | Önce | Sonra |
|---|---|---|
| Olay adı yok, tür Bug | 422 | 200, analiz edilir |
| Olay adı yok, başka tür | 422 | 200, atlanır; LLM çağrılmaz |
| `jira:issue_created`, `jira:issue_updated` | 200 | 200 |
| Başka ya da boş olay adı | 400 | 400 |
| `webhookEvent` `null` ya da sayı | 422 | 422 |
| `issue` yok ya da `null` | 422 | 422 |
| Anahtar yok / yanlış | 401 / 403 | 401 / 403 |

**Sayı olarak gelen tarih skoru düşürüyordu** (`16323f0`). Aynı örnekte `created`
milisaniye cinsinden bir sayı. Sayı "tarih yok" sayılıyor, yeni bug son 30 güne
girmiyordu. Metin tarihli aynı bug'la 504 karşılaştırmanın 224'ünde fark vardı: en çok
36 puan, 172'sinde seviye de farklı. Şimdi 0. Durma kuralına girdiği için burada
düzeltildi.

**Atlassian belgesinden** (2026-12-26): gövde seçeneğinin bugünkü adı "Work item data
(Jira format)", eskisi "Issue data". Eylem yalnız şu portlara istek gönderir: 80, 443,
6017, 7990, 8060, 8080, 8085, 8090, 8443, 8444, 8900, 9900. Servisin varsayılan 8000'i
listede yok; tarif bunu söylüyor. Tek akışta birden çok olay seçilebiliyor ("Multiple
work item events"), ama "oluşturuldu"nun orada bulunduğu belgede açık değil; tarif bu
yüzden her olay için ayrı akış diyor.

**Etiketin türü.** GitHub'ın Release sayfasından açılan etiketin basit türde olduğu,
yani tagger adresi taşımadığı, okunan resmî sayfalarda yazmıyor; GitHub'ın topluluk
forumunda yazıyor (tartışma 4924).

| Borç | İşaret |
|---|---|
| Automation yolu canlı bir Jira'da denenmedi; tarif Atlassian'ın belgesinden yazıldı | **v1.1** |
| "Daily Requests" sayacı analizden önce çiziliyor; yapılan analiz sayaca ancak sayfa bir daha yenilenince yansıyor | **v1.1** |
| Kaynaktan kurulan kopyada yeni `.env` Linux ve macOS'ta 0644 izinle açılıyor: bilgisayarın öteki kullanıcıları okuyabilir. pipx kurulumunun klasörü 0700, etkilenmiyor | **v1.1** |
| ASCII dışı karakter taşıyan bir `X-API-Key` 403 yerine 500 alıyor (`compare_digest` `TypeError` veriyor; ölçüldü, 2026-12-26). İstek yine geri çevriliyor | **v1.1** |
| Jira sayfa başına en çok 100 kayıt veriyorsa eşitlemenin gerçek sınırı 10.000 değil 5.000 (çıkarım: 50 sayfa × 100) | **v1.1** |
| Docker'da panelden kaydedilen ayarlar kalıcı değil: `/app/.env`'e yazılıyor, kalıcı alan yalnız `/app/data`. README bunu söylüyor | **v1.1** |
| İş akışlarındaki Action'lar commit SHA'sı yerine sürüm etiketiyle sabit; "Install check" hariç | **v1.1** |
| `python -m defect_risk_analyzer.api` sunucuyu `reload=True` ile, yani geliştirme kipinde açıyor. README `uvicorn` komutunu veriyor | **v1.1** |
| Jira bağlantı testi hesabın görünen adını `INFO` günlüğüne yazıyor | **v1.1** |

---

## İkinci bağımsız denetim: README ve skor kuralları

**Where:** [`README.md`](../README.md),
[`core/scoring.py`](../src/defect_risk_analyzer/core/scoring.py),
[`blind_spot_detector.py`](../src/defect_risk_analyzer/blind_spot_detector.py)

*2026-12-26.* Denetimin beş metin bulgusu iki README'de düzeltildi; kod değişmedi.
Koddaki bulgular aşağıda, hepsi v1.1 (kullanıcı kararı, 2026-12-26). Sayılar
`8fa68e2`'deki skor kodunun uydurma verideki çıktısı.

| Borç | İşaret |
|---|---|
| **Trend kuralı uzun geçmişi olan modülde yeni bug dalgasını "azalıyor" sayıyor:** son 30 gün, modülün daha eski bütün bug'larıyla karşılaştırılıyor. 100 eski kapalı bug'ın üstüne 99 yeni açık bug gelince çarpan hâlâ 0,8 (skor 75), 101'de 1,3 (skor 100); "bug'ları artan modüller" kör noktası da o ana dek boş | **v1.1, ilk iş** |
| Öncelik bir ortalama olduğu için Low bug eklenince skor düşüyor: 4 Highest bug'lı modül 74, aynı yaşta 4 Low bug daha eklenince 54 | **v1.1** |
| "Unowned" ("Sahipsiz") kör noktası atanan kişiye bakmıyor: öncelik High ya da Highest, durum "başlanmamış" ise bug listeye giriyor. `assignee` Jira'dan okunuyor ama kullanılmıyor | **v1.1** |
| "Predictive Defect Analysis Engine" adı kodda, API sayfasının başlığında (`api.py`, `title`) ve yapılandırma dosyalarının başlık yorumlarında kalmış | **v1.1** |
| Panel ve demo skorun nedenini göstermiyor: modülün trend sınıfı, öncelik ortalaması ve açık oranının çarpanı hiçbir sayfada yok (tabloda yalnız toplam ve açık bug sayısı var). Demo, pattern'lerin altın sette modül gruplamasından farksız çıktığını da söylemiyor | **v1.1** |
| README'nin Analiz görselinde "Source: live_analysis" ("Kaynak: live_analysis") yazıyor, açıklama metni ise örnek; görselin altındaki not bunu söylüyor | **v1.1** |
| `calculate_risk_score` içindeki yorum öncelik bileşenine "Severity" diyor; ISTQB'de önem (severity) ve öncelik (priority) ayrı kavramlar | **v1.1** |

---

## Faz 7a: grafik renkleri

**Where:** [`ui/theme.py`](../src/defect_risk_analyzer/ui/theme.py)
(`RISK_COLORS`, `CHART_COLORS`, `STATUS_COLORS`)

Karar 1a (2026-12-25, `e1cbaf5`): risk renkleri yalnız risk seviyesini ve
pattern ciddiyetini gösterir. Eski paletin sekiz renginden üçü risk ölçeğinin
aynısıydı, `#F43F5E` de kırmızıya yakındı (fark 7,9).

Ölçüm: OKLab uzaklığı × 100; renk körlüğü için protan ve deutan benzetimi
(Machado 2009, en ağır derece), ikisinin küçüğü; kontrast, ekran görüntüsünden
okunan zemine (`#171614`) göre. Hedef: normal görüşte 15, renk körlüğünde 8,
kontrastta 3.

| | Önce | Sonra |
|---|---|---|
| Risk rengine en yakın, normal görüş | 0,0 | 20,1 |
| Risk rengine en yakın, renk körlüğü | 0,0 | 12,3 |
| Paletin en yakın iki rengi, normal görüş | 8,3 | 15,7 |
| Paletin en yakın iki rengi, renk körlüğü | 1,3 | 8,2 |
| En düşük kontrast | 4,3 | 3,0 |
| Açık/kapalı çifti, normal ve renk körlüğü | risk turuncusu ve yeşili | 18,5 ve 17,9 |

Sekizden fazla modülde renkler baştan tekrar eder; önceden de böyleydi.
`test_chart_colours.py` riske uzaklığı, renklerin birbirine uzaklığını ve
kontrastı tutar; renk körlüğü sayıları yalnız burada. Buglar sayfasının ekran
görüntüsü önce/sonra piksel piksel aynı.
