-- ============================================================================
-- CareerForge AI — Seed Test Fixtures
-- Purpose: Deterministic test fixtures for unit tests and local verification.
-- ============================================================================

-- 1. Source Document
INSERT INTO source_documents (
    id, file_name, file_path, file_type, file_size_bytes, sha256_hash,
    ingestion_status, page_count, extracted_text, extracted_text_length,
    ocr_applied, ingested_at, extraction_completed_at
) VALUES (
    'SRC-2026-0001',
    'alex_chen_resume.pdf',
    'C:/Users/kvcsu_ht23nk8/Documents/alex_chen_resume.pdf',
    'pdf',
    1048576,
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'completed',
    2,
    'Alex Chen. Education: B.Tech Computer Science at MIT Manipal. Experience: Backend Intern at CloudCorp. Built FastAPI services.',
    98,
    0,
    '2026-11-23 10:00:00',
    '2026-11-23 10:00:15'
);

-- 2. Evidence Nodes
INSERT INTO evidence_nodes (
    id, source_doc_id, page_number, raw_excerpt, claim_type,
    confidence_score, verification_status, created_at, reviewed_at
) VALUES 
(
    'EVI-2026-0001',
    'SRC-2026-0001',
    1,
    'Developed high-performance REST APIs using FastAPI and PostgreSQL, serving 10k daily active users.',
    'responsibility',
    0.95,
    'USER_CONFIRMED',
    '2026-11-23 10:00:10',
    '2026-11-23 10:05:00'
),
(
    'EVI-2026-0002',
    'SRC-2026-0001',
    1,
    'FastAPI',
    'tool',
    0.99,
    'USER_CONFIRMED',
    '2026-11-23 10:00:10',
    '2026-11-23 10:05:00'
),
(
    'EVI-2026-0003',
    'SRC-2026-0001',
    1,
    'Reduced API latency by 35% through Redis caching.',
    'metric',
    0.92,
    'USER_CONFIRMED',
    '2026-11-23 10:00:10',
    '2026-11-23 10:05:00'
),
(
    'EVI-2026-0004',
    'SRC-2026-0001',
    2,
    'Bachelor of Technology in Computer Science and Engineering, CGPA 8.9/10.0',
    'degree',
    0.98,
    'USER_CONFIRMED',
    '2026-11-23 10:00:10',
    '2026-11-23 10:05:00'
);

-- 3. Career Profile
INSERT INTO career_profiles (
    id, profile_revision, career_level, full_name, email, phone,
    location_city, location_country, linkedin_url, github_url, portfolio_url,
    career_objective, target_roles, created_at, last_modified_at
) VALUES (
    'PRF-2026-0001',
    1,
    'student',
    'Alex Chen',
    'alex.chen@example.com',
    '+1-555-0199',
    'Seattle',
    'United States',
    'https://linkedin.com/in/alexchen-dev',
    'https://github.com/alexchen',
    'https://alexchen.dev',
    'Aspiring Backend & ML Systems Engineer seeking early-career opportunities.',
    '["Backend Engineer", "ML Platform Engineer", "Software Engineer"]',
    '2026-11-23 10:05:00',
    '2026-11-23 10:05:00'
);

INSERT INTO profile_sources (profile_id, source_doc_id)
VALUES ('PRF-2026-0001', 'SRC-2026-0001');

-- Profile Skills
INSERT INTO profile_skills (
    id, profile_id, canonical_name, display_name, category,
    proficiency, years_experience, verification_status, is_user_confirmed,
    created_at, last_verified_at
) VALUES (
    'SKL-2026-0001',
    'PRF-2026-0001',
    'FastAPI',
    'FastAPI',
    'framework_library',
    'proficient',
    2.0,
    'USER_CONFIRMED',
    1,
    '2026-11-23 10:05:00',
    '2026-11-23 10:05:00'
);

INSERT INTO skill_evidence_junction (skill_id, evidence_id)
VALUES ('SKL-2026-0001', 'EVI-2026-0002');

-- Profile Education
INSERT INTO profile_education (
    id, profile_id, degree, specialization, institution,
    institution_location, start_date, end_date, status, cgpa,
    cgpa_scale, relevant_coursework, verification_status
) VALUES (
    'EDU-2026-0001',
    'PRF-2026-0001',
    'B.Tech',
    'Computer Science and Engineering',
    'MIT Manipal',
    'Manipal, India',
    '2022-08-01',
    '2026-06-01',
    'in_progress',
    8.9,
    10.0,
    '["Distributed Systems", "Operating Systems", "Database Management Systems", "Machine Learning"]',
    'USER_CONFIRMED'
);

INSERT INTO education_evidence_junction (education_id, evidence_id)
VALUES ('EDU-2026-0001', 'EVI-2026-0004');

