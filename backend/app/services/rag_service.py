from __future__ import annotations

from backend.app.schemas.domain import CandidateProfile, JobPosting
from backend.app.services.skills import normalize_skills, text_contains_skill


def retrieve_relevant_evidence(profile: CandidateProfile, job: JobPosting, limit: int = 3) -> list[str]:
    """Return resume lines that actually evidence a skill the job asks for.

    Lines with no skill overlap are not returned as evidence. Presenting
    unrelated achievements as support for a role would mislead the user
    reviewing the recommendation.
    """
    job_skills = normalize_skills(job.required_skills + job.preferred_skills)
    if not job_skills:
        return []

    candidates: list[str] = []
    seen: set[str] = set()
    for line in [*profile.achievements, *profile.resume_text.splitlines()]:
        cleaned = line.strip(" -\t")
        key = cleaned.lower()
        if len(cleaned) >= 20 and key not in seen:
            seen.add(key)
            candidates.append(cleaned)

    scored_lines: list[tuple[int, int, str]] = []
    for line in candidates:
        overlap = sum(1 for skill in job_skills if text_contains_skill(line, skill))
        if overlap:
            quantified = 1 if any(char.isdigit() for char in line) else 0
            scored_lines.append((overlap, quantified, line))

    scored_lines.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [line for _, _, line in scored_lines[:limit]]
