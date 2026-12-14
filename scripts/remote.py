"""Small HTTPS transport. Requests use no retries or redirects. Never print server bodies."""

import http.client
import json
import urllib.error
import urllib.request

from common import require


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def http_error(code):
    reason = {400: "核对模型、输入字段和尺寸", 401: "核对本进程的密钥及地域",
              403: "核对账号权限、地域或链接有效期", 404: "核对根地址和接口路径",
              429: "核对限流和配额，不自动重发"}.get(code, "请检查服务状态和任务记录")
    return ValueError(f"HTTP {code} · {reason}")


def exchange(url, *, key=None, body=None, extra=None, dest=None):
    """Only API requests get a credential. Media downloads never receive it."""
    require(url.startswith("https://"), "远程请求必须使用 HTTPS")
    require(dest is None or (key is None and body is None and not extra), "下载不能携带服务凭据")
    headers = dict(extra or {})
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, allow_nan=False).encode("utf-8")
    if key:
        headers["Authorization"] = "Bearer " + key
    try:
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as response:
            if dest is not None:
                total = 0
                with dest.open("xb") as f:
                    while chunk := response.read(1024 * 1024):
                        total += len(chunk)
                        if total > 1024**3:
                            raise ValueError()
                        f.write(chunk)
                if response.headers.get("Content-Length") is not None:
                    if total != int(response.headers["Content-Length"]):
                        raise ValueError()
                return
            data = response.read(8 * 1024**2 + 1)
            if len(data) > 8 * 1024**2:
                raise ValueError()
            value = json.loads(data)
            if not isinstance(value, dict):
                raise ValueError()
            return value
    except urllib.error.HTTPError as exc:
        raise http_error(exc.code) from None
    except (OSError, http.client.HTTPException, ValueError, UnicodeError):
        raise ValueError("网络或响应异常。检查域名、超时、下载大小和响应格式，不自动重试") from None
