"""Renew Zhihu cookies on the server without logging or exposing credentials."""

import fcntl
import hashlib
import hmac
import json
import math
import os
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

import requests

from service.zhihu_zse import encrypt
from util.config import EnvConfig
from util.logger import logger


HOT_URL = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total?limit=100"
RENEW_BEFORE_SECONDS = 7 * 86400
RETRY_SECONDS = 6 * 3600


class ZhihuAuthError(Exception):
    """Messages from this boundary never contain upstream bodies or credentials."""


def refresh_cookie(token):
    """Exchange a valid cookie for a fresh cookie and validate it in isolation."""
    session = requests.Session()
    try:
        session.cookies.set("z_c0", token, domain=".zhihu.com", path="/")
        headers = {
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
            "Origin": "https://www.zhihu.com",
            "Referer": "https://www.zhihu.com/signin",
            "x-requested-with": "fetch",
        }
        response = session.post(
            "https://www.zhihu.com/api/account/prod/token/refresh",
            headers=headers, timeout=15, allow_redirects=False,
        )
        if response.status_code != 200:
            raise ZhihuAuthError("refresh rejected")
        refresh = response.json()["refresh_token"]
        if not isinstance(refresh, str) or not refresh:
            raise ZhihuAuthError("refresh missing")
        client = "c3cef7c66a1843f8b3a9e6a1e3160e20"
        timestamp = str(int(time.time() * 1000))
        source = "com.zhihu.web"
        signature = hmac.new(
            b"d1b964811afb40118a12068ff74a12f4",
            ("refresh_token" + client + source + timestamp).encode(), hashlib.sha1,
        ).hexdigest()
        form = urlencode({
            "client_id": client, "grant_type": "refresh_token", "timestamp": timestamp,
            "source": source, "signature": signature, "refresh_token": refresh,
        })
        headers["x-zse-83"] = "3_3.0"
        response = session.post(
            "https://www.zhihu.com/api/v3/oauth/sign_in", headers=headers,
            data=encrypt(form).encode(), timeout=15, allow_redirects=False,
        )
        if response.status_code != 200:
            raise ZhihuAuthError("exchange rejected")
        body = response.json()
        if body.get("verification") or not body.get("access_token"):
            raise ZhihuAuthError("verification required")
        candidate = response.cookies.get("z_c0") or body.get("cookie", {}).get("z_c0")
        account = body.get("uid")
        lifetime = float(body.get("expires_in", 0))
        if not isinstance(candidate, str) or not candidate or not account or not math.isfinite(lifetime) or lifetime <= 0:
            raise ZhihuAuthError("exchange incomplete")
        response = requests.get(
            HOT_URL, cookies={"z_c0": candidate}, timeout=15, allow_redirects=False,
        )
        if response.status_code != 200 or not response.json().get("data"):
            raise ZhihuAuthError("candidate rejected")
        return {"token": candidate, "account_id": str(account), "expires_at": time.time() + lifetime}
    except Exception:
        raise ZhihuAuthError("Zhihu credential refresh failed") from None
    finally:
        session.close()


class ZhihuCredentials:
    def __init__(self, seed, path, exchange=None, clock=None):
        self._seed = seed or ""
        self._seed_digest = hashlib.sha256(self._seed.encode()).hexdigest()
        self.path = Path(path)
        self.exchange = exchange or refresh_cookie
        self.clock = clock or time.time

    def _load(self):
        try:
            with self.path.open() as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError()
            if state.get("seed_digest") != self._seed_digest:
                return {}
            if not isinstance(state.get("token"), str) or not state["token"]:
                raise ValueError()
            return state
        except FileNotFoundError:
            return {}
        except Exception:
            raise ZhihuAuthError("Zhihu credential state unavailable") from None

    def current_token(self):
        return self._load().get("token", self._seed)

    def _save(self, state):
        fd, name = tempfile.mkstemp(prefix=".session-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(state, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def renew(self, force=False):
        """Serialize attempts across processes; preserve old state on any failure."""
        if not self._seed:
            return False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(str(self.path) + ".lock", os.O_CREAT | os.O_RDWR, 0o600)
            with os.fdopen(fd, "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                now = self.clock()
                state = self._load()
                if now < state.get("retry_after", 0):
                    return False
                if not force and state.get("expires_at", 0) - RENEW_BEFORE_SECONDS > now:
                    return False
                state = dict(state, token=state.get("token", self._seed),
                             seed_digest=self._seed_digest, retry_after=now + RETRY_SECONDS)
                # Persist the cooldown *before* requesting credentials, including across restarts.
                self._save(state)
                candidate = self.exchange(state["token"])
                expiry = candidate.get("expires_at", 0)
                if (not isinstance(candidate.get("token"), str) or not candidate["token"]
                        or not candidate.get("account_id") or not isinstance(expiry, (int, float))
                        or not math.isfinite(expiry) or expiry <= now):
                    raise ZhihuAuthError("invalid candidate")
                if state.get("account_id") and state["account_id"] != candidate["account_id"]:
                    raise ZhihuAuthError("account mismatch")
                self._save(dict(state, **candidate, renewed_at=now))
                logger.info("Zhihu credentials renewed and persisted")
                return True
        except Exception:
            logger.warning("Zhihu credential renewal failed; current credentials retained; retry deferred")
            return False


def auto_refresh_enabled():
    return os.getenv("ZHIHU_AUTO_REFRESH", "").lower() in {"1", "true", "yes"}


@lru_cache(maxsize=4)
def _credentials(seed, path):
    return ZhihuCredentials(seed, path)


def get_credentials():
    return _credentials(EnvConfig.zhihu_auth(), os.getenv("ZHIHU_AUTH_STATE_PATH", "/data/zhihu-auth/session.json"))


def get_zhihu_token():
    return get_credentials().current_token() if auto_refresh_enabled() else EnvConfig.zhihu_auth()


def renew_zhihu_credentials():
    if auto_refresh_enabled():
        return get_credentials().renew()
    return False
