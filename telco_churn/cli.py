"""电信客户流失实验的命令行入口。"""

import argparse
from pathlib import Path

from . import config as cfg
from .pipeline import STEPS, run_pipeline


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="基于机器学习的电信客户流失预测与分析项目（分步流程）"
    )
    parser.add_argument("--data", default=None, help="数据集路径（默认取 config.DATA_PATH）")
    parser.add_argument("--output-dir", default=None, help="输出目录（默认 outputs/）")
    parser.add_argument("--step", default="all",
                        choices=["all"] + STEPS, help="运行的步骤（默认 all 全流程）")
    parser.add_argument("--seed", type=int, default=cfg.SEED, help="随机种子")
    args = parser.parse_args(argv)

    # 应用命令行配置
    if args.data:
        cfg.DATA_PATH = Path(args.data)
    if args.output_dir:
        cfg.OUTPUT_DIR = Path(args.output_dir)
        cfg.LOG_DIR = cfg.OUTPUT_DIR / "logs"
        cfg.FIGURE_DIR = cfg.OUTPUT_DIR / "figures"
        cfg.RESULT_DIR = cfg.OUTPUT_DIR / "results"
        cfg.MODEL_DIR = cfg.OUTPUT_DIR / "models"
    cfg.SEED = args.seed
    return run_pipeline(args.step)
