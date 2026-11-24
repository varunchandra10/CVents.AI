# Project: Linux eBPF Low-Latency Network Firewall & XDP Packet Filter
**Status:** In Production  
**Primary Language:** C / Go  
**Domain:** Systems Networking & Kernel Infrastructure  

## Architectural Overview
Architected a kernel-space packet filtering and DDoS mitigation firewall using Linux eBPF (Extended Berkeley Packet Filter) and eXpress Data Path (XDP) hooked into network device drivers.

## Technical Specifications
- Implemented BPF verification-compliant packet parser in restricted C to inspect TCP/UDP IP headers at the network interface card (NIC) driver layer before socket buffer allocation.
- Built a userspace control plane in Go using `cilium/ebpf` to dynamically update hash maps with blacklisted CIDRs and rate limits.
- Designed lockless per-CPU ring buffers for zero-copy transmission of packet telemetry to userspace collectors.

## Production Metrics & Engineering Tradeoffs
- Filtered and dropped 8.5 million malicious packets per second at line rate with zero CPU softirq starvation.
- Lowered ingress packet processing overhead from 3.2 microseconds to 180 nanoseconds compared to `iptables` and `nftables`.
- Maintained 100% kernel stability with zero kernel panics across 180 continuous operating days.
