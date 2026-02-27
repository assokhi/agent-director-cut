import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
    title: 'Creative Director — AI Storytelling',
    description: 'Agentic Creative Director: Generate rich multimedia stories with AI — text, images, audio, and video in a single cohesive flow.',
};

export default function RootLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <html lang="en">
            <head>
                <link
                    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap"
                    rel="stylesheet"
                />
            </head>
            <body>
                <header className="glass-card" style={{
                    position: 'sticky',
                    top: 0,
                    zIndex: 50,
                    borderRadius: 0,
                    borderTop: 'none',
                    borderLeft: 'none',
                    borderRight: 'none',
                    padding: '0.75rem 1.5rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                }}>
                    <div className="flex items-center gap-3">
                        <span style={{ fontSize: '1.5rem' }}>🎬</span>
                        <h3 style={{ background: 'var(--accent-gradient)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
                            Creative Director
                        </h3>
                    </div>
                    <span className="badge badge-active">● Live</span>
                </header>
                <main className="container" style={{ paddingTop: '2rem', paddingBottom: '4rem' }}>
                    {children}
                </main>
            </body>
        </html>
    );
}
