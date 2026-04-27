import { useState } from 'react';
import { motion } from 'framer-motion';
import { AnalysisResult, analyzeRepo } from '../api';
import { useI18n } from '../i18n';

interface Props {
  repoName: string;
  onBack: () => void;
}

export default function AnalysisView({ repoName, onBack }: Props) {
  const { t } = useI18n();
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>('');

  const handleAnalyze = async () => {
    setLoading(true);
    setError('');
    try {
      const result = await analyzeRepo(repoName);
      setAnalysis(result);
    } catch (e: any) {
      setError(e.message || 'Analysis failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="w-full max-w-4xl mx-auto"
    >
      <div className="glass-card rounded-2xl p-6 glow-border">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="text-2xl font-bold text-text-primary mb-1">
              📊 {t.staticAnalysis}
            </h2>
            <p className="text-text-secondary text-sm">{repoName}</p>
          </div>
          <button
            onClick={onBack}
            className="text-text-muted hover:text-text-secondary transition-colors"
          >
            ✕
          </button>
        </div>

        {!analysis ? (
          <div className="text-center py-12">
            <button
              onClick={handleAnalyze}
              disabled={loading}
              className="px-6 py-3 rounded-xl font-medium transition-all duration-200
                bg-gradient-to-r from-accent-cyan to-accent-violet
                hover:shadow-lg
                active:scale-[0.98]
                disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center gap-2">
                  <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  {t.analyzing}
                </span>
              ) : (
                t.startAnalysis
              )}
            </button>
            {error && (
              <p className="text-red-500 text-sm mt-4">{error}</p>
            )}
          </div>
        ) : (
          <div className="space-y-6">
            {/* Code Metrics */}
            {analysis.code_metrics && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-lg font-semibold text-text-primary">{t.codeMetrics}</h3>
                  <div className="group relative">
                    <button className="text-text-muted hover:text-accent-cyan text-sm">ℹ️</button>
                    <div className="hidden group-hover:block absolute right-0 top-full mt-2 w-80 bg-bg-secondary border border-border-glass rounded-lg p-4 text-sm text-text-secondary z-10 shadow-lg">
                      <p className="mb-3"><strong>{t.maintainability}:</strong> {t.maintainabilityTip}</p>
                      <p className="mb-3"><strong>{t.commentDensity}:</strong> {t.commentDensityTip}</p>
                      <p className="mb-3"><strong>{t.lintWarnings}:</strong> {t.lintWarningsTip}</p>
                      <p className="mb-3"><strong>{t.complexity}:</strong> {t.complexityTip}</p>
                    </div>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.fileCount}</div>
                    <div className="text-xl font-bold text-accent-cyan">
                      {analysis.code_metrics.file_count}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.totalTokens}</div>
                    <div className="text-xl font-bold text-accent-violet">
                      {analysis.code_metrics.total_tokens.toLocaleString()}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.avgTokens}</div>
                    <div className="text-xl font-bold text-status-orange">
                      {analysis.code_metrics.avg_tokens_per_file}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.maintainability}</div>
                    <div className="text-xl font-bold text-status-green">
                      {analysis.code_metrics.maintainability_index}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.commentDensity}</div>
                    <div className="text-xl font-bold text-accent-cyan">
                      {analysis.code_metrics.comment_density}%
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.lintWarnings}</div>
                    <div className="text-xl font-bold text-status-orange">
                      {analysis.code_metrics.lint_warnings}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Dependencies */}
            {analysis.dependency_analysis && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-lg font-semibold text-text-primary">{t.dependencies}</h3>
                  <div className="group relative">
                    <button className="text-text-muted hover:text-accent-cyan text-sm">ℹ️</button>
                    <div className="hidden group-hover:block absolute right-0 top-full mt-2 w-80 bg-bg-secondary border border-border-glass rounded-lg p-4 text-sm text-text-secondary z-10 shadow-lg">
                      <p>{t.couplingTip}</p>
                    </div>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.totalModules}</div>
                    <div className="text-xl font-bold text-accent-cyan">
                      {analysis.dependency_analysis.total_modules}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.totalDependencies}</div>
                    <div className="text-xl font-bold text-accent-violet">
                      {analysis.dependency_analysis.total_dependencies}
                    </div>
                  </div>
                  <div className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="text-text-muted text-xs mb-1">{t.avgCoupling}</div>
                    <div className="text-xl font-bold text-status-orange">
                      {analysis.dependency_analysis.avg_coupling}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Critical Functions */}
            {analysis.critical_functions && analysis.critical_functions.length > 0 && (
              <div>
                <h3 className="text-lg font-semibold text-text-primary mb-3">{t.criticalFunctions}</h3>
                <div className="space-y-2">
                  {analysis.critical_functions.slice(0, 5).map((func, idx) => (
                    <div key={idx} className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="font-mono text-sm text-text-primary">{func.function}</div>
                          <div className="text-xs text-text-muted mt-1">{func.file}:{func.line}</div>
                        </div>
                        <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${
                          func.rating === 'F' ? 'bg-status-red/20 text-status-red' :
                          func.rating === 'E' ? 'bg-status-orange/20 text-status-orange' :
                          'bg-status-yellow/20 text-status-yellow'
                        }`}>
                          {func.rating} ({func.complexity})
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Metadata */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-bg-secondary rounded-lg p-4 border border-border-glass">
                <div className="text-text-muted text-xs mb-1">Stars</div>
                <div className="text-2xl font-bold text-accent-cyan">
                  {analysis.metadata.stars.toLocaleString()}
                </div>
              </div>
              <div className="bg-bg-secondary rounded-lg p-4 border border-border-glass">
                <div className="text-text-muted text-xs mb-1">Forks</div>
                <div className="text-2xl font-bold text-accent-violet">
                  {analysis.metadata.forks.toLocaleString()}
                </div>
              </div>
              <div className="bg-bg-secondary rounded-lg p-4 border border-border-glass">
                <div className="text-text-muted text-xs mb-1">Issues</div>
                <div className="text-2xl font-bold text-status-orange">
                  {analysis.issues_count}
                </div>
              </div>
              <div className="bg-bg-secondary rounded-lg p-4 border border-border-glass">
                <div className="text-text-muted text-xs mb-1">Pull Requests</div>
                <div className="text-2xl font-bold text-status-green">
                  {analysis.prs_count}
                </div>
              </div>
            </div>

            {/* Branches */}
            <div>
              <h3 className="text-lg font-semibold text-text-primary mb-3">{t.branches}</h3>
              <div className="space-y-2">
                {analysis.branches.slice(0, 5).map((branch) => (
                  <div key={branch.branch} className="bg-bg-secondary rounded-lg p-3 border border-border-glass">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm text-text-primary">{branch.branch}</span>
                        {branch.default && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-accent-cyan/20 text-accent-cyan">
                            default
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-text-muted">
                        {branch.last_commit_age_days} days ago
                      </div>
                    </div>
                    {branch.ahead_by !== null && branch.behind_by !== null && (
                      <div className="text-xs text-text-muted mt-1">
                        {branch.ahead_by > 0 && <span>+{branch.ahead_by} ahead </span>}
                        {branch.behind_by > 0 && <span>-{branch.behind_by} behind</span>}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Recent Issues */}
            {analysis.recent_issues.length > 0 && (
              <div>
                <h3 className="text-lg font-semibold text-text-primary mb-3">{t.recentIssues}</h3>
                <div className="space-y-2">
                  {analysis.recent_issues.map((issue) => (
                    <a
                      key={issue.id}
                      href={issue.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block bg-bg-secondary rounded-lg p-3 border border-border-glass hover:border-accent-cyan/50 transition-colors"
                    >
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="font-medium text-text-primary text-sm">#{issue.number} {issue.title}</div>
                          <div className="text-xs text-text-muted mt-1">by {issue.user}</div>
                        </div>
                        <span className={`text-xs px-2 py-0.5 rounded-full ${
                          issue.state === 'open'
                            ? 'bg-status-green/20 text-status-green'
                            : 'bg-status-red/20 text-status-red'
                        }`}>
                          {issue.state}
                        </span>
                      </div>
                    </a>
                  ))}
                </div>
              </div>
            )}

            {/* Recent PRs */}
            {analysis.recent_prs.length > 0 && (
              <div>
                <h3 className="text-lg font-semibold text-text-primary mb-3">{t.recentPullRequests}</h3>
                <div className="space-y-2">
                  {analysis.recent_prs.map((pr) => (
                    <a
                      key={pr.id}
                      href={pr.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block bg-bg-secondary rounded-lg p-3 border border-border-glass hover:border-accent-violet/50 transition-colors"
                    >
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="font-medium text-text-primary text-sm">#{pr.number} {pr.title}</div>
                          <div className="text-xs text-text-muted mt-1">by {pr.user}</div>
                        </div>
                        <span className={`text-xs px-2 py-0.5 rounded-full ${
                          pr.state === 'open'
                            ? 'bg-status-green/20 text-status-green'
                            : 'bg-status-red/20 text-status-red'
                        }`}>
                          {pr.state}
                        </span>
                      </div>
                    </a>
                  ))}
                </div>
              </div>
            )}

            {/* Back Button */}
            <button
              onClick={onBack}
              className="w-full py-2 rounded-lg text-sm font-medium transition-colors
                text-text-secondary hover:text-text-primary
                border border-border-glass hover:border-accent-cyan/50"
            >
              ← Back
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
}
