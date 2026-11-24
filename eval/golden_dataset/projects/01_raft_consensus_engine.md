# Project: Raft Distributed Consensus Engine
**Status:** In Production  
**Primary Language:** Go  
**Domain:** Distributed Systems & Consensus  

## Architectural Overview
Architected and built a fault-tolerant distributed consensus engine implementing the Raft algorithm in Go. The engine manages linearizable replicated state machines, leader election cycles with randomized election timeouts (150ms-300ms), and incremental log replication with heartbeats.

## Technical Specifications
- Built using Go standard library (`net/rpc`, `sync`, `sync/atomic`) without third-party RPC frameworks to maintain minimal binary footprint and sub-millisecond network dispatch overhead.
- Engineered memory-efficient log compaction using snapshotting and write-ahead log (WAL) indexing.
- Designed split-vote prevention through randomized timer backoff intervals and term-based quorum consensus.

## Production Metrics & Engineering Tradeoffs
- Handled chaos-induced network partitions across 5-node clusters with zero split-brain state divergence.
- Sustained 45,000 committed state transactions per second under simulated packet loss of 3%.
- Reduced snapshot compaction memory spike by 64% through zero-copy ring buffer log serialization.
