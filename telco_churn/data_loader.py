# -*- coding: utf-8 -*-
"""
data_loader.py —— 数据加载与初步查看
=====================================================================
职责（对应实验手册 2.1「数据加载与初步查看」）：
  - load_dataset     ：读取 Excel / CSV 数据集，做基本校验
  - overview_dataset ：输出数据概览（维度、字段类型、缺失值、描述性统计、
                      目标变量分布、重复值检查），返回概览字典

本模块可单独运行：python -m telco_churn.data_loader
"""

from pathlib import Path
from typing import Dict, Optional

import pandas as pd

from . import config as cfg
from .utils import setup_logger


def load_dataset(
    path: Optional[Path] = None,
    sheet_name=cfg.SHEET_NAME,
    logger=None,
) -> pd.DataFrame:
    """
    加载电信客户数据集（默认 Excel，也支持 CSV）。

    参数
    ----
    path       : 数据文件路径，默认取 config.DATA_PATH
    sheet_name : Excel 工作表（0 = 第一个）
    logger     : 日志器；为 None 时创建默认日志器

    返回
    ----
    pd.DataFrame : 原始数据集
    """
    logger = logger or setup_logger("data_loader")
    path = Path(path) if path else cfg.DATA_PATH

    if not path.exists():
        raise FileNotFoundError(f"数据集不存在: {path}")

    # 根据后缀选择读取方式
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, sheet_name=sheet_name)
    elif suffix == ".csv":
        df = pd.read_csv(path)
    else:
        raise ValueError(f"不支持的文件格式: {suffix}（仅支持 .xlsx/.xls/.csv）")

    # 基本校验
    assert df.shape[0] > 0 and df.shape[1] > 0, "数据集为空"
    missing_cols = [c for c in [cfg.TARGET_COL] + cfg.DROP_COLS if c not in df.columns]
    assert not missing_cols, f"数据集缺少必需字段: {missing_cols}"

    logger.info(f"数据加载成功: {path}（工作表 {sheet_name}）")
    logger.info(f"数据规模: {df.shape[0]} 行 × {df.shape[1]} 列")
    return df


def overview_dataset(df: pd.DataFrame, logger=None) -> Dict:
    """
    输出数据概览并返回结构化摘要（对应手册 2.1）。

    内容：
      1. 维度与字段类型
      2. 缺失值概况
      3. 数值字段描述性统计
      4. 目标变量分布
      5. 重复值检查
    """
    logger = logger or setup_logger("data_loader")
    summary: Dict = {}

    # 1) 维度与字段类型
    summary["shape"] = {"rows": int(df.shape[0]), "cols": int(df.shape[1])}
    summary["dtypes"] = {c: str(t) for c, t in df.dtypes.items()}
    logger.info("【字段类型】")
    for c, t in df.dtypes.items():
        logger.info(f"  {c:<20s} {t}")

    # 2) 缺失值概况
    na_count = df.isnull().sum()
    na_cols = na_count[na_count > 0]
    summary["missing"] = {c: int(v) for c, v in na_cols.items()}
    logger.info(f"【缺失值】pandas 识别的 NaN 共 {int(na_count.sum())} 个")
    if na_cols.empty:
        logger.info("  （注意：object 类型字段可能含空白字符串，将在预处理阶段转换识别）")
    for c, v in na_cols.items():
        logger.info(f"  {c:<20s} 缺失 {v} 个（{v / len(df):.2%}）")

    # 3) 数值字段描述性统计
    num_df = df.select_dtypes(include="number")
    summary["describe_numeric"] = num_df.describe().round(4).to_dict()
    logger.info("【数值字段描述性统计】")
    logger.info("\n" + num_df.describe().round(2).to_string())

    # 4) 目标变量分布
    if cfg.TARGET_COL in df.columns:
        vc = df[cfg.TARGET_COL].value_counts()
        ratio = df[cfg.TARGET_COL].value_counts(normalize=True)
        summary["target_distribution"] = {
            "counts": {str(k): int(v) for k, v in vc.items()},
            "ratio": {str(k): round(float(v), 4) for k, v in ratio.items()},
        }
        logger.info(f"【目标变量 {cfg.TARGET_COL} 分布】")
        for k in vc.index:
            logger.info(f"  {k:<6s} {vc[k]:>5d} 条（{ratio[k]:.2%}）")

    # 5) 重复值检查
    dup = int(df.duplicated().sum())
    summary["duplicated_rows"] = dup
    id_col = cfg.DROP_COLS[0] if cfg.DROP_COLS else None
    if id_col and id_col in df.columns:
        dup_id = int(df[id_col].duplicated().sum())
        summary["duplicated_ids"] = dup_id
        logger.info(f"【重复检查】重复行 {dup} 条；重复 {id_col} {dup_id} 个")

    return summary


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    logger = setup_logger("data_loader")
    df = load_dataset(logger=logger)
    overview = overview_dataset(df, logger=logger)
    from .utils import save_json
    out = save_json(overview, cfg.RESULT_DIR / "data_overview.json")
    logger.info(f"数据概览已保存: {out}")