-- Profile Projects
INSERT INTO profile_projects (
    id, profile_id, title, category, problem_statement,
    technical_approach, architecture_summary, role_description,
    individual_contribution, team_size, is_team_project,
    challenges, outcomes, repo_url, demo_url, start_date, end_date,
    is_ongoing, verification_status
) VALUES (
    'PRJ-2026-0001',
    'PRF-2026-0001',
    'EventStream Engine',
    'systems',
    'High-volume event processing pipeline for distributed metrics.',
    'Built an asynchronous producer-consumer service using FastAPI and Redis Pub/Sub.',
    'FastAPI -> Redis Buffer -> SQLite Store',
    'Lead architect and developer of the ingestion microservice.',
    'Designed the entire schema and implemented asynchronous worker threads.',
    1,
    0,
    'Handling backpressure during traffic spikes.',
    'Successfully processed 10,000 requests/sec in synthetic load tests.',
    'https://github.com/alexchen/eventstream',
    'https://demo.eventstream.dev',
    '2025-01-10',
    '2025-04-15',
    0,
    'USER_CONFIRMED'
);

INSERT INTO project_evidence_junction (project_id, evidence_id)
VALUES ('PRJ-2026-0001', 'EVI-2026-0001');

INSERT INTO project_bullets (
    id, project_id, text, primary_evidence_id, action_verb,
    contains_metric, metric_value, metric_evidence_id, entailment_score
) VALUES (
    'BLT-2026-0001',
    'PRJ-2026-0001',
    'Architected an event ingestion pipeline using FastAPI and Redis, handling 10k daily active users.',
    'EVI-2026-0001',
    'Architected',
    1,
    '10k daily active users',
    'EVI-2026-0001',
    0.96
);

-- Profile Experience
INSERT INTO profile_experience (
    id, profile_id, organization, role_title, employment_type,
    location, is_remote, start_date, end_date, is_current,
    responsibilities, achievements, technologies_used, verification_status
) VALUES (
    'EXP-2026-0001',
    'PRF-2026-0001',
    'CloudCorp',
    'Backend Engineering Intern',
    'internship',
    'San Francisco, CA',
    1,
    '2025-05-15',
    '2025-08-15',
    0,
    '["Developed internal microservices using FastAPI", "Created automated CI/CD unit tests"]',
    '["Reduced p99 API response times by 35% through Redis caching implementation"]',
    '["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"]',
    'USER_CONFIRMED'
);

INSERT INTO experience_evidence_junction (experience_id, evidence_id)
VALUES ('EXP-2026-0001', 'EVI-2026-0001');

-- Profile Research
INSERT INTO profile_research (
    id, profile_id, title, research_area, abstract_summary,
    individual_contribution, co_authors, status, venue_name,
    venue_year, doi, arxiv_url, verification_status
) VALUES (
    'RSH-2026-0001',
    'PRF-2026-0001',
    'Quantized Latency Optimization in Edge Inference',
    'machine_learning',
    'Investigating KV-cache quantization impact on small language model inference latency.',
    'Implemented model benchmark harnesses and measured memory throughput.',
    '["Dr. S. Rao", "Alex Chen"]',
    'accepted',
    'IEEE Edge AI Workshop',
    2025,
    '10.1109/EDGEAI.2025.1001',
    'https://arxiv.org/abs/2501.99999',
    'USER_CONFIRMED'
);

INSERT INTO research_evidence_junction (research_id, evidence_id)
VALUES ('RSH-2026-0001', 'EVI-2026-0003');

-- 4. Job Description & Requirements
INSERT INTO job_descriptions (
    id, company_name, role_title, location, is_remote,
    raw_text, sha256_hash, source_file_path, analysis_status,
    mandatory_skills, preferred_skills, extracted_ats_keywords,
    experience_years_required, education_requirements, imported_at,
    analysis_completed_at, injection_scan_passed
) VALUES (
    'JOB-2026-0001',
    'Starlight AI',
    'Junior Backend Systems Engineer',
    'Seattle, WA',
    1,
    'Starlight AI is hiring a Junior Backend Systems Engineer. Required: 1+ years experience with FastAPI, Python, PostgreSQL. Preferred: Docker, Redis, Kubernetes.',
    'a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef0',
    'C:/Users/kvcsu_ht23nk8/Documents/starlight_jd.pdf',
    'completed',
    '["FastAPI", "Python", "PostgreSQL"]',
    '["Docker", "Redis", "Kubernetes"]',
    '["FastAPI", "Python", "PostgreSQL", "REST", "Redis", "Docker"]',
    1.0,
    '["Bachelor degree in Computer Science or related"]',
    '2026-11-23 11:00:00',
    '2026-11-23 11:00:45',
    1
);

INSERT INTO job_requirements (
    id, job_id, raw_text, normalized_text, requirement_type,
    category, keywords, years_required, is_user_reclassified
) VALUES 
(
    'REQ-2026-0001',
    'JOB-2026-0001',
    '1+ years experience with FastAPI and Python',
    'fastapi python',
    'mandatory',
    'skill',
    '["FastAPI", "Python"]',
    1.0,
    0
),
(
    'REQ-2026-0002',
    'JOB-2026-0001',
    'Familiarity with Redis caching solutions',
    'redis caching',
    'preferred',
    'tool',
    '["Redis", "Caching"]',
    NULL,
    0
);

