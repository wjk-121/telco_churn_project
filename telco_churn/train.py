# -*- coding: utf-8 -*-
"""
train.py —— 模型训练
=====================================================================
职责（对应实验手册 2.4.2「进行模型训练」与 2.6.1「超参数调优（网格搜索）」）：
  1. train_val_test_split ：训练 / 验证 / 测试集划分（分层抽样）
  2. train_single_model   ：训练单个模型，记录训练集与验证集指标、耗时
  3. cross_validate_model ：K 折交叉验证（同时记录训练分与验证分，
                            观察过拟合 / 欠拟合）
  4. grid_search_tune     ：网格搜索 + 交叉验证超参数调优

训练日志通过 logging 同时输出到控制台与文件（outputs/logs/）。
本模块可单独运行：python -m telco_churn.train（使用示例数据走完整训练流程）
"""

import time
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import (
    GridSearchCV,
    cross_validate,
    train_test_split,
)

from . import config as cfg
from .evaluate import compute_metrics
from .utils import setup_logger


def train_val_test_split(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = cfg.TEST_SIZE,
    val_size: float = cfg.VAL_SIZE,
    seed: int = cfg.SEED,
    stratify: bool = cfg.STRATIFY,
    logger=None,
) -> Tuple:
    """
    划分训练 / 验证 / 测试集。

    步骤：先按 test_size 留出测试集，再将剩余部分按 val_size
    （占训练集比例）划分验证集。stratify=True 时按目标变量分层，
    保持各集合流失比例一致。
    """
    logger = logger or setup_logger("train")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=seed, stratify=y if stratify else None
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train, y_train, test_size=val_size, random_state=seed,
        stratify=y_train if stratify else None,
    )

    logger.info(
        f"[数据划分] 训练集 {X_train.shape[0]} 条 | 验证集 {X_val.shape[0]} 条 | "
        f"测试集 {X_test.shape[0]} 条（分层抽样保持流失比例）"
    )
    logger.info(
        f"[数据划分] 流失率 —— 训练 {y_train.mean():.2%} / "
        f"验证 {y_val.mean():.2%} / 测试 {y_test.mean():.2%}"
    )
    return X_train, X_val, X_test, y_train, y_val, y_test


def train_single_model(
    model,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    name: str,
    logger=None,
) -> Dict:
    """
    训练单个模型并记录「训练集 / 验证集」指标（对应手册 2.4.2）。

    指标包括：准确率、精确率、召回率、F1、ROC-AUC。
    同时记录训练耗时（秒）。
    """
    logger = logger or setup_logger("train")

    start = time.perf_counter()
    model.fit(X_train, y_train)
    elapsed = time.perf_counter() - start

    # 训练集指标
    y_tr_pred = model.predict(X_train)
    y_tr_proba = model.predict_proba(X_train)[:, 1]
    train_metrics = compute_metrics(y_train, y_tr_pred, y_tr_proba)

    # 验证集指标
    y_val_pred = model.predict(X_val)
    y_val_proba = model.predict_proba(X_val)[:, 1]
    val_metrics = compute_metrics(y_val, y_val_pred, y_val_proba)

    record = {
        "model": name,
        "train_metrics": train_metrics,
        "val_metrics": val_metrics,
        "train_time_sec": round(elapsed, 3),
    }
    logger.info(
        f"[训练完成] {name}: 耗时 {elapsed:.2f}s | "
        f"训练集 ROC-AUC={train_metrics['roc_auc']:.4f} | "
        f"验证集 ROC-AUC={val_metrics['roc_auc']:.4f}"
    )
    return record


def cross_validate_model(
    model,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    name: str,
    cv: int = cfg.CV_FOLDS,
    scoring: str = cfg.SCORING,
    logger=None,
) -> Dict:
    """
    K 折交叉验证：在训练集上评估模型稳定性。

    return_train_score=True 同时返回训练分与验证分，
    用于判断过拟合（训练分高、验证分低）或欠拟合（两者均低）。
    """
    logger = logger or setup_logger("train")

    result = cross_validate(
        model, X_train, y_train, cv=cv, scoring=scoring,
        return_train_score=True, n_jobs=-1,
    )
    record = {
        "model": name,
        "cv_folds": cv,
        "scoring": scoring,
        "cv_train_mean": round(float(np.mean(result["train_score"])), 4),
        "cv_train_std": round(float(np.std(result["train_score"])), 4),
        "cv_val_mean": round(float(np.mean(result["test_score"])), 4),
        "cv_val_std": round(float(np.std(result["test_score"])), 4),
    }
    logger.info(
        f"[交叉验证] {name}（{cv} 折, {scoring}）: "
        f"训练 {record['cv_train_mean']:.4f}±{record['cv_train_std']:.4f} | "
        f"验证 {record['cv_val_mean']:.4f}±{record['cv_val_std']:.4f}"
    )
    return record


def grid_search_tune(
    model,
    param_grid: Dict,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    name: str,
    cv: int = cfg.CV_FOLDS,
    scoring: str = cfg.SCORING,
    logger=None,
):
    """
    网格搜索超参数调优（对应手册 2.6.1）。

    在训练集上通过交叉验证遍历参数网格，选出交叉验证均分最高的组合。
    返回 (最优模型, 调优记录字典)。
    """
    logger = logger or setup_logger("train")
    n_comb = int(np.prod([len(v) for v in param_grid.values()]))
    logger.info(
        f"[网格搜索] {name}: {n_comb} 组参数 × {cv} 折交叉验证 "
        f"（评分指标 {scoring}），参数空间 {param_grid}"
    )

    grid = GridSearchCV(
        estimator=model,
        param_grid=param_grid,
        cv=cv,
        scoring=scoring,
        n_jobs=-1,
        refit=True,           # 用最优参数在全量训练集上重训
        return_train_score=True,
    )
    start = time.perf_counter()
    grid.fit(X_train, y_train)
    elapsed = time.perf_counter() - start

    record = {
        "model": name,
        "best_params": grid.best_params_,
        "best_cv_score": round(float(grid.best_score_), 4),
        "search_time_sec": round(elapsed, 2),
        "n_candidates": n_comb,
    }
    logger.info(
        f"[网格搜索] {name}: 最优参数 {grid.best_params_}，"
        f"交叉验证 {scoring}={grid.best_score_:.4f}（耗时 {elapsed:.1f}s）"
    )
    return grid.best_estimator_, record


# =====================================================================
# 模块自测入口（使用模拟数据快速验证训练流程）
# =====================================================================
if __name__ == "__main__":
    from sklearn.datasets import make_classification

    logger = setup_logger("train")
    logger.info("[自测] 生成模拟二分类数据验证训练流程 ...")

    X, y = make_classification(
        n_samples=1000, n_features=20, n_informative=8,
        weights=[0.7, 0.3], random_state=cfg.SEED,
    )
    X = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    y = pd.Series(y)

    X_train, X_val, X_test, y_train, y_val, y_test = train_val_test_split(
        X, y, logger=logger
    )

    from .models import build_models
    models = build_models(use_mlp=False, logger=logger)
    for name, model in models.items():
        train_single_model(model, X_train, y_train, X_val, y_val, name, logger=logger)
        cross_validate_model(model, X_train, y_train, name, logger=logger)

    best, record = grid_search_tune(
        models["RandomForest"], cfg.GRID_PARAMS["RandomForest"],
        X_train, y_train, "RandomForest", logger=logger,
    )
    print("\n网格搜索记录:", record)
