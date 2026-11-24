# Project: Federated GraphQL Edge Gateway & Schema Stitcher
**Status:** In Production  
**Primary Language:** TypeScript / Node.js  
**Domain:** API Infrastructure & Networking  

## Architectural Overview
Architected a federated GraphQL gateway unifying 14 underlying microservice REST and gRPC backends into a single strongly typed GraphQL schema using Apollo Federation and DataLoader batching.

## Technical Specifications
- Implemented query planning engine that converts nested GraphQL AST documents into parallelized upstream fetch plans.
- Mitigated N+1 query antipatterns across relational database resolvers using context-scoped batch caching with DataLoader.
- Integrated distributed tracing with OpenTelemetry, propagating W3C Trace Context headers across all upstream RPC boundaries.

## Production Metrics & Engineering Tradeoffs
- Handled 28,000 requests per second at peak with p99 gateway overhead below 4ms.
- Decreased downstream database query volume by 72% through request deduplication and in-flight request coalescing.
- Maintained 99.99% availability during rolling schema migrations with automated backwards-compatibility verification.
