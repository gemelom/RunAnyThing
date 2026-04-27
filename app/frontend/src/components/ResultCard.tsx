import { useState } from 'react';
import { motion } from 'framer-motion';
import { TaskResult } from '../api';
import { useI18n } from '../i18n';
import { STAGE_META } from '../constants';
import { FeedbackForm } from './FeedbackForm';

interface Props {
  result: TaskResult;
  repoName: string;
  taskId: string;
  onReset: () => void;
  onOpenTerminal?: () => void;
  onOpenReplay?: () => void;
}

function formatToolLabel(toolName: string): string {
  return toolName.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

function formatStageLabel(stage: string, t: Record<string, string>): string {
  const meta = STAGE_META[stage];
  return meta ? t[meta.labelKey] || stage : stage;
}

function formatToolArgs(toolArgs: Record<string, unknown>): string {
  const entries = Object.entries(toolArgs || {});
  if (entries.length === 0) return '{}';
  return JSON.stringify(toolArgs, null, 2);
}

export default function ResultCard({ result, repoName, taskId, onReset, onOpenTerminal, onOpenReplay }: Props) {
  const { t } = useI18n();
  const isSuccess = result.status === 'completed';
  const testPassed = result.test_passed;
  const [copied, setCopied] = useState(false);
  const [testOpen, setTestOpen] = useState(false);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(false);
  const toolUsage = Object.values(
    (result.tool_calls || []).reduce<Record<string, { name: string; count: number; calls: typeof result.tool_calls }>>((acc, tool) => {
      const key = tool.tool_name;
      if (!acc[key]) {
        acc[key] = {
          name: key,
          count: 0,
          calls: [],
        };
      }
      acc[key].count += 1;
      acc[key].calls.push(tool);
      return acc;
    }, {})
  ).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
  const finishToolCalls = (result.tool_calls || []).filter((tool) => tool.tool_name === 'finish');
  const latestFinishTool = finishToolCalls[finishToolCalls.length - 1];
  const finishSummaryRaw = latestFinishTool?.tool_args?.summary;
  const displayedTestSummary =
    typeof finishSummaryRaw === 'string'
      ? finishSummaryRaw
      : finishSummaryRaw != null
        ? JSON.stringify(finishSummaryRaw, null, 2)
        : result.test_summary;

  const handleDownloadDockerfile = () => {
    if (!result.dockerfile_content) return;
    const blob = new Blob([result.dockerfile_content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'Dockerfile';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadTest = () => {
    if (!displayedTestSummary) return;
    const blob = new Blob([displayedTestSummary], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'test_output.txt';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCopyDockerfile = async () => {
    if (!result.dockerfile_content) return;
    await navigator.clipboard.writeText(result.dockerfile_content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="py-8 max-w-3xl mx-auto">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="text-center mb-8"
      >
        <div className={`inline-flex items-center justify-center w-16 h-16 rounded-2xl mb-4
          ${isSuccess
            ? 'border'
            : 'border'}`}
          style={{
            borderColor: isSuccess ? 'var(--status-green)' : 'var(--status-red)',
            backgroundColor: isSuccess ? 'rgba(74, 222, 128, 0.1)' : 'rgba(248, 113, 113, 0.1)',
          }}
        >
          {isSuccess ? (
            <svg className="w-8 h-8 text-status-green" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          ) : (
            <svg className="w-8 h-8 text-status-red" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          )}
        </div>
        <h2 className="text-2xl font-semibold text-text-primary">
          {isSuccess ? t.pipelineComplete : t.pipelineFailed}
        </h2>
        <p className="text-text-secondary text-sm mt-1">{repoName}</p>
      </motion.div>

      {/* Main card */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="glass-card rounded-2xl p-6 glow-border"
      >
        {/* Stats grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="rounded-xl bg-bg-secondary p-4 border border-border-glass">
            <div className="text-xs text-text-muted mb-1">{t.language}</div>
            <div className="text-sm font-medium text-text-primary">{result.language || '—'}</div>
          </div>
          <div className="rounded-xl bg-bg-secondary p-4 border border-border-glass">
            <div className="text-xs text-text-muted mb-1">{t.baseImage}</div>
            <div className="text-sm font-medium text-text-primary truncate" title={result.base_image || ''}>
              {result.base_image ? result.base_image.split(':')[0]?.split('/').pop() || result.base_image : '—'}
            </div>
          </div>
          <div className="rounded-xl bg-bg-secondary p-4 border border-border-glass">
            <div className="text-xs text-text-muted mb-1">{t.framework}</div>
            <div className="text-sm font-medium text-text-primary">{result.framework || '—'}</div>
          </div>
          <div className="rounded-xl bg-bg-secondary p-4 border border-border-glass">
            <div className="text-xs text-text-muted mb-1">{t.tests}</div>
            <div className={`text-sm font-medium ${testPassed === true ? 'text-status-green' : testPassed === false ? 'text-status-red' : 'text-text-secondary'}`}>
              {testPassed === true ? t.testPassed : testPassed === false ? t.testFailed : '—'}
            </div>
          </div>
        </div>

        {/* Configuration Summary */}
        {result.memory_summary && (
          <div className="mb-6 rounded-xl bg-bg-secondary border border-border-glass overflow-hidden">
            <button
              onClick={() => setSummaryOpen(!summaryOpen)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-bg-secondary/60 transition-colors"
            >
              <div className="flex items-center gap-2">
                <span className="text-sm text-text-muted">{t.configurationSummary}</span>
              </div>
              <svg className={`w-4 h-4 text-text-muted transition-transform ${summaryOpen ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>
            {summaryOpen && (
              <div className="px-4 pb-4">
                <div className="prose prose-sm max-w-none rounded-lg p-4" style={{ backgroundColor: 'var(--bg)', color: 'var(--text-primary)' }}>
                  <pre className="text-xs font-mono rounded-lg p-4 max-h-96 overflow-y-auto whitespace-pre-wrap leading-relaxed" style={{ backgroundColor: 'var(--bg)', color: 'var(--text-secondary)', border: '1px solid var(--border-glass)' }}>
                    {result.memory_summary}
                  </pre>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Test summary - collapsible */}
        {displayedTestSummary && (
          <div className="mb-6 rounded-xl bg-bg-secondary border border-border-glass overflow-hidden">
            <button
              onClick={() => setTestOpen(!testOpen)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-bg-secondary/60 transition-colors"
            >
              <div className="flex items-center gap-2">
                <span className="text-sm text-text-muted">{t.testOutput}</span>
              </div>
              <div className="flex items-center gap-2">
                {testPassed !== null && (
                  <span className={`text-xs px-2 py-0.5 rounded ${testPassed ? 'bg-status-green/10 text-status-green' : 'bg-status-red/10 text-status-red'}`}>
                    {testPassed ? t.testPassed.split(' ')[1] : t.testFailed.split(' ')[1]}
                  </span>
                )}
                <svg className={`w-4 h-4 text-text-muted transition-transform ${testOpen ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </div>
            </button>
            {testOpen && (
              <div className="px-4 pb-4">
                <pre className="text-xs font-mono rounded-lg p-4 max-h-64 overflow-y-auto whitespace-pre-wrap leading-relaxed" style={{ backgroundColor: 'var(--bg)', color: 'var(--text-primary)', border: '1px solid var(--status-green)' }}>
                  {displayedTestSummary}
                </pre>
                <button
                  onClick={handleDownloadTest}
                  className="mt-2 flex items-center gap-1.5 text-xs text-text-muted hover:text-accent-cyan transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                  {t.downloadTestOutput}
                </button>
              </div>
            )}
          </div>
        )}

        {/* Tools used */}
        {toolUsage.length > 0 && (
          <div className="mb-6 rounded-xl bg-bg-secondary border border-border-glass overflow-hidden">
            <button
              onClick={() => setToolsOpen(!toolsOpen)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-bg-secondary/60 transition-colors"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-sm text-text-muted">{t.toolsUsed}</span>
                <span className="text-xs text-text-muted">
                  {toolUsage.length} {t.uniqueTools} / {result.tool_calls.length} {t.totalCalls}
                </span>
              </div>
              <svg className={`w-4 h-4 text-text-muted transition-transform ${toolsOpen ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>
            {toolsOpen && (
              <div className="px-4 pb-4 space-y-3">
                {toolUsage.map((tool) => (
                  <div key={tool.name} className="rounded-lg bg-bg border border-border-glass overflow-hidden">
                    <div className="flex items-center justify-between gap-3 px-3 py-3">
                      <div className="min-w-0 text-xs font-mono text-text-primary break-all">
                        {formatToolLabel(tool.name)}
                      </div>
                      <div className="text-xs px-2 py-1 rounded border border-border-glass text-text-secondary whitespace-nowrap">
                        {tool.count}x
                      </div>
                    </div>
                    <div className="border-t border-border-glass">
                      {tool.calls.map((call, index) => (
                        <div key={`${tool.name}-${call.timestamp}-${index}`} className="px-3 py-3 border-b border-border-glass last:border-b-0">
                          <div className="flex flex-wrap items-center gap-2 mb-2">
                            <span className="text-xs text-text-primary">{formatStageLabel(call.stage, t as Record<string, string>)}</span>
                            <span className="text-xs text-text-muted">{new Date(call.timestamp).toLocaleString()}</span>
                          </div>
                          <pre className="text-xs font-mono rounded-lg p-3 overflow-x-auto whitespace-pre-wrap leading-relaxed" style={{ backgroundColor: 'var(--bg)', color: 'var(--text-secondary)', border: '1px solid var(--border-glass)' }}>
                            {formatToolArgs(call.tool_args)}
                          </pre>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Dockerfile preview */}
        {result.dockerfile_content && (
          <div className="mb-6">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-text-muted">{t.generatedDockerfile}</span>
              <div className="flex items-center gap-2">
                <button
                  onClick={handleCopyDockerfile}
                  className="flex items-center gap-1.5 text-xs text-text-muted hover:text-accent-cyan transition-colors"
                >
                  {copied ? (
                    <>
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                      </svg>
                      {t.copied}
                    </>
                  ) : (
                    <>
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                      {t.copy}
                    </>
                  )}
                </button>
                <button
                  onClick={handleDownloadDockerfile}
                  className="flex items-center gap-1.5 text-xs text-text-muted hover:text-accent-cyan transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                  {t.download}
                </button>
              </div>
            </div>
            <div className="rounded-xl border overflow-hidden" style={{ backgroundColor: 'var(--bg)', borderColor: 'var(--action-tool)' }}>
              <pre className="p-4 text-xs font-mono overflow-x-auto whitespace-pre max-h-96" style={{ color: 'var(--action-tool)' }}>
                {result.dockerfile_content}
              </pre>
            </div>
          </div>
        )}

        {/* Error */}
        {result.error && (
          <div className="mb-6 p-4 rounded-xl border" style={{ backgroundColor: 'rgba(248,113,113,0.1)', borderColor: 'var(--status-red)' }}>
            <div className="text-xs text-status-red mb-1">{t.errorDetails}</div>
            <p className="text-sm" style={{ color: 'rgba(248,113,113,0.8)' }}>{result.error}</p>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-3 pt-2 border-t border-border-glass">
          <button
            onClick={onReset}
            className="flex-1 py-3 rounded-xl font-medium text-sm transition-all duration-200
              bg-gradient-to-r from-accent-cyan to-accent-violet
              hover:shadow-lg"
          >
            {t.configureAnother}
          </button>
          {onOpenReplay && result.logs && result.logs.length > 0 && (
            <button
              onClick={onOpenReplay}
              className="px-5 py-3 rounded-xl font-medium text-sm border border-border-glass
                text-text-secondary hover:text-text-primary hover:border-accent-cyan transition-all
                flex items-center gap-2"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.828 14.828a4 4 0 01-5.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              {t.replay}
            </button>
          )}
          {onOpenTerminal && (
            <button
              onClick={onOpenTerminal}
              className="px-5 py-3 rounded-xl font-medium text-sm border border-border-glass
                text-text-secondary hover:text-text-primary hover:border-accent-violet transition-all
                flex items-center gap-2"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              {t.terminal}
            </button>
          )}
          {result.dockerfile_content && (
            <button
              onClick={handleDownloadDockerfile}
              className="px-5 py-3 rounded-xl font-medium text-sm border border-border-glass
                text-text-secondary hover:text-text-primary hover:border-accent-cyan transition-all"
            >
              {t.downloadDockerfile}
            </button>
          )}
        </div>

        {/* Feedback Form */}
        <FeedbackForm
          taskId={taskId}
          repoName={repoName}
          status={result.status}
          errorMessage={result.error || undefined}
        />
      </motion.div>
    </div>
  );
}
