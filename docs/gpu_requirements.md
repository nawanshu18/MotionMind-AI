# MotionMind AI - GPU Requirements

## Overview

This document details the GPU hardware requirements for running Wan 2.2 video generation via ComfyUI and the MotionMind AI engine.

## Minimum Requirements

### Absolute Minimum (CPU Only)
| Component | Specification |
|-----------|---------------|
| CPU | AVX2 support (Intel Haswell 2013+, AMD Zen 2017+) |
| RAM | 16 GB system RAM |
| OS | Linux (recommended), Windows 10/11, macOS |
| Python | 3.10+ |
| Expected Speed | 30-60 minutes per 5-second video |

**Note**: CPU-only generation is technically possible but not practical for production use.

### Minimum GPU (Entry Level)
| Component | Specification |
|-----------|---------------|
| GPU | NVIDIA RTX 3060 12GB / RTX 4060 8GB* |
| VRAM | 8 GB (with offloading), 12 GB (comfortable) |
| CUDA | 12.1+ |
| Driver | 550+ |
| Expected Speed | 3-8 minutes per 5-second video |

*RTX 4060 8GB requires `--lowvram --cpuvae` flags

---

## Recommended Configurations

### Budget Build (~$800-1200 GPU)
| Component | Specification |
|-----------|---------------|
| GPU | NVIDIA RTX 3060 12GB (used ~$250) or RTX 4060 Ti 16GB (~$450) |
| VRAM | 12-16 GB |
| System RAM | 32 GB |
| Storage | NVMe SSD 500 GB+ |
| Expected Speed | 2-4 minutes per 5-second video |

### Mid-Range Build (~$1500-2000 GPU)
| Component | Specification |
|-----------|---------------|
| GPU | NVIDIA RTX 4070 Ti Super 16GB or RTX 4080 16GB |
| VRAM | 16 GB |
| System RAM | 32-64 GB |
| Storage | NVMe SSD 1 TB+ |
| Expected Speed | 1-2 minutes per 5-second video |

### High-End Build (~$2000+ GPU)
| Component | Specification |
|-----------|---------------|
| GPU | NVIDIA RTX 4090 24GB |
| VRAM | 24 GB |
| System RAM | 64-128 GB |
| Storage | NVMe SSD 2 TB+ |
| Expected Speed | 30-60 seconds per 5-second video |

### Professional/Server (Multi-GPU)
| Component | Specification |
|-----------|---------------|
| GPU | 2x RTX 4090 24GB or 1x RTX 6000 Ada 48GB / A100 80GB |
| VRAM | 48-80 GB per GPU |
| System RAM | 128-256 GB |
| Storage | NVMe RAID 4 TB+ |
| Expected Speed | 10-30 seconds per 5-second video (parallel) |

---

## VRAM Usage Breakdown

### Model Memory Footprint

| Model | FP16 Size | FP8/Quantized | Notes |
|-------|-----------|---------------|-------|
| Wan 2.2 UNet (5B) | ~10 GB | ~5 GB (experimental) | Main model |
| UMT5 XXL (CLIP) | ~18 GB | ~2 GB (FP8) | Text encoder |
| VAE | ~400 MB | ~400 MB | Decoder |

### Total VRAM by Configuration

| Configuration | UNet | CLIP | VAE | Overhead | Total |
|--------------|------|------|-----|----------|-------|
| Full GPU (no offload) | 10 GB | 2 GB | 0.4 GB | 2-4 GB | 14-16 GB |
| CLIP on CPU (`--cpuvae` not for CLIP) | 10 GB | 0 GB* | 0.4 GB | 1-2 GB | 11-12 GB |
| VAE on CPU (`--cpuvae`) | 10 GB | 2 GB | 0 GB | 1-2 GB | 13-14 GB |
| Low VRAM (`--lowvram`) | 5-8 GB** | 0-2 GB | 0-0.4 GB | 1-2 GB | 6-12 GB |

*CLIP can be offloaded with ComfyUI model offloading settings
**Low VRAM offloads parts of UNet to CPU during sampling

---

## ComfyUI Launch Flags for VRAM Optimization

### VRAM Profiles

```bash
# 8-10 GB VRAM - Minimum
python main.py --lowvram --cpuvae

# 10-12 GB VRAM - Low
python main.py --lowvram

# 12-16 GB VRAM - Normal
python main.py --normalvram

# 16-24 GB VRAM - High
python main.py --highvram

# 24+ GB VRAM - Maximum
python main.py --highvram --disable-smart-memory
```

### Additional Optimization Flags

```bash
# Disable smart memory management (RTX 40-series)
--disable-smart-memory

# Force FP16 (default)
--fp16

# Force BF16 (Ampere+ only, may be faster)
--bf16

# Enable xformers memory efficient attention
--xformers

# Disable xformers
--disable-xformers

# Set specific GPU (multi-GPU systems)
--gpu 0

# CPU only
--cpu
```

