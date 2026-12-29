import unittest

from crazy_functions.pdf_fns.breakdown_txt import cut, force_breakdown


class TestTextBreakdown(unittest.TestCase):
    def test_long_line_without_sentence_breaks(self):
        text = "一段没有句号的长文本" * 1600
        limit = 1024
        calls = 0

        def count_tokens(prefix):
            nonlocal calls
            calls += 1
            return len(prefix)

        parts = cut(
            limit, count_tokens, text, must_break_at_empty_line=False, break_anyway=True
        )

        self.assertEqual("".join(parts), text)
        self.assertTrue(all(0 < len(part) <= limit for part in parts))
        # 检查分词次数，避免测试依赖机器的运行速度。
        self.assertLess(calls, 32 * len(parts))

    def test_single_character_token_limit(self):
        self.assertEqual(force_breakdown("甲乙", 1, len), ("甲", "乙"))
        with self.assertRaises(ValueError):
            force_breakdown("甲乙", 1, lambda text: 2 * len(text))
