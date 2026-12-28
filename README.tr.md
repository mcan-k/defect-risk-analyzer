# Defect Risk Analyzer

[English](README.md) · **Türkçe**

[![Testler](https://github.com/mcan-k/defect-risk-analyzer/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/mcan-k/defect-risk-analyzer/actions/workflows/tests.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](pyproject.toml)
[![Lisans: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Jira projenizin bug geçmişini okur ve hangi modüllerin en riskli olduğunu gösterir; QA ekibi teste nereden başlayacağına buna bakarak karar verebilir.

**[Canlı demoyu açın](https://defect-risk-analyzer.streamlit.app)** — kurulum yok, yalnız örnek veri; dili İngilizce. 12 saat kimse kullanmadıysa uykudadır; sayfadaki düğme onu uyandırır.

![Genel Bakış sayfası: örnek veride her modülün risk skoru](docs/images/tr/overview.png)

## Kurulum

Windows, macOS ya da Linux'ta [Python 3.11](https://www.python.org/downloads/release/python-3119/), [pipx](https://pipx.pypa.io) 1.6 ya da yenisi ve Git gerekir. Daha yeni Python sürümleri henüz desteklenmiyor; 3.11 onların yanına kurulabilir.

```bash
pipx install --python 3.11 --pip-args="-c https://raw.githubusercontent.com/mcan-k/defect-risk-analyzer/main/.github/constraints/ci-linux-py311.txt" git+https://github.com/mcan-k/defect-risk-analyzer.git
```

Sonra herhangi bir klasörden başlatın; tarayıcınız kendiliğinden açılır:

```bash
dra
```

**Jira olmadan deneyin.** İlk ekranda demo modunu seçin, program 20 uydurma bug yükler. Hesap ya da anahtar gerekmez. Yalnız yapay zekâ analizi, Groq'tan ya da OpenAI'dan alacağınız kendi anahtarınızı ister.

- `-c ...` her paketi, projenin test edildiği sürümle kurar. **Intel işlemcili Mac'te** ya da macOS 13 ve öncesinde `--pip-args="..."` bölümünün tamamını çıkarın: o paketlerden birinin bu sistemler için hazır sürümü yok.
- Ayarlar ve veriler, kullanıcı klasörünüzdeki `.defect-risk-analyzer` klasöründe durur.
- İlk açılışta arama için küçük bir dil modeli iner (yaklaşık 80 MB).
- **Şirket ağı:** ağınız trafiği kendi kök sertifikasıyla denetliyorsa `SSL_CERT_FILE` (OpenAI ve Groq için) ve `REQUESTS_CA_BUNDLE` (Jira için) değişkenlerine, o kökü de içeren tam bir sertifika dosyasının yolunu yazın.

Docker dahil [öteki kurulum yolları](#öteki-kurulum-yolları) aşağıda.

## Ne yapar

- **Her modül için risk skoru**, 0 ile 100 arasında; kayıtlı bug'larınızdan [sabit bir formülle](#risk-skoru-formülü) hesaplanır. Skoru yapay zekâ hesaplamaz ve değiştiremez.
- **Kör noktalar:** kimsenin analiz etmediği riskli modüller, kimsenin dokunmadığı acil bug'lar, çok bekleyen bug'lar ve bug sayısı artan modüller.
- **Yapay zekâ analizi:** bir bug, serbest bir soru ya da bir bug listesi için skorun açıklaması, test senaryoları ve öneriler. Kendi Groq ya da OpenAI anahtarınızı kullanır.
- **Pattern ve kopya tespiti** (deneysel): birbirine benzeyen bug'ları gruplar, yalnız aynı modülün içinde. Yapay zekâ anahtarı gerekmez.
- **Pull request raporu:** pull request'e, dokunduğu modüllerin riskini yorum olarak yazan örnek bir GitHub Actions iş akışı.
- **Jira webhook'u** (isteğe bağlı): Jira'da bir bug açıldığında ya da güncellendiğinde onu analiz eder.

Arayüz Türkçe ve İngilizcedir. Skorun arkasındaki fikirler ISTQB'nin hata kümelenmesi ve risk tabanlı test ilkeleridir; ancak modülün iş etkisi skorda yer almaz.

![Buglar sayfası: bir modülün bug'ları bir pattern olarak gruplanmış](docs/images/tr/bugs.png)

![Analiz sayfası: serbest bir sorunun skoru ve açıklaması](docs/images/tr/analysis.png)

*Görüntüler örnek veriyi gösterir. Analiz sayfasındaki skor hesaplanmıştır; açıklama, senaryolar ve öneriler görüntü için yazılmış örnek metindir, gerçek bir yapay zekâ modelinin cevabı değildir.*

Kodun tamamı bir yapay zekâ asistanıyla (Claude) yazıldı. Gereksinimler, kararlar ve kabul proje sahibinindir.

### Risk skoru formülü

```
base_score = (priority_factor × 60) + (bug_density × 40)
adjusted   = base_score × open_ratio_factor × trend_multiplier × volume_factor
risk_score = clamp(adjusted, 0, 100)
```

- **Öncelik (`priority_factor`, 0–1):** bug önceliklerinin ortalama ağırlığının 5'e bölümü (Highest 5, High 4, Medium 3, Low 2, Lowest 1).
- **Yoğunluk (`bug_density`, 0–1):** modülün bütün bug'lar içindeki payı. ISTQB'nin "defect density" ölçüsü değildir; o, ürünün büyüklüğüne bölünür.
- **Açık oranı (`open_ratio_factor`, 1,0–1,5):** açık bug arttıkça skor artar.
- **Trend çarpanı (`trend_multiplier`):** artıyorsa 1,3, sabitse 1,0, azalıyorsa 0,8. Son 30 günde açılan bug'lar, modülün daha eski bütün bug'larıyla karşılaştırılır: çoksa artıyor, eşitse sabit, azsa azalıyor.
- **Hacim (`volume_factor`):** bir, iki ve üç bug için 0,55, 0,70 ve 0,85; dörtten itibaren 1,00. Az sayıda bug zayıf kanıttır, bu yüzden skor düşürülür. Bu bir üst sınır değildir: yeni ve açık iki Highest bug yine KRİTİK seviyeye çıkar (82).

Seviyeler: 80'den itibaren KRİTİK, 60'tan itibaren YÜKSEK, 35'ten itibaren ORTA, altı DÜŞÜK.

## Ne kadar iyi çalışır

Skorlar formüle birebir uyar; bu testlerle denetleniyor. *Öteki* bölümlerin ne kadar iyi olduğu 2026-12-24'te, Türkçe ve İngilizce 80 uydurma bug kaydı ve 20 serbest soruyla ölçüldü. Kayıtlar yapay zekâ yardımıyla yazıldı. Beklenen cevapları bir QA uzmanı okuyup onayladı; bu kişi projenin sahibi, yani ölçüm bağımsız bir değerlendirme değil. Sınırlar ölçümden önce yazıldı ve sonra değiştirilmedi.

Sonuçlar, test için ayrılan 38 kayda ve 20 sorunun tamamına ait. Köşeli parantezler %95 güven aralığıdır: örnek bu kadar küçükken aralıklar geniştir.

| Ne ölçüldü | Sonuç | Sınır | Tuttu mu? |
|---|---|---|---|
| Serbest soru: doğru modülün skoru geliyor | 20'de 17 = %85 [64–95] | %75 | evet, ama kesin değil |
| Pattern: gruplanan çiftlerden gerçekten ilgili olanlar | 52'de 31 = %60 [46–72] | %60 | **hayır** (%59,6) |
| Pattern: ilgili çiftlerden bulunanlar | 37'de 31 = %84 [69–92] | %50 | evet, *aşağıya bakın* |
| Kopya: önerilerden gerçekten kopya olanlar | 34'te 3 = %9 [3–23] | %80 | **hayır** |
| Kopya: gerçek kopyalardan önerilenler | 9'da 3 = %33 [12–65] | %50 | **hayır** |
| Benzer bug: eşi ilk sırada | 15'te 3 = %20 [7–45] | %60 | **hayır** |
| Benzer bug: eşi ilk üçte | 15'te 4 = %27 [11–52] | %75 | **hayır** |
| Benzer bug: eşi ilk beşte | 15'te 4 = %27 [11–52] | %85 | **hayır** |
| Modülü boş bir bug'ın modülünü tahmin | 38'de 21 = %55 [40–70] | %75 | **hayır** |
| Aynısı, en zayıf modüllerde (Performance, Security) | ikisinde de 4'te 0 | %50 | **hayır** |

- **Serbest soru:** düzeltmeye yol açan aynı 20 soruyla ölçüldü; düzeltmeden önce 20'de 14'tü.
- **Pattern:** bir modülün bütün bug'larını tek grup yapmak birebir aynı sonucu veriyor. Pattern tespiti bu sette bundan fazlasını göstermedi.
- **Kopya:** on öneriden yaklaşık dokuzu yanlış. Listeyi göz gezdirilecek adaylar olarak görün.
- **Dil:** arama modeli metnin konusundan çok diline tepki veriyor. Eşi yalnız öteki dilde olan bug'ların eşi hiç bulunamadı (13'te 0).
- **Yapay zekâ metni:** bir modelle tek günde yapılan 15 çağrıda hiç bug numarası ya da modül uydurmadı, ama verinin desteklemediği genel iddialar yazdı. Açıklamayı kullanmadan önce kontrol edin.

2026-12-25'teki paket güncellemeleri bu sonuçların hiçbirini değiştirmedi. Ölçümü bir [geliştirme kopyasında](#geliştirme), panel orada bir kez açıldıktan sonra `python tests/tools/golden_set_eval.py` ile tekrarlayabilirsiniz.

## Sınırlar

- **Skor bir olasılık değildir.** Kayıtlı bug'ları özetler. Sonradan çıkan bug'larla karşılaştırılmadı; 80, "%80 hata çıkma ihtimali" demek değildir. Aynı projenin modüllerini birbiriyle karşılaştırmak için kullanın.
- **Trend:** yeni bug'lar [daha eskilerin tamamıyla](#risk-skoru-formülü) karşılaştırılır. Bu yüzden uzun geçmişi olan bir modül, çok sayıda yeni bug gelse de azalıyor sayılabilir ve bu, skorunu düşürür. Bug sayısı artan modüller kör noktası da aynı kurala bağlıdır ve böyle bir modülü kaçırabilir.
- **Öncelik bir ortalamadır:** düşük öncelikli bir bug eklenmesi skoru düşürebilir.
- Skor ancak Jira'daki veri kadar iyidir: öncelikler, durumlar, tarihler ve bileşen alanı. Bileşeni boş bir bug'ın modülü anahtar kelimelerden tahmin edilir ve bu tahmin zayıftır (yukarıda).
- **Boyut:** en çok 10.000 bug yüklenir. 1.000 bug'da ilk yükleme yarım dakika kadar, Buglar sayfası 26 saniye sürdü; 10.000'de altı ve sekiz dakika.
- Jira Cloud için yapıldı. Jira Server ve Data Center denenmedi.
- Panel tek kişi ve tek bilgisayar içindir. Giriş ekranı yoktur.
- Programın ihtiyaç duyduğu paketlerde, düzeltilmiş sürümü henüz çıkmamış, yayımlanmış sekiz açık var. Etkilenen kod burada kullanılmıyor; [liste](.github/pip-audit-ignore.toml) her pull request'te denetleniyor.

## Öteki kurulum yolları

### Windows'ta, indirilen kopyayla

```powershell
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
.\START.bat
```

`START.bat` ilk seferde her şeyi hazırlar, sonra paneli başlatıp tarayıcınızı açar. `STOP.bat` durdurur.

### Docker

```bash
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
cp .env.example .env
docker compose up --build
```

Panel http://localhost:8501 adresindedir. [Webhook servisini](#api) de çalıştırmak için:

```bash
docker compose --profile webhook up --build
```

Bu ikinci servis 8000 portunu bütün ağınıza açar; `/health` ve belge sayfaları (`/docs`, `/redoc`, `/openapi.json`) dışındaki her istek API anahtarı ister.

Ayarlar sayfasında kaydettikleriniz ve konteynerde oluşturulan `API_KEY`, konteyner yeniden oluşturulunca kaybolur. Kalıcı olmaları için onları `docker-compose.yml` dosyasının yanındaki `.env` dosyasına yazın.

### Kaynaktan

```bash
git clone https://github.com/mcan-k/defect-risk-analyzer.git
cd defect-risk-analyzer
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt -c .github/constraints/ci-linux-py311.txt
pip install -e . --no-deps
dra
```

`python` 3.11 olmalıdır. `dra` yerine `streamlit run src/defect_risk_analyzer/ui/app.py` da çalışır.

## Ayarlar

Sık kullanılanlar panelin Ayarlar sayfasındadır. Hepsi `.env` dosyasına da yazılabilir; dosya ayar klasöründe, indirilen bir kopyada ise kopyanın kendi içindedir.

| Değişken | Anlamı |
|---|---|
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | Jira siteniz, hesabınız, [API token'ınız](https://id.atlassian.com/manage-profile/security/api-tokens) ve proje anahtarı |
| `USE_MOCK_DATA` | `True`: Jira yerine örnek veri (varsayılan `False`) |
| `LLM_PROVIDER` | `groq` (varsayılan) ya da `openai` |
| `GROQ_API_KEY`, `OPENAI_API_KEY` | Seçtiğiniz sağlayıcının anahtarı |
| `LLM_MODEL` | Başka bir model (varsayılan: Groq'ta `openai/gpt-oss-120b`, OpenAI'da `gpt-4o-mini`) |
| `MAX_DAILY_REQUESTS` | Bir günde yapılabilecek yapay zekâ çağrısı (varsayılan `50`) |
| `GROQ_SLEEP` | Her yapay zekâ çağrısından önce beklenen saniye (varsayılan `2`). Groq'un ücretsiz katmanında toplu analiz için `13` yazın: sınır dakikada 8.000 token, bir analiz yaklaşık 1.700 token |
| `ANONYMIZE_DATA` | Yapay zekâ çağrısından önce maskeleme (varsayılan açık; yalnız `False`, `0`, `no` ya da `off` kapatır) |
| `DRA_LANGUAGE` | `tr` (varsayılan) ya da `en`; kenar çubuğundaki liste değiştirir |
| `STREAMLIT_PORT` | Panelin portu (varsayılan `8501`) |
| `API_KEY` | Webhook servisinin anahtarı; ilk açılışında oluşturulur |

Tam liste [`.env.example`](.env.example) dosyasındadır.

**Paneli ağınıza açmak.** Panel yalnız bu bilgisayardan bağlantı kabul eder, çünkü onu açabilen herkes Ayarlar sayfasındaki kayıtlı anahtarları okuyabilir. Yine de açmak için başlatmadan önce `STREAMLIT_SERVER_ADDRESS=0.0.0.0` ortam değişkenini ayarlayın; Docker'da `.env` dosyasına `STREAMLIT_BIND=0.0.0.0` yazın.

**Eski arama verisini temizlemek.** Arama dizini `data/chroma_db` klasöründedir; webhook servisinin kendi dizini `data/chroma_db_api` klasöründedir. İkisinde de asıl veri yoktur: program kapalıyken klasörü silebilirsiniz, sonraki açılışta yeniden kurulur. Geliştirme kopyasında [yalnız artıkları silen bir araç](CONTRIBUTING.md#arama-dizininin-temizliği) da var.

## Güvenlik ve gizlilik

- **Bilgisayarınızdan ne çıkar:** yapay zekâ analizinde bug'ın özeti, açıklamasının ilk 500 karakteri, en çok beş benzer bug'ın özeti ve modüllerinizin istatistikleri seçtiğiniz sağlayıcıya gider. Kendi Jira sitenize yapılan çağrılar ve [SECURITY.md](SECURITY.md#what-leaves-the-machine) içinde listelenen birkaç bağlantı dışında gerisi sizde kalır.
- **Önce maskelenenler:** e-posta adresleri, telefon numaraları, TC kimlik numaraları, IBAN'lar, kart numaraları, IP adresleri, web adresleri, parolalar ve API anahtarları.
- **Maskelenmeyenler:** kişi adları, kullanıcı adları, modül adları, sunucu adları ve dosya yolları. Maskeleme biçime bakar, her şeyi yakalayamaz; [tam liste](SECURITY.md#masking-before-an-external-call).
- **Anahtarlarınız** `.env` dosyasında düz metin olarak durur. Bunun yerine işletim sisteminin kimlik deposunda tutmak için `pipx inject defect-risk-analyzer keyring`, kaynaktan kurulan bir kopyada `pip install -e ".[desktop]" -c .github/constraints/ci-linux-py311.txt` komutunu çalıştırın. Hangisinin kullanıldığını Ayarlar sayfası söyler.
- **Bir güvenlik açığı mı buldunuz?** Lütfen issue açmayın, [özel olarak bildirin](SECURITY.md#reporting-a-vulnerability).

## API

Panelin bir sunucuya ihtiyacı yoktur. İsteğe bağlı bir servis Jira webhook'unu alır ve başka programlara cevap verir. Kaynaktan kurulan bir kopyada:

```bash
pip install -e ".[webhook]" -c .github/constraints/ci-linux-py311.txt
uvicorn defect_risk_analyzer.api:app --host 127.0.0.1 --port 8000
```

Jira servise başka bir makineden ulaşıyorsa `--host 0.0.0.0` kullanın. `API_KEY` ilk açılışta oluşturulur; `/health` dışında tablodaki her uç onu `X-API-Key` başlığında ister:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"bug_key": "AP-101"}'
```

| Yöntem ve yol | Ne yapar |
|---|---|
| `GET /health` | Servis çalışıyor mu |
| `POST /analyze` | Bir bug'ı ya da bir soruyu analiz eder |
| `POST /analyze/bulk` | Birden çok bug'ı analiz eder; sağlayıcının sınırına gelince durur |
| `POST /webhook/jira` | Jira olaylarını alır ve bug'ı analiz eder |
| `GET /risks` | Yeni analiz yapmadan bütün modüllerin riski |
| `GET /blind-spots` | Kör noktalar |
| `GET /patterns` | Benzer bug grupları |
| `GET /patterns/{bug_key}/duplicates` | Bir bug'a benzeyenler |
| `GET /bugs` | Yüklü bug'lar |
| `GET /results`, `GET /results/webhook` | Kayıtlı analizler ve webhook'un başlattıkları |
| `GET /rate-limit` | Bugün yapılan yapay zekâ çağrıları |
| `POST /refresh` | Bug'ları Jira'dan yeniden yükler |
| `POST /reload-config` | `.env` dosyasını yeniden başlatmadan okur |

Jira'nın bug'ları göndermesi için, "Send web request" eylemi `/webhook/jira` adresine `X-API-Key` başlığıyla "Work item data (Jira format)" gönderen bir Automation akışı kurun; adımlar panelin Analiz sayfasındadır. Bu yol canlı Jira'da denenmedi.

Servis çalışırken http://localhost:8000/docs her alanı açıklar; o sayfa, `/redoc` ve `/openapi.json` anahtar istemeden açılır.

## CI'da kullanım

[`pr-risk-analysis.yml`](.github/workflows/pr-risk-analysis.yml), bu deponun her pull request'ine dokunduğu modülleri ve risklerini yorum olarak yazar. Hazır bir action değil, çalışan bir örnektir: programı bu depodan kurar ve örnek veriyi kullanır. Jira'ya hiç bağlanmaz. Kendi projeniz için ona paneldeki senkronun yazdığı `data/bugs.json` dosyasını verin ve `USE_MOCK_DATA` değerini `False` yapın.

Hangi klasörün hangi modüle ait olduğu, deponun kökündeki `module-map.json` dosyasında yazar:

```json
{
  "_comment": "Free text. Ignored by the tool.",
  "modules": {
    "src/auth/**": "Authentication",
    "src/payments/**": "Payment",
    "web/**/*_view.tsx": "Frontend"
  },
  "exclude": ["docs/**", "tests/**", "**/*.md"]
}
```

- `exclude` önce uygulanır ve kesindir. Kalan her dosya bütün desenlerle karşılaştırılır; iki desene uyan dosya iki modüle de sayılır.
- `*` tek bir klasör adının içinde, `?` tek karakter, `**` istenen sayıda klasör eşler. Desenler deponun kökünden başlar, her sistemde `/` kullanır ve büyük-küçük harfe duyarlıdır. `[abc]`, `{a,b}` ve `!` desteklenmez, reddedilir.
- Modül adı, bug verinizdeki bileşen adıyla aynı olmalıdır. Değilse rapor `Matched, no historical data` yazar; modülü olmayan dosyalar `NOT ASSESSED` olur. İkisi de düşük risk diye gösterilmez.
- Okunabilir bir `module-map.json` yoksa hiçbir şey skorlanmaz. Bu depodaki dosya bu depoyu anlatır: kendinizinkiyle değiştirin. pipx kurulumunda `DRA_BASE_DIR` değişkenine projenizin kökünü yazın.

Pull request açmadan önce eşlemenizin neleri kapsadığını bir geliştirme kopyasında görmek için:

```bash
python tests/tools/module_map_report.py
```

## Geliştirme

[Kaynaktan kurduktan](#kaynaktan) sonra:

```bash
pip install -r requirements-dev.txt -c .github/constraints/ci-linux-py311.txt
pip install -e . --no-deps
ruff check .
pytest
```

Testler ağ, anahtar ya da Jira istemez ve çalışma kopyasına bir şey yazmaz. Proje yapısı ve kurallar [CONTRIBUTING.md](CONTRIBUTING.md), kararlar [docs/DECISIONS.md](docs/DECISIONS.md), bilinen sorunlar [docs/KNOWN-DEBT.md](docs/KNOWN-DEBT.md), plan [docs/ROADMAP-v2.md](docs/ROADMAP-v2.md) dosyasında. Bir hata mı buldunuz ya da bir öneriniz mi var? [Issue açın](https://github.com/mcan-k/defect-risk-analyzer/issues/new/choose).

## Lisans

[MIT](LICENSE)
