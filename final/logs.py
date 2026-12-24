"""結構化 log：一行一筆 JSON，用 request_id 把同一個請求發生的事串起來。

只記「發生了什麼」，不記任務內容、密碼、token 與金鑰。
"""

import json
import sys

from final import database


def write(event, **fields):
    record = {"time": database.now(), "event": event, **fields}
    print(json.dumps(record, ensure_ascii=False), file=sys.stderr, flush=True)
