import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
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
  presenterLoops?: string[];
  presenterSyncedFile?: string;
};

const TOP_ZONE_HEIGHT = 1248; // Exact 65% of 1920px height
const BOTTOM_ZONE_HEIGHT = 1920 - TOP_ZONE_HEIGHT; // Exact 35% = 672px
const DEFAULT_PRESENTER_LOOPS = [
  "presenter/loop_1.mp4",
  "presenter/loop_2.mp4",
  "presenter/loop_3.mp4",
];

/**
 * Bottom 35% Branded Tech-Studio Presenter Panel (1080x672).
 * Uses 16:9 Google Flow animated loops anchored at full width (1080x608, 0% horizontal crop so
 * "@aihabaruz" neon logo, dual monitors, boom mic, laptop, and presenter stay 100% uncut!)
 * with a seamless dark walnut studio desk extension over the bottom 64px Instagram nav margin.
 */
const PresenterStudioClip: React.FC<{
  src: string;
  segmentFrames: number;
  isFullSynced?: boolean;
}> = ({ src, segmentFrames, isFullSynced = false }) => {
  const frame = useCurrentFrame();
  const fadeIn = isFullSynced
    ? 1
    : interpolate(frame, [0, 5], [0.82, 1], {
        ...CLAMP,
        easing: THEME.ease.out,
      });
  // Full audio-synced presenter plays 1:1 at playbackRate=1.0 with zero drift!
  const naturalFrames = 116;
  const shouldLoop = !isFullSynced && segmentFrames > 148;
  const rate = isFullSynced
    ? 1.0
    : shouldLoop
    ? 1.0
    : Math.max(0.78, Math.min(1.0, naturalFrames / Math.max(naturalFrames, segmentFrames)));

  const videoEl = (
    <OffthreadVideo
      src={staticFile(src)}
      muted
      playbackRate={rate}
      style={{
        width: 1080,
        height: 608,
        objectFit: "cover",
        objectPosition: "50% 50%",
        display: "block",
      }}
    />
  );

  return (
    <AbsoluteFill style={{ opacity: fadeIn, backgroundColor: "#16110E" }}>
      {/* Exact 16:9 full-width studio clip (0% horizontal crop — keeps @aihabaruz logo & desk intact) */}
      <div style={{ position: "absolute", top: 0, left: 0, width: 1080, height: 608, overflow: "hidden" }}>
        {shouldLoop ? <Loop durationInFrames={naturalFrames}>{videoEl}</Loop> : videoEl}
      </div>

      {/* Seamless dark walnut desk continuation for the bottom 64px (y=1856..1920, behind IG nav bar) */}
      <div
        style={{
          position: "absolute",
          top: 598,
          left: 0,
          right: 0,
          bottom: 0,
          background:
            "linear-gradient(180deg, rgba(42,31,24,0.92) 0%, rgba(20,15,13,0.98) 42%, #0A0D14 100%)",
        }}
      />

      {/* Subtle top shadow under the 65/35 split seam for crisp depth separation */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 36,
          background: "linear-gradient(180deg, rgba(5,8,16,0.55) 0%, transparent 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

export const AiNews3DReel: React.FC<AiNews3DReelProps> = (props) => {
  const frame = useCurrentFrame();
  const { durationInFrames: D } = useVideoConfig();

  // Frame 0..3: White Square Editorial Cover for Instagram thumbnailOffset=0
  const coverHoldFrames = 4;
  const s1Start = coverHoldFrames;
  const s1End = Math.round(D * 0.23);
  const s2End = Math.round(D * 0.49);
  const s3End = Math.round(D * 0.74);
  const s4CardsEnd = Math.round(D * 0.89);

  const loops =
    props.presenterLoops && props.presenterLoops.length >= 3
      ? props.presenterLoops
      : DEFAULT_PRESENTER_LOOPS;
  const loopExplain = loops[0];
  const loopPointUp = loops[1];
  const loopClosing = loops[2];

  const activeSub = props.subtitles.find(
    (s) => frame >= s.startFrame && frame <= s.endFrame
  );

  const progressPct = interpolate(frame, [coverHoldFrames, Math.max(coverHoldFrames + 1, D)], [0, 100], {
    ...CLAMP,
    easing: THEME.ease.out,
  });

  const hookWords = props.title.split(/\s+/).filter(Boolean).slice(0, 8);

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.colors.bg, overflow: "hidden" }}>
      {/* Master Zero-Accent Uzbek Voiceover (Gemini 3.1 Flash Charon, -14 LUFS, NO looping music!) */}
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

      {/* ═══════════════════════════════════════════════════════════════════════════
          TOP 65% ZONE (1080 x 1248): 5-Layer Dynamic 3D Motion Graphics & AI Demos
         ═══════════════════════════════════════════════════════════════════════════ */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: 1080,
          height: TOP_ZONE_HEIGHT,
          overflow: "hidden",
        }}
      >
        <FiveLayer3DStage>
          {/* Compact Top 9:16 Safe-Zone Brand & Topic Pills */}
          {frame >= coverHoldFrames && (
            <>
              <Entrance3D delay={coverHoldFrames + 1} risePx={14} rotateXDeg={0} preset="snappy">
                <div
                  style={{
                    position: "absolute",
                    top: 198,
                    left: SAFE_9_16.horizontal,
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    background: "rgba(15, 23, 42, 0.85)",
                    border: "1.5px solid rgba(255,255,255,0.22)",
                    padding: "8px 22px",
                    borderRadius: 999,
                  }}
                >
                  <div
                    style={{
                      width: 11,
                      height: 11,
                      borderRadius: "50%",
                      backgroundColor: THEME.colors.primary,
                      boxShadow: `0 0 12px ${THEME.colors.primary}`,
                    }}
                  />
                  <span
                    style={{
                      fontFamily: THEME.fonts.display,
                      fontSize: 23,
                      fontWeight: 800,
                      color: THEME.colors.text,
                    }}
                  >
                    @aihabaruz
                  </span>
                </div>
              </Entrance3D>

              <Entrance3D delay={coverHoldFrames + 5} risePx={14} rotateXDeg={0} preset="snappy">
                <div
                  style={{
                    position: "absolute",
                    top: 198,
                    right: SAFE_9_16.horizontal,
                    background: "rgba(15, 23, 42, 0.85)",
                    border: `1.5px solid ${THEME.colors.primary}`,
                    padding: "8px 20px",
                    borderRadius: 999,
                    fontFamily: THEME.fonts.mono,
                    fontSize: 19,
                    fontWeight: 800,
                    color: THEME.colors.primary,
                  }}
                >
                  {props.badge}
                </div>
              </Entrance3D>
            </>
          )}

          {/* ── SCENE 1 (0..23%): 3D SPLIT BEFORE/AFTER HOOK + KINETIC TITLE ── */}
          <Sequence from={s1Start} durationInFrames={Math.max(10, s1End - s1Start)} name="Scene1_3DHook">
            <SceneEnvelope3D exitFrames={8}>
              <div
                style={{
                  position: "absolute",
                  top: 268,
                  left: 0,
                  right: 0,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 22,
                }}
              >
                <Entrance3D delay={2} risePx={36} rotateXDeg={16} preset="bouncy">
                  <div style={{ display: "flex", gap: 22, alignItems: "center" }}>
                    <div style={{ position: "relative" }}>
                      <KenBurns3DCard
                        src={props.beforeImageFile}
                        width={444}
                        height={525}
                        rotateYFrom={9}
                        rotateYTo={4}
                        rotateX={4}
                        borderColor="rgba(239, 68, 68, 0.78)"
                      />
                      <div
                        style={{
                          position: "absolute",
                          top: 18,
                          left: 18,
                          background: "rgba(185, 28, 45, 0.94)",
                          padding: "7px 16px",
                          borderRadius: 12,
                          fontFamily: THEME.fonts.mono,
                          fontSize: 20,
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
                        width={444}
                        height={525}
                        rotateYFrom={-9}
                        rotateYTo={-4}
                        rotateX={4}
                        borderColor="rgba(16, 185, 129, 0.85)"
                      />
                      <div
                        style={{
                          position: "absolute",
                          top: 18,
                          right: 18,
                          background: "rgba(16, 185, 129, 0.94)",
                          padding: "7px 16px",
                          borderRadius: 12,
                          fontFamily: THEME.fonts.mono,
                          fontSize: 20,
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
                    maxWidth: 916,
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "center",
                    columnGap: 14,
                    rowGap: 6,
                    padding: "18px 28px",
                    borderRadius: 26,
                    background: "rgba(10, 16, 30, 0.86)",
                    border: "2px solid rgba(56, 189, 248, 0.45)",
                    boxShadow: "0 20px 44px rgba(0,0,0,0.55)",
                  }}
                >
                  {hookWords.map((w, idx) => (
                    <Entrance3D
                      key={idx}
                      delay={4 + idx * 2}
                      risePx={18}
                      rotateXDeg={18}
                      preset="snappy"
                    >
                      <span
                        style={{
                          fontFamily: THEME.fonts.display,
                          fontSize: 44,
                          fontWeight: 900,
                          color: idx >= hookWords.length - 2 ? THEME.colors.gold : "#FFFFFF",
                          lineHeight: 1.14,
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

          {/* ── SCENE 2 (23..49%): 3D LIVE PROMPT TERMINAL + HOLOGRAM SCANNER ── */}
          <Sequence from={s1End} durationInFrames={Math.max(10, s2End - s1End)} name="Scene2_3DTerminal">
            <SceneEnvelope3D exitFrames={8}>
              <Scene2TerminalAndScan
                actionImageFile={props.actionImageFile}
                livePrompt={props.livePrompt}
              />
            </SceneEnvelope3D>
          </Sequence>

          {/* ── SCENE 3 (49..74%): 3D BEFORE -> AFTER WIPE + 3D PROOF BILLBOARD ── */}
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

          {/* ── SCENE 4A (74..89%): STAGGERED 3D FLOATING AI TOOL CARDS ── */}
          <Sequence from={s3End} durationInFrames={Math.max(10, s4CardsEnd - s3End)} name="Scene4_3DCards">
            <SceneEnvelope3D exitFrames={8}>
              <div
                style={{
                  position: "absolute",
                  top: 315,
                  left: SAFE_9_16.horizontal,
                  right: SAFE_9_16.horizontal,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 26,
                }}
              >
                <Entrance3D delay={0} risePx={22} rotateXDeg={16} preset="snappy">
                  <div
                    style={{
                      background: THEME.colors.gold,
                      color: "#0A0F1C",
                      padding: "12px 32px",
                      borderRadius: 999,
                      fontFamily: THEME.fonts.display,
                      fontSize: 27,
                      fontWeight: 900,
                      letterSpacing: 0.6,
                      boxShadow: "0 12px 28px rgba(250, 204, 21, 0.35)",
                    }}
                  >
                    ASOSIY AI VOSITALARI VA FAKTLAR
                  </div>
                </Entrance3D>

                {props.cards.slice(0, 3).map((card, idx) => (
                  <Entrance3D
                    key={idx}
                    delay={5 + idx * 5}
                    risePx={36}
                    rotateXDeg={18}
                    rotateYDeg={idx % 2 === 0 ? -7 : 7}
                    preset="bouncy"
                    style={{ width: "100%" }}
                  >
                    <IdleBreathing3D floatPx={3.5} tiltAmp={0.8} periodFrames={42 + idx * 6}>
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 20,
                          background: "linear-gradient(135deg, rgba(15,23,42,0.92), rgba(22,34,58,0.88))",
                          border: `2.5px solid ${idx === 0 ? THEME.colors.primary : idx === 1 ? THEME.colors.emerald : THEME.colors.gold}`,
                          borderRadius: 26,
                          padding: "30px 34px",
                          boxShadow: "0 20px 46px rgba(0, 0, 0, 0.52)",
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: 20, flex: 1 }}>
                          <div
                            style={{
                              width: 60,
                              height: 60,
                              borderRadius: "50%",
                              background: idx === 0 ? THEME.colors.primary : idx === 1 ? THEME.colors.emerald : THEME.colors.gold,
                              color: "#070B14",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "center",
                              fontFamily: THEME.fonts.display,
                              fontSize: 30,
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
                            padding: "10px 18px",
                            borderRadius: 14,
                            background: "rgba(56, 189, 248, 0.16)",
                            border: "1.5px solid rgba(56, 189, 248, 0.45)",
                            fontFamily: THEME.fonts.mono,
                            fontSize: 21,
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

          {/* ── SCENE 4B (89..100%): CLEAN BRANDED CTA CARD ABOVE PRESENTING HOST ── */}
          <Sequence from={s4CardsEnd} durationInFrames={Math.max(10, D - s4CardsEnd)} name="Scene4_3DCTA">
            <div
              style={{
                position: "absolute",
                top: 410,
                left: SAFE_9_16.horizontal,
                right: SAFE_9_16.horizontal,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
              }}
            >
              <Entrance3D delay={2} risePx={34} rotateXDeg={16} preset="bouncy" style={{ width: "100%" }}>
                <IdleBreathing3D floatPx={5} tiltAmp={1.2} periodFrames={38}>
                  <div
                    style={{
                      background: "linear-gradient(155deg, rgba(15,23,42,0.95), rgba(10,16,32,0.97))",
                      border: `3px solid ${THEME.colors.primary}`,
                      borderRadius: 36,
                      padding: "62px 44px",
                      textAlign: "center",
                      boxShadow: "0 28px 65px rgba(0,0,0,0.6), 0 0 48px rgba(56,189,248,0.3)",
                    }}
                  >
                    <div
                      style={{
                        fontFamily: THEME.fonts.mono,
                        fontSize: 24,
                        fontWeight: 800,
                        letterSpacing: 3.2,
                        color: THEME.colors.gold,
                        marginBottom: 18,
                      }}
                    >
                      @AIHABARUZ STUDIO
                    </div>
                    <div
                      style={{
                        fontFamily: THEME.fonts.display,
                        fontSize: 54,
                        fontWeight: 900,
                        color: "#FFFFFF",
                        lineHeight: 1.12,
                      }}
                    >
                      BEPUL HAVOLALAR BIO&apos;DA!
                    </div>
                    <div
                      style={{
                        fontFamily: THEME.fonts.body,
                        fontSize: 33,
                        fontWeight: 600,
                        color: THEME.colors.textMuted,
                        marginTop: 18,
                      }}
                    >
                      Barcha AI vositalari: t.me/ainewssuz
                    </div>
                    <div
                      style={{
                        marginTop: 38,
                        display: "inline-block",
                        padding: "20px 54px",
                        borderRadius: 999,
                        background: `linear-gradient(90deg, ${THEME.colors.primary}, #0284C7)`,
                        color: "#FFFFFF",
                        fontFamily: THEME.fonts.display,
                        fontSize: 34,
                        fontWeight: 900,
                        boxShadow: "0 16px 38px rgba(56, 189, 248, 0.48)",
                      }}
                    >
                      OBUNA BO&apos;LING • @aihabaruz
                    </div>
                  </div>
                </IdleBreathing3D>
              </Entrance3D>
            </div>
          </Sequence>
        </FiveLayer3DStage>
      </div>

      {/* ═══════════════════════════════════════════════════════════════════════════
          BOTTOM 35% ZONE (1080 x 672): Branded 3D Uzbek Tech Presenter in Studio
          When presenterSyncedFile is provided, starts at frame 0 (exact 0.0ms sync with master Audio!).
         ═══════════════════════════════════════════════════════════════════════════ */}
      {props.presenterSyncedFile ? (
        <div
          style={{
            position: "absolute",
            top: TOP_ZONE_HEIGHT,
            left: 0,
            width: 1080,
            height: BOTTOM_ZONE_HEIGHT,
            overflow: "hidden",
            backgroundColor: "#140F0D",
          }}
        >
          <PresenterStudioClip
            src={props.presenterSyncedFile}
            segmentFrames={D}
            isFullSynced={true}
          />
        </div>
      ) : (
        frame >= coverHoldFrames && (
          <div
            style={{
              position: "absolute",
              top: TOP_ZONE_HEIGHT,
              left: 0,
              width: 1080,
              height: BOTTOM_ZONE_HEIGHT,
              overflow: "hidden",
              backgroundColor: "#140F0D",
            }}
          >
            <Sequence from={s1Start} durationInFrames={Math.max(10, s1End - s1Start)} name="Host_Scene1_Explain">
              <PresenterStudioClip src={loopExplain} segmentFrames={Math.max(10, s1End - s1Start)} />
            </Sequence>
            <Sequence from={s1End} durationInFrames={Math.max(10, s2End - s1End)} name="Host_Scene2_Explain">
              <PresenterStudioClip src={loopExplain} segmentFrames={Math.max(10, s2End - s1End)} />
            </Sequence>
            <Sequence from={s2End} durationInFrames={Math.max(10, s3End - s2End)} name="Host_Scene3_PointUp">
              <PresenterStudioClip src={loopPointUp} segmentFrames={Math.max(10, s3End - s2End)} />
            </Sequence>
            <Sequence from={s3End} durationInFrames={Math.max(10, s4CardsEnd - s3End)} name="Host_Scene4_Explain">
              <PresenterStudioClip src={loopExplain} segmentFrames={Math.max(10, s4CardsEnd - s3End)} />
            </Sequence>
            <Sequence from={s4CardsEnd} durationInFrames={Math.max(10, D - s4CardsEnd)} name="Host_Scene5_Closing">
              <PresenterStudioClip src={loopClosing} segmentFrames={Math.max(10, D - s4CardsEnd)} />
            </Sequence>
          </div>
        )
      )}

      {/* ═══════════════════════════════════════════════════════════════════════════
          SEAM LINE & LIVE PROGRESS BAR (y = 1246, separating 65% Video / 35% Host)
         ═══════════════════════════════════════════════════════════════════════════ */}
      {frame >= coverHoldFrames && (
        <div
          style={{
            position: "absolute",
            top: TOP_ZONE_HEIGHT - 2,
            left: 0,
            width: 1080,
            height: 5,
            backgroundColor: "rgba(255, 255, 255, 0.18)",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              width: `${progressPct.toFixed(2)}%`,
              height: "100%",
              background: `linear-gradient(90deg, ${THEME.colors.primary}, ${THEME.colors.gold})`,
              boxShadow: `0 0 18px ${THEME.colors.primary}`,
            }}
          />
        </div>
      )}

      {/* Word-by-Word Karaoke Subtitles anchored cleanly right above the 65%/35% split seam */}
      {frame >= coverHoldFrames && activeSub && (
        <OutlinedPunchSubtitle
          text={activeSub.text}
          startFrame={activeSub.startFrame}
          endFrame={activeSub.endFrame}
          accentColor={THEME.colors.primary}
          fontSize={54}
          bottom={BOTTOM_ZONE_HEIGHT + 22}
        />
      )}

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
}> = ({ actionImageFile, livePrompt }) => {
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
  const laserY = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 520], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 268,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 20,
      }}
    >
      {/* 3D Floating macOS AI Terminal */}
      <Entrance3D delay={0} risePx={30} rotateXDeg={18} rotateYDeg={-7} preset="snappy" style={{ width: "100%" }}>
        <IdleBreathing3D floatPx={3.5} tiltAmp={1.0} periodFrames={48}>
          <div
            style={{
              background: "rgba(10, 16, 32, 0.94)",
              border: `2.5px solid ${THEME.colors.primary}`,
              borderRadius: 24,
              padding: "20px 28px",
              boxShadow: "0 22px 52px rgba(0,0,0,0.62), 0 0 28px rgba(56,189,248,0.22)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
              <div style={{ display: "flex", gap: 10 }}>
                <div style={{ width: 13, height: 13, borderRadius: "50%", background: "#FF5F56" }} />
                <div style={{ width: 13, height: 13, borderRadius: "50%", background: "#FFBD2E" }} />
                <div style={{ width: 13, height: 13, borderRadius: "50%", background: "#27C93F" }} />
              </div>
              <span style={{ fontFamily: THEME.fonts.mono, fontSize: 19, color: THEME.colors.primary, fontWeight: 700 }}>
                AI STUDIO • {scanPct}%
              </span>
            </div>
            <div
              style={{
                fontFamily: THEME.fonts.mono,
                fontSize: 28,
                fontWeight: 700,
                color: "#FFFFFF",
                minHeight: 72,
                lineHeight: 1.28,
              }}
            >
              &gt; {typedText}
              {showCursor ? "▌" : ""}
            </div>
          </div>
        </IdleBreathing3D>
      </Entrance3D>

      {/* 3D Holographic AI Viewport + Laser Sweep */}
      <Entrance3D delay={5} risePx={36} rotateXDeg={14} preset="smooth">
        <KenBurns3DCard
          src={actionImageFile}
          width={924}
          height={530}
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
                  top: Math.max(0, laserY - 65),
                  height: 65,
                  background: "linear-gradient(to bottom, transparent, rgba(56,189,248,0.28))",
                }}
              />
            </>
          }
        />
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
  const tiltY = interpolate(frame, [0, Math.max(1, durationInFrames)], [5, -5], {
    ...CLAMP,
    easing: THEME.ease.inOut,
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 268,
        left: SAFE_9_16.horizontal,
        right: SAFE_9_16.horizontal,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 20,
      }}
    >
      {/* 3D Interactive Before -> After Reveal Card */}
      <Entrance3D delay={0} risePx={32} rotateXDeg={15} preset="smooth">
        <div
          style={{
            width: 924,
            height: 515,
            borderRadius: 28,
            overflow: "hidden",
            position: "relative",
            transform: `perspective(1200px) rotateY(${tiltY.toFixed(2)}deg) rotateX(4deg)`,
            border: `3px solid ${THEME.colors.emerald}`,
            boxShadow: "0 26px 60px rgba(0,0,0,0.65), 0 0 34px rgba(16,185,129,0.28)",
          }}
        >
          <Img
            src={staticFile(beforeImageFile)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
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
              top: 18,
              left: 18,
              background: "rgba(16, 185, 129, 0.94)",
              padding: "7px 18px",
              borderRadius: 12,
              fontFamily: THEME.fonts.mono,
              fontSize: 20,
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
                top: 18,
                right: 18,
                background: "rgba(185, 28, 45, 0.9)",
                padding: "7px 18px",
                borderRadius: 12,
                fontFamily: THEME.fonts.mono,
                fontSize: 20,
                fontWeight: 900,
                color: "#FFFFFF",
              }}
            >
              {beforeLabel}
            </div>
          )}
        </div>
      </Entrance3D>

      {/* Compact Diegetic 3D Proof Billboard (sits cleanly above seam karaoke subtitles) */}
      <div style={{ transform: "scale(0.88)", transformOrigin: "top center" }}>
        <Diegetic3DBillboard
          title={metricTitle}
          value={metricValue}
          subtitle={metricSub}
          delay={10}
        />
      </div>
    </div>
  );
};
