import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';

export default function Results() {
  const { sessionId } = useParams();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [quizResult, setQuizResult] = useState(null);
  const [weaknesses, setWeaknesses] = useState([]);
  const [planStatus, setPlanStatus] = useState('pending_approval'); // pending_approval | approved | revised
  const [flaggedOpen, setFlaggedOpen] = useState(false);
  const [expandedWeakness, setExpandedWeakness] = useState(null);
  const [quizSummary, setQuizSummary] = useState('');

  const canvasRef = useRef(null);
  const confeties = useRef([]);

  const renderMarkdown = (md) => {
    if (!md) return '';
    let html = md
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    
    html = html.replace(/^### (.*?)$/gm, '<h4 style="color: var(--text-primary); margin-top: 16px; margin-bottom: 8px; font-weight: 600;">$1</h4>');
    html = html.replace(/^## (.*?)$/gm, '<h3 style="color: var(--text-primary); margin-top: 20px; margin-bottom: 10px; font-weight: 600;">$1</h3>');
    html = html.replace(/^# (.*?)$/gm, '<h2 style="color: var(--text-primary); margin-top: 24px; margin-bottom: 12px; font-weight: 700;">$1</h2>');
    
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong style="color: var(--text-primary); font-weight: 600;">$1</strong>');
    
    html = html.replace(/^- (.*?)$/gm, '<li style="margin-bottom: 6px; line-height: 1.4;">$1</li>');
    html = html.replace(/((?:<li.*?>.*?<\/li>\s*)+)/g, '<ul style="padding-left: 20px; margin-bottom: 12px; color: var(--text-muted);">$1</ul>');

    const paragraphs = html.split(/\n\n+/);
    html = paragraphs.map(p => {
      p = p.trim();
      if (!p) return '';
      if (p.startsWith('<h') || p.startsWith('<ul') || p.startsWith('<ol') || p.startsWith('<li')) {
        return p;
      }
      return `<p style="margin-bottom: 12px; line-height: 1.5; color: var(--text-muted);">${p}</p>`;
    }).join('');

    return html;
  };



  const fetchResults = useCallback(async () => {
    try {
      const res = await fetch(`/api/session/${sessionId}`);
      if (!res.ok) {
        setLoading(false);
        return;
      }
      const data = await res.json();

      const state = data.state || {};
      const history = state.historical_quizzes || [];
      const latestQuiz = history[history.length - 1] || { score_pct: 0, per_question_results: [] };
      setQuizResult(latestQuiz);

      const report = state.latest_weakness_report || { weaknesses: [] };
      setWeaknesses(report.weaknesses || []);

      // Check plan status
      // We look at pending interrupts to see if study_plan_approval is waiting
      const events = data.events || [];
      const isPendingApproval = events.some(e => {
        const req = e.actions?.requested_inputs || {};
        return Object.keys(req).some(k => k.includes('study_plan'));
      });

      // Check if study_plan_deliver was executed (which means it's approved)
      const isApproved = events.some(e => e.node_name === 'study_plan_deliver');

      if (isApproved) {
        setPlanStatus('approved');
      } else if (isPendingApproval) {
        setPlanStatus('pending_approval');
      } else {
        setPlanStatus('pending_approval'); // default wait
      }

      // Extract quiz summary
      let summaryText = '';
      for (const ev of events) {
        const parts = ev.content?.parts || [];
        for (const part of parts) {
          if (part.text && part.text.includes("Quiz Completed!")) {
            summaryText = part.text;
            break;
          }
        }
        if (summaryText) break;
      }
      setQuizSummary(summaryText);

      setLoading(false);
    } catch (err) {
      console.error(err);
    }
  }, [sessionId]);

  useEffect(() => {
    fetchResults();
    const interval = setInterval(fetchResults, 8000); // Poll study plan approval every 8s
    return () => clearInterval(interval);
  }, [fetchResults]);



  // Confetti effect for 100% score or no weaknesses
  useEffect(() => {
    if (loading || !quizResult) return;
    
    const isPerfect = quizResult.score_pct === 100 || weaknesses.length === 0;
    if (!isPerfect) return;

    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    // Create particles
    const colors = ['#2DD4A4', '#4F8EF7', '#7C5CBF', '#F5A623'];
    for (let i = 0; i < 100; i++) {
      confeties.current.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height - canvas.height,
        r: Math.random() * 6 + 4,
        d: Math.random() * canvas.height,
        color: colors[Math.floor(Math.random() * colors.length)],
        tilt: Math.random() * 10 - 5,
        tiltAngleIncremental: Math.random() * 0.07 + 0.02,
        tiltAngle: 0
      });
    }

    let animationFrame;
    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      let active = false;

      confeties.current.forEach((p) => {
        p.tiltAngle += p.tiltAngleIncremental;
        p.y += (Math.cos(p.d) + 3 + p.r / 2) / 2;
        p.x += Math.sin(p.tiltAngle);
        p.tilt = Math.sin(p.tiltAngle - p.r/2) * 15;

        if (p.y < canvas.height) active = true;

        ctx.beginPath();
        ctx.lineWidth = p.r;
        ctx.strokeStyle = p.color;
        ctx.moveTo(p.x + p.tilt + p.r/2, p.y);
        ctx.lineTo(p.x + p.tilt, p.y + p.tilt + p.r/2);
        ctx.stroke();
      });

      if (active) {
        animationFrame = requestAnimationFrame(draw);
      } else {
        canvas.remove();
      }
    };

    draw();

    return () => cancelAnimationFrame(animationFrame);
  }, [loading, quizResult, weaknesses]);

  if (loading || !quizResult) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)', position: 'relative', display: 'flex', minHeight: '100vh', height: 'auto', justifyContent: 'center', alignItems: 'center', width: '100%' }}>
        <span className="spinner-sweep" style={{ width: '40px', height: '40px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
      </div>
    );
  }

  const correctCount = quizResult.per_question_results.filter(r => r.is_correct).length;
  const totalCount = quizResult.per_question_results.length || 5;
  const scorePct = quizResult.score_pct;

  // Determine key color based on score %
  const scoreColor = scorePct >= 80 ? 'var(--accent-green)' : scorePct >= 50 ? 'var(--accent-amber)' : 'var(--accent-red)';
  
  // Calculate SVG stroke offset: circumference is 2 * pi * r = 2 * 3.14 * 85 = 533.8
  const radius = 85;
  const strokeDasharray = 2 * Math.PI * radius;
  const strokeDashoffset = strokeDasharray - (scorePct / 100) * strokeDasharray;

  const flaggedQuestions = quizResult.per_question_results.filter(r => !r.is_correct);

  return (
    <div className="canvas-viewport" style={{ position: 'relative', display: 'block', minHeight: '100vh', height: 'auto', overflowY: 'auto', width: '100%' }}>
      
      {/* Canvas for confetti */}
      <canvas ref={canvasRef} style={{ position: 'absolute', top: 0, left: 0, pointerEvents: 'none', zIndex: 10 }} />

      {/* Ripple Ambient Background */}
      <div className="ripple-bg" style={{ color: scoreColor }}>
        <div className="ripple-circle"></div>
      </div>

      <div style={{
        display: 'flex',
        gap: 'clamp(12px, 3vw, 24px)',
        justifyContent: 'center',
        alignItems: 'flex-start',
        flexWrap: 'wrap',
        zIndex: 1,
        width: '100%',
        maxWidth: 'clamp(320px, 95vw, 920px)',
        margin: '0 auto',
        padding: 'clamp(30px, 8vw, 80px) 24px 120px 24px'
      }}>
        
        {/* LEFT CARD - Score */}
        <div className="glass-card" style={{ flex: '1 1 clamp(280px, 45%, 440px)', maxWidth: '440px', padding: 'clamp(20px, 4vw, 32px)', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          
          <div style={{ position: 'relative', width: '200px', height: '200px', marginBottom: '24px' }}>
            <svg width="200" height="200" viewBox="0 0 200 200" transform="rotate(-90)">
              {/* Back Circle */}
              <circle 
                cx="100" 
                cy="100" 
                r={radius} 
                fill="transparent" 
                stroke="rgba(0,0,0,0.03)" 
                strokeWidth="12" 
              />
              {/* Animated Progress Ring */}
              <circle 
                cx="100" 
                cy="100" 
                r={radius} 
                fill="transparent" 
                stroke={scoreColor} 
                strokeWidth="12"
                strokeDasharray={strokeDasharray}
                strokeDashoffset={strokeDasharray} // start at full offset
                strokeLinecap="round"
                style={{
                  animation: 'drawRing 1.2s ease-out forwards'
                }}
              />
            </svg>
            <div className="font-mono" style={{
              position: 'absolute',
              top: '50%',
              left: '50%',
              transform: 'translate(-50%, -50%)',
              fontSize: 'clamp(36px, 6vw, 48px)',
              fontWeight: 700,
              color: 'var(--text-primary)'
            }}>
              {Math.round(scorePct)}%
            </div>
          </div>

          <div style={{ textAlign: 'center', marginBottom: '32px' }}>
            <p style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)' }}>
              You answered <span className="font-mono" style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{correctCount}</span> of <span className="font-mono" style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{totalCount}</span> correctly
            </p>
          </div>

          {/* Flagged questions accordion */}
          {flaggedQuestions.length > 0 && (
            <div style={{ width: '100%', borderTop: '1px solid var(--border)', paddingTop: '16px' }}>
              <div 
                onClick={() => setFlaggedOpen(!flaggedOpen)}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  cursor: 'pointer',
                  color: 'var(--text-primary)',
                  fontSize: 'var(--fs-body)',
                  fontWeight: 500
                }}
              >
                <span>Incorrect questions ({flaggedQuestions.length})</span>
                <span>{flaggedOpen ? '▲' : '▼'}</span>
              </div>

              {flaggedOpen && (
                <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {flaggedQuestions.map((q, idx) => (
                    <div 
                      key={idx} 
                      style={{
                        padding: '12px',
                        background: 'var(--bg-elevated)',
                        borderRadius: '12px',
                        fontSize: 'var(--fs-small)',
                        borderLeft: '2px solid var(--accent-red)'
                      }}
                    >
                      <div style={{ color: 'var(--text-primary)', marginBottom: '6px', fontWeight: 500 }}>
                        {q.question.length > 60 ? q.question.substring(0, 60) + '...' : q.question}
                      </div>
                      <div style={{ color: 'var(--accent-green)' }}>
                        ✓ Correct: {q.correct_answer}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* RIGHT CARD - Where to Focus */}
        <div className="glass-card" style={{ flex: '1 1 clamp(280px, 45%, 440px)', maxWidth: '440px', padding: 'clamp(20px, 4vw, 32px)', display: 'flex', flexDirection: 'column' }}>
          
          <div style={{
            fontFamily: 'var(--font-display)',
            fontWeight: 600,
            fontSize: 'var(--fs-body)',
            color: 'var(--text-primary)',
            marginBottom: '20px'
          }}>
            Focus areas
          </div>

          {/* Weaknesses lists */}
          <div style={{ flex: 1, marginBottom: '32px' }}>
            {weaknesses.length === 0 ? (
              <div style={{ color: 'var(--accent-green)', display: 'flex', alignItems: 'center', gap: '8px', fontSize: 'var(--fs-body)' }}>
                <span>✨</span> No focus areas — strong performance.
              </div>
            ) : (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
                {weaknesses.map((w, idx) => {
                  let badgeBg = 'rgba(217, 119, 6, 0.1)';
                  let badgeBorder = '1px solid var(--accent-core)';
                  let badgeText = 'var(--accent-core)';
                  
                  if (w.priority === 'high') {
                    badgeBg = 'rgba(239, 68, 68, 0.12)';
                    badgeBorder = '1px solid var(--accent-red)';
                    badgeText = 'var(--accent-red)';
                  } else if (w.priority === 'medium') {
                    badgeBg = 'rgba(245, 158, 11, 0.12)';
                    badgeBorder = '1px solid var(--accent-amber)';
                    badgeText = 'var(--accent-amber)';
                  }

                  const isExpanded = expandedWeakness === idx;

                  return (
                    <div key={idx} style={{ width: '100%' }}>
                      <div 
                        onClick={() => setExpandedWeakness(isExpanded ? null : idx)}
                        style={{
                          background: badgeBg,
                          border: badgeBorder,
                          color: badgeText,
                          borderRadius: '16px',
                          padding: '10px 16px',
                          fontSize: 'var(--fs-body)',
                          cursor: 'pointer',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          transition: 'all var(--transition-state)'
                        }}
                      >
                        <span style={{ fontWeight: 500 }}>{w.topic}</span>
                        <span className="font-mono" style={{ fontSize: 'var(--fs-small)', opacity: 0.8 }}>
                          {w.priority} priority
                        </span>
                      </div>

                      {/* Expandable detail block */}
                      {isExpanded && (
                        <div style={{
                          padding: '12px 16px',
                          borderLeft: `1px solid ${badgeText}`,
                          background: 'rgba(0,0,0,0.02)',
                          borderBottomLeftRadius: '12px',
                          borderBottomRightRadius: '12px',
                          fontSize: 'var(--fs-small)',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '6px',
                          animation: 'slideDown 200ms ease-out'
                        }}>
                          <div>Subtopic: <span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{w.topic}</span></div>
                          <div>Your Score: <span className="font-mono" style={{ color: scoreColor }}>{Math.round(w.score)}%</span></div>
                          <div>Target Score: <span className="font-mono" style={{ color: 'var(--accent-green)' }}>60%</span></div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Study Plan Status Block */}
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: '24px' }}>
            {planStatus === 'pending_approval' ? (
              <div 
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '12px',
                  padding: '16px',
                  background: 'rgba(245, 158, 11, 0.05)',
                  borderLeft: '3px solid var(--accent-amber)',
                  borderRadius: '12px'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span className="spinner-sweep" style={{ width: '12px', height: '12px', border: '2px solid var(--accent-amber)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
                  <span style={{ color: 'var(--accent-amber)', fontSize: 'var(--fs-body)', fontWeight: 500 }}>Awaiting approval</span>
                </div>
                <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4' }}>
                  Study plan is awaiting parent or teacher review. We will notify you once approved.
                </p>
              </div>
            ) : (
              <div 
                onClick={() => navigate(`/quiz/${sessionId}/plan`)}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '16px',
                  background: 'rgba(45, 212, 164, 0.08)',
                  borderLeft: '3px solid var(--accent-green)',
                  borderRadius: '12px',
                  cursor: 'pointer',
                  transition: 'background var(--transition-state)'
                }}
                onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(45, 212, 164, 0.12)'}
                onMouseLeave={(e) => e.currentTarget.style.background = 'rgba(45, 212, 164, 0.08)'}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  <span style={{ color: 'var(--accent-green)', fontSize: 'var(--fs-body)', fontWeight: 600 }}>Plan ready →</span>
                  <span style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>Click here to view your study roadmap</span>
                </div>
                <span style={{ color: 'var(--accent-green)', fontSize: 'var(--fs-subtitle)' }}>›</span>
              </div>
            )}
          </div>
        </div>

      </div>

      <style>{`
        @keyframes drawRing {
          to { stroke-dashoffset: ${strokeDashoffset}; }
        }
        @keyframes slideDown {
          from { opacity: 0; max-height: 0px; }
          to { opacity: 1; max-height: 100px; }
        }
      `}</style>
    </div>
  );
}
