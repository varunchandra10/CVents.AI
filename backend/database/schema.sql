-- ============================================================================
-- CareerForge AI — Full Database Schema (DDL)
-- Target: SQLite 3.45+ (WAL mode, Foreign Keys ON, FTS5)
-- Description: Complete relational schema, FTS5 virtual tables, sync triggers,
--              and indexes for local-first career intelligence.
-- ============================================================================

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA synchronous = NORMAL;

-- ============================================================================
-- 1. SOURCE DOCUMENTS & INGESTION
-- ============================================================================

CREATE TABLE IF NOT EXISTS source_documents (
    id                      TEXT PRIMARY KEY,  -- SRC-YYYY-NNNN
    file_name               TEXT NOT NULL,
    file_path               TEXT NOT NULL,
    file_type               TEXT NOT NULL CHECK(file_type IN ('pdf', 'docx', 'markdown', 'txt', 'image')),
    file_size_bytes         INTEGER NOT NULL CHECK(file_size_bytes > 0 AND file_size_bytes <= 52428800), -- 50 MB
    sha256_hash             TEXT NOT NULL UNIQUE,
    ingestion_status        TEXT NOT NULL CHECK(ingestion_status IN (
                                'pending', 'sanitizing', 'extracting', 'completed',
                                'needs_review', 'rejected', 'failed', 'duplicate'
                            )),
    rejection_reason        TEXT CHECK(rejection_reason IS NULL OR rejection_reason IN (
                                'magic_byte_mismatch', 'active_content_detected', 'decompression_bomb',
                                'path_traversal', 'file_too_large', 'unsupported_format',
                                'injection_suspected', 'corrupt_file'
                            )),
    page_count              INTEGER CHECK(page_count IS NULL OR page_count >= 1),
    extracted_text          TEXT NOT NULL DEFAULT '',
    extracted_text_length   INTEGER NOT NULL DEFAULT 0 CHECK(extracted_text_length >= 0),
    ocr_applied             INTEGER NOT NULL DEFAULT 0 CHECK(ocr_applied IN (0, 1)),
    ingested_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    extraction_completed_at DATETIME
);

CREATE INDEX IF NOT EXISTS idx_source_docs_hash ON source_documents(sha256_hash);
CREATE INDEX IF NOT EXISTS idx_source_docs_status ON source_documents(ingestion_status);

-- ============================================================================
-- 2. EVIDENCE NODES (Atomic Claims)
-- ============================================================================

