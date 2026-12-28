import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CLAMP,
  Diegetic3DBillboard,
  Entrance3D,
  FiveLayer3DStage,
  IdleBreathing3D,
  KenBurns3DCard,
  OutlinedPunchSubtitle,
  SAFE_9_16,
  SafeProgressBar,
  SceneEnvelope3D,
  SfxCue,
  THEME,
} from "./MotionKit3D";

export interface SubtitlePhrase {
  startFrame: number;
  endFrame: number;
  text: string;
}

export interface ToolCardItem {
  name: string;
  tokens: string;
  score: number;
}

export type AiNews3DReelProps = {
  durationInFrames: number;
  title: string;
  badge: string;
  category: string;
  beforeLabel: string;
  afterLabel: string;
  livePrompt: string;
  metricTitle: string;
  metricValue: string;
  metricSub: string;
  cards: ToolCardItem[];
  subtitles: SubtitlePhrase[];
  audioFile: string;
  coverFile: string;
  beforeImageFile: string;
  actionImageFile: string;
  afterImageFile: string;
  mascotPointFile: string;
  mascotWaveFile: string;
};

export const AiNews3DReel: React.FC<AiNews3DReelProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames: D } = useVideoConfig();

  // Frame 0..3: White Square Editorial Cover for Instagram thumbnailOffset=0
  const coverHoldFrames = 4;
  const s1Start = coverHoldFrames;
  const s1End = Math.round(D * 0.23);
  const s2End = Math.round(D * 0.49);
  const s3End = Math.round(D * 0.74);
  const s4CardsEnd = Math.round(D * 0.89);

  const activeSub = props.subtitles.find(
    (s) => frame >= s.startFrame && frame <= s.endFrame
  );

  // Clean header & mascot animation helpers
  const hookWords = props.title.split(/\s+/).filter(Boolean).slice(0, 8);

  return (
    <AbsoluteFill>
      {/* Master Zero-Accent Uzbek Voiceover (NO looping background music!) */}
      {props.audioFile && <Audio src={staticFile(props.audioFile)} volume={1.0} />}

      {/* Crisp Cinema SFX placed 2-3 frames BEFORE visual hits */}
      <SfxCue hitFrame={s1Start + 2} leadFrames={2} src="sfx/bass_hit.wav" volume={0.55} />
      <SfxCue hitFrame={s1End} leadFrames={3} src="sfx/whoosh.wav" volume={0.48} />
      <SfxCue hitFrame={s1End + 14} leadFrames={1} src="sfx/tick.wav" volume={0.32} durationInFrames={6} />
      <SfxCue hitFrame={s1End + 22} leadFrames={1} src="sfx/tick.wav" volume={0.32} durationInFrames={6} />
      <SfxCue hitFrame={s1End + 30} leadFrames={1} src="sfx/tick.wav" volume={0.32} durationInFrames={6} />
      <SfxCue hitFrame={s2End} leadFrames={3} src="sfx/whoosh.wav" volume={0.5} />
      <SfxCue hitFrame={s2End + 18} leadFrames={2} src="sfx/chime.wav" volume={0.52} durationInFrames={24} />
      <SfxCue hitFrame={s3End} leadFrames={3} src="sfx/pop.wav" volume={0.48} />
      <SfxCue hitFrame={s4CardsEnd} leadFrames={3} src="sfx/chime.wav" volume={0.55} durationInFrames={24} />

      {/* 5-Layer 3D Motion Graphics Stage */}
      <FiveLayer3DStage>
        {/* Top 9:16 Safe-Zone Header Pills */}
        {frame >= coverHoldFrames && (
          <>
            <Entrance3D delay={coverHoldFrames + 1} risePx={18} rotateXDeg={0} preset="snappy">
              <div
                style={{
                  position: "absolute",
                  top: SAFE_9_16.top,
                  left: SAFE_9_16.horizontal,
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  background: "rgba(15, 23, 42, 0.85)",
                  border: "1.5px solid rgba(255,255,255,0.22)",
                  padding: "10px 24px",
                  borderRadius: 999,
                }}
              >
                <div
                  style={{
                    width: 12,
                    height: 12,
                    borderRadius: "50%",
                    backgroundColor: THEME.colors.primary,
                    boxShadow: `0 0 12px ${THEME.colors.primary}`,
                  }}
                />
                <span
                  style={{
                    fontFamily: THEME.fonts.display,
                    fontSize: 25,
                    fontWeight: 800,
                    color: THEME.colors.text,
                  }}
                >
                  @aihabaruz
                </span>
              </div>
            </Entrance3D>

            <Entrance3D delay={coverHoldFrames + 5} risePx={18} rotateXDeg={0} preset="snappy">
              <div
                style={{
                  position: "absolute",
                  top: SAFE_9_16.top,
                  right: SAFE_9_16.horizontal,
                  background: "rgba(15, 23, 42, 0.85)",
                  border: `1.5px solid ${THEME.colors.primary}`,
                  padding: "10px 22px",
                  borderRadius: 999,
                  fontFamily: THEME.fonts.mono,
                  fontSize: 21,
                  fontWeight: 800,
                  color: THEME.colors.primary,
                }}
              >
                {props.badge}
              </div>
            </Entrance3D>
          </>
        )}

        {/* ════════════════════════════════════════════════════════════════
            SCENE 1 (0.14s .. 23%): 3D KINETIC HOOK + TILTING 3D SPLIT STAGE
           ════════════════════════════════════════════════════════════════ */}
        <Sequence from={s1Start} durationInFrames={Math.max(10, s1End - s1Start)} name="Scene1_3DHook">
          <SceneEnvelope3D exitFrames={8}>
            <div
              style={{
                position: "absolute",
                top: 325,
                left: 0,
                right: 0,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 28,
              }}
            >
              {/* 3D Split Preview Container */}
              <Entrance3D delay={2} risePx={46} rotateXDeg={18} preset="bouncy">
                <div style={{ display: "flex", gap: 22, alignItems: "center" }}>
                  <div style={{ position: "relative" }}>
                    <KenBurns3DCard
                      src={props.beforeImageFile}
                      width={435}
                      height={540}
                      rotateYFrom={10}
                      rotateYTo={5}
                      rotateX={4}
                      borderColor="rgba(239, 68, 68, 0.75)"
                    />
                    <div
                      style={{
                        position: "absolute",
                        top: 20,
                        left: 20,
                        background: "rgba(185, 28, 45, 0.92)",
                        padding: "8px 18px",
                        borderRadius: 12,
                        fontFamily: THEME.fonts.mono,
                        fontSize: 21,
                        fontWeight: 800,
                        color: "#FFFFFF",
                      }}
                    >
                      {props.beforeLabel}
                    </div>
                  </div>

                  <div style={{ position: "relative" }}>
                    <KenBurns3DCard
                      src={props.afterImageFile}
                      width={435}
                      height={540}
                      rotateYFrom={-10}
                      rotateYTo={-5}
                      rotateX={4}
                      borderColor="rgba(16, 185, 129, 0.85)"
                    />
                    <div
                      style={{
                        position: "absolute",
                        top: 20,
                        right: 20,
                        background: "rgba(16, 185, 129, 0.94)",
                        padding: "8px 18px",
                        borderRadius: 12,
                        fontFamily: THEME.fonts.mono,
                        fontSize: 21,
                        fontWeight: 800,
                        color: "#052E16",
                      }}
                    >
                      {props.afterLabel}
                    </div>
                  </div>
                </div>
              </Entrance3D>

              {/* Staggered Word-by-Word 3D Hook Title */}
              <div
                style={{
                  maxWidth: 910,
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "center",
                  columnGap: 16,
                  rowGap: 10,
                  padding: "20px 30px",
                  borderRadius: 28,
                  background: "rgba(10, 16, 30, 0.84)",
                  border: "2px solid rgba(56, 189, 248, 0.45)",
                  boxShadow: "0 22px 50px rgba(0,0,0,0.55)",
                }}
              >
                {hookWords.map((w, idx) => (
                  <Entrance3D
                    key={idx}
                    delay={4 + idx * 2}
                    risePx={20}
                    rotateXDeg={20}
                    preset="snappy"
                  >
                    <span
                      style={{
                        fontFamily: THEME.fonts.display,
                        fontSize: 52,
                        fontWeight: 900,
                        color: idx >= hookWords.length - 2 ? THEME.colors.gold : "#FFFFFF",
                        lineHeight: 1.12,
                      }}
                    >
                      {w}
                    </span>
                  </Entrance3D>
                ))}
              </div>
            </div>
          </SceneEnvelope3D>
        </Sequence>

        {/* ════════════════════════════════════════════════════════════════
            SCENE 2 (23% .. 49%): 3D LIVE PROMPT TERMINAL + HOLOGRAM SCANNER
           ════════════════════════════════════════════════════════════════ */}
        <Sequence from={s1End} durationInFrames={Math.max(10, s2End - s1End)} name="Scene2_3DTerminal">
          <SceneEnvelope3D exitFrames={8}>
            <Scene2TerminalAndScan
              actionImageFile={props.actionImageFile}
              livePrompt={props.livePrompt}
              mascotPointFile={props.mascotPointFile}
            />
          </SceneEnvelope3D>
        </Sequence>

        {/* ════════════════════════════════════════════════════════════════
            SCENE 3 (49% .. 74%): 3D BEFORE -> AFTER WIPE + 3D PROOF BILLBOARD
           ════════════════════════════════════════════════════════════════ */}
        <Sequence from={s2End} durationInFrames={Math.max(10, s3End - s2End)} name="Scene3_3DReveal">
          <SceneEnvelope3D exitFrames={8}>
            <Scene3BeforeAfterWipe
              beforeImageFile={props.beforeImageFile}
              afterImageFile={props.afterImageFile}
              beforeLabel={props.beforeLabel}
              afterLabel={props.afterLabel}
              metricTitle={props.metricTitle}
              metricValue={props.metricValue}
              metricSub={props.metricSub}
            />
          </SceneEnvelope3D>
        </Sequence>

        {/* ════════════════════════════════════════════════════════════════
            SCENE 4A (74% .. 89%): STAGGERED 3D FLOATING AI TOOL CARDS
           ════════════════════════════════════════════════════════════════ */}
        <Sequence from={s3End} durationInFrames={Math.max(10, s4CardsEnd - s3End)} name="Scene4_3DCards">
          <SceneEnvelope3D exitFrames={8}>
            <div
              style={{
                position: "absolute",
                top: 335,
                left: SAFE_9_16.horizontal,
                right: SAFE_9_16.horizontal,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 24,
              }}
            >
              <Entrance3D delay={0} risePx={26} rotateXDeg={16} preset="snappy">
                <div
                  style={{
                    background: THEME.colors.gold,
                    color: "#0A0F1C",
                    padding: "12px 32px",
                    borderRadius: 999,
                    fontFamily: THEME.fonts.display,
                    fontSize: 28,
                    fontWeight: 900,
                    letterSpacing: 0.6,
                    boxShadow: "0 12px 32px rgba(250, 204, 21, 0.35)",
                  }}
                >
                  ASOSIY AI VOSITALARI VA FAKTLAR
                </div>
              </Entrance3D>

              {props.cards.slice(0, 3).map((card, idx) => (
                <Entrance3D
                  key={idx}
                  delay={6 + idx * 6}
                  risePx={44}
                  rotateXDeg={20}
                  rotateYDeg={idx % 2 === 0 ? -8 : 8}
                  preset="bouncy"
                  style={{ width: "100%" }}
                >
                  <IdleBreathing3D floatPx={4} tiltAmp={0.9} periodFrames={42 + idx * 6}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 22,
                        background: "linear-gradient(135deg, rgba(15,23,42,0.92), rgba(22,34,58,0.88))",
                        border: `2.5px solid ${idx === 0 ? THEME.colors.primary : idx === 1 ? THEME.colors.emerald : THEME.colors.gold}`,
                        borderRadius: 28,
                        padding: "28px 34px",
                        boxShadow: "0 24px 54px rgba(0, 0, 0, 0.52)",
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 22, flex: 1 }}>
                        <div
                          style={{
                            width: 62,
                            height: 62,
                            borderRadius: "50%",
                            background: idx === 0 ? THEME.colors.primary : idx === 1 ? THEME.colors.emerald : THEME.colors.gold,
                            color: "#070B14",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            fontFamily: THEME.fonts.display,
                            fontSize: 32,
                            fontWeight: 900,
                            flexShrink: 0,
                          }}
                        >
                          {idx + 1}
                        </div>
                        <div
                          style={{
                            fontFamily: THEME.fonts.display,
                            fontSize: 33,
                            fontWeight: 800,
                            color: "#FFFFFF",
                            lineHeight: 1.2,
                          }}
                        >
                          {card.name.replace(/^[1-4][.)]\s*/, "")}
                        </div>
                      </div>
                      <div
                        style={{
                          padding: "10px 20px",
                          borderRadius: 14,
                          background: "rgba(56, 189, 248, 0.16)",
                          border: "1.5px solid rgba(56, 189, 248, 0.45)",
                          fontFamily: THEME.fonts.mono,
                          fontSize: 22,
                          fontWeight: 800,
                          color: THEME.colors.primary,
                          flexShrink: 0,
                        }}
                      >
                        {card.tokens}
                      </div>
                    </div>
                  </IdleBreathing3D>
                </Entrance3D>
              ))}
            </div>
          </SceneEnvelope3D>
        </Sequence>

        {/* ════════════════════════════════════════════════════════════════
            SCENE 4B (89% .. 100%): CENTER-STAGE 3D DO'PPI-BOT + CTA CARD
           ════════════════════════════════════════════════════════════════ */}
        <Sequence from={s4CardsEnd} durationInFrames={Math.max(10, D - s4CardsEnd)} name="Scene4_3DCTA">
          <div
            style={{
              position: "absolute",
              top: 340,
              left: SAFE_9_16.horizontal,
              right: SAFE_9_16.horizontal,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 30,
            }}
          >
            <Entrance3D delay={0} risePx={50} rotateXDeg={16} preset="bouncy">
              <IdleBreathing3D floatPx={10} tiltAmp={2.5} periodFrames={34}>
                <Img
                  src={staticFile(props.mascotWaveFile)}
                  style={{
                    width: 390,
                    height: 390,
                    objectFit: "contain",
                    filter: "drop-shadow(0 28px 44px rgba(56, 189, 248, 0.35))",
                  }}
                />
              </IdleBreathing3D>
            </Entrance3D>

            <Entrance3D delay={5} risePx={36} rotateXDeg={18} preset="snappy" style={{ width: "100%" }}>
              <div
                style={{
                  background: "linear-gradient(155deg, rgba(15,23,42,0.94), rgba(10,16,32,0.96))",
                  border: `3px solid ${THEME.colors.primary}`,
                  borderRadius: 34,
                  padding: "36px 40px",
                  textAlign: "center",
                  boxShadow: "0 28px 65px rgba(0,0,0,0.6), 0 0 40px rgba(56,189,248,0.22)",
                }}
              >
                <div
                  style={{
                    fontFamily: THEME.fonts.display,
                    fontSize: 44,
                    fontWeight: 900,
                    color: "#FFFFFF",
                  }}
                >
                  BEPUL HAVOLALAR BIO&apos;DA!
                </div>
                <div
                  style={{
                    fontFamily: THEME.fonts.body,
                    fontSize: 30,
                    fontWeight: 600,
                    color: THEME.colors.textMuted,
                    marginTop: 12,
                  }}
                >
                  Barcha AI vositalari: t.me/ainewssuz
                </div>
                <div
                  style={{
                    marginTop: 26,
                    display: "inline-block",
                    padding: "16px 46px",
                    borderRadius: 999,
                    background: `linear-gradient(90deg, ${THEME.colors.primary}, #0284C7)`,
                    color: "#FFFFFF",
                    fontFamily: THEME.fonts.display,
                    fontSize: 32,
                    fontWeight: 900,
                    boxShadow: "0 14px 34px rgba(56, 189, 248, 0.42)",
                  }}
                >
                  OBUNA BO&apos;LING • @aihabaruz
                </div>
              </div>
            </Entrance3D>
          </div>
        </Sequence>

        {/* Continuous Safe-Zone Subtitles + Progress Bar (after Cover frames) */}
        {frame >= coverHoldFrames && activeSub && (
          <OutlinedPunchSubtitle text={activeSub.text} startFrame={activeSub.startFrame} />
        )}
        {frame >= coverHoldFrames && <SafeProgressBar />}
      </FiveLayer3DStage>

      {/* FRAMES 0..3: Approved White Square Editorial Cover for Instagram Profile Grid */}
      {frame < coverHoldFrames && props.coverFile && (
        <AbsoluteFill>
          <Img
            src={staticFile(props.coverFile)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

const Scene2TerminalAndScan: React.FC<{
  actionImageFile: string;
  livePrompt: string;
  mascotPointFile: string;
}> = ({ actionImageFile, livePrompt, mascotPointFile }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const typeP = interpolate(frame, [6, Math.max(12, Math.round(durationInFrames * 0.58))], [0, 1], {
    ...CLAMP,
    easing: THEME.ease.out,
  });
  const chars = Math.max(1, Math.round(livePrompt.length * typeP));
  const typedText = livePrompt.slice(0, chars);
  const showCursor = frame % 12 < 6 && typeP < 0.99;

  const scanPct = Math.round(
    interpolate(frame, [Math.round(durationInFrames * 0.2), Math.round(durationInFrames * 0.92)], [12, 100], {
      ...CLAMP,
      easing: THEME.ease.inOut,
    })
  );
  const laserY = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 510], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 325,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 26,
      }}
    >
      {/* 3D Floating macOS AI Terminal */}
      <Entrance3D delay={0} risePx={36} rotateXDeg={20} rotateYDeg={-8} preset="snappy" style={{ width: "100%" }}>
        <IdleBreathing3D floatPx={4} tiltAmp={1.2} periodFrames={48}>
          <div
            style={{
              background: "rgba(10, 16, 32, 0.94)",
              border: `2.5px solid ${THEME.colors.primary}`,
              borderRadius: 26,
              padding: "24px 30px",
              boxShadow: "0 26px 60px rgba(0,0,0,0.62), 0 0 32px rgba(56,189,248,0.22)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
              <div style={{ display: "flex", gap: 10 }}>
                <div style={{ width: 14, height: 14, borderRadius: "50%", background: "#FF5F56" }} />
                <div style={{ width: 14, height: 14, borderRadius: "50%", background: "#FFBD2E" }} />
                <div style={{ width: 14, height: 14, borderRadius: "50%", background: "#27C93F" }} />
              </div>
              <span style={{ fontFamily: THEME.fonts.mono, fontSize: 20, color: THEME.colors.primary, fontWeight: 700 }}>
                AI STUDIO • {scanPct}%
              </span>
            </div>
            <div
              style={{
                fontFamily: THEME.fonts.mono,
                fontSize: 30,
                fontWeight: 700,
                color: "#FFFFFF",
                minHeight: 82,
                lineHeight: 1.32,
              }}
            >
              &gt; {typedText}
              {showCursor ? "▌" : ""}
            </div>
          </div>
        </IdleBreathing3D>
      </Entrance3D>

      {/* 3D Holographic AI Viewport + Laser Sweep */}
      <Entrance3D delay={6} risePx={44} rotateXDeg={14} preset="smooth">
        <div style={{ position: "relative" }}>
          <KenBurns3DCard
            src={actionImageFile}
            width={920}
            height={520}
            rotateYFrom={-5}
            rotateYTo={5}
            rotateX={4}
            borderColor="rgba(56, 189, 248, 0.72)"
            overlay={
              <>
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    right: 0,
                    top: laserY,
                    height: 6,
                    background: THEME.colors.primary,
                    boxShadow: `0 0 28px 10px ${THEME.colors.primary}`,
                  }}
                />
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    right: 0,
                    top: Math.max(0, laserY - 70),
                    height: 70,
                    background: "linear-gradient(to bottom, transparent, rgba(56,189,248,0.28))",
                  }}
                />
              </>
            }
          />
          {/* Compact 3D Do'ppi-Bot in Bottom-Left Safe Corner */}
          <IdleBreathing3D
            floatPx={7}
            tiltAmp={2}
            periodFrames={36}
            style={{ position: "absolute", left: -12, bottom: -32 }}
          >
            <Img
              src={staticFile(mascotPointFile)}
              style={{
                width: 210,
                height: 210,
                objectFit: "contain",
                filter: "drop-shadow(0 16px 24px rgba(0,0,0,0.6))",
              }}
            />
          </IdleBreathing3D>
        </div>
      </Entrance3D>
    </div>
  );
};

