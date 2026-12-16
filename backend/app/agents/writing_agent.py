from __future__ import annotations

from backend.app.schemas.domain import CandidateProfile, JobPosting, ResumeRecommendation
from backend.app.services.rag_service import retrieve_relevant_evidence
from backend.app.services.skills import normalize_skills, skill_key, text_contains_skill


class WritingAgent:
    def recommend(self, profile: CandidateProfile, job: JobPosting) -> ResumeRecommendation:
        evidence = retrieve_relevant_evidence(profile, job)
        owned = {skill_key(skill) for skill in profile.skills}
        required = normalize_skills(job.required_skills)
        preferred = normalize_skills(job.preferred_skills)
        missing_keywords = [
            skill for skill in [*required, *preferred] if skill_key(skill) not in owned
        ]

        # Only suggest emphasising skills the resume already evidences.
        # Suggesting bullets for missing skills invites invented experience.
        evidenced_required = [
            skill
            for skill in required
            if skill_key(skill) in owned
            and any(text_contains_skill(line, skill) for line in evidence)
        ]
        bullet_suggestions = [
            f"Move the existing {skill} evidence higher and keep its concrete outcome."
            for skill in evidenced_required[:2]
        ]
        if missing_keywords:
            bullet_suggestions.append(
                "Do not claim "
                + ", ".join(missing_keywords[:3])
                + " unless you have real experience that is missing from the resume."
            )

        summary = (
            f"Tailor the resume toward {job.title} at {job.company} by surfacing the strongest "
            "existing evidence for matching skills. Missing keywords are gaps to review, "
            "not experience to invent."
        )

        return ResumeRecommendation(
            summary=summary,
            bullet_suggestions=bullet_suggestions,
            missing_keywords=missing_keywords[:5],
            evidence_used=evidence,
        )
