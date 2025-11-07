// Application configuration

export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME || 'RAG Sample';

export const FASTAPI_BASE_URL = process.env.FASTAPI_BASE_URL || 'http://localhost:8000';

export const DEBUG_RERANK = process.env.NEXT_PUBLIC_DEBUG_RERANK === 'true';

export const MAX_UPLOAD_MB = Number(process.env.MAX_UPLOAD_MB || '20');

export const DEFAULT_COLLECTION = process.env.NEXT_PUBLIC_DEFAULT_COLLECTION || 'docs';
