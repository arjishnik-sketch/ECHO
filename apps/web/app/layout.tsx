import type { Metadata } from "next";
import "./globals.css";
import { ProviderProvider } from "@/context/ProviderContext";
import { WorkstationShell } from "@/components/WorkstationShell";

export const metadata: Metadata = {
  title: "ECHO Intelligence — Institutional Trading Workstation",
  description: "Evidence-driven cross-market quantitative intelligence and trading workstation for Indian and Global equities.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-background text-slate-100 min-h-screen">
        <ProviderProvider>
          <WorkstationShell>{children}</WorkstationShell>
        </ProviderProvider>
      </body>
    </html>
  );
}
