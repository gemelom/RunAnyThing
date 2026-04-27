import { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { useI18n } from '../i18n';

const HISTORY_KEY = 'runanything_history';
const MAX_HISTORY = 20;

interface Props {
  onSubmit: (value: string) => void;
  onZipUpload?: (file: File) => void;
  isLoading: boolean;
}

function getHistory(): string[] {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
  } catch {
    return [];
  }
}

function addToHistory(repo: string) {
  const history = getHistory().filter(h => h !== repo);
  history.unshift(repo);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, MAX_HISTORY)));
}

export default function HeroInput({ onSubmit, onZipUpload, isLoading }: Props) {
  const { t } = useI18n();
  const [value, setValue] = useState('');
  const [history, setHistory] = useState<string[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [highlighted, setHighlighted] = useState(-1);
  const inputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setHistory(getHistory());
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!value.trim()) return;
    addToHistory(value.trim());
    setHistory(getHistory());
    setShowHistory(false);
    onSubmit(value.trim());
  };

  const handleSelectHistory = (item: string) => {
    setValue(item);
    setShowHistory(false);
    addToHistory(item);
    onSubmit(item);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!showHistory || history.length === 0) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setHighlighted(h => Math.min(h + 1, history.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setHighlighted(h => Math.max(h - 1, -1));
    } else if (e.key === 'Enter' && highlighted >= 0) {
      e.preventDefault();
      handleSelectHistory(history[highlighted]);
    } else if (e.key === 'Escape') {
      setShowHistory(false);
    }
  };

  const handleZipSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && file.name.endsWith('.zip')) {
      onZipUpload?.(file);
      // Reset input
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const filteredHistory = value
    ? history.filter(h => h.toLowerCase().includes(value.toLowerCase()))
    : history;

  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh]">
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="text-center mb-12"
      >
        <h1 className="text-5xl md:text-6xl font-bold mb-4 tracking-tight">
          <span className="bg-gradient-to-r from-accent-cyan to-accent-violet bg-clip-text text-transparent">
            {t.heroTitle}
          </span>
        </h1>
        <p className="text-text-secondary text-lg max-w-lg mx-auto">
          {t.heroDesc}
        </p>
      </motion.div>

      <motion.form
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.15 }}
        onSubmit={handleSubmit}
        className="w-full max-w-2xl"
      >
        <div className="relative isolate">
          <div className="absolute inset-0 rounded-2xl blur-xl -z-10 pointer-events-none" style={{ background: 'linear-gradient(to right, var(--accent-cyan-dim), var(--accent-violet-dim))' }} />
          <div className="relative glass-card rounded-2xl p-2 glow-border">
            <div className="flex items-center gap-2">
              <div className="pl-4 flex-shrink-0">
                <svg className="w-6 h-6 text-accent-cyan" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0 3-4.03 3-9s1.343-9 3-9m-9 9a9 9 0 019-9" />
                </svg>
              </div>
              <div className="relative flex-1">
                <input
                  ref={inputRef}
                  type="text"
                  value={value}
                  onChange={e => { setValue(e.target.value); setShowHistory(true); setHighlighted(-1); }}
                  onFocus={() => setShowHistory(true)}
                  onBlur={() => setTimeout(() => setShowHistory(false), 200)}
                  onKeyDown={handleKeyDown}
                  placeholder={t.heroPlaceholder}
                  className="w-full bg-transparent text-text-primary placeholder-text-muted text-lg py-3 px-2 outline-none"
                  disabled={isLoading}
                  autoComplete="off"
                />
                {/* History dropdown */}
                {showHistory && filteredHistory.length > 0 && (
                  <div className="absolute top-full left-0 right-0 mt-1 rounded-xl border border-border-glass z-[100] shadow-[0_8px_32px_rgba(0,0,0,0.5)] overflow-hidden" style={{ backgroundColor: 'var(--bg-secondary)' }}>
                    <div className="px-3 py-1.5 border-b border-border-glass">
                      <span className="text-xs text-text-muted">{t.heroRecent}</span>
                    </div>
                    {filteredHistory.map((item, i) => (
                      <button
                        key={i}
                        type="button"
                        onMouseDown={() => handleSelectHistory(item)}
                        className={`w-full text-left px-4 py-2.5 text-sm transition-colors flex items-center gap-2 ${
                          highlighted === i
                            ? 'bg-[var(--accent-cyan-dim)] border-l-2 border-[var(--accent-cyan)]'
                            : 'hover:bg-[var(--surface-hover)]'
                        }`}
                      >
                        <svg className="w-3.5 h-3.5 text-text-muted flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        <span className={`font-mono text-xs ${highlighted === i ? 'text-[var(--accent-cyan)]' : 'text-text-primary'}`}>{item}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".zip"
                onChange={handleZipSelect}
                className="hidden"
                disabled={isLoading}
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isLoading}
                className="flex-shrink-0 px-4 py-3 rounded-xl font-medium text-sm transition-all duration-200
                  bg-bg-secondary hover:bg-bg-secondary/80
                  disabled:opacity-40 disabled:cursor-not-allowed"
                title="Upload ZIP file"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </svg>
              </button>
              <button
                type="submit"
                disabled={isLoading || !value.trim()}
                className="flex-shrink-0 px-6 py-3 rounded-xl font-medium text-sm transition-all duration-200
                  bg-gradient-to-r from-accent-cyan to-accent-violet
                  hover:shadow-lg hover:shadow-accent-cyan/25
                  disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:shadow-none"
              >
                {isLoading ? (
                  <span className="flex items-center gap-2">
                    <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                    </svg>
                    {t.heroLoading}
                  </span>
                ) : t.heroBtn}
              </button>
            </div>
          </div>
        </div>
      </motion.form>

      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.3 }}
        className="mt-8 flex items-center gap-6 text-text-muted text-sm"
      >
        <span className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--status-green)', opacity: 0.6 }} />
          {t.heroTags1}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--accent-cyan)', opacity: 0.6 }} />
          {t.heroTags2}
        </span>
      </motion.div>
    </div>
  );
}
