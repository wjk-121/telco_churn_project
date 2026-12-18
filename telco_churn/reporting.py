"""根据实验结果生成 Markdown 分析报告。"""

from datetime import datetime
from pathlib import Path
from typing import Dict

from . import config as cfg


# 业务建议映射（按常见关键特征给出针对性留存策略）
_BUSINESS_ADVICE = {
    "Contract_Month-to-month": "月付合约客户流失风险最高：推出「合约升级优惠」（如转一年/两年合约享月费折扣、赠送流量/会员），并提供到期前主动续约提醒。",
    "tenure": "在网时长越短流失风险越高：加强新客户入网后 3/6/12 个月的关怀触点（回访、使用指导、新手礼包），提升早期留存。",
    "InternetService_Fiber optic": "光纤客户流失显著：排查光纤服务质量与投诉，针对性推出提速/维稳套餐，关注价格敏感度。",
    "PaymentMethod_Electronic check": "电子支票支付客户流失偏高：引导转为信用卡自动扣款（可享小额月费优惠），降低被动流失。",
    "MonthlyCharges": "月费越高流失风险越高：优化套餐结构，为高月费客户提供个性化折扣或权益叠加，提升感知价值。",
    "TotalCharges": "累计消费低的客户（新客）风险高：实施新客保护计划，前 6 个月重点运营。",
    "OnlineSecurity": "未开通网络安全增值服务的客户更易流失：以「免费试用 + 首月优惠」方式交叉销售安全类增值服务。",
    "TechSupport": "缺少技术支持服务的客户流失率高：推广技术支持订阅，作为留存抓手。",
    "PaperlessBilling": "电子账单客户流失偏高：审视账单触达策略，避免纯线上触达导致的感知弱化。",
    "SeniorCitizen": "老年客户群体需要专属关怀：提供大字账单、人工专线、简洁套餐。",
    "MultipleLines": "多线业务使用情况影响留存：评估多线套餐定价与捆绑优惠。",
    "StreamingTV": "未使用流媒体服务的客户留存低：捆绑视频会员提升粘性。",
    "StreamingMovies": "未使用电影类服务的客户留存低：捆绑视频会员提升粘性。",
}


