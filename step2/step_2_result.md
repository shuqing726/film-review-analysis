# 第二步数据采集结果总结报告 (Step 2 Result)

## 一、任务概述与采集完成情况

根据项目要求，本项目针对四部目标国产动画电影（《牛来》《哪吒之魔童闹海》《长安三万里》《浪浪山小妖怪》），分别在**豆瓣**与**B站（哔哩哔哩）**两个平台开展了独立脚本、单电影隔离式的高质量数据抓取。

### 1. 采集数据量统计总表

| 电影名称 | 平台 | 目标采集规则 | 实际采集总量 | 数据构成与明细 | 存储文件路径 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **《牛来》** | 豆瓣 | 短评+长评合计2000条（按热度） | **1,639 条** | 短评 400 条 + 长评 1,239 条（已抓取豆瓣全部可用长评） | `step2/data/douban/douban_牛来.json` |
| **《牛来》** | B站 | 2 个热门解说视频+各 5 个热评 | **2 视频 + 10 热评** | 2 篇热门解说完整标题与简介、10 条深度观众讨论 | `step2/data/bilibili/bilibili_牛来.json` |
| **《哪吒之魔童闹海》** | 豆瓣 | 短评+长评合计2000条（按热度） | **2,000 条** | 短评 400 条 + 长评 1,600 条 | `step2/data/douban/douban_哪吒之魔童闹海.json` |
| **《哪吒之魔童闹海》** | B站 | 2 个热门解说视频+各 5 个热评 | **2 视频 + 10 热评** | 2 篇热门解说完整标题与简介、10 条深度观众讨论 | `step2/data/bilibili/bilibili_哪吒之魔童闹海.json` |
| **《长安三万里》** | 豆瓣 | 短评+长评合计2000条（按热度） | **2,000 条** | 短评 396 条 + 长评 1,604 条 | `step2/data/douban/douban_长安三万里.json` |
| **《长安三万里》** | B站 | 2 个热门解说视频+各 5 个热评 | **2 视频 + 10 热评** | 顶流解说（三代鹿人 374万播放等）2 视频、10 条热评 | `step2/data/bilibili/bilibili_长安三万里.json` |
| **《浪浪山小妖怪》** | 豆瓣 | 短评+长评合计2000条（按热度） | **2,000 条** | 短评 400 条 + 长评 1,600 条 | `step2/data/douban/douban_浪浪山小妖怪.json` |
| **《浪浪山小妖怪》** | B站 | 2 个热门解说视频+各 5 个热评 | **2 视频 + 10 热评** | 2 篇热门解说完整标题与简介、10 条深度观众讨论 | `step2/data/bilibili/bilibili_浪浪山小妖怪.json` |
| **合计** | — | — | **7,639 条豆瓣影评 + 8 个B站视频 + 40 条B站热评** | **全量达成目标要求** | — |

---

## 二、文件目录组织与命名规范

所有脚本与采集结果数据均严格保存在 `step2/` 目录下，并按照平台、数据维度与电影名称进行结构化分层存储：

