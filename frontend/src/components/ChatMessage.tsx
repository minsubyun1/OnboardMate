import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export type ChatRole = "user" | "assistant" | "error";

export function ChatMessage({
  role,
  content,
}: {
  role: ChatRole;
  content: string;
}) {
  if (role === "user") {
    return (
      <div className="flex animate-fade-in-up justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-4 py-3 text-sm text-brand-foreground shadow-sm">
          <p className="whitespace-pre-wrap">{content}</p>
        </div>
      </div>
    );
  }

  if (role === "error") {
    return (
      <div className="flex animate-fade-in-up justify-start">
        <div className="max-w-[85%] rounded-2xl rounded-bl-sm border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">
          오류: {content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex animate-fade-in-up justify-start">
      <div className="max-w-[90%] rounded-2xl rounded-bl-sm border border-border bg-surface px-5 py-4 shadow-sm">
        <div
          className="prose prose-sm max-w-none prose-headings:font-semibold
                     prose-h1:text-base prose-h2:text-[0.95rem] prose-h3:text-sm
                     prose-table:text-xs prose-th:bg-brand-muted
                     prose-strong:text-foreground prose-a:text-brand"
        >
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
        </div>
      </div>
    </div>
  );
}
