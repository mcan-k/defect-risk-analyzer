# Katkı rehberi

Bu depoda uygulanan kurallar. Hiçbiri yeni değil — hepsi kodda, testlerde ya da
commit gövdelerinde zaten yazılıydı; burada tek yerde toplanıyor ve nereden
geldikleri gösteriliyor. Tek istisna **mutasyon protokolü**: uygulanıyordu ama
hiçbir yerde yazılı değildi.

---

## Kurulum ve komutlar

[`README.md` → Development](README.md#development). Burada tekrarlanmıyor;
tekrarlanan bir komut ikisinden biri güncellendiğinde yanlış olur. README iki
dilde: birinde değişen başlık, komut ya da sayı ötekinde de değişir
(`tests/test_readme.py`).

Streamlit sayfa yürüyüşü paketin yavaş kısmı: `pytest -m "not slow"` onu atlar.

**README'nin ekran görüntüleri** `docs/images/` altında; arayüz görünür biçimde
değişince `python tests/tools/screenshots.py <paneli çalıştıran python>` ile yeniden
alınır. Playwright bağımlılık değildir, atılacak bir venv'e kurulur; adımlar betiğin başında.

---

## Yapı

```
src/defect_risk_analyzer/
├── cli.py                  # `dra` komutu
├── config.py               # Ayarlar, yollar, DRA_DEMO (import'ta yan etki yok)
├── core/scoring.py         # Risk skoru ve modül istatistikleri; dış dünya yok
├── services/
│   └── analysis_service.py # İş akışı ve LLM kilidi; tek giriş noktası
├── adapters/               # Ağ, disk, vektör veritabanı, kimlik deposu
├── ui/                     # Panel: app.py = Genel Bakış, pages/ = öteki üç sayfa
│   ├── shell.py            # bootstrap(): sayfa ayarı, ilk açılış, menü
│   ├── setup_wizard.py     # İlk açılış ekranı
│   └── locales/            # tr.json, en.json: görünen bütün metinler
├── sample_data/            # 20 örnek bug, iki dilde; demonun uzaklık dosyası
├── jira_client.py          # Jira REST API v3, ADF çözümleme
├── anonymizer.py           # LLM'den önce maskeleme
├── llm_provider.py         # Groq ve OpenAI
├── prompt_templates.py
├── pattern_detector.py     # Pattern ve kopya (LLM yok)
├── blind_spot_detector.py  # Kör noktalar (LLM yok)
├── component_classifier.py # Bileşeni boş bug'a kelimeden modül
├── ci_analyzer.py          # PR raporu
└── api.py, api_models.py, api_auth.py  # İsteğe bağlı webhook servisi
demo/                       # Herkese açık demonun giriş dosyası
tests/tools/                # Elle çalıştırılan araçlar
```

Bağımlılık tek yönlü: `ui` / `api` / `ci_analyzer` → `services/` → `core/` +
`adapters/`. `core/` streamlit, fastapi, chromadb ya da requests import etmez.

```
Jira → jira_client → bugs.json → ChromaDB (yerel) → benzer bug'lar ─┐
                         └→ core/scoring → skor, istatistik ────────┤
                                                                    ↓
                  sonuç dosyası ← LLM'in yorumu ← LLM ← maskeleme ← prompt
```

**Skoru Python hesaplar, LLM değil.** LLM hazır skoru yorumlar; senaryo ve öneri yazar.

**Veri nerede durur.** `data/` ve `.env`, `config.py`'nin bulduğu kökte: önce
`DRA_BASE_DIR`, sonra `pyproject.toml` taşıyan en yakın üst klasör, sonra kullanıcı
klasöründeki `.defect-risk-analyzer` (pipx kurulumu). Örnek ve gerçek bug'lar ayrı
ChromaDB koleksiyonlarında (`defect_history_mock`, `defect_history_live`): kip
değiştirmek dizinleri karıştırmaz. Yüklemede yalnız metni ya da üst verisi değişen
bug yeniden gömülür; kaynaktan çıkan bug dizinden de çıkar.

---

## Herkese açık demo

`DRA_DEMO=1` programı yalnız İngilizce örnek veriyle açar: `.env`, kimlik deposu ve
Jira okunmaz, LLM çağrısı yapılamaz, diske bir şey yazılmaz, Ayarlar ve dil seçici
yoktur. Gerçek bir **ortam değişkenidir**: `.env` okunmadan önce bakılır, `.env`'e
yazılırsa etkisi olmaz. Kapatan kod `config.DEMO`'ya bakan yerler, bekçisi
`tests/test_demo_mode.py`.

Streamlit Community Cloud `demo/app.py`'yi başlatır ve yalnız `demo/requirements.txt`'i
kurar; paketin kendisi kurulmaz, `src/` yola eklenir. Yerelde:

```bash
DRA_DEMO=1 streamlit run demo/app.py --server.address=127.0.0.1
```

Demoda ChromaDB yok; pattern ve kopya uzaklıkları
`sample_data/demo_neighbours_en.json`'dan gelir. İngilizce örnek veri, ChromaDB ya da
`pattern_detector`'ın sorguları değişince `python tests/tools/demo_neighbours.py --write`
ile yeniden üretilir; `--write`'sız karşılaştırır.

---

## Arama dizininin temizliği

Bir koleksiyonu silmek, HNSW klasörünü ve satırlarını geride bırakabiliyor
(`docs/KNOWN-DEBT.md`); dizinde kimsenin okumadığı klasörler birikiyor. Bakmak için:

```bash
python tests/tools/chroma_cleanup.py
python tests/tools/chroma_cleanup.py data/chroma_db_api
```

İlki panelin dizinine (`data/chroma_db`), ikincisi webhook servisininkine bakar. İkisi
de yalnız ölçer ve yazar. `--apply` listelenenleri siler, önce klasör sayısını yazmanızı
ister. Tanıdığı bir koleksiyon bulamazsa silmez: araç yanlış yere bakıyor da olabilir,
henüz senkron yapılmamış da. Dizin git'te değil ve bir sonraki yüklemede yeniden kurulur.

---

## Testler

**Hiçbir test ağa, ChromaDB'ye, Jira'ya, bir LLM API'sine ya da işletim
sisteminin kimlik deposuna dokunmaz.** `tests/conftest.py` bunun dosya sistemi
yarısını zorluyor ve kimlik deposunu tamamen bloke ediyor; gerisini testler
kendi stub'larıyla hallediyor. Sandbox `DRA_BASE_DIR`'i modül düzeyinde
ayarlıyor — bir fixture çok geç kalırdı, çünkü `config` yolları import anında
bir kez çözüyor. Kaynak: `tests/conftest.py` modül docstring'i.

**Bir modül global'ini patch'lemeden önce, üretim yolunun kaçını yazdığına bak
ve hepsini kaydet.** `monkeypatch` yalnız kaydettiğini geri alır. Bu kural iki
kez ihlal edildi ve **iki seferinde de hata başka bir dosyada göründü**:

- `monkeypatch.delenv(key, raising=False)` zaten yok olan bir anahtarda hiçbir
  şey kaydetmedi, `load_dotenv`'in `os.environ`'a yazdığı değerler teardown'ı
  aştı ve Ayarlar sayfasını "oluştur"dan "döndür"e çevirdi.
- `config.secret_store()` dört global atıyor; bir test ikisini patch'ledi,
  kalan ikisi sahte bir backend adını bir sayfa altyazısına sızdırdı.

Sandbox bunu yakalamaz — yollar sandbox içinde kalıyor — ve hata sebep olduğu
yerde patlamıyor. Kaynak: `tests/conftest.py:15-28`.

---

## Mutasyon protokolü

**Bu belgenin asıl katkısı.** Protokol uygulanıyordu; yazılı değildi. Yeni
katılan biri onu ancak test docstring'lerini okuyarak çıkarabilirdi.

Bir test yazıldığında, geçtiği için doğru sayılmaz. Sıra şu:

1. **Test önce yazılır ve kırmızı gözlenir.** Düzeltmeden önce koşturulmayan
   bir test, neyi tuttuğunu değil yalnız bugün patlamadığını söyler.
2. **Düzeltme yapılır, yeşile döner.**
3. **Mutasyon uygulanır**: üretim kodundaki iddianın taşıyıcısı bilerek
   bozulur — bir dal kaldırılır, bir sarmalayıcı çıkarılır, bir sabit
   değiştirilir. Test **kırmızıya dönmeli**.
4. **Mutasyon geri alınır**, dosya kopyasından geri yükleyerek, ve geri yükleme
   `diff` ile doğrulanır. Elle geri yazmak dördüncü bir mutasyon üretir.
5. **`__pycache__` temizlenir.** Bayat bir `.pyc`, geri alınmış bir mutasyonu
   hayatta tutabilir.

**Hayatta kalan bir mutasyon bir bulgudur, susturulmaz.** İki sonuçtan biri
çıkar, ve ikisi de Faz 6B'de gerçekten çıktı:

- **Dal ölüdür** — mutasyon hiçbir testi kırmıyor çünkü kırılacak davranış
  başka bir yerde zaten kapsanıyor. O zaman dal **silinir**, dekorasyon olarak
  tutulmaz. (6B/M14: `store.set()` başarısızlık dalı; geri okuma onu zaten
  kapsıyordu.)
- **Kapsam eksiktir** — mutasyon geçiyor çünkü kimse bakmıyor. O zaman test
  yazılır. (6B/M17: Ayarlar kaydını `.env`'e geri yönlendiren mutasyon **59
  testi geçti**; her kimlik bilgisi düz metne dönebilirdi ve paket yeşil
  kalırdı.)

Uygulanan mutasyonlar ve sonuçları PR gövdesine yazılır — hangi mutasyonun
hangi iddiayı kırdığı ayrı ayrı görünecek şekilde. İki mutasyon aynı testi
kırıyorsa biri gereksizdir; hiçbirini kırmıyorsa test iddiasını taşımıyordur.

---

## Kayıt biçimi

**Her borç bir faz, bir sürüm ya da bir tetikleyici taşır.** Sahipsiz bir borç
bu depoda "unutulmuş" demek olmuştur. Kaynak: `docs/KNOWN-DEBT.md` başlığı —
*"Each entry names the phase that will address it."*

**Lint istisnası yok.** `pyproject.toml`'daki `per-file-ignores` girdileri Faz
7a'da kalktı (2026-12-25). Yeni bir ihlal istisnayla susturulmaz, düzeltilir.

**Satır sonları depoda LF.** Kural `.gitattributes`'ta; `.bat` dosyaları çalışma
kopyasında ve GitHub'ın ZIP'inde CRLF.

**Gömülü varsayılan yok: görünmeyen bir kural düzeltilemeyen bir kuraldır.**
`module-map.json` kapsamı da eşlemeyi de dosyaya taşıdı ve arkasında yerleşik
bir denylist bırakmadı. Aynısı yeni yapılandırma için de geçerli.

**Ölçülmemiş bir sayı yazılmaz.** Yazılıyorsa nasıl ölçüldüğü de yazılır, ki
okuyan kendisi üretebilsin. Yeniden ölçülemeyen tarihsel bir sayı kaynağıyla
birlikte durur — kaynaksız yazılan doğrulanamaz bir iddiadır.

---

## Bağımlılık kısıtları

CI paketleri `-c .github/constraints/ci-linux-py311.txt` ile kuruyor (Faz
6D-3b). Dosyada yalnız **dolaylı** paketler var; doğrudan `==` pinlerin tek
yeri `requirements*.txt`. pip, setuptools ve wheel dışarıda: CI onları bilerek
yükseltiyor. Dosya CI'ın imajı için üretilir (ubuntu-24.04, Python 3.11) ve
kullanıcının kurulumu da onu kullanır: README'nin komutları, `START.bat` ve
Dockerfile (Faz 7a, 2026-12-24). Windows'ta dosyada olmayan tek paket serbest
kalır: `colorama`. `tests.yml` Pytest'ten sonra kurulan kümenin dosyaya iki yönde
eşit olduğunu denetliyor ("Constraints equality check").

**Dosya elle düzenlenmez, üretilir** — uv 0.14.0 ile, depo dışında atılacak
bir venv'de:

```bash
python -m venv <gecici>/uvenv
<gecici>/uvenv/Scripts/python -m pip install uv==0.14.0
python .github/scripts/constraints_generate.py --uv <gecici>/uvenv/Scripts/uv
```

Linux ve macOS'ta `Scripts/` yerine `bin/`. Betik başka bir uv sürümüyle
çalışmayı reddeder: 6D-3b-1'de uv 0.12.19'un çıktısı CI'ın kendi `pip
freeze`'ine ad ve sürümce eşit ölçüldü, 0.14.0 da aynı üç girdiyle onunla aynı
paketleri verdi (Faz 7b-1). Uv yükseltilecekse aynı karşılaştırma yapılır.
Bayraksız çalıştırma mevcut dosyayı tercih olarak
kullanır ve bir sürümü yalnız gerektiğinde değiştirir. `--upgrade` bütün
dolaylıları tazeler; `--upgrade-package <paket>` yalnız o paketi;
`--exclude-newer <YYYY-AA-GG>` o günden sonra yayımlanan sürümleri almaz (gün
dahil, UTC) ve tarihi dosyanın başlığına yazar.

**Ne zaman yeniden üretilir** (kullanıcı kararı, 2026-10-12):

- **Her sürümden önce, tam tazeleme** (`--upgrade`). İlki v1.0'dan önce, Faz
  7b-1'de yapıldı (2026-12-25). Yalnız en az üç gün önce yayımlanmış sürümler
  alınır (kullanıcı kararı 1a, 2026-12-25): `--exclude-newer` bugünden üç gün
  öncesi. Böylece yayımlanıp hemen geri çekilen bir sürüm alınmaz.
  Bilerek eski sürümde tutulan paket de komutta yazılır, yoksa `--upgrade` onu
  yükseltir ve `test_held_back_packages_were_not_upgraded` kırmızı verir:

  ```bash
  python .github/scripts/constraints_generate.py --uv <uv> --upgrade \
      --upgrade-package watchdog==6.0.0 --exclude-newer <YYYY-AA-GG>
  ```

  Neden tutulduğu ve nasıl ölçüldüğü: `docs/KNOWN-DEBT.md`, "Faz 7b-1".
- **İhtiyaçta:** pip-audit kapısı dolaylı bir pakette bulgu verirse ve
  düzeltilmiş sürüm varsa, kendi PR'ımızda `--upgrade-package <paket>`.
  Düzeltme bir doğrudan paketin yükselmesini gerektiriyorsa iş bir doğrudan
  bump'a döner. Düzeltme yoksa 6D-4d-2'nin yolu: kimlik ignore listesine,
  gerekçesi `docs/KNOWN-DEBT.md`'ye.
- **Bir Dependabot PR'ı kırmızı geldiğinde** — aşağıda.

**Bir Dependabot PR'ı kırmızı gelirse.**

| Durum | CI'da ne görünür | Hangi adımda |
|---|---|---|
| Doğrudan bump, dolaylı küme değişmiyor | yeşil | — |
| Bump, kısıtlı bir dolaylının daha yeni sürümünü istiyor | pip `ResolutionImpossible`, çakışan paketin adıyla | Install dependencies; sonraki adımlar atlanır |
| Bump yeni bir dolaylı paket getiriyor | `kisitsiz kurulan: X` | Constraints equality check |
| Bump bir dolaylı paketi düşürüyor | `kurulmayan kisit: X` | Constraints equality check |

Varsayılan yol **kendi PR'ımız** (kullanıcı kararı, 2026-10-12): aynı bump
`requirements*.txt`'te yapılır ve kısıt dosyası aynı PR'da yeniden üretilir.
Dependabot PR'ı merge'den sonra kendini kapatır — tek paketlik PR'larda üç kez
gözlendi (#31, #40, #41: "Looks like … is up-to-date now"). Grup PR'ı
(`python-patch-minor`) da kendini kapatıyor, ama başka bir mesajla — aşağıda.

**Dependabot PR'larının gözlenen davranışı** (2026-10-24 – 11-05):

- **Eski PR'ı kapatıp yenisini açar.** Grubun bir üyesi başka yoldan
  güncellendiğinde ya da yeni sürümler çıktığında bot eski PR'ı *"Looks like
  these dependencies are updatable in another way, so this is no longer
  needed."* diyerek kapatır, dalını siler ve yenisini açar: #63 → #66 → #67 →
  #68. #63, kendi PR'ımız (#65) streamlit'i yükseltince kapandı; ötekiler yeni
  sürümler gelince.
- **Kapalı bir PR'a yazılan `@dependabot rebase` etkisiz** (#66, 2026-11-05:
  yorumdan sonra botun bir eylemi gözlenmedi).
- **PR'ı yeni `main`'e göre yeniden koşturmak:** Dependabot PR'ında
  `@dependabot rebase` (#59: dal yeni `main` üzerine yeniden yazıldı, CI
  yeniden koştu); kendi PR'ımızda kapatıp yeniden açmak (#64, 2026-10-24:
  commit eklemedi, CI yeni `main`'le koştu — pip-audit 136 yerine 135 paket
  taradı).
- **Actions'taki "Re-run" yeni `main`'i almaz:** ilk koşunun commit'ini ve
  ref'ini yeniden kullanır (GitHub belgesi, "Re-running workflows and jobs";
  bu depoda ölçülmedi).

**`-c` yalnız iş akışının komut satırında.** Bir requirements dosyasının içine
yazılmaz: Dependabot, `exclude-paths` ile dışladığı bir dosyaya başvuran
requirements dosyasında hata ile duruyor (dependabot-core, kod okuması).

**Eşitlik adımının tutmadığı şey.** Bir satırı kurulabilen başka bir sürüme
çevirmek yeşil kalır: iddia "kurulan = dosya", "dosyadaki sürüm doğru" değil.
Dosyanın elle düzenlenmemesinin nedeni bu.

**Yerel ortam (`.venv`).** Bağımlılık değiştiren (`requirements*.txt` ya da
kısıt dosyası) bir PR merge edildikten sonra geliştiricinin `.venv`'i CI'ın
kurulum komutlarıyla tazelenir (kullanıcı kararı K-V, 2026-11-05). `.venv`'e
bunun dışında kurulum yapılmaz. Önce yedek, sonra iki komut:

```bash
.venv/Scripts/python -m pip freeze > <arsiv>/freeze-once.txt
.venv/Scripts/python -m pip install -r requirements-dev.txt -c .github/constraints/ci-linux-py311.txt
.venv/Scripts/python -m pip install -e . --no-deps
```

- pip ve setuptools yükseltilmez (CI'ın `--upgrade pip setuptools` satırı
  atlanır). `--upgrade`, `--force-reinstall` ve `pip uninstall` kullanılmaz.
- Artık gerekmeyen bir paket — eşitlik betiğinin "kisitsiz kurulan"
  listesinde colorama dışında kalan — yalnız onayla, ayrı bir adımda
  kaldırılır (ilk örnek: toml, 2026-11-05).
- Ardından `pip check`, eşitlik betiği, tam pytest, `ruff check .` ve izole
  lint bakiyesi. Windows'ta eşitlik betiği beklenen bir farkla kırmızı:
  kısıtsız colorama, kurulmamış uvloop (`tzdata` 7b-1'den beri dosyada).
- İlk komut pip'in "dependency conflicts" uyarısını basabilir: eski editable
  kurulumun eski pinleri. İkinci komut onu yeniler; karar `pip check`'in
  (2026-11-05'te gözlendi).
- Beklenmeyen bir sonuçta (kurulum hatası, kırık `pip check`, kırmızı test)
  düzeltmeye ya da geri yüklemeye kalkılmaz; durulur ve raporlanır.
- `.venv-core`'a dokunulmaz.

---

## Commit, dal ve PR

- **Commit başlığı:** `tip(kapsam): özet`. Kullanılan tipler: `feat`, `fix`,
  `test`, `docs`, `refactor`, `chore`.
- **Commit gövdesi içeriği taşır.** Bu depoda gövde; ne değişti değil, **hangi
  iddia kuruldu ve nasıl ölçüldü**. Büyük harfli başlıklar iddiayı adlandırır.
- **Dal:** `fazNX/konu` (örn. `faz6d/belgeler`) ya da `fix/konu`.
- **Parçalar bağımsız revert edilebilir olmalı.** Bir PR birden çok commit
  taşıyorsa, her biri tek başına geri alınabilir olmalı ve gövdesi bunu
  söylemeli.
- **Kapsam genişletilmez.** Yol üstünde bulunan bir kusur kaydedilir ve
  işaretlenir; aynı PR'da düzeltilmez. "Tutarlı olsun diye" yapılan ikinci bir
  düzeltme kapsam genişletmesidir.

---

## Commit e-postası

Her commit'in yazar ve committer adresi GitHub'ın noreply adresi olur (Faz
6D-7a). Geçmiş yeniden yazılmıyor (kullanıcı kararı, 2026-10-12); CI yalnız
bir PR'ın ya da `main`'e bir push'un getirdiği commit'lere bakar:
`.github/workflows/commit-checks.yml`, job "Commit e-mail check". İzin
verilenler, kuralı ve çıktısı `.github/scripts/commit_email_check.py`'nin
docstring'inde.

**Önleme yerel ayardadır, CI'da değil.** Bekçi koştuğunda commit zaten
GitHub'da. Adresini GitHub'da Settings → Emails sayfası gösterir; depo
düzeyinde ayarla:

```bash
git config user.email "<ID>+<kullanıcı-adı>@users.noreply.github.com"
```

Sürüm etiketi yerelden `git tag -a` ile atılmaz, GitHub'ın Release sayfasından
oluşturulur: yerel etiket adresini de taşır ve onu denetleyen bir CI adımı yok.

**"Commit e-mail check" kırmızıysa.** Çıktı yalnız commit hash'ini ve alanı
söyler ("yazar", "committer" ya da "yazar+committer"); adres basılmaz. Önce
ayarı düzelt, sonra yalnız senin dalındaki commit'leri yeniden yaz: son
commit için `git commit --amend --reset-author --no-edit`, birden çoğu için
`git rebase -r <taban> --exec "git commit --amend --reset-author --no-edit"`,
ardından dalı `--force-with-lease` ile push et. `main`'in geçmişi yeniden
yazılmaz.

Yeniden yazmak eski commit'i GitHub'dan silmez: GitHub'ın `refs/pull/*`
ref'leri, kapatılan ve merge edilmeyen PR'ların commit'lerini de tutuyor.
Kırmızı bir tespittir, önleme değil; ayrıntı `docs/KNOWN-DEBT.md`, "Faz 6D-7a
eki".

**"aralik hesaplanamiyor" ya da "aralik bos".** Bir e-posta bulgusu değil:
olay yükündeki aralık denetlenemedi (yeni dal, force-push, boş aralık), ve
bekçi bunu yeşil saymaz. Nedeni hata metninde yazar.

---

## Gizli bilgi taraması

Aynı iş akışının ikinci job'u, "Secret scan", bir PR'ın ya da `main`'e bir
push'un getirdiği commit'leri gitleaks ile tarar (Faz 6D-7b): aralık commit
e-posta bekçisininkiyle aynı hesap, yapılandırma depo kökündeki
`.gitleaks.toml` (gitleaks'in varsayılan kuralları + iki dar izin listesi).
Bulguda yalnız kural, dosya:satır ve commit basılır; değer, yazar ve e-posta
basılmaz, rapor dosyası yüklenmez, PR'a yorum yazılmaz.

Taramadan önce bir pozitif kontrol koşar: çalışma anında üretilen sahte bir
token'ı geçici bir depoda bulmak zorunda. Bulamazsa job kırmızı
("tarayici kor") — sessiz bir tarayıcı iyi haber değil.

**"Secret scan" kırmızıysa.** Önce bulgunun gerçek olup olmadığına bak.

- **Gerçekse:** anahtarı sağlayıcıda **hemen iptal et ve yenile**. Commit'i
  yeniden yazmak anahtarı kurtarmaz: commit zaten GitHub'da, ve
  `refs/pull/*` kapatılan PR'ların commit'lerini de tutuyor (yukarıda,
  "Commit e-postası"). Yeni anahtar `.env`'e ya da işletim sisteminin
  kimlik deposuna girer, depoya asla.
- **Sahteyse** (test verisi, belge örneği): `.gitleaks.toml`'a dar bir izin
  listesi ekle — tek kural, tek yol ve değerin biçimi, `condition = "AND"`.
  İzin listesine **yalnız sahte olanı ekle**; gerçek bir değeri susturmak
  onu gizlemez, yalnız görünmez kılar. Yalnız `paths` taşıyan bir liste
  testte kırmızı (`tests/test_gitleaks_config.py`).

**"tarayici kor", "aralik yok" ya da "beklenmeyen bir sonuc".** Bir gizli
bilgi bulgusu değil: tarama ya hiç koşamadı ya da sonucuna güvenilemez, ve
job bunu yeşil saymaz. Nedeni hata metninde yazar.

gitleaks'in sürümü ve sha256'sı iş akışında tek yerde ve elle güncellenir;
tetikleyicisi `docs/KNOWN-DEBT.md`, "Faz 6D-7b eki".

---

## main koruması

`main`'e yalnız PR'la girilir (kural seti "main-koruma", K6, 2026-11-05):
doğrudan push, force-push ve dalın silinmesi kapalı. Merge için üç kontrol
zorunlu: "Lint & Test" (`tests.yml`), "Commit e-mail check" ve "Secret scan"
(`commit-checks.yml`). Onay gerekmiyor; PR dalının `main`'e göre güncel olması
da gerekmiyor. "chromadb 1.x watch" ve "Analyze PR Risk" zorunlu değil: ilki
yalnız belirli yollarda koşar, ikincisi bir bilgi raporudur ve bot PR'larında
atlanır.

**Zorunlu bir kontrol kırmızıysa** nedeni düzeltilir; her birinin kırmızısı
yukarıdaki bölümlerde ("Bağımlılık kısıtları", "Commit e-postası", "Gizli
bilgi taraması"). Bypass (Repository admin, yalnız PR'da) yalnız acil durumda
kullanılır ve gerekçesi PR'a yazılır.

**Zorunlu bir job'un adı değişirse** kural seti aynı PR'da güncellenir:
kontroller adla tanınıyor. Ayarların tamamı: `docs/KNOWN-DEBT.md`, "Faz 6D-7
eki — K6".

---

## Üç pratik kural

**Belge metninde adı geçen her paketleme artefaktı beyanla karşılaştırılır.**
Bir extra, bir requirements dosyası, bir konsol betiği — belgede adı geçiyorsa
`pyproject.toml`'da (ya da hedef dosyada) gerçekten var olduğu doğrulanır.
`tests/test_packaging_extras.py` extra'ları tutuyor; gerisi bu kural.
Gerekçesi ölçüldü: `desktop` extra'sı 23 yerde yazılıydı, hiç beyan
edilmemişti, ve `pip` sağlanmayan bir extra'da hata vermiyor — çıkış 0, tek
satır WARNING, "Successfully installed".

**Depo kökünde çıplak `grep -r` kullanma.** `.venv` ve `.venv-core` birlikte
59.028 dosya taşıyor; kökten özyinelemeli bir arama iki dakikalık zaman aşımına
takılır ve boş çıktı verir — "eşleşme yok" gibi görünen bir zaman aşımı.
`--exclude-dir=.venv --exclude-dir=.git` ver ya da ripgrep kullan.

**`git log`, `git diff`, `git show` için `--no-pager` kullan.** Sayfalayıcı
etkileşimli olmayan bir kabukta çıktıyı boğar ya da bekletir. Yukarıdaki
kuralla aynı sınıf: ölçüm aracının kendi gürültüsü, ölçümün sonucu sanılıyor.
