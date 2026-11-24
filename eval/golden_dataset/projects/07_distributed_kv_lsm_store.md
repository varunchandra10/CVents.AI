# Project: Log-Structured Merge Tree (LSM) Embedded Key-Value Store
**Status:** In Production  
**Primary Language:** Go  
**Domain:** Storage Engines & Systems Programming  

## Architectural Overview
Engineered an embedded persistent key-value storage engine utilizing Log-Structured Merge (LSM) trees, immutable Sorted String Tables (SSTables), and an append-only Write-Ahead Log (WAL).

## Technical Specifications
- Implemented tiered leveled compaction in background worker goroutines to bound read amplification and reclaim deleted tombstones.
- Designed block-level Bloom filters with 10 bits per key, rejecting 99% of non-existent key lookups before initiating disk I/O.
- Built crash-recovery routines verifying CRC32 checksums across WAL segments and recovering uncommitted state within 300ms.

## Production Metrics & Engineering Tradeoffs
- Achieved sustained write throughput of 82,000 key-value writes per second on standard NVMe SSDs.
- Reduced write amplification factor from 18x to 4.2x through optimized size-tiered compaction heuristics.
- Zero data corruption observed during 50 simulated power-loss failure injections.
