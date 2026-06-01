"""GPU/CUDA diagnostics helpers."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _run_command(command: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        return proc.returncode, (proc.stdout or proc.stderr).strip()
    except Exception as exc:
        return 1, str(exc)


def gpu_diagnostics() -> dict:
    """Collect concise GPU diagnostics for CUDA troubleshooting."""

    report: dict[str, object] = {
        "env": {
            "CUDA_VISIBLE_DEVICES": os.getenv("CUDA_VISIBLE_DEVICES"),
            "CUDA_MODULE_LOADING": os.getenv("CUDA_MODULE_LOADING"),
            "PYTORCH_NVML_BASED_CUDA_CHECK": os.getenv("PYTORCH_NVML_BASED_CUDA_CHECK"),
        },
    }

    rc, out = _run_command(["nvidia-smi"])
    report["nvidia_smi"] = {"ok": rc == 0, "output": out}

    dxg_path = Path("/dev/dxg")
    report["wsl_dxg_device"] = {
        "exists": dxg_path.exists(),
        "path": str(dxg_path),
    }

    try:
        import torch

        torch_report: dict[str, object] = {
            "version": torch.__version__,
            "cuda_version": torch.version.cuda,
            "cuda_is_available": bool(torch.cuda.is_available()),
            "cuda_device_count": int(torch.cuda.device_count()),
        }

        device_name = None
        tensor_test = {"ok": False, "error": None}

        if torch_report["cuda_device_count"] > 0:
            try:
                device_name = torch.cuda.get_device_name(0)
            except Exception as exc:
                device_name = f"error: {exc}"

            try:
                _ = torch.tensor([1.0], device="cuda:0")
                tensor_test = {"ok": True, "error": None}
            except Exception as exc:
                tensor_test = {"ok": False, "error": str(exc)}

        torch_report["cuda_device_0"] = device_name
        torch_report["cuda_tensor_test"] = tensor_test
        report["torch"] = torch_report
    except Exception as exc:
        report["torch"] = {"error": str(exc)}

    return report


def format_gpu_report(report: dict) -> str:
    """Build human-readable GPU diagnosis summary."""

    lines: list[str] = []

    nvidia = report.get("nvidia_smi", {})
    lines.append(f"nvidia-smi ok: {nvidia.get('ok')}")

    dxg = report.get("wsl_dxg_device", {})
    lines.append(f"/dev/dxg exists: {dxg.get('exists')}")

    env = report.get("env", {})
    lines.append(
        "env CUDA_VISIBLE_DEVICES={cvd} CUDA_MODULE_LOADING={cml} "
        "PYTORCH_NVML_BASED_CUDA_CHECK={nvml}".format(
            cvd=env.get("CUDA_VISIBLE_DEVICES"),
            cml=env.get("CUDA_MODULE_LOADING"),
            nvml=env.get("PYTORCH_NVML_BASED_CUDA_CHECK"),
        )
    )

    torch_info = report.get("torch", {})
    if isinstance(torch_info, dict) and "error" not in torch_info:
        lines.append(
            "torch={version} cuda={cuda_version} is_available={is_available} device_count={count}".format(
                version=torch_info.get("version"),
                cuda_version=torch_info.get("cuda_version"),
                is_available=torch_info.get("cuda_is_available"),
                count=torch_info.get("cuda_device_count"),
            )
        )
        lines.append(f"torch device0: {torch_info.get('cuda_device_0')}")
        tensor_test = torch_info.get("cuda_tensor_test", {})
        lines.append(f"torch cuda tensor test ok: {tensor_test.get('ok')}")
        if tensor_test.get("error"):
            lines.append(f"torch cuda tensor test error: {tensor_test.get('error')}")
    else:
        lines.append(f"torch diagnostic error: {torch_info}")

    return "\n".join(lines)
