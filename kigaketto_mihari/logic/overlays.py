# 📌 オーバーレイ表示の純粋ロジック
"""CapsLock/IME表示、カーソル波紋、キー入力表示の整形・マスク処理。"""

from dataclasses import dataclass


# 💡 CapsLockとIMEの状態を大きな表示文字列へ整形する
def format_lock_state(caps_on: bool, ime_on: bool | None) -> str:
    caps = "CapsLock: ON" if caps_on else "CapsLock: OFF"
    if ime_on is None:
        ime = "IME: 不明"
    else:
        ime = "IME: 日本語入力" if ime_on else "IME: 英数入力"
    return f"{caps}\n{ime}"


# 📌 クリック波紋の状態
@dataclass(frozen=True)
class Ripple:
    x: int
    y: int
    age_ms: int


# 💡 波紋の半径と不透明度を経過時間から計算する（寿命を過ぎたら None）
def ripple_style(age_ms: int, lifetime_ms: int = 450, max_radius: int = 42) -> tuple[int, float] | None:
    if age_ms < 0 or age_ms > lifetime_ms:
        return None
    progress = age_ms / lifetime_ms
    radius = int(6 + (max_radius - 6) * progress)
    opacity = round(1.0 - progress, 3)
    return radius, opacity


# 📌 仮想キーコードから表示名への対応（主要キー）
VK_NAMES: dict[int, str] = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x10: "Shift",
    0x11: "Ctrl",
    0x12: "Alt",
    0x1B: "Esc",
    0x20: "Space",
    0x25: "←",
    0x26: "↑",
    0x27: "→",
    0x28: "↓",
    0x2E: "Delete",
}


# 💡 キー入力を表示文字列へ整形する（パスワード欄やマスク時は隠す）
def format_key_display(
    vk_code: int,
    *,
    is_password_field: bool = False,
    mask_enabled: bool = False,
) -> str:
    if is_password_field:
        return "●"
    if vk_code in VK_NAMES:
        return VK_NAMES[vk_code]
    if 0x30 <= vk_code <= 0x39 or 0x41 <= vk_code <= 0x5A:
        char = chr(vk_code)
        return "●" if mask_enabled else char
    if 0x70 <= vk_code <= 0x7B:
        return f"F{vk_code - 0x6F}"
    return f"VK{vk_code:02X}"


# 💡 直近のキー表示履歴を最大件数で切り詰める
def push_key_history(history: list[str], item: str, limit: int = 12) -> list[str]:
    return (history + [item])[-limit:]
