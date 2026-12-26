# Kararlar

Bu dosya projenin yönünü belirleyen kararların tek listesi: hangi iş hangi
fazda ya da sürümde yapılır, hangi süreç kuralı kalıcıdır, hangi soru hâlâ
açıktır. Ayrıntı ve ölçüm kararın uygulandığı yerde kalır —
[bilinen borçlar](KNOWN-DEBT.md), [yol haritası](ROADMAP-v2.md), PR'lar.
Burada yalnız karar, tarihi ve izi var.

**İlke: kararlar kullanıcıya aittir; denetleyici önerir.** Bir öneri,
kullanıcı onaylayana kadar karar değildir. Bu dosyaya kaydı olmayan bir karar
yazılmaz. Tarihi bulunamayan kararda "tarih: —" yazar. K-E9'a uyan sahip
atamaları kuralın uygulamasıdır ve denetleyici tarafından yapılabilir; kurala
uymayan (tartışmalı) kayıtlar kullanıcıya sorulur.

Biçim: **kod** (varsa) · tarih · karar · ilgili PR (biliniyorsa). Koddaki
"(a)" gibi harf, kullanıcıya sunulan seçeneklerden seçileni gösterir.

---

## 6D

- **6D-5** · 2026-10-10 · chromadb 1.x geçişi v1.1'e bırakıldı. v1.0
  chromadb 0.6.3 ile çıkar; paketin üç açık güvenlik kaydı sürüm notlarında
  yazılır.
- **Kısıt dosyası** · 2026-10-11 · CI'ın kısıt dosyası yalnız dolaylı
  paketleri tutar.
- **Kısıt dosyasının bakımı** · 2026-10-12 · Toptan tazeleme her sürümden
  önce ve ihtiyaç olduğunda yapılır; tek paket için `--upgrade-package`.
  Kurulum düşerse güvenlik kapısı ve eşitlik denetimi atlanır. Bir Dependabot
  PR'ı kırmızıysa düzeltme kendi PR'ımızla gelir. Hash kilidi Faz 7'nin v1.1
  değerlendirmesine bırakıldı.

### 6D-7 — gizli bilgi ve e-posta denetimi

6D-7a #62, 6D-7b #64.

- **K1(a)** · 2026-10-16 · İş iki PR'a bölünür.
- **K2(a)** · 2026-10-16 · Commit e-postası bekçisi GitHub'ın genel noreply
  desenini kabul eder.
- **K3(a)** · 2026-10-18 · gitleaks sabit sürümlü ikili olarak kurulur.
- **K4(a)** · 2026-10-16 · Denetimler ayrı bir iş akışında,
  `commit-checks.yml`.
- **K5(a)** · 2026-10-16 · Hesaplanamayan commit aralığı kırmızıdır.
- **K7(a)** · 2026-10-18 · Yanlış alarmlar için yalnız dar istisna.
- **K8(a)** · 2026-10-16 · Bir bekçinin kırmızısı önce yerelde kanıtlanır.
- **K6(a)** · 2026-11-05 · `main` için kural seti: yalnız PR ile
  birleştirme, üç zorunlu kontrol, force push ve silme engelli. Yönetici
  bypass'ı yalnız acil durumda kullanılır ve gerekçesi PR'a yazılır.

## Güvenlik

- **K-G1(a)** · 2026-10-23 · Güvenlik açıkları kendi PR'ımızla, hedefli bir
  tazelemeyle kapatılır. #65, #71, #81.
- **K-G2(a)** · 2026-10-23 · Güvenlik düzeltmesinde genç sürüm istisnası dört
  şartın hepsiyle geçerli: kayıt CRITICAL ya da HIGH; alınan sürüm yank'li
  değil ve bilinen açığı yok; üst paket o sürüme izin veriyor; tam CI yeşil.
  Alınan sürüm açığı kapatan EN KÜÇÜK sürümdür. *Not:* yaş eşiği yazılı değil;
  uygulanan emsal 14 gün (oauthlib #71, opentelemetry-api #81).
- **K-G3(a)** · 2026-10-23 · Bir PR'ı yeni `main`'e göre yeniden koşturmak
  için kendi PR'ımız kapatılıp açılır, Dependabot PR'ında "@dependabot
  rebase" yazılır. "Re-run" eski ref'i kullanır.
  *Not (denetleyici, 2026-12-21):* kapat/aç, merge'ten hemen sonra yapılırsa
  GitHub eski `main`'le koşturabiliyor; birkaç dakika beklenir. Ölçüldü: #93'ün
  2026-12-20T21:27Z koşusu, #94'ün merge'ünden 2,5 dakika sonra, aralığı
  "f9fb47a..b3a4450" (eski `main`) ve 37 kayıtla kırmızı; 21:33Z'deki koşu
  yeni tabanla yeşil.
- **K-G4(a)** · 2026-10-23 · Dependabot'un açtığı PR'a dokunulmaz.
- 2026-12-20 · orjson'un dört açığı (CVE-2026-111182, -111186, -111189,
  -120506) düzeltme yokken pip-audit istisnasında; gerekçe KNOWN-DEBT'te.
  Tetikleyici: düzeltme yayımlanınca hedefli tazelemeyle kaldırılır; her
  sürümden önce kontrol edilir. Sürüm notlarına girer (chromadb, 6D-5
  emsali).
- **(c)** · 2026-12-20 · orjson'un `dumps` tarafındaki iki kaydı dashboard'un
  plotly grafik yolunda erişilebilir (ölçüldü). İstisna şimdi girer; azaltma
  (plotly motoru `json`) ayrı bir PR'da, testiyle gelir.
