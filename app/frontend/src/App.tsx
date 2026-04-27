import { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { createSSEConnection, createTask, uploadZipTask, fetchRepoInfo, getTaskResult, RepoInfo, TaskResult, ToolCallEvent } from './api';
import { useI18n } from './i18n';
import HeroInput from './components/HeroInput';
import RepoPreview from './components/RepoPreview';
import PipelineView from './components/PipelineView';
import ResultCard from './components/ResultCard';
import ReplayView from './components/ReplayView';
import SettingsDrawer from './components/SettingsDrawer';
import TerminalInteractive from './components/TerminalInteractive';
import Docs from './components/Docs';
import AnalysisView from './components/AnalysisView';
import QuickInput from './components/QuickInput';
import TerminalTest from './pages/TerminalTest';
import ContainerTerminal from './pages/ContainerTerminal';
import { FeedbackDashboard } from './components/FeedbackDashboard';

export type AppState = 'idle' | 'preview' | 'running' | 'result' | 'error' | 'analysis';
export type AppView = 'main' | 'docs' | 'terminal-test' | 'container-terminal' | 'feedback';

export interface AppSettings {
  llm_model: string;
  max_turns: number;
  command_timeout: number;
  test_timeout: number;
  use_repo_dockerfile: boolean;
  use_uv: boolean;
  use_custom_plan: boolean;
  custom_llm?: {
    name: string;
    model: string;
    base_url: string;
    api_key: string;
  };
}

const DEFAULT_SETTINGS: AppSettings = {
  llm_model: 'deepseek-chat',
  max_turns: 25,
  command_timeout: 300,
  test_timeout: 600,
  use_repo_dockerfile: false,
  use_uv: false,
  use_custom_plan: false,
};

export default function App() {
  const { t, lang, setLang } = useI18n();
  const [appState, setAppState] = useState<AppState>('idle');
  const [, setRepoInput] = useState('');
  const [taskId, setTaskId] = useState<string | null>(null);
  const [repoInfo, setRepoInfo] = useState<RepoInfo | null>(null);
  const [result, setResult] = useState<TaskResult | null>(null);
  const [previousResult, setPreviousResult] = useState<TaskResult | null>(null);
  const [previousRepoName, setPreviousRepoName] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS);
  const [previewError, setPreviewError] = useState<string>('');
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [pipelineStages, setPipelineStages] = useState<Record<string, string>>({});
  const [pipelineLogs, setPipelineLogs] = useState<{ line: string; line_colored?: string; stage: string; timestamp: string }[]>([]);
  const [pipelineToolCalls, setPipelineToolCalls] = useState<ToolCallEvent[]>([]);
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    const saved = localStorage.getItem('darkMode');
    return saved !== null ? JSON.parse(saved) : true;
  });
  const [isZipUpload, setIsZipUpload] = useState(false);
  const [zipTaskId, setZipTaskId] = useState<string | null>(null);
  const [appView, setAppView] = useState<AppView>(() => {
    const hash = window.location.hash;
    if (hash === '#docs') return 'docs';
    if (hash === '#terminal-test') return 'terminal-test';
    if (hash === '#container-terminal') return 'container-terminal';
    if (hash === '#feedback') return 'feedback';
    return 'main';
  });
  const [quickInputOpen, setQuickInputOpen] = useState(false);
  const [terminalOpen, setTerminalOpen] = useState(false);
  const [replayOpen, setReplayOpen] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);

  // Handle hash-based routing
  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash;
      if (hash === '#docs') setAppView('docs');
      else if (hash === '#terminal-test') setAppView('terminal-test');
      else if (hash === '#container-terminal') setAppView('container-terminal');
      else if (hash === '#feedback') setAppView('feedback');
      else setAppView('main');
    };
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  // Apply theme
  useEffect(() => {
    document.documentElement.classList.toggle('light', !darkMode);
    localStorage.setItem('darkMode', JSON.stringify(darkMode));
  }, [darkMode]);

  // Handle quick input shortcut (Ctrl+K or Cmd+K)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setQuickInputOpen(true);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Handle hash-based routing

  const cleanup = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  const handleInputSubmit = useCallback(async (value: string) => {
    setRepoInput(value);
    setPreviewError('');
    setIsLoadingPreview(true);
    setRepoInfo(null);
    setAppState('idle');

    try {
      const info = await fetchRepoInfo(value);
      setRepoInfo(info);
      setAppState('preview');
    } catch (e: any) {
      let msg = e.message || 'Failed to fetch repo info';
      if (msg.includes('not found') || msg.includes('404')) {
        msg = `${t.repoNotFound}: "${value}". ${t.repoNotFoundTip}`;
      } else if (msg.includes('rate limit') || msg.includes('429')) {
        msg = 'GitHub API rate limit exceeded. Please wait a few minutes and try again, or provide a valid GitHub token in .env';
      } else if (msg.includes('401') || msg.includes('invalid') || msg.includes('expired')) {
        msg = 'GitHub token is invalid or expired. Please check your GITHUB_TOKEN in .env file';
      } else if (msg.includes('502') || msg.includes('network') || msg.includes('fetch')) {
        msg = t.networkError;
      }
      setPreviewError(msg);
      setAppState('error');
    } finally {
      setIsLoadingPreview(false);
    }
  }, [t]);

  const handleZipUpload = useCallback(async (file: File) => {
    setPreviewError('');
    setIsLoadingPreview(true);
    setRepoInfo(null);
    setAppState('idle');

    try {
      const task = await uploadZipTask(file, settings);
      setZipTaskId(task.task_id);
      setIsZipUpload(true);
      setRepoInfo({
        owner: 'zip',
        repo: task.repo_name,
        url: task.repo_url,
        description: `Uploaded ZIP: ${file.name}`,
        stars: 0,
        language: 'Unknown',
        topics: [],
        fork: false,
      });
      setAppState('preview');
    } catch (e: any) {
      const msg = e.message || 'Failed to upload ZIP file';
      setPreviewError(msg);
      setAppState('error');
    } finally {
      setIsLoadingPreview(false);
    }
  }, [settings]);

  const handleStartPipeline = useCallback(async () => {
    // For zip uploads, we already have a task_id from the upload
    if (isZipUpload && zipTaskId) {
      setAppState('running');
      setPipelineStages({
        cloning: 'completed',
        analyzing: 'pending',
        building: 'pending',
        configuring: 'pending',
        testing: 'pending',
      });
      setPipelineLogs([]);
      setPipelineToolCalls([]);

      try {
        setTaskId(zipTaskId);

        // Connect to SSE
        cleanup();
        const es = createSSEConnection(zipTaskId);
        eventSourceRef.current = es;

        es.addEventListener('task_started', () => {
          setPipelineStages(prev => ({ ...prev, analyzing: 'in_progress' }));
        });

        es.addEventListener('stage_update', (e) => {
          const data = JSON.parse(e.data);
          setPipelineStages(prev => ({ ...prev, [data.stage]: data.status }));
        });

        es.addEventListener('log', (e) => {
          const data = JSON.parse(e.data);
          setPipelineLogs(prev => [...prev.slice(-500), { line: data.line, line_colored: data.line_colored, stage: data.stage, timestamp: data.timestamp }]);
        });

        es.addEventListener('tool_call', (e) => {
          const data = JSON.parse(e.data);
          setPipelineToolCalls(prev => [...prev.slice(-200), data]);
        });

        es.addEventListener('error', (e: MessageEvent) => {
          const data = JSON.parse(e.data);
          setErrorMsg(data.message || 'Pipeline error');
        });

        es.addEventListener('task_completed', async (e) => {
          const data = JSON.parse(e.data);
          cleanup();
          if (data.status === 'completed') {
            try {
              const res = await getTaskResult(zipTaskId);
              setResult(res);
              setAppState('result');
            } catch {
              setResult(data.result);
              setAppState('result');
            }
          } else {
            setErrorMsg(data.error || 'Pipeline failed');
            setAppState('error');
          }
        });

        es.onerror = () => {
          console.error('SSE connection error, but continuing with polling');
        };

        // Fallback polling for completion
        const pollInterval = setInterval(async () => {
          try {
            const res = await getTaskResult(zipTaskId);
            if (res.status === 'completed' || res.status === 'failed') {
              clearInterval(pollInterval);
              cleanup();
              setResult(res);
              setAppState(res.status === 'completed' ? 'result' : 'error');
              if (res.status === 'failed') setErrorMsg(res.error || 'Pipeline failed');
            }
          } catch {
            // Not ready yet
          }
        }, 5000);

      } catch (e: any) {
        cleanup();
        setErrorMsg(e.message || 'Failed to start task');
        setAppState('error');
      }
      return;
    }

    // Regular GitHub repo flow
    if (!repoInfo) return;

    setAppState('running');
    setPipelineStages({
      cloning: 'pending',
      analyzing: 'pending',
      building: 'pending',
      configuring: 'pending',
      testing: 'pending',
    });
    setPipelineLogs([]);
    setPipelineToolCalls([]);

    try {
      const task = await createTask(repoInfo.url, settings);
      setTaskId(task.task_id);

      // Connect to SSE
      cleanup();
      const es = createSSEConnection(task.task_id);
      eventSourceRef.current = es;

      es.addEventListener('task_started', () => {
        setPipelineStages(prev => ({ ...prev, cloning: 'in_progress' }));
      });

      es.addEventListener('stage_update', (e) => {
        const data = JSON.parse(e.data);
        setPipelineStages(prev => ({ ...prev, [data.stage]: data.status }));
      });

      es.addEventListener('log', (e) => {
        const data = JSON.parse(e.data);
        setPipelineLogs(prev => [...prev.slice(-500), { line: data.line, line_colored: data.line_colored, stage: data.stage, timestamp: data.timestamp }]);
      });

      es.addEventListener('tool_call', (e) => {
        const data = JSON.parse(e.data);
        setPipelineToolCalls(prev => [...prev.slice(-200), data]);
      });

      es.addEventListener('error', (e: MessageEvent) => {
        const data = JSON.parse(e.data);
        setErrorMsg(data.message || 'Pipeline error');
      });

      es.addEventListener('task_completed', async (e) => {
        const data = JSON.parse(e.data);
        cleanup();
        if (data.status === 'completed') {
          try {
            const res = await getTaskResult(task.task_id);
            setResult(res);
            setAppState('result');
          } catch {
            setResult(data.result);
            setAppState('result');
          }
        } else {
          setErrorMsg(data.error || 'Pipeline failed');
          setAppState('error');
        }
      });

      // Handle SSE connection errors - but don't cleanup, just log
      es.onerror = () => {
        console.error('SSE connection error, but continuing with polling');
        // Don't cleanup - let polling handle it
      };

      // Fallback polling for completion
      const pollInterval = setInterval(async () => {
        try {
          const res = await getTaskResult(task.task_id);
          if (res.status === 'completed' || res.status === 'failed') {
            clearInterval(pollInterval);
            cleanup();
            setResult(res);
            setAppState(res.status === 'completed' ? 'result' : 'error');
            if (res.status === 'failed') setErrorMsg(res.error || 'Pipeline failed');
          }
        } catch {
          // Not ready yet
        }
      }, 5000);

    } catch (e: any) {
      cleanup();
      setErrorMsg(e.message || 'Failed to start task');
      setAppState('error');
    }
  }, [repoInfo, settings, cleanup]);

  const handleAnalyze = useCallback(() => {
    if (!repoInfo) return;
    setAppState('analysis');
  }, [repoInfo]);

  const handleReset = useCallback(() => {
    cleanup();
    // Save current result before resetting
    if (result) {
      setPreviousResult(result);
      setPreviousRepoName(repoInfo ? `${repoInfo.owner}/${repoInfo.repo}` : '');
    }
    setAppState('idle');
    setRepoInput('');
    setRepoInfo(null);
    setTaskId(null);
    setZipTaskId(null);
    setIsZipUpload(false);
    setResult(null);
    setErrorMsg('');
    setPipelineStages({});
    setPipelineLogs([]);
  }, [cleanup, result, repoInfo]);

  useEffect(() => {
    return cleanup;
  }, [cleanup]);

  return appView === 'docs' ? (
    <Docs />
  ) : appView === 'terminal-test' ? (
    <TerminalTest />
  ) : appView === 'container-terminal' ? (
    <ContainerTerminal />
  ) : appView === 'feedback' ? (
    <FeedbackDashboard />
  ) : (
    <div className="min-h-screen bg-gradient-animated">
      {/* Background decorative elements */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] rounded-full blur-[100px]" style={{ backgroundColor: 'var(--accent-violet-dim)' }} />
        <div className="absolute bottom-[-20%] right-[-10%] w-[50%] h-[50%] rounded-full blur-[100px]" style={{ backgroundColor: 'var(--accent-cyan-dim)' }} />
      </div>

      <div className="relative z-10 min-h-screen">
        {/* Header */}
        <header className="flex items-center justify-between px-8 py-6">
          <span className="font-semibold text-2xl text-text-primary tracking-tight">RunAnyThing</span>
          <div className="flex items-center gap-3">
            <button
              onClick={() => window.location.hash = '#container-terminal'}
              className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-base font-medium transition-all duration-200"
              style={{ backgroundColor: 'var(--accent-green-dim)', color: 'var(--accent-green)', border: '1px solid rgba(34,197,94,0.3)' }}
              title="Container Terminal"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              <span className="hidden sm:inline">{lang === 'en' ? 'Containers' : '容器'}</span>
            </button>
            <button
              onClick={() => window.location.hash = '#docs'}
              className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-base font-medium transition-all duration-200"
              style={{ backgroundColor: 'var(--accent-violet-dim)', color: 'var(--accent-violet)', border: '1px solid rgba(139,92,246,0.3)' }}
              title="Documentation"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
              </svg>
              <span className="hidden sm:inline">{lang === 'en' ? 'Help' : '帮助'}</span>
            </button>
            <button
              onClick={() => window.location.hash = '#feedback'}
              className="p-2.5 rounded-lg glass-card hover:border-accent-cyan transition-all duration-200"
              title="Feedback Dashboard"
            >
              <svg className="w-6 h-6 text-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 8h10M7 12h4m1 8l-4-2H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 2z" />
              </svg>
            </button>
            {/* Language toggle */}
            <button
              onClick={() => setLang(lang === 'en' ? 'zh' : 'en')}
              className="p-2.5 rounded-lg glass-card hover:border-accent-cyan transition-all duration-200 text-sm font-bold"
              title="Toggle Language"
              style={{ color: 'var(--text-secondary)', minWidth: '40px' }}
            >
              {lang === 'en' ? '中' : 'EN'}
            </button>
            {/* Theme toggle */}
            <button
              onClick={() => setDarkMode(d => !d)}
              className="p-2.5 rounded-lg glass-card hover:border-accent-cyan transition-all duration-200"
              title={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {darkMode ? (
                <svg className="w-6 h-6 text-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
                </svg>
              ) : (
                <svg className="w-6 h-6 text-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
                </svg>
              )}
            </button>
            <button
              onClick={() => setSettingsOpen(true)}
              className="p-2.5 rounded-lg glass-card hover:border-accent-cyan transition-all duration-200"
            >
              <svg className="w-6 h-6 text-text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
            </button>
          </div>
        </header>

        {/* Main content */}
        <main className="px-4 md:px-8 max-w-5xl mx-auto">
          <AnimatePresence mode="wait">
            {(appState === 'idle' || appState === 'preview' || appState === 'error') && (
              <motion.div
                key="hero"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ duration: 0.3 }}
              >
                {appState === 'error' && (errorMsg || previewError) && (
                  <motion.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mb-4 p-4 rounded-xl glass-card text-center" style={{ borderColor: 'var(--status-red)', borderWidth: 1, borderStyle: 'solid' }}
                  >
                    <p className="text-sm" style={{ color: 'var(--status-red)' }}>{errorMsg || previewError}</p>
                  </motion.div>
                )}
                <HeroInput
                  onSubmit={handleInputSubmit}
                  onZipUpload={handleZipUpload}
                  isLoading={isLoadingPreview}
                />
                {appState === 'preview' && repoInfo && (
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.1 }}
                  >
                    <RepoPreview
                      repo={repoInfo}
                      onStart={handleStartPipeline}
                      onChangeInput={() => {
                        setAppState('idle');
                        setRepoInfo(null);
                      }}
                      onAnalyze={handleAnalyze}
                    />
                  </motion.div>
                )}

                {/* Previous result - show when returning from result state */}
                {(appState === 'idle' || appState === 'preview') && previousResult && (
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.1 }}
                    className="mt-8"
                  >
                    <div className="flex items-center gap-3 mb-4">
                      <div className="flex-1 h-px" style={{ background: 'linear-gradient(to right, transparent, var(--border-glass), transparent)' }} />
                      <span className="text-xs text-text-muted">Previous Result</span>
                      <div className="flex-1 h-px" style={{ background: 'linear-gradient(to right, transparent, var(--border-glass), transparent)' }} />
                    </div>

                    <div
                      className="glass-card rounded-2xl p-5 cursor-pointer hover:border-accent-cyan/40 transition-all group"
                      onClick={() => {
                        setResult(previousResult);
                        setRepoInfo({ owner: previousRepoName.split('/')[0], repo: previousRepoName.split('/')[1] || previousRepoName, url: `https://github.com/${previousRepoName}`, stars: 0, language: '', description: '', topics: [], fork: false });
                        setAppState('result');
                        setPreviousResult(null);
                      }}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                          {/* Status icon */}
                          <div
                            className="w-10 h-10 rounded-xl flex items-center justify-center"
                            style={{
                              backgroundColor: previousResult.status === 'completed'
                                ? 'rgba(59, 130, 246, 0.15)'
                                : 'rgba(71, 85, 105, 0.15)',
                            }}
                          >
                            {previousResult.status === 'completed' ? (
                              <svg className="w-5 h-5 text-status-blue" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                              </svg>
                            ) : (
                              <svg className="w-5 h-5 text-text-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                              </svg>
                            )}
                          </div>

                          <div>
                            <div className="text-sm font-semibold text-text-primary">{previousRepoName}</div>
                            <div className="flex items-center gap-2 mt-1">
                              {/* Status badge */}
                              <span
                                className="text-xs px-2 py-0.5 rounded-full font-medium"
                                style={{
                                  backgroundColor: previousResult.status === 'completed'
                                    ? 'rgba(59, 130, 246, 0.15)'
                                    : 'rgba(71, 85, 105, 0.15)',
                                  color: previousResult.status === 'completed'
                                    ? 'var(--status-blue)'
                                    : 'var(--text-muted)',
                                }}
                              >
                                {previousResult.status === 'completed' ? 'ACTIVE' : 'STOPPED'}
                              </span>
                              {previousResult.language && (
                                <span className="text-xs text-text-muted">{previousResult.language}</span>
                              )}
                              {previousResult.test_passed !== undefined && (
                                <span className="text-xs" style={{ color: previousResult.test_passed ? 'var(--status-green)' : 'var(--status-red)' }}>
                                  {previousResult.test_passed ? '✓ Tests passed' : '✗ Tests failed'}
                                </span>
                              )}
                            </div>
                          </div>
                        </div>

                        {/* Arrow */}
                        <svg className="w-5 h-5 text-text-muted group-hover:text-accent-cyan transition-colors flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5l7 7-7 7" />
                        </svg>
                      </div>

                      {/* Preview row */}
                      {previousResult.dockerfile_content && (
                        <div className="mt-4 p-3 rounded-xl" style={{ backgroundColor: 'var(--bg)' }}>
                          <div className="text-xs text-text-muted mb-1">Dockerfile preview</div>
                          <pre className="text-xs font-mono text-text-secondary truncate" style={{ maxHeight: '2.5rem', overflow: 'hidden' }}>
                            {previousResult.dockerfile_content.split('\n').slice(0, 2).join('\n')}
                          </pre>
                        </div>
                      )}
                    </div>
                  </motion.div>
                )}
              </motion.div>
            )}

            {appState === 'running' && (
              <motion.div
                key="pipeline"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.3 }}
              >
                <PipelineView
                  stages={pipelineStages}
                  logs={pipelineLogs}
                  toolCalls={pipelineToolCalls}
                  repoName={repoInfo ? `${repoInfo.owner}/${repoInfo.repo}` : ''}
                  onCancel={handleReset}
                />
              </motion.div>
            )}

            {appState === 'result' && result && (
              <motion.div
                key="result"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4 }}
              >
                <ResultCard
                  result={result}
                  repoName={repoInfo ? `${repoInfo.owner}/${repoInfo.repo}` : ''}
                  taskId={taskId || ''}
                  onReset={handleReset}
                  onOpenTerminal={() => setTerminalOpen(true)}
                  onOpenReplay={() => setReplayOpen(true)}
                />
              </motion.div>
            )}

            {appState === 'analysis' && repoInfo && (
              <motion.div
                key="analysis"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4 }}
              >
                <AnalysisView
                  repoName={`${repoInfo.owner}/${repoInfo.repo}`}
                  onBack={() => setAppState('preview')}
                />
              </motion.div>
            )}
          </AnimatePresence>
        </main>
      </div>

      <SettingsDrawer
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onChange={setSettings}
      />

      <QuickInput
        isOpen={quickInputOpen}
        onClose={() => setQuickInputOpen(false)}
        onSubmit={handleInputSubmit}
      />

      <AnimatePresence>
        {terminalOpen && taskId && repoInfo && (
          <TerminalInteractive
            taskId={taskId}
            repoName={`${repoInfo.owner}/${repoInfo.repo}`}
            onClose={() => setTerminalOpen(false)}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {replayOpen && result && repoInfo && (
          <ReplayView
            result={result}
            repoName={`${repoInfo.owner}/${repoInfo.repo}`}
            onClose={() => setReplayOpen(false)}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
