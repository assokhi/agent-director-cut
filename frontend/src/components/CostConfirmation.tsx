'use client';

import React from 'react';

interface CostConfirmationProps {
    estimate: {
        estimated_cost: string;
        breakdown: Record<string, string>;
        scene_count?: number;
    };
    onConfirm: (confirmed: boolean) => void;
}

export default function CostConfirmation({ estimate, onConfirm }: CostConfirmationProps) {
    return (
        <div data-testid="cost-confirmation" className="glass-card animate-slideUp" style={{ maxWidth: '500px', margin: '0 auto', textAlign: 'center' }}>
            <div style={{ fontSize: '2.5rem', marginBottom: '1rem' }}>💰</div>
            <h2 style={{ marginBottom: '0.5rem' }}>Cost Estimate</h2>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>
                Video generation uses premium AI models. Here&apos;s the estimated cost:
            </p>

            {/* Total Cost */}
            <div style={{
                fontSize: '2.25rem',
                fontWeight: 800,
                background: 'var(--accent-gradient)',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
                marginBottom: '1.5rem',
            }}>
                {estimate.estimated_cost}
            </div>

            {/* Breakdown */}
            <div style={{ marginBottom: '1.5rem', textAlign: 'left' }}>
                {Object.entries(estimate.breakdown).map(([key, value]) => (
                    <div
                        key={key}
                        style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            padding: '0.5rem 0',
                            borderBottom: '1px solid var(--border)',
                            fontSize: '0.9rem',
                        }}
                    >
                        <span style={{ color: 'var(--text-secondary)', textTransform: 'capitalize' }}>
                            {key.replace(/_/g, ' ')}
                        </span>
                        <span style={{ fontWeight: 600 }}>{value}</span>
                    </div>
                ))}
            </div>

            {estimate.scene_count && (
                <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
                    {estimate.scene_count} scenes × 8 seconds each
                </p>
            )}

            {/* Actions */}
            <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center' }}>
                <button
                    id="cost-confirm"
                    className="btn btn-primary"
                    onClick={() => onConfirm(true)}
                    style={{ padding: '0.75rem 2rem', fontSize: '1rem' }}
                >
                    ✓ Proceed
                </button>
                <button
                    id="cost-cancel"
                    className="btn btn-secondary"
                    onClick={() => onConfirm(false)}
                    style={{ padding: '0.75rem 2rem' }}
                >
                    Cancel
                </button>
            </div>
        </div>
    );
}
