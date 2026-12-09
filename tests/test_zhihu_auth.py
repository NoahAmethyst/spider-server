import concurrent.futures
import stat

import pytest


@pytest.mark.parametrize('text, expected', [
    ('hello', '+65P=3h=2RPlvZqa+mRtnl9K'),
    ('client_id=demo&grant_type=refresh_token', 'FMwICZ03a5YZ47YMWm9RWTYoXazLWbKCTqcbZnR5GcYH9yTVFsRbqZsVFkZBiFNz'),
    ('a b/中文', '+XXZlwDFbCi+W6Hy9lRfeYU57tv5ejY4jYusy0xrD5=8'),
])
def test_request_encoding_matches_independent_protocol_vectors(text, expected):
    from service.zhihu_zse import encrypt
    assert encrypt(text) == expected


def manager(tmp_path, exchange=None, seed="account-a", clock=None):
    from service.zhihu_auth import ZhihuCredentials
    return ZhihuCredentials(seed, tmp_path / "auth" / "session.json", exchange=exchange, clock=clock or (lambda: 1000))


def candidate(token="renewed", account="user-a", expires_at=1000000):
    return {"token": token, "account_id": account, "expires_at": expires_at}


def test_success_persists_private_credentials_and_survives_restart(tmp_path):
    auth = manager(tmp_path, lambda old: candidate())
    assert auth.current_token() == "account-a"
    assert auth.renew() is True
    assert auth.current_token() == "renewed"
    assert manager(tmp_path).current_token() == "renewed"
    assert stat.S_IMODE(auth.path.stat().st_mode) == 0o600
    assert stat.S_IMODE(auth.path.parent.stat().st_mode) == 0o700
    assert not list(auth.path.parent.glob("*.tmp"))


def test_renew_only_near_expiry(tmp_path):
    calls = []
    now = [1000]
    auth = manager(tmp_path, lambda old: calls.append(old) or candidate(), clock=lambda: now[0])
    assert auth.renew()
    now[0] = 10000
    assert auth.renew() is False
    now[0] = 1000000 - 7 * 86400
    assert auth.renew()
    assert calls == ["account-a", "renewed"]


def test_failed_exchange_preserves_token_and_limits_retries(tmp_path, caplog):
    calls = []
    def fail(old):
        calls.append(old)
        raise RuntimeError("secret-token-in-upstream-response")
    auth = manager(tmp_path, fail)
    assert auth.renew() is False
    assert auth.current_token() == "account-a"
    assert auth.renew(force=True) is False
    assert manager(tmp_path, fail).renew(force=True) is False
    assert calls == ["account-a"]
    assert "secret-token" not in caplog.text


def test_changed_seed_never_reuses_previous_account_cache(tmp_path):
    assert manager(tmp_path, lambda old: candidate()).renew()
    auth = manager(tmp_path, lambda old: candidate("b-renewed", "user-b"), seed="account-b")
    assert auth.current_token() == "account-b"
    assert auth.renew()
    assert auth.current_token() == "b-renewed"


def test_refresh_cannot_switch_account(tmp_path):
    now = [1000]
    auth = manager(tmp_path, lambda old: candidate(), clock=lambda: now[0])
    assert auth.renew()
    now[0] += 6 * 3600
    auth.exchange = lambda old: candidate("wrong-account", "other-user")
    assert auth.renew(force=True) is False
    assert auth.current_token() == "renewed"


@pytest.mark.parametrize("bad", [candidate(""), candidate(expires_at=999), {"token":"new"}])
def test_invalid_candidate_keeps_current_cookie(tmp_path, bad):
    auth = manager(tmp_path, lambda old: bad)
    assert auth.renew() is False
    assert auth.current_token() == "account-a"


def test_two_managers_share_one_renewal(tmp_path):
    calls = []
    first = manager(tmp_path, lambda old: calls.append(old) or candidate())
    second = manager(tmp_path, lambda old: calls.append(old) or candidate())
    with concurrent.futures.ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda auth: auth.renew(), [first, second]))
    assert sorted(results) == [False, True]
    assert calls == ["account-a"]


def test_disk_failure_does_not_switch_to_unpersisted_token(tmp_path, monkeypatch):
    import service.zhihu_auth as module
    auth = manager(tmp_path, lambda old: candidate())
    original = module.os.replace
    calls = []
    def fail_on_candidate(src, dst):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk full")
        original(src, dst)
    monkeypatch.setattr(module.os, "replace", fail_on_candidate)
    assert auth.renew() is False
    assert auth.current_token() == "account-a"


def test_disabled_mode_reads_environment_without_state_files(tmp_path, monkeypatch):
    from service.zhihu_auth import get_zhihu_token
    monkeypatch.delenv("ZHIHU_AUTO_REFRESH", raising=False)
    monkeypatch.setenv("ZHIHU_AUTH", "manual-cookie")
    monkeypatch.setenv("ZHIHU_AUTH_STATE_PATH", str(tmp_path / "never-created.json"))
    assert get_zhihu_token() == "manual-cookie"
    assert not list(tmp_path.iterdir())


