#!/usr/bin/env python3
"""
测试增强的 retrieve_issue 功能
"""

import os

from rat.tools.retrieve_issue import IssueRetriever


def test_basic_search():
    """测试基础搜索（不使用 LLM）"""
    print("=" * 70)
    print("测试 1: 基础搜索模式")
    print("=" * 70)

    retriever = IssueRetriever(
        repo_path="./input/repo/streamlit/streamlit-example", use_llm=False
    )

    # 加载 issues
    if not retriever.load_issues():
        print("❌ 加载 issues 失败")
        return

    # 测试搜索
    error_msg = "ModuleNotFoundError: No module named 'streamlit'"
    results, keywords = retriever.search_issues(error_msg, max_results=5)

    # 格式化输出
    output = retriever.format_results(results, keywords)
    print(output)

    print(f"\n✅ 测试完成，找到 {len(results)} 个结果\n")


def test_llm_search():
    """测试 LLM 增强搜索"""
    print("=" * 70)
    print("测试 2: LLM 增强搜索模式")
    print("=" * 70)

    retriever = IssueRetriever(
        repo_path="./input/repo/streamlit/streamlit-example",
        use_llm=True,
        llm_name="deepseek-chat",
    )

    # 加载 issues
    if not retriever.load_issues():
        print("❌ 加载 issues 失败")
        return

    # 测试搜索
    error_msg = """
    Traceback (most recent call last):
      File "app.py", line 1, in <module>
        import streamlit as st
    ModuleNotFoundError: No module named 'streamlit'
    """
    results, keywords = retriever.search_issues(error_msg, max_results=5)

    # 格式化输出
    output = retriever.format_results(results, keywords)
    print(output)

    print(f"\n✅ 测试完成，找到 {len(results)} 个结果\n")


def test_comments_extraction():
    """测试评论提取功能"""
    print("=" * 70)
    print("测试 3: 评论数据检查")
    print("=" * 70)

    import json

    issues_file = "./input/repo/streamlit/streamlit-example/issue/issues.json"

    if not os.path.exists(issues_file):
        print(f"❌ 文件不存在: {issues_file}")
        return

    with open(issues_file, "r", encoding="utf-8") as f:
        issues = json.load(f)

    print(f"📋 总共 {len(issues)} 个 issues")

    # 统计带评论的 issue
    issues_with_comments = [issue for issue in issues if issue.get("comments", [])]
    print(f"📝 其中 {len(issues_with_comments)} 个包含评论数据")

    # 显示前几个有评论的 issue
    print("\n示例：")
    for i, issue in enumerate(issues_with_comments[:3], 1):
        print(f"\n{i}. Issue #{issue['id']}: {issue['title'][:50]}...")
        comments = issue.get("comments", [])
        print(f"   评论数: {len(comments)}")
        for j, comment in enumerate(comments[:2], 1):
            author = comment.get("user", {}).get("login", "unknown")
            body = (comment.get("body", "") or "")[:100]
            print(f"   {j}. @{author}: {body}...")

    print("\n✅ 评论数据检查完成\n")


if __name__ == "__main__":
    print("\n🚀 开始测试增强的 retrieve_issue 功能\n")

    # 测试 1: 基础搜索
    test_basic_search()

    # 测试 2: LLM 增强搜索（如果配置了 LLM）
    # test_llm_search()

    # 测试 3: 评论数据检查
    test_comments_extraction()

    print("🎉 所有测试完成！\n")
