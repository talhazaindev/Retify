import { TrendingUp, TrendingDown, CheckCircle, XCircle, AlertCircle, BarChart3, RotateCcw, Sparkles, Zap, ArrowRight, Download } from 'lucide-react'

export default function ResultsComparison({ stats, onReset, onDownload }) {
  // Handle null/undefined stats gracefully
  if (!stats) {
    return (
      <div className="bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-gray-700/50 rounded-3xl p-12 text-center backdrop-blur-xl shadow-2xl">
        <p className="text-gray-400 mb-6">Processing statistics are not available.</p>
        <button
          onClick={onReset}
          className="px-8 py-4 bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-700 hover:to-amber-700 rounded-xl font-semibold text-white transition-all duration-300 hover:scale-105 shadow-lg shadow-orange-600/30"
        >
          Process Another Dataset
        </button>
      </div>
    )
  }

  const calculateImprovement = (before, after) => {
    if (before === 0) return after === 0 ? 0 : 100
    const improvement = ((before - after) / before) * 100
    return Math.round(Math.max(0, Math.min(100, improvement)))
  }

  const errorImprovement = calculateImprovement(stats.before?.errors || 0, stats.after?.errors || 0)
  const missingImprovement = calculateImprovement(stats.before?.missingValues || 0, stats.after?.missingValues || 0)
  const duplicateImprovement = calculateImprovement(stats.before?.duplicates || 0, stats.after?.duplicates || 0)
  
  const beforeInvalid = (stats.before?.totalRows || 0) - (stats.before?.validRows || 0)
  const afterInvalid = (stats.after?.totalRows || 0) - (stats.after?.validRows || 0)
  const validityImprovement = calculateImprovement(beforeInvalid, afterInvalid)

  const beforeQuality = stats.before?.totalRows > 0 ? Math.round(((stats.before?.validRows || 0) / stats.before.totalRows) * 100) : 0
  const afterQuality = stats.after?.totalRows > 0 ? Math.round(((stats.after?.validRows || 0) / stats.after.totalRows) * 100) : 0
  const qualityImprovement = afterQuality - beforeQuality

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Success Banner */}
      <div className="relative overflow-hidden bg-gradient-to-br from-emerald-500/20 via-green-500/15 to-teal-500/20 border border-emerald-500/40 rounded-3xl p-8 shadow-2xl shadow-emerald-500/10 backdrop-blur-xl">
        <div className="absolute top-0 right-0 w-64 h-64 bg-emerald-500/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />
        <div className="relative flex items-center gap-4 mb-6">
          <div className="p-3 bg-emerald-500/20 rounded-2xl border border-emerald-500/40 backdrop-blur-sm">
            <CheckCircle className="w-8 h-8 text-emerald-400" />
          </div>
          <div>
            <h3 className="text-3xl font-bold text-white mb-1">Processing Complete</h3>
            <p className="text-emerald-300/80 text-lg">Your data has been successfully transformed and optimized</p>
          </div>
        </div>

        <div className="relative grid md:grid-cols-4 gap-4">
          <ImprovementBadge
            label="Errors Fixed"
            value={stats.improvements?.errorsFixed || 0}
            improvement={errorImprovement}
            icon={<Zap className="w-5 h-5" />}
            positive={true}
          />
          <ImprovementBadge
            label="Missing Filled"
            value={stats.improvements?.missingFilled || 0}
            improvement={missingImprovement}
            icon={<Sparkles className="w-5 h-5" />}
            positive={stats.improvements?.missingFilled >= 0}
          />
          <ImprovementBadge
            label="Duplicates Removed"
            value={stats.improvements?.duplicatesRemoved || 0}
            improvement={duplicateImprovement}
            icon={<CheckCircle className="w-5 h-5" />}
            positive={true}
          />
          <ImprovementBadge
            label="Fields Standardized"
            value={stats.improvements?.fieldsStandardized || 0}
            improvement={stats.improvements?.fieldsStandardized > 0 ? 100 : 0}
            icon={<BarChart3 className="w-5 h-5" />}
            positive={true}
          />
        </div>
      </div>

      {/* Before/After Comparison */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="group relative bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-red-500/30 rounded-3xl p-8 shadow-2xl backdrop-blur-xl hover:border-red-500/50 transition-all duration-300">
          <div className="absolute inset-0 bg-gradient-to-br from-red-500/5 to-transparent rounded-3xl opacity-0 group-hover:opacity-100 transition-opacity" />
          <div className="relative flex items-center gap-4 mb-8">
            <div className="p-3 bg-red-500/20 rounded-2xl border border-red-500/40 backdrop-blur-sm">
              <XCircle className="w-7 h-7 text-red-400" />
            </div>
            <div>
              <h4 className="text-2xl font-bold text-white">Before Processing</h4>
              <p className="text-sm text-gray-400 mt-1">Original data state</p>
            </div>
          </div>

          <div className="relative space-y-5">
            <StatRow
              label="Total Rows"
              value={(stats.before?.totalRows || 0).toLocaleString()}
              color="text-gray-300"
              icon="📊"
            />
            <StatRow
              label="Valid Rows"
              value={(stats.before?.validRows || 0).toLocaleString()}
              color="text-orange-400"
              percentage={beforeQuality}
              icon="✅"
            />
            <StatRow
              label="Errors"
              value={(stats.before?.errors || 0).toLocaleString()}
              color="text-red-400"
              icon="⚠️"
            />
            <StatRow
              label="Missing Values"
              value={(stats.before?.missingValues || 0).toLocaleString()}
              color="text-yellow-400"
              icon="🔍"
            />
            <StatRow
              label="Duplicates"
              value={(stats.before?.duplicates || 0).toLocaleString()}
              color="text-purple-400"
              icon="📋"
            />
          </div>

          <div className="mt-8 pt-6 border-t border-gray-700/50">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <AlertCircle className="w-5 h-5 text-orange-400" />
                <span className="text-sm text-gray-400">Data quality</span>
              </div>
              <span className="text-2xl font-bold text-orange-400">
                {beforeQuality}%
              </span>
            </div>
          </div>
        </div>

        <div className="group relative bg-gradient-to-br from-gray-900/90 to-gray-800/90 border border-emerald-500/30 rounded-3xl p-8 shadow-2xl backdrop-blur-xl hover:border-emerald-500/50 transition-all duration-300">
          <div className="absolute inset-0 bg-gradient-to-br from-emerald-500/5 to-transparent rounded-3xl opacity-0 group-hover:opacity-100 transition-opacity" />
          <div className="relative flex items-center gap-4 mb-8">
            <div className="p-3 bg-emerald-500/20 rounded-2xl border border-emerald-500/40 backdrop-blur-sm">
              <CheckCircle className="w-7 h-7 text-emerald-400" />
            </div>
            <div>
              <h4 className="text-2xl font-bold text-white">After Processing</h4>
              <p className="text-sm text-gray-400 mt-1">Optimized data state</p>
            </div>
          </div>

          <div className="relative space-y-5">
            <StatRow
              label="Total Rows"
              value={(stats.after?.totalRows || 0).toLocaleString()}
              color="text-gray-300"
              icon="📊"
            />
            <StatRow
              label="Valid Rows"
              value={(stats.after?.validRows || 0).toLocaleString()}
              color="text-emerald-400"
              percentage={afterQuality}
              icon="✅"
            />
            <StatRow
              label="Errors"
              value={(stats.after?.errors || 0).toLocaleString()}
              color="text-emerald-400"
              icon="✅"
            />
            <StatRow
              label="Missing Values"
              value={(stats.after?.missingValues || 0).toLocaleString()}
              color="text-emerald-400"
              icon="✅"
            />
            <StatRow
              label="Duplicates"
              value={(stats.after?.duplicates || 0).toLocaleString()}
              color="text-emerald-400"
              icon="✅"
            />
          </div>

          <div className="mt-8 pt-6 border-t border-gray-700/50">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <CheckCircle className="w-5 h-5 text-emerald-400" />
                <span className="text-sm text-gray-400">Data quality</span>
              </div>
              <span className="text-2xl font-bold text-emerald-400">
                {afterQuality}%
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Overall Improvement */}
      <div className="relative overflow-hidden bg-gradient-to-br from-orange-500/20 via-amber-500/15 to-yellow-500/20 border border-orange-500/40 rounded-3xl p-8 shadow-2xl shadow-orange-500/10 backdrop-blur-xl">
        <div className="absolute top-0 right-0 w-64 h-64 bg-orange-500/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />
        <div className="relative flex items-center gap-4 mb-8">
          <div className="p-3 bg-orange-500/20 rounded-2xl border border-orange-500/40 backdrop-blur-sm">
            <BarChart3 className="w-7 h-7 text-orange-400" />
          </div>
          <div>
            <h4 className="text-2xl font-bold text-white">Overall Improvement</h4>
            <p className="text-sm text-orange-300/70 mt-1">Key metrics and performance gains</p>
          </div>
        </div>

        <div className="relative grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <MetricCard
            label="Data Validity"
            improvement={validityImprovement}
            description="Rows meeting quality standards"
            icon={<TrendingUp className="w-6 h-6" />}
          />
          <MetricCard
            label="Error Rate"
            improvement={errorImprovement}
            description="Critical issues resolved"
            icon={<Zap className="w-6 h-6" />}
          />
          <MetricCard
            label="Completeness"
            improvement={missingImprovement}
            description="Missing data handled"
            icon={<Sparkles className="w-6 h-6" />}
          />
          <MetricCard
            label="Uniqueness"
            improvement={duplicateImprovement}
            description="Duplicate records removed"
            icon={<CheckCircle className="w-6 h-6" />}
          />
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex justify-center gap-4 pt-4">
        {onDownload && (
          <button
            onClick={onDownload}
            className="group px-10 py-4 bg-gradient-to-r from-indigo-600 via-indigo-500 to-indigo-600 hover:from-indigo-700 hover:via-indigo-600 hover:to-indigo-700 rounded-xl font-semibold text-white border border-indigo-500/50 transition-all duration-300 hover:scale-105 hover:shadow-2xl hover:shadow-indigo-900/50 flex items-center gap-3"
          >
            <Download className="w-5 h-5 group-hover:scale-110 transition-transform" />
            <span>Download Cleaned CSV</span>
            <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
          </button>
        )}
        <button
          onClick={onReset}
          className="group px-10 py-4 bg-gradient-to-r from-gray-800 via-gray-700 to-gray-800 hover:from-gray-700 hover:via-gray-600 hover:to-gray-700 rounded-xl font-semibold text-white border border-gray-600/50 transition-all duration-300 hover:scale-105 hover:shadow-2xl hover:shadow-gray-900/50 flex items-center gap-3"
        >
          <RotateCcw className="w-5 h-5 group-hover:rotate-180 transition-transform duration-500" />
          <span>Process Another Dataset</span>
          <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
        </button>
      </div>
    </div>
  )
}

