import { useState } from 'react'
import { Send, MessageSquare, Database } from 'lucide-react'
import axios from 'axios'

function InsightsChat() {
  const [question, setQuestion] = useState('')
  const [insights, setInsights] = useState([])
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!question.trim()) return

    setLoading(true)
    try {
      const response = await axios.post('/api/insights', {
        question: question,
      })

      setInsights([
        ...insights,
        {
          question,
          ...response.data,
        },
      ])
      setQuestion('')
    } catch (error) {
      console.error('Failed to generate insight:', error)
      alert('Failed to generate insight. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-4xl">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">NLP Insights</h1>

      <div className="bg-white rounded-xl shadow-lg p-6 mb-6">
        <form onSubmit={handleSubmit} className="flex space-x-4">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about your data... (e.g., 'Top products last week?')"
            className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors disabled:opacity-50 flex items-center space-x-2"
          >
            <Send className="w-5 h-5" />
            <span>Ask</span>
          </button>
        </form>
      </div>

      {/* Insights List */}
      <div className="space-y-4">
        {insights.map((insight, index) => (
          <div key={index} className="bg-white rounded-xl shadow-lg p-6">
            <div className="flex items-start space-x-3 mb-4">
              <MessageSquare className="w-6 h-6 text-indigo-600 mt-1" />
              <div className="flex-1">
                <h3 className="font-semibold text-gray-900 mb-2">{insight.question}</h3>
                <p className="text-gray-700 mb-4">{insight.narration}</p>

                {/* SQL Query */}
                <div className="bg-gray-50 rounded-lg p-4 mb-4">
                  <div className="flex items-center space-x-2 mb-2">
                    <Database className="w-4 h-4 text-gray-600" />
                    <span className="text-sm font-medium text-gray-700">Generated SQL:</span>
                  </div>
                  <code className="text-sm text-gray-800 block whitespace-pre-wrap">
                    {insight.sql_query.query}
                  </code>
                </div>

                {/* Results Table */}
                {insight.results && insight.results.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-gray-200">
                      <thead className="bg-gray-50">
                        <tr>
                          {Object.keys(insight.results[0]).map((key) => (
                            <th
                              key={key}
                              className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase"
                            >
                              {key}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="bg-white divide-y divide-gray-200">
                        {insight.results.slice(0, 10).map((row, i) => (
                          <tr key={i}>
                            {Object.values(row).map((value, j) => (
                              <td key={j} className="px-4 py-2 text-sm text-gray-900">
                                {String(value)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {insight.results.length > 10 && (
                      <p className="text-sm text-gray-500 mt-2 text-center">
                        Showing 10 of {insight.results.length} results
                      </p>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      {insights.length === 0 && (
        <div className="text-center py-12 text-gray-500">
          <MessageSquare className="w-16 h-16 mx-auto mb-4 text-gray-400" />
          <p>Ask a question to get started with NLP insights</p>
        </div>
      )}
    </div>
  )
}

export default InsightsChat

