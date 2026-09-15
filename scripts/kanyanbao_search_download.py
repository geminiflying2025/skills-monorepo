#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import time
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote
from urllib.parse import urlencode
from urllib.parse import urlparse
from urllib.parse import unquote

import requests

BASE = "https://kanyanbao.com"
COLUMNS_URL = f"{BASE}/newreport/getNewDocColumns.json?isApp=false"
SEARCH_URL = f"{BASE}/newsadapter/report/fulltext_report_search.json"
DOWNLOAD_URL = f"{BASE}/imageserver/report/download.htm?id={{objid}}"
DEFAULT_CAPTCHA_COMMAND = (
    "/Users/macmini/Projects/skills-monorepo/skills/captcha-solver/fix_download.sh"
)
DEFAULT_REFRESH_STATE_COMMAND = (
    "/Users/macmini/Projects/skills-monorepo/scripts/kanyanbao_refresh_state.sh"
)
DEFAULT_OUTPUT_ROOT = Path("/Volumes/资产-投资研究/研报下载")
DEFAULT_SYNC_HOST = "10.168.20.10"
DEFAULT_SYNC_ACCOUNT = "chenchen"
DEFAULT_LOCAL_OUTPUT_ROOT = Path("/Volumes/ORICO/KanyanbaoReports")
DEFAULT_DOWNLOAD_CONNECT_TIMEOUT = 30.0
DEFAULT_DOWNLOAD_READ_TIMEOUT = 120.0
DEFAULT_DOWNLOAD_TOTAL_TIMEOUT = 90.0
DEFAULT_REQUEST_RETRIES = 3
DEFAULT_REQUEST_RETRY_DELAY = 2.0
DEFAULT_REQUEST_TOTAL_TIMEOUT = 75.0
DEFAULT_COLUMNS = [
    "世界经济",
    "宏观经济运行",
    "行业专题",
    "行业策略深度",
    "金融工程专题",
    "期货报告",
    "政策点评",
    "策略专题",
    "数据点评",
    "策略周报",
    "定期报告(债券)",
    "量化投资",
]

# Alias: user-facing name -> explicit column/doctypes mapping
ALIASES = {
    "世界经济": {
        "column_specs": [("宏观经济", "世界经济")],
    },
    "宏观经济运行": {
        "column_specs": [("宏观经济", "宏观经济运行")],
    },
    "行业专题": {
        "column_specs": [("行业研究", "行业专题")],
    },
    "行业策略深度": {
        "column_specs": [("行业研究", "行业策略深度")],
    },
    "金融工程专题": {
        "column_specs": [("金融工程", "金融工程专题")],
    },
    "期货报告": {
        "column_specs": [("期货报告", "期货报告")],
    },
    "政策点评": {
        "column_specs": [("宏观经济", "政策点评")],
    },
    "策略专题": {
        "column_specs": [("策略研究", "策略专题")],
    },
    "数据点评": {
        "column_specs": [("宏观经济", "数据点评")],
    },
    "策略周报": {
        "column_specs": [("策略研究", "策略周报")],
    },
    "定期报告(债券)": {
        "column_specs": [("债券研究", "定期报告")],
    },
    "量化投资": {
        "column_specs": [("金融工程", "量化投资")],
    },
}


@dataclass
class ResolvedFilters:
    column_ids: list[int]
    doctype_ids: list[int]
    found_names: list[str]
    not_found_names: list[str]


