import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { Chart as ChartJS, ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title } from 'chart.js';
import { Pie, Bar } from 'react-chartjs-2';

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement, Title);

export default function ManagerDashboard() {
  const [stats, setStats] = useState(null);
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
  
  const getRiskBadge = (risk) => {
    if (!risk) return <span className="text-gray-500">Processing...</span>;
    switch(risk.toLowerCase()) {
      case 'low': return <span className="px-2 py-1 text-xs font-semibold rounded bg-green-100 text-green-800">Low Risk</span>;
      case 'medium': return <span className="px-2 py-1 text-xs font-semibold rounded bg-yellow-100 text-yellow-800">Medium Risk</span>;
      case 'high': return <span className="px-2 py-1 text-xs font-semibold rounded bg-red-100 text-red-800">High Risk</span>;
      default: return <span>{risk}</span>;
    }
  };

  if (!stats) return <div>Loading dashboard...</div>;

  const pieData = {
    labels: ['Approved', 'Rejected', 'Pending'],
    datasets: [
      {
        data: [stats.approved_claims, stats.rejected_claims, stats.pending_claims],
        backgroundColor: ['#10B981', '#EF4444', '#F59E0B'],
        borderWidth: 1,
      },
    ],
  };

  const riskData = {
    labels: ['High', 'Medium', 'Low'],
    datasets: [
      {
        label: 'Risk Distribution',
        data: [stats.risk_distribution?.High || 0, stats.risk_distribution?.Medium || 0, stats.risk_distribution?.Low || 0],
        backgroundColor: ['#EF4444', '#F59E0B', '#10B981'],
      },
    ],
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Manager Dashboard</h1>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { name: 'Total Claims', stat: stats.total_claims },
          { name: 'Pending Review', stat: stats.pending_claims },
          { name: 'Approved', stat: stats.approved_claims },
          { name: 'Rejected', stat: stats.rejected_claims },
        ].map((item) => (
          <div key={item.name} className="bg-white overflow-hidden shadow rounded-lg border border-gray-100">
            <div className="p-5">
              <dt className="text-sm font-medium text-gray-500 truncate">{item.name}</dt>
              <dd className="mt-1 text-3xl font-semibold text-gray-900">{item.stat}</dd>
            </div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="bg-white p-6 shadow rounded-lg border border-gray-100">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Claims by Status</h3>
          <div className="h-64 flex justify-center">
            <Pie data={pieData} options={{ maintainAspectRatio: false }} />
          </div>
        </div>
        <div className="bg-white p-6 shadow rounded-lg border border-gray-100">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Risk Distribution (AI Generated)</h3>
          <div className="h-64 flex justify-center">
            <Bar data={riskData} options={{ maintainAspectRatio: false }} />
          </div>
        </div>
      </div>

      {/* Claims Table */}
      <div className="bg-white shadow overflow-hidden sm:rounded-lg border border-gray-200">
        <div className="px-4 py-5 border-b border-gray-200 sm:px-6">
          <h3 className="text-lg leading-6 font-medium text-gray-900">All Claims</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Claim Number</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Type</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Risk Score</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Date</th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Action</th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {claims.map((claim) => (
                <tr key={claim.id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-brand-600">
                    <Link to={`/claims/${claim.id}`}>{claim.claim_number}</Link>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{claim.claim_type}</td>
                  <td className="px-6 py-4 whitespace-nowrap">{getStatusBadge(claim.status)}</td>
                  <td className="px-6 py-4 whitespace-nowrap">{getRiskBadge(claim.risk_score)}</td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{new Date(claim.created_at).toLocaleDateString()}</td>
                  <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                    <Link to={`/claims/${claim.id}`} className="text-brand-600 hover:text-brand-900 bg-brand-50 px-3 py-1 rounded-md">Review</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
