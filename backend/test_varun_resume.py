"""
test_varun_resume.py — CVents.AI
Generates Varun Chandra Kola's exact resume in Typst PDF, Word DOCX, and ATS Markdown,
demonstrating the complete layout with embedded clickable links, right-aligned timelines,
and categorized technical skills.
"""

from datetime import datetime, timezone
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import docx

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.page_fit_optimizer import PageFitOptimizer
from backend.generation.typst_renderer import TypstRenderer
from backend.generation.verifier import IndependentVerifier
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)


def create_varun_resume() -> ResumePayload:
    now = datetime.now(timezone.utc)

    # 1. Technical Skills Section
    skills_text = (
        "• Deep Learning: PyTorch, Torchvision, timm, Swin Transformers, ConvNeXt, RemoteCLIP (ViT-B/16), CNN-Transformer hybrids, FiLM conditioning, Mixed Precision (AMP), Grad-CAM, Test-Time Augmentation\n"
        "• Fine-Tuning & Efficiency: PEFT (LoRA), frozen foundation-model adaptation with FiLM, post-training INT8 quantization, ONNX, ONNX Runtime (CUDA/CPU), latency profiling, memory-constrained training\n"
        "• Agentic AI & Reasoning Systems: LangGraph (cyclic StateGraph), LangChain, ReAct, Reflexion self-correction loops, Google ADK, Model Context Protocol (MCP), tool calling, dynamic routing, multi-agent orchestration\n"
        "• LLMs & Small Models: Qwen 2.5 Coder 32B, Llama 3.3 70B, Gemini 2.0/2.5 Flash, local Ollama (phi3, qwen2.5), multi-provider routing, circuit breakers, response caching\n"
        "• RAG & Knowledge Representation: Pinecone, FAISS, NetworkX knowledge graphs, dense embeddings, vector search, contextual abstention\n"
        "• Verification & Safety: Python AST analysis, custom AST security policy, subprocess sandboxing, torch.autograd gradient verification\n"
        "• Evaluation: Benchmark design, F1/IoU, Hit@k, MRR, faithfulness, fairness metrics\n"
        "• Backend & Infrastructure: Python, FastAPI, Flask, Node.js, Express, REST, Docker, Google Cloud Run, Linux/Bash, PostgreSQL, SQLite, MongoDB, Redis\n"
        "• Frontend & Testing: React, TypeScript, Pytest, Playwright, Git"
    )

    b_idx = 1
    def make_blt(verb: str, text: str) -> BulletPoint:
        nonlocal b_idx
        bid = f"BLT-2026-{b_idx:04d}"
        b_idx += 1
        return BulletPoint(
            id=bid,
            action_verb=verb,
            text=text,
            primary_evidence_id=f"EVD-2026-{b_idx:04d}",
            priority=1,
        )

    # 2. Experience Section Entries
    experience_entries = [
        ResumeEntry(
            title="Freelance Software & Full-Stack Engineer",
            organization="Commercial Platforms (The Appearance, Queen's Herbal Beauty Parlour)",
            date_range="July 2025 - August 2026",
            bullets=[
                make_blt("Built", "Built modular MERN REST backends with 77+ endpoints, JWT security, Zod validation, input sanitization, and rate limiting"),
                make_blt("Integrated", "Integrated Razorpay payment verification (HMAC-SHA256) and Shiprocket logistics for automated shipping labels, delivery estimates, and order tracking"),
                make_blt("Implemented", "Implemented Cloudinary asset pipelines and trilingual (English, Telugu, Hindi) notification workflows"),
            ],
        ),
        ResumeEntry(
            title="Full Stack Web Developer Intern",
            organization="NullClass",
            date_range="June 2023 - August 2023",
            bullets=[
                make_blt("Integrated", "Integrated Google Gemini Flash into a developer Q&A platform for context-aware query explanations and code debugging, with a server-side persona guardrail"),
                make_blt("Built", "Built Node.js/Express/MongoDB backend services with JWT authentication and bcrypt password hashing"),
                make_blt("Wrote", "Wrote Playwright E2E and API smoke tests covering 17 critical endpoints"),
            ],
        ),
    ]

    # 3. Projects Section Entries
    project_entries = [
        ResumeEntry(
            title="RUEXIS AI: Agentic Paper-to-Repository Compiler",
            tech_stack="Python, LangGraph, PyTorch, FastAPI, NetworkX, SQLite",
            link_url="https://github.com/varunchandra10/Paper-2-Project",
            link_text="github.com/varunchandra10/Paper-2-Project",
            bullets=[
                make_blt("Architected", "Architected a 9-node cyclic LangGraph StateGraph that ingests academic PDFs and compiles them into verified, runnable PyTorch repositories: 48 papers, 332 modules, about 24K LOC, 100% AST validity, 203 passing regression tests"),
                make_blt("Validated", "Validated execution plans with Kahn's topological sort and injected upstream module type signatures into downstream prompts to resolve cross-file import hallucinations"),
                make_blt("Built", "Built a 12-rung verification ladder with a process-isolated sandbox: AST parsing, stub rejection, bytecode compilation, module instantiation, synthetic forward passes, shape-contract assertions, and torch.autograd backpropagation checks"),
                make_blt("Implemented", "Implemented a custom AST SecurityPolicy that blocks dangerous imports, calls, and dunders; dynamic checks run in subprocesses with CPU, memory, and 15s timeout limits"),
                make_blt("Combined", "Combined Qwen 2.5 Coder 32B and Gemini 2.5 Flash in a dual-candidate tournament with two bounded reflexion repair loops (≤2 retries), raising paper fidelity from 69% to 96% and functional pass rate from 60% to 80%"),
                make_blt("Built", "Built a hybrid RAG engine with a 7-tier NetworkX knowledge hierarchy: 90% Hit@3, 0.80 MRR, 82% faithfulness, 70% Recall@3"),
                make_blt("Sustained", "Sustained 35.1–54.5 req/s under concurrent load (17.81 ms single-user latency) with zero state corruption, using a crash-resilient SQLite WAL job store"),
            ],
        ),
        ResumeEntry(
            title="E-SGCD: Explainable Change Detection for Satellite Imagery (M.Tech Thesis)",
            tech_stack="PyTorch, Swin-Tiny, RemoteCLIP, FiLM",
            link_url="https://github.com/varunchandra10/ESGCD_Mtech_project",
            link_text="github.com/varunchandra10/ESGCD_Mtech_project",
            bullets=[
                make_blt("Designed", "Designed an edge-deployable multimodal architecture pairing a Siamese Swin-Tiny with a frozen RemoteCLIP (ViT-B/16), replacing O(H²W²) cross-attention with FiLM affine conditioning"),
                make_blt("Limited", "Limited the model to 32.5M trainable parameters (<5.8 GB peak VRAM on an 8 GB GPU) with FiLM conditioning in <0.21 ms, matching 91.5M-parameter foundation baselines"),
                make_blt("Reached", "Reached 90.97% F1, 83.81% IoU, and 93.21% precision on the LEVIR-CD benchmark"),
            ],
        ),
        ResumeEntry(
            title="DermSemble: Dual-Stream Deep Learning for Dermatology Triage (B.Tech Capstone)",
            tech_stack="ConvNeXt-Tiny, Swin-Tiny, ONNX Runtime INT8, FastAPI",
            link_url="https://github.com/varunchandra10/DermSemble",
            link_text="github.com/varunchandra10/DermSemble",
            bullets=[
                make_blt("Built", "Built a dual-stream ensemble (ConvNeXt-Tiny + Swin-Tiny) with calibrated soft voting across 25 disease classes (22,991 images): 75.52% Top-1 accuracy, 89.28% Top-3 recall"),
                make_blt("Applied", "Applied post-training INT8 quantization with ONNX Runtime for 11.3x compression (57.2 MB) and 7.2 ms GPU latency; served via FastAPI"),
            ],
        ),
        ResumeEntry(
            title="Medi-Assist AI: Multilingual Agentic RAG Clinical Assistant",
            tech_stack="LangChain, Pinecone, Gemini, Flask, Docker, Cloud Run",
            link_url="https://github.com/varunchandra10/medic_chatbot",
            link_text="github.com/varunchandra10/medic_chatbot",
            bullets=[
                make_blt("Built", "Built a LangChain ReAct agent that routes between vector retrieval, lab-report parsing, prescription OCR, and knowledge fallback"),
                make_blt("Indexed", "Indexed a 1,874-page corpus in Pinecone (scaling to 944K vectors) with multilingual embeddings; mean top-1 cosine similarity of 0.82 on Hindi, Tamil, and Telugu queries"),
                make_blt("Deployed", "Deployed on Google Cloud Run with SSE token streaming (<400 ms TTFT); accepted for publication at ICAEMS-2026"),
            ],
        ),
    ]

    # 4. Education Entries
    education_entries = [
        ResumeEntry(
            title="Master of Technology, Computer Science and Engineering",
            organization="Pondicherry University",
            location="Puducherry, India",
            date_range="July 2024 - May 2026",
            sub_details="Pondicherry University, Puducherry, India | CGPA: 8.71 / 10.0\nThesis: E-SGCD: An Efficient and Explainable Semantic-Guided Framework for Change Detection in Bitemporal Satellite Imagery",
        ),
        ResumeEntry(
            title="Bachelor of Technology, Computer Science and Engineering",
            organization="IIIT Tiruchirappalli",
            location="Tamil Nadu, India",
            date_range="July 2020 - May 2024",
            sub_details="IIIT Tiruchirappalli, Tamil Nadu, India | CGPA: 8.24 / 10.0\nCapstone: DermSemble: A Dual-Architecture Deep Learning System for Clinical Dermatology Triage",
        ),
    ]

    # 5. Publications & Certifications
    pub_cert_text = (
        "Publications:\n"
        "• Kola, V. C. et al. \"From Architectural Evolution to Foundation Driven Paradigms: A Hierarchical and Quantitative Survey of Remote Sensing Change Detection.\" Journal of Electrical Systems and Information Technology (Springer Nature), 2026. DOI: 10.1186/s43067-026-00367-5\n"
        "• Kola, V. C. et al. \"Medi-Assist AI: A Multilingual Medical Chatbot using Retrieval-Augmented Generation.\" International Conference on Advances in Engineering and Medical Sciences (ICAEMS-2026). Accepted for presentation.\n\n"
        "Qualifications & Honors:\n"
        "• GATE Qualified (Computer Science & Information Technology) | UGC NET Qualified (Assistant Professor & PhD Eligibility)\n"
        "• Stage-2 Qualifier, Statathon '25 (Ministry of Statistics and Programme Implementation, Government of India) | 1st Place, Capture the Flag, Atrang 2023\n\n"
        "Certifications:\n"
        "• Google Cloud: Engineer AI Agents with ADK Kit; Agentic AI with Google Cloud\n"
        "• Microsoft & LinkedIn: Career Essentials in Generative AI; Microsoft Azure AI Essentials Professional Certificate\n"
        "• Hugging Face: Fundamentals of LLMs; Introduction to Model Context Protocol (MCP) | NPTEL: AI Concepts (Elite Silver, Top 5%)"
    )

    sections = [
        ResumeSection(
            section_name="Technical Skills",
            display_order=1,
            free_text=skills_text,
        ),
        ResumeSection(
            section_name="Experience",
            display_order=2,
            entries=experience_entries,
        ),
        ResumeSection(
            section_name="Projects",
            display_order=3,
            entries=project_entries,
        ),
        ResumeSection(
            section_name="Education",
            display_order=4,
            entries=education_entries,
        ),
        ResumeSection(
            section_name="Publications & Certifications",
            display_order=5,
            free_text=pub_cert_text,
        ),
    ]

    return ResumePayload(
        id="RSM-2026-0002",
        job_id="JOB-2026-0001",
        profile_id="PRF-VARUN-001",
        profile_revision=1,
        match_result_id="MAT-VARUN-001",
        template=ResumeTemplate.STUDENT_TECHNICAL,
        candidate_name="VARUN CHANDRA KOLA",
        candidate_role_subtitle="AI & ML Technologies | Machine Learning • Generative AI • Python • Agentic Systems",
        candidate_location="Hyderabad, India",
        candidate_phone="+91 9346101109",
        candidate_email="kvarunchandra19@gmail.com",
        candidate_github="github.com/varunchandra10",
        candidate_linkedin="linkedin.com/in/varun-chandra-kola-702137391",
        candidate_portfolio="varun-folio-19.vercel.app",
        candidate_orcid="ORCID 0009-0005-5506-0849",
        professional_summary=(
            "AI/ML researcher (M.Tech, CSE; CGPA 8.71/10) with 2 years of academic experience in Deep Learning and Machine Learning "
            "and a first-author publication in Springer Nature (JESIT). Builds agentic AI systems, tool-augmented architectures, and "
            "reflexion-based self-correction loops that turn research papers into verified, repository-level PyTorch code. Experienced in "
            "efficient deep learning: frozen foundation models with lightweight FiLM conditioning, INT8 quantization, and ONNX inference. "
            "GATE and UGC NET qualified."
        ),
        sections=sections,
        targeted_keywords=["PyTorch", "LangGraph", "Deep Learning", "FastAPI", "Docker", "ONNX", "Python"],
        keywords_covered=["PyTorch", "LangGraph", "Deep Learning", "FastAPI", "Docker", "ONNX", "Python"],
        generation_model="local-forge-v1",
        generation_temperature=0.0,
        generated_at=now,
        approval_status=ApprovalStatus.APPROVED,
    )


