"""检查项目 skills、关键依赖与 GPU/CUDA 状态并生成审计报告。"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON_OUTPUT = Path("audit") / "skills_audit.json"
DEFAULT_MD_OUTPUT = Path("audit") / "skills_audit.md"
DEFAULT_SKILLS_DIR = PROJECT_ROOT / "Skills"
DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "src" / "pipeline" / "skill_registry.py"

PACKAGE_SPECS: Dict[str, Dict[str, Sequence[str]]] = {
    "datamol": {"modules": ("datamol",), "distributions": ("datamol",)},
    "rdkit": {"modules": ("rdkit",), "distributions": ("rdkit", "rdkit-pypi")},
    "medchem": {"modules": ("medchem",), "distributions": ("medchem",)},
    "pytdc": {"modules": ("pytdc", "tdc"), "distributions": ("pytdc", "PyTDC", "tdc")},
    "deepchem": {"modules": ("deepchem",), "distributions": ("deepchem",)},
    "torch": {"modules": ("torch",), "distributions": ("torch",)},
    "torch_geometric": {
        "modules": ("torch_geometric",),
        "distributions": ("torch-geometric", "torch_geometric"),
    },
    "torchdrug": {"modules": ("torchdrug",), "distributions": ("torchdrug",)},
    "bioservices": {"modules": ("bioservices",), "distributions": ("bioservices",)},
}

CLI_VERSION_COMMANDS: Dict[str, Sequence[Sequence[str]]] = {
    "gnina": (("--version",),),
    "obabel": (("-V",), ("--version",)),
    "git": (("--version",),),
    "python": (("--version",), ("-V",)),
}


def build_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器。"""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        default=str(DEFAULT_JSON_OUTPUT),
        help="JSON 审计输出路径，默认 audit/skills_audit.json",
    )
    parser.add_argument(
        "--md",
        default=str(DEFAULT_MD_OUTPUT),
        help="Markdown 审计输出路径，默认 audit/skills_audit.md",
    )
    return parser


def run_command(
    command: Sequence[str],
    cwd: Optional[Path] = None,
    timeout: int = 15,
) -> subprocess.CompletedProcess[str]:
    """执行命令并返回结果，命令失败时不抛异常。"""

    return subprocess.run(
        list(command),
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=timeout,
    )


def first_non_empty_line(*chunks: str) -> str:
    """提取输出中的第一条非空行。"""

    for chunk in chunks:
        for line in chunk.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped
    return ""


def safe_resolve(path: Path) -> Path:
    """尽量解析绝对路径，失败时回退到原路径绝对化。"""

    try:
        return path.expanduser().resolve()
    except Exception:
        return path.expanduser().absolute()


def ensure_parent_dir(path: Path) -> None:
    """确保输出文件父目录存在。"""

    path.parent.mkdir(parents=True, exist_ok=True)


def collect_system_info() -> Dict[str, str]:
    """收集当前 Python 与系统环境信息。"""

    return {
        "platform": platform.system(),
        "platform_release": platform.release(),
        "platform_version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_executable": str(Path(sys.executable).resolve()),
        "python_version": sys.version.replace("\n", " ").strip(),
        "cwd": str(Path.cwd().resolve()),
    }


def detect_module_name(candidates: Sequence[str]) -> Optional[str]:
    """返回第一个可导入的模块名。"""

    for name in candidates:
        try:
            if importlib.util.find_spec(name) is not None:
                return name
        except Exception:
            continue
    return None


def detect_distribution_version(candidates: Sequence[str]) -> Optional[str]:
    """返回第一个可读取的发行版版本号。"""

    for name in candidates:
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
        except Exception:
            continue
    return None


def check_python_packages(package_specs: Dict[str, Dict[str, Sequence[str]]]) -> Dict[str, Dict[str, Any]]:
    """检查关键 Python 包是否可导入，并尽量读取版本。"""

    results: Dict[str, Dict[str, Any]] = {}
    for package_name, spec in package_specs.items():
        module_name = detect_module_name(spec["modules"])
        version = detect_distribution_version(spec["distributions"])
        installed = module_name is not None or version is not None
        import_error = ""

        if module_name is not None:
            try:
                __import__(module_name)
            except Exception as exc:  # noqa: BLE001 - 审计脚本需要吞掉环境异常
                import_error = f"{type(exc).__name__}: {exc}"

        results[package_name] = {
            "installed": installed,
            "version": version or "",
            "module_importable": bool(module_name and not import_error),
            "module_name": module_name or "",
            "import_error": import_error,
        }
    return results


