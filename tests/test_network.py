from reachy_autistic.hormones.network import AHSNetwork


def test_network_clamps_and_runs():
    net = AHSNetwork.from_simple_defaults(base_dt_s=0.1, rng_seed=1)
    for _ in range(200):
        out = net.step({"arousal": 1.0, "curiosity": 0.7}, dt_s=0.1)
        for v in out.values():
            assert 0.0 <= v <= 1.0


def test_network_recovery():
    net = AHSNetwork.from_simple_defaults(base_dt_s=0.1, rng_seed=2)
    # drive hard
    for _ in range(50):
        net.step({"arousal": 1.0, "curiosity": 1.0}, dt_s=0.1)
    # then remove stimulus
    last = None
    for _ in range(80):
        last = net.step({}, dt_s=0.1)
    assert last is not None
    # overwhelm should not stick at 1 forever in this default config
    assert last["overwhelm"] < 0.9
