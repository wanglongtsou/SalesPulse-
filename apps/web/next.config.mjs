/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: { unoptimized: true },
  async rewrites() {
    // Proxy /api/* to the FastAPI backend so signed HttpOnly session cookies stay first-party
    const backendUrl =
      process.env.BACKEND_API_URL ||
      (process.env.NODE_ENV === "development"
        ? "http://127.0.0.1:8001"
        : "https://salespulse-api-259f.onrender.com");
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${backendUrl}/health`,
      },
    ];
  },
};

export default nextConfig;
