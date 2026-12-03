import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

export default function QuizSetup({ topic, setTopic }) {
  const [difficulty, setDifficulty] = useState('medium');
  const [questionsCount, setQuestionsCount] = useState(5);
  const [useMaterials, setUseMaterials] = useState(true);
  const [isStarting, setIsStarting] = useState(false);
  
  const navigate = useNavigate();

  const handleStartQuiz = async () => {
    if (!topic.trim()) return;
    setIsStarting(true);

    try {
      // 1. Create a session via POST /api/sessions
      const createResponse = await fetch('/api/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      if (!createResponse.ok) throw new Error('Failed to create session');
      const sessionData = await createResponse.json();
      const sessionId = sessionData.id;

      // 2. Start the workflow run via POST /api/run_sse proxy
      const runPayload = {
        app_name: 'trifstudx_agent',
        user_id: 'default-user',
        session_id: sessionId,
        new_message: {
          role: 'user',
          parts: [{ text: `${topic} ${difficulty}` }]
        },
        streaming: false
      };

      // We run the SSE proxy to trigger the workflow.
      // Since streaming=false, it will return the final response or the RequestInput pause state.
      await fetch('/api/run_sse', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(runPayload)
      });

      // 3. Navigate to the active quiz page
      navigate(`/quiz/${sessionId}`);

    } catch (err) {
      console.error(err);
      alert('Error starting quiz. Please check if the backend is running.');
      setIsStarting(false);
    }
  };

  return (
    <div className="canvas-viewport" style={{ position: 'relative', display: 'block', minHeight: '100vh', height: 'auto', overflowY: 'auto', width: '100%' }}>
      {/* Soft radial gradient bloom */}
      <div className="radial-bloom-bg"></div>

      <div style={{
        width: '100%',
        maxWidth: 'clamp(320px, 80vw, 520px)',
        margin: '0 auto',
        padding: 'clamp(30px, 8vw, 80px) 24px 120px 24px',
        zIndex: 1,
        display: 'flex',
        flexDirection: 'column',
        gap: 'clamp(20px, 4vw, 32px)'
      }}>
        {/* Page Label */}
        <div style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 600,
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          letterSpacing: '0.12em',
          textTransform: 'uppercase',
          textAlign: 'center'
        }}>
          New Quiz
        </div>

        {/* Topic input */}
        <div style={{ position: 'relative' }}>
          <input 
            type="text"
            placeholder="What do you want to study?"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            style={{
              width: '100%',
              background: 'transparent',
              border: 'none',
              borderBottom: '1px solid var(--border)',
              outline: 'none',
              padding: '12px 0',
              fontFamily: 'var(--font-display)',
              fontWeight: 400,
              fontSize: 'var(--fs-title)',
              color: 'var(--text-primary)',
              transition: 'border-color var(--transition-state)'
            }}
            onFocus={(e) => {
              e.target.style.borderColor = 'var(--accent-core)';
              e.target.style.boxShadow = '0 8px 16px -8px rgba(217, 119, 6, 0.2)';
            }}
            onBlur={(e) => {
              e.target.style.borderColor = 'var(--border)';
              e.target.style.boxShadow = 'none';
            }}
          />
        </div>

        {/* Difficulty Selectors */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <span style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', fontWeight: 500 }}>Difficulty</span>
          <div style={{ display: 'flex', gap: '16px', justifyContent: 'space-between' }}>
            {['easy', 'medium', 'hard'].map((diff) => {
              const isActive = difficulty === diff;
              return (
                <div 
                  key={diff}
                  className={isActive ? '' : 'glass-card'}
                  onClick={() => setDifficulty(diff)}
                  style={{
                    flex: 1,
                    height: '48px',
                    borderRadius: '24px',
                    display: 'flex',
                    justifyContent: 'center',
                    alignItems: 'center',
                    cursor: 'pointer',
                    fontFamily: 'var(--font-display)',
                    fontWeight: 600,
                    textTransform: 'capitalize',
                    background: isActive ? 'rgba(217, 119, 6, 0.15)' : 'rgba(255, 255, 255, 0.6)',
                    border: isActive ? '1px solid var(--accent-core)' : '1px solid var(--border)',
                    color: isActive ? 'var(--text-primary)' : 'var(--text-muted)',
                    transition: 'all var(--transition-state)'
                  }}
                >
                  {diff}
                </div>
              );
            })}
          </div>
        </div>

        {/* Questions Stepper */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', fontWeight: 500 }}>Questions</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
            <button 
              onClick={() => setQuestionsCount(prev => Math.max(3, prev - 1))}
              disabled={questionsCount <= 3}
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '50%',
                border: '1px solid var(--border)',
                background: 'rgba(255, 255, 255, 0.6)',
                color: 'var(--text-primary)',
                fontSize: '20px',
                cursor: 'pointer',
                opacity: questionsCount <= 3 ? 0.3 : 1
              }}
            >
              −
            </button>
            <span className="font-mono" style={{ fontSize: 'clamp(24px, 4vw, 32px)', fontWeight: 700, minWidth: '40px', textAlign: 'center' }}>
              {questionsCount}
            </span>
            <button 
              onClick={() => setQuestionsCount(prev => Math.min(10, prev + 1))}
              disabled={questionsCount >= 10}
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '50%',
                border: '1px solid var(--border)',
                background: 'rgba(255, 255, 255, 0.6)',
                color: 'var(--text-primary)',
                fontSize: '20px',
                cursor: 'pointer',
                opacity: questionsCount >= 10 ? 0.3 : 1
              }}
            >
              +
            </button>
          </div>
        </div>

        {/* Use My Uploaded Materials Toggle */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', fontWeight: 500 }}>Use my uploaded materials</span>
            
            {/* Custom Toggle Switch */}
            <div 
              onClick={() => setUseMaterials(!useMaterials)}
              style={{
                width: '48px',
                height: '24px',
                borderRadius: '12px',
                background: useMaterials ? 'var(--accent-core)' : 'rgba(0, 0, 0, 0.08)',
                cursor: 'pointer',
                position: 'relative',
                transition: 'background var(--transition-state)'
              }}
            >
              <div style={{
                width: '18px',
                height: '18px',
                borderRadius: '50%',
                background: '#FFFFFF',
                position: 'absolute',
                top: '3px',
                left: useMaterials ? '27px' : '3px',
                transition: 'left var(--transition-state)'
              }}></div>
            </div>
          </div>
          {useMaterials && (
            <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4' }}>
              Questions will be grounded in your uploaded documents.
            </p>
          )}
        </div>

        {/* Start Button */}
        <button
          onClick={handleStartQuiz}
          disabled={!topic.trim() || isStarting}
          style={{
            width: '100%',
            height: '56px',
            borderRadius: '28px',
            background: topic.trim() ? 'var(--accent-core)' : 'rgba(217, 119, 6, 0.4)',
            color: '#FFFFFF',
            fontFamily: 'var(--font-display)',
            fontWeight: 600,
            fontSize: 'var(--fs-body)',
            border: 'none',
            cursor: topic.trim() && !isStarting ? 'pointer' : 'default',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: '8px',
            marginTop: '16px',
            transition: 'all var(--transition-state)'
          }}
        >
          {isStarting ? (
            <>
              <span className="spinner-sweep" style={{ display: 'inline-block', width: '16px', height: '16px', border: '2px solid white', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
              Initializing Quiz...
            </>
          ) : (
            'Start Quiz →'
          )}
        </button>
      </div>
    </div>
  );
}