- **(a)** · 2026-12-21 · Sıra: #92'nin merge'ü ve K-V → orjson azaltma PR'ı
  (plotly 7.2.0 üzerinde) → 6E-2'nin kalanı (dizi olmayan JSON → ui/results
  ve cli testleri → api.py HTTP testleri). "Açık sorular"dan taşındı.
- **(A)** · 2026-12-21 · `"json"` motoru tarihleri sıfır mikrosaniyesiyle
  yazıyor (`….000000`), orjson yazmıyor; aynı an, yalnız haftalık trend
  grafiğinde. Fark kabul edildi; grafik kodu değişmez. Test yalnız bu eki,
  adıyla ve yeriyle, karşılaştırmadan önce siler; öteki her alan katı.
- 2026-12-21 · Azaltma uygulandı: `ui/app.py`'de
  `pio.json.config.default_engine = "json"`; çizimde `orjson.dumps` 0
  (ölçüldü). Ignore satırları kalır; iki `dumps` kaydının gerekçesi
  KNOWN-DEBT'te "erişilemez (ölçüldü)".
- **1a** · 2026-12-22 · pillow'un düzeltmesi olmayan açığı (CVE-2026-137940)
  ayrı bir güvenlik PR'ıyla, 6E-2 PR16'dan önce, pip-audit istisnasına girer.
  Bu depoda erişilemez (ölçüldü); gerekçe KNOWN-DEBT'te. Tetikleyici:
  düzeltme yayımlanınca hedefli tazelemeyle kaldırılır; her sürümden önce
  kontrol edilir. Sürüm notlarına girer (orjson emsali).

## Ortam

- **K-V** · 2026-11-05 · Bağımlılık değiştiren her merge'ün doğrulamasında
  depodaki `.venv` kontrollü tazelenir: önce yedek `freeze`, sonra CI'ın iki
  kurulum komutu; pip ve setuptools yükseltilmez; artık gerekmeyen bir paket
  yalnız kullanıcı onayıyla kaldırılır; sonra ölçümler.
- **(a)** · 2026-12-21 · K-V'ye dar istisna: pip ya da setuptools'un bilinen
  bir güvenlik kaydı varsa depodaki `.venv`'de o paket, önce yedek `freeze`
  alınarak, CI'ın kurduğu sürüme yükseltilir. İlk uygulama 2026-12-21:
  setuptools 84.0.0 → 84.2.1 (GHSA-xmj3-9gf7-h52w); pip 26.2.1'in kaydı
  yok, değişmedi.

## Süreç

- 2026-10-12 · Commit geçmişi yeniden yazılmaz. Kişisel e-posta adresi hiçbir
  yere yazılmaz.
- **Orantılılık** · 2026-11-09 · Tören riske göre ölçeklenir. CI'ı yeşil
  Dependabot yama/minör PR'ları ve yalnız belge PR'ları hafif süreçtir.
  Davranışı ya da CI'ı değiştiren işler tam süreçtir. Yalnız test ekleyen
  PR'lar hafif süreçtir, ama her yeni test için mutasyon denetimi zorunludur.
- **Kalıcı kural** · 2026-11-13 · `api.py`'deki herhangi bir HTTP ucunun yanıt
  kodu ya da gövdesi değişecekse iş durur, kullanıcı karar verir.
- **Yerel ölçüm düzeni (a)** · 2026-11-18 · Her PR'ın ilk adımı, merge'ü
  doğrulanmış önceki PR'ın ölçüm klasörünü arşivler ve siler. Kanıt dosyaları
  arşive gider; klon, sanal ortam, sandbox ve ölçüm taban dizinleri gitmez.
  Kopya SHA-256 ile doğrulanır; silmede joker kullanılmaz.
- **3a** · 2026-11-22 · Kararlar tek bir belge PR'ıyla depoya yazılır: sahip
  kayıtları, bayat cümleler ve bu dosya.

## 6E

- **K-E3(a)** · 2026-11-11 · Bir kusur önce `xfail(strict=True)` testi ve
  KNOWN-DEBT kaydıyla belgelenir, düzeltmesi ayrı PR'da gelir.
- **K-E4(a)** · 2026-11-11 · `.env`'e yazan beş çağrı yeri `call()` hata
  sınırından geçer. #75.
- **K-E5(a)** · 2026-11-11 · JiraClient testleri 6E-2'de yazılır; öteki küçük
  test boşlukları KNOWN-DEBT'te sahipli kalır. #74.
- **K-E7(a)** · 2026-11-11 · 6E-2 küçük PR'larla yapılır.
- **K-E8(a)** · 2026-11-09 · Bir kutu yalnız kanıtla işaretlenir.
- **K-E9(a)** · 2026-11-09 · Sahip kuralı: test ve doğrulama → 6E;
  temizlik, belge ve kurulum → Faz 7; yeni yetenek ya da büyük bağımlılık →
  v1.1. Kurala uymayanlar ("tartışmalı") kullanıcıya sorulur. *2026-12-24:*
  6E kapandı; bu kolun yeni işi yok, 6E'de bulunanlar durma kuralıyla v1.1.
- **K-E10(a)** · 2026-11-09 · Eski kalıntılar temizlendi. *2026-12-24:*
  Actions'taki üç eski ölçüm koşusu da silinmiş (GET, 404).
- **K-E11(a)** · 2026-11-09 · "6E başladı" tarihi, 6E-1'in ilk commit'idir.
  #72.
- **T1(a), T2(a)** · 2026-11-11 · Çok anahtarlı ayar kaydı bütün olarak
  tutarlı kalır ve sır gölgelenmesi düzeltilir (T1); `ensure_api_key`
  `OSError`'da "yalnız bu oturum" uyarısı verir (T2). 6E-2 PR6, #82.

