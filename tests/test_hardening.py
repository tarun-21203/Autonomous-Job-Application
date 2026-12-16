from __future__ import annotations

import unittest

from pydantic import ValidationError

from backend.app.agents.scoring_agent import ScoringAgent
from backend.app.agents.writing_agent import WritingAgent
from backend.app.schemas.domain import (
    CandidateProfilePublic,
    JobPosting,
    SavedSearchCreateRequest,
)
from backend.app.services.locations import location_matches
from backend.app.services.rag_service import retrieve_relevant_evidence
from backend.app.services.resume_parser import (
    ResumeParsingError,
    build_profile,
    extract_resume_text,
)
from backend.app.services.skills import detect_skills, normalize_skills


class SkillDetectionTests(unittest.TestCase):
    def test_detects_java_and_aliases_without_substring_false_positives(self) -> None:
        skills = detect_skills(
            "Java Spring Boot Python PostgreSQL Node.js. "
            "Worked on digital storage systems in Spring 2025."
        )

        self.assertIn("Java", skills)
        self.assertIn("Spring Boot", skills)
        self.assertIn("PostgreSQL", skills)
        self.assertIn("Node.js", skills)
        self.assertNotIn("Git", skills)
        self.assertNotIn("RAG", skills)
        self.assertNotIn("JavaScript", skills)

    def test_normalize_skills_deduplicates_aliases(self) -> None:
        self.assertEqual(
            normalize_skills(["postgres", "PostgreSQL", "node", "Node.js", "spring"]),
            ["PostgreSQL", "Node.js", "Spring Boot"],
        )


class ScoringRegressionTests(unittest.TestCase):
    def test_fully_matching_resume_scores_as_apply(self) -> None:
        profile = build_profile(
            resume_text=(
                "Java Spring Boot Python FastAPI SQL Docker AWS. "
                "Built PostgreSQL and Node.js services that improved latency by 32 percent."
            ),
            target_roles=["Backend Engineer"],
            preferred_locations=["Toronto"],
        )
        job = JobPosting(
            job_id="job-perfect",
            title="Backend Engineer",
            company="AuditCo",
            description="Java Python APIs",
            location="Toronto, ON",
            required_skills=["Java", "Python", "PostgreSQL", "Node.js"],
            preferred_skills=[],
        )

        score, rationale = ScoringAgent().evaluate(profile, job)

        self.assertGreaterEqual(score, 75)
        self.assertIn("Matched 4 of 4 required skills.", rationale)
        self.assertIn("Location is compatible with current preferences.", rationale)

    def test_location_aliases_match(self) -> None:
        self.assertTrue(location_matches(["Toronto"], "Toronto, ON"))
        self.assertTrue(location_matches(["Ontario"], "Toronto, ON"))
        self.assertTrue(location_matches(["Canada"], "Toronto, Canada"))
        self.assertTrue(location_matches(["Remote"], "Remote - Canada"))
        self.assertFalse(location_matches(["Toronto"], "Vancouver, BC"))


class EvidenceTests(unittest.TestCase):
    def test_missing_skill_is_not_suggested_as_resume_bullet(self) -> None:
        profile = build_profile(
            resume_text="Python FastAPI services improved response time by 20 percent.",
            target_roles=["Backend Engineer"],
            preferred_locations=[],
        )
        job = JobPosting(
            job_id="job-gap",
            title="Backend Engineer",
            company="GapCo",
            description="Kubernetes platform work",
            required_skills=["Python", "Kubernetes"],
        )

        recommendation = WritingAgent().recommend(profile, job)

        self.assertEqual(recommendation.missing_keywords, ["Kubernetes"])
        self.assertTrue(
            any("Do not claim Kubernetes" in suggestion for suggestion in recommendation.bullet_suggestions)
        )
        self.assertFalse(
            any(
                "emphasize Kubernetes" in suggestion
                for suggestion in recommendation.bullet_suggestions
            )
        )

    def test_irrelevant_achievements_are_not_evidence(self) -> None:
        profile = build_profile(
            resume_text="Led a photography club with 40 members and organised 12 events.",
            target_roles=["Backend Engineer"],
            preferred_locations=[],
        )
        job = JobPosting(
            job_id="job-k8s",
            title="Platform Engineer",
            company="PlatformCo",
            description="Kubernetes",
            required_skills=["Kubernetes"],
        )

        self.assertEqual(retrieve_relevant_evidence(profile, job), [])


