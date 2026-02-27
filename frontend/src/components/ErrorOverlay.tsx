'use client';

import React from 'react';

interface ErrorOverlayProps {
    error: {
        code: string;
        message: string;
        actions?: { id: string; label: string; description: string }[];
    };
    onAction: (action: string, scene?: number) => void;
    onDismiss: () => void;
}

export default function ErrorOverlay({ error, onAction, onDismiss }: ErrorOverlayProps) {
    return (
        <div
            data-testid="error-overlay"
            className="animate-fadeIn"
            style={{
                position: 'fixed',
                inset: 0,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                zIndex: 100,
                background: 'rgba(0, 0, 0, 0.7)',
                backdropFilter: 'blur(8px)',
            }}
        >
            <div className="glass-card" style={{ maxWidth: '480px', width: '90%', textAlign: 'center', borderColor: 'rgba(239, 68, 68, 0.3)' }}>
                <div style={{ fontSize: '2.5rem', marginBottom: '1rem' }}>⚠️</div>
                <h2 style={{ color: 'var(--error)', marginBottom: '0.5rem' }}>Something went wrong</h2>
                <p style={{ color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>{error.message}</p>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '1.5rem', fontFamily: 'var(--font-mono)' }}>
                    Code: {error.code}
                </p>

                {/* Error Actions (user-choice degradation) */}
                {error.actions && error.actions.length > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1rem' }}>
                        {error.actions.map((action) => (
                            <button
                                key={action.id}
                                className="btn btn-secondary"
                                onClick={() => onAction(action.id)}
                                style={{ justifyContent: 'flex-start', padding: '0.75rem 1rem' }}
                            >
                                <span style={{ fontWeight: 600 }}>{action.label}</span>
                                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginLeft: '0.5rem' }}>
                                    — {action.description}
                                </span>
                            </button>
                        ))}
                    </div>
                ) : (
                    <button
                        className="btn btn-secondary"
                        onClick={onDismiss}
                        style={{ padding: '0.75rem 2rem' }}
                    >
                        Dismiss
                    </button>
                )}
            </div>
        </div>
    );
}
