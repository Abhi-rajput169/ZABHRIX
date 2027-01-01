import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import PublicLayout from './components/PublicLayout';
import RecruiterLayout from './components/RecruiterLayout';
import {
  ProtectedCandidateRoute,
  ProtectedRecruiterRoute,
} from './components/ProtectedRoute';

import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import JobBoardPage from './pages/JobBoardPage';
import JobDetailPage from './pages/JobDetailPage';
import CandidatePortalPage from './pages/CandidatePortalPage';
import VideoInterviewRoomPage from './pages/VideoInterviewRoomPage';

import RecruiterDashboard from './pages/recruiter/RecruiterDashboard';
import RecruiterJobsPage from './pages/recruiter/RecruiterJobsPage';
import CreateJobPage from './pages/recruiter/CreateJobPage';
import JobWorkspacePage from './pages/recruiter/JobWorkspacePage';
import CandidatesListPage from './pages/recruiter/CandidatesListPage';
import CandidateDetailPage from './pages/recruiter/CandidateDetailPage';
import TeamPage from './pages/recruiter/TeamPage';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public & Candidate Portal */}
          <Route element={<PublicLayout />}>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/jobs" element={<JobBoardPage />} />
            <Route path="/jobs/:jobId" element={<JobDetailPage />} />
            <Route
              path="/portal"
              element={
                <ProtectedCandidateRoute>
                  <CandidatePortalPage />
                </ProtectedCandidateRoute>
              }
            />
          </Route>

          {/* Fullscreen Live AI Video Interview Room */}
          <Route
            path="/portal/interviews/:interviewId"
            element={
              <ProtectedCandidateRoute>
                <VideoInterviewRoomPage />
              </ProtectedCandidateRoute>
            }
          />

          {/* Recruiter Portal */}
          <Route
            path="/recruiter"
            element={
              <ProtectedRecruiterRoute>
                <RecruiterLayout />
              </ProtectedRecruiterRoute>
            }
          >
            <Route index element={<RecruiterDashboard />} />
            <Route path="jobs" element={<RecruiterJobsPage />} />
            <Route path="jobs/new" element={<CreateJobPage />} />
            <Route path="jobs/:jobId" element={<JobWorkspacePage />} />
            <Route path="candidates" element={<CandidatesListPage />} />
            <Route path="candidates/:candidateId" element={<CandidateDetailPage />} />
            <Route path="team" element={<TeamPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
