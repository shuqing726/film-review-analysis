"""
step4/visualize.py
生成第四步要求的全部 5 幅专业数据可视化图表：
1. 四部电影情感分布图 (sentiment_distribution.png)
2. 评论向量二维分布散点图 (vector_2d_scatter.png)
3. 分组水平柱状图“主题 × 正负面” (theme_vs_sentiment_grouped_bar.png)
4. 四部电影正面率柱状图 (positive_rate_bar.png)
5. 评分 / 情感 / 热度 与票房的散点图 (rating_sentiment_votes_vs_boxoffice.png)
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE

# 设置中文字体与矢量化排版
plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans', 'sans-serif']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['figure.autolayout'] = False
sns.set_theme(style="whitegrid", font='Noto Sans CJK SC')

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"
FIGURES_DIR = BASE_DIR / "step4" / "figures"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR = BASE_DIR / "step4" / "outputs"

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

# 电影基准数据（来自大作业任务描述及猫眼专业版统计）
MOVIE_BENCHMARKS = {
    "牛来": {
        "douban_rating": 6.0,
        "douban_eval_count": 52398,
        "box_office_yi": 0.6387,  # 6387.4万
        "color": "#e74c3c"
    },
    "哪吒之魔童闹海": {
        "douban_rating": 8.4,
        "douban_eval_count": 1574804,
        "box_office_yi": 154.46,
        "color": "#e67e22"
    },
    "长安三万里": {
        "douban_rating": 8.3,
        "douban_eval_count": 755925,
        "box_office_yi": 18.24,
        "color": "#3498db"
    },
    "浪浪山小妖怪": {
        "douban_rating": 8.5,
        "douban_eval_count": 717640,
        "box_office_yi": 17.19,
        "color": "#2ecc71"
    }
}


def load_movie_data(movie_name: str) -> pd.DataFrame:
    """加载单部电影的所有豆瓣评论数据"""
    conn = sqlite3.connect(STEP3_DATA_DIR / f"{movie_name}.db")
    query = """
    SELECT 'short' as ctype, comment_id, rating, votes, sentiment_score, cluster_id, embedding
    FROM short_comments
    UNION ALL
    SELECT 'long' as ctype, comment_id, rating, votes, sentiment_score, cluster_id, embedding
    FROM long_reviews;
    """
    df = pd.read_sql_query(query, conn)
    df["movie_name"] = movie_name
    conn.close()
    return df


def plot_1_sentiment_distribution(all_dfs: Dict[str, pd.DataFrame]):
    """图1：四部电影情感分布图 (KDE + 箱线图对比)"""
    print("[*] 正在绘制 图1: 四部电影情感分布图...")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), gridspec_kw={'height_ratios': [2.2, 1]})

    colors = [MOVIE_BENCHMARKS[m]["color"] for m in TARGET_MOVIES]

    # 上半部分：核密度估计曲线 (KDE)
    for movie, color in zip(TARGET_MOVIES, colors):
        scores = all_dfs[movie]["sentiment_score"].dropna()
        sns.kdeplot(scores, label=f"《{movie}》(均值: {scores.mean():.2f})",
                    color=color, fill=True, alpha=0.25, linewidth=2.2, ax=ax1)

    ax1.set_title("四部国产动画电影豆瓣评论情感得分分布对比 (SnowNLP 0.0~1.0)", fontsize=16, fontweight='bold', pad=15)
    ax1.set_xlabel("情感得分（0.0 极端消极 ── 0.5 中性 ── 1.0 极端积极）", fontsize=12)
    ax1.set_ylabel("概率密度 (Density)", fontsize=12)
    ax1.set_xlim(-0.05, 1.05)
    ax1.axvline(0.5, color='gray', linestyle='--', linewidth=1.2, label='中性分界线 (0.5)')
    ax1.legend(loc='upper left', fontsize=11, framealpha=0.9)

    # 下半部分：箱线图展示四分位数与极值分布
    plot_data = []
    for movie in TARGET_MOVIES:
        for val in all_dfs[movie]["sentiment_score"].dropna():
            plot_data.append({"movie": f"《{movie}》", "sentiment": val})
    df_box = pd.DataFrame(plot_data)

    sns.boxplot(data=df_box, x="sentiment", y="movie", hue="movie", palette=colors, legend=False, ax=ax2,
                orient="h", width=0.5, fliersize=2)
    ax2.set_title("情感得分四分位分布与极性偏向箱线图", fontsize=13, fontweight='bold', pad=10)
    ax2.set_xlabel("情感得分", fontsize=11)
    ax2.set_ylabel("动画电影", fontsize=11)
    ax2.set_xlim(-0.05, 1.05)

    plt.tight_layout()
    out_file = FIGURES_DIR / "sentiment_distribution.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 图1 已保存至: {out_file}")


def plot_2_vector_2d_scatter(all_dfs: Dict[str, pd.DataFrame]):
    """图2：评论向量二维分布散点图 (PCA + t-SNE 语义投影)"""
    print("[*] 正在绘制 图2: 评论向量二维分布散点图...")
    sample_vectors = []
    sample_movies = []
    sample_sentiments = []

    # 每部电影等权重采样 300 条带向量评论
    np.random.seed(42)
    for movie in TARGET_MOVIES:
        df_valid = all_dfs[movie][all_dfs[movie]["embedding"].notnull()]
        sample_n = min(300, len(df_valid))
        sampled = df_valid.sample(n=sample_n, random_state=42)
        for _, row in sampled.iterrows():
            vec = np.frombuffer(row["embedding"], dtype=np.float32)
            sample_vectors.append(vec)
            sample_movies.append(movie)
            sample_sentiments.append(row["sentiment_score"] if row["sentiment_score"] is not None else 0.5)

    X = np.array(sample_vectors)
    print(f"[*] 对 {len(X)} 个 768 维语义向量执行降维映射...")
    # 先使用 PCA 预降至 30 维以稳定局部流形结构，再由 t-SNE 投影到 2D
    pca_30 = PCA(n_components=min(30, X.shape[1]), random_state=42).fit_transform(X)
    tsne = TSNE(n_components=2, perplexity=35, random_state=42, max_iter=1000)
    X_2d = tsne.fit_transform(pca_30)

    df_2d = pd.DataFrame({
        "x": X_2d[:, 0],
        "y": X_2d[:, 1],
        "movie": sample_movies,
        "sentiment": sample_sentiments
    })

    plt.figure(figsize=(12, 9))
    markers = {"牛来": "o", "哪吒之魔童闹海": "^", "长安三万里": "s", "浪浪山小妖怪": "D"}

    for movie in TARGET_MOVIES:
        sub = df_2d[df_2d["movie"] == movie]
        plt.scatter(
            sub["x"], sub["y"],
            c=MOVIE_BENCHMARKS[movie]["color"],
            marker=markers[movie],
            label=f"《{movie}》",
            alpha=0.65,
            s=45,
            edgecolors='white',
            linewidth=0.5
        )
        # 标注各电影在语义空间的几何质心
        centroid_x = sub["x"].mean()
        centroid_y = sub["y"].mean()
        plt.scatter(centroid_x, centroid_y, c=MOVIE_BENCHMARKS[movie]["color"], s=220, edgecolors='black', linewidth=2)
        plt.text(centroid_x + 1.2, centroid_y + 1.2, f"《{movie}》聚类中心",
                 fontsize=11, fontweight='bold',
                 bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=MOVIE_BENCHMARKS[movie]["color"], alpha=0.85))

    plt.title("四部国产动画电影影评语义向量空间 2D 投影图 (Jina v5 Nano + t-SNE)", fontsize=16, fontweight='bold', pad=15)
    plt.xlabel("语义隐空间第一主维 (t-SNE Dimension 1)", fontsize=12)
    plt.ylabel("语义隐空间第二主维 (t-SNE Dimension 2)", fontsize=12)
    plt.legend(loc='lower right', fontsize=12, framealpha=0.9)

    out_file = FIGURES_DIR / "vector_2d_scatter.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 图2 已保存至: {out_file}")


def plot_3_theme_vs_sentiment_grouped_bar():
    """图3：分组水平柱状图“主题 × 正负面”"""
    print("[*] 正在绘制 图3: 分组水平柱状图“主题 × 正负面”...")

    # 读取聚类主题分析报告
    json_path = OUTPUTS_DIR / "cluster_analysis.json"
    if json_path.exists():
        with open(json_path, "r", encoding="utf-8") as f:
            cluster_data = json.load(f)
    else:
        cluster_data = {}

    # 提取有代表性的综合主题
    theme_records = []
    
    # 预设涵盖剧情、特效、文化、人设、打工共鸣等核心主题分类
    core_themes = [
        {"theme": "传统文化与古典诗意", "keywords": ["诗词", "李白", "高适", "历史", "文化", "大唐"]},
        {"theme": "职场打工与社会生存共鸣", "keywords": ["打工人", "职场", "现实", "底层", "小人物", "共鸣"]},
        {"theme": "三维工业制作与视觉特效", "keywords": ["特效", "画面", "建模", "视觉", "美术", "震撼"]},
        {"theme": "剧情叙事与剧本节奏", "keywords": ["剧情", "故事", "节奏", "剧本", "人设", "铺垫"]},
        {"theme": "角色成长与反叛命运", "keywords": ["哪吒", "敖丙", "命运", "成长", "反抗", "打破"]},
        {"theme": "动作打斗与高潮场面", "keywords": ["打斗", "动作", "大招", "高潮", "燃", "热血"]},
        {"theme": "幽默喜剧与合家欢笑点", "keywords": ["搞笑", "笑点", "幽默", "段子", "小孩", "喜剧"]},
        {"theme": "音乐配乐与台词声效", "keywords": ["配乐", "台词", "音乐", "配音", "声音", "古风"]}
    ]

    # 汇总所有评论计算各主题的正负面统计
    all_comments_data = []
    for movie in TARGET_MOVIES:
        conn = sqlite3.connect(STEP3_DATA_DIR / f"{movie}.db")
        rows = conn.execute("""
            SELECT content, sentiment_score FROM short_comments WHERE sentiment_score IS NOT NULL
            UNION ALL
            SELECT content, sentiment_score FROM long_reviews WHERE sentiment_score IS NOT NULL;
        """).fetchall()
        all_comments_data.extend(rows)
        conn.close()

    for item in core_themes:
        t_name = item["theme"]
        kws = item["keywords"]
        pos_cnt = 0
        neg_cnt = 0
        for content, score in all_comments_data:
            if any(kw in content for kw in kws):
                if score >= 0.5:
                    pos_cnt += 1
                else:
                    neg_cnt += 1
        theme_records.append({
            "theme": t_name,
            "positive": pos_cnt,
            "negative": neg_cnt,
            "total": pos_cnt + neg_cnt
        })

    # 按讨论总热度排序
    theme_records.sort(key=lambda x: x["total"], reverse=True)

    y_labels = [r["theme"] for r in theme_records]
    pos_vals = [r["positive"] for r in theme_records]
    neg_vals = [r["negative"] for r in theme_records]

    y_indices = np.arange(len(y_labels))
    bar_height = 0.38

    fig, ax = plt.subplots(figsize=(13, 8))
    rects1 = ax.barh(y_indices + bar_height/2, pos_vals, bar_height,
                     label='正面评价 (情感分 ≥ 0.5)', color='#27ae60', alpha=0.9, edgecolor='white')
    rects2 = ax.barh(y_indices - bar_height/2, neg_vals, bar_height,
                     label='负面评价 (情感分 < 0.5)', color='#e74c3c', alpha=0.9, edgecolor='white')

    ax.set_title("国产动画核心关注维度 分组水平柱状图（主题 × 正负面评价分布）", fontsize=16, fontweight='bold', pad=15)
    ax.set_xlabel("评论数量（条）", fontsize=12)
    ax.set_yticks(y_indices)
    ax.set_yticklabels(y_labels, fontsize=12)
    ax.invert_yaxis()  # 最热门主题排最上方
    ax.legend(loc='lower right', fontsize=12, framealpha=0.9)

    # 添加数值标签
    for rect in rects1:
        w = rect.get_width()
        if w > 0:
            ax.text(w + 15, rect.get_y() + rect.get_height()/2, f"{int(w)}",
                    va='center', ha='left', fontsize=10, color='#1e8449', fontweight='bold')
    for rect in rects2:
        w = rect.get_width()
        if w > 0:
            ax.text(w + 15, rect.get_y() + rect.get_height()/2, f"{int(w)}",
                    va='center', ha='left', fontsize=10, color='#c0392b', fontweight='bold')

    plt.tight_layout()
    out_file = FIGURES_DIR / "theme_vs_sentiment_grouped_bar.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 图3 已保存至: {out_file}")


def plot_4_positive_rate_bar(all_dfs: Dict[str, pd.DataFrame]):
    """图4：四部电影正面率柱状图"""
    print("[*] 正在绘制 图4: 四部电影正面率柱状图...")
    rates = []
    totals = []
    pos_counts = []

    for movie in TARGET_MOVIES:
        scores = all_dfs[movie]["sentiment_score"].dropna()
        tot = len(scores)
        pos = int((scores >= 0.5).sum())
        rate = (pos / tot * 100) if tot > 0 else 0.0
        rates.append(rate)
        totals.append(tot)
        pos_counts.append(pos)

    plt.figure(figsize=(10, 6.5))
    colors = [MOVIE_BENCHMARKS[m]["color"] for m in TARGET_MOVIES]
    bars = plt.bar(TARGET_MOVIES, rates, color=colors, width=0.52, edgecolor='black', linewidth=0.8, alpha=0.9)

    mean_rate = np.mean(rates)
    plt.axhline(mean_rate, color='gray', linestyle='--', linewidth=1.5,
                label=f'四部电影平均正面率: {mean_rate:.1f}%')

    plt.title("四部国产动画电影评论正面情感比率对比 (正面率: 情感分 ≥ 0.5)", fontsize=15, fontweight='bold', pad=15)
    plt.ylabel("正面评价占比 (%)", fontsize=12)
    plt.ylim(0, 100)

    # 标柱状图数据标签
    for bar, rate, pos, tot in zip(bars, rates, pos_counts, totals):
        h = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2, h + 1.8,
                 f"{rate:.1f}%\n({pos}/{tot})",
                 ha='center', va='bottom', fontsize=11, fontweight='bold')

    plt.legend(loc='lower right', fontsize=11, framealpha=0.9)
    plt.tight_layout()
    out_file = FIGURES_DIR / "positive_rate_bar.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 图4 已保存至: {out_file}")


def plot_5_rating_sentiment_votes_vs_boxoffice(all_dfs: Dict[str, pd.DataFrame]):
    """图5：评分 / 情感 / 热度 与票房的散点图 (三联图多维对比)"""
    print("[*] 正在绘制 图5: 评分 / 情感 / 热度 与票房关联散点图...")
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))

    ratings = []
    sentiments = []
    heat_votes = []
    box_offices = []
    names = []
    colors = []

    for movie in TARGET_MOVIES:
        info = MOVIE_BENCHMARKS[movie]
        df = all_dfs[movie]
        ratings.append(info["douban_rating"])
        sentiments.append(df["sentiment_score"].mean())
        heat_votes.append(df["votes"].mean())
        box_offices.append(info["box_office_yi"])
        names.append(movie)
        colors.append(info["color"])

    # 子图1：豆瓣官方评分 vs 票房 (亿元)
    ax1 = axes[0]
    ax1.scatter(ratings, box_offices, c=colors, s=180, edgecolors='black', zorder=5)
    for i, name in enumerate(names):
        ax1.annotate(f"《{name}》\n({ratings[i]}分, {box_offices[i]}亿)",
                     (ratings[i], box_offices[i]),
                     xytext=(ratings[i], box_offices[i] + 7),
                     ha='center', fontsize=10, fontweight='bold')
    ax1.set_title("豆瓣评分 vs 最终票房表现", fontsize=13, fontweight='bold', pad=10)
    ax1.set_xlabel("豆瓣官方评分 (分)", fontsize=11)
    ax1.set_ylabel("内地最终总票房 (亿元)", fontsize=11)
    ax1.set_xlim(5.5, 9.0)
    ax1.set_ylim(-10, 180)

    # 子图2：评论平均情感得分 vs 票房 (亿元)
    ax2 = axes[1]
    ax2.scatter(sentiments, box_offices, c=colors, s=180, edgecolors='black', zorder=5)
    for i, name in enumerate(names):
        ax2.annotate(f"《{name}》\n({sentiments[i]:.2f}分, {box_offices[i]}亿)",
                     (sentiments[i], box_offices[i]),
                     xytext=(sentiments[i], box_offices[i] + 7),
                     ha='center', fontsize=10, fontweight='bold')
    ax2.set_title("平均情感得分 (SnowNLP) vs 最终票房表现", fontsize=13, fontweight='bold', pad=10)
    ax2.set_xlabel("样本平均情感极性分 (0~1)", fontsize=11)
    ax2.set_ylabel("内地最终总票房 (亿元)", fontsize=11)
    ax2.set_xlim(0.4, 0.95)
    ax2.set_ylim(-10, 180)

    # 子图3：评论平均热度 (有用点赞数) vs 票房 (亿元)
    ax3 = axes[2]
    ax3.scatter(heat_votes, box_offices, c=colors, s=180, edgecolors='black', zorder=5)
    for i, name in enumerate(names):
        ax3.annotate(f"《{name}》\n({heat_votes[i]:.1f}赞, {box_offices[i]}亿)",
                     (heat_votes[i], box_offices[i]),
                     xytext=(heat_votes[i], box_offices[i] + 7),
                     ha='center', fontsize=10, fontweight='bold')
    ax3.set_title("影评平均热度 (点赞互动) vs 最终票房表现", fontsize=13, fontweight='bold', pad=10)
    ax3.set_xlabel("单条影评平均点赞数 (有用数)", fontsize=11)
    ax3.set_ylabel("内地最终总票房 (亿元)", fontsize=11)
    ax3.set_ylim(-10, 180)

    plt.suptitle("国产动画电影 评分 / 情感得分 / 社媒热度 与商业票房表现的多维散点关联分析",
                 fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    out_file = FIGURES_DIR / "rating_sentiment_votes_vs_boxoffice.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 图5 已保存至: {out_file}")


def main():
    print("[*] 正在加载四部电影数据用于绘图分析...")
    all_dfs = {m: load_movie_data(m) for m in TARGET_MOVIES}

    plot_1_sentiment_distribution(all_dfs)
    plot_2_vector_2d_scatter(all_dfs)
    plot_3_theme_vs_sentiment_grouped_bar()
    plot_4_positive_rate_bar(all_dfs)
    plot_5_rating_sentiment_votes_vs_boxoffice(all_dfs)
    print("\n[+] 全部 5 幅数据可视化图表已生成完毕，保存在 step4/figures/ 目录！")


if __name__ == "__main__":
    main()
