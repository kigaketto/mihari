# 📌 exe化スクリプト
"""PyInstallerで単体exeを作る（Windows上で実行する想定）。

使い方:
    py -3.12 -m pip install pyinstaller
    py -3.12 build_exe.py
"""

import importlib.util
import subprocess
import sys


# 💡 PyInstallerが無ければ案内して止まる
def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        print("PyInstallerが見つかりません。先に次を実行してください:")
        print("  py -3.12 -m pip install pyinstaller")
        return 1
    # 💡 入口スクリプト run_mihari.py を単体exe化する
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--name",
        "kigaketto-mihari",
        "run_mihari.py",
    ]
    print("実行:", " ".join(command))
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(main())
