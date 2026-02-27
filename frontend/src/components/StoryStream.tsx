'use client';

import React from 'react';
import type { SceneData } from '@/hooks/useStoryStream';

interface StoryStreamProps {
    script: {
        title: string;
        theme: string;
        scene_count: number;
        total_duration: number;
        scenes: SceneData[];
    } | null;
    scenes: Map<number, SceneData>;
    phase: string;
    progress: number;
}

export default function StoryStream({ script, scenes, phase, progress }: StoryStreamProps) {
    if (!script) return null;

    return (
        <div data-testid="story-stream" className="animate-slideUp" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Script Header */}
            <div className="glass-card" style={{ textAlign: 'center', padding: '2rem' }}>
                <h1 style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>{script.title}</h1>
                <div style={{ display: 'flex', justifyContent: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                    {script.theme && <span className="badge badge-active">{script.theme}</span>}
                    <span className="badge" style={{ background: 'rgba(124, 58, 237, 0.15)', color: 'var(--accent-primary)' }}>
                        {script.scene_count} scenes
                    </span>
                    <span className="badge" style={{ background: 'rgba(6, 182, 212, 0.15)', color: 'var(--accent-secondary)' }}>
                        ~{script.total_duration}s
                    </span>
                </div>
            </div>

            {/* Progress */}
            {phase !== 'complete' && phase !== 'feedback' && (
                <div style={{ padding: '0 0.5rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                        <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', textTransform: 'capitalize' }}>
                            {phase.replace(/_/g, ' ')}
                        </span>
                        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                            {Math.round(progress * 100)}%
                        </span>
                    </div>
                    <div className="progress-bar">
                        <div className="progress-bar-fill" style={{ width: `${progress * 100}%` }} />
                    </div>
                </div>
            )}

            {/* Scene Cards */}
            {script.scenes.map((scriptScene, index) => {
                const liveScene = scenes.get(scriptScene.number);
                const isGenerating = phase.includes('generating') && !liveScene?.video_url;

                return (
                    <div
                        key={scriptScene.number}
                        className="glass-card animate-fadeIn"
                        style={{ animationDelay: `${index * 0.15}s` }}
                    >
                        {/* Scene Header */}
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                            <h3 style={{ color: 'var(--accent-secondary)' }}>
                                Scene {scriptScene.number}
                                {scriptScene.title ? `: ${scriptScene.title}` : ''}
                            </h3>
                            {liveScene?.video_url ? (
                                <span className="badge badge-active">✓ Complete</span>
                            ) : isGenerating ? (
                                <span className="badge badge-generating">● Generating</span>
                            ) : null}
                        </div>

                        {/* Narration Text */}
                        <p data-testid="story-text" style={{ color: 'var(--text-secondary)', lineHeight: 1.8, marginBottom: '1rem' }}>
                            {liveScene?.narration_text || scriptScene.narration_text || ''}
                        </p>

                        {/* Media Row */}
                        <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                            {/* Image */}
                            {liveScene?.image_url ? (
                                <div data-testid="scene-image" style={{ flex: '1 1 300px', borderRadius: 'var(--radius-md)', overflow: 'hidden' }}>
                                    <img
                                        src={liveScene.image_url}
                                        alt={`Scene ${scriptScene.number}`}
                                        style={{ width: '100%', height: 'auto', display: 'block' }}
                                    />
                                </div>
                            ) : isGenerating ? (
                                <div className="skeleton" style={{ flex: '1 1 300px', height: '200px' }} />
                            ) : null}

                            {/* Audio */}
                            {liveScene?.audio_url && (
                                <div style={{ flex: '0 0 auto', alignSelf: 'flex-end' }}>
                                    <audio controls src={liveScene.audio_url} style={{ height: '40px' }}>
                                        Your browser does not support audio.
                                    </audio>
                                </div>
                            )}

                            {/* Video Clip */}
                            {liveScene?.video_url && (
                                <div style={{ flex: '1 1 300px', borderRadius: 'var(--radius-md)', overflow: 'hidden' }}>
                                    <video
                                        src={liveScene.video_url}
                                        controls
                                        style={{ width: '100%', display: 'block', borderRadius: 'var(--radius-md)' }}
                                    />
                                </div>
                            )}
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
