---
title: "Distributed Key-Value Storage Engine"
role: "Lead Systems Engineer"
category: "systems"
date_range: "2023 - 2024"
tech_stack: ["Go", "Raft", "RocksDB", "gRPC", "Protobuf", "Docker"]
repo_url: "https://github.com/developer/distributed-kv-store"
---

# Distributed Key-Value Storage Engine

**Role**: Lead Systems Engineer  
**Timeline**: 2023 - 2024  
**Tech Stack**: Go, Raft, RocksDB, gRPC, Protobuf, Docker  

## Overview
Engineered a high-availability, partitioned, fault-tolerant distributed key-value storage engine based on the Raft consensus protocol. Designed for line-rate read/write throughput with zero data loss under network partitions.

## Key Accomplishments & Metrics
- Implemented Raft consensus protocol from scratch with leader election, log replication, and snapshotting, sustaining 99.99% availability during simulated network split-brain partitions.
- Integrated RocksDB as local LSM-tree persistence layer, achieving 45,000 req/s throughput with sub-5ms p99 read latency across 5-node clusters.
- Optimized gRPC transport with custom Protobuf serialization, cutting network serialization overhead by 38% compared to standard JSON over HTTP/2.
- Designed automated dynamic cluster membership rebalancing and heartbeat health monitoring, reducing partition recovery time to under 800ms.
