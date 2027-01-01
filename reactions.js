// Animated table emojis, drawn for this project as inline SVG. Names match reactions.py.
"use strict";

const REACTIONS = (() => {
  const INK = "#3a2410", EDGE = "#5d371b";
  const line = (d, width = 3.5) =>
    `<path d="${d}" fill="none" stroke="${INK}" stroke-width="${width}" stroke-linecap="round"/>`;
  const dot = (x, y, r, fill = INK, extra = "") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
  const head = (fill = "#ffd45a") => dot(32, 34, 26, fill, `stroke="${EDGE}" stroke-width="3"`) +
    `<ellipse cx="22" cy="19" rx="9" ry="5" fill="#fff" fill-opacity=".35" transform="rotate(-28 22 19)"/>`;
  const later = (seconds) => `style="animation-delay:${seconds}s"`;
  const svg = (body) => `<svg class="rx" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">${body}</svg>`;
  const face = (motion, body, fill) => svg(`<g class="${motion}">${head(fill)}${body}</g>`);
  const drop = (x, y, seconds) =>
    `<path class="rx-drop" ${later(seconds)} d="M${x} ${y} q-5 7 0 9 q5 -2 0 -9z" fill="#49a8ff"/>`;
  const zed = (x, y, size, seconds) =>
    `<text class="rx-z" ${later(seconds)} x="${x}" y="${y}" font-size="${size}" font-weight="900" ` +
    `font-family="sans-serif" fill="#fff" stroke="${INK}" stroke-width=".8">z</text>`;

  return {
  laugh: face("rx-wobble",
    line("M17 29 q5 -7 10 0 M37 29 q5 -7 10 0") +
    `<path d="M17 38 h30 q-2 16 -15 16 t-15 -16z" fill="${INK}"/>` +
    `<path d="M24 50 q8 -7 16 0 q-8 7 -16 0z" fill="#e0565a"/>` +
    `<path class="rx-tear" d="M10 29 q-9 6 -4 11 q7 1 4 -11z" fill="#49a8ff"/>` +
    `<path class="rx-tear" d="M54 29 q9 6 4 11 q-7 1 -4 -11z" fill="#49a8ff"/>`),

  cry: face("rx-sob",
    line("M16 21 l10 -4 M48 21 l-10 -4", 3) + line("M18 29 q5 5 10 0 M36 29 q5 5 10 0") +
    line("M23 50 q9 -10 18 0") + drop(22, 33, 0) + drop(42, 33, 0) + drop(22, 33, .45) + drop(42, 33, .45)),

  angry: svg(
    `<g class="rx-shake">${head("#ff7a4d")}${line("M16 23 l13 7 M48 23 l-13 7", 4.5)}` +
    `${dot(23, 35, 3.5)}${dot(41, 35, 3.5)}${line("M22 50 q10 -8 20 0", 4)}</g>` +
    `<g class="rx-puff">${dot(8, 12, 5, "#fff")}${dot(13, 8, 4, "#fff")}</g>` +
    `<g class="rx-puff" ${later(.5)}>${dot(56, 12, 5, "#fff")}${dot(51, 8, 4, "#fff")}</g>`),

  wow: face("rx-pop",
    line("M15 18 q6 -7 13 -2 M36 16 q7 -5 13 2", 3) +
    `<g class="rx-grow">${dot(23, 30, 7.5, "#fff", `stroke="${INK}" stroke-width="2"`)}${dot(23, 30, 3.5)}</g>` +
    `<g class="rx-grow">${dot(41, 30, 7.5, "#fff", `stroke="${INK}" stroke-width="2"`)}${dot(41, 30, 3.5)}</g>` +
    `<ellipse class="rx-grow" cx="32" cy="48" rx="6" ry="8" fill="${INK}"/>`),

  think: svg(
    `${head()}${line("M17 25 h11", 3)}${line("M36 21 q6 -5 12 0", 3)}` +
    `<g class="rx-look">${dot(24, 31, 3.5)}${dot(43, 30, 3.5)}</g>${line("M26 47 q8 -4 15 0")}` +
    `<path d="M14 58 q3 -12 17 -9 q3 1 1 4 l-8 1 q1 8 -10 4z" fill="#ffb627" stroke="${EDGE}" stroke-width="2.5"/>` +
    [[46, 11, 2.5], [53, 7, 3], [60, 3, 3]].map(([x, y, r], i) =>
      dot(x, y, r, "#fff", `class="rx-dot" ${later(i * .25)}`)).join("")),

  cool: face("rx-nod",
    dot(23, 30, 2.5) + dot(41, 30, 2.5) + line("M23 47 q11 9 21 -4") +
    `<g class="rx-slide"><path d="M11 25 h42 v4 h-3 q0 10 -9 10 t-9 -10 q0 -3 -3 0 q0 10 -9 10 t-9 -10 h0z" ` +
    `fill="#1c1c24"/><path d="M18 30 l5 -2 M37 30 l5 -2" stroke="#fff" stroke-width="2" stroke-linecap="round"/></g>`),

  sleep: svg(
    `${head()}${line("M16 31 q6 4 12 0 M34 31 q6 4 12 0", 3)}` +
    `<circle class="rx-breathe" cx="31" cy="47" r="5" fill="${INK}"/>` +
    zed(44, 22, 13, 0) + zed(50, 16, 15, .6) + zed(55, 10, 17, 1.2)),

  heart: svg(
    `<g class="rx-beat"><path d="M32 57 C10 42 3 27 11 16 c7 -9 18 -6 21 4 c3 -10 14 -13 21 -4 ` +
    `c8 11 1 26 -21 41z" fill="#e53950" stroke="${EDGE}" stroke-width="3"/>` +
    `<ellipse cx="19" cy="21" rx="6" ry="4" fill="#fff" fill-opacity=".45" transform="rotate(-35 19 21)"/></g>`),

  tea: svg(
    `<ellipse cx="32" cy="56" rx="23" ry="5.5" fill="#f7f1df" stroke="${EDGE}" stroke-width="2.5"/>` +
    `<path d="M21 23 c0 9 6 11 6 16 s-6 7 -4 15 h18 c2 -8 -4 -10 -4 -15 s6 -7 6 -16z" fill="#fff" ` +
    `fill-opacity=".45"/><path d="M23 29 c2 5 5 7 5 10 s-5 7 -3.5 13 h15 c1.500 -6 -3.500 -10 -3.500 -13 ` +
    `s3 -5 5 -10z" fill="#b5381b"/><path d="M21 23 c0 9 6 11 6 16 s-6 7 -4 15 h18 c2 -8 -4 -10 -4 -15 ` +
    `s6 -7 6 -16z" fill="none" stroke="${EDGE}" stroke-width="2.5" stroke-linejoin="round"/>` +
    [["M25 18 q-5 -5 0 -10", 0], ["M33 17 q5 -6 0 -12", .5], ["M41 18 q-4 -4 0 -9", 1]].map(([d, seconds]) =>
      `<path class="rx-steam" ${later(seconds)} d="${d}" fill="none" stroke="#fff" stroke-width="3" ` +
      `stroke-linecap="round"/>`).join("")),
  };
})();

