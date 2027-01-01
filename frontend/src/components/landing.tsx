import {
  ArrowRight,
  ArrowUpRight,
  CirclePlay,
  Network,
  GitPullRequest,
  SearchCheck,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { useTheme } from "@/lib/use-theme";
import { OrchestrixLogo } from "./OrchestrixLogo";
import { ThemeSwitch } from "./theme-switch";
import { Button } from "./ui/controls";
import graph from "../portfolio/graph.png";
import answer from "../portfolio/answer.png";
import studio from "../portfolio/studio.png";
import "./landing.css";

const tour = [
  {
    label: "Dependencies",
    icon: Network,
    image: graph,
    alt: "Checkout dependency graph with Authentication selected",
    title: "Trace the impact of a blocker.",
    copy: "Select Authentication in Checkout reliability. Five tasks depend on it. The graph separates the affected branches from work that can continue.",
  },
  {
    label: "Evidence",
    icon: SearchCheck,
    image: answer,
    alt: "Project Intelligence answer with agent steps and a pinned issue citation",
    title: "Check the source behind an answer.",
    copy: "Ask which evidence supports Authentication. Follow the LangGraph steps, then open the exact version of the issue behind the answer.",
  },
  {
    label: "Review",
    icon: GitPullRequest,
    image: studio,
    alt: "Manager comparison of the proposed changes and current project",
    title: "Decide what changes.",
    copy: "Compare the proposal with the current plan. A manager can request revisions or approve the change. The audit history records the decision.",
  },
];

function ImpactExample() {
  const [blocked, setBlocked] = useState(true);
  return (
    <figure className="impact-example" aria-label="Interactive example of a release dependency">
      <figcaption>
        <span>
          <Network size={17} /> Release path
        </span>
        <small>Interactive example</small>
      </figcaption>
      <div className="impact-map" data-blocked={blocked}>
        <svg
          viewBox="0 0 520 260"
          role="img"
          aria-label="Authentication feeds Checkout and Account. Both are required for Release."
        >
          <defs>
            <marker
              id="flow-arrow"
              markerWidth="7"
              markerHeight="7"
              refX="6"
              refY="3"
              orient="auto"
            >
              <path d="M0 0L6 3L0 6Z" fill="var(--wire)" />
            </marker>
          </defs>
          {[
            "M144 130 C180 130 152 54 199 54",
            "M144 130 C180 130 152 206 199 206",
            "M321 54 C362 54 343 130 386 130",
            "M321 206 C362 206 343 130 386 130",
          ].map((d) => (
            <path
              key={d}
              d={d}
              fill="none"
              stroke="var(--wire)"
              strokeWidth="1.7"
              markerEnd="url(#flow-arrow)"
            />
          ))}
          {(["Authentication", "Checkout", "Account", "Release"] as const).map((label, i) => {
            const x = [79, 260, 260, 448][i]!,
              y = [130, 54, 206, 130][i]!;
            return (
              <g key={label} transform={"translate(" + x + " " + y + ")"}>
                <rect
                  x={i ? -59 : -65}
                  y="-31"
                  width={i ? 118 : 130}
                  height="62"
                  rx="10"
                  fill="var(--surface)"
                  stroke={i ? "var(--control-border)" : "currentColor"}
                  strokeWidth={i ? 1 : 2}
                />
                <text
                  y="-4"
                  textAnchor="middle"
                  fontSize="15"
                  fontWeight="620"
                  fill="var(--foreground)"
                >
                  {label}
                </text>
                <circle cx="-29" cy="15" r="4" fill="currentColor" />
                <text x="-19" y="19" fontSize="13" fill="currentColor">
                  {blocked ? (i ? "At risk" : "Blocked") : i ? "Clear" : "Done"}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="impact-result">
        <span aria-live="polite">{blocked ? "3 downstream tasks at risk" : "Blocker cleared"}</span>
        <Button variant="secondary" onClick={() => setBlocked(!blocked)}>
          {blocked ? "Resolve blocker" : "Reset example"}
        </Button>
      </div>
    </figure>
  );
}

export default function Landing() {
  const appearance = useTheme();
  const [step, setStep] = useState(0);
  const current = tour[step]!;
  useEffect(() => {
    document.title = "Orchestrix · Engineering intelligence";
  }, []);
  return (
    <div className="landing">
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <header>
        <nav aria-label="Public navigation" className="landing-width">
          <OrchestrixLogo
            size={44}
            theme={appearance.theme === "paper" ? "light" : "dark"}
            motion="intro"
          />
          <a href="#demo" className="tour-nav">
            Product tour
          </a>
          <ThemeSwitch {...appearance} />
          <Link to="/?access=signin">Sign in</Link>
          <Button asChild>
            <Link to="/?access=create">Create account</Link>
          </Button>
        </nav>
      </header>
      <main id="main-content" tabIndex={-1}>
        <section className="landing-width landing-hero">
          <div>
            <p className="landing-kicker">Engineering intelligence</p>
            <h1>
              One blocker.
              <br />
              <span>What moves?</span>
            </h1>
            <p className="landing-lede">
              See which tasks depend on a change, check the evidence and review the plan before your
              team commits to it.
            </p>
            <div className="landing-actions">
              <Button asChild>
                <Link to="/?access=create">
                  Get started <ArrowRight size={18} />
                </Link>
              </Button>
              <Button asChild variant="secondary">
                <a href="#demo">
                  <CirclePlay size={18} />
                  Explore demo
                </a>
              </Button>
            </div>
          </div>
          <ImpactExample />
        </section>
        <section id="demo" tabIndex={-1} aria-label="Product tour">
          <div className="landing-width">
            <p className="landing-kicker">Product tour · Synthetic project</p>
            <h2>Inside Checkout reliability</h2>
            <div className="landing-tour">
              <div>
                <div role="group" aria-label="Walkthrough steps" className="tour-choices">
                  {tour.map(({ icon: Icon, label }, i) => (
                    <button key={label} aria-pressed={step === i} onClick={() => setStep(i)}>
                      <Icon size={19} />
                      {label}
                    </button>
                  ))}
                </div>
                <div aria-live="polite">
                  <h3>{current.title}</h3>
                  <p>{current.copy}</p>
                </div>
              </div>
              <a href={current.image} target="_blank" rel="noopener noreferrer">
                <img src={current.image} loading="lazy" alt={current.alt} />
                Open full screenshot <ArrowUpRight size={15} />
              </a>
            </div>
            <aside>
              <ShieldCheck size={24} />
              <div>
                <strong>Try the restricted viewer</strong>
                <p>
                  Use private viewer credentials for the hosted demo. It uses synthetic data and an
                  offline mock model. Allow a minute for startup.
                </p>
              </div>
              <Button asChild variant="secondary">
                <a
                  href="https://orchestrix-portfolio-6g4s.onrender.com/?access=signin"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open live demo <ArrowUpRight size={16} />
                </a>
              </Button>
            </aside>
            <div className="landing-actions">
              <Button asChild>
                <Link to="/?access=create">Create account</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
