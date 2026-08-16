import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';

// Layouts
import MainLayout from './layouts/MainLayout';

// Pages
import Login from './pages/Login';
import Register from './pages/Register';
import CustomerDashboard from './pages/CustomerDashboard';
import ManagerDashboard from './pages/ManagerDashboard';
import ClaimSubmission from './pages/ClaimSubmission';
import ClaimDetails from './pages/ClaimDetails';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        
        <Route path="/" element={<MainLayout />}>
          <Route index element={<Navigate to="/login" replace />} />
          <Route path="customer/dashboard" element={<CustomerDashboard />} />
          <Route path="customer/submit-claim" element={<ClaimSubmission />} />
          <Route path="manager/dashboard" element={<ManagerDashboard />} />
          <Route path="claims/:id" element={<ClaimDetails />} />
        </Route>
      </Routes>
    </Router>
  );
}

export default App;
