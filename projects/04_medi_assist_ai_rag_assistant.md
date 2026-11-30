---
title: "Medi-Assist AI: Multilingual Agentic RAG Clinical Assistant"
role: "AI Systems Engineer"
date_range: "2024"
category: "ai_ml"
repo_url: "https://github.com/varunchandra10/medic_chatbot"
technologies: ["LangChain", "Pinecone", "Gemini", "Flask", "Docker", "Google Cloud Run", "Python"]
---

# Medi-Assist AI: Multilingual Agentic RAG Clinical Assistant

**Role**: AI Systems Engineer  
**Timeline**: 2024  
**Repository**: https://github.com/varunchandra10/medic_chatbot  
**Tech Stack**: LangChain, Pinecone, Gemini, Flask, Docker, Google Cloud Run, Python  

## Overview
A production-ready multilingual clinical assistant that routes complex patient queries, extracts insights from lab reports and prescriptions, and performs contextual semantic retrieval across medical literature.

## Key Contributions & Achievements
- Built a LangChain ReAct agent that routes dynamically between vector retrieval, lab-report parsing, prescription OCR, and structured knowledge fallback.
- Indexed a 1,874-page medical corpus in Pinecone (scaling to 944K vectors) with multilingual embeddings; reached mean top-1 cosine similarity of 0.82 on Hindi, Tamil, and Telugu queries.
- Deployed on Google Cloud Run with Server-Sent Events (SSE) token streaming (<400 ms TTFT); accepted for publication at ICAEMS-2026.
