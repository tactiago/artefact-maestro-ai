import assert from "node:assert/strict";
import { closeOpenMarks, parseChatMarkdown, parseInline } from "./chat-markdown.ts";

const policy = `Com certeza! De acordo com a nossa política de **Trocas, devoluções e arrependimento**:

* **Para compras feitas pelo site (e-commerce):** Você tem até **7 dias corridos** a contar da data de recebimento.
* **Para compras feitas na loja física:** O prazo para troca é de até **7 dias**.

Escreva para sac@emporiodamusica.com.br ou ligue (67) 3341-4444.`;

const blocks = parseChatMarkdown(policy);
assert.equal(blocks.length, 3);
assert.equal(blocks[0]?.type, "paragraph");
assert.equal(blocks[1]?.type, "list");
assert.equal(blocks[2]?.type, "paragraph");

if (blocks[1]?.type === "list") {
  assert.equal(blocks[1].ordered, false);
  assert.equal(blocks[1].items.length, 2);
  assert.equal(blocks[1].items[0]?.[0]?.type, "strong");
}

if (blocks[2]?.type === "paragraph") {
  const links = blocks[2].lines.flat().filter((node) => node.type === "link");
  assert.deepEqual(
    links.map((node) => (node.type === "link" ? node.kind : "")),
    ["mail", "tel"],
  );
}

const unsafe = parseInline("[clique](javascript:alert(1))");
assert.equal(unsafe[0]?.type, "text");
assert.equal(unsafe.some((node) => node.type === "link"), false);

const code = parseInline("O SKU `VIOL-003` custa **R$ 10**");
assert.equal(code[1]?.type, "code");
if (code[1]?.type === "code") assert.equal(code[1].value, "VIOL-003");
assert.equal(code.some((node) => node.type === "strong"), true);

const hours = parseChatMarkdown(`Horários:

- **Segunda a sexta:** 9h às 19h
- **Sábado:** 9h às 14h

1. Traga a nota
2. Aguarde a conferência`);
assert.equal(hours[1]?.type, "list");
assert.equal(hours[2]?.type, "list");
if (hours[2]?.type === "list") assert.equal(hours[2].ordered, true);

assert.equal(closeOpenMarks("**Segunda"), "**Segunda**");
assert.equal(closeOpenMarks("**ok**"), "**ok**");

const priceLine = parseChatMarkdown("O violão sai por 1.899 à vista.");
assert.equal(priceLine[0]?.type, "paragraph");
assert.equal(priceLine.length, 1);

const html = parseInline("<img src=x onerror=alert(1)>");
assert.equal(html.length, 1);
assert.equal(html[0]?.type, "text");
if (html[0]?.type === "text") assert.equal(html[0].value, "<img src=x onerror=alert(1)>");

const fenced = parseChatMarkdown("```\n**não** é negrito\n```");
assert.equal(fenced[0]?.type, "code");
if (fenced[0]?.type === "code") assert.equal(fenced[0].value, "**não** é negrito");

const web = parseInline("Veja https://emporio.example/loja.");
assert.equal(web[1]?.type, "link");
if (web[1]?.type === "link") assert.equal(web[1].href, "https://emporio.example/loja");
assert.equal(web[2]?.type, "text");
if (web[2]?.type === "text") assert.equal(web[2].value, ".");

console.log("chat markdown ok");
