"""服務版的 http_get：不讓使用者透過伺服器連到內部網路（SSRF）。

命令列版的 harness.py 只能抓 AGENT_ALLOWED_URLS 列出的網址；
網頁版開放所有公開的網址，但不允許連到內部網路。
"""

import ipaddress
import socket

import requests
from urllib3.util import parse_url

import harness


def guard_public_url(args):
    """可以執行就回傳 None；要拒絕就回傳原因。"""
    if not args["url"].startswith(("http://", "https://")):
        return "only http:// and https:// URLs are allowed"
    try:
        # 用 requests 自己的規則解析，檢查的主機才會和實際連線的主機一致
        host = parse_url(requests.Request("GET", args["url"]).prepare().url).host.strip("[]")
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except socket.gaierror:
        return "cannot resolve the host"  # 無法確認是不是公開位址，所以不放行
    except (ValueError, OSError, AttributeError) as exc:
        return f"invalid URL: {exc}"
    if not addresses or not all(ipaddress.ip_address(address.split("%")[0]).is_global for address in addresses):
        return f"only public addresses are allowed: {host}"
    return None


def http_get(url):
    """不自動跟隨轉址，否則公開網址可以轉進內部網路；把目的地告訴模型，由它再要求一次。"""
    resp = requests.get(url, timeout=harness.TOOL_TIMEOUT, allow_redirects=False)
    result = {"url": url, **harness.read_page(resp)}
    if resp.is_redirect:
        result["redirect_to"] = requests.compat.urljoin(url, resp.headers["Location"])[:300]
    return result


def install():
    tool = harness.TOOLS["http_get"]
    tool.update(guard=guard_public_url, handler=http_get)
    tool["schema"]["function"]["description"] = (
        "Fetch one public URL over HTTP GET. Return the status code and the start of the page text."
    )
