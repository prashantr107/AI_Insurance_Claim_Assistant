import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Download, CheckCircle, XCircle, AlertTriangle, FileText, Brain } from 'lucide-react';

export default function ClaimDetails() {
  const { id } = useParams();
  const [claim, setClaim] = useState(null);
  const { user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const fetchClaim = async () => {
      try {
        const res = await api.get(`/claims/${id}`);
        setClaim(res.data);
      } catch (error) {
        console.error("Error fetching claim details", error);
      }
    };
    fetchClaim();
  }, [id]);

  const handleApprove = async () => {
    try {
      await api.put(`/claims/${id}/approve`);
      setClaim({ ...claim, status: 'approved' });
    } catch (error) {
      alert("Failed to approve claim");
    }
  };

  const handleReject = async () => {
    try {
      await api.put(`/claims/${id}/reject`);
      setClaim({ ...claim, status: 'rejected' });
    } catch (error) {
      alert("Failed to reject claim");
    }
  };

  const handleDownloadPDF = async () => {
    try {
      const response = await api.get(`/claims/${id}/report`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `claim_${claim.claim_number}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      alert("Failed to download PDF report");
    }
  };

  if (!claim) return <div className="flex justify-center p-12">Loading...</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex justify-between items-center bg-white p-6 rounded-lg shadow-sm border border-gray-200">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-3">
            Claim {claim.claim_number}
            <span className={`px-3 py-1 text-sm font-semibold rounded-full ${
              claim.status === 'approved' ? 'bg-green-100 text-green-800' :
              claim.status === 'rejected' ? 'bg-red-100 text-red-800' :
              'bg-yellow-100 text-yellow-800'
            }`}>
              {claim.status.toUpperCase()}
            </span>
          </h1>
          <p className="text-sm text-gray-500 mt-1">Submitted on {new Date(claim.created_at).toLocaleString()}</p>
        </div>
        
        <button onClick={handleDownloadPDF} className="inline-flex items-center px-4 py-2 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50">
          <Download size={16} className="mr-2" /> Download PDF Report
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left Column: Claim Details */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white shadow overflow-hidden sm:rounded-lg border border-gray-200">
            <div className="px-4 py-5 sm:px-6">
              <h3 className="text-lg leading-6 font-medium text-gray-900">Incident Details</h3>
            </div>
            <div className="border-t border-gray-200 px-4 py-5 sm:p-0">
              <dl className="sm:divide-y sm:divide-gray-200">
                <div className="py-4 sm:py-5 sm:grid sm:grid-cols-3 sm:gap-4 sm:px-6">
                  <dt className="text-sm font-medium text-gray-500">Type</dt>
                  <dd className="mt-1 text-sm text-gray-900 sm:mt-0 sm:col-span-2">{claim.claim_type}</dd>
                </div>
                <div className="py-4 sm:py-5 sm:grid sm:grid-cols-3 sm:gap-4 sm:px-6">
                  <dt className="text-sm font-medium text-gray-500">Date</dt>
                  <dd className="mt-1 text-sm text-gray-900 sm:mt-0 sm:col-span-2">{claim.incident_date}</dd>
                </div>
                <div className="py-4 sm:py-5 sm:grid sm:grid-cols-3 sm:gap-4 sm:px-6">
                  <dt className="text-sm font-medium text-gray-500">Location</dt>
                  <dd className="mt-1 text-sm text-gray-900 sm:mt-0 sm:col-span-2">{claim.location}</dd>
                </div>
                <div className="py-4 sm:py-5 sm:grid sm:grid-cols-3 sm:gap-4 sm:px-6">
                  <dt className="text-sm font-medium text-gray-500">Estimated Amount</dt>
                  <dd className="mt-1 text-sm font-bold text-gray-900 sm:mt-0 sm:col-span-2">${claim.estimated_amount.toLocaleString()}</dd>
                </div>
                <div className="py-4 sm:py-5 sm:grid sm:grid-cols-3 sm:gap-4 sm:px-6">
                  <dt className="text-sm font-medium text-gray-500">Description</dt>
                  <dd className="mt-1 text-sm text-gray-900 sm:mt-0 sm:col-span-2 whitespace-pre-wrap">{claim.description}</dd>
                </div>
              </dl>
            </div>
          </div>

          {/* Attached Documents */}
          <div className="bg-white shadow overflow-hidden sm:rounded-lg border border-gray-200">
            <div className="px-4 py-5 sm:px-6 flex items-center gap-2">
              <FileText className="text-gray-400" size={20}/>
              <h3 className="text-lg leading-6 font-medium text-gray-900">Attached Documents</h3>
            </div>
            <div className="border-t border-gray-200 px-4 py-5">
              {claim.documents && claim.documents.length > 0 ? (
                <ul className="border border-gray-200 rounded-md divide-y divide-gray-200">
                  {claim.documents.map(doc => (
                    <li key={doc.id} className="pl-3 pr-4 py-3 flex items-center justify-between text-sm">
                      <div className="w-0 flex-1 flex items-center">
                        <span className="ml-2 flex-1 w-0 truncate">{doc.file_name}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-gray-500">No documents attached.</p>
              )}
            </div>
          </div>
        </div>

        {/* Right Column: AI Analysis & Actions */}
        <div className="space-y-6">
          <div className="bg-gradient-to-br from-indigo-50 to-blue-50 shadow sm:rounded-lg border border-indigo-100 relative overflow-hidden">
            <div className="absolute top-0 right-0 p-4 opacity-10 text-indigo-600">
              <Brain size={100} />
            </div>
            <div className="px-4 py-5 sm:px-6 relative z-10">
              <h3 className="text-lg leading-6 font-medium text-indigo-900 flex items-center gap-2">
                <Brain size={20} className="text-indigo-600"/>
                AI Analysis Report
              </h3>
            </div>
            <div className="border-t border-indigo-100 px-4 py-5 relative z-10 space-y-4">
              {!claim.ai_summary ? (
                 <div className="text-sm text-indigo-600 italic">Analysis in progress or not available.</div>
              ) : (
                <>
                  <div>
                    <h4 className="text-xs font-semibold text-indigo-500 uppercase tracking-wider">Risk Score</h4>
                    <div className="mt-1">
                      <span className={`px-2 py-1 text-sm font-bold rounded ${
                        claim.risk_score === 'High' ? 'bg-red-100 text-red-800' :
                        claim.risk_score === 'Medium' ? 'bg-yellow-100 text-yellow-800' :
                        'bg-green-100 text-green-800'
                      }`}>
                        {claim.risk_score}
                      </span>
                    </div>
                  </div>
                  
                  <div>
                    <h4 className="text-xs font-semibold text-indigo-500 uppercase tracking-wider">Suggested Category</h4>
                    <p className="mt-1 text-sm text-gray-900 font-medium">{claim.ai_category}</p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-indigo-500 uppercase tracking-wider">Summary</h4>
                    <p className="mt-1 text-sm text-gray-800 bg-white bg-opacity-60 p-3 rounded border border-indigo-50">{claim.ai_summary}</p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-indigo-500 uppercase tracking-wider">Missing Information</h4>
                    <p className="mt-1 text-sm text-gray-800 flex items-start gap-2">
                      <AlertTriangle size={16} className="text-amber-500 shrink-0 mt-0.5" />
                      {claim.missing_information}
                    </p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-indigo-500 uppercase tracking-wider">Recommendation</h4>
                    <p className="mt-1 text-sm text-gray-900 font-medium p-3 bg-indigo-600 text-white rounded shadow-sm">
                      {claim.manager_recommendation}
                    </p>
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Manager Actions */}
          {user?.role === 'manager' && claim.status === 'pending' && (
            <div className="bg-white shadow sm:rounded-lg border border-gray-200">
              <div className="px-4 py-5 sm:px-6">
                <h3 className="text-lg leading-6 font-medium text-gray-900">Manager Actions</h3>
              </div>
              <div className="border-t border-gray-200 px-4 py-5 flex flex-col gap-3">
                <button 
                  onClick={handleApprove}
                  className="w-full flex justify-center items-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-green-600 hover:bg-green-700"
                >
                  <CheckCircle size={18} className="mr-2" /> Approve Claim
                </button>
                <button 
                  onClick={handleReject}
                  className="w-full flex justify-center items-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-red-600 hover:bg-red-700"
                >
                  <XCircle size={18} className="mr-2" /> Reject Claim
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
