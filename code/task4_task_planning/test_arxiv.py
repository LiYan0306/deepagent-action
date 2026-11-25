"""离线单元测试：验证日期过滤、去重、空结果、查询参数；不调用网络或 LLM。"""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from arxiv_search import parse_feed, search_arxiv

START = datetime(2026, 11, 1, tzinfo=timezone.utc)
END = datetime(2026, 11, 25, tzinfo=timezone.utc)


def entry(id_, date):
    return f"""<entry><id>http://arxiv.org/abs/{id_}</id><published>{date}T00:00:00Z</published>
    <title>Test Paper</title><summary>Test abstract, not actual research.</summary></entry>"""


def feed(*entries):
    return ('<feed xmlns="http://www.w3.org/2005/Atom">' + ''.join(entries) + '</feed>').encode()


class ArxivTests(unittest.TestCase):
    def test_filter_and_deduplicate(self):
        xml = feed(entry("2611.01234v1", "2026-11-02"), entry("2611.01234v2", "2026-11-02"),
                   entry("2610.01234v1", "2026-10-20"))
        result = parse_feed(xml, START, END)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["url"], "https://arxiv.org/abs/2611.01234")

    def test_empty(self):
        self.assertEqual(parse_feed(feed(), START, END), [])

    @patch("arxiv_search.requests.get")
    def test_query(self, get):
        get.return_value.content = feed(entry("2611.01234v1", "2026-11-02"))
        self.assertEqual(len(search_arxiv(START, END, 4)), 1)
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["sortBy"], "submittedDate")
        self.assertIn("submittedDate:[202611010000 TO 202611250000]", params["search_query"])
        get.return_value.raise_for_status.assert_called_once()

    def test_invalid_xml(self):
        with self.assertRaises(Exception):
            parse_feed(b"<html>bad gateway</html>", START, END)


if __name__ == "__main__":
    unittest.main()
