# 基于机器学习的电信客户流失预测与分析

> 依据《基于机器学习的电信客户流失预测与分析项目实验手册》实现的完整项目代码。
> 数据集：`WA_Fn-UseC_-Telco-Customer-Chu.xlsx`（Telco Customer Churn，7043 条客户记录 × 21 个字段）。

## 当前状态与源码仓库

当前仓库包含命令行算法基础、V1.15 脚手架接入设计方案以及 B01 登录页、B02 工作台导航、B03 列表分页和 B04 图表联动界面预览。B01–B04 原型继续保留在 `frontend/`，脚手架前端已复制到 `frontend-scaffold/`，Spring Boot 后端已复制到 `backend/scaffold-system/`，Python 模型工作进程入口已建立在 `model-worker/`。B05 已完成脚手架目录与公共链路接入，B06 已完成开发环境检查、配置模板、启动停止入口、控制台日志、模型健康占位服务和一次完整联调。当前 MySQL 9.0.1、项目本地 Maven、Redis 6380、Spring Boot 5100、模型健康接口 5200、Vite 5173 以及 Vite 到后端的 API 代理均已实际通过。Java 当前检测到 21，设计目标仍为 17，后续打包前需要锁定 Java 17。真实账号、权限、业务接口和安装包继续按开发批次接入。产品目标见[最新版设计方案](docs/电信客户流失分析与留存系统设计方案.md)，脚手架迁移说明见[docs/脚手架接入说明.md](docs/脚手架接入说明.md)，原型说明见[frontend/README.md](frontend/README.md)。

### B06 开发运行入口

B06 的开发入口使用项目专用 Conda 环境 `telco_churn`，不会调用系统 Python、base 或 `PyTorch_GPU`。启动器只检查本机 MySQL 9.0.1 的 `127.0.0.1:3306`，不会启动、停止或强杀本机 MySQL。Redis 只有在 `config/dev.env` 明确配置 `REDIS_SERVER_CMD` 时才由启动器创建，已经运行的外部 Redis 只做检查，不会被停止。Spring Boot 会先构建 `scaffold-admin` 及其模块，再运行生成的 JAR，避免把 `spring-boot:run` 错误执行到父模块。

首次使用时复制配置模板并填写本机开发库密码。真实配置文件已被 Git 忽略。

```powershell
Copy-Item config/dev.env.example config/dev.env
# 在 config/dev.env 中填写 DB_PASSWORD，并按实际情况填写 MAVEN_CMD、REDIS_SERVER_CMD

启动开发环境.bat       # 检查通过后启动 Redis、模型健康占位服务、Spring Boot 和 Vite
启动后端.bat           # 只启动后端、Redis 和模型健康占位服务
开发者工具箱.bat       # 检查环境、查看本次进程状态或停止本次进程
停止开发环境.bat       # 只停止本启动器记录的项目进程
```

也可以直接使用项目 Conda 运行检查。启动器会把日志和本次进程记录写入被忽略的 `storage/development/`。B06 的模型进程目前只是本机健康占位服务，提供 `/health` 和 `/ready`，不读取客户数据、不训练模型、不连接数据库，真实任务执行会在后续批次接入。

```powershell
conda run --no-capture-output -n telco_churn python scripts/launcher.py check
conda run --no-capture-output -n telco_churn python scripts/launcher.py status
```

