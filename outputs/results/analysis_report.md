# 基于机器学习的电信客户流失预测与分析 —— 项目报告

生成时间：2026-10-20 12:03:52  
随机种子：42（实验可复现）  
数据集：WA_Fn-UseC_-Telco-Customer-Chu.xlsx

## 1. 项目背景与目标

- **背景**：电信行业获客成本高，客户流失直接造成收入损失。提前识别高流失风险客户，可将有限资源投入到最可能流失的客户群体。
- **目标**：构建客户流失预测模型，量化各特征对流失的影响，为制定留存策略提供数据支撑。

## 2. 数据概况与预处理

- 数据规模：7043 条记录 × 21 个字段
- 任务类型：二分类（监督学习），目标变量 `Churn`（Yes=流失 / No=未流失）
- 类别分布：未流失 73.46% / 流失 26.54%（存在类别不平衡，模型训练采用 class_weight='balanced'）
- **预处理流程**（严格按实验手册）：
  1. 缺失值处理：`TotalCharges` 含空白字符串（均为 tenure=0 新客户），强制转数值后按均值填充；
  2. 异常值处理：基于正态分布 3σ 原则，超出 [mean-3σ, mean+3σ] 的取值替换为均值；
  3. 数据标准化：最大值-最小值标准化（Min-Max）压缩至 [0,1]，标准化参数仅在训练集上拟合，防止数据泄露。

## 3. 模型构建与训练

| 模型 | 类型 | 关键配置 |
| --- | --- | --- |
| LogisticRegression | 线性基准 | C=1.0, L2 正则, class_weight=balanced |
| RandomForest | 集成树基准 | n_estimators=200, max_depth=10 |
| MLP | 神经网络 | 学习率 0.001, 批次大小 64, 训练轮数 100 |

### 3.1 训练集 / 验证集指标（基准模型）

| 模型 | 训练集 ROC-AUC | 验证集 ROC-AUC | 训练耗时(s) |
| --- | --- | --- | --- |
| LogisticRegression | 0.8494 | 0.8434 | 0.02 |
| RandomForest | 0.9386 | 0.8409 | 0.23 |
| MLP | 0.8450 | 0.8385 | 0.22 |

### 3.2 交叉验证结果（训练集 5 折）

| 模型 | 训练分 mean±std | 验证分 mean±std |
| --- | --- | --- |
| LogisticRegression | 0.8496±0.0039 | 0.8448±0.0152 |
| RandomForest | 0.9449±0.0014 | 0.8438±0.0181 |
| MLP | 0.8604±0.0186 | 0.8334±0.0172 |

## 4. 测试集最终评估（调优前后对比）

| 模型 | 阶段 | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | --- | --- | --- | --- | --- | --- |
| LogisticRegression | 基准模型 | 0.7410 | 0.5078 | 0.7861 | 0.6170 | 0.8411 |
| RandomForest | 基准模型 | 0.7644 | 0.5423 | 0.7193 | 0.6184 | 0.8389 |
| MLP | 基准模型 | 0.7906 | 0.6208 | 0.5428 | 0.5792 | 0.8286 |
| LogisticRegression(调优) | 网格搜索调优 | 0.7388 | 0.5052 | 0.7861 | 0.6151 | 0.8419 |
| RandomForest(调优) | 网格搜索调优 | 0.7410 | 0.5078 | 0.7861 | 0.6170 | 0.8416 |

## 5. 超参数调优（网格搜索）

- **LogisticRegression**：最优参数 `{'C': 10.0, 'max_iter': 500}`，交叉验证 roc_auc = 0.8454
- **RandomForest**：最优参数 `{'max_depth': 6, 'min_samples_split': 5, 'n_estimators': 300}`，交叉验证 roc_auc = 0.8470

## 6. 特征重要性分析

**随机森林 Top 10 关键特征**：

| 排名 | 特征 | 重要性 |
| --- | --- | --- |
| 1 | tenure | 0.1273 |
| 2 | Contract_Month-to-month | 0.1184 |
| 3 | TotalCharges | 0.1054 |
| 4 | MonthlyCharges | 0.0764 |
| 5 | Contract_Two year | 0.0632 |
| 6 | OnlineSecurity_No | 0.0577 |
| 7 | TechSupport_No | 0.0527 |
| 8 | InternetService_Fiber optic | 0.0477 |
| 9 | PaymentMethod_Electronic check | 0.0305 |
| 10 | OnlineBackup_No | 0.0200 |

**排列重要性 Top 5（测试集 ROC-AUC 下降幅度）**：

1. `tenure`（AUC 下降 0.1514）
2. `MonthlyCharges`（AUC 下降 0.0700）
3. `InternetService_Fiber optic`（AUC 下降 0.0305）
4. `Contract_Month-to-month`（AUC 下降 0.0200）
5. `TotalCharges`（AUC 下降 0.0122）

## 7. 业务建议（基于关键特征）

- **tenure**：在网时长越短流失风险越高：加强新客户入网后 3/6/12 个月的关怀触点（回访、使用指导、新手礼包），提升早期留存。
- **Contract_Month-to-month**：月付合约客户流失风险最高：推出「合约升级优惠」（如转一年/两年合约享月费折扣、赠送流量/会员），并提供到期前主动续约提醒。
- **TotalCharges**：累计消费低的客户（新客）风险高：实施新客保护计划，前 6 个月重点运营。
- **MonthlyCharges**：月费越高流失风险越高：优化套餐结构，为高月费客户提供个性化折扣或权益叠加，提升感知价值。
- **InternetService_Fiber optic**：光纤客户流失显著：排查光纤服务质量与投诉，针对性推出提速/维稳套餐，关注价格敏感度。
- 通用策略：建立「流失风险评分」机制，对高风险客户（预测概率 > 0.6）自动触发挽留动作（优惠券、客户经理外呼、合约升级邀请），并按月监控模型效果。

## 8. 结论

最优模型为 **LogisticRegression(调优)**（网格搜索调优），测试集 ROC-AUC = 0.8419，召回率 = 0.7861，精确率 = 0.5052。

关键驱动因素集中在合约类型、在网时长、互联网服务类型、支付方式与月费水平，与电信业务直觉一致；模型可支撑「高危客户识别 -> 定向挽留」的闭环运营。

---
*本报告由 telco_churn_project 自动生成；图表见 outputs/figures/，指标明细见 outputs/results/metrics.json。*