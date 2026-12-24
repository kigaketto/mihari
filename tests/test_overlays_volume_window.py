# 📌 オーバーレイ・音量・ウィンドウロジックのテスト
"""整形、マスク、波紋計算、変換を確認する。"""

import unittest

from kigaketto_mihari.logic import overlays, volume, window_logic


# 📌 オーバーレイテスト
class OverlayTest(unittest.TestCase):
    # 💡 CapsLock/IME表示を整形できる
    def test_format_lock_state(self) -> None:
        self.assertIn("CapsLock: ON", overlays.format_lock_state(True, True))
        self.assertIn("IME: 英数入力", overlays.format_lock_state(False, False))
        self.assertIn("IME: 不明", overlays.format_lock_state(False, None))

    # 💡 波紋は寿命内で半径が増え、寿命後は None
    def test_ripple_style(self) -> None:
        start = overlays.ripple_style(0)
        middle = overlays.ripple_style(225)
        self.assertIsNotNone(start)
        self.assertIsNotNone(middle)
        assert start is not None and middle is not None
        self.assertLess(start[0], middle[0])
        self.assertIsNone(overlays.ripple_style(9999))

    # 💡 パスワード欄ではキーを隠す
    def test_key_mask_password_field(self) -> None:
        self.assertEqual(
            overlays.format_key_display(0x41, is_password_field=True), "●"
        )

    # 💡 マスク有効時は英数字を隠し、特殊キーは表示する
    def test_key_mask_toggle(self) -> None:
        self.assertEqual(overlays.format_key_display(0x41, mask_enabled=True), "●")
        self.assertEqual(overlays.format_key_display(0x41), "A")
        self.assertEqual(overlays.format_key_display(0x0D, mask_enabled=True), "Enter")
        self.assertEqual(overlays.format_key_display(0x70), "F1")

    # 💡 キー履歴は上限で切り詰める
    def test_key_history_limit(self) -> None:
        history: list[str] = []
        for index in range(20):
            history = overlays.push_key_history(history, str(index), limit=5)
        self.assertEqual(history, ["15", "16", "17", "18", "19"])


# 📌 音量テスト
class VolumeTest(unittest.TestCase):
    # 💡 音量パーセントを丸める
    def test_clamp(self) -> None:
        self.assertEqual(volume.clamp_volume_percent(-5), 0)
        self.assertEqual(volume.clamp_volume_percent(150), 100)
        self.assertEqual(volume.clamp_volume_percent(50), 50)

    # 💡 音量操作キー対応
    def test_volume_key(self) -> None:
        self.assertEqual(volume.volume_key_for("up"), volume.VK_VOLUME_UP)
        with self.assertRaises(ValueError):
            volume.volume_key_for("unknown")


# 📌 ウィンドウロジックテスト
class WindowLogicTest(unittest.TestCase):
    # 💡 タイトル無しと自分自身を除外する
    def test_filter_windows(self) -> None:
        windows = [
            window_logic.WindowInfo(handle=1, title="メモ帳"),
            window_logic.WindowInfo(handle=2, title=""),
            window_logic.WindowInfo(handle=3, title="自分"),
            window_logic.WindowInfo(handle=1, title="重複"),
        ]
        filtered = window_logic.filter_windows(windows, own_title="自分")
        self.assertEqual([w.title for w in filtered], ["メモ帳"])

    # 💡 不透明度からアルファ値へ変換する
    def test_opacity_to_alpha(self) -> None:
        self.assertEqual(window_logic.opacity_percent_to_alpha(100), 255)
        self.assertEqual(window_logic.opacity_percent_to_alpha(0), 26)
        self.assertEqual(window_logic.opacity_percent_to_alpha(50), 128)


if __name__ == "__main__":
    unittest.main()
