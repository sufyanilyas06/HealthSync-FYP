import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import DoctorDashboard from './pages/DoctorDashboard';
import ClinicalSummary from './pages/ClinicalSummary';
import AddRecommendation from './pages/AddRecommendation';
import DoctorLogin from './pages/DoctorLogin';

function AppLayout() {
  const location = useLocation();
  const isAuthPage = location.pathname === '/login';

  if (isAuthPage) {
    return <DoctorLogin />;
  }

  return (
    <div className="shell">
      <Sidebar />
      <main className="main">
        <Routes>
          <Route path="/" element={<DoctorDashboard />} />
          <Route path="/dashboard" element={<DoctorDashboard />} />
          <Route path="/summary" element={<ClinicalSummary />} />
          <Route path="/summary/:id" element={<ClinicalSummary />} />
          <Route path="/recommendations" element={<AddRecommendation />} />
          <Route path="/recommendations/:id" element={<AddRecommendation />} />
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