-- Match Result
INSERT INTO match_results (
    id, job_id, profile_id, profile_revision,
    direct_matches, partial_matches, mandatory_gaps, preferred_gaps,
    mandatory_coverage_pct, keyword_coverage_pct, user_review_status,
    generated_at, reviewed_at
) VALUES (
    'MTC-2026-0001',
    'JOB-2026-0001',
    'PRF-2026-0001',
    1,
    '[{"requirement_id": "REQ-2026-0001", "requirement_text": "1+ years experience with FastAPI and Python", "requirement_type": "mandatory", "match_type": "direct_match", "retrieval_method": "exact_keyword", "matched_profile_entity": "FastAPI", "evidence_ids": ["EVI-2026-0002"], "similarity_score": 0.98}]',
    '[]',
    '[]',
    '[]',
    100.0,
    85.7,
    'approved',
    '2026-11-23 11:05:00',
    '2026-11-23 11:06:00'
);

-- 5. Document Version
INSERT INTO document_versions (
    id, artifact_type, output_format, output_path, content_sha256,
    profile_id, profile_revision, job_id, job_description_revision_hash,
    template_version, source_payload_id, entailment_score_overall,
    ats_compliance_score, keyword_coverage_pct, approval_status,
    created_at, user_approved_at
) VALUES (
    'DOC-2026-0001',
    'resume',
    'pdf',
    'C:/Users/kvcsu_ht23nk8/Documents/Alex_Chen_StarlightAI_Resume.pdf',
    'f4e3d2c1b0a99887766554433221100ffeeddccbbaa99887766554433221100f',
    'PRF-2026-0001',
    1,
    'JOB-2026-0001',
    'a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef0',
    'student_technical_v1.0',
    'RSM-2026-0001',
    0.95,
    100.0,
    85.7,
    'approved',
    '2026-11-23 11:10:00',
    '2026-11-23 11:12:00'
);

-- 6. Application
INSERT INTO applications (
    id, company_name, role_title, job_id, job_description_sha256,
    profile_id, profile_revision, resume_version_id, resume_content_sha256,
    cover_letter_version_id, cover_letter_content_sha256, match_result_id,
    status, application_date, deadline_date, source_platform,
    created_at, last_updated_at
) VALUES (
    'APP-2026-0001',
    'Starlight AI',
    'Junior Backend Systems Engineer',
    'JOB-2026-0001',
    'a1b2c3d4e5f67890123456789abcdef0123456789abcdef0123456789abcdef0',
    'PRF-2026-0001',
    1,
    'DOC-2026-0001',
    'f4e3d2c1b0a99887766554433221100ffeeddccbbaa99887766554433221100f',
    NULL,
    NULL,
    'MTC-2026-0001',
    'applied',
    '2026-11-23',
    '2026-12-01',
    'LinkedIn',
    '2026-11-23 11:15:00',
    '2026-11-23 11:15:00'
);

INSERT INTO application_status_history (
    application_id, from_status, to_status, changed_at, note
) VALUES 
(
    'APP-2026-0001',
    NULL,
    'draft',
    '2026-11-23 11:12:00',
    'Application drafted with resume DOC-2026-0001'
),
(
    'APP-2026-0001',
    'draft',
    'applied',
    '2026-11-23 11:15:00',
    'Submitted application via Starlight AI Careers Portal.'
);

INSERT INTO application_notes (
    id, application_id, content, created_at
) VALUES (
    'NOTE-2026-0001',
    'APP-2026-0001',
    'Referred by university alumni in the systems team.',
    '2026-11-23 11:15:30'
);

-- 7. Workflow Run & Telemetry
INSERT INTO workflow_runs (
    id, workflow_type, trigger_source, state, profile_id,
    job_id, source_doc_id, artifact_id, started_at, completed_at,
    duration_ms, total_llm_tokens, retry_count, error_code, error_message
) VALUES (
    'RUN-2026-0001',
    'resume_generation',
    'gui',
    'completed',
    'PRF-2026-0001',
    'JOB-2026-0001',
    'SRC-2026-0001',
    'DOC-2026-0001',
    '2026-11-23 11:08:00',
    '2026-11-23 11:10:00',
    120000,
    3420,
    0,
    NULL,
    NULL
);

INSERT INTO agent_telemetry_logs (
    id, run_id, event_type, stage_id, stage_status, sequence_number,
    progress_pct, items_processed, items_total, duration_ms,
    llm_tokens_this_call, retry_number, error_code, error_message,
    metadata_json, emitted_at
) VALUES (
    'EVT-2026-000001',
    'RUN-2026-0001',
    'workflow_completed',
    'typst_compilation',
    'completed',
    1,
    100.0,
    1,
    1,
    120000,
    3420,
    0,
    NULL,
    NULL,
    '{"document_version_id": "DOC-2026-0001", "template": "student_technical"}',
    '2026-11-23 11:10:00'
);
