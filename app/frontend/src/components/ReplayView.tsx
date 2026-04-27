import { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import Ansi from 'ansi-to-html';
import { TaskResult } from '../api';
import { useI18n } from '../i18n';
import { STAGE_ORDER, STAGE_META } from '../constants';

interface Props {
  result: TaskResult;
  repoName: string;
  onClose: () => void;
}

export default function ReplayView({ result, repoName, onClose }: Props) {
  const { t } = useI18n();
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [displayedLogs, setDisplayedLogs] = useState<typeof result.logs>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const ansi = new Ansi();

  // Auto-scroll to bottom
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [displayedLogs]);

  // Playback logic
  useEffect(() => {
    if (!isPlaying || currentIndex >= result.logs.length) {
      setIsPlaying(false);
      return;
    }

    const delay = Math.max(50, 200 / speed); // Faster at higher speeds
    const timer = setTimeout(() => {
      setDisplayedLogs(result.logs.slice(0, currentIndex + 1));
      setCurrentIndex(currentIndex + 1);
    }, delay);

    return () => clearTimeout(timer);
  }, [isPlaying, currentIndex, speed, result.logs]);

  const handlePlayPause = () => {
    if (currentIndex >= result.logs.length) {
      setCurrentIndex(0);
      setDisplayedLogs([]);
    }
    setIsPlaying(!isPlaying);
  };

  const handleReset = () => {
    setIsPlaying(false);
    setCurrentIndex(0);
    setDisplayedLogs([]);
  };

  const handleSpeedChange = (newSpeed: number) => {
    setSpeed(newSpeed);
  };

  // Group logs by stage
  const logsByStage = STAGE_ORDER.reduce((acc, stage) => {
    acc[stage] = displayedLogs.filter(log => log.stage === stage);
    return acc;
  }, {} as Record<string, typeof displayedLogs>);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: 'rgba(0, 0, 0, 0.5)' }}
      onClick={onClose}
    >
      <div
        className="w-full max-w-6xl h-[90vh] rounded-2xl overflow-hidden flex flex-col"
        style={{ backgroundColor: 'var(--bg)' }}
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border-glass)' }}>
          <div>
            <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
              {t.replayConfiguration}
            </h2>
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
              {repoName}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg transition-colors"
            style={{ backgroundColor: 'var(--bg-secondary)' }}
          >
            <svg className="w-5 h-5" style={{ color: 'var(--text-muted)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Controls */}
        <div className="px-6 py-4 border-b flex items-center gap-4" style={{ borderColor: 'var(--border-glass)' }}>
          <button
            onClick={handlePlayPause}
            className="px-4 py-2 rounded-lg font-medium text-sm transition-all"
            style={{
              backgroundColor: isPlaying ? 'var(--accent-violet)' : 'var(--accent-cyan)',
              color: 'white'
            }}
          >
            {isPlaying ? t.pause : t.playback}
          </button>

          <button
            onClick={handleReset}
            className="px-4 py-2 rounded-lg font-medium text-sm border transition-all"
            style={{
              borderColor: 'var(--border-glass)',
              color: 'var(--text-secondary)'
            }}
          >
            {t.reset}
          </button>

          <div className="flex items-center gap-2">
            <span className="text-sm" style={{ color: 'var(--text-muted)' }}>{t.speed}:</span>
            <select
              value={speed}
              onChange={e => handleSpeedChange(parseFloat(e.target.value))}
              className="px-3 py-1 rounded-lg text-sm border"
              style={{
                borderColor: 'var(--border-glass)',
                backgroundColor: 'var(--bg-secondary)',
                color: 'var(--text-primary)'
              }}
            >
              <option value={0.5}>0.5x</option>
              <option value={1}>1x</option>
              <option value={2}>2x</option>
              <option value={4}>4x</option>
            </select>
          </div>

          <div className="flex-1 text-right text-xs" style={{ color: 'var(--text-muted)' }}>
            {currentIndex} / {result.logs.length}
          </div>
        </div>

        {/* Main content - two columns */}
        <div className="flex-1 overflow-hidden flex gap-4 p-4">
          {/* Left: Stages */}
          <div className="w-1/3 overflow-y-auto space-y-2">
            {STAGE_ORDER.map(stage => {
              const stageLogs = logsByStage[stage];
              const isActive = stageLogs.length > 0;
              const meta = STAGE_META[stage];
              return (
                <div
                  key={stage}
                  className="rounded-lg p-3 border transition-all"
                  style={{
                    borderColor: isActive ? 'var(--accent-cyan)' : 'var(--border-glass)',
                    backgroundColor: isActive ? 'rgba(34, 211, 238, 0.1)' : 'var(--bg-secondary)',
                  }}
                >
                  <div className="flex items-center gap-2 mb-1">
                    <span>{meta.emoji}</span>
                    <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                      {t[meta.labelKey as keyof typeof t]}
                    </span>
                  </div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {stageLogs.length} lines
                  </div>
                </div>
              );
            })}
          </div>

          {/* Right: Log output */}
          <div
            className="flex-1 overflow-y-auto p-4 font-mono text-xs rounded-lg"
            style={{ backgroundColor: '#1a1a2e', color: '#00ff00' }}
          >
            <div className="whitespace-pre-wrap break-words">
              {displayedLogs.length === 0 ? (
                <span style={{ color: '#666' }}>
                  {t.playback}...
                </span>
              ) : (
                displayedLogs.map((log, i) => (
                  <div key={i} className="mb-1">
                    <span style={{ color: '#888' }}>
                      [{log.timestamp.split('T')[1]?.slice(0, 8)}]
                    </span>
                    {' '}
                    <span
                      dangerouslySetInnerHTML={{
                        __html: ansi.toHtml(log.line)
                      }}
                    />
                  </div>
                ))
              )}
            </div>
            <div ref={logsEndRef} />
          </div>
        </div>
      </div>
    </motion.div>
  );
}
