import React from "react";
import { Composition } from "remotion";
import { AiNews3DReel, AiNews3DReelProps } from "./AiNews3DReel";
import { FlowCinema3DReel, FlowCinema3DReelProps } from "./FlowCinema3DReel";

const defaultProps: AiNews3DReelProps = {
  durationInFrames: 600,
  title: "Uch soatlik taqdimotni 15 soniyada yasovchi bepul AI",
  badge: "AI 3D STUDIO",
  category: "#BEPUL_AI",
  beforeLabel: "OLDIN: 3 SOAT",
  afterLabel: "AI: 15 SONIYA",
  livePrompt: "Talabalar uchun zamonaviy AI taqdimot yarat...",
  metricTitle: "VAQT TEJALISHI",
  metricValue: "12X TEZ",
  metricSub: "3 soat o'rniga atigi 15 soniya",
  cards: [
    { name: "1. Gamma — Taqdimot 15 soniyada", tokens: "100% Bepul", score: 97 },
    { name: "2. NotebookLM — Darslikdan podkast", tokens: "Google AI", score: 96 },
    { name: "3. Perplexity — Aniq manbali javob", tokens: "Tezkor", score: 95 },
  ],
  subtitles: [
    { startFrame: 5, endFrame: 60, text: "UCH SOATLIK TAQDIMOTNI" },
    { startFrame: 61, endFrame: 120, text: "GAMMA 15 SONIYADA YASAYDI" },
  ],
  audioFile: "",
  coverFile: "",
  beforeImageFile: "",
  actionImageFile: "",
  afterImageFile: "",
  mascotPointFile: "",
  mascotWaveFile: "",
};

const defaultFlowProps: FlowCinema3DReelProps = {
  durationInFrames: 480,
  title: "2030-yilda uyimizdagi AI robotlar nimalar qiladi?",
  badge: "AI ROBOTLAR",
  ctaLine: "OBUNA BO'LING • @aihabaruz",
  audioFile: "",
  coverFile: "",
  clipFiles: [],
  clipDurationFrames: 120,
  subtitles: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="AiNews3DReel"
        component={AiNews3DReel}
        durationInFrames={600}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
        calculateMetadata={({ props }) => {
          const raw = Number((props as AiNews3DReelProps).durationInFrames || 600);
          const dur = Math.max(150, Math.min(2400, Math.round(raw)));
          return { durationInFrames: dur, fps: 30, width: 1080, height: 1920 };
        }}
      />
      <Composition
        id="FlowCinema3DReel"
        component={FlowCinema3DReel}
        durationInFrames={480}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultFlowProps}
        calculateMetadata={({ props }) => {
          const raw = Number((props as FlowCinema3DReelProps).durationInFrames || 480);
          const dur = Math.max(120, Math.min(1800, Math.round(raw)));
          return { durationInFrames: dur, fps: 30, width: 1080, height: 1920 };
        }}
      />
    </>
  );
};
