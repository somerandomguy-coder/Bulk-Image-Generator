# Bulk Image Generator

Local-first Windows desktop app for bulk Google Nano Banana / Gemini image generation.

## Features
# Bulk Image Generator

## One-line summary

Local-first Windows desktop app for generating many Gemini image outputs from manual prompts, TXT files, or CSV prompt columns, with secure local API-key handling and batch progress tracking.

## Demo

This project is a desktop application rather than a hosted web app.

### Local desktop demo flow

1. Start the app.
2. Save or test a Gemini API key.
3. Enter prompts manually, one prompt per line, or import a `.txt` / `.csv` file.
4. Choose the number of images per prompt.
5. Review the total image count and estimated output cost.
6. Start the batch.
7. Monitor progress, failures, cancellations, and completed outputs.
8. Open the generated batch folder from the app.

Run from source:

```powershell
python -m bulk_image_generator
```

Build a Windows executable:

```powershell
.\build_windows.ps1
```

The current repository does not document a downloadable release binary yet.

## Screenshots

No screenshots are currently committed to the repository.

Recommended screenshots to add:

- New Batch tab with manual prompts
- CSV import preview with selected prompt column
- API key settings panel
- Running batch progress view
- Recent Batches tab
- Windows output folder containing generated PNG files

Suggested paths:

```markdown
![New Batch](docs/screenshots/new-batch.png)
![CSV Import](docs/screenshots/csv-import.png)
![Batch Progress](docs/screenshots/batch-progress.png)
![Recent Batches](docs/screenshots/recent-batches.png)
```

## Problem

Generating many AI images from a list of prompts is repetitive when done manually through a browser UI. The workflow becomes especially inefficient when prompts come from a CSV file, when each prompt needs multiple outputs, or when the user wants a local folder structure that keeps generated images organized by batch.

For practical use, the tool also needs to handle API-key storage, rate limits, temporary failures, cancellation, cost awareness, and file naming without requiring the user to write scripts.

## Solution

Bulk Image Generator wraps the Gemini image-generation API in a local Windows desktop application.

The app provides a browser-like UI through `pywebview` and connects it to a Python backend bridge. Users can enter prompts manually, import `.txt` files, or import `.csv` files and choose which column contains prompts. The backend then creates a batch request, sends bounded concurrent generation jobs to Gemini, retries transient failures, saves successful images as PNG files, records failed prompts, and tracks recent batch folders.

Key workflow features:

- manual prompt entry, one prompt per line
- TXT import into the editable prompt box
- CSV import with prompt-column selection and preview
- configurable images per prompt, clamped between 1 and 10
- estimated image-output cost before generation
- large-batch warning threshold
- secure local API-key storage through the system credential store when available
- batch progress tracking with saved, failed, and cancelled counts
- cancellation support that keeps already generated images
- recent batch history
- Windows folder opening for outputs and logs
- PyInstaller packaging script for a Windows desktop build

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12-oriented project setup |
| Desktop shell | pywebview |
| Frontend | HTML, CSS, vanilla JavaScript |
| AI API | Google Gemini image-generation API |
| Model configured in app | `gemini-2.5-flash-image` |
| Credential storage | `keyring` / system credential store |
| Batch execution | `threading`, `ThreadPoolExecutor` |
| File handling | `pathlib`, Windows-safe filename sanitization |
| Persistence | local JSON settings file |
| Testing | Python `unittest` |
| Packaging | PyInstaller, PowerShell build script |

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[pywebview desktop UI]
    UI --> JS[HTML/CSS/JavaScript app]
    JS --> Bridge[Python AppBridge]

    Bridge --> Prompts[Prompt parsing: manual, TXT, CSV]
    Bridge --> Keys[ApiKeyStore / keyring]
    Bridge --> Settings[SettingsStore / local JSON]
    Bridge --> Cost[Cost estimator]
    Bridge --> Runner[BatchRunner]

    Runner --> Pool[ThreadPoolExecutor\nmax 2 concurrent jobs]
    Pool --> Gemini[GeminiClient\ngemini-2.5-flash-image]
    Gemini --> Files[PNG outputs]
    Runner --> Failed[failed-prompts.txt]
    Runner --> Recent[Recent batch history]
