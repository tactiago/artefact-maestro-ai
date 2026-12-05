import type { NextConfig } from "next";
import path from "node:path";

const nextConfig: NextConfig = {
  output: "standalone",
  experimental: {
    serverActions: {
      bodySizeLimit: "1mb",
    },
  },
  // Monorepo: repo root holds Python agent + data/
  outputFileTracingRoot: path.join(__dirname, ".."),
};

export default nextConfig;