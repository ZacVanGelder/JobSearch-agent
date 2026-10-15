from dataclasses import dataclass, field


@dataclass
class Job:
    company: str
    title: str
    location: str
    url: str
    description: str = ""
    job_id: str = ""

    @property
    def key(self) -> str:
        return f"{self.company}:{self.job_id or self.url}"


@dataclass
class Match:
    job: Job
    score: int
    matched: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    resume_path: str = ""
    mode: str = ""  # remote | local | relocate
