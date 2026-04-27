const rawBase = (import.meta.env.VITE_API_BASE_URL || '/api').trim();
const BASE = rawBase.endsWith('/') ? rawBase.slice(0, -1) : rawBase;

export interface RepoInfo {
  owner: string;
  repo: string;
  description: string;
  stars: number;
  language: string;
  topics: string[];
  fork: boolean;
  url: string;
}

export interface TaskResponse {
  task_id: string;
  status: string;
  repo_url: string;
  repo_name: string;
  created_at: string;
}

export interface TaskStatus {
  task_id: string;
  status: string;
  repo_url: string;
  repo_name: string;
  stages: Record<string, string>;
  current_stage: string;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface StageUpdate {
  stage: string;
  status: string;
  message: string;
  timestamp: string;
}

export interface LogLine {
  line: string;
  line_colored?: string;
  stage: string;
  timestamp: string;
}

export interface ToolCallEvent {
  tool_name: string;
  tool_args: Record<string, unknown>;
  tool_description?: string;
  stage: string;
  timestamp: string;
}

export interface TestCommand {
  command: string;
  description?: string;
  type?: string;
  source?: string;
}

export interface TaskResult {
  task_id: string;
  status: string;
  language: string | null;
  framework: string | null;
  base_image: string | null;
  dockerfile_content: string | null;
  commands: string[];
  test_passed: boolean | null;
  test_summary: string | null;
  test_commands: TestCommand[];
  test_functions: Record<string, unknown>[];
  entry_point: string | null;
  error: string | null;
  completed_at: string | null;
  memory_summary: string | null;
  logs: Array<{ line: string; stage: string; timestamp: string }>;
  tool_calls: ToolCallEvent[];
}

export interface UserFeedback {
  feedback_id?: string;
  task_id: string;
  repo_name: string;
  status: string;
  overall_rating: number;
  ease_of_use_rating: number;
  what_went_well?: string;
  what_could_improve?: string;
  additional_comments?: string;
  error_message?: string;
  user_email?: string;
  created_at?: string;
  updated_at?: string;
}

export async function fetchRepoInfo(repoInput: string): Promise<RepoInfo> {
  const ownerRepo = normalizeRepoInput(repoInput);
  const [owner, repo] = ownerRepo.split('/');
  const resp = await fetch(`${BASE}/repos/${owner}/${repo}`);
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `Repository not found: ${ownerRepo}`);
  }
  return resp.json();
}

