from app.ratelimit import SlidingWindowLimiter


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(limit=3, window=60.0):
    c = Clock()
    return SlidingWindowLimiter(limit, window, clock=c), c


def test_allows_up_to_limit_then_blocks():
    lim, _ = make(3)
    assert [lim.check("a")[0] for _ in range(4)] == [True, True, True, False]


def test_retry_after_counts_down_to_oldest_hit_expiring():
    lim, c = make(2, 60)
    lim.check("a")
    c.t += 10
    lim.check("a")
    c.t += 5
    allowed, retry = lim.check("a")
    assert not allowed and retry == 45  # first hit (t=0) expires at t=60; now t=15


def test_window_slides():
    lim, c = make(2, 60)
    lim.check("a"); lim.check("a")
    assert not lim.check("a")[0]
    c.t += 61
    assert lim.check("a")[0]


def test_clients_are_independent():
    lim, _ = make(1)
    assert lim.check("a")[0] and lim.check("b")[0]
    assert not lim.check("a")[0]


def test_zero_disables():
    lim, _ = make(0)
    assert all(lim.check("a")[0] for _ in range(1000))


def test_idle_clients_are_swept_so_memory_is_bounded():
    lim, c = make(5, 60)
    for i in range(100):
        lim.check(f"ip{i}")
    c.t += 200
    lim.check("fresh")  # triggers the sweep
    assert set(lim._hits) == {"fresh"}
