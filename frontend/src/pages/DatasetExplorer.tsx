import React, { useState, useEffect } from 'react';

const DatasetExplorer = () => {
  return (
    <div>
      <section>
        <h1>Dataset Explorer</h1>
        <p>Browse the 210 pre-generated evaluations from the 5 context files.</p>
      </section>
      
      <div style={{ display: 'grid', gridTemplateColumns: '250px 1fr', gap: '2rem' }}>
        <aside>
          <h2>Contexts</h2>
          <ul style={{ listStyle: 'none', padding: 0 }}>
            {['Account', 'Billing', 'Orders', 'Product', 'Loyalty'].map(ctx => (
              <li key={ctx} style={{ padding: '0.5rem', borderBottom: '1px solid #eee' }}>
                {ctx}
              }
            ))}
          </ul>
        </aside>
        
        <main>
          <h2>Questions</h2>
          <p>Select a context on the left to browse questions.</p>
        </main>
      </div>
    </div>
  );
};

export default DatasetExplorer;
