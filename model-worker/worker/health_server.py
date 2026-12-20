"""B06 模型工作进程的本机健康占位服务。

这不是训练服务，也不会读取客户数据。它只证明启动器能用项目 Conda 拉起一个
本机进程，并提供健康状态。后续 B14 以后会把这里替换成真实的任务领取和算法执行。
"""

from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# 区块开始：本机健康接口。只绑定 loopback，不能从局域网直接调用。
class HealthHandler(BaseHTTPRequestHandler):
    """用最小的标准库 HTTP 服务返回模型进程状态。"""

    def do_GET(self) -> None:  # noqa: N802 - 标准库要求使用这个方法名
        if self.path not in {"/health", "/ready"}:
            self.send_error(404, "not found")
            return
        payload = {
            "status": "ok",
            "service": "telco-churn-model-worker",
            "mode": "health-placeholder",
            "time": datetime.now(timezone.utc).isoformat(),
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        # 健康探测频繁访问时不刷屏，启动器会把组件状态写入统一日志。
        return


# 区块结束：本机健康接口。


def main() -> int:
    parser = argparse.ArgumentParser(description="留客台模型进程 B06 健康占位服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5200)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), HealthHandler)
    print(f"model-worker health listening on {args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
