import React, { useState, useEffect, useRef } from 'react';
import ReactDOM from 'react-dom';
import { useNavigate, useLocation } from 'react-router-dom';

export default function CommandPalette({ activeQuizState, onAction }) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  
  const navigate = useNavigate();
  const location = useLocation();
  const inputRef = useRef(null);
  const scrollContainerRef = useRef(null);

  // 1. Get current path context
  const path = location.pathname;
  const isActiveQuiz = path.startsWith('/quiz/') && !path.endsWith('/results') && !path.endsWith('/plan') && !path.includes('/setup');
  const isResults = path.startsWith('/quiz/') && path.endsWith('/results');

  // Get current session ID if inside a quiz/results/plan
  let currentSessionId = '';
  if (path.startsWith('/quiz/')) {
    const parts = path.split('/');
    if (parts.length > 2) {
      currentSessionId = parts[2];
    }
  }

  // 2. Define Context-Aware Commands
  const getCommands = () => {
    const list = [];
    
    // NAVIGATION GROUP (Available except in active quiz to preserve absolute focus)
    if (!isActiveQuiz) {
      list.push({
        group: 'Navigate',
        label: 'Start a new quiz session',
        shortcut: '⌘N',
        keys: ['n'],
        action: () => navigate('/quiz/setup')
      });
      list.push({
        group: 'Navigate',
        label: 'Upload study materials',
        shortcut: '⌘U',
        keys: ['u'],
        action: () => navigate('/upload')
      });
      list.push({
        group: 'Navigate',
        label: 'View materials analysis',
        shortcut: '⌘A',
        keys: ['a'],
        action: () => navigate('/analysis')
      });
      list.push({
        group: 'Navigate',
        label: 'View my past sessions',
        shortcut: '⌘H',
        keys: ['h'],
        action: () => navigate('/sessions')
      });
      if (currentSessionId) {
        list.push({
          group: 'Navigate',
          label: "Open today's study plan",
          shortcut: '⌘P',
          keys: ['p'],
          action: () => navigate(`/quiz/${currentSessionId}/plan`)
        });
      }
    }

    // ACTIVE QUIZ SESSION ACTIONS
    if (isActiveQuiz && activeQuizState) {
      list.push({
        group: 'Current Session',
        label: 'Flag this question',
        shortcut: '⌘F',
        keys: ['f'],
        action: () => onAction('flag')
      });
      list.push({
        group: 'Current Session',
        label: 'Skip and come back',
        shortcut: '⌘S',
        keys: ['s'],
        action: () => onAction('skip')
      });
      list.push({
        group: 'Current Session',
        label: 'End quiz early',
        shortcut: '⌘E',
        keys: ['e'],
        action: () => onAction('end')
      });
      list.push({
        group: 'Quick Actions',
        label: 'How is my score so far?',
        shortcut: '⌘?',
        keys: ['?'],
        action: () => onAction('score_check')
      });
    }

    // RESULTS PAGE ACTIONS
    if (isResults && currentSessionId) {
      list.push({
        group: 'Current Session',
        label: 'View full study plan',
        shortcut: '⌘P',
        keys: ['p'],
        action: () => navigate(`/quiz/${currentSessionId}/plan`)
      });
      list.push({
        group: 'Current Session',
        label: 'Retake weak topics',
        shortcut: '⌘R',
        keys: ['r'],
        action: () => onAction('retake')
      });
    }

    return list;
  };

  const allCommands = getCommands();

  // 3. Filtered Commands
  const filteredCommands = allCommands.filter(cmd =>
    cmd.label.toLowerCase().includes(search.toLowerCase()) ||
    cmd.group.toLowerCase().includes(search.toLowerCase())
  );

  // 4. Keyboard summon (⌘K or Ctrl+K) & direct command hotkeys
  useEffect(() => {
    const handleKeyDown = (e) => {
      // Toggle Command Palette (Cmd+K or Ctrl+K)
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setIsOpen(prev => !prev);
        setSearch('');
        setSelectedIndex(0);
        return;
      }

      // If palette is closed, check for direct global shortcuts (Cmd+key or Ctrl+key)
      if (!isOpen) {
        if ((e.metaKey || e.ctrlKey)) {
          const matchingCmd = allCommands.find(cmd => 
            cmd.keys.some(k => k === e.key.toLowerCase())
          );
          if (matchingCmd) {
            e.preventDefault();
            matchingCmd.action();
            return;
          }
        }
        return;
      }

      // If palette is open:
      if (e.key === 'Escape') {
        e.preventDefault();
        setIsOpen(false);
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIndex(prev => (prev + 1) % Math.max(1, filteredCommands.length));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIndex(prev => (prev - 1 + filteredCommands.length) % Math.max(1, filteredCommands.length));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (filteredCommands[selectedIndex]) {
          filteredCommands[selectedIndex].action();
          setIsOpen(false);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, filteredCommands, selectedIndex, allCommands]);

  // Focus input when opened
  useEffect(() => {
    if (isOpen && inputRef.current) {
      setTimeout(() => inputRef.current.focus(), 50);
    }
  }, [isOpen]);

  // Keep selected item visible in scroll container
  useEffect(() => {
    if (scrollContainerRef.current) {
      const activeEl = scrollContainerRef.current.children[selectedIndex];
      if (activeEl) {
        activeEl.scrollIntoView({ block: 'nearest' });
      }
    }
  }, [selectedIndex]);

  // Group commands for display
  const groups = {};
  filteredCommands.forEach((cmd, idx) => {
    if (!groups[cmd.group]) groups[cmd.group] = [];
    groups[cmd.group].push({ ...cmd, originalIndex: idx });
  });

  return (
    <>
      {/* ⌘ Pill at the bottom center of the page */}
      <div 
        id="cmd-pill"
        onClick={() => {
          setIsOpen(true);
          setSearch('');
          setSelectedIndex(0);
        }}
        style={{
          position: 'fixed',
          bottom: '2px',
          left: '50%',
          transform: 'translateX(-50%)',
          width: '40px',
          height: '24px',
          borderRadius: '12px',
          border: '1px solid rgba(255, 255, 255, 0.1)',
          background: 'rgba(13, 17, 32, 0.6)',
          backdropFilter: 'blur(8px)',
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          cursor: 'pointer',
          zIndex: 9998,
          opacity: 0.08,
          transition: 'opacity var(--transition-state), transform var(--transition-state), width var(--transition-state)',
          userSelect: 'none'
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.opacity = 0.6;
          e.currentTarget.style.width = '48px';
          e.currentTarget.style.transform = 'translateX(-50%) scale(1.05)';
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.opacity = 0.08;
          e.currentTarget.style.width = '40px';
          e.currentTarget.style.transform = 'translateX(-50%)';
        }}
      >
        <span style={{ fontSize: '11px', fontWeight: 'bold', color: 'var(--text-primary)', fontFamily: 'var(--font-display)' }}>⌘</span>
      </div>

      {/* Frosted Glass Overlay */}
      {isOpen && ReactDOM.createPortal(
        <div 
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            width: '100vw',
            height: '100vh',
            background: 'rgba(6, 9, 18, 0.6)',
            backdropFilter: 'blur(4px)',
            zIndex: 9999,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center'
          }}
          onClick={() => setIsOpen(false)}
        >
          {/* Main Modal Panel */}
          <div 
            className="command-palette"
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '600px',
              maxWidth: '90%',
              maxHeight: '400px',
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
              animation: 'paletteOpen var(--transition-spring) forwards'
            }}
          >
            {/* Search Input */}
            <div style={{ padding: '16px', borderBottom: '1px solid var(--border)' }}>
              <input 
                ref={inputRef}
                type="text"
                placeholder="Type a command or search..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setSelectedIndex(0);
                }}
                style={{
                  width: '100%',
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  fontSize: '18px',
                  fontFamily: 'var(--font-body)',
                  color: 'var(--text-primary)'
                }}
              />
            </div>

            {/* Command List */}
            <div 
              ref={scrollContainerRef}
              style={{
                flex: 1,
                overflowY: 'auto',
                padding: '8px'
              }}
            >
              {filteredCommands.length === 0 ? (
                <div style={{ padding: '16px', color: 'var(--text-muted)', textAlign: 'center', fontSize: '14px' }}>
                  No commands found
                </div>
              ) : (
                Object.keys(groups).map((groupName) => (
                  <div key={groupName}>
                    {/* Eyebrow Label */}
                    <div style={{
                      padding: '8px 12px 4px 12px',
                      fontSize: '11px',
                      textTransform: 'uppercase',
                      letterSpacing: '0.08em',
                      color: 'var(--text-muted)',
                      fontFamily: 'var(--font-display)',
                      fontWeight: 600
                    }}>
                      {groupName}
                    </div>

                    {/* Group Items */}
                    {groups[groupName].map((cmd) => {
                      const isSelected = selectedIndex === cmd.originalIndex;
                      return (
                        <div 
                          key={cmd.label}
                          onClick={() => {
                            cmd.action();
                            setIsOpen(false);
                          }}
                          onMouseEnter={() => setSelectedIndex(cmd.originalIndex)}
                          style={{
                            padding: '10px 16px',
                            borderRadius: '8px',
                            cursor: 'pointer',
                            background: isSelected ? 'var(--accent-core)' : 'transparent',
                            color: isSelected ? '#ffffff' : '#000000',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            transition: 'all var(--transition-state)',
                            fontSize: '14px'
                          }}
                        >
                          <span style={{ fontWeight: isSelected ? 500 : 400, color: isSelected ? '#ffffff' : '#000000' }}>{cmd.label}</span>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            {cmd.shortcut && (
                              <span style={{
                                fontSize: '11px',
                                fontFamily: 'var(--font-mono)',
                                color: isSelected ? '#ffffff' : '#000000'
                              }}>
                                {cmd.shortcut}
                              </span>
                            )}
                            <span style={{ color: isSelected ? '#ffffff' : '#000000', fontSize: '12px' }}>›</span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* Inline styles for palette transition */}
      <style>{`
        @keyframes paletteOpen {
          from {
            transform: translateY(-20px) scale(0.97);
            opacity: 0;
          }
          to {
            transform: translateY(0) scale(1);
            opacity: 1;
          }
        }
      `}</style>
    </>
  );
}
