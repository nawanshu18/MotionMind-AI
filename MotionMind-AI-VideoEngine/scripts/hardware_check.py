"""
scripts/hardware_check.py
==========================

Hardware inspection script — Phase 2.

Detects system hardware and produces a report used in Phase 3 to
select the most compatible local video generation model.

Usage
-----
    python scripts/hardware_check.py
    python scripts/hardware_check.py --save   # also writes hardware_report.txt

No large downloads. No model weights. Read-only system inspection only.
"""

import sys
import os
import platform
import subprocess
import json
import argparse
from pathlib import Path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run(cmd: list[str], timeout: int = 10) -> str:
    """Run a subprocess and return stdout. Returns empty string on failure."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip()
    except Exception:
        return ""


def _gb(bytes_val: int) -> float:
    return round(bytes_val / (1024 ** 3), 2)


def _mb(bytes_val: int) -> float:
    return round(bytes_val / (1024 ** 2), 1)


# ---------------------------------------------------------------------------
# Collection functions
# ---------------------------------------------------------------------------

def get_os_info() -> dict:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "architecture": platform.machine(),
        "node": platform.node(),
    }


def get_python_info() -> dict:
    return {
        "version": platform.python_version(),
        "full": sys.version,
        "executable": sys.executable,
        "implementation": platform.python_implementation(),
    }


def get_cpu_info() -> dict:
    info = {
        "physical_cores": None,
        "logical_cores": None,
        "model": "Unknown",
        "frequency_mhz": None,
    }

    try:
        import psutil
        info["physical_cores"] = psutil.cpu_count(logical=False)
        info["logical_cores"] = psutil.cpu_count(logical=True)
        freq = psutil.cpu_freq()
        if freq:
            info["frequency_mhz"] = round(freq.max, 1)
    except ImportError:
        pass

    # Try to get CPU model name
    if platform.system() == "Windows":
        try:
            import subprocess
            result = subprocess.run(
                ["powershell", "-Command",
                 "Get-WmiObject Win32_Processor | Select-Object -ExpandProperty Name"],
                capture_output=True, text=True, timeout=10
            )
            name = result.stdout.strip()
            if name:
                info["model"] = name
        except Exception:
            pass
    elif platform.system() == "Linux":
        out = _run(["cat", "/proc/cpuinfo"])
        for line in out.splitlines():
            if "model name" in line.lower():
                info["model"] = line.split(":", 1)[1].strip()
                break
    elif platform.system() == "Darwin":
        info["model"] = _run(["sysctl", "-n", "machdep.cpu.brand_string"])

    return info


def get_ram_info() -> dict:
    info = {"total_gb": None, "available_gb": None, "used_gb": None}
    try:
        import psutil
        vm = psutil.virtual_memory()
        info["total_gb"] = _gb(vm.total)
        info["available_gb"] = _gb(vm.available)
        info["used_gb"] = _gb(vm.used)
    except ImportError:
        pass
    return info


def get_disk_info() -> dict:
    """Check disk space on the drive where this script lives."""
    info = {"path": None, "total_gb": None, "free_gb": None, "used_gb": None}
    try:
        import psutil
        path = Path(__file__).resolve().anchor
        usage = psutil.disk_usage(path)
        info["path"] = str(path)
        info["total_gb"] = _gb(usage.total)
        info["free_gb"] = _gb(usage.free)
        info["used_gb"] = _gb(usage.used)
    except Exception:
        pass
    return info


def get_gpu_info() -> list[dict]:
    """
    Detect GPUs.
    First tries nvidia-smi for NVIDIA GPUs.
    Falls back to WMI (Windows) to detect all GPUs including Intel/AMD integrated.
    """
    gpus = []

    # --- NVIDIA via nvidia-smi ---
    smi_out = _run([
        "nvidia-smi",
        "--query-gpu=index,name,driver_version,memory.total,memory.free,memory.used,compute_cap",
        "--format=csv,noheader,nounits",
    ], timeout=15)

    if smi_out:
        for line in smi_out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 7:
                try:
                    gpus.append({
                        "index": int(parts[0]),
                        "name": parts[1],
                        "driver_version": parts[2],
                        "type": "NVIDIA",
                        "vram_total_mb": float(parts[3]),
                        "vram_free_mb": float(parts[4]),
                        "vram_used_mb": float(parts[5]),
                        "vram_total_gb": round(float(parts[3]) / 1024, 2),
                        "vram_free_gb": round(float(parts[4]) / 1024, 2),
                        "compute_capability": parts[6],
                        "cuda_capable": True,
                    })
                except (ValueError, IndexError):
                    pass

    # --- All GPUs via WMI (Windows only) ---
    if platform.system() == "Windows":
        try:
            ps_cmd = (
                "Get-WmiObject Win32_VideoController | "
                "Select-Object Name, AdapterRAM, DriverVersion | "
                "ConvertTo-Json"
            )
            out = _run(["powershell", "-Command", ps_cmd], timeout=15)
            if out:
                import json as _json
                # WMI may return a single object or list
                wmi_data = _json.loads(out)
                if isinstance(wmi_data, dict):
                    wmi_data = [wmi_data]
                for i, entry in enumerate(wmi_data):
                    name = entry.get("Name", "Unknown GPU")
                    adapter_ram = entry.get("AdapterRAM") or 0
                    driver = entry.get("DriverVersion", "Unknown")
                    vram_gb = round(adapter_ram / (1024 ** 3), 2)
                    is_nvidia = "nvidia" in name.lower()
                    is_intel = "intel" in name.lower()
                    is_amd = "amd" in name.lower() or "radeon" in name.lower()
                    gpu_type = "NVIDIA" if is_nvidia else ("Intel" if is_intel else ("AMD" if is_amd else "Unknown"))
                    # Only add if not already found by nvidia-smi
                    already_found = any(g["name"].lower() in name.lower() for g in gpus)
                    if not already_found:
                        gpus.append({
                            "index": len(gpus),
                            "name": name,
                            "driver_version": driver,
                            "type": gpu_type,
                            "vram_total_gb": vram_gb,
                            "vram_total_mb": round(adapter_ram / (1024 ** 2), 1),
                            "vram_free_gb": None,
                            "compute_capability": "N/A",
                            "cuda_capable": is_nvidia,
                        })
        except Exception:
            pass

    return gpus


def get_cuda_info() -> dict:
    """
    Check CUDA availability via PyTorch if installed,
    and via nvcc as a fallback.
    """
    info = {
        "pytorch_installed": False,
        "pytorch_version": None,
        "cuda_available": False,
        "cuda_version_pytorch": None,
        "cudnn_version": None,
        "device_count": 0,
        "devices": [],
        "nvcc_version": None,
    }

    # PyTorch check
    try:
        import torch
        info["pytorch_installed"] = True
        info["pytorch_version"] = torch.__version__
        info["cuda_available"] = torch.cuda.is_available()

        if torch.cuda.is_available():
            info["cuda_version_pytorch"] = torch.version.cuda
            info["device_count"] = torch.cuda.device_count()
            try:
                info["cudnn_version"] = str(torch.backends.cudnn.version())
            except Exception:
                pass
            for i in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(i)
                info["devices"].append({
                    "index": i,
                    "name": props.name,
                    "vram_total_gb": round(props.total_memory / (1024 ** 3), 2),
                    "compute_capability": f"{props.major}.{props.minor}",
                    "multi_processor_count": props.multi_processor_count,
                })
    except ImportError:
        pass

    # nvcc fallback for CUDA version
    nvcc_out = _run(["nvcc", "--version"])
    if nvcc_out:
        for line in nvcc_out.splitlines():
            if "release" in line.lower():
                info["nvcc_version"] = line.strip()
                break

    return info


def get_ffmpeg_info() -> dict:
    """Check whether FFmpeg and FFprobe are on PATH."""
    info = {
        "ffmpeg_available": False,
        "ffprobe_available": False,
        "ffmpeg_version": None,
        "ffprobe_version": None,
    }

    ffmpeg_out = _run(["ffmpeg", "-version"])
    if ffmpeg_out:
        info["ffmpeg_available"] = True
        first_line = ffmpeg_out.splitlines()[0] if ffmpeg_out else ""
        info["ffmpeg_version"] = first_line

    ffprobe_out = _run(["ffprobe", "-version"])
    if ffprobe_out:
        info["ffprobe_available"] = True
        first_line = ffprobe_out.splitlines()[0] if ffprobe_out else ""
        info["ffprobe_version"] = first_line

    return info


# ---------------------------------------------------------------------------
# Model compatibility assessment
# ---------------------------------------------------------------------------

def assess_model_compatibility(gpus: list[dict], ram: dict, cuda: dict) -> list[dict]:
    """
    Based on detected hardware, assess compatibility with each candidate model.
    Returns a list of assessments sorted by recommendation priority.
    """

    vram_gb = 0.0
    if cuda.get("devices"):
        # Use PyTorch-reported VRAM (most accurate)
        vram_gb = cuda["devices"][0]["vram_total_gb"]
    elif gpus:
        # Fall back to nvidia-smi
        vram_gb = gpus[0].get("vram_total_gb", 0.0)

    ram_gb = ram.get("total_gb") or 0.0

    candidates = [
        {
            "model": "Wan 2.2 (full, 14B)",
            "vram_required_gb": 20.0,
            "ram_required_gb": 32.0,
            "model_size_gb": 14.0,
            "licence": "Apache 2.0 (commercial OK)",
            "comfyui_nodes": "ComfyUI-WanVideoWrapper",
            "quality": "Highest",
            "speed": "Slow on <24GB VRAM",
        },
        {
            "model": "Wan 2.2 (lite/1.3B)",
            "vram_required_gb": 8.0,
            "ram_required_gb": 16.0,
            "model_size_gb": 2.5,
            "licence": "Apache 2.0 (commercial OK)",
            "comfyui_nodes": "ComfyUI-WanVideoWrapper",
            "quality": "Good",
            "speed": "Medium on 8GB VRAM",
        },
        {
            "model": "Wan 2.1 (14B)",
            "vram_required_gb": 18.0,
            "ram_required_gb": 32.0,
            "model_size_gb": 14.0,
            "licence": "Apache 2.0 (commercial OK)",
            "comfyui_nodes": "ComfyUI-WanVideoWrapper",
            "quality": "High",
            "speed": "Slow on <24GB VRAM",
        },
        {
            "model": "LTX-Video (2B)",
            "vram_required_gb": 6.0,
            "ram_required_gb": 16.0,
            "model_size_gb": 4.0,
            "licence": "LTX Community Licence (non-commercial / research)",
            "comfyui_nodes": "ComfyUI-LTXVideo",
            "quality": "Good",
            "speed": "Fast",
        },
        {
            "model": "CogVideoX-5B",
            "vram_required_gb": 12.0,
            "ram_required_gb": 32.0,
            "model_size_gb": 10.0,
            "licence": "Apache 2.0 (commercial OK)",
            "comfyui_nodes": "CogVideoX ComfyUI nodes",
            "quality": "Medium-High",
            "speed": "Medium",
        },
        {
            "model": "AnimateDiff + SDXL (fallback)",
            "vram_required_gb": 8.0,
            "ram_required_gb": 16.0,
            "model_size_gb": 7.0,
            "licence": "CreativeML RAIL-M (conditional commercial)",
            "comfyui_nodes": "ComfyUI-AnimateDiff-Evolved",
            "quality": "Low-Medium",
            "speed": "Medium",
        },
    ]

    results = []
    for c in candidates:
        vram_ok = vram_gb >= c["vram_required_gb"]
        ram_ok = ram_gb >= c["ram_required_gb"]
        cuda_ok = cuda.get("cuda_available", False)

        if vram_ok and ram_ok and cuda_ok:
            status = "COMPATIBLE"
        elif not cuda_ok:
            status = "NO CUDA"
        elif not vram_ok:
            status = f"INSUFFICIENT VRAM (need {c['vram_required_gb']}GB, have {vram_gb:.1f}GB)"
        else:
            status = f"INSUFFICIENT RAM (need {c['ram_required_gb']}GB, have {ram_gb:.1f}GB)"

        results.append({**c, "status": status, "detected_vram_gb": vram_gb, "detected_ram_gb": ram_gb})

    return results


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------

def format_report(os_info, python_info, cpu_info, ram_info, disk_info,
                  gpus, cuda_info, ffmpeg_info, compatibility) -> str:
    lines = []
    W = 64

    def sep(char="="):
        lines.append(char * W)

    def header(text):
        sep()
        lines.append(f"  {text}")
        sep()

    def row(label, value):
        lines.append(f"  {label:<28} {value}")

    sep()
    lines.append("  MotionMind AI Video Engine — Hardware Report")
    lines.append("  Phase 2: Hardware Inspection")
    sep()
    lines.append("")

    # OS
    header("Operating System")
    row("System:", f"{os_info['system']} {os_info['release']}")
    row("Version:", os_info['version'][:50])
    row("Architecture:", os_info['architecture'])
    lines.append("")

    # Python
    header("Python")
    row("Version:", python_info['version'])
    row("Implementation:", python_info['implementation'])
    row("Executable:", python_info['executable'][:55])
    lines.append("")

    # CPU
    header("CPU")
    row("Model:", cpu_info['model'][:50])
    row("Physical cores:", str(cpu_info['physical_cores'] or "Unknown"))
    row("Logical cores:", str(cpu_info['logical_cores'] or "Unknown"))
    if cpu_info['frequency_mhz']:
        row("Max frequency:", f"{cpu_info['frequency_mhz']} MHz")
    lines.append("")

    # RAM
    header("System RAM")
    row("Total:", f"{ram_info['total_gb']} GB" if ram_info['total_gb'] else "Unknown")
    row("Available:", f"{ram_info['available_gb']} GB" if ram_info['available_gb'] else "Unknown")
    row("Used:", f"{ram_info['used_gb']} GB" if ram_info['used_gb'] else "Unknown")
    lines.append("")

    # Disk
    header("Disk Space")
    row("Drive:", disk_info['path'] or "Unknown")
    row("Total:", f"{disk_info['total_gb']} GB" if disk_info['total_gb'] else "Unknown")
    row("Free:", f"{disk_info['free_gb']} GB" if disk_info['free_gb'] else "Unknown")
    lines.append("")

    # GPU
    header("GPU")
    if gpus:
        for gpu in gpus:
            gpu_type = gpu.get("type", "Unknown")
            cuda_tag = " [CUDA-capable]" if gpu.get("cuda_capable") else " [No CUDA]"
            row(f"GPU {gpu['index']}:", f"{gpu['name']}{cuda_tag}")
            row("  Type:", gpu_type)
            row("  Driver version:", gpu.get('driver_version', 'Unknown'))
            vram_gb = gpu.get('vram_total_gb', 0)
            vram_mb = gpu.get('vram_total_mb', 0)
            row("  VRAM (reported):", f"{vram_gb} GB ({vram_mb:.0f} MB)")
            if gpu.get('vram_free_gb') is not None:
                row("  VRAM free:", f"{gpu['vram_free_gb']} GB")
            row("  Compute capability:", gpu.get('compute_capability', 'N/A'))
            if not gpu.get("cuda_capable"):
                lines.append(f"  NOTE: {gpu['name']} does not support CUDA.")
                lines.append("        CUDA-based video generation models will not run on this GPU.")
    else:
        lines.append("  No GPU detected.")
    lines.append("")

    # CUDA / PyTorch
    header("CUDA / PyTorch")
    row("PyTorch installed:", "Yes" if cuda_info['pytorch_installed'] else "No")
    if cuda_info['pytorch_installed']:
        row("PyTorch version:", cuda_info['pytorch_version'] or "Unknown")
        row("CUDA available:", "Yes" if cuda_info['cuda_available'] else "No")
        if cuda_info['cuda_available']:
            row("CUDA version:", cuda_info['cuda_version_pytorch'] or "Unknown")
            row("cuDNN version:", cuda_info['cudnn_version'] or "Unknown")
            row("CUDA device count:", str(cuda_info['device_count']))
            for d in cuda_info['devices']:
                row(f"  Device {d['index']}:", d['name'])
                row("    VRAM:", f"{d['vram_total_gb']} GB")
                row("    Compute:", d['compute_capability'])
        else:
            lines.append("  PyTorch is installed but CUDA is NOT available.")
            lines.append("  This means PyTorch was installed as CPU-only,")
            lines.append("  OR your NVIDIA drivers are not compatible.")
    else:
        lines.append("  PyTorch is NOT installed yet.")
        lines.append("  Install after approving a model in Phase 3.")
    if cuda_info['nvcc_version']:
        row("nvcc:", cuda_info['nvcc_version'][:50])
    lines.append("")

    # FFmpeg
    header("FFmpeg / FFprobe")
    row("FFmpeg available:", "Yes" if ffmpeg_info['ffmpeg_available'] else "No")
    row("FFprobe available:", "Yes" if ffmpeg_info['ffprobe_available'] else "No")
    if ffmpeg_info['ffmpeg_version']:
        row("FFmpeg version:", ffmpeg_info['ffmpeg_version'][:50])
    if not ffmpeg_info['ffprobe_available']:
        lines.append("  ACTION NEEDED: Install FFmpeg from https://ffmpeg.org/download.html")
        lines.append("  Add it to your system PATH.")
    lines.append("")

    # Model compatibility
    sep()
    lines.append("  Model Compatibility Assessment")
    sep()
    lines.append("")

    compatible = [c for c in compatibility if c['status'] == "COMPATIBLE"]
    incompatible = [c for c in compatibility if c['status'] != "COMPATIBLE"]

    if compatible:
        lines.append("  COMPATIBLE models (can run on your hardware):")
        lines.append("")
        for c in compatible:
            lines.append(f"    [OK]  {c['model']}")
            lines.append(f"          VRAM: {c['vram_required_gb']}GB required | Quality: {c['quality']} | Speed: {c['speed']}")
            lines.append(f"          Licence: {c['licence']}")
            lines.append(f"          ComfyUI nodes: {c['comfyui_nodes']}")
            lines.append("")
    else:
        lines.append("  No models are fully compatible with detected hardware.")
        lines.append("")

    if incompatible:
        lines.append("  INCOMPATIBLE models:")
        lines.append("")
        for c in incompatible:
            lines.append(f"    [--]  {c['model']}")
            lines.append(f"          Reason: {c['status']}")
            lines.append("")

    # Summary and recommendation
    sep()
    lines.append("  RECOMMENDATION")
    sep()
    lines.append("")

    vram = compatibility[0]['detected_vram_gb'] if compatibility else 0.0
    ram = compatibility[0]['detected_ram_gb'] if compatibility else 0.0
    cuda_ok = cuda_info.get('cuda_available', False)
    pytorch_ok = cuda_info.get('pytorch_installed', False)

    if not cuda_ok and not gpus:
        lines.append("  No compatible NVIDIA GPU detected.")
        lines.append("  Video generation with local models requires a CUDA-capable")
        lines.append("  NVIDIA GPU. CPU-only generation is impractically slow")
        lines.append("  (hours per clip instead of minutes).")
        lines.append("")
        lines.append("  Options:")
        lines.append("    1. Confirm your GPU drivers are correctly installed.")
        lines.append("    2. If using an AMD or Intel GPU, check ROCm or IPEX support")
        lines.append("       separately (not covered by this engine's current scope).")
    elif compatible:
        best = compatible[0]
        lines.append(f"  Recommended model: {best['model']}")
        lines.append(f"  Detected VRAM:     {vram:.1f} GB")
        lines.append(f"  Detected RAM:      {ram:.1f} GB")
        lines.append(f"  Licence:           {best['licence']}")
        lines.append(f"  ComfyUI nodes:     {best['comfyui_nodes']}")
        lines.append("")
        lines.append("  Next steps:")
        lines.append("    Phase 3: Review model_comparison.md and approve a model.")
        lines.append("    Phase 4: Set up the Python environment.")
        lines.append("    Phase 5: Install and start ComfyUI.")
        lines.append("    Phase 6: Download the approved model weights.")
        if not pytorch_ok:
            lines.append("")
            lines.append("  PyTorch is not yet installed. After Phase 3 model approval,")
            lines.append("  install the correct CUDA version of PyTorch.")
    else:
        lines.append("  No fully compatible model found for your current hardware.")
        lines.append("  See incompatible models above for specific gaps.")
        lines.append("  Consider LTX-Video (lowest VRAM requirement: 6GB)")
        lines.append("  or AnimateDiff as a fallback.")

    lines.append("")
    sep()

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="MotionMind AI Hardware Check")
    parser.add_argument("--save", action="store_true", help="Save report to hardware_report.txt")
    parser.add_argument("--json", action="store_true", help="Also save raw data as hardware_report.json")
    args = parser.parse_args()

    print("Collecting hardware information...\n")

    os_info     = get_os_info()
    python_info = get_python_info()
    cpu_info    = get_cpu_info()
    ram_info    = get_ram_info()
    disk_info   = get_disk_info()
    gpus        = get_gpu_info()
    cuda_info   = get_cuda_info()
    ffmpeg_info = get_ffmpeg_info()
    compatibility = assess_model_compatibility(gpus, ram_info, cuda_info)

    report = format_report(
        os_info, python_info, cpu_info, ram_info, disk_info,
        gpus, cuda_info, ffmpeg_info, compatibility
    )

    print(report)

    # Save report
    script_dir = Path(__file__).parent.parent  # project root
    report_path = script_dir / "hardware_report.txt"

    if args.save or True:  # always save — useful for sharing with team
        report_path.write_text(report, encoding="utf-8")
        print(f"\nReport saved to: {report_path}")

    if args.json:
        raw = {
            "os": os_info,
            "python": python_info,
            "cpu": cpu_info,
            "ram": ram_info,
            "disk": disk_info,
            "gpus": gpus,
            "cuda": cuda_info,
            "ffmpeg": ffmpeg_info,
            "model_compatibility": compatibility,
        }
        json_path = script_dir / "hardware_report.json"
        json_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        print(f"JSON data saved to: {json_path}")


if __name__ == "__main__":
    main()
