"""
Validador de cadeias de vulnerabilidade.
Não apenas encontra bugs, mas prova exploração encadeada.
"""

from dataclasses import dataclass
from typing import List, Optional
import sqlite3

@dataclass
class VulnerabilityNode:
    cve_id: Optional[str]
    type: str  # XSS, SQLi, IDOR, SSRF, etc
    severity: int  # 1-10
    endpoint: str
    payload: str
    evidence: str
    chainable_to: List[str]  # Tipos de vuln que podem ser encadeadas

@dataclass 
class AttackChain:
    nodes: List[VulnerabilityNode]
    impact_score: float
    proof_of_concept: str
    mitigation_priority: int

class ChainValidator:
    """
    Valida se vulnerabilidades isoladas formam cadeias exploráveis.
    """
    
    CHAIN_RULES = {
        "XSS": ["CSRF", "Session Hijacking", "Credential Theft"],
        "IDOR": ["Data Exfiltration", "Privilege Escalation"],
        "SSRF": ["Internal Service Discovery", "Cloud Metadata Access"],
        "SQLi": ["Data Breach", "RCE via UDF"],
        "File Upload": ["Web Shell", "Path Traversal"]
    }
    
    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path)
        
    def validate_chain(self, findings: List[VulnerabilityNode]) -> List[AttackChain]:
        """
        Recebe achados isolados e retorna cadeias válidas.
        """
        chains = []
        
        for start_node in findings:
            if start_node.type not in self.CHAIN_RULES:
                continue
                
            possible_chains = self._build_chains(start_node, findings)
            chains.extend(possible_chains)
            
        return sorted(chains, key=lambda c: c.impact_score, reverse=True)
    
    def _build_chains(self, start: VulnerabilityNode, all_nodes: List[VulnerabilityNode]) -> List[AttackChain]:
        """Constrói cadeias usando BFS limitado."""
        chains = []
        visited = set()
        queue = [(start, [start])]
        
        while queue:
            current, path = queue.pop(0)
            
            if len(path) >= 4:  # Limite de profundidade
                chains.append(self._score_chain(path))
                continue
                
            next_types = self.CHAIN_RULES.get(current.type, [])
            
            for node in all_nodes:
                if node.type in next_types and id(node) not in visited:
                    visited.add(id(node))
                    queue.append((node, path + [node]))
                    
        return chains
    
    def _score_chain(self, path: List[VulnerabilityNode]) -> AttackChain:
        """Calcula score baseado em severidade e probabilidade de sucesso."""
        base_score = sum(n.severity for n in path) / len(path)
        length_bonus = len(path) * 0.5
        impact = min(base_score + length_bonus, 10.0)
        
        poc = self._generate_poc(path)
        
        return AttackChain(
            nodes=path,
            impact_score=impact,
            proof_of_concept=poc,
            mitigation_priority=len(path)
        )
