---
title: "RUEXIS AI: Agentic Paper-to-Repository Compiler"
role: "Lead AI Systems Architect"
date_range: "2024 - Present"
category: "ai_ml"
repo_url: "https://github.com/varunchandra10/Paper-2-Project"
technologies: ["Python", "LangGraph", "PyTorch", "FastAPI", "NetworkX", "SQLite", "Ollama", "Qwen 2.5", "Docker"]
---

# RUEXIS AI: Agentic Paper-to-Repository Compiler

**Role**: Lead AI Systems Architect  
**Timeline**: 2024 - Present  
**Repository**: https://github.com/varunchandra10/Paper-2-Project  
**Tech Stack**: Python, LangGraph, PyTorch, FastAPI, NetworkX, SQLite, Ollama, Qwen 2.5, Docker  

## Overview
An autonomous, end-to-end multi-agent compiler that ingests academic machine learning PDF papers and synthesizes verified, runnable PyTorch repositories with complete module graphs, tests, and shape contracts.

## Key Contributions & Achievements
- Architected a 9-node cyclic LangGraph StateGraph that ingests academic PDFs and compiles them into verified, runnable PyTorch repositories across 48 papers, 332 modules, 24K LOC, with 100% AST validity and 203 passing regression tests.
- Validated execution plans using Kahn's topological sort and injected upstream module type signatures into downstream prompts to resolve cross-file import hallucinations.
- Built a 12-rung verification ladder with a process-isolated sandbox: AST parsing, stub rejection, bytecode compilation, module instantiation, synthetic forward passes, shape-contract assertions, and torch.autograd backpropagation checks.
- Implemented a custom AST SecurityPolicy that blocks dangerous imports, system calls, and dunders; dynamic checks run in subprocesses with CPU, memory, and 15s timeout limits.
- Combined Qwen 2.5 Coder 32B and Gemini 2.5 Flash in a dual-candidate tournament with two bounded reflexion repair loops, raising paper fidelity from 69% to 96% and functional pass rate from 60% to 80%.
- Built a hybrid RAG engine with a 7-tier NetworkX knowledge hierarchy: 90% Hit@3, 0.80 MRR, 82% faithfulness, and 70% Recall@3.
- Sustained 35.1-54.5 req/s under concurrent load with 17.81 ms single-user latency and zero state corruption, using a crash-resilient SQLite WAL job store.
