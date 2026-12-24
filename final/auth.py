"""認證：密碼雜湊與 JWT。

JWT 有三段：header.payload.signature。前兩段只是 base64url，任何人都讀得到；
第三段是用伺服器的密鑰算出來的簽名，用來發現內容被改過。

把使用者升為管理員（在 repo 根目錄執行）：
  final/.venv/bin/python -m final.auth 使用者名稱
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import time

from final import database

SECRET = os.environ.get("APP_SECRET", "")
TOKEN_SECONDS = 2 * 60 * 60


class AuthError(Exception):
    """無法證明使用者是誰，對應 401。"""


# ---- 密碼：只存雜湊，不存原文 ----
def hash_password(password, salt=None):
    """同一個密碼配上不同的 salt，雜湊就不同；scrypt 故意算得慢，讓暴力猜測變貴。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1)
    return f"{salt}${digest.hex()}"


NO_SUCH_USER = hash_password(secrets.token_hex(16))


def login(username, password):
    """帳號密碼正確就回傳 token。帳號不存在與密碼錯誤，回應完全相同。"""
    user = database.find_user(username)
    # 帳號不存在時也照樣算一次雜湊，才不能從回應時間猜出哪些帳號存在
    stored = user["password_hash"] if user else NO_SUCH_USER
    salt = stored.split("$")[0]
    if not hmac.compare_digest(hash_password(password, salt), stored) or not user:
        raise AuthError("帳號或密碼錯誤")
    return issue_token(user["id"])


# ---- JWT ----
def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def sign(text):
    return b64url(hmac.new(SECRET.encode(), text.encode(), hashlib.sha256).digest())


def issue_token(user_id, seconds=TOKEN_SECONDS):
    now = int(time.time())
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64url(json.dumps({"sub": str(user_id), "iat": now, "exp": now + seconds}).encode())
    return f"{header}.{payload}.{sign(f'{header}.{payload}')}"


def verify_token(token):
    """依序檢查格式、簽名、期限、使用者是否還在，回傳資料庫裡的使用者。"""
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthError("token 格式錯誤")
    header, payload, signature = parts
    # compare_digest 比對的時間固定，不會洩漏猜對了幾個字
    if not hmac.compare_digest(sign(f"{header}.{payload}").encode(), signature.encode()):
        raise AuthError("token 簽名錯誤")
    # 簽名正確，代表內容是我們自己寫的，可以放心解開
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if time.time() >= claims["exp"]:
        raise AuthError("token 已過期")
    # 角色不放在 token 裡，每次都查資料庫，所以改了權限立刻生效
    user = database.get_user(int(claims["sub"]))
    if user is None:
        raise AuthError("使用者不存在")
    return user


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法：python -m final.auth 使用者名稱")
    database.init_schema()
    if not database.make_admin(sys.argv[1]):
        raise SystemExit(f"找不到使用者：{sys.argv[1]}")
    print(f"{sys.argv[1]} 現在是管理員")
