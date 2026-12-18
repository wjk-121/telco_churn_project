# -*- coding: utf-8 -*-
"""
models.py —— 模型构建
=====================================================================
职责（对应实验手册 2.4.1「选择基准模型」）：
  - build_models       ：构建模型字典（逻辑回归 / 随机森林 / MLP 神经网络）
  - get_param_grid     ：获取指定模型的网格搜索参数空间
  - describe_models    ：打印各模型的关键超参数

基准模型（手册指定）：逻辑回归（线性可解释基线）、随机森林（集成树模型）。
进阶对比：MLP 神经网络，用于演示神经网络核心超参数
          —— 学习率（learning_rate_init）、批次大小（batch_size）、
             训练轮数（max_iter）。

本模块可单独运行：python -m telco_churn.models
"""

from typing import Dict, Optional

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier

from . import config as cfg
from .utils import setup_logger


def build_models(use_mlp: Optional[bool] = None, logger=None) -> Dict:
    """
    构建全部待比较的模型。

    参数
    ----
    use_mlp : 是否包含 MLP 神经网络，默认取 config.USE_MLP

    返回
    ----
    {模型名: sklearn 估计器}
    """
    logger = logger or setup_logger("models")
    use_mlp = cfg.USE_MLP if use_mlp is None else use_mlp

    models = {
        # 基准模型 1：逻辑回归（可解释性强，适合作为线性基线）
        "LogisticRegression": LogisticRegression(**cfg.LR_PARAMS),
        # 基准模型 2：随机森林（非线性集成模型，抗噪、自带特征重要性）
        "RandomForest": RandomForestClassifier(**cfg.RF_PARAMS),
    }
    if use_mlp:
        # 进阶模型：MLP 神经网络（学习率 / 批次大小 / 训练轮数演示）
        models["MLP"] = MLPClassifier(**cfg.MLP_PARAMS)
        logger.info("[模型构建] 基准模型: LogisticRegression, RandomForest；进阶模型: MLP")
    else:
        logger.info("[模型构建] 基准模型: LogisticRegression, RandomForest")

    return models


def get_param_grid(model_name: str) -> Optional[Dict]:
    """
    获取指定模型的网格搜索参数空间；返回 None 表示该模型不参与调优。
    """
    return cfg.GRID_PARAMS.get(model_name)


def describe_models(models: Dict, logger=None) -> None:
    """打印各模型的关键超参数（含神经网络三要素）。"""
    logger = logger or setup_logger("models")
    logger.info("[模型参数] 各模型关键超参数如下：")
    for name, model in models.items():
        params = model.get_params()
        if name == "LogisticRegression":
            logger.info(
                f"  {name}: C={params['C']}, penalty={params['penalty']}, "
                f"solver={params['solver']}, max_iter={params['max_iter']}, "
                f"class_weight={params['class_weight']}"
            )
        elif name == "RandomForest":
            logger.info(
                f"  {name}: n_estimators={params['n_estimators']}, "
                f"max_depth={params['max_depth']}, "
                f"min_samples_split={params['min_samples_split']}, "
                f"max_features={params['max_features']}, n_jobs={params['n_jobs']}"
            )
        elif name == "MLP":
            logger.info(
                f"  {name}: hidden_layer_sizes={params['hidden_layer_sizes']}, "
                f"solver={params['solver']}, "
                f"学习率 learning_rate_init={params['learning_rate_init']}, "
                f"批次大小 batch_size={params['batch_size']}, "
                f"训练轮数 max_iter={params['max_iter']}, "
                f"early_stopping={params['early_stopping']}"
            )
        else:
            logger.info(f"  {name}: {params}")


# =====================================================================
# 模块自测入口
# =====================================================================
if __name__ == "__main__":
    logger = setup_logger("models")
    models = build_models(logger=logger)
    describe_models(models, logger=logger)
    print("\n已构建模型:", list(models.keys()))
    print("\n网格搜索参数空间：")
    for name in models:
        grid = get_param_grid(name)
        print(f"  {name}: {grid if grid else '（不参与网格搜索）'}")
