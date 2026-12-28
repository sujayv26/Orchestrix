import { useId, type CSSProperties } from "react";
import "./brand.css";
export type OrchestrixLogoProps = {
  motion?: "static" | "intro" | "loading";
  theme?: "dark" | "light";
  variant?: "horizontal" | "icon";
  size?: number;
  className?: string;
};
export function OrchestrixLogo({
  motion = "static",
  theme = "dark",
  variant = "horizontal",
  size = 72,
  className = "",
}: OrchestrixLogoProps) {
  const id = "ox-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  return (
    <span
      className={"ox-logo " + className}
      data-theme={theme}
      data-motion={motion}
      style={{ "--ox-size": size + "px" } as CSSProperties}
      role="img"
      aria-label="Orchestrix AI"
    >
      <svg className="ox-logo__mark" viewBox="0 0 200 200" aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id={id + "-gold"} x1="4%" y1="5%" x2="96%" y2="92%">
            <stop offset="0" stopColor="#6e451b" />
            <stop offset=".20" stopColor="#dba451" />
            <stop offset=".39" stopColor="#fff0b3" />
            <stop offset=".55" stopColor="#e8bd64" />
            <stop offset=".79" stopColor="#aa702d" />
            <stop offset="1" stopColor="#f5d17f" />
          </linearGradient>
          <linearGradient id={id + "-inner"} x1="12%" y1="8%" x2="90%" y2="90%">
            <stop offset="0" stopColor="#bd8339" />
            <stop offset=".28" stopColor="#fff1b8" />
            <stop offset=".52" stopColor="#e4b45c" />
            <stop offset=".77" stopColor="#ac712e" />
            <stop offset="1" stopColor="#f7d78c" />
          </linearGradient>
          <radialGradient id={id + "-bead"} cx="34%" cy="26%" r="77%">
            <stop offset="0" stopColor="#fff2bb" />
            <stop offset=".32" stopColor="#f4d482" />
            <stop offset=".69" stopColor="#c38d3f" />
            <stop offset="1" stopColor="#855525" />
          </radialGradient>
          <linearGradient id={id + "-rim"} x1="0%" x2="100%" y1="0%" y2="100%">
            <stop offset="0" stopColor="#fff0ae" />
            <stop offset=".5" stopColor="#b47d32" />
            <stop offset="1" stopColor="#714719" />
          </linearGradient>
        </defs>
        <path
          className="ox-outer"
          d="M49 30 C22 52 8 81 10 115 C13 160 48 190 93 192 C142 194 184 160 190 113 C194 83 182 56 160 37 C176 57 183 82 175 110 C163 151 130 173 91 172 C55 171 26 147 24 111 C21 84 30 52 49 30 Z"
          fill={"url(#" + id + "-gold)"}
          stroke={"url(#" + id + "-rim)"}
          strokeWidth=".8"
          strokeLinejoin="round"
        />
        <path
          className="ox-inner"
          d="M51.2 72.8 C60 51.2 81.6 38.4 106.4 38.4 C136 38.4 156 59.2 156.8 87.2 C158.4 118.4 134.4 145.6 104 148 C88 149.6 73.6 144 62.4 132.8 C73.6 140.8 88 142.4 103.2 140 C127.2 136 143.2 115.2 143.2 91.2 C143.2 63.2 125.6 49.6 103.2 48 C80 46.4 60.8 56.8 51.2 72.8 Z"
          fill={"url(#" + id + "-inner)"}
          stroke={"url(#" + id + "-rim)"}
          strokeWidth=".65"
          strokeLinejoin="round"
        />
        <circle
          className="ox-core"
          cx="100"
          cy="100"
          r="25"
          fill={"url(#" + id + "-bead)"}
          stroke={"url(#" + id + "-rim)"}
          strokeWidth="1"
        />
        <g
          className="ox-sats"
          fill={"url(#" + id + "-bead)"}
          stroke={"url(#" + id + "-rim)"}
          strokeWidth=".7"
        >
          <circle cx="151" cy="26" r="10.5" />
          <circle cx="62" cy="140" r="9" />
        </g>
      </svg>
      {variant === "horizontal" && (
        <span className="ox-logo__word">
          ORCHESTRIX <b>AI</b>
        </span>
      )}
    </span>
  );
}
