import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

/**
 * @aihabaruz 3D Motion Director Kit (Remotion 4 + CSS 3D Perspective/Isometric Craft)
 * Strictly enforces every rule from `remotion-motion-graphics` & `nega-tv-viral-video`:
 * - Zero linear interpolation (spring + Bezier curves + CLAMP everywhere)
 * - Multi-property 3D entrances (opacity + translateY + scale + rotateX/Y) & faster exits
 * - 5-layer cinema stack: 3D BgMesh/Floor -> 3D Assets -> Graphics/Type -> ColorGrade -> Grain + Vignette
 * - Strict 9:16 Reels safe zone (y = 240..1680, x = 76..1004)
 * - Outlined 2-3 word punch subtitles (NO dark box covering video)
 */

export const CLAMP = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

export const SAFE_9_16 = {
  top: 235,
  bottom: 245,
  horizontal: 74,
  subtitleBottom: 420,
  progressBottom: 360,
} as const;

export const THEME = {
  colors: {
    bg: "#070B14",
    bgAlt: "#0F172A",
    surface: "rgba(15, 23, 42, 0.84)",
    surfaceBorder: "rgba(148, 163, 184, 0.24)",
    primary: "#38BDF8",
    gold: "#FACC15",
    emerald: "#10B981",
    danger: "#EF4444",
    text: "#F8FAFC",
    textMuted: "#94A3B8",
    stroke: "#050811",
  },
  fonts: {
    display: "'SF Pro Display', 'DejaVu Sans', 'Montserrat', 'Helvetica Neue', system-ui, sans-serif",
    body: "'SF Pro Text', 'DejaVu Sans', 'Inter', system-ui, sans-serif",
    mono: "'JetBrains Mono', 'DejaVu Sans Mono', Menlo, monospace",
  },
  ease: {
    out: Easing.bezier(0.16, 1, 0.3, 1),
    inOut: Easing.bezier(0.83, 0, 0.17, 1),
    in: Easing.bezier(0.7, 0, 0.84, 0),
  },
  spring: {
    snappy: { damping: 14, stiffness: 165, mass: 0.65 },
    smooth: { damping: 20, stiffness: 95, mass: 1.0 },
    bouncy: { damping: 11, stiffness: 175, mass: 0.7 },
  },
} as const;

export const SfxCue: React.FC<{
  hitFrame: number;
  leadFrames?: number;
  src: string;
  volume?: number;
  durationInFrames?: number;
}> = ({ hitFrame, leadFrames = 3, src, volume = 0.45, durationInFrames = 18 }) => {
  const from = Math.max(0, Math.round(hitFrame - leadFrames));
  return (
    <Sequence from={from} durationInFrames={durationInFrames}>
      <Audio src={staticFile(src)} volume={volume} />
    </Sequence>
  );
};

