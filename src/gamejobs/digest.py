"""Build and send the digest email to your own Gmail (SMTP + app password)."""
import html

from . import outreach
import smtplib
from email.message import EmailMessage
from pathlib import Path


OUTREACH_TOP = 5  # include people-search links and draft notes for the best N matches


def _outreach_html(job, top: bool) -> str:
    if not top:
        return ""
    links = " &middot; ".join(f"<a href='{html.escape(u)}'>{html.escape(l)}</a>" for l, u in outreach.people_links(job))
    notes = "".join(f"<div style='margin:4px 0'><b>{html.escape(g)}:</b> {html.escape(n)}</div>"
                    for g, n in outreach.draft_notes(job).items())
    return (f"<div style='margin-top:6px'><b>Find people on LinkedIn:</b> {links}</div>"
            f"<div style='color:#444;font-size:13px'><b>Draft connection notes</b> (replace [Name], send yourself):{notes}</div>")


def build_digest(matches: list, errors: list, stats: str = ""):
    """Return (subject, plain_text, html)."""
    subject = f"Game job matches: {len(matches)} new" if matches else "Game job matches: nothing new today"
    lines, rows = [], []
    for idx, m in enumerate(matches):
        j = m.job
        lines.append(f"{j.company} - {j.title} ({j.location}) - fit {m.score}/100\n  {j.url}")
        if m.matched: lines.append("  You match: " + ", ".join(m.matched))
        if m.gaps: lines.append("  Gaps (not on your resume): " + ", ".join(m.gaps))
        for f in m.flags: lines.append("  ! " + f)
        lines.append("")
        rows.append(
            f"<h3 style='margin:18px 0 2px'><a href='{html.escape(j.url)}'>{html.escape(j.title)}</a></h3>"
            f"<div>{html.escape(j.company)} &middot; {html.escape(j.location)} &middot; fit {m.score}/100</div>"
            f"<div><b>You match:</b> {html.escape(', '.join(m.matched) or 'n/a')}</div>"
            + (f"<div><b>Gaps (not claimed on resume):</b> {html.escape(', '.join(m.gaps))}</div>" if m.gaps else "")
            + "".join(f"<div style='color:#b45309'>&#9888; {html.escape(f)}</div>" for f in m.flags)
            + "<div style='color:#666'>Tailored resume attached.</div>"
            + _outreach_html(j, top=idx < OUTREACH_TOP)
        )
    if stats:
        lines.append(stats)
    if errors:
        lines.append("Boards that failed (fix the slug in config.yaml):")
        lines += [f"  - {e}" for e in errors]
    err_html = ("<hr><p style='color:#666'>Boards that failed (fix the slug in config.yaml):<br>"
                + "<br>".join(html.escape(e) for e in errors) + "</p>") if errors else ""
    body = "".join(rows) or "<p>No new matching roles today.</p>"
    if stats:
        body += f"<p style='color:#666'>{html.escape(stats)}</p>"
    return subject, "\n".join(lines) or "No new matching roles today.", f"<html><body>{body}{err_html}</body></html>"


def label_address(user: str, tag: str) -> str:
    """zac@gmail.com + 'jobsearch' -> zac+jobsearch@gmail.com (Gmail delivers it to zac@gmail.com)."""
    if not tag or "+" in user.split("@")[0]:
        return user
    local, domain = user.split("@", 1)
    return f"{local}+{tag}@{domain}"


def send_digest(user: str, app_password: str, subject: str, text: str, html_body: str, attachments: list,
                tag: str = "jobsearch", prefix: str = "[Job Search] "):
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = label_address(user, tag)
    msg["Subject"] = f"{prefix}{subject}"
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    for p in attachments:
        p = Path(p)
        if not p.exists():
            continue
        sub = "pdf" if p.suffix == ".pdf" else "vnd.openxmlformats-officedocument.wordprocessingml.document"
        msg.add_attachment(p.read_bytes(), maintype="application", subtype=sub, filename=p.name)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, app_password)
        s.send_message(msg)
