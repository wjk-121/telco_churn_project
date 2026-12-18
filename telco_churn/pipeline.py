# -*- coding: utf-8 -*-
"""
pipeline.py —— 项目主流程（分步调用）
=====================================================================
按实验手册的完整步骤编排全流程：

  step 1  load        数据加载与初步查看        （手册 2.1）
  step 2  preprocess  数据预处理                （手册 2.2：缺失值/异常值/标准化）
  step 3  eda         探索性数据分析可视化      （手册 2.3.1）
  step 4  features    特征工程（筛选 + 编码）   （手册 2.3.2）
  step 5  train       基准模型训练（含交叉验证）（手册 2.4）
  step 6  tune        网格搜索超参数调优        （手册 2.6.1）
  step 7  evaluate    最终评估与模型对比        （手册 2.5 / 2.6.2）
  step 8  importance  特征重要性分析            （手册 2.7）
  step 9  report      汇总项目报告              （手册 2.8）

用法：
  python main.py                     # 运行全流程
  python main.py --step train        # 仅运行指定步骤（自动准备其上游数据）
  python main.py --step all          # 等同默认
  python main.py --data <路径>       # 指定数据集
  python main.py --output-dir <目录> # 指定输出目录
"""

import time
from typing import Dict

import numpy as np
import pandas as pd

from . import config as cfg
from .reporting import generate_markdown_report
from .utils import ensure_output_dirs, save_json, save_model, set_seed, setup_logger

# ---------------------------------------------------------------------
# 步骤定义（顺序执行）
# ---------------------------------------------------------------------
STEPS = ["load", "preprocess", "eda", "features", "train", "tune",
         "evaluate", "importance", "report"]


def _jsonable(v):
    """将 numpy 类型递归转换为 Python 原生类型（保证 JSON 可序列化）。"""
    if isinstance(v, np.ndarray):
        return [_jsonable(x) for x in v.tolist()]
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return v


# =====================================================================
# 数据准备辅助函数（供各步骤按需复用，保证单步骤也可独立运行）
# =====================================================================
def _prepare_modeling_data(logger) -> Dict:
    """加载 -> 预处理 -> 划分 -> 编码，返回建模所需全部数据。"""
    from .data_loader import load_dataset, overview_dataset
    from .preprocessing import preprocess_pipeline, fit_scaler, apply_scaler
    from .feature_engineering import (
        build_feature_matrix,
        encode_target,
        split_features_target,
    )
    from .train import train_val_test_split

    raw = load_dataset(logger=logger)
    # 预处理：缺失值均值填充 + 正态分布异常值处理（标准化在划分后进行）
    df_clean, prep_report = preprocess_pipeline(raw, logger=logger, scale=False)

    X, y_raw = split_features_target(df_clean)
    y = encode_target(y_raw)

    # 训练/验证/测试划分（分层抽样）
    X_train, X_val, X_test, y_train, y_val, y_test = train_val_test_split(
        X, y, logger=logger
    )

    # Min-Max 标准化：参数仅在训练集上拟合（防止数据泄露）
    scaler_params = fit_scaler(X_train)
    X_train = apply_scaler(X_train, scaler_params)
    X_val = apply_scaler(X_val, scaler_params)
    X_test = apply_scaler(X_test, scaler_params)
    logger.info("[标准化] Min-Max 完成（参数基于训练集拟合）: "
                f"{list(scaler_params.keys())}")

    # 特征工程：独热编码 + 特征筛选
    from .feature_engineering import one_hot_encode
    X_train_enc, X_test_enc, feature_names, feat_report = build_feature_matrix(
        X_train, X_test, y_train, logger=logger
    )
    # 验证集按同样规则编码并对齐列，再应用相同的特征筛选
    _, X_val_enc = one_hot_encode(X_train, X_val)
    X_val_enc = X_val_enc.reindex(columns=feature_names, fill_value=0)

    return {
        "raw": raw,
        "df_clean": df_clean,
        "prep_report": prep_report,
        "overview": overview_dataset(raw, logger=logger),
        "X_train": X_train_enc, "X_val": X_val_enc, "X_test": X_test_enc,
        "y_train": y_train, "y_val": y_val, "y_test": y_test,
        "feature_names": feature_names,
        "scaler_params": scaler_params,
        "feat_report": feat_report,
    }


