# Project: Approximate Nearest Neighbor Vector Search Indexer
**Status:** Completed  
**Primary Language:** C++ / Python  
**Domain:** Machine Learning Infrastructure & Retrieval  

## Architectural Overview
Built a distributed vector similarity indexing and retrieval engine implementing Hierarchical Navigable Small World (HNSW) graphs and Product Quantization (PQ) for large-scale semantic embedding search.

## Technical Specifications
- Implemented SIMD-accelerated distance metrics (AVX2/AVX-512 cosine and squared Euclidean distance) in modern C++.
- Designed memory-mapped graph storage allowing dynamic updates without stopping query serving threads.
- Engineered 8-bit scalar quantization routines that compressed 768-dimensional float32 embeddings by 75% with less than 1.5% recall loss.

## Production Metrics & Engineering Tradeoffs
- Queried across 25 million dense vector embeddings with p99 query latency of 14ms at 98.2% 10-recall accuracy.
- Reduced server RAM requirements from 120GB to 32GB per search shard via Product Quantization.
- Scaled vector ingestion pipeline to index 500,000 new vector items per hour without query degradation.
