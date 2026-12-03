import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Sessions({ onStartQuizClick }) {
  const [sessions, setSessions] = useState([]);
  const [filter, setFilter] = useState('All');
  const [expandedId, setExpandedId] = useState(null);
  const [loading, setLoading] = useState(true);
  
  const navigate = useNavigate();

  const fetchSessions = async () => {
    try {
      const res = await fetch('/api/sessions');
      if (!res.ok) return;
      const data = await res.json();
      setSessions(data);
      setLoading(false);
    } catch (err) {
      console.error(err);
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSessions();
  }, []);

  const handleCardClick = (sId) => {
    setExpandedId(expandedId === sId ? null : sId);
  };

  const getStatusText = (session) => {
    const events = session.events || [];
    
    // Check if security escalation is pending
    const hasSecurityEscalation = events.some(e => {
      const req = e.actions?.requested_inputs || {};
      return Object.keys(req).some(k => k.includes('security'));
    });
    if (hasSecurityEscalation) return 'Flagged';

    // Check if study plan approval is pending
    const hasPlanApproval = events.some(e => {
      const req = e.actions?.requested_inputs || {};
      return Object.keys(req).some(k => k.includes('study_plan'));
    });
    if (hasPlanApproval) return 'Pending';

    // If study plan was delivered
    const isApproved = events.some(e => e.node_name === 'study_plan_deliver');
    if (isApproved) return 'Completed';

    return 'Pending'; // default
  };

  // Filter logic
  const filteredSessions = sessions.filter(s => {
    const status = getStatusText(s);
    if (filter === 'All') return true;
    return status === filter;
  });

  if (loading) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <span className="spinner-sweep" style={{ width: '40px', height: '40px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
      </div>
    );
  }

  return (
    <div className="canvas-viewport" style={{ position: 'relative', overflowY: 'auto', display: 'block' }}>
      <div className="dot-grid-bg"></div>

      <div style={{
        width: '100%',
        maxWidth: 'var(--container-max-width)',
        margin: '0 auto',
        padding: 'clamp(30px, 8vw, 80px) 24px 120px 24px',
        zIndex: 1,
        position: 'relative'
      }}>
        
        {/* Page Label */}
        <div style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 600,
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          letterSpacing: '0.12em',
          textTransform: 'uppercase',
          textAlign: 'center',
          marginBottom: '32px'
        }}>
          History
        </div>

        {/* Filter Row */}
        <div style={{ display: 'flex', gap: '12px', justifyContent: 'center', marginBottom: '40px', flexWrap: 'wrap' }}>
          {['All', 'Completed', 'Pending', 'Flagged'].map((btn) => {
            const isActive = filter === btn;
            return (
              <button
                key={btn}
                onClick={() => { setFilter(btn); setExpandedId(null); }}
                style={{
                  padding: '8px 20px',
                  borderRadius: '9999px',
                  border: '1px solid var(--accent-core)',
                  background: isActive ? 'var(--accent-core)' : 'transparent',
                  color: isActive ? '#ffffff' : 'var(--accent-core)',
                  fontFamily: 'var(--font-display)',
                  fontWeight: 600,
                  fontSize: 'var(--fs-small)',
                  cursor: 'pointer',
                  transition: 'all var(--transition-state)'
                }}
              >
                {btn}
              </button>
            );
          })}
        </div>

        {/* Session List */}
        {filteredSessions.length === 0 ? (
          <div style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            textAlign: 'center',
            marginTop: '60px'
          }}>
            {/* Minimal unfilled circle SVG with dashed border */}
            <svg width="80" height="80" viewBox="0 0 100 100" style={{ opacity: 0.3, marginBottom: '24px' }}>
              <circle cx="50" cy="50" r="40" stroke="var(--text-muted)" strokeWidth="2" strokeDasharray="6,6" fill="none" />
            </svg>
            <h3 style={{
              fontFamily: 'var(--font-display)',
              fontWeight: 300,
              fontSize: 'var(--fs-title)',
              color: 'var(--text-muted)',
              marginBottom: '32px'
            }}>
              No sessions yet.
            </h3>
            
            {/* Start Quiz Card CTA */}
            <div 
              className="glass-card glass-card-hover"
              onClick={() => onStartQuizClick()}
              style={{
                width: 'var(--card-width)',
                padding: 'clamp(16px, 3vw, 24px)',
                textAlign: 'left',
                cursor: 'pointer',
                borderLeft: '2px solid var(--accent-core)'
              }}
            >
              <h3 style={{
                fontFamily: 'var(--font-display)',
                fontWeight: 600,
                fontSize: 'var(--fs-subtitle)',
                color: 'var(--text-primary)',
                marginBottom: '8px'
              }}>
                Start a Quiz →
              </h3>
              <p style={{
                fontSize: 'var(--fs-small)',
                color: 'var(--text-muted)',
                lineHeight: '1.4'
              }}>
                Summon the command menu to customize and start a diagnostic quiz session.
              </p>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {filteredSessions.map((s) => {
              const status = getStatusText(s);
              const state = s.state || {};
              const isExpanded = expandedId === s.id;
              
              // Date
              const dateStr = s.last_update_time 
                ? new Date(s.last_update_time).toLocaleDateString()
                : 'Recent';

              // Topic
              const topic = state.topic || 'General study';
              
              // Score pct
              const history = state.historical_quizzes || [];
              const latestQuiz = history[history.length - 1] || {};
              const scorePct = latestQuiz.score_pct || 0;
              const hasScore = history.length > 0;

              // Arc stroke colors
              const scoreColor = scorePct >= 80 ? 'var(--accent-green)' : scorePct >= 50 ? 'var(--accent-amber)' : 'var(--accent-red)';
              const radius = 15;
              const circumference = 2 * Math.PI * radius;
              const strokeOffset = circumference - (scorePct / 100) * circumference;

              // Status chip styles
              let statusBg = 'rgba(217, 119, 6, 0.1)';
              let statusText = 'var(--accent-core)';
              if (status === 'Completed') {
                statusBg = 'rgba(45, 212, 164, 0.1)';
                statusText = 'var(--accent-green)';
              } else if (status === 'Flagged') {
                statusBg = 'rgba(247, 85, 107, 0.1)';
                statusText = 'var(--accent-red)';
              } else if (status === 'Pending') {
                statusBg = 'rgba(245, 158, 11, 0.1)';
                statusText = 'var(--accent-amber)';
              }

              return (
                <div key={s.id} style={{ display: 'flex', flexDirection: 'column' }}>
                  
                  {/* Session Header Card Row */}
                  <div 
                    className="glass-card"
                    onClick={() => handleCardClick(s.id)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: 'clamp(12px, 2vw, 20px) clamp(16px, 3vw, 24px)',
                      cursor: 'pointer',
                      background: isExpanded ? 'rgba(255, 255, 255, 0.95)' : 'rgba(255, 255, 255, 0.85)',
                      borderBottomLeftRadius: isExpanded ? 0 : '24px',
                      borderBottomRightRadius: isExpanded ? 0 : '24px',
                      transition: 'all var(--transition-state)'
                    }}
                  >
                    {/* Left: Date + Topic */}
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                      <span className="font-mono" style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>
                        {dateStr}
                      </span>
                      <span style={{ fontFamily: 'var(--font-display)', fontWeight: 500, fontSize: 'var(--fs-body)', color: 'var(--text-primary)' }}>
                        {topic}
                      </span>
                    </div>

                    {/* Center: Score ring (arc only) */}
                    <div style={{ width: '40px', height: '40px', position: 'relative' }}>
                      {hasScore ? (
                        <svg width="40" height="40" viewBox="0 0 40 40" transform="rotate(-90)">
                          <circle cx="20" cy="20" r={radius} fill="transparent" stroke="rgba(0,0,0,0.03)" strokeWidth="4" />
                          <circle 
                            cx="20" 
                            cy="20" 
                            r={radius} 
                            fill="transparent" 
                            stroke={scoreColor} 
                            strokeWidth="4"
                            strokeDasharray={circumference}
                            strokeDashoffset={strokeOffset}
                            strokeLinecap="round"
                          />
                        </svg>
                      ) : (
                        <span style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', display: 'block', textAlign: 'center', lineHeight: '40px' }}>−</span>
                      )}
                    </div>

                    {/* Right: Status chip + Chevron */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                      <span style={{
                        background: statusBg,
                        color: statusText,
                        padding: '4px 10px',
                        borderRadius: '9999px',
                        fontSize: 'var(--fs-small)',
                        fontWeight: 500
                      }}>
                        {status}
                      </span>
                      <span style={{ color: 'var(--text-muted)', fontSize: '20px' }}>
                        {isExpanded ? '⌃' : '›'}
                      </span>
                    </div>
                  </div>

                  {/* Expanded Detail Block */}
                  {isExpanded && (
                    <div 
                      className="glass-card"
                      style={{
                        padding: 'clamp(16px, 3vw, 24px)',
                        background: 'rgba(0, 0, 0, 0.02)',
                        borderTop: 'none',
                        borderTopLeftRadius: 0,
                        borderTopRightRadius: 0,
                        fontSize: 'var(--fs-body)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '16px',
                        animation: 'expandDown var(--transition-state) forwards'
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px' }}>
                        <div>
                          <div style={{ color: 'var(--text-muted)', marginBottom: '4px' }}>Quiz Score</div>
                          <div className="font-mono" style={{ fontSize: 'var(--fs-body)', fontWeight: 'bold', color: 'var(--text-primary)' }}>
                            {hasScore ? `${Math.round(scorePct)}%` : 'No score yet'}
                          </div>
                        </div>

                        <div>
                          <div style={{ color: 'var(--text-muted)', marginBottom: '4px' }}>Plan Status</div>
                          <div style={{ fontSize: 'var(--fs-body)', fontWeight: 500, color: statusText }}>
                            {status === 'Completed' ? 'Approved & Active' : 'Awaiting Review'}
                          </div>
                        </div>
                      </div>

                      {/* Weaknesses chips */}
                      {state.latest_weakness_report?.weaknesses?.length > 0 && (
                        <div>
                          <div style={{ color: 'var(--text-muted)', marginBottom: '8px' }}>Top weaknesses</div>
                          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                            {state.latest_weakness_report.weaknesses.slice(0, 2).map((w, wIdx) => (
                              <span key={wIdx} style={{
                                background: 'rgba(239, 68, 68, 0.08)',
                                border: '1px solid var(--accent-red)',
                                borderRadius: '6px',
                                padding: '3px 8px',
                                fontSize: 'var(--fs-small)',
                                color: 'var(--accent-red)'
                              }}>
                                {w.topic}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Link Action bottom */}
                      <div style={{ display: 'flex', justifyContent: 'flex-end', borderTop: '1px solid var(--border)', paddingTop: '16px' }}>
                        {status === 'Completed' ? (
                          <button 
                            onClick={() => navigate(`/quiz/${s.id}/plan`)}
                            style={{ background: 'transparent', border: 'none', color: 'var(--accent-core)', fontSize: 'var(--fs-body)', fontWeight: 500, cursor: 'pointer' }}
                          >
                            View plan →
                          </button>
                        ) : (
                          <button 
                            onClick={() => navigate(`/quiz/${s.id}`)}
                            style={{ background: 'transparent', border: 'none', color: 'var(--accent-core)', fontSize: 'var(--fs-body)', fontWeight: 500, cursor: 'pointer' }}
                          >
                            Resume →
                          </button>
                        )}
                      </div>

                    </div>
                  )}

                </div>
              );
            })}
          </div>
        )}

      </div>

      <style>{`
        @keyframes expandDown {
          from { opacity: 0; transform: translateY(-5px); }
          to { opacity: 1; transform: translateY(0); }
        }
      `}</style>
    </div>
  );
}
