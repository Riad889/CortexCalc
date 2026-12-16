import axios from 'axios'

export function isApiNotFoundError(error) {
  return axios.isAxiosError(error) && error.response?.status === 404
}

export function getApiErrorMessage(error, fallback) {
  if (axios.isAxiosError(error)) {
    const apiMessage = error.response?.data?.error?.message
    if (typeof apiMessage === 'string' && apiMessage.trim()) {
      return apiMessage
    }

    if (!error.response) {
      return 'Could not reach the backend. Check the connection and try again.'
    }

    return `The backend request failed (${error.response.status}).`
  }

  if (error instanceof Error && error.message) {
    return error.message
  }

  return fallback
}
