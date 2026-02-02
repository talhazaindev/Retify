import { useState } from 'react'
import { CheckCircle, XCircle } from 'lucide-react'

function SchemaReview() {
  const [schemas, setSchemas] = useState([])

  // Mock data - in production, fetch from API
  const mockSchema = {
    job_id: 1,
    detected_fields: [
      {
        source_field: 'sku',
        canonical_field: 'sku',
        data_type: 'string',
        confidence: 0.95,
        description: 'Product SKU',
      },
      {
        source_field: 'product_name',
        canonical_field: 'product_name',
        data_type: 'string',
        confidence: 0.92,
        description: 'Product name',
      },
    ],
  }

  return (
    <div className="max-w-6xl">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">Schema Review</h1>

      <div className="bg-white rounded-xl shadow-lg p-6">
        <div className="mb-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-2">
            Detected Schema for Job #{mockSchema.job_id}
          </h2>
          <p className="text-gray-600">
            Review and approve the detected field mappings. You can override any field mapping.
          </p>
        </div>

        <div className="space-y-4">
          {mockSchema.detected_fields.map((field, index) => (
            <div
              key={index}
              className="border border-gray-200 rounded-lg p-4 hover:bg-gray-50 transition-colors"
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center space-x-3">
                  <span className="font-medium text-gray-900">{field.source_field}</span>
                  <span className="text-gray-400">→</span>
                  <span className="font-semibold text-indigo-600">{field.canonical_field}</span>
                </div>
                <div className="flex items-center space-x-2">
                  {field.confidence > 0.9 ? (
                    <CheckCircle className="w-5 h-5 text-green-500" />
                  ) : (
                    <XCircle className="w-5 h-5 text-yellow-500" />
                  )}
                  <span className="text-sm text-gray-600">
                    {(field.confidence * 100).toFixed(0)}% confidence
                  </span>
                </div>
              </div>
              <div className="text-sm text-gray-600">
                <span className="font-medium">Type:</span> {field.data_type} |{' '}
                <span className="font-medium">Description:</span> {field.description}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-6 flex space-x-4">
          <button className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors font-semibold">
            Approve Schema
          </button>
          <button className="px-6 py-3 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-semibold">
            Edit Mappings
          </button>
        </div>
      </div>
    </div>
  )
}

export default SchemaReview

