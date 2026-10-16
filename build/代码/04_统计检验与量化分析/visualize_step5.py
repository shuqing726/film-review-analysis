"""
step5/visualize_step5.py
第五步补充数据可视化脚本：
1. 图表 1: q1_topic_sentiment_breakdown.png - 全局 8 大主题正负面分布与负面富集度水平对比图
2. 图表 2: q2_movie_metrics_comparison.png - 四部电影多维口碑、情感、熵与热度全景对比面板
"""

import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import matplotlib

# 设置支持中文的字体与样式
matplotlib.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans', 'sans-serif']
matplotlib.rcParams['axes.unicode_minus'] = False

BASE_DIR = Path(__file__).resolve().parent.parent
STEP5_OUTPUTS_DIR = BASE_DIR / "step5" / "outputs"
STEP5_FIGURES_DIR = BASE_DIR / "step5" / "figures"
STEP5_FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def plot_q1_topic_sentiment():
    """绘制问题1：主题正负面分布与负评偏向指数水平图"""
    with open(STEP5_OUTPUTS_DIR / "q1_sentiment_topics.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    topics = data["global_topic_breakdown"]
    # 按照负评率从高到低排序
    topics_sorted = sorted(topics, key=lambda x: x["neg_rate"], reverse=True)

    labels = [f"主题#{t['global_cluster_id']}\n{t['topic_label'].strip('【】')}" for t in topics_sorted]
    pos_rates = [t["pos_rate"] * 100 for t in topics_sorted]
    neg_rates = [t["neg_rate"] * 100 for t in topics_sorted]
    enrichments = [t["neg_enrichment_ratio"] for t in topics_sorted]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7), dpi=300, gridspec_kw={'width_ratios': [2, 1.2]})

    y = np.arange(len(labels))
    height = 0.55

    # 左侧：正负好评率堆叠水平柱状图
    ax1.barh(y, pos_rates, height, label='正面情感占比 (≥0.5)', color='#4c9f70', alpha=0.9)
    ax1.barh(y, neg_rates, height, left=pos_rates, label='负面情感占比 (<0.5)', color='#d95f02', alpha=0.9)

    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9.5)
    ax1.invert_yaxis()  # 最高负面在最上方
    ax1.set_xlabel("评论极性占比 (%)", fontsize=11)
    ax1.set_title("各全局主题评论情感极性分布 (按负评率排序)", fontsize=12, fontweight='bold')
    ax1.set_xlim(0, 100)
    ax1.grid(True, linestyle=":", alpha=0.6, axis='x')
    ax1.legend(loc="lower left", fontsize=9.5, frameon=True)

    # 标注负评百分比数字
    for i, (p, n) in enumerate(zip(pos_rates, neg_rates)):
        ax1.text(98, i, f"负评: {n:.1f}%", va='center', ha='right', color='white' if n>15 else '#a02000', fontsize=8.5, weight='bold')

    # 右侧：负面富集度 (相对全库平均负面率的倍数)
    colors_enrich = ['#d95f02' if e > 1.0 else '#7570b3' for e in enrichments]
    ax2.barh(y, enrichments, height, color=colors_enrich, alpha=0.85)
    ax2.axvline(x=1.0, color='red', linestyle='--', linewidth=1.2, label='全库基准线 (1.0x)')
    ax2.set_yticks(y)
    ax2.set_yticklabels([])
    ax2.invert_yaxis()
    ax2.set_xlabel("负面情感富集倍数 (Relative Risk)", fontsize=11)
    ax2.set_title("主题负面评论富集倍数", fontsize=12, fontweight='bold')
    ax2.grid(True, linestyle=":", alpha=0.6, axis='x')
    ax2.legend(loc="lower right", fontsize=9.5, frameon=True)

    for i, e in enumerate(enrichments):
        ax2.text(e + 0.05, i, f"{e:.2f}x", va='center', fontsize=9, weight='bold', color='#a02000' if e>1.0 else '#202020')

    plt.suptitle("问题一实证：全局主题之正负评价分布与负面富集度深度解析", fontsize=14, fontweight='bold', y=0.98)
    out_path = STEP5_FIGURES_DIR / "q1_topic_sentiment_breakdown.png"
    plt.savefig(out_path, bbox_inches='tight')
    plt.close()
    print(f"图表已生成保存至: {out_path}")


