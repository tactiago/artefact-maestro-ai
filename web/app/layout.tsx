import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Empório da Música — Atendimento",
  description: "Assistente virtual da loja de instrumentos em Campo Grande/MS",
};

export const viewport: Viewport = {
  themeColor: "#0f0f12",
  colorScheme: "dark",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <a className="skip-link" href="#composer">
          Ir para a mensagem
        </a>
        {children}
      </body>
    </html>
  );
}