### Tartışmalı kayıtların sahipleri — 2026-11-10

- **Faz 7:** `dra --version`; risk rengi; issue şablonları;
  `calculate_risk_score`'un kullanılmayan `module_name` parametresi.
  *2026-12-25:* `dra --version` (`5e9f4d4`), parametre (`d8d3c90`) ve risk
  rengi (`e1cbaf5`) kapandı.
- **6E:** başarısız sonuç yazımının gösterilmemesi; `calculate_risk_for_query`'nin
  sıfır-skor guard'ı; `_days_since`'in naive saati. *2026-12-24:* üçü de
  kapandı (`c1ddf9a`, `bf798c2`, `fc08d7c`).
- **v1.1:** istisna metinlerinin çevrilmemesi; kör nokta tazelik penceresi;
  `/blind-spots` `params`'ının ayrımlı birliği; `classify_bugs` kalıcılığı.
- **6E-3e** (Q-A (a), 2026-12-22; önce Q-A'ya bağlıydı): iki sürecin aynı
  ChromaDB dizinini paylaşması. *2026-12-24:* kapandı (`f6174f5`, karar (c)).
- **tests/tools** · 2026-11-11 · Kapsam ölçümünde %0 görünen
  `tests/tools/` araçları **Faz 7** (denetleyici; kullanıcının 2026-10-11
  "geliştirici araçlarının kusurları Faz 7" kararının uygulanması).

### 6E-2'nin kalanı — 2026-11-22

- **1a** · 2026-11-22 · KNOWN-DEBT'teki dört test boşluğu (`api.py`'nin kalan
  HTTP testleri, `results_repository`, `ui/results.py`, `cli.py`) ve başarısız
  sonuç yazımının gösterilmemesi 6E-2'de yapılır. 6E-2 bunlar bitince kapanır.
- **2a** · 2026-11-22 · Sıfır-skor guard'ı ve `_days_since`'in naive saati
  6E-3a'da (6E planının "deterministik doğruluk" alt fazı) yapılır.
- **(a)** · 2026-11-22 · Kalan iş dört PR'da, bu sırayla: `results_repository`
  testleri + başarısız yazımın xfail'i; düzeltmesi; `ui/results.py` + `cli.py`
  testleri; `api.py`'nin kalan HTTP testleri.
- **(a)** · 2026-11-22 · Başarısız sonuç yazımının düzeltmesi (6E-2 PR13):
  kaydedilemeyen sonuç yine döner ve bunu söyler. Analiz sayfası (tekli ve
  toplu) sonucun altında uyarı gösterir. `POST /analyze`, `/analyze/bulk` ve
  `/webhook/jira` yanıtlarına eklemeli `persisted` (bool); durum kodları ve
  mevcut alanlar aynı. Webhook 200 dönmeye devam eder. Sonuç dosyası atomik
  yazılır. `save_defect_density`'nin başarısızlığı `WARNING`.
  - Webhook'un "bug değil" dalında `persisted` false: hiçbir şey yazılmaz;
    false "kaydedilemedi" değil, "kayıt yok" demek.
  - Serileştirilemeyen değer (`TypeError`) yükselmeye devam eder; atomik
    yazım dosyayı korur, geçici dosya silinir.
- 2026-11-22 · Geçersiz UTF-8 baytlı sonuç dosyası bozuk JSON gibi
  karantinaya alınır, PR13'te. K-E9 uygulaması (denetleyici).
- **1a (PR13)** · 2026-11-22 · Yalnız bozuk dosya durumunda şu HTTP
  değişiklikleri onaylandı: `POST /analyze` 400 → 200, `POST /webhook/jira`
  500 → 200, `GET /results`, `/results/webhook`, `/risks` 500 → 200; bulk'un
  sayıları (alanların anlamı aynı).
- **2a (PR13)** · 2026-11-22 · Okuma `OSError` verirse ya da karantinanın
  taşıması başarısız olursa `upsert_result` ve `append_webhook_result`
  yazmaz, `False` döner (`persisted` false); dosya bayt bayt aynı kalır,
  günlüğe değer içermeyen bir satır düşer. Durum kodları aynı.

### 6E-3 ve sonrası — 2026-12-22

- **Durma kuralı** · 2026-12-22 · Kalıcı süreç kuralı; 6E'de yeni bulunan
  kusurlar için K-E3'ün yerine geçer. Keşifte bulunan bir kusur yeni PR ya da
  alt faz açmaz. Yalnız normal kullanımda (arayüz, API, Jira ya da LLM
  yolundan ulaşılabilen durum) veri kaybı, güvenlik açığı ya da yanlış risk
  skoru doğuruyorsa eldeki PR'da düzeltilir. Geri kalanı KNOWN-DEBT'e tek
  satırla v1.1 yazılır: `xfail` yok, soru yok. Yalnız elle bozulmuş dosyada
  görülen durum normal kullanım değildir.
- **6E'nin kapalı listesi** · 2026-12-22 · 6E-3a; 6E-3b+3c; 6E-4+6E-3d;
  6E-3e; 6E-5. *2026-12-24:* liste bitti.
- **Q-A (a) (K-E1)** · 2026-12-22 · Doğrulama sorularına "5. Ölçek ve
  dayanıklılık" eklenir, 6E-3e'de iki ölçümle: 100/1.000/10.000 bug'da süre ve
  bellek; API ile panel aynı ChromaDB dizinine ve sonuç dosyalarına aynı anda
  yazınca ne olduğu.
- **Q-B (a) (K-E2)** · 2026-12-22 · Altın veri seti yapılır (6E-4, 6E-3d'den
  önce): sentetik, yaklaşık 80 kayıt. Aday kayıt ve etiketleri uygulayıcı
  üretir, kullanıcı onaylar; modül adları `module-map.json` ile uyumlu.
