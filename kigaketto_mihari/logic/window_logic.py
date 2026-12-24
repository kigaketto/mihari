# 📌 ウィンドウ最前面ピンの純粋ロジック
"""ウィンドウ一覧の絞り込みと透明度変換。"""

from dataclasses import dataclass


# 📌 ウィンドウ情報
@dataclass(frozen=True)
class WindowInfo:
    handle: int
    title: str


# 💡 表示対象のウィンドウだけに絞る（タイトル無し・自分自身を除外）
def filter_windows(windows: list[WindowInfo], own_title: str = "") -> list[WindowInfo]:
    result: list[WindowInfo] = []
    seen: set[int] = set()
    for window in windows:
        title = window.title.strip()
        if not title or title == own_title or window.handle in seen:
            continue
        seen.add(window.handle)
        result.append(WindowInfo(handle=window.handle, title=title))
    return result


# 💡 透明度パーセント（不透明度）をアルファ値0〜255へ変換する
def opacity_percent_to_alpha(percent: int) -> int:
    clamped = max(10, min(100, percent))
    return round(clamped / 100 * 255)
