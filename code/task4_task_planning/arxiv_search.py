"""真实 arXiv 检索：仅取近期论文元数据与摘要，不需要额外搜索 API Key。"""
from datetime import datetime, timedelta, timezone  # 使用 UTC 时间过滤首次提交日期
import re  # 校验 arXiv 编号
from xml.etree import ElementTree as ET  # 解析 Atom XML

import requests  # HTTP 客户端，网络异常会交给 ToolRetryMiddleware

API = "https://export.arxiv.org/api/query"  # 固定可信入口，不允许模型指定任意 URL
NS = {"a": "http://www.w3.org/2005/Atom"}  # Atom XML 命名空间
TOPIC = '(ti:"multimodal" OR ti:"vision-language" OR ti:"vision language") AND (cat:cs.CV OR cat:cs.CL OR cat:cs.AI OR cat:cs.LG)'


def parse_feed(xml: bytes, start: datetime, end: datetime) -> list[dict]:
    """解析论文，过滤无效记录与时间窗口外的结果；不生成模拟数据。"""
    feed = ET.fromstring(xml)  # 无效 XML 会直接报错
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("arXiv 未返回 Atom feed")
    papers = {}  # 以 arXiv 基础 ID 去重（同一论文不同版本不重复计数）
    for entry in feed.findall("a:entry", NS):
        def text(tag: str) -> str:
            return " ".join(entry.findtext(f"a:{tag}", "", NS).split())  # 清理 XML 多余空白

        url = text("id")  # API 返回的论文链接
        if "/api/errors" in url:
            raise RuntimeError(f"arXiv API 返回错误：{text('summary')}")
        match = re.fullmatch(r"https?://arxiv\.org/abs/(\d{4}\.\d{4,5})(v\d+)?", url)
        if not match:
            continue  # 只接受现代 arXiv 编号及官方论文链接
        paper_id = match.group(1)
        published = datetime.fromisoformat(text("published").replace("Z", "+00:00"))
        if not start <= published <= end:
            continue  # 再次程序校验日期，不仅依赖远端搜索条件
        title, abstract = text("title"), text("summary")
        if not title or not abstract:
            continue
        papers[paper_id] = {
            "id": paper_id, "title": title, "published": published.date().isoformat(),
            "url": f"https://arxiv.org/abs/{paper_id}", "abstract": abstract,
        }
    return sorted(papers.values(), key=lambda p: (p["published"], p["id"]), reverse=True)


def search_arxiv(start: datetime, end: datetime, limit: int) -> list[dict]:
    """按运行时窗口真实搜索，按首次提交日期排序，不静默扩大范围。"""
    if not 1 <= limit <= 10 or start > end:
        raise ValueError("limit 必须在 1~10 之间，且时间窗口有效")
    date_filter = f"submittedDate:[{start:%Y%m%d%H%M} TO {end:%Y%m%d%H%M}]"
    response = requests.get(
        API,
        params={"search_query": f"({TOPIC}) AND {date_filter}", "start": 0,
                "max_results": limit, "sortBy": "submittedDate", "sortOrder": "descending"},
        headers={"User-Agent": "Task4-Educational-Research/1.0"},
        timeout=(10, 40),  # 连接与读取超时，防止无限等待
    )
    response.raise_for_status()  # 429、503 等不是成功数据，禁止吞掉异常
    return parse_feed(response.content, start, end)[:limit]


def date_window(days: int) -> tuple[datetime, datetime]:
    """以执行当天 UTC 时间计算滚动窗口。"""
    if not 1 <= days <= 365:
        raise ValueError("days 必须在 1~365 之间")
    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    return end - timedelta(days=days), end


def retry_search_error(error: Exception) -> bool:
    """只重试超时、连接失败和部分 5xx；429 留给人工按服务提示处理。"""
    return isinstance(error, (requests.Timeout, requests.ConnectionError)) or (
        isinstance(error, requests.HTTPError) and error.response is not None
        and error.response.status_code in {500, 502, 503, 504}
    )
