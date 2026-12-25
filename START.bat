@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"
echo.
echo   ========================================================
echo   Defect Risk Analyzer
echo   ========================================================
echo.

REM --- Python 3.11 aramasi (yalniz ilk kurulumda) ---
REM Yalniz 3.11: chromadb 0.6.3'un bir parcasinin hazir Windows paketi 3.12 ve
REM sonrasi icin yok, kurulum orada yarida kaliyor. Once Windows'un Python
REM baslaticisi sorulur, cunku PATH'teki "python" baska bir surum olabilir.
REM Var olan .venv'e bakilmaz. Dosyada bu bolum icin etiket (goto) yok: cmd, LF
REM satir sonlu bir dosyada etiketi kacirabiliyor. .gitattributes dosyayi CRLF
REM veriyor, ama baska yoldan gelen bir kopya yine LF olabilir.
set "PY311="
if not exist ".venv\Scripts\activate.bat" (
    py -3.11 --version >nul 2>&1 && set "PY311=py -3.11"
)
if not exist ".venv\Scripts\activate.bat" if not defined PY311 (
    python -c "import sys; sys.exit(sys.version_info[:2] != (3, 11))" >nul 2>&1 && set "PY311=python"
)
if not exist ".venv\Scripts\activate.bat" if not defined PY311 (
    echo   [HATA] Python 3.11 bulunamadi. Hicbir sey kurulmadi.
    echo.
    echo   Bu program su an yalniz Python 3.11 ile calisiyor; 3.12 ve daha yeni
    echo   surumler desteklenmiyor. Baska bir Python yuklu olsa da 3.11'i onun
    echo   yanina kurabilirsiniz.
    echo.
    echo   Indirmek icin:  https://www.python.org/downloads/release/python-3119/
    echo   Sayfanin altindaki "Windows installer (64-bit)" dosyasini kurun,
    echo   sonra START.bat'i yeniden calistirin.
    echo.
    pause
    exit /b 1
)

REM --- Ilk calistirma: sanal ortam + bagimliliklar ---
if not exist ".venv\Scripts\activate.bat" (
    echo   Ilk calistirma tespit edildi - kurulum basliyor...
    echo   Bu islem sadece bir kez yapilir, birkac dakika surebilir.
    echo.

    echo   [1/4] Sanal ortam olusturuluyor...
    %PY311% -m venv .venv
    if errorlevel 1 (
        echo   [HATA] Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )

    call .venv\Scripts\activate.bat

    echo   [2/4] Bagimliliklar yukleniyor...
    pip install --upgrade pip >nul 2>&1
    pip install -r requirements.txt -c .github\constraints\ci-linux-py311.txt
    if errorlevel 1 (
        echo   [HATA] Bagimliliklar yuklenemedi.
        pause
        exit /b 1
    )

    echo   [3/4] Klasorler hazirlaniyor...
    if not exist "data" mkdir data

    echo   [4/4] Ayarlar hazirlaniyor...
    if not exist ".env" (
        if exist ".env.example" (
            copy .env.example .env >nul
        ) else (
            echo USE_MOCK_DATA=False> .env
        )
    )

    REM .env kopyalandiktan sonra bir daha duzenlenmiyor: buradaki append
    REM her taze kurulumda mukerrer bir USE_MOCK_DATA satiri uretiyordu ve
    REM ilk kurulum sihirbazini da atlatiyordu. Bir gun .env'e karsi kontrol
    REM gerekirse kalip: findstr /I /B /C:"KEY=" .env  (deger degil anahtar).

    echo.
    echo   ========================================================
    echo   Kurulum tamamlandi!
    echo   ========================================================
    echo.
) else (
    call .venv\Scripts\activate.bat
)

REM --- Paketi editable modda kur (kosulsuz, her acilista) ---
REM Kosullu calistirmak yanlisti: "import edilebiliyor mu" sorusu
REM "metadata guncel mi" sorusuna cevap vermiyor. Editable kurulumda paket
REM bir kez kurulunca hep import edilebilir, ama pyproject.toml degisince
REM (yeni entry point, yeni extra, yeni paket bulma kurali) yenilenmez.
REM --no-deps oldugu icin idempotent ve hizli.
echo   Paket kuruluyor...
pip install -e . --no-deps >nul 2>&1
if errorlevel 1 (
    echo   [HATA] Paket kurulamadi.
    echo   Ayrinti icin: pip install -e . --no-deps
    echo   .venv baska bir Python surumuyle kurulmussa klasoru silip
    echo   START.bat'i yeniden calistirin; 3.11 ile yeniden kurulur.
    pause
    exit /b 1
)

REM --- Onceki islemi temizle ---
REM Yalnizca dashboard portu: API sunucusu artik opsiyonel ve bu script
REM tarafindan baslatilmiyor.
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8501" ^| findstr "LISTENING" 2^>nul') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM --- Dashboard baslat ---
echo   Dashboard baslatiliyor...
start /B "" cmd /c "call .venv\Scripts\activate.bat && python -m streamlit run src\defect_risk_analyzer\ui\app.py --server.port 8501 --server.headless true 2>&1 > data\dashboard.log"

timeout /t 3 /nobreak >nul

REM --- Tarayici ac ---
start http://localhost:8501

echo.
echo   ========================================================
echo   Uygulama hazir!
echo.
echo   Dashboard:  http://localhost:8501
echo.
echo   Jira webhook kullanacaksaniz opsiyonel API sunucusunu
echo   ayrica kurup baslatin:
echo     .venv\Scripts\activate
echo     pip install -r requirements-webhook.txt -c .github\constraints\ci-linux-py311.txt
echo     python -m uvicorn defect_risk_analyzer.api:app --port 8000
echo.
echo   Bu pencereyi kapatmak uygulamayi durdurur.
echo   ========================================================
echo.

:wait
timeout /t 60 /nobreak >nul
goto wait
