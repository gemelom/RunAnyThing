import { motion } from 'framer-motion';
import { RepoInfo } from '../api';
import { useI18n } from '../i18n';

interface Props {
  repo: RepoInfo;
  onStart: () => void;
  onChangeInput: () => void;
  onAnalyze?: () => void;
}

const LANGUAGE_COLORS: Record<string, string> = {
  Python: '#3572A5',
  JavaScript: '#f1e05a',
  TypeScript: '#3178c6',
  Go: '#00ADD8',
  Rust: '#dea584',
  Java: '#b07219',
  'C++': '#f34b7d',
  C: '#555555',
  Ruby: '#701516',
  PHP: '#4F5D95',
  Swift: '#F05138',
  Kotlin: '#A97BFF',
  Dart: '#00B4AB',
};

export default function RepoPreview({ repo, onStart, onChangeInput, onAnalyze }: Props) {
  const { t } = useI18n();
  const langColor = LANGUAGE_COLORS[repo.language] || '#8b949e';
  const isFork = repo.fork;

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.3 }}
      className="w-full max-w-2xl mx-auto"
    >
      <div className="glass-card rounded-2xl p-6 glow-border">
        {/* Header */}
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-bg-secondary flex items-center justify-center overflow-hidden border border-border-glass">
              {isFork ? (
                <svg className="w-6 h-6 text-text-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
                </svg>
              ) : (
                <svg className="w-6 h-6 text-text-secondary" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z" />
                </svg>
              )}
            </div>
            <div>
              <h2 className="font-semibold text-text-primary">
                <span className="text-text-secondary">{repo.owner}</span>/{repo.repo}
              </h2>
              <div className="flex items-center gap-3 mt-0.5">
                <span className="flex items-center gap-1 text-sm text-text-muted">
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
                  </svg>
                  {repo.stars.toLocaleString()}
                </span>
                {repo.language && (
                  <span className="flex items-center gap-1.5 text-sm text-text-muted">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: langColor }} />
                    {repo.language}
                  </span>
                )}
                {isFork && (
                  <span className="text-xs px-2 py-0.5 rounded-full border" style={{ backgroundColor: 'var(--accent-violet-dim)', color: 'var(--accent-violet)', borderColor: 'var(--accent-violet)' }}>
                    {t.fork}
                  </span>
                )}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <a
              href={repo.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition-all duration-200"
              style={{ backgroundColor: 'var(--accent-violet-dim)', color: 'var(--accent-violet)', border: '1px solid rgba(139,92,246,0.3)' }}
              title="View on GitHub"
            >
              <span>⭐</span>
              <span className="hidden sm:inline">{t.viewOnGithub}</span>
            </a>
            <button
              onClick={onChangeInput}
              className="text-text-muted hover:text-text-secondary transition-colors text-sm"
            >
              {t.change}
            </button>
          </div>
        </div>

        {/* Description */}
        <p className="text-text-secondary text-sm mb-4 leading-relaxed">
          {repo.description}
        </p>

        {/* Topics */}
        {repo.topics.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-5">
            {repo.topics.slice(0, 8).map(t => (
              <span key={t} className="text-xs px-2.5 py-1 rounded-lg bg-bg-secondary text-text-muted border border-border-glass">
                {t}
              </span>
            ))}
          </div>
        )}

        {/* Start button */}
        <div className="flex gap-3">
          <button
            onClick={onStart}
            className="flex-1 py-3.5 rounded-xl font-medium text-sm transition-all duration-200
              bg-gradient-to-r from-accent-cyan to-accent-violet
              hover:shadow-lg
              active:scale-[0.98]"
          >
            {t.runPipeline}
          </button>
          {onAnalyze && (
            <button
              onClick={onAnalyze}
              className="flex-1 py-3.5 rounded-xl font-medium text-sm transition-all duration-200
                border border-border-glass hover:border-accent-violet
                text-text-secondary hover:text-accent-violet
                active:scale-[0.98]"
              title="Analyze repository"
            >
              {t.analyzeRepo}
            </button>
          )}
        </div>
      </div>
    </motion.div>
  );
}
