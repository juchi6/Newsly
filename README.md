# Newsly — AI Newsletter Automation

Give it a topic. It researches it, writes it up, generates on-brand infographics,
renders it as a polished newsletter (a real interactive webpage *and* an
email-safe HTML version), and can send it or archive it for you.

Built on the **WAT framework** (Workflows / Agents / Tools): a Claude Code agent
orchestrates a topic through a pipeline of small, deterministic Python scripts —
the agent decides *what* to do and writes the copy, the scripts do everything
that needs to be reliable and repeatable.

## Features

- **Research** — give it a topic, it pulls a synthesized answer + citations from
  the web.
- **AI-generated infographics** — on-brand illustrative visuals, prompted with
  the brand's colors/style so every image matches.
- **Two newsletter outputs from one content file:**
  - A **standalone webpage** (`output/*.html`) — dark, glowing "app" aesthetic,
    a floating pill nav with scrollspy, per-article "Read more" expand/collapse,
    a stats highlight band, and per-article **Archive** buttons.
  - An **email-safe HTML** variant — table-based layout, CSS inlined for
    Outlook/Gmail compatibility, no JavaScript.
- **Email sending** via Resend, with a dry-run mode on by default so nothing
  goes out by accident.
- **Subscriber list** management via a simple local CSV (add/remove, soft-delete
  with an audit trail).
- **Archive to Google Sheets** — click "Archive" on any article, or the save
  icon on any cited source, to log it to a Google Sheet (`Newsletters` /
  `Research` tabs) without leaving the page.
- **Brand system** — one JSON file (`brand/brand.json`) is the single source of
  truth for colors, fonts, and tone; every template and every AI-generated
  image pulls from it.

## Tech stack