---

## Performance Benchmarks (Estimated)

### Generation Time for 5s Video (121 frames, 1280x704, 24fps, 20 steps)

| GPU | VRAM | Flags | Time | Notes |
|-----|------|-------|------|-------|
| CPU (i7-12700) | N/A | `--cpu` | 1800-3600s | Not recommended |
| RTX 3060 12GB | 12 GB | `--lowvram` | 240-480s | Budget option |
| RTX 4060 Ti 16GB | 16 GB | `--normalvram` | 180-300s | Good value |
| RTX 3080 10GB | 10 GB | `--lowvram --cpuvae` | 300-420s | VRAM limited |
| RTX 3090 24GB | 24 GB | `--highvram` | 90-150s | Previous gen king |
| RTX 4070 Ti 12GB | 12 GB | `--normalvram` | 120-180s | Ada efficiency |
| RTX 4080 16GB | 16 GB | `--highvram` | 60-100s | Sweet spot |
| RTX 4090 24GB | 24 GB | `--highvram --disable-smart-memory` | 30-60s | Current best |
| A100 40GB | 40 GB | `--highvram` | 20-40s | Server grade |
| A100 80GB | 80 GB | `--highvram` | 15-30s | Best |
| H100 80GB | 80 GB | `--highvram --bf16` | 10-20s | Next gen |

### Scaling with Parameters

| Parameter Change | Time Impact |
|------------------|-------------|
| 1280x704 → 896x512 | ~40% faster |
| 20 steps → 15 steps | ~25% faster |
| 20 steps → 30 steps | ~50% slower |
| 5s → 10s (241 frames) | ~2x slower |
| 24 fps → 16 fps | ~15% faster (fewer frames) |
| Batch 1 → Batch 2 | ~1.8x slower |

---

## Cloud GPU Options

### Pay-Per-Use (Good for Testing)

| Provider | GPU | Price/Hour | Notes |
|----------|-----|------------|-------|
| RunPod | RTX 4090 | $0.69-0.99 | Community cloud |
| RunPod | A100 40GB | $1.19-1.64 | Reliable |
| RunPod | A100 80GB | $2.50-3.50 | Best performance |
| Lambda Labs | RTX 4090 | $0.80 | Good availability |
| Lambda Labs | A100 40GB | $1.50 | On-demand |
| Vast.ai | RTX 4090 | $0.40-0.80 | Spot instances |
| Vast.ai | A100 80GB | $1.50-3.00 | Bid-based |
| Google Colab Pro | T4/A100 | $10/mo | Limited time |
| Paperspace | RTX 4000 | $0.50 | Gradient |

### Persistent Instances (Production)

| Provider | GPU | Price/Month | Notes |
|----------|-----|-------------|-------|
| Lambda Labs | RTX 4090 | ~$1500 | Dedicated |
| Lambda Labs | A100 40GB | ~$2500 | Dedicated |
| RunPod | RTX 4090 | ~$500 | Secure cloud |
| AWS | g5.xlarge (A10G) | ~$1000 | On-demand |
| AWS | p4d.24xlarge (8x A100) | ~$30,000 | Reserved |
| Google Cloud | A2 (A100) | ~$2500 | On-demand |
| Azure | NCas_T4_v3 | ~$1000 | On-demand |

---

## Hardware Compatibility Matrix

### NVIDIA GPU Support

| GPU Series | Architecture | CUDA | FP16 | BF16 | FP8 | Recommended |
|------------|--------------|------|------|------|-----|-------------|
| GTX 10xx | Pascal | 11+ | ✓ | ✗ | ✗ | ✗ (VRAM) |
| RTX 20xx | Turing | 11+ | ✓ | ✗ | ✗ | ✗ (VRAM) |
| RTX 30xx | Ampere | 11+ | ✓ | ✓ | ✗ | ✓ (12GB+) |
| RTX 40xx | Ada | 12+ | ✓ | ✓ | ✓ | ✓✓✓ |
| RTX 50xx | Blackwell | 12+ | ✓ | ✓ | ✓ | TBD |

### AMD GPU Support (ROCm)

| GPU Series | Architecture | ROCm | Status |
|------------|--------------|------|--------|
| RX 6000 | RDNA2 | 5.7+ | Experimental |
| RX 7000 | RDNA3 | 6.0+ | Experimental |
| MI200/300 | CDNA | 5.7+ | Server only |

**Note**: Wan 2.2 on AMD requires PyTorch ROCm build and ComfyUI with DirectML/ROCm support. Not officially tested.

### Intel GPU Support

| GPU | Architecture | Support |
|-----|--------------|---------|
| Arc A770 | Xe-HPG | Experimental (IPEX) |
| Iris Xe | Xe-LP | CPU fallback only |
| Data Center GPU | Xe-HPC | Experimental |