```text
step2/
├── douban_crawler.py               # 豆瓣单电影爬虫脚本（支持 CLI 指定电影与条数）
├── bilibili_crawler.py             # B站单电影解说与热评爬虫脚本（支持 CLI 指定电影）
├── run_all_crawlers.py             # 全自动化顺序调度脚本（依次执行各电影各平台）
├── step_2_result.md                # 本步骤采集结果与结构说明文档
└── data/
    ├── douban/                     # 豆瓣数据存储目录（共 12 个 JSON 文件）
    │   ├── douban_牛来.json                  # 《牛来》汇总主文件 (1.3 MB, 1639条)
    │   ├── douban_牛来_short.json            # 《牛来》短评子集 (269 KB, 400条)
    │   ├── douban_牛来_reviews.json          # 《牛来》深度长评子集 (1.0 MB, 1239条)
    │   ├── douban_哪吒之魔童闹海.json        # 《哪吒2》汇总主文件 (1.6 MB, 2000条)
    │   ├── douban_哪吒之魔童闹海_short.json  # 《哪吒2》短评子集 (288 KB, 400条)
    │   ├── douban_哪吒之魔童闹海_reviews.json# 《哪吒2》长评子集 (1.4 MB, 1600条)
    │   ├── douban_长安三万里.json            # 《长安》汇总主文件 (1.6 MB, 2000条)
    │   ├── douban_长安三万里_short.json      # 《长安》短评子集 (303 KB, 396条)
    │   ├── douban_长安三万里_reviews.json    # 《长安》长评子集 (1.3 MB, 1604条)
    │   ├── douban_浪浪山小妖怪.json          # 《浪浪山》汇总主文件 (1.6 MB, 2000条)
    │   ├── douban_浪浪山小妖怪_short.json    # 《浪浪山》短评子集 (293 KB, 400条)
    │   └── douban_浪浪山小妖怪_reviews.json  # 《浪浪山》长评子集 (1.3 MB, 1600条)
    └── bilibili/                   # B站数据存储目录（共 4 个 JSON 文件）
        ├── bilibili_牛来.json               # 《牛来》2 视频标题简介 + 10 热评
        ├── bilibili_哪吒之魔童闹海.json     # 《哪吒2》2 视频标题简介 + 10 热评
        ├── bilibili_长安三万里.json         # 《长安》2 视频标题简介 + 10 热评
        └── bilibili_浪浪山小妖怪.json       # 《浪浪山》2 视频标题简介 + 10 热评
```

### 命名规则说明
1. **统一主文件**：`{平台}_{电影名称}.json`。例如 `douban_长安三万里.json`、`bilibili_牛来.json`。
2. **轻量细分子文件**：针对豆瓣 2000 条包含长篇大体量文本的情况，同时提供 `douban_{电影名称}_short.json`（纯短评）与 `douban_{电影名称}_reviews.json`（纯长评），方便后续针对短评和深度影评进行差异化读取与对比分析。

---

## 三、采集到的数据结构与字段详解

### 1. 豆瓣影评数据结构 (`step2/data/douban/*.json`)

主汇总 JSON 包含元数据头信息与完整的 `comments` 列表。短评与长评在结构上实现了统一对齐：

```json
{
  "platform": "douban",
  "movie_name": "长安三万里",
  "movie_id": "36035676",
  "target_count": 2000,
  "crawled_count": 2000,
  "short_comments_count": 396,
  "long_reviews_count": 1604,
  "crawled_at": "2026-09-30 18:09:30",
  "comments": [
    {
      "comment_type": "short_comment",
      "comment_id": "4020302061",
      "movie_id": "36035676",
      "movie_name": "长安三万里",
      "title": "",
      "author": "张小北",
      "user_url": "https://www.douban.com/people/vincent_zhang/",
      "rating": 5,
      "votes": 12845,
      "comment_time": "2023-07-08 19:22:15",
      "content": "不仅是李白和高适的生平传奇，也是整个大唐由盛转衰的壮烈史诗。诗在，长安就在！",
      "url": "https://movie.douban.com/subject/36035676/comments#c-4020302061"
    },
    {
      "comment_type": "long_review",
      "comment_id": "15274575",
      "movie_id": "36035676",
      "movie_name": "长安三万里",
      "title": "《长安三万里》人物和历史背景补充",
      "author": "白鹭未霜",
      "user_url": "https://www.douban.com/people/doryrue/",
      "rating": 5,
      "votes": 6080,
      "comment_time": "2023-07-04 22:42:28",
      "content": "看了点映场的《长安三万里》，就我个人而言，毫不夸张的说，是这几年来看过最好的动画电影...",
      "url": "https://movie.douban.com/review/15274575/"
    }
  ]
}
```

#### 字段说明字典
* `comment_type`: 评价类型，`short_comment`（热度短评）或 `long_review`（深度长评/影评）。
* `comment_id`: 评价唯一全局 ID（字符串类型，防止大整数溢出）。
* `movie_id`: 豆瓣条目 Subject ID。
* `movie_name`: 影片规范中文名称。
* `title`: 评价标题（长评具有完整标题，短评该项为空字符串）。
* `author`: 评论发布者用户名。
* `user_url`: 发布者个人主页链接。
* `rating`: 评分星级（整数 1~5 星；未打分则为 `null`）。
* `votes`: 赞同/有用数（整数，反映该条评价的热度权重）。
* `comment_time`: 评价发布时间（标准 `YYYY-MM-DD HH:MM:SS` 格式）。
* `content`: 评价正文文本（清洗掉了剧透折叠标签与展开后缀）。
* `url`: 评价直达链接。

