import { useState, useEffect } from 'react'
import { Award, TrendingUp, BarChart3, CheckCircle2, AlertCircle, Info, Loader2 } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function EvaluationResults({ jobIds, evaluationType = 'all' }) {
  const [evaluations, setEvaluations] = useState({})
  const [compositeEvaluation, setCompositeEvaluation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (jobIds && jobIds.length > 0) {
      fetchEvaluations()
    }
  }, [jobIds])

  const fetchEvaluations = async () => {
    setLoading(true)
    setError(null)
    
    try {
      if (evaluationType === 'composite' || evaluationType === 'all') {
        const compositeResponse = await axios.post(`${API_BASE_URL}/api/evaluation/composite`, {
          job_ids: jobIds
        })
        setCompositeEvaluation(compositeResponse.data)
      }

      const evaluationPromises = []
      
      if (evaluationType === 'schema' || evaluationType === 'all') {
        jobIds.forEach(jobId => {
          evaluationPromises.push(
            axios.post(`${API_BASE_URL}/api/evaluation/schema/${jobId}`)
              .then(res => ({ type: 'schema', jobId, data: res.data }))
              .catch(() => ({ type: 'schema', jobId, data: null }))
          )
        })
      }

      if (evaluationType === 'domain' || evaluationType === 'all') {
        evaluationPromises.push(
          axios.post(`${API_BASE_URL}/api/evaluation/domain`, { job_ids: jobIds })
            .then(res => ({ type: 'domain', data: res.data }))
            .catch(() => ({ type: 'domain', data: null }))
        )
      }

      if (evaluationType === 'relationship' || evaluationType === 'all') {
        evaluationPromises.push(
          axios.post(`${API_BASE_URL}/api/evaluation/relationship`, { job_ids: jobIds })
            .then(res => ({ type: 'relationship', data: res.data }))
            .catch(() => ({ type: 'relationship', data: null }))
        )
      }

      if (evaluationType === 'entity' || evaluationType === 'all') {
        evaluationPromises.push(
          axios.post(`${API_BASE_URL}/api/evaluation/entity-resolution`, { job_ids: jobIds })
            .then(res => ({ type: 'entity', data: res.data }))
            .catch(() => ({ type: 'entity', data: null }))
        )
      }

      const results = await Promise.all(evaluationPromises)
      
      const evaluationsMap = {}
      results.forEach(result => {
        if (result.type === 'schema') {
          if (!evaluationsMap.schema) evaluationsMap.schema = {}
          evaluationsMap.schema[result.jobId] = result.data
        } else {
          evaluationsMap[result.type] = result.data
        }
      })
      
      setEvaluations(evaluationsMap)
    } catch (err) {
      console.error('Failed to fetch evaluations:', err)
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center p-12">
        <Loader2 className="w-8 h-8 text-orange-500 animate-spin" />
        <span className="ml-3 text-gray-400">Loading evaluation results...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-500/20 border border-red-500/40 rounded-xl p-6">
        <div className="flex items-center gap-3">
          <AlertCircle className="w-6 h-6 text-red-400" />
          <div>
            <h4 className="text-white font-semibold">Error Loading Evaluations</h4>
            <p className="text-gray-400 text-sm">{error}</p>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-8 animate-fade-in">
      {compositeEvaluation && (
        <CompositeEvaluationCard evaluation={compositeEvaluation} />
      )}

      {evaluations.domain && (
        <EvaluationCard
          title="Domain Discovery Evaluation"
          evaluation={evaluations.domain}
          type="domain"
        />
      )}

      {evaluations.schema && Object.keys(evaluations.schema).map(jobId => (
        <EvaluationCard
          key={jobId}
          title={`Schema Matching Evaluation - Job ${jobId}`}
          evaluation={evaluations.schema[jobId]}
          type="schema"
        />
      ))}

      {evaluations.relationship && (
        <EvaluationCard
          title="Relationship Detection Evaluation"
          evaluation={evaluations.relationship}
          type="relationship"
        />
      )}

      {evaluations.entity && (
        <EvaluationCard
          title="Entity Resolution Evaluation"
          evaluation={evaluations.entity}
          type="entity"
        />
      )}
    </div>
  )
}

