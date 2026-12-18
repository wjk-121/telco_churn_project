# -*- coding: utf-8 -*-
"""
config.py —— 全局配置参数
=====================================================================
本模块集中管理「基于机器学习的电信客户流失预测与分析」项目的全部
可配置参数，包括：

  1. 路径配置      ：数据集路径、各类输出目录
  2. 随机种子      ：保证实验结果可复现
  3. 数据划分      ：训练 / 验证 / 测试集比例
  4. 预处理参数    ：缺失值策略、异常值规则（正态分布 3σ）、标准化方式
  5. 模型超参数    ：逻辑回归 / 随机森林 / MLP 神经网络
                     （含学习率、批次大小、训练轮数等神经网络参数）
  6. 网格搜索      ：超参数调优的候选参数空间与交叉验证折数
  7. 可视化参数    ：图像尺寸、分辨率、配色

其他模块统一通过 ``from . import config as cfg`` 使用本配置，
调整实验设置时只需修改本文件，无需改动业务代码。

运行环境：Python 3.8+，依赖 pandas / numpy / scikit-learn / matplotlib
"""

from pathlib import Path

# =====================================================================
# 1. 路径配置
# =====================================================================
# 项目根目录（telco_churn 包的上一级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 数据集默认路径：优先使用项目 data 目录中的电信客户流失数据集；
# 若不存在，可按候选路径列表依次查找；也可通过环境变量
# TELCO_DATA_PATH 指定自定义路径。
_DATA_CANDIDATES = [
    PROJECT_ROOT / "data" / "WA_Fn-UseC_-Telco-Customer-Chu.xlsx",
    PROJECT_ROOT.parent / "WA_Fn-UseC_-Telco-Customer-Chu.xlsx",   # 项目同级目录
    PROJECT_ROOT / "WA_Fn-UseC_-Telco-Customer-Chu.xlsx",          # 项目内部
    PROJECT_ROOT.parent / "telco_churn.csv",                       # 备用 CSV 版本
]

import os
_env_data_path = os.environ.get("TELCO_DATA_PATH")
if _env_data_path:
    DATA_PATH = Path(_env_data_path)
else:
    DATA_PATH = next((p for p in _DATA_CANDIDATES if p.exists()), _DATA_CANDIDATES[0])

# Excel 工作表名：0 表示第一个工作表（本数据集仅一个工作表）
SHEET_NAME = 0

# 输出根目录（日志 / 图表 / 结果 / 模型统一存放于此）
OUTPUT_DIR = PROJECT_ROOT / "outputs"
LOG_DIR = OUTPUT_DIR / "logs"            # 训练日志
FIGURE_DIR = OUTPUT_DIR / "figures"      # 可视化图表
RESULT_DIR = OUTPUT_DIR / "results"      # 指标与报告
MODEL_DIR = OUTPUT_DIR / "models"        # 训练好的模型文件


def ensure_output_dirs() -> None:
    """创建所有输出目录（若不存在）。"""
    for d in (LOG_DIR, FIGURE_DIR, RESULT_DIR, MODEL_DIR):
        d.mkdir(parents=True, exist_ok=True)


# =====================================================================
# 2. 随机种子（实验可复现）
# =====================================================================
SEED = 42

# =====================================================================
# 3. 数据划分比例
# =====================================================================
TEST_SIZE = 0.20          # 测试集占比（留出法，分层抽样保持流失比例）
VAL_SIZE = 0.15           # 验证集占「训练集」的比例（用于观察训练/验证指标）
STRATIFY = True           # 是否按目标变量分层划分

# =====================================================================
# 4. 数据预处理参数
# =====================================================================
TARGET_COL = "Churn"                  # 目标变量（是否流失：Yes / No）
POS_LABEL = "Yes"                     # 正类标签（流失）
NEG_LABEL = "No"                      # 负类标签（未流失）
DROP_COLS = ["customerID"]            # 建模时剔除的列（客户 ID，无预测意义）

# 数值型特征（参与缺失值填充、异常值处理与标准化）
NUMERIC_FEATURES = ["tenure", "MonthlyCharges", "TotalCharges"]

# 4.1 缺失值处理：数值型变量采用「均值填充」
MISSING_STRATEGY = "mean"

# 4.2 异常值处理：基于正态分布原则（3σ 法则），
#     将超出 [mean - 3σ, mean + 3σ] 范围的取值替换为均值
OUTLIER_SIGMA = 3.0
OUTLIER_ACTION = "replace_mean"       # replace_mean：替换为均值

# 4.3 数据标准化：最大值-最小值标准化（Min-Max），压缩至 [0, 1]
SCALER_TYPE = "minmax"

