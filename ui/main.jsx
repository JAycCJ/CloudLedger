import cloudResults from "./aws-results.json";
import React, { useState as state, useEffect as effect } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Upload,
  Download,
  Activity,
  Table2,
  LogOut,
  ArrowRight,
  FileSpreadsheet,
  CheckCircle2,
  Search,
  X,
  History,
  AlertCircle,
  FlaskConical,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";

async function api(path, body, key) {
  const headers = { "X-Ledger": "local" };
  if (key) headers["Idempotency-Key"] = key;
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers,
    body,
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error);
  return data;
}
const brand = (
  <strong className="brand">
    <Layers />
    CloudLedger
  </strong>
);
function Login({ login }) {
  const [register, toggle] = state(false),
    [error, set] = state("");
  async function submit(action, fields = {}) {
    try {
      await login({ action, ...fields });
    } catch (e) {
      set(e.message);
    }
  }
  return (
    <main className="landing">
      <section>
        {brand}
        <div>
          <small>FINANCE OPERATIONS</small>
          <h1>
            Every payment
            <br />
            accounted for<span>.</span>
          </h1>
          <p>
            Match invoices to payments, investigate exceptions and export a
            detailed reconciliation report.
          </p>
          <button className="lime" onClick={() => submit("demo")}>
            Explore demo <ArrowRight />
          </button>
        </div>
        <footer>Local workspace &nbsp; / &nbsp; Synthetic data only</footer>
      </section>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit(
            register ? "register" : "login",
            Object.fromEntries(new FormData(e.target)),
          );
        }}
      >
        <h2>{register ? "Create account" : "Welcome back"}</h2>
        <p>Access your local workspace.</p>
        <label>
          Username
          <input required name="user" autoComplete="username" />
        </label>
        <label>
          Password
          <input
            required
            type="password"
            name="password"
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button>
          {register ? "Create account" : "Sign in"}
          <ArrowRight />
        </button>
        <button
          type="button"
          className="text"
          onClick={() => {
            toggle(!register);
            set("");
          }}
        >
          {register ? "Back to sign in" : "Create local account"}
        </button>
      </form>
    </main>
  );
}