def generate_markdown_report(ctx: Dict, path: Path) -> None:
    """根据运行结果生成 Markdown 分析报告（手册 2.8）。"""
    lines = []
    add = lines.append

    add("# 基于机器学习的电信客户流失预测与分析 —— 项目报告")
    add("")
    add(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
    add(f"随机种子：{cfg.SEED}（实验可复现）  ")
    add(f"数据集：{cfg.DATA_PATH.name}")
    add("")

    # 1. 项目背景与目标
    add("## 1. 项目背景与目标")
    add("")
    add("- **背景**：电信行业获客成本高，客户流失直接造成收入损失。提前识别高流失风险客户，"
        "可将有限资源投入到最可能流失的客户群体。")
    add("- **目标**：构建客户流失预测模型，量化各特征对流失的影响，为制定留存策略提供数据支撑。")
    add("")

    # 2. 数据概况
    ov = ctx.get("overview", {})
    shape = ov.get("shape", {})
    add("## 2. 数据概况与预处理")
    add("")
    add(f"- 数据规模：{shape.get('rows', 'N/A')} 条记录 × {shape.get('cols', 'N/A')} 个字段")
    add("- 任务类型：二分类（监督学习），目标变量 `Churn`（Yes=流失 / No=未流失）")
    tgt = ov.get("target_distribution", {})
    if tgt:
        ratio = tgt.get("ratio", {})
        add(f"- 类别分布：未流失 {ratio.get('No', 0):.2%} / 流失 {ratio.get('Yes', 0):.2%}"
            f"（存在类别不平衡，模型训练采用 class_weight='balanced'）")
    add("- **预处理流程**（严格按实验手册）：")
    add("  1. 缺失值处理：`TotalCharges` 含空白字符串（均为 tenure=0 新客户），"
        "强制转数值后按均值填充；")
    add("  2. 异常值处理：基于正态分布 3σ 原则，超出 [mean-3σ, mean+3σ] 的取值替换为均值；")
    add("  3. 数据标准化：最大值-最小值标准化（Min-Max）压缩至 [0,1]，"
        "标准化参数仅在训练集上拟合，防止数据泄露。")
    add("")

    # 3. 模型构建与训练
    add("## 3. 模型构建与训练")
    add("")
    add("| 模型 | 类型 | 关键配置 |")
    add("| --- | --- | --- |")
    add("| LogisticRegression | 线性基准 | C=1.0, L2 正则, class_weight=balanced |")
    add("| RandomForest | 集成树基准 | n_estimators=200, max_depth=10 |")
    if cfg.USE_MLP:
        add(f"| MLP | 神经网络 | 学习率 {cfg.MLP_PARAMS['learning_rate_init']}, "
            f"批次大小 {cfg.MLP_PARAMS['batch_size']}, 训练轮数 {cfg.MLP_PARAMS['max_iter']} |")
    add("")
    add("### 3.1 训练集 / 验证集指标（基准模型）")
    add("")
    add("| 模型 | 训练集 ROC-AUC | 验证集 ROC-AUC | 训练耗时(s) |")
    add("| --- | --- | --- | --- |")
    for r in ctx.get("train_records", []):
        add(f"| {r['model']} | {r['train_metrics']['roc_auc']:.4f} | "
            f"{r['val_metrics']['roc_auc']:.4f} | {r['train_time_sec']:.2f} |")
    add("")
    add("### 3.2 交叉验证结果（训练集 5 折）")
    add("")
    add("| 模型 | 训练分 mean±std | 验证分 mean±std |")
    add("| --- | --- | --- |")
    for r in ctx.get("cv_records", []):
        add(f"| {r['model']} | {r['cv_train_mean']:.4f}±{r['cv_train_std']:.4f} | "
            f"{r['cv_val_mean']:.4f}±{r['cv_val_std']:.4f} |")
    add("")

    # 4. 测试集最终评估
    add("## 4. 测试集最终评估（调优前后对比）")
    add("")
    add("| 模型 | 阶段 | Accuracy | Precision | Recall | F1 | ROC-AUC |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for r in ctx.get("test_records", []):
        m = r["metrics"]
        add(f"| {r['model']} | {r['stage']} | {m['accuracy']:.4f} | {m['precision']:.4f} | "
            f"{m['recall']:.4f} | {m['f1']:.4f} | {m.get('roc_auc', float('nan')):.4f} |")
    add("")

    # 5. 超参数调优
    add("## 5. 超参数调优（网格搜索）")
    add("")
    for r in ctx.get("tune_records", []):
        add(f"- **{r['model']}**：最优参数 `{r['best_params']}`，"
            f"交叉验证 {cfg.SCORING} = {r['best_cv_score']:.4f}")
    add("")

    # 6. 特征重要性
    add("## 6. 特征重要性分析")
    add("")
    imp = ctx.get("importance_records", {})
    if "rf_importance" in imp:
        add("**随机森林 Top 10 关键特征**：")
        add("")
        add("| 排名 | 特征 | 重要性 |")
        add("| --- | --- | --- |")
        for i, item in enumerate(imp["rf_importance"][:10], 1):
            add(f"| {i} | {item['feature']} | {item['importance']:.4f} |")
        add("")
    if "permutation_importance" in imp:
        add("**排列重要性 Top 5（测试集 ROC-AUC 下降幅度）**：")
        add("")
        for i, item in enumerate(imp["permutation_importance"][:5], 1):
            add(f"{i}. `{item['feature']}`（AUC 下降 {item['auc_drop']:.4f}）")
        add("")

    # 7. 业务建议
    add("## 7. 业务建议（基于关键特征）")
    add("")
    top_feats = [item["feature"] for item in imp.get("rf_importance", [])[:8]]
    advised = set()
    for f in top_feats:
        if f in _BUSINESS_ADVICE and f not in advised:
            advised.add(f)
            add(f"- **{f}**：{_BUSINESS_ADVICE[f]}")
    add("- 通用策略：建立「流失风险评分」机制，对高风险客户（预测概率 > 0.6）自动触发"
        "挽留动作（优惠券、客户经理外呼、合约升级邀请），并按月监控模型效果。")
    add("")

    # 8. 结论
    add("## 8. 结论")
    add("")
    best = max(ctx.get("test_records", []),
               key=lambda r: r["metrics"].get("roc_auc", 0), default=None)
    if best:
        m = best["metrics"]
        add(f"最优模型为 **{best['model']}**（{best['stage']}），测试集 ROC-AUC = "
            f"{m.get('roc_auc', float('nan')):.4f}，召回率 = {m['recall']:.4f}，"
            f"精确率 = {m['precision']:.4f}。")
    add("")
    add("关键驱动因素集中在合约类型、在网时长、互联网服务类型、支付方式与月费水平，"
        "与电信业务直觉一致；模型可支撑「高危客户识别 -> 定向挽留」的闭环运营。")
    add("")
    add("---")
    add(f"*本报告由 telco_churn_project 自动生成；图表见 outputs/figures/，"
        f"指标明细见 outputs/results/metrics.json。*")

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