function ImprovementBadge({ label, value, improvement, icon, positive }) {
  const isPositive = positive && improvement > 0
  const isNegative = !positive && improvement < 0
  
  return (
    <div className="group relative bg-gradient-to-br from-gray-800/80 to-gray-900/80 border border-gray-700/50 rounded-2xl p-5 hover:border-orange-500/50 transition-all duration-300 backdrop-blur-sm hover:shadow-lg hover:shadow-orange-500/10">
      <div className="flex items-center justify-between mb-3">
        <p className="text-xs font-medium text-gray-400 uppercase tracking-wider">{label}</p>
        <div className={`p-1.5 rounded-lg ${isPositive ? 'bg-emerald-500/20 text-emerald-400' : isNegative ? 'bg-red-500/20 text-red-400' : 'bg-gray-700/50 text-gray-400'}`}>
          {icon}
        </div>
      </div>
      <p className="text-3xl font-bold text-white mb-2">{value.toLocaleString()}</p>
      <div className={`flex items-center gap-1.5 ${isPositive ? 'text-emerald-400' : isNegative ? 'text-red-400' : 'text-gray-500'}`}>
        {isPositive ? (
          <TrendingUp className="w-4 h-4" />
        ) : isNegative ? (
          <TrendingDown className="w-4 h-4" />
        ) : null}
        <span className="text-sm font-semibold">{Math.abs(improvement)}%</span>
      </div>
    </div>
  )
}

