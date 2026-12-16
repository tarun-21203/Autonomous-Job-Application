# Two-minute demo

1. Start the app: `docker compose up --build` (or
   `uvicorn backend.app.main:app --port 8000`).
2. Open http://127.0.0.1:8000/ and upload `examples/sample_resume.txt`
   with the name "Jane Candidate".
3. Target position: `Backend Engineer`. Location: `Toronto, Remote`.
   Minimum salary: `100000`. Click **Find Matching Jobs**.
4. Review ranked roles with fit score, salary, and posted date. Open a
   role to see matched skills, gaps, seniority and work-authorization
   checks, and download the tailored resume (DOCX/PDF) and cover letter.
5. In the Application Tracker, move a role to `approved`, add notes,
   download interview prep, and export your data as JSON.
6. Nothing is submitted for you. You approve and apply yourself.
