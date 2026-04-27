import { AnimatePresence, motion } from 'framer-motion';
import { useI18n } from '../i18n';

interface Props {
  emoji: string;
  label: string;
  status: string;
  isActive: boolean;
  isExpanded: boolean;
  onToggle: () => void;
}

export default function StageCard({ emoji, label, status, isActive, isExpanded, onToggle }: Props) {
  const { t } = useI18n();
  const isPending = status === 'pending';
  const isCompleted = status === 'completed';
  const isError = status === 'error';

  const statusColor = isError
    ? 'border-status-red-light bg-status-red-light'
    : isCompleted
    ? 'border-status-green-light bg-status-green-light stage-glow-cyan'
    : isActive
    ? 'border-accent-cyan bg-accent-cyan-dim stage-glow-cyan'
    : 'border-border-glass bg-bg-secondary';

  const dotStyle = isError
    ? { backgroundColor: 'var(--status-red)' }
    : isCompleted
    ? { backgroundColor: 'var(--status-green)' }
    : isActive
    ? { backgroundColor: 'var(--accent-cyan)' }
    : { backgroundColor: 'var(--text-muted)' };

  const dotClass = isActive ? 'animate-pulse' : '';

  const getStatusText = () => {
    if (isError) return t.error;
    if (isCompleted) return t.done;
    if (isActive) return t.running;
    return t.waiting;
  };

  const getDetailText = () => {
    if (isError) return t.stageError;
    if (isCompleted) return t.stageCompleted;
    if (isActive) return t.stageRunning;
    return t.stageQueued;
  };

  return (
    <motion.div
      whileHover={{ scale: isPending ? 1 : 1.02 }}
      className={`glass-card rounded-xl p-4 border transition-all duration-300 cursor-pointer ${statusColor}`}
      onClick={onToggle}
    >
      <div className="flex items-center gap-3 mb-2">
        <span className="text-xl">{emoji}</span>
        <div className="flex-1 min-w-0">
          <div className="text-sm font-medium text-text-primary truncate">{label}</div>
          <div className="flex items-center gap-1.5 mt-0.5">
            <span className={`w-1.5 h-1.5 rounded-full ${dotClass}`} style={dotStyle} />
            <span className="text-xs text-text-muted capitalize">
              {getStatusText()}
            </span>
          </div>
        </div>
        <svg
          className={`w-4 h-4 text-text-muted transition-transform ${isExpanded ? 'rotate-180' : ''}`}
          fill="none" stroke="currentColor" viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </div>

      {/* Progress bar */}
      <div className="h-1 rounded-full bg-bg-secondary overflow-hidden">
        <motion.div
          className="h-full rounded-full"
          style={{
            background: isError
              ? 'linear-gradient(90deg, var(--status-red), #f87171)'
              : isCompleted
              ? 'linear-gradient(90deg, var(--status-green), #4ade80)'
              : 'linear-gradient(90deg, var(--accent-cyan), var(--accent-violet))',
          }}
          initial={{ width: 0 }}
          animate={{
            width: isError ? '100%' : isCompleted ? '100%' : isActive ? '60%' : '0%',
          }}
          transition={{ duration: 1 }}
        />
      </div>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="pt-3 text-xs text-text-muted">
              {getDetailText()}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
