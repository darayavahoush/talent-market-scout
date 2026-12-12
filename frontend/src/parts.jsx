import { f, st } from "./util";

/* ---------------- sky: gradient + sun/moon/stars (cross-fade by theme) ---------------- */
export function Sky({ id, w, h, sunX, sunY, r = 56 }) {
  const stars = [[40,30],[120,70],[210,25],[300,60],[380,18],[470,48],[540,28],[90,120],[250,110],[430,96],[560,100],[330,140],[170,160],[20,170]];
  return (
    <g>
      <defs>
        <linearGradient id={`sky-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style={{ stopColor: "var(--sky-a)" }} />
          <stop offset=".55" style={{ stopColor: "var(--sky-b)" }} />
          <stop offset="1" style={{ stopColor: "var(--sky-c)" }} />
        </linearGradient>
        <radialGradient id={`glow-${id}`}>
          <stop offset="0" style={{ stopColor: "var(--sun)", stopOpacity: 0.55 }} />
          <stop offset="1" style={{ stopColor: "var(--sun)", stopOpacity: 0 }} />
        </radialGradient>
      </defs>
      <rect width={w} height={h} fill={`url(#sky-${id})`} />
      <g className="stars" style={{ opacity: "var(--star-o)" }}>
        {stars.map(([x, y], i) => (
          <circle key={i} cx={x * (w / 600)} cy={y * (h / 560)} r={i % 3 === 0 ? 1.8 : 1.1} fill="#fff" className="twinkle" style={{ animationDelay: `${i * 0.37}s` }} />
        ))}
      </g>
      <g style={{ opacity: "var(--sun-o)" }}>
        <circle cx={sunX} cy={sunY} r={r * 2.3} fill={`url(#glow-${id})`} />
        <circle cx={sunX} cy={sunY} r={r} style={f("sun")} />
        <circle cx={sunX} cy={sunY} r={r * 0.78} fill="#fff" fillOpacity=".28" />
      </g>
      <g style={{ opacity: "var(--moon-o)" }}>
        <circle cx={sunX} cy={sunY} r={r * 1.9} fill="#B9C6FF" fillOpacity=".08" />
        <circle cx={sunX} cy={sunY} r={r * 0.9} fill="#F6F1D3" />
        <circle cx={sunX - r * 0.3} cy={sunY - r * 0.2} r={r * 0.16} fill="#E4DDB8" />
        <circle cx={sunX + r * 0.25} cy={sunY + r * 0.28} r={r * 0.22} fill="#E4DDB8" />
        <circle cx={sunX + r * 0.35} cy={sunY - r * 0.35} r={r * 0.1} fill="#E4DDB8" />
      </g>
    </g>
  );
}

export function Cloud({ x, y, s = 1, drift = 0 }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`} style={{ opacity: "var(--cloud-o)" }}>
      <g className={drift ? "drift" : ""} style={{ animationDuration: `${drift}s` }}>
        <path d="M0 30 q-2 -16 14 -16 q6 -14 24 -8 q14 -8 26 6 q18 -2 18 14 q0 8 -8 8 H8 q-8 0 -8 -4z" style={f("cloud")} />
        <path d="M14 34 q14 -4 28 0 t30 0" style={st("sky-b", 1.4, { opacity: 0.5 })} />
      </g>
    </g>
  );
}

/* ---------------- trees ---------------- */
export function Pine({ x, y, s = 1, tone = 1 }) {
  const c = tone === 1 ? "tree-1" : "tree-2";
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <rect x="-2.5" y="-8" width="5" height="10" rx="1" style={f("trunk")} />
      <path d="M0 -62 L16 -30 H-16z" style={f(c)} />
      <path d="M0 -50 L20 -16 H-20z" style={f(c)} />
      <path d="M0 -36 L24 -4 H-24z" style={f(c)} />
      <path d="M0 -62 L8 -46 L0 -50z" fill="#fff" fillOpacity=".18" />
    </g>
  );
}
export function RoundTree({ x, y, s = 1 }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <rect x="-2.5" y="-18" width="5" height="20" rx="1.5" style={f("trunk")} />
      <circle cx="0" cy="-32" r="17" style={f("tree-2")} />
      <circle cx="-10" cy="-24" r="11" style={f("tree-1")} />
      <circle cx="9" cy="-26" r="12" style={f("tree-1")} />
      <circle cx="-4" cy="-40" r="6" fill="#fff" fillOpacity=".14" />
    </g>
  );
}

export function Tuft({ x, y, s = 1, c = "hill-4" }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`} style={f(c)}>
      <path d="M0 0 q-3 -10 -7 -14 q6 2 8 8 q1 -9 5 -15 q0 9 -1 15 q5 -5 9 -6 q-5 5 -7 12z" />
    </g>
  );
}
export function Flower({ x, y, c = "coral" }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M0 0 V-12" style={st("tree-1", 1.4)} />
      {[0, 72, 144, 216, 288].map((a) => (
        <ellipse key={a} cx="0" cy="-16.5" rx="2.2" ry="3.4" transform={`rotate(${a} 0 -14)`} style={f(c)} />
      ))}
      <circle cx="0" cy="-14" r="1.7" style={f("marigold")} />
    </g>
  );
}

