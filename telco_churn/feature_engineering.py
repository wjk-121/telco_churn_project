# -*- coding: utf-8 -*-
"""
feature_engineering.py —— 特征工程（特征筛选与编码）
=====================================================================
职责（对应实验手册 2.3.2「特征工程（特征筛选与编码）」）：
  1. split_features_target ：剔除无预测意义的 ID 字段，分离特征矩阵 X 与目标 y
  2. encode_target         ：目标变量 Yes/No -> 1/0
  3. one_hot_encode        ：分类型变量独热编码（One-Hot），训练/测试列对齐
  4. filter_features       ：特征筛选 —— 剔除（准）常量特征，
                             可选按与目标变量的相关性阈值筛选关键特征
  5. build_feature_matrix  ：特征工程完整流水线入口

说明：树模型（随机森林）对无关特征具有一定鲁棒性，且保留完整特征有利于
      业务解释，因此默认保留全部特征；相关性筛选可通过
      config.FEATURE_CORR_THRESHOLD 开启。
      本模块可单独运行：python -m telco_churn.feature_engineering
"""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from . import config as cfg
from .utils import setup_logger


def split_features_target(
    df: pd.DataFrame,
    target_col: str = cfg.TARGET_COL,
    drop_cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.Series]:
    """剔除 ID 等无意义字段，分离特征矩阵 X 与原始目标标签 y。"""
    drop_cols = (drop_cols or cfg.DROP_COLS) + [target_col]
    drop_cols = [c for c in drop_cols if c in df.columns]
    X = df.drop(columns=drop_cols)
    y = df[target_col].copy()
    return X, y


def encode_target(y: pd.Series) -> pd.Series:
    """目标变量编码：Yes(流失) -> 1，No(未流失) -> 0。"""
    return (y == cfg.POS_LABEL).astype(int)


def one_hot_encode(
    X_train: pd.DataFrame, X_test: Optional[pd.DataFrame] = None
) -> Tuple[pd.DataFrame, Optional[pd.DataFrame]]:
    """
    分类型变量独热编码。

    - 使用 pd.get_dummies（drop_first=False，保留全部类别，便于解释）；
    - 训练集与测试集按列对齐（测试集缺失的虚拟列补 0，多出的列删除），
      保证两侧特征矩阵结构一致。
    """
    cat_cols = X_train.select_dtypes(include="object").columns.tolist()
    X_train_enc = pd.get_dummies(X_train, columns=cat_cols, dummy_na=False)

    if X_test is not None:
        X_test_enc = pd.get_dummies(X_test, columns=cat_cols, dummy_na=False)
        X_train_enc, X_test_enc = X_train_enc.align(X_test_enc, join="left", axis=1)
        X_test_enc = X_test_enc.fillna(0)  # 训练集中未出现的类别补 0
        return X_train_enc, X_test_enc
    return X_train_enc, None


def filter_features(
    X_encoded: pd.DataFrame,
    y_encoded: pd.Series,
    corr_threshold: float = cfg.FEATURE_CORR_THRESHOLD,
    variance_threshold: float = cfg.VARIANCE_THRESHOLD,
    logger=None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    特征筛选：
      1. 方差筛选：剔除（准）常量特征（方差 <= variance_threshold）；
      2. 相关性筛选（可选）：剔除 |corr(feature, target)| < corr_threshold
         的低相关特征（corr_threshold = 0 时关闭）。

    返回 (筛选后的特征矩阵, 筛选报告)。
    """
    logger = logger or setup_logger("feature_engineering")
    report: Dict = {"dropped_constant": [], "dropped_low_corr": []}
    X = X_encoded.copy()

    # 1) 方差筛选
    variances = X.var(axis=0)
    constant_cols = variances[variances <= variance_threshold].index.tolist()
    if constant_cols:
        X = X.drop(columns=constant_cols)
        report["dropped_constant"] = constant_cols
        logger.info(f"[特征筛选] 剔除常量/准常量特征 {len(constant_cols)} 个: {constant_cols}")
    else:
        logger.info("[特征筛选] 未发现常量/准常量特征")

    # 2) 相关性筛选
    if corr_threshold > 0:
        corr = X.apply(lambda col: np.corrcoef(col.astype(float), y_encoded)[0, 1])
        low_corr_cols = corr[corr.abs() < corr_threshold].index.tolist()
        if low_corr_cols:
            X = X.drop(columns=low_corr_cols)
            report["dropped_low_corr"] = low_corr_cols
            logger.info(
                f"[特征筛选] 按相关性阈值 {corr_threshold} 剔除低相关特征 "
                f"{len(low_corr_cols)} 个: {low_corr_cols}"
            )
        else:
            logger.info(f"[特征筛选] 无 |corr| < {corr_threshold} 的低相关特征")
    else:
        logger.info("[特征筛选] 相关性筛选未开启（corr_threshold = 0），保留全部特征")

    report["kept_features"] = X.shape[1]
    logger.info(f"[特征筛选] 最终保留特征数: {X.shape[1]}")
    return X, report


def build_feature_matrix(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train_encoded: pd.Series,
    logger=None,
) -> Tuple[pd.DataFrame, pd.DataFrame, List[str], Dict]:
    """
    特征工程完整流水线：独热编码 -> 特征筛选 -> 列对齐。

    返回 (编码后的 X_train, 编码后的 X_test, 特征名列表, 筛选报告)。
    """
    logger = logger or setup_logger("feature_engineering")

    X_train_enc, X_test_enc = one_hot_encode(X_train, X_test)
    logger.info(f"[编码] 独热编码完成: {X_train.shape[1]} 个原始字段 -> "
                f"{X_train_enc.shape[1]} 个模型输入特征")

    X_train_filt, report = filter_features(
        X_train_enc, y_train_encoded, logger=logger
    )
    # 同步筛选测试集列
    X_test_filt = X_test_enc[X_train_filt.columns]

    feature_names = X_train_filt.columns.tolist()
    report["final_features"] = feature_names
    logger.info(f"[特征工程] 完成，训练集形状 {X_train_filt.shape}，测试集形状 {X_test_filt.shape}")
    return X_train_filt, X_test_filt, feature_names, report


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    from .data_loader import load_dataset
    from .preprocessing import preprocess_pipeline
    from sklearn.model_selection import train_test_split

    logger = setup_logger("feature_engineering")
    raw = load_dataset(logger=logger)
    df_clean, _ = preprocess_pipeline(raw, logger=logger, scale=False)

    X, y_raw = split_features_target(df_clean)
    y = encode_target(y_raw)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=cfg.TEST_SIZE, random_state=cfg.SEED, stratify=y
    )
    X_train_enc, X_test_enc, feats, report = build_feature_matrix(
        X_train, X_test, y_train, logger=logger
    )
    print("\n最终特征矩阵（前 5 行 × 前 8 列）：")
    print(X_train_enc.iloc[:5, :8])
    print(f"\n特征总数: {len(feats)}")
    print(f"前 10 个特征: {feats[:10]}")
