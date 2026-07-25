# Create Newsletter

## Objective
Given a topic, produce a researched, on-brand (Newsly), infographic-illustrated HTML
newsletter. Always produce the standalone HTML deliverable. Only email it out if the
user explicitly asks for a send, and only after they've seen a preview.

## Required inputs
- `topic` (required) — what the newsletter is about.
- `audience` / `tone` (optional) — defaults to Newsly's brand tone: friendly, smart,
  empowering, trustworthy, forward-thinking (see `brand/brand.json`).
- `title` + `subject` line for the issue.
- An explicit **send or draft-only** decision from the user. Never assume "send".
- Recipient source — defaults to `subscribers.csv`; a single test address can be used
  instead via `--to`.

## Preconditions (check before starting)
- `.env` has `PERPLEXITY_API_KEY` and `GEMINI_API_KEY` set.
- If sending: `.env` has `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, and `subscribers.csv`
  has at least one row with `status=active`.
- If any of these are missing, tell the user which key is missing and where to get it
  (see comments in `.env`) rather than guessing or proceeding partially.

## Ordered steps

1. **Research** — `python tools/research.py --topic "<topic>"`
   Writes `.tmp/research_<slug>_<ts>.json` (a synthesized answer + citations).

2. **Synthesize content** (agent step, not a tool — this is writing/reasoning, not a
   deterministic transform). Read the research JSON and author
   `.tmp/content_<slug>.json` matching this schema:
   ```
   {subject, title, date, intro,
    sections: [{heading, body_html, infographic_id|null}],
    stat_tiles: [{label, value, context}],
    infographics: [{id, path, alt}],
    sources: [{title, url}]}
   ```
   Match Newsly's tone of voice. **Hard rule**: any number that must be exactly
   correct (a stat, a percentage, a date) goes in `stat_tiles`, never rendered as
   text inside a generated image — AI image models can misdraw digits.

3. **Generate infographics** — for each section that calls for an illustrative
   visual (not raw data), run:
   `python tools/generate_infographic.py --prompt "<description>" --out .tmp/<id>.png`
   Add the resulting `{id, path, alt}` to `content.infographics`. If an image comes
   back off-brand or with garbled text, regenerate once with a tightened prompt; if
   it still fails, drop it and use a stat tile or plain heading instead of shipping
   a bad image.

4. **Render** — `python tools/render_newsletter.py --content-file .tmp/content_<slug>.json --mode both`
   Produces `output/newsletter_<slug>_<date>.html` (standalone, self-contained) and
   `.tmp/newsletter_email_<slug>.html` (cid: references, for sending).

5. **Preview** — surface the `output/*.html` path to the user and stop. Do not
   proceed to sending without their explicit go-ahead on this specific run.

6. **Recipients** (only if sending) — `python tools/subscribers.py --list` to confirm
   the active list, or use `--to <email>` on the send step for a single test address.

7. **Send** (only if sending, only after explicit confirmation) —
   ```
   python tools/send_email.py --html-file .tmp/newsletter_email_<slug>.html \
     --subject "<subject>" --attachments-dir .tmp --logo-path brand/newsly_logo.png
   ```
   This defaults to a dry run (prints what *would* be sent). Only add `--send` once
   the user has confirmed they want the real send to go out.

## Expected output
- `output/newsletter_<slug>_<date>.html` — always produced.
- `.tmp/send_log_<slug>_<ts>.json` — only if a send (dry or real) was run.

## Edge cases
- **Perplexity returns too few / low-confidence results** — broaden the query or ask
  the user for more context. Don't publish a thin newsletter.
- **Perplexity keeps failing after retries** — surface the error to the user; don't
  loop indefinitely.
- **A data point must be exact** — always a stat tile, never a Nano Banana image.
- **Nano Banana output is off-brand or garbles text** — regenerate once with a
  tightened prompt, then fall back to a stat tile/plain heading.
- **`subscribers.csv` missing or empty** — HTML generation still proceeds normally;
  sending is blocked with a clear message naming the missing precondition.
- **Partial send failure** — `send_email.py` reports per-recipient success/failure;
  always surface failures explicitly, never report a blanket "sent".
- **Re-running the same topic same day** — confirm with the user this is an
  intentional resend before running `send_email.py --send` again.
