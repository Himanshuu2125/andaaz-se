import React from "react";
import { AbsoluteFill, Audio, Composition, Easing, Sequence, interpolate, registerRoot, staticFile, useCurrentFrame } from "remotion";
import { Back, C, GLASS, FPS, HER, IN, IO, LINES, OUT, Pill, RH, Rings, Row, Shot, Still, UI, Vignette, Wave, Words, go, mix, s } from "./kit";
const LIN = (x) => x;
const CL = { extrapolateLeft: "clamp", extrapolateRight: "clamp" };
const SNAP = Easing.bezier(0.2, 0.9, 0.2, 1);

// every scene pushes in as it arrives and through as it leaves, so cuts feel like one move
const Move = ({ d, children, inn = 0.45, out = 0.4, z = 0.07 }) => {
  const f = useCurrentFrame(); const a = inn ? go(f, 0, inn, SNAP) : 1, b = out ? go(f, d - out, out, IN) : 0;
  return <AbsoluteFill style={{ opacity: Math.min(1, a * 1.6) * (1 - b), transform: a === 1 && b === 0 ? undefined : `scale(${1 + z * (1 - a) + z * 1.6 * b})`, filter: b > 0.02 ? `blur(${b * 14}px)` : undefined }}>{children}</AbsoluteFill>;
};
const Clip = ({ dir, from = 0, speed = 1, z0 = 1, z1 = 1.06, d = 4, o = "50% 50%", punch = 0.06 }) => {
  const f = useCurrentFrame();
  return <AbsoluteFill style={{ overflow: "hidden", background: "#000" }}><Shot dir={dir} frame={from + f * speed} style={{ transformOrigin: o, transform: `scale(${mix(z0, z1, go(f, 0, d, LIN)) + punch * (1 - go(f, 0, 0.5, OUT))})` }} /><Vignette o={0.5} /></AbsoluteFill>;
};

// 1. her kitchen. Narration only
const Open = () => {
  const f = useCurrentFrame();
  const shots = [["c_ghee", 40, 1.02, 1.12, "40% 60%"], ["c_milk", 84, 1.02, 1.1, "55% 60%"], ["c_tip", 0, 1.22, 1.34, "56% 92%"]];
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {shots.map(([dir, from, z0, z1, o], i) => <Sequence key={dir} from={s(i * 2)} durationInFrames={s(2)}><Clip dir={dir} from={from} d={2} z0={z0} z1={z1} o={o} punch={i ? 0.05 : 0} /></Sequence>)}
      <AbsoluteFill style={{ background: "#000", opacity: 0.6 * (1 - go(f, 0, 0.3)) }} />
    </AbsoluteFill>
  );
};

