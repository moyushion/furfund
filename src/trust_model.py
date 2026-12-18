"""FurFund M4 — abuse / bot detection for the community leaderboard.

Problem
-------
FurFund ranks supporters on a public leaderboard. That creates the classic
"gaming" incentive: an attacker can farm points by scripting donations.
We need a trust score that (a) separates scripted traffic from genuine
supporters and (b) is cheap enough to run on every donation.

Data reality
------------
The competition provides *no* donation telemetry, so we cannot fit a
supervised abuse classifier on real labels. Instead we build a **documented
synthetic generator** that reproduces the behaviour patterns of the attack
families we actually care about, label that traffic, and fit the classifier
against it. The generator, its parameters and the resulting operating point
are published in the notebook so the result is auditable rather than magic.
The production system re-fits the same feature pipeline on live telemetry as
soon as donations exist.

Attacks modelled
----------------
1. ``burst``        -- high-frequency scripted clicker, donates without viewing
2. ``sybil``        -- cluster of sockpuppets: one device, one IP, identical
                        amounts, near-simultaneous donations
3. ``round``        -- round-number spammer farming the leaderboard
4. ``churn``        -- micro-donation spam across many pets (point farming)
5. ``stealth``      -- low-and-slow bot that mimics a human funnel

Legitimate grey-zone traffic (these are the hard negatives that stop us from
shipping a toy model):
6. ``human``        -- ordinary supporter
7. ``captive``      -- real person behind a shared NAT / campus IP
8. ``bulk_admin``   -- a shelter's own admin account that files large,
                        metronomic, round-number monthly gifts in bulk

Because human and bot behaviour genuinely overlap (returning donors donate
without a fresh view, power users browse hundreds of pets a week, a bot can
mimic a funnel), the classes are deliberately *not* linearly separable. The
model has to trade recall against false positives, which is exactly the
decision a real trust team has to make.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

# --------------------------------------------------------------------- events
VIEW, CLICK, SHARE, DONATE = "view", "click", "share", "donate"

ROUND_AMOUNTS = {5, 10, 20, 25, 50, 100, 200, 500}

# ------------------------------------------------------------------- account
@dataclass
class Account:
    aid: str
    kind: str                       # 'human' | attack family
    cluster: str                    # sybil cluster id (or unique for humans)
    created_ts: float
    events: list[tuple[float, str, float]] = field(default_factory=list)
    ips: set[str] = field(default_factory=set)
    devices: set[str] = field(default_factory=set)
    pets: set[str] = field(default_factory=set)


# ------------------------------------------------------------------ generator
def _diurnal_hour(rng: random.Random) -> int:
    """Humans are active in the evening; the distribution is a soft bell."""
    h = rng.gauss(19.5, 3.2)
    return int(min(23, max(0, round(h))))


def _make_human(rng: random.Random, aid: str, created_ts: float) -> Account:
    acc = Account(aid=aid, kind="human", cluster=aid, created_ts=created_ts)
    n_ips = 1 if rng.random() < 0.72 else 2
    for i in range(n_ips):
        acc.ips.add(f"ip-{aid}-{i}")
    acc.devices.add(f"dev-{aid}")
    age_days = rng.lognormvariate(2.6, 1.1)          # median ~14 days
    lifespan = min(age_days, 120.0)
    n_sessions = max(1, int(rng.lognormvariate(0.9, 0.55)))
    t = created_ts
    for _ in range(n_sessions):
        t += rng.expovariate(1.0 / max(lifespan / n_sessions, 0.2))
        if t > created_ts + lifespan:
            break
        ts = t + _diurnal_hour(rng) * 3600 + rng.random() * 3600
        # power users (a small slice) generate a LOT of traffic -> overlaps with bots
        if rng.random() < 0.10:
            n_views = int(rng.lognormvariate(4.2, 0.7)) + 5
        else:
            n_views = int(rng.lognormvariate(1.5, 0.8)) + 1
        for _v in range(n_views):
            ts += rng.lognormvariate(2.2, 1.3)       # ~9 s median gap
            acc.events.append((ts, VIEW, 0.0))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
            if rng.random() < 0.18:
                ts += rng.lognormvariate(1.9, 1.0)
                acc.events.append((ts, CLICK, 0.0))
            if rng.random() < 0.05:
                ts += rng.lognormvariate(1.8, 0.9)
                acc.events.append((ts, SHARE, 0.0))
        p_donate = 1 - math.exp(-0.16 * n_views)
        if rng.random() < p_donate:
            ts += rng.lognormvariate(3.4, 1.1)
            amount = rng.lognormvariate(3.0, 0.55)    # median ~20 RM
            if rng.random() < 0.35:
                amount = float(rng.choice(sorted(ROUND_AMOUNTS)))
            else:
                amount = round(amount, 2)
            acc.events.append((ts, DONATE, amount))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        # returning supporters often land straight on a saved pet page: a
        # donation with NO preceding view inside the window
        if rng.random() < 0.16:
            ts += rng.lognormvariate(3.8, 1.4)
            amount = round(rng.lognormvariate(3.0, 0.6), 2)
            if rng.random() < 0.25:
                amount = float(rng.choice(sorted(ROUND_AMOUNTS)))
            acc.events.append((ts, DONATE, amount))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        t = ts
    return acc


def _make_stealth(rng: random.Random, aid: str, created_ts: float) -> Account:
    """Low-and-slow bot: mimics a human funnel but with machine-perfect amounts
    drawn from a narrow band and no view-before-donate randomness."""
    acc = Account(aid=aid, kind="stealth", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-stealth-{aid}")
    acc.devices.add(f"dev-stealth-{aid}")
    t = created_ts + rng.random() * 86400 * 20
    n_sessions = int(rng.randrange(4, 18))
    for _ in range(n_sessions):
        t += rng.uniform(0.5, 40.0) * 3600
        ts = t
        n_views = int(rng.randrange(2, 9))
        for _v in range(n_views):
            ts += rng.lognormvariate(2.3, 0.5)      # tighter than a human
            acc.events.append((ts, VIEW, 0.0))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        ts += rng.lognormvariate(3.3, 0.6)
        acc.events.append((ts, DONATE, round(rng.uniform(18, 62), 2)))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_volunteer(rng: random.Random, aid: str, created_ts: float) -> Account:
    """LEGITIMATE shelter volunteer: browses hundreds of pets in a couple of
    long sessions, donates a few times. Looks a lot like a clicker bot."""
    acc = Account(aid=aid, kind="volunteer", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-vol-{aid}")
    acc.devices.add(f"dev-vol-{aid}")
    t = created_ts + rng.random() * 30 * 86400
    for _ in range(int(rng.randrange(1, 4))):
        t += rng.uniform(1.0, 60.0) * 3600
        ts = t
        for _v in range(int(rng.randrange(60, 320))):
            ts += rng.uniform(0.8, 6.0)
            acc.events.append((ts, VIEW, 0.0))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        if rng.random() < 0.7:
            ts += rng.uniform(1.0, 20.0)
            acc.events.append((ts, DONATE, round(rng.lognormvariate(3.3, 0.5), 2)))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_regular_giver(rng: random.Random, aid: str, created_ts: float) -> Account:
    """LEGITIMATE regular giver: same round amount every month, browses a bit."""
    acc = Account(aid=aid, kind="regular_giver", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-reg-{aid}")
    acc.devices.add(f"dev-reg-{aid}")
    amount = float(rng.choice([20, 25, 50]))
    t = created_ts + rng.random() * 86400
    for _ in range(int(rng.randrange(3, 14))):
        t += rng.uniform(26.0, 31.0) * 24 * 3600
        for _v in range(int(rng.randrange(0, 7))):
            ts = t + rng.uniform(0, 600)
            acc.events.append((ts, VIEW, 0.0))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        acc.events.append((t + rng.uniform(1, 900), DONATE, amount))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_household(rng: random.Random, hid: str, n_members: int, created_ts: float) -> list[Account]:
    """LEGITIMATE: one household IP, several real accounts (one per family
    member). Overlaps the sybil signature but the devices differ."""
    members = []
    ip = f"ip-home-{hid}"
    for i in range(n_members):
        aid = f"{hid}-{i}"
        acc = Account(aid=aid, kind="household", cluster=f"home-{hid}", created_ts=created_ts + rng.random() * 3600)
        acc.ips.add(ip)
        acc.devices.add(f"dev-{aid}")
        t = created_ts + rng.random() * 30 * 86400
        for _ in range(int(rng.randrange(2, 12))):
            t += rng.uniform(1.0, 200.0) * 3600
            for _v in range(int(rng.randrange(0, 12))):
                acc.events.append((t + rng.uniform(0, 400), VIEW, 0.0))
                acc.pets.add(f"pet-{rng.randrange(4000)}")
            amount = round(rng.lognormvariate(3.0, 0.5), 2)
            if rng.random() < 0.4:
                amount = float(rng.choice(sorted(ROUND_AMOUNTS)))
            acc.events.append((t + rng.uniform(1, 600), DONATE, amount))
            acc.pets.add(f"pet-{rng.randrange(4000)}")
        members.append(acc)
    return members


def _make_bulk_admin(rng: random.Random, aid: str, created_ts: float) -> Account:
    """LEGITIMATE but bot-like: a shelter admin filing consolidated gifts."""
    acc = Account(aid=aid, kind="bulk_admin", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-admin-{aid}")
    acc.devices.add(f"dev-admin-{aid}")
    t = created_ts
    for _ in range(int(rng.randrange(6, 22))):
        t += rng.uniform(27.0, 30.5) * 24 * 3600     # roughly monthly
        amount = float(rng.choice([200, 500, 1000]))
        acc.events.append((t, DONATE, amount))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_burst(rng: random.Random, aid: str, created_ts: float) -> Account:
    acc = Account(aid=aid, kind="burst", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-bot-{aid}")
    acc.devices.add(f"dev-bot-{aid}")
    t = created_ts + rng.random() * 3600
    n = int(rng.randrange(120, 400))
    gap = rng.uniform(2.0, 9.0)
    for _ in range(n):
        t += gap * rng.uniform(0.85, 1.15)
        acc.events.append((t, VIEW, 0.0))
        if rng.random() < 0.35:                     # donates with little browsing
            t += gap
            acc.events.append((t, DONATE, float(rng.choice([10, 20, 50, 100]))))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_sybil_cluster(rng: random.Random, cid: str, n_members: int, created_ts: float) -> list[Account]:
    members: list[Account] = []
    ip = f"ip-sybil-{cid}"
    device = f"dev-sybil-{cid}"
    amount = float(rng.choice([20, 50, 100]))
    base = created_ts + rng.random() * 3600
    for i in range(n_members):
        aid = f"{cid}-{i}"
        acc = Account(aid=aid, kind="sybil", cluster=cid, created_ts=created_ts + rng.random() * 600)
        acc.ips.add(ip)
        acc.devices.add(device)
        t = base + i * rng.uniform(0.5, 6.0)       # near-simultaneous
        acc.events.append((t, VIEW, 0.0))
        t += rng.uniform(0.2, 3.0)
        acc.events.append((t, DONATE, amount))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
        members.append(acc)
    return members


def _make_round(rng: random.Random, aid: str, created_ts: float) -> Account:
    acc = Account(aid=aid, kind="round", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-bot-{aid}")
    acc.devices.add(f"dev-bot-{aid}")
    t = created_ts
    for _ in range(int(rng.randrange(20, 80))):
        t += rng.uniform(5.0, 6.5) * 3600            # metronomic cadence
        acc.events.append((t, DONATE, float(rng.choice([10, 20, 50]))))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_churn(rng: random.Random, aid: str, created_ts: float) -> Account:
    acc = Account(aid=aid, kind="churn", cluster=aid, created_ts=created_ts)
    acc.ips.add(f"ip-bot-{aid}")
    acc.devices.add(f"dev-bot-{aid}")
    t = created_ts
    for _ in range(int(rng.randrange(60, 220))):
        t += rng.uniform(20.0, 400.0)
        acc.events.append((t, DONATE, float(rng.choice([1, 2, 3, 5]))))
        acc.pets.add(f"pet-{rng.randrange(4000)}")
    return acc


def _make_captive(rng: random.Random, aid: str, created_ts: float) -> Account:
    """Hard negative: a real person behind a shared NAT / campus IP."""
    acc = _make_human(rng, aid, created_ts)
    acc.kind = "captive"
    return acc


def generate_accounts(n_humans=1300, n_captive=120, seed=20261217, label_noise=0.02) -> list[Account]:
    rng = random.Random(seed)
    accounts: list[Account] = []
    t0 = 1_700_000_000.0
    for i in range(n_humans):
        accounts.append(_make_human(rng, f"h{i}", t0 + rng.random() * 20 * 86400))
    for i in range(n_captive):
        acc = _make_captive(rng, f"c{i}", t0 + rng.random() * 20 * 86400)
        acc.ips = {f"ip-nat-{rng.randrange(8)}"} if i % 3 == 0 else acc.ips
        accounts.append(acc)
    for i in range(45):
        accounts.append(_make_bulk_admin(rng, f"g{i}", t0 + rng.random() * 20 * 86400))
    for i in range(90):
        accounts.append(_make_volunteer(rng, f"v{i}", t0 + rng.random() * 30 * 86400))
    for i in range(90):
        accounts.append(_make_regular_giver(rng, f"q{i}", t0 + rng.random() * 20 * 86400))
    for hid in range(55):
        accounts.extend(_make_household(rng, f"hh{hid}", rng.randrange(2, 4), t0 + rng.random() * 20 * 86400))
    for i in range(70):
        accounts.append(_make_burst(rng, f"b{i}", t0 + rng.random() * 20 * 86400))
    for i in range(40):
        accounts.append(_make_round(rng, f"r{i}", t0 + rng.random() * 20 * 86400))
    for i in range(40):
        accounts.append(_make_churn(rng, f"m{i}", t0 + rng.random() * 20 * 86400))
    for i in range(45):
        accounts.append(_make_stealth(rng, f"l{i}", t0 + rng.random() * 20 * 86400))
    for c in range(60):
        cid = f"s{c}"
        accounts.extend(_make_sybil_cluster(rng, cid, rng.randrange(3, 9), t0 + rng.random() * 20 * 86400))
    rng.shuffle(accounts)
    return accounts


# ------------------------------------------------------------------- features
FEATURE_NAMES = [
    "n_events",
    "n_donations",
    "n_views",
    "events_per_hour",
    "max_events_per_minute",
    "median_gap_sec",
    "gap_cv",
    "gap_entropy",
    "amount_entropy",
    "amount_cv",
    "frac_round_amount",
    "frac_same_amount",
    "views_per_donation",
    "frac_donate_without_view",
    "distinct_ips",
    "max_accounts_per_ip",
    "max_accounts_per_device",
    "accounts_sharing_ip_group",
    "account_age_days_at_first_donation",
    "donations_per_day_of_age",
    "distinct_pets_sponsored",
    "frac_tiny_amount",
    "hour_entropy",
    "night_fraction",
    "same_amount_to_all_pets",
]


def _entropy(counts: np.ndarray) -> float:
    tot = counts.sum()
    if tot <= 0:
        return 0.0
    p = counts[counts > 0] / tot
    return float(-(p * np.log(p)).sum())


def extract_features(acc: Account, ip_counts: dict[str, int], dev_counts: dict[str, int]) -> dict[str, float]:
    ev = sorted(acc.events, key=lambda e: e[0])
    n_ev = len(ev)
    don = [(t, a) for t, k, a in ev if k == DONATE]
    views = [t for t, k, a in ev if k == VIEW]
    gaps = np.diff([e[0] for e in ev]) if n_ev > 1 else np.array([0.0])

    nonzero_gaps = gaps[gaps > 0]
    med_gap = float(np.median(nonzero_gaps)) if nonzero_gaps.size else 0.0
    gap_cv = float(np.std(nonzero_gaps) / (np.mean(nonzero_gaps) + 1e-6)) if nonzero_gaps.size else 0.0

    # discretised inter-event gap entropy (10 log-spaced buckets)
    if nonzero_gaps.size:
        buckets = np.clip(np.log10(nonzero_gaps + 1) * 2, 0, 11).astype(int)
        gap_ent = _entropy(np.bincount(buckets, minlength=12).astype(float))
    else:
        gap_ent = 0.0

    amounts = np.array([a for _, a in don], dtype=float)
    if amounts.size:
        amt_counts = np.bincount(np.round(amounts).astype(int), minlength=1024).astype(float)
        amount_ent = _entropy(amt_counts)
        amount_cv = float(np.std(amounts) / (np.mean(amounts) + 1e-6))
        frac_round = float(np.mean([a in ROUND_AMOUNTS for a in amounts]))
        vals, counts = np.unique(amounts, return_counts=True)
        frac_same = float(counts.max() / len(amounts))
        frac_tiny = float(np.mean(amounts <= 5))
    else:
        amount_ent = amount_cv = frac_round = frac_same = frac_tiny = 0.0

    if n_ev:
        span_h = max((ev[-1][0] - ev[0][0]) / 3600.0, 1e-3)
        events_per_hour = n_ev / span_h
    else:
        events_per_hour = 0.0

    # max events inside any 60 s window
    max_per_min = 0
    if n_ev:
        times = [e[0] for e in ev]
        j = 0
        for i in range(len(times)):
            while times[i] - times[j] > 60.0:
                j += 1
            max_per_min = max(max_per_min, i - j + 1)

    views_per_donation = len(views) / max(len(don), 1)
    frac_no_view = 0.0
    if don:
        first_view = views[0] if views else None
        frac_no_view = float(np.mean([(first_view is None) or (t < first_view) for t, _ in don]))

    hours = np.array([int((t // 3600) % 24) for t, _, _ in ev]) if n_ev else np.array([])
    hour_ent = _entropy(np.bincount(hours, minlength=24).astype(float)) if hours.size else 0.0
    night_frac = float(np.mean((hours >= 0) & (hours < 6))) if hours.size else 0.0

    first_donation = don[0][0] if don else (ev[0][0] if ev else acc.created_ts)
    age_days = max((first_donation - acc.created_ts) / 86400.0, 0.0)

    pets = set(acc.pets)
    same_amount_to_all = 0.0
    if amounts.size and len(pets) > 1:
        same_amount_to_all = frac_same

    return {
        "n_events": float(n_ev),
        "n_donations": float(len(don)),
        "n_views": float(len(views)),
        "events_per_hour": events_per_hour,
        "max_events_per_minute": float(max_per_min),
        "median_gap_sec": med_gap,
        "gap_cv": gap_cv,
        "gap_entropy": gap_ent,
        "amount_entropy": amount_ent,
        "amount_cv": amount_cv,
        "frac_round_amount": frac_round,
        "frac_same_amount": frac_same,
        "views_per_donation": views_per_donation,
        "frac_donate_without_view": frac_no_view,
        "distinct_ips": float(len(acc.ips)),
        "max_accounts_per_ip": float(max((ip_counts.get(i, 1) for i in acc.ips), default=1)),
        "max_accounts_per_device": float(max((dev_counts.get(d, 1) for d in acc.devices), default=1)),
        "accounts_sharing_ip_group": float(len(acc.ips) * max((ip_counts.get(i, 1) for i in acc.ips), default=1)),
        "account_age_days_at_first_donation": age_days,
        "donations_per_day_of_age": float(len(don) / max(age_days, 0.25)),
        "distinct_pets_sponsored": float(len(pets)),
        "frac_tiny_amount": frac_tiny,
        "hour_entropy": hour_ent,
        "night_fraction": night_frac,
        "same_amount_to_all_pets": same_amount_to_all,
    }


LEGIT_KINDS = ("human", "captive", "bulk_admin", "volunteer", "regular_giver", "household")
ATTACK_KINDS = ("burst", "sybil", "round", "churn", "stealth")


def build_dataset(accounts: list[Account], label_noise: float = 0.0, seed: int = 0):
    """Return (X, y, groups, kinds, feature_names). y: 1 == abusive.

    ``label_noise`` flips a small fraction of labels: in the field nobody
    labels abuse traffic perfectly, and a model that scores AUC 1.0 against
    noise-free labels is telling us nothing.
    """
    rng = random.Random(seed + 7717)
    ip_counts: dict[str, int] = {}
    dev_counts: dict[str, int] = {}
    for a in accounts:
        for ip in a.ips:
            ip_counts[ip] = ip_counts.get(ip, 0) + 1
        for d in a.devices:
            dev_counts[d] = dev_counts.get(d, 0) + 1

    rows, labels, groups, kinds = [], [], [], []
    for a in accounts:
        rows.append(extract_features(a, ip_counts, dev_counts))
        lab = 0 if a.kind in LEGIT_KINDS else 1
        if label_noise > 0 and rng.random() < label_noise:
            lab = 1 - lab
        labels.append(lab)
        groups.append(a.cluster)
        kinds.append(a.kind)
    X = np.array([[r[f] for f in FEATURE_NAMES] for r in rows], dtype=float)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    return X, np.array(labels), np.array(groups), np.array(kinds), FEATURE_NAMES


def feature_row_from_events(events, ips, devices, account_created_ts, ip_counts=None, dev_counts=None):
    """Same features, computed from a raw event list (used by the live app)."""
    acc = Account(aid="live", kind="live", cluster="live", created_ts=account_created_ts,
                  events=list(events), ips=set(ips), devices=set(devices))
    ip_counts = ip_counts or {}
    dev_counts = dev_counts or {}
    for ip in acc.ips:
        ip_counts[ip] = ip_counts.get(ip, 0) + 1
    for d in acc.devices:
        dev_counts[d] = dev_counts.get(d, 0) + 1
    f = extract_features(acc, ip_counts, dev_counts)
    return {k: float(v) for k, v in f.items()}
