---
title: "DermSemble: Dual-Stream Deep Learning for Dermatology Triage (B.Tech Capstone)"
role: "Lead Machine Learning Engineer"
date_range: "2023 - 2024"
category: "ai_ml"
repo_url: "https://github.com/varunchandra10/DermSemble"
technologies: ["PyTorch", "ConvNeXt-Tiny", "Swin-Tiny", "ONNX Runtime", "FastAPI", "Python", "Docker"]
---

# DermSemble: Dual-Stream Deep Learning for Dermatology Triage (B.Tech Capstone)

**Role**: Lead Machine Learning Engineer  
**Timeline**: 2023 - 2024  
**Repository**: https://github.com/varunchandra10/DermSemble  
**Tech Stack**: PyTorch, ConvNeXt-Tiny, Swin-Tiny, ONNX Runtime, FastAPI, Python, Docker  

## Overview
A dual-architecture deep learning system combining convolutional and vision transformer models for automated clinical classification across 25 dermatological conditions.

## Key Contributions & Achievements
- Built a dual-stream ensemble (ConvNeXt-Tiny + Swin-Tiny) with calibrated soft voting across 25 disease classes on 22,991 images, achieving 75.52% Top-1 accuracy and 89.28% Top-3 recall.
- Applied post-training INT8 quantization with ONNX Runtime for 11.3x compression (57.2 MB) and 7.2 ms GPU latency; served via FastAPI endpoints.
- Evaluated model interpretability with Grad-CAM and integrated test-time augmentation to increase clinical classification confidence.
