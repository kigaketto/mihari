# 📌 状態復元・自動起動・プロファイルのテスト
"""状態ファイル、バックアップ、プロファイルの往復を確認する。"""

import tempfile
import unittest
from pathlib import Path

from kigaketto_mihari.logic import autostart, profiles, safe_mode
from kigaketto_mihari.logic.platform_guard import (
    WindowsOnlyError,
    is_windows,
    require_windows,
    windows_only_message,
)


# 📌 セーフモード状態テスト
class SafeModeStateTest(unittest.TestCase):
    # 💡 状態ファイルの保存と読込が往復する
    def test_state_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state = safe_mode.SafeModeState(previous_hide_icons=0, started_at="2026-01-01")
            safe_mode.save_state(path, state)
            self.assertEqual(safe_mode.load_state(path), state)

    # 💡 値が無かった場合は復元時に削除（None）になる
    def test_restore_none(self) -> None:
        state = safe_mode.SafeModeState(previous_hide_icons=None, started_at="")
        self.assertIsNone(safe_mode.restore_value(state))
        self.assertEqual(safe_mode.enable_value(), 1)

    # 💡 状態ファイルが無ければ None
    def test_missing_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(safe_mode.load_state(Path(tmp) / "none.json"))


# 📌 自動起動バックアップテスト
class AutostartTest(unittest.TestCase):
    # 💡 バックアップJSONが往復する
    def test_backup_roundtrip(self) -> None:
        entries = [
            autostart.AutostartEntry(
                name="SampleApp",
                command=r"C:\Apps\sample.exe",
                source="registry",
                location=r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run",
            )
        ]
        restored = autostart.entries_from_backup_json(
            autostart.entries_to_backup_json(entries)
        )
        self.assertEqual(restored, entries)

    # 💡 システム系は無効化対象外
    def test_protected_entry(self) -> None:
        entry = autostart.AutostartEntry(
            name="SecurityHealth", command="", source="registry", location=""
        )
        self.assertFalse(autostart.is_safe_to_disable(entry))


# 📌 プロファイルテスト
class ProfileTest(unittest.TestCase):
    # 💡 URLはブラウザで開くコマンドになる
    def test_url_command(self) -> None:
        profile = profiles.AppProfile(name="仕事", browser="browser.exe")
        self.assertEqual(
            profiles.build_open_command(profile, "https://example.com"),
            ["browser.exe", "https://example.com"],
        )

    # 💡 拡張子に対応アプリがあればそのコマンドになる
    def test_file_command(self) -> None:
        profile = profiles.AppProfile(
            name="創作", associations={".png": "paint.exe"}
        )
        self.assertEqual(
            profiles.build_open_command(profile, "C:/pics/a.PNG"),
            ["paint.exe", "C:/pics/a.PNG"],
        )

    # 💡 未設定なら None
    def test_unconfigured(self) -> None:
        profile = profiles.AppProfile(name="空")
        self.assertIsNone(profiles.build_open_command(profile, "a.pdf"))
        self.assertIsNone(profiles.build_open_command(profile, "https://example.com"))

    # 💡 プロファイルJSONが往復し、拡張子が正規化される
    def test_profiles_roundtrip(self) -> None:
        original = [
            profiles.AppProfile(
                name="仕事", browser="b.exe", associations={".pdf": "reader.exe"}
            )
        ]
        restored = profiles.profiles_from_json(profiles.profiles_to_json(original))
        self.assertEqual(restored, original)


# 📌 プラットフォーム判定テスト
class PlatformGuardTest(unittest.TestCase):
    # 💡 Windows判定
    def test_is_windows(self) -> None:
        self.assertTrue(is_windows("win32"))
        self.assertFalse(is_windows("linux"))

    # 💡 非Windowsでは日本語メッセージ付きで止まる
    def test_require_windows(self) -> None:
        with self.assertRaises(WindowsOnlyError):
            require_windows("テスト機能", platform="linux")
        require_windows("テスト機能", platform="win32")
        self.assertIn("Windows専用", windows_only_message("テスト機能"))


if __name__ == "__main__":
    unittest.main()
