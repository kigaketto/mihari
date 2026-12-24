# 📌 PC犯人探しの出力パーサ
"""netstat / tasklist / powercfg の出力を解析する純粋ロジック。"""

import csv
import io
import re
from dataclasses import dataclass


# 📌 netstat の1行分
@dataclass(frozen=True)
class NetstatEntry:
    protocol: str
    local_address: str
    local_port: int | None
    foreign_address: str
    state: str
    pid: int | None


# 📌 tasklist の1行分
@dataclass(frozen=True)
class ProcessEntry:
    image_name: str
    pid: int | None
    session_name: str
    memory_kb: int | None


# 💡 アドレス文字列からポート番号を取り出す（IPv6の [::]:80 形式にも対応）
def split_port(address: str) -> int | None:
    if ":" not in address:
        return None
    tail = address.rsplit(":", 1)[1].strip("[]")
    return int(tail) if tail.isdigit() else None


# 💡 netstat -ano の出力を解析する
def parse_netstat(output: str) -> list[NetstatEntry]:
    entries: list[NetstatEntry] = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0].upper() not in ("TCP", "UDP"):
            continue
        protocol = parts[0].upper()
        if protocol == "TCP" and len(parts) >= 5:
            local, foreign, state, pid_text = parts[1], parts[2], parts[3], parts[4]
        elif protocol == "UDP" and len(parts) >= 4:
            local, foreign, state, pid_text = parts[1], parts[2], "", parts[3]
        else:
            continue
        entries.append(
            NetstatEntry(
                protocol=protocol,
                local_address=local,
                local_port=split_port(local),
                foreign_address=foreign,
                state=state,
                pid=int(pid_text) if pid_text.isdigit() else None,
            )
        )
    return entries


# 💡 指定ポートを使っているエントリだけを返す
def find_by_port(entries: list[NetstatEntry], port: int) -> list[NetstatEntry]:
    return [e for e in entries if e.local_port == port]


# 💡 tasklist /fo csv の出力を解析する
def parse_tasklist_csv(output: str) -> list[ProcessEntry]:
    entries: list[ProcessEntry] = []
    reader = csv.reader(io.StringIO(output))
    for row in reader:
        if len(row) < 5 or not row[1].strip().isdigit():
            continue
        memory_text = re.sub(r"[^0-9]", "", row[4])
        entries.append(
            ProcessEntry(
                image_name=row[0].strip(),
                pid=int(row[1].strip()),
                session_name=row[2].strip(),
                memory_kb=int(memory_text) if memory_text else None,
            )
        )
    return entries


# 💡 PIDからプロセス名を引く
def process_name_for_pid(processes: list[ProcessEntry], pid: int | None) -> str:
    if pid is None:
        return "不明"
    for process in processes:
        if process.pid == pid:
            return process.image_name
    return "不明"


# 💡 powercfg /requests の出力をセクションごとに解析する
def parse_powercfg_requests(output: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        header = re.match(r"^([A-Z][A-Z ]*):$", line)
        if header:
            current = header.group(1).strip()
            sections.setdefault(current, [])
            continue
        if current is None:
            continue
        # 💡 「None.」「なし」は妨害なしを表すので項目に入れない
        if line in ("None.", "None", "なし", "なし。"):
            continue
        sections[current].append(line)
    return sections


# 💡 スリープ妨害があるかどうかを判定する
def has_sleep_blocker(sections: dict[str, list[str]]) -> bool:
    return any(items for items in sections.values())


# 📌 USB取り外し妨害の案内文
USB_GUIDANCE = (
    "USBメモリ等を取り外せないときは、エクスプローラーやアプリが"
    "そのドライブのファイルを開いていないか確認してください。\n"
    "・開いているフォルダやプレビューを閉じる\n"
    "・そのドライブから起動したアプリを終了する\n"
    "・「ファイルロック確認」で疑わしいファイルを開けるか試す\n"
    "無理に抜くとファイルが壊れることがあります。"
)
