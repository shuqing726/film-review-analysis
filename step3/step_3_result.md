# 第三步数据入库结果总结报告 (Step 3 Result)

## 一、任务概述与完成情况

根据项目要求，本项目第三步核心任务是将前期采集的豆瓣影评与B站解说/评论数据进行统一格式清洗与标准化处理，并为四部国产动画电影（《牛来》《哪吒之魔童闹海》《长安三万里》《浪浪山小妖怪》）分别构建独立的 SQLite 数据库文件。

### 核心执行原则落实情况
1. **统一数据格式**：对所有短评、长评、B站评论字段进行了类型强校验、空值标准化处理（Rating 规范为 1~5 整数或 NULL、Votes 规范为非负整数、时间统一存为标准格式或 NULL、清洗首尾空白与格式残余）。
2. **每个动画一个独立数据库**：生成 4 个独立的 `.db` 文件，分别为 `牛来.db`、`哪吒之魔童闹海.db`、`长安三万里.db` 与 `浪浪山小妖怪.db`，全部保存在 `step3/data/` 目录下。
3. **长短评论分表存储**：严格执行长评与短评物理分表设计（`short_comments` 与 `long_reviews`），同时提供统一全量视图 `v_all_douban_comments` 方便跨维度聚合分析。
4. **Git 管理策略**：所有 `.db` 数据库文件**未添加**至 `.gitignore`，已完整纳入版本控制，便于团队其他成员即克隆即分析，免去漫长爬虫与重建耗时。
5. **为第四步前瞻赋能**：在短评表与长评表中预置了 `sentiment_score`（REAL）、`embedding`（BLOB）、`cluster_id`（INTEGER）字段及对应高性能索引，并编写了通用数据管理库 `step3/db_helper.py`，原生支持第四步数据处理的**可中断与断点续算**。

---

## 二、数据库文件清单与数据量统计

各影片独立数据库存储总览如下表所示：

| 电影名称 | 数据库文件路径 | 文件大小 | 豆瓣短评数 (`short_comments`) | 豆瓣长评数 (`long_reviews`) | 豆瓣汇总数 (`v_all_douban`) | B站视频数 (`bilibili_videos`) | B站热评数 (`bilibili_comments`) | 完整性检验 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **《牛来》** | `step3/data/牛来.db` | **1.19 MB** | 400 条 | 1,239 条 | 1,639 条 | 2 部 | 10 条 | **通过 (ok)** |
| **《哪吒之魔童闹海》** | `step3/data/哪吒之魔童闹海.db` | **1.48 MB** | 400 条 | 1,600 条 | 2,000 条 | 2 部 | 10 条 | **通过 (ok)** |
| **《长安三万里》** | `step3/data/长安三万里.db` | **1.51 MB** | 396 条 | 1,604 条 | 2,000 条 | 2 部 | 10 条 | **通过 (ok)** |
| **《浪浪山小妖怪》** | `step3/data/浪浪山小妖怪.db` | **1.48 MB** | 400 条 | 1,600 条 | 2,000 条 | 2 部 | 10 条 | **通过 (ok)** |
| **全库汇总** | **共 4 个独立 SQLite 数据库** | **5.66 MB** | **1,596 条** | **6,043 条** | **7,639 条** | **8 部** | **40 条** | **100% 合规** |

---

## 三、文件目录组织规范

第三步产生的所有源码、测试与数据库文件均收敛在 `step3/` 目录下：

```text
step3/
├── build_databases.py      # 数据库构建与数据导入主脚本
├── verify_databases.py     # 数据库完整性、外键、约束与采样验证脚本
├── db_helper.py            # 面向后续步骤的高性能数据操作与断点更新工具库
├── step_3_result.md        # 本步骤结果与规范文档
└── data/                   # 独立 SQLite 数据库目录 (完全纳管，无 gitignore)
    ├── 牛来.db              # 《牛来》独立数据库 (1.2 MB)
    ├── 哪吒之魔童闹海.db    # 《哪吒2》独立数据库 (1.5 MB)
    ├── 长安三万里.db        # 《长安三万里》独立数据库 (1.5 MB)
    └── 浪浪山小妖怪.db      # 《浪浪山》独立数据库 (1.5 MB)
```

---

## 四、数据库表结构设计规范 (Schema Reference)

每个电影数据库内部均包含 **5 张基础数据表** 和 **1 个统一视图**：

