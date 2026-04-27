import { useState, useEffect } from 'react';
import { useI18n } from '../i18n';
import { getFeedbackList, getFeedbackStats, deleteFeedback } from '../api';
import type { UserFeedback } from '../api';

interface FeedbackStats {
  total: number;
  avg_overall_rating: number;
  avg_ease_of_use_rating: number;
  by_status: Record<string, number>;
}

export function FeedbackDashboard() {
  useI18n(); // Initialize i18n
  const [feedbacks, setFeedbacks] = useState<UserFeedback[]>([]);
  const [stats, setStats] = useState<FeedbackStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [skip, setSkip] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');

  const limit = 10;

  useEffect(() => {
    loadData();
  }, [skip]);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [feedbackData, statsData] = await Promise.all([
        getFeedbackList(skip, limit),
        getFeedbackStats(),
      ]);
      setFeedbacks(feedbackData.feedbacks);
      setStats(statsData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load feedback');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (feedbackId: string) => {
    if (!confirm('确定要删除这条反馈吗？')) return;
    try {
      await deleteFeedback(feedbackId);
      setFeedbacks(feedbacks.filter(f => f.feedback_id !== feedbackId));
      if (stats) {
        setStats({ ...stats, total: stats.total - 1 });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete feedback');
    }
  };

  const handleExport = () => {
    if (feedbacks.length === 0) return;
    const csv = [
      ['Feedback ID', 'Task ID', 'Repo', 'Status', 'Overall Rating', 'Ease Rating', 'Email', 'Created At'].join(','),
      ...feedbacks.map(f =>
        [
          f.feedback_id,
          f.task_id,
          f.repo_name,
          f.status,
          f.overall_rating,
          f.ease_of_use_rating,
          f.user_email || '',
          f.created_at || '',
        ].map(v => `"${v}"`).join(',')
      ),
    ].join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `feedback_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredFeedbacks = feedbacks.filter(f => {
    const matchesSearch =
      f.repo_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.task_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (f.user_email?.toLowerCase().includes(searchTerm.toLowerCase()) ?? false);
    const matchesStatus = statusFilter === 'all' || f.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="min-h-screen p-6" style={{ backgroundColor: 'var(--bg)' }}>
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold mb-2" style={{ color: 'var(--text-primary)' }}>
            反馈管理后台
          </h1>
          <p style={{ color: 'var(--text-secondary)' }}>查看和管理用户反馈</p>
        </div>

        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
            <div className="p-4 rounded-lg border" style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)' }}>
              <div className="text-sm" style={{ color: 'var(--text-muted)' }}>总反馈数</div>
              <div className="text-2xl font-bold mt-1" style={{ color: 'var(--text-primary)' }}>{stats.total}</div>
            </div>
            <div className="p-4 rounded-lg border" style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)' }}>
              <div className="text-sm" style={{ color: 'var(--text-muted)' }}>平均评分</div>
              <div className="text-2xl font-bold mt-1" style={{ color: 'var(--text-primary)' }}>
                {stats.avg_overall_rating.toFixed(1)}
              </div>
            </div>
            <div className="p-4 rounded-lg border" style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)' }}>
              <div className="text-sm" style={{ color: 'var(--text-muted)' }}>易用性评分</div>
              <div className="text-2xl font-bold mt-1" style={{ color: 'var(--text-primary)' }}>
                {stats.avg_ease_of_use_rating.toFixed(1)}
              </div>
            </div>
            <div className="p-4 rounded-lg border" style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)' }}>
              <div className="text-sm" style={{ color: 'var(--text-muted)' }}>成功率</div>
              <div className="text-2xl font-bold mt-1" style={{ color: 'var(--text-primary)' }}>
                {stats.total > 0 ? ((stats.by_status['completed'] || 0) / stats.total * 100).toFixed(0) : 0}%
              </div>
            </div>
          </div>
        )}

        {/* Controls */}
        <div className="mb-6 flex flex-col md:flex-row gap-4">
          <input
            type="text"
            placeholder="搜索仓库、任务ID或邮箱..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="flex-1 px-4 py-2 rounded-lg border"
            style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)', color: 'var(--text-primary)' }}
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 rounded-lg border"
            style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)', color: 'var(--text-primary)' }}
          >
            <option value="all">所有状态</option>
            <option value="completed">成功</option>
            <option value="failed">失败</option>
            <option value="partial">部分成功</option>
          </select>
          <button
            onClick={handleExport}
            disabled={feedbacks.length === 0}
            className="px-6 py-2 rounded-lg font-medium transition-colors disabled:opacity-50"
            style={{ backgroundColor: 'var(--accent-cyan)', color: 'white' }}
          >
            导出 CSV
          </button>
          <button
            onClick={loadData}
            className="px-6 py-2 rounded-lg font-medium border transition-colors"
            style={{ borderColor: 'var(--border-glass)', color: 'var(--text-primary)' }}
          >
            刷新
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="mb-6 p-4 rounded-lg border" style={{ backgroundColor: 'rgba(248,113,113,0.1)', borderColor: 'var(--status-red)' }}>
            <p style={{ color: 'var(--status-red)' }}>{error}</p>
          </div>
        )}

        {/* Loading */}
        {loading ? (
          <div className="text-center py-12" style={{ color: 'var(--text-muted)' }}>
            加载中...
          </div>
        ) : filteredFeedbacks.length === 0 ? (
          <div className="text-center py-12" style={{ color: 'var(--text-muted)' }}>
            暂无反馈
          </div>
        ) : (
          <>
            {/* Feedback List */}
            <div className="space-y-4 mb-6">
              {filteredFeedbacks.map((feedback) => (
                <div
                  key={feedback.feedback_id}
                  className="p-4 rounded-lg border"
                  style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-glass)' }}
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                          {feedback.repo_name}
                        </span>
                        <span
                          className="text-xs px-2 py-1 rounded"
                          style={{
                            backgroundColor:
                              feedback.status === 'completed'
                                ? 'rgba(74, 222, 128, 0.1)'
                                : feedback.status === 'failed'
                                ? 'rgba(248, 113, 113, 0.1)'
                                : 'rgba(59, 130, 246, 0.1)',
                            color:
                              feedback.status === 'completed'
                                ? 'var(--status-green)'
                                : feedback.status === 'failed'
                                ? 'var(--status-red)'
                                : 'var(--accent-cyan)',
                          }}
                        >
                          {feedback.status}
                        </span>
                      </div>
                      <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                        Task ID: {feedback.task_id}
                      </div>
                    </div>
                    <button
                      onClick={() => handleDelete(feedback.feedback_id!)}
                      className="text-xs px-3 py-1 rounded border transition-colors"
                      style={{ borderColor: 'var(--status-red)', color: 'var(--status-red)' }}
                    >
                      删除
                    </button>
                  </div>

                  {/* Ratings */}
                  <div className="grid grid-cols-2 gap-4 mb-3">
                    <div>
                      <div className="text-xs" style={{ color: 'var(--text-muted)' }}>总体评分</div>
                      <div className="flex gap-1 mt-1">
                        {[...Array(5)].map((_, i) => (
                          <span
                            key={i}
                            className="text-lg"
                            style={{ opacity: i < feedback.overall_rating ? 1 : 0.3 }}
                          >
                            ★
                          </span>
                        ))}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs" style={{ color: 'var(--text-muted)' }}>易用性</div>
                      <div className="flex gap-1 mt-1">
                        {[...Array(5)].map((_, i) => (
                          <span
                            key={i}
                            className="text-lg"
                            style={{ opacity: i < feedback.ease_of_use_rating ? 1 : 0.3 }}
                          >
                            ★
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Feedback text */}
                  {(feedback.what_went_well || feedback.what_could_improve || feedback.additional_comments) && (
                    <div className="space-y-2 mb-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
                      {feedback.what_went_well && (
                        <div>
                          <span className="font-medium">做得好：</span> {feedback.what_went_well}
                        </div>
                      )}
                      {feedback.what_could_improve && (
                        <div>
                          <span className="font-medium">可改进：</span> {feedback.what_could_improve}
                        </div>
                      )}
                      {feedback.additional_comments && (
                        <div>
                          <span className="font-medium">其他：</span> {feedback.additional_comments}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Footer */}
                  <div className="flex items-center justify-between text-xs" style={{ color: 'var(--text-muted)' }}>
                    <div>
                      {feedback.user_email && <span>{feedback.user_email}</span>}
                    </div>
                    <div>
                      {feedback.created_at && new Date(feedback.created_at).toLocaleDateString('zh-CN')}
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between">
              <button
                onClick={() => setSkip(Math.max(0, skip - limit))}
                disabled={skip === 0}
                className="px-4 py-2 rounded-lg border transition-colors disabled:opacity-50"
                style={{ borderColor: 'var(--border-glass)', color: 'var(--text-primary)' }}
              >
                上一页
              </button>
              <span style={{ color: 'var(--text-muted)' }}>
                {skip / limit + 1} / {Math.ceil((stats?.total || 0) / limit)}
              </span>
              <button
                onClick={() => setSkip(skip + limit)}
                disabled={feedbacks.length < limit}
                className="px-4 py-2 rounded-lg border transition-colors disabled:opacity-50"
                style={{ borderColor: 'var(--border-glass)', color: 'var(--text-primary)' }}
              >
                下一页
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
