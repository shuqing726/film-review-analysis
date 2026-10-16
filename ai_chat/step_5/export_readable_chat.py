"""
Script to parse transcript_full.jsonl and export a clean, readable Markdown chat log for Step 5.
"""

import json
import os
import re

LOG_FILE = os.path.join(os.path.dirname(__file__), "transcript_full.jsonl")
OUT_FILE = os.path.join(os.path.dirname(__file__), "chat_history.md")


def export_chat():
    if not os.path.exists(LOG_FILE):
        print(f"Log file not found: {LOG_FILE}")
        return

    dialogue = []

    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except Exception:
                continue

            msg_type = item.get("type")
            source = item.get("source")
            content = item.get("content")
            created_at = item.get("created_at", "")

            if msg_type == "USER_INPUT" and source == "USER_EXPLICIT":
                # 清洗提取真实的 USER_REQUEST 内容
                clean_content = content or ""
                if "<USER_REQUEST>" in clean_content:
                    m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", clean_content, re.DOTALL)
                    if m:
                        clean_content = m.group(1).strip()
                dialogue.append({
                    "role": "User",
                    "time": created_at,
                    "text": clean_content
                })
            elif msg_type == "PLANNER_RESPONSE" and content:
                dialogue.append({
                    "role": "Assistant (AI)",
                    "time": created_at,
                    "text": content.strip()
                })

    with open(OUT_FILE, "w", encoding="utf-8") as out:
        out.write("# 国产动画电影影评分析项目 - 人工与 AI 对话记录 (Chat History - Step 5)\n\n")
        out.write("> 本文档由系统根据对话日志 `transcript_full.jsonl` 自动导出，完整保留了第五步（四大核心问题实证数据分析、评分/情感/热度与票房关联建模、典型评论深度定性剖析、《牛来》与数据集滞后性背景校正及四大独立文字报告重构）中代表性的 Prompt、AI 输出及人机协作过程。\n\n")
        out.write("---\n\n")

        turn = 1
        i = 0
        while i < len(dialogue):
            item = dialogue[i]
            if item["role"] == "User":
                out.write(f"## 轮次 {turn}：用户指令 (User Prompt)\n\n")
                out.write(f"- **时间**：`{item['time']}`\n\n")
                out.write(f"```text\n{item['text']}\n```\n\n")

                # 收集后续所有的 AI 回复（直到下一个 User）
                ai_replies = []
                while i + 1 < len(dialogue) and dialogue[i+1]["role"] == "Assistant (AI)":
                    ai_replies.append(dialogue[i+1])
                    i += 1

                if ai_replies:
                    out.write(f"### AI 回复与执行过程 (AI Responses)\n\n")
                    for ai_rep in ai_replies:
                        out.write(f"- **时间**：`{ai_rep['time']}`\n\n")
                        out.write(f"{ai_rep['text']}\n\n")

                out.write("---\n\n")
                turn += 1
            elif item["role"] == "Assistant (AI)":
                out.write(f"### AI 执行进度通知\n\n- **时间**：`{item['time']}`\n\n{item['text']}\n\n---\n\n")
            i += 1

    print(f"Exported readable markdown chat log to: {OUT_FILE}")


if __name__ == "__main__":
    export_chat()
