from cloud.performance import report
from cloud.summarize import summarize


def test_sql_matches_independent_python_summary():
    trials = {row["mode"]: row for row in report()}
    assert set(trials) == {"one", "adaptive", "two"}
    for mode, expected in zip(("one", "adaptive", "two"), summarize()):
        row = trials[mode]
        assert row["jobs"] == row["matched"] == 90
        assert row["batch_s"] == expected["seconds"]
        assert row["p95_wait_s"] == expected["wait"]
        assert row["worker_2_jobs"] == expected["workerJobs"][1]
    assert trials["one"]["worker_2_start_s"] is None
    assert trials["adaptive"]["worker_2_start_s"] == 26.54
