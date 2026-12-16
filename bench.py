"""Offline capacity planning for synthetic document jobs. No AWS access."""
import json
from pathlib import Path
import math
import random
import statistics
from collections import deque
from dataclasses import dataclass

TARGET = 120
PERIOD = 30
MIN, MAX = 2, 12
POLICIES = ("fixed-max", "queue-count", "estimated-work", "adaptive")


@dataclass(frozen=True)
class Job:
    arrival: int
    seconds: int
    estimate: int


def fit(seed):
    # Least squares fit on independent synthetic size/runtime observations.
    rng = random.Random(10000 + seed)
    x = [rng.randint(1, 20) for _ in range(200)]
    y = [2*size*rng.uniform(.5, 1.5) for size in x]
    slope = statistics.covariance(x, y) / statistics.variance(x)
    intercept = statistics.mean(y) - slope * statistics.mean(x)
    return lambda size: max(1, round(intercept + slope * size))


def workload(seed, scenario):
    rng = random.Random(seed)
    predict = fit(seed)
    jobs = []
    for burst in range(6):
        for _ in range(60):
            # Estimate from synthetic size class only. Runtime is hidden from policy.
            size = 18 if scenario == "uniform" else (4 if burst % 2 == 0 else 32)
            duration = rng.randint(size // 2, size * 3 // 2)
            estimate = 18 if scenario == "blind" else size
            if scenario == "reversed":
                estimate = 36 - size
            estimate = predict(estimate / 2) if scenario != "blind" else 18
            jobs.append(Job(300 * burst, duration, estimate))
    return jobs


def capacity(policy, queue):
    if policy == "fixed-max":
        return MAX
    if policy == "queue-count":
        work = 18 * len(queue)  # same expected mean across all six bursts
    elif policy == "estimated-work":
        work = sum(j.estimate for j in queue)
    else:
        raise ValueError(policy)
    return min(MAX, max(MIN, math.ceil(work / TARGET)))


def replay(jobs, policy, startup):
    arrivals = deque(jobs)
    queue = deque()
    # One slot per worker. Times denote availability, including startup.
    ready = [0] * (MAX if policy == "fixed-max" else MIN)
    waits = []
    running = []
    errors = deque(maxlen=60)
    fallback_ticks = 0
    now = billed = 0
    while arrivals or queue or any(t > now for t in ready) or now < 1800:
        while arrivals and arrivals[0].arrival <= now:
            queue.append(arrivals.popleft())
        if now % PERIOD == 0:
            # Only completed jobs can inform drift detection.
            for end, job in running:
                if end <= now:
                    errors.append(abs(job.seconds-job.estimate) - abs(job.seconds-18))
            running = [(end, job) for end, job in running if end > now]
            rule = policy
            if policy == "adaptive":
                drift = len(errors) >= 10 and sum(errors) > 0
                rule = "queue-count" if drift else "estimated-work"
                fallback_ticks += int(drift)
            desired = capacity(rule, queue)
            ready.extend([now + startup] * max(0, desired - len(ready)))
        for i, available in enumerate(ready):
            if queue and available <= now:
                job = queue.popleft()
                waits.append(now - job.arrival)
                ready[i] = now + job.seconds
                running.append((ready[i], job))
        if now % PERIOD == 0:
            # Offer newly ready slots to queued jobs before removing idle capacity.
            ready.sort(reverse=True)
            while len(ready) > desired and ready[-1] <= now:
                ready.pop()
        billed += len(ready)
        now += 1
    assert len(waits) == len(jobs)
    return (sorted(waits)[math.ceil(.95 * len(waits)) - 1],
            100 * sum(w > TARGET for w in waits) / len(waits),
            billed * 1000 / (3600 * len(waits)), fallback_ticks)


if __name__ == '__main__':
    report = {}
    for scenario in ('mixed', 'reversed', 'blind', 'uniform'):
        results = []
        for policy in POLICIES:
            trials = [replay(workload(seed, scenario), policy, 60) for seed in range(30)]
            means = [round(statistics.mean(col), 2) for col in zip(*trials)]
            results.append(dict(zip(('policy','wait','late','hours','fallback'), [policy]+means)))
        report[scenario] = results
    Path('benchmark.json').write_text(json.dumps(report, indent=2)+'\n')
