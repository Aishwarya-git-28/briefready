import "./globals.css";

export const metadata = {
  title: "BriefReady — Evidence-Grounded Project Scoping",
  description:
    "Turn one messy client request into a verified project brief, deliverables checklist, and prioritized questions.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