### 1. 影片信息表 (`movie_info`)
记录电影基本元数据与入库统计：
```sql
CREATE TABLE movie_info (
    movie_name TEXT PRIMARY KEY,           -- 电影名称 (如 '长安三万里')
    douban_id TEXT,                        -- 豆瓣条目ID
    douban_short_count INTEGER DEFAULT 0,  -- 入库短评总数
    douban_long_count INTEGER DEFAULT 0,   -- 入库长评总数
    bilibili_video_count INTEGER DEFAULT 0,-- 入库B站视频数
    bilibili_comment_count INTEGER DEFAULT 0, -- 入库B站热评数
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 2. 豆瓣短评表 (`short_comments`)
存储短小精悍的大众观众即时热评：
```sql
CREATE TABLE short_comments (
    comment_id TEXT PRIMARY KEY,           -- 豆瓣评论全局唯一ID (字符串防溢出)
    movie_name TEXT NOT NULL,              -- 电影规范名称
    movie_id TEXT NOT NULL,                -- 豆瓣条目ID
    author TEXT,                           -- 评论用户昵称
    user_url TEXT,                         -- 用户豆瓣主页链接
    rating INTEGER,                        -- 评分星级 (1~5 星；未打分则为 NULL)
    votes INTEGER DEFAULT 0,               -- 有用/点赞支持数 (热度权重)
    comment_time TEXT,                     -- 评论时间 (标准时间或 NULL)
    content TEXT NOT NULL,                 -- 短评正文内容
    url TEXT,                              -- 评论直达网页链接
    sentiment_score REAL,                  -- [预留第4步] SnowNLP 情感得分 (0.0~1.0)
    embedding BLOB,                        -- [预留第4步] Jina v5 text-nano 向量 (二进制)
    cluster_id INTEGER,                    -- [预留第4步] KMeans 聚类簇ID (0~19)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```
*索引*：
- `idx_short_rating`: 评分单列索引
- `idx_short_votes`: 点赞数降序索引
- `idx_short_cluster`: 聚类簇索引
- `idx_short_sentiment`: 情感得分索引

### 3. 豆瓣长评表 (`long_reviews`)
存储万字深度影评与剧情剖析：
```sql
CREATE TABLE long_reviews (
    comment_id TEXT PRIMARY KEY,           -- 豆瓣长评唯一ID
    movie_name TEXT NOT NULL,              -- 电影规范名称
    movie_id TEXT NOT NULL,                -- 豆瓣条目ID
    title TEXT,                            -- 影评完整标题
    author TEXT,                           -- 影评作者
    user_url TEXT,                         -- 作者主页链接
    rating INTEGER,                        -- 评分星级 (1~5 星；未打分则为 NULL)
    votes INTEGER DEFAULT 0,               -- 赞同有用数
    comment_time TEXT,                     -- 评论发布时间
    content TEXT NOT NULL,                 -- 影评文本 (若仅有标题则以标题填充)
    url TEXT,                              -- 影评直达网页链接
    sentiment_score REAL,                  -- [预留第4步] SnowNLP 情感得分
    embedding BLOB,                        -- [预留第4步] Jina v5 text-nano 向量
    cluster_id INTEGER,                    -- [预留第4步] KMeans 聚类簇ID
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```
*索引*：
- `idx_long_rating`: 评分单列索引
- `idx_long_votes`: 点赞数降序索引
- `idx_long_cluster`: 聚类簇索引
- `idx_long_sentiment`: 情感得分索引

### 4. B站热门解说视频表 (`bilibili_videos`)
```sql
CREATE TABLE bilibili_videos (
    bvid TEXT PRIMARY KEY,                 -- 视频 BV 号
    aid INTEGER,                           -- 视频底层 AV 号 (64位整数)
    movie_name TEXT NOT NULL,              -- 电影名称
    video_url TEXT,                        -- 视频播放直达页
    title TEXT NOT NULL,                   -- 视频完整标题
    description TEXT,                      -- 视频简介说明与主题背景
    hot_comments_count INTEGER DEFAULT 0,  -- 包含的热评条数
    video_index INTEGER,                   -- 热度排位 (1 或 2)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 5. B站热门解说评论表 (`bilibili_comments`)
```sql
CREATE TABLE bilibili_comments (
    comment_id TEXT PRIMARY KEY,           -- 评论 rpid
    bvid TEXT NOT NULL,                    -- 关联的视频 BV 号
    movie_name TEXT NOT NULL,              -- 电影名称
    user_id TEXT,                          -- 评论者 UID
    author TEXT,                           -- 评论者昵称
    user_level INTEGER,                    -- 用户等级 (0~6)
    sex TEXT,                              -- 性别标识
    ip_location TEXT,                      -- 用户 IP 归属属地
    like_count INTEGER DEFAULT 0,          -- 点赞数 (热度)
    comment_time TEXT,                     -- 评论时间
    content TEXT NOT NULL,                 -- 评论正文
    sentiment_score REAL,                  -- [预留第4步] 情感得分
    embedding BLOB,                        -- [预留第4步] 向量嵌入
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(bvid) REFERENCES bilibili_videos(bvid) ON DELETE CASCADE
);
```

### 6. 统一分析视图 (`v_all_douban_comments`)
将短评与长评以 UNION ALL 形式聚合，字段完全对齐，并增加 `comment_type`（`'short_comment'` / `'long_review'`）虚拟字段，使跨维度查询、总数聚合与全量向量化像操作单表一样自然。

---

## 五、数据清洗规则与规范化处理记录

1. **空内容智能兜底机制**：
   - 检查发现长评中有 3 篇作者未录入正文，但具有核心论点标题（如《几近完美。》、《电影学不存在了》）；
   - 清洗规则：在入库时自动将 `content` 备选赋值为 `title`，确保正文非空，避免后续向量化与分词步骤中产生空文本异常。
2. **数值边界与类型强转**：
   - 星级评分：严格限制在整数 `1 ~ 5` 之间，任何异常值或未评分标记转为 `NULL`；
   - 点赞投票数：严格限制为大于等于 0 的整数，无效字符清洗归零。
3. **空时间标准化**：
   - 短评爬虫中由于部分样式缺失导致的空时间字符串统一清洗转换为 SQLite 原生 `NULL`，便于后续按 `WHERE comment_time IS NOT NULL` 进行时间序列分析。
4. **数据库引擎参数调优**：
   - 统一开启 `PRAGMA journal_mode = WAL`（预写日志），使后续并发读取与更新性能大幅提升；
   - 统一开启 `PRAGMA foreign_keys = ON`，保障 B 站视频与热评的级联外键约束一致性。

---

## 六、便捷工具模块说明 (`step3/db_helper.py`)

为了使后续第四步（数据处理、向量化、情感计算）和第五步（统计与绘图）的代码保持优雅，我们在 `step3/db_helper.py` 中封装了常用交互接口：

```python
from step3.db_helper import (
    load_short_comments,
    load_long_reviews,
    load_all_douban_comments,
    load_bilibili_data,
    batch_update_sentiment,
    batch_update_embeddings,
    batch_update_clusters
)

# 1. 直接获取 Pandas DataFrame
df_short = load_short_comments("长安三万里")      # 包含 396 条短评
df_long = load_long_reviews("长安三万里")          # 包含 1604 条长评
df_all = load_all_douban_comments("长安三万里")    # 包含 2000 条全量评论
df_v, df_c = load_bilibili_data("长安三万里")      # 包含 2 个视频与 10 条高赞热评

# 2. 第四步可中断/断点续存专用批量更新函数
# updates: [(score, cid), ...]
batch_update_sentiment("长安三万里", "short_comments", sentiment_updates)
# updates: [(vector_bytes, cid), ...]
batch_update_embeddings("长安三万里", "short_comments", embedding_updates)
# updates: [(cluster_id, cid), ...]
batch_update_clusters("长安三万里", "short_comments", cluster_updates)
```

---

## 七、第四步（数据处理与特征提取）无缝衔接指引

第三步的数据模型为第四步打下了坚实基础，第四步可直接按以下流程实施：
1. **断点可恢复查询**：
   - 查询待处理文本：`SELECT comment_id, content FROM short_comments WHERE embedding IS NULL;`
   - 若脚本中途被中断，重启后仅需处理 `embedding IS NULL` 或 `sentiment_score IS NULL` 的记录。
2. **Jina v5 text-nano (Q4_K_M) 向量生成**：
   - 计算得到 float32 向量后，通过 `numpy.ndarray.tobytes()` 转换为 bytes 直接存入 `embedding` BLOB 列。
3. **SnowNLP 情感分析**：
   - 计算每条评论情感极性得分（0~1），更新写入 `sentiment_score` REAL 列。
4. **KMeans (k=20) 聚类**：
   - 从数据库加载向量矩阵，完成每部电影 20 簇聚类后，批量回写 `cluster_id`。
5. **代表性评论与热评提取**：
   - 利用 `votes`、余弦相似度阈值（< 0.9）结合 SQL 查询过滤代表性评论。
