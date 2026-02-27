'use client';

import React, { useState } from 'react';

interface FeedbackPanelProps {
    onFeedback: (action: string, details?: string, targetScene?: number) => void;
    sceneCount: number;
}

export default function FeedbackPanel({ onFeedback, sceneCount }: FeedbackPanelProps) {
    const [showModify, setShowModify] = useState(false);
    const [modifyDetails, setModifyDetails] = useState('');
    const [targetScene, setTargetScene] = useState<number | undefined>();
    const [showReject, setShowReject] = useState(false);
    const [rejectReason, setRejectReason] = useState('');

    const handleModifySubmit = () => {
        onFeedback('modify', modifyDetails, targetScene);
        setShowModify(false);
        setModifyDetails('');
        setTargetScene(undefined);
    };

    const handleRejectSubmit = () => {
        onFeedback('reject', rejectReason);
        setShowReject(false);
        setRejectReason('');
    };

    return (
        <div data-testid="feedback-panel" className="glass-card animate-slideUp" style={{ textAlign: 'center' }}>
            <h2 style={{ marginBottom: '0.5rem' }}>What do you think?</h2>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>
                Review your story and choose an action below.
            </p>

            {/* Main Actions */}
            {!showModify && !showReject && (
                <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center', flexWrap: 'wrap' }}>
                    <button
                        id="feedback-accept"
                        className="btn btn-success"
                        onClick={() => onFeedback('accept')}
                        style={{ fontSize: '1rem', padding: '0.75rem 1.5rem' }}
                    >
                        ✅ Accept & Finish
                    </button>
                    <button
                        id="feedback-modify"
                        className="btn btn-warning"
                        onClick={() => setShowModify(true)}
                        style={{ fontSize: '1rem', padding: '0.75rem 1.5rem' }}
                    >
                        ✏️ Modify
                    </button>
                    <button
                        id="feedback-reject"
                        className="btn btn-danger"
                        onClick={() => setShowReject(true)}
                        style={{ fontSize: '1rem', padding: '0.75rem 1.5rem' }}
                    >
                        🔄 Regenerate
                    </button>
                    <button
                        className="btn btn-secondary"
                        onClick={() => onFeedback('pause')}
                        style={{ fontSize: '0.9rem' }}
                    >
                        ⏸️ Pause
                    </button>
                    <button
                        className="btn btn-secondary"
                        onClick={() => onFeedback('terminate')}
                        style={{ fontSize: '0.9rem' }}
                    >
                        ⛔ Stop
                    </button>
                </div>
            )}

            {/* Modify Form */}
            {showModify && (
                <div className="animate-fadeIn" style={{ maxWidth: '500px', margin: '0 auto' }}>
                    <div style={{ marginBottom: '1rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
                            Target Scene (optional — leave empty for all):
                        </label>
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', justifyContent: 'center' }}>
                            <button
                                className={`btn ${targetScene === undefined ? 'btn-primary' : 'btn-secondary'}`}
                                onClick={() => setTargetScene(undefined)}
                                style={{ fontSize: '0.8rem', padding: '0.4rem 0.8rem' }}
                            >
                                All Scenes
                            </button>
                            {Array.from({ length: sceneCount }, (_, i) => i + 1).map((num) => (
                                <button
                                    key={num}
                                    className={`btn ${targetScene === num ? 'btn-primary' : 'btn-secondary'}`}
                                    onClick={() => setTargetScene(num)}
                                    style={{ fontSize: '0.8rem', padding: '0.4rem 0.8rem' }}
                                >
                                    Scene {num}
                                </button>
                            ))}
                        </div>
                    </div>
                    <textarea
                        className="input"
                        placeholder="Describe your changes..."
                        value={modifyDetails}
                        onChange={(e) => setModifyDetails(e.target.value)}
                        style={{ minHeight: '100px' }}
                    />
                    <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center', marginTop: '1rem' }}>
                        <button className="btn btn-primary" onClick={handleModifySubmit} disabled={!modifyDetails}>
                            Apply Changes
                        </button>
                        <button className="btn btn-secondary" onClick={() => setShowModify(false)}>
                            Cancel
                        </button>
                    </div>
                </div>
            )}

            {/* Reject Form */}
            {showReject && (
                <div className="animate-fadeIn" style={{ maxWidth: '500px', margin: '0 auto' }}>
                    <textarea
                        className="input"
                        placeholder="What didn't you like? This helps improve the next version..."
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                        style={{ minHeight: '80px' }}
                    />
                    <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'center', marginTop: '1rem' }}>
                        <button className="btn btn-danger" onClick={handleRejectSubmit}>
                            🔄 Regenerate
                        </button>
                        <button className="btn btn-secondary" onClick={() => setShowReject(false)}>
                            Cancel
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}
