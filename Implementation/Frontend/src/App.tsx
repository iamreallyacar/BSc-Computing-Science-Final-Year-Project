import React from 'react';
import { BrowserRouter as Router, Routes, Route, NavLink } from 'react-router-dom';
import DatasetExplorer from './pages/DatasetExplorer';
import Sandbox from './pages/Sandbox';
import Summary from './pages/Summary';

function App() {
  return (
    <Router>
      <nav>
        <div className="logo">LLM-Judge Framework</div>
        <NavLink to="/" end>Summary</NavLink>
        <NavLink to="/explorer">Explorer</NavLink>
        <NavLink to="/sandbox">Sandbox</NavLink>
      </nav>
      
      <main className="app-container">
        <Routes>
          <Route path="/" element={<Summary />} />
          <Route path="/explorer" element={<DatasetExplorer />} />
          <Route path="/sandbox" element={<Sandbox />} />
        </Routes>
      </main>
    </Router>
  );
}

export default App;
