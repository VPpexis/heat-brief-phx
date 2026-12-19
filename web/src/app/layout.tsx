import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import '@fontsource-variable/big-shoulders-display';
import '@fontsource-variable/overpass';
import '@fontsource-variable/overpass-mono';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: 'Heat Brief PHX — Central Phoenix, Phoenix, Arizona',
    template: '%s — Heat Brief PHX',
  },
  description:
    'A static, planner-facing heat decision brief for Central Phoenix, Phoenix, Arizona: where heat was most severe at the 14:00 Snapshot on three Study Dates (2023, 2024 and 2025), and how three Sites compare.',
  applicationName: 'Heat Brief PHX',
  authors: [{ name: 'Heat Brief PHX' }],
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: '#e9ede6',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body id="top">{children}</body>
    </html>
  );
}
