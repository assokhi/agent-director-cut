'use client';

import React, { useState } from 'react';
import type { Question } from '@/hooks/useStoryStream';

interface QuestionFlowProps {
    questions: Question[];
    extractedContext: Record<string, string>;
    onSubmit: (answers: Record<string, string>) => void;
}

export default function QuestionFlow({ questions, extractedContext, onSubmit }: QuestionFlowProps) {
    const [answers, setAnswers] = useState<Record<string, string>>({});
    const [customInputs, setCustomInputs] = useState<Record<string, string>>({});

    const handleSelect = (questionId: string, value: string) => {
        if (value === 'custom') {
            setAnswers((prev) => ({ ...prev, [questionId]: customInputs[questionId] || '' }));
        } else {
            setAnswers((prev) => ({ ...prev, [questionId]: value }));
        }
    };

    const handleCustomInput = (questionId: string, text: string) => {
        setCustomInputs((prev) => ({ ...prev, [questionId]: text }));
        setAnswers((prev) => ({ ...prev, [questionId]: text }));
    };

    const handleSubmit = () => {
        onSubmit(answers);
    };

    const allAnswered = questions.every(
        (q) => !q.required || answers[q.id]
    );

    return (
        <div data-testid="question-flow" className="animate-slideUp" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Extracted Context */}
            {Object.keys(extractedContext).length > 0 && (
                <div className="glass-card" style={{ borderColor: 'rgba(16, 185, 129, 0.3)' }}>
                    <h3 style={{ marginBottom: '0.75rem', color: 'var(--success)', fontSize: '0.9rem' }}>
                        ✓ Already detected from your prompt:
                    </h3>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                        {Object.entries(extractedContext).map(([key, value]) => (
                            <span key={key} className="badge badge-active" style={{ textTransform: 'capitalize' }}>
                                {key}: {value}
                            </span>
                        ))}
                    </div>
                </div>
            )}

            {/* Questions */}
            <h2 style={{ fontSize: '1.25rem' }}>A few quick questions...</h2>
            {questions.map((question, index) => (
                <div
                    key={question.id}
                    className="glass-card question-card animate-fadeIn"
                    style={{ animationDelay: `${index * 0.1}s` }}
                >
                    <p style={{ fontWeight: 600, marginBottom: '0.75rem', color: 'var(--text-primary)' }}>
                        {question.text}
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                        {question.options.map((option) => (
                            <button
                                key={option.value}
                                className={`btn ${answers[question.id] === option.value ? 'btn-primary' : 'btn-secondary'}`}
                                onClick={() => handleSelect(question.id, option.value)}
                                style={{
                                    fontSize: '0.85rem',
                                    padding: '0.5rem 1rem',
                                    opacity: option.is_auto ? 0.8 : 1,
                                    fontStyle: option.is_auto ? 'italic' : 'normal',
                                }}
                            >
                                {option.is_auto && '✨ '}{option.label}
                            </button>
                        ))}
                    </div>

                    {/* Custom input */}
                    {answers[question.id] === 'custom' || (question.options.some(o => o.is_custom) && answers[question.id] === customInputs[question.id]) ? (
                        <input
                            className="input"
                            style={{ marginTop: '0.75rem' }}
                            placeholder="Type your custom answer..."
                            value={customInputs[question.id] || ''}
                            onChange={(e) => handleCustomInput(question.id, e.target.value)}
                            autoFocus
                        />
                    ) : null}
                </div>
            ))}

            {/* Submit */}
            <button
                id="submit-answers"
                className="btn btn-primary"
                onClick={handleSubmit}
                disabled={!allAnswered}
                style={{
                    padding: '1rem 2rem',
                    fontSize: '1rem',
                    alignSelf: 'center',
                    opacity: allAnswered ? 1 : 0.5,
                    cursor: allAnswered ? 'pointer' : 'not-allowed',
                }}
            >
                🚀 Generate My Story
            </button>
        </div>
    );
}