---

## System Configuration Recommendations

### Motherboard/PCIe

| Requirement | Specification |
|-------------|---------------|
| PCIe Slot | x16 3.0+ (x16 4.0 recommended) |
| Lane Count | 16 lanes to GPU |
| Multi-GPU | x8/x8 or x16/x16 (PLX switch) |

### Power Supply

| GPU | Recommended PSU |
|-----|-----------------|
| RTX 3060 12GB | 550W 80+ Bronze |
| RTX 4070 Ti | 750W 80+ Gold |
| RTX 4080 | 850W 80+ Gold |
| RTX 4090 | 1000W 80+ Gold |
| 2x RTX 4090 | 1600W 80+ Platinum |

### Cooling

| Configuration | Cooling |
|---------------|---------|
| Single GPU | 2-3 case fans + GPU cooler |
| Dual GPU | Liquid cooling recommended |
| Server | Rack mount with directed airflow |

### Storage

| Tier | Specification |
|------|---------------|
| OS/Models | NVMe Gen4 1 TB+ |
| Outputs | NVMe Gen3/4 2 TB+ |
| Cache | RAM disk (optional, 32 GB+) |

---

## Cost-Performance Analysis

### Cost per Video (5s, 1280x704, 24fps)

| Setup | Hardware Cost | Time/Video | Videos/Hour | Cost/Video (1yr depreciation) |
|-------|--------------|------------|-------------|-------------------------------|
| RTX 3060 12GB (used) | $250 | 5 min | 12 | $0.02 |
| RTX 4060 Ti 16GB | $450 | 3 min | 20 | $0.02 |
| RTX 4070 Ti 16GB | $800 | 2 min | 30 | $0.03 |
| RTX 4080 16GB | $1000 | 1.5 min | 40 | $0.03 |
| RTX 4090 24GB | $1800 | 0.75 min | 80 | $0.03 |
| RunPod A100 80GB | $3.50/hr | 0.5 min | 120 | $0.03 |

**Conclusion**: RTX 4090 provides best absolute performance. RTX 3060 12GB used provides best cost-efficiency for batch workloads.

---

## Troubleshooting GPU Issues

### Common Errors

| Error | Cause | Solution |
|-------|-------|----------|
| `CUDA out of memory` | VRAM exhausted | Use `--lowvram --cpuvae`, reduce resolution |
| `CUDA error: device-side assert` | Kernel crash | Update drivers, check PyTorch/CUDA match |
| `RuntimeError: CUDA error: illegal memory access` | Memory corruption | Restart ComfyUI, check overclocking |
| `torch not compiled with CUDA` | Wrong PyTorch | Reinstall with CUDA index URL |
| `NVIDIA driver version mismatch` | Driver/CUDA mismatch | Update driver to 550+ |
| `Slow generation` | Wrong flags | Use `--highvram --disable-smart-memory` for 4090 |

### Monitoring Tools

```bash
# GPU utilization
nvidia-smi -l 1

# Detailed monitoring
nvidia-smi dmon -s pucvmet

# Python monitoring
pip install gpustat
gpustat -i 1

# ComfyUI built-in
# Check "Preview" → "System Stats" in UI
```

---

## Future Hardware Considerations

### Upcoming GPUs (2025-2026)

| GPU | Expected VRAM | Expected Perf | Notes |
|-----|---------------|---------------|-------|
| RTX 5090 | 32 GB GDDR7 | 2x 4090 | Blackwell |
| RTX 5080 | 24 GB GDDR7 | 1.5x 4090 | Blackwell |
| RTX 6000 Ada | 48 GB | 2x 4090 | Workstation |
| Blackwell Server | 192 GB HBM3e | 4x A100 | GB200 NVL72 |

### Model Evolution

| Trend | Impact |
|-------|--------|
| Model distillation | 1.3B/2B variants for consumer GPUs |
| FP4/INT4 quantization | 4x VRAM reduction |
| Sparse attention | 2x speedup for long videos |
| Video VAE improvements | Better temporal compression |

---

## Summary Recommendations

| Use Case | Recommended GPU |
|----------|-----------------|
| Learning/Experimentation | RTX 3060 12GB (used) |
| Hobbyist/Prosumer | RTX 4060 Ti 16GB or RTX 4070 Ti Super |
| Professional/Small Studio | RTX 4080 16GB or RTX 4090 24GB |
| Production/Enterprise | 2x RTX 4090 or A100 80GB |
| Cloud/Burst | RunPod A100 80GB spot |
| CI/CD Testing | RunPod RTX 4090 per job |

**Bottom Line**: For MotionMind AI with Wan 2.2, **12 GB VRAM is the practical minimum**, **16 GB is comfortable**, and **24 GB+ is ideal** for fast iteration.