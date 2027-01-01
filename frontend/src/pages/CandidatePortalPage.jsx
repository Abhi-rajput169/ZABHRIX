import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, Building2, MapPin, MessageSquareText, Video } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { formatDate, humanizeLabel } from '../lib/format';
import { Alert, EmptyState, LoadingState, StatusBadge } from '../components/ui';

export default function CandidatePortalPage() {
  const { user } = useAuth();
  const [applications, setApplications] = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [answersByInterview, setAnswersByInterview] = useState({});
  const [submittingId, setSubmittingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [appData, ivData] = await Promise.all([
        apiRequest('/api/v1/portal/applications'),
        apiRequest('/api/v1/interviews/my'),
      ]);
      setApplications(appData || []);
      setInterviews(ivData || []);
    } catch (err) {
      setError(err.message || 'Could not load portal data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleWithdraw = async (appId) => {
    setError('');
    setNotice('');
    try {
      await apiRequest(`/api/v1/portal/applications/${appId}/withdraw`, {
        method: 'PATCH',
      });
      setNotice('Application withdrawn.');
      await loadData();
    } catch (err) {
      setError(err.message || 'Could not withdraw application');
    }
  };

  const setAnswer = (interviewId, questionId, value) => {
    setAnswersByInterview((prev) => ({
      ...prev,
      [interviewId]: {
        ...(prev[interviewId] || {}),
        [questionId]: value,
      },
    }));
  };

  const handleSubmitInterview = async (interview) => {
    setSubmittingId(interview.id);
    setError('');
    setNotice('');
    try {
      const map = answersByInterview[interview.id] || {};
      const payloadAnswers = interview.questions
        .map((q) => ({
          question_id: q.id,
          answer: (map[q.id] ?? q.candidate_answer ?? '').trim(),
        }))
        .filter((a) => a.answer.length >= 5);

      if (!payloadAnswers.length) {
        setError('Please write at least one answer (5+ characters) before submitting.');
        return;
      }

      await apiRequest(`/api/v1/interviews/${interview.id}/submit`, {
        method: 'POST',
        body: { answers: payloadAnswers },
      });
      setNotice('Interview submitted and evaluated. The hiring team will review your report.');
      await loadData();
    } catch (err) {
      setError(err.message || 'Could not submit interview answers');
    } finally {
      setSubmittingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Track your applications and complete AI screening interviews.
          </p>
        </div>
        <Link
          to="/jobs"
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Briefcase className="h-4 w-4" /> Explore Open Jobs
        </Link>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {notice && <Alert type="success">{notice}</Alert>}

      {loading ? (
        <LoadingState label="Loading your portal..." />
      ) : (
        <>
          {/* AI Interviews Section */}
          {interviews.length > 0 && (
            <section className="space-y-4">
              <div className="flex items-center gap-2">
                <MessageSquareText className="h-5 w-5 text-indigo-600" />
                <h2 className="text-xl font-bold text-slate-900">
                  AI Interviews ({interviews.length})
                </h2>
              </div>

              {interviews.map((iv) => {
                const isCompleted = iv.status === 'COMPLETED';
                const answersMap = answersByInterview[iv.id] || {};
                return (
                  <div
                    key={iv.id}
                    className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
                  >
                    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-lg font-bold text-slate-900">
                            {iv.job_title}
                          </h3>
                          <StatusBadge status={iv.status} />
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                            {iv.mode === 'VIDEO_CALL' ? 'Video Call' : 'Written Q&A'}
                          </span>
                        </div>
                        <p className="mt-0.5 text-xs text-slate-500">
                          {iv.organization_name} · Invited {formatDate(iv.created_at)} · Up to {iv.max_questions} questions
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {isCompleted ? (
                          <span className="text-xs font-semibold text-emerald-700">
                            Submitted {formatDate(iv.completed_at)}
                          </span>
                        ) : iv.mode === 'VIDEO_CALL' ? (
                          <Link
                            to={`/portal/interviews/${iv.id}`}
                            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
                          >
                            <Video className="h-4 w-4" />
                            Join Video Interview
                          </Link>
                        ) : null}
                      </div>
                    </div>

                    {iv.mode === 'VIDEO_CALL' && !isCompleted ? (
                      <p className="rounded-xl bg-indigo-50 px-4 py-3 text-xs text-indigo-800">
                        This is a live adaptive AI video interview. Your camera and
                        microphone will be recorded with your consent, and the AI
                        interviewer will adapt follow-up questions to your spoken answers.
                      </p>
                    ) : (
                      <>
                        <div className="space-y-4">
                          {iv.questions.map((q) => (
                            <div
                              key={q.id}
                              className="rounded-xl bg-slate-50 p-4"
                            >
                              <div className="text-xs font-semibold text-indigo-700">
                                Q{q.order_index} · {humanizeLabel(q.category)}
                              </div>
                              <p className="mt-1 text-sm font-medium text-slate-900">
                                {q.question_text}
                              </p>
                              <textarea
                                rows={3}
                                disabled={isCompleted}
                                value={answersMap[q.id] ?? q.candidate_answer ?? ''}
                                onChange={(e) => setAnswer(iv.id, q.id, e.target.value)}
                                placeholder="Write your detailed answer here..."
                                className="mt-2.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
                              />
                            </div>
                          ))}
                        </div>

                        {!isCompleted && (
                          <div className="mt-4 flex justify-end">
                            <button
                              onClick={() => handleSubmitInterview(iv)}
                              disabled={submittingId === iv.id}
                              className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                            >
                              {submittingId === iv.id
                                ? 'Submitting & Evaluating...'
                                : 'Submit Interview'}
                            </button>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Applications Section */}
          <section className="space-y-4">
            <h2 className="text-xl font-bold text-slate-900">My Applications</h2>
            {applications.length === 0 ? (
              <EmptyState
                icon={Briefcase}
                title="No applications yet"
                description="Browse open roles and apply directly with your PDF or DOCX resume."
                action={
                  <Link
                    to="/jobs"
                    className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    Browse Jobs
                  </Link>
                }
              />
            ) : (
              <div className="space-y-4">
                {applications.map((app) => {
                  const canWithdraw = [
                    'NEW',
                    'UNDER_REVIEW',
                    'SHORTLISTED',
                    'INTERVIEW',
                  ].includes(app.status);
                  return (
                    <div
                      key={app.id}
                      className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:flex-row sm:items-center"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2.5">
                          <Link
                            to={`/jobs/${app.job_id}`}
                            className="text-lg font-bold text-slate-900 hover:text-indigo-600"
                          >
                            {app.job_title}
                          </Link>
                          <StatusBadge status={app.status} />
                        </div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                          <span className="inline-flex items-center gap-1 font-medium text-indigo-600">
                            <Building2 className="h-3.5 w-3.5" />
                            {app.organization_name}
                          </span>
                          {app.location && (
                            <span className="inline-flex items-center gap-1">
                              <MapPin className="h-3.5 w-3.5" />
                              {app.location}
                            </span>
                          )}
                          <span>{humanizeLabel(app.workplace_type)}</span>
                          <span>Applied {formatDate(app.applied_at)}</span>
                        </div>
                      </div>

                      {canWithdraw && (
                        <button
                          onClick={() => handleWithdraw(app.id)}
                          className="shrink-0 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                        >
                          Withdraw
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
