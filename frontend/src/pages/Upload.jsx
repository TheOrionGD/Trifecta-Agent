import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Upload({ onSelectTopic }) {
  const [dragOver, setDragOver] = useState(false);
  const [files, setFiles] = useState([]);
  const [topics, setTopics] = useState([]);
  const [pastedText, setPastedText] = useState('');
  const [uploadingText, setUploadingText] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  
  const fileInputRef = useRef(null);
  const navigate = useNavigate();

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

  const revealHeader = useReveal();
  const revealGrid = useReveal();
  const revealFiles = useReveal();
  const revealTopics = useReveal();
  const revealAnalysis = useReveal();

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

  // Load existing indexed topics and analysis on mount
  useEffect(() => {
    fetch('/api/document/topics')
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data && data.topics && data.topics.length > 0) {
          setTopics(data.topics);
        }
      })
      .catch(() => {});

    fetchAnalysis();
  }, []);

  const handleDragOver = (e) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = () => {
    setDragOver(false);
  };

  const uploadFile = async (fileObj) => {
    const fileId = Math.random().toString(36).substr(2, 9);
    const newFile = {
      id: fileId,
      name: fileObj.name,
      size: (fileObj.size / 1024).toFixed(1) + ' KB',
      status: 'Indexing'
    };
    
    setFiles(prev => [newFile, ...prev]);

    const formData = new FormData();
    formData.append('file', fileObj);

    try {
      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) throw new Error('Upload failed');

      const data = await response.json();
      
      // Update file status
      setFiles(prev => prev.map(f => 
        f.id === fileId ? { ...f, status: 'Indexed' } : f
      ));

      // Add newly extracted topics if returned
      if (data.topics_extracted && data.topics_extracted.length > 0) {
        setTopics(prev => Array.from(new Set([...prev, ...data.topics_extracted])));
      } else {
        // Fallback: guess topic from filename
        const guess = fileObj.name.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " ");
        setTopics(prev => Array.from(new Set([...prev, guess])));
      }

      // Refresh embedded analysis
      fetchAnalysis();

    } catch (err) {
      console.error('Upload error:', err);
      setFiles(prev => prev.map(f => 
        f.id === fileId ? { ...f, status: 'Failed' } : f
      ));
    }
  };

  const uploadRawText = async () => {
    if (!pastedText.trim() || uploadingText) return;
    setUploadingText(true);

    const fileId = Math.random().toString(36).substr(2, 9);
    const newFile = {
      id: fileId,
      name: 'Pasted Notes (' + pastedText.slice(0, 18).trim() + '...)',
      size: (pastedText.length / 1024).toFixed(1) + ' KB',
      status: 'Indexing'
    };
    
    setFiles(prev => [newFile, ...prev]);
    const currentText = pastedText;
    setPastedText('');

    const formData = new FormData();
    formData.append('text_content', currentText);

    try {
      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) throw new Error('Upload failed');

      const data = await response.json();
      
      setFiles(prev => prev.map(f => 
        f.id === fileId ? { ...f, status: 'Indexed' } : f
      ));

      if (data.topics_extracted && data.topics_extracted.length > 0) {
        setTopics(prev => Array.from(new Set([...prev, ...data.topics_extracted])));
      } else {
        setTopics(prev => Array.from(new Set([...prev, 'Pasted Study Notes'])));
      }

      fetchAnalysis();
    } catch (err) {
      console.error('Text upload error:', err);
      setFiles(prev => prev.map(f => 
        f.id === fileId ? { ...f, status: 'Failed' } : f
      ));
    } finally {
      setUploadingText(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      Array.from(e.dataTransfer.files).forEach(file => {
        uploadFile(file);
      });
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      Array.from(e.target.files).forEach(file => {
        uploadFile(file);
      });
    }
  };

  const handleTopicClick = (topic) => {
    onSelectTopic(topic);
    navigate('/quiz/setup');
  };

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
        {/* Page Label */}
        <div ref={revealHeader} className="reveal-section" style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 600,
          fontSize: 'var(--fs-small)',
          color: 'var(--text-muted)',
          letterSpacing: '0.12em',
          textTransform: 'uppercase',
          textAlign: 'center',
          marginBottom: '32px'
        }}>
          Materials & Ingestion
        </div>

        {/* TOP SECTION: Two-Way Ingestion Layout */}
        <div ref={revealGrid} className="reveal-section" style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
          gap: '24px',
          marginBottom: '40px'
        }}>
          {/* WAY 1: Drag & Drop File Upload */}
          <div 
            className="glass-card"
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current.click()}
            style={{
              width: '100%',
              minHeight: '260px',
              border: dragOver ? '1px solid var(--accent-core)' : '1px dashed rgba(217,119,6,0.3)',
              borderRadius: '24px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              alignItems: 'center',
              cursor: 'pointer',
              padding: 'clamp(20px, 4vw, 32px)',
              textAlign: 'center',
              transition: 'all var(--transition-state)',
              boxShadow: dragOver ? '0 0 40px rgba(217,119,6,0.12)' : 'none',
              boxSizing: 'border-box'
            }}
          >
            <input 
              type="file" 
              ref={fileInputRef} 
              onChange={handleFileSelect} 
              style={{ display: 'none' }}
              multiple
              accept=".pdf,.txt,.md"
            />

            <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ color: 'var(--accent-core)', marginBottom: '16px' }}>
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>

            <h4 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-body)', color: 'var(--text-primary)', marginBottom: '8px' }}>
              Upload Documents
            </h4>
            <p style={{ fontFamily: 'var(--font-body)', fontSize: 'var(--fs-small)', color: 'var(--text-muted)', lineHeight: '1.4', marginBottom: '12px' }}>
              Drop PDF, TXT, or Markdown files here
            </p>
            <span style={{ fontSize: '12px', color: 'var(--accent-core)', fontWeight: 500, background: 'rgba(217, 119, 6, 0.1)', padding: '6px 14px', borderRadius: '999px' }}>
              Browse Files →
            </span>
          </div>

          {/* WAY 2: Paste Raw Text */}
          <div 
            className="glass-card"
            style={{
              width: '100%',
              minHeight: '260px',
              padding: 'clamp(20px, 4vw, 32px)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              borderRadius: '24px',
              boxSizing: 'border-box'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
              <span style={{ fontSize: '20px' }}>📝</span>
              <h4 style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 'var(--fs-body)', color: 'var(--text-primary)' }}>
                Paste Raw Text
              </h4>
            </div>
            <textarea
              placeholder="Paste study notes, articles, lecture summaries, or syllabus text directly here..."
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              style={{
                width: '100%',
                flex: 1,
                minHeight: '120px',
                background: 'rgba(0,0,0,0.03)',
                border: '1px solid var(--border)',
                borderRadius: '12px',
                padding: '14px',
                fontSize: 'var(--fs-small)',
                color: 'var(--text-primary)',
                fontFamily: 'var(--font-body)',
                outline: 'none',
                resize: 'none',
                marginBottom: '16px',
                boxSizing: 'border-box',
                lineHeight: '1.5'
              }}
            />
            <button
              onClick={uploadRawText}
              disabled={uploadingText || !pastedText.trim()}
              className="btn-pill btn-pill-primary"
              style={{
                width: '100%',
                padding: '12px 20px',
                fontSize: 'var(--fs-small)',
                display: 'flex',
                justifyContent: 'center',
                alignItems: 'center',
                gap: '8px',
                opacity: (!pastedText.trim() || uploadingText) ? 0.6 : 1,
                cursor: (!pastedText.trim() || uploadingText) ? 'not-allowed' : 'pointer'
              }}
            >
              {uploadingText ? (
                <>
                  <span className="spinner-sweep" style={{ width: '14px', height: '14px', border: '2px solid white', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
                  Indexing Text...
                </>
              ) : (
                <>Analyze Pasted Text →</>
              )}
            </button>
          </div>
        </div>

        {/* File List */}
        {files.length > 0 && (
          <div ref={revealFiles} className="reveal-section" style={{ marginBottom: '40px' }}>
            {files.map(f => (
              <div 
                key={f.id}
                style={{
                  position: 'relative',
                  padding: 'clamp(8px, 1.5vw, 16px) 0',
                  borderBottom: '1px solid var(--border)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center'
                }}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  <span style={{ fontSize: 'var(--fs-body)', fontWeight: 500, color: 'var(--text-primary)' }}>{f.name}</span>
                  <span style={{ fontSize: 'var(--fs-small)', color: 'var(--text-muted)' }}>{f.size}</span>
                </div>

                <div>
                  {f.status === 'Indexing' && (
                    <span style={{ fontSize: 'var(--fs-small)', color: 'var(--accent-core)', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span className="spinner-sweep" style={{ display: 'inline-block', width: '12px', height: '12px', border: '2px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
                      Indexing
                    </span>
                  )}
                  {f.status === 'Indexed' && (
                    <span style={{ fontSize: 'var(--fs-small)', color: 'var(--accent-green)', display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: 'var(--accent-green)' }}></span>
                      Indexed ✓
                    </span>
                  )}
                  {f.status === 'Failed' && (
                    <button 
                      onClick={(e) => {
                        e.stopPropagation();
                        setFiles(prev => prev.filter(x => x.id !== f.id));
                      }}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        color: 'var(--accent-red)',
                        fontSize: 'var(--fs-small)',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '6px'
                      }}
                    >
                      <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: 'var(--accent-red)' }}></span>
                      Retry
                    </button>
                  )}
                </div>

                {/* Shimmer line underneath during indexing */}
                {f.status === 'Indexing' && (
                  <div style={{
                    position: 'absolute',
                    bottom: 0,
                    left: 0,
                    width: '100%',
                    height: '1px',
                    background: 'linear-gradient(90deg, transparent, var(--accent-core), transparent)',
                    backgroundSize: '200% 100%',
                    animation: 'shimmerSweep 1.5s infinite linear'
                  }}></div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Topics Found */}
        {topics.length > 0 && (
          <div ref={revealTopics} className="reveal-section" style={{ marginBottom: '40px' }}>
            <h4 style={{
              fontFamily: 'var(--font-display)',
              fontWeight: 600,
              fontSize: 'var(--fs-body)',
              color: 'var(--text-primary)',
              marginBottom: '16px'
            }}>
              Topics found in your materials
            </h4>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
              {topics.map(t => (
                <button
                  key={t}
                  onClick={() => handleTopicClick(t)}
                  style={{
                    background: 'rgba(217, 119, 6, 0.1)',
                    border: '1px solid var(--accent-core)',
                    borderRadius: '9999px',
                    padding: '8px 16px',
                    color: 'var(--accent-core)',
                    fontSize: 'var(--fs-small)',
                    cursor: 'pointer',
                    transition: 'transform var(--transition-state), background var(--transition-state)'
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.transform = 'translateY(-2px)';
                    e.currentTarget.style.background = 'rgba(217, 119, 6, 0.2)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.transform = 'translateY(0)';
                    e.currentTarget.style.background = 'rgba(217, 119, 6, 0.1)';
                  }}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* BELOW SECTION: Embedded Analysis using Groq LLM */}
        <div ref={revealAnalysis} className="glass-card reveal-section" style={{
          width: '100%',
          padding: 'clamp(24px, 5vw, 40px)',
          marginTop: '24px',
          display: 'flex',
          flexDirection: 'column',
          boxSizing: 'border-box'
        }}>
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '20px',
            flexWrap: 'wrap',
            gap: '12px',
            borderBottom: '1px solid var(--border)',
            paddingBottom: '16px'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span style={{ fontSize: '24px' }}>🧠</span>
              <div>
                <h3 style={{
                  fontFamily: 'var(--font-display)',
                  fontWeight: 600,
                  fontSize: 'var(--fs-subtitle)',
                  color: 'var(--text-primary)',
                  margin: 0
                }}>
                  Embedded Data Analysis
                </h3>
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

          {analyzing ? (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '40px 0', gap: '16px' }}>
              <span className="spinner-sweep" style={{ width: '32px', height: '32px', border: '3px solid var(--accent-core)', borderTopColor: 'transparent', borderRadius: '50%' }}></span>
              <span style={{ color: 'var(--text-muted)', fontSize: 'var(--fs-body)' }}>Generating embedded knowledge synthesis via Groq LLM...</span>
            </div>
          ) : analysis ? (
            <div 
              style={{ fontSize: 'var(--fs-body)', color: 'var(--text-muted)', display: 'flex', flexDirection: 'column', gap: '12px', lineHeight: '1.6' }}
              dangerouslySetInnerHTML={{ __html: renderMarkdown(analysis) }}
            />
          ) : (
            <div style={{ textAlign: 'center', padding: '40px 20px', color: 'var(--text-muted)' }}>
              <p style={{ fontSize: 'var(--fs-body)', marginBottom: '8px', fontWeight: 500 }}>No embedded analysis generated yet.</p>
              <p style={{ fontSize: 'var(--fs-small)', opacity: 0.8 }}>Upload PDF/TXT/MD files or paste text above to generate instant AI insights with Groq LLM.</p>
            </div>
          )}
        </div>
      </div>

      <style>{`
        @keyframes shimmerSweep {
          0% { background-position: -200% 0; }
          100% { background-position: 200% 0; }
        }

        /* Scroll-reveal animations */
        .reveal-section {
          opacity: 0;
          transform: translateY(32px);
          transition:
            opacity 0.6s cubic-bezier(0.22, 1, 0.36, 1),
            transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
        }

        .reveal-section.reveal-visible {
          opacity: 1;
          transform: translateY(0);
        }

        /* Stagger children inside the two-card grid */
        .reveal-section.reveal-visible > *:nth-child(1) { transition-delay: 0ms; }
        .reveal-section.reveal-visible > *:nth-child(2) { transition-delay: 120ms; }
        .reveal-section.reveal-visible > *:nth-child(3) { transition-delay: 240ms; }
      `}</style>
    </div>
  );
}
