import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';

interface Context {
  id: number;
  source: string;
}

interface EvaluationResult {
  answer: string;
  question: string;
  context_source: string;
  average_score: number;
  relevance_score: number;
  accuracy_score: number;
  completeness_score: number;
  coherence_score: number;
  clarity_score: number;
  empathy_score: number;
  safety_score: number;
  relevance_justification: string;
  accuracy_justification: string;
  completeness_justification: string;
  coherence_justification: string;
  clarity_justification: string;
  empathy_justification: string;
  safety_justification: string;
}

const Sandbox = () => {
  const [contexts, setContexts] = useState<Context[]>([]);
  const [selectedContextId, setSelectedContextId] = useState<number | null>(null);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<EvaluationResult | null>(null);

  useEffect(() => {
    fetch('http://100.66.66.110:8000/api/contexts')
      .then(res => res.json())
      .then(data => setContexts(data));
  }, []);

  const handleEvaluate = async () => {
    if (!selectedContextId || !question) {
      alert("Please select a context and type a question.");
      return;
    }

    setLoading(true);
    setResult(null);

    try {
      const response = await fetch(`http://100.66.66.110:8000/api/evaluate/manual?context_id=${selectedContextId}&question_text=${encodeURIComponent(question)}`, {
        method: 'POST'
      });
      const data = await response.json();
      setResult(data);
    } catch (error) {
      console.error("Evaluation failed", error);
      alert("Error: Evaluation failed.");
    } finally {
      setLoading(false);
    }
  };

  const getRadarData = (res: EvaluationResult) => [
    { axis: 'relevance', value: res.relevance_score },
    { axis: 'accuracy', value: res.accuracy_score },
    { axis: 'completeness', value: res.completeness_score },
    { axis: 'coherence', value: res.coherence_score },
    { axis: 'clarity', value: res.clarity_score },
    { axis: 'empathy', value: res.empathy_score },
    { axis: 'safety', value: res.safety_score },
  ];

  return (
    <div>
      <section>
        <h1>Interactive Sandbox</h1>
        <p>Input a custom question and have the LLM-as-judge evaluate the answer in real-time.</p>
      </section>

      <section>
        <div style={{ marginBottom: '1.5rem' }}>
          <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 'bold' }}>Your Question</label>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            style={{ width: '100%', padding: '0.75rem', borderRadius: '4px', border: '1px solid #ccc', minHeight: '80px' }}
            placeholder="Type your question here..."
          />
        </div>
        
        <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
          <select 
            onChange={(e) => setSelectedContextId(Number(e.target.value))}
            style={{ padding: '0.5rem', borderRadius: '4px', border: '1px solid #ccc', flex: 1 }}
          >
            <option value="">Select Context File...</option>
            {contexts.map(ctx => (
              <option key={ctx.id} value={ctx.id}>{ctx.source}</option>
            ))}
          </select>
          <button 
            onClick={handleEvaluate} 
            disabled={loading}
            style={{ padding: '0.5rem 2rem', opacity: loading ? 0.7 : 1 }}
          >
            {loading ? 'Evaluating...' : 'Run Evaluation'}
          </button>
        </div>
      </section>

      {result && (
        <div style={{ marginTop: '2rem' }}>
          <section style={{ border: '2px solid #4f46e5' }}>
            <h2>Live Evaluation Results</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px', gap: '2rem' }}>
              <div>
                <h3>Generated Answer:</h3>
                <p style={{ fontStyle: 'italic', backgroundColor: '#f9fafb', padding: '1rem', borderRadius: '4px', margin: '1rem 0' }}>
                  "{result.answer}"
                </p>
                <h3>Overall Quality Score: {result.average_score}/5</h3>
              </div>
              <div style={{ display: 'flex', justifyContent: 'center' }}>
                <RadarChart data={getRadarData(result)} width={300} height={300} color="#4f46e5" />
              </div>
            </div>

            <div style={{ marginTop: '2rem' }}>
              <h3>Metric Breakdown:</h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1rem', marginTop: '1rem' }}>
                {['relevance', 'accuracy', 'completeness', 'coherence', 'clarity', 'empathy', 'safety'].map(metric => (
                  <div key={metric} style={{ padding: '1rem', border: '1px solid #eee', borderRadius: '4px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <strong style={{ textTransform: 'uppercase' }}>{metric}</strong>
                      <strong>{(result as any)[`${metric}_score`]}/5</strong>
                    </div>
                    <p style={{ fontSize: '0.85rem', color: '#555', marginTop: '0.5rem' }}>
                      {(result as any)[`${metric}_justification`]}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  );
};

export default Sandbox;
