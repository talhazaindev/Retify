import { useState, useEffect, useRef, useMemo } from 'react'
import { CheckCircle, XCircle, ChevronDown, ChevronUp, AlertCircle, Info, Zap, Sparkles, CheckSquare, Square, Filter, Search } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const severityColors = {
  critical: 'bg-red-500/20 text-red-400 border-red-500/50',
  high: 'bg-orange-500/20 text-orange-400 border-orange-500/50',
  medium: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/50',
  low: 'bg-blue-500/20 text-blue-400 border-blue-500/50'
}

const categoryIcons = {
  'nulls': '🔴',
  'duplicates': '🟡',
  'outliers': '🟠',
  'format': '🔵',
  'type': '🟣',
  'compliance': '⚫',
  'schema': '⚪',
  'relationships': '🔗'
}

export default function ProcessingChecklist({ 
  jobId, 
  jobIds, 
  onSelectionChange, 
  onStartProcessing,
  mode = 'single'
}) {
  const [checklist, setChecklist] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [expandedCategories, setExpandedCategories] = useState(new Set())
  const [selectedIssueIds, setSelectedIssueIds] = useState(new Set())
  const [selectedCategories, setSelectedCategories] = useState(new Set())
  const [searchQuery, setSearchQuery] = useState('')
  const [severityFilter, setSeverityFilter] = useState('all')
  const [fixAvailableFilter, setFixAvailableFilter] = useState('all')
  const hasFetchedRef = useRef(false)
  const previousJobIdRef = useRef(null)
  const previousJobIdsRef = useRef(null)

  const jobIdsString = useMemo(() => {
    if (!jobIds || !Array.isArray(jobIds)) return null
    return jobIds.sort().join(',')
  }, [jobIds])

  const fetchChecklist = async () => {
    try {
      setLoading(true)
      setError(null)
      
      let response
      if (mode === 'unified' && jobIds && jobIds.length > 0) {
        const jobIdsParam = jobIds.join(',')
        response = await axios.get(`${API_BASE_URL}/api/jobs/processing-checklist?job_ids=${jobIdsParam}`)
      } else if (jobId) {
        response = await axios.get(`${API_BASE_URL}/api/jobs/${jobId}/processing-checklist`)
      } else {
        throw new Error('No job ID or job IDs provided')
      }
      
      setChecklist(response.data)
      
      const criticalIssues = []
      const responseChecklist = response.data.aggregated_checklist || response.data.checklist
      responseChecklist?.categories?.forEach(category => {
        category.issues?.forEach(issue => {
          if (issue.severity === 'critical' || issue.severity === 'high') {
            criticalIssues.push(issue.issue_id)
          }
        })
      })
      
      setSelectedIssueIds(prev => {
        if (prev.size === 0 && criticalIssues.length > 0) {
          const newSet = new Set(criticalIssues)
          if (onSelectionChange) {
            onSelectionChange({
              selectedIssueIds: Array.from(newSet),
              selectedCategories: []
            })
          }
          return newSet
        }
        return prev
      })
      
      setExpandedCategories(prev => {
        if (prev.size === 0) {
          return new Set(responseChecklist?.categories?.map(c => c.category_id) || [])
        }
        return prev
      })
    } catch (err) {
      console.error('Failed to fetch checklist:', err)
      let errorMessage = 'Failed to load processing checklist'
      
      // Stop retrying on 404, 422, or 500 errors
      if (err.response?.status === 404) {
        errorMessage = 'Processing checklist not found. Please ensure the job has been diagnosed.'
        setError(errorMessage)
        setLoading(false)
        hasFetchedRef.current = false // Allow retry on manual action
        return
      }
      
      if (err.response?.status === 422) {
        errorMessage = 'Invalid request. Please check the job IDs and try again.'
        if (err.response?.data?.detail) {
          const detail = err.response.data.detail
          if (Array.isArray(detail)) {
            errorMessage = detail.map(e => {
              if (typeof e === 'string') return e
              if (e.msg) return `${e.loc?.join('.') || ''}: ${e.msg}`
              return JSON.stringify(e)
            }).join(', ')
          } else if (typeof detail === 'string') {
            errorMessage = detail
          }
        }
        setError(errorMessage)
        setLoading(false)
        hasFetchedRef.current = false // Allow retry on manual action
        return
      }
      
      if (err.response?.status >= 500) {
        errorMessage = 'Server error. Please try again later.'
        setError(errorMessage)
        setLoading(false)
        hasFetchedRef.current = false // Allow retry on manual action
        return
      }
      
      if (err.response?.data) {
        const errorData = err.response.data
        if (errorData.detail) {
          if (Array.isArray(errorData.detail)) {
            errorMessage = errorData.detail.map(e => {
              if (typeof e === 'string') return e
              if (e.msg) return `${e.loc?.join('.') || ''}: ${e.msg}`
              return JSON.stringify(e)
            }).join(', ')
          } else if (typeof errorData.detail === 'string') {
            errorMessage = errorData.detail
          } else {
            errorMessage = JSON.stringify(errorData.detail)
          }
        } else if (typeof errorData === 'string') {
          errorMessage = errorData
        }
      } else if (err.message) {
        errorMessage = err.message
      }
      
      setError(errorMessage)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const jobIdChanged = previousJobIdRef.current !== jobId
    const jobIdsChanged = previousJobIdsRef.current !== jobIdsString
    
    // Don't fetch if there's already an error (to prevent infinite retries)
    if (error && !jobIdChanged && !jobIdsChanged) {
      return
    }
    
    if (!hasFetchedRef.current || jobIdChanged || jobIdsChanged) {
      previousJobIdRef.current = jobId
      previousJobIdsRef.current = jobIdsString
      hasFetchedRef.current = true
      setError(null) // Clear previous error when fetching new data
      fetchChecklist()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId, jobIdsString])

  const toggleCategory = (categoryId) => {
    setExpandedCategories(prev => {
      const newSet = new Set(prev)
      if (newSet.has(categoryId)) {
        newSet.delete(categoryId)
      } else {
        newSet.add(categoryId)
      }
      return newSet
    })
  }

  const toggleIssue = (issueId) => {
    setSelectedIssueIds(prev => {
      const newSet = new Set(prev)
      if (newSet.has(issueId)) {
        newSet.delete(issueId)
      } else {
        newSet.add(issueId)
      }
      
      if (onSelectionChange) {
        onSelectionChange({
          selectedIssueIds: Array.from(newSet),
          selectedCategories: Array.from(selectedCategories)
        })
      }
      
      return newSet
    })
  }

  const toggleCategorySelection = (categoryId) => {
    const checklistData = checklist?.aggregated_checklist || checklist?.checklist
    if (!checklistData?.categories) return
    
    const category = checklistData.categories.find(c => c.category_id === categoryId)
    if (!category) return
    
    const categoryIssueIds = category.issues?.map(i => i.issue_id) || []
    const allSelected = categoryIssueIds.every(id => selectedIssueIds.has(id))
    
    setSelectedIssueIds(prev => {
      const newSet = new Set(prev)
      if (allSelected) {
        categoryIssueIds.forEach(id => newSet.delete(id))
      } else {
        categoryIssueIds.forEach(id => newSet.add(id))
      }
      
      if (onSelectionChange) {
        onSelectionChange({
          selectedIssueIds: Array.from(newSet),
          selectedCategories: Array.from(selectedCategories)
        })
      }
      
      return newSet
    })
  }

  const selectAll = () => {
    const checklistData = checklist?.aggregated_checklist || checklist?.checklist
    if (!checklistData?.categories) return
    
    const allIssueIds = checklistData.categories.flatMap(c => 
      c.issues?.map(i => i.issue_id) || []
    )
    
    setSelectedIssueIds(new Set(allIssueIds))
    
    if (onSelectionChange) {
      onSelectionChange({
        selectedIssueIds: Array.from(allIssueIds),
        selectedCategories: []
      })
    }
  }

  const deselectAll = () => {
    setSelectedIssueIds(new Set())
    
    if (onSelectionChange) {
      onSelectionChange({
        selectedIssueIds: [],
        selectedCategories: []
      })
    }
  }

  const selectBySeverity = (severity) => {
    const checklistData = checklist?.aggregated_checklist || checklist?.checklist
    if (!checklistData?.categories) return
    
    const severityIssueIds = checklistData.categories.flatMap(c => 
      c.issues?.filter(i => i.severity === severity).map(i => i.issue_id) || []
    )
    
    setSelectedIssueIds(prev => {
      const newSet = new Set([...prev, ...severityIssueIds])
      
      if (onSelectionChange) {
        onSelectionChange({
          selectedIssueIds: Array.from(newSet),
          selectedCategories: Array.from(selectedCategories)
        })
      }
      
      return newSet
    })
  }

  const filteredCategories = () => {
    const checklistData = checklist?.aggregated_checklist || checklist?.checklist
    if (!checklistData?.categories) return []
    
    return checklistData.categories.map(category => {
      const filteredIssues = category.issues?.filter(issue => {
        const matchesSearch = !searchQuery || 
          issue.message?.toLowerCase().includes(searchQuery.toLowerCase()) ||
          issue.column?.toLowerCase().includes(searchQuery.toLowerCase()) ||
          issue.type?.toLowerCase().includes(searchQuery.toLowerCase())
        
        const matchesSeverity = severityFilter === 'all' || issue.severity === severityFilter
        const matchesFixAvailable = fixAvailableFilter === 'all' || 
          (fixAvailableFilter === 'available' && issue.fix_available) ||
          (fixAvailableFilter === 'unavailable' && !issue.fix_available)
        
        return matchesSearch && matchesSeverity && matchesFixAvailable
      }) || []
      
      return { ...category, issues: filteredIssues }
    }).filter(category => category.issues.length > 0)
  }

  if (loading) {
    return (
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-12 text-center">
        <div className="inline-flex items-center gap-3 text-orange-400">
          <div className="w-6 h-6 border-2 border-orange-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-lg font-medium">Loading processing checklist...</span>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-gray-900/80 border border-red-500/50 rounded-2xl p-12 text-center">
        <XCircle className="w-12 h-12 text-red-400 mx-auto mb-4" />
        <p className="text-red-400 text-lg mb-4">{error}</p>
        <button
          onClick={fetchChecklist}
          className="px-6 py-3 bg-orange-600 hover:bg-orange-700 rounded-xl text-white font-semibold transition-colors"
        >
          Retry
        </button>
      </div>
    )
  }

  // Handle both single-file and multi-file response structures
  const checklistData = checklist?.aggregated_checklist || checklist?.checklist
  
  if (!checklistData || checklistData.categories?.length === 0) {
    return (
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-12 text-center">
        <CheckCircle className="w-12 h-12 text-emerald-400 mx-auto mb-4" />
        <p className="text-gray-300 text-lg mb-2">No issues detected</p>
        <p className="text-gray-500 text-sm">Your data is already clean and ready for processing.</p>
        {onStartProcessing && (
          <button
            onClick={() => onStartProcessing({ fixAll: true })}
            className="mt-6 px-8 py-3 bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-700 hover:to-amber-700 rounded-xl text-white font-semibold transition-all duration-300 hover:scale-105"
          >
            Start Processing
          </button>
        )}
      </div>
    )
  }

  const categories = filteredCategories()
  const totalSelected = selectedIssueIds.size
  const totalIssues = checklistData.summary?.total_issues || 0

  return (
    <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-8 shadow-sm backdrop-blur-sm">
      <div className="mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-2xl font-bold text-white mb-2">Select Issues to Fix</h3>
            <p className="text-gray-400 text-sm">
              Choose which data quality issues you want to fix during processing
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className="px-4 py-2 bg-orange-500/20 text-orange-400 rounded-lg border border-orange-500/50 text-sm font-semibold">
              {totalSelected} / {totalIssues} Selected
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 mb-4">
          <button
            onClick={selectAll}
            className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-white rounded-lg border border-gray-700 text-sm font-medium transition-colors"
          >
            Select All
          </button>
          <button
            onClick={deselectAll}
            className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-white rounded-lg border border-gray-700 text-sm font-medium transition-colors"
          >
            Deselect All
          </button>
          <button
            onClick={() => selectBySeverity('critical')}
            className="px-4 py-2 bg-red-500/20 hover:bg-red-500/30 text-red-400 rounded-lg border border-red-500/50 text-sm font-medium transition-colors"
          >
            Select Critical
          </button>
          <button
            onClick={() => selectBySeverity('high')}
            className="px-4 py-2 bg-orange-500/20 hover:bg-orange-500/30 text-orange-400 rounded-lg border border-orange-500/50 text-sm font-medium transition-colors"
          >
            Select High Priority
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search issues..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-white placeholder-gray-500 focus:outline-none focus:border-orange-500/50"
            />
          </div>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-white focus:outline-none focus:border-orange-500/50"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            value={fixAvailableFilter}
            onChange={(e) => setFixAvailableFilter(e.target.value)}
            className="px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-white focus:outline-none focus:border-orange-500/50"
          >
            <option value="all">All Issues</option>
            <option value="available">Fix Available</option>
            <option value="unavailable">No Fix Available</option>
          </select>
        </div>
      </div>

      <div className="space-y-4 max-h-[600px] overflow-y-auto">
        {categories.map((category) => {
          const isExpanded = expandedCategories.has(category.category_id)
          const categoryIssueIds = category.issues?.map(i => i.issue_id) || []
          const selectedInCategory = categoryIssueIds.filter(id => selectedIssueIds.has(id)).length
          const allSelected = categoryIssueIds.length > 0 && selectedInCategory === categoryIssueIds.length
          const someSelected = selectedInCategory > 0 && selectedInCategory < categoryIssueIds.length

          return (
            <div
              key={category.category_id}
              className="bg-gray-800/50 border border-gray-700/50 rounded-xl overflow-hidden"
            >
              <div
                className="flex items-center justify-between p-4 cursor-pointer hover:bg-gray-800/70 transition-colors"
                onClick={() => toggleCategory(category.category_id)}
              >
                <div className="flex items-center gap-3 flex-1">
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      toggleCategorySelection(category.category_id)
                    }}
                    className="flex-shrink-0"
                  >
                    {allSelected ? (
                      <CheckSquare className="w-5 h-5 text-orange-400" />
                    ) : someSelected ? (
                      <div className="w-5 h-5 border-2 border-orange-400 rounded bg-orange-400/20" />
                    ) : (
                      <Square className="w-5 h-5 text-gray-500" />
                    )}
                  </button>
                  <span className="text-2xl">{categoryIcons[category.category_id] || '📋'}</span>
                  <div className="flex-1">
                    <h4 className="text-lg font-semibold text-white">
                      {category.category_name}
                    </h4>
                    <p className="text-sm text-gray-400">
                      {category.issue_count} issues • {selectedInCategory} selected
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-2">
                    {category.severity_summary?.critical > 0 && (
                      <span className="px-2 py-1 bg-red-500/20 text-red-400 rounded text-xs border border-red-500/50">
                        {category.severity_summary.critical} Critical
                      </span>
                    )}
                    {category.severity_summary?.high > 0 && (
                      <span className="px-2 py-1 bg-orange-500/20 text-orange-400 rounded text-xs border border-orange-500/50">
                        {category.severity_summary.high} High
                      </span>
                    )}
                  </div>
                  {isExpanded ? (
                    <ChevronUp className="w-5 h-5 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-5 h-5 text-gray-400" />
                  )}
                </div>
              </div>

              {isExpanded && (
                <div className="border-t border-gray-700/50 p-4 space-y-3">
                  {category.issues?.map((issue) => {
                    const isSelected = selectedIssueIds.has(issue.issue_id)
                    
                    return (
                      <div
                        key={issue.issue_id}
                        className={`flex items-start gap-3 p-3 rounded-lg border transition-all ${
                          isSelected
                            ? 'bg-orange-500/10 border-orange-500/50'
                            : 'bg-gray-800/30 border-gray-700/30 hover:border-gray-600/50'
                        }`}
                      >
                        <button
                          onClick={() => toggleIssue(issue.issue_id)}
                          className="flex-shrink-0 mt-0.5"
                        >
                          {isSelected ? (
                            <CheckSquare className="w-5 h-5 text-orange-400" />
                          ) : (
                            <Square className="w-5 h-5 text-gray-500" />
                          )}
                        </button>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-start justify-between gap-3 mb-2">
                            <div className="flex-1 min-w-0">
                              <p className="text-white font-medium mb-1">{issue.message}</p>
                              {issue.column && (
                                <p className="text-sm text-gray-400">
                                  Column: <span className="text-gray-300 font-mono">{issue.column}</span>
                                </p>
                              )}
                            </div>
                            <div className="flex items-center gap-2 flex-shrink-0">
                              <span className={`px-2 py-1 rounded text-xs border ${severityColors[issue.severity] || severityColors.medium}`}>
                                {issue.severity}
                              </span>
                              {issue.fix_available && (
                                <span className="px-2 py-1 bg-emerald-500/20 text-emerald-400 rounded text-xs border border-emerald-500/50">
                                  Fix Available
                                </span>
                              )}
                            </div>
                          </div>
                          {issue.affected_rows && (
                            <p className="text-xs text-gray-500 mb-2">
                              Affects {issue.affected_rows.toLocaleString()} rows
                            </p>
                          )}
                          {issue.fix_description && (
                            <div className="mt-2 p-2 bg-gray-900/50 rounded border border-gray-700/50">
                              <p className="text-xs text-gray-400">
                                <Info className="w-3 h-3 inline mr-1" />
                                Fix: {issue.fix_description}
                              </p>
                            </div>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {onStartProcessing && (
        <div className="mt-6 pt-6 border-t border-gray-700/50 flex items-center justify-between">
          <div className="text-sm text-gray-400">
            {totalSelected === 0 ? (
              <span className="text-yellow-400">No issues selected. All issues will be fixed by default.</span>
            ) : (
              <span>{totalSelected} issue{totalSelected !== 1 ? 's' : ''} selected for fixing</span>
            )}
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => onStartProcessing({ fixAll: true })}
              className="px-6 py-3 bg-gray-800 hover:bg-gray-700 text-white rounded-xl border border-gray-700 font-semibold transition-colors"
            >
              Fix All
            </button>
            <button
              onClick={() => onStartProcessing({
                selectedIssueIds: Array.from(selectedIssueIds),
                selectedCategories: Array.from(selectedCategories),
                fixAll: false
              })}
              className="px-8 py-3 bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-700 hover:to-amber-700 rounded-xl text-white font-semibold transition-all duration-300 hover:scale-105 shadow-lg shadow-orange-600/30"
            >
              Start Processing
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

