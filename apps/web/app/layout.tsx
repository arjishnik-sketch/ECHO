import type { Metadata } from "next";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";
import { Header } from "@/components/Header";
import { ProviderProvider } from "@/context/ProviderContext";

export const metadata: Metadata = {
  title: "ECHO Intelligence — Evidence-driven Cross-market Historical Observation",
  description: "Market analysis and historical analogue retrieval platform for Indian and Global equities.",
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
          <Sidebar />
          <div className="pl-64 flex flex-col min-h-screen">
            <Header />
            <main className="flex-1 p-8">{children}</main>
          </div>
        </ProviderProvider>
      </body>
    </html>
  );
}
