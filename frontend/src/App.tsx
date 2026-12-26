import { publicAccess } from './access';
import Privacy from './pages/Privacy';
import EmailAction from './pages/EmailAction';
import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { AuthProvider, AuthContext } from './context/AuthContext';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Exercises from './pages/Exercises';
import Workouts from './pages/Workouts';
import WorkoutDetail from './pages/WorkoutDetail';

// Protected Route Component
const ProtectedRoute = ({ children }: { children: React.ReactElement }) => {
  const { isAuthenticated } = React.useContext(AuthContext);
  return isAuthenticated ? children : <Navigate to="/login" />;
};

import LandingPage from './pages/LandingPage';
// ... other imports

// ... ProtectedRoute

const App: React.FC = () => {
  return (
    <AuthProvider>
      <Router>
        <Routes>
          <Route path="/privacidad" element={<Privacy />} />
          <Route path="/" element={<LandingPage />} />
          <Route element={<div className="app-theme"><Outlet /></div>}>
            <Route path="/verify" element={<EmailAction key="verify" verify />} />
            <Route path="/reset" element={<EmailAction key="reset" />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={publicAccess ? <Register /> : <Navigate to="/login" replace />} />
            <Route path="/dashboard" element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            } />
            <Route path="/ejercicios" element={
              <ProtectedRoute>
                <Exercises />
              </ProtectedRoute>
            } />
            <Route path="/entrenamientos" element={
              <ProtectedRoute>
                <Workouts />
              </ProtectedRoute>
            } />
            <Route path="/entrenamientos/:id" element={
              <ProtectedRoute>
                <WorkoutDetail />
              </ProtectedRoute>
            } />
          </Route>
        </Routes>
      </Router>
    </AuthProvider>
  );
};

export default App;
