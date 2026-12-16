-- Nearest-rank p95. Keep queue time separate from execution time.
WITH ranked AS (
    SELECT *,
           COUNT(*) OVER (PARTITION BY mode) AS n,
           ROW_NUMBER() OVER (PARTITION BY mode ORDER BY wait_s, sequence) AS position
    FROM jobs
)
SELECT mode, COUNT(*) AS jobs, SUM(verified) AS matched,
       ROUND(MAX(submitted_s + total_s), 2) AS batch_s,
       ROUND(MAX(CASE WHEN position = (95 * n + 99) / 100 THEN wait_s END), 2) AS p95_wait_s,
       ROUND(MIN(CASE WHEN worker = 2 THEN submitted_s + wait_s END), 2) AS worker_2_start_s,
       SUM(worker = 2) AS worker_2_jobs
FROM ranked
GROUP BY mode
ORDER BY batch_s;
