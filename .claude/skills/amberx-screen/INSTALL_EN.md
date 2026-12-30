# Installing AmberX on a new machine

**Vietnamese version:** [INSTALL.md](INSTALL.md)

Works with any Claude account. Nothing in the repo is tied to one person or one machine.

## 1. Requirements

- **Claude Code**: the Code tab of Claude Desktop, or the CLI. The Chat tab on claude.ai does not read skills from the repo.
- **Git** and **Python 3.10 or newer**.

## 2. Get the code

```
git clone https://github.com/codypham01/AmberX_v2.0.git
cd AmberX_v2.0
```

If the repo is private, its owner must add your GitHub account as a collaborator.

## 3. Install the libraries

```
pip install -r .claude/skills/amberx-screen/requirements.txt
```

Only `pypdf` is required. Each of the others, if missing, only turns one feature off: `openpyxl` (Excel), `reportlab` + `pillow` (PDF), `pypdfium2` (OCR).

## 4. OCR for scanned CVs (optional)

Install the Tesseract program with its Vietnamese language data:

| OS | Command |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR`, and tick **Vietnamese** during setup |
| macOS | `brew install tesseract tesseract-lang` |
| Ubuntu / Debian | `sudo apt install tesseract-ocr tesseract-ocr-vie` |

If Tesseract is not on PATH, put its path in `ocr.tesseract_cmd` in `amberx.local.json`.

## 5. Set up and check

```
python -I .claude/skills/amberx-screen/scripts/amberx.py setup
```

This writes `amberx.local.json` (git-ignored, never pushed) and runs `doctor`. **MISSING** lines must be fixed; **OPTIONAL** lines only turn one feature off. You can also fill in `amberx.local.json`:

| Field | Used for |
|---|---|
| `company_display_name` | Job posts, emails and the offer letter |
| `email_signature` | Signature on emails and the offer letter |
| `timezone` | Times in invitations and calendar files (default `Asia/Ho_Chi_Minh`) |
| `decided_by_label` | Written into decisions and Gate 1 (default `recruiter`; no real name needed) |
| `integrations` | `auto` / `file` / `off` per function: `job_posting`, `email`, `calendar`, `cv_source` |
| `runs_dir` | Keep run data in a folder other than `runs/` |
| `report_language` | `vi` or `en` for exported reports |

## 6. Connectors

Connectors belong to the Claude account, not to the repo. Each person connects their own (for example LinkedIn Hiring) in the Connectors settings. The skill finds a connector by function; when none is connected it writes a file for you to send or post yourself.

## 7. Use

Open the repo folder in Claude Code and say "screen these CVs for …" or "chấm điểm CV". The whole flow is in [SKILL.md](SKILL.md).

### Call AmberX from any folder (optional)

Link the skill into the user-level skills folder. It is a link, not a copy: edits in the repo take effect at once, and data stays in the repo's `runs/`. Run from the repo root:

Windows (PowerShell, no admin rights needed):

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null; New-Item -ItemType Junction -Path "$HOME\.claude\skills\amberx-screen" -Target "$PWD\.claude\skills\amberx-screen"
```

macOS / Linux:

```
mkdir -p ~/.claude/skills && ln -s "$PWD/.claude/skills/amberx-screen" ~/.claude/skills/amberx-screen
```

Open a new Claude Code session and type `/amberx-screen`. If you move or rename the repo folder, create the link again.

## 8. Data

- `runs/` holds CVs and real names; it is git-ignored. Do not copy it between machines.
- Running a company's real CVs needs that company's permission.
