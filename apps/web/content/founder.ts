// Founder content. Single source of truth — edit here.
//
// To replace the bio with the founder's LinkedIn "About" text later: paste it into `bio` below.
// Do NOT mention any company names (per the founder's instruction). LinkedIn blocks automated
// access (HTTP 999), so the default bio is used until the founder updates it.
export const FOUNDER = {
  name: "Nuraziz Ungboyev",
  role: "Founder",
  linkedin: "https://www.linkedin.com/in/nuraziz-ungboyev",
  // Monogram initials for the designed avatar (no photo).
  initials: "NU",
  bio: "Nuraziz Ungboyev studies at the University of Chicago and builds AI products end to end.",
  philosophy:
    "Trove brings a competitive-programming rule to AI training: a problem doesn’t go live until its tests reject every known wrong solution.",
} as const;
