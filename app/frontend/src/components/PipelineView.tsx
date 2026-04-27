import { useState, useRef, useEffect, useMemo } from 'react';
import { motion } from 'framer-motion';
import Ansi from 'ansi-to-html';
import StageCard from './StageCard';
import { useI18n } from '../i18n';
import { STAGE_ORDER, STAGE_META } from '../constants';
import type { ToolCallEvent } from '../api';

interface Props {
  stages: Record<string, string>;
  logs: { line: string; line_colored?: string; stage: string; timestamp: string }[];
  toolCalls: ToolCallEvent[];
  repoName: string;
  onCancel: () => void;
}

const ACTION_TYPES = {
  phase:   { emoji: '🔄', label: 'Phase', desc: 'Pipeline phase', colorVar: 'var(--action-phase)' },
  tool:    { emoji: '🔧', label: 'Tool',   desc: 'Agent action',   colorVar: 'var(--action-tool)' },
};

const TOOL_ICONS: Record<string, string> = {
  'write_file': '✍️',
  'bash': '💻',
  'finish': '🏁',
  'search_web': '🌐',
  'retrieve_image': '🧭',
  'change_image': '🐳',
  'retrieve_issue': '🩺',
  'default': '⚙️',
};

type Action =
  | { type: 'phase'; step: 0; label: string; timestamp: string }
  | { type: 'tool'; step: number; label: string; timestamp: string; tool: ToolCallEvent };

function getToolIcon(toolName: string): string {
  return TOOL_ICONS[toolName] || TOOL_ICONS.default;
}

