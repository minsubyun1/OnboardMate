"use client";

import { useEffect, useState } from "react";

const STAGES = [
  "Document Analyst가 관련 문서를 검색하고 있어요...",
  "Policy Validator가 근거와 최신 규정을 검증하고 있어요...",
  "Onboarding Coach가 맞춤 체크리스트를 작성하고 있어요...",
];

export function LoadingBubble() {
  const [stageIndex, setStageIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setStageIndex((prev) => Math.min(prev + 1, STAGES.length - 1));
    }, 9000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex animate-fade-in-up justify-start">
      <div className="flex max-w-[85%] flex-col gap-2 rounded-2xl rounded-bl-sm border border-border bg-surface px-5 py-4 shadow-sm">
        <div className="flex items-center gap-1.5">
          <span className="dot-bounce h-2 w-2 rounded-full bg-brand [animation-delay:-0.3s]" />
          <span className="dot-bounce h-2 w-2 rounded-full bg-brand [animation-delay:-0.15s]" />
          <span className="dot-bounce h-2 w-2 rounded-full bg-brand" />
        </div>
        <p className="text-xs text-muted">{STAGES[stageIndex]}</p>
        <div className="h-1 w-40 overflow-hidden rounded-full bg-brand-muted">
          <div className="h-full w-full animate-shimmer" />
        </div>
      </div>
    </div>
  );
}
