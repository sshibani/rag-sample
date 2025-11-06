import { FASTAPI_BASE_URL } from "@/lib/config";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

// GET /api/admin/docs - List documents/points
export async function GET(request: NextRequest) {
  try {
    const url = new URL(request.url);
    const docId = url.searchParams.get("docId");
    const limit = url.searchParams.get("limit") || "100";
    const offset = url.searchParams.get("offset") || "0";

    const params = new URLSearchParams({ limit, offset });
    if (docId) {
      params.append("docId", docId);
    }

    const upstream = await fetch(`${FASTAPI_BASE_URL}/admin/docs?${params.toString()}`, {
      method: "GET",
      headers: { "Content-Type": "application/json" },
    });
    const data = await upstream.text();
    const contentType = upstream.headers.get("content-type") ?? "application/json";
    return new NextResponse(data, {
      status: upstream.status,
      headers: { "content-type": contentType },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Failed to reach backend";
    return NextResponse.json({ detail: message }, { status: 502 });
  }
}
