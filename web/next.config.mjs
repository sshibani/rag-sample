/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone', // Enable standalone output for Docker deployment
  experimental: {
    serverActions: false,
  },
};

export default nextConfig;
