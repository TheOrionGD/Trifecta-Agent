import React from 'react';

export default function Home({ onStartQuizClick }) {
  return (
    <div className="canvas-viewport" style={{ position: 'relative', display: 'block', minHeight: '100vh', height: 'auto', overflowY: 'auto', width: '100%' }}>
      {/* Drifting neural mesh ambient background */}
      <svg className="neural-mesh-bg" viewBox="0 0 800 600" xmlns="http://www.w3.org/2000/svg">
        <g stroke="var(--accent-core)" strokeWidth="1" fill="var(--accent-core)">
          <line x1="100" y1="150" x2="300" y2="100" opacity="0.3"/>
          <line x1="300" y1="100" x2="450" y2="250" opacity="0.3"/>
          <line x1="450" y1="250" x2="250" y2="400" opacity="0.3"/>
          <line x1="250" y1="400" x2="100" y2="150" opacity="0.3"/>
          <line x1="300" y1="100" x2="600" y2="150" opacity="0.3"/>
          <line x1="600" y1="150" x2="700" y2="350" opacity="0.3"/>
          <line x1="700" y1="350" x2="450" y2="250" opacity="0.3"/>
          <line x1="250" y1="400" x2="400" y2="500" opacity="0.3"/>
          <line x1="400" y1="500" x2="650" y2="450" opacity="0.3"/>
          <line x1="650" y1="450" x2="700" y2="350" opacity="0.3"/>
          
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

      {/* Wordmark top-left */}
      <div style={{
        position: 'absolute',
        top: '32px',
        left: '40px',
        fontFamily: 'var(--font-display)',
        fontWeight: 300,
        fontSize: 'var(--fs-small)',
        color: 'var(--text-muted)',
        userSelect: 'none',
        zIndex: 1
      }}>
        Trifecta Agent
      </div>

      {/* Hero Content */}
      <div style={{
        textAlign: 'center',
        zIndex: 1,
        padding: 'clamp(80px, 12vw, 140px) 24px 80px 24px',
        maxWidth: 'var(--container-max-width)',
        margin: '0 auto'
      }}>
        <h1 style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 700,
          fontSize: 'var(--fs-hero)',
          color: 'var(--text-primary)',
          letterSpacing: '-0.02em',
          lineHeight: '1.1',
          marginBottom: 'clamp(12px, 3vw, 24px)'
        }}>
          Learn what you don't know.
        </h1>
        <p style={{
          fontFamily: 'var(--font-body)',
          fontWeight: 400,
          fontSize: 'var(--fs-subtitle)',
          color: 'var(--text-muted)',
          marginBottom: 'clamp(20px, 5vw, 48px)',
          lineHeight: '1.4'
        }}>
          Upload your materials. Take an adaptive quiz. Get a plan built for you.
        </p>

        {/* CTA Cards */}
        <div style={{
          display: 'flex',
          gap: 'clamp(12px, 3vw, 24px)',
          justifyContent: 'center',
          flexWrap: 'wrap',
          marginBottom: 'clamp(30px, 7vw, 64px)'
        }}>
          {/* Card 1: Start Quiz */}
          <div 
            className="glass-card glass-card-hover"
            onClick={onStartQuizClick}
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

          {/* Card 2: Upload Materials */}
          <a 
            href="/upload"
            className="glass-card glass-card-hover"
            onClick={(e) => {
              e.preventDefault();
              onStartQuizClick('upload');
            }}
            style={{
              width: 'var(--card-width)',
              padding: 'clamp(16px, 3vw, 24px)',
              textAlign: 'left',
              cursor: 'pointer',
              borderLeft: '2px solid var(--accent-violet)',
              textDecoration: 'none'
            }}
          >
            <h3 style={{
              fontFamily: 'var(--font-display)',
              fontWeight: 600,
              fontSize: 'var(--fs-subtitle)',
              color: 'var(--text-primary)',
              marginBottom: '8px'
            }}>
              Upload Materials →
            </h3>
            <p style={{
              fontSize: 'var(--fs-small)',
              color: 'var(--text-muted)',
              lineHeight: '1.4'
            }}>
              Add reference documents to ground your adaptive study questions.
            </p>
          </a>
        </div>

        {/* Bottom indicator */}
        <div style={{
          fontFamily: 'var(--font-body)',
          fontWeight: 400,
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          opacity: 0.8
        }}>
          Press <span className="font-mono" style={{ background: 'rgba(0,0,0,0.05)', padding: '2px 6px', borderRadius: '4px' }}>⌘K</span> anytime to navigate
        </div>
      </div>
    </div>
  );
}
