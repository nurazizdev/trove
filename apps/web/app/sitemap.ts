import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = siteUrl();
  const routes = ["", "/report/sample", "/docs", "/docs/task-format", "/docs/attacks", "/docs/scoring", "/docs/cli", "/security", "/audit", "/privacy", "/terms", "/blog"];
  return routes.map((r) => ({ url: `${base}${r}`, changeFrequency: "weekly", priority: r === "" ? 1 : 0.6 }));
}
