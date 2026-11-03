import brand from "../brand.json" with { type: "json" };

/** Brand strings shared by the web app and the report UI. Edit brand.json, not this file. */
export const BRAND = {
  productName: brand.productName,
  cliName: brand.cliName,
  pypiName: brand.pypiName,
  oneLiner: brand.oneLiner,
  eyebrow: brand.eyebrow,
  tagline: brand.tagline,
  killRateLabel: brand.killRateLabel,
  contactEmail: brand.contactEmail,
  securityEmail: brand.securityEmail,
  /** Public source repository. Empty until the founder publishes it. */
  repoUrl: brand.repoUrl,
  /** Show the repository link in the footer and docs (config flag; off until the repo is public). */
  showRepoLink: brand.showRepoLink && brand.repoUrl.length > 0,
} as const;

export type Brand = typeof BRAND;
