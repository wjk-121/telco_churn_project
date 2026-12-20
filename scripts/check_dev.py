"""检查 B06 开发运行条件。

脚本只做检查，不会安装依赖、不创建数据库、不启动服务，也不会关闭本机 MySQL。
这样即使检查失败，开发者的现有数据库和其他项目也不会受到影响。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


# 区块开始：项目路径和本地配置读取。真实密码只从未提交的本机配置读取。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_ENV = PROJECT_ROOT / "config" / "dev.env"
EXAMPLE_ENV = PROJECT_ROOT / "config" / "dev.env.example"


def load_env_file(path: Path) -> dict[str, str]:
    """读取简单的 KEY=VALUE 文件，不支持命令替换，避免把配置当成脚本执行。"""

    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def project_config() -> dict[str, str]:
    """按环境变量优先、本机文件其次、设计默认值最后的顺序合并配置。"""

    values = {
        "DB_HOST": "127.0.0.1",
        "DB_PORT": "3306",
        "DB_NAME": "telco_churn_dev",
        "DB_USERNAME": "root",
        "DB_PASSWORD": "",
        "REDIS_HOST": "127.0.0.1",
        "REDIS_PORT": "6380",
        "BACKEND_PORT": "5100",
        "FRONTEND_PORT": "5173",
        "MODEL_WORKER_PORT": "5200",
        "MAVEN_CMD": "mvn",
        "JAVA_CMD": "java",
        "REDIS_SERVER_CMD": "",
    }
    values.update(load_env_file(LOCAL_ENV))
    for key in values:
        if os.environ.get(key) is not None:
            values[key] = os.environ[key]
    return values


# 区块结束：项目路径和本地配置读取。


# 区块开始：检查结果和命令工具。每一项带有处理建议，失败时不会只显示一行英文错误。
@dataclass
class CheckResult:
    name: str
    status: str
    detail: str
    required: bool = True
    suggestion: str = ""

    @property
    def passed(self) -> bool:
        return self.status == "通过"


def find_command(name: str) -> str | None:
    """查找命令的真实路径，不执行 PowerShell 中的同名函数。"""

    return shutil.which(name)


def run_command(command: list[str], timeout: int = 10) -> tuple[int, str]:
    """执行只读版本检查并收集输出，失败时返回非零代码和简短文字。"""

    try:
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            capture_output=True,
            # Windows 上不同工具可能分别使用 UTF-8 或系统代码页输出。
            # 这里统一用替换字符读取，检查程序不能因为一行中文版本信息崩溃。
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    output = ((completed.stdout or "") + "\n" + (completed.stderr or "")).strip()
    return completed.returncode, output


def check_python_environment() -> CheckResult:
    """确认当前脚本确实运行在 telco_churn Conda 环境。"""

    conda_env = os.environ.get("CONDA_DEFAULT_ENV", "")
    interpreter = Path(sys.executable).resolve()
    path_text = str(interpreter).lower()
    in_project_env = "envs" + os.sep + "telco_churn" in path_text or "envs/telco_churn" in path_text
    # 直接调用环境里的 python.exe 时，Conda 变量可能没有注入。
    # 解释器实际路径已经位于 envs/telco_churn 时，可以判定来源正确。
    if in_project_env:
        return CheckResult("Python Conda", "通过", f"{interpreter}")
    return CheckResult(
        "Python Conda",
        "失败",
        f"当前解释器 {interpreter}",
        suggestion="请使用 conda run -n telco_churn python scripts/check_dev.py，禁止使用系统 Python、base 或 PyTorch_GPU。",
    )


def check_python_version() -> CheckResult:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if (sys.version_info.major, sys.version_info.minor) == (3, 12):
        return CheckResult("Python 版本", "通过", version)
    return CheckResult("Python 版本", "警告", version, required=False, suggestion="项目环境文件当前锁定 Python 3.12.x。")


def check_java() -> CheckResult:
    command = find_command("java")
    if not command:
        return CheckResult("Java", "失败", "未找到 java", suggestion="安装或配置 Java 17 运行环境，再重新运行检查。")
    code, output = run_command([command, "-version"])
    match = re.search(r'version\s+"(\d+)(?:\.(\d+))?', output)
    major = int(match.group(1)) if match else 0
    if code == 0 and major == 17:
        return CheckResult("Java", "通过", f"Java {major}")
    if code == 0 and major > 17:
        return CheckResult("Java", "警告", f"检测到 Java {major}，设计要求 Java 17", required=False, suggestion="后续打包前锁定 Java 17，避免开发机和客户包版本漂移。")
    return CheckResult("Java", "失败", output.splitlines()[0] if output else "版本读取失败", suggestion="请准备 Java 17。")


def check_build_tools(config: dict[str, str]) -> list[CheckResult]:
    results: list[CheckResult] = []
    maven = config.get("MAVEN_CMD", "mvn")
    maven_path = find_command(maven) or (maven if Path(maven).exists() else None)
    if maven_path:
        code, output = run_command([maven_path, "-version"])
        line = output.splitlines()[0] if output else maven_path
        results.append(CheckResult("Maven", "通过" if code == 0 else "失败", line, suggestion="后端构建需要 Maven。"))
    else:
        results.append(CheckResult("Maven", "失败", "未找到 mvn", suggestion="安装 Maven 或在 dev.env 中填写 MAVEN_CMD 的完整路径。"))

    node = find_command("node")
    npm = find_command("npm")
    results.append(CheckResult("Node.js", "通过" if node else "失败", node or "未找到 node", suggestion="前端 Vite 开发服务需要 Node.js。"))
    results.append(CheckResult("npm", "通过" if npm else "失败", npm or "未找到 npm", suggestion="前端依赖和 Vite 服务需要 npm。"))
    return results


def check_tcp(name: str, host: str, port: int, required: bool = True) -> CheckResult:
    """只测试 TCP 是否能连接，不发送停止、清理或写入指令。"""

    try:
        with socket.create_connection((host, port), timeout=1.5):
            return CheckResult(name, "通过", f"{host}:{port}", required=required)
    except OSError as exc:
        status = "失败" if required else "警告"
        return CheckResult(name, status, f"{host}:{port} 不可用（{exc.__class__.__name__}）", required=required, suggestion="请检查对应服务和端口，启动器不会自动接管其他实例。")


def check_database(config: dict[str, str]) -> CheckResult:
    """检查本机 MySQL 端口，密码为空时不尝试登录也不打印密码。"""

    result = check_tcp("MySQL", config["DB_HOST"], int(config["DB_PORT"]))
    if result.passed and not config.get("DB_PASSWORD"):
        result.detail += "，未进行账号登录检查"
        result.suggestion = "在未提交的 config/dev.env 中填写本机开发库密码后，启动 Spring Boot 前会再做连接验证。"
    return result


def check_redis(config: dict[str, str]) -> CheckResult:
    """检查 Redis 是否已运行，或是否已经提供了本项目可以启动的程序。"""

    host = config["REDIS_HOST"]
    port = int(config["REDIS_PORT"])
    command_name = config.get("REDIS_SERVER_CMD", "").strip()
    if check_tcp("Redis", host, port).passed:
        return CheckResult("Redis", "通过", f"{host}:{port}")

    # 配置了明确的 redis-server 时，未运行只是“待启动”，不能在启动器真正
    # 尝试拉起它之前就把整个流程判定为失败。
    if command_name:
        command_path = command_name if Path(command_name).exists() else shutil.which(command_name)
        if command_path:
            return CheckResult(
                "Redis",
                "待启动",
                f"{host}:{port} 尚未监听，启动器将尝试运行 {command_path}",
                required=False,
                suggestion="启动器只会管理本次由它创建的 Redis 进程。",
            )
        return CheckResult(
            "Redis",
            "失败",
            f"Redis 未监听，且找不到 REDIS_SERVER_CMD：{command_name}",
            suggestion="请在 config/dev.env 中填写可执行的 redis-server 完整路径。",
        )

    return check_tcp("Redis", host, port, required=True)


def check_all() -> list[CheckResult]:
    config = project_config()
    results = [check_python_environment(), check_python_version(), check_java()]
    results.extend(check_build_tools(config))
    results.append(check_database(config))
    results.append(check_redis(config))
    results.append(CheckResult("模型进程目录", "通过" if (PROJECT_ROOT / "model-worker" / "worker" / "health_server.py").exists() else "失败", "本机健康进程入口已准备"))
    return results


# 区块结束：检查结果和命令工具。


# 区块开始：命令行输出和返回码。JSON 模式方便启动器或自动化验收读取。
def main() -> int:
    parser = argparse.ArgumentParser(description="检查留客台 B06 开发运行条件")
    parser.add_argument("--json", action="store_true", help="只输出 JSON，便于启动器读取")
    args = parser.parse_args()
    results = check_all()
    if args.json:
        print(json.dumps([asdict(item) for item in results], ensure_ascii=False, indent=2))
    else:
        from console_ui import print_error, print_header, print_kv, print_step, print_warning

        print_header("开发环境检查", "B06 只检查当前电脑，不会启动或停止数据库")
        for index, item in enumerate(results, start=1):
            status = item.status
            print_step(index, len(results), status, f"{item.name} · {item.detail}")
            if item.suggestion and status != "通过":
                print_kv([("处理建议", item.suggestion)])
        failed = [item for item in results if item.required and not item.passed]
        if failed:
            print_error(f"有 {len(failed)} 项必需条件未通过，暂不启动开发服务。")
            return 1
        warnings = [item for item in results if item.status == "警告"]
        if warnings:
            print_warning(f"检查完成，有 {len(warnings)} 项需要留意。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
