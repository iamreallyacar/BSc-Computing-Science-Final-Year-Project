import React from 'react';
import { BrowserRouter as Router, Routes, Route, NavLink } from 'react-router-dom';
import DatasetExplorer from './pages/DatasetExplorer';
import Sandbox from './pages/Sandbox';
import Summary from './pages/Summary';

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gray-50 text-gray-900">
        <nav className="sticky top-0 z-50 flex items-center justify-between px-8 py-4 bg-white border-b border-gray-200 shadow-sm">
          <div className="text-xl font-bold tracking-tight text-primary">LLM-Judge Framework</div>
          <div className="flex space-x-8">
            <NavLink 
              to="/" 
              end 
              className={({ isActive }) => 
                `font-semibold transition-colors hover:text-primary ${isActive ? 'text-primary' : 'text-gray-500'}`
              }
            >
              Summary
            </NavLink>
            <NavLink 
              to="/explorer" 
              className={({ isActive }) => 
                `font-semibold transition-colors hover:text-primary ${isActive ? 'text-primary' : 'text-gray-500'}`
              }
            >
              Explorer
            </NavLink>
            <NavLink 
              to="/sandbox" 
              className={({ isActive }) => 
                `font-semibold transition-colors hover:text-primary ${isActive ? 'text-primary' : 'text-gray-500'}`
              }
            >
              Sandbox
            </NavLink>
          </div>
        </nav>
        
        <main className="max-w-7xl mx-auto px-4 py-8">
          <Routes>
            <Route path="/" element={<Summary />} />
            <Route path="/explorer" element={<DatasetExplorer />} />
            <Route path="/sandbox" element={<Sandbox />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;
