"""Skill extraction (Gemini semantic + deterministic normalization) and aggregation."""

import logging
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.prompts import SKILL_EXTRACTION_SYSTEM_PROMPT
from app.agent.schemas import BatchSkillExtractionOutput, ConfidenceLevel, SkillInsight
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Canonical alias mapping (case-insensitive lookup -> canonical display name)
SKILL_ALIASES: Dict[str, str] = {
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "postgre": "PostgreSQL",
    "amazon web services": "AWS",
    "aws": "AWS",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ecmascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "node js": "Node.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "docker": "Docker",
    "python": "Python",
    "py": "Python",
    "java": "Java",
    "sql": "SQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "redis": "Redis",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "restful": "REST APIs",
    "restful api": "REST APIs",
    "restful apis": "REST APIs",
    "graphql": "GraphQL",
    "microservices": "Microservices",
    "microservice": "Microservices",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "ci cd": "CI/CD",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "ai": "Artificial Intelligence",
    "genai": "Generative AI",
    "generative ai": "Generative AI",
    "llm": "LLMs",
    "llms": "LLMs",
    "gcp": "Google Cloud",
    "google cloud": "Google Cloud",
    "google cloud platform": "Google Cloud",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "excel": "Excel",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "powerbi": "Power BI",
    "power bi": "Power BI",
    "tableau": "Tableau",
    "looker": "Looker",
    "snowflake": "Snowflake",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "pyspark": "PySpark",
    "kafka": "Apache Kafka",
    "terraform": "Terraform",
    "git": "Git",
    "linux": "Linux",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "spring": "Spring Boot",
    "spring boot": "Spring Boot",
    "go": "Go",
    "golang": "Go",
    "c#": "C#",
    "csharp": "C#",
    ".net": ".NET",
    "dotnet": ".NET",
    "c++": "C++",
    "r": "R",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scikit-learn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "etl": "ETL",
    "elt": "ELT",
    "data visualization": "Data Visualization",
    "data modeling": "Data Modeling",
    "data warehousing": "Data Warehousing",
    "airflow": "Apache Airflow",
    "dbt": "dbt",
    "bigquery": "BigQuery",
    "redshift": "Amazon Redshift",
    "agile": "Agile",
    "scrum": "Scrum",
    "stakeholder management": "Stakeholder Management",
    "communication": "Communication",
    "problem solving": "Problem Solving",
}

# Deterministic keyword patterns used ONLY as fallback when Gemini is unavailable
_FALLBACK_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bpython\b", re.I), "Python"),
    (re.compile(r"\bsql\b", re.I), "SQL"),
    (re.compile(r"\bpostgres(?:ql)?\b", re.I), "PostgreSQL"),
    (re.compile(r"\bmysql\b", re.I), "MySQL"),
    (re.compile(r"\bmongo(?:db)?\b", re.I), "MongoDB"),
    (re.compile(r"\bredis\b", re.I), "Redis"),
    (re.compile(r"\b(?:aws|amazon web services)\b", re.I), "AWS"),
    (re.compile(r"\b(?:azure|microsoft azure)\b", re.I), "Azure"),
    (re.compile(r"\b(?:gcp|google cloud)\b", re.I), "Google Cloud"),
    (re.compile(r"\bdocker\b", re.I), "Docker"),
    (re.compile(r"\b(?:kubernetes|k8s)\b", re.I), "Kubernetes"),
    (re.compile(r"\bjava\b", re.I), "Java"),
    (re.compile(r"\b(?:javascript|js)\b", re.I), "JavaScript"),
    (re.compile(r"\b(?:typescript|ts)\b", re.I), "TypeScript"),
    (re.compile(r"\breact(?:\.js|js)?\b", re.I), "React"),
    (re.compile(r"\bnode(?:\.js|js)?\b", re.I), "Node.js"),
    (re.compile(r"\b(?:rest\s*apis?|restful)\b", re.I), "REST APIs"),
    (re.compile(r"\bmicroservices?\b", re.I), "Microservices"),
    (re.compile(r"\bci\s*/?\s*cd\b", re.I), "CI/CD"),
    (re.compile(r"\b(?:machine learning|ml)\b", re.I), "Machine Learning"),
    (re.compile(r"\btableau\b", re.I), "Tableau"),
    (re.compile(r"\bpower\s*bi\b", re.I), "Power BI"),
    (re.compile(r"\b(?:ms\s*)?excel\b", re.I), "Excel"),
    (re.compile(r"\bsnowflake\b", re.I), "Snowflake"),
    (re.compile(r"\bterraform\b", re.I), "Terraform"),
    (re.compile(r"\bgit\b", re.I), "Git"),
    (re.compile(r"\bpandas\b", re.I), "Pandas"),
    (re.compile(r"\bnumpy\b", re.I), "NumPy"),
    (re.compile(r"\betl\b", re.I), "ETL"),
    (re.compile(r"\bdata\s+visualization\b", re.I), "Data Visualization"),
    (re.compile(r"\bstakeholder\s+management\b", re.I), "Stakeholder Management"),
]


