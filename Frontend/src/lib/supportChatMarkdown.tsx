import type { ReactNode } from "react";

export function renderInlineMarkdown(segment: string): ReactNode[] {
  const out: ReactNode[] = [];
  const parts = segment.split(/(\*\*[^*]+\*\*)/g);
  parts.forEach((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) {
      out.push(<strong key={i}>{p.slice(2, -2)}</strong>);
    } else if (p) {
      out.push(<span key={i}>{p}</span>);
    }
  });
  return out;
}

export function renderAssistantMarkdown(text: string): ReactNode {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let buf: string[] = [];
  let key = 0;

  const flush = () => {
    if (!buf.length) return;
    const joined = buf.join("\n").trimEnd();
    buf = [];
    if (!joined) return;
    blocks.push(
      <p key={`p-${key++}`} className="support-chat-prose">
        {renderInlineMarkdown(joined)}
      </p>
    );
  };

  for (const line of lines) {
    if (line.startsWith("### ")) {
      flush();
      blocks.push(
        <h4 key={`h-${key++}`} className="support-chat-subheading">
          {line.replace(/^###\s+/, "")}
        </h4>
      );
      continue;
    }
    if (line.trim() === "") {
      flush();
      continue;
    }
    buf.push(line);
  }
  flush();
  return <>{blocks}</>;
}