/* ---------------- the scout (faces right, feet at 0,0, ~150 tall) ---------------- */
export function Scout({ x = 0, y = 0, s = 1, flip = false, bob = false }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
      <g className={bob ? "bob" : ""}>
        <ellipse cx="0" cy="2" rx="30" ry="5" fill="#000" fillOpacity=".18" />
        {/* backpack + bedroll */}
        <g transform="translate(-34 -112)">
          <rect x="0" y="12" width="30" height="46" rx="9" style={f("pack")} />
          <rect x="4" y="30" width="22" height="20" rx="5" fill="#000" fillOpacity=".16" />
          <path d="M6 40 h18" style={st("marigold", 2)} />
          <rect x="-4" y="4" width="40" height="13" rx="6.5" fill="#E8C98A" />
          <path d="M6 4 v13 M26 4 v13" style={st("wood-dark", 1.6)} />
          <ellipse cx="36" cy="10.5" rx="3.2" ry="6.3" fill="#D3B173" />
          <rect x="-6" y="46" width="9" height="11" rx="2" fill="#C9D2DA" />
          <rect x="-6" y="46" width="9" height="3" rx="1.5" fill="#9AA6B2" />
        </g>
        {/* legs */}
        <path d="M-14 -62 L-20 -10 H-4 L2 -62z" style={f("trousers")} />
        <path d="M2 -62 L12 -10 H28 L20 -62z" style={f("trousers")} />
        <path d="M-22 -12 H-2 q4 0 4 5 v5 h-24z" style={f("dark")} />
        <path d="M10 -12 H30 q6 0 8 6 v4 h-28z" style={f("dark")} />
        <path d="M-22 -4 H2 M10 -4 H38" style={st("wood", 2, { opacity: 0.8 })} />
        {/* torso */}
        <path d="M-16 -112 Q-18 -90 -17 -62 H24 Q26 -90 22 -112 Q3 -118 -16 -112z" style={f("coral")} />
        <path d="M-17 -66 H24 v6 H-17z" style={f("dark")} />
        <rect x="1" y="-67" width="7" height="8" rx="1.5" style={f("marigold")} />
        <path d="M3 -112 L5 -64" style={st("dark", 1.4, { opacity: 0.35 })} />
        <rect x="-10" y="-96" width="12" height="13" rx="3" fill="#000" fillOpacity=".14" />
        {/* scarf */}
        <path d="M-14 -112 Q3 -104 21 -112 L22 -104 Q3 -94 -14 -104z" style={f("marigold")} />
        <path d="M-12 -106 Q-30 -112 -42 -100 Q-36 -98 -42 -92 Q-30 -94 -14 -98z" style={f("marigold")} className="flutter" />
        <path d="M-30 -104 q4 2 8 -1 M-34 -97 q4 2 8 -1" style={st("coral", 1.4)} />
        {/* head */}
        <rect x="1" y="-122" width="10" height="12" rx="4" style={f("skin")} />
        <circle cx="5" cy="-134" r="17" style={f("skin")} />
        <path d="M21 -134 q5 2 2 6 q-1 2 -4 1z" style={f("skin")} />
        <circle cx="13" cy="-137" r="1.9" style={f("dark")} />
        <path d="M9 -142 q5 -3 9 0" style={st("hair", 1.8)} />
        <path d="M13 -126 q4 2 8 0" style={st("coral", 1.8)} />
        <circle cx="12" cy="-131" r="3" style={f("coral", 0.35)} />
        <circle cx="-9" cy="-146" r="9" style={f("hair")} />
        <path d="M-12 -135 Q-6 -153 12 -148 Q3 -146 -10 -128z" style={f("hair")} />
        <ellipse cx="-1" cy="-132" rx="2.8" ry="4" style={f("skin")} />
        <circle cx="-1" cy="-132" r="1.2" fill="#000" fillOpacity=".18" />
        {/* hat */}
        <ellipse cx="4" cy="-148" rx="31" ry="6.5" style={f("plum")} />
        <path d="M-14 -150 Q-14 -176 5 -176 Q24 -176 22 -150z" style={f("plum")} />
        <path d="M-14 -152 H22 v6 H-14z" style={f("marigold")} />
        <path d="M-14 -176 Q5 -180 22 -170" style={st("snow", 1.6, { opacity: 0.35 })} />
        <path d="M18 -154 Q36 -176 50 -168 Q38 -158 24 -150z" style={f("teal")} />
        <path d="M20 -153 Q34 -164 46 -168" style={st("snow", 1.2, { opacity: 0.6 })} />
        {/* arms raised with binoculars */}
        <path d="M-4 -106 Q-6 -92 14 -90 Q24 -92 22 -112" style={st("coral", 13)} opacity="0" />
        <path d="M2 -104 Q18 -100 24 -118" style={st("coral", 12)} />
        <path d="M2 -104 Q18 -100 24 -118" style={st("dark", 1.4, { opacity: 0.18 })} />
        <rect x="14" y="-150" width="0" height="0" />
        {/* binoculars */}
        <g transform="translate(18 -142)">
          <rect x="4" y="-2" width="34" height="13" rx="6" style={f("dark")} opacity=".7" />
          <rect x="0" y="3" width="36" height="15" rx="7" style={f("dark")} />
          <rect x="30" y="1" width="12" height="19" rx="5" style={f("dark")} />
          <ellipse cx="42" cy="10.5" rx="3.2" ry="8" style={f("teal")} />
          <path d="M40.5 6 q2 -1.5 3.4 1" style={st("snow", 1.4)} />
          <rect x="6" y="6" width="14" height="3" rx="1.5" fill="#fff" fillOpacity=".16" />
          <circle cx="5" cy="14" r="5.6" style={f("skin")} />
          <circle cx="22" cy="19" r="5" style={f("skin")} />
        </g>
        <path d="M0 -104 Q-2 -86 12 -84" style={st("dark", 1.2, { opacity: 0.5 })} />
      </g>
    </g>
  );
}

