import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { executeInContainer } from '../api';

interface TerminalTestProps {
  taskId?: string;
  repoName?: string;
}

export default function TerminalTest({ taskId = 'test-task', repoName = 'test-repo' }: TerminalTestProps) {
  const [output, setOutput] = useState<string>('');
  const [input, setInput] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const [connectionStatus, setConnectionStatus] = useState<'connected' | 'disconnected' | 'error'>('connected');
  const outputEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    outputEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [output]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleExecute = async () => {
    if (!input.trim()) return;

    setIsLoading(true);
    const command = input.trim();

    // Add to history
    setHistory([...history, command]);
    setHistoryIndex(-1);

    // Add command to output
    const timestamp = new Date().toLocaleTimeString();
    const commandLine = `[${timestamp}] $ ${command}`;
    setOutput(prev => prev + commandLine + '\n');
    setInput('');

    try {
      setConnectionStatus('connected');
      const result = await executeInContainer(taskId, command);
      const resultLine = `[${new Date().toLocaleTimeString()}] ${result.output}`;
      setOutput(prev => prev + resultLine + '\n');
      if (result.error) {
        const errorLine = `[${new Date().toLocaleTimeString()}] Error: ${result.error}`;
        setOutput(prev => prev + errorLine + '\n');
      }
    } catch (error) {
      setConnectionStatus('error');
      const errorMsg = error instanceof Error ? error.message : 'Unknown error';
      const errorLine = `[${new Date().toLocaleTimeString()}] Error: ${errorMsg}`;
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

  const handleClear = () => {
    setOutput('');
    setHistory([]);
    setHistoryIndex(-1);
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
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-4">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-6"
        >
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-3xl font-bold text-white mb-2">Terminal Test</h1>
              <p className="text-slate-400">Interactive terminal for testing container commands</p>
            </div>
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-700/50">
                <div
                  className={`w-2 h-2 rounded-full ${
                    connectionStatus === 'connected'
                      ? 'bg-green-500'
                      : connectionStatus === 'error'
                      ? 'bg-red-500'
                      : 'bg-yellow-500'
                  }`}
                />
                <span className="text-sm text-slate-300">
                  {connectionStatus === 'connected'
                    ? 'Connected'
                    : connectionStatus === 'error'
                    ? 'Error'
                    : 'Disconnected'}
                </span>
              </div>
            </div>
          </div>

          {/* Info */}
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div className="px-4 py-3 rounded-lg bg-slate-700/30 border border-slate-600/50">
              <span className="text-slate-400">Task ID:</span>
              <span className="ml-2 text-slate-200 font-mono">{taskId}</span>
            </div>
            <div className="px-4 py-3 rounded-lg bg-slate-700/30 border border-slate-600/50">
              <span className="text-slate-400">Repository:</span>
              <span className="ml-2 text-slate-200 font-mono">{repoName}</span>
            </div>
          </div>
        </motion.div>

        {/* Terminal */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="rounded-xl overflow-hidden border border-slate-600/50 bg-slate-900/50 backdrop-blur-sm shadow-2xl"
        >
          {/* Terminal Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-slate-600/50 bg-slate-800/50">
            <div className="flex items-center gap-3">
              <div className="flex gap-2">
                <div className="w-3 h-3 rounded-full bg-red-500/70" />
                <div className="w-3 h-3 rounded-full bg-yellow-500/70" />
                <div className="w-3 h-3 rounded-full bg-green-500/70" />
              </div>
              <span className="text-sm text-slate-400 ml-2">terminal</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleClear}
                className="p-2 rounded-lg hover:bg-slate-700/50 transition-colors text-slate-400 hover:text-slate-200"
                title="Clear terminal"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
              <button
                onClick={handleDownloadLog}
                className="p-2 rounded-lg hover:bg-slate-700/50 transition-colors text-slate-400 hover:text-slate-200"
                title="Download log"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
              </button>
            </div>
          </div>

          {/* Terminal Output */}
          <div
            className="h-96 overflow-y-auto p-6 font-mono text-sm bg-slate-950/50"
            style={{ backgroundColor: '#0f172a' }}
          >
            <div className="whitespace-pre-wrap break-words text-slate-300">
              {output || (
                <div className="text-slate-500">
                  <div>Welcome to Terminal Test</div>
                  <div>Type commands to execute in the container</div>
                  <div>Use ↑↓ arrow keys to navigate history</div>
                  <div className="mt-4 text-slate-600">Ready for input...</div>
                </div>
              )}
            </div>
            <div ref={outputEndRef} />
          </div>

          {/* Terminal Input */}
          <div className="border-t border-slate-600/50 p-6 bg-slate-900/50">
            <div className="flex items-center gap-3">
              <span className="text-slate-400 font-mono">$</span>
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={isLoading}
                placeholder="Enter command..."
                className="flex-1 bg-transparent outline-none font-mono text-sm text-slate-200 placeholder-slate-600"
              />
              {isLoading && (
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-yellow-500 animate-pulse" />
                  <span className="text-xs text-slate-500">executing...</span>
                </div>
              )}
            </div>
          </div>

          {/* Footer */}
          <div className="px-6 py-3 text-xs text-slate-500 bg-slate-800/30 border-t border-slate-600/50">
            <div className="flex items-center justify-between">
              <span>Press Enter to execute • ↑↓ for history</span>
              <span>Commands: {history.length}</span>
            </div>
          </div>
        </motion.div>

        {/* Quick Commands */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="mt-6"
        >
          <h3 className="text-sm font-semibold text-slate-300 mb-3">Quick Commands</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            {['ls', 'pwd', 'echo "test"', 'whoami'].map(cmd => (
              <button
                key={cmd}
                onClick={() => {
                  setInput(cmd);
                  setTimeout(() => inputRef.current?.focus(), 0);
                }}
                className="px-3 py-2 rounded-lg bg-slate-700/50 hover:bg-slate-600/50 text-slate-300 text-sm font-mono transition-colors border border-slate-600/50"
              >
                {cmd}
              </button>
            ))}
          </div>
        </motion.div>
      </div>
    </div>
  );
}
