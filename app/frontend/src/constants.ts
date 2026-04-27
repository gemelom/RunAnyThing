export const STAGE_ORDER = ['cloning', 'analyzing', 'building', 'configuring', 'testing'] as const;

export const STAGE_META: Record<string, { emoji: string; labelKey: string }> = {
  cloning: { emoji: '📥', labelKey: 'stageCloning' },
  analyzing: { emoji: '🔍', labelKey: 'stageAnalyzing' },
  building: { emoji: '🐳', labelKey: 'stageBuilding' },
  configuring: { emoji: '⚙️', labelKey: 'stageConfiguring' },
  testing: { emoji: '✅', labelKey: 'stageTesting' },
};
