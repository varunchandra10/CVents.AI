# Project: Zero-Trust Identity & Microservice Authorization Engine
**Status:** In Production  
**Primary Language:** Rust  
**Domain:** Security Engineering & Identity  

## Architectural Overview
Engineered a high-performance authorization sidecar and policy decision point (PDP) in Rust implementing Open Policy Agent (OPA) WebAssembly compiled bundles with mutual TLS (mTLS) enforcement.

## Technical Specifications
- Built asynchronous token verification pipeline validating RS256/Ed25519 JSON Web Tokens (JWT) with in-memory public key rotation caches.
- Utilized Rust's `tokio` asynchronous runtime and `hyper` HTTP engine to achieve sub-millisecond evaluation overhead per RPC.
- Enforced role-based access control (RBAC) and attribute-based access control (ABAC) with cryptographic audit logging.

## Production Metrics & Engineering Tradeoffs
- Evaluated 65,000 policy checks per second per core with p99 evaluation latency under 0.8ms.
- Eliminated remote authorization round-trips by pre-compiling policy rules into local Wasm bytecode modules.
- Blocked 100% of unauthorized inter-service cross-namespace privilege escalation attempts during red team security audits.