@dataclass(frozen=True)
class ColumnSpec:
    column_name: str
    doctype_name: str | None = None


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Search and download kanyanbao reports")
    p.add_argument("--keyword", default="", help="search keyword")
    p.add_argument(
        "--column",
        action="append",
        default=[],
        help="column/type filter name, can be repeated; each item also supports comma-separated names",
    )
    p.add_argument(
        "--columns",
        default="",
        help="(compat) comma-separated column/type names",
    )
    p.add_argument("--top", type=int, default=10, help="max downloadable reports")
    p.add_argument("--page-size", type=int, default=40, help="search page size")
    p.add_argument(
        "--min-pages",
        type=int,
        default=None,
        help="only include reports whose page count is at least this value",
    )

    p.add_argument("--start", default="", help="start date YYYY-MM-DD")
    p.add_argument("--end", default="", help="end date YYYY-MM-DD")
    p.add_argument(
        "--last-days",
        type=int,
        default=None,
        help="recent N days. when absent and no start/end set, defaults to 7",
    )

    p.add_argument(
        "--state-file",
        default="/tmp/kanyanbao-state-now.json",
        help="playwright storageState json path",
    )
    p.add_argument("--output-dir", default="", help="output directory")
    p.add_argument(
        "--retry-failed-manifest",
        default="",
        help="retry only failed rows from an existing download_manifest.json",
    )
    p.add_argument(
        "--force-download",
        action="store_true",
        help="force redownload even if same objid file already exists in output dir",
    )
    p.add_argument(
        "--captcha-command",
        default=DEFAULT_CAPTCHA_COMMAND,
        help="command to run when a captcha page is detected; receives CAPTCHA_URL and DOWNLOAD_URL in env",
    )
    p.add_argument(
        "--refresh-state-command",
        default=DEFAULT_REFRESH_STATE_COMMAND,
        help="command to run when login state is invalid; receives state-file path as its only argument",
    )
    p.add_argument("--dry-run", action="store_true", help="only list results without downloading")
    p.add_argument("--skip-sync", action="store_true", help="do not copy output to the network sync directory")
    return p.parse_args()


def split_list(raw: str) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,，、\n]", raw)
    return [x.strip() for x in parts if x.strip()]


def collect_column_filters(args: argparse.Namespace) -> list[str]:
    out: list[str] = []
    for part in args.column:
        out.extend(split_list(part))
    out.extend(split_list(args.columns))

    # No filters passed means "all columns" (no doccolumn/doctypes constraint).
    if not out:
        return []

    # Explicit default keyword enables the preset 10-column bundle.
    lowered = [x.lower() for x in out]
    if "default" in lowered or "defaut" in lowered:
        out = [x for x in out if x.lower() not in {"default", "defaut"}]
        out.extend(DEFAULT_COLUMNS)
    # keep order, remove duplicates
    uniq: list[str] = []
    for x in out:
        if x not in uniq:
            uniq.append(x)
    return uniq


