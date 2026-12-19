import type { NextConfig } from "next";

function getImageSourceOrigin(baseUrl: string | undefined): string {
  if (!baseUrl) return "";

  try {
    return new URL(baseUrl).origin;
  } catch {
    return "";
  }
}

const photoImageSource = getImageSourceOrigin(process.env.NEXT_PUBLIC_PHOTO_BASE_URL);

const nextConfig: NextConfig = {
  headers: async () => [
    {
      source: "/(.*)",
      headers: [
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        {
          key: "Permissions-Policy",
          value: "camera=(), microphone=(), geolocation=()",
        },
        {
          key: "Content-Security-Policy",
          value: [
            "default-src 'self'",
            `connect-src 'self' ${process.env.NEXT_PUBLIC_SUPABASE_URL} https://*.supabase.co`,
            `img-src 'self' ${process.env.NEXT_PUBLIC_SUPABASE_URL} https://*.supabase.co ${photoImageSource} blob: data:`,
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
            "style-src 'self' 'unsafe-inline'",
            "frame-ancestors 'none'",
          ].join("; "),
        },
        {
          key: "Strict-Transport-Security",
          value: "max-age=63072000; includeSubDomains; preload",
        },
      ],
    },
  ],
};

export default nextConfig;
