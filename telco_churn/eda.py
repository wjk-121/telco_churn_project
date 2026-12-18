# -*- coding: utf-8 -*-
"""
eda.py —— 探索性数据分析（EDA）与可视化
=====================================================================
职责（对应实验手册 2.3.1「可视化分析变量分布与关联（Matplotlib）」）：
  - configure_chinese_font  ：自动配置中文字体，避免图表乱码
  - plot_target_distribution：目标变量（是否流失）分布柱状图
  - plot_numeric_histograms ：数值型变量分布直方图
  - plot_correlation_heatmap：数值型变量相关性热力图
  - plot_churn_rate_by_category：各分类特征的客户流失率对比
  - plot_churn_by_tenure    ：在网时长与流失的关系
  - run_eda                 ：一键生成全部 EDA 图表

可视化工具为 Matplotlib（手册指定）。本模块可单独运行：python -m telco_churn.eda
"""

from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")  # 无界面环境下渲染
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config as cfg
from .utils import setup_logger


# =====================================================================
# 中文字体配置
# =====================================================================
def configure_chinese_font() -> Optional[str]:
    """
    按 config.FONT_CANDIDATES 顺序选择第一个可用的中文字体，
    返回被选中的字体名；均不可用时返回 None（图表将退化为英文标签）。
    """
    from matplotlib import font_manager

    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in cfg.FONT_CANDIDATES:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False  # 正确显示负号
            return name
    plt.rcParams["axes.unicode_minus"] = False
    return None


# =====================================================================
# 各类图表
# =====================================================================
def plot_target_distribution(df: pd.DataFrame, save_path: Optional[Path] = None):
    """目标变量 Churn 的分布柱状图（含各类别占比标注）。"""
    fig, ax = plt.subplots(figsize=cfg.FIG_SIZE)
    vc = df[cfg.TARGET_COL].value_counts()
    colors = [cfg.COLOR_MAIN, cfg.COLOR_ACCENT][: len(vc)]
    bars = ax.bar(vc.index.astype(str), vc.values, color=colors, edgecolor="white", width=0.55)
    total = vc.sum()
    for bar, v in zip(bars, vc.values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            v + total * 0.01,
            f"{v} 条\n({v / total:.1%})",
            ha="center", va="bottom", fontsize=11,
        )
    ax.set_title(f"电信客户流失分布（目标变量 {cfg.TARGET_COL}）", fontsize=14, fontweight="bold")
    ax.set_xlabel("是否流失")
    ax.set_ylabel("客户数量")
    ax.set_ylim(0, vc.max() * 1.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    if save_path:
        from .utils import save_figure
        save_figure(fig, save_path)
    return fig


def plot_numeric_histograms(
    df: pd.DataFrame, numeric_cols: List[str], save_path: Optional[Path] = None
):
    """数值型变量分布直方图（含核密度参考线）。"""
    n = len(numeric_cols)
    ncols = min(3, n)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(5 * ncols, 4 * nrows))
    axes = np.atleast_1d(axes).ravel()

    for i, col in enumerate(numeric_cols):
        ax = axes[i]
        s = df[col].dropna()
        ax.hist(s, bins=30, color=cfg.COLOR_MAIN, edgecolor="white", alpha=0.85)
        # 叠加核密度曲线
        try:
            s.plot.kde(ax=ax, color=cfg.COLOR_ACCENT, linewidth=2)
        except Exception:
            pass
        ax.set_title(f"{col} 分布", fontsize=12, fontweight="bold")
        ax.set_xlabel(col)
        ax.set_ylabel("频数")
        ax.axvline(s.mean(), color=cfg.COLOR_ACCENT, linestyle="--", linewidth=1.2,
                   label=f"均值 {s.mean():.1f}")
        ax.legend(fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.3)

    for j in range(n, len(axes)):  # 隐藏多余子图
        axes[j].set_visible(False)
    fig.suptitle("数值型变量分布直方图", fontsize=14, fontweight="bold")
    if save_path:
        from .utils import save_figure
        save_figure(fig, save_path)
    return fig


def plot_correlation_heatmap(
    df: pd.DataFrame, numeric_cols: List[str], save_path: Optional[Path] = None
):
    """数值型变量相关性热力图（目标变量编码为 0/1 后一并参与）。"""
    data = df.copy()
    data["_target"] = (data[cfg.TARGET_COL] == cfg.POS_LABEL).astype(int)
    cols = [c for c in numeric_cols if c in data.columns] + ["_target"]
    corr = data[cols].corr()

    fig, ax = plt.subplots(figsize=(8, 6.5))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)))
    ax.set_yticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=45, ha="right")
    ax.set_yticklabels(cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            v = corr.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9,
                    color="white" if abs(v) > 0.5 else "black")
    fig.colorbar(im, ax=ax, shrink=0.85, label="皮尔逊相关系数")
    ax.set_title("数值型变量相关性热力图", fontsize=14, fontweight="bold")
    if save_path:
        from .utils import save_figure
        save_figure(fig, save_path)
    return fig


