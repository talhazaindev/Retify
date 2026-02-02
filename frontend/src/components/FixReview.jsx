import { useState, useEffect } from 'react'
import { CheckCircle, XCircle, AlertCircle, ChevronDown, ChevronUp, Loader2 } from 'lucide-react'

function FixReview({ jobId, onApprove, onSkip }) {
  const [fixes, setFixes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedFixes, setSelectedFixes] = useState(new Set())
  const [expandedFix, setExpandedFix] = useState(null)
  const [fixesByCategory, setFixesByCategory] = useState({})
  const [selectedCategory, setSelectedCategory] = useState('all')
  const [applying, setApplying] = useState(false)

  useEffect(() => {
    fetchFixProposals()
  }, [jobId])

  const fetchFixProposals = async () => {
    try {
      setLoading(true)
      const response = await fetch(`http://localhost:8000/api/fix-review/${jobId}`)
      if (!response.ok) {
        throw new Error('Failed to fetch fix proposals')
      }
      const data = await response.json()
      setFixes(data.fixes || [])
      setFixesByCategory(data.fixes_by_category || {})
      
      // Auto-select all fixes by default
      const allFixIds = (data.fixes || []).map(f => f.fix_id)
      setSelectedFixes(new Set(allFixIds))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const toggleFix = (fixId) => {
    const newSelected = new Set(selectedFixes)
    if (newSelected.has(fixId)) {
      newSelected.delete(fixId)
    } else {
      newSelected.add(fixId)
    }
    setSelectedFixes(newSelected)
  }

  const selectCategory = (category) => {
    const categoryFixes = fixes.filter(f => f.fix_category === category)
    const categoryFixIds = categoryFixes.map(f => f.fix_id)
    const newSelected = new Set(selectedFixes)
    
    // Toggle: if all selected, deselect; otherwise select all
    const allSelected = categoryFixIds.every(id => newSelected.has(id))
    if (allSelected) {
      categoryFixIds.forEach(id => newSelected.delete(id))
    } else {
      categoryFixIds.forEach(id => newSelected.add(id))
    }
    
    setSelectedFixes(newSelected)
  }

  const selectAll = () => {
    const allFixIds = fixes.map(f => f.fix_id)
    setSelectedFixes(new Set(allFixIds))
  }

  const deselectAll = () => {
    setSelectedFixes(new Set())
  }

  const handleApprove = async () => {
    try {
      setApplying(true)
      setError(null) // Clear any previous errors
      const approvedFixIds = Array.from(selectedFixes)
      const rejectedFixIds = fixes
        .filter(f => !selectedFixes.has(f.fix_id))
        .map(f => f.fix_id)

      const response = await fetch(`http://localhost:8000/api/fix-review/${jobId}/approve`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          job_id: jobId,
          approved_fix_ids: approvedFixIds,
          rejected_fix_ids: rejectedFixIds,
          manual_fixes: [],
          skip_all: false,
        }),
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}))
        throw new Error(errorData.detail || `Failed to apply fixes: ${response.status} ${response.statusText}`)
      }

      const result = await response.json()
      
      // Validate result before calling onApprove
      if (result && typeof result === 'object') {
        onApprove && onApprove(result)
      } else {
        throw new Error('Invalid response from server')
      }
    } catch (err) {
      console.error('Error applying fixes:', err)
      setError(err.message || 'Failed to apply fixes. Please try again.')
      // Don't set applying to false on error so user can retry
    } finally {
      setApplying(false)
    }
  }

  const handleSkip = async () => {
    try {
      setApplying(true)
      const response = await fetch(`http://localhost:8000/api/fix-review/${jobId}/approve`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          job_id: jobId,
          approved_fix_ids: [],
          rejected_fix_ids: [],
          manual_fixes: [],
          skip_all: true,
        }),
      })

      if (!response.ok) {
        throw new Error('Failed to skip fixes')
      }

      onSkip && onSkip()
    } catch (err) {
      setError(err.message)
    } finally {
      setApplying(false)
    }
  }

  const getSeverityColor = (severity) => {
    switch (severity) {
      case 'critical':
        return 'text-red-600 bg-red-50 border-red-200'
      case 'high':
        return 'text-orange-600 bg-orange-50 border-orange-200'
      case 'medium':
        return 'text-yellow-600 bg-yellow-50 border-yellow-200'
      default:
        return 'text-blue-600 bg-blue-50 border-blue-200'
    }
  }

  const getCategoryColor = (category) => {
    const colors = {
      nulls: 'bg-purple-100 text-purple-700',
      duplicates: 'bg-pink-100 text-pink-700',
      outliers: 'bg-red-100 text-red-700',
      format: 'bg-blue-100 text-blue-700',
      type: 'bg-green-100 text-green-700',
      compliance: 'bg-yellow-100 text-yellow-700',
      general: 'bg-gray-100 text-gray-700',
    }
    return colors[category] || colors.general
  }

  // Safety check: ensure fixes is an array
  const safeFixes = Array.isArray(fixes) ? fixes : []
  const filteredFixes = selectedCategory === 'all' 
    ? safeFixes 
    : safeFixes.filter(f => f && f.fix_category === selectedCategory)

  if (loading) {
    return (
      <div className="flex items-center justify-center p-12">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
        <span className="ml-3 text-gray-600">Loading fix proposals...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4">
        <div className="flex items-center">
          <AlertCircle className="w-5 h-5 text-red-600 mr-2" />
          <span className="text-red-800">Error: {error}</span>
        </div>
      </div>
    )
  }

  if (!safeFixes || safeFixes.length === 0) {
    return (
      <div className="bg-green-50 border border-green-200 rounded-lg p-6 text-center">
        <CheckCircle className="w-12 h-12 text-green-600 mx-auto mb-3" />
        <h3 className="text-lg font-semibold text-green-900 mb-2">No Fixes Needed</h3>
        <p className="text-green-700">Your data looks good! No quality issues detected.</p>
        <button
          onClick={onSkip}
          className="mt-4 px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
        >
          Continue to Preview Stage
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-white mb-2">Review & Approve Fixes</h1>
        <p className="text-gray-200">
          Review the proposed fixes and select which ones to apply. All fixes are selected by default.
        </p>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Total Fixes</div>
          <div className="text-2xl font-bold text-white">{safeFixes.length}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Selected</div>
          <div className="text-2xl font-bold text-indigo-400">{selectedFixes.size}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Categories</div>
          <div className="text-2xl font-bold text-white">{Object.keys(fixesByCategory || {}).length}</div>
        </div>
        <div className="bg-gray-800 border border-gray-700 rounded-lg shadow p-4">
          <div className="text-sm text-gray-300">Affected Rows</div>
          <div className="text-2xl font-bold text-white">
            {safeFixes.reduce((sum, f) => sum + ((f && f.affected_rows) || 0), 0)}
          </div>
        </div>
      </div>

      {/* Category Filters */}
      <div className="mb-6 flex flex-wrap gap-2">
        <button
          onClick={() => setSelectedCategory('all')}
          className={`px-4 py-2 rounded-lg font-medium transition-colors ${
            selectedCategory === 'all'
              ? 'bg-indigo-600 text-white'
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
          }`}
        >
          All ({safeFixes.length})
        </button>
        {Object.entries(fixesByCategory).map(([category, count]) => (
          <button
            key={category}
            onClick={() => setSelectedCategory(category)}
            className={`px-4 py-2 rounded-lg font-medium transition-colors ${
              selectedCategory === category
                ? 'bg-indigo-600 text-white'
                : `${getCategoryColor(category)} hover:opacity-80`
            }`}
          >
            {category} ({count})
          </button>
        ))}
      </div>

      {/* Bulk Actions */}
      <div className="mb-4 flex gap-2">
        <button
          onClick={selectAll}
          className="px-4 py-2 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
        >
          Select All
        </button>
        <button
          onClick={deselectAll}
          className="px-4 py-2 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
        >
          Deselect All
        </button>
        {selectedCategory !== 'all' && (
          <button
            onClick={() => selectCategory(selectedCategory)}
            className="px-4 py-2 text-sm bg-indigo-100 text-indigo-700 rounded-lg hover:bg-indigo-200 transition-colors"
          >
            Toggle {selectedCategory}
          </button>
        )}
      </div>

      {/* Fix List */}
      <div className="space-y-3 mb-6">
        {filteredFixes.map((fix) => (
          <div
            key={fix.fix_id}
            className={`bg-gray-800 border-2 rounded-lg transition-all ${
              selectedFixes.has(fix.fix_id)
                ? 'border-indigo-500 shadow-md'
                : 'border-gray-700 hover:border-gray-600'
            }`}
          >
            <div className="p-4">
              <div className="flex items-start justify-between">
                <div className="flex items-start space-x-3 flex-1">
                  <input
                    type="checkbox"
                    checked={selectedFixes.has(fix.fix_id)}
                    onChange={() => toggleFix(fix.fix_id)}
                    className="mt-1 w-5 h-5 text-indigo-600 rounded focus:ring-indigo-500"
                  />
                  <div className="flex-1">
                    <div className="flex items-center space-x-2 mb-2">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${getSeverityColor(fix.severity)}`}>
                        {fix.severity}
                      </span>
                      <span className={`px-2 py-1 rounded text-xs font-medium ${getCategoryColor(fix.fix_category)}`}>
                        {fix.fix_category}
                      </span>
                      {fix.column && (
                        <span className="text-sm text-gray-200">Column: {fix.column}</span>
                      )}
                    </div>
                    <h3 className="font-semibold text-white mb-1">{fix.description}</h3>
                    {fix.affected_rows > 0 && (
                      <p className="text-sm text-gray-200">
                        Affects {fix.affected_rows} row{fix.affected_rows !== 1 ? 's' : ''}
                      </p>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => setExpandedFix(expandedFix === fix.fix_id ? null : fix.fix_id)}
                  className="ml-4 text-gray-400 hover:text-gray-600"
                >
                  {expandedFix === fix.fix_id ? (
                    <ChevronUp className="w-5 h-5" />
                  ) : (
                    <ChevronDown className="w-5 h-5" />
                  )}
                </button>
              </div>

              {/* Expanded Details */}
              {expandedFix === fix.fix_id && (
                <div className="mt-4 pt-4 border-t border-gray-700">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <h4 className="text-sm font-semibold text-white mb-2">Before</h4>
                      <div className="bg-red-900/30 border border-red-500/50 rounded p-2 text-sm font-mono text-gray-200">
                        {fix.before_example !== null && fix.before_example !== undefined
                          ? String(fix.before_example)
                          : 'N/A'}
                      </div>
                    </div>
                    <div>
                      <h4 className="text-sm font-semibold text-white mb-2">After</h4>
                      <div className="bg-green-900/30 border border-green-500/50 rounded p-2 text-sm font-mono text-gray-200">
                        {fix.after_example !== null && fix.after_example !== undefined
                          ? String(fix.after_example)
                          : 'N/A'}
                      </div>
                    </div>
                  </div>
                  {fix.confidence && (
                    <div className="mt-3">
                      <span className="text-sm text-gray-300">
                        Confidence: {(fix.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Action Buttons */}
      <div className="flex justify-between items-center pt-6 border-t border-gray-200">
        <button
          onClick={handleSkip}
          disabled={applying}
          className="px-6 py-3 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-semibold disabled:opacity-50"
        >
          Skip All Fixes
        </button>
        <button
          onClick={handleApprove}
          disabled={applying || selectedFixes.size === 0}
          className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold disabled:opacity-50 flex items-center"
        >
          {applying ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin mr-2" />
              Applying...
            </>
          ) : (
            `Apply ${selectedFixes.size} Fix${selectedFixes.size !== 1 ? 'es' : ''} & Continue to Preview Stage`
          )}
        </button>
      </div>
    </div>
  )
}

export default FixReview

