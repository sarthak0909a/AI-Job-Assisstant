# Personal AI Job Assistant

Find relevant jobs, tailor your resume to a job description, download an application
packet, and track your applications — from a **browser dashboard or the command line**.

**Free by default.** Public job feeds and company boards need no API key. Resume
tailoring starts in offline template mode. For generative AI without a paid API,
connect an installed local Ollama model. OpenAI is a separate, optional paid backend.

## See it running

Run the dashboard locally and open **http://localhost:8501**:

```bash
git clone https://github.com/Vaibhavi-2k3/Personal-Job-Assisstant.git
cd Personal-Job-Assisstant
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install dependencies and launch:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Python **3.10+** is required. Keep the terminal open while using the dashboard;
press **Ctrl+C** to stop it. GitHub hosts the source code, not this Python server.
There is currently **no public hosted app URL**. `localhost:8501` works on the
computer running the command.

### Dashboard walkthrough

1. **My profile:** upload a text-based PDF/DOCX resume and optionally your LinkedIn
   data-export ZIP. Review and save the extracted fields. **Try a sample profile**
   loads synthetic data so you can explore without uploading your resume.
2. **Preferences sidebar:** choose roles, experience, location, sources, and engine.
3. **Find & prepare:** search live jobs or paste a description from a job you found.
   Prepare a selected job and download its PDF/DOCX resume, cover letter, and JSON packet.
4. **Submit on the employer's website:** use the job link and upload your files.
5. **Application tracker:** mark submitted applications as `applied`, update their
   status, and download a CSV containing the job links and dates.

This is a **single-user local application**. Profile, files, and SQLite tracker
persist on your PC. Browser preference changes apply to the current session;
edit `config.yaml` for persistent preferences shared with the CLI.

## Features and current scope

| Feature | What it does |
| --- | --- |
| Job discovery | Public JSON/RSS feeds plus Greenhouse, Lever, and Ashby company boards |
| Preferences | Role, experience band, location, remote preference, and keyword filters |
| JD matching | Extracts skill keywords and reports matches and gaps against your resume |
| Resume tailoring | Free fact-based templates, optional local Ollama, or opt-in OpenAI |
| Downloads | Tailored PDF, DOCX, TXT, cover letter, and common form answers |
| LinkedIn integration | Official profile-export import and job-search deep links |
| Tracking | SQLite statuses, submission dates, job URLs, prepared files, notes, and CSV export |
| Notifications | Console/Markdown digest; optional SMTP email through the CLI |

**Applications are prepared, not automatically submitted.** The app does not log
into LinkedIn, scrape it, or submit LinkedIn applications. Click Submit on the
employer's site yourself, then mark the job as applied. A `prepared` record does
not mean the employer has received anything.

## Configuration

The app works with defaults without a config file. For persistent preferences,
copy `config.example.yaml` to `config.yaml` and edit it:

```powershell
# Windows
Copy-Item config.example.yaml config.yaml
```

```bash
# macOS / Linux
cp config.example.yaml config.yaml
```

```yaml
preferences:
  roles: [data analyst, data scientist, machine learning engineer]
  seniority: [any]
  locations: [India, Remote]
  remote_ok: true
  exclude_keywords: [unpaid, commission only]
  max_per_run: 10
  sources: [remotive, remoteok, arbeitnow, jobicy, himalayas, workingnomads, weworkremotely]
  greenhouse_boards: [groww, druva, five9, twilio]
  lever_boards: [meesho, paytm, cred]
  ashby_boards: [atlan]

llm:
  provider: template
```

- **Entry-level:** use `seniority: [fresher, junior]`.
- **Experienced:** use `seniority: [mid, senior]`.
- Other levels: `intern`, `lead`, `any`. Adjacent bands and unknown levels can be
  included by the heuristic filter; review the actual requirements in the JD.
- Indian cities such as Bengaluru, Pune, Noida, and Hyderabad match `India`.
  Explicit foreign-region restrictions such as `Japan - Remote` are filtered out.
- Company board names are public board identifiers. Availability and job counts
  change; a source failure is reported and the remaining sources continue.
- Empty board lists disable that provider. An empty `sources` list disables the
  general feeds but does not disable configured company boards.

All default job sources are keyless. Optional Adzuna support is available with
your own credentials; it is not required for the default workflow.

### Free local generative AI with Ollama

Install [Ollama](https://ollama.com/), start it, and download a model once:

```bash
ollama pull qwen2.5:7b
```

Then choose **Local AI — Ollama** in the dashboard, or set:

```yaml
llm:
  provider: ollama
  ollama_model: qwen2.5:7b
  ollama_url: http://localhost:11434
