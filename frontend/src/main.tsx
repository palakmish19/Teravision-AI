import { createRoot } from 'react-dom/client';
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom';
import MapPage from './pages/MapPage';
import Dashboard from './pages/Dashboard';
import Login from './pages/Login';
import ReportRoad from './pages/ReportRoad';
import Shelters from './pages/Shelters';
import Satellite from './pages/Satellite';
import 'leaflet/dist/leaflet.css';
import './index.css';

const link = ({ isActive }: { isActive: boolean }) => (isActive ? 'underline underline-offset-8' : 'opacity-80');

createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <div className="flex h-dvh flex-col">
      <header className="flex flex-wrap gap-6 bg-ink px-4 py-3 text-white">
        <strong>TerraVision AI</strong>
        <NavLink to="/" className={link}>Map</NavLink>
        <NavLink to="/dashboard" className={link}>Dashboard</NavLink>
        <NavLink to="/satellite" className={link}>Satellite</NavLink>
        <NavLink to="/shelters" className={link}>Shelters</NavLink>
        <NavLink to="/report" className={link}>Report road</NavLink>
        <NavLink to="/login" className={link}>Log in</NavLink>
      </header>
      <div className="min-h-0 flex-1 overflow-auto">
        <Routes>
          <Route path="/" element={<MapPage />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/satellite" element={<Satellite />} />
          <Route path="/shelters" element={<Shelters />} />
          <Route path="/report" element={<ReportRoad />} />
          <Route path="/login" element={<Login />} />
        </Routes>
      </div>
    </div>
  </BrowserRouter>,
);
