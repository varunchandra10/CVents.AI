# Project: Kubernetes Predictive Autoscaling Custom Resource Operator
**Status:** In Production  
**Primary Language:** Go  
**Domain:** Cloud Platform & Infrastructure Orchestration  

## Architectural Overview
Developed a custom Kubernetes Operator using `controller-runtime` and Kubebuilder to implement proactive, metric-driven pod autoscaling based on Prometheus custom metrics and ARIMA predictive models.

## Technical Specifications
- Implemented Kubernetes Custom Resource Definitions (CRDs) specifying target queue depths, processing lag, and lookahead scale horizons.
- Built leader-elected reconciler loops syncing at 5-second intervals with exponential backoff on cluster API throttling.
- Integrated safety clamps and rate-of-change ceilings preventing cascading scale-out oscillations (thundering herd).

## Production Metrics & Engineering Tradeoffs
- Reduced infrastructure cloud spend by $180,000 annually by rightsizing idle compute during non-peak hours.
- Completely prevented queue backlog build-up during scheduled traffic spikes by preemptively scaling replicas 3 minutes in advance.
- Deployed across 6 production clusters managing over 800 microservice deployments with zero operator crashes.