def normalize_skill_name(raw_skill: str) -> str:
    """Normalize a skill string using canonical alias mappings."""
    cleaned = " ".join((raw_skill or "").strip().split())
    if not cleaned:
        return ""
    key = cleaned.lower()
    if key in SKILL_ALIASES:
        return SKILL_ALIASES[key]
    # Preserve casing for mixed-case tokens like FastAPI, GraphQL, TensorFlow
    if any(ch.isupper() for ch in cleaned[1:]):
        return cleaned
    if len(cleaned) <= 4 and cleaned.isalpha():
        return cleaned.upper() if cleaned.isupper() else cleaned.title()
    return cleaned.title()


def _fallback_extract_skills_from_text(text: str) -> Set[str]:
    found: Set[str] = set()
    if not text:
        return found
    for pattern, canonical in _FALLBACK_PATTERNS:
        if pattern.search(text):
            found.add(canonical)
    return found


def extract_skills_per_posting(
    postings: List[Dict[str, Any]],
    llm: Optional[Any] = None,
    settings: Optional[Settings] = None,
    chunk_size: int = 20,
) -> Tuple[Dict[str, Set[str]], bool, Optional[str]]:
    """Extract normalized skills mapped by posting_id using Gemini with deterministic fallback.

    Returns:
        (posting_skills_map, used_gemini, note_or_warning)
    """
    if not postings:
        return {}, False, None

    cfg = settings or get_settings()
    posting_skills: Dict[str, Set[str]] = {str(p.get("id")): set() for p in postings if p.get("id")}

    # Try Gemini semantic extraction when LLM is provided or credentials exist
    active_llm = llm
    if active_llm is None and cfg.has_gemini_credentials:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            active_llm = ChatGoogleGenerativeAI(
                model=cfg.gemini_model,
                google_api_key=cfg.gemini_api_key,
                temperature=0.0,
            )
        except Exception as exc:
            logger.warning("Failed to initialize Gemini for skill extraction: %s", exc)
            active_llm = None

    if active_llm is not None:
        try:
            structured_llm = active_llm.with_structured_output(BatchSkillExtractionOutput)
            gemini_succeeded = True
            for i in range(0, len(postings), chunk_size):
                batch = postings[i : i + chunk_size]
                lines = []
                for p in batch:
                    pid = str(p.get("id") or "")
                    title = str(p.get("title") or "")
                    desc = str(p.get("description") or "")[:1200]
                    lines.append(f"- posting_id: {pid}\n  title: {title}\n  description: {desc}")

                prompt = (
                    "Extract technical and professional skills explicitly mentioned in each job posting below.\n\n"
                    + "\n".join(lines)
                )
                result = structured_llm.invoke(
                    [
                        SystemMessage(content=SKILL_EXTRACTION_SYSTEM_PROMPT),
                        HumanMessage(content=prompt),
                    ]
                )
                if isinstance(result, BatchSkillExtractionOutput):
                    for item in result.extractions:
                        pid = str(item.posting_id)
                        if pid not in posting_skills:
                            posting_skills[pid] = set()
                        for raw_skill in item.skills:
                            norm = normalize_skill_name(raw_skill)
                            if norm:
                                posting_skills[pid].add(norm)
            if gemini_succeeded:
                return posting_skills, True, None
        except Exception as exc:
            logger.warning("Gemini skill extraction failed; falling back to pattern matching: %s", exc)
            warning = f"Gemini semantic skill extraction failed ({exc}); used deterministic keyword matching."
    else:
        warning = "Gemini API unavailable for semantic skill extraction; used deterministic keyword matching."

    # Deterministic fallback when Gemini is unavailable
    for p in postings:
        pid = str(p.get("id") or "")
        if not pid:
            continue
        text = f"{p.get('title') or ''} {p.get('description') or ''}"
        posting_skills[pid] = _fallback_extract_skills_from_text(text)

    return posting_skills, False, warning


def _skill_confidence(count: int, total_postings: int) -> ConfidenceLevel:
    if total_postings <= 0:
        return "Low"
    ratio = count / total_postings
    if count >= 10 or (total_postings >= 15 and ratio >= 0.35):
        return "High"
    if count >= 4 or ratio >= 0.15:
        return "Medium"
    return "Low"


def aggregate_skill_counts(
    posting_skills: Dict[str, Set[str]],
    total_unique_postings: int,
    top_n: int = 20,
) -> List[SkillInsight]:
    """Aggregate skill counts ensuring each skill is counted at most once per unique posting."""
    if total_unique_postings <= 0:
        return []

    skill_to_postings: Dict[str, Set[str]] = defaultdict(set)
    for pid, skills in posting_skills.items():
        for raw_skill in skills:
            norm = normalize_skill_name(raw_skill)
            if norm:
                skill_to_postings[norm].add(pid)

    insights: List[SkillInsight] = []
    for skill, pids in skill_to_postings.items():
        count = len(pids)
        pct = round((count / total_unique_postings) * 100.0, 1)
        insights.append(
            SkillInsight(
                skill=skill,
                posting_count=count,
                percentage=min(100.0, pct),
                confidence=_skill_confidence(count, total_unique_postings),
            )
        )

    insights.sort(key=lambda s: (-s.posting_count, s.skill.lower()))
    return insights[:top_n]
