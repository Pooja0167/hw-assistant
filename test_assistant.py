import unittest
import assistant, tools

DMI = """Handle 0x0001, DMI type 16, 23 bytes
Physical Memory Array
\tMaximum Capacity: 64 GB

Handle 0x0002, DMI type 17, 92 bytes
Memory Device
\tSize: 16 GB
\tLocator: DIMM A

Handle 0x0003, DMI type 17, 92 bytes
Memory Device
\tSize: No Module Installed
\tLocator: DIMM B
"""

class Tests(unittest.TestCase):
    def test_memory_parsing(self):
        r = tools.parse_dmidecode(DMI)
        self.assertEqual((r["total_slots"], r["free_slots"]), (2, 1))
        self.assertEqual((r["installed_gb"], r["board_max_gb"]), (16, 64))

    def test_tool_loop_rejects_unknown_tool(self):
        replies = iter([
            {"role": "assistant", "tool_calls": [{"function": {"name": "rm_rf"}}]},
            {"role": "assistant", "content": "I don't know."}])
        history = []
        text, used = assistant.answer(history, "hi", llm=lambda h: next(replies))
        self.assertEqual(used, [])
        self.assertIn("unknown tool", history[2]["content"])

if __name__ == "__main__":
    unittest.main()
