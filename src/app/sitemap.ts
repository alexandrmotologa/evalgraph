import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = "https://evalgraph-alpha.vercel.app";
  const lastModified = new Date("2026-12-30");
  return [
    { url: `${base}/`, lastModified, priority: 1.0 },
    { url: `${base}/versions`, lastModified, priority: 0.8 },
    { url: `${base}/ci`, lastModified, priority: 0.8 },
  ];
}