// 2. her words become the recipe
const T = [0.9, 2.9, 4.9, 6.9];
const PIC = [["c_carrot", 0], ["c_ghee", 60], ["c_milk", 84], ["c_pour", 0]];
const Become = () => {
  const f = useCurrentFrame();
  const b = go(f, 0, 1.15, IO), sh = go(f, 0.55, 1.0);
  const PX = 80, PY = 170, PW = 920, sc = mix(1, PW / 1920, b);
  return (
    <AbsoluteFill style={{ perspective: 2300, overflow: "hidden" }}>
      <Back />
      <AbsoluteFill style={{ transformStyle: "preserve-3d", transform: `translateZ(${-60 * b}px) rotateY(${5 * b - 8 * go(f, 0.8, 10.5, LIN)}deg) rotateX(${2 * b}deg)` }}>
        <div style={{ position: "absolute", left: PX * b, top: PY * b, width: 1920, height: 1080, transformOrigin: "0 0", transform: `scale(${sc})`, borderRadius: 44 * b, overflow: "hidden", boxShadow: `0 90px 170px rgba(0,0,0,${0.75 * b}), 0 0 0 ${2.5 * b}px rgba(255,235,205,.18)` }}>
          {PIC.map(([dir, from], i) => { const st = i ? T[i] - 0.15 : 0, p = i ? go(f, st, 0.3, IO) : 1; return f >= (i ? s(st) : 0) && (i === 3 || f < s(T[i + 1] + 0.3)) ? <AbsoluteFill key={i} style={{ opacity: p }}><Shot dir={dir} frame={from + (f - s(st)) * 0.9} style={{ transform: `scale(${1.12 - 0.1 * go(f, st, 2.4)})` }} /></AbsoluteFill> : null; })}
        </div>
        <div style={{ position: "absolute", left: PX, top: 720, opacity: go(f, 0.8, 0.6) }}><Wave w={PW} h={60} n={76} color="rgba(240,180,85,.85)" /></div>
        <div style={{ position: "absolute", left: 1060, top: 116, width: 780, height: 848, borderRadius: 28, ...GLASS, opacity: sh, transform: `translateX(${(1 - sh) * 320}px) translateZ(${(1 - sh) * -400}px)`, padding: "48px 48px 0", boxSizing: "border-box", fontFamily: UI, }}>
          <div style={{ fontSize: 64, lineHeight: 1.05, fontWeight: 700, letterSpacing: "-.02em" }}>Gajar ka halwa</div>
          <div style={{ fontSize: 34, lineHeight: "40px", color: C.dim, margin: "10px 0 30px" }}>In her words</div>
          {LINES.map((l, i) => <Row key={i} {...l} quoteP={f >= s(T[i] + 1.4) ? 1 : 0} amountP={go(f, T[i] + 1.4, 0.6)} nameP={go(f, T[i] + 0.6, 0.5)} on={l.ask ? 0 : 0.9 * go(f, T[i] + 1.4, 0.2) * (1 - go(f, T[i] + 1.6, 0.8, IO))} />)}
        </div>
        {LINES.map((l, i) => {
          const a = T[i], fly = go(f, a + 0.65, 0.75, IO);
          if (f < s(a) || f >= s(a + 1.4)) return null;
          const y1 = 116 + 48 + 67 + 10 + 40 + 30 + i * RH + 83, arc = Math.sin(Math.PI * fly);
          return <div key={i} style={{ position: "absolute", left: 0, top: 0, transform: `translate3d(${mix(PX, 1108, fly)}px, ${mix(810, y1, fly) - arc * 130}px, ${arc * 160}px) scale(${mix(84, 34, fly) / 84})`, transformOrigin: "0 0", fontFamily: HER, fontSize: 84, lineHeight: 1.4, whiteSpace: "nowrap", filter: arc > 0.1 && fly < 1 ? `blur(${arc * 1.6}px)` : undefined, color: C.cream, opacity: 1 - 0.34 * fly }}><Words text={l.quote} at={a} gap={0.07} d={0.45} /></div>;
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// 3. the name
const Title = () => {
  const f = useCurrentFrame(); const R = go(f, 0, 0.75, Easing.bezier(0.6, 0, 0.1, 1)) * 1150;
  return (
    <AbsoluteFill style={{ background: C.haldi, clipPath: `circle(${R}px at 960px 540px)`, alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
      <Rings x={960} y={540} color="#d98a0b" />
      <div style={{ transform: `scale(${0.86 + 0.14 * go(f, 0.1, 0.9) + 0.03 * go(f, 0, 2.6, LIN)})`, textAlign: "center" }}>
        <Words text="अंदाज़ से" at={0.2} gap={0.14} d={0.6} style={{ fontFamily: HER, fontSize: 330, lineHeight: 1.36, color: "#3a0d1c" }} />
        <Words text="Dadi’s recipes, written down." at={0.65} style={{ fontFamily: UI, fontSize: 62, fontWeight: 600, color: "#5c1a12", marginTop: -14 }} />
      </div>
    </AbsoluteFill>
  );
};

// 4. the app: tap a line and the whole screen goes to that moment
const App = () => {
  const f = useCurrentFrame();
  const M = 2.45, G = 4.6, tapM = go(f, M, 0.25), tapG = go(f, G, 0.25), toAsk = go(f, 6.3, 0.75, IO);
  const CL = [["c_carrot", 60, 0, "डेढ़ किलो गाजर", "She said it, so it’s her number.", 12], ["c_milk", 84, M, "एक लीटर दूध", "She said it, so it’s her number.", 67], ["c_ghee", 70, G, "घी, बस इतना सा", "She showed it. About 2 to 3 tablespoons.", 41]];
  const k = f >= s(G) ? 2 : f >= s(M) ? 1 : 0, at = CL[k][2];
  const t = f / FPS - at, prev = k ? CL[k - 1][5] + CL[k][2] - CL[k - 1][2] : 12, j = k ? go(f, at, 0.4, IO) : 1, clock = CL[k][5] + t, head = mix(prev, clock, j) / 228;
  const pan = go(f, 0.35, 1.0), touch = go(f, 1.6, 0.5), rowY = (i) => 188 + i * RH + 106;
  const ty = mix(mix(rowY(2), rowY(1), go(f, 3.75, 0.7, IO)), 140, toAsk), tx = mix(400, 515, toAsk);
  const press = (a) => Math.sin(Math.PI * go(f, a - 0.14, 0.28, LIN));
  const ring = (a) => { const p = go(f, a, 0.6); return p > 0 && p < 1 ? <div style={{ position: "absolute", inset: -10, borderRadius: 99, border: `4px solid ${C.haldi}`, opacity: 1 - p, transform: `scale(${1 + p * 1.8})` }} /> : null; };
  return (
    <AbsoluteFill style={{ background: "#120c08", perspective: 2200, overflow: "hidden", fontFamily: UI, color: C.cream }}>
      {CL.map(([dir, from, a], i) => { const p = i ? go(f, a, 0.35, IO) : 1; return i <= k && i >= k - 1 ? <AbsoluteFill key={i} style={{ opacity: p }}><Shot dir={dir} frame={from + (f - s(a)) * 0.95} style={{ transform: `translateX(${i === 1 ? 4 : 8}%) scale(${1.2 + 0.1 * (1 - go(f, a, 0.7)) + 0.0002 * (f - s(a))})` }} /></AbsoluteFill> : null; })}
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(14,9,6,.82), rgba(14,9,6,.25) 52%, transparent 70%), linear-gradient(0deg, rgba(14,9,6,.92), rgba(14,9,6,.5) 24%, transparent 46%)" }} />
      <div style={{ position: "absolute", right: 76, top: 50, fontFamily: HER, fontSize: 60, lineHeight: 1.4, opacity: pan, textShadow: "0 2px 20px rgba(0,0,0,.5)" }}>अंदाज़ से</div>
      <React.Fragment key={k}>
        <div style={{ position: "absolute", left: 1000, top: 716, textShadow: "0 2px 30px rgba(0,0,0,.5)" }}><Words text={CL[k][3]} at={k ? at + 0.1 : 0.8} style={{ fontFamily: HER, fontSize: 112, lineHeight: 1.4, whiteSpace: "nowrap" }} /></div>
        <div style={{ position: "absolute", left: 1004, top: 872 }}><Words text={CL[k][4]} at={k ? at + 0.3 : 1.0} gap={0.03} style={{ fontSize: 42, fontWeight: 500, color: "rgba(255,241,222,.85)" }} /></div>
      </React.Fragment>
      <div style={{ position: "absolute", left: 1004, top: 972, width: 840, opacity: pan, display: "flex", alignItems: "center", gap: 26 }}>
        <svg width="26" height="30" viewBox="0 0 24 28"><rect x="2" y="2" width="7" height="24" rx="2" fill={C.cream} /><rect x="15" y="2" width="7" height="24" rx="2" fill={C.cream} /></svg>
        <div style={{ position: "relative", flex: 1, height: 6, borderRadius: 3, background: "rgba(255,241,222,.3)" }}>
          <div style={{ height: 6, width: `${head * 100}%`, background: C.cream, borderRadius: 3 }} />
          {[12, 41, 67, 140, 185].map((x, i) => <div key={i} style={{ position: "absolute", left: `${(x / 228) * 100}%`, top: -7, width: 20, height: 20, marginLeft: -10, borderRadius: 10, background: i >= 3 ? "#ff6fa8" : C.haldi, transform: `scale(${1 + 0.6 * (i === 2 ? tapM * (1 - tapG) : i === 1 ? tapG : 0)})` }} />)}
        </div>
        <div style={{ width: 150, textAlign: "right", fontSize: 34, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}>{Math.floor(clock / 60)}:{String(Math.floor(clock % 60)).padStart(2, "0")} / 3:48</div>
      </div>
      <div style={{ position: "absolute", left: 64, top: 64, width: 780, height: 810, borderRadius: 32, ...GLASS, padding: "36px 48px", boxSizing: "border-box", transformOrigin: "0 0", opacity: pan, transform: `translateX(${(1 - pan) * -260}px) rotateY(${(1 - pan) * 34}deg) scale(1.1)` }}>
        <div style={{ fontSize: 62, lineHeight: "60px", fontWeight: 700, letterSpacing: "-.02em" }}>Gajar ka halwa</div>
        <div style={{ display: "flex", gap: 44, marginTop: 20, height: 72, fontSize: 32, lineHeight: "44px", fontWeight: 600, color: C.dim }}>
          <span style={{ color: C.cream }}>Ingredients<i style={{ display: "block", height: 4, borderRadius: 2, background: C.haldi, marginTop: 4 }} /></span><span>Steps</span><span style={{ color: "#ff9cc2" }}>Ask Dadi <b style={{ display: "inline-block", minWidth: 36, height: 36, lineHeight: "38px", borderRadius: 18, background: C.rani, color: "#fff", fontSize: 25, textAlign: "center", marginLeft: 4 }}>2</b></span>
        </div>
        {LINES.map((l, i) => { const p = go(f, 0.6 + i * 0.09, 0.6); return <div key={i} style={{ opacity: p, transform: `translateY(${(1 - p) * 40}px)` }}><Row {...l} on={i === 2 ? tapM * (1 - tapG) : i === 1 ? tapG * (1 - toAsk) : 0} press={i === 2 ? press(M) : i === 1 ? press(G) : 0} /></div>; })}
        <div style={{ position: "absolute", left: tx + (1 - go(f, 1.6, 0.7)) * 130, top: ty + (1 - go(f, 1.6, 0.7)) * 160, width: 60, height: 60, margin: -30, opacity: touch }}>
          {ring(M)}{ring(G)}<div style={{ width: 60, height: 60, borderRadius: 30, background: "rgba(255,245,230,.3)", border: "4px solid #fff", boxSizing: "border-box", boxShadow: "0 8px 24px rgba(0,0,0,.45)", transform: `scale(${1 - 0.22 * (press(M) + press(G) + press(7.3))})` }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

// 5. ask dadi: the doubtful steps, and asking about one
const DOUBTS = [["Sugar", "चीनी अंदाज़ से", "She never said how much", "2:20", "चीनी कितनी?", "How much sugar?"], ["Cooking time", "जब तक पक जाए", "She only said “till it’s done”", "3:05", "कितनी देर पकाएँ?", "How long to cook it?"]];
const Ask = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 30% 15%, #d01c62, #a30f49 55%, #7a0936)", clipPath: go(f, 0, 0.8, IO) < 1 ? `circle(${30 + 2100 * go(f, 0, 0.8, IO)}px at 630px 218px)` : undefined, fontFamily: UI, color: C.ink, overflow: "hidden" }}>
      <Rings x={1700} y={120} color="#e8487f" o={0.55} />
      <div style={{ position: "absolute", left: 110, right: 110, top: 66, display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <Words text="Ask Dadi" at={0.1} style={{ fontSize: 132, lineHeight: 1.1, fontWeight: 700, letterSpacing: "-.03em", color: C.paper }} />
        <Words text="2 things she left unclear" at={0.6} style={{ fontSize: 50, fontWeight: 500, color: "#ffd27a" }} />
      </div>
      {DOUBTS.map(([name, quote, why, time, q, en], i) => { const a = 0.5 + i * 0.75, p = go(f, a, 0.8), k = go(f, 2.5 + i * 0.8, 0.6); return (
        <div key={i} style={{ position: "absolute", left: 110, top: 262 + i * 378 + (1 - p) * 140, width: 1700, height: 348, borderRadius: 36, overflow: "hidden", background: C.paper, boxShadow: "0 50px 110px rgba(60,0,26,.45)", opacity: p }}>
          <div style={{ position: "absolute", left: 0, top: 0, width: 440, height: 348, overflow: "hidden" }}>{i ? <Shot dir="c_stir" frame={f * 0.4} style={{ transform: "scale(1.25)" }} /> : <Shot dir="c_pour" frame={f * 0.35} style={{ transform: "scale(1.6) translate(-4%, -17%)" }} />}</div>
          <div style={{ position: "absolute", left: 494, top: 44 }}>
            <div style={{ fontSize: 68, lineHeight: "72px", fontWeight: 700, letterSpacing: "-.02em" }}>{name}</div>
            <div style={{ fontFamily: HER, fontSize: 48, lineHeight: "74px", color: C.soft }}>{quote}</div>
            <div style={{ fontSize: 36, lineHeight: "44px", fontWeight: 500, marginTop: 2 }}>{why}</div>
            <div style={{ marginTop: 14 }}><Pill light ask size={32}>{time}</Pill></div>
          </div>
          <div style={{ position: "absolute", right: 0, top: 0, width: 690, height: 348, background: C.haldi, transform: `translateX(${(1 - k) * 100}%)`, padding: "58px 54px", boxSizing: "border-box", color: "#3a0d1c" }}>
            <div style={{ fontSize: 36, lineHeight: "44px", fontWeight: 600, opacity: 0.8 }}>Just ask her</div>
            <div style={{ fontFamily: HER, fontSize: 88, lineHeight: "126px", whiteSpace: "nowrap" }}>{q}</div>
            <div style={{ fontSize: 40, lineHeight: "48px", fontWeight: 500 }}>{en}</div>
          </div>
        </div>); })}
    </AbsoluteFill>
  );
};

// 6. how it works
const HI = [["घी", "0:40.9"], ["बस", "0:41.4"], ["इतना", "0:41.8"], ["सा", "0:42.1"]];
const A = [0.55, 2.7, 7.7, 11.1];
const Stage = ({ i, x, name, role, children, f }) => (
  <div style={{ position: "absolute", left: i * 1920, top: 0, width: 1920, height: 1080 }}>
    <div style={{ position: "absolute", left: 110, top: 330, width: 640, fontFamily: UI, color: C.cream, transform: `translateX(${(i * 1920 - x) * 0.18}px)` }}>
      <Words text={name} at={A[i]} style={{ fontSize: 108, lineHeight: 1.04, fontWeight: 600, letterSpacing: "-.025em" }} />
      <Words text={role} at={A[i] + 0.15} gap={0.03} style={{ fontSize: 46, lineHeight: 1.3, marginTop: 28, maxWidth: 540, color: "rgba(246,239,228,.68)" }} />
    </div>
    <div style={{ position: "absolute", left: 790, top: 160, width: 1040, height: 760, perspective: 1800 }}>
      <div style={{ width: "100%", height: "100%", transformStyle: "preserve-3d", transform: `rotateY(${-17 + 12 * go(f, A[i], 5, LIN)}deg) rotateX(3deg)`, position: "relative" }}>{children}</div>
    </div>
  </div>
);
const Aws = () => {
  const f = useCurrentFrame();
  const x = 1920 * (go(f, 2.35, 0.95, IO) + go(f, 7.3, 0.95, IO) + go(f, 10.75, 0.95, IO));
  const sh = "0 80px 140px rgba(0,0,0,.6), inset 0 0 0 1.5px rgba(255,238,212,.16)";
  const wipe = go(f, 0, 1.0, IO), up = go(f, 0, 1.05, IO), zoom = go(f, 8.1, 1.4, IO), br = go(f, 9.2, 0.5);
  return (
    <AbsoluteFill style={{ overflow: "hidden", clipPath: wipe < 1 ? `circle(${mix(150, 2150, wipe)}px at 330px 436px)` : undefined }}>
      <Back dir="c_ghee" frame={120} b={0.34} />
      <div style={{ position: "absolute", inset: 0, transform: `translate3d(${-x}px,0,0)` }}>
        <Stage i={0} x={x} f={f} name="Amazon S3" role="Keeps her video safe">
          <div style={{ position: "absolute", inset: "50px 0 auto", height: 585, borderRadius: 28, overflow: "hidden", transform: `translate(${-1200 * (1 - up)}px, ${-88 * (1 - up)}px) scale(${mix(0.62, 1, up)})`, boxShadow: sh }}><Shot dir="c_pour" frame={123 + f * 0.35} style={{ transform: `scale(${mix(1.6, 1.15, up)}) translate(${-4 * (1 - up)}%, ${mix(-17, -6, up)}%)` }} /></div>
          <div style={{ position: "absolute", left: 0, top: 672, fontFamily: UI, fontSize: 42, color: C.ghee, opacity: go(f, 1.1, 0.4) }}>videos/dadi.mp4</div>
        </Stage>
        <Stage i={1} x={x} f={f} name="Amazon Transcribe" role="Every Hindi word, with its own time">
          <div style={{ background: "linear-gradient(160deg,rgba(255,244,228,.14),rgba(255,244,228,.05))", boxShadow: sh, borderRadius: 28, position: "absolute", inset: "80px 0 110px", padding: "70px 56px", boxSizing: "border-box" }}>
            <Wave w={928} h={160} n={66} color="rgba(240,180,85,.9)" />
            <div style={{ display: "flex", justifyContent: "space-between", marginTop: 56 }}>
              {HI.map(([a, b], i) => { const p = go(f, 3.5 + i * 0.5, 0.5); return <div key={i} style={{ opacity: p, transform: `translateY(${(1 - p) * 40}px) scale(${0.85 + 0.15 * p})`, textAlign: "center" }}><div style={{ fontFamily: HER, fontSize: 112, lineHeight: 1.4, color: C.cream }}>{a}</div><div style={{ fontFamily: UI, fontSize: 40, color: C.ghee, fontVariantNumeric: "tabular-nums" }}>{b}</div></div>; })}
            </div>
          </div>
        </Stage>
        <Stage i={2} x={x} f={f} name="Gemini" role="Zooms in on the moments that matter">
          <div style={{ position: "absolute", inset: "50px 0 auto", height: 585, borderRadius: 28, overflow: "hidden", boxShadow: sh }}>
            <Shot dir="c_ghee" frame={60 + Math.max(0, f - s(7.5)) * 0.45} style={{ transform: `scale(${1 + 1.5 * zoom})`, transformOrigin: "48% 55%" }} />
            <div style={{ position: "absolute", left: `calc(50% + ${interpolate(f / FPS, [9.25, 10.6], [46, 21], CL)}px)`, top: `calc(50% + ${interpolate(f / FPS, [9.25, 9.7, 10.1, 10.6], [147, 91, 31, -17], CL)}px)`, width: 330, height: 300, opacity: br, transform: `translate(-50%,-50%) scale(${1.35 - 0.35 * br})`, border: `4px solid ${C.ghee}`, borderRadius: 24 }} />
          </div>
          <div style={{ position: "absolute", left: 0, top: 672, fontFamily: UI, fontSize: 54, fontWeight: 600, color: C.cream }}><Words text="About 2 to 3 tablespoons" at={9.3} /></div>
        </Stage>
        <Stage i={3} x={x} f={f} name="Strands Agents" role="Writes the recipe. Every quote gets checked.">
          <div style={{ position: "absolute", inset: "30px 0 auto", ...GLASS, borderRadius: 28, padding: "14px 50px 14px" }}>
            {LINES.map((l, i) => { const p = go(f, 11.4 + i * 0.25, 0.5); return <div key={i} style={{ opacity: p, transform: `translateY(${(1 - p) * 50}px)` }}><Row {...l} on={0.9 * go(f, 13.4 + i * 0.22, 0.2) * (1 - go(f, 13.65 + i * 0.22, 0.5))} style={i ? {} : { borderTop: 0 }} /></div>; })}
          </div>
        </Stage>
      </div>
    </AbsoluteFill>
  );
};

// 7. she tastes it, and the close
const End = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Still name="halwa" d={7} z={1.02} dz={0.07} o="55% 70%" /><AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(0,0,0,.5), transparent 60%)" }} />
      <div style={{ position: "absolute", left: 132, top: 330 }}>
        <Words text="अंदाज़ से" at={0.95} gap={0.14} style={{ fontFamily: HER, fontSize: 180, lineHeight: 1.4, color: C.cream }} />
        <Words text="Her recipe. Now yours too." at={1.4} style={{ fontFamily: UI, fontSize: 48, fontWeight: 500, color: "rgba(246,239,228,.75)", marginLeft: 8 }} />
      </div>
      <AbsoluteFill style={{ background: "#000", opacity: go(f, 4.1, 0.8, IO) }} />
    </AbsoluteFill>
  );
};

const CUTS = [
  [Open, 0, 6, { inn: 0, out: 0 }], [Become, 6, 10.5, { inn: 0 }], [Title, 16, 2.9, { inn: 0 }], [App, 18.5, 8.0, { out: 0 }], [Ask, 25.75, 6.9, { inn: 0, out: 0 }], [Aws, 31.6, 15.2, { inn: 0 }],
  [() => <Clip dir="c_taste" d={6.3} z0={1} z1={1.08} punch={0.03} />, 46.5, 6.3, {}], [End, 52.5, 5, { out: 0 }],
];
export const VO = [["n1", 0.8], ["n2", 6.8], ["n3", 20.0], ["n4", 26.1], ["n5", 31.45], ["n6", 39.15], ["n7", 48.5]];
const Film = () => (
  <AbsoluteFill style={{ background: "#0b0907" }}>
    {CUTS.map(([X, a, d, m], i) => <Sequence key={i} from={s(a)} durationInFrames={s(d)}><Move d={d} {...m}><X /></Move></Sequence>)}
    {VO.map(([n, a]) => <Sequence key={n} from={s(a)}><Audio src={staticFile(`vo3/${n}.wav`)} volume={1} /></Sequence>)}
    <Audio src={staticFile("mix.wav")} />
  </AbsoluteFill>
);
registerRoot(() => <Composition id="Film" component={Film} width={1920} height={1080} fps={FPS} durationInFrames={s(57.5)} />);
