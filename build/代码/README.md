# 《国产动画电影影评分析》代码工程说明文档

本目录汇集了本项目从多源网络影评爬取、结构化数据库构建、高维密集向量表征与情感计算，到机器学习聚类、统计假设检验与学术级可视化的完整 Python 与 Jupyter Notebook 代码工程。

---

## 一、代码组织结构

```
build/代码/
├── 国产动画电影影评分析全流程.ipynb      # 完整交互式数据分析与建模全流程 Jupyter Notebook
├── README.md                          # 本代码说明文档
├── figures/                           # 产出的全部 300 DPI 高清科研图表（PNG 格式）
│   ├── q1_topic_sentiment_breakdown.png
│   ├── q2_movie_metrics_comparison.png
│   ├── boxoffice_correlations_multipanel.png
│   ├── sentiment_distribution.png
│   ├── positive_rate_bar.png
│   ├── global_clusters_tsne.png
│   ├── vector_2d_scatter.png
│   ├── theme_vs_sentiment_grouped_bar.png
│   ├── global_topic_heatmap.png
│   ├── rating_sentiment_votes_vs_boxoffice.png
│   └── kmeans_evaluation_metrics.png
├── 01_数据采集爬虫/                    # 多源网络影评自动化采集模块
│   ├── douban_crawler.py              # 豆瓣长短评爬虫（带反爬延时与错误重试）
│   ├── bilibili_crawler.py            # B站解说视频与热评爬虫（实现 WBI 签名混淆逆向）
│   └── run_all_crawlers.py            # 4部电影全量数据自动化抓取批处理入口
├── 02_数据库入库与校验/                # SQLite 数据管道与一致性校验
│   ├── db_helper.py                   # 数据库连接抽象、两表一视图架构 DDL 与去重存储
│   ├── build_databases.py             # 批量将 JSON 转换为各电影独立 SQLite 数据库
│   └── verify_databases.py            # 数据库记录数、字段类型与外键完整性核验
├── 03_NLP特征工程与聚类/              # 密集语义向量、细粒度情感计算与 KMeans 聚类
│   ├── compute_features.py            # Jina v5 Nano GGUF 向量抽取与 SnowNLP 情感极性打分（支持断点续算）
│   ├── run_kmeans.py                  # 各电影独立 20 簇语义聚类
│   ├── run_global_kmeans.py           # 跨电影全局 8 大核心议题聚类与跨片映射
│   ├── select_representative.py       # 最大边际相关 (MMR) 抽取典型代表性评论
│   ├── evaluate_kmeans.py             # 聚类数学评估（轮廓系数 Silhouette、CH 指数计算）
│   └── visualize.py                   # 降维与特征可视化渲染脚本
└── 04_统计检验与量化分析/              # 针对大作业核心问题的严谨假设检验与计量建模
    ├── q1_sentiment_topics.py         # 问题一：正负评价主题卡方独立性检验与 Cramér's V 效应量
    ├── q2_movie_differences.py        # 问题二：评分均值/方差/香农信息熵/情感单因素方差分析
    ├── q3_boxoffice_correlations.py   # 问题三：评分/情感/热度与宏观票房的双对数回归与相关性分析
    ├── q4_recommendations.py          # 问题四：基于文本与统计证据链提炼动画创作与宣发建议
    ├── visualize_step5.py             # 生成符合学术规范的对比图表
    └── run_step5.py                   # 问题分析批处理入口
```

---

## 二、环境依赖与一键配置

推荐使用现代化 Python 包管理器 `uv`（也可以使用传统 `pip`）：

### 方式 A：使用 `uv` 极速复现（推荐）
```bash
# 1. 确保已安装 uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. 进入工程目录并同步依赖
uv sync

# 3. 运行交互式 Notebook 或脚本
uv run jupyter notebook 国产动画电影影评分析全流程.ipynb
```

### 方式 B：使用标准 `pip`
```bash
python -m venv .venv
source .venv/bin/activate
pip install numpy pandas scipy scikit-learn snownlp matplotlib seaborn requests beautifulsoup4
```

---

## 三、一键运行与复现指南

本工程设计遵循高内聚、低耦合、可断点恢复的原则，数据均已经预先清洗并持久化在 `../数据/数据库_SQLite/` 中。

1. **交互式全景复现**：
   直接使用 VS Code、Jupyter Lab 打开 `国产动画电影影评分析全流程.ipynb`，点击“全部运行 (Run All)”，即可在 1 分钟内完成所有统计检验、图表重绘与模型拟合输出。

2. **命令行模块化运行**：
   - **运行统计分析与假设检验 (Step 5)**：
     ```bash
     uv run python 04_统计检验与量化分析/run_step5.py
     ```
   - **重新生成学术科研图表**：
     ```bash
     uv run python 04_统计检验与量化分析/visualize_step5.py
     ```
   - **核验数据库完整性**：
     ```bash
     uv run python 02_数据库入库与校验/verify_databases.py
     ```
