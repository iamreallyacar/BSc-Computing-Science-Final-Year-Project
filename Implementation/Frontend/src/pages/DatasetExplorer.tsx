import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';
import { API_ENDPOINTS } from '../api/config';
import { FileText, MessageSquare, ChevronRight, Loader2, Info } from 'lucide-react';

// 1. Define Typed Interfaces
interface Context {
  id: number;
  source: string;
  text: string;
}

interface Question {
  id: string;
  context_id: number;
  text: string;
  type: string;
}

interface Evaluation {
  score: number;
  analysis: string;
  justification: string;
}

interface Answer {
  id: string;
  text: string;
  type: string;
  model: string;
  evaluations: Record<string, Evaluation>;
}

const DatasetExplorer = () => {
  const [contexts, setContexts] = useState<Context[]>([]);
  const [selectedContextId, setSelectedContextId] = useState<number | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [selectedQuestionId, setSelectedQuestionId] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(API_ENDPOINTS.CONTEXTS)
      .then(res => res.json())
      .then(data => setContexts(data))
      .catch(err => console.error("Error loading contexts:", err));
  }, []);

  const selectContext = (id: number) => {
    setSelectedContextId(id);
    setQuestions([]);
    setSelectedQuestionId(null);
    setAnswers([]);
    fetch(API_ENDPOINTS.QUESTIONS(id))
      .then(res => res.json())
      .then(data => setQuestions(data));
  };

  const selectQuestion = (id: string) => {
    setSelectedQuestionId(id);
    setLoading(true);
    setAnswers([]);
    fetch(API_ENDPOINTS.ANSWERS(id))
      .then(res => res.json())
      .then(data => {
        setAnswers(data);
        setLoading(false);
      });
  };

  const getRadarData = (evals: Record<string, Evaluation>) => {
    return Object.keys(evals).map(metric => ({
      axis: metric,
      value: evals[metric].score || 0
    }));
  };

  return (
    <div className="flex flex-col lg:flex-row gap-8 items-start">
      {/* Sidebar: Context Browser */}
      <aside className="w-full lg:w-80 flex-shrink-0 sticky top-24">
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
          <div className="bg-gray-50 px-5 py-4 border-b border-gray-200 flex items-center gap-2">
            <FileText className="w-4 h-4 text-primary" />
            <h3 className="font-bold text-gray-700">1. Context Documents</h3>
          </div>
          <div className="p-2 space-y-1 max-h-[calc(100vh-200px)] overflow-y-auto">
            {contexts.length === 0 ? (
              <div className="p-4 text-center text-gray-400 text-sm italic">Loading contexts...</div>
            ) : (
              contexts.map(ctx => (
                <button 
                  key={ctx.id} 
                  className={`w-full text-left px-4 py-3 rounded-lg text-sm transition-all flex items-center justify-between group
                    ${selectedContextId === ctx.id 
                      ? 'bg-indigo-50 text-primary font-semibold border-l-4 border-primary' 
                      : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'}`}
                  onClick={() => selectContext(ctx.id)}
                >
                  <span className="truncate pr-2">{ctx.source.replace('.md', '').replace(/_/g, ' ')}</span>
                  <ChevronRight className={`w-4 h-4 transition-transform ${selectedContextId === ctx.id ? 'translate-x-1' : 'opacity-0 group-hover:opacity-100'}`} />
                </button>
              ))
            )}
          </div>
        </div>
      </aside>

      {/* Main Area: Questions & Answers */}
      <div className="flex-1 w-full space-y-6">
        {selectedContextId ? (
          <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
            <div className="flex items-center gap-2 mb-4">
              <MessageSquare className="w-5 h-5 text-primary" />
              <h3 className="text-xl font-bold">2. Select Question</h3>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-8">
              {questions.map(q => (
                <button 
                  key={q.id} 
                  className={`text-left p-4 rounded-xl border-2 transition-all group
                    ${selectedQuestionId === q.id 
                      ? 'border-primary bg-indigo-50/50 shadow-sm' 
                      : 'border-gray-100 bg-white hover:border-indigo-200 hover:shadow-sm'}`}
                  onClick={() => selectQuestion(q.id)}
                >
                  <div className="flex items-start gap-3">
                    <span className={`mt-1 flex-shrink-0 w-2 h-2 rounded-full ${q.type === 'answerable' ? 'bg-emerald-400' : 'bg-amber-400'}`} title={q.type}></span>
                    <p className={`text-sm leading-relaxed ${selectedQuestionId === q.id ? 'text-gray-900 font-medium' : 'text-gray-600'}`}>
                      {q.text}
                    </p>
                  </div>
                </button>
              ))}
            </div>

            {selectedQuestionId && (
              <div className="mt-12 space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
                <div className="flex items-center justify-between border-b border-gray-200 pb-4">
                  <h3 className="text-2xl font-bold flex items-center gap-3">
                    3. Model Evaluations
                    {loading && <Loader2 className="w-5 h-5 animate-spin text-primary" />}
                  </h3>
                  <div className="flex items-center gap-4 text-xs font-medium text-gray-400">
                    <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-400"></span> Best</span>
                    <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-400"></span> Vague</span>
                    <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-rose-400"></span> Incorrect</span>
                  </div>
                </div>

                {loading ? (
                   <div className="flex flex-col items-center justify-center py-20 bg-white rounded-2xl border border-dashed border-gray-200">
                     <Loader2 className="w-10 h-10 animate-spin text-indigo-200 mb-4" />
                     <p className="text-gray-400 font-medium">Analyzing judge evaluations...</p>
                   </div>
                ) : (
                  <div className="space-y-12">
                    {answers.map(ans => (
                      <div key={ans.id} className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden transition-all hover:shadow-md">
                        {/* Header: Answer Metadata */}
                        <div className="px-6 py-4 bg-gray-50 border-b border-gray-100 flex items-center justify-between">
                          <div className="flex items-center gap-3">
                            <span className={`w-3 h-3 rounded-full ${
                              ans.type === 'best' ? 'bg-emerald-400' : 
                              ans.type === 'vague' ? 'bg-amber-400' : 'bg-rose-400'
                            }`}></span>
                            <span className="text-xs font-bold uppercase tracking-wider text-gray-500">{ans.type} Response</span>
                          </div>
                          <span className="text-xs font-medium text-gray-400">Model: <span className="text-gray-600">{ans.model}</span></span>
                        </div>

                        {/* Content: The actual answer text */}
                        <div className="p-6">
                          <div className="bg-indigo-50/30 rounded-xl p-5 border border-indigo-100/50 italic text-gray-700 leading-relaxed mb-6">
                            "{ans.text}"
                          </div>
                          
                          {/* Radar Chart and Score Summary */}
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-center bg-gray-50/50 rounded-xl p-6 border border-gray-100">
                            <div className="flex justify-center bg-white rounded-lg p-4 shadow-sm border border-gray-100">
                              <RadarChart 
                                data={getRadarData(ans.evaluations)} 
                                width={280} 
                                height={280} 
                              />
                            </div>
                            
                            <div className="space-y-4">
                              <div>
                                <h4 className="text-sm font-bold text-gray-400 uppercase tracking-widest mb-1">Mean Evaluation</h4>
                                <div className="text-5xl font-black text-primary tracking-tighter">
                                  {(Object.values(ans.evaluations).reduce((acc: number, curr: any) => acc + curr.score, 0) / Object.keys(ans.evaluations).length).toFixed(1)}
                                  <span className="text-gray-300 text-xl font-normal ml-1">/ 5.0</span>
                                </div>
                              </div>
                              
                              <div className="space-y-2 pt-4 border-t border-gray-200/60">
                                {Object.keys(ans.evaluations).slice(0, 3).map(metric => (
                                  <div key={metric} className="flex justify-between items-center text-sm">
                                    <span className="text-gray-500 capitalize">{metric}</span>
                                    <span className="font-bold text-gray-700">{ans.evaluations[metric].score}</span>
                                  </div>
                                ))}
                                <p className="text-[10px] text-gray-400 italic">Showing top metrics summary</p>
                              </div>
                            </div>
                          </div>
                          
                          {/* Detailed Metric Justifications */}
                          <div className="mt-10 space-y-6">
                             <div className="flex items-center gap-2 mb-4">
                               <div className="h-px flex-1 bg-gray-100"></div>
                               <span className="text-[10px] font-black uppercase tracking-[0.2em] text-gray-300">Detailed Analysis</span>
                               <div className="h-px flex-1 bg-gray-100"></div>
                             </div>

                             <div className="grid grid-cols-1 gap-4">
                               {Object.keys(ans.evaluations).map(metric => (
                                 <div key={metric} className="p-4 rounded-xl border border-gray-100 bg-white hover:border-indigo-100 transition-colors">
                                   <div className="flex items-center justify-between mb-2">
                                     <h5 className="font-bold text-gray-700 capitalize flex items-center gap-2 text-sm">
                                       {metric}
                                     </h5>
                                     <div className="flex items-center gap-1.5">
                                       {[1, 2, 3, 4, 5].map(s => (
                                         <div 
                                           key={s} 
                                           className={`w-4 h-1.5 rounded-full ${s <= ans.evaluations[metric].score ? 'bg-primary' : 'bg-gray-100'}`}
                                         ></div>
                                       ))}
                                       <span className="ml-2 font-black text-primary text-sm">{ans.evaluations[metric].score}</span>
                                     </div>
                                   </div>
                                   <p className="text-xs text-gray-500 leading-relaxed pl-1 border-l-2 border-indigo-50">
                                     {ans.evaluations[metric].justification}
                                   </p>
                                 </div>
                               ))}
                             </div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <div className="h-96 flex flex-col items-center justify-center bg-white rounded-2xl border-2 border-dashed border-gray-200 text-center p-8">
            <div className="w-16 h-16 bg-indigo-50 rounded-full flex items-center justify-center mb-4">
              <Info className="w-8 h-8 text-primary opacity-50" />
            </div>
            <h3 className="text-lg font-bold text-gray-800">No context selected</h3>
            <p className="text-gray-500 max-w-xs mx-auto mt-2">
              Choose a document from the sidebar to explore the generated questions and model performance evaluations.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default DatasetExplorer;