- **K-E6 (a)** · 2026-12-22 · Gerçek LLM ölçümünü kullanıcı kendi makinesinde,
  uygulayıcının hazırladığı betikle koşar: yalnız sentetik veri, anahtar
  ortamdan, çıktıda sır ya da kişisel bilgi yok, çağrı sayısı ve kota önceden
  sorulur.
- **K-E6b (a)** · 2026-12-22 · Ağ envanteri Python denetim kancasıyla
  (`socket.connect`: adres, port, sayı; içerik değil); gönderilen alanlar
  kaynaktan ve sahte LLM yükünden. Sınır: Python dışı bağlantılar görünmeyebilir.
- **6E-3a, yedi karar, hepsi (a)** · 2026-12-22 · Her biri ayrı commit, tek PR.
  Onaylanan HTTP değişiklikleri: Jira'dan gelen bug'larda `GET /bugs`'a
  eklemeli `status_category`; skor ve seviye **değerleri**. Durum kodları ve
  mevcut alanlar aynı.
  - Guard: sorguda adı geçen modül, skoru 0 olsa da seçilir.
  - `_days_since`: saat dilimsiz `now` açık hata.
  - K1: Jira'dan İngilizce yanıt istenir, açık/kapalı durum kategorisinden;
    kategori yoksa ad eşlemesi. Canlı doğrulama 6E-3b+3c'deki kullanıcı
    koşusunda. *2026-12-23:* yapılamadı, v1.1 (aşağıda).
  - K2: webhook bug'ı senkrondan sonraki skoru alır; kayıtlı bug çift
    sayılmaz; hesap bellekte.
  - K3: 30 günlük pencere anı karşılaştırır.
  - K4: sorgu modül adını tam kelime + en çok bir ek olarak eşleştirir.
  - K5: README'nin "bir iki bug CRITICAL olamaz" cümlesi düzeltilir; tavan
    eklenmez.
- **6E-3b+3c, beş karar, hepsi (a)** · 2026-12-23 · Tek PR. HTTP durum kodları
  ve gövdeleri aynı kalır.
  - K1: sırların maskesi genişler (kısa ve etiketli parola, JSON, `Basic`,
    bağlantı dizesi, JWT, GitHub, AWS, Google, küçük harfli `bearer`, çerez).
  - K2: TR telefon, TCKN, IBAN ve kart (kontrol haneleriyle), Türkçe harfli
    e-posta maskelenir.
  - K3: `ANONYMIZE_DATA`'yı yalnız açık bir "hayır" kapatır; boş ya da
    tanınmayan değer açık sayılır, tanınmayan uyarı yazar.
  - K4: serbest sorguda skorun modülü yalnız prompt'a yazılır; eşlemenin
    niteliği 6E-3d'de.
  - MODEL: varsayılan Groq modeli `openai/gpt-oss-120b`; ad ayardan
    değiştirilebilir; sunulmayan model ve geçersiz anahtar ayrı iletiyle.
- **ADF webhook açıklaması** · 2026-12-23 · v1.1'den 6E-3b'ye alındı: K1 ve K2
  ile aynı sızıntı.
- **LLM çağrısı** · 2026-12-23 · En çok 4.000 token, `reasoning_effort` "low"
  yalnız gpt-oss modellerinde, sıcaklık 0,3. `GROQ_SLEEP`'in varsayılanı
  değişmez; belgeler ve yardım metni 13 saniye önerir.
- **6E-3b+3c'nin kalan bulguları v1.1** · 2026-12-23 · KNOWN-DEBT, "6E-3b+3c:
  ağ, maskeleme ve yapay zekâ ölçümü". Canlı Jira doğrulaması (6E-3a, K1)
  site kapalı olduğu için yapılamadı; o da v1.1.
- **6E-4, etiket onayı** · 2026-12-24 · Kullanıcı 80 kaydı ve 20 sorguyu okuyup
  onayladı, düzeltme yok. Etiketler dondu: `tests/data/golden-set.json`,
  bekçisi `test_the_labels_are_frozen`. Araç onaydan önce sette
  çalıştırılmadı.
  - **K1 (a)** Set sınıflandırıcının 10 modülü + Genel ile kalır; PR Risk'e ve
    `module-map.json`'a dokunulmaz. Q-B'deki "modül adları `module-map.json`
    ile uyumlu" şartı bununla **düzeltildi**: o dosya bu deponun kod
    bölümlerini adlandırıyor (Analysis Service, Jira Client…), sınıflandırıcı
    ürün modüllerini (Payment, Inventory…). Ortak ad yok; tek set ikisine
    birden hizmet edemez ve ölçülen dört iş ürün modülleriyle çalışıyor.
  - **K2 (a)** Geliştirme/test bölmesi, araç çalışmadan önce yazılan bir denge
    kuralıyla yenilendi (tohum 6600; 42 geliştirme, 38 test). İlk bölmede
    Payment'ın 8 kaydının hepsi teste düşmüştü.
  - **K3 (a)** No 1 ve 2 Notifications, No 14 Authentication, No 11 PG-06.
  - **Plandan sapma, kabul** Set birebir TR/EN paralel değil: 15 aynı-sorun
    grubunun 7'si iki dilli. Paralel olsaydı her kaydın çevirisi eşi olurdu ve
    benzerlik ölçümü çeviri ölçerdi.
