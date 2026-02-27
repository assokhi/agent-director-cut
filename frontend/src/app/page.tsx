'use client';

import React, { useState } from 'react';
import { useStoryStream } from '@/hooks/useStoryStream';
import QuestionFlow from '@/components/QuestionFlow';
import StoryStream from '@/components/StoryStream';
import FeedbackPanel from '@/components/FeedbackPanel';
import CostConfirmation from '@/components/CostConfirmation';
import ErrorOverlay from '@/components/ErrorOverlay';

export default function Home() {
    const { state, actions } = useStoryStream();
    const [prompt, setPrompt] = useState('');

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (prompt.trim()) {
            actions.startGeneration(prompt.trim());
        }
    };

    const showPromptInput =
        state.phase === 'idle' || state.phase === 'starting' || (!state.isGenerating && !state.script && state.questions.length === 0);

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
            {/* Hero / Prompt Input */}
            {showPromptInput && (
                <section className="animate-fadeIn" style={{ textAlign: 'center', padding: '3rem 0 1rem' }}>
                    <h1 style={{ fontSize: '3rem', marginBottom: '0.75rem' }}>
                        Creative Director
                    </h1>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '1.15rem', maxWidth: '600px', margin: '0 auto 2rem' }}>
                        Describe your story and watch it come to life — with AI-generated scripts,
                        illustrations, narration, and video.
                    </p>

                    <form
                        onSubmit={handleSubmit}
                        style={{ maxWidth: '700px', margin: '0 auto' }}
                    >
                        <div style={{ position: 'relative' }}>
                            <textarea
                                id="prompt-input"
                                className="input"
                                placeholder="A cyberpunk detective chasing a rogue AI through neon-lit streets of Neo Tokyo..."
                                value={prompt}
                                onChange={(e) => setPrompt(e.target.value)}
                                rows={4}
                                style={{
                                    paddingRight: '5rem',
                                    fontSize: '1.05rem',
                                    minHeight: '120px',
                                    resize: 'vertical',
                                }}
                            />
                            <button
                                id="generate-button"
                                type="submit"
                                className="btn btn-primary"
                                disabled={!prompt.trim() || state.isGenerating}
                                style={{
                                    position: 'absolute',
                                    bottom: '0.75rem',
                                    right: '0.75rem',
                                    padding: '0.6rem 1.25rem',
                                    opacity: prompt.trim() ? 1 : 0.4,
                                }}
                            >
                                {state.isGenerating ? (
                                    <span className="animate-pulse">Generating...</span>
                                ) : (
                                    '🎬 Generate'
                                )}
                            </button>
                        </div>

                        {/* Quick Prompts */}
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', justifyContent: 'center', marginTop: '1rem' }}>
                            {[
                                '🌌 Space odyssey through a dying galaxy',
                                '🏰 Medieval fantasy quest for the lost crown',
                                '🔮 Magical forest with ancient spirits',
                                '🌆 Cyberpunk city at midnight',
                            ].map((suggestion) => (
                                <button
                                    key={suggestion}
                                    type="button"
                                    className="btn btn-secondary"
                                    onClick={() => setPrompt(suggestion.slice(2).trim())}
                                    style={{ fontSize: '0.8rem', padding: '0.35rem 0.75rem' }}
                                >
                                    {suggestion}
                                </button>
                            ))}
                        </div>
                    </form>
                </section>
            )}

            {/* Connection Status */}
            {!state.isConnected && state.phase !== 'idle' && (
                <div className="glass-card" style={{ textAlign: 'center', borderColor: 'rgba(245, 158, 11, 0.3)' }}>
                    <span className="animate-pulse" style={{ color: 'var(--warning)' }}>
                        ⚡ Reconnecting to server...
                    </span>
                </div>
            )}

            {/* Question Flow */}
            {state.questions.length > 0 && (
                <QuestionFlow
                    questions={state.questions}
                    extractedContext={state.extractedContext}
                    onSubmit={actions.submitAnswers}
                />
            )}

            {/* Cost Confirmation */}
            {state.costEstimate && (
                <CostConfirmation
                    estimate={state.costEstimate}
                    onConfirm={actions.confirmCost}
                />
            )}

            {/* Story Stream */}
            {state.script && (
                <StoryStream
                    script={state.script}
                    scenes={state.scenes}
                    phase={state.phase}
                    progress={state.progress}
                />
            )}

            {/* Final Video */}
            {state.finalVideoUrl && (
                <div className="glass-card animate-slideUp" style={{ textAlign: 'center' }}>
                    <h2 style={{ marginBottom: '1rem' }}>🎬 Your Story is Ready!</h2>
                    <video
                        data-testid="final-video"
                        src={state.finalVideoUrl}
                        controls
                        autoPlay
                        style={{ width: '100%', maxWidth: '800px', borderRadius: 'var(--radius-lg)' }}
                    />
                    <div style={{ marginTop: '1rem' }}>
                        <a
                            href={state.finalVideoUrl}
                            download
                            className="btn btn-primary"
                            style={{ textDecoration: 'none' }}
                        >
                            ⬇️ Download Video
                        </a>
                    </div>
                </div>
            )}

            {/* Feedback Panel */}
            {state.feedbackRequested && state.script && (
                <FeedbackPanel
                    onFeedback={actions.submitFeedback}
                    sceneCount={state.script.scene_count || 0}
                />
            )}

            {/* Error Overlay */}
            {state.error && state.error.actions && (
                <ErrorOverlay
                    error={state.error}
                    onAction={actions.respondToError}
                    onDismiss={() => { }}
                />
            )}

            {/* Simple Error Toast */}
            {state.error && !state.error.actions && (
                <div className="glass-card animate-fadeIn" style={{ borderColor: 'rgba(239, 68, 68, 0.3)' }}>
                    <p style={{ color: 'var(--error)' }}>
                        ⚠️ {state.error.message}
                    </p>
                </div>
            )}

            {/* Session ID (footer) */}
            {state.sessionId && (
                <p style={{ textAlign: 'center', fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    Session: {state.sessionId}
                </p>
            )}
        </div>
    );
}
