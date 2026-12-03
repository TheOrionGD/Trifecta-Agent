import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Analysis() {
  const [analysis, setAnalysis] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const navigate = useNavigate();

  // Scroll-reveal hook for page loading transition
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

  const revealPage = useReveal();

  const fetchAnalysis = async () => {
    setAnalyzing(true);
    try {
      const res = await fetch('/api/document/analysis');
      if (res.ok) {
        const data = await res.json();
        if (data && data.analysis && data.status !== 'empty') {
          setAnalysis(data.analysis);
        } else if (data && data.status === 'empty') {
          setAnalysis(null);
        }
      }
    } catch (err) {
      console.error('Failed to fetch analysis:', err);
    } finally {
      setAnalyzing(false);
    }
  };

  useEffect(() => {
    fetchAnalysis();
  }, []);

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

  return (
    <div className="canvas-viewport" style={{ position: 'relative', display: 'block', minHeight: '100vh', height: 'auto', overflowY: 'auto', width: '100%' }}>
      <div className="dot-grid-bg"></div>

      <div style={{
        width: '100%',
        maxWidth: 'var(--container-max-width)',
        margin: '0 auto',
        padding: 'clamp(30px, 8vw, 80px) 24px 120px 24px',
        zIndex: 1
      }}>
        {/* Back Button */}
        <button
          onClick={() => navigate('/upload')}
          className="btn-pill btn-pill-ghost"
          style={{
            padding: '8px 16px',
            fontSize: 'var(--fs-small)',
            marginBottom: '32px',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            cursor: 'pointer'
          }}
        >
          ← Back to Ingestion
        </button>

        {/* Dedicated Analysis Card */}
        <div ref={revealPage} className="glass-card reveal-section" style={{
          width: '100%',
          padding: 'clamp(24px, 5vw, 40px)',
          display: 'flex',
          flexDirection: 'column',
          boxSizing: 'border-box'
        }}>
          {/* Header */}
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '24px',
            flexWrap: 'wrap',
            gap: '12px',
            borderBottom: '1px solid var(--border)',
            paddingBottom: '16px'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <span style={{ fontSize: '28px' }}>🧠</span>
              <div>
                <h2 style={{
                  fontFamily: 'var(--font-display)',
                  fontWeight: 700,
                  fontSize: 'var(--fs-title)',
                  color: 'var(--text-primary)',
                  margin: 0
                }}>
                  Embedded Data Analysis
                </h2>
                <span style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>
                  Powered by Groq LLM vector store synthesis
                </span>
              </div>
            </div>
            <button
              onClick={fetchAnalysis}
              disabled={analyzing}
              className="btn-pill btn-pill-ghost"
              style={{
                padding: '8px 16px',
                fontSize: 'var(--fs-small)',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                cursor: analyzing ? 'wait' : 'pointer'
              }}
            >
              {analyzing ? (
                <>
                  <span className="spinner-sweep" style={{ width: '12px', height: '12px', border: '2px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
                  Analyzing...
                </>
              ) : (
                <>🔄 Refresh Analysis</>
              )}
            </button>
          </div>

          {/* Body Content */}
          {analyzing ? (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '60px 0', gap: '16px' }}>
              <span className="spinner-sweep" style={{ width: '36px', height: '36px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
              <span style={{ color: 'var(--text-muted)', fontSize: 'var(--fs-body)' }}>Generating embedded knowledge synthesis via Groq LLM...</span>
            </div>
          ) : analysis ? (
            <div
              className="analysis-scroll"
              style={{
                height: 'calc(100vh - 360px)',
                minHeight: '400px',
                overflowY: 'auto',
                overflowX: 'hidden',
                borderRadius: '12px',
                border: '1px solid var(--border)',
                background: 'var(--surface-2, rgba(0,0,0,0.03))',
                padding: '24px clamp(16px, 4vw, 32px)',
                scrollbarWidth: 'thin',
                scrollbarColor: 'var(--accent-core) transparent',
              }}
            >
              <div
                style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', display: 'flex', flexDirection: 'column', gap: '14px', lineHeight: '1.6' }}
                dangerouslySetInnerHTML={{ __html: renderMarkdown(analysis) }}
              />
            </div>
          ) : (
            <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-muted)' }}>
              <p style={{ fontSize: 'var(--fs-subtitle)', marginBottom: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>
                No embedded analysis generated yet.
              </p>
              <p style={{ fontSize: 'var(--fs-body)', opacity: 0.8, maxWidth: '480px', margin: '0 auto 24px auto', lineHeight: '1.5' }}>
                Upload PDF/TXT/MD files or paste text on the ingestion page to generate instant AI insights with Groq LLM.
              </p>
              <button
                onClick={() => navigate('/upload')}
                className="btn-pill btn-pill-primary"
                style={{ cursor: 'pointer' }}
              >
                Go to Ingestion Page
              </button>
            </div>
          )}
        </div>
      </div>

      <style>{`
        /* Analysis scrollable container — webkit scrollbar */
        .analysis-scroll::-webkit-scrollbar {
          width: 6px;
        }
        .analysis-scroll::-webkit-scrollbar-track {
          background: transparent;
        }
        .analysis-scroll::-webkit-scrollbar-thumb {
          background: var(--accent-core);
          border-radius: 999px;
          opacity: 0.6;
        }
        .analysis-scroll::-webkit-scrollbar-thumb:hover {
          opacity: 1;
        }

        /* Scroll-reveal animation styling */
        .reveal-section {
          opacity: 0;
          transform: translateY(24px);
          transition:
            opacity 0.6s cubic-bezier(0.22, 1, 0.36, 1),
            transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
        }
        .reveal-section.reveal-visible {
          opacity: 1;
          transform: translateY(0);
        }
      `}</style>
    </div>
  );
}
