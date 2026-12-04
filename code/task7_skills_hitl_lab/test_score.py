"""纯算法测试，不依赖模型、LangChain 或网络。"""
import importlib.util
from itertools import product
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("score", Path(__file__).parent / "skills/paper-review/scripts/score.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ScoreTest(unittest.TestCase):
    def test_all_16_combinations(self):
        for values in product([False, True], repeat=4):
            with self.subTest(values=values):
                result = module.score(*values)
                self.assertEqual(result["confirmed"], sum(values))
                self.assertEqual(result["total"], 4)
                self.assertEqual(len(result["unconfirmed"]), 4 - sum(values))

    def test_reject_non_boolean(self):
        for bad in (1, "true", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                module.score(bad, False, False, False)


if __name__ == "__main__":
    unittest.main()