```

Runtime structure:

```text
src/bulk_image_generator/
  main.py          # pywebview window creation and app startup
  bridge.py        # JS-to-Python API bridge used by the desktop UI
  gemini.py        # Gemini REST client, preflight check, image extraction, API errors
  batch.py         # batch runner, concurrency, retries, cancellation, output writing
  prompts.py       # manual/TXT/CSV prompt parsing helpers
  credentials.py   # API-key storage through keyring or session fallback
  settings.py      # local JSON settings and recent batch history
  filenames.py     # Windows-safe batch and output filename generation
  paths.py         # app data, logs, output, and packaged resource paths
  cost.py          # image-output cost estimate used by the UI
  ui/
    index.html
    app.js
    styles.css

tests/
  test_core.py

build_windows.ps1  # PyInstaller build script
launcher.py        # PyInstaller launcher entry point
```

Important runtime paths:

```text
Outputs: ~/Pictures/Bulk Image Generator/<Batch Name>/
Logs:    %LOCALAPPDATA%/Bulk Image Generator/logs/
Settings:%LOCALAPPDATA%/Bulk Image Generator/settings.json
```

If `%LOCALAPPDATA%` is not available, app data falls back to:

```text
~/.bulk-image-generator/
```

## How to run locally

### Requirements

- Windows is the primary target environment.
- Python 3.12 is recommended by the repository setup.
- A Gemini API key is required for real image generation.

The app is structured as a Python package and can be run with `python -m bulk_image_generator`.

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
pip install -e .
```

### 3. Run the app

```powershell
python -m bulk_image_generator
```

Alternative console command after editable install:

```powershell
bulk-image-generator
```

### 4. Configure the API key

Inside the app:

1. Open **Settings**.
2. Paste a Gemini API key.
3. Click **Test & Save**.
4. Confirm the key status changes to saved locally or available for the current session.

The app tests the key before saving it. If the system credential store is available, the key is stored there. If secure storage is unavailable, the key can still be used for the current session.

### 5. Generate a batch

Manual prompt mode:

```text
a product photo of a red running shoe on a white background
a cinematic portrait of a robot chef in a neon kitchen
a watercolor illustration of a small cabin beside a lake
```

CSV prompt mode:

```csv
id,prompt
1,a product photo of a red running shoe on a white background
2,a cinematic portrait of a robot chef in a neon kitchen
3,a watercolor illustration of a small cabin beside a lake
```

After generation, outputs are saved as PNG files under:

```text
Pictures\Bulk Image Generator\<Batch Name>\
```

If prompts fail after retries, the app writes:

```text
failed-prompts.txt
```

inside the batch folder.

### 6. Build a Windows executable

```powershell
.\build_windows.ps1
```

The build script uses PyInstaller, packages the UI files, and names the Windows app:

```text
Bulk Image Generator
```

## Tests

Run the test suite:

```powershell
python -m unittest discover -s tests
```

Current test coverage includes:

- prompt-line parsing
- CSV header detection
- CSV prompt extraction by selected column
- prompt-derived filename generation
- duplicate filename-base handling
- Windows-invalid-character sanitization for batch names
- output-cost estimation
- settings defaults and persistence behavior
- batch retry behavior
- successful image writing
- failed-prompt reporting through `failed-prompts.txt`

## Key technical decisions