def sanitize_filename(name: str) -> str:
    n = unquote(name or "")
    n = n.replace("*", " ")
    n = re.sub(r"[\\/:*?\"<>|]", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n[:120] if n else "未命名报告"


def resolve_date_range(args: argparse.Namespace) -> tuple[str, str, int]:
    if args.last_days is not None:
        if args.last_days < 1:
            raise ValueError("--last-days must be >= 1")
        end_d = date.today()
        start_d = end_d - timedelta(days=args.last_days - 1)
        return start_d.isoformat(), end_d.isoformat(), args.last_days

    if args.start and args.end:
        # Validate format
        _ = date.fromisoformat(args.start)
        _ = date.fromisoformat(args.end)
        return args.start, args.end, (date.fromisoformat(args.end) - date.fromisoformat(args.start)).days + 1

    if args.start or args.end:
        raise ValueError("--start and --end must be provided together")

    # Default behavior requested by user
    end_d = date.today()
    start_d = end_d - timedelta(days=6)
    return start_d.isoformat(), end_d.isoformat(), 7


def resolve_output_dir(args: argparse.Namespace, start: str, end: str) -> Path:
    if args.output_dir:
        return Path(args.output_dir)

    return get_local_output_root() / f"kanyanbao-{start}_to_{end}"


def get_local_output_root() -> Path:
    return Path(os.environ.get("KANYANBAO_LOCAL_OUTPUT_ROOT", str(DEFAULT_LOCAL_OUTPUT_ROOT))).expanduser()


def volume_root_for(path: Path) -> Path | None:
    parts = path.expanduser().parts
    if len(parts) >= 3 and parts[0] == "/" and parts[1] == "Volumes":
        return Path("/", "Volumes", parts[2])
    return None


def ensure_output_dir_available(output_dir: Path) -> None:
    volume_root = volume_root_for(output_dir)
    if volume_root is not None and not volume_root.is_dir():
        raise RuntimeError(f"local output volume not mounted: {volume_root}")
    output_dir.mkdir(parents=True, exist_ok=True)


def resolve_sync_output_dir(output_dir: Path) -> Path:
    return DEFAULT_OUTPUT_ROOT / output_dir.name


def mount_sync_volume(sync_root: Path) -> tuple[bool, str]:
    volume_root = sync_root.parent
    host = os.environ.get("KANYANBAO_SYNC_HOST", DEFAULT_SYNC_HOST)
    account = os.environ.get("KANYANBAO_SYNC_ACCOUNT", DEFAULT_SYNC_ACCOUNT)
    password = os.environ.get("KANYANBAO_SYNC_PASSWORD", "").strip()
    if not password:
        result = subprocess.run(
            ["security", "find-internet-password", "-s", host, "-a", account, "-w"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout).strip()
            return False, f"failed to load SMB password for {account}@{host}: {err or 'unknown error'}"
        password = result.stdout.strip()
    if not password:
        return False, f"missing SMB password for {account}@{host}"

    share_name = quote(volume_root.name, safe="")
    smb_url = f"smb://{quote(account, safe='')}:{quote(password, safe='')}@{host}/{share_name}"
    result = subprocess.run(
        ["osascript", "-e", f'mount volume "{smb_url}"'],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout).strip()
        return False, f"failed to mount sync volume {volume_root}: {err or 'unknown error'}"
    return True, ""


def ensure_sync_root_available(sync_root: Path) -> tuple[bool, str]:
    if sync_root.exists():
        return True, ""

    volume_root = sync_root.parent
    if not volume_root.exists():
        ok, error = mount_sync_volume(sync_root)
        if not ok:
            return False, error

    sync_root.mkdir(parents=True, exist_ok=True)
    return True, ""


def sync_output_dir(output_dir: Path, sync_dir: Path) -> tuple[bool, str]:
    ok, error = ensure_sync_root_available(DEFAULT_OUTPUT_ROOT)
    if not ok:
        return False, error

    sync_dir.mkdir(parents=True, exist_ok=True)
    for source in output_dir.iterdir():
        target = sync_dir / source.name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copy2(source, target)
    return True, ""


def load_failed_manifest_items(manifest_path: Path) -> list[dict[str, Any]]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected manifest format: {manifest_path}")
    failed = [item for item in data if isinstance(item, dict) and not item.get("ok", False)]
    return failed


def load_state_session(state_file: Path) -> requests.Session:
    if not state_file.exists():
        raise FileNotFoundError(f"state file not found: {state_file}")

    obj = json.loads(state_file.read_text(encoding="utf-8"))
    sess = requests.Session()
    for c in obj.get("cookies", []):
        sess.cookies.set(
            c["name"],
            c["value"],
            domain=c.get("domain"),
            path=c.get("path", "/"),
        )
    sess.headers.update(
        {
            "Referer": f"{BASE}/newreport/newReportSearch.htm",
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
        }
    )
    # Keep original cookie records so we can reproduce browser-like cookie selection by path.
    setattr(sess, "_kanyanbao_state_cookies", obj.get("cookies", []))
    return sess


def build_cookie_header(cookies: list[dict[str, Any]], url: str) -> str:
    parsed = urlparse(url)
    req_host = parsed.hostname or ""
    req_path = parsed.path or "/"

    chosen: dict[str, tuple[str, str]] = {}
    for c in cookies:
        domain = str(c.get("domain") or "")
        path = str(c.get("path") or "/")
        name = str(c.get("name") or "")
        value = str(c.get("value") or "")
        if not name:
            continue

        domain_ok = req_host == domain.lstrip(".") or req_host.endswith(domain)
        path_ok = req_path.startswith(path)
        if not (domain_ok and path_ok):
            continue

        current = chosen.get(name)
        if current is None or len(path) >= len(current[0]):
            chosen[name] = (path, value)

    return "; ".join(f"{name}={value}" for name, (_path, value) in chosen.items())


class ResponseHeaders(dict[str, str]):
    def __init__(self, items: dict[str, str]) -> None:
        super().__init__(items)
        self._lower = {k.lower(): v for k, v in items.items()}

    def get(self, key: str, default: Any = None) -> Any:
        return self._lower.get(key.lower(), default)


class CurlResponse:
    def __init__(self, status_code: int, headers: dict[str, str], content: bytes, url: str) -> None:
        self.status_code = status_code
        self.headers = ResponseHeaders(headers)
        self.content = content
        self.url = url

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Error for url: {self.url}", response=self)


def normalize_timeout(timeout: Any, max_time: Any = None) -> tuple[float, float]:
    if isinstance(timeout, tuple):
        connect_timeout = float(timeout[0])
        fallback_max_time = sum(float(x) for x in timeout)
    elif timeout is not None:
        connect_timeout = min(float(timeout), DEFAULT_DOWNLOAD_CONNECT_TIMEOUT)
        fallback_max_time = float(timeout)
    else:
        connect_timeout = DEFAULT_DOWNLOAD_CONNECT_TIMEOUT
        fallback_max_time = DEFAULT_DOWNLOAD_CONNECT_TIMEOUT + DEFAULT_DOWNLOAD_READ_TIMEOUT
    return connect_timeout, float(max_time if max_time is not None else fallback_max_time)


def parse_curl_headers(raw: str) -> tuple[int, dict[str, str]]:
    blocks = [block for block in raw.replace("\r\n", "\n").split("\n\n") if block.strip()]
    if not blocks:
        return 0, {}
    lines = [line for line in blocks[-1].splitlines() if line.strip()]
    status_code = 0
    if lines:
        parts = lines[0].split()
        if len(parts) >= 2 and parts[1].isdigit():
            status_code = int(parts[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()
    return status_code, headers


def state_get(session: requests.Session, url: str, **kwargs: Any) -> CurlResponse:
    headers = dict(getattr(session, "headers", {}) or {})
    headers.update(dict(kwargs.pop("headers", {}) or {}))
    params = kwargs.pop("params", None)
    timeout = kwargs.pop("timeout", None)
    max_time = kwargs.pop("max_time", None)
    if kwargs:
        raise TypeError(f"unsupported state_get kwargs: {sorted(kwargs)}")

    if params:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{urlencode(params, doseq=True)}"

    state_cookies = getattr(session, "_kanyanbao_state_cookies", [])
    cookie_header = build_cookie_header(state_cookies, url)
    if cookie_header:
        headers["Cookie"] = cookie_header

    connect_timeout, total_timeout = normalize_timeout(timeout, max_time)
    with (
        tempfile.NamedTemporaryFile() as header_file,
        tempfile.NamedTemporaryFile() as body_file,
    ):
        cmd = [
            "curl",
            "--silent",
            "--show-error",
            "--location",
            "--compressed",
            "--connect-timeout",
            f"{connect_timeout:g}",
            "--max-time",
            f"{total_timeout:g}",
            "--dump-header",
            header_file.name,
            "--output",
            body_file.name,
        ]
        for key, value in headers.items():
            cmd.extend(["--header", f"{key}:{value}" if value else f"{key}:"])
        cmd.append(url)
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                timeout=total_timeout + 5,
            )
        except subprocess.TimeoutExpired as exc:
            raise requests.Timeout(f"curl subprocess timed out after {total_timeout:g}s") from exc
        if result.returncode != 0:
            err = (result.stderr or result.stdout).strip()
            raise requests.RequestException(f"curl failed with exit code {result.returncode}: {err}")
        header_text = Path(header_file.name).read_text(encoding="iso-8859-1", errors="replace")
        content = Path(body_file.name).read_bytes()
    status_code, response_headers = parse_curl_headers(header_text)
    return CurlResponse(status_code=status_code, headers=response_headers, content=content, url=url)


def state_get_with_retries(session: requests.Session, url: str, **kwargs: Any) -> requests.Response:
    attempts = max(1, int(os.environ.get("KANYANBAO_REQUEST_RETRIES", DEFAULT_REQUEST_RETRIES)))
    delay = max(0.0, float(os.environ.get("KANYANBAO_REQUEST_RETRY_DELAY", DEFAULT_REQUEST_RETRY_DELAY)))
    total_timeout = get_request_total_timeout()
    for attempt in range(1, attempts + 1):
        try:
            kwargs["max_time"] = total_timeout
            return state_get(session, url, **kwargs)
        except requests.RequestException:
            if attempt >= attempts:
                raise
            if delay:
                time.sleep(delay)
    raise RuntimeError("unreachable request retry state")


def parse_json_response(response: requests.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        # Some login-expired responses contain raw tab characters, which breaks strict JSON parsing.
        return json.loads(response.text.replace("\t", " "))


def get_download_timeout() -> tuple[float, float]:
    connect_timeout = float(os.environ.get("KANYANBAO_DOWNLOAD_CONNECT_TIMEOUT", DEFAULT_DOWNLOAD_CONNECT_TIMEOUT))
    read_timeout = float(os.environ.get("KANYANBAO_DOWNLOAD_READ_TIMEOUT", DEFAULT_DOWNLOAD_READ_TIMEOUT))
    return connect_timeout, read_timeout


def get_download_total_timeout() -> float:
    return float(os.environ.get("KANYANBAO_DOWNLOAD_TOTAL_TIMEOUT", DEFAULT_DOWNLOAD_TOTAL_TIMEOUT))


def get_request_total_timeout() -> float:
    return float(os.environ.get("KANYANBAO_REQUEST_TOTAL_TIMEOUT", DEFAULT_REQUEST_TOTAL_TIMEOUT))


def build_captcha_url(download_url: str) -> str:
    parsed = urlparse(download_url)
    redirect_url = quote(parsed.path + (f"?{parsed.query}" if parsed.query else ""), safe="")
    return f"{BASE}/new/view/report/download_check.jsp?redirect_url={redirect_url}"


def is_captcha_page(response: requests.Response) -> bool:
    ct = (response.headers.get("content-type") or "").lower()
    if "text/html" not in ct:
        return False
    text = response.text[:5000]
    return (
        "报告下载验证" in text
        or "图形验证码" in text
        or "download_check.jsp" in text
    )


def fetch_columns(session: requests.Session) -> list[dict[str, Any]]:
    r = state_get_with_retries(session, COLUMNS_URL, timeout=60)
    r.raise_for_status()
    data = parse_json_response(r)
    if isinstance(data, dict) and data.get("check_session_status") == 0:
        raise RuntimeError(data.get("message") or "login session expired")
    if not isinstance(data, list):
        raise RuntimeError("unexpected columns response")
    return data


def validate_state_session(state_file: Path) -> tuple[bool, str]:
    try:
        session = load_state_session(state_file)
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)

    try:
        fetch_columns(session)
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
    return True, ""


def ensure_valid_state_session(state_file: Path, refresh_command: str) -> requests.Session:
    valid, reason = validate_state_session(state_file)
    if valid:
        return load_state_session(state_file)

    if not refresh_command:
        raise RuntimeError(f"login session invalid: {reason}")

    print(
        f"login state invalid, launching refresh flow: {reason}",
        file=os.sys.stderr,
        flush=True,
    )
    proc = subprocess.run(
        [refresh_command, str(state_file)],
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"refresh state command failed with exit code {proc.returncode}")

    valid, reason = validate_state_session(state_file)
    if not valid:
        raise RuntimeError(f"login session still invalid after refresh: {reason}")
    return load_state_session(state_file)


def build_name_index(columns_data: list[dict[str, Any]]) -> dict[str, list[tuple[str, int]]]:
    idx: dict[str, list[tuple[str, int]]] = {}

    def put(name: str, kind: str, idv: int) -> None:
        if not name:
            return
        idx.setdefault(name, []).append((kind, int(idv)))

    for col in columns_data:
        put(col.get("name", ""), "column", col.get("id", 0))
        for sub in col.get("subs", []) or []:
            put(sub.get("name", ""), "subcolumn", sub.get("id", 0))
            for t in sub.get("types", []) or []:
                put(t.get("name", ""), "doctype", t.get("id", 0))
        for t in col.get("types", []) or []:
            put(t.get("name", ""), "doctype", t.get("id", 0))
    return idx


def resolve_column_specs(
    specs: list[ColumnSpec],
    columns_data: list[dict[str, Any]],
) -> tuple[set[int], set[int], list[str]]:
    column_ids: set[int] = set()
    doctype_ids: set[int] = set()
    missing: list[str] = []

    columns_by_name: dict[str, dict[str, Any]] = {
        str(col.get("name") or ""): col for col in columns_data if isinstance(col, dict)
    }

    for spec in specs:
        col = columns_by_name.get(spec.column_name)
        if not col:
            missing.append(spec.column_name if spec.doctype_name is None else f"{spec.column_name}/{spec.doctype_name}")
            continue

        col_id = int(col.get("id") or 0)
        if col_id > 0:
            column_ids.add(col_id)

        if spec.doctype_name is None:
            continue

        matched = False
        for dt in col.get("types", []) or []:
            if str(dt.get("name") or "") == spec.doctype_name:
                dt_id = int(dt.get("id") or 0)
                if dt_id > 0:
                    doctype_ids.add(dt_id)
                    matched = True
                break
        if not matched:
            missing.append(f"{spec.column_name}/{spec.doctype_name}")

    return column_ids, doctype_ids, missing


def resolve_filters(
    raw_names: list[str],
    name_index: dict[str, list[tuple[str, int]]],
    columns_data: list[dict[str, Any]],
) -> ResolvedFilters:
    expanded: list[str] = []
    explicit_specs: list[tuple[str, ColumnSpec]] = []
    for n in raw_names:
        if n in ALIASES:
            for col_name, dt_name in ALIASES[n].get("column_specs", []):
                explicit_specs.append((n, ColumnSpec(column_name=col_name, doctype_name=dt_name)))
        else:
            expanded.append(n)

    column_ids: set[int] = set()
    doctype_ids: set[int] = set()
    found: list[str] = []
    not_found: list[str] = []

    if explicit_specs:
        spec_column_ids, spec_doctype_ids, missing_specs = resolve_column_specs(
            [spec for _label, spec in explicit_specs],
            columns_data,
        )
        column_ids.update(spec_column_ids)
        doctype_ids.update(spec_doctype_ids)
        missing_set = set(missing_specs)
        for label, spec in explicit_specs:
            key = spec.column_name if spec.doctype_name is None else f"{spec.column_name}/{spec.doctype_name}"
            if key in missing_set:
                not_found.append(label)
            else:
                found.append(label)

    for n in expanded:
        pairs = name_index.get(n, [])
        if not pairs:
            not_found.append(n)
            continue
        found.append(n)
        for kind, idv in pairs:
            if kind in {"column", "subcolumn"} and idv > 0:
                column_ids.add(idv)
            elif kind == "doctype" and idv > 0:
                doctype_ids.add(idv)

    return ResolvedFilters(
        column_ids=sorted(column_ids),
        doctype_ids=sorted(doctype_ids),
        found_names=sorted(set(found), key=found.index),
        not_found_names=sorted(set(not_found), key=not_found.index),
    )


def build_search_params(
    keyword: str,
    start: str,
    end: str,
    page: int,
    page_size: int,
    column_ids: list[int],
    doctype_ids: list[int],
    min_pages: int | None = None,
) -> dict[str, Any]:
    return {
        "starttime": start,
        "endtime": end,
        "page": page,
        "pageSize": page_size,
        "search": keyword,
        "notSearch": "",
        "doccolumns": ",".join(str(x) for x in column_ids),
        "doctypes": ",".join(str(x) for x in doctype_ids),
        "industrycodes": "",
        "brokers": "",
        "stkcodes": "",
        "analystIds": "",
        "searchSaveId": "",
        "pageNumStart": str(min_pages) if min_pages is not None else "",
        "mystock": "",
        "sortByPagenum": "false",
        "sortByHot": "false",
        "sortByTime": "true",
        "investrank": "",
        "industryrank": "",
        "marketOC": "false",
        "marketKCB": "false",
        "language": "",
        "clickFrom": 0,
        "hyperSearchField": "title",
        "seriesTitle": "",
        "j_captcha_response": "",
        "newsDealSpecialDocColumn": "true",
        "timeOut": 200,
    }


def search_reports(
    session: requests.Session,
    keyword: str,
    start: str,
    end: str,
    page_size: int,
    top: int,
    column_ids: list[int],
    doctype_ids: list[int],
    min_pages: int | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen_obj_ids: set[int] = set()

    page = 1
    while len(out) < top and page <= 300:
        params = build_search_params(
            keyword,
            start,
            end,
            page,
            page_size,
            column_ids,
            doctype_ids,
            min_pages=min_pages,
        )
        r = state_get_with_retries(session, SEARCH_URL, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()

        reports = data.get("reports", []) or []
        attach_map = data.get("reportAttachMap", {}) or {}

        if not reports:
            break

        page_added = 0
        for rp in reports:
            if rp.get("type") != "REPORT":
                continue
            if not rp.get("downloadable", True):
                continue
            rid = str(rp.get("id"))
            attaches = attach_map.get(rid) or []
            if not attaches:
                continue
            first = attaches[0]
            objid = int(first.get("OBJID", 0))
            if objid <= 0 or objid in seen_obj_ids:
                continue
            seen_obj_ids.add(objid)

            title = re.sub(r"<[^>]+>", "", str(rp.get("title", ""))).strip()
            filetype = str(first.get("FILETYPE") or "pdf").lower()
            if filetype not in {"pdf", "doc", "docx", "xls", "xlsx"}:
                filetype = "pdf"

            out.append(
                {
                    "report_id": int(rid),
                    "objid": objid,
                    "title": title,
                    "attach_name": str(first.get("NAME") or ""),
                    "filetype": filetype,
                    "download_url": DOWNLOAD_URL.format(objid=objid),
                }
            )
            page_added += 1
            if len(out) >= top:
                break

        if page_added == 0 and len(reports) < page_size:
            break
        if len(reports) < page_size:
            break
        page += 1

    return out[:top]


def download_file(session: requests.Session, url: str, out_path: Path) -> tuple[bool, int, str]:
    try:
        r = state_get(
            session,
            url,
            timeout=get_download_timeout(),
            max_time=get_download_total_timeout(),
            headers={"Accept": "*/*", "X-Requested-With": ""},
        )
        if is_captcha_page(r):
            return False, r.status_code, f"captcha_required:{build_captcha_url(url)}"
        ct = (r.headers.get("content-type") or "").lower()
        is_file = (
            r.status_code == 200
            and len(r.content) > 0
            and (
                "pdf" in ct
                or "word" in ct
                or "octet-stream" in ct
                or "spreadsheetml" in ct
                or "ms-excel" in ct
            )
        )
        if not is_file:
            return False, r.status_code, f"non_file:{ct[:80]}"
        out_path.write_bytes(r.content)
        return True, r.status_code, ""
    except Exception as e:  # noqa: BLE001
        return False, 0, str(e)


def find_existing_by_objid(output_dir: Path, objid: int) -> Path | None:
    # Existing files follow: "<index>_<title>_<objid>.<ext>"
    matches = list(output_dir.glob(f"*_{objid}.*"))
    return matches[0] if matches else None


def run_captcha_command(command: str, captcha_url: str, download_url: str, download_output_path: Path) -> int:
    env = os.environ.copy()
    env["CAPTCHA_URL"] = captcha_url
    env["DOWNLOAD_URL"] = download_url
    env["DOWNLOAD_OUTPUT_PATH"] = str(download_output_path.resolve())
    proc = subprocess.run(command, shell=True, env=env, check=False)
    return int(proc.returncode)


def retry_manifest_row(
    row: dict[str, Any],
    session: requests.Session,
    state_file: Path,
    output_dir: Path,
    captcha_command: str,
) -> tuple[dict[str, Any], bool, bool, str | None]:
    updated = dict(row)
    out_path = output_dir / str(updated["file"])
    download_url = str(updated["url"])

    if out_path.exists():
        updated["ok"] = True
        updated["status"] = 208
        updated["error"] = "skipped_existing"
        return updated, False, True, None

    ok, status, err = download_file(session, download_url, out_path)
    captcha_url: str | None = None
    if (not ok) and err.startswith("captcha_required:"):
        captcha_url = err.split(":", 1)[1]
        if captcha_command:
            exit_code = run_captcha_command(
                captcha_command,
                captcha_url,
                download_url,
                out_path,
            )
            if exit_code == 0 and out_path.exists():
                ok, status, err = True, 200, ""
            elif exit_code == 0:
                session = load_state_session(state_file)
                ok, status, err = download_file(session, download_url, out_path)

    if ok and not out_path.exists():
        ok, status, err = False, 0, "post_check_missing_file"

    updated["ok"] = ok
    updated["status"] = status
    updated["error"] = err
    return updated, ok, False, captcha_url


def main() -> int:
    args = parse_args()
    state_file = Path(args.state_file)

    start, end, effective_days = resolve_date_range(args)

    columns_input = collect_column_filters(args)
    output_dir = resolve_output_dir(args, start, end)
    retry_manifest_path = Path(args.retry_failed_manifest) if args.retry_failed_manifest else None
    if retry_manifest_path is not None and not args.output_dir:
        output_dir = retry_manifest_path.parent
    ensure_output_dir_available(output_dir)

    session = ensure_valid_state_session(state_file, args.refresh_state_command)
    if retry_manifest_path is not None:
        resolved = ResolvedFilters(column_ids=[], doctype_ids=[], found_names=[], not_found_names=[])
        results = load_failed_manifest_items(retry_manifest_path)
    else:
        columns_data = fetch_columns(session)
        name_index = build_name_index(columns_data)
        resolved = resolve_filters(columns_input, name_index, columns_data)

        results = search_reports(
            session=session,
            keyword=args.keyword,
            start=start,
            end=end,
            page_size=args.page_size,
            top=args.top,
            column_ids=resolved.column_ids,
            doctype_ids=resolved.doctype_ids,
            min_pages=args.min_pages,
        )

    manifest: list[dict[str, Any]] = []
    skipped_existing = 0
    downloaded_new = 0
    captcha_required_count = 0
    captcha_urls: list[str] = []
    for i, item in enumerate(results, start=1):
        if retry_manifest_path is not None:
            row = dict(item)
            row.setdefault("error", "")
            row.setdefault("status", 0)
            row.setdefault("ok", False)
        else:
            ext = item["filetype"] or "pdf"
            file_name = f"{i:02d}_{sanitize_filename(item['title'])}_{item['objid']}.{ext}"
            row = {
                "index": i,
                "report_id": item["report_id"],
                "objid": item["objid"],
                "title": item["title"],
                "file": file_name,
                "url": item["download_url"],
                "ok": False,
                "status": 0,
                "error": "",
            }

        if args.dry_run:
            row["ok"] = True
            row["status"] = 0
        else:
            if retry_manifest_path is not None:
                row, ok, was_skip, captcha_url = retry_manifest_row(
                    row,
                    session,
                    state_file,
                    output_dir,
                    args.captcha_command,
                )
                if was_skip:
                    skipped_existing += 1
                elif ok:
                    downloaded_new += 1
                if captcha_url:
                    captcha_required_count += 1
                    captcha_urls.append(captcha_url)
            else:
                existing = None if args.force_download else find_existing_by_objid(output_dir, item["objid"])
                if existing is not None:
                    row["ok"] = True
                    row["status"] = 208
                    row["error"] = "skipped_existing"
                    row["file"] = existing.name
                    skipped_existing += 1
                else:
                    ok, status, err = download_file(session, item["download_url"], output_dir / file_name)
                    if (not ok) and err.startswith("captcha_required:"):
                        captcha_required_count += 1
                        captcha_url = err.split(":", 1)[1]
                        captcha_urls.append(captcha_url)
                        if args.captcha_command:
                            exit_code = run_captcha_command(
                                args.captcha_command,
                                captcha_url,
                                item["download_url"],
                                output_dir / file_name,
                            )
                            if exit_code == 0:
                                if (output_dir / file_name).exists():
                                    ok, status, err = True, 200, ""
                                else:
                                    session = load_state_session(state_file)
                                    ok, status, err = download_file(session, item["download_url"], output_dir / file_name)
                    row["ok"] = ok
                    row["status"] = status
                    row["error"] = err
                    if ok:
                        downloaded_new += 1
        manifest.append(row)

    json_path = output_dir / "download_manifest.json"
    csv_path = output_dir / "download_manifest.csv"
    json_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["index", "report_id", "objid", "title", "file", "url", "ok", "status", "error"],
        )
        w.writeheader()
        w.writerows(manifest)

    summary = {
        "keyword": args.keyword,
        "start": start,
        "end": end,
        "effective_days": effective_days,
        "input_columns": columns_input,
        "resolved_column_ids": resolved.column_ids,
        "resolved_doctype_ids": resolved.doctype_ids,
        "not_found_filters": resolved.not_found_names,
        "found_filters": resolved.found_names,
        "top": args.top,
        "matched": len(results),
        "downloaded_ok": sum(1 for x in manifest if x["ok"]),
        "downloaded_new": downloaded_new,
        "skipped_existing": skipped_existing,
        "download_failed": sum(1 for x in manifest if not x["ok"]),
        "captcha_required_count": captcha_required_count,
        "captcha_urls": captcha_urls,
        "output_dir": str(output_dir),
        "manifest_json": str(json_path),
        "manifest_csv": str(csv_path),
    }

    sync_dir = resolve_sync_output_dir(output_dir)
    summary["sync_dir"] = str(sync_dir)
    if getattr(args, "skip_sync", False):
        summary["sync_ok"] = False
        summary["sync_error"] = "skipped"
        summary["sync_skipped"] = True
    else:
        sync_ok, sync_error = sync_output_dir(output_dir, sync_dir)
        summary["sync_ok"] = sync_ok
        summary["sync_error"] = sync_error
        summary["sync_skipped"] = False

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
