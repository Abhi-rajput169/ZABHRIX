import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  FileText,
  Layers,
  MapPin,
  MessageSquareText,
  ShieldAlert,
  Sparkles,
  UploadCloud,
  Video,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiRequest, fetchAuthenticatedBlobUrl } from '../../lib/api';
import {
  APPLICATION_STATUS_TRANSITIONS,
  canWriteOrgData,
  formatCurrencyRange,
  formatDate,
  formatFileSize,
  humanizeLabel,
} from '../../lib/format';
import { Alert, EmptyState, LoadingState, StatusBadge } from '../../components/ui';

const TABS = [
  { id: 'overview', label: 'Overview', icon: FileText },
  { id: 'upload', label: 'Bulk Upload', icon: UploadCloud },
  { id: 'pipeline', label: 'Pipeline', icon: Layers },
  { id: 'matching', label: 'AI Matching', icon: Sparkles },
  { id: 'interviews', label: 'AI Interviews', icon: MessageSquareText },
];

export default function JobWorkspacePage() {
  const { jobId } = useParams();
  const { activeRole } = useAuth();
  const canWrite = canWriteOrgData(activeRole);

  const [activeTab, setActiveTab] = useState('overview');
  const [job, setJob] = useState(null);
  const [candidatesMap, setCandidatesMap] = useState({});
  const [applications, setApplications] = useState([]);
  const [pipeline, setPipeline] = useState(null);
  const [assessments, setAssessments] = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [interviewCandidateId, setInterviewCandidateId] = useState('');
  const [interviewMode, setInterviewMode] = useState('VIDEO_CALL');
  const [interviewQuestionCount, setInterviewQuestionCount] = useState(5);
  const [interviewFocusNotes, setInterviewFocusNotes] = useState('');
  const [creatingInterview, setCreatingInterview] = useState(false);
  const [recordingUrls, setRecordingUrls] = useState({});
  const [loadingRecordingId, setLoadingRecordingId] = useState(null);
  const [statusFilter, setStatusFilter] = useState('');

  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploading, setUploading] = useState(false);

  const [evaluating, setEvaluating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadAll = useCallback(async () => {
    setError('');
    try {
      const [jobData, candData, appData, pipeData, assessData, interviewData] =
        await Promise.all([
          apiRequest(`/api/v1/jobs/${jobId}`),
          apiRequest('/api/v1/candidates/'),
          apiRequest(`/api/v1/applications/jobs/${jobId}`),
          apiRequest(`/api/v1/applications/jobs/${jobId}/pipeline`),
          apiRequest(`/api/v1/assessments/jobs/${jobId}`),
          apiRequest(`/api/v1/interviews/?job_id=${jobId}`),
        ]);
      setJob(jobData);
      const map = {};
      (candData || []).forEach((c) => {
        map[c.id] = c;
      });
      setCandidatesMap(map);
      setApplications(appData || []);
      setPipeline(pipeData);
      setAssessments(assessData || []);
      setInterviews(interviewData || []);
      if (appData?.length && !interviewCandidateId) {
        setInterviewCandidateId(appData[0].candidate_id);
      }
    } catch (err) {
      setError(err.message || 'Failed to load job workspace');
    } finally {
      setLoading(false);
    }
  }, [jobId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleJobAction = async (action) => {
    setError('');
    setNotice('');
    try {
      const updated = await apiRequest(`/api/v1/jobs/${jobId}/${action}`, {
        method: 'PATCH',
      });
      setJob(updated);
      setNotice(`Job status updated to ${updated.status}.`);
    } catch (err) {
      setError(err.message || `Could not ${action} job`);
    }
  };

  const handleBulkUpload = async (e) => {
    e.preventDefault();
    if (!selectedFiles.length) return;
    setUploading(true);
    setError('');
    setNotice('');
    try {
      const formData = new FormData();
      selectedFiles.forEach((file) => formData.append('files', file));
      const resp = await apiRequest(
        `/api/v1/candidates/jobs/${jobId}/resumes/bulk-upload`,
        { method: 'POST', body: formData },
      );
      setUploadResult(resp);
      setSelectedFiles([]);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Bulk upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleStatusChange = async (applicationId, newStatus) => {
    setError('');
    setNotice('');
    try {
      await apiRequest(`/api/v1/applications/${applicationId}/status`, {
        method: 'PATCH',
        body: { status: newStatus },
      });
      setNotice(`Application moved to ${humanizeLabel(newStatus)}.`);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Status transition failed');
    }
  };

  const handleEvaluateAll = async () => {
    setEvaluating(true);
    setError('');
    setNotice('');
    try {
      const ranked = await apiRequest(
        `/api/v1/assessments/jobs/${jobId}/evaluate-all`,
        { method: 'POST' },
      );
      setAssessments(ranked || []);
      setNotice(`Evaluated ${ranked?.length || 0} candidate(s) against job requirements.`);
      setActiveTab('matching');
    } catch (err) {
      setError(err.message || 'Evaluation failed');
    } finally {
      setEvaluating(false);
    }
  };

  const handleCreateInterview = async (e) => {
    e.preventDefault();
    if (!interviewCandidateId) return;
    setCreatingInterview(true);
    setError('');
    setNotice('');
    try {
      await apiRequest('/api/v1/interviews/', {
        method: 'POST',
        body: {
          job_id: jobId,
          candidate_id: interviewCandidateId,
          mode: interviewMode,
          question_count: Number(interviewQuestionCount),
          focus_notes: interviewFocusNotes.trim() || null,
        },
      });
      setInterviewFocusNotes('');
      setNotice(
        interviewMode === 'VIDEO_CALL'
          ? 'Adaptive AI video interview created! The candidate can now join from their portal.'
          : 'AI interview created with role-specific questions.',
      );
      await loadAll();
    } catch (err) {
      setError(err.message || 'Could not create AI interview');
    } finally {
      setCreatingInterview(false);
    }
  };

  const handleLoadRecording = async (interviewId) => {
    setLoadingRecordingId(interviewId);
    setError('');
    try {
      const url = await fetchAuthenticatedBlobUrl(
        `/api/v1/interviews/${interviewId}/recording`,
      );
      setRecordingUrls((prev) => ({ ...prev, [interviewId]: url }));
    } catch (err) {
      setError(err.message || 'Could not load interview recording');
    } finally {
      setLoadingRecordingId(null);
    }
  };

  if (loading) return <LoadingState label="Loading job workspace..." />;
  if (!job) return <Alert type="error">{error || 'Job not found'}</Alert>;

  const filteredApps = statusFilter
    ? applications.filter((a) => a.status === statusFilter)
    : applications;

  // Show latest assessment per candidate in the ranked view
  const latestAssessmentsByCandidate = [];
  const seenCandidates = new Set();
  for (const item of assessments) {
    if (seenCandidates.has(item.candidate_id)) continue;
    seenCandidates.add(item.candidate_id);
    latestAssessmentsByCandidate.push(item);
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <Link
            to="/recruiter/jobs"
            className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
          >
            <ArrowLeft className="h-4 w-4" /> Back to Jobs
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              {job.title}
            </h1>
            <StatusBadge status={job.status} />
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-slate-500">
            {job.department && <span>{job.department}</span>}
            {job.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" />
                {job.location}
              </span>
            )}
            <span>{humanizeLabel(job.employment_type)}</span>
            <span>{humanizeLabel(job.workplace_type)}</span>
            <span>{formatCurrencyRange(job.salary_min, job.salary_max, job.currency)}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canWrite && job.status === 'DRAFT' && (
            <button
              onClick={() => handleJobAction('publish')}
              className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              Publish Job
            </button>
          )}
          {canWrite && job.status === 'PUBLISHED' && (
            <button
              onClick={() => handleJobAction('pause')}
              className="rounded-xl bg-amber-500 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-600"
            >
              Pause Job
            </button>
          )}
          {canWrite && job.status !== 'CLOSED' && (
            <button
              onClick={() => handleJobAction('close')}
              className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
            >
              Close Job
            </button>
          )}
          {canWrite && (
            <button
              onClick={handleEvaluateAll}
              disabled={evaluating || applications.length === 0}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {evaluating ? 'Evaluating...' : 'Evaluate All'}
            </button>
          )}
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {notice && <Alert type="success">{notice}</Alert>}

      {/* Tabs */}
      <div className="flex gap-1 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xs">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={`inline-flex shrink-0 items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
              activeTab === id
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
            {id === 'pipeline' && (
              <span
                className={`tabular-nums rounded-full px-2 py-0.5 text-[11px] ${
                  activeTab === id
                    ? 'bg-white/20 text-white'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {applications.length}
              </span>
            )}
            {id === 'matching' && latestAssessmentsByCandidate.length > 0 && (
              <span
                className={`tabular-nums rounded-full px-2 py-0.5 text-[11px] ${
                  activeTab === id
                    ? 'bg-white/20 text-white'
                    : 'bg-indigo-50 text-indigo-700'
                }`}
              >
                {latestAssessmentsByCandidate.length}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Tab: Overview */}
      {activeTab === 'overview' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">Description</h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                {job.description}
              </p>
            </div>
            <div className="border-t border-slate-100 pt-5">
              <h2 className="text-base font-bold text-slate-900">
                Structured Requirements ({job.requirements?.length || 0})
              </h2>
              {job.requirements?.length ? (
                <ul className="mt-3 space-y-2">
                  {job.requirements.map((req) => (
                    <li
                      key={req.id}
                      className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2.5 text-sm"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">{req.name}</span>
                        <span className="ml-2 text-xs text-slate-500">
                          {humanizeLabel(req.requirement_type)}
                          {req.min_years != null ? ` • ${req.min_years}+ yrs` : ''}
                        </span>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          req.is_mandatory
                            ? 'bg-indigo-50 text-indigo-700'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {req.is_mandatory ? 'Mandatory' : 'Optional'}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-slate-500">
                  No structured requirements defined yet — matching will fall back to job
                  description keywords.
                </p>
              )}
            </div>
          </div>

          <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-bold text-slate-900">Snapshot</h2>
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between">
                <dt className="text-slate-500">Applicants</dt>
                <dd className="tabular-nums font-bold text-slate-900">
                  {pipeline?.total_applications || 0}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Shortlisted</dt>
                <dd className="tabular-nums font-bold text-indigo-600">
                  {pipeline?.counts_by_status?.SHORTLISTED || 0}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Interviewing</dt>
                <dd className="tabular-nums font-bold text-violet-600">
                  {pipeline?.counts_by_status?.INTERVIEW || 0}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Published</dt>
                <dd className="font-medium text-slate-900">
                  {formatDate(job.published_at)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Closing Date</dt>
                <dd className="font-medium text-slate-900">
                  {formatDate(job.closing_at)}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}

      {/* Tab: Bulk Upload */}
      {activeTab === 'upload' && (
        <div className="space-y-6">
          {!canWrite ? (
            <Alert type="info">
              Only ADMIN and RECRUITER roles can upload resumes.
            </Alert>
          ) : (
            <form
              onSubmit={handleBulkUpload}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
            >
              <h2 className="text-base font-bold text-slate-900">
                Upload Candidate Resumes
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Select up to 25 PDF or DOCX files (max 10 MB each). Files are validated
                by signature, deduplicated via SHA-256, parsed automatically, and linked
                to this job.
              </p>

              <label className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-12 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
                <UploadCloud className="mb-3 h-9 w-9 text-indigo-500" />
                <span className="text-sm font-semibold text-slate-800">
                  {selectedFiles.length
                    ? `${selectedFiles.length} file(s) selected`
                    : 'Click to select PDF or DOCX resumes'}
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  Supports multi-select
                </span>
                <input
                  type="file"
                  accept=".pdf,.docx"
                  multiple
                  className="hidden"
                  onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
                />
              </label>

              {selectedFiles.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {selectedFiles.map((f, idx) => (
                    <span
                      key={`${f.name}-${idx}`}
                      className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700"
                    >
                      {f.name}
                    </span>
                  ))}
                </div>
              )}

              <div className="mt-5 flex justify-end">
                <button
                  type="submit"
                  disabled={!selectedFiles.length || uploading}
                  className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
                >
                  {uploading ? 'Uploading & Parsing...' : 'Upload & Parse Resumes'}
                </button>
              </div>
            </form>
          )}

          {uploadResult && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="mb-4 flex flex-wrap items-center gap-3 text-xs font-semibold">
                <span className="text-slate-900">
                  Total: {uploadResult.total_files}
                </span>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700">
                  Processed: {uploadResult.processed_count}
                </span>
                <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-700">
                  Duplicates: {uploadResult.duplicate_count}
                </span>
                <span className="rounded-full bg-rose-50 px-2.5 py-1 text-rose-700">
                  Parsing Failed: {uploadResult.parsing_failed_count}
                </span>
                <span className="rounded-full bg-rose-50 px-2.5 py-1 text-rose-700">
                  Rejected: {uploadResult.rejected_count}
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="pb-2.5 pr-4">Filename</th>
                      <th className="pb-2.5 pr-4">Status</th>
                      <th className="pb-2.5 pr-4">Candidate</th>
                      <th className="pb-2.5">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {uploadResult.results.map((item, idx) => (
                      <tr key={idx}>
                        <td className="py-3 pr-4 font-medium text-slate-900">
                          {item.filename}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge status={item.status} />
                        </td>
                        <td className="py-3 pr-4">
                          {item.candidate ? (
                            <Link
                              to={`/recruiter/candidates/${item.candidate.id}`}
                              className="font-medium text-indigo-600 hover:underline"
                            >
                              {item.candidate.full_name ||
                                item.candidate.email ||
                                'View profile'}
                            </Link>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="py-3 text-xs text-slate-500">
                          {item.error ||
                            `cand:${item.candidate_created ? 'new' : 'reused'} • resume:${item.resume_created ? 'new' : 'reused'} • app:${item.application_created ? 'new' : 'reused'}`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab: Pipeline */}
      {activeTab === 'pipeline' && (
        <div className="space-y-5">
          {pipeline && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
              {Object.entries(pipeline.counts_by_status).map(([st, count]) => (
                <button
                  key={st}
                  onClick={() => setStatusFilter(statusFilter === st ? '' : st)}
                  className={`rounded-xl border p-3 text-left transition ${
                    statusFilter === st
                      ? 'border-indigo-500 bg-indigo-50'
                      : 'border-slate-200 bg-white hover:border-slate-300'
                  }`}
                >
                  <div className="truncate text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    {humanizeLabel(st)}
                  </div>
                  <div className="tabular-nums mt-1 text-xl font-bold text-slate-900">
                    {count}
                  </div>
                </button>
              ))}
            </div>
          )}

          {filteredApps.length === 0 ? (
            <EmptyState
              icon={Layers}
              title="No applications in this stage"
              description={
                statusFilter
                  ? 'Clear the stage filter to see all applications.'
                  : 'Upload candidate resumes or publish this job to receive applications.'
              }
            />
          ) : (
            <div className="space-y-3">
              {filteredApps.map((app) => {
                const candidate = candidatesMap[app.candidate_id];
                const nextOptions = APPLICATION_STATUS_TRANSITIONS[app.status] || [];
                return (
                  <div
                    key={app.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2.5">
                        <Link
                          to={`/recruiter/candidates/${app.candidate_id}`}
                          className="text-base font-bold text-slate-900 hover:text-indigo-600"
                        >
                          {candidate?.full_name ||
                            candidate?.email ||
                            `Candidate ${app.candidate_id.slice(0, 8)}`}
                        </Link>
                        <StatusBadge status={app.status} />
                      </div>
                      <div className="mt-1 text-xs text-slate-500">
                        {candidate?.email || 'No email'} • Source:{' '}
                        {humanizeLabel(app.source_type)} • Applied{' '}
                        {formatDate(app.applied_at)}
                      </div>
                    </div>

                    {nextOptions.length > 0 && (
                      <div className="flex flex-wrap items-center gap-2">
                        {nextOptions.includes('SHORTLISTED') && (
                          <button
                            onClick={() => handleStatusChange(app.id, 'SHORTLISTED')}
                            className="rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                          >
                            Shortlist
                          </button>
                        )}
                        {nextOptions.includes('REJECTED') && (
                          <button
                            onClick={() => handleStatusChange(app.id, 'REJECTED')}
                            className="rounded-lg bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            Reject
                          </button>
                        )}
                        <select
                          defaultValue=""
                          onChange={(e) => {
                            if (e.target.value) {
                              handleStatusChange(app.id, e.target.value);
                              e.target.value = '';
                            }
                          }}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
                        >
                          <option value="">Move to...</option>
                          {nextOptions.map((opt) => (
                            <option key={opt} value={opt}>
                              {humanizeLabel(opt)}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab: AI Matching */}
      {activeTab === 'matching' && (
        <div className="space-y-5">
          <Alert type="info">
            <span className="font-semibold">Decision-Support Only:</span> Matching
            scores highlight evidence and missing requirements to help recruiters
            prioritize review. Human recruiters always retain final hiring authority.
          </Alert>

          {latestAssessmentsByCandidate.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No assessments yet"
              description="Click 'Evaluate All' to score every applicant's resume against this job's requirements with quoted evidence."
              action={
                canWrite &&
                applications.length > 0 && (
                  <button
                    onClick={handleEvaluateAll}
                    disabled={evaluating}
                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    <Sparkles className="h-4 w-4" />
                    {evaluating ? 'Evaluating...' : 'Evaluate All Applicants'}
                  </button>
                )
              }
            />
          ) : (
            <div className="space-y-4">
              {latestAssessmentsByCandidate.map((a) => {
                const candidate = candidatesMap[a.candidate_id];
                const score = Number(a.overall_score);
                const scoreColor =
                  score >= 75
                    ? 'bg-emerald-500'
                    : score >= 50
                      ? 'bg-indigo-500'
                      : 'bg-amber-500';
                return (
                  <div
                    key={a.id}
                    className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
                  >
                    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                      <div>
                        <Link
                          to={`/recruiter/candidates/${a.candidate_id}`}
                          className="text-lg font-bold text-slate-900 hover:text-indigo-600"
                        >
                          {candidate?.full_name ||
                            candidate?.email ||
                            `Candidate ${a.candidate_id.slice(0, 8)}`}
                        </Link>
                        <div className="mt-0.5 text-xs text-slate-500">
                          {a.engine_name} v{a.engine_version} • Evaluated{' '}
                          {formatDate(a.created_at)}
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        <div className="w-32">
                          <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={`h-full rounded-full ${scoreColor}`}
                              style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                            />
                          </div>
                        </div>
                        <span className="tabular-nums text-2xl font-extrabold text-slate-900">
                          {score.toFixed(0)}
                          <span className="text-sm font-medium text-slate-400">
                            /100
                          </span>
                        </span>
                      </div>
                    </div>

                    <p className="mt-3 text-sm text-slate-700">{a.summary}</p>

                    <div className="mt-4 grid gap-3 sm:grid-cols-4">
                      {[
                        ['Mandatory', a.mandatory_score],
                        ['Optional', a.optional_score],
                        ['Experience', a.experience_score],
                        ['Education', a.education_score],
                      ].map(([label, val]) => (
                        <div
                          key={label}
                          className="rounded-xl bg-slate-50 px-3 py-2 text-xs"
                        >
                          <div className="text-slate-500">{label}</div>
                          <div className="tabular-nums mt-0.5 text-sm font-bold text-slate-900">
                            {val != null ? `${Number(val).toFixed(0)}%` : 'N/A'}
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2">
                      {a.matched_requirements.map((r, i) => (
                        <span
                          key={`m-${i}`}
                          className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700"
                        >
                          <CheckCircle2 className="h-3 w-3" /> {r.name}
                        </span>
                      ))}
                      {a.missing_mandatory_requirements.map((r, i) => (
                        <span
                          key={`mm-${i}`}
                          className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700"
                        >
                          <XCircle className="h-3 w-3" /> Missing: {r.name}
                        </span>
                      ))}
                      {a.missing_optional_requirements.map((r, i) => (
                        <span
                          key={`mo-${i}`}
                          className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600"
                        >
                          Optional gap: {r.name}
                        </span>
                      ))}
                    </div>

                    {a.evidence_snippets?.length > 0 && (
                      <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
                        <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Evidence from Resume
                        </div>
                        {a.evidence_snippets.map((ev, i) => (
                          <div
                            key={i}
                            className="rounded-xl bg-slate-50 px-3.5 py-2 text-xs text-slate-700"
                          >
                            <span className="font-semibold text-indigo-700">
                              {ev.requirement_name}:
                            </span>{' '}
                            "{ev.snippet}"
                          </div>
                        ))}
                      </div>
                    )}

                    {a.uncertainty_notes && (
                      <div className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800">
                        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                        <span>{a.uncertainty_notes}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
      {/* Tab: AI Interviews */}
      {activeTab === 'interviews' && (
        <div className="space-y-6">
          {canWrite && (
            <form
              onSubmit={handleCreateInterview}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
            >
              <h2 className="text-base font-bold text-slate-900">
                Generate Role-Specific AI Interview
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Creates tailored interview questions from this job&apos;s requirements
                and the candidate&apos;s resume/skill gaps (powered by Gemini/OpenAI with
                safe fallback).
              </p>

              <div className="mt-4 grid gap-3 sm:grid-cols-12">
                <div className="sm:col-span-4">
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Candidate
                  </label>
                  <select
                    required
                    value={interviewCandidateId}
                    onChange={(e) => setInterviewCandidateId(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select applicant...</option>
                    {applications.map((app) => {
                      const c = candidatesMap[app.candidate_id];
                      return (
                        <option key={app.candidate_id} value={app.candidate_id}>
                          {c?.full_name || c?.email || app.candidate_id.slice(0, 8)}
                        </option>
                      );
                    })}
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Format
                  </label>
                  <select
                    value={interviewMode}
                    onChange={(e) => setInterviewMode(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
                  >
                    <option value="VIDEO_CALL">Video Call</option>
                    <option value="TEXT">Written Q&amp;A</option>
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Max Turns
                  </label>
                  <input
                    type="number"
                    min="3"
                    max="10"
                    value={interviewQuestionCount}
                    onChange={(e) => setInterviewQuestionCount(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="sm:col-span-4">
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Focus Notes (optional)
                  </label>
                  <input
                    value={interviewFocusNotes}
                    onChange={(e) => setInterviewFocusNotes(e.target.value)}
                    placeholder="e.g. Probe PostgreSQL indexing"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="mt-4 flex justify-end">
                <button
                  type="submit"
                  disabled={!interviewCandidateId || creatingInterview}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <MessageSquareText className="h-4 w-4" />
                  {creatingInterview ? 'Generating...' : 'Generate AI Interview'}
                </button>
              </div>
            </form>
          )}

          {interviews.length === 0 ? (
            <EmptyState
              icon={MessageSquareText}
              title="No AI interviews yet"
              description="Generate a structured interview for any applicant above."
            />
          ) : (
            <div className="space-y-4">
              {interviews.map((iv) => {
                const candidate = candidatesMap[iv.candidate_id];
                const report = iv.assessment_report || {};
                return (
                  <div
                    key={iv.id}
                    className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Link
                            to={`/recruiter/candidates/${iv.candidate_id}`}
                            className="text-base font-bold text-slate-900 hover:text-indigo-600"
                          >
                            {candidate?.full_name ||
                              candidate?.email ||
                              iv.candidate_id.slice(0, 8)}
                          </Link>
                          <StatusBadge status={iv.status} />
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                            {iv.mode === 'VIDEO_CALL' ? 'Video Call' : 'Written Q&A'}
                          </span>
                          {iv.recommendation && (
                            <StatusBadge status={iv.recommendation} />
                          )}
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                          {iv.engine_name} · {iv.engine_version} ·{' '}
                          {iv.questions.length}/{iv.max_questions} question(s)
                          {iv.has_recording && (
                            <span>
                              {' '}
                              · Recording: {formatFileSize(iv.recording_size_bytes)}
                              {iv.recording_duration_seconds != null
                                ? ` (${iv.recording_duration_seconds}s)`
                                : ''}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        {iv.has_recording && !recordingUrls[iv.id] && (
                          <button
                            onClick={() => handleLoadRecording(iv.id)}
                            disabled={loadingRecordingId === iv.id}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                          >
                            <Video className="h-3.5 w-3.5" />
                            {loadingRecordingId === iv.id
                              ? 'Loading video...'
                              : 'Play Recording'}
                          </button>
                        )}
                        {iv.overall_score != null && (
                          <div className="tabular-nums text-2xl font-extrabold text-slate-900">
                            {Number(iv.overall_score).toFixed(0)}
                            <span className="text-sm font-medium text-slate-400">
                              /100
                            </span>
                          </div>
                        )}
                      </div>
                    </div>

                    {recordingUrls[iv.id] && (
                      <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200 bg-slate-950">
                        <video
                          src={recordingUrls[iv.id]}
                          controls
                          className="max-h-96 w-full"
                        />
                      </div>
                    )}

                    {report.summary && (
                      <Alert type="info" className="mt-4">
                        {report.summary}
                      </Alert>
                    )}

                    {(report.strengths?.length > 0 || report.gaps?.length > 0) && (
                      <div className="mt-4 grid gap-3 sm:grid-cols-2">
                        {report.strengths?.length > 0 && (
                          <div className="rounded-xl bg-emerald-50 p-3.5 text-xs text-emerald-900">
                            <div className="mb-1 font-semibold">Strengths</div>
                            <ul className="list-inside list-disc space-y-1">
                              {report.strengths.map((s, i) => (
                                <li key={i}>{s}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {report.gaps?.length > 0 && (
                          <div className="rounded-xl bg-amber-50 p-3.5 text-xs text-amber-900">
                            <div className="mb-1 font-semibold">Gaps / Follow-ups</div>
                            <ul className="list-inside list-disc space-y-1">
                              {report.gaps.map((g, i) => (
                                <li key={i}>{g}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    )}

                    <div className="mt-4 space-y-2.5 border-t border-slate-100 pt-4">
                      {iv.questions.map((q) => (
                        <div
                          key={q.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 text-xs"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <span className="font-semibold text-indigo-700">
                                Q{q.order_index} · {humanizeLabel(q.category)}
                              </span>
                              <p className="mt-1 text-sm font-medium text-slate-900">
                                {q.question_text}
                              </p>
                            </div>
                            {q.score != null && (
                              <span className="tabular-nums shrink-0 rounded-full bg-white px-2 py-0.5 font-bold text-slate-900 ring-1 ring-slate-200">
                                {Number(q.score).toFixed(0)}/100
                              </span>
                            )}
                          </div>
                          {q.rationale && (
                            <p className="mt-1.5 text-slate-500">
                              Why asked: {q.rationale}
                            </p>
                          )}
                          {q.candidate_answer && (
                            <div className="mt-2 rounded-lg bg-white p-2.5 text-slate-700 ring-1 ring-slate-200">
                              <span className="font-semibold text-slate-900">
                                Answer:
                              </span>{' '}
                              {q.candidate_answer}
                            </div>
                          )}
                          {q.ai_feedback && (
                            <p className="mt-2 text-slate-700">
                              <span className="font-semibold text-indigo-700">
                                AI Feedback:
                              </span>{' '}
                              {q.ai_feedback}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
