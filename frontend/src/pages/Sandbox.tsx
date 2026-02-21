import React, { useState } from 'react';

const Sandbox = () => {
  const [question, setQuestion] = useState('');

  return (
    <div>
      <section>
        <h1>Interactive Sandbox</h1>
        <p>Test the evaluator by inputting your own question for a selected context.</p>
      </section>

      <section>
        <div style={{ marginBottom: '1.5rem' }}>
          <label style={{ display: 'block', marginBottom: '0.5rem' }}>Your Question</label>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            style={{ width: '100%', padding: '0.75rem', borderRadius: '4px', border: '1px solid #ccc', minHeight: '100px' }}
            placeholder="Type your question here..."
          />
        </div>
        
        <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
          <select style={{ padding: '0.5rem', borderRadius: '4px', border: '1px solid #ccc' }}>
            <option>Select Context...</option>
            <option>01_account_management.md</option>
            <option>02_payments_billing.md</option>
            <option>03_order_management.md</option>
            <option>04_product_support.md</option>
            <option>05_loyalty_feedback.md</option>
          </select>
          <button onClick={() => alert('Triggers backend generation and evaluation')}>Run Evaluation</button>
        </div>
      </section>
    </div>
  );
};

export default Sandbox;
