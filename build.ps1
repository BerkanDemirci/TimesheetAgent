$ErrorActionPreference = "Stop"

$DistPath = "C:\TimesheetApp"
$AppDir   = Join-Path $DistPath "TimesheetAgent"
$WorkPath = Join-Path $env:TEMP "TimesheetBuild"

# .venv aktif olmasa bile doğrudan sanal ortamdaki pyinstaller'ı bul
$PyInstaller = ".\.venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $PyInstaller)) {
    $PyInstaller = "pyinstaller"
}

Write-Host "1/3 Açık TimesheetAgent süreci kapatılıyor..." -ForegroundColor Cyan
Stop-Process -Name "TimesheetAgent" -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400

Write-Host "2/3 PyInstaller derlemesi başlıyor ($AppDir)..." -ForegroundColor Cyan
& $PyInstaller `
    --onedir `
    --noconsole `
    --noconfirm `
    --clean `
    --distpath $DistPath `
    --workpath $WorkPath `
    --icon "app_icon.ico" `
    --add-data "app_icon.ico;." `
    --hidden-import=win11toast `
    --collect-all pythonnet `
    --collect-all clr_loader `
    --collect-all webview `
    --collect-all holidays `
    --name "TimesheetAgent" `
    timesheet_gui.pyw


if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller derlemesi başarısız oldu."
    exit 1
}

Write-Host "3/3 .env dosyası kopyalanıyor..." -ForegroundColor Cyan
if (Test-Path ".\.env") {
    Copy-Item ".\.env" "$AppDir\" -Force
} else {
    Write-Warning "Proje klasöründe .env bulunamadı, kopyalama atlandı."
}

# Proje klasöründe oluşan geçici .spec dosyasını temizle
Remove-Item ".\TimesheetAgent.spec" -Force -ErrorAction SilentlyContinue

Write-Host "`nDerleme tamamlandı: $AppDir\TimesheetAgent.exe" -ForegroundColor Green
