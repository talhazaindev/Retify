import { useState, useEffect } from 'react'
import { CheckCircle, XCircle, AlertCircle, Loader2, FileText, ArrowRight, Eye, EyeOff, Network } from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function RelationshipDetector({ jobId, uploadedFiles = [], onContinue, onBack }) {
  const [candidates, setCandidates] = useState([])
  const [relationships, setRelationships] = useState([])
  const [loading, setLoading] = useState(true)
  const [detecting, setDetecting] = useState(false)
  const [error, setError] = useState(null)
  const [selectedCandidates, setSelectedCandidates] = useState(new Set())
  const [expandedCandidate, setExpandedCandidate] = useState(null)
  const [filterType, setFilterType] = useState('all')

  useEffect(() => {
    // Load existing relationships first
    if (jobId) {
      loadExistingRelationships()
    }
    
    // Then detect new ones if we have multiple files
    if (jobId && uploadedFiles && uploadedFiles.length > 1) {
      detectRelationships()
    } else {
      setLoading(false)
    }
  }, [jobId, uploadedFiles])

  const loadExistingRelationships = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/relationships/${jobId}`)
      if (response.ok) {
        const data = await response.json()
        setRelationships(data.relationships || [])
        if (data.candidates && data.candidates.length > 0) {
          setCandidates(data.candidates)
          setLoading(false)
        }
      }
    } catch (err) {
      console.error('Failed to load existing relationships:', err)
    }
  }

  const detectRelationships = async () => {
    try {
      setDetecting(true)
      setError(null)

      // Get all job IDs from uploaded files
      const jobIds = uploadedFiles.map(f => f.jobId).filter(id => id != null)

      if (jobIds.length < 2) {
        setError('At least 2 files are required to detect relationships')
        setLoading(false)
        setDetecting(false)
        return
      }

      const response = await fetch(`${API_BASE_URL}/api/relationships/detect`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          job_ids: jobIds,
          detection_strategies: ['canonical', 'similarity', 'data_overlap', 'foreign_key'],
          min_confidence: 0.5,
        }),
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Failed to detect relationships' }))
        throw new Error(errorData.detail || 'Failed to detect relationships')
      }

      const data = await response.json()
      setCandidates(data.candidates || [])
      setRelationships(data.relationships || [])

      // Auto-select high confidence candidates (>0.8)
      const highConfidenceIds = (data.candidates || [])
        .map((cand, idx) => cand.confidence > 0.8 ? idx : null)
        .filter(idx => idx !== null)
      setSelectedCandidates(new Set(highConfidenceIds))
    } catch (err) {
      console.error('Relationship detection failed:', err)
      setError(err.message || 'Failed to detect relationships')
    } finally {
      setLoading(false)
      setDetecting(false)
    }
  }

  const toggleCandidate = (index) => {
    const newSelected = new Set(selectedCandidates)
    if (newSelected.has(index)) {
      newSelected.delete(index)
    } else {
      newSelected.add(index)
    }
    setSelectedCandidates(newSelected)
  }

  const selectAll = () => {
    setSelectedCandidates(new Set(candidates.map((_, idx) => idx)))
  }

  const deselectAll = () => {
    setSelectedCandidates(new Set())
  }

  const handleApprove = async () => {
    try {
      setDetecting(true)
      setError(null)

      const approvedIds = Array.from(selectedCandidates)
      const rejectedIds = candidates
        .map((_, idx) => idx)
        .filter(idx => !selectedCandidates.has(idx))

      const response = await fetch(`${API_BASE_URL}/api/relationships/${jobId}/approve`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          approved_ids: approvedIds,
          rejected_ids: rejectedIds,
        }),
      })

      if (!response.ok) {
        throw new Error('Failed to approve relationships')
      }

      const data = await response.json()
      setRelationships(data.relationships || [])

      // Continue to next stage
      if (onContinue) {
        onContinue(data.relationships || [])
      }
    } catch (err) {
      console.error('Failed to approve relationships:', err)
      setError(err.message || 'Failed to approve relationships')
    } finally {
      setDetecting(false)
    }
  }

  const handleSkip = () => {
    if (onContinue) {
      onContinue(relationships || [])
    }
  }

  const getRelationshipTypeColor = (type) => {
    switch (type) {
      case 'equivalence':
        return 'bg-blue-500/20 text-blue-300 border-blue-500/50'
      case 'foreign_key':
        return 'bg-purple-500/20 text-purple-300 border-purple-500/50'
      case 'hierarchical':
        return 'bg-green-500/20 text-green-300 border-green-500/50'
      case 'enrichment':
        return 'bg-yellow-500/20 text-yellow-300 border-yellow-500/50'
      default:
        return 'bg-gray-500/20 text-gray-300 border-gray-500/50'
    }
  }

  const getConfidenceColor = (confidence) => {
    if (confidence >= 0.8) return 'text-green-400'
    if (confidence >= 0.6) return 'text-yellow-400'
    return 'text-orange-400'
  }

  const filteredCandidates = filterType === 'all' 
    ? candidates 
    : candidates.filter(c => c.relationship_type === filterType)

  if (loading) {
    return (
      <div className="flex items-center justify-center p-12">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
        <span className="ml-3 text-gray-300">Detecting relationships...</span>
      </div>
    )
  }

  if (error && !candidates.length) {
    return (
      <div className="max-w-4xl mx-auto">
        <div className="bg-red-900/30 border border-red-500/50 rounded-lg p-6">
          <div className="flex items-center mb-4">
            <AlertCircle className="w-6 h-6 text-red-400 mr-3" />
            <h3 className="text-xl font-semibold text-red-300">Error Detecting Relationships</h3>
          </div>
          <p className="text-red-200 mb-4">{error}</p>
          {uploadedFiles.length < 2 && (
            <p className="text-gray-300 mb-4">
              You need at least 2 files to detect relationships. Currently you have {uploadedFiles.length} file(s).
            </p>
          )}
          <div className="flex gap-4">
            <button
              onClick={onBack}
              className="px-6 py-3 bg-gray-700 text-white rounded-lg hover:bg-gray-600 transition-colors font-semibold"
            >
              Go Back
            </button>
            <button
              onClick={handleSkip}
              className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold"
            >
              Skip & Continue
            </button>
          </div>
        </div>
      </div>
    )
  }

  if (uploadedFiles.length < 2) {
    return (
      <div className="max-w-4xl mx-auto">
        <div className="bg-yellow-900/30 border border-yellow-500/50 rounded-lg p-6">
          <div className="flex items-center mb-4">
            <AlertCircle className="w-6 h-6 text-yellow-400 mr-3" />
            <h3 className="text-xl font-semibold text-yellow-300">Multiple Files Required</h3>
          </div>
          <p className="text-yellow-200 mb-4">
            Relationship detection requires at least 2 files. You currently have {uploadedFiles.length} file(s).
          </p>
          <p className="text-gray-300 mb-4">
            Relationships help identify connections between fields across files, improving schema matching and data unification.
          </p>
          <button
            onClick={handleSkip}
            className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold"
          >
            Continue Without Relationships
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-white mb-2">Relationship Detection</h1>
        <p className="text-gray-200 mb-3">
          Review detected relationships between fields across your files. These relationships help improve schema matching and data unification.
        </p>
        <div className="bg-indigo-900/30 border border-indigo-500/50 rounded-lg p-4">
          <p className="text-sm text-indigo-200">
            <strong>How relationships help:</strong> When relationships are detected, they improve schema matching by ensuring fields that represent the same concept (like "supplier_name" and "supplier") are mapped consistently. This leads to better data unification and more accurate cross-file entity matching during processing.
          </p>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Total Candidates</div>
          <div className="text-2xl font-bold text-white">{candidates.length}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Selected</div>
          <div className="text-2xl font-bold text-indigo-400">{selectedCandidates.size}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Approved</div>
          <div className="text-2xl font-bold text-green-400">{relationships.length}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Files Analyzed</div>
          <div className="text-2xl font-bold text-white">{uploadedFiles.length}</div>
        </div>
      </div>

      {/* Type Filter */}
      {candidates.length > 0 && (
        <div className="mb-6 flex flex-wrap gap-2">
          <button
            onClick={() => setFilterType('all')}
            className={`px-4 py-2 rounded-lg font-medium transition-colors ${
              filterType === 'all'
                ? 'bg-indigo-600 text-white'
                : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
            }`}
          >
            All ({candidates.length})
          </button>
          {['equivalence', 'foreign_key', 'hierarchical', 'enrichment'].map(type => {
            const count = candidates.filter(c => c.relationship_type === type).length
            if (count === 0) return null
            return (
              <button
                key={type}
                onClick={() => setFilterType(type)}
                className={`px-4 py-2 rounded-lg font-medium transition-colors capitalize ${
                  filterType === type
                    ? 'bg-indigo-600 text-white'
                    : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
                }`}
              >
                {type.replace('_', ' ')} ({count})
              </button>
            )
          })}
        </div>
      )}

      {/* Bulk Actions */}
      {candidates.length > 0 && (
        <div className="mb-4 flex gap-2">
          <button
            onClick={selectAll}
            className="px-4 py-2 text-sm bg-gray-700 text-gray-200 rounded-lg hover:bg-gray-600 transition-colors"
          >
            Select All
          </button>
          <button
            onClick={deselectAll}
            className="px-4 py-2 text-sm bg-gray-700 text-gray-200 rounded-lg hover:bg-gray-600 transition-colors"
          >
            Deselect All
          </button>
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className="mb-4 bg-red-900/30 border border-red-500/50 rounded-lg p-4">
          <div className="flex items-center">
            <AlertCircle className="w-5 h-5 text-red-400 mr-2" />
            <span className="text-red-200">{error}</span>
          </div>
        </div>
      )}

      {/* Relationship Candidates */}
      {candidates.length === 0 && !loading && (
        <div className="bg-gray-800 border border-gray-700 rounded-lg p-8 text-center">
          <Network className="w-16 h-16 text-gray-600 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-white mb-2">No Relationships Detected</h3>
          <p className="text-gray-300 mb-6">
            No relationships were found between fields across your files. This could mean:
          </p>
          <ul className="text-left text-gray-400 max-w-md mx-auto space-y-2 mb-6">
            <li>• Fields don't share similar names or canonical mappings</li>
            <li>• Files have completely different schemas</li>
            <li>• Files haven't been processed yet (schema detection required)</li>
          </ul>
          <button
            onClick={handleSkip}
            className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold"
          >
            Continue to Preview Stage
          </button>
        </div>
      )}

      {filteredCandidates.length > 0 && (
        <div className="space-y-3 mb-6 max-h-[600px] overflow-y-auto custom-scrollbar">
          {filteredCandidates.map((candidate, index) => {
            const originalIndex = candidates.indexOf(candidate)
            const isSelected = selectedCandidates.has(originalIndex)
            const isExpanded = expandedCandidate === originalIndex

            return (
              <div
                key={originalIndex}
                className={`bg-gray-800 border-2 rounded-lg transition-all ${
                  isSelected
                    ? 'border-indigo-500 shadow-md'
                    : 'border-gray-700 hover:border-gray-600'
                }`}
              >
                <div className="p-4">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start space-x-3 flex-1">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => toggleCandidate(originalIndex)}
                        className="mt-1 w-5 h-5 text-indigo-600 rounded focus:ring-indigo-500"
                      />
                      <div className="flex-1">
                        <div className="flex items-center space-x-2 mb-2">
                          <span className={`px-2 py-1 rounded text-xs font-medium border ${getRelationshipTypeColor(candidate.relationship_type)}`}>
                            {candidate.relationship_type.replace('_', ' ')}
                          </span>
                          <span className={`text-xs font-medium ${getConfidenceColor(candidate.confidence)}`}>
                            {(candidate.confidence * 100).toFixed(0)}% confidence
                          </span>
                          <span className="text-xs text-gray-400">
                            {candidate.match_strategy}
                          </span>
                        </div>
                        <div className="flex items-center space-x-2 mb-2">
                          <div className="flex items-center space-x-2">
                            <FileText className="w-4 h-4 text-gray-400" />
                            <span className="text-sm font-medium text-white">{candidate.source_filename}</span>
                            <span className="text-sm text-gray-300">→</span>
                            <span className="text-sm font-medium text-indigo-400">{candidate.source_field}</span>
                          </div>
                        </div>
                        <div className="flex items-center space-x-2">
                          <ArrowRight className="w-4 h-4 text-gray-500" />
                          <div className="flex items-center space-x-2">
                            <FileText className="w-4 h-4 text-gray-400" />
                            <span className="text-sm font-medium text-white">{candidate.target_filename}</span>
                            <span className="text-sm text-gray-300">→</span>
                            <span className="text-sm font-medium text-indigo-400">{candidate.target_field}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                    <button
                      onClick={() => setExpandedCandidate(isExpanded ? null : originalIndex)}
                      className="ml-4 text-gray-400 hover:text-gray-200"
                    >
                      {isExpanded ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                    </button>
                  </div>

                  {/* Expanded Details */}
                  {isExpanded && (
                    <div className="mt-4 pt-4 border-t border-gray-700">
                      <div className="space-y-3">
                        <div>
                          <h4 className="text-sm font-semibold text-white mb-2">Evidence</h4>
                          <div className="bg-gray-900/50 border border-gray-700 rounded p-3 text-sm text-gray-300">
                            <pre className="whitespace-pre-wrap">
                              {JSON.stringify(candidate.evidence, null, 2)}
                            </pre>
                          </div>
                        </div>
                        {candidate.sample_matches && candidate.sample_matches.length > 0 && (
                          <div>
                            <h4 className="text-sm font-semibold text-white mb-2">Sample Matches</h4>
                            <div className="bg-gray-900/50 border border-gray-700 rounded p-3">
                              {candidate.sample_matches.map((match, idx) => (
                                <div key={idx} className="text-sm text-gray-300 mb-1">
                                  <span className="text-indigo-400">{match.source_value}</span>
                                  <span className="mx-2">→</span>
                                  <span className="text-green-400">{match.target_value}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex justify-between items-center pt-6 border-t border-gray-800">
        <button
          onClick={onBack}
          className="px-6 py-3 bg-gray-700 text-white rounded-lg hover:bg-gray-600 transition-colors font-semibold"
        >
          Back
        </button>
        <div className="flex gap-4">
          <button
            onClick={handleSkip}
            className="px-6 py-3 bg-gray-700 text-white rounded-lg hover:bg-gray-600 transition-colors font-semibold"
          >
            Skip
          </button>
          <button
            onClick={handleApprove}
            disabled={detecting || selectedCandidates.size === 0}
            className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
          >
            {detecting ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Approving...
              </>
            ) : (
              <>
                Approve & Continue to Preview Stage ({selectedCandidates.size})
                <CheckCircle className="w-5 h-5" />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  )
}

export default RelationshipDetector

