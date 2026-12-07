export type Inline =
  | { type: "text"; value: string }
  | { type: "strong"; children: Inline[] }
  | { type: "em"; children: Inline[] }
  | { type: "code"; value: string }
  | { type: "link"; href: string; kind: "web" | "mail" | "tel"; children: Inline[] };

export type Block =
  | { type: "paragraph"; lines: Inline[][] }
  | { type: "list"; ordered: boolean; start: number; items: Inline[][] }
  | { type: "heading"; level: 2 | 3; children: Inline[] }
  | { type: "quote"; lines: Inline[][] }
  | { type: "code"; value: string }
  | { type: "rule" };

type LinkKind = "web" | "mail" | "tel";

const PHONE = /^\(\d{2}\)\s*\d{4,5}-\d{4}/;
const EMAIL = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i;
const WEB_URL = /^https?:\/\/[^\s<]+/i;

export function closeOpenMarks(text: string): string {
  const marks = text.split("**").length - 1;
  return marks % 2 === 1 ? `${text}**` : text;
}

export function parseChatMarkdown(source: string): Block[] {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (line.trim() === "") {
      index += 1;
      continue;
    }

    if (/^\s*```/.test(line)) {
      const code: string[] = [];
      index += 1;
      while (index < lines.length && !/^\s*```/.test(lines[index])) {
        code.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;
      blocks.push({ type: "code", value: code.join("\n") });
      continue;
    }

    const heading = /^(#{1,3})[ \t]+(.+?)\s*#*\s*$/.exec(line);
    if (heading) {
      blocks.push({
        type: "heading",
        level: heading[1].length >= 3 ? 3 : 2,
        children: parseInline(heading[2].trim()),
      });
      index += 1;
      continue;
    }

    if (/^\s*>/.test(line)) {
      const quote: string[] = [];
      while (index < lines.length && /^\s*>/.test(lines[index])) {
        quote.push(lines[index].replace(/^\s*>\s?/, ""));
        index += 1;
      }
      blocks.push({ type: "quote", lines: quote.map((part) => parseInline(part)) });
      continue;
    }

    if (/^\s*([-*_])\1{2,}\s*$/.test(line)) {
      blocks.push({ type: "rule" });
      index += 1;
      continue;
    }

    const list = listMatch(line);
    if (list) {
      const items: string[] = [];
      const ordered = list.ordered;
      let start = list.start;
      while (index < lines.length) {
        const current = lines[index];
        if (current.trim() === "") break;
        const next = listMatch(current);
        if (next && next.ordered === ordered) {
          if (items.length === 0) start = next.start;
          items.push(next.text);
          index += 1;
          continue;
        }
        if (items.length > 0 && /^[ \t]{2,}\S/.test(current)) {
          items[items.length - 1] += ` ${current.trim()}`;
          index += 1;
          continue;
        }
        break;
      }
      blocks.push({
        type: "list",
        ordered,
        start,
        items: items.map((item) => parseInline(item)),
      });
      continue;
    }

    const paragraph: string[] = [];
    while (index < lines.length && lines[index].trim() !== "" && !startsBlock(lines[index])) {
      paragraph.push(lines[index]);
      index += 1;
    }
    blocks.push({ type: "paragraph", lines: paragraph.map((part) => parseInline(part)) });
  }

  return blocks;
}

export function parseInline(source: string, depth = 0): Inline[] {
  if (depth > 6) return [{ type: "text", value: source }];
  const nodes: Inline[] = [];
  let index = 0;
  let textStart = 0;

  const flush = (end: number) => {
    if (end > textStart) nodes.push({ type: "text", value: source.slice(textStart, end) });
  };

  while (index < source.length) {
    const found = matchInline(source.slice(index), source[index - 1] ?? "", depth);
    if (!found) {
      index += 1;
      continue;
    }
    flush(index);
    nodes.push(...found.nodes);
    index += found.length;
    textStart = index;
  }

  flush(source.length);
  return nodes;
}

