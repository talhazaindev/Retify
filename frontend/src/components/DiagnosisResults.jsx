import { AlertTriangle, AlertCircle, Info, CheckCircle2, Zap, Loader2 } from 'lucide-react'

export default function DiagnosisResults({ files, issues, onStartProcessing, isDiagnosing = false }) {
  const criticalCount = issues?.filter(i => i.severity === 'critical').length || 0
  const warningCount = issues?.filter(i => i.severity === 'warning').length || 0
  const infoCount = issues?.filter(i => i.severity === 'info').length || 0
  const hasIssues = issues && issues.length > 0
  
  // Group issues by category
  const groupedIssues = issues?.reduce((acc, issue) => {
    const category = getIssueCategory(issue.issueType || issue.category)
    if (!acc[category]) {
      acc[category] = []
    }
    acc[category].push(issue)
    return acc
  }, {}) || {}
  
  const categoryOrder = [
    'Schema Issues',
    'Compliance Issues',
    'Data Quality Issues',
    'Format Issues',
    'Mapping Issues',
    'Pattern Issues',
    'Entity Issues',
    'Taxonomy Issues',
    'Other Issues'
  ]

  return (
    <div className="space-y-8">
      <div className="grid md:grid-cols-4 gap-4">
        <StatCard
          label="Files Analyzed"
          value={files.length.toString()}
          icon={<CheckCircle2 className="w-5 h-5" />}
          color="text-green-600"
          bgColor="bg-green-100"
          borderColor="border-green-300"
          isLoading={isDiagnosing}
        />
        <StatCard
          label="Critical Issues"
          value={isDiagnosing ? '...' : criticalCount.toString()}
          icon={isDiagnosing ? <Loader2 className="w-5 h-5 animate-spin" /> : <AlertTriangle className="w-5 h-5" />}
          color="text-red-600"
          bgColor="bg-red-100"
          borderColor="border-red-300"
          isLoading={isDiagnosing}
        />
        <StatCard
          label="Warnings"
          value={isDiagnosing ? '...' : warningCount.toString()}
          icon={isDiagnosing ? <Loader2 className="w-5 h-5 animate-spin" /> : <AlertCircle className="w-5 h-5" />}
          color="text-yellow-600"
          bgColor="bg-yellow-100"
          borderColor="border-yellow-300"
          isLoading={isDiagnosing}
        />
        <StatCard
          label="Info"
          value={isDiagnosing ? '...' : infoCount.toString()}
          icon={isDiagnosing ? <Loader2 className="w-5 h-5 animate-spin" /> : <Info className="w-5 h-5" />}
          color="text-blue-600"
          bgColor="bg-blue-100"
          borderColor="border-blue-300"
          isLoading={isDiagnosing}
        />
      </div>

      <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-8 shadow-sm backdrop-blur-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2 bg-orange-500/20 rounded-lg">
            {isDiagnosing ? (
              <Loader2 className="w-6 h-6 text-orange-500 animate-spin" />
            ) : (
              <Zap className="w-6 h-6 text-orange-500" />
            )}
          </div>
          <div>
            <h3 className="text-2xl font-bold text-white">
              {isDiagnosing ? 'Running Diagnosis...' : 'Diagnosis Complete'}
            </h3>
            <p className="text-gray-300">
              {isDiagnosing 
                ? 'Analyzing your data for issues. This may take a few seconds...'
                : 'Issues detected and ready for automated fixing'}
            </p>
          </div>
        </div>

        {isDiagnosing ? (
          <div className="mb-8">
            <div className="flex flex-col items-center justify-center py-12 space-y-6">
              <div className="relative">
                <Loader2 className="w-16 h-16 text-orange-500 animate-spin" />
                <div className="absolute inset-0 border-4 border-orange-500/20 rounded-full"></div>
              </div>
              <div className="text-center space-y-2">
                <p className="text-white font-semibold text-lg">Analyzing Data Quality</p>
                <p className="text-gray-400 text-sm max-w-md">
                  Checking for schema issues, compliance violations, data quality problems, and more...
                </p>
              </div>
              <div className="w-full max-w-md bg-gray-800 rounded-full h-2 overflow-hidden">
                <div className="h-full bg-gradient-to-r from-orange-600 to-amber-600 animate-progress"></div>
              </div>
            </div>
          </div>
        ) : hasIssues ? (
                  <div className="space-y-6 mb-8 max-h-[600px] overflow-y-auto pr-2 scrollbar-thin scrollbar-thumb-gray-700 scrollbar-track-gray-800/50">
                    {categoryOrder.map(category => {
                      const categoryIssues = groupedIssues[category]
                      if (!categoryIssues || categoryIssues.length === 0) return null
                      
                      return (
                        <IssueCategoryGroup 
                          key={category} 
                          category={category} 
                          issues={categoryIssues}
                          categoryConfig={getCategoryConfig(category)}
                        />
                      )
                    })}
                    {/* Show ungrouped issues if any */}
                    {Object.keys(groupedIssues).filter(cat => !categoryOrder.includes(cat)).map(category => (
                      <IssueCategoryGroup 
                        key={category} 
                        category={category} 
                        issues={groupedIssues[category]}
                        categoryConfig={getCategoryConfig(category)}
                      />
                    ))}
                  </div>
                ) : (
                  <div className="mb-8 p-6 bg-gray-800/50 border border-gray-700 rounded-xl">
                    <div className="flex items-center gap-3">
                      <CheckCircle2 className="w-6 h-6 text-green-400" />
                      <div>
                        <h4 className="text-white font-semibold mb-1">No Issues Detected</h4>
                        <p className="text-gray-400 text-sm">
                          Your data appears to be clean and ready for processing. No critical issues or warnings were found during the diagnosis phase.
                        </p>
                      </div>
                    </div>
                  </div>
                )}

        <div className="flex items-center gap-4 p-4 bg-orange-500/20 border border-orange-500/40 rounded-xl mb-6">
          <Info className="w-5 h-5 text-orange-500 flex-shrink-0" />
          <p className="text-orange-200 text-sm">
            Our AI-powered pipeline will automatically fix these issues, standardize schemas,
            match entities, and prepare your data for analytics.
          </p>
        </div>

        <button
          onClick={onStartProcessing}
          disabled={isDiagnosing}
          className={`w-full px-6 py-4 rounded-xl font-semibold text-white shadow-lg transition-all duration-300 flex items-center justify-center gap-2 ${
            isDiagnosing
              ? 'bg-gray-700 cursor-not-allowed opacity-50'
              : 'bg-gradient-to-r from-orange-600 to-amber-600 shadow-orange-600/40 hover:shadow-orange-600/60 hover:scale-105'
          }`}
        >
          {isDiagnosing ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Analyzing...
            </>
          ) : (
            <>
              <Zap className="w-5 h-5" />
              Continue to Relationship Stage
            </>
          )}
        </button>
      </div>
    </div>
  )
}