# =====================================================================
# 5. 模型超参数
# =====================================================================
# 5.1 逻辑回归（基准模型一）
LR_PARAMS = dict(
    C=1.0,                 # 正则化强度的倒数（越小正则越强）
    penalty="l2",          # L2 正则化
    solver="lbfgs",        # 优化器
    max_iter=1000,         # 最大迭代次数
    class_weight="balanced",  # 类别不平衡处理：自动平衡损失权重
    random_state=SEED,
)

# 5.2 随机森林（基准模型二）
RF_PARAMS = dict(
    n_estimators=200,      # 决策树数量
    max_depth=10,          # 单棵树最大深度
    min_samples_split=5,   # 内部节点再划分所需最小样本数
    min_samples_leaf=2,    # 叶子节点最小样本数
    max_features="sqrt",   # 每棵树考虑的特征比例
    class_weight="balanced",
    random_state=SEED,
    n_jobs=-1,             # 使用全部 CPU 核心并行训练
)

# 5.3 MLP 神经网络（进阶对比模型，用于演示神经网络三要素：
#     学习率 learning_rate_init、批次大小 batch_size、训练轮数 max_iter）
USE_MLP = True
MLP_PARAMS = dict(
    hidden_layer_sizes=(64, 32),   # 两层隐藏层
    activation="relu",
    solver="adam",                 # 自适应矩估计优化器
    learning_rate_init=0.001,      # 【学习率】初始学习率
    batch_size=64,                 # 【批次大小】小批量梯度下降的批大小
    max_iter=100,                  # 【训练轮数】最大迭代轮数（epochs）
    alpha=1e-4,                    # L2 正则化系数
    early_stopping=True,           # 早停：验证集不再提升时自动停止
    validation_fraction=0.1,       # 早停所用验证集占训练集比例
    n_iter_no_change=10,           # 早停耐心轮数
    random_state=SEED,
)

# 基准模型列表（参与训练 / 验证 / 测试全流程对比）
BASELINE_MODELS = ["LogisticRegression", "RandomForest"]
if USE_MLP:
    BASELINE_MODELS.append("MLP")

# =====================================================================
# 6. 网格搜索参数（超参数调优，对基准模型生效）
# =====================================================================
CV_FOLDS = 5              # 交叉验证折数
SCORING = "roc_auc"       # 模型选择指标（ROC-AUC，适合不平衡二分类）

GRID_PARAMS = {
    "LogisticRegression": {
        "C": [0.01, 0.1, 1.0, 10.0],        # 正则化强度
        "max_iter": [500, 1000],
    },
    "RandomForest": {
        "n_estimators": [100, 200, 300],    # 决策树数量
        "max_depth": [6, 10, 15],           # 树深度
        "min_samples_split": [2, 5],        # 节点再划分最小样本数
    },
    # MLP 为神经网络模型，参数空间大、训练成本高，默认不参与网格搜索，
    # 仅通过 config.MLP_PARAMS 指定学习率 / 批次大小 / 训练轮数。
    "MLP": None,
}

# =====================================================================
# 7. 特征工程参数
# =====================================================================
# 相关性筛选阈值：|corr(feature, target)| < 阈值的特征将被剔除（0 表示不筛选）
FEATURE_CORR_THRESHOLD = 0.0
# 剔除（准）常量特征的方差阈值（0 表示完全常量才剔除）
VARIANCE_THRESHOLD = 0.0
# 特征重要性分析展示的 Top N 个特征
TOP_N_FEATURES = 20

# =====================================================================
# 8. 可视化参数
# =====================================================================
FIG_SIZE = (10, 6)        # 默认图像尺寸（英寸）
FIG_DPI = 150             # 保存分辨率
FONT_CANDIDATES = [       # 中文字体候选列表（按优先级自动选择可用字体）
    "Microsoft YaHei",
    "SimHei",
    "SimSun",
    "Arial Unicode MS",
    "DejaVu Sans",
]
# 主题配色（学术风格）
COLOR_MAIN = "#2E75B6"    # 主色（未流失 / 模型 A）
COLOR_ACCENT = "#C00000"  # 强调色（流失 / 模型 B）
COLOR_PALETTE = ["#2E75B6", "#C00000", "#548235", "#BF8F00", "#7030A0", "#2F5597"]

# =====================================================================
# 9. 运行元信息
# =====================================================================
DATASET_DESCRIPTION = """
数据集：Telco Customer Churn（电信客户流失数据集）
来源  ：WA_Fn-UseC_-Telco-Customer-Chu.xlsx（Kaggle 经典电信流失数据集）
规模  ：7043 条客户记录 × 21 个字段
任务  ：二分类（监督学习）—— 预测客户是否流失（Churn: Yes / No）
""".strip()