function CloudResults() {
  return (
    <article>
      <small>AWS SYDNEY · 16 DEC 2026</small>
      <h2>Live infrastructure test results</h2>
      <p>
        Three recorded bursts of 90 synthetic jobs on t3.micro instances. All
        270 reports matched the local reference. Each configuration ran once.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Configuration</th>
              <th>Batch time</th>
              <th>P95 wait</th>
              <th>P95 total</th>
              <th>Jobs / min</th>
            </tr>
          </thead>
          <tbody>
            {cloudResults.map((r) => (
              <tr key={r.label}>
                <td>{r.label}</td>
                <td>{r.seconds}s</td>
                <td>{r.wait}s</td>
                <td>{r.total}s</td>
                <td>{r.perMinute}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        The scale-out run finished later than the single-worker run. The second
        worker picked up work late in the burst. Rates describe these short
        batches, not sustained throughput.
      </p>
    </article>
  );
}

function Lab() {
  const [data, set] = state(null),
    [scenario, select] = state("mixed"),
    [price, rate] = state("0.10");
  effect(() => {
    api("lab")
      .then(set)
      .catch(() => set({}));
  }, []);
  if (!data?.mixed) return <p>{data ? "No benchmark data." : "Loading…"}</p>;
  const rows = data[scenario],
    max = Math.max(...rows.map((r) => r.wait));
  return (
    <>
      <div className="row">
        <h1>Scaling lab</h1>
        <a className="btn" href="/story.html" target="_blank" rel="noreferrer">
          Replay AWS experiment ↗
        </a>
      </div>
      <CloudResults />
      <br />
      <small>OFFLINE SIMULATION</small>
      <p>
        Compare capacity policies on identical synthetic workloads. Each result
        averages 30 runs of 360 jobs.
      </p>
      <div className="row">
        <select
          aria-label="Scenario"
          value={scenario}
          onChange={(e) => select(e.target.value)}
        >
          <option value="mixed">Mixed workloads</option>
          <option value="reversed">Reversed predictions</option>
          <option value="blind">No size signal</option>
          <option value="uniform">Uniform workloads</option>
        </select>
        <label>
          USD per worker-hour{" "}
          <input
            type="number"
            min="0"
            step=".01"
            value={price}
            onChange={(e) => rate(e.target.value)}
          />
        </label>
      </div>
      <article>
        <h3>P95 queue wait · seconds</h3>
        {rows.map((r) => (
          <div className="bar" key={r.policy}>
            {r.policy}
            <div>
              <i style={{ width: (r.wait / max) * 100 + "%" }} />
            </div>
            <b>{r.wait}s</b>
          </div>
        ))}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Policy</th>
                <th>Wait &gt; 120s</th>
                <th>Hours / 1k</th>
                <th>USD / 1k</th>
                <th>Fallback ticks</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.policy}>
                  <td>{r.policy}</td>
                  <td>{r.late}%</td>
                  <td>{r.hours}</td>
                  <td>{(Math.max(0, price) * r.hours).toFixed(2)}</td>
                  <td>{r.fallback}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>
      <p>
        Adaptive scaling falls back to queue length when recent runtime
        estimates perform worse than a constant 18 seconds. Each tick spans 30
        seconds. The illustrative rate covers compute only. No AWS charges are
        measured.
      </p>
    </>
  );
}

function Evidence({ job, record, close }) {
  const [lines, load] = state(null);
  const dialog = React.useRef(null);
  effect(() => {
    dialog.current.showModal();
    const { invoice, vendor, currency } = record;
    api(
      "jobs/" +
        job.id +
        "/evidence?" +
        new URLSearchParams({ invoice, vendor, currency }),
    )
      .then((r) => load(r.lines))
      .catch(() => load([]));
  }, []);
  return (
    <dialog ref={dialog} onClose={close} aria-label="Source entries">
      <div className="row">
        <small>SOURCE ENTRIES</small>
        <button
          onClick={() => dialog.current.close()}
          aria-label="Close entries"
        >
          <X />
        </button>
      </div>
      <h2>{record.invoice}</h2>
      <p>
        {record.vendor} · {record.currency} · {record.status}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Row</th>
              <th>Entry</th>
              <th>Reference</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {lines?.map((l) => (
              <tr key={l.row}>
                <td>{l.row}</td>
                <td>{l.kind}</td>
                <td>{l.reference || "—"}</td>
                <td>{(l.cents / 100).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!lines?.length && <p>{lines ? "Source unavailable" : "Loading…"}</p>}
      <p>
        Payments minus invoices = {record.currency}{" "}
        {(record.delta / 100).toFixed(2)}. Repeated references require review.
        All entries remain in the totals.
      </p>
    </dialog>
  );
}

function Report({ job }) {
  const [record, inspect] = state(null);
  const [rows, load] = state(null),
    [filter, set] = state("All"),
    [query, search] = state(""),
    [page, move] = state(0);
  effect(() => {
    api("jobs/" + job.id)
      .then((x) => load(x.rows))
      .catch(() => load([]));
  }, []);
  if (!rows?.length)
    return <p>{rows ? "Report unavailable." : "Loading report…"}</p>;
  const matched = job.total - job.issues,
    pct = Math.round((100 * matched) / job.total);
  const list = rows.filter(
    (r) =>
      (filter === "All" ||
        (filter === "Matched") === (r.status === "Matched")) &&
      (r.invoice + " " + r.vendor + " " + r.status)
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const money = (x) =>
    (x / 100).toLocaleString("en-AU", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  return (
    <>
      {record && (
        <Evidence job={job} record={record} close={() => inspect(null)} />
      )}
      <div className="stats">
        <section>
          <small>INVOICE GROUPS</small>
          <strong>{job.total.toLocaleString()}</strong>
          <span>
            {job.attempt} processing attempt{job.attempt === 1 ? "" : "s"}
          </span>
        </section>
        <section>
          <small>
            <CheckCircle2 /> MATCHED
          </small>
          <strong>{matched.toLocaleString()}</strong>
          <span>Fully reconciled</span>
        </section>
        <section>
          <small>
            <AlertCircle /> EXCEPTIONS
          </small>
          <strong>{job.issues.toLocaleString()}</strong>
          <span>Requires review</span>
        </section>
        <section className="rate">
          <div>
            <small>MATCH RATE</small>
            <strong>{pct}%</strong>
          </div>
          <div className="ring" style={{ "--pct": pct + "%" }} />
        </section>
      </div>
      <article>
        <div className="row">
          <h3>Reconciliation details</h3>
          <a className="btn" href={"/api/jobs/" + job.id + "/report.csv"}>
            <Download />
            Export CSV
          </a>
        </div>
        <div className="row">
          <div className="tabs">
            {["All", "Exceptions", "Matched"].map((f) => (
              <button
                key={f}
                className={filter === f ? "active" : ""}
                onClick={() => {
                  set(f);
                  move(0);
                }}
              >
                {f}
              </button>
            ))}
          </div>
          <label className="search">
            <Search />
            <input
              placeholder="Search records"
              aria-label="Search records"
              value={query}
              onChange={(e) => {
                search(e.target.value);
                move(0);
              }}
            />
          </label>
        </div>
        <div className="scroll ledger">
          <table>
            <thead>
              <tr>
                {[
                  "Invoice",
                  "Vendor",
                  "Currency",
                  "Expected",
                  "Paid",
                  "Difference",
                  "Status",
                ].map((s) => (
                  <th key={s}>{s}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {list.slice(page * 10, page * 10 + 10).map((r) => (
                <tr key={JSON.stringify([r.invoice, r.vendor, r.currency])}>
                  <td data-label="Invoice">
                    <button className="source" onClick={() => inspect(r)}>
                      {r.invoice}
                    </button>
                  </td>
                  <td data-label="Vendor">{r.vendor}</td>
                  <td data-label="Currency">{r.currency}</td>
                  <td data-label="Expected">{money(r.expected)}</td>
                  <td data-label="Paid">{money(r.paid)}</td>
                  <td data-label="Difference">{money(r.delta)}</td>
                  <td data-label="Status">
                    <span className={r.status === "Matched" ? "ok" : "warn"}>
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="row foot">
          <span>
            {list.length
              ? page * 10 +
                1 +
                "–" +
                Math.min(page * 10 + 10, list.length) +
                " of " +
                list.length
              : "No records found"}
          </span>
          <div className="row">
            <button disabled={!page} onClick={() => move(page - 1)}>
              Previous
            </button>
            <button
              disabled={(page + 1) * 10 >= list.length}
              onClick={() => move(page + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </article>
    </>
  );
}

function Desk({ user, logout }) {
  const [tab, nav] = state("Overview"),
    [jobs, set] = state(null),
    [current, choose] = state(""),
    [error, fail] = state(""),
    [busy, lock] = state(false);
  const demo = user.startsWith("demo-");
  async function upload(file) {
    lock(true);
    fail("");
    const body = new FormData();
    if (file) body.append("file", file);
    else body.append("sample", "1");
    try {
      const job = await api("jobs", body, crypto.randomUUID());
      choose(job.id);
      nav("Overview");
      set((await api("jobs")).jobs);
    } catch (e) {
      fail(e.message);
    } finally {
      lock(false);
    }
  }
  effect(() => {
    let alive = true,
      timer;
    async function poll() {
      try {
        const { jobs } = await api("jobs");
        if (alive) set(jobs);
      } catch (e) {
        if (alive) fail(e.message);
      }
      if (alive) timer = setTimeout(poll, 1500);
    }
    poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, []);
  const job = jobs?.find((j) => j.id === current) || jobs?.[0];
  return (
    <>
      <header>
        {brand}
        <nav>
          {[
            ["Overview", Table2],
            ["History", History],
            ["Scaling lab", FlaskConical],
          ].map(([t, Icon]) => (
            <button
              key={t}
              onClick={() => nav(t)}
              className={tab === t ? "selected" : ""}
            >
              <Icon />
              {t}
            </button>
          ))}
        </nav>
        <button
          className="user"
          title="Sign out"
          aria-label="Sign out"
          onClick={logout}
        >
          {demo ? "Demo" : user}
          <LogOut />
        </button>
      </header>
      <main>
        {error && (
          <p role="alert">
            {error}{" "}
            <button className="text" onClick={() => fail("")}>
              <X />
            </button>
          </p>
        )}
        {tab === "Scaling lab" ? (
          <Lab />
        ) : (
          <>
            <div className="row heading">
              <div>
                <small>
                  <Activity /> LOCAL WORKSPACE
                </small>
                <h1>{tab === "History" ? "Run history" : "Reconciliation"}</h1>
              </div>
              <div className="row">
                {jobs?.length > 0 && (
                  <button
                    disabled={busy}
                    className="text"
                    onClick={() => upload()}
                  >
                    Run sample
                  </button>
                )}
                <label className="btn primary">
                  <Upload />
                  Upload ledger
                  <input
                    className="file"
                    type="file"
                    disabled={busy}
                    accept=".csv,.xlsx"
                    onChange={(e) => {
                      if (e.target.files.length) upload(e.target.files[0]);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>
            </div>
            {jobs === null ? (
              <p>Loading…</p>
            ) : !jobs.length ? (
              <article className="empty">
                <FileSpreadsheet />
                <h2>Reconcile your first ledger</h2>
                <p>
                  Upload a synthetic CSV or XLSX file, or try 120 sample invoice
                  groups.
                </p>
                <button disabled={busy} onClick={() => upload()}>
                  Run sample <ArrowRight />
                </button>
                <a href="/api/template">Download template</a>
              </article>
            ) : tab === "History" ? (
              <article>
                {jobs.map((j) => (
                  <button
                    className="history"
                    key={j.id}
                    onClick={() => {
                      choose(j.id);
                      nav("Overview");
                    }}
                  >
                    <FileSpreadsheet />
                    <b>{j.name}</b>
                    {new Date(j.created * 1000).toLocaleString()}
                    <span>{j.status}</span>
                    <ArrowRight />
                  </button>
                ))}
              </article>
            ) : (
              <>
                <div className="meta">
                  <FileSpreadsheet />
                  {job.name} · {new Date(job.created * 1000).toLocaleString()} ·{" "}
                  {job.status}
                </div>
                {job.status === "Completed" ? (
                  <Report key={job.id} job={job} />
                ) : (
                  <article className="empty">
                    <h2>{job.status}</h2>
                    <p>
                      {job.error ||
                        "Waiting for the worker to publish a report."}
                    </p>
                    {job.status === "Failed" && (
                      <button
                        onClick={async () => {
                          try {
                            await api("jobs/" + job.id + "/retry", {});
                            set((await api("jobs")).jobs);
                          } catch (e) {
                            fail(e.message);
                          }
                        }}
                      >
                        Retry
                      </button>
                    )}
                  </article>
                )}
              </>
            )}
            <footer>
              Use synthetic data only · 5 MB request limit ·{" "}
              <a href="/api/template">CSV template</a>
              {demo ? " · Demo access ends on sign out." : ""}
            </footer>
          </>
        )}
      </main>
    </>
  );
}
function App() {
  const [user, set] = state(undefined);
  effect(() => {
    api("session")
      .then((x) => set(x.user))
      .catch(() => set(null));
  }, []);
  async function login(data) {
    set((await api("session", data)).user);
  }
  if (user === undefined) return null;
  return user ? (
    <Desk user={user} logout={() => login({ action: "logout" })} />
  ) : (
    <Login login={login} />
  );
}
createRoot(document.getElementById("root")).render(<App />);
