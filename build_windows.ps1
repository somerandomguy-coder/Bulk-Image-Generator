$ErrorActionPreference = "Stop"

$PyInstaller = ".\.venv\Scripts\pyinstaller.exe"
if (!(Test-Path $PyInstaller)) {
  $PyInstaller = "pyinstaller"
}

$PythonBase = (& .\.venv\Scripts\python.exe -c "import sys; print(sys.base_prefix)")
$Python3Dll = Join-Path $PythonBase "python3.dll"
$ExtraBinaryArgs = @()
if (Test-Path $Python3Dll) {
  $ExtraBinaryArgs += "--add-binary"
  $ExtraBinaryArgs += "$Python3Dll;."
}

& $PyInstaller `
  --noconfirm `
  --clean `
  --windowed `
  --name "Bulk Image Generator" `
  --add-data "src\bulk_image_generator\ui;ui" `
  @ExtraBinaryArgs `
  launcher.py
