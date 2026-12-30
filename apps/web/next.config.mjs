/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: { unoptimized: true },
  async rewrites() {
    // Dev proxy so cookies stay same-origin on http://127.0.0.1:3001
    if (process.env.NODE_ENV === "development") {
      return [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8001/api/:path*",
        },
        {
          source: "/health",
          destination: "http://127.0.0.1:8001/health",
        },
      ];
    }
    return [];
  },
};

export default nextConfig;
