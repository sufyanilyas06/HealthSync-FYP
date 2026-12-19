import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import DoctorDashboard from './pages/DoctorDashboard';
import ClinicalSummary from './pages/ClinicalSummary';
import AddRecommendation from './pages/AddRecommendation';
import DoctorLogin from './pages/DoctorLogin';
import { isDoctorAuthenticated } from './api/client';

function ProtectedRoute({ children }) {
  if (!isDoctorAuthenticated()) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function AppLayout() {
  const location = useLocation();
  const isAuthPage = location.pathname === '/login';

  if (isAuthPage) {
    if (isDoctorAuthenticated()) {
      return <Navigate to="/dashboard" replace />;
    }
    return <DoctorLogin />;
  }

  if (!isDoctorAuthenticated()) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="shell">
      <Sidebar />
      <main className="main">
        <Routes>
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <DoctorDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DoctorDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/summary/:id"
            element={
              <ProtectedRoute>
                <ClinicalSummary />
              </ProtectedRoute>
            }
          />
          <Route
            path="/recommendations/:id"
            element={
              <ProtectedRoute>
                <AddRecommendation />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  );
}