def test_corrupt_cache_does_not_silently_roll_back_to_seed(tmp_path):
    from service.zhihu_auth import ZhihuAuthError
    auth = manager(tmp_path)
    auth.path.parent.mkdir()
    auth.path.write_text("broken-secret-json")
    with pytest.raises(ZhihuAuthError, match="state unavailable"):
        auth.current_token()


def test_web_protocol_returns_verified_cookie(monkeypatch):
    from service import zhihu_auth
    class Response:
        def __init__(self, body, cookies=None):
            self.status_code = 200
            self.body = body
            self.cookies = cookies or {}
        def json(self):
            return self.body
    class Session:
        def __init__(self):
            self.cookies = __import__('requests').cookies.RequestsCookieJar()
            self.posts = []
        def post(self, url, **kwargs):
            self.posts.append((url, kwargs))
            if len(self.posts) == 1:
                return Response({"refresh_token":"refresh-secret"})
            assert kwargs['headers']['x-zse-83'] == '3_3.0'
            assert b'refresh-secret' not in kwargs['data']
            return Response({"access_token":"access-secret", "refresh_token":"next-secret", "uid":"user-a", "expires_in":999999}, {"z_c0":"new-cookie"})
        def close(self):
            pass
    monkeypatch.setattr(zhihu_auth.requests, "Session", Session)
    monkeypatch.setattr(zhihu_auth.requests, "get", lambda *a, **kw: Response({"data":[{"target":{"title":"news"}}]}))
    result = zhihu_auth.refresh_cookie("old-cookie")
    assert result['token'] == 'new-cookie'
    assert result['account_id'] == 'user-a'


def test_hot_list_reads_managed_cookie(monkeypatch):
    from service import zhihu_hot
    monkeypatch.setattr(zhihu_hot, 'get_zhihu_token', lambda: 'renewed-cookie')
    def fetch(**kw):
        assert kw['cookies'] == {'z_c0':'renewed-cookie'}
        return type('Response', (), {'status_code':200, 'json':lambda self: {'data':[]}})()
    monkeypatch.setattr(zhihu_hot.requests, 'get', fetch)
    assert zhihu_hot.get_zhihu_hot() == []


@pytest.mark.parametrize('failure', ['refresh_401','exchange_401','challenge','no_cookie','invalid_expiry','validation_403','network'])
def test_protocol_failure_is_sanitized_and_never_returns_candidate(monkeypatch, failure):
    from service import zhihu_auth
    class Response:
        def __init__(self, body, status=200, cookies=None):
            self.status_code = status
            self.body = body
            self.cookies = cookies or {}
        def json(self):
            return self.body
    class Session:
        def __init__(self):
            self.cookies = __import__('requests').cookies.RequestsCookieJar()
            self.count = 0
        def post(self, url, **kw):
            self.count += 1
            if failure == 'network':
                raise RuntimeError('private-account-cookie')
            if self.count == 1:
                return Response({'refresh_token':'private-refresh'}, 401 if failure=='refresh_401' else 200)
            return Response({
                'access_token':'private-access', 'uid':'user',
                'expires_in':float('nan') if failure=='invalid_expiry' else 86400,
                'verification':{'required':True} if failure=='challenge' else None,
            }, 401 if failure=='exchange_401' else 200, {} if failure=='no_cookie' else {'z_c0':'private-new-cookie'})
        def close(self):
            pass
    monkeypatch.setattr(zhihu_auth.requests, 'Session', Session)
    monkeypatch.setattr(zhihu_auth.requests, 'get', lambda *a, **kw: Response({'data':[1]},403))
    with pytest.raises(zhihu_auth.ZhihuAuthError) as error:
        zhihu_auth.refresh_cookie('private-account-cookie')
    assert str(error.value) == 'Zhihu credential refresh failed'
    assert error.value.__suppress_context__


def test_scheduler_runs_startup_check_and_registers_six_hour_check(monkeypatch):
    import job
    checks = []
    registrations = []
    class Schedule:
        def every(self, interval=1):
            self.interval = interval
            return self
        def __getattr__(self, name):
            return self
        def at(self, value):
            return self
        def do(self, function, *args):
            registrations.append((self.interval, function))
            return self
        def run_pending(self):
            raise KeyboardInterrupt()
    monkeypatch.setattr(job, 'schedule', Schedule())
    monkeypatch.setattr(job, 'renew_zhihu_credentials', lambda: checks.append('check'))
    monitor = type('Monitor', (), {'run_once':lambda self:None})()
    monkeypatch.setattr(job, 'build_weibo_breaking_alert_monitor', lambda: monitor)
    with pytest.raises(KeyboardInterrupt):
        job.run_schedule()
    assert checks == ['check']
    assert (6, job.renew_zhihu_credentials) in registrations
