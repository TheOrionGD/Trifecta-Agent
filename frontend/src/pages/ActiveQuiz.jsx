import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';

export default function ActiveQuiz() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  
  const [questions, setQuestions] = useState([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [selectedOption, setSelectedOption] = useState(null);
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isCorrect, setIsCorrect] = useState(false);
  const [timer, setTimer] = useState(60);
  const [securityPaused, setSecurityPaused] = useState(false);
  const [loading, setLoading] = useState(true);

  const timerRef = useRef(null);

  // Poll session state
  const fetchSessionState = useCallback(async () => {
    try {
      const res = await fetch(`/api/session/${sessionId}`);
      if (!res.ok) return;
      const data = await res.json();
      
      const state = data.state || {};
      const questionsList = state.questions || [];
      setQuestions(questionsList);
      
      const idx = state.current_question_idx || 0;
      setCurrentIdx(idx);

      // Check if security checkpoint fired (RequestInput with security_escalation)
      const events = data.events || [];
      const hasSecurityEscalation = events.some(e => {
        const req = e.actions?.requested_inputs || {};
        return Object.keys(req).some(k => k.includes('security'));
      });
      setSecurityPaused(hasSecurityEscalation);

      // Check if quiz is fully completed
      if (questionsList.length > 0 && idx >= questionsList.length) {
        navigate(`/quiz/${sessionId}/results`);
      }

      setLoading(false);
    } catch (err) {
      console.error('Error fetching session:', err);
    }
  }, [sessionId, navigate]);

  const handleSelectOption = useCallback(async (optionLetter) => {
    if (isSubmitted || securityPaused) return;
    
    const currentQuestion = questions[currentIdx];
    if (!currentQuestion) return;
    
    setSelectedOption(optionLetter);
    
    // 80ms render delay
    setTimeout(async () => {
      setIsSubmitted(true);
      const correctOpt = currentQuestion.correct_option.trim().toUpperCase()[0];
      const optionMatch = optionLetter === correctOpt;
      setIsCorrect(optionMatch);

      try {
        // Submit answer to backend
        await fetch(`/api/action/${sessionId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            interrupt_id: `ans_${currentIdx}`,
            decision: optionLetter,
            note: ''
          })
        });

        // 1.6s auto-advance
        setTimeout(() => {
          setIsSubmitted(false);
          setSelectedOption(null);
          fetchSessionState();
        }, 1600);

      } catch (err) {
        console.error('Error submitting answer:', err);
      }
    }, 80);
  }, [isSubmitted, securityPaused, questions, currentIdx, sessionId, fetchSessionState]);

  useEffect(() => {
    fetchSessionState();
    const interval = setInterval(fetchSessionState, 1500);
    return () => clearInterval(interval);
  }, [fetchSessionState]);

  const handleSelectOptionRef = useRef(handleSelectOption);
  useEffect(() => {
    handleSelectOptionRef.current = handleSelectOption;
  }, [handleSelectOption]);

  // Countdown timer logic
  useEffect(() => {
    if (securityPaused || loading || questions.length === 0 || currentIdx >= questions.length) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }

    setTimer(60); // Reset to 60s for each new question
    
    if (timerRef.current) clearInterval(timerRef.current);
    
    timerRef.current = setInterval(() => {
      setTimer(prev => {
        if (prev <= 1) {
          clearInterval(timerRef.current);
          // Auto-submit random answer if timeout
          handleSelectOptionRef.current('A');
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timerRef.current);
  }, [currentIdx, securityPaused, loading, questions.length]);

  if (loading) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <span className="spinner-sweep" style={{ width: '40px', height: '40px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
      </div>
    );
  }

  if (securityPaused) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <div 
          className="glass-card" 
          style={{ 
            maxWidth: 'clamp(320px, 80vw, 440px)', 
            padding: 'clamp(20px, 5vw, 40px)', 
            textAlign: 'center', 
            borderLeft: '4px solid var(--accent-amber)',
            animation: 'paletteOpen var(--transition-spring) forwards'
          }}
        >
          <h3 style={{ fontFamily: 'var(--font-display)', color: 'var(--accent-amber)', marginBottom: '16px', fontSize: 'var(--fs-subtitle)' }}>
            ⚠️ Verification Pending
          </h3>
          <p style={{ fontSize: 'var(--fs-body)', color: 'var(--text-primary)', lineHeight: '1.5' }}>
            Your response is being reviewed. Hang tight.
          </p>
        </div>
      </div>
    );
  }

  const currentQuestion = questions[currentIdx];
  if (!currentQuestion) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <div style={{ color: 'var(--text-muted)', fontSize: 'var(--fs-body)' }}>Preparing quiz questions...</div>
      </div>
    );
  }

  const progressPct = (currentIdx / questions.length) * 100;

  return (
    <div className="canvas-viewport" style={{ background: 'var(--bg-void)', position: 'relative' }}>
      
      {/* Top Absolute Bar */}
      <div style={{
        position: 'absolute',
        top: 'clamp(16px, 4vw, 40px)',
        left: 'clamp(16px, 4vw, 40px)',
        right: 'clamp(16px, 4vw, 40px)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        zIndex: 2
      }}>
        {/* Left: Qn/Total */}
        <span className="font-mono" style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>
          Q{currentIdx + 1} / {questions.length}
        </span>

        {/* Right: Countdown timer */}
        <span 
          className={`font-mono ${timer < 10 ? 'score-pulse' : ''}`}
          style={{
            fontSize: 'clamp(20px, 4vw, 28px)',
            fontWeight: 700,
            color: timer < 10 ? 'var(--accent-red)' : timer < 30 ? 'var(--accent-amber)' : 'var(--text-primary)',
            transition: 'color var(--transition-state)',
            display: 'inline-block'
          }}
        >
          {timer}s
        </span>
      </div>

      {/* Main Question Card */}
      <div 
        className="glass-card"
        style={{
          width: '100%',
          maxWidth: 'var(--container-max-width)',
          padding: 'clamp(20px, 5vw, 40px)',
          zIndex: 1,
          animation: 'paletteOpen var(--transition-spring) forwards'
        }}
      >
        {/* Question Text */}
        <h2 style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 600,
          fontSize: 'var(--fs-subtitle)',
          lineHeight: '1.4',
          color: 'var(--text-primary)',
          marginBottom: 'clamp(16px, 4vw, 32px)'
        }}>
          {currentQuestion.question}
        </h2>

        {/* Options Stack */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'clamp(8px, 1.5vw, 12px)' }}>
          {currentQuestion.options.map((opt) => {
            const letter = opt.trim().toUpperCase()[0];
            const isSelected = selectedOption === letter;
            const isCorrectOption = letter === currentQuestion.correct_option.trim().toUpperCase()[0];
            
            let bg = 'var(--bg-elevated)';
            let border = '1px solid var(--border)';
            let opacity = 1;
            let showCheck = false;
            let showCross = false;

            if (isSubmitted) {
              if (isSelected) {
                if (isCorrect) {
                  bg = 'rgba(45, 212, 164, 0.15)';
                  border = '1px solid var(--accent-green)';
                  showCheck = true;
                } else {
                  bg = 'rgba(247, 85, 107, 0.15)';
                  border = '1px solid var(--accent-red)';
                  showCross = true;
                }
              } else if (isCorrectOption) {
                // Highlight correct answer if user got it wrong
                bg = 'rgba(45, 212, 164, 0.15)';
                border = '1px solid var(--accent-green)';
              } else {
                opacity = 0.3;
              }
            } else if (isSelected) {
              bg = 'rgba(217, 119, 6, 0.08)';
              border = '1px solid var(--accent-core)';
            }

            return (
              <div
                key={opt}
                onClick={() => handleSelectOption(letter)}
                style={{
                  background: bg,
                  border: border,
                  borderRadius: '12px',
                  padding: 'clamp(12px, 2vw, 16px)',
                  cursor: isSubmitted ? 'default' : 'pointer',
                  opacity: opacity,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  transition: 'all var(--transition-state)',
                  position: 'relative'
                }}
                className={isSubmitted ? '' : 'glass-card-hover'}
              >
                <span style={{ fontFamily: 'var(--font-body)', fontSize: 'var(--fs-body)', color: 'var(--text-primary)' }}>
                  {opt}
                </span>

                {/* Badges and Animations */}
                {showCheck && (
                  <span className="font-mono" style={{ color: 'var(--accent-green)', fontWeight: 'bold' }}>✓</span>
                )}
                {showCross && (
                  <span className="font-mono" style={{ color: 'var(--accent-red)', fontWeight: 'bold' }}>✗</span>
                )}

                {/* +1 floating animation */}
                {showCheck && isSelected && (
                  <div 
                    className="fade-float-up font-mono"
                    style={{
                      position: 'absolute',
                      right: '16px',
                      top: '-16px',
                      color: 'var(--accent-green)',
                      fontWeight: 700,
                      fontSize: 'var(--fs-body)',
                      pointerEvents: 'none'
                    }}
                  >
                    +1
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom Progress Line */}
      <div style={{
        position: 'absolute',
        bottom: 0,
        left: 0,
        width: '100vw',
        height: '4px',
        background: 'rgba(0,0,0,0.05)',
        zIndex: 2
      }}>
        <div style={{
          width: `${progressPct}%`,
          height: '100%',
          background: 'var(--accent-core)',
          borderRadius: '2px',
          transition: 'width 300ms ease-out'
        }}></div>
      </div>
    </div>
  );
}