export const IdleBreathing3D: React.FC<{
  children: React.ReactNode;
  floatPx?: number;
  tiltAmp?: number;
  periodFrames?: number;
  style?: React.CSSProperties;
}> = ({ children, floatPx = 6, tiltAmp = 1.4, periodFrames = 52, style }) => {
  const frame = useCurrentFrame();
  const phase = (frame / periodFrames) * Math.PI * 2;
  const dy = Math.sin(phase) * floatPx;
  const ry = Math.cos(phase * 0.7) * tiltAmp;
  return (
    <div
      style={{
        transform: `translateY(${dy.toFixed(2)}px) rotateY(${ry.toFixed(2)}deg)`,
        transformStyle: "preserve-3d",
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const Entrance3D: React.FC<{
  children: React.ReactNode;
  delay?: number;
  risePx?: number;
  rotateXDeg?: number;
  rotateYDeg?: number;
  preset?: "snappy" | "smooth" | "bouncy";
  style?: React.CSSProperties;
}> = ({
  children,
  delay = 0,
  risePx = 34,
  rotateXDeg = 14,
  rotateYDeg = 0,
  preset = "snappy",
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({
    frame: Math.max(0, frame - delay),
    fps,
    config: THEME.spring[preset],
  });
  const op = frame < delay ? 0 : interpolate(p, [0, 0.55, 1], [0, 1, 1], CLAMP);
  const y = interpolate(p, [0, 1], [risePx, 0], CLAMP);
  const sc = interpolate(p, [0, 1], [0.9, 1], CLAMP);
  const rx = interpolate(p, [0, 1], [rotateXDeg, 0], CLAMP);
  const ry = interpolate(p, [0, 1], [rotateYDeg, 0], CLAMP);

  return (
    <div
      style={{
        opacity: op,
        transform: `perspective(1100px) translateY(${y.toFixed(1)}px) scale(${sc.toFixed(3)}) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`,
        transformStyle: "preserve-3d",
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const SceneEnvelope3D: React.FC<{
  children: React.ReactNode;
  exitFrames?: number;
}> = ({ children, exitFrames = 9 }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const exitStart = Math.max(0, durationInFrames - exitFrames);
  const exitP = interpolate(frame, [exitStart, durationInFrames], [0, 1], {
    ...CLAMP,
    easing: THEME.ease.in,
  });
  const opacity = 1 - exitP;
  const scale = interpolate(exitP, [0, 1], [1, 0.96], CLAMP);
  const ty = interpolate(exitP, [0, 1], [0, -18], CLAMP);

  return (
    <AbsoluteFill
      style={{
        opacity,
        transform: `translateY(${ty.toFixed(1)}px) scale(${scale.toFixed(3)})`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

export const FiveLayer3DStage: React.FC<{
  children: React.ReactNode;
  accentColor?: string;
  bgAsset?: React.ReactNode;
}> = ({ children, accentColor = THEME.colors.primary, bgAsset }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const prog = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 1], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });

  // 3D depth orb drift
  const orb1X = interpolate(prog, [0, 1], [-80, 140], CLAMP);
  const orb2Y = interpolate(prog, [0, 1], [120, -100], CLAMP);
  // Continuous 3D perspective floor grid motion
  const gridShift = (frame * 2.6) % 72;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.colors.bg, overflow: "hidden" }}>
      {/* LAYER 1: Animated 3D Depth BgMesh + Moving Perspective Floor Grid */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 24%, #111C33 0%, ${THEME.colors.bg} 74%)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 180,
          left: 160 + orb1X,
          width: 640,
          height: 640,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accentColor}2E 0%, transparent 70%)`,
          filter: "blur(75px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 220 + orb2Y,
          right: -90,
          width: 580,
          height: 580,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(250, 204, 21, 0.14) 0%, transparent 72%)",
          filter: "blur(85px)",
        }}
      />

      {/* True 3D Perspective Architectural Grid Floor */}
      <div
        style={{
          position: "absolute",
          left: -260,
          right: -260,
          bottom: -140,
          height: 760,
          perspective: 760,
          overflow: "hidden",
          opacity: 0.34,
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "150%",
            transform: `rotateX(69deg) translateY(${gridShift}px)`,
            backgroundImage: `
              linear-gradient(to right, ${accentColor}38 1.5px, transparent 1.5px),
              linear-gradient(to bottom, ${accentColor}38 1.5px, transparent 1.5px)
            `,
            backgroundSize: "72px 72px",
            maskImage: "linear-gradient(to bottom, transparent 0%, black 42%, black 88%, transparent 100%)",
            WebkitMaskImage: "linear-gradient(to bottom, transparent 0%, black 42%, black 88%, transparent 100%)",
          }}
        />
      </div>

      {/* LAYER 2: Media Assets (eased Ken Burns / 3D frames) */}
      {bgAsset && <AbsoluteFill>{bgAsset}</AbsoluteFill>}

      {/* LAYER 3: Graphics, 3D Cards, Kinetic Typography */}
      <AbsoluteFill>{children}</AbsoluteFill>

      {/* LAYER 4: Subtle Cinema Color Grade */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, rgba(7,11,20,0.22) 0%, transparent 32%, transparent 70%, rgba(7,11,20,0.46) 100%)`,
          pointerEvents: "none",
        }}
      />

      {/* LAYER 5: Procedural Grain + Film Vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at center, transparent 54%, rgba(3, 6, 14, 0.62) 100%)",
          pointerEvents: "none",
        }}
      />
      <svg
        width="1080"
        height="1920"
        style={{
          position: "absolute",
          inset: 0,
          opacity: 0.045,
          mixBlendMode: "overlay",
          pointerEvents: "none",
        }}
      >
        <filter id="cinemaGrain3d">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.78"
            numOctaves={2}
            seed={frame % 6}
          />
        </filter>
        <rect width="1080" height="1920" filter="url(#cinemaGrain3d)" />
      </svg>
    </AbsoluteFill>
  );
};

export const KenBurns3DCard: React.FC<{
  src: string;
  width: number;
  height: number;
  rotateYFrom?: number;
  rotateYTo?: number;
  rotateX?: number;
  borderColor?: string;
  overlay?: React.ReactNode;
}> = ({
  src,
  width,
  height,
  rotateYFrom = -7,
  rotateYTo = 7,
  rotateX = 5,
  borderColor = "rgba(56, 189, 248, 0.55)",
  overlay,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 1], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });
  const ry = interpolate(p, [0, 1], [rotateYFrom, rotateYTo], CLAMP);
  const imgScale = interpolate(p, [0, 1], [1.0, 1.09], CLAMP);
  const panX = interpolate(p, [0, 1], [-12, 12], CLAMP);

  return (
    <div
      style={{
        width,
        height,
        transform: `perspective(1200px) rotateY(${ry.toFixed(2)}deg) rotateX(${rotateX}deg)`,
        borderRadius: 30,
        overflow: "hidden",
        position: "relative",
        border: `2.5px solid ${borderColor}`,
        boxShadow:
          "0 34px 75px rgba(0, 0, 0, 0.65), 0 0 36px rgba(56, 189, 248, 0.22), inset 0 1px 0 rgba(255,255,255,0.35)",
        backgroundColor: "#0B1221",
      }}
    >
      <Img
        src={staticFile(src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${imgScale.toFixed(3)}) translateX(${panX.toFixed(1)}px)`,
        }}
      />
      {/* 3D Specular Glass Top Sheen */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(135deg, rgba(255,255,255,0.16) 0%, transparent 36%, rgba(5,10,22,0.35) 100%)",
          pointerEvents: "none",
        }}
      />
      {overlay}
    </div>
  );
};

export const Diegetic3DBillboard: React.FC<{
  title: string;
  value: string;
  subtitle: string;
  delay?: number;
}> = ({ title, value, subtitle, delay = 6 }) => {
  return (
    <Entrance3D delay={delay} risePx={44} rotateXDeg={22} rotateYDeg={-8} preset="bouncy">
      <IdleBreathing3D floatPx={5} tiltAmp={1.6} periodFrames={44}>
        <div
          style={{
            background: "linear-gradient(160deg, rgba(15,23,42,0.94) 0%, rgba(10,16,32,0.96) 100%)",
            border: `3px solid ${THEME.colors.primary}`,
            borderRadius: 28,
            padding: "26px 42px",
            width: 780,
            textAlign: "center",
            boxShadow:
              "0 28px 65px rgba(0,0,0,0.65), 0 0 42px rgba(56, 189, 248, 0.28), inset 0 1px 0 rgba(255,255,255,0.28)",
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.mono,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 3.2,
              color: THEME.colors.primary,
              textTransform: "uppercase",
            }}
          >
            {title}
          </div>
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 82,
              fontWeight: 900,
              color: THEME.colors.gold,
              lineHeight: 1.06,
              marginTop: 8,
              fontVariantNumeric: "tabular-nums",
              textShadow: "0 6px 26px rgba(250, 204, 21, 0.35)",
            }}
          >
            {value}
          </div>
          {subtitle && (
            <div
              style={{
                fontFamily: THEME.fonts.body,
                fontSize: 28,
                fontWeight: 600,
                color: THEME.colors.text,
                marginTop: 8,
              }}
            >
              {subtitle}
            </div>
          )}
        </div>
      </IdleBreathing3D>
    </Entrance3D>
  );
};

export const SceneTopHook: React.FC<{
  text: string;
  accentWord?: string;
  accentColor?: string;
  startFrame?: number;
  endFrame?: number;
  top?: number;
}> = ({
  text,
  accentWord,
  accentColor = THEME.colors.primary,
  startFrame = 4,
  endFrame = 108,
  top = 282,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!text || frame < startFrame || frame > endFrame) {
    return null;
  }

  const enterP = spring({
    frame: Math.max(0, frame - startFrame),
    fps,
    config: THEME.spring.snappy,
  });
  const exitFrames = 8;
  const exitP = interpolate(frame, [Math.max(startFrame, endFrame - exitFrames), endFrame], [0, 1], {
    ...CLAMP,
    easing: THEME.ease.in,
  });

  const op = Math.min(enterP, 1 - exitP);
  const dy = interpolate(enterP, [0, 1], [-22, 0], CLAMP) - interpolate(exitP, [0, 1], [0, 14], CLAMP);
  const sc = interpolate(enterP, [0, 1], [0.9, 1.0], CLAMP) * interpolate(exitP, [0, 1], [1.0, 0.94], CLAMP);
  const breathe = Math.sin((frame / 46) * Math.PI * 2) * 2.5;
  const words = text.split(/\s+/).filter(Boolean);

  return (
    <div
      style={{
        position: "absolute",
        top,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        textAlign: "center",
        opacity: op,
        transform: `translateY(${(dy + breathe).toFixed(1)}px) scale(${sc.toFixed(3)})`,
        pointerEvents: "none",
      }}
    >
      <span
        style={{
          fontFamily: THEME.fonts.display,
          fontSize: 56,
          fontWeight: 900,
          lineHeight: 1.12,
          letterSpacing: -0.6,
          textTransform: "uppercase",
          WebkitTextStroke: `4.5px ${THEME.colors.stroke}`,
          paintOrder: "stroke fill",
          textShadow: "0 6px 0 #050811, 0 12px 28px rgba(0,0,0,0.8)",
        }}
      >
        {words.map((w, idx) => {
          const isHl = accentWord
            ? w.toLowerCase().includes(accentWord.toLowerCase())
            : idx === words.length - 1;
          return (
            <React.Fragment key={idx}>
              <span style={{ color: isHl ? accentColor : "#FFFFFF" }}>{w}</span>
              {idx < words.length - 1 ? " " : ""}
            </React.Fragment>
          );
        })}
      </span>
    </div>
  );
};

export const OutlinedPunchSubtitle: React.FC<{
  text: string;
  startFrame: number;
  endFrame?: number;
  accentColor?: string;
  fontSize?: number;
  bottom?: number;
}> = ({
  text,
  startFrame,
  endFrame,
  accentColor = THEME.colors.gold,
  fontSize = 56,
  bottom = SAFE_9_16.subtitleBottom,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame: Math.max(0, frame - startFrame),
    fps,
    config: THEME.spring.snappy,
  });
  const op = frame < startFrame ? 0 : pop;
  const dy = interpolate(pop, [0, 1], [16, 0], CLAMP);
  const sc = interpolate(pop, [0, 1], [0.9, 1], CLAMP);

  const words = text.split(/\s+/).filter(Boolean);
  const useKaraoke = typeof endFrame === "number" && endFrame > startFrame + 4 && words.length > 0;
  let activeWordIdx = -1;
  if (useKaraoke && endFrame) {
    const span = Math.max(1, endFrame - startFrame);
    const prog = interpolate(frame, [startFrame, endFrame], [0, 0.999], {
      ...CLAMP,
      easing: THEME.ease.out,
    });
    // Weighted by character length so longer Uzbek words stay highlighted naturally
    const weights = words.map((w) => Math.max(2, w.length));
    const totalW = weights.reduce((a, b) => a + b, 0) || 1;
    let acc = 0;
    activeWordIdx = words.length - 1;
    const target = ((frame - startFrame) / span) * totalW;
    for (let i = 0; i < weights.length; i++) {
      acc += weights[i];
      if (target <= acc || prog >= 0.999) {
        activeWordIdx = i;
        break;
      }
    }
  }

  return (
    <div
      style={{
        position: "absolute",
        bottom,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        alignItems: "baseline",
        columnGap: 18,
        rowGap: 6,
        opacity: op,
        transform: `translateY(${dy.toFixed(1)}px) scale(${sc.toFixed(3)})`,
        pointerEvents: "none",
      }}
    >
      {words.map((w, idx) => {
        const isAccent = useKaraoke
          ? idx === activeWordIdx
          : idx === words.length - 1 ||
            /\d|AI|BEPUL|SONIYA|DOLLAR|GAMMA|NOTEBOOK|PERPLEXITY|KLING|QWEN|DEEPSEEK|CURSOR/i.test(w);
        return (
          <span
            key={idx}
            style={{
              fontFamily: THEME.fonts.display,
              fontSize,
              fontWeight: 900,
              lineHeight: 1.14,
              letterSpacing: -0.4,
              textTransform: "uppercase",
              color: isAccent ? accentColor : "#FFFFFF",
              WebkitTextStroke: `5px ${THEME.colors.stroke}`,
              paintOrder: "stroke fill",
              textShadow: "0 6px 0 #050811, 0 12px 28px rgba(0,0,0,0.88)",
              display: "inline-block",
              transform: isAccent && useKaraoke ? "scale(1.07)" : "scale(1)",
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

export const SafeProgressBar: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const pct = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 100], {
    ...CLAMP,
    easing: THEME.ease.out,
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: SAFE_9_16.progressBottom,
        left: SAFE_9_16.horizontal + 20,
        right: SAFE_9_16.horizontal + 20,
        height: 6,
        borderRadius: 99,
        backgroundColor: "rgba(255, 255, 255, 0.16)",
        overflow: "hidden",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          width: `${pct.toFixed(2)}%`,
          height: "100%",
          borderRadius: 99,
          background: `linear-gradient(90deg, ${THEME.colors.primary}, ${THEME.colors.gold})`,
        }}
      />
    </div>
  );
};
