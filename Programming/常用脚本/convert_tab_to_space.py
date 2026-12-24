#!/usr/bin/env python3

import os
import re
from pathlib import Path

# Tab 缩进宽度，可修改为 2、4、8 等
TAB_SIZE = 4

# 需要处理的文件后缀
EXTENSIONS = {".c", ".cc", ".cpp", ".h", ".hpp"}


def convert_file(file_path):
    try:
        original = file_path.read_bytes()

        # 仅转换每行行首的缩进，保留行内的 Tab
        converted = re.sub(
            rb"(?m)^[ \t]+", lambda m: m.group(0).expandtabs(TAB_SIZE), original
        )

        # 仅在文件内容发生变化时写回
        if converted != original:
            file_path.write_bytes(converted)
            print(f"[修改] {file_path}")
            return True

    except OSError as e:
        print(f"[失败] {file_path}: {e}")

    return False


def main():
    total = 0
    modified = 0

    for root, dirs, files in os.walk("."):
        for filename in files:
            file_path = Path(root) / filename

            if file_path.suffix.lower() not in EXTENSIONS:
                continue

            # 跳过符号链接
            if file_path.is_symlink():
                continue

            total += 1

            if convert_file(file_path):
                modified += 1

    print("\n处理完成！")
    print(f"扫描文件数: {total}")
    print(f"修改文件数: {modified}")


if __name__ == "__main__":
    main()
