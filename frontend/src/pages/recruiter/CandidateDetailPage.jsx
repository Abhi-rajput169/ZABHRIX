import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Award,
  Briefcase,
  CheckCircle2,
  Download,
  FileText,
  GraduationCap,
  Mail,
  MapPin,
  Phone,
  RefreshCw,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiRequest, downloadAuthenticatedFile } from '../../lib/api';
import { canWriteOrgData, formatDate, formatFileSize } from '../../lib/format';
import { Alert, LoadingState, StatusBadge } from '../../components/ui';

export default function CandidateDetailPage() {
  const { candidateId } = useParams();
  const { activeRole } = useAuth();
  const canWrite = canWriteOrgData(activeRole);

  const [candidate, setCandidate] = useState(null);
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState(null);
  const [resumeDetail, setResumeDetail] = useState(null);
  const [parsedData, setParsedData] = useState(null);

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    location: '',
    linkedin_url: '',
    summary: '',
    skills_text: '',
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const syncForm = (data) => {
    setForm({
      full_name: data?.full_name || '',
      email: data?.email || '',
      phone: data?.phone || '',
      location: data?.location || '',
      linkedin_url: data?.linkedin_url || '',
      summary: data?.summary || '',
      skills_text: (data?.skills || []).join(', '),
    });
  };

  const loadCandidate = useCallback(async () => {
    setError('');
    try {
      const [candData, resumeList] = await Promise.all([
        apiRequest(`/api/v1/candidates/${candidateId}`),
        apiRequest(`/api/v1/candidates/${candidateId}/resumes`),
      ]);
      setCandidate(candData);
      setResumes(resumeList || []);
      if (resumeList?.length && !selectedResumeId) {
        setSelectedResumeId(resumeList[0].id);
      }
    } catch (err) {
      setError(err.message || 'Failed to load candidate');
    } finally {
      setLoading(false);
    }
  }, [candidateId, selectedResumeId]);

  useEffect(() => {
    loadCandidate();
  }, [loadCandidate]);

  const loadResumeInsights = useCallback(async (resumeId) => {
    if (!resumeId) return;
    try {
      const detail = await apiRequest(`/api/v1/candidates/resumes/${resumeId}`);
      setResumeDetail(detail);
    } catch {
      setResumeDetail(null);
    }

    try {
      const parsed = await apiRequest(
        `/api/v1/candidates/resumes/${resumeId}/parsed-data`,
      );
      setParsedData(parsed);
      syncForm(parsed);
    } catch {
      setParsedData(null);
      syncForm(null);
    }
  }, []);

  useEffect(() => {
    if (selectedResumeId) {
      loadResumeInsights(selectedResumeId);
    }
  }, [selectedResumeId, loadResumeInsights]);

  const handleDownload = async (resume) => {
    setError('');
    try {
      await downloadAuthenticatedFile(
        `/api/v1/candidates/resumes/${resume.id}/download`,
        resume.original_filename,
      );
    } catch (err) {
      setError(err.message || 'Download failed');
    }
  };

  const handleParse = async (force = false) => {
    if (!selectedResumeId) return;
    setParsing(true);
    setError('');
    setNotice('');
    try {
      const updated = await apiRequest(
        `/api/v1/candidates/resumes/${selectedResumeId}/parse?force=${force}`,
        { method: 'POST' },
      );
      setParsedData(updated);
      syncForm(updated);
      setNotice(
        updated.is_human_verified && !force
          ? 'Human-verified fields were preserved. Use force re-parse only if you want to overwrite them.'
          : 'Structured resume data refreshed.',
      );
    } catch (err) {
      setError(err.message || 'Parsing failed');
    } finally {
      setParsing(false);
    }
  };

  const handleSaveVerification = async (e) => {
    e.preventDefault();
    if (!selectedResumeId) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const skills = form.skills_text
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);

      const updated = await apiRequest(
        `/api/v1/candidates/resumes/${selectedResumeId}/parsed-data`,
        {
          method: 'PATCH',
          body: {
            full_name: form.full_name.trim() || null,
            email: form.email.trim() || null,
            phone: form.phone.trim() || null,
            location: form.location.trim() || null,
            linkedin_url: form.linkedin_url.trim() || null,
            summary: form.summary.trim() || null,
            skills,
          },
        },
      );
      setParsedData(updated);
      syncForm(updated);
      await loadCandidate();
      setNotice('Verified details saved and synced to candidate profile.');
    } catch (err) {
      setError(err.message || 'Could not save verification');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading candidate profile..." />;
  if (!candidate) return <Alert type="error">{error || 'Candidate not found'}</Alert>;

  return (
    <div className="space-y-6">
      <Link
        to="/recruiter/candidates"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Candidates
      </Link>

      {/* Header card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <h1 className="text-2xl font-bold text-slate-900">
          {candidate.full_name || candidate.email || 'Unnamed candidate'}
        </h1>
        <div className="mt-2 flex flex-wrap gap-4 text-sm text-slate-600">
          {candidate.email && (
            <span className="inline-flex items-center gap-1.5">
              <Mail className="h-4 w-4 text-slate-400" />
              {candidate.email}
            </span>
          )}
          {candidate.phone && (
            <span className="inline-flex items-center gap-1.5">
              <Phone className="h-4 w-4 text-slate-400" />
              {candidate.phone}
            </span>
          )}
          {candidate.location && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-4 w-4 text-slate-400" />
              {candidate.location}
            </span>
          )}
          {candidate.linkedin_url && (
            <a
              href={candidate.linkedin_url}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-indigo-600 hover:underline"
            >
              LinkedIn Profile
            </a>
          )}
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {notice && <Alert type="success">{notice}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Resumes list */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="mb-3 text-base font-bold text-slate-900">
            Resumes ({resumes.length})
          </h2>
          {resumes.length === 0 ? (
            <p className="text-sm text-slate-500">No resumes uploaded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {resumes.map((r) => (
                <div
                  key={r.id}
                  onClick={() => setSelectedResumeId(r.id)}
                  className={`cursor-pointer rounded-xl border p-3.5 transition ${
                    selectedResumeId === r.id
                      ? 'border-indigo-500 bg-indigo-50/50'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <FileText className="h-4 w-4 shrink-0 text-indigo-600" />
                      <span className="truncate text-sm font-semibold text-slate-900">
                        {r.original_filename}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDownload(r);
                      }}
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-indigo-600"
                      title="Download original file"
                    >
                      <Download className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                    <span>
                      {r.file_type} • {formatFileSize(r.file_size_bytes)}
                    </span>
                    <StatusBadge status={r.parsing_status} />
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">
                    Uploaded {formatDate(r.uploaded_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Parsed Data & Human Verification */}
        <div className="space-y-6 lg:col-span-2">
          {selectedResumeId && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    Structured Resume Intelligence
                  </h2>
                  {parsedData && (
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      <span>
                        {parsedData.parser_name} v{parsedData.parser_version}
                      </span>
                      <span>•</span>
                      <span className="tabular-nums">
                        Confidence:{' '}
                        {parsedData.confidence_score != null
                          ? `${Math.round(Number(parsedData.confidence_score) * 100)}%`
                          : 'N/A'}
                      </span>
                      {parsedData.is_human_verified && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                          <CheckCircle2 className="h-3 w-3" /> Human Verified
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {canWrite && (
                  <button
                    onClick={() => handleParse(false)}
                    disabled={parsing}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${parsing ? 'animate-spin' : ''}`} />
                    {parsedData ? 'Re-parse' : 'Parse Resume'}
                  </button>
                )}
              </div>

              {parsedData?.extraction_notes && (
                <Alert type="info" className="mb-4">
                  {parsedData.extraction_notes}
                </Alert>
              )}

              {!parsedData ? (
                <p className="text-sm text-slate-500">
                  No structured extraction available yet. Click &ldquo;Parse Resume&rdquo; above.
                </p>
              ) : (
                <form onSubmit={handleSaveVerification} className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Full Name
                      </label>
                      <input
                        disabled={!canWrite}
                        value={form.full_name}
                        onChange={(e) =>
                          setForm({ ...form, full_name: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Email
                      </label>
                      <input
                        type="email"
                        disabled={!canWrite}
                        value={form.email}
                        onChange={(e) =>
                          setForm({ ...form, email: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Phone
                      </label>
                      <input
                        disabled={!canWrite}
                        value={form.phone}
                        onChange={(e) =>
                          setForm({ ...form, phone: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Location
                      </label>
                      <input
                        disabled={!canWrite}
                        value={form.location}
                        onChange={(e) =>
                          setForm({ ...form, location: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      LinkedIn URL
                    </label>
                    <input
                      disabled={!canWrite}
                      value={form.linkedin_url}
                      onChange={(e) =>
                        setForm({ ...form, linkedin_url: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Skills (comma-separated)
                    </label>
                    <input
                      disabled={!canWrite}
                      value={form.skills_text}
                      onChange={(e) =>
                        setForm({ ...form, skills_text: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Summary
                    </label>
                    <textarea
                      rows={3}
                      disabled={!canWrite}
                      value={form.summary}
                      onChange={(e) =>
                        setForm({ ...form, summary: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                    />
                  </div>

                  {canWrite && (
                    <div className="flex justify-end">
                      <button
                        type="submit"
                        disabled={saving}
                        className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                      >
                        {saving ? 'Saving...' : 'Save & Mark Human Verified'}
                      </button>
                    </div>
                  )}
                </form>
              )}
            </div>
          )}

          {resumeDetail?.extracted_text && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="mb-3 text-base font-bold text-slate-900">
                Raw Extracted Text
              </h2>
              <pre className="max-h-80 overflow-auto whitespace-pre-wrap rounded-xl bg-slate-50 p-4 font-sans text-xs leading-relaxed text-slate-700">
                {resumeDetail.extracted_text}
              </pre>
            </div>
          )}

          {parsedData && (
            <div className="grid gap-4 sm:grid-cols-1">
              {/* Experience */}
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                <div className="mb-3 flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-indigo-600" />
                  <h2 className="text-base font-bold text-slate-900">
                    Experience ({parsedData.experience?.length || 0})
                  </h2>
                </div>
                {parsedData.experience?.length ? (
                  <div className="space-y-3">
                    {parsedData.experience.map((item, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 text-sm"
                      >
                        {(item.title || item.company || item.duration) && (
                          <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">
                              {[item.title, item.company].filter(Boolean).join(' · ')}
                            </span>
                            {item.duration && (
                              <span className="text-xs font-medium text-slate-500">
                                {item.duration}
                              </span>
                            )}
                          </div>
                        )}
                        {item.description && (
                          <p className="text-xs leading-relaxed text-slate-700">
                            {item.description}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    No experience entries extracted yet. Try Re-parse with Gemini AI.
                  </p>
                )}
              </div>

              {/* Education & Certifications */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                  <div className="mb-3 flex items-center gap-2">
                    <GraduationCap className="h-4 w-4 text-indigo-600" />
                    <h2 className="text-base font-bold text-slate-900">
                      Education ({parsedData.education?.length || 0})
                    </h2>
                  </div>
                  {parsedData.education?.length ? (
                    <div className="space-y-2.5">
                      {parsedData.education.map((item, idx) => (
                        <div
                          key={idx}
                          className="rounded-xl bg-slate-50 p-3 text-xs text-slate-700"
                        >
                          <div className="font-semibold text-slate-900">
                            {item.degree || item.details || 'Education entry'}
                          </div>
                          {item.institution && (
                            <div className="mt-0.5 text-slate-600">{item.institution}</div>
                          )}
                          {item.year && (
                            <div className="mt-0.5 font-medium text-slate-500">
                              {item.year}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-slate-500">None extracted.</p>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                  <div className="mb-3 flex items-center gap-2">
                    <Award className="h-4 w-4 text-indigo-600" />
                    <h2 className="text-base font-bold text-slate-900">
                      Certifications ({parsedData.certifications?.length || 0})
                    </h2>
                  </div>
                  {parsedData.certifications?.length ? (
                    <div className="space-y-2.5">
                      {parsedData.certifications.map((item, idx) => (
                        <div
                          key={idx}
                          className="rounded-xl bg-slate-50 p-3 text-xs text-slate-700"
                        >
                          <div className="font-semibold text-slate-900">
                            {item.name || 'Certification'}
                          </div>
                          {(item.issuer || item.year) && (
                            <div className="mt-0.5 text-slate-500">
                              {[item.issuer, item.year].filter(Boolean).join(' · ')}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-slate-500">None extracted.</p>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