function startsBlock(line: string): boolean {
  return (
    /^\s*```/.test(line) ||
    /^(#{1,3})[ \t]+\S/.test(line) ||
    /^\s*>/.test(line) ||
    /^\s*([-*_])\1{2,}\s*$/.test(line) ||
    listMatch(line) !== null
  );
}

function listMatch(line: string): { ordered: boolean; start: number; text: string } | null {
  const bullet = /^[ \t]*[-*+]\s+(.+)$/.exec(line);
  if (bullet) return { ordered: false, start: 1, text: bullet[1] };
  const numbered = /^[ \t]*(\d+)[.)]\s+(.+)$/.exec(line);
  if (numbered) return { ordered: true, start: Number(numbered[1]), text: numbered[2] };
  return null;
}

function matchInline(
  rest: string,
  previous: string,
  depth: number,
): { length: number; nodes: Inline[] } | null {
  let match = /^`([^`\n]+)`/.exec(rest);
  if (match) return { length: match[0].length, nodes: [{ type: "code", value: match[1] }] };

  match = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(rest);
  if (match) {
    const link = safeHref(match[2]);
    if (!link) return { length: match[0].length, nodes: [{ type: "text", value: match[0] }] };
    return {
      length: match[0].length,
      nodes: [{ type: "link", href: link.href, kind: link.kind, children: parseInline(match[1], depth + 1) }],
    };
  }

  match = /^\*\*([\s\S]+?)\*\*/.exec(rest);
  if (match?.[1].trim()) {
    return { length: match[0].length, nodes: [{ type: "strong", children: parseInline(match[1], depth + 1) }] };
  }

  match = /^__([\s\S]+?)__/.exec(rest);
  if (match?.[1].trim()) {
    return { length: match[0].length, nodes: [{ type: "strong", children: parseInline(match[1], depth + 1) }] };
  }

  if (rest.startsWith("*") && !rest.startsWith("**")) {
    match = /^\*(?!\s)([^*\n]+)\*(?!\*)/.exec(rest);
    if (match && !match[1].endsWith(" ")) {
      return { length: match[0].length, nodes: [{ type: "em", children: parseInline(match[1], depth + 1) }] };
    }
  }

  if (rest.startsWith("_") && !rest.startsWith("__") && !/[\w]/.test(previous)) {
    match = /^_(?!\s)([^_\n]+)_(?!\w)/.exec(rest);
    if (match && !match[1].endsWith(" ")) {
      return { length: match[0].length, nodes: [{ type: "em", children: parseInline(match[1], depth + 1) }] };
    }
  }

  match = PHONE.exec(rest);
  if (match) {
    const digits = match[0].replace(/\D/g, "");
    return {
      length: match[0].length,
      nodes: [{ type: "link", href: `tel:+55${digits}`, kind: "tel", children: [{ type: "text", value: match[0] }] }],
    };
  }

  match = EMAIL.exec(rest);
  if (match) {
    return {
      length: match[0].length,
      nodes: [
        { type: "link", href: `mailto:${match[0]}`, kind: "mail", children: [{ type: "text", value: match[0] }] },
      ],
    };
  }

  match = WEB_URL.exec(rest);
  if (match) {
    let length = match[0].length;
    while (length > "https://".length && /[.,;:!?)]$/.test(match[0][length - 1] ?? "")) length -= 1;
    const href = safeHref(match[0].slice(0, length));
    if (!href) return null;
    return {
      length,
      nodes: [{ type: "link", href: href.href, kind: "web", children: [{ type: "text", value: match[0].slice(0, length) }] }],
    };
  }

  return null;
}

function safeHref(raw: string): { href: string; kind: LinkKind } | null {
  const value = raw.trim();
  if (/^mailto:/i.test(value)) {
    const address = value.slice("mailto:".length);
    if (!EMAIL.test(address)) return null;
    return { href: `mailto:${address}`, kind: "mail" };
  }
  if (/^tel:/i.test(value)) {
    const digits = value.replace(/[^\d+]/g, "");
    if (digits.replace(/\D/g, "").length < 8) return null;
    return { href: `tel:${digits}`, kind: "tel" };
  }
  try {
    const url = new URL(value);
    if (url.protocol !== "http:" && url.protocol !== "https:") return null;
    return { href: url.href, kind: "web" };
  } catch {
    return null;
  }
}
