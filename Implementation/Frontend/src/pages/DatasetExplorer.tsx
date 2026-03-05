import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';

const DatasetExplorer = () => {
  const [contexts, setContexts] = useState<any[]>([]);
  const [selectedContextId, setSelectedContextId] = useState<number | null>(null);
  const [questions, setQuestions] = useState<any[]>([]);
  const [selectedQuestionId, setSelectedQuestionId] = useState<string | null>(null);
  const [answers, setAnswers] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch('http://100.66.66.110:8000/api/contexts')
      .then(res => res.json())
      .then(data => setContexts(data))
      .catch(err => console.error("Error loading contexts:", err));
  }, []);

  const selectContext = (id: number) => {
    setSelectedContextId(id);
    setQuestions([]);
    setSelectedQuestionId(null);
    setAnswers([]);
    fetch(`http://100.66.66.110:8000/api/questions/${id}`)
      .then(res => res.json())
      .then(data => setQuestions(data));
  };

  const selectQuestion = (id: string) => {
    setSelectedQuestionId(id);
    setLoading(true);
    setAnswers([]);
    fetch(`http://100.66.66.110:8000/api/answers/${id}`)
      .then(res => res.json())
      .then(data => {
        setAnswers(data);
        setLoading(false);
      });
  };

  const getRadarData = (evals: any) => {
    return Object.keys(evals).map(metric => ({
      axis: metric,
      value: evals[metric].score || 0
    }));
  };

  return (
    <div className="container">
      {/* Sidebar: Context Browser */}
      <div className="sidebar">
        <h3>1. Select Context</h3>
        {contexts.length === 0 ? <p>Loading contexts...</p> : (
          contexts.map(ctx => (
            <div 
              key={ctx.id} 
              className={`item ${selectedContextId === ctx.id ? 'selected' : ''}`}
              onClick={() => selectContext(ctx.id)}
            >
              {ctx.source}
            </div>
          ))
        )}
      </div>

      {/* Main Area: Questions & Answers */}
      <div className="main">
        {selectedContextId ? (
          <div>
            <h3>2. Select Question</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
              {questions.map(q => (
                <div 
                  key={q.id} 
                  className={`item ${selectedQuestionId === q.id ? 'selected' : ''}`}
                  onClick={() => selectQuestion(q.id)}
                >
                  {q.text}
                </div>
              ))}
            </div>

            {selectedQuestionId && (
              <div style={{ marginTop: '20px' }}>
                <h3>3. Evaluations</h3>
                {loading ? <p>Loading data...</p> : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                    {answers.map(ans => (
                      <div key={ans.id} className="card">
                        <div style={{ fontWeight: 'bold', marginBottom: '10px' }}>
                           Type: {ans.type.toUpperCase()}
                        </div>
                        <div style={{ border: '1px solid #ccc', padding: '10px', background: '#f9f9f9' }}>
                          <RadarChart data={getRadarData(ans.evaluations)} width={250} height={250} />
                        </div>
                        <p><em>Answer: {ans.text}</em></p>
                        <hr />
                        {Object.keys(ans.evaluations).map(metric => (
                          <div key={metric} style={{ marginBottom: '10px' }}>
                             <strong>{metric}: {ans.evaluations[metric].score}/5</strong>
                             <p style={{ fontSize: '0.8rem' }}>{ans.evaluations[metric].justification}</p>
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <p>Please select a context on the left side.</p>
        )}
      </div>
    </div>
  );
};

export default DatasetExplorer;
