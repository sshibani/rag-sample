import { FASTAPI_BASE_URL } from '@/lib/config';
import { NextRequest, NextResponse } from 'next/server';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();

    const upstream = await fetch(`${FASTAPI_BASE_URL}/ingest/wikipedia`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    const contentType = upstream.headers.get('content-type') ?? 'application/json';
    const responseBody = await upstream.text();

    return new NextResponse(responseBody, {
      status: upstream.status,
      headers: { 'content-type': contentType },
    });
  } catch (error) {
    console.error('Wikipedia ingestion error:', error);
    const message = error instanceof Error ? error.message : 'Failed to reach backend';
    return NextResponse.json(
      { error: 'Failed to ingest Wikipedia articles', detail: message },
      { status: 502 }
    );
  }
}
