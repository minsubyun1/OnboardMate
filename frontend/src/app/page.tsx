"use client";

import { useEffect, useRef, useState } from "react";

import { ChatMessage, type ChatRole } from "@/components/ChatMessage";
import { LoadingBubble } from "@/components/LoadingBubble";
import { ProfileBar, type EmployeeProfile } from "@/components/ProfileBar";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

type Message = {
  id: string;
  role: ChatRole;
  content: string;
};

const INITIAL_QUESTION =
  "개발직 신입인데 첫 출근 날 노트북은 어디서 받고, 보안교육은 언제까지 해야 하나요? 복지포인트는 바로 사용할 수 있고 금액은 얼마인가요?";

export default function Home() {
  const [profile, setProfile] = useState<EmployeeProfile>({
    name: "김신입",
    department: "플랫폼개발팀",
    employment_type: "정규직",
    work_location: "판교",
    join_date: "2026-08-03",
  });
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState(INITIAL_QUESTION);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || loading) return;

    setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", content: q }]);
    setQuestion("");
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/api/onboard`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ employee_profile: profile, question: q }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? `요청 실패 (${res.status})`);
      }

      const data = await res.json();
      setMessages((prev) => [
        ...prev,
        { id: crypto.randomUUID(), role: "assistant", content: data.result as string },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "error",
          content:
            err instanceof Error ? err.message : "알 수 없는 오류가 발생했습니다.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <div className="h-1.5 w-full bg-gradient-to-r from-brand-dark via-brand to-brand-dark" />

      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 px-4 py-6 sm:px-6">
        <header className="flex items-center gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/sk-logo.svg"
            alt="SK"
            className="h-11 w-11 shrink-0 object-contain"
          />
          <div>
            <h1 className="text-xl font-semibold tracking-tight">OnboardMate</h1>
            <p className="text-xs text-muted">
              신입사원 맞춤형 온보딩 코파일럿 · 3개 HR 전문 에이전트가 문서를 근거로 답변합니다
            </p>
          </div>
        </header>

        <ProfileBar profile={profile} onChange={setProfile} />

        <div className="flex flex-1 flex-col gap-4 overflow-y-auto rounded-xl border border-border bg-surface/40 p-4">
          {messages.length === 0 && !loading && (
            <div className="flex flex-1 flex-col items-center justify-center gap-2 py-16 text-center text-muted">
              <span className="text-2xl">👋</span>
              <p className="text-sm">
                사원 정보를 확인하고, 궁금한 점을 아래에 물어보세요.
              </p>
            </div>
          )}

          {messages.map((m) => (
            <ChatMessage key={m.id} role={m.role} content={m.content} />
          ))}

          {loading && <LoadingBubble />}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-2 rounded-xl border border-border bg-surface p-2 shadow-sm transition-shadow focus-within:shadow-md focus-within:ring-1 focus-within:ring-brand"
        >
          <textarea
            className="max-h-40 min-h-[2.75rem] flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-muted"
            placeholder="궁금한 점을 입력하세요..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e);
              }
            }}
            required
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="shrink-0 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-brand-foreground transition-all hover:opacity-90 active:scale-95 disabled:opacity-40 disabled:active:scale-100"
          >
            {loading ? "실행 중..." : "전송"}
          </button>
        </form>
      </div>
    </div>
  );
}
