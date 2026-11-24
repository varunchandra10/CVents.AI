# Project: High-Throughput Kafka Telemetry Ingestion Gateway
**Status:** In Production  
**Primary Language:** Go / Python  
**Domain:** Real-Time Streaming & Concurrency  

## Architectural Overview
Designed a distributed telemetry ingestion gateway that consumes high-volume event streams from Apache Kafka, deserializes Protocol Buffers at wire speed, and pipelines events into downstream time-series aggregators.

## Technical Specifications
- Implemented concurrent worker pools with bounded ring buffers to prevent memory ballooning during upstream traffic spikes.
- Tuned consumer group rebalance protocols using cooperative sticky assignors, eliminating consumer stall windows during container rollouts.
- Designed backpressure mechanisms using sliding-window rate limiters and TCP flow control.

## Production Metrics & Engineering Tradeoffs
- Processed 140,000 telemetry events per second across 12 pods while maintaining p99 processing latency below 12ms.
- Decreased memory consumption by 48% by transitioning from dynamic JSON reflection to code-generated Protobuf structs.
- Preserved exactly-once stream processing guarantees across partition rebalances with zero duplicate writes.
