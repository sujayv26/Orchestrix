import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { BarChart3, Timer } from "lucide-react";
import { apiRead, apiWrite, decodeEmpty, id, list, name, object, invalid } from "@/lib/api";
import { useAction } from "@/lib/use-action";
import { useInbox } from "@/lib/use-inbox";
import { Button, Input } from "./ui/controls";
import { Dialog } from "./ui/dialog";
import { ActionFeedback } from "./ui/state";
import "./analytics.css";

const labels: Record<string, string> = {
  active: "Active users",
  runtime: "Median run (ms)",
  reviewtime: "Median review (s)",
  verified: "Verified registrations",
  activated: "Workspace activation",
  onboarded: "Project onboarding",
  eligible: "Eligible for day 7",
  retained: "Returned on day 7",
  workspaces: "Workspaces created",
  projects: "Projects created",
  tasks: "Task changes",
  dependencies: "Dependency changes",
  impact: "Impact analyses",
  search: "Evidence searches",
  blocker: "Blocker runs",
  runs: "Workflow runs",
  completed: "Completed runs",
  failed: "Failed runs",
  clarification: "Clarifications",
  submitted: "Proposals submitted",
  decisions: "Decisions",
  applied: "Approved and applied",
  rejected: "Rejected",
  changes_requested: "Changes requested",
  pilot: "Pilot pairs",
};
const tasks: Record<string, string> = {
  dependency: "Dependency analysis",
  assessment: "Blocker assessment",
  resolution: "Blocker resolution",
  preparation: "Proposal preparation",
  review: "Proposal review",
};
function number(v: unknown) {
  return typeof v === "number" && Number.isFinite(v) ? v : invalid();
}
function optional(v: unknown) {
  return v === null ? null : number(v);
}
function counts(v: unknown): Record<string, number> {
  return Object.fromEntries(Object.entries(object(v)).map(([k, x]) => [k, number(x)]));
}
function decode(value: unknown) {
  const v = object(value);
  return {
    population: name(v.population),
    accounts: number(v.accounts),
    dau: number(v.dau),
    wau: number(v.wau),
    mau: number(v.mau),
    personal: number(v.personal),
    team: number(v.team),
    cohort: number(v.cohort),
    returned: number(v.returned),
    newUsers: number(v.new),
    converted: number(v.converted),
    activated: number(v.activated),
    onboarded: number(v.onboarded),
    duration: optional(v.duration),
    turnaround: optional(v.turnaround),
    totals: counts(v.totals),
    days: list(v.days, (x) => {
      const d = object(x);
      return { date: name(d.date), counts: counts(d.counts) };
    }),
    pilot: list(v.pilot, (x) => {
      const r = object(x);
      return {
        task: name(r.task),
        n: number(r.n),
        valid: number(r.valid),
        manual: optional(r.manual),
        assisted: optional(r.assisted),
        savings: optional(r.savings),
        rating: number(r.rating),
        correct: [number(r.manualCorrect), number(r.assistedCorrect)],
        corrections: [number(r.manualCorrections), number(r.assistedCorrections)],
      };
    }),
  };
}
export function Analytics({ actor, space }: { actor: string; space?: string }) {
  const [range, setRange] = useState("30");
  const [metric, setMetric] = useState("active");
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: space
      ? ["authorized", actor, "workspace", space, "measurement", range]
      : ["authorized", actor, "measurement", range],
    enabled: open,
    retry: false,
    gcTime: 0,
    queryFn: ({ signal }) =>
      apiRead(
        "/beta/analytics?days=" + range + (space ? "&space=" + id(space) : ""),
        decode,
        signal,
      ),
  });
  const r = query.isFetching ? undefined : query.data;
  const timed = metric === "runtime" || metric === "reviewtime";
  const peak = Math.max(1, ...(r?.days.map((d) => d.counts[metric] ?? 0) ?? []));
  const title = space ? "Workspace analytics" : "Platform administration";
  return (
    <Dialog
      className="observation"
      title={title}
      description="Aggregate activity in UTC. Account and workspace totals reflect current membership."
      open={open}
      onOpenChange={setOpen}
      trigger={
        <Button variant="secondary">
          <BarChart3 size={16} />
          {title}
        </Button>
      }
    >
      <div className="measurements">
        <div className="measure-row">
          <strong>{r?.population}</strong>
          <select
            className="input"
            aria-label="Date range"
            value={range}
            onChange={(e) => setRange(e.target.value)}
          >
            {["7", "30", "90"].map((n) => (
              <option key={n} value={n}>
                Last {n} days
              </option>
            ))}
          </select>
        </div>
        {query.isError ? (
          <p role="alert">
            Analytics unavailable. <button onClick={() => void query.refetch()}>Retry</button>
          </p>
        ) : !r ? (
          <p role="status">Loading measurements...</p>
        ) : (
          <>
            <div className="measure-grid">
              {[
                [space ? "Members" : "Registered and verified", r.accounts],
                ["Active today", r.dau],
                ["Active in 7 days", r.wau],
                ["Active in 30 days", r.mau],
              ].map(([k, v]) => (
                <div key={k}>
                  {k}
                  <strong>{v}</strong>
                </div>
              ))}
            </div>
            <section className="metric-plot">
              <div className="measure-row">
                <h3>Daily activity</h3>
                <select
                  aria-label="Daily metric"
                  className="input"
                  value={metric}
                  onChange={(e) => setMetric(e.target.value)}
                >
                  {Object.entries(labels).map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              {r.days.some((d) => d.counts[metric] !== undefined && (timed || d.counts[metric])) ? (
                <>
                  <div className="measure-bars" aria-hidden="true">
                    {r.days.map((d) => (
                      <div
                        key={d.date}
                        title={d.date + " / " + (d.counts[metric] ?? 0)}
                        style={{ height: (100 * (d.counts[metric] ?? 0)) / peak + "%" }}
                      />
                    ))}
                  </div>
                  <div className="measure-row">
                    <span>{r.days[0]?.date}</span>
                    <strong>Peak {peak}</strong>
                    <span>{r.days.at(-1)?.date}</span>
                  </div>
                  <details>
                    <summary>Daily counts</summary>
                    <table>
                      <thead>
                        <tr>
                          <th>Date (UTC)</th>
                          <th>{labels[metric]}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {r.days.map((d) => (
                          <tr key={d.date}>
                            <td>{d.date}</td>
                            <td>{d.counts[metric] ?? (timed ? "No observations" : 0)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </details>
                </>
              ) : (
                <p>No {labels[metric]?.toLowerCase()} recorded in this period.</p>
              )}
            </section>
            <div className="measure-grid">
              <div>
                Personal / team spaces
                <strong>
                  {r.personal} / {r.team}
                </strong>
              </div>
              <div>
                Joined / created project
                <strong>
                  {r.activated} / {r.onboarded}
                </strong>
              </div>
              <div>
                Day 7 return
                <strong>{r.cohort ? r.returned + " / " + r.cohort : "No cohort"}</strong>
              </div>
              <div>
                Completion rate
                <strong>
                  {r.totals.runs
                    ? Math.round((100 * (r.totals.completed ?? 0)) / r.totals.runs) + "%"
                    : "No runs"}
                </strong>
              </div>
            </div>
            <p>
              Onboarding conversion{" "}
              {r.newUsers ? r.converted + " of " + r.newUsers + " new users" : "unavailable"}{" "}
              &middot; Median completed run{" "}
              {r.duration === null ? "unavailable" : r.duration + " ms"} &middot; Median review{" "}
              {r.turnaround === null ? "unavailable" : r.turnaround + " s"}
            </p>
            <h3>Productivity pilot &middot; {r.population}</h3>
            {!r.pilot.length && (
              <p>No opt-in comparisons yet. Activity counts are not time savings.</p>
            )}
            {r.pilot.map((p) => (
              <section className="metric-plot" key={p.task}>
                <h3>{tasks[p.task]}</h3>
                <p>
                  {p.valid} correct {p.valid === 1 ? "pair" : "pairs"} of {p.n} &middot; Median
                  rating {p.rating}/5
                </p>
                {p.manual && p.assisted ? (
                  <>
                    {[p.manual, p.assisted].map((s, i) => (
                      <div key={i}>
                        {i ? "Assisted" : "Manual"} median &middot; {s}s
                        <div
                          className="pilot-bar"
                          style={{
                            width: (100 * s) / Math.max(p.manual ?? 1, p.assisted ?? 1) + "%",
                          }}
                        />
                      </div>
                    ))}
                    <strong>Median paired savings {p.savings}%</strong>
                  </>
                ) : (
                  <p>No pairs with both tasks correct.</p>
                )}
                <p>
                  Manual / assisted &middot; Correct {p.correct.join(" / ")} &middot; Corrections{" "}
                  {p.corrections.join(" / ")}
                </p>
              </section>
            ))}
            <p>
              Self-reported, opt-in comparison. Only correct pairs contribute to time savings. Small
              samples and task order can bias results.
            </p>
          </>
        )}
      </div>
    </Dialog>
  );
}

export function Pilot({ actor, space, admin }: { actor: string; space: string; admin: boolean }) {
  const inbox = useInbox(actor);
  const client = useQueryClient();
  const action = useAction(actor, space);
  const [key, setKey] = useState(() => crypto.randomUUID());
  if (!inbox.data) return null;
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const trial = (k: string) => ({
      seconds: Number(f.get(k)),
      correct: f.has(k + "-correct"),
      corrections: Number(f.get(k + "-count")),
    });
    void action.run(async () => {
      await apiWrite("/beta/spaces/" + id(space) + "/pilot", "POST", decodeEmpty, {
        key,
        consent: f.has("consent"),
        task: f.get("task"),
        manual: trial("Manual"),
        assisted: trial("Assisted"),
        rating: Number(f.get("rating")),
      });
      form.reset();
      setKey(crypto.randomUUID());
      await client.invalidateQueries({
        queryKey: ["authorized", actor, "workspace", space, "measurement"],
      });
    }, "Pair recorded. Thank you for taking part.");
  }
  return (
    <div className="workflow-actions">
      {admin && <Analytics actor={actor} space={space} />}
      <Dialog
        title="Productivity pilot"
        description="Time two equivalent tasks, one manually and one with Orchestrix. Alternate which comes first. Check both against the same answer key."
        trigger={
          <Button variant="secondary">
            <Timer size={16} />
            Record pilot
          </Button>
        }
      >
        <form className="workflow-form" onSubmit={submit}>
          <label>
            Task
            <select className="input" name="task">
              {Object.entries(tasks).map(([v, label]) => (
                <option key={v} value={v}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {["Manual", "Assisted"].map((k) => (
            <fieldset className="trial" key={k}>
              <legend>{k}</legend>
              <label>
                Seconds
                <Input name={k} type="number" min={1} max={604800} required />
              </label>
              <label>
                Corrections
                <Input name={k + "-count"} type="number" min={0} max={1000} required />
              </label>
              <label>
                <input name={k + "-correct"} type="checkbox" /> Correct result
              </label>
            </fieldset>
          ))}
          <label>
            Helpfulness (1 low to 5 high)
            <Input name="rating" type="number" min={1} max={5} required />
          </label>
          <label>
            <input type="checkbox" name="consent" required /> I agree to store this pair with my
            account and share aggregate results with administrators.
          </label>
          <ActionFeedback error={action.error} success={action.success} />
          <Button type="submit" disabled={action.pending}>
            Submit comparison
          </Button>
        </form>
      </Dialog>
    </div>
  );
}
