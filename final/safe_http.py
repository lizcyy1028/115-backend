"""服務版的 http_get：不讓使用者透過伺服器連到內部網路（SSRF）。

終端機版的 harness.py 是自己用，可以抓任何網址；
變成服務之後，別人也能送任務，所以只允許公開的網址。
"""

import ipaddress
import socket

import requests
from urllib3.util import parse_url

import harness


def guard_public_url(args):
    """可以執行就回傳 None；要拒絕就回傳原因。"""
    reason = harness.guard_url(args)
    if reason:
        return reason
    try:
        # 用 requests 自己的規則解析，檢查的主機才會和實際連線的主機一致
        host = parse_url(requests.Request("GET", args["url"]).prepare().url).host.strip("[]")
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except socket.gaierror:
        return None  # 查不到這個主機，交給 http_get 回報連線失敗
    except (ValueError, OSError, AttributeError) as exc:
        return f"invalid URL: {exc}"
    if not all(ipaddress.ip_address(address.split("%")[0]).is_global for address in addresses):
        return f"only public addresses are allowed: {host}"
    return None


def http_get(url):
    """不自動跟隨轉址，否則公開網址可以轉進內部網路；把目的地告訴模型，由它再要求一次。"""
    resp = requests.get(url, timeout=harness.TOOL_TIMEOUT, allow_redirects=False)
    result = {"url": url, "status_code": resp.status_code, "body_summary": resp.text[:300]}
    if resp.is_redirect:
        result["redirect_to"] = requests.compat.urljoin(url, resp.headers["Location"])[:300]
    return result


def install():
    harness.TOOLS["http_get"].update(guard=guard_public_url, handler=http_get)
