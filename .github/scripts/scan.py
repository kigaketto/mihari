# 📌 秘密情報とブランド表記の混入スキャン（検出値はログへ出さず、場所と種別のみ表示する）
import pathlib
import re
import subprocess
import sys

# 🔐 検出対象の語は分割して書き、このファイル自体が検出されないようにする
BRAND_WORDS = ["ma" + "bu", "\u307e" + "\u3076"]
PATTERNS = [
    ("秘密鍵", re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE" + r" KEY-----")),
    ("AWSアクセスキーらしき文字列", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHubトークンらしき文字列", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Slackトークンらしき文字列", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Discordトークンらしき文字列", re.compile(r"\b[MN][A-Za-z0-9_-]{23,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b")),
]
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".exe", ".apk", ".zip", ".pdf", ".keystore"}
SENSITIVE_SUFFIXES = (".keystore", ".jks", ".pem", ".key")


def tracked_files():
    # 💡 管理対象ファイルだけを見る（生成物や未追跡ファイルは対象外）
    out = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def is_sensitive_name(path):
    name = pathlib.PurePosixPath(path).name.lower()
    if name == ".env" or (name.startswith(".env.") and not name.endswith((".example", ".sample", ".template"))):
        return True
    if name.endswith(SENSITIVE_SUFFIXES) or name.startswith("id_rsa") or name.startswith("id_ed25519"):
        return True
    return False


def main():
    # 💡 Windowsの既定コードページでも日本語を表示できるようにする
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    findings = []
    for rel in tracked_files():
        if is_sensitive_name(rel):
            findings.append((rel, 0, "秘密ファイル名"))
            continue
        p = pathlib.Path(rel)
        if p.suffix.lower() in BINARY_SUFFIXES or not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            lowered = line.lower()
            if any(word in lowered or word in line for word in BRAND_WORDS):
                findings.append((rel, lineno, "ブランド表記"))
            for kind, pattern in PATTERNS:
                if pattern.search(line):
                    findings.append((rel, lineno, kind))
    for rel, lineno, kind in findings:
        print(f"{rel}:{lineno}: {kind}")
    if findings:
        print(f"::error::混入スキャンで{len(findings)}件検出しました（値は表示しません）")
        return 1
    print("混入スキャン: 検出なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
