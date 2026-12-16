import axios from 'axios'

const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()

export const apiClient = axios.create({
  baseURL: import.meta.env.DEV
    ? ''
    : (configuredBaseUrl || 'http://localhost:8000').replace(/\/+$/, ''),
  timeout: 15_000,
  headers: {
    Accept: 'application/json',
  },
})
