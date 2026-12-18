# -*- coding: utf-8 -*-
"""
visualize.py —— 结果可视化
=====================================================================
职责（对应实验手册 2.5 / 2.6.2 / 2.7 的结果呈现）：
  - plot_model_comparison        ：多模型验证集指标对比柱状图
  - plot_roc_curves              ：ROC 曲线（多模型叠加）
  - plot_pr_curves               ：精确率-召回率曲线
  - plot_confusion_matrix        ：混淆矩阵热力图
  - plot_feature_importance      ：模型自带特征重要性条形图（随机森林）
  - plot_permutation_importance  ：排列重要性（模型无关解释）
  - plot_feature_importance_heatmap：特征重要性热力图（手册 2.7 指定方式）
  - plot_gridsearch_results      ：网格搜索结果热力图
  - plot_learning_curve          ：学习曲线（训练/验证指标随样本量变化）

本模块可单独运行：python -m telco_churn.visualize
"""

from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    auc,
    confusion_matrix,
    precision_recall_curve,
    roc_curve,
)
from sklearn.model_selection import learning_curve

from . import config as cfg
from .eda import configure_chinese_font
from .utils import save_figure, setup_logger


def plot_model_comparison(records: List[Dict], save_path: Optional[Path] = None):
    """
    多模型指标对比柱状图。

    records: [{"model": 名称, "metrics": {...}}, ...]
    """
    names = [r["model"] for r in records]
    metrics_keys = ["accuracy", "precision", "recall", "f1", "roc_auc"]
    labels = ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]
    x = np.arange(len(metrics_keys))
    width = 0.8 / len(names)

    fig, ax = plt.subplots(figsize=(11, 6))
    for i, r in enumerate(records):
        vals = [r["metrics"].get(k, np.nan) for k in metrics_keys]
        bars = ax.bar(x + i * width, vals, width,
                      label=r["model"], color=cfg.COLOR_PALETTE[i % len(cfg.COLOR_PALETTE)],
                      edgecolor="white")
        for bar, v in zip(bars, vals):
            if not np.isnan(v):
                ax.text(bar.get_x() + bar.get_width() / 2, v + 0.008, f"{v:.3f}",
                        ha="center", va="bottom", fontsize=8, rotation=90)
    ax.set_xticks(x + width * (len(names) - 1) / 2)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("指标值")
    ax.set_title("各模型测试集指标对比", fontsize=14, fontweight="bold")
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_roc_curves(results: Dict[str, Dict], save_path: Optional[Path] = None):
    """
    ROC 曲线叠加图。

    results: {模型名: {"y_true": ..., "y_proba": ...}}
    """
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    for i, (name, r) in enumerate(results.items()):
        fpr, tpr, _ = roc_curve(r["y_true"], r["y_proba"])
        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, linewidth=2,
                color=cfg.COLOR_PALETTE[i % len(cfg.COLOR_PALETTE)],
                label=f"{name} (AUC = {roc_auc:.4f})")
    ax.plot([0, 1], [0, 1], "k--", linewidth=1, label="随机猜测 (AUC = 0.5000)")
    ax.set_xlabel("假正率 FPR")
    ax.set_ylabel("真正率 TPR")
    ax.set_title("ROC 曲线对比", fontsize=14, fontweight="bold")
    ax.legend(loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_pr_curves(results: Dict[str, Dict], save_path: Optional[Path] = None):
    """精确率-召回率（PR）曲线叠加图（不平衡数据下比 ROC 更敏感）。"""
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    baseline = np.mean([np.mean(r["y_true"]) for r in results.values()])
    for i, (name, r) in enumerate(results.items()):
        precision, recall, _ = precision_recall_curve(r["y_true"], r["y_proba"])
        ap = auc(recall, precision)
        ax.plot(recall, precision, linewidth=2,
                color=cfg.COLOR_PALETTE[i % len(cfg.COLOR_PALETTE)],
                label=f"{name} (AP = {ap:.4f})")
    ax.axhline(baseline, color="gray", linestyle="--", linewidth=1,
               label=f"随机猜测 (AP = {baseline:.4f})")
    ax.set_xlabel("召回率 Recall")
    ax.set_ylabel("精确率 Precision")
    ax.set_title("精确率-召回率（PR）曲线对比", fontsize=14, fontweight="bold")
    ax.legend(loc="lower left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_confusion_matrix(y_true, y_pred, title: str, save_path: Optional[Path] = None):
    """混淆矩阵热力图（含计数与比例标注）。"""
    cm = confusion_matrix(y_true, y_pred)
    cm_norm = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(cm, cmap="Blues")
    labels = [cfg.NEG_LABEL, cfg.POS_LABEL]
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(labels); ax.set_yticklabels(labels)
    ax.set_xlabel("预测标签"); ax.set_ylabel("真实标签")
    ax.set_title(f"{title}\n混淆矩阵", fontsize=13, fontweight="bold")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{cm[i, j]}\n({cm_norm[i, j]:.1%})",
                    ha="center", va="center", fontsize=12,
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_feature_importance(
    model, feature_names: List[str], top_n: int = cfg.TOP_N_FEATURES,
    title: str = "随机森林特征重要性 Top 20", save_path: Optional[Path] = None
):
    """模型自带特征重要性条形图（随机森林 impurity importance）。"""
    if not hasattr(model, "feature_importances_"):
        raise ValueError(f"模型 {type(model).__name__} 不支持 feature_importances_ 属性")
    importances = model.feature_importances_
    idx = np.argsort(importances)[::-1][:top_n]
    names = [feature_names[i] for i in idx]
    vals = importances[idx]

    fig, ax = plt.subplots(figsize=(9, max(5, top_n * 0.42)))
    bars = ax.barh(range(len(names)), vals[::-1],
                   color=cfg.COLOR_MAIN, edgecolor="white", alpha=0.9)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names[::-1])
    ax.set_xlabel("重要性（impurity importance）")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_permutation_importance(
    model, X, y, feature_names: List[str], top_n: int = cfg.TOP_N_FEATURES,
    save_path: Optional[Path] = None
):
    """
    排列重要性（Permutation Importance，模型无关）。

    思路：随机打乱某特征的取值，观察测试集指标下降幅度，
    下降越多说明该特征越重要。
    """
    from sklearn.inspection import permutation_importance

    result = permutation_importance(
        model, X, y, n_repeats=10, random_state=cfg.SEED, scoring=cfg.SCORING, n_jobs=-1
    )
    idx = result.importances_mean.argsort()[::-1][:top_n]
    names = [feature_names[i] for i in idx]
    vals = result.importances_mean[idx]
    stds = result.importances_std[idx]

    fig, ax = plt.subplots(figsize=(9, max(5, top_n * 0.42)))
    ax.barh(range(len(names)), vals[::-1], xerr=stds[::-1],
            color=cfg.COLOR_ACCENT, edgecolor="white", alpha=0.85,
            error_kw=dict(ecolor="gray", lw=1, capsize=3))
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names[::-1])
    ax.set_xlabel(f"平均 ROC-AUC 下降幅度（{cfg.SCORING}）")
    ax.set_title("排列重要性 Top 20（Permutation Importance）", fontsize=13, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_feature_importance_heatmap(
    X_encoded: pd.DataFrame,
    y_encoded: pd.Series,
    importances: np.ndarray,
    feature_names: List[str],
    top_n: int = 12,
    save_path: Optional[Path] = None,
):
    """
    特征重要性热力图（手册 2.7 指定的分析方式）。

    取重要性 Top-N 特征，展示它们之间的相关性热力图，
    颜色标注各特征与目标变量（是否流失）的相关性强弱，
    帮助识别「重要且相关」的关键驱动因素。
    """
    idx = np.argsort(importances)[::-1][:top_n]
    top_names = [feature_names[i] for i in idx]
    data = X_encoded[top_names].astype(float).copy()
    data["Churn"] = np.asarray(y_encoded)
    corr = data.corr()

    fig, ax = plt.subplots(figsize=(9.5, 8))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)))
    ax.set_yticks(range(len(corr)))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(corr.index, fontsize=9)
    for i in range(len(corr)):
        for j in range(len(corr)):
            v = corr.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if abs(v) > 0.5 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8, label="相关系数")
    ax.set_title(f"Top {top_n} 重要特征相关性热力图（含目标变量 Churn）",
                 fontsize=13, fontweight="bold")
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_gridsearch_results(cv_results: Dict, param_names: List[str],
                            save_path: Optional[Path] = None):
    """
    网格搜索结果热力图。

    - 2 个超参数：单张热力图；
    - 3 个及以上超参数：小分子图（前两个参数作坐标轴，其余参数分面）。
    """
    df = pd.DataFrame(cv_results)
    p1, p2 = "param_" + param_names[0], "param_" + param_names[1]
    rest = ["param_" + p for p in param_names[2:]]

    if rest:
        pivots = {}
        for key, sub in df.groupby(rest):
            if not isinstance(key, tuple):
                key = (key,)
            pivots[key] = sub.pivot_table(index=p1, columns=p2, values="mean_test_score")
    else:
        pivots = {None: df.pivot_table(index=p1, columns=p2, values="mean_test_score")}

    n = len(pivots)
    ncols = min(2, n)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(7 * ncols, 5 * nrows))
    axes = np.atleast_1d(axes).ravel()

    for ax, (key, pivot) in zip(axes, pivots.items()):
        im = ax.imshow(pivot.values, cmap="viridis", aspect="auto")
        ax.set_xticks(range(pivot.shape[1]))
        ax.set_yticks(range(pivot.shape[0]))
        ax.set_xticklabels(pivot.columns)
        ax.set_yticklabels(pivot.index)
        ax.set_xlabel(param_names[1])
        ax.set_ylabel(param_names[0])
        vmin, vmax = pivot.values.min(), pivot.values.max()
        for i in range(pivot.shape[0]):
            for j in range(pivot.shape[1]):
                v = pivot.values[i, j]
                ax.text(j, i, f"{v:.4f}", ha="center", va="center", fontsize=9,
                        color="white" if v < vmin + 0.6 * (vmax - vmin) else "black")
        title = "网格搜索交叉验证得分"
        if key:
            extra = ", ".join(f"{p[6:]}={v}" for p, v in zip(rest, key))
            title += f"（{extra}）"
        ax.set_title(title, fontsize=12, fontweight="bold")
        fig.colorbar(im, ax=ax, shrink=0.85, label=f"交叉验证 {cfg.SCORING} 均分")

    for j in range(n, len(axes)):
        axes[j].set_visible(False)
    if save_path:
        save_figure(fig, save_path)
    return fig


