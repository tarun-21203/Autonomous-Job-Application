from __future__ import annotations

import re
from collections.abc import Iterable


# One shared taxonomy for resume parsing, job ingestion, scoring, and
# recommendations. Keys are the canonical names shown to users; values are
# the spellings that should be treated as the same skill.
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python",),
    "Java": ("java",),
    "JavaScript": ("javascript",),
    "TypeScript": ("typescript",),
    "Go": ("golang",),
    "Rust": ("rust",),
    "C++": ("c++", "cpp"),
    "C#": ("c#", "csharp", "c sharp"),
    "SQL": ("sql",),
    "PostgreSQL": ("postgresql", "postgres", "psql"),
    "MySQL": ("mysql",),
    "MongoDB": ("mongodb", "mongo"),
    "Redis": ("redis",),
    "SQLite": ("sqlite",),
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Spring Boot": ("spring boot", "springboot"),
    "Node.js": ("node.js", "nodejs", "node"),
    "Express": ("express.js", "expressjs", "express"),
    "React": ("react.js", "reactjs", "react"),
    "Angular": ("angular",),
    "Vue": ("vue.js", "vuejs", "vue"),
    "Next.js": ("next.js", "nextjs"),
    "HTML": ("html5", "html"),
    "CSS": ("css3", "css"),
    "Kubernetes": ("kubernetes", "k8s"),
    "Docker": ("docker",),
    "AWS": ("aws", "amazon web services"),
    "Azure": ("azure", "microsoft azure"),
    "GCP": ("gcp", "google cloud platform", "google cloud"),
    "Terraform": ("terraform",),
    "Kafka": ("kafka", "apache kafka"),
    "Spark": ("apache spark", "spark"),
    "Airflow": ("airflow", "apache airflow"),
    "Pandas": ("pandas",),
    "NumPy": ("numpy",),
    "Machine Learning": ("machine learning",),
    "PyTorch": ("pytorch",),
    "TensorFlow": ("tensorflow",),
    "scikit-learn": ("scikit-learn", "sklearn"),
    "LLM": ("llm", "llms", "large language model", "large language models"),
    "RAG": ("rag", "retrieval-augmented generation", "retrieval augmented generation"),
    "LangChain": ("langchain",),
    "LangGraph": ("langgraph",),
    "FAISS": ("faiss",),
    "Git": ("git",),
    "GitHub": ("github",),
    "GitLab": ("gitlab",),
    "CI/CD": ("ci/cd", "continuous integration", "continuous delivery"),
    "REST": ("rest api", "rest apis", "restful", "rest"),
    "GraphQL": ("graphql",),
    "Microservices": ("microservices", "micro-services"),
    "Linux": ("linux",),
    "JUnit": ("junit",),
    "Mockito": ("mockito",),
    "Pytest": ("pytest",),
    "Jest": ("jest",),
    "Selenium": ("selenium",),
    "Playwright": ("playwright",),
    "Tableau": ("tableau",),
    "Power BI": ("power bi", "powerbi"),
    "Excel": ("microsoft excel", "excel"),
    "Agile": ("agile",),
    "Scrum": ("scrum",),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canonical, _aliases in SKILL_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canonical.lower()] = _canonical
    for _alias in _aliases:
        _ALIAS_TO_CANONICAL[_alias.lower()] = _canonical

# Spellings that are safe to normalise when they arrive as an explicit
# skill name, but too ambiguous to detect in free text (for example,
# "Spring 2025" on a resume is a term, not the framework).
_ALIAS_TO_CANONICAL.update(
    {
        "spring": "Spring Boot",
        "go": "Go",
        "ml": "Machine Learning",
        "js": "JavaScript",
        "ts": "TypeScript",
    }
)


def _alias_pattern(alias: str) -> re.Pattern[str]:
    # Word-boundary style matching that also works for names such as
    # Node.js, C++, and CI/CD. This prevents "git" matching inside
    # "digital" and "rag" matching inside "storage".
    return re.compile(
        r"(?<![A-Za-z0-9+#])" + re.escape(alias) + r"(?![A-Za-z0-9+#])",
        re.IGNORECASE,
    )


_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    canonical: tuple(_alias_pattern(alias) for alias in aliases)
    for canonical, aliases in SKILL_ALIASES.items()
}


def normalize_skill(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", value or "").strip()
    if not cleaned:
        return ""
    return _ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


def normalize_skills(values: Iterable[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        skill = normalize_skill(value)
        key = skill.lower()
        if skill and key not in seen:
            seen.add(key)
            normalized.append(skill)
    return normalized


def skill_key(value: str) -> str:
    return normalize_skill(value).lower()


def text_contains_skill(text: str, skill: str) -> bool:
    canonical = normalize_skill(skill)
    patterns = _PATTERNS.get(canonical)
    if patterns is None:
        return _alias_pattern(canonical).search(text or "") is not None
    return any(pattern.search(text or "") for pattern in patterns)


def detect_skills(text: str) -> list[str]:
    if not text:
        return []
    return [
        canonical
        for canonical, patterns in _PATTERNS.items()
        if any(pattern.search(text) for pattern in patterns)
    ]
