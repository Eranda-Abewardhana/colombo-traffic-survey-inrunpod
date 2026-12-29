/** @type {import('next').NextConfig} */
const internalBackend = process.env.INTERNAL_BACKEND_URL || "http://127.0.0.1:8000";

const nextConfig = {
  reactStrictMode: true,
  images: {
    unoptimized: true,
  },
  async rewrites() {
    return [
      {
        source: "/backend-proxy/:path*",
        destination: `${internalBackend}/:path*`,
      },
    ];
  },
};

export default nextConfig;
