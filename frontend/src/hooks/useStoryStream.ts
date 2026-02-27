'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

// --- Types ---

export interface StreamEvent {
    type: string;
    scene?: number;
    data?: any;
}

export interface Question {
    id: string;
    text: string;
    options: { label: string; value: string; is_custom?: boolean; is_auto?: boolean }[];
    required?: boolean;
    category?: string;
}

export interface SceneData {
    number: number;
    title?: string;
    narration_text?: string;
    image_url?: string;
    audio_url?: string;
    video_url?: string;
}

export interface StoryState {
    sessionId: string | null;
    phase: string;
    progress: number;
    questions: Question[];
    extractedContext: Record<string, string>;
    script: {
        title: string;
        theme: string;
        scene_count: number;
        total_duration: number;
        scenes: SceneData[];
    } | null;
    scenes: Map<number, SceneData>;
    finalVideoUrl: string | null;
    costEstimate: { estimated_cost: string; breakdown: Record<string, string> } | null;
    feedbackRequested: boolean;
    error: { code: string; message: string; actions?: any[] } | null;
    isConnected: boolean;
    isGenerating: boolean;
}

const initialState: StoryState = {
    sessionId: null,
    phase: 'idle',
    progress: 0,
    questions: [],
    extractedContext: {},
    script: null,
    scenes: new Map(),
    finalVideoUrl: null,
    costEstimate: null,
    feedbackRequested: false,
    error: null,
    isConnected: false,
    isGenerating: false,
};

// --- Hook ---

export function useStoryStream() {
    const [state, setState] = useState<StoryState>(initialState);
    const wsRef = useRef<WebSocket | null>(null);
    const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout>>();

    const updateState = useCallback((updates: Partial<StoryState>) => {
        setState((prev) => ({ ...prev, ...updates }));
    }, []);

    const updateScene = useCallback((sceneNumber: number, updates: Partial<SceneData>) => {
        setState((prev) => {
            const scenes = new Map(prev.scenes);
            const existing = scenes.get(sceneNumber) || { number: sceneNumber };
            scenes.set(sceneNumber, { ...existing, ...updates });
            return { ...prev, scenes };
        });
    }, []);

    // --- WebSocket Connection ---
    const connect = useCallback(() => {
        const wsUrl = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';
        const ws = new WebSocket(`${wsUrl}/ws/story`);

        ws.onopen = () => {
            updateState({ isConnected: true, error: null });
        };

        ws.onclose = () => {
            updateState({ isConnected: false, isGenerating: false });
            // Auto-reconnect after 3 seconds
            reconnectTimeoutRef.current = setTimeout(connect, 3000);
        };

        ws.onerror = () => {
            updateState({
                error: { code: 'WS_ERROR', message: 'Connection error. Retrying...' },
            });
        };

        ws.onmessage = (event) => {
            try {
                const msg: StreamEvent = JSON.parse(event.data);
                handleMessage(msg);
            } catch (e) {
                console.error('Failed to parse WebSocket message:', e);
            }
        };

        wsRef.current = ws;
    }, []);

    // --- Message Handler ---
    const handleMessage = useCallback((msg: StreamEvent) => {
        switch (msg.type) {
            case 'session':
                updateState({ sessionId: msg.data?.session_id });
                break;

            case 'status':
                updateState({
                    phase: msg.data?.phase || '',
                    progress: msg.data?.progress || 0,
                });
                if (msg.data?.phase === 'finalized' || msg.data?.phase === 'terminated') {
                    updateState({ isGenerating: false, feedbackRequested: false });
                }
                break;

            case 'question':
                updateState({
                    questions: msg.data?.questions || [],
                    extractedContext: msg.data?.extracted || {},
                    phase: 'questions',
                    isGenerating: false,
                });
                break;

            case 'script':
                updateState({
                    script: msg.data,
                    phase: 'scripting',
                });
                break;

            case 'text':
                if (msg.scene) {
                    updateScene(msg.scene, { narration_text: msg.data });
                }
                break;

            case 'image':
                if (msg.scene) {
                    updateScene(msg.scene, {
                        image_url: msg.data?.url,
                    });
                }
                break;

            case 'audio':
                if (msg.scene) {
                    updateScene(msg.scene, {
                        audio_url: msg.data?.url,
                    });
                }
                break;

            case 'video_clip':
                if (msg.scene) {
                    updateScene(msg.scene, {
                        video_url: msg.data?.url,
                    });
                }
                break;

            case 'final_video':
                updateState({
                    finalVideoUrl: msg.data?.url,
                    phase: 'complete',
                    isGenerating: false,
                });
                break;

            case 'cost_confirmation':
                updateState({
                    costEstimate: msg.data,
                    phase: 'cost_confirmation',
                    isGenerating: false,
                });
                break;

            case 'feedback_request':
                updateState({
                    feedbackRequested: true,
                    phase: 'feedback',
                    isGenerating: false,
                });
                break;

            case 'error':
                updateState({
                    error: {
                        code: msg.data?.code || 'UNKNOWN',
                        message: msg.data?.message || 'An error occurred',
                    },
                });
                break;

            case 'error_action':
                updateState({
                    error: {
                        code: msg.data?.code || 'UNKNOWN',
                        message: msg.data?.message || 'An error occurred',
                        actions: msg.data?.actions,
                    },
                    isGenerating: false,
                });
                break;
        }
    }, [updateState, updateScene]);

    // --- Actions ---
    const send = useCallback((message: object) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify(message));
        }
    }, []);

    const startGeneration = useCallback((prompt: string) => {
        updateState({ ...initialState, isConnected: true, isGenerating: true, phase: 'starting' });
        send({ type: 'start', prompt });
    }, [send, updateState]);

    const submitAnswers = useCallback((answers: Record<string, string>) => {
        updateState({ questions: [], isGenerating: true, phase: 'processing_answers' });
        send({ type: 'answers', data: answers });
    }, [send, updateState]);

    const submitFeedback = useCallback(
        (action: string, details?: string, targetScene?: number) => {
            updateState({ feedbackRequested: false, isGenerating: action === 'modify' || action === 'reject' });
            send({
                type: 'feedback',
                action,
                details,
                target_scene: targetScene,
            });
        },
        [send, updateState]
    );

    const confirmCost = useCallback((confirmed: boolean) => {
        updateState({ costEstimate: null, isGenerating: confirmed });
        send({ type: 'cost_response', confirmed });
    }, [send, updateState]);

    const respondToError = useCallback((action: string, scene?: number) => {
        updateState({ error: null, isGenerating: true });
        send({ type: 'error_response', action, scene });
    }, [send, updateState]);

    const resumeSession = useCallback((sessionId: string) => {
        updateState({ isGenerating: true, phase: 'resuming' });
        send({ type: 'resume', session_id: sessionId });
    }, [send, updateState]);

    // --- Lifecycle ---
    useEffect(() => {
        connect();
        return () => {
            clearTimeout(reconnectTimeoutRef.current);
            wsRef.current?.close();
        };
    }, [connect]);

    return {
        state,
        actions: {
            startGeneration,
            submitAnswers,
            submitFeedback,
            confirmCost,
            respondToError,
            resumeSession,
        },
    };
}
