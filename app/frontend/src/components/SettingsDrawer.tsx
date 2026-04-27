import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AppSettings } from '../App';
import { useI18n } from '../i18n';

const HelpIcon = ({ text }: { text: string }) => {
  const [showTooltip, setShowTooltip] = React.useState(false);

  return (
    <div className="relative inline-block">
      <button
        type="button"
        onMouseEnter={() => setShowTooltip(true)}
        onMouseLeave={() => setShowTooltip(false)}
        onClick={() => setShowTooltip(!showTooltip)}
        className="w-4 h-4 rounded-full flex items-center justify-center text-xs font-bold transition-colors flex-shrink-0"
        style={{ backgroundColor: 'var(--accent-cyan)', color: 'white' }}
        title={text}
      >
        ?
      </button>
      {showTooltip && (
        <div
          className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 rounded text-xs whitespace-nowrap z-50 pointer-events-none"
          style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-primary)', border: '1px solid var(--border-glass)' }}
        >
          {text}
        </div>
      )}
    </div>
  );
};

interface CustomLLM {
  name: string;
  model: string;
  base_url: string;
  api_key: string;
}

interface Props {
  open: boolean;
  onClose: () => void;
  settings: AppSettings;
  onChange: (settings: AppSettings) => void;
}

const LLM_OPTIONS = [
  { value: 'deepseek-chat', label: 'DeepSeek Chat', description: 'Best for coding tasks' },
  { value: 'glm-4-flash', label: 'GLM-4 Flash', description: 'Fast and capable' },
  { value: 'gpt', label: 'GPT-4', description: 'OpenAI GPT-4' },
  { value: 'qwen3-coder:30b', label: 'Qwen Coder', description: 'Local via Ollama' },
];