- **6E-3d, üç karar, hepsi (a)** · 2026-12-24 · Görünen skorun ve pattern/kopya
  listelerinin değerleri değişir (API dahil); HTTP kodları ve yanıt alanları
  aynı.
  - **1a** Sorguda modül adı geçmiyorsa önce sınıflandırıcıya sorulur. Bulduğu
    modül yüklü veride yoksa ya da cevap "Genel" ise benzerlik oyu sürer:
    kullanıcının Jira bileşen adları bizimkilerden farklı olabilir, skor 0'a
    düşmemeli.
  - **2a** Pattern ve kopya tespiti yalnız aynı modüldeki kayıtları
    karşılaştırır. Süzgeç ChromaDB sorgusunun içindedir; kopyada da öyle kalır,
    sonuç sayısı değişmez (ikinci karar, aynı gün).
  - **3a** Sınıflandırıcıda eşitlikte Security, sonra Performance öne geçer;
    kelime listesi değişmez.
- **6E-3d'nin kalan bulguları v1.1** · 2026-12-24 · KNOWN-DEBT, "6E-4+6E-3d:
  pattern, benzerlik ve serbest sorgu". README'nin pattern anlatımı Faz 7.
- **6E-3e, ChromaDB dizini (c)** · 2026-12-24 · API ile panel ChromaDB dizinini
  paylaşmaz: panel `data/chroma_db`'de kalır, API `data/chroma_db_api`'yi
  kullanır. Gerekçe: iki süreç bug listesini zaten ayrı ayrı belleğine
  yüklüyor; ortak dizinin tek kazancı gömme süresi.
  - **Reddedildi (a)** Süreçler arası kilit + öteki süreç yazdıysa istemciyi
    yeniden açma. Depo dışı denemede bozulmayı kapattı, ama ChromaDB'nin iç bir
    sınıfına, dakikalar sürebilen bir beklemeye ve kilit alınamadığında
    `/refresh` yanıtının değişmesine dayanıyor.
  - **Reddedildi (b)** Yalnız belgelemek: kalıcı bozulma riski sürerdi.
- **6E-3e, sonuç dosyaları ve büyük yükleme** · 2026-12-24 · İkisi de ölçümle
  doğrulanınca durmadan düzeltildi. Sonuç dosyaları işletim sisteminin kilidi
  altında, ayrı bir kilit dosyasıyla; bekleme sınırlı, süre dolarsa bugünkü
  "kaydedilmedi" yolu. ChromaDB yazmaları istemcinin bildirdiği sınıra göre
  parçalanır, koda sayı yazılmaz.
- **6E-3e'nin kalan bulguları v1.1** · 2026-12-24 · KNOWN-DEBT, "6E-3e: ölçek
  ve eşzamanlılık". README'nin dizin temizliği bölümü Faz 7.
- **6E kapandı** · 2026-12-24 · 6E-5'in merge'üyle geçerli. Kalan bulgular v1.1
  (KNOWN-DEBT), kalan işler Faz 7; Faz 7'nin tek envanteri ROADMAP'in Faz 7
  bölümünün başında.

## Sınıflandırıcı

- **Kural E** · 2026-11-11 · Anahtar tam kelime olarak eşleşir, ardından en
  çok bir ek gelebilir; Türkçe İ/I/ı katlanır; bileşenler arası çakışmada
  uzun eşleşme kazanır; aynı anahtar bir kez sayılır. 6E-2 PR4, #76.
- **Kalıcı kabul ölçütü** · 2026-11-12 · Eski kuralın (`27e45db`) doğru
  bulduğu hiçbir girdi yanlışa dönmez; PR4'ün gerilemesi v1.1'e bırakılmaz.
  #77, #78.
- 2026-11-13 · "ödemeli" ve "slowly" anlam çakışmaları bilinen sınırdır
  (v1.1). Gerileme olmayan biçimler (şifrelen-, tıkla-, doğrula-, hatırlat-,
  "Önbelleğe", "Hesabım kilitlendi") v1.1. #78.
- 2026-12-24 · Kalıcı kabul ölçütü değişmez; 6E-3d'nin 3a'sı için tek kayıtlı
  istisna: "Yavasca acilan menu" (Türkçe karaktersiz, küçük ve büyük harfli)
  Frontend'den Performance'a geçti. Eski korpusların 1.620 girdisinde yön
  değiştiren başka başlık yok; örnek veriler aynı (TR 20/20, EN 19/20).
  Gerekçe: onaylı kılavuzda "sonuç doğru ama yavaş" Performance'tır; eski
  Frontend cevabı insan onaylı değildi, sınıflandırıcının o günkü çıktısıydı.

## 6E-2 PR'ları

- **PR5** · 2026-11-13 · #80.
  - K1/K2(a): sayfa hatasında eski veri korunur ve kullanıcıya mesaj
    gösterilir.
  - K3(a): 10.000 kayıt tavanı en küçük biçimde bildirilir; yapılandırılabilir
    sınır yok.
  - K4(a): `OSError` `call()`'a iletilir.
  - `bugs.json` atomik yazılır.
  - A(a): `/refresh` hatada 500 döner, kesik çekimde `"truncated"` alanı
    taşır.
  - B(a): kesik çekim metni JQL tavsiyesi içermez.
  - `.gitignore`'a `data/*.tmp`.
- 2026-11-16 · opentelemetry-api 1.45.2'ye yükseltildi
  (CVE-2026-126360), K-G1 ile. #81.
- 2026-11-17:
  - `/refresh`'in 500 `detail`'i sabit metin. 6E-2 PR6, #82.
  - `api.py`'nin genel 500 dalları ve `LLMError` sabit metin. 6E-2 PR7, #83.
  - Y1 ve Y2 (sır deposu) 6E'de. 6E-2 PR8, #84.
  - `/analyze`'ın 4xx dalları ve webhook'un 429'u v1.1.
  - Gruplama: PR7 kullanıcı mesajları, PR8 sır deposu.