export async function createTask(
  repoUrl: string,
  settings: {
    llm_model: string;
    max_turns: number;
    command_timeout: number;
    test_timeout: number;
    use_repo_dockerfile: boolean;
    use_uv: boolean;
    use_custom_plan: boolean;
    custom_llm?: {
      name: string;
      model: string;
      base_url: string;
      api_key: string;
    };
  }
): Promise<TaskResponse> {
  const resp = await fetch(`${BASE}/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ repo_url: repoUrl, ...settings }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function uploadZipTask(
  file: File,
  settings: {
    llm_model: string;
    max_turns: number;
    command_timeout: number;
    test_timeout: number;
    use_repo_dockerfile: boolean;
    use_uv: boolean;
    use_custom_plan: boolean;
    custom_llm?: {
      name: string;
      model: string;
      base_url: string;
      api_key: string;
    };
  }
): Promise<TaskResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('llm_model', settings.llm_model);
  formData.append('max_turns', settings.max_turns.toString());
  formData.append('command_timeout', settings.command_timeout.toString());
  formData.append('test_timeout', settings.test_timeout.toString());
  formData.append('use_repo_dockerfile', settings.use_repo_dockerfile.toString());
  formData.append('use_uv', settings.use_uv.toString());
  formData.append('use_custom_plan', settings.use_custom_plan.toString());

  const resp = await fetch(`${BASE}/tasks/upload-zip`, {
    method: 'POST',
    body: formData,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function getTaskStatus(taskId: string): Promise<TaskStatus> {
  const resp = await fetch(`${BASE}/tasks/${taskId}`);
  if (!resp.ok) throw new Error(`Task not found: ${taskId}`);
  return resp.json();
}

export async function getTaskResult(taskId: string): Promise<TaskResult> {
  const resp = await fetch(`${BASE}/tasks/${taskId}/result`);
  if (!resp.ok) {
    if (resp.status === 202) throw new Error('Task not yet completed');
    throw new Error(`HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function getTaskLogs(taskId: string, limit?: number): Promise<{ logs: LogLine[] }> {
  const url = limit ? `${BASE}/tasks/${taskId}/logs?limit=${limit}` : `${BASE}/tasks/${taskId}/logs`;
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function getPytestExecutionResults(taskId: string): Promise<Record<string, unknown>> {
  const resp = await fetch(`${BASE}/tasks/${taskId}/pytest-execution`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return data.data;
}

export async function getPytestCollectionResults(taskId: string): Promise<Record<string, unknown>> {
  const resp = await fetch(`${BASE}/tasks/${taskId}/pytest-collection`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return data.data;
}

export async function downloadDockerfile(taskId: string): Promise<string> {
  const result = await getTaskResult(taskId);
  if (!result.dockerfile_content) throw new Error('No Dockerfile available');
  return result.dockerfile_content;
}

export interface AnalysisResult {
  repo: string;
  metadata: {
    stars: number;
    forks: number;
    watchers: number;
    open_issues: number;
    last_updated: string;
    default_branch: string;
  };
  branches: Array<{
    branch: string;
    default: boolean;
    last_commit_iso: string;
    last_commit_age_days: number;
    ahead_by: number | null;
    behind_by: number | null;
  }>;
  issues_count: number;
  prs_count: number;
  recent_issues: Array<{
    id: number;
    number: number;
    title: string;
    body: string;
    user: string;
    state: string;
    url: string;
  }>;
  recent_prs: Array<{
    id: number;
    number: number;
    title: string;
    body: string;
    user: string;
    state: string;
    url: string;
  }>;
  code_metrics?: {
    file_count: number;
    total_tokens: number;
    avg_tokens_per_file: number;
    maintainability_index: number;
    comment_density: number;
    lint_warnings: number;
    max_depth: number;
    module_count: number;
  };
  critical_functions?: Array<{
    file: string;
    function: string;
    rating: string;
    complexity: number;
    line: number;
  }>;
  dependency_analysis?: {
    total_modules: number;
    total_dependencies: number;
    high_coupling_modules: string[];
    avg_coupling: number;
  };
}

export async function analyzeRepo(repoInput: string): Promise<AnalysisResult> {
  const ownerRepo = normalizeRepoInput(repoInput);
  const [owner, repo] = ownerRepo.split('/');
  const resp = await fetch(`${BASE}/analyze/${owner}/${repo}`);
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `Analysis failed: ${ownerRepo}`);
  }
  return resp.json();
}

export function createSSEConnection(taskId: string): EventSource {
  return new EventSource(`${BASE}/tasks/${taskId}/events`);
}

export async function executeInContainer(taskId: string, command: string): Promise<{ output: string; exit_code: number; error?: string }> {
  const resp = await fetch(`${BASE}/tasks/${taskId}/exec`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ command }),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function runDockerImage(taskId: string): Promise<{ container_id: string; image_name: string; status: string }> {
  const resp = await fetch(`${BASE}/tasks/${taskId}/run`, {
    method: 'POST',
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export interface Container {
  id: string;
  name: string;
  image: string;
  status: string;
  created: string;
}

export async function listContainers(): Promise<Container[]> {
  try {
    const resp = await fetch(`${BASE}/containers`);
    if (!resp.ok) {
      console.error(`Failed to list containers: HTTP ${resp.status}`);
      return [];
    }
    const data = await resp.json();
    return data.containers || [];
  } catch (error) {
    console.error('Failed to list containers:', error);
    return [];
  }
}

export async function executeInDockerContainer(containerId: string, command: string): Promise<{ output: string; exit_code: number; error?: string }> {
  try {
    const resp = await fetch(`${BASE}/containers/${containerId}/exec`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command }),
    });
    if (!resp.ok) {
      const error = await resp.json().catch(() => ({ detail: `HTTP ${resp.status}` }));
      throw new Error(error.detail || `HTTP ${resp.status}`);
    }
    return resp.json();
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    return {
      output: '',
      exit_code: 1,
      error: message
    };
  }
}

function normalizeRepoInput(input: string): string {
  const trimmed = input.trim().replace(/\/$/, '');
  // Already owner/repo
  if (/^[^/]+\/[^/]+$/.test(trimmed)) return trimmed;
  // GitHub URL
  const match = trimmed.match(/github\.com\/([^/]+)\/([^/\s]+)/);
  if (match) return `${match[1]}/${match[2].replace(/\.git$/, '')}`;
  // git@ URL
  const sshMatch = trimmed.match(/github\.com[/:]([^/]+)\/([^/\s]+?)(?:\.git)?$/);
  if (sshMatch) return `${sshMatch[1]}/${sshMatch[2]}`;
  throw new Error(`Invalid repo format: ${input}`);
}

// Feedback API functions
export async function submitFeedback(feedback: UserFeedback): Promise<UserFeedback> {
  const resp = await fetch(`${BASE}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(feedback),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function getFeedbackList(skip: number = 0, limit: number = 50): Promise<{ feedbacks: UserFeedback[]; total: number }> {
  const resp = await fetch(`${BASE}/feedback?skip=${skip}&limit=${limit}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function getFeedbackDetail(feedbackId: string): Promise<UserFeedback> {
  const resp = await fetch(`${BASE}/feedback/${feedbackId}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function getTaskFeedback(taskId: string): Promise<{ task_id: string; feedbacks: UserFeedback[] }> {
  const resp = await fetch(`${BASE}/feedback/task/${taskId}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function getFeedbackStats(): Promise<{
  total: number;
  avg_overall_rating: number;
  avg_ease_of_use_rating: number;
  by_status: Record<string, number>;
}> {
  const resp = await fetch(`${BASE}/feedback/stats`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function deleteFeedback(feedbackId: string): Promise<{ feedback_id: string; status: string }> {
  const resp = await fetch(`${BASE}/feedback/${feedbackId}`, {
    method: 'DELETE',
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}
