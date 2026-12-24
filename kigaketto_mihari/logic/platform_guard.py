# 📌 プラットフォーム判定
"""Windows専用処理を安全に止めるための判定と案内文。"""

import sys


# 💡 Windowsかどうかを返す
def is_windows(platform: str | None = None) -> bool:
    return (platform if platform is not None else sys.platform).startswith("win")


# 💡 非Windowsで表示する分かりやすい案内文
def windows_only_message(feature: str) -> str:
    return (
        f"「{feature}」はWindows専用機能です。"
        "この環境では実行せず、安全に停止しました。"
        "Windows上で起動すると使えます。"
    )


# 💡 Windowsでなければ例外で止める（GUI側で捕まえて表示する）
class WindowsOnlyError(RuntimeError):
    def __init__(self, feature: str) -> None:
        super().__init__(windows_only_message(feature))
        self.feature = feature


# 💡 Windowsでなければ WindowsOnlyError を送出する
def require_windows(feature: str, platform: str | None = None) -> None:
    if not is_windows(platform):
        raise WindowsOnlyError(feature)