- 2026-11-18:
  - `SECURITY.md`'nin cümlesi PR9'da düzeltilir. #85.
  - Okunamayan depo PR10'da. #86.
  - PR10'un yan bulguları: API key 6E'de (PR11, #87); kurulum sihirbazı,
    durum satırları ve geri koyma sınırı v1.1.
  - PR11: okunamayan depoda sunucu yeni anahtar üretmez ve hiçbir şey yazmaz;
    kimlik doğrulamalı uçlar 503 döner (yeni metin yalnız okunamayan
    durumda); Ayarlar'da üretim onayla yapılır ve düz metin uyarısı
    gösterilir. #87.
- 2026-11-17 · T1'in bilinen sınırı (depo ile `.env` arasında ortak işlem yok)
  v1.1. K-E9 uygulaması (denetleyici).
- 2026-12-20:
  - filelock 4.3.0'a yükseltildi (30 kayıt), K-G1 ile; genç sürüm istisnası
    gerekmedi (≈28 gün).
  - **(a)** 6E-2'ye ek PR: dizi olmayan geçerli JSON sonuç dosyasının sessizce
    ezilmesi (önce kırmızı test, sonra düzeltme). Uygulandı: 6E-2 PR14
    (2026-12-21). Biçim denetleyicinin önerisi (1a emsali): okuma anında
    bozuk JSON gibi karantina, değer içermeyen `WARNING`, kenara
    alınamazsa 2a; HTTP yanıtları aynı (ölçüldü). Dizinin elemanları
    nesne değilse ne olacağı ayrı soruydu; karar 2026-12-21 (a), aşağıda.
  - Webhook ile gelen kaydedilemeyen sonucun arayüzde görünmemesi v1.1. K-E9
    uygulaması (denetleyici).
- 2026-12-21:
  - **(a)** Sonuç dosyası bir dizi ama elemanlarından biri nesne değilse
    (ör. `[1, "x"]`) dosya "biçimi yanlış" sayılır ve PR14'ün kuralıyla
    kenara alınır. Karışık dizi bütünüyle kenara alınır, geçerli kayıtlar
    dahil; ayıklama yok. Denetim yalnız eleman türü. Onaylanan HTTP
    değişiklikleri, yalnız bu durumda: `POST /analyze`, `POST /webhook/jira`,
    `GET /risks`, `GET /blind-spots` 500 → 200; `GET /results` ve
    `GET /results/webhook` bozuk dizi yerine `[]`. Uygulandı: 6E-2 PR15.
  - **1a** Aynı durumda `POST /analyze/bulk`'ın "anahtarlar atlandı"
    gövdesi yerine dosya yokkenki gövde (PR13'teki UTF-8 kararının
    emsali). Uygulandı: 6E-2 PR15.
  - **2a** Yoğunluk haritasında değeri nesne olmayan bir modül de biçimi
    yanlış, aynı kural; `GET /risks` 500 → 200, yalnız bu durumda.
    Uygulandı: 6E-2 PR15.
  - **3a** Nesnelerin içindeki alan türleri (sonuç kayıtlarında
    `analyzed_at`, `affected_modules` …; yoğunlukta `bug_density` …) v1.1:
    şema doğrulaması yeni yetenek (K-E9).
  - Karantina adındaki saniye çözünürlüklü damga v1.1 bilinen sınır. K-E9
    uygulaması (denetleyici); "güvenli taraf" öncülü yalnız Windows'ta
    ölçüldü (KNOWN-DEBT).
- 2026-12-22:
  - **(a)** Karantina adındaki saniye çözünürlüklü damga v1.1'de kalır,
    öncülü düzeltilerek: Linux'ta aynı saniyedeki ikinci karantina ilk
    kopyayı ezebilir; pratikte aynı dosyanın bir saniye içinde iki kez
    bozulmasını gerektirir. Python belgesi; Linux'ta ölçülmedi
    (KNOWN-DEBT). 6E-2 PR16.
  - **2a** Sonuç kaydındaki `risk_score`'un ve tanınmayan `risk_level`'ın
    başlığın ham HTML'ine kaçırılmadan girmesi v1.1: ölçülen tek yol
    dosyayı elle ya da başka bir araçla düzenlemek (KNOWN-DEBT; 6E-2
    PR16'da iki `xfail(strict)`).
  - **3a** LLM'in yanlış türde verdiği alanların (`affected_modules`,
    `test_scenarios`, `recommended_actions`, `reasoning`) doğrulanmadan
    diske yazılması 6E'de, ayrı PR'da düzeltilir (6E-2 PR17), `api.py`'nin
    kalan HTTP testlerinden (PR18) önce. 2026-12-21 tarihli 3a dosyadan
    okunan alanlar için v1.1 olarak kalır; bu karar yazılan LLM çıktısı
    için. Uygulandı: 6E-2 PR17. Yanlış tür varsa kayıt yapılmaz, değer
    taşımayan bir `WARNING` yazılır, değer dönüştürülmez; üç ucun durum
    kodu ve gövdesi değişmez.
  - **(a)** Analiz sayfasının, LLM'in liste yerine sayı verdiği bir sonucu
    çizerken `TypeError` ile düşmesi v1.1 (KNOWN-DEBT; 6E-2 PR17'de ölçüldü,
    böyle bir kayıt diske yazılmıyor).
  - **6E-2, PR18'in merge'üyle kapanır** ((a), 2026-11-22: son iş `api.py`'nin
    kalan HTTP testleri). PR18'in ölçtüğü dört kusur düzeltilmedi (K-E3(a));
    sahipleri 2a ve 3a (PR18), aşağıda.
  - **1a (PR18)** Push edilmemiş PR18 dalı, sahte test anahtarı gizli bilgi
    taramasında yanlış alarm vermesin diye `main`'den yeniden kuruldu; uzak
    geçmiş değişmedi, `.gitleaks.toml`'a istisna eklenmedi.
  - **2a (PR18)** Webhook gövdesinde beklenmeyen türler (düz metin 500; 500
    ile yanıtlanıp yine de kaydedilen sonuç) v1.1: gelen yükün şema
    doğrulaması, 2026-12-21 tarihli 3a'nın ailesi (KNOWN-DEBT).
  - **3a (PR18)** `.env`'deki geçersiz `GROQ_SLEEP` ve
    `python -m defect_risk_analyzer.api`'nin `API_HOST`/`API_PORT`'u
    okumaması Faz 7 (kurulum/yapılandırma, K-E9). İkincisi `0.0.0.0`'a
    bağlandığı için README'deki başlatma yönergesi yazılırken öncelikli.
    *2026-12-24:* ikisi de yapıldı (aşağıda, Faz 7, 3a ve 4a).

## Faz 7 ve sonrası

- 2026-10-11 · Sıra: 6E → Faz 7 → v1.1. *2026-12-24:* 6E bitti, Faz 7 başladı.
- 2026-10-11 · Türkçe dosya adları İngilizceye çevrilir (`BASLAT.bat` →
  `START.bat` vb.), Faz 7'de.
- 2026-10-11 · Geliştirici araçlarının kusurları Faz 7'de.
- 2026-10-11 · Claude'un LLM sağlayıcısı olarak eklenmesi v1.1.
- 2026-11-22 · "Could not store … falling back to .env." `WARNING`'i, depo
  yazmayı kabul edip geri okuyamadığında yanıltıcı; Faz 7 (temizlik). K-E9
  uygulaması, denetleyici. *2026-12-25:* yapıldı (`c095c6d`).
- 2026-11-22 · Atomik JSON yazımının iki kopyası (`jira_client` ve
  `results_repository`) Faz 7'de birleştirilir (temizlik). K-E9 uygulaması,
  denetleyici. *2026-12-25:* yapıldı (`9febb16`).
- **Faz 7'nin başı, dört karar** · 2026-12-24
  - **1a** Faz 7 ikiye bölünür. 7a: program doğru kurulsun ve çalışsın (4 PR).
    7b: README, demo, sürüm (3 PR). "Açık sorular"dan taşındı.
  - **2a** Envanterin † işaretli yedi maddesinden yalnız 16 (İngilizce
    bağlaçlar) v1.0'a girer; 14, 15, 45, 46, 47 ve 51 v1.1.
  - **3a** `API_HOST` varsayılanı `127.0.0.1`: sunucu yalnız bu makineden
    erişilir. Jira webhook'u başka makineden geliyorsa kullanıcı `0.0.0.0`
    yazar; `.env`'inde yazmış olanın seçimi korunur. Docker ve
    `docker-compose.yml` adresi kendileri verdiği için değişmez.
  - **4a** Geçersiz `GROQ_SLEEP` varsayılan 2 saniyeye döner, günlüğe
    `WARNING` düşer. Onaylı HTTP değişikliği: `POST /reload-config` bu durumda
    500 yerine başarılı döner.
- 2026-12-24 · Envanterin 3. maddesi (proje klasörü yokken veri dizini)
  kurulum yolu kararına bağlı; 7a'nın 2. PR'ına kayar. 1. PR'da yalnız ölçüldü.
  Denetleyici.
- **Panel yalnız bu bilgisayara açılır (a)** · 2026-12-24 · Varsayılan adres
  `127.0.0.1`; Docker'da yayınlanan port da kapsamda. Kullanıcının bilerek
  verdiği başka adres geçerli kalır. Sırların Ayarlar sayfasında tarayıcıya
  gönderilmesi v1.1.
- **`tokenizers` pini 7a'nın 1. PR'ında** · 2026-12-24 · Taze kurulumun çökmesi
  durma kuralına girer (ana işlev çalışmıyor), 2. PR'a bırakılmaz. Zaten dolaylı
  kurulan bir paket olduğu için yeni bağımlılık sayılmaz.
- **Kurulum: 7a'nın 2. PR'ı** · 2026-12-24
  - Ana dağıtım `pipx install` + `dra`, ikincil Docker (ROADMAP'in dağıtım
    satırı onaylandı). Geliştirici yolu editable kurulum; `BASLAT.bat` depoyu
    indiren Windows kullanıcısı için kalır.
  - **1a** v1.0 yalnız Python 3.11'i destekler; 3.12 ve sonrası chromadb 1.x
    ile, v1.1'de.
  - **2a** Proje klasörü yokken veri ve `.env`, kullanıcı klasöründeki
    `.defect-risk-analyzer` altında durur. Yeni bağımlılık yok (`platformdirs`
    alınmadı); `DRA_BASE_DIR` ve proje klasörü kuralları önce gelir.
  - **3a** Zorunlu olmayan bir kurulum denetimi iş akışı (Windows, macOS,
    Linux). Mevcut iş akışları ve zorunlu kontroller değişmez.
  - **4** Örnek veri pakete girer; `dra` Streamlit'in e-posta sorusunu kapatır;
    belgelenen kurulum komutları CI'ın kısıt dosyasını kullanır.
- **Kod temizliği: 7a'nın 3. PR'ı** · 2026-12-25
  - **1a** `calculate_risk_score`'un `module_name` parametresi silinir. Modül
    ağırlığı eklenmez; hiçbir skor değişmez.
  - **2a** `format_pattern_summary` ve yalnız onun kullandığı dil anahtarları
    silinir. `GET /patterns` yanıtı (`code` ve `params` dahil) aynen kalır.
  - **3a** Sırların kimlik deposuna taşınması gerçek Windows deposunda, sahte
    anahtarlarla bir kez denenir ve deneme kendi kayıtlarını siler.
  - Dependabot'un açık openai PR'ı (#110) 7b'deki bağımlılık tazelemesine
    kalır. Aynı PR streamlit'i de 1.69.0'a yükseltiyor.
- **Parola kutusu kusuru aynı PR'da düzeltilir (a)** · 2026-12-25 · Durma
  kuralının güvenlik maddesi: ekranda "kaydedildi" denirken eski anahtar
  kullanılmaya devam ediyordu. Ayarlar'ın iki bölümü ve kurulum sihirbazı
  forma alınır; Enter kaydetmez, sağlayıcı seçimi formun dışında kalır.

- **Düzen: 7a'nın 4. PR'ı** · 2026-12-25
  - **1a** Risk renkleri yalnız risk seviyesini ve pattern ciddiyetini
    gösterir; modül, haftalık ve açık/kapalı grafikleri başka renk kullanır.
  - **2a** Gömülü CSS'in `.streamlit/config.toml` temasına taşınması v1.1.
  - 2026-10-11 kararı uygulandı (`30df20b`). Eski ad → yeni ad:
    `BASLAT.bat` → `START.bat`, `DURDUR.bat` → `STOP.bat`. Bu tarihten önceki
    kayıtlar eski adı söylemeye devam eder.
  - `START.bat`'ın `dashboard.log` yönlendirmesi ve yarıda kalan ilk kurulumu
    v1.1'de kalır. Denetleyici.
- **Bağımlılık tazelemesi: 7b'nin 1. PR'ı** · 2026-12-25
  - **1a** Dolaylı paketler tam tazelenir; yalnız en az üç gün önce yayımlanmış
    sürümler alınır (bu PR'da 2026-12-22 dahil). Doğrudan paketlerde yalnız
    #110'un ikisi yükselir: openai 3.74.1, streamlit 1.69.0. Sorun çıkaran paket
    eski sürümde kalır, nedeni yazılır. Uygulandı: watchdog 6.0.0'da kaldı.
  - **2a** Düzeltmesi olmayan açıklar sürüm notuna yazılır, v1.0 onları beklemez.
  - **3a** OpenAI ve Groq bağlantılarının sertifika farkı ölçülür ve belgelenir,
    kod değişmez.
- **Vitrin: 7b'nin 2. PR'ı** · 2026-12-25
  - **1a** `LICENSE` ve `pyproject.toml`'daki ad "Mustafa Can" kalır. "Açık
    sorular"dan taşındı.
  - **2a** Üniversite/akademi bağlamı README'de yazılmaz; altın setin yöntemi ve
    sonuçları anlatılır. "Açık sorular"dan taşındı.
  - **3a** Streamlit Cloud demosu (envanter 22 ve 23): yalnız örnek veri, dil
    İngilizce'ye sabit; dil seçici, Ayarlar, sihirbaz, Jira ve LLM kapalı.
  - (17) README'de örnek veriden üç sabit ekran görüntüsü; GIF yok.
  - (21) `README.tr.md` tam çeviridir, özet değil.
  - (26) Hata ve öneri için iki kısa İngilizce issue şablonu.
  - Demo yayınlanmadan README'ye bağlantı ya da yer tutucu konmaz; adres 7b'nin
    3. PR'ında eklenir.
  - `v1.0.0` etiketinden önce, yeni paketlerle macOS'ta en az bir yeşil "Install
    check" görülür.
  - *2026-12-26, #114'e ek:* `.gitleaks.toml`'daki README istisnası yalnız
    `README.tr.md`'yi de kapsar; kural, değerin biçimi ve `AND` aynı, başka
    istisna eklenmez.
  - *2026-12-26, #114'e ek:* grafikte kesilen skor etiketi v1.1'den bu pakete
    alındı: kullanıcı yanlış skor okuyor, durma kuralına girer.
  - *2026-12-26, #114'e ek:* README'nin ölçüm bölümü, etiketleri onaylayan QA
    uzmanının projenin sahibi olduğunu ve kayıtların yapay zekâ yardımıyla
    yazıldığını söyler.
- **Sürüm: 7b'nin 3. PR'ı** · 2026-12-26
  - **1a** Bağımsız denetim bu PR'dan önce yapıldı; yayına engel yok. Bulgular bu
    PR'da ya da `KNOWN-DEBT.md`'de.
  - **2a** `v1.0.0` etiketini kullanıcı GitHub'ın Release sayfasından oluşturur.
    Etiketler için CI denetimi eklenmez; yerelden `git tag -a` atılmaz.
  - **3a** `CHANGELOG.md` ve sürüm notu bu PR'da yazılır; Release'i kullanıcı
    yayınlar.
  - **4a** Webhook tarifi Jira Automation'a göre. `POST /webhook/jira` olay adı
    taşımayan ama `issue` taşıyan isteği kabul eder; olay adı varsa kural aynı.
    Kimlik denetimi ve yanıt biçimi değişmez.
  - Sürüm notunun ve etiketin kapanışı için ayrı PR açılmaz.
- **README düzeltmeleri** · 2026-12-26 · İkinci bağımsız denetimin beş metin bulgusu README'de düzeltilir, kod değişmez; koddaki bulgular v1.1, ilki trend kuralı.

## Açık sorular

Karar bekliyor. Kullanıcı karar verince madde yukarıdaki ilgili başlığa
taşınır.

Bugün açık soru yok (2026-12-26).
