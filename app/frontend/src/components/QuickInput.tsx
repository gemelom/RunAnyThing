import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useI18n } from '../i18n';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (value: string) => void;
}

const HISTORY_KEY = 'runanything_quick_history';

export default function QuickInput({ isOpen, onClose, onSubmit }: Props) {
  const { t } = useI18n();
  const [value, setValue] = useState('');
  const [history, setHistory] = useState<string[]>([]);
  const [highlighted, setHighlighted] = useState(-1);
  const inputRef = useRef<HTMLInputElement>(null);

  // Load history on mount
  useEffect(() => {
    const saved = localStorage.getItem(HISTORY_KEY);
    if (saved) {
      setHistory(JSON.parse(saved));
    }
  }, []);

  // Focus input when opened
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 100);
      setHighlighted(-1);
    }
  }, [isOpen]);

  // Handle keyboard events
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setHighlighted(prev => (prev < history.length - 1 ? prev + 1 : prev));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setHighlighted(prev => (prev > -1 ? prev - 1 : -1));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (highlighted >= 0) {
          handleSelect(history[highlighted]);
        } else if (value.trim()) {
          handleSubmit();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, value, history, highlighted, onClose]);

  const handleSubmit = () => {
    if (!value.trim()) return;

    // Add to history
    const newHistory = [value, ...history.filter(h => h !== value)].slice(0, 20);
    setHistory(newHistory);
    localStorage.setItem(HISTORY_KEY, JSON.stringify(newHistory));

    onSubmit(value);
    setValue('');
    onClose();
  };

  const handleSelect = (item: string) => {
    setValue(item);
    setHighlighted(-1);
    setTimeout(() => {
      handleSubmit();
    }, 0);
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-50 flex items-start justify-center pt-20"
          onClick={onClose}
        >
          {/* Background overlay */}
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" />

          {/* Input container */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -20 }}
            transition={{ duration: 0.2 }}
            className="relative z-10 w-full max-w-2xl mx-4"
            onClick={e => e.stopPropagation()}
          >
            <div className="glass-card rounded-2xl overflow-hidden glow-border">
              {/* Input field */}
              <div className="p-4 border-b border-border-glass">
                <input
                  ref={inputRef}
                  type="text"
                  value={value}
                  onChange={e => {
                    setValue(e.target.value);
                    setHighlighted(-1);
                  }}
                  placeholder={t.heroPlaceholder}
                  className="w-full bg-transparent text-lg text-text-primary placeholder-text-muted outline-none"
                />
              </div>

              {/* History list */}
              {history.length > 0 && (
                <div className="max-h-64 overflow-y-auto">
                  {history.slice(0, 5).map((item, idx) => (
                    <motion.button
                      key={idx}
                      onClick={() => handleSelect(item)}
                      onMouseEnter={() => setHighlighted(idx)}
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: idx * 0.05 }}
                      className={`w-full px-4 py-3 text-left text-sm transition-colors border-b border-border-glass last:border-b-0 ${
                        highlighted === idx
                          ? 'bg-accent-violet/20 text-accent-violet'
                          : 'text-text-secondary hover:bg-bg-secondary'
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <svg className="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 8v4l3 2m6-11a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        <span className="truncate">{item}</span>
                      </div>
                    </motion.button>
                  ))}
                </div>
              )}

              {/* Help text */}
              <div className="px-4 py-3 bg-bg-secondary/50 text-xs text-text-muted border-t border-border-glass">
                <div className="flex items-center justify-between">
                  <span>⌘K to open • ESC to close</span>
                  <span>↑↓ to navigate • Enter to select</span>
                </div>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
