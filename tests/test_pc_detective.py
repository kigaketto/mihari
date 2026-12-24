# 📌 PC犯人探しパーサのテスト
"""netstat / tasklist / powercfg 出力の解析を確認する。"""

import unittest

from kigaketto_mihari.logic import pc_detective

# 📌 netstatサンプル出力
NETSTAT_SAMPLE = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:8080           0.0.0.0:0              LISTENING       1234
  TCP    192.168.1.5:52341      93.184.216.34:443      ESTABLISHED     5678
  TCP    [::]:3000              [::]:0                 LISTENING       1234
  UDP    0.0.0.0:5353           *:*                                    999
"""

# 📌 tasklistサンプル出力
TASKLIST_SAMPLE = (
    '"python.exe","1234","Console","1","45,678 K"\n'
    '"chrome.exe","5678","Console","1","123,456 K"\n'
)

# 📌 powercfgサンプル出力
POWERCFG_SAMPLE = """
DISPLAY:
None.

SYSTEM:
[PROCESS] \\Device\\HarddiskVolume3\\app\\player.exe
[PROCESS] \\Device\\HarddiskVolume3\\app\\sync.exe

AWAYMODE:
None.
"""


# 📌 パーサテスト
class ParserTest(unittest.TestCase):
    # 💡 netstatを解析できる
    def test_parse_netstat(self) -> None:
        entries = pc_detective.parse_netstat(NETSTAT_SAMPLE)
        self.assertEqual(len(entries), 4)
        self.assertEqual(entries[0].local_port, 8080)
        self.assertEqual(entries[0].pid, 1234)
        self.assertEqual(entries[3].protocol, "UDP")
        self.assertEqual(entries[3].state, "")

    # 💡 IPv6形式のポートを取り出せる
    def test_ipv6_port(self) -> None:
        entries = pc_detective.parse_netstat(NETSTAT_SAMPLE)
        self.assertIn(3000, [e.local_port for e in entries])

    # 💡 ポートで絞り込める
    def test_find_by_port(self) -> None:
        entries = pc_detective.parse_netstat(NETSTAT_SAMPLE)
        found = pc_detective.find_by_port(entries, 8080)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].pid, 1234)

    # 💡 tasklist CSVを解析できる
    def test_parse_tasklist(self) -> None:
        processes = pc_detective.parse_tasklist_csv(TASKLIST_SAMPLE)
        self.assertEqual(len(processes), 2)
        self.assertEqual(processes[0].image_name, "python.exe")
        self.assertEqual(processes[0].memory_kb, 45678)

    # 💡 PIDからプロセス名を引ける
    def test_process_name(self) -> None:
        processes = pc_detective.parse_tasklist_csv(TASKLIST_SAMPLE)
        self.assertEqual(pc_detective.process_name_for_pid(processes, 5678), "chrome.exe")
        self.assertEqual(pc_detective.process_name_for_pid(processes, 42), "不明")

    # 💡 powercfgを解析し、妨害ありを判定できる
    def test_parse_powercfg(self) -> None:
        sections = pc_detective.parse_powercfg_requests(POWERCFG_SAMPLE)
        self.assertEqual(sections["DISPLAY"], [])
        self.assertEqual(len(sections["SYSTEM"]), 2)
        self.assertTrue(pc_detective.has_sleep_blocker(sections))

    # 💡 妨害なしを判定できる
    def test_no_sleep_blocker(self) -> None:
        sections = pc_detective.parse_powercfg_requests("DISPLAY:\nNone.\n\nSYSTEM:\nなし\n")
        self.assertFalse(pc_detective.has_sleep_blocker(sections))


if __name__ == "__main__":
    unittest.main()
