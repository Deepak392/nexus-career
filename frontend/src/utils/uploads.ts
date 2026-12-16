// Largest resume or graduation proof the backend accepts, in MB. Keep this equal
// to the backend's MAX_UPLOAD_MB (default 4 MB).
export const MAX_UPLOAD_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB) || 4;
