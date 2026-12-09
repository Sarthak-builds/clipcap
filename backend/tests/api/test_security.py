from app.api.security import RateLimiter, sign, sniff_video, verify

SECRET = "s3cret"  # noqa: S105


def test_verify_accepts_link_when_signature_valid_and_fresh() -> None:
    sig = sign(SECRET, "p1", "srt", expires=1000)
    assert verify(SECRET, "p1", "srt", 1000, sig, now=999)


def test_verify_rejects_link_when_expired() -> None:
    sig = sign(SECRET, "p1", "srt", expires=1000)
    assert not verify(SECRET, "p1", "srt", 1000, sig, now=1001)


def test_verify_rejects_link_when_project_or_format_changed() -> None:
    sig = sign(SECRET, "p1", "srt", expires=1000)
    assert not verify(SECRET, "p2", "srt", 1000, sig, now=1)
    assert not verify(SECRET, "p1", "vtt", 1000, sig, now=1)


def test_verify_rejects_link_when_expiry_extended() -> None:
    sig = sign(SECRET, "p1", "srt", expires=1000)
    assert not verify(SECRET, "p1", "srt", 9999, sig, now=1)


def test_verify_rejects_link_when_secret_differs() -> None:
    sig = sign("other", "p1", "srt", expires=1000)
    assert not verify(SECRET, "p1", "srt", 1000, sig, now=1)


def test_rate_limiter_blocks_when_over_limit_in_window() -> None:
    now = [0.0]
    rl = RateLimiter(limit=2, window_s=60.0, clock=lambda: now[0])
    assert [rl.allow("1.1.1.1") for _ in range(3)] == [True, True, False]


def test_rate_limiter_allows_again_when_window_passed() -> None:
    now = [0.0]
    rl = RateLimiter(limit=1, window_s=60.0, clock=lambda: now[0])
    assert rl.allow("a")
    assert not rl.allow("a")
    now[0] = 61.0
    assert rl.allow("a")


def test_rate_limiter_counts_per_ip_when_two_clients() -> None:
    rl = RateLimiter(limit=1, window_s=60.0, clock=lambda: 0.0)
    assert rl.allow("a")
    assert rl.allow("b")


def test_sniff_accepts_mp4_when_ftyp_present() -> None:
    assert sniff_video(".mp4", b"\x00\x00\x00\x18ftypmp42")
    assert sniff_video(".MOV", b"\x00\x00\x00\x14ftypqt  ")


def test_sniff_rejects_when_extension_not_allowed() -> None:
    assert not sniff_video(".exe", b"\x00\x00\x00\x18ftypmp42")


def test_sniff_rejects_when_magic_bytes_wrong() -> None:
    assert not sniff_video(".mp4", b"MZ\x90\x00 not a video")
    assert not sniff_video(".mp4", b"")