```

This uses your computer's resources, not a billed model API. Model downloads need
disk space and inference performance depends on your hardware. Ollama/model
installation is separate; the app does not download a model automatically.
If generation fails, tailoring falls back to templates.

### Optional OpenAI

OpenAI API usage is **not free by default**. It is disabled unless explicitly
selected. Copy `.env.example` to `.env`, add your key locally, and set
`LLM_PROVIDER=openai`, or choose OpenAI in the dashboard:

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=gpt-4o-mini
```

When enabled, resume and job-description text are sent to the configured OpenAI
endpoint. Template mode makes no model calls. Ollama sends model requests to the
configured local endpoint. Never commit `.env` or resume files.

## Command-line workflow

Run commands from the repository root. Global flags such as `--config` and
`--no-llm` belong before the subcommand.

```bash
# Import your resume
python -m job_assistant profile import --resume "path/to/resume.pdf"

# Optionally include an unzipped LinkedIn export
python -m job_assistant profile import --resume "path/to/resume.docx" --linkedin-export "path/to/export"

# Search, filter and save jobs
python -m job_assistant jobs search --limit 25

# Print LinkedIn / Indeed / Naukri / Wellfound search links
python -m job_assistant links

# Save a job found manually (paste its description into jd.txt)
python -m job_assistant jobs add --title "Data Analyst" --company "Acme" --url "https://example.com/job" --location India --description-file jd.txt

# Prepare application files without any LLM/API
python -m job_assistant --no-llm apply prepare --jobs data/jobs/latest.json --limit 5

# Full search -> tailor -> prepare -> digest pipeline
python -m job_assistant run --limit 5

# Open an application page and record submission separately
python -m job_assistant apply open --id JOB_ID
python -m job_assistant track set --id JOB_ID --status applied
python -m job_assistant track list
python -m job_assistant track export --out data/applications.csv
```

Statuses: `prepared`, `applied`, `interview`, `rejected`, `offer`, `withdrawn`.
Applications already tracked are skipped unless you use `--force`. Re-preparing
preserves the user's recorded application status.

### LinkedIn export

In LinkedIn, open **Settings & Privacy → Data privacy → Get a copy of your data**.
Request and download the export. The dashboard accepts the ZIP; the CLI accepts
the unzipped directory. Supported CSVs include Profile, Positions, Skills,
Education, Email Addresses, and Phone Numbers. A LinkedIn URL alone does not
connect or authenticate your account.

### Outputs and email

Generated files and personal data live under the gitignored `data/` directory:

```text
data/profile.json
data/jobs/latest.json
data/job_assistant.db
data/digest.md
data/applications/<company>__<role>__<id>.pdf
data/applications/<company>__<role>__<id>.docx
data/applications/<company>__<role>__<id>.txt
data/applications/<company>__<role>__<id>.cover.md
data/applications/<company>__<role>__<id>.packet.json
```

For CLI email digests, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`,
and `DIGEST_EMAIL_TO` in `.env`. SMTP depends on your email provider's account
settings. The dashboard displays results and download links directly.

## Project layout

```text
app.py                    Streamlit dashboard
job_assistant/
  cli.py                  CLI commands
  config.py               YAML and environment settings
  llm.py                  Template / Ollama / OpenAI selection
  profile.py              LinkedIn export and resume enrichment
  web.py                  Upload parsing and dashboard helpers
  jobs/                   Job sources, filtering and ranking
  resume/                 Parsing, keyword matching, tailoring and rendering
  apply/                  Application packet preparation
  storage.py              SQLite tracking
  notify.py               Digests and optional email
examples/resume.txt        Synthetic sample profile
tests/                    Offline unit and integration tests
```

The original RedRob ranking submission remains in [`files (2).zip`](files%20%282%29.zip)
for reference. The current job assistant runs directly from source; no archive
extraction is needed.

## Verification

```bash
python -m pytest
```

Tests cover source parsing, filters, keyword matching, uploads, backend selection,
resume generation, tracking, CLI workflows, and the browser dashboard. They do
not require a job API, OpenAI key, or running Ollama model.

## Known limitations

- Job data and API availability change. Search results are not exhaustive and
  location/experience matching is heuristic.
- Image-only/scanned PDFs need OCR before import; this app expects extractable text.
- Template mode is deterministic keyword-based tailoring, not generative AI.
  Local-model quality and resource needs depend on the chosen model.
- Review generated facts and formatting before submitting a resume. Missing
  keywords are reported separately rather than claimed as experience.
- SQLite/file storage and the dashboard are designed for one local user.
  Public multi-user deployment would require authentication and isolated storage.
