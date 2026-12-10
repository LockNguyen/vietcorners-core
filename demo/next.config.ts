import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The core ships TypeScript source, so Next must compile it.
  transpilePackages: ["@vietcorners/core"],
  // The core is symlinked from the parent folder, outside demo/: Turbopack must be allowed to read there.
  turbopack: { root: path.join(import.meta.dirname, "..") },
};

export default nextConfig;
