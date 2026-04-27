import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { executeInDockerContainer, listContainers, Container } from '../api';
import { useI18n } from '../i18n';

interface Props {
  taskId: string;
  repoName: string;
  onClose: () => void;
}

export default function TerminalInteractive({ taskId: _taskId, repoName, onClose }: Props) {
  const { t } = useI18n();
  const [_containers, setContainers] = useState<Container[]>([]);
  const [selectedContainer, setSelectedContainer] = useState<Container | null>(null);
  const [_isLoadingContainers, setIsLoadingContainers] = useState(true);
  const [output, setOutput] = useState<string>('');
  const [input, setInput] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const outputEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    loadContainers();
  }, []);

  const loadContainers = async () => {
    setIsLoadingContainers(true);
    try {
      const list = await listContainers();
      setContainers(list);
      const matching = list.find(c => c.name.toLowerCase().includes(repoName.toLowerCase().split('/')[1] || repoName.toLowerCase()));
      if (matching) {
        setSelectedContainer(matching);
      } else if (list.length > 0) {
        setSelectedContainer(list[0]);
      }
    } catch (error) {
      console.error('Failed to load containers:', error);
    } finally {
      setIsLoadingContainers(false);
    }
  };

  useEffect(() => {
    outputEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [output]);

  useEffect(() => {
    if (selectedContainer) {
      inputRef.current?.focus();
      setOutput(prev => prev + `[${new Date().toISOString()}] Connected to ${selectedContainer.name}\n`);
    }
  }, [selectedContainer]);

  const handleExecute = async () => {
    if (!input.trim() || !selectedContainer) return;

    setIsLoading(true);
    const command = input.trim();

    setHistory([...history, command]);
    setHistoryIndex(-1);

    const commandLine = `$ ${command}`;
    setOutput(prev => prev + commandLine + '\n');
    setInput('');

    try {
      const result = await executeInDockerContainer(selectedContainer.id, command);
      setOutput(prev => prev + result.output + '\n');
      if (result.error) {
        const errorLine = `Error: ${result.error}`;
        setOutput(prev => prev + errorLine + '\n');
      }
    } catch (error) {
      const errorLine = `Error: ${error instanceof Error ? error.message : 'Unknown error'}`;
      setOutput(prev => prev + errorLine + '\n');
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleExecute();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (historyIndex < history.length - 1) {
        const newIndex = historyIndex + 1;
        setHistoryIndex(newIndex);
        setInput(history[history.length - 1 - newIndex]);
      }
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (historyIndex > 0) {
        const newIndex = historyIndex - 1;
        setHistoryIndex(newIndex);
        setInput(history[history.length - 1 - newIndex]);
      } else if (historyIndex === 0) {
        setHistoryIndex(-1);
        setInput('');
      }
    }
  };

  const handleDownloadLog = () => {
    const blob = new Blob([output], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `terminal-${repoName.replace('/', '-')}-${new Date().toISOString().split('T')[0]}.log`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 20 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: 'rgba(0, 0, 0, 0.5)' }}
    >
      <div
        className="w-full max-w-4xl h-[80vh] rounded-2xl overflow-hidden flex flex-col"
        style={{ backgroundColor: 'var(--bg)' }}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border-glass)' }}>
          <div>
            <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
              {t.containerTerminal}
            </h2>
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
              {repoName}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleDownloadLog}
              className="p-2 rounded-lg transition-colors"
              style={{ backgroundColor: 'var(--bg-secondary)' }}
              title={t.downloadTerminalLog}
            >
              <svg className="w-5 h-5" style={{ color: 'var(--text-muted)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
              </svg>
            </button>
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
        </div>

        <div
          className="flex-1 overflow-y-auto p-4 font-mono text-sm"
          style={{ backgroundColor: '#1a1a2e', color: '#00ff00' }}
        >
          <div className="whitespace-pre-wrap break-words">
            {output || (
              <span style={{ color: '#666' }}>
                {t.welcomeToTerminal}
                {'\n'}
                {t.typeCommandsToExecute}
                {'\n'}
                {t.useArrowKeysForHistory}
                {'\n'}
              </span>
            )}
          </div>
          <div ref={outputEndRef} />
        </div>

        <div className="border-t p-4" style={{ borderColor: 'var(--border-glass)', backgroundColor: '#1a1a2e' }}>
          <div className="flex items-center gap-2">
            <span style={{ color: '#00ff00' }}>$</span>
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
              placeholder={t.enterCommand}
              className="flex-1 bg-transparent outline-none font-mono text-sm"
              style={{ color: '#00ff00' }}
            />
            {isLoading && (
              <span style={{ color: '#ffaa00' }}>⏳</span>
            )}
          </div>
        </div>

        <div className="px-4 py-2 text-xs" style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-muted)' }}>
          Press Enter to execute • ↑↓ for history • Ctrl+C to cancel
        </div>
      </div>
    </motion.div>
  );
}