def read_cli_version(tool_name: str, path: str) -> Dict[str, str]:
    """尝试读取 CLI 工具版本首行摘要。"""

    for args in CLI_VERSION_COMMANDS.get(tool_name, (("--version",),)):
        try:
            completed = run_command([path, *args])
        except Exception as exc:  # noqa: BLE001
            return {
                "version": "",
                "version_source": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

        line = first_non_empty_line(completed.stdout, completed.stderr)
        if completed.returncode == 0 and line:
            return {
                "version": line,
                "version_source": " ".join(args),
                "error": "",
            }

    return {
        "version": "",
        "version_source": "",
        "error": "unable to determine version",
    }


def read_wsl_cli_version(tool_name: str) -> Dict[str, str]:
    """尝试从 WSL 中读取 CLI 工具版本首行摘要。"""

    for args in CLI_VERSION_COMMANDS.get(tool_name, (("--version",),)):
        quoted_args = " ".join(args)
        try:
            completed = run_command(
                ["wsl.exe", "sh", "-lc", f"{tool_name} {quoted_args} 2>/dev/null | head -n 1"],
                timeout=20,
            )
        except Exception as exc:  # noqa: BLE001
            return {
                "version": "",
                "version_source": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

        line = first_non_empty_line(completed.stdout, completed.stderr)
        if completed.returncode == 0 and line:
            return {
                "version": line,
                "version_source": f"wsl {' '.join(args)}",
                "error": "",
            }

    return {
        "version": "",
        "version_source": "",
        "error": "unable to determine WSL version",
    }


def locate_tool_in_wsl(tool_name: str) -> Dict[str, Any]:
    """best-effort 检查工具是否只存在于 WSL。"""

    wsl_path = shutil.which("wsl.exe")
    if not wsl_path:
        return {
            "found": False,
            "path": "",
            "location": "",
            "version": "",
            "version_source": "",
            "error": "wsl.exe not found on PATH",
        }

    try:
        completed = run_command(
            ["wsl.exe", "sh", "-lc", f"command -v {tool_name} || true"],
            timeout=20,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "found": False,
            "path": "",
            "location": "",
            "version": "",
            "version_source": "",
            "error": f"{type(exc).__name__}: {exc}",
        }

    resolved_path = first_non_empty_line(completed.stdout)
    if completed.returncode == 0 and resolved_path:
        version_info = read_wsl_cli_version(tool_name)
        return {
            "found": True,
            "path": f"wsl:{resolved_path}",
            "location": "wsl",
            "version": version_info["version"],
            "version_source": version_info["version_source"],
            "error": version_info["error"],
        }

    error_line = first_non_empty_line(completed.stderr)
    return {
        "found": False,
        "path": "",
        "location": "",
        "version": "",
        "version_source": "",
        "error": error_line or f"{tool_name} not found in WSL",
    }


def check_cli_tools(tool_names: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """检查关键 CLI 工具是否存在。"""

    results: Dict[str, Dict[str, Any]] = {}
    for tool_name in tool_names:
        path = shutil.which(tool_name)
        record: Dict[str, Any] = {
            "found": bool(path),
            "path": path or "",
            "location": "windows" if path else "",
            "version": "",
            "version_source": "",
            "error": "",
        }
        if path:
            version_info = read_cli_version(tool_name, path)
            record.update(version_info)
        else:
            if tool_name == "gnina":
                wsl_record = locate_tool_in_wsl(tool_name)
                record.update(wsl_record)
            else:
                record["error"] = "tool not found on PATH"
        results[tool_name] = record
    return results


def get_git_info(path: Path) -> Dict[str, Any]:
    """best-effort 收集路径所属 git 仓库信息。"""

    target = safe_resolve(path)
    cwd = target if target.is_dir() else target.parent
    git_binary = shutil.which("git")
    if not git_binary:
        return {
            "is_git_repo": False,
            "git_root": "",
            "git_head": "",
            "git_remote": "",
        }

    top = run_command([git_binary, "-C", str(cwd), "rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        return {
            "is_git_repo": False,
            "git_root": "",
            "git_head": "",
            "git_remote": "",
        }

    git_root = first_non_empty_line(top.stdout, top.stderr)
    head = run_command([git_binary, "-C", str(cwd), "rev-parse", "HEAD"])
    remote = run_command([git_binary, "-C", str(cwd), "remote", "get-url", "origin"])
    return {
        "is_git_repo": True,
        "git_root": git_root,
        "git_head": first_non_empty_line(head.stdout, head.stderr),
        "git_remote": first_non_empty_line(remote.stdout, remote.stderr),
    }


def load_registry_module(registry_path: Path) -> Dict[str, Any]:
    """尝试从 registry 文件中导入 list_skill_specs。"""

    registry_info: Dict[str, Any] = {
        "importable": False,
        "registered_skills": [],
        "error": "",
    }

    module_spec = importlib.util.spec_from_file_location("project_skill_registry", registry_path)
    if module_spec is None or module_spec.loader is None:
        registry_info["error"] = "unable to build import spec"
        return registry_info

    module = importlib.util.module_from_spec(module_spec)
    try:
        sys.modules[module_spec.name] = module
        module_spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001
        registry_info["error"] = f"{type(exc).__name__}: {exc}"
        return registry_info

    list_skill_specs = getattr(module, "list_skill_specs", None)
    if not callable(list_skill_specs):
        registry_info["error"] = "list_skill_specs is not callable"
        return registry_info

    try:
        specs = list_skill_specs()
        registry_info["importable"] = True
        registry_info["registered_skills"] = sorted(
            str(getattr(spec, "name"))
            for spec in specs
            if getattr(spec, "name", None)
        )
        return registry_info
    except Exception as exc:  # noqa: BLE001
        registry_info["error"] = f"{type(exc).__name__}: {exc}"
        return registry_info


def inspect_registry(registry_path: Path) -> Dict[str, Any]:
    """检查 registry 文件是否存在、可读、可导入。"""

    path = safe_resolve(registry_path)
    git_info = get_git_info(path)
    exists = path.exists()
    readable = False
    read_error = ""

    if exists:
        try:
            path.read_text(encoding="utf-8")
            readable = True
        except Exception as exc:  # noqa: BLE001
            read_error = f"{type(exc).__name__}: {exc}"

    registry_info: Dict[str, Any] = {
        "path": str(path),
        "exists": exists,
        "readable": readable,
        "importable": False,
        "error": read_error,
        "git_root": git_info["git_root"],
        "git_head": git_info["git_head"],
        "git_remote": git_info["git_remote"],
        "registered_skills": [],
        "registry_only_skills": [],
        "disk_only_skills": [],
    }

    if exists and readable:
        loaded = load_registry_module(path)
        registry_info["importable"] = bool(loaded["importable"])
        registry_info["registered_skills"] = loaded["registered_skills"]
        if loaded["error"]:
            registry_info["error"] = loaded["error"]

    return registry_info


def inspect_skills_root(skills_dir: Path) -> Dict[str, Any]:
    """扫描 Skills 目录中每个一级子目录。"""

    root = safe_resolve(skills_dir)
    items: List[Dict[str, Any]] = []
    if root.exists():
        for child in sorted(root.iterdir(), key=lambda item: item.name.lower()):
            if not child.is_dir():
                continue
            git_info = get_git_info(child)
            has_skill_md = (child / "SKILL.md").exists()
            has_readme = any((child / name).exists() for name in ("README.md", "README"))
            has_requirements = (child / "requirements.txt").exists()
            version_info = git_info["git_head"] or "unversioned-local-copy"
            items.append(
                {
                    "name": child.name,
                    "path": str(child.resolve()),
                    "exists": True,
                    "has_skill_md": has_skill_md,
                    "has_readme": has_readme,
                    "has_requirements": has_requirements,
                    "is_git_repo": git_info["is_git_repo"],
                    "git_root": git_info["git_root"],
                    "git_head": git_info["git_head"],
                    "git_remote": git_info["git_remote"],
                    "source_path": str(child.resolve()),
                    "version_info": version_info,
                }
            )

    return {
        "root_exists": root.exists(),
        "root_path": str(root),
        "items": items,
        "missing_from_registry": [],
        "missing_on_disk": [],
        "summary": {},
    }


def align_skills_and_registry(skills_info: Dict[str, Any], registry_info: Dict[str, Any]) -> None:
    """对齐磁盘上的 skills 与 registry 中的记录。"""

    disk_names = sorted(item["name"] for item in skills_info["items"])
    registry_names = sorted(registry_info["registered_skills"])
    skills_info["missing_from_registry"] = sorted(name for name in disk_names if name not in registry_names)
    skills_info["missing_on_disk"] = sorted(name for name in registry_names if name not in disk_names)
    registry_info["disk_only_skills"] = list(skills_info["missing_from_registry"])
    registry_info["registry_only_skills"] = list(skills_info["missing_on_disk"])
    skills_info["summary"] = {
        "skills_on_disk_count": len(disk_names),
        "skills_with_skill_md_count": sum(1 for item in skills_info["items"] if item["has_skill_md"]),
        "missing_from_registry_count": len(skills_info["missing_from_registry"]),
        "missing_on_disk_count": len(skills_info["missing_on_disk"]),
    }


def collect_nvidia_smi_summary() -> Dict[str, Any]:
    """收集 nvidia-smi 摘要。"""

    path = shutil.which("nvidia-smi")
    if not path:
        return {
            "nvidia_smi_found": False,
            "nvidia_smi_summary": "",
            "error": "nvidia-smi not found on PATH",
        }

    query = run_command(
        [
            path,
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        timeout=20,
    )
    if query.returncode == 0:
        summary = "\n".join(line.strip() for line in query.stdout.splitlines() if line.strip())
        return {
            "nvidia_smi_found": True,
            "nvidia_smi_summary": summary,
            "error": "",
        }

    fallback = run_command([path], timeout=20)
    lines = [line.strip() for line in fallback.stdout.splitlines() if line.strip()]
    summary = "\n".join(lines[:5])
    return {
        "nvidia_smi_found": True,
        "nvidia_smi_summary": summary,
        "error": first_non_empty_line(fallback.stderr),
    }


def collect_gpu_info() -> Dict[str, Any]:
    """收集 torch/CUDA/cudnn 与 nvidia-smi 状态。"""

    gpu_info: Dict[str, Any] = {
        "torch_available": False,
        "torch_cuda_is_available": False,
        "torch_cuda_version": "",
        "cudnn_available": False,
        "cudnn_version": "",
        "device_count": 0,
        "device_names": [],
        "nvidia_smi_found": False,
        "nvidia_smi_summary": "",
        "errors": [],
    }

    nvidia_smi_info = collect_nvidia_smi_summary()
    gpu_info["nvidia_smi_found"] = nvidia_smi_info["nvidia_smi_found"]
    gpu_info["nvidia_smi_summary"] = nvidia_smi_info["nvidia_smi_summary"]
    if nvidia_smi_info["error"]:
        gpu_info["errors"].append(nvidia_smi_info["error"])

    if importlib.util.find_spec("torch") is None:
        gpu_info["errors"].append("torch is not importable")
        return gpu_info

    try:
        import torch  # type: ignore

        gpu_info["torch_available"] = True
        gpu_info["torch_cuda_is_available"] = bool(torch.cuda.is_available())
        gpu_info["torch_cuda_version"] = str(getattr(torch.version, "cuda", "") or "")
        gpu_info["cudnn_available"] = bool(torch.backends.cudnn.is_available())
        cudnn_version = torch.backends.cudnn.version()
        gpu_info["cudnn_version"] = str(cudnn_version or "")
        if gpu_info["torch_cuda_is_available"]:
            device_count = int(torch.cuda.device_count())
            gpu_info["device_count"] = device_count
            gpu_info["device_names"] = [str(torch.cuda.get_device_name(idx)) for idx in range(device_count)]
    except Exception as exc:  # noqa: BLE001
        gpu_info["errors"].append(f"{type(exc).__name__}: {exc}")

    return gpu_info


def build_summary(audit_payload: Dict[str, Any]) -> Dict[str, Any]:
    """根据审计数据构建汇总与风险提示。"""

    package_values = list(audit_payload["python_packages"].values())
    cli_values = list(audit_payload["cli_tools"].values())
    skill_items = audit_payload["skills"]["items"]
    registry = audit_payload["registry"]
    gpu = audit_payload["gpu"]

    risks: List[str] = []
    if audit_payload["python_packages"].get("torch", {}).get("installed") and not gpu["torch_cuda_is_available"]:
        risks.append("torch 已安装但 CUDA 不可用，图模型和 GPU 加速将退化为 CPU。")
    if not audit_payload["cli_tools"].get("gnina", {}).get("found"):
        risks.append("gnina 缺失，boron-aware docking 主流程无法直接运行。")
    if not audit_payload["cli_tools"].get("obabel", {}).get("found"):
        risks.append("obabel 缺失，部分配体/受体准备与格式转换会受限。")
    if not audit_payload["skills"]["root_exists"]:
        risks.append("Skills 目录不存在，项目本地 scientific skills 未就绪。")
    if any(not item["has_skill_md"] for item in skill_items):
        risks.append("至少一个 skill 缺少 SKILL.md，skills 元数据不完整。")
    if registry["registry_only_skills"] or registry["disk_only_skills"]:
        risks.append("registry 与磁盘 skills 目录不一致，自动调度可能出现偏差。")

    return {
        "package_installed_count": sum(1 for item in package_values if item["installed"]),
        "package_missing_count": sum(1 for item in package_values if not item["installed"]),
        "cli_found_count": sum(1 for item in cli_values if item["found"]),
        "cli_missing_count": sum(1 for item in cli_values if not item["found"]),
        "skills_on_disk_count": len(skill_items),
        "skills_with_skill_md_count": sum(1 for item in skill_items if item["has_skill_md"]),
        "registry_count": len(registry["registered_skills"]),
        "registry_disk_mismatch_count": len(registry["registry_only_skills"]) + len(registry["disk_only_skills"]),
        "risk_count": len(risks),
        "risks": risks,
    }


def render_console_summary(audit_payload: Dict[str, Any]) -> str:
    """渲染控制台摘要。"""

    summary = audit_payload["summary"]
    gpu = audit_payload["gpu"]
    console_risks: List[str] = []
    if audit_payload["python_packages"].get("torch", {}).get("installed") and not gpu["torch_cuda_is_available"]:
        console_risks.append("torch installed but CUDA is unavailable")
    if not audit_payload["cli_tools"].get("gnina", {}).get("found"):
        console_risks.append("gnina missing")
    if not audit_payload["cli_tools"].get("obabel", {}).get("found"):
        console_risks.append("obabel missing")
    if not audit_payload["skills"]["root_exists"]:
        console_risks.append("Skills directory missing")
    if any(not item["has_skill_md"] for item in audit_payload["skills"]["items"]):
        console_risks.append("at least one skill is missing SKILL.md")
    if audit_payload["registry"]["registry_only_skills"] or audit_payload["registry"]["disk_only_skills"]:
        console_risks.append("registry and on-disk skills are out of sync")

    lines = [
        "Skills Audit Summary",
        f"- Timestamp: {audit_payload['timestamp']}",
        f"- Python packages: {summary['package_installed_count']} installed / {summary['package_missing_count']} missing",
        f"- CLI tools: {summary['cli_found_count']} found / {summary['cli_missing_count']} missing",
        f"- Skills on disk: {summary['skills_on_disk_count']} (SKILL.md complete: {summary['skills_with_skill_md_count']})",
        f"- Registry entries: {summary['registry_count']} (mismatch: {summary['registry_disk_mismatch_count']})",
        f"- Torch CUDA available: {gpu['torch_cuda_is_available']}",
        f"- nvidia-smi found: {gpu['nvidia_smi_found']}",
    ]
    if console_risks:
        lines.append("- Risks:")
        lines.extend(f"  - {risk}" for risk in console_risks)
    else:
        lines.append("- Risks: none")
    return "\n".join(lines)


def emit_console(text: str, stream: Any = None) -> None:
    """以替换错误字符的方式安全输出到控制台。"""

    target = stream or sys.stdout
    encoding = getattr(target, "encoding", None) or "utf-8"
    payload = (text + "\n").encode(encoding, errors="replace")
    buffer = getattr(target, "buffer", None)
    if buffer is not None:
        buffer.write(payload)
        buffer.flush()
    else:
        target.write(payload.decode(encoding, errors="replace"))
        target.flush()


def markdown_bool(value: bool) -> str:
    """将布尔值渲染为易读文本。"""

    return "yes" if value else "no"


def bullet_or_none(items: Sequence[str]) -> str:
    """将列表渲染成 Markdown 列表。"""

    if not items:
        return "- 无"
    return "\n".join(f"- {item}" for item in items)


def render_markdown_report(audit_payload: Dict[str, Any]) -> str:
    """渲染 Markdown 审计报告。"""

    summary = audit_payload["summary"]
    system = audit_payload["system"]
    gpu = audit_payload["gpu"]

    package_table_lines = ["| Package | Installed | Importable | Version | Error |", "| --- | --- | --- | --- | --- |"]
    for name, info in audit_payload["python_packages"].items():
        package_table_lines.append(
            f"| `{name}` | {markdown_bool(info['installed'])} | {markdown_bool(info['module_importable'])} | "
            f"`{info['version'] or '-'}` | `{info['import_error'] or '-'}` |"
        )

    cli_table_lines = ["| Tool | Found | Path | Version | Error |", "| --- | --- | --- | --- | --- |"]
    for name, info in audit_payload["cli_tools"].items():
        cli_table_lines.append(
            f"| `{name}` | {markdown_bool(info['found'])} | `{info['path'] or '-'}` | "
            f"`{info['version'] or '-'}` | `{info['error'] or '-'}` |"
        )

    skills_table_lines = [
        "| Skill | SKILL.md | README | requirements.txt | Git Repo | Version |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in audit_payload["skills"]["items"]:
        skills_table_lines.append(
            f"| `{item['name']}` | {markdown_bool(item['has_skill_md'])} | {markdown_bool(item['has_readme'])} | "
            f"{markdown_bool(item['has_requirements'])} | {markdown_bool(item['is_git_repo'])} | `{item['version_info']}` |"
        )

    missing_packages = [name for name, info in audit_payload["python_packages"].items() if not info["installed"]]
    missing_cli = [name for name, info in audit_payload["cli_tools"].items() if not info["found"]]
    mismatch_items = sorted(
        audit_payload["registry"]["registry_only_skills"] + audit_payload["registry"]["disk_only_skills"]
    )

    reproducibility_tips: List[str] = [
        "固定 Python 解释器路径，并在报告中保留 `python_executable` 与 `python_version`。",
        "在装有 GPU 的机器上同时保存 `torch.version.cuda` 与 `nvidia-smi` 摘要。",
        "skills 复制后保留 `SKILL.md` 与 git HEAD，避免无版本本地副本漂移。",
        "将本次生成的 JSON 与 Markdown 一并纳入实验记录或审计归档目录。",
    ]
    if missing_cli:
        reproducibility_tips.append("补齐缺失 CLI 工具后重新运行本脚本，确保 docking 与格式转换链路可复现。")
    if missing_packages:
        reproducibility_tips.append("补齐缺失 Python 包后重新运行本脚本，避免训练或数据整合阶段出现环境偏差。")

    report_lines = [
        "# Skills Audit Report",
        "",
        f"- 生成时间: `{audit_payload['timestamp']}`",
        f"- 操作系统: `{system['platform']} {system['platform_release']}`",
        f"- Python: `{system['python_executable']}`",
        "",
        "## 总览表",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Python packages installed | `{summary['package_installed_count']}` |",
        f"| Python packages missing | `{summary['package_missing_count']}` |",
        f"| CLI tools found | `{summary['cli_found_count']}` |",
        f"| CLI tools missing | `{summary['cli_missing_count']}` |",
        f"| Skills on disk | `{summary['skills_on_disk_count']}` |",
        f"| Skills with SKILL.md | `{summary['skills_with_skill_md_count']}` |",
        f"| Registry entries | `{summary['registry_count']}` |",
        f"| Registry/disk mismatch | `{summary['registry_disk_mismatch_count']}` |",
        f"| Risk count | `{summary['risk_count']}` |",
        "",
        "## Python 包状态表",
        "",
        *package_table_lines,
        "",
        "## CLI 工具状态表",
        "",
        *cli_table_lines,
        "",
        "## GPU / CUDA 状态",
        "",
        f"- torch 可用: `{gpu['torch_available']}`",
        f"- CUDA 可用: `{gpu['torch_cuda_is_available']}`",
        f"- torch CUDA 版本: `{gpu['torch_cuda_version'] or '-'}`",
        f"- cuDNN 可用: `{gpu['cudnn_available']}`",
        f"- cuDNN 版本: `{gpu['cudnn_version'] or '-'}`",
        f"- 设备数量: `{gpu['device_count']}`",
        f"- 设备名称: `{', '.join(gpu['device_names']) if gpu['device_names'] else '-'}`",
        "- nvidia-smi 摘要:",
        "```text",
        gpu["nvidia_smi_summary"] or "-",
        "```",
        "",
        "## Skills / registry 总览表",
        "",
        f"- Skills 根目录: `{audit_payload['skills']['root_path']}`",
        f"- Skills 根目录存在: `{audit_payload['skills']['root_exists']}`",
        f"- Registry 路径: `{audit_payload['registry']['path']}`",
        f"- Registry 可读: `{audit_payload['registry']['readable']}`",
        f"- Registry 可导入: `{audit_payload['registry']['importable']}`",
        "",
        *skills_table_lines,
        "",
        "## 缺失项",
        "",
        "### 缺失 Python 包",
        bullet_or_none(missing_packages),
        "",
        "### 缺失 CLI 工具",
        bullet_or_none(missing_cli),
        "",
        "### Skills / registry 不一致项",
        bullet_or_none(mismatch_items),
        "",
        "## 风险提示",
        "",
        bullet_or_none(summary["risks"]),
        "",
        "## 可复现建议",
        "",
        bullet_or_none(reproducibility_tips),
        "",
    ]
    return "\n".join(report_lines)


def write_json_report(payload: Dict[str, Any], output_path: Path) -> None:
    """写出 JSON 审计文件。"""

    ensure_parent_dir(output_path)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_markdown_report(markdown_text: str, output_path: Path) -> None:
    """写出 Markdown 审计报告。"""

    ensure_parent_dir(output_path)
    output_path.write_text(markdown_text, encoding="utf-8")


def build_audit_payload(
    skills_dir: Path = DEFAULT_SKILLS_DIR,
    registry_path: Path = DEFAULT_REGISTRY_PATH,
) -> Dict[str, Any]:
    """构建完整审计结果。"""

    payload: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "system": collect_system_info(),
        "python_packages": check_python_packages(PACKAGE_SPECS),
        "cli_tools": check_cli_tools(("gnina", "obabel", "git", "python")),
        "gpu": collect_gpu_info(),
        "skills": inspect_skills_root(skills_dir),
        "registry": inspect_registry(registry_path),
    }
    align_skills_and_registry(payload["skills"], payload["registry"])
    payload["summary"] = build_summary(payload)
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    """脚本入口。"""

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        json_output = safe_resolve(Path(args.json))
        md_output = safe_resolve(Path(args.md))
        payload = build_audit_payload()
        markdown_report = render_markdown_report(payload)

        emit_console(render_console_summary(payload))
        write_json_report(payload, json_output)
        write_markdown_report(markdown_report, md_output)
        return 0
    except Exception as exc:  # noqa: BLE001
        emit_console(f"check_skills failed: {type(exc).__name__}: {exc}", stream=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
