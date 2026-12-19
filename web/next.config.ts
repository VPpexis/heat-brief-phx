import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // Fully static export: `next build` writes the deployable site to web/out.
  output: 'export',
  // Emit /brief/index.html (and /index.html) so any static host resolves cleanly.
  trailingSlash: true,
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
