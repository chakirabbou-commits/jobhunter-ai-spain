import type { Metadata } from "next";

import "./globals.css";
import { ShellGate } from "@/components/ShellGate";

export const metadata: Metadata = {
  title: "JOBHUNTER AI SPAIN",
  description:
    "Recherche d'emploi en finance et comptabilité en Espagne, avec validation humaine.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <ShellGate>{children}</ShellGate>
      </body>
    </html>
  );
}