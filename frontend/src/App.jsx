import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, useLocation, Navigate } from 'react-router-dom';
import Home from './pages/Home.jsx';
import Upload from './pages/Upload.jsx';
import Analysis from './pages/Analysis.jsx';
import QuizSetup from './pages/QuizSetup.jsx';
import ActiveQuiz from './pages/ActiveQuiz.jsx';
import Results from './pages/Results.jsx';
import StudyPlan from './pages/StudyPlan.jsx';
import Sessions from './pages/Sessions.jsx';
import CommandPalette from './components/CommandPalette.jsx';

function TransitionContainer({ children }) {
  const location = useLocation();
  const [displayLocation, setDisplayLocation] = useState(location);
  const [transitionStage, setTransitionStage] = useState('stable'); // stable | animating
  const [prevPath, setPrevPath] = useState(location.pathname);
  const [cachedChildren, setCachedChildren] = useState(children);

  useEffect(() => {
    if (location.pathname !== displayLocation.pathname) {
      setTransitionStage('animating');
      setPrevPath(displayLocation.pathname);
      // Wait for transition duration (300ms) before updating display element
      const timer = setTimeout(() => {
        setDisplayLocation(location);
        setCachedChildren(children);
        setTransitionStage('stable');
      }, 300);
      return () => clearTimeout(timer);
    } else {
      setCachedChildren(children);
    }
  }, [location, displayLocation, children]);

  // Determine transition direction based on navigation flow order
  const getTransitionClass = () => {
    if (transitionStage === 'stable') return '';
    
    const getIndex = (path) => {
      if (path === '/sessions') return 7;
      if (path.startsWith('/quiz/') && path.endsWith('/plan')) return 6;
      if (path.startsWith('/quiz/') && path.endsWith('/results')) return 5;
      if (path.startsWith('/quiz/') && !path.includes('/setup')) return 4;
      if (path === '/quiz/setup') return 3;
      if (path === '/analysis') return 2;
      if (path === '/upload') return 1;
      return 0; // default home
    };

    const prevIdx = getIndex(prevPath);
    const currIdx = getIndex(location.pathname);

    // If moving forward: slide out left (outgoing), enter from right (incoming)
    // If moving backward: slide out right (outgoing), enter from left (incoming)
    return currIdx >= prevIdx ? 'page-exit-left' : 'page-exit-right';
  };

  const getIncomingClass = () => {
    const getIndex = (path) => {
      if (path === '/sessions') return 7;
      if (path.startsWith('/quiz/') && path.endsWith('/plan')) return 6;
      if (path.startsWith('/quiz/') && path.endsWith('/results')) return 5;
      if (path.startsWith('/quiz/') && !path.includes('/setup')) return 4;
      if (path === '/quiz/setup') return 3;
      if (path === '/analysis') return 2;
      if (path === '/upload') return 1;
      return 0;
    };

    const prevIdx = getIndex(prevPath);
    const currIdx = getIndex(location.pathname);
    return currIdx >= prevIdx ? 'page-enter-right' : 'page-enter-left';
  };

  return (
    <div style={{ position: 'relative', width: '100vw', height: '100vh', overflow: 'hidden' }}>
      
      {/* Active Page Canvas */}
      <div 
        className={`page-container ${transitionStage === 'animating' ? getIncomingClass() : ''}`}
        style={{ zIndex: 1 }}
      >
        {transitionStage === 'stable' ? children : children}
      </div>

      {/* Outgoing Page Canvas (only rendered during animation) */}
      {transitionStage === 'animating' && (
        <div 
          className={`page-container ${getTransitionClass()}`}
          style={{ zIndex: 0 }}
        >
          {cachedChildren}
        </div>
      )}
    </div>
  );
}

function MainApp() {
  const [topic, setTopic] = useState('');
  const [activeQuizState] = useState(null);

  const handleStartQuizClick = (_target) => {
    // Simulate clicking Command Pill by dispatching Ctrl+K key event to trigger palette open
    const event = new KeyboardEvent('keydown', {
      key: 'k',
      code: 'KeyK',
      ctrlKey: true,
      bubbles: true,
      cancelable: true
    });
    window.dispatchEvent(event);
  };

  return (
    <>
      {/* Transition Container for smooth page changes */}
      <TransitionContainer>
        <Routes>
          <Route path="/" element={<Navigate to="/home" replace />} />
          <Route path="/home" element={<Home onStartQuizClick={handleStartQuizClick} />} />
          <Route path="/upload" element={<Upload onSelectTopic={setTopic} />} />
          <Route path="/analysis" element={<Analysis />} />
          <Route path="/quiz/setup" element={<QuizSetup topic={topic} setTopic={setTopic} />} />
          <Route path="/quiz/:sessionId" element={<ActiveQuiz />} />
          <Route path="/quiz/:sessionId/results" element={<Results />} />
          <Route path="/quiz/:sessionId/plan" element={<StudyPlan />} />
          <Route path="/sessions" element={<Sessions onStartQuizClick={handleStartQuizClick} />} />
        </Routes>
      </TransitionContainer>

      {/* Global Portal Floating Command Palette */}
      <CommandPalette 
        activeQuizState={activeQuizState}
        onAction={(action) => {
          console.log('Action triggered from palette:', action);
        }}
      />
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <MainApp />
    </BrowserRouter>
  );
}
