import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { loadFont as latin } from "@remotion/google-fonts/AnekLatin";
import { loadFont as deva } from "@remotion/google-fonts/AnekDevanagari";
import { loadFont as tiro } from "@remotion/google-fonts/TiroDevanagariHindi";
const w = { weights: ["400", "500", "600", "700"], subsets: ["latin"] };
latin("normal", w);
deva("normal", { ...w, subsets: ["devanagari"] });
tiro("normal", { weights: ["400"], subsets: ["devanagari", "latin"] });

export const UI = '"Anek Latin","Anek Devanagari",sans-serif';
export const HER = '"Tiro Devanagari Hindi",serif';
export const C = { night: "#0b0907", steel: "#eef0ef", sheet: "#fbfcfb", ink: "#17211d", soft: "#56625c", line: "#d5dbd7", carrot: "#c8430a", gulabi: "#a3195b", gulabiBg: "#f8e6ee", ghee: "#f0b455", cream: "#f6efe4" };
export const FPS = 60;
export const s = (x) => Math.round(x * FPS);
export const OUT = Easing.bezier(0.16, 1, 0.3, 1);
export const IO = Easing.bezier(0.7, 0, 0.15, 1);
export const IN = Easing.bezier(0.5, 0, 0.9, 0.4);
// progress 0..1 from second `at`, lasting `d` seconds
export const go = (f, at, d = 1, easing = OUT) => interpolate(f, [at * FPS, (at + d) * FPS], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing });
export const mix = (a, b, t) => a + (b - a) * t;

// words rise into focus one after another, and leave together. Never splits a Hindi word.
export const Words = ({ text, at, out, gap = 0.05, d = 0.75, style }) => {
  const f = useCurrentFrame();
  const o = out ? go(f, out, 0.3, IN) : 0;
  return (
    <div style={{ ...style, opacity: 1 - o, transform: `translateY(${-18 * o}px)`, filter: o ? `blur(${o * 8}px)` : undefined }}>
      {text.split(" ").map((word, i) => {
        const p = go(f, at + i * gap, d);
        return <span key={i} style={{ display: "inline-block", whiteSpace: "pre", opacity: p, transform: `translateY(${(1 - p) * 0.42}em)`, filter: p < 1 ? `blur(${(1 - p) * 12}px)` : undefined }}>{word + " "}</span>;
      })}
    </div>
  );
};

