# -*- coding: utf-8 -*-
"""
evaluate.py —— 模型评估
=====================================================================
职责（对应实验手册 2.5「初步预测与评估」与 2.6.2「最终评估」）：
  - compute_metrics         ：计算分类核心指标（精确率 / 召回率 / F1 /
                             ROC-AUC / 准确率 / 混淆矩阵）
  - classification_report_str：生成文本格式的分类报告
  - evaluate_on_test        ：在测试集上评估模型，返回指标字典
  - build_comparison_table  ：汇总多模型 / 多阶段指标为对比表

说明：样本类别不平衡（约 27% 流失），除准确率外重点关注精确率、召回率
      与 ROC-AUC；召回率反映「找出多少真实流失客户」，精确率反映
      「预警名单中有多少真的流失」。
      本模块可单独运行：python -m telco_churn.evaluate
"""

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from . import config as cfg
from .utils import setup_logger


def compute_metrics(y_true, y_pred, y_proba=None) -> Dict:
    """
    计算二分类核心指标。

    返回
    ----
    dict: accuracy / precision / recall / f1 / roc_auc /
          confusion_matrix([[TN, FP], [FN, TP]])
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    metrics = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
    }
    if y_proba is not None:
        metrics["roc_auc"] = round(float(roc_auc_score(y_true, y_proba)), 4)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    metrics["confusion_matrix"] = {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp)}
    return metrics


def classification_report_str(y_true, y_pred, target_names=None) -> str:
    """生成 sklearn 文本分类报告。"""
    target_names = target_names or [cfg.NEG_LABEL, cfg.POS_LABEL]
    return classification_report(y_true, y_pred, target_names=target_names, digits=4)


def evaluate_on_test(model, X_test, y_test, name: str, logger=None) -> Dict:
    """
    在测试集上评估模型（对应手册 2.5 / 2.6.2）。

    返回包含指标、预测结果与概率的字典，供后续可视化与报告使用。
    """
    logger = logger or setup_logger("evaluate")
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]
    metrics = compute_metrics(y_test, y_pred, y_proba)

    logger.info(
        f"[测试集评估] {name}: "
        f"Accuracy={metrics['accuracy']:.4f} | Precision={metrics['precision']:.4f} | "
        f"Recall={metrics['recall']:.4f} | F1={metrics['f1']:.4f} | "
        f"ROC-AUC={metrics.get('roc_auc', float('nan')):.4f}"
    )
    cm = metrics["confusion_matrix"]
    logger.info(
        f"[混淆矩阵] TN={cm['TN']} FP={cm['FP']} FN={cm['FN']} TP={cm['TP']}"
    )
    return {
        "model": name,
        "metrics": metrics,
        "y_pred": y_pred,
        "y_proba": y_proba,
        "report": classification_report_str(y_test, y_pred),
    }


def build_comparison_table(records: List[Dict], logger=None) -> pd.DataFrame:
    """
    将多个模型 / 阶段的评估记录汇总为对比表。

    records 中每项需包含 keys: model, stage, metrics（由 evaluate_on_test 产生，
    可附加 stage 字段区分「基准 / 交叉验证 / 网格搜索调优」）。
    """
    logger = logger or setup_logger("evaluate")
    rows = []
    for r in records:
        m = r["metrics"]
        rows.append({
            "模型": r["model"],
            "阶段": r.get("stage", "基准模型"),
            "Accuracy": m["accuracy"],
            "Precision": m["precision"],
            "Recall": m["recall"],
            "F1": m["f1"],
            "ROC-AUC": m.get("roc_auc", np.nan),
        })
    table = pd.DataFrame(rows)
    logger.info("[指标对比表]\n" + table.to_string(index=False))
    return table


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    from sklearn.datasets import make_classification
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split

    logger = setup_logger("evaluate")
    X, y = make_classification(
        n_samples=1000, n_features=10, weights=[0.7, 0.3], random_state=cfg.SEED
    )
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=cfg.SEED, stratify=y
    )
    model = LogisticRegression(max_iter=1000, random_state=cfg.SEED).fit(X_tr, y_tr)

    result = evaluate_on_test(model, X_te, y_te, "LogisticRegression", logger=logger)
    print("\n分类报告:\n", result["report"])
    print("指标:", result["metrics"])
