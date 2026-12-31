import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CLAMP,
  OutlinedPunchSubtitle,
  SAFE_9_16,
  SafeProgressBar,
  SceneTopHook,
  SfxCue,
  THEME,
} from "./MotionKit3D";
import type { SubtitlePhrase } from "./AiNews3DReel";

export type FlowCinema3DReelProps = {
  durationInFrames: number;
  title: string;
  badge: string;
  ctaLine: string;
  topHook?: string;
  sceneLabels?: string[];
  accentColor?: string;
  audioFile: string;
  coverFile: string;
  clipFiles: string[];
  clipDurationFrames: number;
  clipDurations?: number[];
  subtitles: SubtitlePhrase[];
};

const FlowVideoSegment: React.FC<{
  src: string;
  isFirst: boolean;
  playbackRate?: number;
}> = ({ src, isFirst, playbackRate = 1 }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const punch = spring({
    frame,
    fps,
    config: THEME.spring.snappy,
  });
  const enterScale = isFirst
    ? interpolate(punch, [0, 1], [1.06, 1.0], CLAMP)
    : interpolate(punch, [0, 1], [1.045, 1.0], CLAMP);
  const fadeIn = isFirst
    ? 1
    : interpolate(frame, [0, 6], [0, 1], { ...CLAMP, easing: THEME.ease.out });
  const fadeOut = interpolate(
    frame,
    [Math.max(0, durationInFrames - 6), durationInFrames],
    [1, 0.88],
    { ...CLAMP, easing: THEME.ease.in }
  );

  return (
    <AbsoluteFill
      style={{
        opacity: Math.min(fadeIn, fadeOut),
        transform: `scale(${enterScale.toFixed(3)})`,
      }}
    >
      <OffthreadVideo
        src={staticFile(src)}
        muted
        playbackRate={playbackRate}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
        }}
      />
    </AbsoluteFill>
  );
};

