import ReactMarkdown from "react-markdown";
import { CodeBlock } from "./CodeBlock";

interface MessageContentProps {
  content: string;
}

export function MessageContent({ content }: MessageContentProps) {
  return (
    <div className="space-y-2.5 text-[13.5px] leading-6 text-[#e6edf3]">
      <ReactMarkdown
        components={{
          code({ className, children }) {
            const match = /language-(\w+)/.exec(className || "");
            const rawCode = String(children).replace(/\n$/, "");
            const isBlock = Boolean(match) || rawCode.includes("\n");

            if (isBlock) {
              return <CodeBlock code={rawCode} language={match?.[1]} />;
            }

            return (
              <code className="rounded-md border border-white/[0.08] bg-white/[0.06] px-1.5 py-0.5 font-mono text-[12px] text-[#79c0ff]">
                {children}
              </code>
            );
          },
          pre({ children }) {
            return <>{children}</>;
          },
          p({ children }) {
            return <p className="leading-6 text-[#dce3ea]">{children}</p>;
          },
          ul({ children }) {
            return <ul className="list-disc space-y-1.5 pl-5 text-[#dce3ea]">{children}</ul>;
          },
          ol({ children }) {
            return <ol className="list-decimal space-y-1.5 pl-5 text-[#dce3ea]">{children}</ol>;
          },
          h1({ children }) {
            return <h1 className="pt-1 text-base font-semibold text-white">{children}</h1>;
          },
          h2({ children }) {
            return <h2 className="pt-1 text-sm font-semibold text-white">{children}</h2>;
          },
          h3({ children }) {
            return <h3 className="pt-0.5 text-[13.5px] font-semibold text-white">{children}</h3>;
          },
          strong({ children }) {
            return <strong className="font-semibold text-white">{children}</strong>;
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
