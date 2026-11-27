---
title: "High-Throughput Edge API Gateway"
role: "Backend Infrastructure Engineer"
category: "systems"
date_range: "2022 - 2023"
tech_stack: ["Python", "FastAPI", "AsyncIO", "Redis", "PostgreSQL", "Docker", "Nginx"]
repo_url: "https://github.com/developer/high-throughput-api-gateway"
---

# High-Throughput Edge API Gateway

**Role**: Backend Infrastructure Engineer  
**Timeline**: 2022 - 2023  
**Tech Stack**: Python, FastAPI, AsyncIO, Redis, PostgreSQL, Docker, Nginx  

## Overview
Designed and deployed a modern asynchronous reverse proxy and API authentication gateway handling rate limiting, schema validation, and traffic routing across microservices.

## Key Accomplishments & Metrics
- Developed asynchronous microservices gateway using FastAPI and AsyncIO, supporting 12,000 concurrent websocket and HTTP connections with 99.95% uptime SLA.
- Implemented sliding-window distributed rate limiter using Redis Lua scripts, blocking 100% of brute-force and DDoS attempts without degrading legitimate request latency.
- Refactored PostgreSQL relational database queries with connection pooling (PgBouncer) and composite indexes, cutting p95 response latency from 140ms to 22ms.
- Built automated CI/CD deployment pipelines with Docker multi-stage builds, reducing container image size by 62% and deployment duration to under 3 minutes.