CREATE TABLE IF NOT EXISTS evidence_nodes (
    id                  TEXT PRIMARY KEY,  -- EVI-YYYY-NNNN
    source_doc_id       TEXT NOT NULL REFERENCES source_documents(id) ON DELETE CASCADE,
    page_number         INTEGER CHECK(page_number IS NULL OR page_number >= 1),
    raw_excerpt         TEXT NOT NULL,
    claim_type          TEXT NOT NULL CHECK(claim_type IN (
                            'tool', 'responsibility', 'metric', 'role', 'degree',
                            'certification', 'publication', 'skill_concept', 'date',
                            'achievement', 'contribution', 'other'
                        )),
    confidence_score    REAL NOT NULL CHECK(confidence_score >= 0.0 AND confidence_score <= 1.0),
    verification_status TEXT NOT NULL CHECK(verification_status IN (
                            'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                        )),
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at         DATETIME
);

CREATE INDEX IF NOT EXISTS idx_evidence_source ON evidence_nodes(source_doc_id);
CREATE INDEX IF NOT EXISTS idx_evidence_status ON evidence_nodes(verification_status);
CREATE INDEX IF NOT EXISTS idx_evidence_claim_type ON evidence_nodes(claim_type);

-- FTS5 Full-Text Search Virtual Table for Evidence
CREATE VIRTUAL TABLE IF NOT EXISTS evidence_fts USING fts5(
    raw_excerpt,
    claim_type,
    content='evidence_nodes',
    content_rowid='rowid',
    tokenize='porter unicode61'
);

-- Triggers to synchronize evidence_fts
CREATE TRIGGER IF NOT EXISTS trg_evidence_fts_insert AFTER INSERT ON evidence_nodes BEGIN
    INSERT INTO evidence_fts(rowid, raw_excerpt, claim_type)
    VALUES (new.rowid, new.raw_excerpt, new.claim_type);
END;

CREATE TRIGGER IF NOT EXISTS trg_evidence_fts_delete AFTER DELETE ON evidence_nodes BEGIN
    INSERT INTO evidence_fts(evidence_fts, rowid, raw_excerpt, claim_type)
    VALUES ('delete', old.rowid, old.raw_excerpt, old.claim_type);
END;

CREATE TRIGGER IF NOT EXISTS trg_evidence_fts_update AFTER UPDATE ON evidence_nodes BEGIN
    INSERT INTO evidence_fts(evidence_fts, rowid, raw_excerpt, claim_type)
    VALUES ('delete', old.rowid, old.raw_excerpt, old.claim_type);
    INSERT INTO evidence_fts(rowid, raw_excerpt, claim_type)
    VALUES (new.rowid, new.raw_excerpt, new.claim_type);
END;

-- ============================================================================
-- 3. CAREER PROFILE & ENTITIES
-- ============================================================================

CREATE TABLE IF NOT EXISTS career_profiles (
    id                  TEXT PRIMARY KEY,  -- PRF-YYYY-NNNN
    profile_revision    INTEGER NOT NULL DEFAULT 1 CHECK(profile_revision >= 1),
    career_level        TEXT NOT NULL CHECK(career_level IN (
                            'student', 'recent_graduate', 'early_career', 'mid_career'
                        )),
    full_name           TEXT NOT NULL,
    email               TEXT NOT NULL,
    phone               TEXT,
    location_city       TEXT,
    location_country    TEXT,
    linkedin_url        TEXT,
    github_url          TEXT,
    portfolio_url       TEXT,
    career_objective    TEXT,
    target_roles        TEXT NOT NULL DEFAULT '[]', -- JSON array of strings
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_modified_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profile_sources (
    profile_id          TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    source_doc_id       TEXT NOT NULL REFERENCES source_documents(id) ON DELETE CASCADE,
    PRIMARY KEY (profile_id, source_doc_id)
);

-- Profile Skills
CREATE TABLE IF NOT EXISTS profile_skills (
    id                  TEXT PRIMARY KEY,  -- SKL-YYYY-NNNN
    profile_id          TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    canonical_name      TEXT NOT NULL,
    display_name        TEXT NOT NULL,
    category            TEXT NOT NULL CHECK(category IN (
                            'programming_language', 'framework_library', 'database',
                            'cloud_devops', 'machine_learning', 'data_engineering',
                            'tools_platforms', 'soft_skill', 'domain_knowledge', 'other'
                        )),
    proficiency         TEXT CHECK(proficiency IS NULL OR proficiency IN (
                            'beginner', 'intermediate', 'proficient', 'expert'
                        )),
    years_experience    REAL CHECK(years_experience IS NULL OR (years_experience >= 0.0 AND years_experience <= 50.0)),
    verification_status TEXT NOT NULL CHECK(verification_status IN (
                            'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                        )),
    is_user_confirmed   INTEGER NOT NULL DEFAULT 0 CHECK(is_user_confirmed IN (0, 1)),
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_verified_at    DATETIME
);

CREATE INDEX IF NOT EXISTS idx_skills_profile ON profile_skills(profile_id);
CREATE INDEX IF NOT EXISTS idx_skills_canonical ON profile_skills(canonical_name);

CREATE TABLE IF NOT EXISTS skill_evidence_junction (
    skill_id            TEXT NOT NULL REFERENCES profile_skills(id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    PRIMARY KEY (skill_id, evidence_id)
);

-- Profile Education
CREATE TABLE IF NOT EXISTS profile_education (
    id                      TEXT PRIMARY KEY,  -- EDU-YYYY-NNNN
    profile_id              TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    degree                  TEXT NOT NULL,
    specialization          TEXT,
    institution             TEXT NOT NULL,
    institution_location    TEXT,
    start_date              DATE NOT NULL,
    end_date                DATE,
    status                  TEXT NOT NULL CHECK(status IN ('in_progress', 'completed', 'deferred', 'dropped')),
    cgpa                    REAL CHECK(cgpa IS NULL OR (cgpa >= 0.0 AND cgpa <= 10.0)),
    cgpa_scale              REAL NOT NULL DEFAULT 10.0 CHECK(cgpa_scale >= 4.0 AND cgpa_scale <= 10.0),
    relevant_coursework     TEXT NOT NULL DEFAULT '[]', -- JSON array
    verification_status     TEXT NOT NULL CHECK(verification_status IN (
                                'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                            ))
);

CREATE TABLE IF NOT EXISTS education_evidence_junction (
    education_id        TEXT NOT NULL REFERENCES profile_education(id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    PRIMARY KEY (education_id, evidence_id)
);

-- Profile Projects
CREATE TABLE IF NOT EXISTS profile_projects (
    id                      TEXT PRIMARY KEY,  -- PRJ-YYYY-NNNN
    profile_id              TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    title                   TEXT NOT NULL,
    category                TEXT NOT NULL CHECK(category IN (
                                'web_development', 'machine_learning', 'data_engineering',
                                'systems', 'mobile', 'research', 'open_source', 'academic', 'other'
                            )),
    problem_statement       TEXT,
    technical_approach      TEXT,
    architecture_summary    TEXT,
    role_description        TEXT, -- Narrative for full-text search
    individual_contribution TEXT,
    team_size               INTEGER CHECK(team_size IS NULL OR team_size >= 1),
    is_team_project         INTEGER NOT NULL DEFAULT 0 CHECK(is_team_project IN (0, 1)),
    challenges              TEXT,
    outcomes                TEXT,
    repo_url                TEXT,
    demo_url                TEXT,
    start_date              DATE,
    end_date                DATE,
    is_ongoing              INTEGER NOT NULL DEFAULT 0 CHECK(is_ongoing IN (0, 1)),
    verification_status     TEXT NOT NULL CHECK(verification_status IN (
                                'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                            ))
);

CREATE TABLE IF NOT EXISTS project_evidence_junction (
    project_id          TEXT NOT NULL REFERENCES profile_projects(id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    PRIMARY KEY (project_id, evidence_id)
);

-- Project Bullets
CREATE TABLE IF NOT EXISTS project_bullets (
    id                  TEXT PRIMARY KEY,  -- BLT-YYYY-NNNN
    project_id          TEXT NOT NULL REFERENCES profile_projects(id) ON DELETE CASCADE,
    text                TEXT NOT NULL,
    primary_evidence_id TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    action_verb         TEXT NOT NULL,
    contains_metric     INTEGER NOT NULL DEFAULT 0 CHECK(contains_metric IN (0, 1)),
    metric_value        TEXT,
    metric_evidence_id  TEXT REFERENCES evidence_nodes(id) ON DELETE SET NULL,
    entailment_score    REAL CHECK(entailment_score IS NULL OR (entailment_score >= 0.0 AND entailment_score <= 1.0))
);

-- FTS5 Virtual Table for Projects
CREATE VIRTUAL TABLE IF NOT EXISTS projects_fts USING fts5(
    title,
    role_description,
    individual_contribution,
    content='profile_projects',
    content_rowid='rowid',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS trg_projects_fts_insert AFTER INSERT ON profile_projects BEGIN
    INSERT INTO projects_fts(rowid, title, role_description, individual_contribution)
    VALUES (new.rowid, new.title, coalesce(new.role_description, ''), coalesce(new.individual_contribution, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_fts_delete AFTER DELETE ON profile_projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, title, role_description, individual_contribution)
    VALUES ('delete', old.rowid, old.title, coalesce(old.role_description, ''), coalesce(old.individual_contribution, ''));
END;

CREATE TRIGGER IF NOT EXISTS trg_projects_fts_update AFTER UPDATE ON profile_projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, title, role_description, individual_contribution)
    VALUES ('delete', old.rowid, old.title, coalesce(old.role_description, ''), coalesce(old.individual_contribution, ''));
    INSERT INTO projects_fts(rowid, title, role_description, individual_contribution)
    VALUES (new.rowid, new.title, coalesce(new.role_description, ''), coalesce(new.individual_contribution, ''));
END;

-- Profile Experience
CREATE TABLE IF NOT EXISTS profile_experience (
    id                  TEXT PRIMARY KEY,  -- EXP-YYYY-NNNN
    profile_id          TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    organization        TEXT NOT NULL,
    role_title          TEXT NOT NULL,
    employment_type     TEXT NOT NULL CHECK(employment_type IN (
                            'full_time', 'part_time', 'internship', 'contract',
                            'freelance', 'research', 'volunteer'
                        )),
    location            TEXT,
    is_remote           INTEGER NOT NULL DEFAULT 0 CHECK(is_remote IN (0, 1)),
    start_date          DATE NOT NULL,
    end_date            DATE,
    is_current          INTEGER NOT NULL DEFAULT 0 CHECK(is_current IN (0, 1)),
    responsibilities    TEXT NOT NULL DEFAULT '[]', -- JSON array
    achievements        TEXT NOT NULL DEFAULT '[]', -- JSON array
    technologies_used   TEXT NOT NULL DEFAULT '[]', -- JSON array
    verification_status TEXT NOT NULL CHECK(verification_status IN (
                            'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                        ))
);

CREATE TABLE IF NOT EXISTS experience_evidence_junction (
    experience_id       TEXT NOT NULL REFERENCES profile_experience(id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    PRIMARY KEY (experience_id, evidence_id)
);

-- Profile Research
CREATE TABLE IF NOT EXISTS profile_research (
    id                      TEXT PRIMARY KEY,  -- RSH-YYYY-NNNN
    profile_id              TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    title                   TEXT NOT NULL,
    research_area           TEXT NOT NULL,
    abstract_summary        TEXT,
    individual_contribution TEXT,
    co_authors              TEXT NOT NULL DEFAULT '[]', -- JSON array
    status                  TEXT NOT NULL CHECK(status IN (
                                'in_preparation', 'submitted', 'under_review',
                                'accepted', 'published', 'rejected'
                            )),
    venue_name              TEXT,
    venue_year              INTEGER CHECK(venue_year IS NULL OR (venue_year >= 1990 AND venue_year <= 2100)),
    doi                     TEXT,
    arxiv_url               TEXT,
    verification_status     TEXT NOT NULL CHECK(verification_status IN (
                                'VERIFIED', 'USER_CONFIRMED', 'NEEDS_REVIEW', 'REJECTED'
                            ))
);

CREATE TABLE IF NOT EXISTS research_evidence_junction (
    research_id         TEXT NOT NULL REFERENCES profile_research(id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL REFERENCES evidence_nodes(id) ON DELETE CASCADE,
    PRIMARY KEY (research_id, evidence_id)
);

-- ============================================================================
-- 4. JOB DESCRIPTIONS & INTELLIGENCE
-- ============================================================================

CREATE TABLE IF NOT EXISTS job_descriptions (
    id                          TEXT PRIMARY KEY,  -- JOB-YYYY-NNNN
    company_name                TEXT NOT NULL,
    role_title                  TEXT NOT NULL,
    location                    TEXT,
    is_remote                   INTEGER NOT NULL DEFAULT 0 CHECK(is_remote IN (0, 1)),
    raw_text                    TEXT NOT NULL,
    sha256_hash                 TEXT NOT NULL UNIQUE,
    source_file_path            TEXT,
    analysis_status             TEXT NOT NULL CHECK(analysis_status IN ('pending', 'analyzing', 'completed', 'failed')),
    mandatory_skills            TEXT NOT NULL DEFAULT '[]', -- JSON array
    preferred_skills            TEXT NOT NULL DEFAULT '[]', -- JSON array
    extracted_ats_keywords      TEXT NOT NULL DEFAULT '[]', -- JSON array
    experience_years_required   REAL CHECK(experience_years_required IS NULL OR (experience_years_required >= 0.0 AND experience_years_required <= 30.0)),
    education_requirements      TEXT NOT NULL DEFAULT '[]', -- JSON array
    imported_at                 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    analysis_completed_at       DATETIME,
    injection_scan_passed       INTEGER NOT NULL DEFAULT 0 CHECK(injection_scan_passed IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_jobs_hash ON job_descriptions(sha256_hash);

-- FTS5 Virtual Table for Job Descriptions
CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(
    company_name,
    role_title,
    raw_text,
    content='job_descriptions',
    content_rowid='rowid',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS trg_jobs_fts_insert AFTER INSERT ON job_descriptions BEGIN
    INSERT INTO jobs_fts(rowid, company_name, role_title, raw_text)
    VALUES (new.rowid, new.company_name, new.role_title, new.raw_text);
END;

CREATE TRIGGER IF NOT EXISTS trg_jobs_fts_delete AFTER DELETE ON job_descriptions BEGIN
    INSERT INTO jobs_fts(jobs_fts, rowid, company_name, role_title, raw_text)
    VALUES ('delete', old.rowid, old.company_name, old.role_title, old.raw_text);
END;

CREATE TRIGGER IF NOT EXISTS trg_jobs_fts_update AFTER UPDATE ON job_descriptions BEGIN
    INSERT INTO jobs_fts(jobs_fts, rowid, company_name, role_title, raw_text)
    VALUES ('delete', old.rowid, old.company_name, old.role_title, old.raw_text);
    INSERT INTO jobs_fts(rowid, company_name, role_title, raw_text)
    VALUES (new.rowid, new.company_name, new.role_title, new.raw_text);
END;

-- Job Requirements (Extracted atomic items)
CREATE TABLE IF NOT EXISTS job_requirements (
    id                      TEXT PRIMARY KEY,  -- REQ-YYYY-NNNN
    job_id                  TEXT NOT NULL REFERENCES job_descriptions(id) ON DELETE CASCADE,
    raw_text                TEXT NOT NULL,
    normalized_text         TEXT NOT NULL,
    requirement_type        TEXT NOT NULL CHECK(requirement_type IN ('mandatory', 'preferred')),
    category                TEXT NOT NULL CHECK(category IN ('skill', 'tool', 'experience', 'education', 'responsibility', 'other')),
    keywords                TEXT NOT NULL DEFAULT '[]', -- JSON array
    years_required          REAL CHECK(years_required IS NULL OR (years_required >= 0.0 AND years_required <= 30.0)),
    is_user_reclassified    INTEGER NOT NULL DEFAULT 0 CHECK(is_user_reclassified IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_job_reqs_job ON job_requirements(job_id);
CREATE INDEX IF NOT EXISTS idx_job_reqs_type ON job_requirements(requirement_type);

-- Match Results
CREATE TABLE IF NOT EXISTS match_results (
    id                      TEXT PRIMARY KEY,  -- MTC-YYYY-NNNN
    job_id                  TEXT NOT NULL REFERENCES job_descriptions(id) ON DELETE CASCADE,
    profile_id              TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    profile_revision        INTEGER NOT NULL CHECK(profile_revision >= 1),
    direct_matches          TEXT NOT NULL DEFAULT '[]', -- JSON array of MatchedRequirement
    partial_matches         TEXT NOT NULL DEFAULT '[]', -- JSON array of MatchedRequirement
    mandatory_gaps          TEXT NOT NULL DEFAULT '[]', -- JSON array of MatchedRequirement
    preferred_gaps          TEXT NOT NULL DEFAULT '[]', -- JSON array of MatchedRequirement
    mandatory_coverage_pct  REAL NOT NULL CHECK(mandatory_coverage_pct >= 0.0 AND mandatory_coverage_pct <= 100.0),
    keyword_coverage_pct    REAL NOT NULL CHECK(keyword_coverage_pct >= 0.0 AND keyword_coverage_pct <= 100.0),
    user_review_status      TEXT NOT NULL DEFAULT 'pending' CHECK(user_review_status IN ('pending', 'reviewed', 'approved')),
    generated_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at             DATETIME
);

CREATE INDEX IF NOT EXISTS idx_matches_job ON match_results(job_id);
CREATE INDEX IF NOT EXISTS idx_matches_profile ON match_results(profile_id);

-- ============================================================================
-- 5. GENERATED ARTIFACTS & IMMUTABLE DOCUMENT VERSIONS
-- ============================================================================

CREATE TABLE IF NOT EXISTS document_versions (
    id                              TEXT PRIMARY KEY,  -- DOC-YYYY-NNNN
    artifact_type                   TEXT NOT NULL CHECK(artifact_type IN (
                                        'resume', 'cover_letter', 'linkedin_about',
                                        'linkedin_experience', 'portfolio_intro', 'portfolio_project'
                                    )),
    output_format                   TEXT NOT NULL CHECK(output_format IN ('pdf', 'docx', 'markdown', 'plain_text')),
    output_path                     TEXT NOT NULL,
    content_sha256                  TEXT NOT NULL UNIQUE,
    profile_id                      TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    profile_revision                INTEGER NOT NULL CHECK(profile_revision >= 1),
    job_id                          TEXT REFERENCES job_descriptions(id) ON DELETE SET NULL,
    job_description_revision_hash   TEXT,
    template_version                TEXT,
    source_payload_id               TEXT NOT NULL,
    entailment_score_overall        REAL NOT NULL CHECK(entailment_score_overall >= 0.0 AND entailment_score_overall <= 1.0),
    ats_compliance_score            REAL NOT NULL CHECK(ats_compliance_score >= 0.0 AND ats_compliance_score <= 100.0),
    keyword_coverage_pct            REAL NOT NULL CHECK(keyword_coverage_pct >= 0.0 AND keyword_coverage_pct <= 100.0),
    approval_status                 TEXT NOT NULL CHECK(approval_status IN ('pending', 'approved', 'rejected', 'superseded')),
    created_at                      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_approved_at                DATETIME
);

CREATE INDEX IF NOT EXISTS idx_doc_versions_profile ON document_versions(profile_id);
CREATE INDEX IF NOT EXISTS idx_doc_versions_hash ON document_versions(content_sha256);

-- ============================================================================
-- 6. APPLICATION TRACKER & AUDIT TRAIL
-- ============================================================================

CREATE TABLE IF NOT EXISTS applications (
    id                      TEXT PRIMARY KEY,  -- APP-YYYY-NNNN
    company_name            TEXT NOT NULL,
    role_title              TEXT NOT NULL,
    job_id                  TEXT REFERENCES job_descriptions(id) ON DELETE SET NULL,
    job_description_sha256  TEXT NOT NULL,
    profile_id              TEXT NOT NULL REFERENCES career_profiles(id) ON DELETE CASCADE,
    profile_revision        INTEGER NOT NULL,
    resume_version_id       TEXT REFERENCES document_versions(id) ON DELETE SET NULL,
    resume_content_sha256   TEXT,
    cover_letter_version_id TEXT REFERENCES document_versions(id) ON DELETE SET NULL,
    cover_letter_content_sha256 TEXT,
    match_result_id         TEXT REFERENCES match_results(id) ON DELETE SET NULL,
    status                  TEXT NOT NULL CHECK(status IN (
                                'draft', 'applied', 'screening', 'interview_scheduled',
                                'offer_received', 'negotiating', 'accepted', 'rejected', 'withdrawn'
                            )),
    application_date        DATE,
    deadline_date           DATE,
    source_platform         TEXT,
    created_at              DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_apps_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_apps_profile ON applications(profile_id);

CREATE TABLE IF NOT EXISTS application_status_history (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id      TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    from_status         TEXT CHECK(from_status IS NULL OR from_status IN (
                            'draft', 'applied', 'screening', 'interview_scheduled',
                            'offer_received', 'negotiating', 'accepted', 'rejected', 'withdrawn'
                        )),
    to_status           TEXT NOT NULL CHECK(to_status IN (
                            'draft', 'applied', 'screening', 'interview_scheduled',
                            'offer_received', 'negotiating', 'accepted', 'rejected', 'withdrawn'
                        )),
    changed_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note                TEXT
);

CREATE TABLE IF NOT EXISTS application_notes (
    id                  TEXT PRIMARY KEY,  -- NOTE-YYYY-NNNN
    application_id      TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    content             TEXT NOT NULL,
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- 7. WORKFLOW RUNS & TELEMETRY LOGS
-- ============================================================================

CREATE TABLE IF NOT EXISTS workflow_runs (
    id                  TEXT PRIMARY KEY,  -- RUN-YYYY-NNNN
    workflow_type       TEXT NOT NULL CHECK(workflow_type IN (
                            'profile_build', 'job_analysis', 'matching', 'resume_generation',
                            'cover_letter_generation', 'linkedin_generation', 'portfolio_generation'
                        )),
    trigger_source      TEXT NOT NULL CHECK(trigger_source IN ('gui', 'cli', 'api')),
    state               TEXT NOT NULL CHECK(state IN (
                            'idle', 'ingesting', 'extracting', 'curating', 'awaiting_review',
                            'job_parsing', 'matching', 'drafting', 'validating',
                            'awaiting_approval', 'compiling', 'completed', 'failed',
                            'rolled_back', 'cancelled'
                        )),
    profile_id          TEXT REFERENCES career_profiles(id) ON DELETE SET NULL,
    job_id              TEXT REFERENCES job_descriptions(id) ON DELETE SET NULL,
    source_doc_id       TEXT REFERENCES source_documents(id) ON DELETE SET NULL,
    artifact_id         TEXT,
    started_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at        DATETIME,
    duration_ms         INTEGER CHECK(duration_ms IS NULL OR duration_ms >= 0),
    total_llm_tokens    INTEGER NOT NULL DEFAULT 0 CHECK(total_llm_tokens >= 0),
    retry_count         INTEGER NOT NULL DEFAULT 0 CHECK(retry_count >= 0),
    error_code          TEXT,
    error_message       TEXT
);

CREATE TABLE IF NOT EXISTS agent_telemetry_logs (
    id                  TEXT PRIMARY KEY,  -- EVT-YYYY-NNNNNN
    run_id              TEXT NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
    event_type          TEXT NOT NULL,
    stage_id            TEXT,
    stage_status        TEXT,
    sequence_number     INTEGER NOT NULL CHECK(sequence_number >= 1),
    progress_pct        REAL CHECK(progress_pct IS NULL OR (progress_pct >= 0.0 AND progress_pct <= 100.0)),
    items_processed     INTEGER,
    items_total         INTEGER,
    duration_ms         INTEGER,
    llm_tokens_this_call INTEGER,
    retry_number        INTEGER,
    error_code          TEXT,
    error_message       TEXT,
    metadata_json       TEXT NOT NULL DEFAULT '{}',
    emitted_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_telemetry_run ON agent_telemetry_logs(run_id);
CREATE INDEX IF NOT EXISTS idx_telemetry_seq ON agent_telemetry_logs(run_id, sequence_number);

-- ============================================================================
-- 8. EXTENSION NOTE: DENSE VECTOR SEARCH (sqlite-vec)
-- ============================================================================
-- Dense vector indexing via sqlite-vec is dynamically initialized at runtime
-- when the extension binary is loaded into the connection:
--
--   SELECT load_extension('vec0');
--   CREATE VIRTUAL TABLE IF NOT EXISTS evidence_vec USING vec0(
--       evidence_id TEXT PRIMARY KEY,
--       evidence_embedding FLOAT[768] -- nomic-embed-text output dimension
--   );
-- ============================================================================