# =====================================================================
# Step 1：数据加载与初步查看
# =====================================================================
def step_load(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 1 / 9  数据加载与初步查看（手册 2.1）")
    logger.info("=" * 60)

    from .data_loader import load_dataset, overview_dataset

    df = load_dataset(logger=logger)
    overview = overview_dataset(df, logger=logger)
    ctx["raw"] = df
    ctx["overview"] = overview

    out = save_json(overview, cfg.RESULT_DIR / "data_overview.json")
    logger.info(f"数据概览已保存: {out}")
    return ctx


# =====================================================================
# Step 2：数据预处理
# =====================================================================
def step_preprocess(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 2 / 9  数据预处理（手册 2.2：缺失值 -> 异常值 -> 标准化）")
    logger.info("=" * 60)

    from .preprocessing import preprocess_pipeline

    raw = ctx.get("raw")
    if raw is None:
        from .data_loader import load_dataset
        raw = load_dataset(logger=logger)
        ctx["raw"] = raw

    # 清洗 + 异常值处理；标准化参数在划分后基于训练集拟合（Step 4 中执行）
    df_clean, prep_report = preprocess_pipeline(raw, logger=logger, scale=False)
    ctx["df_clean"] = df_clean
    ctx["prep_report"] = prep_report

    out = save_json(prep_report, cfg.RESULT_DIR / "preprocess_report.json")
    logger.info(f"预处理报告已保存: {out}")
    return ctx


# =====================================================================
# Step 3：EDA 可视化
# =====================================================================
def step_eda(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 3 / 9  探索性数据分析 EDA（手册 2.3.1）")
    logger.info("=" * 60)

    from .eda import run_eda

    if "df_clean" not in ctx:
        from .data_loader import load_dataset
        from .preprocessing import preprocess_pipeline
        raw = ctx.get("raw") or load_dataset(logger=logger)
        ctx["raw"] = raw
        ctx["df_clean"], _ = preprocess_pipeline(raw, logger=logger, scale=False)

    figures = run_eda(ctx["df_clean"], logger=logger)
    ctx["eda_figures"] = {k: str(v) for k, v in figures.items()}
    return ctx


# =====================================================================
# Step 4：特征工程
# =====================================================================
def step_features(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 4 / 9  特征工程（手册 2.3.2：特征筛选 + 独热编码）")
    logger.info("=" * 60)

    data = _prepare_modeling_data(logger)
    ctx.update(data)

    logger.info(f"最终特征矩阵: 训练 {ctx['X_train'].shape} | "
                f"验证 {ctx['X_val'].shape} | 测试 {ctx['X_test'].shape}")
    out = save_json(ctx["feat_report"], cfg.RESULT_DIR / "feature_report.json")
    logger.info(f"特征工程报告已保存: {out}")
    return ctx


# =====================================================================
# Step 5：基准模型训练（含交叉验证）
# =====================================================================
def step_train(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 5 / 9  基准模型构建与训练（手册 2.4）")
    logger.info("=" * 60)

    from .models import build_models, describe_models
    from .train import cross_validate_model, train_single_model

    if "X_train" not in ctx:
        data = _prepare_modeling_data(logger)
        ctx.update(data)

    models = build_models(logger=logger)
    describe_models(models, logger=logger)

    train_records, cv_records = [], []
    ctx["models"] = {}
    for name, model in models.items():
        record = train_single_model(
            model, ctx["X_train"], ctx["y_train"],
            ctx["X_val"], ctx["y_val"], name, logger=logger,
        )
        train_records.append(record)
        ctx["models"][name] = model  # 已训练好的模型

        cv_record = cross_validate_model(
            model, ctx["X_train"], ctx["y_train"], name, logger=logger
        )
        cv_records.append(cv_record)

        # 保存模型文件
        save_model(model, cfg.MODEL_DIR / f"{name.lower()}.pkl")

    ctx["train_records"] = train_records
    ctx["cv_records"] = cv_records

    save_json(train_records, cfg.RESULT_DIR / "baseline_train_val_metrics.json")
    save_json(cv_records, cfg.RESULT_DIR / "cross_validation_results.json")
    logger.info("基准模型训练完成，指标已保存至 results/")
    return ctx


# =====================================================================
# Step 6：网格搜索超参数调优
# =====================================================================
def step_tune(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 6 / 9  超参数调优 —— 网格搜索（手册 2.6.1）")
    logger.info("=" * 60)

    from .models import build_models, get_param_grid
    from .train import grid_search_tune

    if "X_train" not in ctx:
        data = _prepare_modeling_data(logger)
        ctx.update(data)

    base_models = build_models(logger=logger)
    tuned_models, grid_cv_results = {}, {}
    tune_records = []
    for name, model in base_models.items():
        grid = get_param_grid(name)
        if not grid:
            logger.info(f"[网格搜索] {name}: 未配置参数空间，跳过调优")
            continue
        best, record = grid_search_tune(
            model, grid, ctx["X_train"], ctx["y_train"], name, logger=logger
        )
        tuned_models[name] = best
        tune_records.append(record)

        # 保存调优后模型
        save_model(best, cfg.MODEL_DIR / f"{name.lower()}_tuned.pkl")

        # 保留完整 cv_results_ 供热力图可视化（refit=False 的轻量复跑）
        from sklearn.model_selection import GridSearchCV
        gs = GridSearchCV(
            estimator=base_models[name], param_grid=grid, cv=cfg.CV_FOLDS,
            scoring=cfg.SCORING, n_jobs=-1, refit=False,
        )
        gs.fit(ctx["X_train"], ctx["y_train"])
        grid_cv_results[name] = {
            "cv_results": {k: _jsonable(v) for k, v in gs.cv_results_.items()},
            "param_names": list(grid.keys()),
        }

    ctx["tuned_models"] = tuned_models
    ctx["tune_records"] = tune_records
    ctx["grid_cv_results"] = grid_cv_results

    save_json(tune_records, cfg.RESULT_DIR / "gridsearch_records.json")
    save_json(grid_cv_results, cfg.RESULT_DIR / "gridsearch_cv_results.json")
    logger.info("网格搜索调优完成，结果已保存至 results/")
    return ctx


# =====================================================================
# Step 7：最终评估与模型对比
# =====================================================================
def step_evaluate(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 7 / 9  最终评估与模型对比（手册 2.5 / 2.6.2）")
    logger.info("=" * 60)

    from .evaluate import build_comparison_table, evaluate_on_test
    from .visualize import (
        plot_confusion_matrix,
        plot_model_comparison,
        plot_pr_curves,
        plot_roc_curves,
    )

    if "X_test" not in ctx:
        data = _prepare_modeling_data(logger)
        ctx.update(data)
    if "models" not in ctx:
        ctx = step_train(ctx)
    if "tuned_models" not in ctx:
        ctx = step_tune(ctx)

    test_records = []
    # 基准模型测试集评估
    for name, model in ctx["models"].items():
        rec = evaluate_on_test(model, ctx["X_test"], ctx["y_test"], name, logger=logger)
        rec["stage"] = "基准模型"
        rec["model_obj"] = model
        test_records.append(rec)
    # 调优后模型测试集评估
    for name, model in ctx["tuned_models"].items():
        rec = evaluate_on_test(model, ctx["X_test"], ctx["y_test"],
                               f"{name}(调优)", logger=logger)
        rec["stage"] = "网格搜索调优"
        rec["model_obj"] = model
        test_records.append(rec)

    ctx["test_records"] = test_records

    # 1) 指标对比表
    table = build_comparison_table(test_records, logger=logger)
    table.to_csv(cfg.RESULT_DIR / "model_comparison.csv",
                 index=False, encoding="utf-8-sig")
    logger.info(f"指标对比表已保存: {cfg.RESULT_DIR / 'model_comparison.csv'}")

    # 2) 验证集 vs 测试集 指标对比图
    plot_model_comparison(test_records, cfg.FIGURE_DIR / "06_model_comparison.png")
    logger.info("[图表] 06_model_comparison.png 已保存")

    # 3) ROC / PR 曲线
    roc_data = {r["model"]: {"y_true": ctx["y_test"], "y_proba": r["y_proba"]}
                for r in test_records}
    plot_roc_curves(roc_data, cfg.FIGURE_DIR / "07_roc_curves.png")
    plot_pr_curves(roc_data, cfg.FIGURE_DIR / "08_pr_curves.png")
    logger.info("[图表] 07_roc_curves.png / 08_pr_curves.png 已保存")

    # 4) 混淆矩阵（每个模型一张）
    for r in test_records:
        safe = r["model"].replace("(", "_").replace(")", "").strip("_")
        plot_confusion_matrix(
            ctx["y_test"], r["y_pred"], r["model"],
            cfg.FIGURE_DIR / f"09_confusion_{safe}.png",
        )
    logger.info("[图表] 各模型混淆矩阵已保存")

    # 5) 分类报告文本
    with open(cfg.RESULT_DIR / "classification_report.txt", "w", encoding="utf-8") as f:
        for r in test_records:
            f.write(f"{'=' * 60}\n模型: {r['model']}（{r['stage']}）\n{'=' * 60}\n")
            f.write(r["report"] + "\n\n")
    logger.info(f"分类报告已保存: {cfg.RESULT_DIR / 'classification_report.txt'}")

    # 6) 汇总 metrics.json
    metrics_all = {
        "baseline_train_val": ctx["train_records"],
        "cross_validation": ctx["cv_records"],
        "grid_search": ctx["tune_records"],
        "test": [
            {"model": r["model"], "stage": r["stage"], "metrics": r["metrics"]}
            for r in test_records
        ],
    }
    save_json(metrics_all, cfg.RESULT_DIR / "metrics.json")
    logger.info(f"全部指标已保存: {cfg.RESULT_DIR / 'metrics.json'}")
    return ctx


# =====================================================================
# Step 8：特征重要性分析
# =====================================================================
def step_importance(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 8 / 9  特征重要性分析（手册 2.7）")
    logger.info("=" * 60)

    from .visualize import (
        plot_feature_importance,
        plot_feature_importance_heatmap,
        plot_learning_curve,
        plot_permutation_importance,
    )

    if "X_test" not in ctx:
        data = _prepare_modeling_data(logger)
        ctx.update(data)
    if "models" not in ctx:
        ctx = step_train(ctx)

    feature_names = ctx["feature_names"]
    importance_records = {}

    # 1) 随机森林自带特征重要性（手册 2.7：模型自带特征重要性属性）
    rf = ctx["models"].get("RandomForest")
    if rf is not None and hasattr(rf, "feature_importances_"):
        plot_feature_importance(
            rf, feature_names, top_n=cfg.TOP_N_FEATURES,
            title=f"随机森林特征重要性 Top {cfg.TOP_N_FEATURES}",
            save_path=cfg.FIGURE_DIR / "10_feature_importance_rf.png",
        )
        imp = rf.feature_importances_
        order = np.argsort(imp)[::-1]
        importance_records["rf_importance"] = [
            {"feature": feature_names[i], "importance": round(float(imp[i]), 6)}
            for i in order
        ]
        logger.info("[特征重要性] 随机森林 feature_importances_ Top 5: "
                    + ", ".join(feature_names[i] for i in order[:5]))

    # 2) 排列重要性（测试集，模型无关）
    best = _select_best_model(ctx)
    plot_permutation_importance(
        best, ctx["X_test"], ctx["y_test"], feature_names,
        top_n=cfg.TOP_N_FEATURES,
        save_path=cfg.FIGURE_DIR / "11_permutation_importance.png",
    )
    from sklearn.inspection import permutation_importance
    perm = permutation_importance(
        best, ctx["X_test"], ctx["y_test"], n_repeats=10,
        random_state=cfg.SEED, scoring=cfg.SCORING, n_jobs=-1,
    )
    order_perm = perm.importances_mean.argsort()[::-1]
    importance_records["permutation_importance"] = [
        {"feature": feature_names[i],
         "auc_drop": round(float(perm.importances_mean[i]), 6)}
        for i in order_perm
    ]
    logger.info("[特征重要性] 排列重要性 Top 5: "
                + ", ".join(feature_names[i] for i in order_perm[:5]))

    # 3) 特征重要性热力图（手册 2.7 指定方式）
    imp_arr = (rf.feature_importances_ if rf is not None
               else perm.importances_mean)
    plot_feature_importance_heatmap(
        ctx["X_test"], ctx["y_test"], imp_arr, feature_names,
        top_n=12, save_path=cfg.FIGURE_DIR / "12_feature_importance_heatmap.png",
    )
    logger.info("[图表] 特征重要性热力图已保存")

    # 4) 网格搜索结果热力图
    for name, g in ctx.get("grid_cv_results", {}).items():
        if g and g.get("param_names"):
            from .visualize import plot_gridsearch_results
            plot_gridsearch_results(
                g["cv_results"], g["param_names"],
                save_path=cfg.FIGURE_DIR / f"13_gridsearch_{name.lower()}.png",
            )
            logger.info(f"[图表] 网格搜索结果热力图已保存: {name}")

    # 5) 学习曲线（最优模型：训练/验证指标随训练样本量的变化）
    best = _select_best_model(ctx)
    plot_learning_curve(
        best, ctx["X_train"], ctx["y_train"], cv=cfg.CV_FOLDS,
        save_path=cfg.FIGURE_DIR / "14_learning_curve.png",
    )
    logger.info("[图表] 14_learning_curve.png 已保存（最优模型学习曲线）")

    ctx["importance_records"] = importance_records
    save_json(importance_records, cfg.RESULT_DIR / "feature_importance.json")

    # 5) Top 特征清单 CSV
    if "rf_importance" in importance_records:
        pd.DataFrame(importance_records["rf_importance"]).to_csv(
            cfg.RESULT_DIR / "top_features.csv", index=False, encoding="utf-8-sig"
        )
    return ctx


def _select_best_model(ctx: Dict):
    """按测试集 ROC-AUC 选择最优模型（调优后优先）。"""
    candidates = []
    for r in ctx.get("test_records", []):
        candidates.append((r["metrics"].get("roc_auc", 0), r["model"], r["model_obj"]))
    if not candidates:
        # 尚未评估时直接返回随机森林（或任一已训练模型）
        return ctx["models"].get("RandomForest") or next(iter(ctx["models"].values()))
    candidates.sort(reverse=True)
    return candidates[0][2]


# =====================================================================
# Step 9：汇总项目报告
# =====================================================================
def step_report(ctx: Dict) -> Dict:
    logger = ctx["logger"]
    logger.info("=" * 60)
    logger.info("Step 9 / 9  汇总项目报告（手册 2.8）")
    logger.info("=" * 60)

    if "test_records" not in ctx:
        ctx = step_evaluate(ctx)

    report_path = cfg.RESULT_DIR / "analysis_report.md"
    generate_markdown_report(ctx, report_path)
    logger.info(f"项目分析报告已生成: {report_path}")
    ctx["report_path"] = report_path
    return ctx


def run_pipeline(step: str = "all") -> Dict:
    """运行指定实验步骤并返回本次运行的上下文。"""
    ensure_output_dirs()
    set_seed(cfg.SEED)

    logger = setup_logger("telco_churn")
    # 配置中文字体（保证单步骤运行时图表中文同样正常显示）
    from .eda import configure_chinese_font
    font = configure_chinese_font()
    logger.info("*" * 60)
    logger.info("基于机器学习的电信客户流失预测与分析项目 启动")
    logger.info(f"数据集: {cfg.DATA_PATH} | 输出目录: {cfg.OUTPUT_DIR} | 随机种子: {cfg.SEED}")
    if font:
        logger.info(f"图表中文字体: {font}")
    logger.info(cfg.DATASET_DESCRIPTION)
    logger.info("*" * 60)

    ctx: Dict = {"logger": logger}
    step_funcs = {
        "load": step_load,
        "preprocess": step_preprocess,
        "eda": step_eda,
        "features": step_features,
        "train": step_train,
        "tune": step_tune,
        "evaluate": step_evaluate,
        "importance": step_importance,
        "report": step_report,
    }

    steps_to_run = STEPS if step == "all" else [step]
    start_all = time.perf_counter()
    for i, name in enumerate(steps_to_run, 1):
        step_start = time.perf_counter()
        ctx = step_funcs[name](ctx)
        logger.info(f"--- 步骤 {name} 完成，耗时 {time.perf_counter() - step_start:.2f}s "
                    f"({i}/{len(steps_to_run)}) ---")

    logger.info("*" * 60)
    logger.info(f"全流程执行完毕，总耗时 {time.perf_counter() - start_all:.2f}s")

    # 控制台输出核心结果摘要（传入 logger，避免内部重复创建日志器产生多余日志文件）
    if "test_records" in ctx:
        from .evaluate import build_comparison_table
        print("\n========== 测试集最终指标 ==========")
        print(build_comparison_table(ctx["test_records"], logger=logger).to_string(index=False))
        print("====================================\n")
    return ctx
