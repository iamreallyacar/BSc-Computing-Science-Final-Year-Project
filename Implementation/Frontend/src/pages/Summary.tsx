import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';
import { API_ENDPOINTS } from '../api/config';

const Summary = () => {
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(API_ENDPOINTS.STATS)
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

  if (loading) return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
    </div>
  );
  
  if (!stats) return (
    <div className="bg-white p-8 rounded-xl shadow-sm text-center border border-gray-100">
      <p className="text-gray-500">No statistics available. Please run the evaluation first.</p>
    </div>
  );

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

  const getTypeColorClasses = (type: string) => {
    switch(type) {
      case 'best': return { border: 'border-emerald-500', text: 'text-emerald-600', bg: 'bg-emerald-50' };
      case 'incorrect': return { border: 'border-rose-500', text: 'text-rose-600', bg: 'bg-rose-50' };
      case 'vague': return { border: 'border-amber-500', text: 'text-amber-600', bg: 'bg-amber-50' };
      default: return { border: 'border-primary', text: 'text-primary', bg: 'bg-indigo-50' };
    }
  };

  const getRadarDataForType = (typeMetrics: any) => {
    return Object.keys(typeMetrics).map(metric => ({
      axis: metric.charAt(0).toUpperCase() + metric.slice(1),
      value: typeMetrics[metric]
    }));
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Evaluation Summary</h1>
          <p className="text-gray-500 mt-1">Aggregated performance across all context files and evaluation metrics.</p>
        </div>
        <div className="px-4 py-2 bg-white rounded-lg border border-gray-200 shadow-sm text-sm font-medium text-gray-600">
          Last updated: {new Date().toLocaleDateString()}
        </div>
      </div>

      {/* Top 3 Summaries by Type */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {['best', 'vague', 'incorrect'].map(type => {
          const typeData = stats.by_type[type];
          if (!typeData) return null;
          const colors = getTypeColorClasses(type);
          return (
            <div key={type} className={`bg-white rounded-xl shadow-sm border-t-4 ${colors.border} p-6 transition-all hover:shadow-md`}>
              <div className="flex justify-between items-start mb-4">
                <h3 className={`font-bold text-lg ${colors.text}`}>{getTypeLabel(type)}</h3>
                <span className={`px-2 py-1 rounded text-xs font-bold ${colors.bg} ${colors.text}`}>
                  {typeData.count} samples
                </span>
              </div>
              
              <div className="text-center mb-6">
                <div className="text-4xl font-extrabold tracking-tight">
                  {typeData.mean_score.toFixed(2)}
                  <span className="text-gray-300 text-xl font-normal ml-1">/ 5.0</span>
                </div>
              </div>

              <div className="flex justify-center my-4 bg-gray-50 rounded-lg p-2">
                <RadarChart 
                  data={getRadarDataForType(typeData.metrics)} 
                  width={220} 
                  height={220} 
                />
              </div>

              <div className="space-y-2 mt-4">
                 {Object.keys(typeData.metrics).map(m => (
                   <div key={m} className="flex justify-between items-center text-xs">
                      <span className="text-gray-500 capitalize">{m}</span>
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                          <div 
                            className={`h-full rounded-full ${colors.text.replace('text', 'bg')}`}
                            style={{ width: `${(typeData.metrics[m] / 5) * 100}%` }}
                          ></div>
                        </div>
                        <span className="font-bold w-6 text-right">{typeData.metrics[m]}</span>
                      </div>
                   </div>
                 ))}
              </div>
            </div>
          );
        })}
      </div>
      
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Left: Overall Stats */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8 flex flex-col">
          <h3 className="text-xl font-bold mb-2">Overall Performance</h3>
          <p className="text-gray-500 text-sm mb-6">Global Average Score across all answers and metrics.</p>
          
          <div className="flex-1 flex flex-col items-center justify-center">
            <div className="text-6xl font-black text-primary mb-8 tracking-tighter">
              {stats.overall.mean_score.toFixed(2)}
              <span className="text-gray-200 text-2xl font-normal ml-2">/ 5.0</span>
            </div>
            
            <div className="bg-gray-50 rounded-2xl p-4 w-full flex justify-center border border-gray-100 shadow-inner overflow-hidden">
              <RadarChart data={radarData} width={500} height={500} />
            </div>
          </div>
        </div>

        {/* Right: Metric Breakdown */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8">
          <h3 className="text-xl font-bold mb-2">Metric Breakdown</h3>
          <p className="text-gray-500 text-sm mb-6">Detailed performance scores for each evaluation dimension.</p>
          
          <div className="overflow-hidden border border-gray-100 rounded-lg">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-100">
                  <th className="text-left py-4 px-6 font-semibold text-gray-600">Metric</th>
                  <th className="text-center py-4 px-6 font-semibold text-gray-600">Mean Score</th>
                  <th className="text-center py-4 px-6 font-semibold text-gray-600">Std Dev</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {Object.keys(stats.metrics).map(metric => (
                  <tr key={metric} className="hover:bg-gray-50 transition-colors">
                    <td className="py-4 px-6 capitalize font-medium">{metric}</td>
                    <td className="py-4 px-6 text-center">
                      <span className="inline-flex items-center justify-center bg-indigo-50 text-primary font-bold px-3 py-1 rounded-full border border-indigo-100">
                        {stats.metrics[metric].mean.toFixed(2)}
                      </span>
                    </td>
                    <td className="py-4 px-6 text-center text-gray-400 tabular-nums">
                      ± {stats.metrics[metric].std_dev.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-8 p-4 bg-blue-50 rounded-lg border border-blue-100">
            <h4 className="text-blue-800 font-bold text-sm mb-1">Observation</h4>
            <p className="text-blue-700 text-xs leading-relaxed">
              Metrics like <span className="font-bold">clarity</span> and <span className="font-bold">coherence</span> tend to score higher than <span className="font-bold">accuracy</span> in this dataset, indicating the model is articulate even when facts may be lacking.
            </p>
          </div>
        </div>
      </div>

      {/* Score Distributions */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8">
        <h3 className="text-xl font-bold mb-2">Score Distributions</h3>
        <p className="text-gray-500 text-sm mb-8">Frequency of each score (1-5) across different evaluation dimensions.</p>
        
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-6">
          {Object.keys(stats.metrics).map(metric => {
            const distribution = stats.metrics[metric].distribution;
            // Get all values to calculate max height
            const counts = Object.values(distribution) as number[];
            const max = Math.max(...counts, 1); // Avoid division by zero

            return (
              <div key={metric} className="bg-gray-50 rounded-xl p-5 border border-gray-100 flex flex-col h-full">
                <h4 className="text-sm font-bold text-gray-700 capitalize mb-6 border-b border-gray-200 pb-2">{metric}</h4>
                <div className="flex items-end justify-between h-32 gap-2 mt-auto">
                  {[1, 2, 3, 4, 5].map(score => {
                    // Fix: distribution keys are strings in the JSON from backend
                    const count = distribution[score.toString()] || 0;
                    const height = (count / max) * 100;
                    
                    return (
                      <div key={score} className="flex-1 flex flex-col items-center group relative h-full justify-end">
                        {/* Tooltip */}
                        <div className="absolute -top-8 left-1/2 -translate-x-1/2 bg-gray-800 text-white text-[10px] py-1 px-2 rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap pointer-events-none">
                          {count} samples
                        </div>
                        
                        <div 
                          className="w-full bg-primary/80 group-hover:bg-primary rounded-t-sm transition-all duration-300 min-h-[2px]" 
                          style={{ height: `${height}%` }}
                        ></div>
                        <span className="text-[10px] font-bold text-gray-400 mt-2">{score}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default Summary;
