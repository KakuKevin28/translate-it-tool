"""启动入口：右键菜单和热键都调它，保证能 import 到 translate_it 包。

    pythonw run_translate.py --path "D:\\项目\\用户登录页面"
    pythonw run_translate.py --clipboard
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from translate_it.__main__ import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())