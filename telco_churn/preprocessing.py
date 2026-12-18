# -*- coding: utf-8 -*-
"""
preprocessing.py —— 数据预处理
=====================================================================
职责（对应实验手册 2.2「数据预处理」）：
  1. convert_dtypes      ：修正字段类型（如 TotalCharges 含空白字符串 -> 数值）
  2. handle_missing      ：缺失值处理 —— 数值型变量均值填充（手册 2.2.1）
  3. handle_outliers     ：异常值处理 —— 基于正态分布 3σ 原则，
                           超出 [mean-3σ, mean+3σ] 的取值替换为均值（手册 2.2.2）
  4. fit_scaler / apply_scaler ：最大值-最小值标准化（Min-Max，压缩至 [0,1]，
                           手册 2.2.3）；标准化参数仅在训练集上拟合，防止数据泄露
  5. preprocess_pipeline ：串联上述步骤的完整流水线

说明：缺失值填充与异常值处理使用全量统计量（教学简化，影响极小）；
      标准化严格基于训练集拟合（fit on train, transform on all）。
      本模块可单独运行：python -m telco_churn.preprocessing
"""

from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from . import config as cfg
from .utils import setup_logger


def convert_dtypes(df: pd.DataFrame, logger=None) -> Tuple[pd.DataFrame, Dict]:
    """
    修正字段类型：
      - TotalCharges 等字段在 Excel/CSV 中可能以空白字符串形式存在缺失值，
        直接读取为 object 类型；此处用 pd.to_numeric(errors="coerce")
        统一转换为数值型，空白字符串变为 NaN，交由缺失值步骤处理。
    """
    logger = logger or setup_logger("preprocessing")
    df = df.copy()
    report: Dict = {}

    for col in cfg.NUMERIC_FEATURES:
        if col not in df.columns:
            continue
        if df[col].dtype == object:
            before_na = int(df[col].isnull().sum())
            df[col] = pd.to_numeric(df[col], errors="coerce")
            after_na = int(df[col].isnull().sum())
            newly = after_na - before_na
            report[col] = newly
            logger.info(
                f"[类型转换] {col}: object -> float64"
                f"（识别出 {newly} 个空白字符串缺失）"
            )
    return df, report