function formatToolLabel(toolName: string): string {
  return toolName.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

function formatToolArgs(tool: ToolCallEvent): string {
  if (tool.tool_name === 'bash') {
    const command = typeof tool.tool_args.command === 'string' ? tool.tool_args.command : '';
    const timeout = typeof tool.tool_args.timeout === 'number' ? tool.tool_args.timeout : null;
    if (!command) return '';
    return timeout ? `${command}\n# timeout=${timeout}s` : command;
  }

  const entries = Object.entries(tool.tool_args || {});
  if (entries.length === 0) return '';
  return entries.map(([key, value]) => `${key}: ${typeof value === 'string' ? value : JSON.stringify(value)}`).join('\n');
}

function extractActions(
  logs: { line: string; line_colored?: string; stage: string; timestamp: string }[],
  toolCalls: ToolCallEvent[]
): Action[] {
  const events: Array<{ kind: 'phase'; label: string; timestamp: string } | { kind: 'tool'; tool: ToolCallEvent; timestamp: string }> = [];
  let lastPhase = '';

  for (const log of logs) {
    const line = (log.line || log.line_colored || '').trim();
    if (!line) continue;
    const phaseMatch = line.match(/Starting execution:\s*(Phase \d+[:：]\s*.+)/);
    if (!phaseMatch) continue;
    const phase = phaseMatch[1].replace(/[🚀🔥⚡✨]+/g, '').trim();
    if (phase === lastPhase) continue;
    lastPhase = phase;
    events.push({ kind: 'phase', label: phase, timestamp: log.timestamp });
  }

  for (const tool of toolCalls) {
    events.push({ kind: 'tool', tool, timestamp: tool.timestamp });
  }

  events.sort((a, b) => a.timestamp.localeCompare(b.timestamp));

  const actions: Action[] = [];
  let stepCount = 0;
  for (const event of events) {
    if (event.kind === 'phase') {
      stepCount = 0;
      actions.push({ type: 'phase', step: 0, label: event.label, timestamp: event.timestamp });
      continue;
    }

    stepCount += 1;
    actions.push({
      type: 'tool',
      step: stepCount,
      label: formatToolLabel(event.tool.tool_name),
      timestamp: event.timestamp,
      tool: event.tool,
    });
  }

  return actions;
}

function ActionIcon({ type }: { type: 'phase' | 'tool' }) {
  const info = ACTION_TYPES[type];
  return (
    <span
      className="inline-flex items-center justify-center w-6 h-6 rounded text-xs font-bold"
      style={{ color: info.colorVar }}
      title={`${info.label}: ${info.desc}`}
    >
      {info.emoji}
    </span>
  );
}

function ActionLegend() {
  return (
    <span
      className="inline-flex items-center justify-center w-4 h-4 rounded-full text-xs cursor-help"
      style={{ backgroundColor: 'var(--border-glass)', color: 'var(--text-muted)' }}
      title="🔄 Phase = pipeline stage  •  🔧 Tool = agent action"
    >
      ?
    </span>
  );
}

export default function PipelineView({ stages, logs, toolCalls, repoName, onCancel }: Props) {
  const { t } = useI18n();
  const [expandedStage, setExpandedStage] = useState<string | null>(null);
  const [autoScroll, setAutoScroll] = useState(true);
  const [autoScrollActions, setAutoScrollActions] = useState(true);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const actionsEndRef = useRef<HTMLDivElement>(null);

  const ansi = useMemo(
    () =>
      new Ansi({
        colors: {
          0: '#1a1a2e',
          1: '#ef4444',
          2: '#22c55e',
          3: '#eab308',
          4: '#3b82f6',
          5: '#a855f7',
          6: '#06b6d4',
          7: '#ffffff',
          8: '#71717a',
          9: '#f87171',
          10: '#4ade80',
          11: '#facc15',
          12: '#60a5fa',
          13: '#c084fc',
          14: '#22d3ee',
          15: '#f8fafc',
        },
      }),
    []
  );

  const actions = useMemo(() => extractActions(logs, toolCalls), [logs, toolCalls]);

  useEffect(() => {
    if (autoScroll && logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs, autoScroll]);

  useEffect(() => {
    if (autoScrollActions && actionsEndRef.current) {
      actionsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [actions, autoScrollActions]);

  const handleScrollLogs = (e: React.UIEvent<HTMLDivElement>) => {
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget;
    setAutoScroll(scrollHeight - scrollTop - clientHeight < 50);
  };

  const handleScrollActions = (e: React.UIEvent<HTMLDivElement>) => {
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget;
    setAutoScrollActions(scrollHeight - scrollTop - clientHeight < 50);
  };

  return (
    <div className="py-8">
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="text-center mb-8"
      >
        <h2 className="text-2xl font-semibold text-text-primary mb-1">
          {t.runningPipeline}
        </h2>
        <p className="text-text-secondary text-sm">{repoName}</p>
      </motion.div>

      {/* Stages */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-3 mb-6">
        {STAGE_ORDER.map((stageKey, i) => {
          const meta = STAGE_META[stageKey];
          const status = stages[stageKey] || 'pending';
          return (
            <motion.div
              key={stageKey}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.08 }}
            >
              <StageCard
                emoji={meta.emoji}
                label={t[meta.labelKey as keyof typeof t] as string}
                status={status}
                isActive={status === 'in_progress'}
                isExpanded={expandedStage === stageKey}
                onToggle={() => setExpandedStage(expandedStage === stageKey ? null : stageKey)}
              />
            </motion.div>
          );
        })}
      </div>

      {/* Two-panel log view - larger panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        {/* Left: Full Log */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          className="glass-card rounded-2xl overflow-hidden glow-border"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-border-glass">
            <div className="flex items-center gap-2">
              <div className="flex gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'rgba(239,68,68,0.6)' }} />
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'rgba(234,179,8,0.6)' }} />
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: 'rgba(34,197,94,0.6)' }} />
              </div>
              <span className="text-sm text-text-muted font-mono">{t.consoleOutput}</span>
            </div>
            <div className="flex items-center gap-3">
              {autoScroll ? (
                <span className="text-xs text-accent-cyan">{t.auto}</span>
              ) : (
                <button
                  onClick={() => {
                    setAutoScroll(true);
                    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
                  }}
                  className="text-xs text-text-muted hover:text-text-secondary"
                >
                  {t.bottom}
                </button>
              )}
            </div>
          </div>

          <div
            className="h-[55vh] overflow-y-auto log-output p-4"
            onScroll={handleScrollLogs}
          >
            {logs.length === 0 ? (
              <span className="text-text-muted italic">{t.waitingForOutput}</span>
            ) : (
              logs.map((log, i) => (
                <div
                  key={i}
                  className="log-line"
                  dangerouslySetInnerHTML={{ __html: ansi.toHtml(log.line_colored || log.line) }}
                />
              ))
            )}
            <div ref={logsEndRef} />
          </div>
        </motion.div>

        {/* Right: Actions */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.5 }}
          className="glass-card rounded-2xl overflow-hidden glow-border"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-border-glass">
            <div className="flex items-center gap-2">
              <span className="text-sm text-text-muted font-mono">{t.actions}</span>
              <span className="text-xs px-2 py-0.5 rounded-full" style={{ backgroundColor: 'var(--accent-violet-dim)', color: 'var(--accent-violet)' }}>
                {actions.length}
              </span>
              <ActionLegend />
            </div>
            <div className="flex items-center gap-3">
              {autoScrollActions ? (
                <span className="text-xs text-accent-violet">{t.auto}</span>
              ) : (
                <button
                  onClick={() => {
                    setAutoScrollActions(true);
                    actionsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
                  }}
                  className="text-xs text-text-muted hover:text-text-secondary"
                >
                  {t.bottom}
                </button>
              )}
            </div>
          </div>

          <div
            className="h-[55vh] overflow-y-auto"
            onScroll={handleScrollActions}
          >
            {actions.length === 0 ? (
              <div className="p-4 text-text-muted italic text-sm">{t.noActionsYet}</div>
            ) : (
              <div className="p-2">
                {actions.map((action, i) => {
                  const info = ACTION_TYPES[action.type];
                  const formattedArgs = action.type === 'tool' ? formatToolArgs(action.tool) : '';

                  return (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: -5 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.01 }}
                      className={action.type === 'phase' ? 'mb-1' : 'mb-0.5'}
                    >
                      <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg group transition-all hover:bg-accent-cyan/10">
                        <span className={`font-mono w-5 text-center text-text-muted flex-shrink-0 ${action.type === 'phase' ? 'text-sm' : 'text-xs'}`}>
                          {action.type === 'phase' ? '—' : action.step}
                        </span>
                        {action.type === 'tool' ? (
                          <span className="text-lg flex-shrink-0">{getToolIcon(action.tool.tool_name)}</span>
                        ) : (
                          <ActionIcon type={action.type} />
                        )}
                        <div className="min-w-0">
                          <div className={`leading-relaxed group-hover:brightness-110 transition-all ${action.type === 'phase' ? 'text-sm font-semibold' : 'text-xs'}`} style={{ color: info.colorVar }}>
                            {action.label}
                          </div>
                        </div>
                      </div>
                      {formattedArgs && action.type === 'tool' && (
                        <div className="ml-9 mr-3 mb-1">
                          <pre className="text-xs font-mono rounded-lg px-3 py-2 overflow-x-auto whitespace-pre-wrap word-break-all" style={{ backgroundColor: '#f0f0f0', color: '#000000', border: '1px solid #d0d0d0' }}>
                            {formattedArgs}
                          </pre>
                        </div>
                      )}
                    </motion.div>
                  );
                })}
                <div ref={actionsEndRef} />
              </div>
            )}
          </div>
        </motion.div>
      </div>

      {/* Cancel button */}
      <div className="mt-6 text-center">
        <button
          onClick={onCancel}
          className="px-6 py-3 rounded-xl text-sm font-medium transition-all duration-200
            border border-status-red/50 text-status-red
            hover:border-status-red hover:bg-status-red/15 hover:shadow-lg
            dark:border-status-red/30 dark:hover:bg-status-red/10"
        >
          {t.cancelPipeline}
        </button>
      </div>
    </div>
  );
}
