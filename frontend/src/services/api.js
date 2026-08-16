import axios from 'react'; // React is imported just in case, but axios is default

// The problem above is wrong import, I'll fix it in the code
import _axios from 'axios';

const api = _axios.create({
  baseURL: 'http://localhost:8000/api',
});

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

export default api;
