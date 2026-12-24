# 📌 画面共有セーフモードの状態管理
"""デスクトップアイコン表示状態を状態ファイルで確実に復元するためのロジック。"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path


# 📌 セーフモード開始前の状態（previous_hide_icons が None なら値自体が無かった）
@dataclass(frozen=True)
class SafeModeState:
    previous_hide_icons: int | None
    started_at: str


# 💡 状態ファイルを保存する
def save_state(path: Path, state: SafeModeState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(state), ensure_ascii=False, indent=2), encoding="utf-8")


# 💡 状態ファイルを読む（無ければ None、壊れていれば例外）
def load_state(path: Path) -> SafeModeState | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    previous = data.get("previous_hide_icons")
    if previous is not None and not isinstance(previous, int):
        raise ValueError("状態ファイルの previous_hide_icons が不正です")
    return SafeModeState(
        previous_hide_icons=previous,
        started_at=str(data.get("started_at", "")),
    )


# 💡 復元時にレジストリへ書く値を決める（None なら値を削除する）
def restore_value(state: SafeModeState) -> int | None:
    return state.previous_hide_icons


# 💡 セーフモード有効化時に書く値（1 = アイコン非表示）
def enable_value() -> int:
    return 1


# 📌 通知停止の案内文（自動変更はせず、手順を案内する）
NOTIFICATION_GUIDANCE = (
    "通知の停止は自動では変更しません（戻し忘れ防止のため）。\n"
    "画面共有前に次のどちらかを行ってください。\n"
    "・タスクバーの時計横の通知アイコンから「通知をオフ」にする\n"
    "・設定 → システム → 通知 で「応答不可」をオンにする\n"
    "共有が終わったら同じ場所で戻してください。"
)