- **Local-first desktop app:** generation runs from the user's machine and saves outputs directly to local folders.
- **pywebview UI shell:** gives the app a desktop feel while keeping the interface simple HTML/CSS/JavaScript.
- **Python bridge boundary:** the JavaScript frontend only handles UI state; file system access, credentials, API calls, and batch execution stay in Python.
- **System credential store:** API keys are stored through `keyring` when possible instead of being written directly into project files.
- **Session fallback for keys:** if secure key storage is unavailable, a valid key can still be used for the current session.
- **Fixed model configuration:** the app targets `gemini-2.5-flash-image` to keep the UI and output behavior predictable.
- **Bounded concurrency:** batches run with a maximum of two concurrent image requests to avoid overwhelming the API or the local machine.
- **Retry policy:** retryable Gemini/API/network failures are retried up to three attempts per image.
- **Cancellation semantics:** cancelling a batch stops new jobs and keeps any images already generated.
- **Prompt-based filenames:** output files are named from the first meaningful prompt words, with duplicate handling and Windows-safe sanitization.
- **Recent batch persistence:** the app records recent batch folders so users can reopen outputs without manually navigating the filesystem.
- **Large-batch warning:** the app warns users when total images exceed a configurable threshold, reducing accidental API spending.
- **PyInstaller packaging:** the project includes a Windows build path rather than remaining source-only.

## Results / metrics

Current implementation status:

| Category | Status |
|---|---|
| Local desktop UI | Implemented |
| Manual prompt entry | Implemented |
| TXT import | Implemented |
| CSV import with prompt-column selection | Implemented |
| Gemini API-key test/save flow | Implemented |
| Secure key storage via system credential store | Implemented when `keyring` backend is available |
| Image-output cost estimate | Implemented using the app's configured per-image estimate |
| Concurrent batch execution | Implemented with max concurrency of 2 |
| Retry behavior | Implemented with max 3 attempts per image |
| Cancellation | Implemented |
| Failed-prompt report | Implemented |
| Recent batch folders | Implemented |
| Windows executable build script | Implemented |
| Automated tests | Implemented with `unittest` |
| Published release binary | Not documented yet |
| Screenshots | Not committed yet |
| CI pipeline | Not documented yet |
| Performance benchmark | Not documented yet |

Code-level constants currently used by the app:

| Constant | Value |
|---|---:|
| Max concurrent image requests | 2 |
| Max generation attempts per image | 3 |
| Default large-batch warning threshold | 20 images |
| Max recent batches stored | 50 |
| Images per prompt | 1 to 10 |
| App cost-estimate value | `$0.039` per image |

Pricing note: the cost estimate is an application-side estimate. Current Google pricing should be checked before relying on it for budgeting.

## Limitations

- The app is primarily designed for Windows; cross-platform behavior is not the main target.
- A Gemini API key is required.
- The model is fixed to `gemini-2.5-flash-image`; there is no in-app model selector yet.
- Outputs are PNG-only.
- The app currently generates from text prompts only; it does not support image-to-image or reference-image workflows.
- There is no published installer or release binary documented in the repository yet.
- There are no committed screenshots yet.
- There is no CI pipeline documented yet.
- The cost estimate may become outdated if Google changes pricing.
- Batches are executed locally; very large batches still depend on API quota, network reliability, and local disk permissions.
- There is no advanced prompt templating system yet.

## Roadmap

- Add screenshots and a short GIF demo.
- Publish a Windows release binary or installer.
- Add CI to run the `unittest` suite automatically.
- Add configurable model selection if multiple Gemini image models are supported.
- Add support for prompt templates and variable substitution from CSV columns.
- Add output naming options such as timestamp, row ID, or CSV field values.
- Add resumable batches for interrupted generation jobs.
- Add exportable batch reports in CSV or JSON.
- Add better quota/rate-limit visibility.
- Add image preview thumbnails inside the app.
- Add support for selecting a custom output folder.
- Add optional image-to-image/reference-image workflows if supported by the API.
- Add per-batch metadata files that record prompt, model, timestamp, and output path.

## My role

I designed and implemented a local Windows desktop workflow for bulk Gemini image generation: the pywebview UI, JavaScript-to-Python bridge, secure API-key flow, TXT/CSV prompt ingestion, batch runner, retry/cancel logic, PNG output management, recent-batch tracking, cost estimation, Windows packaging script, and unit tests for the core parsing, filename, settings, cost, and batch-execution logic.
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