def plot_q2_movie_metrics():
    """绘制问题2：四部电影多维指标横向对比面板"""
    with open(STEP5_OUTPUTS_DIR / "q2_movie_differences.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    movies = ["牛来", "哪吒之魔童闹海", "长安三万里", "浪浪山小妖怪"]
    
    # 提取指标
    official_ratings = [data["movie_comparisons"][m]["macro_public_data"]["douban_official_rating"] for m in movies]
    reviewers_w = [data["movie_comparisons"][m]["macro_public_data"]["douban_total_reviewers"] / 10000 for m in movies]
    sentiment_means = [data["movie_comparisons"][m]["sample_database_data"]["sentiment_metrics"]["sentiment_mean"] for m in movies]
    pos_rates = [data["movie_comparisons"][m]["sample_database_data"]["sentiment_metrics"]["positive_rate_ge_0_5"] for m in movies]
    entropies = [data["movie_comparisons"][m]["sample_database_data"]["rating_metrics"]["rating_shannon_entropy"] for m in movies]
    low_star_rates = [data["movie_comparisons"][m]["sample_database_data"]["rating_metrics"]["star_distribution_pct"]["1_star_pct"] +
                      data["movie_comparisons"][m]["sample_database_data"]["rating_metrics"]["star_distribution_pct"]["2_star_pct"] for m in movies]

    fig, axes = plt.subplots(2, 3, figsize=(15, 9), dpi=300)
    plt.subplots_adjust(wspace=0.3, hspace=0.35)

    movie_colors = ["#7f7f7f", "#d62728", "#1f77b4", "#2ca02c"]

    # 1. 豆瓣官方评分
    ax = axes[0, 0]
    bars = ax.bar(movies, official_ratings, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("豆瓣官方评分 (0~10分)", fontsize=11, fontweight='bold')
    ax.set_ylim(0, 10)
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.2, f"{b.get_height():.1f}", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    # 2. 豆瓣全网评价人数 (万人)
    ax = axes[0, 1]
    bars = ax.bar(movies, reviewers_w, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("全网总评价人数 (万人)", fontsize=11, fontweight='bold')
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 3, f"{b.get_height():.1f}万", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    # 3. 评论情感均值 (SnowNLP)
    ax = axes[0, 2]
    bars = ax.bar(movies, sentiment_means, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("样本评论情感均分 (0~1.0)", fontsize=11, fontweight='bold')
    ax.set_ylim(0.7, 1.0)
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.008, f"{b.get_height():.3f}", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    # 4. 正面评论占比 (%)
    ax = axes[1, 0]
    bars = ax.bar(movies, pos_rates, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("正面情感占比 (%) [≥0.5]", fontsize=11, fontweight='bold')
    ax.set_ylim(80, 100)
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.5, f"{b.get_height():.1f}%", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    # 5. 评分香农熵 (衡量评价分歧度)
    ax = axes[1, 1]
    bars = ax.bar(movies, entropies, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("评分香农信息熵 (评价分化程度)", fontsize=11, fontweight='bold')
    ax.set_ylim(1.0, 2.5)
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.04, f"{b.get_height():.3f}", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    # 6. 低星差评率 (%) [1~2星合计]
    ax = axes[1, 2]
    bars = ax.bar(movies, low_star_rates, color=movie_colors, alpha=0.85, edgecolor='black')
    ax.set_title("低星差评率 (%) [1~2星合计]", fontsize=11, fontweight='bold')
    ax.set_ylim(0, 30)
    for b in bars:
        ax.text(b.get_x() + b.get_width()/2, b.get_height() + 0.7, f"{b.get_height():.1f}%", ha='center', fontsize=9.5, weight='bold')
    ax.tick_params(axis='x', rotation=15)
    ax.grid(True, linestyle=":", alpha=0.6, axis='y')

    plt.suptitle("问题二实证：四部国产动画电影口碑、热度、情感与离散度多维全景对比", fontsize=15, fontweight='bold', y=0.98)
    out_path = STEP5_FIGURES_DIR / "q2_movie_metrics_comparison.png"
    plt.savefig(out_path, bbox_inches='tight')
    plt.close()
    print(f"图表已生成保存至: {out_path}")


if __name__ == "__main__":
    plot_q1_topic_sentiment()
    plot_q2_movie_metrics()