def plot_churn_rate_by_category(
    df: pd.DataFrame, cat_cols: List[str], save_path: Optional[Path] = None
):
    """各分类特征的客户流失率对比柱状图（按流失率降序展示类别）。"""
    n = len(cat_cols)
    ncols = 3
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(5.5 * ncols, 3.6 * nrows))
    axes = np.atleast_1d(axes).ravel()

    y = (df[cfg.TARGET_COL] == cfg.POS_LABEL).astype(int)
    overall_rate = y.mean()
    for i, col in enumerate(cat_cols):
        ax = axes[i]
        grp = (df.groupby(col, observed=True)[cfg.TARGET_COL]
                 .apply(lambda s: (s == cfg.POS_LABEL).mean())
                 .sort_values(ascending=False))
        colors = [cfg.COLOR_ACCENT if v > overall_rate else cfg.COLOR_MAIN for v in grp.values]
        bars = ax.bar(grp.index.astype(str), grp.values * 100, color=colors,
                      edgecolor="white", alpha=0.9)
        ax.axhline(overall_rate * 100, color="gray", linestyle="--", linewidth=1.2,
                   label=f"总体流失率 {overall_rate:.1%}")
        for bar, v in zip(bars, grp.values):
            ax.text(bar.get_x() + bar.get_width() / 2, v * 100 + 0.6, f"{v:.0%}",
                    ha="center", va="bottom", fontsize=9)
        ax.set_title(f"{col} 与流失率", fontsize=11, fontweight="bold")
        ax.set_ylabel("流失率 (%)")
        ax.tick_params(axis="x", rotation=30)
        ax.legend(fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.3)

    for j in range(n, len(axes)):
        axes[j].set_visible(False)
    fig.suptitle("分类特征与客户流失率（红色 = 高于总体流失率）",
                 fontsize=14, fontweight="bold")
    if save_path:
        from .utils import save_figure
        save_figure(fig, save_path)
    return fig


def plot_churn_by_tenure(df: pd.DataFrame, save_path: Optional[Path] = None):
    """在网时长（tenure）与流失的关系：分组合直方图。"""
    fig, ax = plt.subplots(figsize=cfg.FIG_SIZE)
    for label, color in [(cfg.NEG_LABEL, cfg.COLOR_MAIN), (cfg.POS_LABEL, cfg.COLOR_ACCENT)]:
        s = df.loc[df[cfg.TARGET_COL] == label, "tenure"]
        ax.hist(s, bins=36, alpha=0.55, color=color, edgecolor="white",
                label=f"{'未流失' if label == cfg.NEG_LABEL else '已流失'}（n={len(s)}）")
    ax.set_title("在网时长（tenure）与客户流失的关系", fontsize=14, fontweight="bold")
    ax.set_xlabel("在网时长（月）")
    ax.set_ylabel("客户数量")
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    if save_path:
        from .utils import save_figure
        save_figure(fig, save_path)
    return fig


# =====================================================================
# 一键生成全部 EDA 图表
# =====================================================================
def run_eda(df: pd.DataFrame, figure_dir: Path = cfg.FIGURE_DIR, logger=None) -> Dict[str, Path]:
    """生成全部 EDA 图表并返回 {图表名: 路径} 字典。"""
    logger = logger or setup_logger("eda")
    figure_dir = Path(figure_dir)
    figure_dir.mkdir(parents=True, exist_ok=True)

    font = configure_chinese_font()
    logger.info(f"[EDA] 中文字体: {font or '未找到（图表将使用英文标签）'}")

    cat_cols = [
        "gender", "SeniorCitizen", "Partner", "Dependents", "PhoneService",
        "MultipleLines", "InternetService", "OnlineSecurity", "OnlineBackup",
        "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies",
        "Contract", "PaperlessBilling", "PaymentMethod",
    ]
    cat_cols = [c for c in cat_cols if c in df.columns]

    figures = {
        "01_target_distribution": figure_dir / "01_target_distribution.png",
        "02_numeric_histograms": figure_dir / "02_numeric_histograms.png",
        "03_correlation_heatmap": figure_dir / "03_correlation_heatmap.png",
        "04_churn_rate_by_category": figure_dir / "04_churn_rate_by_category.png",
        "05_churn_by_tenure": figure_dir / "05_churn_by_tenure.png",
    }

    logger.info("[EDA] 1/5 绘制目标变量分布 ...")
    plot_target_distribution(df, figures["01_target_distribution"])

    logger.info("[EDA] 2/5 绘制数值型变量直方图 ...")
    plot_numeric_histograms(df, cfg.NUMERIC_FEATURES, figures["02_numeric_histograms"])

    logger.info("[EDA] 3/5 绘制相关性热力图 ...")
    plot_correlation_heatmap(df, cfg.NUMERIC_FEATURES, figures["03_correlation_heatmap"])

    logger.info("[EDA] 4/5 绘制分类特征流失率 ...")
    plot_churn_rate_by_category(df, cat_cols, figures["04_churn_rate_by_category"])

    logger.info("[EDA] 5/5 绘制在网时长与流失关系 ...")
    plot_churn_by_tenure(df, figures["05_churn_by_tenure"])

    logger.info(f"[EDA] 完成，共 {len(figures)} 张图表 -> {figure_dir}")
    return figures


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    from .data_loader import load_dataset
    from .preprocessing import preprocess_pipeline

    logger = setup_logger("eda")
    raw = load_dataset(logger=logger)
    # EDA 使用「缺失值填充 + 异常值处理」后的数据（不标准化，保留原始量纲便于观察）
    df_clean, _ = preprocess_pipeline(raw, logger=logger, scale=False)
    figs = run_eda(df_clean, logger=logger)
    print("\n生成的图表：")
    for k, v in figs.items():
        print(f"  {k}: {v}")