export const FlowCinema3DReel: React.FC<FlowCinema3DReelProps> = (props) => {
  const frame = useCurrentFrame();
  const { durationInFrames: D } = useVideoConfig();

  const coverHoldFrames = 4;
  const videoSpan = Math.max(30, D - coverHoldFrames);
  const clips = (props.clipFiles || []).filter(Boolean);
  const clipCount = Math.max(1, clips.length);
  const defaultPerClip = Math.ceil(videoSpan / clipCount);
  const customDurs =
    props.clipDurations && props.clipDurations.length === clipCount
      ? props.clipDurations
      : clips.map(() => defaultPerClip);

  // Compute exact start/end frame per clip (sentence-synced!)
  const clipRanges: { start: number; dur: number; end: number }[] = [];
  let cursor = coverHoldFrames;
  for (let i = 0; i < clipCount; i++) {
    const start = cursor;
    const dur = i === clipCount - 1 ? Math.max(15, D - start) : Math.max(24, Math.round(customDurs[i]));
    clipRanges.push({ start, dur, end: Math.min(D, start + dur) });
    cursor += dur;
  }

  const accentColor = props.accentColor || THEME.colors.primary;

  const activeSub = (props.subtitles || []).find(
    (s) => frame >= s.startFrame && frame <= s.endFrame
  );

  const sceneLabels = props.sceneLabels || [];
  let activeClipIdx = 0;
  for (let i = 0; i < clipRanges.length; i++) {
    if (frame >= clipRanges[i].start) {
      activeClipIdx = i;
    }
  }
  const activeClipStart = clipRanges[activeClipIdx]?.start ?? coverHoldFrames;
  const activeClipEnd = Math.min(D - 2, (clipRanges[activeClipIdx]?.end ?? D) - 2);
  const activeClipDur = Math.max(30, activeClipEnd - activeClipStart);
  const activeSceneLabel =
    activeClipIdx === 0 && props.topHook
      ? props.topHook
      : sceneLabels[activeClipIdx] || "";

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.colors.bg, overflow: "hidden" }}>
      {/* Master Zero-Accent Uzbek Voiceover (Gemini 3.1 Flash Charon, -14 LUFS) */}
      {props.audioFile && <Audio src={staticFile(props.audioFile)} volume={1.0} />}

      {/* Crisp Cinema SFX Cues at Scene Cuts (NO looping background music) */}
      <SfxCue hitFrame={coverHoldFrames + 2} leadFrames={2} src="sfx/bass_hit.wav" volume={0.44} />
      {clipRanges.map((rng, idx) =>
        idx > 0 ? (
          <SfxCue
            key={idx}
            hitFrame={rng.start}
            leadFrames={3}
            src={idx === clipCount - 1 ? "sfx/chime.wav" : "sfx/whoosh.wav"}
            volume={0.4}
          />
        ) : null
      )}

      {/* LAYER 1 & 2: Full-Bleed Real Google Flow Veo 3.1 Animated Pixar 3D Clips */}
      {clips.map((clipSrc, idx) => {
        const rng = clipRanges[idx];
        const startF = rng.start;
        const durF =
          idx === clipCount - 1
            ? Math.max(15, D - startF)
            : Math.min(rng.dur + 4, Math.max(15, D - startF));
        const rate = Math.max(0.58, Math.min(1.0, 118 / Math.max(118, durF)));
        return (
          <Sequence key={idx} from={startF} durationInFrames={durF} name={`FlowClip_${idx + 1}`}>
            <FlowVideoSegment src={clipSrc} isFirst={idx === 0} playbackRate={rate} />
          </Sequence>
        );
      })}

      {/* LAYER 4: Clean Subtle Top & Bottom Legibility Grade (Pixar characters stay 100% vibrant!) */}
      {frame >= coverHoldFrames && (
        <AbsoluteFill
          style={{
            background:
              "linear-gradient(180deg, rgba(6,10,20,0.34) 0%, rgba(6,10,20,0.0) 20%, rgba(6,10,20,0.0) 68%, rgba(6,10,20,0.58) 100%)",
            pointerEvents: "none",
          }}
        />
      )}

      {/* LAYER 5: Subtle Film Vignette + Micro-Grain */}
      {frame >= coverHoldFrames && (
        <AbsoluteFill
          style={{
            background:
              "radial-gradient(ellipse at center, transparent 62%, rgba(3, 6, 14, 0.36) 100%)",
            pointerEvents: "none",
          }}
        />
      )}

      {/* LAYER 3: Clean Non-Intrusive Brand Watermark (No heavy boxes blocking faces!) */}
      {frame >= coverHoldFrames && (
        <div
          style={{
            position: "absolute",
            top: SAFE_9_16.top - 14,
            left: 0,
            right: 0,
            textAlign: "center",
            pointerEvents: "none",
            opacity: 0.78,
          }}
        >
          <span
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 24,
              fontWeight: 800,
              letterSpacing: 1.2,
              color: "#FFFFFF",
              textShadow: "0 2px 10px rgba(0,0,0,0.85)",
            }}
          >
            @aihabaruz
          </span>
        </div>
      )}

      {/* Clean Top Hook / Per-Scene Kinetic Callout (ilmoskop / auto.oru style — ZERO box clutter) */}
      {frame >= coverHoldFrames && activeSceneLabel && (
        <SceneTopHook
          text={activeSceneLabel}
          accentColor={accentColor}
          startFrame={activeClipStart + 2}
          endFrame={Math.min(activeClipEnd, activeClipStart + Math.max(60, activeClipDur - 8))}
          top={280}
        />
      )}

      {/* True Word-by-Word Karaoke Outlined Subtitles (freshme.uz / ilmoskop viral style!) */}
      {frame >= coverHoldFrames && activeSub && (
        <OutlinedPunchSubtitle
          text={activeSub.text}
          startFrame={activeSub.startFrame}
          endFrame={activeSub.endFrame}
          accentColor={accentColor}
          fontSize={60}
        />
      )}
      {frame >= coverHoldFrames && <SafeProgressBar />}

      {/* Frames 0..3: Pure White Square Editorial Cover for Instagram Profile Grid */}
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
