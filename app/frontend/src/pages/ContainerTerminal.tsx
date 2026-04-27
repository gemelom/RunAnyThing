import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { listContainers, executeInDockerContainer, Container } from '../api';
import { useI18n } from '../i18n';

const DEFAULT_CONTAINER = {
  id: 'streamlit_streamlit_example',
  name: 'streamlit_streamlit_example',
  image: 'streamlit:latest',
  status: 'running',
  created: new Date().toISOString(),
};

export default function ContainerTerminal() {
  const [containers, setContainers] = useState<Container[]>([]);
  const [selectedContainer, setSelectedContainer] = useState<Container>(DEFAULT_CONTAINER);
  const [isLoadingContainers, setIsLoadingContainers] = useState(true);
  const [output, setOutput] = useState<string>('');
  const [input, setInput] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const outputEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const { t } = useI18n();

  // Load containers on mount
  useEffect(() => {
    loadContainers();
  }, []);

  const loadContainers = async () => {
    setIsLoadingContainers(true);
    try {
      const list = await listContainers();
      setContainers(list);

      // Try to find streamlit container, otherwise use first one or default
      const streamlitContainer = list.find(c => c.name.includes('streamlit'));
      if (streamlitContainer) {
        setSelectedContainer(streamlitContainer);
      } else if (list.length > 0) {
        setSelectedContainer(list[0]);
      }
    } catch (error) {
      console.error('Failed to load containers:', error);
      // Use default container even if API fails
      setSelectedContainer(DEFAULT_CONTAINER);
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
    }
  }, [selectedContainer]);

  const handleSelectContainer = (container: Container) => {
    setSelectedContainer(container);
    setOutput('');
    setHistory([]);
    setHistoryIndex(-1);
    setInput('');
  };

  const handleExecute = async () => {
    if (!input.trim() || !selectedContainer) return;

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
      const result = await executeInDockerContainer(selectedContainer.id, command);
      const resultLine = `[${new Date().toLocaleTimeString()}] ${result.output}`;
      setOutput(prev => prev + resultLine + '\n');
      if (result.error && result.exit_code !== 0) {
        const errorLine = `[${new Date().toLocaleTimeString()}] Error: ${result.error}`;
        setOutput(prev => prev + errorLine + '\n');
      }
    } catch (error) {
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
    a.download = `container-${selectedContainer?.name || 'terminal'}-${new Date().toISOString().split('T')[0]}.log`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-4">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-6"
        >
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-3xl font-bold text-white mb-2">{t.containerTerminal}</h1>
              <p className="text-slate-400">{t.typeCommandsToExecute}</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => window.location.hash = ''}
                className="px-3 py-2 rounded-lg bg-slate-700/50 hover:bg-slate-600/50 text-slate-300 text-sm font-mono transition-colors border border-slate-600/50"
              >
                ← {t.back}
              </button>
              <button
                onClick={loadContainers}
                className="px-3 py-2 rounded-lg bg-slate-700/50 hover:bg-slate-600/50 text-slate-300 text-sm font-mono transition-colors border border-slate-600/50"
                disabled={isLoadingContainers}
              >
                {isLoadingContainers ? t.loading : t.refresh}
              </button>
            </div>
          </div>
        </motion.div>

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* Container List */}
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.1 }}
            className="lg:col-span-1"
          >
            <div className="rounded-xl overflow-hidden border border-slate-600/50 bg-slate-900/50 backdrop-blur-sm h-full">
              <div className="px-6 py-4 border-b border-slate-600/50 bg-slate-800/50">
                <h2 className="text-sm font-semibold text-slate-200">
                  {t.containers} ({containers.length > 0 ? containers.length : 'default'})
                </h2>
              </div>

              <div className="max-h-[500px] overflow-y-auto">
                {isLoadingContainers ? (
                  <div className="p-4 text-center text-slate-500">{t.loading}</div>
                ) : containers.length === 0 ? (
                  <div className="p-4">
                    <div className="text-center text-slate-500 mb-4">{t.noContainersFound}</div>
                    <button
                      onClick={() => handleSelectContainer(DEFAULT_CONTAINER)}
                      className={`w-full text-left px-4 py-3 transition-colors rounded-lg ${
                        selectedContainer?.id === DEFAULT_CONTAINER.id
                          ? 'bg-slate-700/50 border-l-2 border-cyan-500'
                          : 'hover:bg-slate-800/50'
                      }`}
                    >
                      <div className="text-sm font-mono text-slate-200 truncate">
                        {DEFAULT_CONTAINER.name}
                      </div>
                      <div className="text-xs text-slate-500 mt-1 truncate">
                        {DEFAULT_CONTAINER.image}
                      </div>
                      <div className="flex items-center gap-2 mt-2">
                        <div className="w-2 h-2 rounded-full bg-green-500" />
                        <span className="text-xs text-slate-500">default</span>
                      </div>
                    </button>
                  </div>
                ) : (
                  <div className="divide-y divide-slate-700/50">
                    {containers.map(container => (
                      <button
                        key={container.id}
                        onClick={() => handleSelectContainer(container)}
                        className={`w-full text-left px-4 py-3 transition-colors ${
                          selectedContainer?.id === container.id
                            ? 'bg-slate-700/50 border-l-2 border-cyan-500'
                            : 'hover:bg-slate-800/50'
                        }`}
                      >
                        <div className="text-sm font-mono text-slate-200 truncate">
                          {container.name}
                        </div>
                        <div className="text-xs text-slate-500 mt-1 truncate">
                          {container.image}
                        </div>
                        <div className="flex items-center gap-2 mt-2">
                          <div
                            className={`w-2 h-2 rounded-full ${
                              container.status.includes('running')
                                ? 'bg-green-500'
                                : 'bg-yellow-500'
                            }`}
                          />
                          <span className="text-xs text-slate-500">{container.status}</span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </motion.div>

          {/* Terminal */}
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.1 }}
            className="lg:col-span-3"
          >
            <motion.div
              key="terminal"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="rounded-xl overflow-hidden border border-slate-600/50 bg-slate-900/50 backdrop-blur-sm shadow-2xl flex flex-col h-[600px]"
            >
              {/* Terminal Header */}
              <div className="flex items-center justify-between px-6 py-4 border-b border-slate-600/50 bg-slate-800/50">
                <div className="flex items-center gap-3">
                  <div className="flex gap-2">
                    <div className="w-3 h-3 rounded-full bg-red-500/70" />
                    <div className="w-3 h-3 rounded-full bg-yellow-500/70" />
                    <div className="w-3 h-3 rounded-full bg-green-500/70" />
                  </div>
                  <span className="text-sm text-slate-400 ml-2">{selectedContainer.name}</span>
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
                className="flex-1 overflow-y-auto p-6 font-mono text-sm bg-slate-950/50"
                style={{ backgroundColor: '#0f172a' }}
              >
                <div className="whitespace-pre-wrap break-words text-slate-300">
                  {output || (
                    <div className="text-slate-500">
                      <div>Connected to {selectedContainer.name}</div>
                      <div>{t.typeCommandsToExecute}</div>
                      <div>{t.useArrowKeysForHistory}</div>
                      <div className="mt-4 text-slate-600">{t.readyForInput}</div>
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
                    placeholder={t.enterCommand}
                    className="flex-1 bg-transparent outline-none font-mono text-sm text-slate-200 placeholder-slate-600"
                  />
                  {isLoading && (
                    <div className="flex items-center gap-2">
                      <div className="w-2 h-2 rounded-full bg-yellow-500 animate-pulse" />
                      <span className="text-xs text-slate-500">{t.executing}</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Footer */}
              <div className="px-6 py-3 text-xs text-slate-500 bg-slate-800/30 border-t border-slate-600/50">
                <div className="flex items-center justify-between">
                  <span>{t.pressEnterToExecute}</span>
                  <span>{t.actions}: {history.length}</span>
                </div>
              </div>
            </motion.div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
