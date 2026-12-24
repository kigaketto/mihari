# 📌 コピペ事故番人の検出ロジック
"""クリップボード文字列から秘密情報らしきものを検出する。

安全設計: 検出結果には元の値を一切保持せず、マスク済み表示だけを返す。
呼び出し側もログへ元の値を書かないこと。
"""

import hashlib
import re
from dataclasses import dataclass


# 📌 検出結果（元の値は保持しない）
@dataclass(frozen=True)
class Finding:
    kind: str
    masked: str
    start: int
    end: int


# 💡 値をマスクする（先頭2文字と末尾2文字だけ残す）
def mask_value(value: str) -> str:
    if len(value) <= 4:
        return "●" * max(len(value), 1)
    return f"{value[:2]}{'●' * min(len(value) - 4, 12)}{value[-2:]}"


# 📌 検出パターン定義（順序は具体的なものを先に）
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # 💡 GitHubトークン
    ("GitHubトークン", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}\b")),
    # 💡 AWSアクセスキーID
    ("AWSアクセスキー", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    # 💡 JWT
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\b")),
    # 💡 Discordボットトークンらしき形式
    ("Discordトークンらしき文字列", re.compile(r"\b[A-Za-z0-9_-]{24,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b")),
    # 💡 Bearerトークン
    ("Bearerトークン", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    # 💡 パスワード代入（password=... / パスワード: ...）
    ("パスワード代入", re.compile(r"(?i)(?:password|passwd|pwd|パスワード)\s*[:=]\s*\S+")),
    # 💡 秘密鍵ヘッダー
    ("秘密鍵", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    # 💡 メールアドレス
    ("メールアドレス", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    # 💡 IPv4アドレス
    ("IPv4アドレス", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
    # 💡 IPv6アドレス（簡易）
    ("IPv6アドレス", re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){2,7}[0-9A-Fa-f]{1,4}\b")),
    # 💡 長い16進文字列（APIキーらしきもの）
    ("長い16進文字列（キーらしきもの）", re.compile(r"\b[0-9a-fA-F]{40,}\b")),
]


# 💡 文字列を走査して検出結果一覧を返す（重なりは先勝ちで除外）
def scan_text(text: str) -> list[Finding]:
    findings: list[Finding] = []
    occupied: list[tuple[int, int]] = []
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start < o_end and o_start < end for o_start, o_end in occupied):
                continue
            occupied.append((start, end))
            findings.append(
                Finding(kind=kind, masked=mask_value(match.group(0)), start=start, end=end)
            )
    findings.sort(key=lambda f: f.start)
    return findings


# 💡 クリップボード変化検知用のハッシュ（値そのものは保存しない）
def content_fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


# 💡 警告文を組み立てる（マスク済み表示のみ使う）
def warning_message(findings: list[Finding]) -> str:
    if not findings:
        return ""
    lines = ["⚠️ クリップボードに秘密情報らしきものが含まれています。", ""]
    for finding in findings:
        lines.append(f"・{finding.kind}: {finding.masked}")
    lines.append("")
    lines.append("貼り付け先をよく確認してください。元の値は記録していません。")
    return "\n".join(lines)