class UploadHardeningTests(unittest.TestCase):
    def test_corrupt_docx_raises_parsing_error(self) -> None:
        with self.assertRaises(ResumeParsingError):
            extract_resume_text("resume.docx", b"not a zip")

    def test_corrupt_pdf_raises_parsing_error(self) -> None:
        with self.assertRaises(ResumeParsingError):
            extract_resume_text("resume.pdf", b"not a pdf")

    def test_public_profile_excludes_resume_text(self) -> None:
        profile = build_profile(
            resume_text="Python developer with private contact details.",
            target_roles=["Backend Engineer"],
            preferred_locations=[],
        )

        public = CandidateProfilePublic.from_profile(profile)

        self.assertNotIn("resume_text", public.model_dump())


class SourcePolicyTests(unittest.TestCase):
    def test_linkedin_is_not_an_available_source(self) -> None:
        with self.assertRaises(ValidationError):
            SavedSearchCreateRequest(
                profile_id="profile-1",
                name="LinkedIn search",
                sources=["linkedin"],  # type: ignore[list-item]
            )


if __name__ == "__main__":
    unittest.main()


class SalaryFilterTests(unittest.TestCase):
    def test_parse_salary_text(self) -> None:
        from backend.app.services.job_sources import parse_salary_text

        self.assertEqual(
            parse_salary_text("$120,000 - $150,000 a year"), (120000, 150000, "USD"))
        self.assertEqual(parse_salary_text("$120K-$150K"), (120000, 150000, "USD"))
        self.assertEqual(parse_salary_text("CA$90,000 a year"), (90000, 90000, "CAD"))
        self.assertEqual(parse_salary_text("$60 an hour"), (124800, 124800, "USD"))
        self.assertEqual(parse_salary_text("Competitive"), (None, None, None))
        self.assertEqual(parse_salary_text(None), (None, None, None))

    def test_salary_filter_excludes_known_low_and_keeps_unknown(self) -> None:
        from backend.app.schemas.domain import SavedSearch
        from backend.app.services.job_sources import _rank_jobs_for_search

        search = SavedSearch(
            search_id="s1", profile_id="p1", name="Backend",
            target_roles=["Backend Engineer"], locations=["Toronto"],
            salary_min=120000, sources=["mock"],
            created_at="2026-12-15T00:00:00Z", updated_at="2026-12-15T00:00:00Z",
        )
        jobs = [
            JobPosting(job_id="low", title="Backend Engineer", company="LowCo",
                       description="Python APIs", location="Toronto",
                       salary_min=70000, salary_max=90000, salary_currency="USD"),
            JobPosting(job_id="high", title="Backend Engineer", company="HighCo",
                       description="Python APIs", location="Toronto",
                       salary_min=130000, salary_max=160000, salary_currency="USD"),
            JobPosting(job_id="unknown", title="Backend Engineer", company="QuietCo",
                       description="Python APIs", location="Toronto"),
        ]
        ranked, warnings = _rank_jobs_for_search(jobs, search, limit=10)
        ids = [job.job_id for job in ranked]
        self.assertNotIn("low", ids)
        self.assertIn("high", ids)
        self.assertIn("unknown", ids)
        self.assertTrue(any("Excluded 1" in w for w in warnings))
        self.assertTrue(any("without salary data" in w for w in warnings))


