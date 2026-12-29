#!/usr/bin/env python3
import json
import requests
from typing import List, Dict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

@dataclass
class KnownVulnerability:
    cwe_id: str
    vuln_type: str
    endpoint: str
    payload: str
    expected_contains: str
    severity: int

@dataclass
class TestResult:
    cwe_id: str
    found: bool
    response_time_ms: float
    evidence: str

class ValidationHarness:
    KNOWN_VULNS = [
        KnownVulnerability('CWE-79', 'XSS', '/vulnerabilities/xss_r/?name=', '<script>alert(1)</script>', '<script>alert(1)</script>', 7),
        KnownVulnerability('CWE-89', 'SQLi', '/vulnerabilities/sqli/?id=', "' OR '1'='1", 'Surname:', 9)
    ]
    
    def __init__(self, target_url='http://localhost:8080'):
        self.target_url = target_url.rstrip('/')
        self.results: List[TestResult] = []

    def run_all_tests(self):
        print(f'\n🧪 Validando alvo: {self.target_url}')
        for vuln in self.KNOWN_VULNS:
            url = f'{self.target_url}{vuln.endpoint}{vuln.payload}'
            start = datetime.now()
            try:
                resp = requests.get(url, timeout=5)
                elapsed = (datetime.now() - start).total_seconds() * 1000
                found = vuln.expected_contains.lower() in resp.text.lower()
                self.results.append(TestResult(vuln.cwe_id, found, elapsed, resp.text[:100] if found else ''))
                status = '✅' if found else '❌'
                print(f'{status} {vuln.cwe_id} ({vuln.vuln_type}) - {elapsed:.0f}ms')
            except Exception as e:
                self.results.append(TestResult(vuln.cwe_id, False, 0, str(e)))
                print(f'❌ {vuln.cwe_id} - Erro: {e}')
        
        total = len(self.results)
        hits = sum(1 for r in self.results if r.found)
        print(f'\n📊 Resultado: {hits}/{total} vulnerabilidades confirmadas.')
        return {'precision': hits/total if total > 0 else 0}

if __name__ == '__main__':
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8080'
    harness = ValidationHarness(target)
    harness.run_all_tests()