function StatRow({ label, value, color, percentage, icon }) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-gray-700/30 last:border-0 group/item hover:bg-gray-800/30 rounded-lg px-2 -mx-2 transition-colors">
      <div className="flex items-center gap-3">
        <span className="text-lg">{icon}</span>
        <span className="text-gray-400 font-medium">{label}</span>
      </div>
      <div className="flex items-center gap-3">
        <span className={`font-bold text-lg ${color}`}>{value}</span>
        {percentage !== undefined && (
          <span className={`text-sm font-semibold px-2 py-0.5 rounded-md ${color.includes('emerald') ? 'bg-emerald-500/20 text-emerald-400' : color.includes('orange') || color.includes('yellow') ? 'bg-orange-500/20 text-orange-400' : 'bg-gray-700/50 text-gray-400'}`}>
            {percentage}%
          </span>
        )}
      </div>
    </div>
  )
}

function MetricCard({ label, improvement, description, icon }) {
  const isHigh = improvement >= 50
  const isMedium = improvement >= 25 && improvement < 50
  const isLow = improvement < 25
  
  const colorClass = isHigh ? 'text-emerald-400' : isMedium ? 'text-orange-400' : 'text-yellow-400'
  const bgClass = isHigh ? 'bg-emerald-500/10 border-emerald-500/30' : isMedium ? 'bg-orange-500/10 border-orange-500/30' : 'bg-yellow-500/10 border-yellow-500/30'
  
  return (
    <div className={`group relative bg-gradient-to-br from-gray-800/60 to-gray-900/60 border ${bgClass} rounded-2xl p-6 text-center hover:scale-105 transition-all duration-300 backdrop-blur-sm hover:shadow-lg`}>
      <div className={`inline-flex p-3 rounded-xl ${bgClass} mb-4 group-hover:scale-110 transition-transform`}>
        <div className={colorClass}>
          {icon}
        </div>
      </div>
      <div className={`text-5xl font-bold ${colorClass} mb-2`}>
        {improvement}%
      </div>
      <div className="text-white font-semibold mb-1 text-lg">{label}</div>
      <div className="text-sm text-gray-400 leading-relaxed">{description}</div>
    </div>
  )
}