class ExportTests(unittest.TestCase):
    def _fixtures(self):
        from backend.app.schemas.domain import (
            ApplicationRecord, CandidateProfile, ResumeRecommendation,
        )
        profile = CandidateProfile(
            profile_id="p1", name="Jane Candidate", resume_text="...",
            skills=["Python", "PostgreSQL"],
            achievements=["Built Python APIs serving 1M requests"],
        )
        application = ApplicationRecord(
            application_id="a1", profile_id="p1",
            job=JobPosting(job_id="j1", title="Backend Engineer", company="Acme",
                           description="Python and Kubernetes", location="Toronto",
                           required_skills=["Python", "Kubernetes"],
                           preferred_skills=["PostgreSQL"]),
            recommendation="review", status="evaluated", fit_score=70.0,
            resume_recommendation=ResumeRecommendation(
                summary="Backend engineer with Python API experience.",
                missing_keywords=["Kubernetes"],
                evidence_used=["Built Python APIs serving 1M requests"],
            ),
            created_at="2026-12-15T00:00:00Z", updated_at="2026-12-15T00:00:00Z",
        )
        return profile, application

    def test_tailored_resume_is_evidence_only(self) -> None:
        from backend.app.services.export_service import tailored_resume_markdown

        profile, application = self._fixtures()
        text = tailored_resume_markdown(profile, application)
        self.assertIn("Jane Candidate", text)
        self.assertIn("Built Python APIs", text)
        self.assertIn("Gaps to address", text)
        skills_section = text.split("## Relevant skills")[1].split("##")[0]
        self.assertNotIn("Kubernetes", skills_section)

    def test_cover_letter_and_docx(self) -> None:
        import io
        import zipfile

        from backend.app.services.export_service import cover_letter_markdown, markdown_to_docx

        profile, application = self._fixtures()
        letter = cover_letter_markdown(profile, application)
        self.assertIn("Dear Acme hiring team", letter)
        docx = markdown_to_docx(letter)
        with zipfile.ZipFile(io.BytesIO(docx)) as archive:
            self.assertIn("word/document.xml", archive.namelist())
            self.assertIn(b"Acme", archive.read("word/document.xml"))


class DeleteProfileTests(unittest.TestCase):
    def test_delete_profile_removes_everything(self) -> None:
        import tempfile
        from pathlib import Path

        from backend.app.schemas.domain import CandidateProfile
        from backend.app.services.memory_store import MemoryStore

        with tempfile.TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp) / "test.db")
            store.save_profile(CandidateProfile(
                profile_id="p1", name="Jane", resume_text="Python developer"))
            self.assertTrue(store.delete_profile("p1"))
            self.assertIsNone(store.get_profile("p1"))
            self.assertFalse(store.delete_profile("p1"))


class PdfExportTests(unittest.TestCase):
    def test_pdf_and_preserved_resume(self) -> None:
        from backend.app.services.export_service import markdown_to_pdf, tailored_resume_markdown

        profile, application = ExportTests()._fixtures()
        profile.resume_text = "Jane Candidate\nOriginal history line with Python."
        text = tailored_resume_markdown(profile, application)
        self.assertIn("Full original resume", text)
        self.assertIn("Original history line", text)
        pdf = markdown_to_pdf(text)
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"Jane Candidate", pdf)
        self.assertIn(b"%%EOF", pdf)


class SeniorityAuthTests(unittest.TestCase):
    def test_seniority_and_sponsorship_flags(self) -> None:
        from backend.app.agents.scoring_agent import ScoringAgent
        from backend.app.schemas.domain import CandidateProfile

        profile = CandidateProfile(
            profile_id="p1", name="Jane",
            resume_text="Backend engineer with 1 years of experience. Python.",
            target_roles=["Backend Engineer"], preferred_locations=["Toronto"],
            skills=["Python"],
        )
        job = JobPosting(
            job_id="j1", title="Senior Backend Engineer", company="Acme",
            description="Python APIs. No visa sponsorship available.",
            location="Toronto", required_skills=["Python"],
        )
        score, reasons = ScoringAgent().evaluate(profile, job)
        self.assertTrue(any("Seniority check" in r for r in reasons))
        self.assertTrue(any("sponsorship is not available" in r for r in reasons))
