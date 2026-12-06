# -*- coding: utf-8 -*-
"""第 12 课调用链页面 —— 生成入口（薄壳）。

模板与生成逻辑已统一到本机 skill：callchain-visualizer
（C:\\Users\\陈宇环\\.agents\\skills\\callchain-visualizer）。
数据源是同目录的 chain.json；改完数据直接运行本脚本即可重新生成 index.html：

    python build_page.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_BUILD = Path.home() / ".agents" / "skills" / "callchain-visualizer" / "scripts" / "build_page.py"


def main() -> int:
    if not SKILL_BUILD.is_file():
        print(f"找不到 skill 生成器：{SKILL_BUILD}", file=sys.stderr)
        return 2
    return subprocess.call([
        sys.executable, str(SKILL_BUILD),
        "--spec", str(HERE / "chain.json"),
        "--out", str(HERE / "index.html"),
    ])


if __name__ == "__main__":
    sys.exit(main())