function StatCard({ label, value, icon, color, bgColor, borderColor, isLoading = false }) {
  return (
    <div className={`${bgColor} border ${borderColor} rounded-xl p-6 ${isLoading ? 'animate-pulse' : ''}`}>
      <div className="flex items-center gap-3 mb-2">
        <div className={color}>{icon}</div>
        <span className="text-sm text-gray-400 font-medium">{label}</span>
      </div>
      <p className={`text-3xl font-bold ${color} ${isLoading ? 'opacity-70' : ''}`}>{value}</p>
    </div>
  )
}

function IssueCategoryGroup({ category, issues, categoryConfig }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 mb-2">
        <div className={`p-1.5 ${categoryConfig.bgColor} rounded-lg`}>
          {categoryConfig.icon}
        </div>
        <h4 className={`text-lg font-semibold ${categoryConfig.textColor}`}>
          {category} ({issues.length})
        </h4>
      </div>
      <div className="space-y-2 ml-8">
        {issues.map((issue, idx) => (
          <IssueCard key={idx} issue={issue} />
        ))}
      </div>
    </div>
  )
}

function IssueCard({ issue }) {
  const getSeverityConfig = (severity) => {
    switch (severity) {
      case 'critical':
        return {
          icon: <AlertTriangle className="w-5 h-5" />,
          color: 'text-red-400',
          bgColor: 'bg-red-500/20',
          borderColor: 'border-red-500/40',
          badge: 'bg-red-500/30 text-red-300'
        }
      case 'warning':
        return {
          icon: <AlertCircle className="w-5 h-5" />,
          color: 'text-yellow-400',
          bgColor: 'bg-yellow-500/20',
          borderColor: 'border-yellow-500/40',
          badge: 'bg-yellow-500/30 text-yellow-300'
        }
      case 'info':
        return {
          icon: <Info className="w-5 h-5" />,
          color: 'text-blue-400',
          bgColor: 'bg-blue-500/20',
          borderColor: 'border-blue-500/40',
          badge: 'bg-blue-500/30 text-blue-300'
        }
      default:
        return {
          icon: <Info className="w-5 h-5" />,
          color: 'text-blue-400',
          bgColor: 'bg-blue-500/20',
          borderColor: 'border-blue-500/40',
          badge: 'bg-blue-500/30 text-blue-300'
        }
    }
  }

  const config = getSeverityConfig(issue.severity)

  return (
    <div className={`${config.bgColor} border ${config.borderColor} rounded-lg p-4`}>
      <div className="flex items-start gap-4">
        <div className={config.color}>{config.icon}</div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <h4 className="text-white font-semibold">{issue.category}</h4>
            <span className={`px-2 py-0.5 ${config.badge} rounded text-xs font-medium uppercase`}>
              {issue.severity}
            </span>
          </div>
          <p className="text-gray-200 mb-2">{issue.description}</p>
          <div className="flex items-center gap-4 text-sm flex-wrap">
            <span className="text-gray-400">
              <span className="text-gray-500">Affected:</span> {issue.affected}
            </span>
            <span className={config.color}>
              <span className="text-gray-500">Count:</span> {issue.count}
            </span>
            {issue.affectedPercentage && (
              <span className="text-gray-400">
                <span className="text-gray-500">Percentage:</span> {issue.affectedPercentage.toFixed(1)}%
              </span>
            )}
          </div>
          {issue.examples && issue.examples.length > 0 && (
            <div className="mt-2 text-xs text-gray-400">
              <span className="text-gray-500">Examples:</span> {issue.examples.slice(0, 3).join(', ')}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function getIssueCategory(issueType) {
  if (!issueType) return 'Other Issues'
  
  if (issueType.startsWith('schema_')) return 'Schema Issues'
  if (issueType.startsWith('compliance_')) return 'Compliance Issues'
  if (issueType.startsWith('profiling_')) return 'Data Quality Issues'
  if (issueType.includes('format') || (issueType.includes('type_mismatch') && !issueType.startsWith('mapping_'))) return 'Format Issues'
  if (issueType.startsWith('mapping_')) return 'Mapping Issues'
  if (issueType.startsWith('pattern_')) return 'Pattern Issues'
  if (issueType.startsWith('entity_')) return 'Entity Issues'
  if (issueType.includes('taxonomy')) return 'Taxonomy Issues'
  
  // Default data quality issues
  if (['high_null_percentage', 'duplicates', 'outliers', 'empty_strings'].includes(issueType)) {
    return 'Data Quality Issues'
  }
  
  return 'Other Issues'
}

function getCategoryConfig(category) {
  const configs = {
    'Schema Issues': {
      icon: <AlertTriangle className="w-4 h-4 text-red-400" />,
      bgColor: 'bg-red-500/20',
      textColor: 'text-red-400'
    },
    'Compliance Issues': {
      icon: <AlertTriangle className="w-4 h-4 text-red-400" />,
      bgColor: 'bg-red-500/20',
      textColor: 'text-red-400'
    },
    'Data Quality Issues': {
      icon: <AlertCircle className="w-4 h-4 text-yellow-400" />,
      bgColor: 'bg-yellow-500/20',
      textColor: 'text-yellow-400'
    },
    'Format Issues': {
      icon: <AlertCircle className="w-4 h-4 text-yellow-400" />,
      bgColor: 'bg-yellow-500/20',
      textColor: 'text-yellow-400'
    },
    'Mapping Issues': {
      icon: <AlertCircle className="w-4 h-4 text-orange-400" />,
      bgColor: 'bg-orange-500/20',
      textColor: 'text-orange-400'
    },
    'Pattern Issues': {
      icon: <Info className="w-4 h-4 text-blue-400" />,
      bgColor: 'bg-blue-500/20',
      textColor: 'text-blue-400'
    },
    'Entity Issues': {
      icon: <Info className="w-4 h-4 text-purple-400" />,
      bgColor: 'bg-purple-500/20',
      textColor: 'text-purple-400'
    },
    'Taxonomy Issues': {
      icon: <Info className="w-4 h-4 text-green-400" />,
      bgColor: 'bg-green-500/20',
      textColor: 'text-green-400'
    },
    'Other Issues': {
      icon: <Info className="w-4 h-4 text-gray-400" />,
      bgColor: 'bg-gray-500/20',
      textColor: 'text-gray-400'
    }
  }
  
  return configs[category] || configs['Other Issues']
}

