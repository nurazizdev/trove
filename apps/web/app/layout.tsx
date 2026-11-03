import type { Metadata } from "next";
import type { ReactNode } from "react";
import { BRAND } from "@trove/brand";
import "./globals.css";

export const metadata: Metadata = {
  title: BRAND.productName,
  description: BRAND.oneLiner,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
