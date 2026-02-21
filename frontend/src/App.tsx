import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link, NavLink } from 'react-router-dom';
import DatasetExplorer from './pages/DatasetExplorer';
import Sandbox from './pages/Sandbox';

function App() {
  return (
    <Router>
      <nav>
        <div className="logo">LLM-Judge Framework</div>
        <NavLink to="/" end>Explorer</NavLink>
        <NavLink to="/sandbox">Sandbox</NavLink>
      </nav>
      
      <main className="app-container">
        <Routes>
          <Route path="/" element={<DatasetExplorer />} />
          <Route path="/sandbox" element={<Sandbox />} />
        </Routes>
      </main>
    </Router>
  );
}

export default App;