| Concern | Tool | Notes |
|---|---|---|
| Research | **Perplexity API** (Sonar models) | Synthesized answer + citations in one call |
| Infographics | **Google Gemini** ("Nano Banana" image model) | Illustrative visuals only — exact numbers always render as plain HTML/CSS stat tiles, never as text baked into an AI image |
| Templating | **Jinja2** | Two separate templates: a rich standalone webpage and a plain email-safe one |
| Email-safe CSS | **premailer** | Inlines CSS for the email variant only (the standalone page keeps a normal stylesheet) |
| Email delivery | **Resend** | Dry-run by default |
| Archiving | **Google Sheets API** (OAuth) + a small local HTTP server | See [Archiving](#archiving-to-google-sheets) below |
| Interactivity | **Vanilla JS** | Scrollspy nav, read-more toggle, archive buttons — no frontend framework, no build step |
| Language/runtime | **Python 3.13** | `venv`-based, no Node required anywhere |

## How it works

```
topic
  → tools/research.py                    (Perplexity)
  → agent writes .tmp/content_<slug>.json  (research → copy, on-brand tone)
  → tools/generate_infographic.py ×N     (Gemini, brand-prompted)
  → tools/render_newsletter.py           (renders both HTML variants)
        → output/newsletter_<slug>_<date>.html   (standalone, open in any browser)
        → .tmp/newsletter_email_<slug>.html      (email-ready)
  → [you review the standalone page]
  → tools/send_email.py --dry-run, then --send   (optional)
  → Archive buttons on the page itself           (optional, needs archive_server.py running)
```

The full step-by-step SOP the agent follows lives in
[`workflows/create_newsletter.md`](workflows/create_newsletter.md) — read it if
you want the exact preconditions, edge cases, and ordering.

### Project structure

```
workflows/create_newsletter.md   # the SOP the agent follows end-to-end
tools/                           # deterministic scripts — each importable + a CLI
  research.py                    # Perplexity research
  generate_infographic.py        # Gemini "Nano Banana" infographic generation
  render_newsletter.py           # renders both HTML variants from a content JSON
  send_email.py                  # Resend sending, dry-run by default
  subscribers.py                 # CSV recipient list (add/remove)
  sheets_client.py               # Google OAuth + Sheets append
  archive_server.py              # local server backing the page's Archive buttons
  common.py                      # shared helpers (env loading, paths, slugs)
  templates/                     # Jinja2 templates (standalone webpage + email)
  styles/                        # Jinja2-rendered CSS (colors come from brand.json)
brand/
  brand.json                     # single source of truth: colors, fonts, tone, logo path
  newsly_logo.png                # brand logo (background removed, resized for web use)
subscribers.csv                  # recipient list
output/                          # generated standalone HTML lives here (gitignored)
.tmp/                            # disposable intermediates — research JSON, content JSON,
                                  #   infographic PNGs, email HTML, send logs (gitignored)
.env                             # all API keys (gitignored, never committed)
```

## Setup

### 1. Clone and install

```bash
git clone https://github.com/juchi6/Newsly.git
cd Newsly
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. API keys

Copy the `.env` template's structure (it already exists with empty values) and
fill in:

| Variable | Where to get it |
|---|---|
| `PERPLEXITY_API_KEY` | https://www.perplexity.ai/settings/api |
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `RESEND_API_KEY` / `RESEND_FROM_EMAIL` / `RESEND_FROM_NAME` | https://resend.com/api-keys |
| `NEWSLETTER_PHYSICAL_ADDRESS` | Your mailing address (CAN-SPAM footer requirement) |

The research and infographic-generation steps need their keys; email sending
and archiving are optional and only need keys if you use them.

### 3. Recipients

Edit `subscribers.csv` — one row per person, `status` is `active` or
`unsubscribed`:

```csv
email,name,status,subscribed_at,unsubscribed_at
you@example.com,,active,2026-01-01,
```

Or manage it via `python tools/subscribers.py --add you@example.com` /
`--remove you@example.com` / `--list`.

### 4. Archiving to Google Sheets (optional)

Only needed if you want to use the "Archive" buttons on the generated page.

1. Create/select a project in [Google Cloud Console](https://console.cloud.google.com/); enable the **Google Sheets API**.
2. Configure the OAuth consent screen with your own Google account. Set
   publishing status to **"In production," not "Testing"** — Testing-status
   refresh tokens expire after 7 days and force weekly re-consent.
3. Create an OAuth Client ID, type **"Desktop app"**; download the JSON as
   `credentials.json` at the repo root (already gitignored).
4. Create a Google Sheet with two tabs named exactly `Newsletters` and
   `Research`, each with header row `Name | Description | Link | Archived At`.
5. Copy the spreadsheet ID from its URL (`.../d/<ID>/edit`) into `.env` as
   `GOOGLE_SHEETS_SPREADSHEET_ID`.
6. Run `python tools/archive_server.py` once — it'll open a browser tab for
   one-time consent and create `token.json` (gitignored). Leave it running in
   a separate terminal while you browse a newsletter; every Archive click
   needs it running.

### 5. Brand (already set up, customize if you want)

`brand/brand.json` holds the colors, fonts, and tone every template and every
AI-generated infographic pulls from. Edit it (and swap `brand/newsly_logo.png`)
to reskin the whole thing for a different brand.

## Usage

Tell the agent a topic — it follows `workflows/create_newsletter.md` and asks
before sending or archiving anything. Or run the pipeline manually:

```bash
python tools/research.py --topic "the future of small modular reactors"
# → write .tmp/content_<slug>.json by hand or let the agent do it from the research output

python tools/render_newsletter.py --content-file .tmp/content_<slug>.json --mode both
# → output/newsletter_<slug>_<date>.html   (open in a browser)
# → .tmp/newsletter_email_<slug>.html

python tools/send_email.py --html-file .tmp/newsletter_email_<slug>.html \
  --subject "..." --attachments-dir .tmp --logo-path brand/newsly_logo.png
# defaults to a dry run — add --send once you've reviewed the output
```

## Known gaps

- Archiving has no de-duplication — reopening the page and re-clicking Archive
  creates a duplicate row.
- Research source citations only carry a title + URL (no snippet), so archived
  "Research" rows have an empty description column.
- No hosted one-click unsubscribe — the footer's unsubscribe link is a `mailto:`
  that you process manually via `tools/subscribers.py --remove`.
