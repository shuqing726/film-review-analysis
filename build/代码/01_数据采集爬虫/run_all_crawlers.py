#!/usr/bin/env python3
"""
Step 2 全量爬虫任务调度与自动化执行脚本
按顺序依次执行每一个平台、每一部电影的独立爬取任务，并输出采集报告。
遵循规范：“一次只爬取一个电影，一个平台的内容”。
"""

import os
import sys
import subprocess
import time

TARGET_MOVIES = ["牛来", "哪吒之魔童闹海", "长安三万里", "浪浪山小妖怪"]
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))


def run_cmd(cmd, desc):
    print(f"\n=======================================================")
    print(f"🚀 开始执行: {desc}")
    print(f"🔧 命令: {' '.join(cmd)}")
    print(f"=======================================================")
    t0 = time.time()
    res = subprocess.run(cmd, cwd=os.path.dirname(CURRENT_DIR))
    elapsed = time.time() - t0
    if res.returncode == 0:
        print(f"✅ {desc} 成功完成！耗时: {elapsed:.1f} 秒\n")
    else:
        print(f"❌ {desc} 执行失败，退出码: {res.returncode}，耗时: {elapsed:.1f} 秒\n")
    return res.returncode


def main():
    print("=======================================================")
    print("国产动画电影影评与讨论采集调度器 (Step 2)")
    print(f"目标影片: {TARGET_MOVIES}")
    print("平台: 豆瓣 (短评+长评2000条) & B站 (2个热门解说视频+5个热评)")
    print("=======================================================\n")

    # 1. 爬取 B站 数据 (每部电影一个独立脚本进程)
    print(">>> 【第一阶段】爬取 B 站热门解说与热评 ...")
    for movie in TARGET_MOVIES:
        cmd = [sys.executable, os.path.join(CURRENT_DIR, "bilibili_crawler.py"), "--movie", movie]
        run_cmd(cmd, f"B站数据爬取 - 《{movie}》")
        time.sleep(2)

    # 2. 爬取 豆瓣 数据 (每部电影一个独立脚本进程)
    print(">>> 【第二阶段】爬取 豆瓣短评与深度长评 (热度排序，目标 2000 条) ...")
    for movie in TARGET_MOVIES:
        cmd = [sys.executable, os.path.join(CURRENT_DIR, "douban_crawler.py"), "--movie", movie, "--target", "2000"]
        run_cmd(cmd, f"豆瓣数据爬取 - 《{movie}》 (目标 2000 条)")
        time.sleep(3)

    print("\n🎉 全部平台与电影数据采集流程执行完毕！")


if __name__ == "__main__":
    main()
