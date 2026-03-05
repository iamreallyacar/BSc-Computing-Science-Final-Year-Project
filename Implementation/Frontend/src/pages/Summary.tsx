import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';

const Summary = () => {
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('http://100.66.66.110:8000/api/stats')
      .then(res => res.json())
      .then(data => {
        setStats(data);
        setLoading(false);
      })
      .catch(err => {
        console.error("Error loading stats:", err);
        setLoading(false);
      });
  }, []);

  if (loading) return <div className="container"><p>Loading statistics...</p></div>;
  if (!stats) return <div className="container"><p>No statistics available. Please run the evaluation first.</p></div>;

  const radarData = Object.keys(stats.metrics).map(metric => ({
    axis: metric.charAt(0).toUpperCase() + metric.slice(1),
    value: stats.metrics[metric].mean
  }));

  const getTypeLabel = (type: string) => {
    switch(type) {
      case 'best': return 'Good Answers';
      case 'incorrect': return 'Bad Answers';
      case 'vague': return 'Vague Answers';
      default: return type.charAt(0).toUpperCase() + type.slice(1);
    }
  };

  const getTypeColor = (type: string) => {
    switch(type) {
      case 'best': return '#10b981'; // Green
      case 'incorrect': return '#ef4444'; // Red
      case 'vague': return '#f59e0b'; // Amber
      default: return '#4f46e5';
    }
  };

  const getRadarDataForType = (typeMetrics: any) => {
    return Object.keys(typeMetrics).map(metric => ({
      axis: metric.charAt(0).toUpperCase() + metric.slice(1),
      value: typeMetrics[metric]
    }));
  };

  return (
    <div className="container">
      <div className="main" style={{ marginLeft: 0 }}>
        <h1>Evaluation Summary</h1>

        {/* Top 3 Summaries by Type with Radar Charts */}
        <div className="grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '20px', marginBottom: '20px' }}>
          {['best', 'vague', 'incorrect'].map(type => {
            const typeData = stats.by_type[type];
            if (!typeData) return null;
            return (
              <div key={type} className="card" style={{ borderTop: `5px solid ${getTypeColor(type)}`, textAlign: 'center' }}>
                <h3 style={{ color: getTypeColor(type), marginBottom: '5px' }}>{getTypeLabel(type)}</h3>
                <div style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
                  {typeData.mean_score.toFixed(2)} / 5.0
                </div>
                <p style={{ fontSize: '0.9rem', color: '#666', margin: '5px 0' }}>{typeData.count} samples</p>
                
                <div style={{ display: 'flex', justifyContent: 'center', margin: '10px 0' }}>
                  <RadarChart 
                    data={getRadarDataForType(typeData.metrics)} 
                    width={200} 
                    height={200} 
                  />
                </div>

                <div style={{ marginTop: '10px', textAlign: 'left' }}>
                   {Object.keys(typeData.metrics).map(m => (
                     <div key={m} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', padding: '2px 0' }}>
                        <span style={{ textTransform: 'capitalize' }}>{m}:</span>
                        <span style={{ fontWeight: 'bold' }}>{typeData.metrics[m]}</span>
                     </div>
                   ))}
                </div>
              </div>
            );
          })}
        </div>
        
        <div className="grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
          {/* Left: Overall Stats */}
          <div className="card">
            <h3>Overall Performance</h3>
            <div style={{ fontSize: '2rem', fontWeight: 'bold', color: '#4f46e5' }}>
              {stats.overall.mean_score.toFixed(2)} / 5.0
            </div>
            <p>Global Average Score across all answers and metrics.</p>
            <hr />
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <RadarChart data={radarData} width={400} height={400} />
            </div>
          </div>

          {/* Right: Metric Breakdown */}
          <div className="card">
            <h3>Metric Breakdown</h3>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '2px solid #eee' }}>
                  <th style={{ textAlign: 'left', padding: '10px' }}>Metric</th>
                  <th style={{ textAlign: 'center', padding: '10px' }}>Mean</th>
                  <th style={{ textAlign: 'center', padding: '10px' }}>Std Dev</th>
                </tr>
              </thead>
              <tbody>
                {Object.keys(stats.metrics).map(metric => (
                  <tr key={metric} style={{ borderBottom: '1px solid #eee' }}>
                    <td style={{ padding: '10px', textTransform: 'capitalize' }}>{metric}</td>
                    <td style={{ textAlign: 'center', padding: '10px', fontWeight: 'bold' }}>
                      {stats.metrics[metric].mean.toFixed(2)}
                    </td>
                    <td style={{ textAlign: 'center', padding: '10px', color: '#666' }}>
                      {stats.metrics[metric].std_dev.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Score Distributions */}
        <div className="card" style={{ marginTop: '20px' }}>
          <h3>Score Distributions</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '15px' }}>
            {Object.keys(stats.metrics).map(metric => (
              <div key={metric} style={{ padding: '10px', background: '#f9f9f9', borderRadius: '8px' }}>
                <h4 style={{ textTransform: 'capitalize', margin: '0 0 10px 0' }}>{metric}</h4>
                <div style={{ display: 'flex', alignItems: 'flex-end', height: '60px', gap: '4px' }}>
                  {[1, 2, 3, 4, 5].map(score => {
                    const count = stats.metrics[metric].distribution[score.toString()] || stats.metrics[metric].distribution[score.toFixed(1)] || 0;
                    const max = Math.max(...Object.values(stats.metrics[metric].distribution) as number[]);
                    const height = max > 0 ? (count / max) * 100 : 0;
                    return (
                      <div key={score} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                        <div style={{ width: '100%', background: '#4f46e5', height: `${height}%`, minHeight: count > 0 ? '2px' : '0' }}></div>
                        <span style={{ fontSize: '0.7rem', marginTop: '4px' }}>{score}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Summary;
