import { useState } from 'react';
import { motion } from 'framer-motion';
import { useI18n } from '../i18n';

const sectionIcons: Record<string, string> = {
  overview: '⚡',
  quickstart: '🚀',
  usecases: '🎯',
  pipeline: '🔄',
  output: '📦',
  settings: '⚙️',
  examples: '💻',
  faq: '❓',
};

export default function Docs() {
  const { t, lang, setLang } = useI18n();
  const [active, setActive] = useState('overview');
  const [copied, setCopied] = useState(false);

  const sectionTitles: Record<string, string> = {
    overview: t.docsOverview,
    quickstart: t.docsQuickStart,
    usecases: t.docsUseCases,
    pipeline: t.docsHowItWorks,
    output: t.docsOutput,
    settings: t.docsSettingsPage,
    examples: t.docsExamples,
    faq: t.docsFAQ,
  };

  const sections = Object.keys(sectionIcons);

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="min-h-screen bg-gradient-animated">
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] rounded-full blur-[100px]" style={{ backgroundColor: 'var(--accent-violet-dim)' }} />
        <div className="absolute bottom-[-20%] right-[-10%] w-[50%] h-[50%] rounded-full blur-[100px]" style={{ backgroundColor: 'var(--accent-cyan-dim)' }} />
      </div>

      <div className="relative z-10">
        {/* Header */}
        <header className="flex items-center justify-between px-8 py-6">
          <div className="flex items-center gap-3">
            <span className="font-semibold text-lg text-text-primary tracking-tight">RunAnyThing</span>
            <span className="ml-2 text-xs px-2 py-0.5 rounded-full" style={{ backgroundColor: 'var(--accent-violet-dim)', color: 'var(--accent-violet)' }}>Docs</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setLang(lang === 'en' ? 'zh' : 'en')}
              className="p-2 rounded-lg glass-card hover:border-accent-cyan transition-all duration-200 text-xs font-bold"
              title="Toggle Language"
              style={{ color: 'var(--text-secondary)', minWidth: '32px' }}
            >
              {lang === 'en' ? '中' : 'EN'}
            </button>
            <a
              href="/"
              className="flex items-center gap-1.5 text-sm text-text-muted hover:text-text-primary transition-colors"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
              </svg>
              {t.backToApp}
            </a>
          </div>
        </header>

        <main className="px-4 md:px-8 pb-16" style={{ maxWidth: '1200px', margin: '0 auto' }}>
          {/* Hero */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center mb-16"
          >
            <h1 className="text-5xl font-bold mb-4">
              <span className="bg-gradient-to-r from-accent-cyan to-accent-violet bg-clip-text text-transparent">
                RunAnyThing
              </span>
            </h1>
            <p className="text-text-secondary text-xl max-w-2xl mx-auto">
              {t.docsHeroDesc}
            </p>
          </motion.div>

          <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
            {/* Sidebar */}
            <motion.div
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              className="lg:col-span-2"
            >
              <div className="glass-card rounded-2xl p-4 lg:sticky lg:top-6 lg:self-start">
                <div className="text-sm font-semibold text-text-secondary px-4 py-3 border-b" style={{ borderColor: 'var(--border-glass)' }}>
                  {t.docsTableOfContents}
                </div>
                {sections.map(id => (
                  <button
                    key={id}
                    onClick={() => setActive(id)}
                    className={`w-full flex items-center gap-3 px-4 py-3.5 text-base transition-all text-left rounded-xl mx-1 ${
                      active === id
                        ? 'bg-accent-cyan/10 text-accent-cyan font-semibold'
                        : 'text-text-muted hover:text-text-secondary hover:bg-bg-secondary/50'
                    }`}
                  >
                    <span className="text-lg">{sectionIcons[id]}</span>
                    <span>{sectionTitles[id]}</span>
                  </button>
                ))}
              </div>
            </motion.div>

            {/* Content */}
            <motion.div
              key={active}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25 }}
              className="lg:col-span-3 glass-card rounded-2xl p-10"
            >
              {/* Overview */}
              {active === 'overview' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">⚡</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsOverview}</h2>
                  </div>

                  <p className="text-lg text-text-secondary leading-relaxed mb-8">
                    {t.docsOverviewText}
                  </p>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mb-8">
                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50 text-center">
                      <div className="text-3xl mb-3">🔍</div>
                      <div className="text-base font-medium text-text-primary mb-2">{t.docsSmartAnalysis}</div>
                      <div className="text-sm text-text-muted">{t.docsSmartAnalysisDesc}</div>
                    </div>
                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50 text-center">
                      <div className="text-3xl mb-3">🐳</div>
                      <div className="text-base font-medium text-text-primary mb-2">{t.docsAutoDocker}</div>
                      <div className="text-sm text-text-muted">{t.docsAutoDockerDesc}</div>
                    </div>
                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50 text-center">
                      <div className="text-3xl mb-3">✅</div>
                      <div className="text-base font-medium text-text-primary mb-2">{t.docsTestVerify}</div>
                      <div className="text-sm text-text-muted">{t.docsTestVerifyDesc}</div>
                    </div>
                  </div>

                  <div className="p-5 rounded-xl border" style={{ borderColor: 'var(--accent-cyan)', backgroundColor: 'var(--accent-cyan-dim)' }}>
                    <p className="text-base text-text-secondary">
                      <strong className="text-accent-cyan">{t.docsSupportedLang}</strong> {t.docsSupportedLangText}
                    </p>
                  </div>
                </div>
              )}

              {/* Quick Start */}
              {active === 'quickstart' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">🚀</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsQuickStart}</h2>
                  </div>

                  <p className="text-lg text-text-secondary mb-6">{t.docsGetStarted}</p>

                  <div className="space-y-6">
                    <div className="flex items-start gap-4">
                      <div className="w-10 h-10 rounded-full flex items-center justify-center text-base font-bold flex-shrink-0 mt-2" style={{ backgroundColor: 'var(--accent-cyan)', color: '#0a0a0f' }}>
                        1
                      </div>
                      <div className="flex-1">
                        <div className="text-base font-medium text-text-primary mb-2">{t.docsEnterRepo}</div>
                        <div className="text-base text-text-muted mb-3">{t.docsEnterRepoDesc}</div>
                        <div className="relative -mx-2">
                          <code className="text-base font-mono p-5 rounded-lg block leading-relaxed" style={{ backgroundColor: 'var(--bg)', color: 'var(--action-tool)', border: '1px solid var(--action-tool)' }}>
                            https://github.com/facebook/react
                            <br />
                            github.com/facebook/react
                            <br />
                            facebook/react
                          </code>
                          <button
                            onClick={() => handleCopy('facebook/react')}
                            className="absolute top-3 right-3 text-sm text-text-muted hover:text-text-secondary"
                          >
                            {copied ? '✓' : 'Copy'}
                          </button>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-start gap-4">
                      <div className="w-10 h-10 rounded-full flex items-center justify-center text-base font-bold flex-shrink-0" style={{ backgroundColor: 'var(--accent-cyan)', color: '#0a0a0f' }}>
                        2
                      </div>
                      <div>
                        <div className="text-base font-medium text-text-primary mb-2">{t.docsReviewPreview}</div>
                        <div className="text-base text-text-muted">{t.docsReviewPreviewDesc}</div>
                      </div>
                    </div>

                    <div className="flex items-start gap-4">
                      <div className="w-10 h-10 rounded-full flex items-center justify-center text-base font-bold flex-shrink-0" style={{ backgroundColor: 'var(--accent-cyan)', color: '#0a0a0f' }}>
                        3
                      </div>
                      <div>
                        <div className="text-base font-medium text-text-primary mb-2">{t.docsAnalyzeWait}</div>
                        <div className="text-base text-text-muted">{t.docsAnalyzeWaitDesc}</div>
                      </div>
                    </div>

                    <div className="flex items-start gap-4">
                      <div className="w-10 h-10 rounded-full flex items-center justify-center text-base font-bold flex-shrink-0" style={{ backgroundColor: 'var(--accent-cyan)', color: '#0a0a0f' }}>
                        4
                      </div>
                      <div>
                        <div className="text-base font-medium text-text-primary mb-2">{t.docsDownloadDockerfile}</div>
                        <div className="text-base text-text-muted">{t.docsDownloadDockerfileDesc}</div>
                      </div>
                    </div>
                  </div>

                  <div className="mt-8 p-5 rounded-xl border border-border-glass" style={{ backgroundColor: 'var(--accent-violet-dim)' }}>
                    <p className="text-base text-text-secondary">
                      <strong className="text-accent-violet">{t.docsProTip}</strong> {t.docsPrivateRepoTip}
                    </p>
                  </div>
                </div>
              )}

              {/* Use Cases */}
              {active === 'usecases' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">🎯</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsUseCases}</h2>
                  </div>

                  <div className="space-y-4">
                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50">
                      <div className="flex items-center gap-3 mb-3">
                        <span className="text-2xl">📦</span>
                        <div className="text-lg font-semibold text-text-primary">{t.docsContainerize}</div>
                      </div>
                      <p className="text-base text-text-muted">{t.docsContainerizeDesc}</p>
                    </div>

                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50">
                      <div className="flex items-center gap-3 mb-3">
                        <span className="text-2xl">🔬</span>
                        <div className="text-lg font-semibold text-text-primary">{t.docsUnderstandRepos}</div>
                      </div>
                      <p className="text-base text-text-muted">{t.docsUnderstandReposDesc}</p>
                    </div>

                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50">
                      <div className="flex items-center gap-3 mb-3">
                        <span className="text-2xl">🚀</span>
                        <div className="text-lg font-semibold text-text-primary">{t.docsQuickSetup}</div>
                      </div>
                      <p className="text-base text-text-muted">{t.docsQuickSetupDesc}</p>
                    </div>

                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50">
                      <div className="flex items-center gap-3 mb-3">
                        <span className="text-2xl">☁️</span>
                        <div className="text-lg font-semibold text-text-primary">{t.docsCICD}</div>
                      </div>
                      <p className="text-base text-text-muted">{t.docsCICDDesc}</p>
                    </div>

                    <div className="p-6 rounded-xl border border-border-glass bg-bg-secondary/50">
                      <div className="flex items-center gap-3 mb-3">
                        <span className="text-2xl">🧪</span>
                        <div className="text-lg font-semibold text-text-primary">{t.docsTestIsolated}</div>
                      </div>
                      <p className="text-base text-text-muted">{t.docsTestIsolatedDesc}</p>
                    </div>
                  </div>
                </div>
              )}

              {/* Pipeline */}
              {active === 'pipeline' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">🔄</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsHowItWorks}</h2>
                  </div>

                  <p className="text-lg text-text-secondary mb-8">{t.docsPipelineDesc}</p>

                  <div className="relative">
                    <div className="space-y-4">
                      {[
                        { emoji: '📥', title: t.docsCloningRepo, desc: t.docsCloningRepoDesc, status: t.docsCloningStatus },
                        { emoji: '🔍', title: t.docsAnalyzingCode, desc: t.docsAnalyzingCodeDesc, status: t.docsAnalyzingStatus },
                        { emoji: '🐳', title: t.docsBuildingDocker, desc: t.docsBuildingDockerDesc, status: t.docsBuildingStatus },
                        { emoji: '⚙️', title: t.docsConfiguringEnv, desc: t.docsConfiguringEnvDesc, status: t.docsConfiguringStatus },
                        { emoji: '✅', title: t.docsRunningTests, desc: t.docsRunningTestsDesc, status: t.docsRunningTestsStatus },
                      ].map((stage, i) => (
                        <div key={i} className="flex items-start gap-5 p-5 rounded-xl border border-border-glass bg-bg-secondary/50">
                          <span className="text-3xl flex-shrink-0">{stage.emoji}</span>
                          <div className="flex-1">
                            <div className="text-lg font-semibold text-text-primary mb-2">{stage.title}</div>
                            <div className="text-base text-text-muted mb-3">{stage.desc}</div>
                            <div className="inline-flex items-center gap-1 text-sm px-3 py-1 rounded-full" style={{ backgroundColor: 'var(--accent-cyan-dim)', color: 'var(--accent-cyan)' }}>
                              {stage.status}
                            </div>
                          </div>
                          {i < 4 && (
                            <div className="text-text-muted flex-shrink-0">
                              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
                              </svg>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="mt-8 p-5 rounded-xl border border-border-glass">
                    <div className="text-base font-semibold text-text-primary mb-2">{t.docsRealtimeMonitor}</div>
                    <p className="text-base text-text-muted">{t.docsRealtimeMonitorDesc}</p>
                  </div>
                </div>
              )}

              {/* Output */}
              {active === 'output' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">📦</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsOutput}</h2>
                  </div>

                  <p className="text-lg text-text-secondary mb-8">{t.docsAfterComplete}</p>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
                    {[
                      { label: t.docsLanguage, desc: t.docsLanguageDesc },
                      { label: t.docsFramework, desc: t.docsFrameworkDesc },
                      { label: t.docsBaseImage, desc: t.docsBaseImageDesc },
                      { label: t.docsDockerfile, desc: t.docsDockerfileDesc },
                      { label: t.docsTestResults, desc: t.docsTestResultsDesc },
                      { label: t.docsTestCmds, desc: t.docsTestCmdsDesc },
                    ].map((item, i) => (
                      <div key={i} className="p-5 rounded-xl border border-border-glass bg-bg-secondary/50">
                        <div className="text-base font-semibold text-accent-cyan mb-2">{item.label}</div>
                        <div className="text-base text-text-muted">{item.desc}</div>
                      </div>
                    ))}
                  </div>

                  <div className="p-5 rounded-xl border" style={{ backgroundColor: 'var(--accent-violet-dim)', borderColor: 'var(--accent-violet)' }}>
                    <p className="text-base text-text-secondary">
                      <strong className="text-accent-violet">{t.docsNextSteps}</strong> {t.docsNextStepsTip}
                    </p>
                  </div>
                </div>
              )}

              {/* Settings */}
              {active === 'settings' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">⚙️</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsSettingsPage}</h2>
                  </div>

                  <p className="text-lg text-text-secondary mb-8">{t.docsSettingsDesc}</p>

                  <div className="space-y-4">
                    {[
                      { label: t.docsLLMModel, desc: t.docsLLMModelDesc, default: 'deepseek-chat' },
                      { label: t.docsMaxTurns, desc: t.docsMaxTurnsDesc, default: '25' },
                      { label: t.docsCmdTimeout, desc: t.docsCmdTimeoutDesc, default: '300s' },
                      { label: t.docsTestTimeout, desc: t.docsTestTimeoutDesc, default: '600s' },
                      { label: t.docsUseRepoDockerfile, desc: t.docsUseRepoDockerfileDesc, default: 'Off' },
                      { label: t.docsUseUv, desc: t.docsUseUvDesc, default: 'Off' },
                      { label: t.docsCustomPlan, desc: t.docsCustomPlanDesc, default: 'Off' },
                    ].map((s, i) => (
                      <div key={i} className="flex items-start gap-4 p-5 rounded-xl border border-border-glass bg-bg-secondary/50">
                        <div className="w-2 h-2 rounded-full mt-2 flex-shrink-0" style={{ backgroundColor: 'var(--accent-cyan)' }} />
                        <div>
                          <div className="text-base font-semibold text-text-primary">{s.label}</div>
                          <div className="text-base text-text-muted mt-1">{s.desc}</div>
                          <div className="text-base mt-2" style={{ color: 'var(--text-muted)' }}>
                            {t.docsDefault} <code className="font-mono" style={{ color: 'var(--accent-violet)' }}>{s.default}</code>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="mt-8 p-5 rounded-xl border border-border-glass">
                    <p className="text-base text-text-secondary">
                      <strong className="text-text-primary">{t.docsSettingsTip}</strong> {t.docsSettingsTipText}
                    </p>
                  </div>
                </div>
              )}

              {/* Examples */}
              {active === 'examples' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">💻</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsExamples}</h2>
                  </div>

                  <p className="text-lg text-text-secondary mb-8">{t.docsTryRepos}</p>

                  <div className="space-y-3">
                    {[
                      { name: 'facebook/react', desc: 'A JavaScript library for building user interfaces', lang: 'JavaScript' },
                      { name: 'django/django', desc: 'The Web framework for perfectionists with deadlines', lang: 'Python' },
                      { name: 'golang/go', desc: 'The Go programming language', lang: 'Go' },
                      { name: 'rust-lang/rust', desc: 'A language empowering everyone to build reliable software', lang: 'Rust' },
                      { name: 'vercel/next.js', desc: 'The React Framework for the Web', lang: 'TypeScript' },
                      { name: 'expressjs/express', desc: 'Fast, unopinionated, minimalist web framework for Node.js', lang: 'JavaScript' },
                    ].map((ex, i) => (
                      <div key={i} className="flex items-center gap-4 p-4 rounded-xl border border-border-glass hover:bg-bg-secondary/30 transition-colors cursor-pointer" onClick={() => handleCopy(ex.name)}>
                        <div className="flex-1">
                          <div className="text-base font-mono text-accent-cyan">{ex.name}</div>
                          <div className="text-base text-text-muted">{ex.desc}</div>
                        </div>
                        <span className="text-base px-3 py-1 rounded" style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-muted)' }}>{ex.lang}</span>
                      </div>
                    ))}
                  </div>

                  <div className="mt-8 p-5 rounded-xl border border-border-glass" style={{ backgroundColor: 'var(--accent-cyan-dim)' }}>
                    <p className="text-base text-text-secondary">
                      {t.docsClickCopy}
                    </p>
                  </div>
                </div>
              )}

              {/* FAQ */}
              {active === 'faq' && (
                <div>
                  <div className="flex items-center gap-4 mb-8">
                    <span className="text-4xl">❓</span>
                    <h2 className="text-3xl font-bold text-text-primary">{t.docsFAQ}</h2>
                  </div>

                  <div className="space-y-4">
                    {[
                      { q: t.docsFAQ1Q, a: t.docsFAQ1A },
                      { q: t.docsFAQ2Q, a: t.docsFAQ2A },
                      { q: t.docsFAQ3Q, a: t.docsFAQ3A },
                      { q: t.docsFAQ4Q, a: t.docsFAQ4A },
                      { q: t.docsFAQ5Q, a: t.docsFAQ5A },
                      { q: t.docsFAQ6Q, a: t.docsFAQ6A },
                      { q: t.docsFAQ7Q, a: t.docsFAQ7A },
                      { q: t.docsFAQ8Q, a: t.docsFAQ8A },
                    ].map((faq, i) => (
                      <div key={i} className="p-5 rounded-xl border border-border-glass">
                        <div className="text-lg font-semibold text-text-primary mb-3">{faq.q}</div>
                        <div className="text-base text-text-muted">{faq.a}</div>
                      </div>
                    ))}
                  </div>

                  <div className="mt-8 p-5 rounded-xl border" style={{ borderColor: 'var(--accent-violet)', backgroundColor: 'var(--accent-violet-dim)' }}>
                    <p className="text-base text-text-secondary">
                      <strong className="text-accent-violet">{t.docsStillQuestions}</strong> {t.docsStillQuestionsTip}
                    </p>
                  </div>
                </div>
              )}
            </motion.div>
          </div>
        </main>
      </div>
    </div>
  );
}
