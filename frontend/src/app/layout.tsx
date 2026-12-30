import type { Metadata, Viewport } from "next";
import "./globals.css";

export const dynamic = "force-dynamic";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  themeColor: "#070707",
};

export const metadata: Metadata = {
  title: "RunPod GPU 6-Category Vehicle Counter",
  description:
    "Customizable Next.js real-time monitoring, HLS live video, counting-line editor, and CI/CD process log dashboard for RunPod GPU vehicle counting.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
