---
title: "E-SGCD: Explainable Change Detection for Satellite Imagery (M.Tech Thesis)"
role: "Deep Learning Researcher & Graduate Student"
date_range: "July 2024 - May 2026"
category: "ai_ml"
repo_url: "https://github.com/varunchandra10/ESGCD_Mtech_project"
technologies: ["PyTorch", "Swin-Tiny", "RemoteCLIP", "FiLM", "Torchvision", "Grad-CAM", "Python"]
---

# E-SGCD: Explainable Change Detection for Satellite Imagery (M.Tech Thesis)

**Role**: Deep Learning Researcher & Graduate Student  
**Timeline**: July 2024 - May 2026  
**Repository**: https://github.com/varunchandra10/ESGCD_Mtech_project  
**Tech Stack**: PyTorch, Swin-Tiny, RemoteCLIP, FiLM, Torchvision, Grad-CAM, Python  

## Overview
M.Tech thesis project developing an edge-deployable, multimodal deep learning architecture for bitemporal satellite change detection, achieving state-of-the-art accuracy with minimal memory footprint.

## Key Contributions & Achievements
- Designed an edge-deployable multimodal architecture pairing a Siamese Swin-Tiny with a frozen RemoteCLIP (ViT-B/16), replacing quadratic cross-attention with FiLM affine conditioning.
- Limited the model to 32.5M trainable parameters (<5.8 GB peak VRAM on an 8 GB GPU) with FiLM conditioning in <0.21 ms, matching 91.5M-parameter foundation baselines.
- Reached 90.97% F1, 83.81% IoU, and 93.21% precision on the LEVIR-CD satellite benchmark.
- Published research in Springer Nature (Journal of Electrical Systems and Information Technology, 2026).
