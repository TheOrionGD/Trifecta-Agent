import React, { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';

/* ── CSS injected once for the conic-gradient spinner ── */
const EXPORT_STYLES = `
@keyframes export-spin {
  to { --export-angle: 360deg; }
}
@property --export-angle {
  syntax: '<angle>';
  inherits: false;
  initial-value: 0deg;
}
.export-btn-spinning {
  position: relative;
  pointer-events: none;
}
.export-btn-spinning::before {
  content: '';
  position: absolute;
  inset: -2px;
  border-radius: 9999px;
  background: conic-gradient(
    from var(--export-angle),
    transparent 0%,
    var(--accent-core, #4F8EF7) 30%,
    transparent 60%
  );
  animation: export-spin 1s linear infinite;
  z-index: -1;
}
.export-btn-spinning::after {
  content: '';
  position: absolute;
  inset: 1px;
  border-radius: 9999px;
  background: transparent;
  z-index: -1;
}
`;

function useInjectStyles(css) {
  useEffect(() => {
    const id = 'export-btn-styles';
    if (!document.getElementById(id)) {
      const tag = document.createElement('style');
      tag.id = id;
      tag.textContent = css;
      document.head.appendChild(tag);
    }
  }, []);
}

/* ── Toast component ── */
function Toast({ message, type, onDone }) {
  useEffect(() => {
    const t = setTimeout(onDone, 3000);
    return () => clearTimeout(t);
  }, [onDone]);

  const bg  = type === 'success' ? '#2DD4A4' : '#F7556B';
  const txt = '#ffffff';

  return (
    <div style={{
      position: 'fixed', bottom: '24px', right: '24px',
      background: bg, color: txt,
      padding: '12px 20px', borderRadius: '10px',
      fontFamily: 'var(--font-body)', fontSize: '14px', fontWeight: 500,
      boxShadow: '0 8px 24px rgba(0,0,0,0.18)',
      zIndex: 9999,
      animation: 'fadeInUp 0.25s ease',
    }}>
      {message}
    </div>
  );
}

export default function StudyPlan() {
  const { sessionId } = useParams();
  useInjectStyles(EXPORT_STYLES);

  const [loading, setLoading] = useState(true);
  const [plan, setPlan] = useState(null);
  const [doneDays, setDoneDays] = useState({});
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useState(null); // { message, type }
  const [dateStr, setDateStr] = useState('');

  const showToast = (message, type) => {
    setToast({ message, type });
  };

  useEffect(() => {
    fetch(`/api/session/${sessionId}`)
      .then(res => res.ok ? res.json() : null)
      .then(data => {
        if (!data) return;
        
        // Find study plan from events
        let studyPlan = null;
        const events = data.events || [];
        
        // Walk backwards to find output containing study plan days
        for (let i = events.length - 1; i >= 0; i--) {
          const ev = events[i];
          if (ev.output && ev.output.days) {
            studyPlan = ev.output;
            break;
          }
        }

        // Fallback: Check if there's any state payload
        if (!studyPlan && data.state && data.state.latest_study_plan) {
          studyPlan = data.state.latest_study_plan;
        }

        setPlan(studyPlan);
        
        // Format creation date
        if (data.last_update_time) {
          setDateStr(new Date(data.last_update_time).toLocaleDateString());
        } else {
          setDateStr(new Date().toLocaleDateString());
        }

        setLoading(false);
      })
      .catch(err => {
        console.error(err);
        setLoading(false);
      });
  }, [sessionId]);

  const toggleDayDone = (dayNumber) => {
    setDoneDays(prev => ({
      ...prev,
      [dayNumber]: !prev[dayNumber]
    }));
  };

  const handleExportPDF = async () => {
    setExporting(true);
    try {
      const response = await fetch(
        `/api/export/pdf/${sessionId}`, { method: 'POST' }
      );
      if (!response.ok) throw new Error(`Export failed (${response.status})`);

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `study-plan-${sessionId.slice(0, 8)}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      showToast('PDF downloaded ✓', 'success');
    } catch (err) {
      console.error(err);
      showToast('Export failed — try again', 'error');
    } finally {
      setExporting(false);
    }
  };

  if (loading) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <span className="spinner-sweep" style={{ width: '40px', height: '40px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
      </div>
    );
  }

  if (!plan || !plan.days) {
    return (
      <div className="canvas-viewport" style={{ background: 'var(--bg-void)' }}>
        <div style={{ color: 'var(--text-muted)' }}>Study plan not approved yet.</div>
      </div>
    );
  }

  const completedCount = Object.values(doneDays).filter(Boolean).length;
  const progressPct = (completedCount / plan.days.length) * 100;

  return (
    <>
    <div className="canvas-viewport" style={{ background: 'var(--bg-void)', position: 'relative', display: 'block', overflowY: 'auto' }}>
      
      {/* Centered Scrollable Timeline Layout */}
      <div style={{
        width: '100%',
        maxWidth: 'var(--container-max-width)',
        margin: '0 auto',
        padding: 'clamp(30px, 8vw, 80px) 24px 120px 24px',
        position: 'relative'
      }}>
        
        {/* Title */}
        <h1 style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 300,
          fontSize: 'var(--fs-title)',
          color: 'var(--text-primary)',
          marginBottom: '8px'
        }}>
          Your 7-day plan
        </h1>
        <p style={{
          fontFamily: 'var(--font-body)',
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          marginBottom: '24px'
        }}>
          Generated from your quiz results on {dateStr}
        </p>

        {/* Progress Bar */}
        <div style={{
          width: '100%',
          height: '4px',
          background: 'rgba(0,0,0,0.05)',
          borderRadius: '2px',
          marginBottom: 'clamp(20px, 5vw, 48px)',
          overflow: 'hidden'
        }}>
          <div style={{
            width: `${progressPct}%`,
            height: '100%',
            background: 'var(--accent-green)',
            transition: 'width 300ms ease-out'
          }}></div>
        </div>

        {/* Timeline wrapper */}
        <div style={{ position: 'relative' }}>
          
          {/* Vertical Timeline Line */}
          <div style={{
            position: 'absolute',
            top: '18px',
            bottom: '18px',
            left: '18px',
            width: '1px',
            background: 'var(--border)',
            zIndex: 0
          }}></div>

          {/* Days */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'clamp(20px, 4vw, 32px)', zIndex: 1, position: 'relative' }}>
            {plan.days.map((day) => {
              const isDone = !!doneDays[day.day];
              return (
                <div 
                  key={day.day} 
                  style={{
                    display: 'flex',
                    gap: 'clamp(12px, 3vw, 24px)',
                    alignItems: 'flex-start'
                  }}
                >
                  
                  {/* Day Badge circle overlapping timeline */}
                  <div 
                    onClick={() => toggleDayDone(day.day)}
                    style={{
                      width: '36px',
                      height: '36px',
                      borderRadius: '50%',
                      background: isDone ? 'var(--accent-green)' : 'var(--accent-core)',
                      color: '#ffffff',
                      display: 'flex',
                      justifyContent: 'center',
                      alignItems: 'center',
                      cursor: 'pointer',
                      zIndex: 2,
                      flexShrink: 0,
                      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.05)',
                      transition: 'background 300ms ease-out'
                    }}
                  >
                    <span className="font-mono" style={{ fontSize: 'var(--fs-small)', fontWeight: 'bold' }}>
                      D{day.day}
                    </span>
                  </div>

                  {/* Day Card */}
                  <div 
                    className="glass-card"
                    style={{
                      flex: 1,
                      padding: 'clamp(16px, 3vw, 24px)',
                      opacity: isDone ? 0.6 : 1,
                      transition: 'opacity 300ms ease-out',
                      position: 'relative'
                    }}
                  >
                    
                    {/* Header */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px', marginBottom: '8px' }}>
                      <h3 style={{
                        fontFamily: 'var(--font-display)',
                        fontWeight: 600,
                        fontSize: 'var(--fs-body)',
                        color: 'var(--text-primary)',
                        textDecoration: isDone ? 'line-through' : 'none',
                        transition: 'text-decoration 300ms ease-out'
                      }}>
                        {day.focus_topic}
                      </h3>
                      
                      {/* Duration chip */}
                      <span style={{
                        fontSize: 'var(--fs-small)',
                        fontFamily: 'var(--font-mono)',
                        border: '1px solid var(--accent-violet)',
                        color: 'var(--accent-violet)',
                        padding: '2px 8px',
                        borderRadius: '9999px',
                        fontWeight: 500
                      }}>
                        {day.estimated_duration_minutes || day.duration} min
                      </span>
                    </div>

                    {/* Objective */}
                    <p style={{
                      fontSize: 'var(--fs-body)',
                      color: 'var(--text-muted)',
                      lineHeight: '1.4',
                      marginBottom: '16px'
                    }}>
                      {day.learning_objective || day.objective}
                    </p>

                    {/* Resources */}
                    {day.suggested_resources && day.suggested_resources.length > 0 && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginBottom: '24px' }}>
                        {day.suggested_resources.map((res, rIdx) => (
                          <a 
                            key={rIdx}
                            href={res.startsWith('http') ? res : `https://${res}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{
                              fontSize: 'var(--fs-body)',
                              color: 'var(--accent-core)',
                              textDecoration: 'none',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              width: 'fit-content'
                            }}
                            onMouseEnter={(e) => e.currentTarget.style.textDecoration = 'underline'}
                            onMouseLeave={(e) => e.currentTarget.style.textDecoration = 'none'}
                          >
                            <span>{res}</span>
                            <span style={{ fontSize: 'var(--fs-small)' }}>↗</span>
                          </a>
                        ))}
                      </div>
                    )}

                    {/* Checkbox toggle at bottom right */}
                    <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                      <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>
                        <input 
                          type="checkbox"
                          checked={isDone}
                          onChange={() => toggleDayDone(day.day)}
                          style={{
                            cursor: 'pointer',
                            accentColor: 'var(--accent-green)'
                          }}
                        />
                        Mark done
                      </label>
                    </div>

                  </div>
                </div>
              );
            })}
          </div>

        </div>

        {/* Export Plan Button */}
        <div style={{ marginTop: '48px', display: 'flex', justifyContent: 'center' }}>
          <button
            id="export-plan-btn"
            onClick={handleExportPDF}
            disabled={exporting}
            className={exporting ? 'export-btn-spinning' : ''}
            style={{
              padding: '12px 28px',
              borderRadius: '9999px',
              border: `1px solid ${exporting ? 'transparent' : 'var(--accent-core)'}`,
              background: 'transparent',
              color: 'var(--accent-core)',
              fontFamily: 'var(--font-display)',
              fontWeight: 600,
              fontSize: 'var(--fs-body)',
              cursor: exporting ? 'default' : 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '10px',
              transition: 'background var(--transition-state)',
              userSelect: 'none',
            }}
            onMouseEnter={(e) => { if (!exporting) e.currentTarget.style.background = 'rgba(79, 142, 247, 0.08)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; }}
          >
            {exporting ? (
              <>
                {/* Dot pulse while generating — text stays visible */}
                <span style={{
                  width: '8px', height: '8px', borderRadius: '50%',
                  background: 'var(--accent-core)',
                  display: 'inline-block',
                  animation: 'pulse 1s ease-in-out infinite',
                }}/>
                Generating…
              </>
            ) : (
              <>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>
                </svg>
                Export plan
              </>
            )}
          </button>
        </div>

      </div>
    </div>

    {/* Toast portal */}
    {toast && (
      <Toast
        message={toast.message}
        type={toast.type}
        onDone={() => setToast(null)}
      />
    )}
    </>
  );
}
