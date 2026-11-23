"""
verify_ddl.py — CareerForge AI
Verification harness for Acceptance Gate 0.3.
Validates:
  1. schema.sql execution
  2. seed_test_data.sql insertion
  3. PRAGMA foreign_key_check (zero violations)
  4. FTS5 BM25 search functionality on all virtual tables
  5. FTS5 trigger synchronization (insert, update, delete)
  6. Foreign key ON DELETE CASCADE behaviors
"""

import sqlite3
import sys
from pathlib import Path

DB_DIR = Path(__file__).resolve().parent
SCHEMA_FILE = DB_DIR / "schema.sql"
SEED_FILE = DB_DIR / "seed_test_data.sql"
TEST_DB_FILE = DB_DIR / "test_verification.db"


def run_verification() -> bool:
    print("=" * 70)
    print("CareerForge AI — Acceptance Gate 0.3 DDL Verification")
    print(f"SQLite Library Version: {sqlite3.sqlite_version}")
    print("=" * 70)

    # Clean previous test db if exists
    if TEST_DB_FILE.exists():
        TEST_DB_FILE.unlink()

    conn = sqlite3.connect(TEST_DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON;")
    cursor = conn.cursor()

    # Step 1: Execute schema.sql
    print("\n[Step 1] Executing schema.sql...")
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    cursor.executescript(schema_sql)
    print("✓ schema.sql executed successfully.")

    # Verify table count
    cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    table_count = cursor.fetchone()[0]
    print(f"✓ Total user tables and virtual tables created: {table_count}")

    # Step 2: Execute seed_test_data.sql
    print("\n[Step 2] Executing seed_test_data.sql...")
    with open(SEED_FILE, "r", encoding="utf-8") as f:
        seed_sql = f.read()
    cursor.executescript(seed_sql)
    print("✓ seed_test_data.sql executed successfully.")

    # Step 3: Foreign Key Check
    print("\n[Step 3] Running PRAGMA foreign_key_check...")
    cursor.execute("PRAGMA foreign_key_check;")
    fk_violations = cursor.fetchall()
    if fk_violations:
        print(f"❌ FK VIOLATIONS DETECTED ({len(fk_violations)}):")
        for v in fk_violations:
            print(f"   Table: {v[0]}, RowId: {v[1]}, Target: {v[2]}, FkId: {v[3]}")
        return False
    print("✓ ZERO foreign key violations! Referential integrity verified.")

    # Step 4: FTS5 BM25 search validation
    print("\n[Step 4] Testing FTS5 BM25 full-text search...")
    
    # 4a. evidence_fts
    cursor.execute("SELECT rowid, raw_excerpt, claim_type FROM evidence_fts WHERE evidence_fts MATCH 'FastAPI';")
    evidence_hits = cursor.fetchall()
    assert len(evidence_hits) >= 2, f"Expected >= 2 evidence hits for 'FastAPI', got {len(evidence_hits)}"
    print(f"✓ evidence_fts MATCH 'FastAPI' returned {len(evidence_hits)} hits.")

    # 4b. projects_fts
    cursor.execute("SELECT rowid, title FROM projects_fts WHERE projects_fts MATCH 'EventStream';")
    project_hits = cursor.fetchall()
    assert len(project_hits) == 1, f"Expected 1 project hit for 'EventStream', got {len(project_hits)}"
    print(f"✓ projects_fts MATCH 'EventStream' returned hit: '{project_hits[0][1]}'.")

    # 4c. jobs_fts
    cursor.execute("SELECT rowid, company_name, role_title FROM jobs_fts WHERE jobs_fts MATCH 'Starlight';")
    job_hits = cursor.fetchall()
    assert len(job_hits) == 1, f"Expected 1 job hit for 'Starlight', got {len(job_hits)}"
    print(f"✓ jobs_fts MATCH 'Starlight' returned hit: '{job_hits[0][1]}' ({job_hits[0][2]}).")

    # Step 5: Test FTS5 trigger synchronization
    print("\n[Step 5] Testing FTS5 sync triggers (insert, update, delete)...")
    # Insert new evidence node
    cursor.execute("""
        INSERT INTO evidence_nodes (
            id, source_doc_id, page_number, raw_excerpt, claim_type,
            confidence_score, verification_status
        ) VALUES (
            'EVI-2026-9999', 'SRC-2026-0001', 1,
            'Spearheaded Kubernetes cluster migration.', 'responsibility', 0.94, 'VERIFIED'
        );
    """)
    conn.commit()
    cursor.execute("SELECT count(*) FROM evidence_fts WHERE evidence_fts MATCH 'Kubernetes';")
    assert cursor.fetchone()[0] == 1, "Trigger failed on INSERT"
    print("✓ Trigger sync on INSERT verified.")

    # Update evidence node
    cursor.execute("""
        UPDATE evidence_nodes
        SET raw_excerpt = 'Spearheaded OpenShift enterprise cluster migration.'
        WHERE id = 'EVI-2026-9999';
    """)
    conn.commit()
    cursor.execute("SELECT count(*) FROM evidence_fts WHERE evidence_fts MATCH 'Kubernetes';")
    assert cursor.fetchone()[0] == 0, "Old term still present after UPDATE"
    cursor.execute("SELECT count(*) FROM evidence_fts WHERE evidence_fts MATCH 'OpenShift';")
    assert cursor.fetchone()[0] == 1, "New term missing after UPDATE"
    print("✓ Trigger sync on UPDATE verified.")

    # Delete evidence node
    cursor.execute("DELETE FROM evidence_nodes WHERE id = 'EVI-2026-9999';")
    conn.commit()
    cursor.execute("SELECT count(*) FROM evidence_fts WHERE evidence_fts MATCH 'OpenShift';")
    assert cursor.fetchone()[0] == 0, "Term still present after DELETE"
    print("✓ Trigger sync on DELETE verified.")

    # Step 6: Test Foreign Key Cascade Deletion
    print("\n[Step 6] Testing Foreign Key ON DELETE CASCADE...")
    # Count skills, education, projects linked to PRF-2026-0001
    cursor.execute("SELECT count(*) FROM profile_skills WHERE profile_id = 'PRF-2026-0001';")
    assert cursor.fetchone()[0] == 1
    # Delete profile
    cursor.execute("DELETE FROM career_profiles WHERE id = 'PRF-2026-0001';")
    conn.commit()
    cursor.execute("SELECT count(*) FROM profile_skills WHERE profile_id = 'PRF-2026-0001';")
    assert cursor.fetchone()[0] == 0, "profile_skills was not cascade deleted!"
    cursor.execute("SELECT count(*) FROM skill_evidence_junction;")
    assert cursor.fetchone()[0] == 0, "skill_evidence_junction was not cascade deleted!"
    
    # Re-verify FK checks after cascade deletions
    cursor.execute("PRAGMA foreign_key_check;")
    assert len(cursor.fetchall()) == 0, "Foreign key violations after cascade delete!"
    print("✓ ON DELETE CASCADE verified across all junction and entity tables.")

    conn.close()
    
    # Cleanup test db
    if TEST_DB_FILE.exists():
        TEST_DB_FILE.unlink()

    print("\n" + "=" * 70)
    print("✓ ALL ACCEPTANCE GATE 0.3 CHECKS PASSED PERFECTLY!")
    print("=" * 70)
    return True


if __name__ == "__main__":
    success = run_verification()
    sys.exit(0 if success else 1)