业务代码使用 Git 管理，远程仓库为 [wjk-121/telco_churn_project](https://github.com/wjk-121/telco_churn_project)，本地远程名称为 `origin`，主分支为 `main`。未来的打包仓独立管理，不能把打包仓的完整目录和历史塞进这个业务仓。

此仓库目前为公开仓库。源码、说明、环境配置、原有 Telco 示例数据和三份小型历史结果摘要可以提交。本机账号密码、数据库文件、上传文件、Conda 环境本体、训练模型、日志、图表、构建产物及课程排版模板留在本地，规则见 [.gitignore](.gitignore)。本地原文件不会因忽略规则被删除。

## 一、数据集说明

| 项目 | 说明 |
| --- | --- |
| 任务类型 | **二分类（监督学习）**：预测客户是否流失 |
| 目标变量 | `Churn`（Yes = 流失 / No = 未流失），流失率 26.54%（类别不平衡） |
| 记录数 | 7043 条，无重复客户 ID |
| 特征分组 | 人口属性（gender/SeniorCitizen/Partner/Dependents）、业务信息（tenure/PhoneService/MultipleLines）、增值服务（OnlineSecurity/TechSupport/StreamingTV 等 6 项）、合约与付费（Contract/PaperlessBilling/PaymentMethod）、费用（MonthlyCharges/TotalCharges） |
| 数据质量 | `TotalCharges` 含 11 个空白字符串（均为 tenure=0 的新客户），需转数值后处理 |

## 二、项目结构

```text
telco_churn_project/
├── main.py                    # 从项目根目录启动实验
├── backend/scaffold-system/    # Spring Boot 脚手架后端业务副本
├── frontend-scaffold/          # Vue 3 + TypeScript 脚手架前端业务副本
├── model-worker/               # Python 模型工作进程目录
├── prototypes/frontend-b01-b04/ # B01–B04 原型参考副本
├── telco_churn/                # 实验源码包
│   ├── __init__.py
│   ├── __main__.py             # python -m telco_churn 入口
│   ├── cli.py                  # 解析数据路径、输出目录、步骤和随机种子
│   ├── pipeline.py             # 编排九个实验步骤
│   ├── config.py               # 路径、特征配置、模型参数和搜索范围
│   ├── data_loader.py          # 数据加载与概览
│   ├── preprocessing.py        # 缺失值、异常值处理与数值缩放
│   ├── eda.py                  # 探索性数据分析
│   ├── feature_engineering.py  # 特征筛选与独热编码
│   ├── models.py               # 构建逻辑回归、随机森林与 MLP
│   ├── train.py                # 数据划分、训练、交叉验证与调优
│   ├── evaluate.py             # 计算指标与分类报告
│   ├── visualize.py            # 模型评估与特征重要性图表
│   ├── reporting.py            # 生成 Markdown 分析报告
│   └── utils.py                # 日志与文件读写等通用工具
├── data/                       # 默认数据集
├── docs/                       # 实训报告撰写格式要求
├── outputs/                    # 日志、图表、模型与实验结果
├── environment.yml             # Conda 环境
├── requirements.txt            # Python 依赖版本
├── .gitignore                  # 排除本机配置、密钥及运行产物
├── .gitattributes              # 统一文本换行与二进制文件处理
└── README.md
```

在项目根目录运行 `python main.py` 或 `python -m telco_churn`。需要查看单个模块的演示时，可运行 `python -m telco_churn.preprocessing` 等命令。

## 三、运行环境

本项目使用**独立 Conda 环境 `telco_churn`**，由 `environment.yml` 创建并锁定 Python 3.12.4。环境只安装当前算法需要的 CPU 库，不直接使用系统 Python、base 或 PyTorch_GPU，也不复制 GPU 模板的整套依赖。

| 组件 | 版本 | 用途 |
| --- | --- | --- |
| Python | 3.12.x（Anaconda，conda 环境 telco_churn） | 运行环境 |
| pandas | 2.2.2 | 数据加载与预处理 |
| numpy | 1.26.4 | 数值计算 |
| scikit-learn | 1.4.2 | 模型训练 / 网格搜索 / 评估 |
| matplotlib | 3.8.4 | 全部可视化图表（Agg 后端） |
| openpyxl | 3.1.2 | 读取 xlsx 数据集 |
| joblib | 1.4.2 | 模型序列化，在运行清单中显式锁定 |

首次准备环境时，在项目根目录执行以下命令。`environment.yml` 会读取 `requirements.txt`，无需另外维护两份库版本。

```powershell
conda env create --file environment.yml
conda activate telco_churn
python --version
python -m pip check
python main.py --help
```

如果同名环境已经存在，先检查解释器路径与依赖，不要重复创建或直接删除。IDE 选择该 Conda 环境下的 `python.exe`。也可以使用 `conda run --name telco_churn python main.py --help` 明确指定环境。

图表中文字体自动探测（优先 Microsoft YaHei / SimHei / SimSun），无需额外配置。

> 本表列出当前声明的直接运行依赖。若更换版本，需要重新核对依赖、训练结果和模型兼容性，不直接沿用历史实验结论。

## 四、运行方式

```bash
# 先按上一节准备并激活项目专用 Conda 环境。
cd telco_churn_project

python main.py                        # 运行全流程（约 35 秒）
python main.py --step train           # 仅运行指定步骤（自动准备上游数据）
python main.py --step all             # 等同默认
python main.py --data <数据集路径>    # 指定数据集
python main.py --output-dir <目录>   # 指定输出目录
python main.py --seed 2024            # 更换随机种子

python -m telco_churn --help          # 查看包入口与参数
```

## 五、预处理流程（严格按实验手册）

1. **缺失值处理**：数值型变量均值填充（`TotalCharges` 11 个空白字符串 → 均值 2283.30）；
2. **异常值处理**：基于正态分布 3σ 原则，超出 `[mean-3σ, mean+3σ]` 的取值替换为均值；
3. **数据标准化**：最大值-最小值标准化（Min-Max）压缩至 [0,1]，**参数仅在训练集上拟合**，防止数据泄露。

## 六、模型与配置

| 模型 | 关键超参数（`telco_churn/config.py` 可调） |
| --- | --- |
| LogisticRegression | `C=1.0`、L2 正则、`max_iter=1000`、`class_weight='balanced'` |
| RandomForest | `n_estimators=200`、`max_depth=10`、`min_samples_split=5`、`n_jobs=-1` |
| MLP（神经网络） | **学习率 0.001**、**批次大小 64**、**训练轮数 100**、`early_stopping=True` |

- 随机种子 `SEED=42`（random / numpy / PYTHONHASHSEED + 各模型 `random_state`），实验完全可复现；
- 数据划分：测试集 20% / 验证集 15%（占训练集）/ 分层抽样保持流失比例；
- 网格搜索：5 折交叉验证，评分指标 `roc_auc`，对逻辑回归与随机森林调优。

## 七、输出产物（outputs/）

```
outputs/
├── logs/run_YYYYMMDD_HHMMSS.log     # 训练日志（控制台同步输出）
├── figures/                         # 19 张图表（PNG，150 DPI，中文标注）
│   ├── 01~05  EDA（目标分布/直方图/相关性热力图/流失率/tenure）
│   ├── 06     模型指标对比
│   ├── 07/08  ROC 曲线 / PR 曲线
│   ├── 09     各模型混淆矩阵
│   ├── 10/11  随机森林特征重要性 / 排列重要性
│   ├── 12     Top 特征重要性热力图
│   ├── 13     网格搜索结果热力图
│   └── 14     学习曲线
├── results/
│   ├── metrics.json                 # 全部阶段指标（训练/验证/交叉验证/网格搜索/测试）
│   ├── model_comparison.csv         # 模型指标对比表
│   ├── classification_report.txt    # 各模型分类报告
│   ├── analysis_report.md           # 项目分析报告（自动生成）
│   ├── feature_importance.json / top_features.csv
│   └── *_report.json                # 数据概览/预处理/特征工程/网格搜索报告
└── models/                          # 训练好的模型（pkl，含调优前后版本）
```

## 八、重复运行的行为（重要）

使用默认输出目录重复运行全流程时，同名产物按下表处理。

| 产物 | 行为 | 说明 |
| --- | --- | --- |
| `outputs/figures/*.png`（19 张） | **直接覆盖** | 同一文件名，旧图被新图替换，不产生副本 |
| `outputs/results/*`（13 个） | **直接覆盖** | 指标 JSON/CSV、分类报告、分析报告均为原地更新 |
| `outputs/models/*.pkl`（5 个） | **直接覆盖** | 模型文件原地更新（同种子下内容一致） |
| `outputs/logs/*.log` | **新增不覆盖** | 每次运行生成一个带时间戳的新日志（`run_YYYYMMDD_HHMMSS.log`），历史日志保留 |

注意事项：
- **想保留历史结果**：运行前先备份整个 `outputs` 目录，或用 `--output-dir` 指定新的输出目录（如 `python main.py --output-dir outputs_v2`）；
- 同一种子下重复运行结果完全一致；换种子请用 `--seed <数值>`；
- 日志文件会随时间累积，可定期手动清理 `outputs/logs/` 中的旧文件。

## 九、实验结果摘要（SEED=42）

| 模型 | 阶段 | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | --- | --- | --- | --- | --- | --- |
| LogisticRegression | 基准 | 0.7410 | 0.5078 | 0.7861 | 0.6170 | 0.8411 |
| RandomForest | 基准 | 0.7644 | 0.5423 | 0.7193 | 0.6184 | 0.8389 |
| MLP | 基准 | 0.7906 | 0.6208 | 0.5428 | 0.5792 | 0.8286 |
| LogisticRegression | 调优 | 0.7388 | 0.5052 | 0.7861 | 0.6151 | **0.8419** |
| RandomForest | 调优 | 0.7410 | 0.5078 | 0.7861 | 0.6170 | 0.8416 |

- 最优模型：**LogisticRegression（调优后，C=10.0）**，测试集 ROC-AUC = 0.8419；
- 关键特征 Top5：`tenure`、`Contract_Month-to-month`、`TotalCharges`、`MonthlyCharges`、`Contract_Two year`；
- 业务结论与建议详见 `outputs/results/analysis_report.md`。

## 十、复现性说明

- 所有随机性均已固定（数据划分、模型 `random_state`、交叉验证折划分）；
- 脚本入口和包入口共用同一套参数解析与实验流程。
- 更换种子：`python main.py --seed <新种子>`。