const Scene3BeforeAfterWipe: React.FC<{
  beforeImageFile: string;
  afterImageFile: string;
  beforeLabel: string;
  afterLabel: string;
  metricTitle: string;
  metricValue: string;
  metricSub: string;
}> = ({
  beforeImageFile,
  afterImageFile,
  beforeLabel,
  afterLabel,
  metricTitle,
  metricValue,
  metricSub,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const wipePct = interpolate(frame, [6, Math.max(16, Math.round(durationInFrames * 0.62))], [10, 96], {
    ...CLAMP,
    easing: THEME.ease.out,
  });
  const tiltY = interpolate(frame, [0, Math.max(1, durationInFrames)], [6, -5], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 325,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 28,
      }}
    >
      {/* 3D Interactive Before -> After Reveal Card */}
      <Entrance3D delay={0} risePx={40} rotateXDeg={16} preset="smooth">
        <div
          style={{
            width: 920,
            height: 560,
            borderRadius: 30,
            overflow: "hidden",
            position: "relative",
            transform: `perspective(1200px) rotateY(${tiltY.toFixed(2)}deg) rotateX(4deg)`,
            border: `3px solid ${THEME.colors.emerald}`,
            boxShadow: "0 30px 70px rgba(0,0,0,0.65), 0 0 38px rgba(16,185,129,0.28)",
          }}
        >
          {/* Base: BEFORE image */}
          <Img
            src={staticFile(beforeImageFile)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          {/* Revealed: AFTER image clipped dynamically */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              clipPath: `inset(0 ${(100 - wipePct).toFixed(2)}% 0 0)`,
            }}
          >
            <Img
              src={staticFile(afterImageFile)}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          </div>
          {/* Glowing 3D Slider Bar */}
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: `${wipePct.toFixed(2)}%`,
              width: 6,
              background: "#FFFFFF",
              boxShadow: `0 0 24px 6px ${THEME.colors.primary}`,
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 22,
              left: 22,
              background: "rgba(16, 185, 129, 0.94)",
              padding: "8px 20px",
              borderRadius: 12,
              fontFamily: THEME.fonts.mono,
              fontSize: 22,
              fontWeight: 900,
              color: "#052E16",
            }}
          >
            {afterLabel}
          </div>
          {wipePct < 78 && (
            <div
              style={{
                position: "absolute",
                top: 22,
                right: 22,
                background: "rgba(185, 28, 45, 0.9)",
                padding: "8px 20px",
                borderRadius: 12,
                fontFamily: THEME.fonts.mono,
                fontSize: 22,
                fontWeight: 900,
                color: "#FFFFFF",
              }}
            >
              {beforeLabel}
            </div>
          )}
        </div>
      </Entrance3D>

      {/* Diegetic 3D Proof Billboard */}
      <Diegetic3DBillboard
        title={metricTitle}
        value={metricValue}
        subtitle={metricSub}
        delay={12}
      />
    </div>
  );
};