const LAST = { pour60: 835, end60: 295, c_ghee: 334, c_sugar: 182, c_pour: 216, c_tip: 120, c_handful: 351, c_fold: 237, c_stir: 151, c_milk: 247, c_carrot: 295, c_taste: 397 };
export const Shot = ({ dir, frame, style }) => <Img src={staticFile(`${dir}/${String(Math.min(LAST[dir], Math.max(0, Math.round(frame)))).padStart(4, "0")}.jpg`)} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block", filter: dir === "c_taste" ? undefined : "contrast(1.1) saturate(1.25) brightness(.95)", ...style }} />;
export const Vignette = ({ o = 0.55 }) => <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 46%, transparent 42%, rgba(4,3,2,${o}) 100%)` }} />;
export const Night = () => <AbsoluteFill style={{ background: "radial-gradient(ellipse 70% 80% at 28% 30%, #2a2018 0%, #130f0c 46%, #080605 100%)" }} />;

export const Wave = ({ n = 44, w, h, color, seed = 1, on = 1 }) => {
  const f = useCurrentFrame() * 0.55;
  return (
    <svg width={w} height={h} style={{ display: "block" }}>
      {Array.from({ length: n }, (_, i) => {
        const a = Math.abs(Math.sin(i * 0.9 * seed + f * 0.17) * Math.sin(i * 0.31 + f * 0.09 * seed)) * (0.35 + 0.65 * Math.sin((Math.PI * (i + 0.5)) / n));
        const b = Math.max(3, a * h * on);
        return <rect key={i} x={(i * w) / n} y={(h - b) / 2} width={Math.max(2, w / n - 4)} height={b} rx={2} fill={color} />;
      })}
    </svg>
  );
};

C.haldi = "#f3ab24"; C.rani = "#b3124f"; C.paper = "#fff5ea"; C.dim = "rgba(255,241,222,.66)";
export const Pill = ({ children, ask, on = 0, size = 28, light }) => {
  const c = ask ? (light ? C.rani : "#ff9cc2") : light ? C.carrot : C.haldi;
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: size * 0.38, height: size * 1.6, padding: `0 ${size * 0.6}px 0 ${size * 0.5}px`, borderRadius: size, fontFamily: UI, fontSize: size, fontWeight: 600, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums", color: on > 0.5 ? (light ? "#fff" : C.ink) : c, background: on > 0.5 ? c : `color-mix(in srgb, ${c} 17%, transparent)` }}>
      <svg width={size * 0.6} height={size * 0.68} viewBox="0 0 12 14"><path d="M1 1.2v11.6a.8.8 0 0 0 1.2.7l9.3-5.8a.8.8 0 0 0 0-1.4L2.2.5A.8.8 0 0 0 1 1.2z" fill="currentColor" /></svg><span style={{ position: "relative", top: "0.04em" }}>{children}</span>
    </span>
  );
};
export const RH = 150;
export const Row = ({ name, quote, amount, time, ask, quoteP = 1, amountP = 1, nameP = 1, on = 0, press = 0, style }) => (
  <div style={{ position: "relative", height: RH, boxSizing: "border-box", borderTop: "1.5px solid rgba(255,238,214,.17)", fontFamily: UI, color: C.cream, ...style }}>
    <div style={{ position: "absolute", inset: "0 -24px", background: "rgba(243,171,36,.16)", opacity: on, borderRadius: 14 }} />
    {nameP < 1 && <div style={{ opacity: 1 - nameP }}>{[["left", 36, 190, 26], ["left", 92, 260, 20], ["right", 36, 130, 26]].map(([a, t, w, h], i) => <div key={i} style={{ position: "absolute", [a]: 0, top: t, width: w, height: h, borderRadius: 8, background: "rgba(255,238,214,.09)" }} />)}</div>}
    <div style={{ position: "absolute", left: 0, top: 20, fontSize: 46, lineHeight: 1.2, fontWeight: 600, letterSpacing: "-.01em", opacity: nameP }}>{name}</div>
    <div style={{ position: "absolute", left: 0, top: 82, fontFamily: HER, fontSize: 34, lineHeight: 1.4, color: C.dim, opacity: quoteP }}>{quote}</div>
    <div style={{ position: "absolute", right: 0, top: 20, fontSize: 46, lineHeight: 1.2, fontWeight: 600, letterSpacing: "-.01em", color: ask ? "#ff9cc2" : C.cream, opacity: amountP, transform: `translateY(${(1 - amountP) * 16}px)`, filter: amountP < 1 ? `blur(${(1 - amountP) * 8}px)` : undefined }}>{amount}</div>
    <div style={{ position: "absolute", right: 0, top: 84, opacity: amountP, transform: `scale(${1 - 0.06 * press})`, transformOrigin: "70% 50%" }}><Pill ask={ask} on={on}>{time}</Pill></div>
  </div>
);
export const GLASS = { background: "linear-gradient(165deg, rgba(58,38,24,.86), rgba(24,16,11,.9))", boxShadow: "0 90px 170px rgba(0,0,0,.6), inset 0 0 0 1.5px rgba(255,232,200,.16)", color: C.cream };
// her kitchen, out of focus, behind everything
export const Back = ({ dir = "c_carrot", frame = 60, b = 0.42 }) => { const f = useCurrentFrame(); return <AbsoluteFill style={{ overflow: "hidden", background: "#120c08" }}><Shot dir={dir} frame={frame} style={{ filter: `blur(46px) brightness(${b}) saturate(1.7) sepia(.25)`, transform: `scale(${1.25 + f * 0.00012}) translateX(${Math.sin(f / 200) * 20}px)` }} /><AbsoluteFill style={{ background: "radial-gradient(ellipse 80% 90% at 78% 20%, rgba(232,122,26,.42), rgba(120,36,20,.34) 55%, rgba(40,10,16,.5))" }} /><Vignette o={0.45} /></AbsoluteFill>; };
// rings of a steel katori seen from above, slowly opening
export const Rings = ({ x, y, color, o = 1 }) => { const f = useCurrentFrame(); return <svg width="1920" height="1080" style={{ position: "absolute", inset: 0, opacity: o }}>{Array.from({ length: 9 }, (_, i) => { const r = ((i * 170 + f * 0.7) % 1530); return <circle key={i} cx={x} cy={y} r={r} fill="none" stroke={color} strokeWidth={2 + r / 42} opacity={Math.min(1, r / 200) * (1 - r / 1530)} />; })}</svg>; };
export const LINES = [
  { name: "Carrots", quote: "डेढ़ किलो गाजर", amount: "1.5 kg", time: "She said it, 0:12" },
  { name: "Ghee", quote: "घी, बस इतना सा", amount: "2 to 3 tbsp", time: "She showed it, 0:41" },
  { name: "Milk", quote: "एक लीटर दूध", amount: "1 litre", time: "She said it, 1:07" },
  { name: "Sugar", quote: "चीनी अंदाज़ से", amount: "Ask Dadi", time: "Not clear, 2:20", ask: true },
];
// a still with a slow, hand-held drift
export const Still = ({ name, z = 1.04, dz = 0.07, d = 4, o = "60% 55%", pos }) => {
  const f = useCurrentFrame(), t = f / FPS;
  return <AbsoluteFill style={{ overflow: "hidden", background: "#000" }}><Img src={staticFile(`still/${name}.jpg`)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: pos, transformOrigin: o, transform: `translate(${Math.sin(t * 1.1) * 5 + Math.sin(t * 2.3) * 2}px, ${Math.sin(t * 0.9 + 1) * 5}px) scale(${z + (dz * t) / d})` }} /></AbsoluteFill>;
};
