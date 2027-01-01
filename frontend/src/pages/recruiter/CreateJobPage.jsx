import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { Alert } from '../../components/ui';

export default function CreateJobPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [description, setDescription] = useState('');
  const [location, setLocation] = useState('');
  const [employmentType, setEmploymentType] = useState('FULL_TIME');
  const [workplaceType, setWorkplaceType] = useState('HYBRID');
  const [salaryMin, setSalaryMin] = useState('');
  const [salaryMax, setSalaryMax] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [closingAt, setClosingAt] = useState('');
  const [requirements, setRequirements] = useState([
    { requirement_type: 'SKILL', name: '', is_mandatory: true, min_years: '' },
  ]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const addRequirement = () => {
    setRequirements((prev) => [
      ...prev,
      { requirement_type: 'SKILL', name: '', is_mandatory: true, min_years: '' },
    ]);
  };

  const updateRequirement = (index, field, value) => {
    setRequirements((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, [field]: value } : item)),
    );
  };

  const removeRequirement = (index) => {
    setRequirements((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const cleanedReqs = requirements
        .filter((r) => r.name.trim())
        .map((r) => ({
          requirement_type: r.requirement_type,
          name: r.name.trim(),
          is_mandatory: r.is_mandatory,
          min_years: r.min_years === '' ? null : Number(r.min_years),
        }));

      const payload = {
        title: title.trim(),
        department: department.trim() || null,
        description: description.trim(),
        location: location.trim() || null,
        employment_type: employmentType,
        workplace_type: workplaceType,
        salary_min: salaryMin === '' ? null : Number(salaryMin),
        salary_max: salaryMax === '' ? null : Number(salaryMax),
        currency: currency.trim().toUpperCase(),
        closing_at: closingAt ? new Date(closingAt).toISOString() : null,
        requirements: cleanedReqs,
      };

      const created = await apiRequest('/api/v1/jobs/', {
        method: 'POST',
        body: payload,
      });
      navigate(`/recruiter/jobs/${created.id}`);
    } catch (err) {
      setError(err.message || 'Could not create job');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to="/recruiter/jobs"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Jobs
      </Link>

      <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-xs">
        <h1 className="text-2xl font-bold text-slate-900">Create Job Opening</h1>
        <p className="mt-1 text-sm text-slate-500">
          New jobs start as Draft. Add structured requirements for accurate AI matching.
        </p>

        {error && <Alert type="error" className="mt-5">{error}</Alert>}

        <form onSubmit={handleSubmit} className="mt-6 space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Job Title *
              </label>
              <input
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Senior Python Backend Engineer"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Department
              </label>
              <input
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="Engineering"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">
              Description *
            </label>
            <textarea
              required
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Outline responsibilities, tech stack, and impact..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Location
              </label>
              <input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Bengaluru, India"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Employment Type
              </label>
              <select
                value={employmentType}
                onChange={(e) => setEmploymentType(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="FULL_TIME">Full Time</option>
                <option value="PART_TIME">Part Time</option>
                <option value="CONTRACT">Contract</option>
                <option value="INTERNSHIP">Internship</option>
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Workplace Type
              </label>
              <select
                value={workplaceType}
                onChange={(e) => setWorkplaceType(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="ONSITE">Onsite</option>
                <option value="HYBRID">Hybrid</option>
                <option value="REMOTE">Remote</option>
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Salary Min
              </label>
              <input
                type="number"
                min="0"
                value={salaryMin}
                onChange={(e) => setSalaryMin(e.target.value)}
                placeholder="800000"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Salary Max
              </label>
              <input
                type="number"
                min="0"
                value={salaryMax}
                onChange={(e) => setSalaryMax(e.target.value)}
                placeholder="1500000"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Currency
              </label>
              <input
                maxLength={3}
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm uppercase focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Closing Date
              </label>
              <input
                type="date"
                value={closingAt}
                onChange={(e) => setClosingAt(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Structured Requirements */}
          <div className="border-t border-slate-100 pt-6">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Job Requirements
                </h2>
                <p className="text-xs text-slate-500">
                  Used directly by the explainable candidate matching engine.
                </p>
              </div>
              <button
                type="button"
                onClick={addRequirement}
                className="inline-flex items-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <Plus className="h-3.5 w-3.5" /> Add Requirement
              </button>
            </div>

            <div className="space-y-3">
              {requirements.map((req, idx) => (
                <div
                  key={idx}
                  className="grid items-center gap-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 sm:grid-cols-12"
                >
                  <select
                    value={req.requirement_type}
                    onChange={(e) =>
                      updateRequirement(idx, 'requirement_type', e.target.value)
                    }
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs sm:col-span-3"
                  >
                    <option value="SKILL">Skill</option>
                    <option value="EXPERIENCE">Experience</option>
                    <option value="EDUCATION">Education</option>
                    <option value="CERTIFICATION">Certification</option>
                    <option value="OTHER">Other</option>
                  </select>
                  <input
                    value={req.name}
                    onChange={(e) => updateRequirement(idx, 'name', e.target.value)}
                    placeholder="e.g. Python, FastAPI, B.Tech"
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs sm:col-span-4"
                  />
                  <input
                    type="number"
                    min="0"
                    value={req.min_years}
                    onChange={(e) =>
                      updateRequirement(idx, 'min_years', e.target.value)
                    }
                    placeholder="Min yrs"
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs sm:col-span-2"
                  />
                  <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700 sm:col-span-2">
                    <input
                      type="checkbox"
                      checked={req.is_mandatory}
                      onChange={(e) =>
                        updateRequirement(idx, 'is_mandatory', e.target.checked)
                      }
                      className="rounded border-slate-300 text-indigo-600"
                    />
                    Required
                  </label>
                  <button
                    type="button"
                    onClick={() => removeRequirement(idx)}
                    className="flex justify-end text-slate-400 hover:text-rose-600 sm:col-span-1"
                    aria-label="Remove requirement"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-3 border-t border-slate-100 pt-5">
            <Link
              to="/recruiter/jobs"
              className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? 'Creating...' : 'Create Draft Job'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
