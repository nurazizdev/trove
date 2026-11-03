import { afterEach, describe, expect, it } from "vitest";
import { absoluteUrl, siteUrl } from "./site";

const original = process.env.NEXT_PUBLIC_SITE_URL;
afterEach(() => {
  process.env.NEXT_PUBLIC_SITE_URL = original;
});

describe("siteUrl", () => {
  it("defaults to localhost", () => {
    delete process.env.NEXT_PUBLIC_SITE_URL;
    expect(siteUrl()).toBe("http://localhost:3000");
  });
  it("strips trailing slashes and joins paths", () => {
    process.env.NEXT_PUBLIC_SITE_URL = "https://example.test/";
    expect(absoluteUrl("verify/abc")).toBe("https://example.test/verify/abc");
  });
});
