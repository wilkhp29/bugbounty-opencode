
from dataclasses import dataclass, field
from typing import List, Optional
import hashlib
import json
import os
from datetime import datetime, timezone

@dataclass
class VulnerabilityNode:
    cve_id: Optional[str]
    vuln_type: str
    severity: int
    endpoint: str
    payload: str
    evidence: str
    chainable_to: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class AttackChain:
    nodes: List[VulnerabilityNode]
    impact_score: float
    proof_of_concept: str
    mitigation_priority: int
    chain_id: str = ''
    
    def __post_init__(self):
        if not self.chain_id:
            chain_data = ''.join([n.endpoint + n.vuln_type for n in self.nodes])
            self.chain_id = hashlib.sha256(chain_data.encode()).hexdigest()[:12]

class ChainValidator:
    CHAIN_RULES = {
        'XSS': ['CSRF', 'Session Hijacking', 'Credential Theft'],
        'IDOR': ['Data Exfiltration', 'Privilege Escalation'],
        'SSRF': ['Internal Service Discovery', 'Cloud Metadata Access'],
        'SQLi': ['Data Breach', 'RCE via UDF'],
        'File Upload': ['Web Shell', 'Path Traversal']
    }
    
    def validate_chain(self, findings: List[VulnerabilityNode]) -> List[AttackChain]:
        chains = []
        for start_node in findings:
            if start_node.vuln_type not in self.CHAIN_RULES:
                continue
            possible_chains = self._build_chains(start_node, findings, max_depth=4)
            chains.extend(possible_chains)
        return sorted(chains, key=lambda c: c.impact_score, reverse=True)
    
    def _build_chains(self, start, all_nodes, max_depth=4):
        chains = []
        visited_ids = set()
        queue = [(start, [start])]
        while queue:
            current, path = queue.pop(0)
            if len(path) >= max_depth:
                chains.append(self._score_chain(path))
                continue
            next_types = self.CHAIN_RULES.get(current.vuln_type, [])
            for node in all_nodes:
                node_id = id(node)
                if node.vuln_type in next_types and node_id not in visited_ids:
                    visited_ids.add(node_id)
                    new_path = path + [node]
                    if len(new_path) >= 2:
                        chains.append(self._score_chain(new_path))
                    if len(new_path) < max_depth:
                        queue.append((node, new_path))
        return chains
    
    def _score_chain(self, path):
        if not path: return None
        avg_severity = sum(n.severity for n in path) / len(path)
        length_bonus = min(len(path) * 0.8, 3.0)
        impact = min(avg_severity + length_bonus, 10.0)
        poc = f'Cadeia: {' -> '.join([n.vuln_type for n in path])}'
        return AttackChain(nodes=path, impact_score=round(impact, 2), proof_of_concept=poc, mitigation_priority=len(path))

if __name__ == '__main__':
    validator = ChainValidator()
    test_findings = [
        VulnerabilityNode(cve_id=None, vuln_type='IDOR', severity=7, endpoint='/api/user/1', payload='GET /api/user/2', evidence='Acesso indevido'),
        VulnerabilityNode(cve_id=None, vuln_type='Data Exfiltration', severity=8, endpoint='/export', payload='GET /export/all', evidence='Dump de dados')
    ]
    chains = validator.validate_chain(test_findings)
    print(f'Cadeias encontradas: {len(chains)}')
    if chains:
        print(f'Maior impacto: {chains[0].impact_score}')
        print(f'Sequência: {chains[0].proof_of_concept}')