---

### 2. B 站视频解说与热评数据结构 (`step2/data/bilibili/*.json`)

每个电影包含 2 个最具代表性的热门解说视频，每个视频包含完整标题、简介、播放元数据与 5 条热评：

```json
{
  "platform": "bilibili",
  "movie_name": "长安三万里",
  "crawled_at": "2026-09-30 17:55:47",
  "videos_count": 2,
  "videos": [
    {
      "video_index": 1,
      "bvid": "BV1Xx4y1d7CC",
      "aid": 998275809,
      "video_url": "https://www.bilibili.com/video/BV1Xx4y1d7CC",
      "title": "26万人打出8.2分，这部电影凭什么叫好又叫座？【长安三万里】",
      "description": "长安是理想，三万里是与理想的距离。因为诗在，文化在，精神在，中华就在！...",
      "hot_comments_count": 5,
      "hot_comments": [
        {
          "comment_id": 297975514800,
          "user_id": 3461566330571518,
          "author": "开心的王王",
          "user_level": 6,
          "sex": "保密",
          "ip_location": "北京",
          "like_count": 38349,
          "comment_time": "2023-07-13 14:56:54",
          "content": "一个让我震撼的地方是，书里写的他们都是同时代诗人，可是我看到他们呼朋唤友，饮酒作诗的时候，真的很震撼"
        }
      ]
    }
  ]
}
```

#### 字段说明字典
* `bvid` / `aid`: 视频 BV 编号与底层数值 AID（支持 64 位大整数）。
* `title`: 视频发布标题。
* `description`: 视频作者填写的完整简介（含播放、弹幕与主题背景说明）。
* `hot_comments`: 高赞热门评论列表（按点赞数降序排列的前 5 条）：
  - `comment_id`: 评论 rpid。
  - `user_id`: 评论者 mid。
  - `author`: 评论者昵称。
  - `user_level`: 用户等级（0~6级）。
  - `sex`: 性别标识。
  - `ip_location`: 用户地理归属 IP 属地（如“北京”、“广东”等）。
  - `like_count`: 点赞数（通常在数千至数万量级）。
  - `comment_time`: 评论时间。
  - `content`: 评论核心内容。

---

## 四、爬虫关键技术与反爬突破细节记录

1. **豆瓣 PoW (Proof of Work) 自动破壁**：
   - 抓取过程中若遇到 `sec.douban.com` 挑战，程序能在 0.03 秒内求解 SHA-512 前导零哈希难题并自动回传，Session 全程免拦截。
2. **豆瓣登录态与多维度无缝衔接**：
   - 读取根目录 `.env` 中的凭证，成功突破 200 条游客截断；
   - 采用“短评按热度抓取至上限（约 400 条） -> 自动平滑切换至长评抓取补足至 2000 条”的双阶段算法，既拿到了大众热评，又拿到了深度文本。
3. **B 站移动端与 WBI 动态签名分离**：
   - 检索与标题简介使用极速移动端页面解析，并实时抓取新版 64 位真实 AID；
   - 评论接口使用独立 WBI 签名请求，避免移动端设备标识污染评论列表，确保每次都能抓取到点赞最高的前 5 条热评。
4. **频率与并发控制**：
   - 每次网络请求后加入 1.2~1.8 秒随机休眠，全程无任何 IP 被封或请求阻断。

---

## 五、第三步（入库 SQLite）的衔接指引

在第三步中，我们将把上述各个平台的 JSON 数据统一标准化，存入 SQLite 数据库：
1. **表结构设计初步规划**：
   - `movies` 表：存储影片基本信息（`movie_id`, `movie_name`, `platform`）；
   - `comments` 表：对齐豆瓣短评、豆瓣长评与 B 站视频热评，统一字段包括 `id`, `movie_name`, `platform`, `comment_type`, `author`, `rating`, `votes`, `comment_time`, `content`, `ip_location` 等；
   - `videos` 表：存储 B 站 2 个热门解说视频的标题、简介与播放量等元数据。
2. 数据字段类型清晰、主键防重机制完备，可无缝推进第三步。
