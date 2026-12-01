import type { NextConfig } from "next";

const repo = "jobhunter-ai-spain";
const isPages = process.env.GITHUB_PAGES === "true";

const nextConfig: NextConfig = isPages
  ? {
      output: "export",
      basePath: `/${repo}`,
      assetPrefix: `/${repo}/`,
      trailingSlash: true,
      images: { unoptimized: true },
      reactStrictMode: true,
    }
  : {
      output: "standalone",
      reactStrictMode: true,
    };

export default nextConfig;