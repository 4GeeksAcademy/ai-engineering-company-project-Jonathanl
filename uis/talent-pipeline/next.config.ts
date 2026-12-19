import type { NextConfig } from "next";

const nextConfig: NextConfig = {
	outputFileTracingRoot: process.cwd(),
	rewrites: async () => ({
		beforeFiles: [
			{
				source: "/backend/telemetry/events",
				destination: `${process.env.NEXOVA_API_URL ?? "http://localhost:8000"}/telemetry/events`,
			},
			{
				source: "/nexova-api/:path*",
				destination: `${process.env.NEXOVA_API_URL ?? "http://localhost:8000"}/:path*`,
			},
		],
	}),
};

export default nextConfig;
