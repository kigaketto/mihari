# 📌 アプリ別音量の代替ロジック
"""pycawが無い環境向けの全体音量ホットキー代替と案内。"""

import importlib.util


# 📌 全体音量キー（仮想キーコード）
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF


# 💡 pycawが利用可能かどうか
def pycaw_available() -> bool:
    return importlib.util.find_spec("pycaw") is not None


# 📌 pycawが無い場合の正直な案内文
PYCAW_MISSING_NOTE = (
    "アプリ別音量には外部ライブラリ pycaw が必要ですが、"
    "この配布版は標準ライブラリのみのため同梱していません。\n"
    "代替として全体音量の上げ下げ／ミュートを操作できます。\n"
    "アプリ別に調整したい場合は、タスクバーの音量アイコンから"
    "「音量ミキサー」を開いてください。"
)


# 💡 音量パーセントを0〜100へ丸める
def clamp_volume_percent(value: int) -> int:
    return max(0, min(100, value))


# 💡 音量操作に対応する仮想キーコードを返す
def volume_key_for(action: str) -> int:
    mapping = {"mute": VK_VOLUME_MUTE, "down": VK_VOLUME_DOWN, "up": VK_VOLUME_UP}
    if action not in mapping:
        raise ValueError(f"不明な音量操作です: {action}")
    return mapping[action]
