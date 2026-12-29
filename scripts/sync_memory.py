#!/usr/bin/env python3
import sqlite3
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

def get_notebook_db_path():
    home = Path.home()
    path = home / '.local' / 'share' / 'dany' / 'notes' / 'notes.sqlite3'
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)

def save_to_notebook(findings, notebook_db):
    try:
        conn = sqlite3.connect(notebook_db)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                checksum TEXT UNIQUE,
                created_at TEXT NOT NULL
            )
        ''')
        
        saved_count = 0
        for finding in findings:
            content = finding.get('content', '')
            if not content: continue
            
            checksum = hashlib.sha256(content.encode('utf-8')).hexdigest()
            timestamp = finding.get('timestamp', datetime.now(timezone.utc).isoformat())
            
            cursor.execute('SELECT id FROM notes WHERE checksum = ?', (checksum,))
            if cursor.fetchone(): continue
            
            title = f"Vuln-{datetime.now().strftime('%Y%m%d%H%M')}"
            cursor.execute('''
                INSERT INTO notes (title, body, checksum, created_at)
                VALUES (?, ?, ?, ?)
            ''', (title, content, checksum, timestamp))
            saved_count += 1
        
        conn.commit()
        conn.close()
        print(f'✅ {saved_count} achados sincronizados no caderno.')
    except Exception as e:
        print(f'❌ Erro na sincronização: {e}')

if __name__ == '__main__':
    # Simulação de achados para teste
    test_findings = [
        {'content': 'CONFIRMED VULN: XSS em /search', 'timestamp': datetime.now(timezone.utc).isoformat()},
        {'content': 'CONFIRMED VULN: IDOR em /api/user', 'timestamp': datetime.now(timezone.utc).isoformat()}
    ]
    
    db_path = get_notebook_db_path()
    print(f'📂 Banco de notas: {db_path}')
    save_to_notebook(test_findings, db_path)
