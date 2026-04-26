# Bulk Image Generator

Local-first Windows desktop app for bulk Google Nano Banana / Gemini image generation.

## Features

- Desktop app window powered by `pywebview`.
- Local Gemini API key storage through the system credential store.
- Manual prompts, one prompt per line.
- TXT import into the editable prompt box.
- CSV import with one selected prompt column and preview.
- PNG-only output into `Pictures\Bulk Image Generator`.
- Fixed model: `gemini-2.5-flash-image`.
- Two concurrent image requests, retries, cancellation, large-batch warning, and recent batch folders.

## Development

Use Python 3.12 on Windows. The project includes `.python-version` for pyenv-win.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
python -m bulk_image_generator
```

Run tests:

```powershell
python -m unittest discover -s tests
```

Build a Windows app:

```powershell
.\build_windows.ps1
```
