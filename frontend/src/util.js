export const f = (c, o) => ({ fill: `var(--c-${c})`, ...(o != null && { fillOpacity: o }) });
export const st = (c, w = 1, x = {}) => ({ fill: "none", stroke: `var(--c-${c})`, strokeWidth: w, strokeLinecap: "round", strokeLinejoin: "round", ...x });