def handle_missing(
    df: pd.DataFrame,
    strategy: str = cfg.MISSING_STRATEGY,
    numeric_cols=None,
    logger=None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    缺失值处理：对数值型变量采用均值填充（手册 2.2.1）。

    返回处理后的数据与填充报告 {字段: 填充数量}。
    """
    logger = logger or setup_logger("preprocessing")
    df = df.copy()
    cols = numeric_cols or cfg.NUMERIC_FEATURES
    report: Dict = {}

    if strategy != "mean":
        raise ValueError(f"当前仅支持 'mean' 策略，收到: {strategy}")

    for col in cols:
        if col not in df.columns:
            continue
        n_missing = int(df[col].isnull().sum())
        if n_missing > 0:
            mean_val = df[col].mean()
            df[col] = df[col].fillna(mean_val)
            report[col] = n_missing
            logger.info(
                f"[缺失值填充] {col}: {n_missing} 个缺失 -> 均值 {mean_val:.2f}"
            )
        else:
            logger.info(f"[缺失值填充] {col}: 无缺失，跳过")

    # 分类字段缺失值检查（本数据集无缺失，仅做防护性提示）
    obj_na = df.select_dtypes(include="object").isnull().sum()
    if int(obj_na.sum()) > 0:
        logger.warning(f"[缺失值] 分类字段存在缺失: {obj_na[obj_na > 0].to_dict()}，建议单独处理")

    return df, report


def handle_outliers_normal_distribution(
    df: pd.DataFrame,
    numeric_cols=None,
    sigma: float = cfg.OUTLIER_SIGMA,
    action: str = cfg.OUTLIER_ACTION,
    logger=None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    异常值处理：基于正态分布原则（手册 2.2.2）。

    对每个数值型变量，认为取值应近似服从正态分布，
    超出 [mean - 3σ, mean + 3σ] 范围的样本判定为异常值，
    将其替换为该变量的均值（OUTLIER_ACTION = replace_mean）。

    返回处理后的数据与异常值报告 {字段: {lower, upper, replaced}}。
    """
    logger = logger or setup_logger("preprocessing")
    df = df.copy()
    cols = numeric_cols or cfg.NUMERIC_FEATURES
    report: Dict = {}

    for col in cols:
        if col not in df.columns:
            continue
        s = df[col]
        mean_val, std_val = s.mean(), s.std(ddof=1)
        lower = mean_val - sigma * std_val
        upper = mean_val + sigma * std_val
        mask = (s < lower) | (s > upper)
        n_out = int(mask.sum())

        if n_out > 0 and action == "replace_mean":
            df.loc[mask, col] = mean_val
            logger.info(
                f"[异常值处理] {col}: 3σ 合理范围 [{lower:.2f}, {upper:.2f}]，"
                f"{n_out} 个异常值 -> 替换为均值 {mean_val:.2f}"
            )
        elif n_out > 0:
            logger.info(f"[异常值处理] {col}: 检出 {n_out} 个异常值，动作={action}")
        else:
            logger.info(
                f"[异常值处理] {col}: 3σ 合理范围 [{lower:.2f}, {upper:.2f}]，未检出异常值"
            )

        report[col] = {
            "mean": round(float(mean_val), 4),
            "std": round(float(std_val), 4),
            "lower": round(float(lower), 4),
            "upper": round(float(upper), 4),
            "replaced": n_out,
        }

    return df, report


def fit_scaler(df_train: pd.DataFrame, numeric_cols=None) -> Dict:
    """
    在训练集上拟合 Min-Max 标准化参数（手册 2.2.3）。

    返回 {字段: {"min": ..., "max": ...}}，供 apply_scaler 使用。
    仅在训练集上拟合，避免测试集信息泄露。
    """
    cols = numeric_cols or cfg.NUMERIC_FEATURES
    params = {}
    for col in cols:
        if col in df_train.columns:
            params[col] = {"min": float(df_train[col].min()), "max": float(df_train[col].max())}
    return params


def apply_scaler(df: pd.DataFrame, params: Dict, numeric_cols=None) -> pd.DataFrame:
    """
    应用 Min-Max 标准化：x' = (x - min) / (max - min)，压缩至 [0, 1]。
    """
    df = df.copy()
    cols = numeric_cols or cfg.NUMERIC_FEATURES
    for col in cols:
        if col in df.columns and col in params:
            rng = params[col]["max"] - params[col]["min"]
            if rng == 0:  # 常数列防护
                df[col] = 0.0
            else:
                df[col] = (df[col] - params[col]["min"]) / rng
    return df


def preprocess_pipeline(
    df: pd.DataFrame,
    logger=None,
    scale: bool = False,
    scaler_params: Optional[Dict] = None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    预处理流水线：类型转换 -> 缺失值均值填充 -> 正态分布异常值处理
                  -> （可选）Min-Max 标准化。

    参数
    ----
    df             : 原始数据
    scale          : 是否执行标准化（默认 False；正式流程中先划分数据集，
                     再基于训练集 fit 标准化参数）
    scaler_params  : 已拟合的标准化参数；scale=True 且未提供时基于当前数据拟合

    返回
    ----
    (处理后的数据, 预处理报告)
    """
    logger = logger or setup_logger("preprocessing")
    report: Dict = {}

    df, type_report = convert_dtypes(df, logger)
    report["dtype_conversion"] = type_report

    df, missing_report = handle_missing(df, logger=logger)
    report["missing_fill"] = missing_report

    df, outlier_report = handle_outliers_normal_distribution(df, logger=logger)
    report["outliers"] = outlier_report

    if scale:
        params = scaler_params or fit_scaler(df)
        df = apply_scaler(df, params)
        report["scaler"] = params
        logger.info(f"[标准化] Min-Max 完成，数值特征已压缩至 [0, 1]: {list(params.keys())}")

    return df, report


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    from .data_loader import load_dataset

    logger = setup_logger("preprocessing")
    raw = load_dataset(logger=logger)
    processed, report = preprocess_pipeline(raw, logger=logger, scale=True)

    print("\n===== 预处理结果抽查 =====")
    print(processed[cfg.NUMERIC_FEATURES].describe().round(3))
    print("\n===== 预处理报告 =====")
    for k, v in report.items():
        print(f"{k}: {v}")
