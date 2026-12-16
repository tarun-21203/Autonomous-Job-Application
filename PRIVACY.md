# Privacy

This is a local, single-user application.

- Your resume text, profile, searches, and tracked applications are stored
  in a local SQLite database (`data/agent.db`) on the machine running the app.
- Resume text is used for scoring and evidence-based tailoring. It is not
  returned by the profile API and is never sent to job boards.
- Job searches send only search terms (roles, locations, keywords) to the
  job sources you select: RemoteOK, Greenhouse, Lever, and SerpApi Google
  Jobs when you configure your own API key.
- Nothing is submitted on your behalf. You review, approve, and submit
  every application yourself.
- Delete everything at any time with "Delete my profile and data" in the
  UI, or `DELETE /resumes/{profile_id}`.
- Do not expose the app to the internet as-is: it has no authentication.
