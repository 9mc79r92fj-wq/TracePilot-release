"""只读部署健康检查（用于发布前/后门禁，绝不修改线上数据）。

检查项：
1. ``/api/health`` 200 且返回 status=ok；
2. ``/api/v2/status`` 200：真实 API 公开开关关闭、预算 fail-closed、Benchmark 与 Judge 归档可用；
3. ``/api/interop/queryforge/schema`` 200（协议入口可用）；
4. 前端入口 200 且包含前端 bundle 引用。

用法::

    # 公开形态（匿名可达）
    python scripts/verify_public_deploy.py
    python scripts/verify_public_deploy.py --base https://luis123xi394-tracepilot.ms.show --json

    # 私有形态（创空间仅本人可见）：使用 API 直连域 + 本人 ModelScope 令牌
    $env:MODELSCOPE_TOKEN = "<令牌>"
    python scripts/verify_public_deploy.py --base https://studio-luis123xi394-tracepilot.api-inference.modelscope.net

退出码：0 = 全部通过；1 = 存在失败。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

DEFAULT_BASE = "https://luis123xi394-tracepilot.ms.show"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _request(url: str, timeout: float = 30.0, token: str | None = None) -> tuple[int, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.read()


def _json(url: str, token: str | None = None) -> tuple[int, dict[str, Any]]:
    status, body = _request(url, token=token)
    return status, json.loads(body.decode("utf-8"))


def check(base: str, token: str | None = None) -> list[dict[str, Any]]:
    base = base.rstrip("/")
    checks: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    try:
        status, health = _json(base + "/api/health", token=token)
        record(
            "GET /api/health",
            status == 200 and health.get("status") == "ok",
            f"http={status} trace_count={health.get('trace_count')}",
        )
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        record("GET /api/health", False, f"{type(exc).__name__}: {exc}")

    try:
        status, v2 = _json(base + "/api/v2/status", token=token)
        real_api = v2.get("real_api") or {}
        budget = v2.get("budget") or {}
        benchmark = v2.get("benchmark") or {}
        judge = v2.get("judge_calibration") or {}
        record(
            "GET /api/v2/status",
            status == 200 and benchmark.get("available") is True,
            f"http={status} benchmark={benchmark.get('available')} cases={benchmark.get('case_count')}",
        )
        record(
            "公开空间真实 API 关闭",
            real_api.get("available") is False and real_api.get("public_real_enabled") is False,
            f"available={real_api.get('available')} public={real_api.get('public_real_enabled')}",
        )
        record(
            "真实调用预算 fail-closed",
            budget.get("enabled") is False and int(budget.get("total_calls_limit") or 0) == 0,
            f"enabled={budget.get('enabled')} limit={budget.get('total_calls_limit')}",
        )
        record(
            "Judge 校准归档可用",
            judge.get("available") is True,
            f"available={judge.get('available')}",
        )
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        record("GET /api/v2/status", False, f"{type(exc).__name__}: {exc}")

    try:
        status, schema = _json(base + "/api/interop/queryforge/schema", token=token)
        record(
            "GET /api/interop/queryforge/schema",
            status == 200 and schema.get("protocol_version") == "1.0",
            f"http={status} protocol={schema.get('protocol_version')}",
        )
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        record("GET /api/interop/queryforge/schema", False, f"{type(exc).__name__}: {exc}")

    try:
        # 用 /index.html 而非 /：私有创空间的直连域会把浏览器式导航重定向到创空间壳页。
        status, body = _request(base + "/index.html", token=token)
        html = body.decode("utf-8", errors="ignore")
        record(
            "GET /index.html（前端入口）",
            status == 200 and ("/assets/" in html or "id=\"app\"" in html),
            f"http={status} bytes={len(body)}",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        record("GET /index.html（前端入口）", False, f"{type(exc).__name__}: {exc}")
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TracePilot 部署只读健康检查")
    parser.add_argument("--base", default=DEFAULT_BASE, help="基地址（私有形态用 API 直连域）")
    parser.add_argument(
        "--token-env",
        default="MODELSCOPE_TOKEN",
        help="从该环境变量读取 ModelScope 令牌（私有形态必需；不落盘、不打印）",
    )
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    token = (os.environ.get(args.token_env) or "").strip() or None
    checks = check(args.base, token=token)
    ok = all(item["ok"] for item in checks)
    if args.json:
        print(json.dumps({"ok": ok, "base": args.base, "checks": checks}, ensure_ascii=False, indent=2))
    else:
        print(f"部署检查：{args.base}（token={'已提供' if token else '未提供'}）")
        for item in checks:
            print(f"  {'PASS' if item['ok'] else 'FAIL'}  {item['name']}: {item['detail']}")
        print("结果：全部通过" if ok else "结果：存在失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