export default function SettingsDrawer({ open, onClose, settings, onChange }: Props) {
  const { t } = useI18n();
  const [showCustomLLM, setShowCustomLLM] = React.useState(false);
  const [customLLM, setCustomLLM] = React.useState<CustomLLM>({
    name: '',
    model: '',
    base_url: '',
    api_key: '',
  });

  const update = (key: keyof AppSettings, value: any) => {
    onChange({ ...settings, [key]: value });
  };

  const handleAddCustomLLM = () => {
    if (!customLLM.name || !customLLM.model || !customLLM.base_url || !customLLM.api_key) {
      alert('Please fill in all fields');
      return;
    }
    update('custom_llm', customLLM);
    setCustomLLM({ name: '', model: '', base_url: '', api_key: '' });
    setShowCustomLLM(false);
  };

  const handleRemoveCustomLLM = () => {
    update('custom_llm', undefined);
  };

  return (
    <AnimatePresence>
      {open && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 backdrop-blur-sm z-40"
            style={{ backgroundColor: 'rgba(0, 0, 0, 0.4)' }}
            onClick={onClose}
          />
          {/* Drawer */}
          <motion.div
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', damping: 25, stiffness: 200 }}
            className="fixed right-0 top-0 bottom-0 w-full max-w-md z-50 overflow-y-auto"
            style={{ backgroundColor: 'var(--bg)' }}
          >
            <div className="p-6">
              <div className="flex items-center justify-between mb-8">
                <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>{t.settings}</h2>
                <button onClick={onClose} className="p-1 rounded-lg transition-colors" style={{ backgroundColor: 'var(--bg-secondary)' }}>
                  <svg className="w-5 h-5" style={{ color: 'var(--text-muted)' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>

              {/* LLM Model */}
              <div className="mb-8">
                <div className="flex items-center gap-2 mb-3">
                  <h3 className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{t.llmModel}</h3>
                  <HelpIcon text={t.llmModelHelp} />
                </div>
                <div className="space-y-2">
                  {LLM_OPTIONS.map(opt => (
                    <label
                      key={opt.value}
                      className="flex items-center gap-3 p-3 rounded-xl cursor-pointer transition-all border"
                      style={{
                        borderColor: settings.llm_model === opt.value ? 'var(--accent-cyan)' : 'var(--border-glass)',
                        backgroundColor: settings.llm_model === opt.value ? 'var(--accent-cyan-dim)' : 'transparent',
                      }}
                    >
                      <input
                        type="radio"
                        name="llm_model"
                        value={opt.value}
                        checked={settings.llm_model === opt.value}
                        onChange={() => update('llm_model', opt.value)}
                        className="sr-only"
                      />
                      <div
                        className="w-4 h-4 rounded-full border-2 flex items-center justify-center flex-shrink-0"
                        style={{ borderColor: settings.llm_model === opt.value ? 'var(--accent-cyan)' : 'var(--border-glass)' }}
                      >
                        {settings.llm_model === opt.value && (
                          <div className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--accent-cyan)' }} />
                        )}
                      </div>
                      <div>
                        <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{opt.label}</div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{opt.description}</div>
                      </div>
                    </label>
                  ))}
                </div>

                {/* Custom LLM Section */}
                <div className="mt-4 pt-4 border-t" style={{ borderColor: 'var(--border-glass)' }}>
                  {settings.custom_llm ? (
                    <label
                      className="flex items-center gap-3 p-3 rounded-xl cursor-pointer transition-all border"
                      style={{
                        borderColor: settings.llm_model === 'custom' ? 'var(--accent-cyan)' : 'var(--border-glass)',
                        backgroundColor: settings.llm_model === 'custom' ? 'var(--accent-cyan-dim)' : 'transparent',
                      }}
                    >
                      <input
                        type="radio"
                        name="llm_model"
                        value="custom"
                        checked={settings.llm_model === 'custom'}
                        onChange={() => update('llm_model', 'custom')}
                        className="sr-only"
                      />
                      <div
                        className="w-4 h-4 rounded-full border-2 flex items-center justify-center flex-shrink-0"
                        style={{ borderColor: settings.llm_model === 'custom' ? 'var(--accent-cyan)' : 'var(--border-glass)' }}
                      >
                        {settings.llm_model === 'custom' && (
                          <div className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--accent-cyan)' }} />
                        )}
                      </div>
                      <div className="flex-1">
                        <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                          {settings.custom_llm.name}
                        </div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                          {settings.custom_llm.model}
                        </div>
                      </div>
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          handleRemoveCustomLLM();
                        }}
                        className="text-xs px-2 py-1 rounded transition-colors flex-shrink-0"
                        style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-primary)' }}
                      >
                        {t.customLLMRemove}
                      </button>
                    </label>
                  ) : (
                    <button
                      onClick={() => setShowCustomLLM(!showCustomLLM)}
                      className="w-full text-sm py-2 px-3 rounded-xl border transition-colors"
                      style={{ borderColor: 'var(--border-glass)', color: 'var(--accent-cyan)' }}
                    >
                      + {t.addCustomLLM}
                    </button>
                  )}

                  {/* Custom LLM Form */}
                  {showCustomLLM && !settings.custom_llm && (
                    <div className="mt-3 p-4 rounded-xl border space-y-3" style={{ borderColor: 'var(--border-glass)', backgroundColor: 'var(--bg-card)' }}>
                      <div className="text-xs mb-3" style={{ color: 'var(--text-muted)' }}>
                        {t.customLLMRequired}
                      </div>
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                          {t.customLLMName} <span style={{ color: 'var(--accent-cyan)' }}>*</span>
                        </label>
                        <input
                          type="text"
                          placeholder="e.g., My Custom LLM"
                          value={customLLM.name}
                          onChange={e => setCustomLLM({ ...customLLM, name: e.target.value })}
                          className="w-full mt-1 px-3 py-2 rounded-lg border text-sm"
                          style={{ borderColor: 'var(--border-glass)', backgroundColor: 'var(--bg)' }}
                        />
                        <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{t.customLLMNameDesc}</div>
                      </div>
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                          {t.customLLMModel} <span style={{ color: 'var(--accent-cyan)' }}>*</span>
                        </label>
                        <input
                          type="text"
                          placeholder="e.g., gpt-4, claude-3-opus"
                          value={customLLM.model}
                          onChange={e => setCustomLLM({ ...customLLM, model: e.target.value })}
                          className="w-full mt-1 px-3 py-2 rounded-lg border text-sm"
                          style={{ borderColor: 'var(--border-glass)', backgroundColor: 'var(--bg)' }}
                        />
                        <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{t.customLLMModelDesc}</div>
                      </div>
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                          {t.customLLMBaseURL} <span style={{ color: 'var(--accent-cyan)' }}>*</span>
                        </label>
                        <input
                          type="text"
                          placeholder="e.g., https://api.openai.com/v1"
                          value={customLLM.base_url}
                          onChange={e => setCustomLLM({ ...customLLM, base_url: e.target.value })}
                          className="w-full mt-1 px-3 py-2 rounded-lg border text-sm"
                          style={{ borderColor: 'var(--border-glass)', backgroundColor: 'var(--bg)' }}
                        />
                        <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{t.customLLMBaseURLDesc}</div>
                      </div>
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                          {t.customLLMAPIKey} <span style={{ color: 'var(--accent-cyan)' }}>*</span>
                        </label>
                        <input
                          type="password"
                          placeholder="Your API key"
                          value={customLLM.api_key}
                          onChange={e => setCustomLLM({ ...customLLM, api_key: e.target.value })}
                          className="w-full mt-1 px-3 py-2 rounded-lg border text-sm"
                          style={{ borderColor: 'var(--border-glass)', backgroundColor: 'var(--bg)' }}
                        />
                        <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{t.customLLMAPIKeyDesc}</div>
                      </div>
                      <div className="flex gap-2 pt-2">
                        <button
                          onClick={handleAddCustomLLM}
                          className="flex-1 py-2 rounded-lg text-sm font-medium transition-colors"
                          style={{ background: 'linear-gradient(to right, var(--accent-cyan), var(--accent-violet))', color: 'white' }}
                        >
                          {t.customLLMAdd}
                        </button>
                        <button
                          onClick={() => setShowCustomLLM(false)}
                          className="flex-1 py-2 rounded-lg text-sm font-medium transition-colors"
                          style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-primary)' }}
                        >
                          {t.customLLMCancel}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Max Turns */}
              <div className="mb-8">
                <div className="flex items-center gap-2 mb-3">
                  <h3 className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{t.maxTurns}</h3>
                  <HelpIcon text={t.maxTurnsHelp} />
                </div>
                <div className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border-glass)' }}>
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>{t.interactionTurns}</span>
                    <span className="text-sm font-mono" style={{ color: 'var(--accent-cyan)' }}>{settings.max_turns}</span>
                  </div>
                  <input
                    type="range"
                    min={5}
                    max={100}
                    step={5}
                    value={settings.max_turns}
                    onChange={e => update('max_turns', parseInt(e.target.value))}
                    className="w-full"
                    style={{ accentColor: 'var(--accent-cyan)' }}
                  />
                  <div className="flex justify-between text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                    <span>5</span><span>100</span>
                  </div>
                </div>
              </div>

              {/* Timeouts */}
              <div className="mb-8">
                <h3 className="text-sm font-medium mb-3" style={{ color: 'var(--text-primary)' }}>{t.timeouts}</h3>
                <div className="space-y-3">
                  {[
                    { key: 'command_timeout' as const, label: t.commandTimeout, help: t.commandTimeoutHelp, value: settings.command_timeout, min: 60, max: 1200, step: 30, suffix: 's' },
                    { key: 'test_timeout' as const, label: t.testTimeout, help: t.testTimeoutHelp, value: settings.test_timeout, min: 60, max: 1800, step: 60, suffix: 's' },
                  ].map(({ key, label, help, value, min, max, step, suffix }) => (
                    <div key={key} className="rounded-xl p-4 border" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border-glass)' }}>
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>{label}</span>
                          <HelpIcon text={help} />
                        </div>
                        <span className="text-sm font-mono" style={{ color: 'var(--accent-cyan)' }}>{value}{suffix}</span>
                      </div>
                      <input
                        type="range"
                        min={min}
                        max={max}
                        step={step}
                        value={value}
                        onChange={e => update(key, parseInt(e.target.value))}
                        className="w-full"
                        style={{ accentColor: 'var(--accent-cyan)' }}
                      />
                    </div>
                  ))}
                </div>
              </div>

              {/* Toggles */}
              <div className="mb-8">
                <h3 className="text-sm font-medium mb-3" style={{ color: 'var(--text-primary)' }}>{t.options}</h3>
                <div className="space-y-3">
                  {[
                    { key: 'use_repo_dockerfile' as const, label: t.useRepoDockerfile, desc: t.useRepoDockerfileDesc, help: t.useRepoDockerfileHelp },
                    { key: 'use_uv' as const, label: t.useUv, desc: t.useUvDesc, help: t.useUvHelp },
                    { key: 'use_custom_plan' as const, label: t.customPlan, desc: t.customPlanDesc, help: t.customPlanHelp },
                  ].map(({ key, label, desc, help }) => (
                    <label
                      key={key}
                      className="flex items-center justify-between p-3 rounded-xl border cursor-pointer transition-colors"
                      style={{ borderColor: 'var(--border-glass)', backgroundColor: 'transparent' }}
                    >
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{label}</div>
                          <HelpIcon text={help} />
                        </div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{desc}</div>
                      </div>
                      <button
                        role="switch"
                        aria-checked={settings[key]}
                        onClick={() => update(key, !settings[key])}
                        className="relative w-11 h-6 rounded-full transition-colors duration-200 flex-shrink-0"
                        style={{ backgroundColor: settings[key] ? 'var(--accent-cyan)' : 'var(--bg-secondary)', border: settings[key] ? 'none' : '1px solid var(--border-glass)' }}
                      >
                        <motion.div
                          animate={{ x: settings[key] ? 20 : 2 }}
                          transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                          className="absolute top-1 w-4 h-4 rounded-full shadow"
                          style={{ backgroundColor: settings[key] ? 'white' : 'var(--text-primary)' }}
                        />
                      </button>
                    </label>
                  ))}
                </div>
              </div>

              {/* Close */}
              <button
                onClick={onClose}
                className="w-full py-3 rounded-xl font-medium text-sm transition-all"
                style={{ background: 'linear-gradient(to right, var(--accent-cyan), var(--accent-violet))', color: 'white' }}
              >
                {t.applySettings}
              </button>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
