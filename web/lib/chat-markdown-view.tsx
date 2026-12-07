import { closeOpenMarks, parseChatMarkdown, type Inline } from "@/lib/chat-markdown";

export function ChatMarkdown({ text, caret = false }: { text: string; caret?: boolean }) {
  const blocks = parseChatMarkdown(caret ? closeOpenMarks(text) : text);
  if (blocks.length === 0) return null;

  return blocks.map((block, index) => {
    const last = caret && index === blocks.length - 1;
    const key = `${block.type}-${index}`;

    if (block.type === "paragraph") {
      return (
        <p key={key}>
          {block.lines.map((line, lineIndex) => (
            <span key={lineIndex}>
              {lineIndex > 0 ? <br /> : null}
              <InlineRun nodes={line} caret={last && lineIndex === block.lines.length - 1} />
            </span>
          ))}
        </p>
      );
    }

    if (block.type === "list") {
      const Tag = block.ordered ? "ol" : "ul";
      return (
        <Tag key={key} start={block.ordered && block.start !== 1 ? block.start : undefined}>
          {block.items.map((item, itemIndex) => (
            <li key={itemIndex}>
              <InlineRun nodes={item} caret={last && itemIndex === block.items.length - 1} />
            </li>
          ))}
        </Tag>
      );
    }

    if (block.type === "heading") {
      const Tag = block.level === 3 ? "h3" : "h2";
      return (
        <Tag key={key}>
          <InlineRun nodes={block.children} caret={last} />
        </Tag>
      );
    }

    if (block.type === "quote") {
      return (
        <blockquote key={key}>
          {block.lines.map((line, lineIndex) => (
            <span key={lineIndex}>
              {lineIndex > 0 ? <br /> : null}
              <InlineRun nodes={line} caret={last && lineIndex === block.lines.length - 1} />
            </span>
          ))}
        </blockquote>
      );
    }

    if (block.type === "code") {
      return (
        <pre key={key}>
          <code>
            {block.value}
            {last ? <span className="caret" aria-hidden="true" /> : null}
          </code>
        </pre>
      );
    }

    return <hr key={key} />;
  });
}

function InlineRun({ nodes, caret = false }: { nodes: Inline[]; caret?: boolean }) {
  return (
    <>
      {nodes.map((node, index) => renderInline(node, index))}
      {caret ? <span className="caret" aria-hidden="true" /> : null}
    </>
  );
}

function renderInline(node: Inline, key: number) {
  if (node.type === "text") return <span key={key}>{node.value}</span>;
  if (node.type === "strong") {
    return (
      <strong key={key}>
        <InlineRun nodes={node.children} />
      </strong>
    );
  }
  if (node.type === "em") {
    return (
      <em key={key}>
        <InlineRun nodes={node.children} />
      </em>
    );
  }
  if (node.type === "code") return <code key={key}>{node.value}</code>;

  if (node.kind === "web") {
    return (
      <a key={key} href={node.href} target="_blank" rel="noopener noreferrer">
        <InlineRun nodes={node.children} />
        <span className="sr-only"> (abre em outra aba)</span>
      </a>
    );
  }

  return (
    <a key={key} href={node.href}>
      <InlineRun nodes={node.children} />
    </a>
  );
}
