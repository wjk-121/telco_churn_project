"""B06 开发启动器。

启动器只管理本次由它创建的 Python 模型进程、Spring Boot 进程和 Vite 进程。
本机 MySQL 9.0.1 只做连接检查，绝不会被本脚本启动、停止或按 PID 强杀。
Redis 只有在 dev.env 明确提供 redis-server 路径时才由本脚本启动，已有外部 Redis
实例只做健康检查，不会被误停。
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from check_dev import LOCAL_ENV, PROJECT_ROOT, check_all, load_env_file, project_config
from console_ui import print_error, print_header, print_kv, print_step, print_success, print_warning, log_line


# 区块开始：运行目录、日志和本次进程记录。所有生成文件都落在被 .gitignore 忽略的 storage 下。
RUN_DIR = PROJECT_ROOT / "storage" / "development" / "run"
LOG_DIR = PROJECT_ROOT / "storage" / "development" / "logs"
STATE_FILE = RUN_DIR / "processes.json"
BACKEND_DIR = PROJECT_ROOT / "backend" / "scaffold-system"
FRONTEND_DIR = PROJECT_ROOT / "frontend-scaffold"
WORKER_FILE = PROJECT_ROOT / "model-worker" / "worker" / "health_server.py"
BACKEND_JAR = BACKEND_DIR / "scaffold-admin" / "target" / "scaffold-admin-0.1.0-SNAPSHOT.jar"


@dataclass
class ManagedProcess:
    name: str
    pid: int
    command: list[str]
    owned: bool
    log_path: str


def ensure_runtime_dirs() -> None:
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def read_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {"processes": []}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"processes": []}


def write_state(processes: list[ManagedProcess]) -> None:
    ensure_runtime_dirs()
    STATE_FILE.write_text(
        json.dumps({"processes": [asdict(item) for item in processes]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def process_alive(pid: int) -> bool:
    """只判断 PID 是否存在，不根据进程名猜测归属。"""

    if os.name == "nt":
        # Windows 的 os.kill(pid, 0) 在部分权限和子进程场景下结果不稳定，
        # 用 tasklist 查询具体 PID，避免停止失败后留下本批次孤儿进程。
        try:
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                check=False,
                timeout=5,
            )
            return f'"{pid}"'.encode("ascii") in (result.stdout or b"")
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def local_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.8):
            return True
    except OSError:
        return False


def wait_for_port(host: str, port: int, pid: int, timeout: float = 30.0) -> bool:
    """等待本次启动的进程真正监听端口，进程提前退出时立即失败。"""

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if local_port_open(host, port):
            return True
        if not process_alive(pid):
            return False
        time.sleep(0.25)
    return local_port_open(host, port)


def wait_for_http(url: str, pid: int, timeout: float = 15.0) -> bool:
    """等待模型健康接口返回 200，避免只看到进程存在就误报已就绪。"""

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if response.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            pass
        if not process_alive(pid):
            return False
        time.sleep(0.25)
    return False


def resolve_executable(command_name: str) -> str | None:
    """同时支持 PATH 命令和 dev.env 里的完整路径。"""

    candidate = Path(command_name)
    if candidate.exists():
        return str(candidate)
    return shutil.which(command_name)


def build_backend(config: dict[str, str], env: dict[str, str]) -> bool:
    """先把所有后端模块打成可运行 JAR，再启动真正的 scaffold-admin。"""

    ensure_runtime_dirs()
    maven_name = config.get("MAVEN_CMD", "mvn").strip()
    maven = resolve_executable(maven_name)
    if not maven:
        print_error(f"找不到 Maven：{maven_name}")
        return False

    build_log = LOG_DIR / "backend-build.log"
    command = [
        maven,
        "-f",
        str(BACKEND_DIR / "pom.xml"),
        "-pl",
        "scaffold-admin",
        "-am",
        "package",
        "-DskipTests",
    ]
    print_step(5, 6, "进行中", "正在构建 Spring Boot 模块，详细输出写入 backend-build.log")
    try:
        with build_log.open("a", encoding="utf-8") as stream:
            completed = subprocess.run(
                command,
                cwd=BACKEND_DIR,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=300,
                check=False,
            )
    except (OSError, subprocess.SubprocessError) as exc:
        print_error(f"Spring Boot 构建启动失败：{exc}")
        return False

    log_line(build_log, f"build exit_code={completed.returncode} command={' '.join(command)}")
    if completed.returncode != 0 or not BACKEND_JAR.exists():
        print_error("Spring Boot 构建失败，请查看 storage/development/logs/backend-build.log。")
        return False
    return True


def start_process(name: str, command: list[str], cwd: Path, env: dict[str, str]) -> ManagedProcess:
    """启动一项由本启动器拥有的进程，并把标准输出写入单独日志。"""

    ensure_runtime_dirs()
    log_path = LOG_DIR / f"{name}.log"
    log_stream = log_path.open("a", encoding="utf-8")
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_stream,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    finally:
        # 子进程已经继承了日志文件句柄，父进程无论成功失败都要关闭自己的句柄。
        log_stream.close()
    log_line(log_path, f"started pid={process.pid} command={' '.join(command)}")
    return ManagedProcess(name, process.pid, command, True, str(log_path))


def stop_owned_process(item: ManagedProcess) -> bool:
    """只停止状态文件里记录为 owned 的 PID，绝不扫描或强杀同名进程。"""

    if not item.owned or not process_alive(item.pid):
        return True
    try:
        if os.name == "nt":
            result = subprocess.run(
                ["taskkill", "/PID", str(item.pid), "/T"],
                check=False,
                capture_output=True,
                timeout=10,
            )
            # 某些开发进程只能被强制结束。这里先记录软停止失败，继续走
            # 等待和强制结束分支，避免因为一次 taskkill 返回码留下孤儿进程。
        else:
            os.kill(item.pid, signal.SIGTERM)
        deadline = time.monotonic() + 5.0
        while process_alive(item.pid) and time.monotonic() < deadline:
            time.sleep(0.1)
        if process_alive(item.pid) and os.name == "nt":
            # 先给程序正常退出机会。只有仍未退出的本批次进程才使用强制结束。
            subprocess.run(
                ["taskkill", "/PID", str(item.pid), "/T", "/F"],
                check=False,
                capture_output=True,
                timeout=10,
            )
            deadline = time.monotonic() + 5.0
            while process_alive(item.pid) and time.monotonic() < deadline:
                time.sleep(0.1)
        return not process_alive(item.pid)
    except (OSError, subprocess.SubprocessError):
        return False


def stop_process_list(processes: list[ManagedProcess]) -> bool:
    """按安全顺序回收本次已经创建的进程，避免启动中途失败留下孤儿进程。"""

    order = {"frontend": 1, "backend": 2, "model-worker": 3, "redis": 4}
    failed = False
    for item in sorted(processes, key=lambda current: order.get(current.name, 99)):
        if not stop_owned_process(item):
            failed = True
    return not failed


def stop_all() -> int:
    """按前端、后端、模型进程的反向顺序停止本次启动的进程。"""

    print_header("开发环境停止", "不会停止本机 MySQL 9.0.1，也不会停止未由本启动器创建的 Redis")
    state = read_state()
    processes = [ManagedProcess(**item) for item in state.get("processes", [])]
    order = {"frontend": 1, "backend": 2, "model-worker": 3, "redis": 4}
    processes.sort(key=lambda item: order.get(item.name, 99))
    failed = False
    for index, item in enumerate(processes, start=1):
        success = stop_owned_process(item)
        status = "完成" if success else "失败"
        print_step(index, max(len(processes), 1), status, f"{item.name} · PID {item.pid}")
        failed = failed or not success
    write_state([])
    if failed:
        print_error("有进程没有确认退出，请查看 storage/development/logs。不会继续处理其他数据库。")
        return 1
    print_success("本次启动的开发进程已停止，本机 MySQL 保持运行。")
    return 0


# 区块结束：运行目录、日志和本次进程记录。


# 区块开始：启动顺序和服务命令。每个服务都用明确的工作目录和端口。
def launch_redis(config: dict[str, str], env: dict[str, str]) -> ManagedProcess | None:
    """只有配置了明确 redis-server 路径时才启动 Redis，否则只检查已有实例。"""

    host = config["REDIS_HOST"]
    port = int(config["REDIS_PORT"])
    if local_port_open(host, port):
        print_step(3, 6, "通过", f"Redis 已在 {host}:{port} 运行，外部实例不纳入停止清单")
        return None
    command_name = config.get("REDIS_SERVER_CMD", "").strip()
    if not command_name:
        print_step(3, 6, "失败", f"Redis {host}:{port} 不可用，dev.env 未配置 REDIS_SERVER_CMD")
        return None
    command_path = command_name if Path(command_name).exists() else shutil.which(command_name)
    if not command_path:
        print_step(3, 6, "失败", f"找不到 Redis 启动程序 {command_name}")
        return None
    return start_process("redis", [command_path, "--bind", host, "--port", str(port)], PROJECT_ROOT, env)


def start_all(backend_only: bool = False) -> int:
    """执行 MySQL 检查、Redis 检查、模型进程、Spring Boot 和 Vite 的顺序。"""

    config = project_config()
    print_header("开发环境启动", "B06 · 只管理本次项目进程，不接管系统数据库")
    print_kv(
        [
            ("项目目录", str(PROJECT_ROOT)),
            ("Python", sys.executable),
            ("MySQL", f"{config['DB_HOST']}:{config['DB_PORT']} · {config['DB_NAME']}"),
            ("Redis", f"{config['REDIS_HOST']}:{config['REDIS_PORT']}"),
            ("后端", f"http://127.0.0.1:{config['BACKEND_PORT']}"),
            ("前端", f"http://127.0.0.1:{config['FRONTEND_PORT']}"),
        ]
    )

    # 先清理本启动器上次留下的状态记录，但不触碰状态文件以外的进程。
    previous = read_state().get("processes", [])
    if any(process_alive(int(item["pid"])) for item in previous if item.get("owned")):
        print_warning("检测到本项目已有启动记录，请先运行停止开发环境.bat，避免启动第二套服务。")
        return 1

    results = check_all()
    required_failures = [item for item in results if item.required and not item.passed]
    if required_failures:
        print_error("基础检查未通过，已停止启动。先按每项处理建议修复，不自动换数据库或 Python。")
        return 1

    ensure_runtime_dirs()
    env = os.environ.copy()
    env.update(load_env_file(LOCAL_ENV))
    env["SPRING_PROFILES_ACTIVE"] = "dev"
    env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{config['BACKEND_PORT']}"
    processes: list[ManagedProcess] = []

    # MySQL 只在 check_all 中检测，明确不调用 mysqld、SHUTDOWN 或 taskkill。
    print_step(2, 6, "完成", "本机 MySQL 已通过连接检查，保持现有服务不变")
    try:
        redis_item = launch_redis(config, env)
    except OSError as exc:
        print_error(f"Redis 启动失败：{exc}")
        return 1
    redis_port = int(config["REDIS_PORT"])
    redis_ready = (
        wait_for_port(config["REDIS_HOST"], redis_port, redis_item.pid, timeout=15.0)
        if redis_item
        else local_port_open(config["REDIS_HOST"], redis_port)
    )
    if not redis_ready:
        print_error("Redis 未就绪，后端依赖会话服务，已停止后续启动。")
        if redis_item:
            stop_owned_process(redis_item)
        return 1
    if redis_item:
        processes.append(redis_item)
        print_step(3, 6, "完成", f"Redis 已由本次启动器创建 · {config['REDIS_HOST']}:{redis_port}")
    else:
        print_step(3, 6, "通过", f"Redis 已在 {config['REDIS_HOST']}:{redis_port} 运行，外部实例不纳入停止清单")

    worker_port = int(config["MODEL_WORKER_PORT"])
    if local_port_open("127.0.0.1", worker_port):
        print_error(f"模型进程端口 127.0.0.1:{worker_port} 已被占用，已停止后续启动。")
        stop_process_list(processes)
        return 1
    worker_command = [sys.executable, str(WORKER_FILE), "--host", "127.0.0.1", "--port", config["MODEL_WORKER_PORT"]]
    try:
        worker_item = start_process("model-worker", worker_command, PROJECT_ROOT, env)
    except OSError as exc:
        print_error(f"模型健康进程启动失败：{exc}")
        stop_process_list(processes)
        return 1
    processes.append(worker_item)
    if not wait_for_http(f"http://127.0.0.1:{worker_port}/health", worker_item.pid):
        print_error("模型健康占位服务没有在规定时间内就绪，请查看模型进程日志。")
        stop_process_list(processes)
        return 1
    print_step(4, 6, "完成", f"模型进程健康占位服务已启动 · 127.0.0.1:{config['MODEL_WORKER_PORT']}")

    if backend_only:
        print_step(5, 6, "跳过", "按参数只启动后端，未启动 Vite 前端")
    else:
        print_step(5, 6, "待执行", "准备启动 Spring Boot 后端")

    backend_port = int(config["BACKEND_PORT"])
    if local_port_open("127.0.0.1", backend_port):
        print_error(f"Spring Boot 端口 127.0.0.1:{backend_port} 已被占用，已停止后续启动。")
        stop_process_list(processes)
        return 1
    if not build_backend(config, env):
        stop_process_list(processes)
        return 1
    java_name = config.get("JAVA_CMD", "java").strip()
    java = resolve_executable(java_name)
    if not java:
        print_error(f"找不到 Java：{java_name}")
        stop_process_list(processes)
        return 1
    backend_command = [java, "-jar", str(BACKEND_JAR), f"--server.port={backend_port}"]
    try:
        backend_item = start_process("backend", backend_command, BACKEND_DIR, env)
    except OSError as exc:
        print_error(f"Spring Boot 启动失败：{exc}")
        stop_process_list(processes)
        return 1
    processes.append(backend_item)
    if not wait_for_port("127.0.0.1", backend_port, backend_item.pid, timeout=45.0):
        print_error("Spring Boot 没有在规定时间内监听端口，请查看后端日志。")
        stop_process_list(processes)
        return 1
    print_step(5, 6, "完成", f"Spring Boot 已启动 · http://127.0.0.1:{config['BACKEND_PORT']}")

    if not backend_only:
        npm = resolve_executable("npm")
        if not npm:
            print_error("找不到 npm，无法启动 Vite 前端。")
            stop_process_list(processes)
            return 1
        # Windows 的 npm 通常是 .cmd 文件，需要交给 cmd.exe 执行。
        frontend_command = [
            os.environ.get("COMSPEC", "cmd.exe"),
            "/d",
            "/c",
            f'npm run dev -- --host 127.0.0.1 --port {config["FRONTEND_PORT"]}',
        ]
        frontend_port = int(config["FRONTEND_PORT"])
        if local_port_open("127.0.0.1", frontend_port):
            print_error(f"Vite 端口 127.0.0.1:{frontend_port} 已被占用，已停止后续启动。")
            stop_process_list(processes)
            return 1
        try:
            frontend_item = start_process("frontend", frontend_command, FRONTEND_DIR, env)
        except OSError as exc:
            print_error(f"Vite 启动失败：{exc}")
            stop_process_list(processes)
            return 1
        processes.append(frontend_item)
        if not wait_for_port("127.0.0.1", frontend_port, frontend_item.pid, timeout=30.0):
            print_error("Vite 没有在规定时间内监听端口，请查看前端日志。")
            stop_process_list(processes)
            return 1
        print_step(6, 6, "完成", f"Vite 已启动 · http://127.0.0.1:{config['FRONTEND_PORT']}")
    else:
        print_step(6, 6, "跳过", "后端模式不启动前端")

    write_state(processes)
    log_line(LOG_DIR / "launcher.log", f"started processes {[item.name for item in processes]}")
    print_success("开发服务已启动。使用停止开发环境.bat 可以只停止本次启动的进程。")
    return 0


# 区块结束：启动顺序和服务命令。


# 区块开始：状态查询和命令入口。
def show_status() -> int:
    print_header("开发环境状态")
    state = read_state()
    processes = state.get("processes", [])
    if not processes:
        print_warning("没有本启动器记录的运行进程。")
        return 0
    for item in processes:
        alive = process_alive(int(item["pid"]))
        print_step(1, 1, "运行中" if alive else "已退出", f"{item['name']} · PID {item['pid']} · {item['log_path']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="留客台 B06 开发环境启动器")
    parser.add_argument("command", choices=["check", "start", "backend-only", "stop", "status"])
    args = parser.parse_args()
    if args.command == "check":
        from check_dev import main as check_main

        # launcher 已经先吃掉了 check 参数，调用检查模块时只保留脚本名，
        # 避免 check_dev 把“check”误当成它自己的未知参数。
        original_argv = sys.argv[:]
        try:
            sys.argv = [sys.argv[0]]
            return check_main()
        finally:
            sys.argv = original_argv
    if args.command == "start":
        return start_all(False)
    if args.command == "backend-only":
        return start_all(True)
    if args.command == "stop":
        return stop_all()
    return show_status()


if __name__ == "__main__":
    raise SystemExit(main())