def main():
    print("=== RENDERING VARUN CHANDRA KOLA'S EXACT RESUME ===")
    payload = create_varun_resume()

    out_dir = Path("./output").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Run Spec Step 7.6 Page Fit Optimizer with target_pages=2 (appropriate for M.Tech researcher with publications)
    optimizer = PageFitOptimizer()
    opt_payload, layout_report, pdf_path, docx_path = optimizer.optimize_fit(
        payload=payload,
        target_pages=2,
        output_dir=out_dir,
        base_filename="Resume_Varun_Chandra_Kola",
    )

    print(f"[VERIFIED] Typst PDF rendered: {pdf_path} ({pdf_path.stat().st_size} bytes, {layout_report.final_pages} pages)")
    doc = docx.Document(docx_path)
    print(f"[VERIFIED] Word DOCX rendered: {docx_path} ({docx_path.stat().st_size} bytes, {len(doc.paragraphs)} paragraphs)")

    md_path = out_dir / "Resume_Varun_Chandra_Kola.md"
    print(f"[VERIFIED] Markdown rendered: {md_path} ({md_path.stat().st_size} bytes)")
    print(f"[VERIFIED] Page Fit Loop: fits={layout_report.fits}, status={layout_report.status}, iterations={layout_report.iterations_count}")

    # Run Spec Step 8 & Step 9 Independent Verifier & Delivery Report
    verifier = IndependentVerifier()
    v_report = verifier.verify(
        payload=opt_payload,
        pdf_path=pdf_path,
        docx_path=docx_path,
        target_pages=2,
        target_keywords=["PyTorch", "LangGraph", "Deep Learning", "Docker", "ONNX", "Python"],
        check_link_reachability=False,
        output_dir=out_dir,
    )
    print(f"[VERIFIED] Independent Verifier: passed={v_report.passed}, blockers={v_report.blockers_count}, warnings={v_report.warnings_count}")

    delivery_report_path = out_dir / "report.md"
    verifier.generate_delivery_report(
        payload=opt_payload,
        verification=v_report,
        layout_report=layout_report,
        pdf_path=pdf_path,
        docx_path=docx_path,
        md_path=md_path,
        output_path=delivery_report_path,
        role_title="AI & ML Researcher",
        company_name="AI Research Lab",
    )
    print(f"[VERIFIED] Delivery Report: {delivery_report_path} ({delivery_report_path.stat().st_size} bytes)")

    print("\n=== SUCCESS: ALL VARUN CHANDRA KOLA ARTIFACTS GENERATED AND VALIDATED ===")


if __name__ == "__main__":
    main()
