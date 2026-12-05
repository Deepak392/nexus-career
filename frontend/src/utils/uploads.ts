// Largest resume or graduation proof the backend accepts, in MB. Keep this equal
// to the backend's MAX_UPLOAD_MB (4 on Vercel, because of its 4.5 MB body limit).
export const MAX_UPLOAD_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB) || 5;
