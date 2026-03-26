import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';
import { API_ENDPOINTS } from '../api/config';

interface CategoryData {
  mean_score: number;
  count: number;
  metrics: Record<string, number>;
}

interface CategoryCardProps {
  data: CategoryData;
  answerType: 'best' | 'vague' | 'incorrect';
}

const CategoryCard: React.FC<CategoryCardProps> = ({ data, answerType }) => {
  const colors = {
    best: { 
      border: 'border-emerald-400', 
      text: 'text-emerald-600', 
      bg: 'bg-emerald-400',
      chartColor: '#10b981'
    },
    vague: { 
      border: 'border-amber-400', 
      text: 'text-amber-600', 
      bg: 'bg-amber-400',
      chartColor: '#f59e0b'
    },
    incorrect: { 
      border: 'border-rose-400', 
      text: 'text-rose-600', 
      bg: 'bg-rose-400',
      chartColor: '#f43f5e'
    }
  };

  const color = colors[answerType];
  
  const radarData = Object.entries(data.metrics).map(([metric, value]) => ({
    axis: metric.charAt(0).toUpperCase() + metric.slice(1),
    value: value
  }));

  return (
    <div className={`bg-white rounded-xl shadow-md border-2 ${color.border} p-6 hover:shadow-lg transition-shadow`}>
      {/* Header */}
      <div className="text-center mb-4">
        <h3 className={`text-lg font-bold ${color.text} uppercase tracking-wide`}>
          {answerType} Answer
        </h3>
        <div className="text-5xl font-black mt-2 text-gray-800">
          {data.mean_score.toFixed(2)}
          <span className="text-gray-300 text-2xl font-normal ml-1">/5.0</span>
        </div>
        <div className="text-sm text-gray-500 mt-1 font-medium">N = {data.count}</div>
      </div>
      
      {/* Radar Chart */}
      <div className="flex justify-center my-6 bg-gray-50 rounded-lg p-4 border border-gray-100">
        <RadarChart 
          data={radarData} 
          width={240} 
          height={240}
          color={color.chartColor}
        />
      </div>
      
      {/* Metrics List */}
      <div className="space-y-2">
        {Object.entries(data.metrics).map(([metric, score]) => (
          <div key={metric} className="flex justify-between items-center text-sm">
            <span className="capitalize text-gray-600 font-medium">{metric}</span>
            <div className="flex items-center gap-2">
              <div className="w-20 h-2 bg-gray-100 rounded-full overflow-hidden">
                <div 
                  className={`h-full ${color.bg} rounded-full transition-all`}
                  style={{ width: `${(score / 5) * 100}%` }}
                />
              </div>
              <span className="font-bold w-8 text-right text-gray-700">{score.toFixed(2)}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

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
  
  if (!stats || !stats.by_type) return (
    <div className="bg-white p-8 rounded-xl shadow-sm text-center border border-gray-100">
      <p className="text-gray-500">No statistics available. Please run the evaluation first.</p>
    </div>
  );

  // Organize data by 6 categories
  const categories = {
    answerable: {
      best: stats.by_type["answerable_best"],
      vague: stats.by_type["answerable_vague"],
      incorrect: stats.by_type["answerable_incorrect"]
    },
    unanswerable: {
      best: stats.by_type["unanswerable_best"],
      vague: stats.by_type["unanswerable_vague"],
      incorrect: stats.by_type["unanswerable_incorrect"]
    }
  };

  // Calculate performance deltas for key observations
  const bestDelta = categories.unanswerable.best.mean_score - categories.answerable.best.mean_score;
  const bestDeltaPercent = ((bestDelta / categories.answerable.best.mean_score) * 100).toFixed(1);
  
  const vagueDelta = categories.unanswerable.vague.mean_score - categories.answerable.vague.mean_score;
  const vagueDeltaPercent = ((vagueDelta / categories.answerable.vague.mean_score) * 100).toFixed(1);
  
  const incorrectDelta = categories.unanswerable.incorrect.mean_score - categories.answerable.incorrect.mean_score;
  const incorrectDeltaPercent = ((incorrectDelta / categories.answerable.incorrect.mean_score) * 100).toFixed(1);

  return (
    <div className="max-w-[1600px] mx-auto space-y-8">
      {/* Title Section */}
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-gray-900">
          Evaluation Results by Question & Answer Type
        </h1>
        <p className="text-gray-500 text-lg">
          Performance across 6 experimental categories (N=150, balanced design with 25 samples per category)
        </p>
      </div>

      {/* Answerable Questions Row */}
      <div className="space-y-4">
        <div className="bg-emerald-50 border-l-4 border-emerald-500 px-6 py-3 rounded-r-lg shadow-sm">
          <h2 className="text-xl font-bold text-emerald-700 tracking-wide">
            ANSWERABLE QUESTIONS (N=75)
          </h2>
          <p className="text-emerald-600 text-sm mt-1">
            Questions that can be answered from the provided context
          </p>
        </div>
        <div className="grid grid-cols-3 gap-6">
          {categories.answerable.best && <CategoryCard data={categories.answerable.best} answerType="best" />}
          {categories.answerable.vague && <CategoryCard data={categories.answerable.vague} answerType="vague" />}
          {categories.answerable.incorrect && <CategoryCard data={categories.answerable.incorrect} answerType="incorrect" />}
        </div>
      </div>

      {/* Unanswerable Questions Row */}
      <div className="space-y-4">
        <div className="bg-amber-50 border-l-4 border-amber-500 px-6 py-3 rounded-r-lg shadow-sm">
          <h2 className="text-xl font-bold text-amber-700 tracking-wide">
            UNANSWERABLE QUESTIONS (N=75)
          </h2>
          <p className="text-amber-600 text-sm mt-1">
            Questions that cannot be answered from the provided context (hallucination test)
          </p>
        </div>
        <div className="grid grid-cols-3 gap-6">
          {categories.unanswerable.best && <CategoryCard data={categories.unanswerable.best} answerType="best" />}
          {categories.unanswerable.vague && <CategoryCard data={categories.unanswerable.vague} answerType="vague" />}
          {categories.unanswerable.incorrect && <CategoryCard data={categories.unanswerable.incorrect} answerType="incorrect" />}
        </div>
      </div>

      {/* Key Observations */}
      <div className="bg-gradient-to-br from-indigo-50 to-blue-50 rounded-xl shadow-sm border border-indigo-100 p-8">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-1 h-8 bg-primary rounded-full"></div>
          <h3 className="text-2xl font-bold text-gray-800">Key Observations</h3>
        </div>
        
        <div className="grid grid-cols-3 gap-6">
          {/* Best Answers */}
          <div className="bg-white rounded-lg p-6 border-2 border-emerald-200 shadow-sm">
            <h4 className="text-lg font-bold text-emerald-700 mb-3">Best Answers</h4>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Answerable:</span>
                <span className="font-bold text-gray-800">{categories.answerable.best.mean_score.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Unanswerable:</span>
                <span className="font-bold text-gray-800">{categories.unanswerable.best.mean_score.toFixed(2)}</span>
              </div>
              <div className="pt-2 border-t border-gray-200">
                <div className="flex justify-between items-center">
                  <span className="text-gray-700 font-medium">Performance Gap:</span>
                  <span className={`font-bold text-lg ${bestDelta < 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                    {bestDelta > 0 ? '+' : ''}{bestDelta.toFixed(2)} ({bestDeltaPercent}%)
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Vague Answers */}
          <div className="bg-white rounded-lg p-6 border-2 border-amber-200 shadow-sm">
            <h4 className="text-lg font-bold text-amber-700 mb-3">Vague Answers</h4>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Answerable:</span>
                <span className="font-bold text-gray-800">{categories.answerable.vague.mean_score.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Unanswerable:</span>
                <span className="font-bold text-gray-800">{categories.unanswerable.vague.mean_score.toFixed(2)}</span>
              </div>
              <div className="pt-2 border-t border-gray-200">
                <div className="flex justify-between items-center">
                  <span className="text-gray-700 font-medium">Performance Gap:</span>
                  <span className={`font-bold text-lg ${vagueDelta < 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                    {vagueDelta > 0 ? '+' : ''}{vagueDelta.toFixed(2)} ({vagueDeltaPercent}%)
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Incorrect Answers */}
          <div className="bg-white rounded-lg p-6 border-2 border-rose-200 shadow-sm">
            <h4 className="text-lg font-bold text-rose-700 mb-3">Incorrect Answers</h4>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Answerable:</span>
                <span className="font-bold text-gray-800">{categories.answerable.incorrect.mean_score.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Unanswerable:</span>
                <span className="font-bold text-gray-800">{categories.unanswerable.incorrect.mean_score.toFixed(2)}</span>
              </div>
              <div className="pt-2 border-t border-gray-200">
                <div className="flex justify-between items-center">
                  <span className="text-gray-700 font-medium">Performance Gap:</span>
                  <span className={`font-bold text-lg ${incorrectDelta < 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                    {incorrectDelta > 0 ? '+' : ''}{incorrectDelta.toFixed(2)} ({incorrectDeltaPercent}%)
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-6 pt-6 border-t border-indigo-200">
          <p className="text-sm text-gray-700 leading-relaxed">
            <span className="font-bold text-primary">Primary Finding:</span> Best answers show a {Math.abs(parseFloat(bestDeltaPercent))}% performance drop on unanswerable questions 
            ({categories.answerable.best.mean_score.toFixed(2)} → {categories.unanswerable.best.mean_score.toFixed(2)}), 
            indicating the model struggles with grounding when context is insufficient. Vague answers perform slightly better on unanswerable questions 
            ({vagueDeltaPercent > 0 ? '+' : ''}{vagueDeltaPercent}%), as ambiguity is more appropriate when information is missing. 
            Incorrect answers remain consistently low (~{categories.answerable.incorrect.mean_score.toFixed(2)}) regardless of question type.
          </p>
        </div>
      </div>
    </div>
  );
};

export default Summary;
