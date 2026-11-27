---
title: "Real-Time Stream Analytics Gateway"
role: "Data Platform Engineer"
category: "data_engineering"
date_range: "2023 - 2024"
tech_stack: ["Python", "Apache Kafka", "ClickHouse", "Apache Flink", "Redis", "Kubernetes"]
repo_url: "https://github.com/developer/realtime-stream-analytics"
---

# Real-Time Stream Analytics Gateway

**Role**: Data Platform Engineer  
**Timeline**: 2023 - 2024  
**Tech Stack**: Python, Apache Kafka, ClickHouse, Apache Flink, Redis, Kubernetes  

## Overview
Built an event-driven stream processing pipeline to ingest, enrich, and aggregate high-velocity telemetric event data in real time with end-to-end exactly-once semantics.

## Key Accomplishments & Metrics
- Built high-throughput Kafka ingestion consumer pipeline processing over 1.2M events/sec with zero message loss and under 15ms end-to-end ingestion latency.
- Deployed stateful Flink streaming jobs with RocksDB state backends, computing tumbling window aggregations across 85 concurrent event partitions.
- Designed partitioned columnar storage schema in ClickHouse, accelerating analytical aggregation queries by 68% and shrinking storage footprint by 4.2x with ZSTD compression.
- Containerized workloads on Kubernetes with custom horizontal pod autoscalers (KEDA) based on Kafka consumer lag, preventing processing bottlenecks during 300% traffic spikes.
