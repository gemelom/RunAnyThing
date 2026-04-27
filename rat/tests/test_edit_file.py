#!/usr/bin/env python3
"""
测试 edit_file 工具的各种模式
"""

from pathlib import Path

from rat.tools.edit_file import FileEditor

current_dir = Path(__file__).parent


def test_search_and_replace():
    """测试搜索替换模式"""
    print("\n" + "=" * 70)
    print("测试1: 搜索替换模式")
    print("=" * 70)

    # 创建测试文件
    test_file = current_dir / "test_sample.py"
    test_content = """def hello_world():
    print("Hello, World!")
    return "success"

def goodbye_world():
    print("Goodbye, World!")
    return "success"
"""

    with open(test_file, "w") as f:
        f.write(test_content)

    editor = FileEditor(use_color=True)

    # 测试：替换所有的 "World" 为 "Python"
    print("\n执行: 将所有 'World' 替换为 'Python'")
    success = editor.search_and_replace(
        test_file, search_text="World", replace_text="Python", regex=False
    )

    print(f"\n结果: {'✅ 成功' if success else '❌ 失败'}")

    # 清理
    if test_file.exists():
        test_file.unlink()
    backup = test_file.with_suffix(test_file.suffix + ".bak")
    if backup.exists():
        backup.unlink()


def test_insert_mode():
    """测试插入模式"""
    print("\n" + "=" * 70)
    print("测试2: 插入模式")
    print("=" * 70)

    # 创建测试文件
    test_file = current_dir / "test_sample.py"
    test_content = """def main():
    pass

if __name__ == '__main__':
    main()
"""

    with open(test_file, "w") as f:
        f.write(test_content)

    editor = FileEditor(use_color=True)

    # 测试：在第2行后插入内容
    print("\n执行: 在第2行后插入新代码")
    success = editor.insert_at_line(
        test_file, line_number=2, content='    print("Starting application...")'
    )

    print(f"\n结果: {'✅ 成功' if success else '❌ 失败'}")

    # 清理
    if test_file.exists():
        test_file.unlink()
    backup = test_file.with_suffix(test_file.suffix + ".bak")
    if backup.exists():
        backup.unlink()


def test_delete_mode():
    """测试删除模式"""
    print("\n" + "=" * 70)
    print("测试3: 删除模式")
    print("=" * 70)

    # 创建测试文件
    test_file = current_dir / "test_sample.py"
    test_content = """def main():
    # TODO: Remove this debug code
    print("Debug: Starting")
    print("Debug: Processing")
    # End of debug code

    actual_work()
"""

    with open(test_file, "w") as f:
        f.write(test_content)

    editor = FileEditor(use_color=True)

    # 测试：删除第2-5行的调试代码
    print("\n执行: 删除第2-5行的调试代码")
    success = editor.delete_lines(test_file, start_line=2, end_line=5)

    print(f"\n结果: {'✅ 成功' if success else '❌ 失败'}")

    # 清理
    if test_file.exists():
        test_file.unlink()
    backup = test_file.with_suffix(test_file.suffix + ".bak")
    if backup.exists():
        backup.unlink()


def test_replace_lines():
    """测试替换行模式"""
    print("\n" + "=" * 70)
    print("测试4: 替换行模式")
    print("=" * 70)

    # 创建测试文件
    test_file = current_dir / "test_config.py"
    test_content = """# Configuration
DEBUG = True
PORT = 8000
HOST = "localhost"
"""

    with open(test_file, "w") as f:
        f.write(test_content)

    editor = FileEditor(use_color=True)

    # 测试：替换第2-3行
    print("\n执行: 替换配置参数")
    success = editor.replace_lines(
        test_file, start_line=2, end_line=3, new_content="DEBUG = False\nPORT = 3000"
    )

    print(f"\n结果: {'✅ 成功' if success else '❌ 失败'}")

    # 清理
    if test_file.exists():
        test_file.unlink()
    backup = test_file.with_suffix(test_file.suffix + ".bak")
    if backup.exists():
        backup.unlink()


def test_append_mode():
    """测试追加模式"""
    print("\n" + "=" * 70)
    print("测试5: 追加模式")
    print("=" * 70)

    # 创建测试文件
    test_file = current_dir / "test_requirements.txt"
    test_content = """numpy>=1.20.0
pandas>=1.3.0
"""

    with open(test_file, "w") as f:
        f.write(test_content)

    editor = FileEditor(use_color=True)

    # 测试：追加新依赖
    print("\n执行: 追加新的依赖项")
    success = editor.append_content(test_file, content="requests>=2.26.0\nscipy>=1.7.0")

    print(f"\n结果: {'✅ 成功' if success else '❌ 失败'}")

    # 清理
    if test_file.exists():
        test_file.unlink()
    backup = test_file.with_suffix(test_file.suffix + ".bak")
    if backup.exists():
        backup.unlink()


def main():
    """运行所有测试"""
    print("\n" + "=" * 70)
    print("🧪 Edit File 工具测试套件")
    print("=" * 70)

    try:
        test_search_and_replace()
        test_insert_mode()
        test_delete_mode()
        test_replace_lines()
        test_append_mode()

        print("\n" + "=" * 70)
        print("✅ 所有测试完成！")
        print("=" * 70)
        print("\n📝 edit_file 工具已经集成到系统中，可以在以下场景使用：")
        print("   1. 修正导入路径错误")
        print("   2. 调整配置文件参数")
        print("   3. 修复硬编码的依赖版本")
        print("   4. 注释掉无法满足的依赖检查")
        print("   5. 修复明显的代码错误")
        print("\n💡 使用方式：")
        print("   - LLM智能模式: edit-file file.py --mode llm --instruction '修改说明'")
        print(
            "   - 搜索替换: edit-file file.py --mode search --search 'old' --replace 'new'"
        )
        print(
            "   - 插入内容: edit-file file.py --mode insert --at-line 10 --content '新代码'"
        )
        print(
            "   - 删除行: edit-file file.py --mode delete --start-line 5 --end-line 10"
        )

    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    main()
