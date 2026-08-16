import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { FileText, CheckCircle, Clock, XCircle, Plus } from 'lucide-react';

export default function CustomerDashboard() {
  const [stats, setStats] = useState({ total_claims: 0, pending_claims: 0, approved_claims: 0, rejected_claims: 0 });
  const [claims, setClaims] = useState([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [statsRes, claimsRes] = await Promise.all([
          api.get('/dashboard/stats'),
          api.get('/claims/')
        ]);
        setStats(statsRes.data);
        setClaims(claimsRes.data);
      } catch (error) {
        console.error("Error fetching dashboard data", error);
      }
    };
    fetchData();
  }, []);

  const getStatusBadge = (status) => {
    switch(status) {
      case 'approved': return <span className="px-2 inline-flex text-xs leading-5 font-semibold rounded-full bg-green-100 text-green-800">Approved</span>;
      case 'rejected': return <span className="px-2 inline-flex text-xs leading-5 font-semibold rounded-full bg-red-100 text-red-800">Rejected</span>;
      default: return <span className="px-2 inline-flex text-xs leading-5 font-semibold rounded-full bg-yellow-100 text-yellow-800">Pending</span>;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-gray-900">My Dashboard</h1>
        <Link to="/customer/submit-claim" className="inline-flex items-center px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-brand-600 hover:bg-brand-700">
          <Plus size={16} className="mr-2" />
          File New Claim
        </Link>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { name: 'Total Claims', stat: stats.total_claims, icon: FileText, color: 'text-blue-600', bg: 'bg-blue-100' },
          { name: 'Pending', stat: stats.pending_claims, icon: Clock, color: 'text-yellow-600', bg: 'bg-yellow-100' },
          { name: 'Approved', stat: stats.approved_claims, icon: CheckCircle, color: 'text-green-600', bg: 'bg-green-100' },
          { name: 'Rejected', stat: stats.rejected_claims, icon: XCircle, color: 'text-red-600', bg: 'bg-red-100' },
        ].map((item) => (
          <div key={item.name} className="bg-white overflow-hidden shadow rounded-lg">
            <div className="p-5">
              <div className="flex items-center">
                <div className="flex-shrink-0">
                  <div className={`rounded-md p-3 ${item.bg}`}>
                    <item.icon className={`h-6 w-6 ${item.color}`} aria-hidden="true" />
                  </div>
                </div>
                <div className="ml-5 w-0 flex-1">
                  <dl>
                    <dt className="text-sm font-medium text-gray-500 truncate">{item.name}</dt>
                    <dd className="flex items-baseline">
                      <div className="text-2xl font-semibold text-gray-900">{item.stat}</div>
                    </dd>
                  </dl>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Claims List */}
      <div className="bg-white shadow overflow-hidden sm:rounded-md border border-gray-200">
        <div className="px-4 py-5 border-b border-gray-200 sm:px-6 flex justify-between items-center">
          <h3 className="text-lg leading-6 font-medium text-gray-900">Recent Claims</h3>
        </div>
        <ul className="divide-y divide-gray-200">
          {claims.length === 0 ? (
            <li className="px-4 py-8 text-center text-gray-500">No claims filed yet.</li>
          ) : claims.map((claim) => (
            <li key={claim.id}>
              <Link to={`/claims/${claim.id}`} className="block hover:bg-gray-50 transition-colors">
                <div className="px-4 py-4 sm:px-6">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium text-brand-600 truncate">{claim.claim_number}</p>
                    <div className="ml-2 flex-shrink-0 flex">
                      {getStatusBadge(claim.status)}
                    </div>
                  </div>
                  <div className="mt-2 sm:flex sm:justify-between">
                    <div className="sm:flex">
                      <p className="flex items-center text-sm text-gray-500">
                        {claim.claim_type} - ${claim.estimated_amount.toLocaleString()}
                      </p>
                    </div>
                    <div className="mt-2 flex items-center text-sm text-gray-500 sm:mt-0">
                      <p>Submitted on {new Date(claim.created_at).toLocaleDateString()}</p>
                    </div>
                  </div>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
