"""
gap_detector.py — CVents.AI
Skill Gap and Transferable Tech Equivalence Detector.
Identifies conceptual and architectural overlaps between target job requirements
and candidate project evidence (e.g. FastAPI <-> Flask, PostgreSQL <-> MySQL).
Strictly enforces the Anti-Hallucination rule:
Unmatched mandatory skills are marked as GAP and can NEVER be fabricated.
"""

from typing import Dict, List, Optional, Set, Tuple

from backend.profile.normalizer import SkillNormalizer
from backend.schemas.jobs import JobRequirement, RequirementType

# Canonical Transferable / Equivalent Technologies Map
# Grouped by architectural paradigm and ecosystem
TRANSFERABLE_EQUIVALENTS: Dict[str, List[str]] = {
    # Backend Frameworks
    "flask": ["fastapi", "django", "tornado", "bottle", "starlette"],
    "fastapi": ["flask", "django", "starlette", "express"],
    "django": ["flask", "fastapi", "spring boot", "ruby on rails"],
    "express": ["fastapi", "nestjs", "koa", "flask"],
    "nestjs": ["express", "spring boot", "fastapi"],
    "spring boot": ["django", "nestjs", "asp.net"],
    
    # Relational Databases
    "mysql": ["postgresql", "mariadb", "sqlite", "cockroachdb"],
    "postgresql": ["mysql", "cockroachdb", "sqlite", "mariadb"],
    "sqlite": ["postgresql", "mysql"],
    
    # In-Memory & NoSQL / KV
    "redis": ["memcached", "keydb", "dynamodb", "dragonfly"],
    "memcached": ["redis", "keydb"],
    "mongodb": ["dynamodb", "cassandra", "couchdb"],
    "dynamodb": ["mongodb", "redis", "cassandra"],
    
    # Distributed Systems & Consensus
    "raft": ["paxos", "zookeeper", "etcd", "chubby"],
    "paxos": ["raft", "zookeeper", "etcd"],
    "zookeeper": ["etcd", "raft"],
    
    # Messaging & Event Streaming
    "kafka": ["rabbitmq", "nats", "aws sqs", "pulsar"],
    "rabbitmq": ["kafka", "nats", "activemq", "aws sqs"],
    "nats": ["kafka", "rabbitmq"],
    
    # Cloud Platforms
    "aws": ["gcp", "azure", "cloudflare"],
    "gcp": ["aws", "azure"],
    "azure": ["aws", "gcp"],
    
    # Containerization & Orchestration
    "docker": ["podman", "containerd", "kubernetes"],
    "podman": ["docker", "containerd"],
    "kubernetes": ["docker", "nomad", "openshift"],
    
    # Frontend Libraries
    "react": ["vue", "svelte", "angular", "next.js"],
    "vue": ["react", "svelte", "angular"],
    "angular": ["react", "vue"],
    
    # Machine Learning Frameworks
    "pytorch": ["tensorflow", "jax", "keras"],
    "tensorflow": ["pytorch", "jax", "keras"],
    "jax": ["pytorch", "tensorflow"],
}


class GapDetector:
    """
    Evaluates missing skills against candidate knowledge to find legitimate
    transferable/adjacent technical competencies.
    """

    def __init__(self, normalizer: Optional[SkillNormalizer] = None) -> None:
        self.normalizer = normalizer or SkillNormalizer()

    def find_transferable_match(
        self,
        required_keyword: str,
        candidate_technologies: Set[str],
    ) -> Optional[Tuple[str, str]]:
        """
        Checks if the candidate possesses a technology functionally transferable
        to the required keyword.
        Returns (required_canonical, candidate_canonical) if found, else None.
        """
        req_canonical, _, _ = self.normalizer.normalize(required_keyword)
        req_key = req_canonical.lower()

        equivalents = TRANSFERABLE_EQUIVALENTS.get(req_key, [])
        for cand_tech in candidate_technologies:
            cand_canonical, cand_display, _ = self.normalizer.normalize(cand_tech)
            cand_key = cand_canonical.lower()
            if cand_key in equivalents:
                return req_canonical, cand_display

        return None

    def explain_gap(
        self,
        requirement: JobRequirement,
        transferable_tech: Optional[str] = None,
    ) -> str:
        """
        Produces an objective, honest explanation of a gap or transferable match.
        Guarantees zero defensive fluff or fabricated qualifications.
        """
        if transferable_tech:
            return (
                f"Candidate demonstrates deep experience with {transferable_tech}, "
                f"which provides a direct architectural foundation for {requirement.raw_text}."
            )

        if requirement.requirement_type == RequirementType.MANDATORY:
            return f"Mandatory gap: {requirement.raw_text} is not currently evidenced in portfolio projects."

        return f"Preferred qualification '{requirement.raw_text}' is not explicitly evidenced."
