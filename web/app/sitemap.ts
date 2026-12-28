import type { MetadataRoute } from "next";

const BASE = process.env.REDLINE_SITE_URL ?? "http://localhost:3000";

/** Public marketing surface only — token paths and app routes stay out. */
export default function sitemap(): MetadataRoute.Sitemap {
  const pages = [
    "",
    "/product",
    "/candidates",
    "/pricing",
    "/security",
    "/demo",
    "/feedback",
    "/privacy",
    "/terms",
  ];
  return pages.map((p) => ({
    url: `${BASE}${p}`,
    lastModified: new Date(),
    changeFrequency: p === "" ? "weekly" : "monthly",
    priority: p === "" ? 1 : 0.6,
  }));
}
