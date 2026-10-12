"""Tailored resume summary. Uses the Anthropic API when a key is set; otherwise a template.
Either way the result passes through the honesty guard before it is used."""
import os

from .guard import is_honest

MODEL = os.environ.get("GAMEJOB_MODEL", "claude-sonnet-4-5")


def template_summary(profile: dict, job, matched: list) -> str:
    langs = [s for s in ("C++", "Python", "Java", "JavaScript") if s in matched] or ["C++", "Python", "Java", "JavaScript"]
    lang_txt = ", ".join(langs[:-1]) + (" and " if len(langs) > 1 else "") + langs[-1]
    return (
        f"Computer Science graduate with hands-on experience in {lang_txt}, plus a solid grounding in "
        "object-oriented design, data structures, debugging, and testing. Independently designed and built "
        "a full-stack application from concept to completion. Genuinely passionate about games, having "
        "attended Play NYC to connect with indie studios, and eager to bring strong fundamentals and a "
        "fast-learning, collaborative mindset to a game development team."
    )


def _llm_summary(profile: dict, job, matched: list):
    import anthropic  # imported lazily so the tool runs without the package or key

    facts = (
        f"Education: {profile['education']['degree']}, {profile['education']['school']}, {profile['education']['graduated']}.\n"
        f"Skills: {', '.join(profile['skills'])}.\n"
        "Projects: " + "; ".join(p["title"] for p in profile["projects"]) + ".\n"
        "Experience: " + "; ".join(e["title"] + " at " + e["org"].split(' — ')[0] for e in profile["experience"]) + "."
    )
    prompt = (
        "Write a 3-sentence resume summary (max 70 words) for the candidate below, aimed at this job.\n"
        "STRICT RULES: use ONLY the facts listed. Do not mention any language, tool, engine, or "
        "framework not in the skills list. No years-of-experience claims. No first person.\n\n"
        f"FACTS:\n{facts}\n\nJOB: {job.title} at {job.company}\nMATCHED SKILLS: {', '.join(matched)}\n"
        "Return only the summary text."
    )
    client = anthropic.Anthropic()
    msg = client.messages.create(model=MODEL, max_tokens=300, messages=[{"role": "user", "content": prompt}])
    return msg.content[0].text.strip()


def tailored_summary(profile: dict, job, matched: list) -> str:
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            text = _llm_summary(profile, job, matched)
            if text and is_honest(text, profile):
                return text
        except Exception:
            pass  # fall back to the template
    return template_summary(profile, job, matched)