function CompositeEvaluationCard({ evaluation }) {
  const getGradeColor = (grade) => {
    if (grade.startsWith('A')) return 'from-emerald-600 to-green-600'
    if (grade.startsWith('B')) return 'from-blue-600 to-cyan-600'
    if (grade.startsWith('C')) return 'from-yellow-600 to-orange-600'
    return 'from-red-600 to-rose-600'
  }

  const getGradeEmoji = (grade) => {
    if (grade === 'A+') return '🏆'
    if (grade === 'A') return '⭐'
    if (grade.startsWith('A')) return '✨'
    if (grade.startsWith('B')) return '👍'
    if (grade.startsWith('C')) return '👌'
    return '📊'
  }

  const componentScores = evaluation.component_scores || {}

  return (
    <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
      <div className="flex items-center gap-3 mb-6">
        <Award className="w-8 h-8 text-orange-500" />
        <h2 className="text-3xl font-bold text-white">Composite Evaluation</h2>
      </div>

      <div className="grid lg:grid-cols-2 gap-6 mb-8">
        <div className={`relative overflow-hidden bg-gradient-to-br ${getGradeColor(evaluation.evaluation_grade)} bg-opacity-10 border-2 rounded-3xl p-8 shadow-2xl backdrop-blur-xl`}>
          <div className="text-center">
            <div className="text-8xl mb-4">{getGradeEmoji(evaluation.evaluation_grade)}</div>
            <h3 className="text-6xl font-bold text-white mb-2">{evaluation.evaluation_grade}</h3>
            <p className="text-2xl text-gray-300 mb-4">Overall Grade</p>
            <div className="text-5xl font-bold text-white mb-2">
              {(evaluation.overall_evaluation_score * 100).toFixed(1)}%
            </div>
            <p className="text-gray-400">Overall Score</p>
          </div>
        </div>

        <div className="space-y-4">
          <ScoreCard
            label="Composite Score"
            score={evaluation.composite_score}
            color="from-blue-600 to-cyan-600"
          />
          <ScoreCard
            label="Stability Score"
            score={evaluation.stability_score}
            color="from-purple-600 to-pink-600"
          />
        </div>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
        {Object.entries(componentScores).map(([component, data]) => (
          <ComponentScoreCard
            key={component}
            component={component}
            score={data.score}
            stability={data.stability}
            grade={data.grade}
            jobsEvaluated={data.jobs_evaluated}
          />
        ))}
      </div>

      {evaluation.evaluation_summary && (
        <div className="mt-6 p-6 bg-gray-800/50 rounded-xl border border-gray-700/50">
          <h4 className="text-lg font-semibold text-white mb-4">Evaluation Summary</h4>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4 text-sm">
            <div>
              <span className="text-gray-400">Total Jobs:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.total_jobs}</span>
            </div>
            <div>
              <span className="text-gray-400">Completeness:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.evaluation_completeness}%</span>
            </div>
            <div>
              <span className="text-gray-400">Domain Evaluations:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.jobs_with_domain_eval}</span>
            </div>
            <div>
              <span className="text-gray-400">Schema Evaluations:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.jobs_with_schema_eval}</span>
            </div>
            <div>
              <span className="text-gray-400">Entity Evaluations:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.jobs_with_entity_eval}</span>
            </div>
            <div>
              <span className="text-gray-400">Relationship Evaluations:</span>
              <span className="ml-2 text-white font-semibold">{evaluation.evaluation_summary.jobs_with_relationship_eval}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function EvaluationCard({ title, evaluation, type }) {
  if (!evaluation) return null

  const getGradeColor = (grade) => {
    if (grade.startsWith('A')) return 'from-emerald-600 to-green-600'
    if (grade.startsWith('B')) return 'from-blue-600 to-cyan-600'
    if (grade.startsWith('C')) return 'from-yellow-600 to-orange-600'
    return 'from-red-600 to-rose-600'
  }

  const getMetrics = () => {
    switch (type) {
      case 'domain':
        return [
          { label: 'Embedding Coherence', value: evaluation.embedding_coherence },
          { label: 'Silhouette Score', value: evaluation.silhouette_score },
          { label: 'Domain Coverage', value: evaluation.domain_coverage },
          { label: 'Davies-Bouldin Index', value: evaluation.davies_bouldin_index }
        ]
      case 'schema':
        return [
          { label: 'Confidence Mean', value: evaluation.confidence_distribution?.distribution?.mean },
          { label: 'Canonical Coherence', value: evaluation.canonical_coherence?.overall_coherence },
          { label: 'Schema Coverage', value: evaluation.schema_coverage?.coverage_percentage / 100 },
          { label: 'Domain Alignment', value: evaluation.domain_alignment?.alignment_score }
        ]
      case 'relationship':
        return [
          { label: 'Confidence Mean', value: evaluation.confidence_distribution?.mean },
          { label: 'Relationship Coverage', value: evaluation.relationship_coverage },
          { label: 'Alignment Quality', value: evaluation.alignment_quality },
          { label: 'Total Relationships', value: evaluation.total_relationships, isCount: true }
        ]
      case 'entity':
        return [
          { label: 'Entity Coherence', value: evaluation.entity_coherence },
          { label: 'Resolution Consistency', value: evaluation.resolution_consistency },
          { label: 'Entity Coverage', value: evaluation.entity_coverage },
          { label: 'Cross-file Alignment', value: evaluation.cross_file_alignment }
        ]
      default:
        return []
    }
  }

  const metrics = getMetrics()

  return (
    <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
      <div className="flex items-center justify-between mb-6">
        <h3 className="text-2xl font-bold text-white flex items-center gap-2">
          <BarChart3 className="w-6 h-6 text-orange-500" />
          {title}
        </h3>
        <div className={`px-4 py-2 bg-gradient-to-r ${getGradeColor(evaluation.evaluation_grade)} rounded-lg`}>
          <span className="text-2xl font-bold text-white">{evaluation.evaluation_grade}</span>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-6 mb-6">
        <div className="bg-gray-800/50 rounded-xl p-6 border border-gray-700/50">
          <div className="text-center">
            <div className="text-5xl font-bold text-white mb-2">
              {(evaluation.overall_score * 100).toFixed(1)}%
            </div>
            <p className="text-gray-400">Overall Score</p>
          </div>
        </div>

        <div className="space-y-3">
          {metrics.filter(m => m.value !== undefined && m.value !== null).map((metric, idx) => (
            <div key={idx}>
              <div className="flex items-center justify-between mb-1">
                <span className="text-gray-300 text-sm">{metric.label}</span>
                <span className="text-white font-semibold">
                  {metric.isCount ? metric.value : `${(metric.value * 100).toFixed(1)}%`}
                </span>
              </div>
              {!metric.isCount && (
                <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
                  <div
                    className={`h-full bg-gradient-to-r ${
                      metric.value >= 0.9 ? 'from-emerald-600 to-green-600' :
                      metric.value >= 0.7 ? 'from-blue-600 to-cyan-600' :
                      'from-yellow-600 to-orange-600'
                    }`}
                    style={{ width: `${metric.value * 100}%` }}
                  />
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function ScoreCard({ label, score, color }) {
  return (
    <div className={`bg-gradient-to-br ${color} bg-opacity-10 border border-gray-700/50 rounded-xl p-6`}>
      <p className="text-gray-400 text-sm mb-2">{label}</p>
      <p className="text-3xl font-bold text-white">{(score * 100).toFixed(1)}%</p>
    </div>
  )
}

function ComponentScoreCard({ component, score, stability, grade, jobsEvaluated }) {
  const componentNames = {
    domain_discovery: 'Domain Discovery',
    schema_matching: 'Schema Matching',
    entity_resolution: 'Entity Resolution',
    relationship_validation: 'Relationships'
  }

  return (
    <div className="bg-gray-800/50 rounded-xl p-6 border border-gray-700/50">
      <h4 className="text-white font-semibold mb-4">{componentNames[component] || component}</h4>
      <div className="space-y-3">
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-gray-400 text-sm">Score</span>
            <span className="text-white font-semibold">{(score * 100).toFixed(1)}%</span>
          </div>
          <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
            <div
              className={`h-full bg-gradient-to-r ${
                score >= 0.9 ? 'from-emerald-600 to-green-600' :
                score >= 0.7 ? 'from-blue-600 to-cyan-600' :
                'from-yellow-600 to-orange-600'
              }`}
              style={{ width: `${score * 100}%` }}
            />
          </div>
        </div>
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-gray-400 text-sm">Stability</span>
            <span className="text-white font-semibold">{(stability * 100).toFixed(1)}%</span>
          </div>
          <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-purple-600 to-pink-600"
              style={{ width: `${stability * 100}%` }}
            />
          </div>
        </div>
        <div className="flex items-center justify-between pt-2 border-t border-gray-700/50">
          <span className="text-gray-400 text-sm">Grade</span>
          <span className="text-white font-bold">{grade}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-gray-400 text-sm">Jobs</span>
          <span className="text-white font-semibold">{jobsEvaluated}</span>
        </div>
      </div>
    </div>
  )
}

