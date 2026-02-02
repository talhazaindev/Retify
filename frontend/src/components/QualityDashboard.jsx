import { CheckCircle, XCircle, Award, TrendingUp, Download, RotateCcw, FileText, BarChart3 } from 'lucide-react'

export default function QualityDashboard({ 
  qualityAssessment, 
  metricsComparison, 
  reportsGenerated,
  visualizationData,
  exportFiles,
  unifiedDatasetInfo,
  onDownload,
  onReset 
}) {
  if (!qualityAssessment) {
    return (
      <div className="bg-gray-900/80 border border-gray-800/50 rounded-2xl p-12 text-center">
        <p className="text-gray-400">Quality assessment data not available</p>
      </div>
    )
  }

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

  const dimensions = qualityAssessment.dimension_scores || {}
  const before = metricsComparison?.before || {}
  const after = metricsComparison?.after || {}
  const improvements = metricsComparison?.improvements || {}

  return (
    <div className="space-y-8 animate-fade-in">
      {qualityAssessment.validation_passed ? (
        <div className="relative overflow-hidden bg-gradient-to-br from-emerald-500/20 via-green-500/15 to-teal-500/20 border border-emerald-500/40 rounded-3xl p-8 shadow-2xl shadow-emerald-500/10 backdrop-blur-xl">
          <div className="absolute top-0 right-0 w-64 h-64 bg-emerald-500/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />
          <div className="relative flex items-center gap-4">
            <div className="p-4 bg-emerald-500/20 rounded-2xl border border-emerald-500/40">
              <CheckCircle className="w-10 h-10 text-emerald-400" />
            </div>
            <div>
              <h3 className="text-3xl font-bold text-white mb-1">Validation Passed ✓</h3>
              <p className="text-emerald-300/80 text-lg">Your data meets quality standards</p>
            </div>
          </div>
        </div>
      ) : (
        <div className="relative overflow-hidden bg-gradient-to-br from-yellow-500/20 via-orange-500/15 to-red-500/20 border border-yellow-500/40 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <div className="relative flex items-center gap-4">
            <div className="p-4 bg-yellow-500/20 rounded-2xl border border-yellow-500/40">
              <XCircle className="w-10 h-10 text-yellow-400" />
            </div>
            <div>
              <h3 className="text-3xl font-bold text-white mb-1">Needs Improvement</h3>
              <p className="text-yellow-300/80 text-lg">Quality score below threshold (0.70)</p>
            </div>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <div className={`relative overflow-hidden bg-gradient-to-br ${getGradeColor(qualityAssessment.quality_grade)} bg-opacity-10 border-2 rounded-3xl p-8 shadow-2xl backdrop-blur-xl`}
             style={{ borderColor: 'currentColor' }}>
          <div className="text-center">
            <div className="text-8xl mb-4">{getGradeEmoji(qualityAssessment.quality_grade)}</div>
            <h2 className="text-6xl font-bold text-white mb-2">{qualityAssessment.quality_grade}</h2>
            <p className="text-2xl text-gray-300 mb-4">Quality Grade</p>
            <div className="text-5xl font-bold text-white mb-2">
              {(qualityAssessment.overall_score * 100).toFixed(1)}%
            </div>
            <p className="text-gray-400">Overall Quality Score</p>
          </div>
        </div>

        <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <h3 className="text-2xl font-bold text-white mb-6 flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-orange-500" />
            Quality Dimensions
          </h3>
          <div className="space-y-4">
            {Object.entries(dimensions).map(([dimension, score]) => (
              <div key={dimension}>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-gray-300 capitalize">{dimension}</span>
                  <span className="text-white font-bold">{(score * 100).toFixed(0)}%</span>
                </div>
                <div className="h-3 bg-gray-800 rounded-full overflow-hidden">
                  <div 
                    className={`h-full bg-gradient-to-r ${score >= 0.9 ? 'from-emerald-600 to-green-600' : score >= 0.7 ? 'from-blue-600 to-cyan-600' : 'from-yellow-600 to-orange-600'}`}
                    style={{ width: `${score * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {metricsComparison && (
        <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <h3 className="text-2xl font-bold text-white mb-6">Before vs After Metrics</h3>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <MetricCard
              label="Quality Score"
              before={before.data_quality_score}
              after={after.data_quality_score}
              unit="%"
              improvement={improvements.quality_improvement_percentage}
            />
            <MetricCard
              label="Missing Values"
              before={before.missing_values}
              after={after.missing_values}
              improvement={improvements.missing_reduction_percentage}
              inverse
            />
            <MetricCard
              label="Completeness"
              before={100 - before.missing_percentage}
              after={after.completeness_percentage}
              unit="%"
              improvement={improvements.completeness_improvement}
            />
            <MetricCard
              label="Duplicates"
              before={before.duplicate_rows}
              after={after.duplicate_rows}
              improvement={improvements.duplicate_reduction_percentage}
              inverse
            />
          </div>
        </div>
      )}

      {improvements && (
        <div className="bg-gradient-to-br from-orange-500/20 via-amber-500/15 to-yellow-500/20 border border-orange-500/40 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <h3 className="text-2xl font-bold text-white mb-6 flex items-center gap-2">
            <TrendingUp className="w-6 h-6 text-orange-500" />
            Improvements Achieved
          </h3>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <ImprovementBadge
              label="Quality Improvement"
              value={improvements.quality_improvement_percentage}
              color="text-emerald-400"
            />
            <ImprovementBadge
              label="Missing Reduction"
              value={improvements.missing_reduction_percentage}
              color="text-blue-400"
            />
            <ImprovementBadge
              label="Completeness Gain"
              value={improvements.completeness_improvement}
              color="text-cyan-400"
            />
            <ImprovementBadge
              label="Duplicates Removed"
              value={improvements.duplicate_reduction_percentage}
              color="text-purple-400"
            />
          </div>
          <div className="mt-6 pt-6 border-t border-gray-700/50">
            <div className="grid md:grid-cols-3 gap-4 text-center">
              <div>
                <p className="text-gray-400 text-sm mb-1">Total Fixes Applied</p>
                <p className="text-3xl font-bold text-white">{improvements.total_fixes_applied?.toLocaleString() || 0}</p>
              </div>
              <div>
                <p className="text-gray-400 text-sm mb-1">Datasets Unified</p>
                <p className="text-3xl font-bold text-white">{improvements.datasets_unified || 0}</p>
              </div>
              <div>
                <p className="text-gray-400 text-sm mb-1">Columns Consolidated</p>
                <p className="text-3xl font-bold text-white">{Math.abs(improvements.columns_consolidated || 0)}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {unifiedDatasetInfo && (
        <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <h3 className="text-2xl font-bold text-white mb-6 flex items-center gap-2">
            <Award className="w-6 h-6 text-orange-500" />
            Unified Dataset
          </h3>
          <div className="grid md:grid-cols-4 gap-6">
            <DatasetStat label="Total Rows" value={unifiedDatasetInfo.total_rows?.toLocaleString()} />
            <DatasetStat label="Total Columns" value={unifiedDatasetInfo.total_columns} />
            <DatasetStat label="Common Fields" value={unifiedDatasetInfo.common_fields} />
            <DatasetStat label="Unique Fields" value={unifiedDatasetInfo.unique_fields} />
          </div>
        </div>
      )}

      {(exportFiles?.length > 0 || reportsGenerated?.length > 0) && (
        <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-8 shadow-2xl backdrop-blur-xl">
          <h3 className="text-2xl font-bold text-white mb-6 flex items-center gap-2">
            <Download className="w-6 h-6 text-orange-500" />
            Downloads Available
          </h3>
          
          {exportFiles?.length > 0 && (
            <div className="mb-6">
              <h4 className="text-lg font-semibold text-white mb-3">Unified Dataset Files</h4>
              <div className="grid md:grid-cols-3 gap-4">
                {exportFiles.map((file, idx) => (
                  <DownloadCard
                    key={idx}
                    filename={file.filename}
                    format={file.format}
                    size={file.size_mb}
                    onDownload={() => onDownload && onDownload(file)}
                  />
                ))}
              </div>
            </div>
          )}

          {reportsGenerated?.length > 0 && (
            <div>
              <h4 className="text-lg font-semibold text-white mb-3">Quality Reports</h4>
              <div className="grid md:grid-cols-3 gap-4">
                {reportsGenerated.map((report, idx) => (
                  <DownloadCard
                    key={idx}
                    filename={report.filename}
                    format={report.type}
                    size={(report.size_bytes / 1024).toFixed(1) + ' KB'}
                    onDownload={() => onDownload && onDownload(report)}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="flex justify-center gap-4 pt-4">
        <button
          onClick={onReset}
          className="group px-10 py-4 bg-gradient-to-r from-gray-800 via-gray-700 to-gray-800 hover:from-gray-700 hover:via-gray-600 hover:to-gray-700 rounded-xl font-semibold text-white border border-gray-600/50 transition-all duration-300 hover:scale-105 hover:shadow-2xl flex items-center gap-3"
        >
          <RotateCcw className="w-5 h-5 group-hover:rotate-180 transition-transform duration-500" />
          <span>Process Another Dataset</span>
        </button>
      </div>
    </div>
  )
}

function MetricCard({ label, before, after, unit = '', improvement, inverse = false }) {
  const isImproved = inverse ? improvement > 0 : improvement > 0
  
  return (
    <div className="bg-gray-800/50 rounded-2xl p-6">
      <p className="text-gray-400 text-sm mb-4">{label}</p>
      <div className="space-y-3">
        <div>
          <p className="text-xs text-gray-500 mb-1">Before</p>
          <p className="text-2xl font-bold text-red-400">
            {typeof before === 'number' ? before.toFixed(1) : before}{unit}
          </p>
        </div>
        <div>
          <p className="text-xs text-gray-500 mb-1">After</p>
          <p className="text-2xl font-bold text-emerald-400">
            {typeof after === 'number' ? after.toFixed(1) : after}{unit}
          </p>
        </div>
      </div>
      {improvement !== undefined && (
        <div className={`mt-3 flex items-center gap-2 ${isImproved ? 'text-emerald-400' : 'text-gray-500'}`}>
          {isImproved && <TrendingUp className="w-4 h-4" />}
          <span className="text-sm font-semibold">
            {improvement > 0 ? '+' : ''}{improvement.toFixed(1)}%
          </span>
        </div>
      )}
    </div>
  )
}

function ImprovementBadge({ label, value, color }) {
  return (
    <div className="bg-gray-800/50 rounded-2xl p-6 text-center">
      <p className="text-gray-400 text-sm mb-2">{label}</p>
      <p className={`text-5xl font-bold ${color} mb-2`}>
        {typeof value === 'number' ? value.toFixed(1) : value}%
      </p>
      <div className={`inline-flex items-center gap-1 ${color}`}>
        <TrendingUp className="w-4 h-4" />
        <span className="text-sm font-semibold">Improvement</span>
      </div>
    </div>
  )
}

function DatasetStat({ label, value }) {
  return (
    <div className="bg-gray-800/50 rounded-2xl p-6 text-center">
      <p className="text-gray-400 text-sm mb-2">{label}</p>
      <p className="text-4xl font-bold text-white">{value?.toLocaleString() || 0}</p>
    </div>
  )
}

function DownloadCard({ filename, format, size, onDownload }) {
  const getFormatIcon = (format) => {
    if (format === 'csv') return '📄'
    if (format === 'excel') return '📊'
    if (format === 'json') return '📋'
    if (format === 'summary' || format === 'detailed') return '📝'
    return '📁'
  }

  return (
    <button
      onClick={onDownload}
      className="group bg-gray-800/50 hover:bg-gray-700/50 border border-gray-700 hover:border-orange-500/50 rounded-xl p-4 transition-all text-left"
    >
      <div className="flex items-start gap-3">
        <div className="text-3xl">{getFormatIcon(format)}</div>
        <div className="flex-1 min-w-0">
          <p className="text-white font-semibold text-sm mb-1 truncate">{filename}</p>
          <p className="text-gray-400 text-xs">{format.toUpperCase()} • {size}</p>
        </div>
        <Download className="w-5 h-5 text-gray-400 group-hover:text-orange-500 transition-colors flex-shrink-0" />
      </div>
    </button>
  )
}

