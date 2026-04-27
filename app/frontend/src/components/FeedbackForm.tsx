import { useState } from 'react';
import { useI18n } from '../i18n';
import { submitFeedback } from '../api';
import type { UserFeedback } from '../api';

interface FeedbackFormProps {
  taskId: string;
  repoName: string;
  status: string;
  errorMessage?: string;
  onSubmitSuccess?: () => void;
}

export function FeedbackForm({
  taskId,
  repoName,
  status,
  errorMessage,
  onSubmitSuccess,
}: FeedbackFormProps) {
  const { t } = useI18n();
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  const [formData, setFormData] = useState({
    overall_rating: 0,
    ease_of_use_rating: 0,
    what_went_well: '',
    what_could_improve: '',
    additional_comments: '',
    user_email: '',
  });

  const handleRatingChange = (field: string, value: number) => {
    setFormData((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const handleTextChange = (field: string, value: string) => {
    setFormData((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    // Validate at least one rating is provided
    if (formData.overall_rating === 0 && formData.ease_of_use_rating === 0) {
      setError(t.feedbackRequired);
      return;
    }

    setLoading(true);

    try {
      const feedback: UserFeedback = {
        task_id: taskId,
        repo_name: repoName,
        status,
        overall_rating: formData.overall_rating,
        ease_of_use_rating: formData.ease_of_use_rating,
        what_went_well: formData.what_went_well || undefined,
        what_could_improve: formData.what_could_improve || undefined,
        additional_comments: formData.additional_comments || undefined,
        error_message: errorMessage || undefined,
        user_email: formData.user_email || undefined,
      };

      await submitFeedback(feedback);
      setSubmitted(true);
      onSubmitSuccess?.();

      // Reset form after 3 seconds
      setTimeout(() => {
        setSubmitted(false);
        setFormData({
          overall_rating: 0,
          ease_of_use_rating: 0,
          what_went_well: '',
          what_could_improve: '',
          additional_comments: '',
          user_email: '',
        });
      }, 3000);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.feedbackError);
    } finally {
      setLoading(false);
    }
  };

  if (submitted) {
    return (
      <div className="mt-6 p-4 bg-green-50 border border-green-200 rounded-lg">
        <p className="text-green-800 font-medium">{t.feedbackSubmitted}</p>
      </div>
    );
  }

  return (
    <div className="mt-6 border border-gray-200 rounded-lg overflow-hidden">
      {/* Header - Always visible */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-4 py-3 bg-gray-50 hover:bg-gray-100 transition-colors flex items-center justify-center gap-2"
      >
        <span className="text-lg font-semibold">{t.shareFeedback}</span>
        <svg
          className={`w-5 h-5 text-gray-600 transition-transform ${expanded ? 'rotate-180' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
        </svg>
      </button>

      {/* Form - Collapsible */}
      {expanded && (
        <div className="p-4 bg-gray-50 border-t border-gray-200">
      <h3 className="text-lg font-semibold mb-2">{t.shareFeedback}</h3>
      <p className="text-sm text-gray-600 mb-4">{t.feedbackDesc}</p>

      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Overall Rating */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.overallRating}
          </label>
          <div className="flex gap-2">
            {[1, 2, 3, 4, 5].map((rating) => (
              <button
                key={rating}
                type="button"
                onClick={() => handleRatingChange('overall_rating', rating)}
                className={`w-10 h-10 rounded-lg font-semibold transition-colors ${
                  formData.overall_rating === rating
                    ? 'bg-blue-500 text-white'
                    : 'bg-white border border-gray-300 text-gray-700 hover:border-blue-500'
                }`}
              >
                {rating}
              </button>
            ))}
          </div>
        </div>

        {/* Ease of Use Rating */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.easeOfUseRating}
          </label>
          <div className="flex gap-2">
            {[1, 2, 3, 4, 5].map((rating) => (
              <button
                key={rating}
                type="button"
                onClick={() => handleRatingChange('ease_of_use_rating', rating)}
                className={`w-10 h-10 rounded-lg font-semibold transition-colors ${
                  formData.ease_of_use_rating === rating
                    ? 'bg-blue-500 text-white'
                    : 'bg-white border border-gray-300 text-gray-700 hover:border-blue-500'
                }`}
              >
                {rating}
              </button>
            ))}
          </div>
        </div>

        {/* What went well */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.whatWentWell}
          </label>
          <textarea
            value={formData.what_went_well}
            onChange={(e) => handleTextChange('what_went_well', e.target.value)}
            placeholder="Tell us what worked well..."
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            rows={2}
          />
        </div>

        {/* What could improve */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.whatCouldImprove}
          </label>
          <textarea
            value={formData.what_could_improve}
            onChange={(e) => handleTextChange('what_could_improve', e.target.value)}
            placeholder="What could we improve?"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            rows={2}
          />
        </div>

        {/* Additional comments */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.additionalComments}
          </label>
          <textarea
            value={formData.additional_comments}
            onChange={(e) => handleTextChange('additional_comments', e.target.value)}
            placeholder="Any other thoughts?"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            rows={2}
          />
        </div>

        {/* Email */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            {t.userEmail}
          </label>
          <input
            type="email"
            value={formData.user_email}
            onChange={(e) => handleTextChange('user_email', e.target.value)}
            placeholder="your@email.com"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* Error message */}
        {error && (
          <div className="p-3 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-800">{error}</p>
          </div>
        )}

        {/* Submit button */}
        <button
          type="submit"
          disabled={loading}
          className="w-full px-4 py-2 bg-blue-500 text-white rounded-lg font-medium hover:bg-blue-600 disabled:bg-gray-400 transition-colors"
        >
          {loading ? t.loading : t.submitFeedback}
        </button>
      </form>
        </div>
      )}
    </div>
  );
}