/* ---------------- fox companion (sits, faces right, base at 0,0) ---------------- */
export function Fox({ x = 0, y = 0, s = 1, flip = false }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
      <ellipse cx="2" cy="1" rx="30" ry="4" fill="#000" fillOpacity=".16" />
      <g className="sway">
        <path d="M-14 -10 Q-52 -8 -50 -40 Q-48 -62 -26 -60 Q-36 -44 -26 -30 Q-18 -22 -10 -26z" style={f("fox")} />
        <path d="M-50 -40 Q-48 -62 -34 -62 Q-40 -50 -42 -40z" fill="#fff" />
      </g>
      <path d="M-18 -2 Q-26 -24 -12 -44 Q4 -60 20 -44 Q30 -26 24 -2z" style={f("fox")} />
      <path d="M10 -4 Q22 -22 14 -44 Q28 -38 26 -22 Q30 -10 24 -2z" fill="#fff" />
      <path d="M-4 -14 Q-2 -26 6 -34" style={st("dark", 1.2, { opacity: 0.18 })} />
      <rect x="14" y="-18" width="8" height="18" rx="4" style={f("dark")} />
      <rect x="-1" y="-10" width="9" height="10" rx="4" style={f("fox")} />
      <path d="M10 -50 Q12 -66 26 -66 Q42 -64 48 -52 L58 -46 Q54 -40 44 -40 Q34 -36 22 -38 Q10 -40 10 -50z" style={f("fox")} />
      <path d="M26 -41 Q42 -38 54 -45 Q48 -36 36 -34 Q28 -34 26 -41z" fill="#fff" />
      <path d="M13 -62 L10 -82 L25 -68z" style={f("fox")} />
      <path d="M33 -66 L40 -84 L44 -62z" style={f("fox")} />
      <path d="M13.5 -68 L12 -78 L20 -69z" style={f("dark")} />
      <path d="M36 -68 L40 -78 L42 -66z" style={f("dark")} />
      <circle cx="58" cy="-47" r="2.6" style={f("dark")} />
      <ellipse cx="38" cy="-55" rx="2" ry="2.6" style={f("dark")} />
      <circle cx="38.7" cy="-56" r=".8" fill="#fff" />
    </g>
  );
}

/* a posting caught in the wind */
export function JobCard({ x, y, r = 0, s = 1, tone = "coral", delay = 0 }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
      <g className="floaty" style={{ animationDelay: `${delay}s` }}>
        <rect x="-17" y="-22" width="34" height="44" rx="3" fill="#000" fillOpacity=".12" transform="translate(2 3)" />
        <rect x="-17" y="-22" width="34" height="44" rx="3" style={f("paper")} />
        <path d="M-17 -19 a3 3 0 0 1 3 -3 h28 a3 3 0 0 1 3 3 v9 h-34z" style={f(tone)} />
        <circle cx="0" cy="-17" r="2" fill="#fff" fillOpacity=".8" />
        <rect x="-11" y="-4" width="22" height="3" rx="1.5" style={f("stone")} />
        <rect x="-11" y="3" width="16" height="3" rx="1.5" style={f("stone")} />
        <rect x="-11" y="10" width="19" height="3" rx="1.5" style={f("stone")} />
      </g>
    </g>
  );
}

