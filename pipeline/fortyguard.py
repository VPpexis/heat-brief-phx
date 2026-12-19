"""FortyGuard API client with a canonical, cache-first request store.

Cache-first design (see ``docs/adr/0001-cache-first-static-architecture.md``):
every FortyGuard request is keyed by the SHA-256 of the canonical JSON of
``{"endpoint", "body"}``. A completed response is stored under
``data/raw/<product>/<hash>.json`` and reused on every later run, so rerunning
the pipeline makes zero paid API calls. Only a cache miss reaches the network.

Nothing in this module writes the API key to disk, logs, or exceptions.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger("fortyguard")

BASE_URL = "https://api.fortyguard.com"
DEFAULT_POLL_INTERVAL_S = 5.0
DEFAULT_POLL_TIMEOUT_S = 600.0
# Large heatmap status payloads (~5,000 tiles, multi-MB) need generous read timeouts.
DEFAULT_HTTP_TIMEOUT_S = 180.0
REDACTED = "<redacted:signed-url>"


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class FortyGuardError(RuntimeError):
    """Base error for pipeline failures. Messages never include the API key."""


class MissingApiKeyError(FortyGuardError):
    """No API key available for a cache miss."""


class CacheMissError(FortyGuardError):
    """A paid request is not cached and the pipeline is running offline."""


class BadRequestError(FortyGuardError):
    """HTTP 400 from the API (not charged, safe to correct and resubmit)."""

    def __init__(self, message: str, payload: Any = None):
        super().__init__(message)
        self.payload = payload


class NotFoundError(FortyGuardError):
    """HTTP 404 from the API."""


class RateLimitError(FortyGuardError):
    """HTTP 429 from the API."""


class ServerError(FortyGuardError):
    """HTTP 5xx from the API."""


class TransportError(FortyGuardError):
    """Network-level failure (DNS, timeout, reset) with no HTTP response."""


class AmbiguousSubmitError(FortyGuardError):
    """A POST may or may not have reached the API.

    Deliberately not retried automatically: retrying could create (and pay
    for) a duplicate activity. The operator must inspect the API dashboard or
    the recorded pending state before rerunning.
    """


class TaskFailedError(FortyGuardError):
    """The API reported a terminal Failed status for an activity."""

    def __init__(self, message: str, activity_id: str | None = None, payload: Any = None):
        super().__init__(message)
        self.activity_id = activity_id
        self.payload = payload


class PollTimeoutError(FortyGuardError):
    """Polling gave up before the activity reached a terminal status.

    The pending record is kept so a rerun resumes polling the same activity
    instead of submitting (and paying for) a new one.
    """

    def __init__(self, message: str, activity_id: str | None = None):
        super().__init__(message)
        self.activity_id = activity_id


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_json(obj: Any) -> str:
    """Canonical JSON: sorted keys, compact separators, UTF-8 friendly."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def request_key(endpoint: str, body: dict) -> str:
    """SHA-256 of the canonical JSON of ``{"endpoint", "body"}``."""
    return hashlib.sha256(canonical_json({"endpoint": endpoint, "body": body}).encode("utf-8")).hexdigest()


def resolve_api_key(explicit_file: str | None = None) -> str | None:
    """Resolve the API key from env or a key file without ever logging it.

    Order: ``FORTYGUARD_API_KEY`` env var, then ``explicit_file`` CLI option,
    then ``FORTYGUARD_API_KEY_FILE`` env var.
    """
    key = os.environ.get("FORTYGUARD_API_KEY")
    if key and key.strip():
        return key.strip()
    path = explicit_file or os.environ.get("FORTYGUARD_API_KEY_FILE")
    if path:
        p = Path(path).expanduser()
        if p.is_file():
            value = p.read_text(encoding="utf-8").strip()
            if value:
                return value
    return None


