import React, { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../services/api';
import { useAuth } from '../hooks/useAuth';
import { Download, CheckCircle, XCircle, AlertTriangle, FileText, Brain, Image as ImageIcon } from 'lucide-react';

/**
 * Renders an image that requires a Bearer token to load.
 * Fetches the image via axios (which injects the token), then creates a blob URL.
 */
function ImageWithAuth({ src, alt }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let objectUrl = null;
    api.get(src.replace(api.defaults.baseURL, ''), { responseType: 'blob' })
      .then(res => {
        objectUrl = URL.createObjectURL(res.data);
        setBlobUrl(objectUrl);
      })
      .catch(() => setError(true));
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [src]);

  if (error) return (
    <div className="flex items-center justify-center h-24 bg-gray-100 text-gray-400">
      <ImageIcon size={24} />
    </div>
  );
  if (!blobUrl) return (
    <div className="flex items-center justify-center h-24 bg-gray-100 animate-pulse" />
  );
  return <img src={blobUrl} alt={alt} className="w-full h-24 object-cover" />;
}

export default function ClaimDetails() {
  const { id } = useParams();
  const [claim, setClaim] = useState(null);
  const { user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    let timer = null;
    const fetchClaim = async () => {
      try {
        const res = await api.get(`/claims/${id}`);
        setClaim(res.data);
        const status = res.data.ai_status;
        if (status === 'pending' || status === 'processing') {
          timer = setTimeout(fetchClaim, 2000);
        }
      } catch (error) {
        console.error("Error fetching claim details", error);
      }
    };
    fetchClaim();
    return () => { if (timer) clearTimeout(timer); };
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

          {/* Attached Documents / Proof Images */}
          <div className="bg-white shadow overflow-hidden sm:rounded-lg border border-gray-200">
            <div className="px-4 py-5 sm:px-6 flex items-center gap-2">
              <FileText className="text-gray-400" size={20}/>
              <h3 className="text-lg leading-6 font-medium text-gray-900">Attached Documents</h3>
            </div>
            <div className="border-t border-gray-200 px-4 py-5">
              {claim.documents && claim.documents.length > 0 ? (
                <div className="space-y-4">
                  {/* Image thumbnails grid */}
                  {claim.documents.some(doc => /\.(jpg|jpeg|png|webp|gif)$/i.test(doc.file_name)) && (
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Proof Images</p>
                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                        {claim.documents
                          .filter(doc => /\.(jpg|jpeg|png|webp|gif)$/i.test(doc.file_name))
                          .map(doc => (
                            <button
                              key={doc.id}
                              type="button"
                              title={`View ${doc.file_name}`}
                              onClick={() => {
                                api.get(`/claims/${claim.id}/documents/${doc.id}/image`, { responseType: 'blob' })
                                  .then(res => {
                                    const url = URL.createObjectURL(res.data);
                                    window.open(url, '_blank');
                                  })
                                  .catch(() => alert('Could not load image'));
                              }}
                              className="block w-full rounded-lg overflow-hidden border border-gray-200 hover:border-indigo-400 hover:shadow-md transition-all group text-left cursor-pointer"
                            >
                              <ImageWithAuth
                                src={`${api.defaults.baseURL}/claims/${claim.id}/documents/${doc.id}/image`}
                                alt={doc.file_name}
                              />
                              <p className="text-xs text-gray-500 truncate px-2 py-1 bg-gray-50 group-hover:bg-indigo-50">{doc.file_name}</p>
                            </button>
                          ))}
                      </div>
                    </div>
                  )}

                  {/* Non-image files list */}
                  {claim.documents.some(doc => !/\.(jpg|jpeg|png|webp|gif)$/i.test(doc.file_name)) && (
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Other Files</p>
                      <ul className="border border-gray-200 rounded-md divide-y divide-gray-200">
                        {claim.documents
                          .filter(doc => !/\.(jpg|jpeg|png|webp|gif)$/i.test(doc.file_name))
                          .map(doc => (
                            <li key={doc.id} className="pl-3 pr-4 py-3 flex items-center text-sm">
                              <FileText size={16} className="text-gray-400 mr-2 shrink-0" />
                              <span className="flex-1 truncate">{doc.file_name}</span>
                            </li>
                          ))}
                      </ul>
                    </div>
                  )}
                </div>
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
              {!claim.ai_status || claim.ai_status === 'pending' || claim.ai_status === 'processing' ? (
                <div className="text-sm text-indigo-600 italic animate-pulse">
                  {claim.ai_status === 'processing' ? 'AI analysis in progress...' : 'AI analysis pending...'}
                </div>
              ) : claim.ai_status === 'failed' ? (
                <div className="text-sm text-red-600 bg-red-50 p-3 rounded border border-red-200">
                  <p className="font-semibold">AI analysis failed</p>
                  <p className="text-xs mt-1">{claim.ai_error || 'An error occurred during analysis.'}</p>
                </div>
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
                    <p className="mt-1 text-sm font-medium p-3 bg-indigo-600 text-white rounded shadow-sm">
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
