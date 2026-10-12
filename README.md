# gamejob-agent

A small personal agent that watches game-industry job boards, keeps only entry-level roles that fit,
builds a tailored one-page resume for each, and emails you a digest so you get a notification.
It **never applies or emails anyone else**. You review and apply yourself.

## What it does
1. **Finds roles** from public Greenhouse and Lever job-board APIs for the companies in `config.yaml`.
2. **Filters** by title (entry-level, no senior/lead), location, and years of experience asked.
3. **Scores** each role against the skills in `profile.yaml` and lists *gaps* honestly
   (e.g. "Unity", "Kubernetes") so you know what is missing. It also flags postings that may
   require a 2027 graduation date.
4. **Tailors a resume** per role (`.docx` + `.pdf`). The summary comes from the Anthropic API if
   `ANTHROPIC_API_KEY` is set, otherwise a template. An **honesty guard** (`guard.py`) rejects any
   text that claims a technology not listed in `profile.yaml`.
5. **Emails you a digest** with links, fit scores, gaps, and the resumes attached.
6. **Remembers** what it already sent (`data/seen.json`) so each day shows only new roles.

## Setup (about 10 minutes)
1. Create a **private** GitHub repo and push this folder.
2. In Gmail, turn on 2-Step Verification, then create an **App Password**
   (Google Account > Security > App passwords).
3. In the repo: Settings > Secrets and variables > Actions > add:
   - `GMAIL_USER` : your Gmail address
   - `GMAIL_APP_PASSWORD` : the app password
   - `ANTHROPIC_API_KEY` : optional, for AI-written summaries
4. Actions tab > "Daily game job scan" > **Run workflow**. It also runs every weekday morning.

## Put the digests under your "job search" Gmail label
Gmail cannot be told to apply a label over SMTP, so the digest is sent to `you+jobsearch@gmail.com`
(still delivered to your normal inbox) with the subject prefix `[Job Search]`. Make a one-time filter:
1. Gmail > search box > show search options.
2. In **To**, enter `yourname+jobsearch@gmail.com`, then **Create filter**.
3. Tick **Apply the label** > choose your `job search` label. Optionally tick **Skip the Inbox** or
   **Never send to spam**, then **Create filter**.
Change the tag or prefix with `email_tag` and `email_subject_prefix` in `config.yaml`.

## Run locally
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m gamejobs --dry-run    # prints matches only
```

## Customize
- `profile.yaml` : your real facts. Add skills here only when they are true.
- `config.yaml` : companies (add a board by its Greenhouse or Lever slug), locations, filters.
  The digest lists any board that failed so you can fix a wrong slug.

## Roadmap
- Contact finder (company team pages) and drafted outreach emails saved as Gmail drafts.
- More boards (Ashby, Workable).

## Tests
`python -m pytest -q`
