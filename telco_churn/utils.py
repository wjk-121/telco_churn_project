# -*- coding: utf-8 -*-
"""
utils.py —— 通用工具函数
=====================================================================
职责：
  - set_seed           ：固定随机种子，保证实验可复现
  - setup_logger       ：配置同时输出到控制台与文件的日志器
  - save_json / load_json：结果字典的读写
  - save_figure        ：保存 matplotlib 图表
  - save_model / load_model：模型序列化（joblib）
  - timer              ：函数耗时统计装饰器

本模块可单独运行（演示各工具函数）。
"""

import json
import logging
import random
import time
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import numpy as np

from . import config as cfg


# =====================================================================
# 目录与日志
# =====================================================================
def ensure_output_dirs() -> None:
    """创建所有输出目录（logs / figures / results / models）。"""
    for d in (cfg.LOG_DIR, cfg.FIGURE_DIR, cfg.RESULT_DIR, cfg.MODEL_DIR):
        d.mkdir(parents=True, exist_ok=True)


def set_seed(seed: int = cfg.SEED) -> None:
    """
    固定所有相关库的随机种子，保证实验结果可复现。

    覆盖：Python 内置 random、numpy、以及 PYTHONHASHSEED 环境变量。
    scikit-learn 各模型通过其 random_state 参数单独固定（见 config.py）。
    """
    random.seed(seed)
    np.random.seed(seed)
    import os
    os.environ["PYTHONHASHSEED"] = str(seed)


# =====================================================================
# 日志
# =====================================================================
def setup_logger(
    name: str = "telco_churn",
    log_dir: Optional[Path] = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """
    创建日志器：同时输出到控制台与日志文件。

    参数
    ----
    name    : 日志器名称
    log_dir : 日志文件目录，默认使用 config.LOG_DIR
    level   : 日志级别

    返回
    ----
    logging.Logger : 配置好的日志器
    """
    log_dir = Path(log_dir) if log_dir else cfg.LOG_DIR
    log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()  # 避免重复添加 Handler 导致日志翻倍

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台输出
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    # 文件输出（按时间戳命名，历史日志不覆盖）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fh = logging.FileHandler(log_dir / f"run_{timestamp}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    logger.propagate = False
    return logger


# =====================================================================
# 结果读写
# =====================================================================
def save_json(data: Any, path: Path, ensure_ascii: bool = False) -> Path:
    """将字典 / 列表序列化为 JSON 文件（默认保证中文可读）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=ensure_ascii, indent=2, default=str)
    return path


def load_json(path: Path) -> Any:
    """读取 JSON 文件。"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# =====================================================================
# 图表保存
# =====================================================================
def save_figure(fig, path: Path, dpi: int = cfg.FIG_DPI) -> Path:
    """保存 matplotlib 图表（自动创建目录、紧凑布局）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    return path


# =====================================================================
# 模型序列化
# =====================================================================
def save_model(obj: Any, path: Path) -> Path:
    """用 joblib 保存模型 / 预处理器等对象。"""
    import joblib
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(obj, path)
    return path


def load_model(path: Path) -> Any:
    """读取 joblib 保存的模型对象。"""
    import joblib
    return joblib.load(path)


# =====================================================================
# 耗时统计装饰器
# =====================================================================
def timer(func: Callable) -> Callable:
    """记录函数执行耗时的装饰器（结果存入返回值不便，这里直接打印）。"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        print(f"[timer] {func.__name__} 执行耗时: {elapsed:.2f} 秒")
        return result
    return wrapper


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    # 1) 固定随机种子
    set_seed(cfg.SEED)
    r1 = [random.random() for _ in range(3)]
    set_seed(cfg.SEED)
    r2 = [random.random() for _ in range(3)]
    assert r1 == r2, "随机种子固定失败"
    print("[OK] set_seed: 两次抽样结果一致 ->", r1)

    # 2) 日志器
    logger = setup_logger("demo")
    logger.info("这是一条测试日志（控制台与文件应同时输出）")

    # 3) JSON 读写
    tmp = cfg.RESULT_DIR / "_selftest.json"
    save_json({"seed": cfg.SEED, "check": "中文测试"}, tmp)
    assert load_json(tmp)["seed"] == cfg.SEED
    print("[OK] save_json / load_json ->", tmp)

    # 4) 模型序列化
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression().fit([[0, 0], [1, 1]], [0, 1])
    save_model(m, cfg.MODEL_DIR / "_selftest.pkl")
    m2 = load_model(cfg.MODEL_DIR / "_selftest.pkl")
    assert m2.predict([[0.5, 0.5]])[0] == m.predict([[0.5, 0.5]])[0]
    print("[OK] save_model / load_model ->", cfg.MODEL_DIR / "_selftest.pkl")

    print("utils.py 自测全部通过。")
