from __future__ import annotations

from backend.app.schemas.domain import CandidateProfile, FeedbackSummary, JobPosting
from backend.app.services.locations import location_matches
from backend.app.services.skills import normalize_skills, skill_key


class ScoringAgent:
    def evaluate(
        self,
        profile: CandidateProfile,
        job: JobPosting,
        feedback_summary: FeedbackSummary | None = None,
    ) -> tuple[float, list[str]]:
        owned = {skill_key(skill) for skill in profile.skills}
        required = {skill_key(skill) for skill in normalize_skills(job.required_skills)}
        preferred = {skill_key(skill) for skill in normalize_skills(job.preferred_skills)}

        required_matches = len(required & owned)
        preferred_matches = len(preferred & owned)
        role_match = any(role.lower() in job.title.lower() for role in profile.target_roles)
        location_match = location_matches(profile.preferred_locations, job.location)

        required_ratio = required_matches / max(len(required), 1)
        preferred_ratio = preferred_matches / max(len(preferred), 1) if preferred else 0.5

        score = 40 * required_ratio + 20 * preferred_ratio
        if role_match:
            score += 25
        if location_match:
            score += 15

        reasons = [
            f"Matched {required_matches} of {len(required)} required skills.",
            f"Matched {preferred_matches} of {len(preferred)} preferred skills." if preferred else "No preferred skills were provided in the posting.",
        ]

        if role_match:
            reasons.append("Job title aligns with at least one target role from the candidate profile.")
        if location_match:
            reasons.append("Location is compatible with current preferences.")

        if feedback_summary and feedback_summary.total_applications:
            successful_roles = {item.role.lower() for item in feedback_summary.successful_roles}
            successful_skills = {skill_key(item.skill) for item in feedback_summary.successful_skills}
            recurring_missing_skills = {
                skill_key(item.skill) for item in feedback_summary.recurring_missing_skills
            }

            if any(role in job.title.lower() or job.title.lower() in role for role in successful_roles):
                score += 8
                reasons.append("Past positive outcomes suggest this role family performs well for the candidate.")

            if (required | preferred) & successful_skills:
                score += 7
                reasons.append("Past positive outcomes align with skills emphasized in this role.")

            if required & recurring_missing_skills:
                score -= 5
                reasons.append("This role depends on skills that have repeatedly shown up as growth gaps.")

        return round(max(0, min(score, 100)), 2), reasons
