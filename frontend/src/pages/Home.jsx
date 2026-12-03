import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Home({ onStartQuizClick }) {
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    documents: 0,
    topics: 0,
    sessions: 0
  });

  // Fetch some real/mock data counts for dynamic feel
  useEffect(() => {
    Promise.all([
      fetch('/api/document/topics').then(r => r.ok ? r.json() : null),
      fetch('/api/sessions').then(r => r.ok ? r.json() : null)
    ]).then(([topicsData, sessionsData]) => {
      setStats({
        documents: topicsData?.topics?.length ? Math.ceil(topicsData.topics.length / 2) : 2,
        topics: topicsData?.topics?.length || 4,
        sessions: sessionsData?.sessions?.length || 6
      });
    }).catch(() => {
      // Fallback defaults
      setStats({ documents: 3, topics: 5, sessions: 8 });
    });
  }, []);

  // Scroll-reveal hook
  const useReveal = () => {
    const ref = useRef(null);
    useEffect(() => {
      const el = ref.current;
      if (!el) return;
      const observer = new IntersectionObserver(
        ([entry]) => {
          if (entry.isIntersecting) {
            el.classList.add('reveal-visible');
            observer.unobserve(el);
          }
        },
        { threshold: 0.08, rootMargin: '0px 0px -40px 0px' }
      );
      observer.observe(el);
      return () => observer.disconnect();
    }, []);
    return ref;
  };

  const revealHero = useReveal();
  const revealStats = useReveal();
  const revealPillars = useReveal();
  const revealTimeline = useReveal();

  return (
    <div className="canvas-viewport" style={{ position: 'relative', display: 'block', minHeight: '100vh', height: 'auto', overflowY: 'auto', width: '100%' }}>
      <div className="dot-grid-bg"></div>

      {/* Ambient Radial Glow Blooms */}
      <div className="radial-bloom-bg"></div>
      
      {/* Drifting neural mesh ambient background */}
      <svg className="neural-mesh-bg" viewBox="0 0 800 600" xmlns="http://www.w3.org/2000/svg">
        <g stroke="var(--accent-core)" strokeWidth="1.2" fill="var(--accent-core)">
          <line x1="100" y1="150" x2="300" y2="100" opacity="0.25"/>
          <line x1="300" y1="100" x2="450" y2="250" opacity="0.25"/>
          <line x1="450" y1="250" x2="250" y2="400" opacity="0.25"/>
          <line x1="250" y1="400" x2="100" y2="150" opacity="0.25"/>
          <line x1="300" y1="100" x2="600" y2="150" opacity="0.25"/>
          <line x1="600" y1="150" x2="700" y2="350" opacity="0.25"/>
          <line x1="700" y1="350" x2="450" y2="250" opacity="0.25"/>
          <line x1="250" y1="400" x2="400" y2="500" opacity="0.25"/>
          <line x1="400" y1="500" x2="650" y2="450" opacity="0.25"/>
          <line x1="650" y1="450" x2="700" y2="350" opacity="0.25"/>
          
          <circle cx="100" cy="150" r="5" />
          <circle cx="300" cy="100" r="6" />
          <circle cx="450" cy="250" r="7" />
          <circle cx="250" cy="400" r="5" />
          <circle cx="600" cy="150" r="6" />
          <circle cx="700" cy="350" r="5" />
          <circle cx="400" cy="500" r="6" />
          <circle cx="650" cy="450" r="4" />
        </g>
      </svg>

      {/* Top Header Navbar */}
      <div style={{
        width: '100%',
        maxWidth: '1200px',
        margin: '0 auto',
        padding: '24px 40px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        position: 'relative',
        zIndex: 2
      }}>
        <div style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 700,
          fontSize: '18px',
          color: 'var(--text-primary)',
          letterSpacing: '-0.01em',
          display: 'flex',
          alignItems: 'center',
          gap: '8px'
        }}>
          <span>📐</span> Trifstudx Agent
        </div>

        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          <button 
            onClick={() => navigate('/upload')} 
            className="btn-pill btn-pill-ghost"
            style={{ padding: '8px 20px', fontSize: 'var(--fs-small)', cursor: 'pointer' }}
          >
            Ingest Materials
          </button>
          <button 
            onClick={() => navigate('/analysis')} 
            className="btn-pill btn-pill-ghost"
            style={{ padding: '8px 20px', fontSize: 'var(--fs-small)', cursor: 'pointer' }}
          >
            View Analysis
          </button>
        </div>
      </div>

      {/* MAIN CONTAINER */}
      <div style={{
        width: '100%',
        maxWidth: '1000px',
        margin: '0 auto',
        padding: '0 24px 100px 24px',
        zIndex: 1,
        position: 'relative'
      }}>
        
        {/* HERO SECTION */}
        <div ref={revealHero} className="reveal-section" style={{
          textAlign: 'center',
          padding: '60px 0 40px 0',
        }}>
          {/* Release Badge */}
          <div style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            background: 'rgba(217, 119, 6, 0.08)',
            border: '1px solid rgba(217, 119, 6, 0.2)',
            borderRadius: '999px',
            padding: '6px 14px',
            fontSize: '12px',
            fontWeight: 600,
            color: 'var(--accent-core)',
            marginBottom: '24px',
            fontFamily: 'var(--font-mono)'
          }}>
            <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: 'var(--accent-core)', display: 'inline-block' }}></span>
            Trifstudx Agent v2.1.7 Live
          </div>

          <h1 style={{
            fontFamily: 'var(--font-display)',
            fontWeight: 800,
            fontSize: 'var(--fs-hero)',
            color: 'var(--text-primary)',
            letterSpacing: '-0.03em',
            lineHeight: '1.05',
            marginBottom: '20px',
            maxWidth: '850px',
            marginLeft: 'auto',
            marginRight: 'auto'
          }}>
            Learn what you <br/>
            <span style={{ background: 'linear-gradient(90deg, var(--accent-core), var(--accent-violet))', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
              don't know.
            </span>
          </h1>

          <p style={{
            fontFamily: 'var(--font-body)',
            fontWeight: 400,
            fontSize: 'var(--fs-subtitle)',
            color: 'var(--text-muted)',
            marginBottom: '40px',
            lineHeight: '1.4',
            maxWidth: '620px',
            marginLeft: 'auto',
            marginRight: 'auto'
          }}>
            Ground your study sessions in actual source documents. Take adaptive diagnostic quizzes, isolate core knowledge gaps, and get dynamic, tailored roadmaps.
          </p>

          <div style={{ display: 'flex', gap: '16px', justifyContent: 'center', flexWrap: 'wrap', marginBottom: '60px' }}>
            <button 
              onClick={onStartQuizClick}
              className="btn-pill btn-pill-primary"
              style={{ padding: '14px 36px', fontSize: 'var(--fs-body)', cursor: 'pointer', boxShadow: '0 4px 14px rgba(217, 119, 6, 0.25)' }}
            >
              Start Diagnostic Quiz →
            </button>
            <button 
              onClick={() => navigate('/upload')}
              className="btn-pill btn-pill-ghost"
              style={{ padding: '14px 36px', fontSize: 'var(--fs-body)', cursor: 'pointer' }}
            >
              Upload Materials
            </button>
          </div>
        </div>

        {/* METRICS DASHBOARD BANNER */}
        <div ref={revealStats} className="glass-card reveal-section" style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '24px',
          padding: '24px 32px',
          borderRadius: '20px',
          marginBottom: '80px',
          textAlign: 'center'
        }}>
          <div>
            <span style={{ fontSize: 'var(--fs-title)', fontWeight: 800, color: 'var(--accent-core)', fontFamily: 'var(--font-display)' }}>
              {stats.documents}
            </span>
            <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginTop: '4px', fontWeight: 500 }}>
              Knowledge Stores
            </p>
          </div>
          <div style={{ borderLeft: '1px solid var(--border)', borderRight: '1px solid var(--border)' }}>
            <span style={{ fontSize: 'var(--fs-title)', fontWeight: 800, color: 'var(--accent-violet)', fontFamily: 'var(--font-display)' }}>
              {stats.topics}
            </span>
            <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginTop: '4px', fontWeight: 500 }}>
              Dynamic Topics
            </p>
          </div>
          <div>
            <span style={{ fontSize: 'var(--fs-title)', fontWeight: 800, color: 'var(--accent-green)', fontFamily: 'var(--font-display)' }}>
              {stats.sessions}
            </span>
            <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginTop: '4px', fontWeight: 500 }}>
              Completed Sessions
            </p>
          </div>
        </div>

        {/* CORE PILLARS SECTION */}
        <div ref={revealPillars} className="reveal-section" style={{ marginBottom: '80px' }}>
          <h2 style={{
            fontFamily: 'var(--font-display)',
            fontWeight: 700,
            fontSize: 'var(--fs-title)',
            color: 'var(--text-primary)',
            textAlign: 'center',
            marginBottom: '40px'
          }}>
            Engineered for Grounded Learning
          </h2>

          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
            gap: '24px'
          }}>
            {/* pillar 1 */}
            <div className="glass-card glass-card-hover" style={{ padding: '32px', borderLeft: '3px solid var(--accent-core)' }}>
              <div style={{ fontSize: '32px', marginBottom: '16px' }}>📂</div>
              <h3 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-subtitle)', color: 'var(--text-primary)', marginBottom: '10px' }}>
                Vector Ingestion
              </h3>
              <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.5' }}>
                Drop PDFs, Markdown, or raw notes. The agent chunks and stores them locally, generating a comprehensive thematic analysis of your materials using Groq LLM.
              </p>
            </div>

            {/* pillar 2 */}
            <div className="glass-card glass-card-hover" style={{ padding: '32px', borderLeft: '3px solid var(--accent-violet)' }}>
              <div style={{ fontSize: '32px', marginBottom: '16px' }}>⚡</div>
              <h3 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-subtitle)', color: 'var(--text-primary)', marginBottom: '10px' }}>
                Adaptive Diagnostics
              </h3>
              <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.5' }}>
                An active test runner checks your understanding dynamically. Questions scale to probe deep logical connections, separating surface memory from conceptual mastery.
              </p>
            </div>

            {/* pillar 3 */}
            <div className="glass-card glass-card-hover" style={{ padding: '32px', borderLeft: '3px solid var(--accent-green)' }}>
              <div style={{ fontSize: '32px', marginBottom: '16px' }}>🗺️</div>
              <h3 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-subtitle)', color: 'var(--text-primary)', marginBottom: '10px' }}>
                Personalized Plans
              </h3>
              <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.5' }}>
                Get an actionable study roadmap target-fitted to your specific failures. Focus strictly on weak points, backed by citation references to your original materials.
              </p>
            </div>
          </div>
        </div>

        {/* WORKFLOW TIMELINE */}
        <div ref={revealTimeline} className="reveal-section" style={{ marginBottom: '80px' }}>
          <h2 style={{
            fontFamily: 'var(--font-display)',
            fontWeight: 700,
            fontSize: 'var(--fs-title)',
            color: 'var(--text-primary)',
            textAlign: 'center',
            marginBottom: '48px'
          }}>
            The Trifstudx Loop
          </h2>

          <div style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '32px',
            position: 'relative',
            paddingLeft: '32px'
          }}>
            {/* vertical connection bar */}
            <div style={{
              position: 'absolute',
              left: '7px',
              top: '16px',
              bottom: '16px',
              width: '2px',
              background: 'linear-gradient(to bottom, var(--accent-core), var(--accent-violet), var(--accent-green))'
            }}></div>

            {/* Step 1 */}
            <div style={{ display: 'flex', gap: '16px', position: 'relative' }}>
              <div style={{
                width: '16px',
                height: '16px',
                borderRadius: '50%',
                background: 'var(--accent-core)',
                position: 'absolute',
                left: '-32px',
                top: '4px',
                boxShadow: '0 0 10px var(--accent-core)'
              }}></div>
              <div>
                <h4 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-body)', color: 'var(--text-primary)', marginBottom: '4px' }}>
                  1. Ingest Knowledge Sources
                </h4>
                <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4' }}>
                  Provide syllabus parameters, study notes, or textbooks to ground the quiz generation.
                </p>
              </div>
            </div>

            {/* Step 2 */}
            <div style={{ display: 'flex', gap: '16px', position: 'relative' }}>
              <div style={{
                width: '16px',
                height: '16px',
                borderRadius: '50%',
                background: 'var(--accent-violet)',
                position: 'absolute',
                left: '-32px',
                top: '4px',
                boxShadow: '0 0 10px var(--accent-violet)'
              }}></div>
              <div>
                <h4 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-body)', color: 'var(--text-primary)', marginBottom: '4px' }}>
                  2. Face the Adaptive Examiner
                </h4>
                <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4' }}>
                  Take a diagnostic quiz that actively recalibrates based on correct/incorrect reasoning patterns.
                </p>
              </div>
            </div>

            {/* Step 3 */}
            <div style={{ display: 'flex', gap: '16px', position: 'relative' }}>
              <div style={{
                width: '16px',
                height: '16px',
                borderRadius: '50%',
                background: 'var(--accent-green)',
                position: 'absolute',
                left: '-32px',
                top: '4px',
                boxShadow: '0 0 10px var(--accent-green)'
              }}></div>
              <div>
                <h4 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-body)', color: 'var(--text-primary)', marginBottom: '4px' }}>
                  3. Implement the Roadmap
                </h4>
                <p style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4' }}>
                  Extract a custom study roadmap targeted strictly at your failure coordinates.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* NAVIGATION BOTTOM TIP */}
        <div style={{
          textAlign: 'center',
          fontFamily: 'var(--font-body)',
          fontWeight: 400,
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          opacity: 0.8
        }}>
          Press <span className="font-mono" style={{ background: 'rgba(0,0,0,0.05)', padding: '3px 8px', borderRadius: '6px', border: '1px solid var(--border)' }}>⌘K</span> anywhere on the platform to search and trigger quick actions
        </div>

      </div>
    </div>
  );
}