// The motions. `fill-box` makes every part turn and grow around its own middle.
document.head.append(Object.assign(document.createElement("style"), { textContent: `
  .rx { overflow:visible; }
  .rx [class] { transform-box:fill-box; transform-origin:center; }
  .rx-wobble { animation:rx-wobble .45s ease-in-out infinite; }
  .rx-sob { animation:rx-sob .6s ease-in-out infinite; }
  .rx-shake { animation:rx-shake .14s linear infinite; }
  .rx-pop { animation:rx-pop 1s ease-in-out infinite; }
  .rx-grow { animation:rx-grow 1s ease-in-out infinite; }
  .rx-tear { animation:rx-grow .45s ease-in-out infinite; }
  .rx-drop { opacity:0; animation:rx-drop .9s ease-in infinite; }
  .rx-puff { animation:rx-puff 1s ease-out infinite; }
  .rx-look { animation:rx-look 2s ease-in-out infinite; }
  .rx-dot { opacity:0; animation:rx-dot 1.4s infinite; }
  .rx-nod { animation:rx-nod 1.4s ease-in-out infinite; }
  .rx-slide { animation:rx-slide 2.4s cubic-bezier(.3,1.4,.5,1) infinite; }
  .rx-breathe { animation:rx-grow 1.8s ease-in-out infinite; }
  .rx-z { opacity:0; animation:rx-z 1.8s ease-out infinite; }
  .rx-beat { animation:rx-beat .9s infinite; }
  .rx-steam { opacity:0; animation:rx-steam 1.6s ease-in-out infinite; }
  @keyframes rx-wobble { 0%,100% { transform:rotate(-10deg) } 50% { transform:rotate(10deg) } }
  @keyframes rx-sob { 0%,100% { transform:translateY(0) } 50% { transform:translateY(2.5px) } }
  @keyframes rx-shake { 0%,100% { transform:translateX(-1.8px) } 50% { transform:translateX(1.8px) } }
  @keyframes rx-pop { 0%,100% { transform:scale(1) } 50% { transform:scale(1.07) } }
  @keyframes rx-grow { 0%,100% { transform:scale(1) } 50% { transform:scale(1.22) } }
  @keyframes rx-drop { 0% { transform:translateY(0); opacity:1 } 100% { transform:translateY(20px); opacity:0 } }
  @keyframes rx-puff { 0% { transform:scale(.4); opacity:1 } 100% { transform:translateY(-7px) scale(1.4); opacity:0 } }
  @keyframes rx-look { 0%,100% { transform:translateX(-3px) } 50% { transform:translateX(3px) } }
  @keyframes rx-dot { 0% { opacity:0 } 30%,80% { opacity:1 } 100% { opacity:0 } }
  @keyframes rx-nod { 0%,100% { transform:rotate(-4deg) } 50% { transform:rotate(4deg) } }
  @keyframes rx-slide { 0% { transform:translateY(-24px); opacity:0 } 30%,100% { transform:translateY(0); opacity:1 } }
  @keyframes rx-z { 0% { transform:translate(-4px,8px); opacity:0 } 30% { opacity:1 }
                    100% { transform:translate(4px,-8px); opacity:0 } }
  @keyframes rx-beat { 0%,30%,100% { transform:scale(1) } 15% { transform:scale(1.18) } 45% { transform:scale(1.12) } }
  @keyframes rx-steam { 0% { transform:translateY(5px); opacity:0 } 50% { opacity:.95 }
                        100% { transform:translateY(-6px); opacity:0 } }
  @media (prefers-reduced-motion:reduce) { .rx * { animation:none !important; opacity:1; } }
` }));