def plot_learning_curve(
    model, X, y, cv: int = 5, train_sizes=None, save_path: Optional[Path] = None
):
    """学习曲线：训练/验证指标随训练样本量的变化（判断偏差/方差）。"""
    train_sizes = train_sizes or np.linspace(0.1, 1.0, 8)
    sizes, train_scores, val_scores = learning_curve(
        model, X, y, cv=cv, scoring=cfg.SCORING,
        train_sizes=train_sizes, n_jobs=-1, random_state=cfg.SEED,
    )
    train_mean, train_std = train_scores.mean(axis=1), train_scores.std(axis=1)
    val_mean, val_std = val_scores.mean(axis=1), val_scores.std(axis=1)

    fig, ax = plt.subplots(figsize=cfg.FIG_SIZE)
    ax.plot(sizes, train_mean, "o-", color=cfg.COLOR_MAIN, label="训练集得分")
    ax.fill_between(sizes, train_mean - train_std, train_mean + train_std,
                    alpha=0.15, color=cfg.COLOR_MAIN)
    ax.plot(sizes, val_mean, "s-", color=cfg.COLOR_ACCENT, label="验证集得分")
    ax.fill_between(sizes, val_mean - val_std, val_mean + val_std,
                    alpha=0.15, color=cfg.COLOR_ACCENT)
    ax.set_xlabel("训练样本数")
    ax.set_ylabel(f"{cfg.SCORING} 得分")
    ax.set_title(f"学习曲线（{type(model).__name__}）", fontsize=13, fontweight="bold")
    ax.legend(loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.3)
    if save_path:
        save_figure(fig, save_path)
    return fig


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    configure_chinese_font()
    logger = setup_logger("visualize")
    logger.info("[自测] 使用模拟数据验证可视化函数 ...")

    from sklearn.datasets import make_classification
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split

    X, y = make_classification(
        n_samples=1000, n_features=15, n_informative=6,
        weights=[0.7, 0.3], random_state=cfg.SEED,
    )
    X = pd.DataFrame(X, columns=[f"feature_{i}" for i in range(15)])
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=cfg.SEED, stratify=y
    )
    model = RandomForestClassifier(n_estimators=100, random_state=cfg.SEED).fit(X_tr, y_tr)
    y_proba = model.predict_proba(X_te)[:, 1]
    y_pred = model.predict(X_te)

    out = cfg.FIGURE_DIR / "_selftest"
    out.mkdir(parents=True, exist_ok=True)
    plot_roc_curves({"RandomForest": {"y_true": y_te, "y_proba": y_proba}}, out / "roc.png")
    plot_confusion_matrix(y_te, y_pred, "RandomForest", out / "cm.png")
    plot_feature_importance(model, X.columns.tolist(), top_n=10, save_path=out / "imp.png")
    plot_feature_importance_heatmap(X_te, y_te, model.feature_importances_,
                                    X.columns.tolist(), top_n=8, save_path=out / "heatmap.png")
    plot_learning_curve(model, X_tr, y_tr, save_path=out / "lc.png")
    logger.info(f"[自测] 可视化函数验证完成，输出 -> {out}")
