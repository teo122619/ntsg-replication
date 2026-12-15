import hashlib
from pathlib import Path

from ntsg.__main__ import required_files
from ntsg.scarica import digest, download, load_sources


def test_base_sources_are_exactly_the_files_the_command_needs():
    base = {s["file"] for s in load_sources() if s["gruppo"] == "base"}
    assert base == {str(p) for p in required_files(Path("."))}


def test_every_source_has_a_url_a_group_and_a_unique_file():
    sources = load_sources()
    assert len({s["file"] for s in sources}) == len(sources)
    assert all(s["url"].startswith("https://") and s["gruppo"] in {"base", "verifiche"} for s in sources)
    assert all("sha256" in s for s in sources if s["gruppo"] == "base")
    assert all(s.get("impronta_su") in (None, "date_valori_boj") for s in sources)


def test_boj_fingerprint_ignores_download_time_and_last_update():
    head = "STATUS,200\nDATE,{}\nSERIES_CODE,NAME_OF_TIME_SERIES,UNIT,FREQUENCY,CATEGORY,LAST_UPDATE,SURVEY_DATES,VALUES\n"
    row = 'STRDCLUCON,"Call Rate, Uncollateralized Overnight",percent,DAILY,Call Rate,{},20070104,{}\n'
    a = (head.format("2026-12-14T18:46") + row.format("20261214", "0.246")).encode()
    b = (head.format("2026-12-16T00:13") + row.format("20261215", "0.246")).encode()
    c = (head.format("2026-12-16T00:13") + row.format("20261215", "0.247")).encode()
    assert digest(a) != digest(b)
    assert digest(a, "date_valori_boj") == digest(b, "date_valori_boj") == hashlib.sha256(b"20070104,0.246\n").hexdigest()
    assert digest(c, "date_valori_boj") != digest(a, "date_valori_boj")


def test_download_writes_checks_and_skips_files_already_right(tmp_path):
    good = b"contenuto"
    sources = [{"file": "x/a.csv", "url": "https://a", "sha256": hashlib.sha256(good).hexdigest()},
               {"file": "b.csv", "url": "https://b"}]
    calls = []

    def get(url, user_agent=None):
        calls.append(url)
        return good

    assert download(sources, tmp_path, get=get) == 0
    assert (tmp_path / "x" / "a.csv").read_bytes() == good and calls == ["https://a", "https://b"]
    assert download(sources, tmp_path, get=get) == 0
    assert calls == ["https://a", "https://b"]          # entrambi presenti: nessun nuovo download


def test_download_keeps_a_changed_file_but_reports_it(tmp_path, capsys):
    sources = [{"file": "a.csv", "url": "https://a", "sha256": "0" * 64}]
    assert download(sources, tmp_path, get=lambda url, user_agent=None: b"rivisto") == 1
    assert (tmp_path / "a.csv").read_bytes() == b"rivisto"
    assert "DIVERSO" in capsys.readouterr().err


def test_only_transient_errors_are_retried():
    import ssl
    import urllib.error

    from ntsg.scarica import _transient
    assert _transient(urllib.error.HTTPError("u", 503, "", None, None))
    assert _transient(urllib.error.HTTPError("u", 429, "", None, None))
    assert not _transient(urllib.error.HTTPError("u", 403, "", None, None))
    assert not _transient(urllib.error.URLError(ssl.SSLCertVerificationError("certificato")))
    assert _transient(urllib.error.URLError(ConnectionResetError()))
    assert _transient(TimeoutError())