def write_json_atomic(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _redact_url(url: str) -> str:
    """Strip query/fragment so signed URLs can appear in logs safely."""
    try:
        parts = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    except Exception:
        return "<url>"


def _looks_signed(value: str) -> bool:
    v = value.lower()
    markers = ("x-amz-signature", "x-amz-credential", "x-goog-signature", "signature=", "sig=", "token=")
    return any(m in v for m in markers)


def redact_signed_urls(obj: Any) -> Any:
    """Return a copy of ``obj`` with temporary signed URLs replaced.

    Temporary report download links must not be committed or logged. The PDF
    itself is downloaded immediately and kept alongside the redacted JSON.
    """
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(v, str) and (k in ("download_link", "download_url", "signed_url") or _looks_signed(v)):
                out[k] = REDACTED
            else:
                out[k] = redact_signed_urls(v)
        return out
    if isinstance(obj, list):
        return [redact_signed_urls(v) for v in obj]
    if isinstance(obj, str) and _looks_signed(obj):
        return REDACTED
    return obj


def _safe_json(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return None


def _error_message(payload: Any) -> str | None:
    """Pull a short human message from an error payload, never echoing secrets."""
    if isinstance(payload, dict):
        for key in ("message", "error", "detail", "error_message", "msg"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()[:300]
            if isinstance(val, dict):
                inner = _error_message(val)
                if inner:
                    return inner
            if isinstance(val, list) and val:
                inner = _error_message(val[0]) if isinstance(val[0], (dict, str)) else None
                return (inner or str(val[0]))[:300]
        data = payload.get("data")
        if isinstance(data, dict):
            return _error_message(data)
    if isinstance(payload, str) and payload.strip():
        return payload.strip()[:300]
    return None


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _http_request(
    method: str,
    url: str,
    *,
    api_key: str | None = None,
    body: dict | None = None,
    timeout: float = DEFAULT_HTTP_TIMEOUT_S,
) -> tuple[int, bytes]:
    headers = {"Accept": "application/json", "User-Agent": "heat-brief-phx-pipeline/2.0"}
    if api_key:
        headers["api-key"] = api_key
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        raw = b""
        try:
            raw = exc.read() or b""
        except Exception:
            pass
        payload = _safe_json(raw)
        msg = _error_message(payload) or (exc.reason if isinstance(exc.reason, str) else "")
        where = f"{method} {_redact_url(url)}"
        if exc.code == 400:
            raise BadRequestError(f"{where} -> HTTP 400: {msg or 'Bad Request'}", payload=payload) from None
        if exc.code == 404:
            raise NotFoundError(f"{where} -> HTTP 404: {msg or 'Not Found'}") from None
        if exc.code == 429:
            raise RateLimitError(f"{where} -> HTTP 429: {msg or 'Rate limited'}") from None
        if 500 <= exc.code < 600:
            raise ServerError(f"{where} -> HTTP {exc.code}: {msg or 'Server error'}") from None
        raise FortyGuardError(f"{where} -> HTTP {exc.code}: {msg or 'Request failed'}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise TransportError(f"{method} {_redact_url(url)} -> {type(exc).__name__}: {reason}") from None


# ---------------------------------------------------------------------------
# Response-shape parsing (tolerant to documented handoff variants)
# ---------------------------------------------------------------------------
_COMPLETED_STATUSES = {"completed", "complete", "success", "succeeded", "done", "finished"}
_FAILED_STATUSES = {
    "failed",
    "fail",
    "failure",
    "error",
    "errored",
    "cancelled",
    "canceled",
    "rejected",
    "timeout",
    "timed_out",
}
_ENVELOPE_STATUSES = {"success", "ok", "error", "fail"}
_RESULT_HINT_KEYS = {
    "tiles",
    "features",
    "type",
    "locations",
    "metadata",
    "download_link",
    "original_image",
    "orignal_image",
    "segmentation",
}


def classify_status(status: Any) -> str:
    s = str(status or "").strip().lower().replace("-", "_").replace(" ", "_")
    if s in _COMPLETED_STATUSES:
        return "completed"
    if s in _FAILED_STATUSES:
        return "failed"
    return "pending"


def extract_activity_id(payload: Any) -> str | None:
    candidates: list[Any] = []
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            candidates += [data.get("activity_id"), data.get("activityId"), data.get("task_id"), data.get("id")]
        candidates += [payload.get("activity_id"), payload.get("activityId"), payload.get("id")]
    for c in candidates:
        if isinstance(c, (str, int)) and str(c).strip():
            return str(c).strip()
    return None


def parse_status_payload(payload: Any) -> tuple[str | None, Any, bool]:
    """Return ``(status_string, result, has_result)`` from a status payload."""
    data = payload.get("data") if isinstance(payload, dict) else None
    status: str | None = None
    result: Any = None
    has_result = False

    if isinstance(data, dict):
        for k in ("status", "activity_status", "task_status", "state"):
            v = data.get(k)
            if isinstance(v, str) and v.strip():
                status = v.strip()
                break
        for k in ("result", "results", "output", "response"):
            if k in data and data[k] is not None:
                result, has_result = data[k], True
                break
        if status is None and isinstance(payload, dict):
            v = payload.get("status")
            if isinstance(v, str) and v.strip() and v.strip().lower() not in _ENVELOPE_STATUSES:
                status = v.strip()
        if not has_result and classify_status(status) == "completed":
            # Handoff variant: the completed payload sits directly in ``data``.
            if any(k in data for k in _RESULT_HINT_KEYS):
                result, has_result = data, True
    elif isinstance(payload, dict):
        for k in ("status", "activity_status", "task_status", "state"):
            v = payload.get(k)
            if isinstance(v, str) and v.strip() and v.strip().lower() not in _ENVELOPE_STATUSES:
                status = v.strip()
                break
        for k in ("result", "results", "output", "response"):
            if k in payload and payload[k] is not None:
                result, has_result = payload[k], True
                break
        if not has_result and classify_status(status) == "completed" and any(k in payload for k in _RESULT_HINT_KEYS):
            result, has_result = payload, True
    elif payload is not None:
        result, has_result = payload, True
    return status, result, has_result


def parse_post_payload(payload: Any) -> tuple[str | None, Any]:
    """Return ``(activity_id, immediate_result)`` from a POST response."""
    status, result, has_result = parse_status_payload(payload)
    activity_id = extract_activity_id(payload)
    cls = classify_status(status)
    if cls == "failed":
        raise TaskFailedError(
            f"Task reported Failed at submission (status={status!r})",
            activity_id=activity_id,
            payload=redact_signed_urls(payload),
        )
    if has_result and (cls == "completed" or not activity_id):
        return activity_id, result
    return activity_id, None


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------
class FortyGuardClient:
    """Minimal FortyGuard REST client (submit + status polling)."""

    def __init__(self, api_key: str, base_url: str = BASE_URL, timeout: float = DEFAULT_HTTP_TIMEOUT_S):
        if not api_key or not api_key.strip():
            raise MissingApiKeyError("FortyGuard API key is empty")
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def __repr__(self) -> str:  # never expose the key
        return f"FortyGuardClient(base_url={self._base_url!r})"

    def submit(self, endpoint: str, body: dict) -> tuple[str | None, Any]:
        """POST /v1/<endpoint>. Raises AmbiguousSubmitError on transport/5xx failures."""
        url = f"{self._base_url}/{endpoint.lstrip('/')}"
        try:
            _status, raw = _http_request("POST", url, api_key=self._api_key, body=body, timeout=self._timeout)
        except (TransportError, ServerError) as exc:
            raise AmbiguousSubmitError(
                f"POST {endpoint} outcome unknown ({exc}); not retrying automatically to avoid a duplicate paid call"
            ) from None
        payload = _safe_json(raw)
        if payload is None:
            raise AmbiguousSubmitError(f"POST {endpoint} returned a non-JSON body; outcome unknown, not retrying")
        return parse_post_payload(payload)

    def poll(
        self,
        activity_id: str,
        *,
        product: str,
        poll_interval: float = DEFAULT_POLL_INTERVAL_S,
        poll_timeout: float = DEFAULT_POLL_TIMEOUT_S,
    ) -> tuple[Any, Any]:
        """Poll GET /v1/status/{activity_id} until terminal.

        Returns ``(final_raw_payload, result)``. Raises TaskFailedError on a
        terminal Failed status and PollTimeoutError when time runs out.
        """
        started = time.monotonic()
        deadline = started + poll_timeout
        last_status: str | None = None
        last_heartbeat = -1
        missing_count = 0
        transient_count = 0
        url = f"{self._base_url}/v1/status/{urllib.parse.quote(activity_id, safe='')}"

        while True:
            elapsed = time.monotonic() - started
            payload: Any = None
            try:
                _status, raw = _http_request("GET", url, api_key=self._api_key, timeout=self._timeout)
                payload = _safe_json(raw)
                transient_count = 0
                missing_count = 0
                if payload is None:
                    raise TransportError("non-JSON status body")
            except NotFoundError:
                missing_count += 1
                if missing_count > 6:
                    raise FortyGuardError(
                        f"[{product}] status endpoint returned 404 repeatedly for activity {activity_id}"
                    ) from None
                log.info("[%s] activity %s status not visible yet (404); retrying", product, activity_id)
            except (BadRequestError,) as exc:
                raise FortyGuardError(f"[{product}] status poll rejected: {exc}") from None
            except (TransportError, ServerError, RateLimitError) as exc:
                transient_count += 1
                if transient_count > 8:
                    raise PollTimeoutError(
                        f"[{product}] status polling failed repeatedly for activity {activity_id}: {exc}",
                        activity_id=activity_id,
                    ) from None
                log.warning("[%s] transient status-poll error (%s); retrying", product, type(exc).__name__)

            if payload is not None:
                status, result, has_result = parse_status_payload(payload)
                cls = classify_status(status)
                if cls == "pending" and has_result and status is None:
                    cls = "completed"

                if cls == "completed":
                    if not has_result:
                        raise FortyGuardError(
                            f"[{product}] activity {activity_id} completed without a result payload"
                        )
                    log.info("[%s] activity %s completed (%.0fs)", product, activity_id, elapsed)
                    return payload, result
                if cls == "failed":
                    raise TaskFailedError(
                        f"[{product}] activity {activity_id} failed (status={status})",
                        activity_id=activity_id,
                        payload=redact_signed_urls(payload),
                    )

                display = status or "processing"
                if status != last_status:
                    log.info("[%s] activity %s status=%s (%.0fs elapsed)", product, activity_id, display, elapsed)
                    last_status = status
                else:
                    bucket = int(elapsed) // 30
                    if bucket != last_heartbeat:
                        log.info("[%s] activity %s still %s (%.0fs elapsed)", product, activity_id, display, elapsed)
                        last_heartbeat = bucket

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PollTimeoutError(
                    f"[{product}] activity {activity_id} did not finish within {poll_timeout:.0f}s "
                    f"(last status={last_status!r}); rerun to resume polling the same activity",
                    activity_id=activity_id,
                )
            time.sleep(min(poll_interval, remaining))


def http_get_bytes(url: str, *, timeout: float = DEFAULT_HTTP_TIMEOUT_S) -> bytes:
    """Plain GET for artifact downloads (PDF). Never logs the URL."""
    try:
        _status, raw = _http_request("GET", url, timeout=timeout)
    except FortyGuardError as exc:
        raise TransportError(f"download failed for {_redact_url(url)}: {exc}") from None
    return raw


# ---------------------------------------------------------------------------
# Cache-first pipeline store
# ---------------------------------------------------------------------------
@dataclass
class FetchOutcome:
    record: dict
    from_cache: bool
    posted: bool
    # Raw (unredacted) completed payload for the current process only. Used to
    # download the Heat Intelligence PDF without persisting the signed link.
    live_payload: Any = None


class Pipeline:
    """Canonical request store + fetch orchestration.

    Layout under ``raw_dir`` (default ``data/raw``)::

        <product>/<hash>.json           completed record (cache hit on rerun)
        <product>/<hash>.pending.json   submitted activity awaiting completion
        <product>/<hash>.failed.json    terminal Failed payload, kept for audit
    """

    def __init__(
        self,
        raw_dir: Path,
        client: FortyGuardClient | None = None,
        *,
        offline: bool = False,
        poll_interval: float = DEFAULT_POLL_INTERVAL_S,
        max_new_credits: int | None = None,
    ):
        self.raw_dir = Path(raw_dir)
        self.client = client
        self.offline = offline
        self.poll_interval = poll_interval
        self.api_posts = 0  # paid submissions made during this process
        # Hard cap on credits committed to new submissions in this process.
        self.max_new_credits = max_new_credits
        self.committed_credits = 0

    # -- paths -------------------------------------------------------------
    def record_path(self, product: str, key: str) -> Path:
        return self.raw_dir / product / f"{key}.json"

    def pending_path(self, product: str, key: str) -> Path:
        return self.raw_dir / product / f"{key}.pending.json"

    def failed_path(self, product: str, key: str) -> Path:
        return self.raw_dir / product / f"{key}.failed.json"

    # -- cache reads -------------------------------------------------------
    def load_completed(self, product: str, key: str) -> dict | None:
        path = self.record_path(product, key)
        if not path.is_file():
            return None
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise FortyGuardError(f"Corrupt cache file {path}: {exc}") from None
        if rec.get("request_key") != key:
            raise FortyGuardError(f"Cache file {path} has a mismatched request_key")
        if rec.get("status") != "Completed" or "response" not in rec:
            raise FortyGuardError(f"Cache file {path} is not a completed record")
        return rec

    def _load_pending(self, product: str, key: str) -> dict | None:
        path = self.pending_path(product, key)
        if not path.is_file():
            return None
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise FortyGuardError(f"Corrupt pending file {path}: {exc}") from None
        if rec.get("request_key") != key or not rec.get("activity_id"):
            raise FortyGuardError(f"Pending file {path} is invalid for this request key")
        return rec

    # -- main entry --------------------------------------------------------
    def fetch(
        self,
        product: str,
        endpoint: str,
        body: dict,
        *,
        credits: int,
        poll_timeout: float = DEFAULT_POLL_TIMEOUT_S,
        redact: Callable[[Any], Any] | None = None,
    ) -> FetchOutcome:
        """Return the completed record for ``(endpoint, body)``, calling the API only on a cache miss.

        ``endpoint`` is the full API path such as ``"/v1/heatmap"``; it is part
        of the canonical request key.
        """
        endpoint_path = "/" + endpoint.strip("/")
        key = request_key(endpoint_path, body)
        short = key[:12]

        cached = self.load_completed(product, key)
        if cached is not None:
            log.info("[%s] cache HIT %s (activity %s)", product, short, cached.get("activity_id"))
            return FetchOutcome(record=cached, from_cache=True, posted=False)

        if self.offline:
            raise CacheMissError(f"[{product}] cache miss for {short} and --offline was requested")

        pending = self._load_pending(product, key)
        submitted_at: str | None = None
        immediate_result: Any = None
        if pending is not None:
            activity_id = str(pending["activity_id"])
            submitted_at = pending.get("submitted_at")
            log.info("[%s] cache MISS %s; resuming pending activity %s", product, short, activity_id)
        else:
            if self.client is None:
                raise MissingApiKeyError(
                    f"[{product}] cache miss for {short} but no API key is configured "
                    "(set FORTYGUARD_API_KEY or FORTYGUARD_API_KEY_FILE)"
                )
            if self.max_new_credits is not None and self.committed_credits + credits > self.max_new_credits:
                raise FortyGuardError(
                    f"[{product}] paid request would commit {self.committed_credits + credits} new credits, "
                    f"exceeding the approved cap of {self.max_new_credits}; refusing to submit"
                )
            log.info("[%s] cache MISS %s; POST %s", product, short, endpoint_path)
            activity_id, immediate_result = self.client.submit(endpoint_path, body)
            self.api_posts += 1
            self.committed_credits += credits
            submitted_at = utc_now_iso()
            if activity_id and immediate_result is None:
                write_json_atomic(
                    self.pending_path(product, key),
                    {
                        "request_key": key,
                        "product": product,
                        "endpoint": endpoint_path,
                        "request_body": body,
                        "activity_id": activity_id,
                        "submitted_at": submitted_at,
                        "credits": credits,
                    },
                )
                log.info("[%s] submitted activity %s; polling status", product, activity_id)
            if immediate_result is not None:
                log.info("[%s] POST returned a completed result directly (no polling needed)", product)

        if immediate_result is not None:
            final_payload: Any = {"status": "success", "data": {"status": "Completed", "result": immediate_result}}
            result = immediate_result
        else:
            if self.client is None or not activity_id:
                raise FortyGuardError(f"[{product}] missing activity id and no client available to poll")
            try:
                final_payload, result = self.client.poll(
                    activity_id,
                    product=product,
                    poll_interval=self.poll_interval,
                    poll_timeout=poll_timeout,
                )
            except TaskFailedError as exc:
                # Terminal failure: keep an audit copy, drop the pending marker
                # (failed tasks are free per API docs, so a rerun may resubmit).
                write_json_atomic(
                    self.failed_path(product, key),
                    {
                        "request_key": key,
                        "product": product,
                        "endpoint": endpoint_path,
                        "request_body": body,
                        "activity_id": activity_id,
                        "status": "Failed",
                        "failed_at": utc_now_iso(),
                        "credits": 0,
                        "response": exc.payload,
                    },
                )
                try:
                    self.pending_path(product, key).unlink(missing_ok=True)
                except OSError:
                    pass
                raise

        stored_payload = redact(copy.deepcopy(final_payload)) if redact is not None else final_payload
        record = {
            "request_key": key,
            "product": product,
            "endpoint": endpoint_path,
            "request_body": body,
            "activity_id": activity_id,
            "status": "Completed",
            "submitted_at": submitted_at or utc_now_iso(),
            "fetched_at": utc_now_iso(),
            "credits": credits,
            "response": stored_payload,
        }
        write_json_atomic(self.record_path(product, key), record)
        try:
            self.pending_path(product, key).unlink(missing_ok=True)
        except OSError:
            pass
        log.info("[%s] cached completed response %s (activity %s)", product, short, activity_id)
        return FetchOutcome(record=record, from_cache=False, posted=True, live_payload=final_payload)


def extract_result(raw_payload: Any) -> Any:
    """Extract the completed ``result`` from a stored raw status payload."""
    _status, result, has_result = parse_status_payload(raw_payload)
    if not has_result:
        raise FortyGuardError("Stored response has no result payload")
    return result


# ---------------------------------------------------------------------------
# Heat Intelligence report: redacted raw JSON + immediate PDF download
# ---------------------------------------------------------------------------
_PDF_MAGIC = b"%PDF-"


def _download_pdf(link: str, *, attempts: int = 3) -> bytes:
    """Download the report PDF with bounded retries. Never logs the signed link."""
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            raw = http_get_bytes(link, timeout=120.0)
            if not raw.startswith(_PDF_MAGIC) or len(raw) < 1000:
                raise TransportError(f"downloaded report is not a PDF (bytes={len(raw)}, magic={raw[:8]!r})")
            return raw
        except FortyGuardError as exc:
            last_exc = exc
            if attempt < attempts:
                time.sleep(2.0 * attempt)
    raise TransportError(f"report PDF download failed after {attempts} attempts: {last_exc}") from None


def fetch_heat_intelligence_report(
    pipeline: Pipeline,
    body: dict,
    *,
    credits: int,
    pdf_path: Path,
    poll_timeout: float = 900.0,
) -> FetchOutcome:
    """Fetch the Heat Intelligence report once and persist PDF + redacted raw JSON.

    The completed payload carries a temporary signed ``download_link``. It is
    never logged and never written to the final raw JSON: the PDF is downloaded
    immediately and the link is only held in a transient
    ``<hash>.pending_download.json`` marker until the PDF is on disk. If the
    download is interrupted, a rerun resumes from that marker without making a
    new paid call. If the cached JSON exists but the PDF is gone and no marker
    remains, the run fails loudly rather than silently re-spending credits.
    """
    product = "heat_intelligence"
    key = request_key("/v1/heat_intelligence", body)
    short = key[:12]
    pdf_path = Path(pdf_path)
    rec_path = pipeline.record_path(product, key)
    pending_dl = pipeline.raw_dir / product / f"{key}.pending_download.json"

    rec = pipeline.load_completed(product, key)
    if rec is not None and pdf_path.is_file() and pdf_path.stat().st_size > 0:
        log.info("[%s] cache HIT %s + PDF (%d bytes)", product, short, pdf_path.stat().st_size)
        return FetchOutcome(record=rec, from_cache=True, posted=False)

    if pending_dl.is_file():
        # Resume an interrupted download without submitting a new paid report.
        try:
            pd = json.loads(pending_dl.read_text(encoding="utf-8"))
        except Exception as exc:
            raise FortyGuardError(f"[{product}] corrupt pending download marker {pending_dl.name}: {exc}") from None
        link = pd.get("download_link")
        raw_payload = pd.get("response")
        if not isinstance(link, str) or not link or raw_payload is None:
            raise FortyGuardError(f"[{product}] pending download marker {pending_dl.name} is incomplete")
        log.info("[%s] resuming pending PDF download %s", product, short)
        pdf_bytes = _download_pdf(link)
        write_bytes_atomic(pdf_path, pdf_bytes)
        if rec is None:
            record = {
                "request_key": key,
                "product": product,
                "endpoint": "/v1/heat_intelligence",
                "request_body": body,
                "activity_id": pd.get("activity_id"),
                "status": "Completed",
                "submitted_at": pd.get("submitted_at") or pd.get("fetched_at") or utc_now_iso(),
                "fetched_at": pd.get("fetched_at") or utc_now_iso(),
                "credits": credits,
                "response": redact_signed_urls(copy.deepcopy(raw_payload)),
            }
            write_json_atomic(rec_path, record)
            try:
                pipeline.pending_path(product, key).unlink(missing_ok=True)
            except OSError:
                pass
            rec = record
        pending_dl.unlink(missing_ok=True)
        log.info("[%s] saved report PDF %s (%d bytes) from resumed download", product, short, len(pdf_bytes))
        return FetchOutcome(record=rec, from_cache=True, posted=False)

    if rec is not None:
        raise FortyGuardError(
            f"[{product}] cached report JSON exists ({rec_path.name}) but the PDF is missing at {pdf_path} and the "
            "temporary download link was redacted; restore the PDF from version control or delete the cached record "
            f"to regenerate the report (costs {credits} credits)"
        )

    out = pipeline.fetch(
        product,
        "/v1/heat_intelligence",
        body,
        credits=credits,
        poll_timeout=poll_timeout,
        redact=redact_signed_urls,
    )
    raw_payload = out.live_payload
    result = extract_result(raw_payload)
    link = result.get("download_link") if isinstance(result, dict) else None
    if not isinstance(link, str) or not link.strip():
        keys = sorted(result.keys()) if isinstance(result, dict) else type(result).__name__
        raise FortyGuardError(f"[{product}] completed report has no download_link in result (keys={keys})")
    link = link.strip()
    write_json_atomic(
        pending_dl,
        {
            "request_key": key,
            "activity_id": out.record.get("activity_id"),
            "submitted_at": out.record.get("submitted_at"),
            "fetched_at": out.record.get("fetched_at"),
            "download_link": link,
            "response": raw_payload,
        },
    )
    pdf_bytes = _download_pdf(link)
    write_bytes_atomic(pdf_path, pdf_bytes)
    pending_dl.unlink(missing_ok=True)
    log.info("[%s] saved report PDF %s (%d bytes)", product, short, len(pdf_bytes))
    return out
