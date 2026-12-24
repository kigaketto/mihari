# 📌 コピペ事故番人のテスト
"""検出正規表現とマスク表示、元の値を保持しないことを確認する。"""

import unittest

from kigaketto_mihari.logic import clipboard_guard


# 📌 検出テスト
class ScanTextTest(unittest.TestCase):
    # 💡 メールアドレスを検出してマスクする
    def test_email_detected_and_masked(self) -> None:
        findings = clipboard_guard.scan_text("連絡先は taro@example.com です")
        self.assertEqual([f.kind for f in findings], ["メールアドレス"])
        self.assertNotIn("taro@example.com", findings[0].masked)

    # 💡 GitHubトークンを検出し、元の値を結果に残さない
    def test_github_token_not_stored(self) -> None:
        token = "ghp_" + "A" * 36
        findings = clipboard_guard.scan_text(f"token: {token}")
        self.assertEqual(findings[0].kind, "GitHubトークン")
        self.assertNotIn(token, repr(findings))
        self.assertNotIn(token, clipboard_guard.warning_message(findings))

    # 💡 パスワード代入を検出する
    def test_password_assignment(self) -> None:
        findings = clipboard_guard.scan_text("password=hunter2secret")
        self.assertEqual(findings[0].kind, "パスワード代入")
        self.assertNotIn("hunter2secret", repr(findings))

    # 💡 IPv4アドレスを検出する
    def test_ipv4(self) -> None:
        findings = clipboard_guard.scan_text("サーバーは 192.168.1.10 です")
        self.assertEqual([f.kind for f in findings], ["IPv4アドレス"])

    # 💡 無害な文章では検出しない
    def test_clean_text(self) -> None:
        self.assertEqual(clipboard_guard.scan_text("今日はいい天気です"), [])

    # 💡 短い値は全てマスクする
    def test_mask_short(self) -> None:
        self.assertEqual(clipboard_guard.mask_value("ab"), "●●")

    # 💡 フィンガープリントは値を含まず、同じ入力で一致する
    def test_fingerprint(self) -> None:
        first = clipboard_guard.content_fingerprint("secret-value")
        second = clipboard_guard.content_fingerprint("secret-value")
        self.assertEqual(first, second)
        self.assertNotIn("secret-value", first)


if __name__ == "__main__":
    unittest.main()
