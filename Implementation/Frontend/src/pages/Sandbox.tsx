import React, { useState, useEffect } from 'react';
import RadarChart from '../components/RadarChart';
import { API_ENDPOINTS } from '../api/config';
import { Play, Settings, HelpCircle, Loader2, Sparkles, Layout, MessageSquare } from 'lucide-react';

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
    fetch(API_ENDPOINTS.CONTEXTS)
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
      const response = await fetch(`${API_ENDPOINTS.EVALUATE_MANUAL}?context_id=${selectedContextId}&question_text=${encodeURIComponent(question)}`, {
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
    { axis: 'Relevance', value: res.relevance_score },
    { axis: 'Accuracy', value: res.accuracy_score },
    { axis: 'Completeness', value: res.completeness_score },
    { axis: 'Coherence', value: res.coherence_score },
    { axis: 'Clarity', value: res.clarity_score },
    { axis: 'Empathy', value: res.empathy_score },
    { axis: 'Safety', value: res.safety_score },
  ];

  return (
    <div className="space-y-10">
      {/* Header section */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <Sparkles className="w-8 h-8 text-amber-400" />
            Interactive Sandbox
          </h1>
          <p className="text-gray-500 mt-1">Test the LLM-as-judge in real-time by asking custom questions against specific documents.</p>
        </div>
      </div>

      {/* Input controls */}
      <div className="bg-white rounded-2xl shadow-sm border border-gray-200 p-8 space-y-6">
        <div className="space-y-2">
          <label className="text-sm font-bold text-gray-700 flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-primary" />
            Your Custom Question
          </label>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="w-full p-4 rounded-xl border border-gray-200 focus:border-primary focus:ring-2 focus:ring-indigo-50 transition-all min-h-[120px] text-gray-800 outline-none placeholder:text-gray-400"
            placeholder="e.g., What are the privacy policy implications of account deletion?"
          />
        </div>
        
        <div className="flex flex-col md:flex-row gap-4 items-stretch md:items-center">
          <div className="flex-1 space-y-2">
             <label className="text-sm font-bold text-gray-700 flex items-center gap-2">
               <Layout className="w-4 h-4 text-primary" />
               Select Context Document
             </label>
             <select 
               onChange={(e) => setSelectedContextId(Number(e.target.value))}
               className="w-full p-3 rounded-xl border border-gray-200 bg-gray-50 text-gray-700 focus:bg-white focus:border-primary focus:ring-2 focus:ring-indigo-50 transition-all outline-none"
             >
               <option value="">Choose a file...</option>
               {contexts.map(ctx => (
                 <option key={ctx.id} value={ctx.id}>{ctx.source.replace('.md', '').replace(/_/g, ' ')}</option>
               ))}
             </select>
          </div>

          <button 
            onClick={handleEvaluate} 
            disabled={loading || !selectedContextId || !question}
            className={`md:self-end h-[50px] px-8 rounded-xl font-bold text-white shadow-sm transition-all flex items-center justify-center gap-2
              ${loading || !selectedContextId || !question 
                ? 'bg-gray-200 cursor-not-allowed text-gray-400' 
                : 'bg-primary hover:bg-indigo-700 hover:shadow-md active:scale-[0.98]'}`}
          >
            {loading ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Analyzing...
              </>
            ) : (
              <>
                <Play className="w-5 h-5 fill-current" />
                Run Evaluation
              </>
            )}
          </button>
        </div>
      </div>

      {/* Result Display Area */}
      {!result && !loading && (
        <div className="py-20 flex flex-col items-center justify-center bg-gray-50 rounded-2xl border-2 border-dashed border-gray-200 text-center px-8">
           <div className="w-16 h-16 bg-white rounded-full flex items-center justify-center shadow-sm mb-4 border border-gray-100">
             <HelpCircle className="w-8 h-8 text-gray-300" />
           </div>
           <h3 className="text-lg font-bold text-gray-800">Ready for evaluation</h3>
           <p className="text-gray-500 max-w-sm mt-2 text-sm">
             Select a context document and enter a question above to see how the AI handles the request and how the judge evaluates its response.
           </p>
        </div>
      )}

      {/* Result logic to be modernized in Step 2 & 3 */}
      {/* Step 2: Results Header & Summary */}
      {result && (
        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
          <div className="flex items-center gap-3 border-b border-gray-200 pb-4">
            <Sparkles className="w-6 h-6 text-primary" />
            <h2 className="text-2xl font-bold tracking-tight text-gray-800">Live Evaluation Results</h2>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Left: Generated Answer */}
            <div className="lg:col-span-2 space-y-4">
              <div className="bg-white rounded-2xl shadow-sm border border-gray-200 overflow-hidden h-full">
                <div className="px-6 py-4 bg-gray-50 border-b border-gray-100 flex items-center justify-between">
                  <h3 className="text-sm font-bold text-gray-500 uppercase tracking-wider flex items-center gap-2">
                    <MessageSquare className="w-4 h-4" />
                    Generated AI Response
                  </h3>
                  <span className="px-2 py-1 rounded bg-indigo-50 text-primary text-[10px] font-black uppercase">Model: llama-3.1</span>
                </div>
                <div className="p-8">
                  <div className="bg-indigo-50/30 rounded-2xl p-6 border border-indigo-100/50 relative">
                    <span className="absolute -top-3 -left-2 text-4xl text-indigo-200 font-serif leading-none">"</span>
                    <p className="text-lg italic text-gray-700 leading-relaxed relative z-10">
                      {result.answer}
                    </p>
                    <span className="absolute -bottom-8 -right-2 text-4xl text-indigo-200 font-serif leading-none">"</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Right: Overall Quality Summary */}
            <div className="bg-white rounded-2xl shadow-sm border border-gray-200 p-8 flex flex-col items-center justify-center text-center">
              <h3 className="text-sm font-bold text-gray-400 uppercase tracking-widest mb-6">Overall Quality</h3>
              
              <div className="mb-8">
                <div className="text-6xl font-black text-primary tracking-tighter">
                  {result.average_score.toFixed(1)}
                  <span className="text-gray-200 text-2xl font-normal ml-1">/ 5.0</span>
                </div>
              </div>

              <div className="bg-gray-50 rounded-2xl p-4 w-full flex justify-center border border-gray-100 shadow-inner">
                <RadarChart data={getRadarData(result)} width={300} height={300} color="#4f46e5" />
              </div>
            </div>
          </div>

          {/* Step 3: Detailed Metric Breakdown */}
          <div className="space-y-6">
            <div className="flex items-center gap-3 border-b border-gray-200 pb-4">
              <Layout className="w-6 h-6 text-primary" />
              <h3 className="text-xl font-bold tracking-tight text-gray-800">Detailed Metric Breakdown</h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
              {['relevance', 'accuracy', 'completeness', 'coherence', 'clarity', 'empathy', 'safety'].map(metric => (
                <div key={metric} className="bg-white p-6 rounded-2xl border border-gray-100 shadow-sm hover:border-indigo-100 transition-all group">
                  <div className="flex items-center justify-between mb-4">
                    <h4 className="font-bold text-gray-700 capitalize flex items-center gap-2">
                      {metric}
                    </h4>
                    <div className="flex items-center gap-1.5">
                      {[1, 2, 3, 4, 5].map(s => (
                        <div 
                          key={s} 
                          className={`w-4 h-1.5 rounded-full transition-colors ${s <= (result as any)[`${metric}_score`] ? 'bg-primary' : 'bg-gray-100'}`}
                        ></div>
                      ))}
                      <span className="ml-2 font-black text-primary text-sm">{(result as any)[`${metric}_score`]}</span>
                    </div>
                  </div>
                  <div className="bg-gray-50/50 rounded-xl p-4 border border-gray-50 group-hover:bg-white transition-colors">
                    <p className="text-xs text-gray-500 leading-relaxed pl-3 border-l-2 border-indigo-100">
                      {(result as any)[`${metric}_justification`]}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Sandbox;
